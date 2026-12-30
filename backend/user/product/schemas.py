from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field

from user.db import calc_sale_price


class ProductInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    product_key: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    image_url: str | None = Field(default=None, max_length=2048)
    list_price: int = Field(ge=0, le=4294967295)
    discount_rate: int = Field(default=0, ge=0, le=100)
    stock_qty: int = Field(default=0, ge=0, le=4294967295)
    is_free_shipping: bool = True
    category_id: int | None = Field(default=None, ge=1, le=2**63 - 1)


class Product(ProductInput):
    id: int

    @computed_field
    @property
    def sale_price(self) -> int:
        return calc_sale_price(self.list_price, self.discount_rate)


class SearchProduct(Product):
    broadcast_key: str | None

    @computed_field
    @property
    def price(self) -> int:
        return self.sale_price


class ProductDetail(SearchProduct):
    broadcast_title: str | None = None
    category_code: str | None = None
    category_name: str | None = None
    related_products: list[SearchProduct] = []


class ProductPage(BaseModel):
    items: list[SearchProduct]
    next_after_id: int | None


class SearchPage(ProductPage):
    total_count: int


class ProductViewInput(BaseModel):
    view_id: UUID
    product_id: int = Field(ge=1, le=2**63 - 1)
    broadcast_id: int = Field(ge=1, le=2**63 - 1)
