from fastapi import APIRouter, Depends

from app.dependencies.auth import User, get_current_user
from app.schemas.user import UserResponse

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def read_current_user(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse(
        sub=user.sub,
        username=user.username,
        email=user.email,
        name=user.name,
        roles=sorted(user.roles),
    )
