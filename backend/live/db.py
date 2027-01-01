from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from threading import Lock
from typing import Annotated

from fastapi import Depends, Query, Request
from sqlalchemy import Connection, Engine, create_engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.pool import StaticPool

from live.config import Settings
from live.errors import AppError


class Database:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._engine: Engine | None = None
        self._lock = Lock()

    def get_engine(self) -> Engine:
        with self._lock:
            if self._engine is None:
                try:
                    url = self.settings.get_database_url()
                except ValueError as exc:
                    raise AppError(
                        503, "DATABASE_NOT_CONFIGURED", "DB 설정이 필요합니다."
                    ) from exc
                if url.get_backend_name() == "sqlite" and url.database in (
                    None,
                    "",
                    ":memory:",
                ):
                    # 테스트 요청과 시드가 같은 메모리 DB를 사용합니다.
                    self._engine = create_engine(
                        url,
                        poolclass=StaticPool,
                        connect_args={"check_same_thread": False},
                    )
                    return self._engine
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
            with self.get_engine().begin() as connection:
                yield connection
        except IntegrityError as exc:
            raise AppError(
                409, "DATA_CONFLICT", "중복 값 또는 연결된 데이터를 확인해 주세요."
            ) from exc
        except SQLAlchemyError as exc:
            # SQL문·접속 정보·요청 값을 응답에 포함하지 않습니다.
            raise AppError(
                503, "DATABASE_UNAVAILABLE", "DB 요청을 처리할 수 없습니다."
            ) from exc

    def dispose(self) -> None:
        if self._engine is not None:
            self._engine.dispose()


def require_writable(request: Request) -> None:
    if request.app.state.settings.db_read_only:
        raise AppError(503, "DATABASE_READ_ONLY", "현재 조회만 가능합니다.")


async def db_slot(request: Request) -> AsyncIterator[None]:
    # 연결을 쥔 요청은 스레드를, 모든 스레드는 연결을 기다리는 교착을 막는다.
    async with request.app.state.db_slots:
        yield


def get_conn(
    request: Request, _: Annotated[None, Depends(db_slot, scope="function")]
) -> Iterator[Connection]:
    with request.app.state.database.connect() as conn:
        yield conn


Conn = Annotated[Connection, Depends(get_conn, scope="function")]
Limit = Annotated[int, Query(ge=1, le=100)]
Cursor = Annotated[int, Query(ge=0)]
Keyword = Annotated[str, Query(min_length=1, max_length=80, pattern=r"\S")]


def page(items: list[dict], limit: int) -> dict:
    return {
        "items": items[:limit],
        "next_after_id": items[limit - 1]["id"] if len(items) > limit else None,
    }
