from pydantic import BaseModel, Field


class UserResponse(BaseModel):
    sub: str
    username: str | None = None
    email: str | None = None
    name: str | None = None
    roles: list[str] = Field(default_factory=list)
