from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock
from typing import cast

from fastapi import Request
from sqlalchemy import Connection, Engine, create_engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import DatabaseService, Settings
from app.core.errors import AppError


class Database:
    def __init__(
        self,
        settings: Settings,
        database_name: str | None = None,
        service: DatabaseService | None = None,
    ) -> None:
        self.settings = settings
        self.database_name = database_name
        self.service = service
        self._engine: Engine | None = None
        self._lock = Lock()

    def get_engine(self) -> Engine:
        with self._lock:
            if self._engine is None:
                try:
                    url = self.settings.get_database_url(
                        self.database_name, self.service
                    )
                except ValueError as exc:
                    raise AppError(
                        503, "DATABASE_NOT_CONFIGURED", "DB 설정이 필요합니다."
                    ) from exc
                connect_args: dict[str, str | int] = {}
                if url.get_backend_name() in ("mysql", "mariadb"):
                    connect_args = {
                        "init_command": "SET time_zone = '+00:00'",
                        "connect_timeout": 5,
                        "read_timeout": 10,
                        "write_timeout": 10,
                    }
                self._engine = create_engine(
                    url,
                    connect_args=connect_args,
                    pool_pre_ping=True,
                    hide_parameters=True,
                )
            return self._engine

    @contextmanager
    def connect(self) -> Iterator[Connection]:
        try:
            with self.get_engine().connect() as connection:
                yield connection
        except SQLAlchemyError as exc:
            # SQL문·접속 정보·요청 값을 응답에 포함하지 않습니다.
            raise AppError(
                503, "DATABASE_UNAVAILABLE", "DB 요청을 처리할 수 없습니다."
            ) from exc

    def dispose(self) -> None:
        if self._engine is not None:
            self._engine.dispose()


def get_connection(request: Request) -> Iterator[Connection]:
    database = cast(Database, request.app.state.database)
    with database.connect() as connection:
        yield connection
