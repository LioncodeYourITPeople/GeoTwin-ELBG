"""Twin Manager auth login request/response schemas."""

from pydantic import BaseModel, Field


class TwinLoginRequest(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class TwinRefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=1)


class TwinLoginUser(BaseModel):
    username: str
    roles: list[str] = Field(default_factory=list)
    exists: bool = True


class TwinLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_token: str | None = None
    user: TwinLoginUser
