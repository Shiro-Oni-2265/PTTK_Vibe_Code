from datetime import datetime
from typing import Annotated, Any, Literal
from pydantic import BaseModel, ConfigDict, Field

from app.core.time_utils import UtcDateTime, UtcDateTimeOpt


class CategoryOut(BaseModel):
    id: int
    parent_id: int | None = None
    slug: str
    name: str
    description: str | None
    icon_name: str
    image_url: str | None
    default_product_type: str = "general"
    sort_order: int


class ShopOut(BaseModel):
    id: int
    owner_id: int
    slug: str
    name: str
    description: str | None
    logo_url: str | None
    banner_url: str | None
    city: str
    status: str
    rejection_reason: str | None = None
    suspended_reason: str | None = None
    created_at: UtcDateTime
    product_count: int = 0


class ProductImageOut(BaseModel):
    id: int
    url: str
    alt_text: str
    sort_order: int
    is_primary: bool


class ProductVariantOut(BaseModel):
    id: int
    sku: str
    name: str
    attributes: dict[str, Any] = Field(default_factory=dict)
    price: int
    original_price: int | None
    stock_available: int
    stock_reserved: int
    is_active: bool
    is_default: bool


class ProductCardOut(BaseModel):
    id: int
    slug: str
    name: str
    brand: str
    product_type: str = "general"
    short_description: str
    status: str
    is_featured: bool
    thumbnail_url: str | None
    min_price: int
    max_price: int
    original_price: int | None
    total_stock: int
    rating_avg: float
    review_count: int
    category_id: int
    category_slug: str
    category_name: str
    shop_id: int
    shop_slug: str
    shop_name: str
    shop_city: str
    approved_at: UtcDateTimeOpt = None


class ReviewOut(BaseModel):
    id: int
    order_item_id: int
    product_id: int
    customer_id: int | None = None
    customer_name: str
    variant_name: str
    rating: int
    comment: str
    created_at: UtcDateTime
    updated_at: UtcDateTimeOpt = None


class ProductDetailOut(ProductCardOut):
    description: str
    specs: dict[str, Any] = Field(default_factory=dict)
    rejection_reason: str | None = None
    images: list[ProductImageOut]
    variants: list[ProductVariantOut]
    reviews: list[ReviewOut] = Field(default_factory=list)


class PaginatedProductsOut(BaseModel):
    items: list[ProductCardOut]
    total: int
    page: int
    page_size: int
    total_pages: int


# Seller payloads
class SellerInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


ImagePath = Annotated[str, Field(min_length=1, max_length=500)]


class VariantInput(SellerInput):
    sku: str = Field(..., min_length=2, max_length=80)
    name: str = Field(default="Mặc định", min_length=1, max_length=120)
    attributes: dict[str, Any] = Field(default_factory=dict)
    price: int = Field(..., ge=1000, le=500_000_000)
    original_price: int | None = Field(default=None, ge=1000, le=500_000_000)
    stock_available: int = Field(default=0, ge=0, le=100_000)
    is_active: bool = True
    is_default: bool = False


class ProductCreateRequest(SellerInput):
    category_id: int
    product_type: str = Field(default="general", max_length=40)
    name: str = Field(..., min_length=3, max_length=255)
    brand: str = Field(default="Không thương hiệu", max_length=100)
    short_description: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=10000)
    specs: dict[str, str] = Field(default_factory=dict)
    image_urls: list[ImagePath] = Field(..., min_length=1, max_length=10)
    primary_image_url: str | None = Field(default=None, max_length=500)
    variants: list[VariantInput] = Field(..., min_length=1, max_length=30)


class ProductUpdateRequest(SellerInput):
    category_id: int | None = None
    product_type: str | None = Field(default=None, max_length=40)
    name: str | None = Field(default=None, min_length=3, max_length=255)
    brand: str | None = Field(default=None, max_length=100)
    short_description: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=10000)
    specs: dict[str, str] | None = None
    image_urls: list[ImagePath] | None = Field(default=None, min_length=1, max_length=10)
    primary_image_url: str | None = Field(default=None, max_length=500)


class VariantUpdateRequest(SellerInput):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    attributes: dict[str, Any] | None = None
    price: int | None = Field(default=None, ge=1000, le=500_000_000)
    original_price: int | None = Field(default=None, ge=1000, le=500_000_000)
    is_active: bool | None = None
    is_default: bool | None = None


class StockAdjustRequest(SellerInput):
    delta: int = Field(..., ge=-10000, le=10000)
    reason: str = Field(..., min_length=3, max_length=255)


class ShopUpdateRequest(SellerInput):
    name: str = Field(..., min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    city: str = Field(..., min_length=2, max_length=100)


class VariantPriceHistoryOut(BaseModel):
    id: int
    old_price: int
    new_price: int
    price_change: int = 0
    old_original_price: int | None
    new_original_price: int | None
    actor_id: int | None
    created_at: UtcDateTime


class InventoryAdjustmentOut(BaseModel):
    id: int
    delta_available: int
    delta_reserved: int
    reason: str
    reference_type: str
    reference_id: int | None
    actor_id: int | None
    created_at: UtcDateTime


class VariantHistoryOut(BaseModel):
    variant: ProductVariantOut
    price_history: list[VariantPriceHistoryOut]
    inventory_history: list[InventoryAdjustmentOut]


class VoucherCreateRequest(SellerInput):
    code: str = Field(..., min_length=3, max_length=40)
    title: str = Field(default="", max_length=160)
    discount_type: Literal["percent", "fixed"]
    discount_value: int = Field(..., ge=1, le=500_000_000)
    min_order_amount: int = Field(default=0, ge=0, le=500_000_000)
    max_discount_amount: int | None = Field(default=None, ge=1000, le=500_000_000)
    usage_limit_total: int = Field(default=100, ge=1, le=100_000)
    usage_limit_per_user: int = Field(default=1, ge=1, le=100)
    starts_at: datetime | None = None
    ends_at: datetime
    is_active: bool = True


class VoucherUpdateRequest(SellerInput):
    title: str | None = Field(default=None, max_length=160)
    min_order_amount: int | None = Field(default=None, ge=0, le=500_000_000)
    max_discount_amount: int | None = Field(default=None, ge=1000, le=500_000_000)
    usage_limit_total: int | None = Field(default=None, ge=1, le=100_000)
    usage_limit_per_user: int | None = Field(default=None, ge=1, le=100)
    ends_at: datetime | None = None
    is_active: bool | None = None


class VoucherOut(BaseModel):
    id: int
    shop_id: int
    code: str
    title: str
    discount_type: str
    discount_value: int
    min_order_amount: int
    max_discount_amount: int | None
    usage_limit_total: int
    used_count: int
    usage_limit_per_user: int
    starts_at: UtcDateTime
    ends_at: UtcDateTime
    is_active: bool
    created_at: UtcDateTime
