from fastapi import APIRouter

from user.db import Conn

from . import repository
from .schemas import Category, PopularKeyword

router = APIRouter(tags=["카탈로그"])


@router.get("/categories", response_model=list[Category])
def categories(conn: Conn) -> list[dict]:
    return repository.categories(conn)


@router.get("/popular-keywords", response_model=list[PopularKeyword])
def keywords(conn: Conn) -> list[dict]:
    return repository.keywords(conn)
