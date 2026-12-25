import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Connection, text

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts.crawlers import image_update  # noqa: E402
from user.config import Settings  # noqa: E402
from user.db import Database  # noqa: E402


@pytest.fixture
def database(monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    db = Database(Settings(_env_file=None, database_url="sqlite://"))
    with db.connect() as conn, conn.begin():
        conn.execute(
            text("""
            CREATE TABLE broadcasts (
                id INTEGER PRIMARY KEY,
                route_key TEXT UNIQUE,
                channel_id INTEGER NOT NULL,
                thumbnail_url TEXT
            )
        """)
        )
        conn.execute(
            text("""
            CREATE TABLE products (
                id INTEGER PRIMARY KEY,
                product_key TEXT UNIQUE,
                channel_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                list_price INTEGER NOT NULL,
                image_url TEXT
            )
        """)
        )
        conn.execute(
            text("""
            CREATE TABLE broadcast_products (
                id INTEGER PRIMARY KEY,
                broadcast_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                display_order INTEGER NOT NULL,
                UNIQUE (broadcast_id, product_id),
                UNIQUE (broadcast_id, display_order)
            )
        """)
        )
        conn.execute(
            text("""
            INSERT INTO broadcasts VALUES
                (1, 'KURLY_907_VEGETABLE', 11, 'https://image.test/1'),
                (2, 'KURLY_908_FRUIT_GRAIN', 12, NULL),
                (17, 'CJ_RICE', 13, 'https://image.test/17'),
                (37, 'OASIS_53_HMR', 14, 'https://image.test/37')
        """)
        )
    with monkeypatch.context() as patch:
        patch.setattr(image_update, "Database", lambda settings: db)
        patch.setattr(image_update, "load_settings", lambda: db.settings)
        patch.setattr(db, "dispose", lambda: None)
        yield db
    db.dispose()


@pytest.fixture
def conn(database: Database) -> Iterator[Connection]:
    with database.connect() as connection:
        yield connection
