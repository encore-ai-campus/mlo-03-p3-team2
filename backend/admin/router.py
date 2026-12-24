from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from admin.dependencies import (
    get_admin_auth_service,
    require_admin,
    require_admin_signup_key,
)
from user.auth.schemas import (
    ErrorResponse,
    LoginRequest,
    SignupRequest,
    TokenResponse,
    UserResponse,
)
from user.auth.service import AuthService

router = APIRouter(
    tags=["인증"],
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)


@router.post(
    "/admin/signup",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="관리자 회원가입",
    dependencies=[Depends(require_admin_signup_key)],
)
def admin_signup(
    payload: SignupRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_admin_auth_service)],
) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return service.signup(payload, role="admin")


@router.post("/admin", response_model=TokenResponse, summary="관리자 로그인")
def admin_login(
    payload: LoginRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_admin_auth_service)],
) -> TokenResponse:
    response.headers["Cache-Control"] = "no-store"
    return service.login(payload, "admin")


@router.get(
    "/admin/me", response_model=UserResponse, summary="관리자 인증 및 계정 조회"
)
def admin_me(
    response: Response, user: Annotated[UserResponse, Depends(require_admin)]
) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return user
