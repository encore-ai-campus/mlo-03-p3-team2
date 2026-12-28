from admin.auth.repository import AdminRepository, DuplicateAccountError
from admin.auth.schemas import (
    LoginRequest,
    SignupRequest,
    TokenResponse,
    UserResponse,
)
from admin.auth.security import (
    create_access_token,
    dummy_password_hash,
    hash_password,
    verify_password,
)
from admin.config import Settings
from admin.errors import AppError


class AdminAuth:
    def __init__(self, repository: AdminRepository, settings: Settings) -> None:
        self.repository = repository
        self.settings = settings

    def signup(self, payload: SignupRequest) -> UserResponse:
        try:
            user = self.repository.create_user(
                payload.login_id,
                hash_password(payload.password.get_secret_value()),
                str(payload.email),
            )
        except DuplicateAccountError as exc:
            raise AppError(
                409,
                "ACCOUNT_ALREADY_EXISTS",
                "이미 사용 중인 아이디 또는 이메일입니다.",
            ) from exc
        return user.public()

    def login(self, payload: LoginRequest) -> TokenResponse:
        user = self.repository.find_by_login_id(payload.login_id)
        stored_hash = (
            user.password_hash.get_secret_value() if user else dummy_password_hash()
        )
        is_password_valid = verify_password(
            payload.password.get_secret_value(), stored_hash
        )
        if user is None or not is_password_valid or not user.is_active:
            raise AppError(
                401, "INVALID_CREDENTIALS", "아이디 또는 비밀번호를 확인해 주세요."
            )
        return TokenResponse(
            access_token=create_access_token(user.id, user.role, self.settings),
            expires_in=self.settings.auth_token_expire_minutes * 60,
            user=user.public(),
        )

    def authenticate(self, user_id: int) -> UserResponse:
        user = self.repository.find_by_id(user_id)
        # 로그인 후 계정 비활성화나 삭제가 반영된 상태를 사용합니다.
        if user is None or not user.is_active:
            raise AppError(401, "INVALID_TOKEN", "유효한 로그인 정보가 필요합니다.")
        return user.public()
