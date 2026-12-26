from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, text

from scripts.crawlers import image_update
from scripts.crawlers.config import Settings
from scripts.crawlers.db import Database


@pytest.fixture
def database(monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    settings = Settings(_env_file=None, db_url="sqlite://")
    db = Database(settings)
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
        patch.setattr(image_update, "load_settings", lambda: settings)
        patch.setattr(db, "dispose", lambda: None)
        yield db
    db.dispose()


@pytest.fixture
def conn(database: Database) -> Iterator[Connection]:
    with database.connect() as connection:
        yield connection
