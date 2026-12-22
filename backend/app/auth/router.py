from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.auth.dependencies import (
    get_auth_service,
    get_current_user,
    require_admin,
    require_admin_signup_key,
)
from app.auth.schemas import (
    ErrorResponse,
    LoginRequest,
    SignupRequest,
    TokenResponse,
    UserResponse,
)
from app.auth.service import AuthService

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
    "/signup",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="일반 사용자 회원가입",
)
def signup(
    payload: SignupRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return service.signup(payload)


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
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return service.signup_admin(payload)


@router.post("/login", response_model=TokenResponse, summary="일반 사용자 로그인")
def login(
    payload: LoginRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    response.headers["Cache-Control"] = "no-store"
    return service.login(payload, "user")


@router.post("/admin", response_model=TokenResponse, summary="관리자 로그인")
def admin_login(
    payload: LoginRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    response.headers["Cache-Control"] = "no-store"
    return service.login(payload, "admin")


@router.get("/me", response_model=UserResponse, summary="현재 로그인 계정 조회")
def me(
    response: Response, user: Annotated[UserResponse, Depends(get_current_user)]
) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return user


@router.get(
    "/admin/me", response_model=UserResponse, summary="관리자 인증 및 계정 조회"
)
def admin_me(
    response: Response, user: Annotated[UserResponse, Depends(require_admin)]
) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return user
