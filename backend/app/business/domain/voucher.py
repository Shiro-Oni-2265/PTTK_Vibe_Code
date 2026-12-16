"""Pure-Python VoucherPolicy enforcing shop voucher windows, caps, and usage limits."""
from dataclasses import dataclass
from datetime import datetime

from app.business.domain.customer import DomainRuleError


@dataclass
class VoucherPolicy:
    id: int
    shop_id: int
    code: str
    discount_type: str  # percent | fixed
    discount_value: int
    min_order_amount: int
    max_discount_amount: int | None
    usage_limit_total: int
    used_count: int
    usage_limit_per_user: int
    starts_at: datetime
    ends_at: datetime
    is_active: bool

    def validate_definition(self) -> None:
        """Shared voucher configuration rules applied identically on create and update."""
        if self.ends_at <= self.starts_at:
            raise DomainRuleError(
                "Thời điểm kết thúc voucher phải lớn hơn thời điểm bắt đầu.",
                code="INVALID_VOUCHER_WINDOW",
                status_code=422,
            )
        if self.discount_type not in ("percent", "fixed"):
            raise DomainRuleError("Loại giảm giá voucher không hợp lệ.", code="INVALID_VOUCHER_TYPE", status_code=422)
        if self.discount_type == "percent":
            if not (1 <= self.discount_value <= 90):
                raise DomainRuleError(
                    "Voucher giảm theo phần trăm phải từ 1% đến 90%.",
                    code="INVALID_VOUCHER_VALUE",
                    status_code=422,
                )
        else:
            if self.discount_value < 1000:
                raise DomainRuleError(
                    "Voucher giảm số tiền cố định tối thiểu là 1.000đ.",
                    code="INVALID_VOUCHER_VALUE",
                    status_code=422,
                )
        if self.min_order_amount < 0:
            raise DomainRuleError("Giá trị đơn tối thiểu không được âm.", code="INVALID_MIN_ORDER", status_code=422)
        if self.max_discount_amount is not None and self.max_discount_amount < 1000:
            raise DomainRuleError("Mức giảm tối đa phải từ 1.000đ trở lên.", code="INVALID_MAX_DISCOUNT", status_code=422)
        if self.usage_limit_total < 1 or self.usage_limit_per_user < 1:
            raise DomainRuleError("Giới hạn lượt sử dụng phải lớn hơn hoặc bằng 1.", code="INVALID_VOUCHER_LIMIT", status_code=422)
        if self.usage_limit_per_user > self.usage_limit_total:
            raise DomainRuleError(
                "Giới hạn lượt mỗi khách không được lớn hơn tổng lượt chương trình.",
                code="INVALID_VOUCHER_LIMIT",
                status_code=422,
            )
        if self.usage_limit_total < self.used_count:
            raise DomainRuleError(
                "Giới hạn tổng lượt không thể nhỏ hơn số lượt đang sử dụng.",
                code="INVALID_VOUCHER_LIMIT",
                status_code=422,
            )

    def calculate_discount(self, *, shop_subtotal: int, user_used_count: int, now: datetime) -> int:
        if shop_subtotal <= 0:
            raise DomainRuleError("Không thể áp dụng voucher cho đơn 0 đồng.", code="VOUCHER_INVALID", status_code=409)
        if not self.is_active:
            raise DomainRuleError(f"Voucher '{self.code}' đã ngừng hoạt động.", code="VOUCHER_INACTIVE", status_code=409)
        if now < self.starts_at:
            raise DomainRuleError(f"Voucher '{self.code}' chưa đến thời gian áp dụng.", code="VOUCHER_NOT_STARTED", status_code=409)
        if now > self.ends_at:
            raise DomainRuleError(f"Voucher '{self.code}' đã hết hạn sử dụng.", code="VOUCHER_EXPIRED", status_code=409)
        if shop_subtotal < self.min_order_amount:
            raise DomainRuleError(
                f"Đơn hàng tối thiểu {self.min_order_amount:,}đ để dùng mã '{self.code}'.".replace(",", "."),
                code="VOUCHER_MIN_ORDER",
                status_code=409,
            )
        if self.used_count >= self.usage_limit_total:
            raise DomainRuleError(f"Voucher '{self.code}' đã hết lượt sử dụng.", code="VOUCHER_EXHAUSTED", status_code=409)
        if user_used_count >= self.usage_limit_per_user:
            raise DomainRuleError(
                f"Bạn đã sử dụng hết lượt cho phép của voucher '{self.code}'.",
                code="VOUCHER_USER_LIMIT",
                status_code=409,
            )

        if self.discount_type == "percent":
            disc = (shop_subtotal * self.discount_value) // 100
            if self.max_discount_amount is not None:
                disc = min(disc, self.max_discount_amount)
        else:
            disc = self.discount_value
            if self.max_discount_amount is not None:
                disc = min(disc, self.max_discount_amount)
        return max(0, min(disc, shop_subtotal))


@dataclass
class VoucherUsage:
    """Per-order voucher usage lifecycle (reserved -> used/released, used -> released, released -> reserved on retry)."""

    id: int | None
    voucher_id: int
    user_id: int
    order_id: int
    status: str = "reserved"
    discount_amount: int = 0
    created_at: datetime | None = None
    consumed_at: datetime | None = None
    released_at: datetime | None = None

    def consume(self, at: datetime) -> None:
        if self.status == "used":
            raise DomainRuleError(
                "Lượt sử dụng voucher này đã được ghi nhận trước đó.",
                code="VOUCHER_ALREADY_CONSUMED",
                status_code=409,
            )
        if self.status != "reserved":
            raise DomainRuleError(
                "Chỉ có thể tiêu thụ lượt voucher đang ở trạng thái tạm giữ (reserved).",
                code="INVALID_VOUCHER_USAGE_STATE",
                status_code=409,
            )
        if not isinstance(at, datetime):
            raise DomainRuleError("Thời điểm tiêu thụ voucher không hợp lệ.", code="INVALID_TIMESTAMP", status_code=422)
        self.status = "used"
        self.consumed_at = at
        self.released_at = None

    def release(self, at: datetime) -> None:
        if self.status == "released":
            raise DomainRuleError(
                "Lượt sử dụng voucher này đã được hoàn lại trước đó.",
                code="VOUCHER_ALREADY_RELEASED",
                status_code=409,
            )
        if self.status not in ("reserved", "used"):
            raise DomainRuleError(
                "Trạng thái lượt sử dụng voucher không hợp lệ để hoàn lượt.",
                code="INVALID_VOUCHER_USAGE_STATE",
                status_code=409,
            )
        if not isinstance(at, datetime):
            raise DomainRuleError("Thời điểm hoàn lượt voucher không hợp lệ.", code="INVALID_TIMESTAMP", status_code=422)
        self.status = "released"
        self.released_at = at

    def re_reserve(self) -> None:
        if self.status == "reserved":
            return
        if self.status != "released":
            raise DomainRuleError(
                "Chỉ có thể giữ lại lượt voucher đã giải phóng khi thanh toán lại.",
                code="INVALID_VOUCHER_USAGE_STATE",
                status_code=409,
            )
        self.status = "reserved"
        self.released_at = None
