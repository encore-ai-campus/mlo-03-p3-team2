from app.auth.repository import DuplicateAccountError, UserRepository
from app.auth.schemas import (
    LoginRequest,
    Role,
    SignupRequest,
    TokenResponse,
    UserResponse,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    dummy_password_hash,
    hash_password,
    read_access_token,
    verify_password,
)


class AuthService:
    def __init__(self, repository: UserRepository, settings: Settings) -> None:
        self.repository = repository
        self.settings = settings

    def signup(self, payload: SignupRequest) -> UserResponse:
        return self._signup(payload, "user")

    def signup_admin(self, payload: SignupRequest) -> UserResponse:
        return self._signup(payload, "admin")

    def _signup(self, payload: SignupRequest, role: Role) -> UserResponse:
        try:
            user = self.repository.create_user(
                payload.login_id,
                hash_password(payload.password.get_secret_value()),
                str(payload.email),
                role,
            )
        except DuplicateAccountError as exc:
            raise AppError(
                409,
                "ACCOUNT_ALREADY_EXISTS",
                "이미 사용 중인 아이디 또는 이메일입니다.",
            ) from exc
        return user.public()

    def login(self, payload: LoginRequest, expected_role: Role) -> TokenResponse:
        user = self.repository.find_by_login_id(payload.login_id)
        stored_hash = (
            user.password_hash.get_secret_value() if user else dummy_password_hash()
        )
        is_password_valid = verify_password(
            payload.password.get_secret_value(), stored_hash
        )
        if (
            user is None
            or not is_password_valid
            or not user.is_active
            or user.role != expected_role
        ):
            raise AppError(
                401, "INVALID_CREDENTIALS", "아이디 또는 비밀번호를 확인해 주세요."
            )
        return TokenResponse(
            access_token=create_access_token(user.id, user.role, self.settings),
            expires_in=self.settings.auth_token_expire_minutes * 60,
            user=user.public(),
        )

    def authenticate(self, token: str) -> UserResponse:
        user_id, token_role = read_access_token(token, self.settings)
        user = self.repository.find_by_id(user_id)
        # 발급 이후 계정 비활성화·삭제·권한 변경도 검사합니다.
        if user is None or not user.is_active or user.role != token_role:
            raise AppError(401, "INVALID_TOKEN", "유효한 로그인 정보가 필요합니다.")
        return user.public()
