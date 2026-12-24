from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from user.auth.dependencies import (
    get_auth_service,
    get_current_user,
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


@router.post("/login", response_model=TokenResponse, summary="일반 사용자 로그인")
def login(
    payload: LoginRequest,
    response: Response,
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    response.headers["Cache-Control"] = "no-store"
    return service.login(payload, "user")


@router.get("/me", response_model=UserResponse, summary="현재 로그인 계정 조회")
def me(
    response: Response, user: Annotated[UserResponse, Depends(get_current_user)]
) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return user
