from typing import Annotated

from fastapi import APIRouter, Depends

from auth.models import User

from app.dependencies.roles import RequireAuthenticated
from app.schemas.user import UserResponse

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def read_current_user(
    user: Annotated[User, Depends(RequireAuthenticated)],
) -> UserResponse:
    return UserResponse(
        sub=user.sub,
        username=user.username,
        email=user.email,
        name=user.name,
        roles=sorted(user.roles),
    )
