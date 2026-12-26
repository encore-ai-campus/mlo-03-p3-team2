from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Connection, create_engine
from sqlalchemy.exc import SQLAlchemyError

from .config import CrawlerError, Settings


class Database:
    def __init__(self, settings: Settings) -> None:
        try:
            url = settings.get_database_url()
            connect_args = {}
            if url.get_backend_name() in ("mysql", "mariadb"):
                connect_args = {
                    "init_command": "SET time_zone = '+00:00'",
                    "connect_timeout": 5,
                    "read_timeout": 10,
                    "write_timeout": 10,
                }
            self.engine = create_engine(
                url, connect_args=connect_args, pool_pre_ping=True, hide_parameters=True
            )
        except (SQLAlchemyError, ValueError) as exc:
            raise CrawlerError("DB 접속 설정을 확인해 주세요.") from exc

    @contextmanager
    def connect(self) -> Iterator[Connection]:
        try:
            with self.engine.connect() as connection:
                yield connection
        except SQLAlchemyError as exc:
            raise CrawlerError("DB 요청을 처리할 수 없습니다.") from exc

    def dispose(self) -> None:
        self.engine.dispose()
