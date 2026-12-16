from typing import Any, Literal
from pydantic import BaseModel, Field

from app.business.dto.auth import AddressOut
from app.core.time_utils import UtcDateTime, UtcDateTimeOpt


class CartAddRequest(BaseModel):
    variant_id: int
    quantity: int = Field(default=1, ge=1, le=99)


class CartUpdateRequest(BaseModel):
    quantity: int | None = Field(default=None, ge=1, le=99)
    selected: bool | None = None
    confirm_price: bool = False


class CartShopSelectRequest(BaseModel):
    selected: bool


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


class CheckoutQuoteRequest(BaseModel):
    buy: str | None = Field(default=None, min_length=3, max_length=2400)
    address_id: int | None = None
    shop_vouchers: dict[str, str] = Field(default_factory=dict)


class QuoteLineOut(BaseModel):
    id: int
    variant_id: int
    product_id: int
    product_name: str
    variant_name: str
    sku: str
    image_url: str | None
    unit_price: int
    added_price: int
    quantity: int
    line_total: int
    price_changed: bool
    is_available: bool
    unavailable_reason: str | None = None


class QuoteShopOut(BaseModel):
    shop_id: int
    shop_slug: str
    shop_name: str
    shop_city: str
    shipping_zone_label: str
    items: list[QuoteLineOut]
    subtotal: int
    voucher_code: str | None = None
    voucher_id: int | None = None
    voucher_discount: int = 0
    voucher_error: str | None = None
    base_shipping_fee: int
    vip_shipping_discount: int
    shipping_fee: int
    platform_fee_estimate: int
    total_amount: int


class CheckoutQuoteOut(BaseModel):
    quote_hash: str
    source_type: str
    customer_tier: str
    customer_tier_label: str
    net_valid_spend_365d: int
    address: AddressOut | None = None
    address_deleted: bool = False
    total_subtotal: int
    total_voucher_discount: int
    total_shipping_fee: int
    total_vip_shipping_discount: int
    total_payable: int
    has_unavailable_items: bool
    has_price_changes: bool
    shops: list[QuoteShopOut]


class CheckoutRequest(BaseModel):
    buy: str | None = Field(default=None, min_length=3, max_length=2400)
    expected_items: list[CheckoutLine] | None = None
    quote_hash: str | None = Field(default=None, max_length=64)
    address_id: int
    payment_method: Literal["cod", "online"]
    online_outcome: Literal["paid", "failed", "unknown"] | None = None
    shop_online_outcomes: dict[str, Literal["paid", "failed", "unknown"]] = Field(default_factory=dict)
    shop_vouchers: dict[str, str] = Field(default_factory=dict)
    idempotency_key: str = Field(..., min_length=6, max_length=120)
    note: str | None = Field(default=None, max_length=500)
    confirm_current_prices: bool = False


class PaymentRetryRequest(BaseModel):
    online_outcome: Literal["paid", "failed", "unknown"] = "paid"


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
    allocated_voucher_discount: int = 0
    net_line_total: int = 0
    returning_qty: int = 0
    approved_return_qty: int = 0
    returned_qty: int = 0
    refunded_qty: int = 0
    returnable_qty: int = 0
    has_review: bool = False
    review_id: int | None = None
    review_rating: int | None = None
    review_comment: str | None = None
    review_updated_at: UtcDateTimeOpt = None
    can_edit_review: bool = False


class PaymentEventOut(BaseModel):
    id: int
    method: str
    event_type: str
    amount: int
    status: str
    is_successful: bool = False
    note: str | None
    created_at: UtcDateTime


class PaymentAttemptOut(BaseModel):
    id: int
    attempt_number: int
    outcome: str
    is_successful: bool = False
    amount: int
    note: str | None
    created_at: UtcDateTime


class ShipmentEventOut(BaseModel):
    id: int
    status: str
    description: str
    tracking_code: str | None = None
    created_at: UtcDateTime


