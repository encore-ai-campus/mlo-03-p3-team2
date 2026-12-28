from hmac import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from admin.auth.repository import AdminRepository
from admin.auth.schemas import LoginRequest, SignupRequest, TokenResponse, UserResponse
from admin.auth.security import read_access_token, signing_key
from admin.auth.service import AdminAuth
from admin.config import Settings
from admin.db import Conn
from admin.errors import AppError

bearer = HTTPBearer(auto_error=False)
router = APIRouter(prefix="/api/admin", tags=["관리자 인증"])


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


AdminSettings = Annotated[Settings, Depends(get_settings)]


def verify_signup_key(
    settings: AdminSettings, x_admin_signup_key: Annotated[str | None, Header()] = None
) -> None:
    if settings.admin_signup_key is None:
        raise AppError(503, "SIGNUP_NOT_CONFIGURED", "관리자 가입 설정이 필요합니다.")
    expected = settings.admin_signup_key.get_secret_value().encode()
    if x_admin_signup_key is None or not compare_digest(
        x_admin_signup_key.encode(), expected
    ):
        raise AppError(403, "INVALID_SIGNUP_KEY", "관리자 가입키를 확인해 주세요.")
    signing_key(settings)


def check_bearer(
    settings: AdminSettings,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> int:
    if credentials is None:
        raise AppError(401, "AUTH_REQUIRED", "관리자 로그인이 필요합니다.")
    user_id, _ = read_access_token(credentials.credentials, settings)
    return user_id


def current_admin(
    user_id: Annotated[int, Depends(check_bearer)],
    settings: AdminSettings,
    conn: Conn,
    response: Response,
) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return AdminAuth(AdminRepository(conn), settings).authenticate(user_id)


CurrentAdmin = Annotated[UserResponse, Depends(current_admin)]


@router.post(
    "/signup",
    response_model=UserResponse,
    status_code=201,
    dependencies=[Depends(verify_signup_key)],
)
def signup(
    payload: SignupRequest, settings: AdminSettings, conn: Conn, response: Response
) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return AdminAuth(AdminRepository(conn), settings).signup(payload)


@router.post("", response_model=TokenResponse)
def login(
    payload: LoginRequest, settings: AdminSettings, conn: Conn, response: Response
) -> TokenResponse:
    response.headers["Cache-Control"] = "no-store"
    signing_key(settings)
    return AdminAuth(AdminRepository(conn), settings).login(payload)


@router.get("/me", response_model=UserResponse)
def me(account: CurrentAdmin) -> UserResponse:
    return account
