import logging
from argparse import ArgumentParser
from getpass import GetPassWarning, getpass
from warnings import catch_warnings, simplefilter

from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.core.errors import AppError
from app.db.connection import Database
from user.auth.repository import UserRepository
from user.auth.schemas import SignupRequest
from user.auth.service import AuthService


def main() -> None:
    parser = ArgumentParser(description="DB에 관리자 계정을 생성합니다.")
    parser.add_argument("login_id", help="관리자 아이디")
    parser.add_argument("email", help="관리자 이메일")
    args = parser.parse_args()

    try:
        with catch_warnings():
            simplefilter("error", GetPassWarning)
            password = getpass("관리자 비밀번호: ")
            confirmation = getpass("비밀번호 확인: ")
    except (GetPassWarning, EOFError):
        parser.exit(1, "비밀번호를 숨겨 입력할 수 있는 터미널에서 실행해 주세요.\n")
    if password != confirmation:
        parser.exit(1, "비밀번호가 일치하지 않습니다.\n")
    try:
        payload = SignupRequest(
            login_id=args.login_id, email=args.email, password=SecretStr(password)
        )
        settings = Settings()
    except ValidationError:
        parser.exit(1, "가입 정보 또는 서버 설정 형식을 확인해 주세요.\n")

    database = Database(settings, database_name=settings.admin_db_name, service="admin")
    try:
        with database.connect() as connection:
            AuthService(UserRepository(connection, "admin_accounts"), settings).signup(
                payload, role="admin"
            )
    except AppError as exc:
        parser.exit(1, f"{exc.message}\n")
    finally:
        database.dispose()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger(__name__).info("관리자 계정을 생성했습니다.")


if __name__ == "__main__":
    main()