class ShipmentSummaryOut(BaseModel):
    id: int
    tracking_code: str | None = None
    carrier: str = "Băng Express"
    status: str
    delivery_attempts: int = 0
    failed_delivery_count: int = 0
    was_redelivered: bool = False
    handover_at: UtcDateTimeOpt = None
    delivered_at: UtcDateTimeOpt = None
    return_received_at: UtcDateTimeOpt = None
    return_inspected_good_qty: int | None = None
    return_inspection_note: str | None = None


class RefundOut(BaseModel):
    id: int
    order_id: int
    order_code: str | None = None
    return_request_id: int | None = None
    amount: int
    merchandise_amount: int
    shipping_amount: int
    reason: str
    trigger_type: str
    status: str
    last_outcome: str = "succeeded"
    attempt_count: int
    last_error: str | None = None
    can_retry: bool = False
    processed_at: UtcDateTimeOpt = None
    created_at: UtcDateTime


class ReturnProgressRequest(BaseModel):
    action: Literal["authorize", "ship", "receive"]
    note: str = Field(default="", max_length=1000)


class ReturnItemInput(BaseModel):
    order_item_id: int
    quantity: int = Field(..., ge=1, le=99)


class ReturnItemInspectInput(BaseModel):
    order_item_id: int
    good_quantity: int = Field(..., ge=0, le=99)
    note: str | None = Field(default=None, max_length=400)


class ReturnItemOut(BaseModel):
    id: int
    order_item_id: int
    product_name_snapshot: str = ""
    variant_name_snapshot: str = ""
    sku_snapshot: str = ""
    quantity: int
    good_quantity: int
    damaged_quantity: int
    remaining_quantity: int = 0
    item_condition: str | None = None
    inspection_note: str | None = None
    refund_amount: int = 0


class ReturnRequestOut(BaseModel):
    instructions: str | None = None
    tracking: str | None = None
    received_at: UtcDateTimeOpt = None
    id: int
    order_id: int
    order_code: str | None = None
    shop_name: str | None = None
    customer_id: int
    reason: str
    evidence_images: list[str]
    status: str
    refund_id: int | None = None
    refund_status: str | None = None
    refund_attempt_count: int = 0
    refund_last_error: str | None = None
    can_retry_refund: bool = False
    seller_response: str | None
    seller_responded_at: UtcDateTimeOpt
    admin_inspection_note: str | None
    item_condition: str | None
    restock_done_at: UtcDateTimeOpt
    refund_amount: int
    refunded_at: UtcDateTimeOpt
    is_legacy: bool = False
    items: list[ReturnItemOut] = Field(default_factory=list)
    created_at: UtcDateTime


class OrderOut(BaseModel):
    payout_eligible: bool
    payout_available_at: UtcDateTimeOpt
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
    voucher_code_snapshot: str | None = None
    voucher_discount: int = 0
    base_shipping_fee: int = 0
    vip_shipping_discount: int = 0
    shipping_fee: int
    platform_fee: int
    total_amount: int
    seller_payout_amount: int
    net_merchandise_amount: int = 0
    refunded_amount: int = 0
    refunded_merchandise_amount: int = 0
    refunded_shipping_amount: int = 0
    failed_refund_amount: int = 0
    remaining_merchandise_amount: int = 0
    customer_tier_snapshot: str = "new"
    source_type: str = "cart"
    shipping_address: dict[str, Any]
    note: str | None
    payment_expires_at: UtcDateTimeOpt = None
    cod_collected_at: UtcDateTimeOpt
    delivered_at: UtcDateTimeOpt
    cancelled_at: UtcDateTimeOpt
    cancel_reason: str | None
    is_legacy: bool = False
    created_at: UtcDateTime
    updated_at: UtcDateTime
    items: list[OrderItemOut]
    payment_events: list[PaymentEventOut] = Field(default_factory=list)
    payment_attempts: list[PaymentAttemptOut] = Field(default_factory=list)
    shipment: ShipmentSummaryOut | None = None
    shipment_events: list[ShipmentEventOut] = Field(default_factory=list)
    return_request: ReturnRequestOut | None = None
    return_requests: list[ReturnRequestOut] = Field(default_factory=list)
    refunds: list[RefundOut] = Field(default_factory=list)
    can_cancel: bool = False
    can_return: bool = False
    can_review: bool = False
    can_retry_payment: bool = False
    retry_block_reason: str | None = None


