from typing import Annotated

from fastapi import APIRouter, Path, Request, Response

from user.product.schemas import FanoutResponse
from user.product.service import get_fanout

MAX_PRODUCT_ID = 2**64 - 1
router = APIRouter(prefix="/load-tests", include_in_schema=False)


@router.get("/product-details/{product_id}/fanout", response_model=FanoutResponse)
def read_fanout(
    response: Response,
    product_id: Annotated[int, Path(ge=1, le=MAX_PRODUCT_ID)],
    request: Request,
) -> FanoutResponse:
    response.headers["Cache-Control"] = "no-store"
    return get_fanout(request.app.state.database, product_id)
