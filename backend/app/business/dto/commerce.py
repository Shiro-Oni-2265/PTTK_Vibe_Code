from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class CartAddRequest(BaseModel):
    variant_id: int
    quantity: int = Field(default=1, ge=1, le=99)


class CartUpdateRequest(BaseModel):
    quantity: int | None = Field(default=None, ge=1, le=99)
    selected: bool | None = None
    confirm_price: bool = False


class CartItemOut(BaseModel):
    id: int
    variant_id: int
    product_id: int
    product_slug: str
    product_name: str
    variant_name: str
    sku: str
    image_url: str | None
    current_price: int
    added_price: int
    price_changed: bool
    quantity: int
    selected: bool
    stock_available: int
    is_available: bool
    unavailable_reason: str | None = None
    line_total: int


class CartShopGroupOut(BaseModel):
    shop_id: int
    shop_slug: str
    shop_name: str
    shop_city: str
    items: list[CartItemOut]
    selected_subtotal: int


class CartOut(BaseModel):
    groups: list[CartShopGroupOut]
    total_items: int
    selected_count: int
    selected_subtotal: int
    has_price_changes: bool
    has_unavailable_selected: bool


class CheckoutLine(BaseModel):
    id: int
    variant_id: int
    quantity: int = Field(ge=1)
    current_price: int = Field(ge=0)


class CheckoutRequest(BaseModel):
    buy: str | None = Field(default=None, min_length=3, max_length=2400)
    expected_items: list[CheckoutLine] | None = None
    address_id: int
    payment_method: Literal["cod", "online"]
    online_outcome: Literal["paid", "failed", "unknown"] | None = None
    idempotency_key: str = Field(..., min_length=6, max_length=120)
    note: str | None = Field(default=None, max_length=500)
    confirm_current_prices: bool = False


class OrderItemOut(BaseModel):
    id: int
    product_id: int
    variant_id: int
    product_name_snapshot: str
    variant_name_snapshot: str
    sku_snapshot: str
    image_url_snapshot: str | None
    unit_price_snapshot: int
    quantity: int
    line_total: int
    has_review: bool = False


class PaymentEventOut(BaseModel):
    id: int
    method: str
    event_type: str
    amount: int
    status: str
    note: str | None
    created_at: datetime


class ShipmentEventOut(BaseModel):
    id: int
    status: str
    description: str
    created_at: datetime


class ReturnProgressRequest(BaseModel):
    action: Literal["authorize", "ship", "receive"]
    note: str = Field(default="", max_length=1000)


class ReturnRequestOut(BaseModel):
    instructions: str | None = None
    tracking: str | None = None
    id: int
    order_id: int
    order_code: str | None = None
    shop_name: str | None = None
    customer_id: int
    reason: str
    evidence_images: list[str]
    status: str
    seller_response: str | None
    seller_responded_at: datetime | None
    admin_inspection_note: str | None
    item_condition: str | None
    restock_done_at: datetime | None
    refund_amount: int
    refunded_at: datetime | None
    created_at: datetime


class OrderOut(BaseModel):
    payout_eligible: bool
    payout_available_at: datetime | None
    payout_block_reason: str | None
    id: int
    order_code: str
    checkout_group_id: str
    customer_id: int
    customer_name: str
    shop_id: int
    shop_slug: str
    shop_name: str
    order_status: str
    payment_method: str
    payment_status: str
    shipment_status: str
    settlement_status: str
    subtotal: int
    shipping_fee: int
    platform_fee: int
    total_amount: int
    seller_payout_amount: int
    shipping_address: dict[str, Any]
    note: str | None
    cod_collected_at: datetime | None
    delivered_at: datetime | None
    cancelled_at: datetime | None
    cancel_reason: str | None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemOut]
    payment_events: list[PaymentEventOut] = Field(default_factory=list)
    shipment_events: list[ShipmentEventOut] = Field(default_factory=list)
    return_request: ReturnRequestOut | None = None
    can_cancel: bool = False
    can_return: bool = False
    can_review: bool = False


class CancelOrderRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=300)


class CreateReturnRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000)
    evidence_images: list[str] = Field(default_factory=list, max_length=5)


class SellerReturnResponseRequest(BaseModel):
    response: str = Field(..., min_length=3, max_length=1000)


class AdminReturnResolveRequest(BaseModel):
    action: Literal["approve_refund", "reject"]
    item_condition: Literal["good", "damaged"] | None = None
    inspection_note: str = Field(..., min_length=3, max_length=1000)


class CreateReviewRequest(BaseModel):
    order_item_id: int
    rating: int = Field(..., ge=1, le=5)
    comment: str = Field(default="", max_length=1500)


class SupportTicketCreateRequest(BaseModel):
    order_id: int | None = None
    subject: str = Field(..., min_length=3, max_length=200)
    category: str = Field(default="order", max_length=60)
    message: str = Field(..., min_length=5, max_length=2000)


class SupportTicketResolveRequest(BaseModel):
    status: Literal["in_progress", "resolved"]
    admin_reply: str = Field(..., min_length=3, max_length=2000)


class SupportTicketOut(BaseModel):
    id: int
    user_id: int
    user_name: str | None = None
    order_id: int | None
    subject: str
    category: str
    message: str
    status: str
    admin_reply: str | None
    created_at: datetime
    updated_at: datetime


class AdminModerationRequest(BaseModel):
    action: Literal["approve", "reject"]
    reason: str | None = Field(default=None, max_length=500)


class AdminReconcilePaymentRequest(BaseModel):
    outcome: Literal["paid", "failed"]
    note: str = Field(..., min_length=3, max_length=300)


class AdminShipmentSimulateRequest(BaseModel):
    outcome: Literal["delivered", "delivery_failed"]
    note: str | None = Field(default=None, max_length=300)


class AdminPayoutRequest(BaseModel):
    note: str | None = Field(default="Quyết toán định kỳ cho gian hàng", max_length=300)
