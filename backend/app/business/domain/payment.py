"""Pure-Python Payment hierarchy (Payment, PayCash, PayCredit), PaymentAttempt, and RefundModel."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.business.domain.customer import DomainRuleError


PAYMENT_RETRY_WINDOW_MINUTES = 15


@dataclass
class PaymentAttempt:
    """Single attempt record owned by PayCredit."""

    attempt_number: int
    outcome: str  # paid | failed | unknown
    amount: int
    actor_id: int | None = None
    note: str | None = None
    created_at: datetime | None = None

    def is_successful(self) -> bool:
        return (self.outcome or "").strip().lower() == "paid"


@dataclass
class PaymentEvent:
    """Financial timeline event evaluating whether the event represents a succeeded collection or refund."""

    id: int | None
    order_id: int
    method: str
    event_type: str
    amount: int
    status: str
    note: str | None = None
    actor_id: int | None = None
    created_at: datetime | None = None

    def is_successful(self) -> bool:
        ev = (self.event_type or "").strip().lower()
        st = (self.status or "").strip().lower()
        if not ev or ev == "init" or ev.endswith(("_failed", "_unknown")):
            return False
        if st in ("unpaid", "failed", "unknown", "pending"):
            return False
        if ev in ("cod_collected", "online_paid", "online_retry_paid", "reconcile_paid"):
            return st == "paid"
        if ev in ("refund_completed", "partial_refund_completed"):
            return st in ("refunded", "partially_refunded", "paid")
        return False


@dataclass
class RefundModel:
    """Refund tracking pending, succeeded, or failed reimbursement."""

    id: int | None
    order_id: int
    amount: int
    merchandise_amount: int
    shipping_amount: int
    trigger_type: str  # customer_return | cancel_before_delivery | failed_delivery_return | late_payment
    status: str = "pending"  # pending | succeeded | failed
    attempt_count: int = 1
    last_error: str | None = None

    def mark_succeeded(self) -> None:
        self.status = "succeeded"
        self.last_error = None

    def mark_failed(self, error: str) -> None:
        self.status = "failed"
        self.last_error = error

    def retry(self, *, fail: bool = False) -> None:
        if self.status == "succeeded":
            raise DomainRuleError("Khoản hoàn tiền này đã hoàn tất trước đó.", code="ALREADY_REFUNDED", status_code=409)
        self.attempt_count += 1
        if fail:
            self.mark_failed("Cổng thanh toán hoàn tiền mô phỏng gặp lỗi tạm thời")
        else:
            self.mark_succeeded()


@dataclass
class Payment:
    """Base payment class defining common polymorphic interface."""

    id: int | None
    order_id: int
    method: str = "cod"
    status: str = "unpaid"  # unpaid | paid | failed | unknown | refunded | partially_refunded
    amount: int = 0
    paid_at: datetime | None = None
    cod_collected_at: datetime | None = None

    def can_retry(
        self,
        now: datetime,
        order_created_at: datetime,
        order_status: str,
        *,
        expires_at: datetime | None = None,
    ) -> tuple[bool, str | None]:
        return False, "Phương thức thanh toán này không hỗ trợ thanh toán lại."

    def apply_attempt(self, outcome: str, amount: int, actor_id: int | None, note: str | None, now: datetime) -> PaymentAttempt:
        raise DomainRuleError("Không hỗ trợ ghi nhận lần thử cho phương thức này.", code="UNSUPPORTED_PAYMENT_OP", status_code=409)

    def collect_after_delivery(self, shipment_status: str, order_status: str, now: datetime) -> bool:
        raise DomainRuleError("Chỉ hỗ trợ thu hộ COD cho đơn giao nhận tiền mặt.", code="NOT_COD", status_code=409)

    def reconcile(self, outcome: str, order_status: str, now: datetime) -> RefundModel | None:
        raise DomainRuleError("Phương thức này không hỗ trợ đối soát giao dịch trực tuyến.", code="INVALID_PAYMENT_METHOD", status_code=409)


@dataclass
class PayCash(Payment):
    """Cash-on-delivery payment collected exactly once after successful delivery."""

    method: str = "cod"

    def collect_after_delivery(self, shipment_status: str, order_status: str, now: datetime) -> bool:
        if shipment_status != "delivered":
            raise DomainRuleError(
                "Chỉ xác nhận thu tiền COD sau khi đơn đã giao thành công.",
                code="NOT_DELIVERED",
                status_code=409,
            )
        if self.status == "paid" and self.cod_collected_at is not None:
            return False  # Idempotent: already collected once
        if self.status != "unpaid" or order_status == "returned":
            raise DomainRuleError(
                "Không thể ghi nhận COD cho đơn đã hoàn hoặc đã đối soát.",
                code="INVALID_COD_STATE",
                status_code=409,
            )
        self.status = "paid"
        self.paid_at = now
        self.cod_collected_at = now
        return True


@dataclass
class PayCredit(Payment):
    """Simulated card / online payment managing PaymentAttempts, retry window, and late reconciliation."""

    method: str = "online"
    attempts: list[PaymentAttempt] = field(default_factory=list)

    def can_retry(
        self,
        now: datetime,
        order_created_at: datetime,
        order_status: str,
        *,
        expires_at: datetime | None = None,
    ) -> tuple[bool, str | None]:
        if self.status == "unknown":
            return False, "Giao dịch đang ở trạng thái chưa rõ, vui lòng chờ Admin đối soát."
        if self.status in ("paid", "partially_refunded", "refunded"):
            return False, "Đơn hàng này đã được thanh toán."
        if order_status == "cancelled":
            return False, "Đơn hàng đã bị hủy hoặc hết hạn thanh toán."
        deadline = expires_at if expires_at is not None else (order_created_at + timedelta(minutes=PAYMENT_RETRY_WINDOW_MINUTES))
        if now > deadline:
            return False, "Đã quá thời hạn 15 phút để thanh toán lại đơn hàng này."
        if self.status != "failed":
            return False, "Chỉ có thể thử lại đối với giao dịch thanh toán thất bại."
        return True, None

    def apply_attempt(
        self,
        outcome: str,
        amount: int,
        actor_id: int | None,
        note: str | None,
        now: datetime,
    ) -> PaymentAttempt:
        if outcome not in ("paid", "failed", "unknown"):
            raise DomainRuleError("Kết quả thanh toán trực tuyến không hợp lệ.", code="INVALID_OUTCOME", status_code=422)
        next_no = max((a.attempt_number for a in self.attempts), default=0) + 1
        attempt = PaymentAttempt(
            attempt_number=next_no,
            outcome=outcome,
            amount=amount,
            actor_id=actor_id,
            note=note,
            created_at=now,
        )
        self.attempts.append(attempt)
        self.status = outcome
        if attempt.is_successful():
            self.paid_at = now
        return attempt

    def reconcile(self, outcome: str, order_status: str, now: datetime) -> RefundModel | None:
        if self.status != "unknown":
            raise DomainRuleError(
                "Chỉ đối soát đơn có trạng thái thanh toán Unknown.",
                code="INVALID_PAYMENT_STATE",
                status_code=409,
            )
        if outcome not in ("paid", "failed"):
            raise DomainRuleError("Kết quả đối soát phải là paid hoặc failed.", code="INVALID_OUTCOME", status_code=422)

        attempt = self.apply_attempt(outcome=outcome, amount=self.amount, actor_id=None, note="Đối soát thủ công", now=now)
        # Late payment after cancellation keeps order cancelled and creates a refund record
        if order_status == "cancelled":
            if attempt.is_successful():
                self.status = "refunded"
                return RefundModel(
                    id=None,
                    order_id=self.order_id,
                    amount=self.amount,
                    merchandise_amount=self.amount,
                    shipping_amount=0,
                    trigger_type="late_payment",
                    status="succeeded",
                )
            self.status = "failed"
            return None
        self.status = outcome
        if attempt.is_successful():
            self.paid_at = now
        return None
