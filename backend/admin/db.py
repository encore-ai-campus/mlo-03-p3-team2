from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock
from typing import Annotated

from fastapi import Depends, Query, Request
from sqlalchemy import Connection, Engine, create_engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from admin.config import Settings
from admin.errors import AppError


class Database:
    def __init__(self, settings: Settings, *, is_source: bool = False) -> None:
        self.settings = settings
        self.is_source = is_source
        self._engine: Engine | None = None
        self._lock = Lock()

    def get_engine(self) -> Engine:
        with self._lock:
            if self._engine is None:
                try:
                    url = self.settings.get_database_url(is_source=self.is_source)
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


def get_conn(request: Request) -> Iterator[Connection]:
    with request.app.state.database.connect() as conn:
        try:
            yield conn
            conn.commit()
        except IntegrityError as exc:
            raise AppError(
                409, "DATA_CONFLICT", "중복 값 또는 연결된 데이터를 확인해 주세요."
            ) from exc


Conn = Annotated[Connection, Depends(get_conn, scope="function")]


def get_source_conn(request: Request, conn: Conn) -> Iterator[Connection]:
    source_database = request.app.state.source_database
    if source_database is None:
        yield conn
    else:
        with source_database.connect() as source_conn:
            yield source_conn


SourceConn = Annotated[Connection, Depends(get_source_conn, scope="function")]
Limit = Annotated[int, Query(ge=1, le=100)]
Cursor = Annotated[int, Query(ge=0)]


def page(items: list[dict], limit: int) -> dict:
    return {
        "items": items[:limit],
        "next_after_id": items[limit - 1]["id"] if len(items) > limit else None,
    }
