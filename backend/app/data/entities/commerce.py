from datetime import datetime
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.data.database import Base
from app.core.time_utils import utc_now


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (
        UniqueConstraint("user_id", "variant_id", name="uq_cart_user_variant"),
        CheckConstraint("quantity >= 1", name="ck_cart_qty_pos"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    variant_id: Mapped[int] = mapped_column(Integer, ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    selected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    added_price: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    variant: Mapped["ProductVariant"] = relationship("ProductVariant")


class Voucher(Base):
    __tablename__ = "vouchers"
    __table_args__ = (
        UniqueConstraint("shop_id", "code", name="uq_vouchers_shop_code"),
        CheckConstraint("discount_value > 0", name="ck_voucher_discount_pos"),
        CheckConstraint("used_count >= 0", name="ck_voucher_used_nonneg"),
        CheckConstraint("used_count <= usage_limit_total", name="ck_voucher_used_le_limit"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shop_id: Mapped[int] = mapped_column(Integer, ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    discount_type: Mapped[str] = mapped_column(String(20), nullable=False)  # percent | fixed
    discount_value: Mapped[int] = mapped_column(Integer, nullable=False)
    min_order_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_discount_amount: Mapped[int | None] = mapped_column(Integer, nullable=True)
    usage_limit_total: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    used_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    usage_limit_per_user: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    shop: Mapped["Shop"] = relationship("Shop")


class VoucherUsage(Base):
    __tablename__ = "voucher_usages"
    __table_args__ = (UniqueConstraint("order_id", name="uq_voucher_usage_order"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    voucher_id: Mapped[int] = mapped_column(Integer, ForeignKey("vouchers.id", ondelete="RESTRICT"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="reserved", index=True)  # reserved | used | released
    discount_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CheckoutGroup(Base):
    __tablename__ = "checkout_groups"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    customer_tier_snapshot: Mapped[str] = mapped_column(String(20), nullable=False, default="new")
    quote_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    payment_method: Mapped[str] = mapped_column(String(20), nullable=False, default="cod")
    total_subtotal: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_voucher_discount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_shipping_fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_vip_shipping_discount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_payable: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CheckoutIdempotency(Base):
    __tablename__ = "checkout_idempotency"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key", name="uq_checkout_idem_user_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    request_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    checkout_group_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    order_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    shop_id: Mapped[int] = mapped_column(Integer, ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False, index=True)
    checkout_group_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    order_status: Mapped[str] = mapped_column(String(30), nullable=False, default="placed", index=True)
    payment_method: Mapped[str] = mapped_column(String(20), nullable=False)  # cod | online
    payment_status: Mapped[str] = mapped_column(String(20), nullable=False, default="unpaid", index=True)
    shipment_status: Mapped[str] = mapped_column(String(30), nullable=False, default="not_created", index=True)
    settlement_status: Mapped[str] = mapped_column(String(30), nullable=False, default="not_eligible", index=True)

    # Financials (integer VND)
    subtotal: Mapped[int] = mapped_column(Integer, nullable=False)
    voucher_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("vouchers.id", ondelete="SET NULL"), nullable=True)
    voucher_code_snapshot: Mapped[str | None] = mapped_column(String(40), nullable=True)
    voucher_discount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    base_shipping_fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    vip_shipping_discount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    shipping_fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    platform_fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    seller_payout_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    customer_tier_snapshot: Mapped[str] = mapped_column(String(20), nullable=False, default="new")
    source_type: Mapped[str] = mapped_column(String(20), nullable=False, default="cart")

    shipping_address_snapshot_json: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Lifecycle & idempotency guards
    payment_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    inventory_consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    inventory_released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cod_collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    cancelled_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    customer: Mapped["User"] = relationship("User", foreign_keys=[customer_id])
    shop: Mapped["Shop"] = relationship("Shop")
    items: Mapped[list["OrderItem"]] = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    payment_record: Mapped["PaymentRecord | None"] = relationship("PaymentRecord", back_populates="order", uselist=False, cascade="all, delete-orphan")
    shipment_record: Mapped["ShipmentRecord | None"] = relationship("ShipmentRecord", back_populates="order", uselist=False, cascade="all, delete-orphan")
    payment_events: Mapped[list["PaymentEvent"]] = relationship(
        "PaymentEvent", back_populates="order", cascade="all, delete-orphan", order_by="PaymentEvent.created_at, PaymentEvent.id"
    )
    shipment_events: Mapped[list["ShipmentEvent"]] = relationship(
        "ShipmentEvent", back_populates="order", cascade="all, delete-orphan", order_by="ShipmentEvent.created_at, ShipmentEvent.id"
    )
    return_requests: Mapped[list["ReturnRequest"]] = relationship(
        "ReturnRequest", back_populates="order", order_by="ReturnRequest.created_at.desc(), ReturnRequest.id.desc()"
    )
    refunds: Mapped[list["Refund"]] = relationship("Refund", back_populates="order", order_by="Refund.created_at, Refund.id")
    settlement: Mapped["Settlement | None"] = relationship("Settlement", back_populates="order", uselist=False)
    voucher_usage: Mapped["VoucherUsage | None"] = relationship("VoucherUsage", uselist=False)

    @property
    def return_request(self) -> "ReturnRequest | None":
        for rr in self.return_requests:
            if rr.status not in ("approved", "refunded", "rejected"):
                return rr
        for rr in self.return_requests:
            if rr.status == "approved":
                return rr
        return self.return_requests[0] if self.return_requests else None


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    variant_id: Mapped[int] = mapped_column(Integer, ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False)

    product_name_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    variant_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    sku_snapshot: Mapped[str] = mapped_column(String(80), nullable=False)
    image_url_snapshot: Mapped[str | None] = mapped_column(String(512), nullable=True)
    unit_price_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    line_total: Mapped[int] = mapped_column(Integer, nullable=False)
    allocated_voucher_discount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    net_line_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    order: Mapped["Order"] = relationship("Order", back_populates="items")
    review: Mapped["Review | None"] = relationship("Review", back_populates="order_item", uselist=False)
    return_items: Mapped[list["ReturnItem"]] = relationship("ReturnItem", back_populates="order_item")


class PaymentRecord(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), unique=True, nullable=False)
    method: Mapped[str] = mapped_column(String(20), nullable=False)  # cod | online
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="unpaid", index=True)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cod_collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    order: Mapped["Order"] = relationship("Order", back_populates="payment_record")
    attempts: Mapped[list["PaymentAttemptRecord"]] = relationship(
        "PaymentAttemptRecord", back_populates="payment", cascade="all, delete-orphan", order_by="PaymentAttemptRecord.attempt_number"
    )


class PaymentAttemptRecord(Base):
    __tablename__ = "payment_attempts"
    __table_args__ = (UniqueConstraint("payment_id", "attempt_number", name="uq_payment_attempt_num"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    payment_id: Mapped[int] = mapped_column(Integer, ForeignKey("payments.id", ondelete="CASCADE"), nullable=False, index=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    actor_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    is_legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    payment: Mapped["PaymentRecord"] = relationship("PaymentRecord", back_populates="attempts")


class Refund(Base):
    __tablename__ = "refunds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    payment_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("payments.id", ondelete="SET NULL"), nullable=True)
    return_request_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("return_requests.id", ondelete="SET NULL"), nullable=True)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    merchandise_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    shipping_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reason: Mapped[str] = mapped_column(String(400), nullable=False, default="")
    trigger_type: Mapped[str] = mapped_column(String(40), nullable=False, default="customer_return")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="succeeded", index=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    last_error: Mapped[str | None] = mapped_column(String(400), nullable=True)
    processed_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    order: Mapped["Order"] = relationship("Order", back_populates="refunds")


class ShipmentRecord(Base):
    __tablename__ = "shipments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), unique=True, nullable=False)
    tracking_code: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    carrier: Mapped[str] = mapped_column(String(80), nullable=False, default="Băng Express")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="not_created", index=True)
    delivery_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    handover_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    return_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    return_inspected_good_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    return_inspection_note: Mapped[str | None] = mapped_column(String(400), nullable=True)
    is_legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    order: Mapped["Order"] = relationship("Order", back_populates="shipment_record")


class PaymentEvent(Base):
    __tablename__ = "payment_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    actor_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    order: Mapped["Order"] = relationship("Order", back_populates="payment_events")


class ShipmentEvent(Base):
    __tablename__ = "shipment_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    shipment_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("shipments.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    tracking_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    actor_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    order: Mapped["Order"] = relationship("Order", back_populates="shipment_events")


class ReturnRequest(Base):
    __tablename__ = "return_requests"
    __table_args__ = (
        Index(
            "uq_return_requests_one_open_per_order",
            "order_id",
            unique=True,
            sqlite_where=text("status NOT IN ('approved', 'refunded', 'rejected')"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_images_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="requested", index=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    tracking: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    seller_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    seller_responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_inspection_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    item_condition: Mapped[str | None] = mapped_column(String(20), nullable=True)  # good | damaged | mixed
    restock_done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    refund_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    order: Mapped["Order"] = relationship("Order", back_populates="return_requests")
    items: Mapped[list["ReturnItem"]] = relationship(
        "ReturnItem", back_populates="return_request", cascade="all, delete-orphan", order_by="ReturnItem.id"
    )


class ReturnItem(Base):
    __tablename__ = "return_items"
    __table_args__ = (UniqueConstraint("return_request_id", "order_item_id", name="uq_return_item_line"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    return_request_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("return_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    good_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    damaged_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    item_condition: Mapped[str | None] = mapped_column(String(20), nullable=True)
    inspection_note: Mapped[str | None] = mapped_column(String(400), nullable=True)
    refund_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    return_request: Mapped["ReturnRequest"] = relationship("ReturnRequest", back_populates="items")
    order_item: Mapped["OrderItem"] = relationship("OrderItem", back_populates="return_items")


class Settlement(Base):
    __tablename__ = "settlements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="RESTRICT"), unique=True, nullable=False)
    shop_id: Mapped[int] = mapped_column(Integer, ForeignKey("shops.id", ondelete="RESTRICT"), nullable=False, index=True)
    gross_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    platform_fee: Mapped[int] = mapped_column(Integer, nullable=False)
    net_payout_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="settled")
    settled_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    settled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    order: Mapped["Order"] = relationship("Order", back_populates="settlement")
    shop: Mapped["Shop"] = relationship("Shop")


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (CheckConstraint("rating >= 1 AND rating <= 5", name="ck_review_rating_range"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_item_id: Mapped[int] = mapped_column(Integer, ForeignKey("order_items.id", ondelete="RESTRICT"), unique=True, nullable=False)
    order_id: Mapped[int] = mapped_column(Integer, ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(Integer, ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    order_item: Mapped["OrderItem"] = relationship("OrderItem", back_populates="review")
    customer: Mapped["User"] = relationship("User")


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    order_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False, default="order")
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)
    admin_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])
    order: Mapped["Order | None"] = relationship("Order")
    messages: Mapped[list["SupportMessage"]] = relationship(
        "SupportMessage", back_populates="ticket", cascade="all, delete-orphan", order_by="SupportMessage.created_at, SupportMessage.id"
    )


class SupportMessage(Base):
    __tablename__ = "support_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(Integer, ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    sender_role: Mapped[str] = mapped_column(String(20), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    ticket: Mapped["SupportTicket"] = relationship("SupportTicket", back_populates="messages")
    sender: Mapped["User"] = relationship("User")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(60), nullable=False)
    detail_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
