from pathlib import Path

import pytest


@pytest.fixture
def schema() -> str:
    # MariaDB 전용 자동 증가와 시각 문법만 SQLite에 맞춥니다.
    sql = (Path(__file__).parents[1] / "sql/001_schema.sql").read_text(encoding="utf8")
    return (
        sql.replace(
            "BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY"
        )
        .replace(" ON UPDATE CURRENT_TIMESTAMP(6)", "")
        .replace("CURRENT_TIMESTAMP(6)", "CURRENT_TIMESTAMP")
    )