class CheckoutGroupOut(BaseModel):
    id: str
    customer_tier_snapshot: str
    payment_method: str
    total_subtotal: int
    total_voucher_discount: int
    total_shipping_fee: int
    total_vip_shipping_discount: int
    total_payable: int
    total_due: int = 0
    awaiting_reconciliation_amount: int = 0
    failed_order_ids: list[int] = Field(default_factory=list)
    failed_order_codes: list[str] = Field(default_factory=list)
    summary_status: str = "active"
    summary_message: str = ""
    status_counts: dict[str, int] = Field(default_factory=dict)
    can_retry_any: bool = False
    created_at: UtcDateTime
    orders: list[OrderOut]


class CancelOrderRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=300)


class SellerOrderActionRequest(BaseModel):
    tracking_code: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=300)


class SellerReceiveFailedReturnRequest(BaseModel):
    items: list[ReturnItemInspectInput] = Field(default_factory=list)
    note: str = Field(default="Gian hàng đã nhận và kiểm kiện chuyển hoàn", min_length=3, max_length=400)


class CreateReturnRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000)
    evidence_images: list[str] = Field(default_factory=list, max_length=5)
    items: list[ReturnItemInput] = Field(default_factory=list)


class SellerReturnResponseRequest(BaseModel):
    response: str = Field(..., min_length=3, max_length=1000)


class AdminReturnResolveRequest(BaseModel):
    action: Literal["approve_refund", "reject"]
    item_condition: Literal["good", "damaged"] | None = None
    inspection_note: str = Field(..., min_length=3, max_length=1000)
    items: list[ReturnItemInspectInput] = Field(default_factory=list)
    simulate_refund_failure: bool = False


class CreateReviewRequest(BaseModel):
    order_item_id: int
    rating: int = Field(..., ge=1, le=5)
    comment: str = Field(default="", max_length=1500)


class UpdateReviewRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: str = Field(default="", max_length=1500)


class SupportMessageOut(BaseModel):
    id: int
    ticket_id: int
    sender_id: int
    sender_name: str | None = None
    sender_role: str
    is_from_admin: bool = False
    body: str
    created_at: UtcDateTime


class SupportMessageCreateRequest(BaseModel):
    body: str = Field(..., min_length=2, max_length=2000)


class SupportTicketCreateRequest(BaseModel):
    order_id: int | None = None
    subject: str = Field(..., min_length=3, max_length=200)
    category: str = Field(default="order", max_length=60)
    message: str = Field(..., min_length=5, max_length=2000)


class SupportTicketResolveRequest(BaseModel):
    status: Literal["in_progress", "waiting_customer", "resolved"]
    admin_reply: str = Field(..., min_length=3, max_length=2000)


class SupportTicketOut(BaseModel):
    id: int
    user_id: int
    user_name: str | None = None
    order_id: int | None
    order_code: str | None = None
    subject: str
    category: str
    message: str
    status: str
    admin_reply: str | None
    messages: list[SupportMessageOut] = Field(default_factory=list)
    created_at: UtcDateTime
    updated_at: UtcDateTime


class AdminModerationRequest(BaseModel):
    action: Literal["approve", "reject", "suspend", "restore"]
    reason: str | None = Field(default=None, max_length=500)


class AdminReconcilePaymentRequest(BaseModel):
    outcome: Literal["paid", "failed"]
    note: str = Field(..., min_length=3, max_length=300)


class AdminShipmentSimulateRequest(BaseModel):
    outcome: Literal["delivered", "delivery_failed", "redeliver", "return_to_sender"]
    note: str | None = Field(default=None, max_length=300)


class AdminPayoutRequest(BaseModel):
    note: str | None = Field(default="Quyết toán định kỳ cho gian hàng", max_length=300)


class RefundRetryRequest(BaseModel):
    simulate_failure: bool = False
    note: str | None = Field(default=None, max_length=300)
