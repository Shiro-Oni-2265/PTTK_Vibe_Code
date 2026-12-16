"""Pure-Python ReturnItem and ReturnRequest domain entities encapsulating multi-batch return lifecycle."""
from dataclasses import dataclass, field
from datetime import datetime

from app.business.domain.cart_order import OrderItem
from app.business.domain.users import DomainRuleError


@dataclass
class ReturnItem:
    """Line-level return record tracking requested, good, damaged, and uninspected quantities."""

    id: int | None
    order_item_id: int
    quantity: int
    good_quantity: int = 0
    damaged_quantity: int = 0
    item_condition: str | None = None
    inspection_note: str | None = None
    refund_amount: int = 0

    def remaining_quantity(self) -> int:
        return self.quantity - self.good_quantity - self.damaged_quantity

    def inspect(self, good_quantity: int) -> None:
        if self.item_condition is not None and self.remaining_quantity() == 0:
            raise DomainRuleError(
                "Dòng hàng trả này đã được kiểm tra trước đó, không thể kiểm hàng trùng.",
                code="ALREADY_INSPECTED",
                status_code=409,
            )
        if isinstance(good_quantity, bool) or not isinstance(good_quantity, int):
            raise DomainRuleError("Số lượng đạt chuẩn phải là số nguyên.", code="INVALID_GOOD_QUANTITY", status_code=422)
        if good_quantity < 0 or good_quantity > self.quantity:
            raise DomainRuleError(
                f"Số lượng đạt chuẩn phải nằm trong khoảng từ 0 đến {self.quantity}.",
                code="INVALID_GOOD_QUANTITY",
                status_code=422,
            )
        self.good_quantity = good_quantity
        self.damaged_quantity = self.quantity - good_quantity
        if self.damaged_quantity == 0:
            self.item_condition = "good"
        elif self.good_quantity == 0:
            self.item_condition = "damaged"
        else:
            self.item_condition = "mixed"


@dataclass
class ReturnRequest:
    """Return request aggregate governing authorization, shipping, receiving, inspection, and refund calculation."""

    id: int | None
    order_id: int
    customer_id: int
    reason: str
    status: str = "requested"
    instructions: str | None = None
    tracking: str | None = None
    received_at: datetime | None = None
    seller_response: str | None = None
    seller_responded_at: datetime | None = None
    admin_inspection_note: str | None = None
    item_condition: str | None = None
    restock_done_at: datetime | None = None
    refund_amount: int = 0
    refunded_at: datetime | None = None
    items: list[ReturnItem] = field(default_factory=list)
    order_items_by_id: dict[int, OrderItem] = field(default_factory=dict)
    approved_offset_by_item: dict[int, int] = field(default_factory=dict)
    max_refundable_balance: int | None = None

    def respond(self, response: str, responded_at: datetime) -> None:
        if self.status not in ("requested", "seller_responded"):
            raise DomainRuleError("Yêu cầu trả hàng đã được xử lý xong.", code="RETURN_CLOSED", status_code=409)
        cleaned = (response or "").strip()
        if len(cleaned) < 3:
            raise DomainRuleError("Nội dung phản hồi cần ít nhất 3 ký tự.", code="INVALID_RESPONSE", status_code=422)
        self.seller_response = cleaned
        self.seller_responded_at = responded_at
        self.status = "seller_responded"

    def authorize(self, instructions: str) -> None:
        if self.status not in ("requested", "seller_responded"):
            raise DomainRuleError(
                "Trạng thái trả hàng hiện tại không cho phép cấp hướng dẫn gửi trả.",
                code="INVALID_RETURN_STATE",
                status_code=409,
            )
        cleaned = (instructions or "").strip()
        if len(cleaned) < 3:
            raise DomainRuleError(
                "Cần nhập hướng dẫn gửi hàng trả (tối thiểu 3 ký tự).",
                code="INVALID_RETURN_INSTRUCTIONS",
                status_code=422,
            )
        self.instructions = cleaned
        self.status = "authorized"

    def ship(self, tracking: str) -> None:
        if self.status != "authorized":
            raise DomainRuleError(
                "Chỉ có thể cập nhật vận đơn sau khi gian hàng đã hướng dẫn nhận lại.",
                code="INVALID_RETURN_STATE",
                status_code=409,
            )
        cleaned = (tracking or "").strip()
        if len(cleaned) < 3:
            raise DomainRuleError(
                "Cần nhập mã vận đơn gửi trả hợp lệ (tối thiểu 3 ký tự).",
                code="INVALID_RETURN_TRACKING",
                status_code=422,
            )
        self.tracking = cleaned
        self.status = "shipped"

    def receive(self, received_at: datetime) -> None:
        if self.status != "shipped":
            raise DomainRuleError(
                "Chỉ xác nhận nhận hàng trả khi khách đã gửi kiện hàng (shipped).",
                code="INVALID_RETURN_STATE",
                status_code=409,
            )
        if not isinstance(received_at, datetime):
            raise DomainRuleError("Thời điểm nhận hàng không hợp lệ.", code="INVALID_RECEIVED_AT", status_code=422)
        self.received_at = received_at
        self.status = "received"

    def calculate_refund(self) -> int:
        if not self.items:
            raise DomainRuleError("Yêu cầu trả hàng phải có ít nhất một dòng sản phẩm.", code="EMPTY_RETURN_ITEMS", status_code=422)
        total = 0
        for ri in self.items:
            oi = self.order_items_by_id.get(ri.order_item_id)
            if oi is not None:
                offset = int(self.approved_offset_by_item.get(ri.order_item_id, 0))
                line_refund = oi.unit_refund_amount_range(offset, ri.quantity)
                ri.refund_amount = line_refund
            total += int(ri.refund_amount)
        if total < 0:
            raise DomainRuleError("Số tiền hoàn không được âm.", code="INVALID_REFUND_AMOUNT", status_code=422)
        if self.max_refundable_balance is not None and total > self.max_refundable_balance:
            raise DomainRuleError(
                "Tổng tiền hoàn vượt quá số dư tiền hàng còn lại có thể hoàn của đơn.",
                code="REFUND_EXCEEDS_BALANCE",
                status_code=409,
            )
        self.refund_amount = total
        return total

    def summarize_inspected_condition(self) -> str:
        if any(ri.remaining_quantity() != 0 for ri in self.items):
            raise DomainRuleError(
                "Vẫn còn sản phẩm trả chưa hoàn tất kiểm hàng.",
                code="INCOMPLETE_INSPECTION",
                status_code=422,
            )
        total_good = sum(ri.good_quantity for ri in self.items)
        total_damaged = sum(ri.damaged_quantity for ri in self.items)
        self.item_condition = "good" if total_damaged == 0 else ("damaged" if total_good == 0 else "mixed")
        return self.item_condition
