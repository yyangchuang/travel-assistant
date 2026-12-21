from typing import Any

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    openid: str | None = None
    code: str | None = None
    nickname: str | None = None
    avatar_url: str | None = None


class UserOut(BaseModel):
    id: str
    openid: str
    nickname: str | None = None
    avatar_url: str | None = None
    prefs: dict[str, Any] = Field(default_factory=dict)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: UserOut


class PrefsUpdate(BaseModel):
    nickname: str | None = None
    avatar_url: str | None = None
    prefs: dict[str, Any] | None = None