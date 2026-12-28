from sqlalchemy import Connection, text
from sqlalchemy.exc import IntegrityError

from user.auth.schemas import UserRecord


class DuplicateAccountError(Exception):
    pass


class UserRepository:
    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    def find_by_login_id(self, login_id: str) -> UserRecord | None:
        row = (
            self.connection.execute(
                text(
                    """
                    SELECT   id
                           , login_id
                           , password_hash
                           , email
                           , is_active
                           , created_at
                           , updated_at
                    FROM     users
                    WHERE    login_id = :login_id
                    """
                ),
                {"login_id": login_id},
            )
            .mappings()
            .first()
        )
        return UserRecord.model_validate(row) if row is not None else None

    def find_by_id(self, user_id: int) -> UserRecord | None:
        row = (
            self.connection.execute(
                text(
                    """
                    SELECT   id
                           , login_id
                           , password_hash
                           , email
                           , is_active
                           , created_at
                           , updated_at
                    FROM     users
                    WHERE    id = :user_id
                    """
                ),
                {"user_id": user_id},
            )
            .mappings()
            .first()
        )
        return UserRecord.model_validate(row) if row is not None else None

    def create_user(self, login_id: str, password_hash: str, email: str) -> UserRecord:
        try:
            # 응답 전에 커밋하고, 실패하면 INSERT 전체를 되돌립니다.
            with self.connection.begin():
                self.connection.execute(
                    text(
                        """
                        INSERT INTO users (login_id
                                         , password_hash
                                         , email
                                          )
                        VALUES      (:login_id
                                   , :password_hash
                                   , :email
                                    )
                        """
                    ),
                    {
                        "login_id": login_id,
                        "password_hash": password_hash,
                        "email": email,
                    },
                )
                user = self.find_by_login_id(login_id)
                if user is None:
                    raise RuntimeError("생성된 계정을 조회하지 못했습니다.")
            return user
        except IntegrityError as exc:
            raise DuplicateAccountError from exc
