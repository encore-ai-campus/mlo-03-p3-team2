from fastapi import APIRouter, Request

from user.db import Conn

from . import repository
from .schemas import Category, PopularKeyword, SearchEventInput

router = APIRouter(tags=["카탈로그"])


@router.get("/categories", response_model=list[Category])
def categories(conn: Conn) -> list[dict]:
    return repository.categories(conn)


@router.get("/popular-keywords", response_model=list[PopularKeyword])
def keywords(conn: Conn) -> list[dict]:
    return repository.keywords(conn)


@router.post("/search-events", status_code=204, response_model=None)
def record_search(event: SearchEventInput, request: Request) -> None:
    request.app.state.search_events.publish(event)
