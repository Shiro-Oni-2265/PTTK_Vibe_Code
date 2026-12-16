"""Pure-Python Cart, CartItem, Order, and OrderItem domain behavior."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.business.domain.customer import DomainRuleError


RETURN_WINDOW_DAYS = 7
OPEN_RETURN_STATUSES: tuple[str, ...] = (
    "requested",
    "seller_responded",
    "authorized",
    "shipped",
    "received",
)
APPROVED_OR_REFUNDED_RETURN_STATUSES: tuple[str, ...] = ("approved", "refunded")
COMMITTED_RETURN_STATUSES: tuple[str, ...] = OPEN_RETURN_STATUSES + APPROVED_OR_REFUNDED_RETURN_STATUSES
REFUNDED_RETURN_STATUSES: tuple[str, ...] = ("refunded",)


@dataclass
class CartItem:
    """Cart line entity representing a buyer's chosen variant, quantity, and price snapshot."""

    id: int
    user_id: int
    variant_id: int
    product_id: int
    shop_id: int
    sku: str
    product_name: str
    variant_name: str
    quantity: int
    selected: bool
    added_price: int
    current_price: int
    stock_available: int = 0
    is_available: bool = True
    unavailable_reason: str | None = None

    @property
    def line_total(self) -> int:
        return self.current_price * self.quantity

    @property
    def price_changed(self) -> bool:
        return self.added_price != self.current_price

    def matches_snapshot(self, purchased: tuple[int, int, int]) -> bool:
        """Compare (variant_id, quantity, unit_price) so modified cart lines are preserved."""
        variant_id, qty, unit_price = purchased
        return (
            self.variant_id == variant_id
            and self.quantity == qty
            and self.current_price == unit_price
        )


@dataclass
class Cart:
    """Persistent cart aggregate managing line merging, shop selection, and cleanup."""

    user_id: int
    items: list[CartItem] = field(default_factory=list)

    def add_or_merge(self, *, variant_id: int, product_id: int, shop_id: int, sku: str, product_name: str,
                     variant_name: str, quantity: int, current_price: int, stock_available: int) -> CartItem:
        if quantity < 1:
            raise DomainRuleError("Số lượng phải lớn hơn hoặc bằng 1.", status_code=422)
        for item in self.items:
            if item.variant_id == variant_id:
                new_qty = item.quantity + quantity
                if new_qty > 99:
                    raise DomainRuleError("Mỗi phân loại trong giỏ chỉ được chọn tối đa 99 sản phẩm.", status_code=422)
                if new_qty > stock_available:
                    raise DomainRuleError(
                        f"Số lượng vượt quá tồn kho hiện tại ({stock_available}).",
                        code="INSUFFICIENT_STOCK",
                        status_code=409,
                    )
                item.quantity = new_qty
                item.added_price = current_price
                item.current_price = current_price
                item.selected = True
                return item
        if quantity > 99:
            raise DomainRuleError("Mỗi phân loại trong giỏ chỉ được chọn tối đa 99 sản phẩm.", status_code=422)
        if quantity > stock_available:
            raise DomainRuleError(
                f"Số lượng vượt quá tồn kho hiện tại ({stock_available}).",
                code="INSUFFICIENT_STOCK",
                status_code=409,
            )
        new_item = CartItem(
            id=0,
            user_id=self.user_id,
            variant_id=variant_id,
            product_id=product_id,
            shop_id=shop_id,
            sku=sku,
            product_name=product_name,
            variant_name=variant_name,
            quantity=quantity,
            selected=True,
            added_price=current_price,
            current_price=current_price,
            stock_available=stock_available,
        )
        self.items.append(new_item)
        return new_item

    def update_quantity(self, item_id: int, quantity: int, stock_available: int) -> CartItem:
        if quantity < 1 or quantity > 99:
            raise DomainRuleError("Số lượng phải từ 1 đến 99.", status_code=422)
        if quantity > stock_available:
            raise DomainRuleError(
                f"Chỉ còn {stock_available} sản phẩm khả dụng.",
                code="INSUFFICIENT_STOCK",
                status_code=409,
            )
        for item in self.items:
            if item.id == item_id:
                item.quantity = quantity
                return item
        raise DomainRuleError("Không tìm thấy sản phẩm trong giỏ hàng.", code="NOT_FOUND", status_code=404)

    def select_shop(self, shop_id: int, selected: bool) -> list[CartItem]:
        changed = []
        for item in self.items:
            if item.shop_id == shop_id:
                item.selected = selected
                changed.append(item)
        return changed

    def confirm_prices(self, *, only_selected: bool = True) -> list[CartItem]:
        confirmed = []
        for item in self.items:
            if not only_selected or item.selected:
                item.added_price = item.current_price
                confirmed.append(item)
        return confirmed

    def selected_items(self) -> list[CartItem]:
        return [item for item in self.items if item.selected]

    def items_to_remove_after_payment(self, purchased_snapshots: list[tuple[int, int, int]]) -> list[int]:
        """Only delete cart items still matching their purchased checkout snapshot."""
        to_remove: list[int] = []
        remaining_snaps = list(purchased_snapshots)
        for item in self.items:
            if not item.selected:
                continue
            for idx, snap in enumerate(remaining_snaps):
                if item.matches_snapshot(snap):
                    to_remove.append(item.id)
                    remaining_snaps.pop(idx)
                    break
        return to_remove


