"""Pure-Python Settlement domain entity encapsulating 5% platform fee and payout settlement."""
from dataclasses import dataclass
from datetime import datetime

from app.business.domain.users import DomainRuleError


DEFAULT_PLATFORM_FEE_PERCENT = 5


@dataclass
class Settlement:
    """Seller payout settlement computing net revenue, floored 5% platform fee, and one-time settlement."""

    id: int | None
    order_id: int
    shop_id: int
    subtotal: int = 0
    voucher_discount: int = 0
    succeeded_merchandise_refund: int = 0
    gross_amount: int = 0
    platform_fee: int = 0
    net_payout_amount: int = 0
    status: str = "pending"
    settled_by: int | None = None
    note: str | None = None
    settled_at: datetime | None = None
    fee_percent: int = DEFAULT_PLATFORM_FEE_PERCENT

    def net_payout(self) -> int:
        # Preserve historical finalized settlements loaded directly from persistence
        if self.status == "settled" and self.settled_at is not None and self.subtotal == 0 and self.gross_amount > 0:
            return self.net_payout_amount

        if self.subtotal > 0 or self.voucher_discount > 0 or self.succeeded_merchandise_refund > 0:
            net_revenue = max(0, self.subtotal - self.voucher_discount - self.succeeded_merchandise_refund)
        else:
            net_revenue = max(0, self.gross_amount)

        fee = (net_revenue * self.fee_percent) // 100
        payout = max(0, net_revenue - fee)
        if self.status != "settled":
            self.gross_amount = net_revenue
            self.platform_fee = fee
            self.net_payout_amount = payout
        return payout

    def settle(self, settled_at: datetime) -> None:
        if self.status == "settled" or self.settled_at is not None:
            raise DomainRuleError(
                "Đơn hàng này đã được quyết toán trước đó.",
                code="ALREADY_SETTLED",
                status_code=409,
            )
        if not isinstance(settled_at, datetime):
            raise DomainRuleError("Thời điểm quyết toán không hợp lệ.", code="INVALID_SETTLED_AT", status_code=422)
        payout = self.net_payout()
        if self.gross_amount <= 0:
            raise DomainRuleError(
                "Tiền hàng ròng bằng 0 sau khi hoàn trả, không thể quyết toán.",
                code="PAYOUT_NOT_ELIGIBLE",
                status_code=409,
            )
        self.net_payout_amount = payout
        self.status = "settled"
        self.settled_at = settled_at
