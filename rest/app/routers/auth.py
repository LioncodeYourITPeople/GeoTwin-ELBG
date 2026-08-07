"""Public Twin Manager auth endpoints (FastAPI; not the Next.js BFF)."""

from fastapi import APIRouter, HTTPException, status

from app.schemas.auth import (
    TwinLoginRequest,
    TwinLoginResponse,
    TwinLoginUser,
    TwinRefreshRequest,
)
from app.services.twin_auth import (
    TwinAuthLoginError,
    login_error_detail,
    login_with_password,
    refresh_with_token,
)

router = APIRouter(tags=["auth"])


def _tokens_to_response(tokens) -> TwinLoginResponse:
    return TwinLoginResponse(
        access_token=tokens.access_token,
        token_type=tokens.token_type,
        expires_in=tokens.expires_in,
        refresh_token=tokens.refresh_token,
        user=TwinLoginUser(
            username=tokens.username,
            roles=tokens.roles,
            exists=True,
        ),
    )


@router.post(
    "/auth/login",
    response_model=TwinLoginResponse,
    summary="Twin Manager password login",
)
def twin_manager_login(body: TwinLoginRequest) -> TwinLoginResponse:
    """Authenticate against Keycloak; no Bearer required.

    Distinguishes ``user_not_found`` from ``invalid_credentials`` via Admin API
    username lookup before the password grant.
    """
    try:
        tokens = login_with_password(body.username, body.password)
    except TwinAuthLoginError as exc:
        http_status = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if exc.code == "auth_unavailable"
            else status.HTTP_401_UNAUTHORIZED
        )
        raise HTTPException(status_code=http_status, detail=login_error_detail(exc)) from exc

    return _tokens_to_response(tokens)


@router.post(
    "/auth/refresh",
    response_model=TwinLoginResponse,
    summary="Twin Manager token refresh",
)
def twin_manager_refresh(body: TwinRefreshRequest) -> TwinLoginResponse:
    """Exchange a refresh token for a new access token; no Bearer required."""
    try:
        tokens = refresh_with_token(body.refresh_token)
    except TwinAuthLoginError as exc:
        http_status = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if exc.code == "auth_unavailable"
            else status.HTTP_401_UNAUTHORIZED
        )
        raise HTTPException(status_code=http_status, detail=login_error_detail(exc)) from exc

    return _tokens_to_response(tokens)