@dataclass
class OrderItem:
    """Immutable snapshot of a purchased SKU line inside a shop Order."""

    id: int
    order_id: int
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
    returned_qty: int = 0

    def remaining_returnable_qty(self) -> int:
        return max(0, self.quantity - self.returned_qty)

    def unit_refund_amount_range(self, start_unit_index: int, count: int) -> int:
        """Exact VND refund across partial return batches so sum(batches) == net_line_total."""
        if count <= 0:
            return 0
        if start_unit_index < 0 or start_unit_index + count > self.quantity:
            raise DomainRuleError("Số lượng trả vượt quá số lượng đã mua.", code="RETURN_QTY_EXCEEDED", status_code=409)
        net_total = self.net_line_total if self.net_line_total > 0 or self.allocated_voucher_discount > 0 else self.line_total
        base_unit = net_total // self.quantity
        remainder = net_total % self.quantity
        total = 0
        for idx in range(start_unit_index, start_unit_index + count):
            total += base_unit + (1 if idx < remainder else 0)
        return total


@dataclass
class Order:
    """Shop order aggregate controlling snapshots, voucher allocation, and lifecycle transitions."""

    id: int
    order_code: str
    checkout_group_id: str
    customer_id: int
    shop_id: int
    order_status: str
    payment_method: str
    payment_status: str
    shipment_status: str
    settlement_status: str
    subtotal: int
    voucher_discount: int = 0
    base_shipping_fee: int = 0
    vip_shipping_discount: int = 0
    shipping_fee: int = 0
    platform_fee: int = 0
    total_amount: int = 0
    seller_payout_amount: int = 0
    inventory_consumed_at: datetime | None = None
    inventory_released_at: datetime | None = None
    delivered_at: datetime | None = None
    items: list[OrderItem] = field(default_factory=list)

    @staticmethod
    def allocate_voucher_across_items(subtotal: int, voucher_discount: int, line_totals: list[int]) -> list[int]:
        """Distribute integer voucher discount deterministically across lines."""
        if voucher_discount <= 0 or subtotal <= 0 or not line_totals:
            return [0 for _ in line_totals]
        capped = min(voucher_discount, subtotal)
        raw = [(lt * capped) // subtotal for lt in line_totals]
        allocated = [min(raw[i], line_totals[i]) for i in range(len(line_totals))]
        remainder = capped - sum(allocated)
        while remainder > 0:
            progressed = False
            for idx, lt in enumerate(line_totals):
                if remainder == 0:
                    break
                if allocated[idx] < lt:
                    allocated[idx] += 1
                    remainder -= 1
                    progressed = True
            if not progressed:
                break
        return allocated

    def can_customer_cancel(self) -> bool:
        return (
            self.order_status in ("pending_payment", "placed", "confirmed", "packing")
            and self.inventory_consumed_at is None
        )

    def can_seller_reject(self) -> bool:
        return (
            self.order_status in ("placed", "confirmed", "packing")
            and self.inventory_consumed_at is None
        )

    def assert_can_confirm(self) -> None:
        if self.order_status != "placed":
            raise DomainRuleError(
                "Chỉ có thể xác nhận đơn đang ở trạng thái chờ xác nhận.",
                code="INVALID_TRANSITION",
                status_code=409,
            )
        if self.payment_method == "online" and self.payment_status != "paid":
            raise DomainRuleError(
                "Đơn trực tuyến chưa thanh toán thành công, không thể xác nhận.",
                code="UNPAID_ONLINE",
                status_code=409,
            )

    def assert_can_pack(self) -> None:
        if self.order_status != "confirmed":
            raise DomainRuleError(
                "Cần xác nhận đơn trước khi chuẩn bị hàng.",
                code="INVALID_TRANSITION",
                status_code=409,
            )

    def assert_can_handover(self) -> None:
        if self.order_status != "packing":
            raise DomainRuleError(
                "Cần đóng gói đơn trước khi bàn giao vận chuyển.",
                code="INVALID_TRANSITION",
                status_code=409,
            )

    def assert_return_window_open(self, now: datetime) -> None:
        if self.order_status not in ("delivered",):
            raise DomainRuleError(
                "Chỉ có thể yêu cầu trả hàng sau khi đơn đã giao thành công.",
                code="INVALID_ORDER_STATE",
                status_code=409,
            )
        if self.settlement_status == "settled":
            raise DomainRuleError(
                "Đơn hàng đã được quyết toán, không thể mở yêu cầu trả hàng.",
                code="ALREADY_SETTLED",
                status_code=409,
            )
        if self.delivered_at is None or (now - self.delivered_at) > timedelta(days=RETURN_WINDOW_DAYS):
            raise DomainRuleError(
                "Đã quá thời hạn 7 ngày kể từ lúc giao hàng.",
                code="RETURN_WINDOW_EXPIRED",
                status_code=409,
            )


@dataclass
class CheckoutGroup:
    """Multi-shop checkout group aggregate tracking initial payable, remaining due, and retryable failed orders."""

    id: str
    customer_id: int
    customer_tier_snapshot: str = "new"
    payment_method: str = "cod"
    total_subtotal: int = 0
    total_voucher_discount: int = 0
    total_shipping_fee: int = 0
    total_vip_shipping_discount: int = 0
    total_payable: int = 0
    created_at: datetime | None = None
    orders: list[Order] = field(default_factory=list)

    def total_due(self) -> int:
        due = 0
        for o in self.orders:
            if o.order_status in ("cancelled", "returned"):
                continue
            if o.payment_status in ("paid", "partially_refunded", "refunded"):
                continue
            if o.payment_method == "cod" and o.payment_status == "unpaid":
                due += o.total_amount
            elif (
                o.payment_method == "online"
                and o.order_status == "pending_payment"
                and o.payment_status in ("failed", "unpaid")
            ):
                due += o.total_amount
        return due

    def awaiting_reconciliation_amount(self) -> int:
        return sum(
            o.total_amount
            for o in self.orders
            if o.order_status != "cancelled" and o.payment_status == "unknown"
        )

    def failed_orders(self) -> list[Order]:
        return [
            o
            for o in self.orders
            if o.payment_method == "online"
            and o.order_status == "pending_payment"
            and o.payment_status == "failed"
        ]
