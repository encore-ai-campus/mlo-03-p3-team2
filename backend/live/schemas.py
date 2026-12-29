from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


# DB의 시간대 없는 UTC 시각에 표시를 붙여, 화면이 현지 시각으로 바꿀 수 있게 한다.
UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]
