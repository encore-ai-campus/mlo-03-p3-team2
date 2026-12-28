from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login_id: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("login_id", mode="before")
    @classmethod
    def normalize_login_id(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class SignupRequest(LoginRequest):
    password: SecretStr = Field(min_length=8, max_length=128)
    email: EmailStr = Field(max_length=254)

    @field_validator("email", mode="after")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class UserIdentity(BaseModel):
    id: int
    login_id: str
    email: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserResponse(UserIdentity):
    role: Literal["user"] = "user"


class UserRecord(UserIdentity):
    password_hash: SecretStr = Field(repr=False)

    def public(self) -> UserResponse:
        return UserResponse.model_validate(self.model_dump(exclude={"password_hash"}))


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserResponse


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
