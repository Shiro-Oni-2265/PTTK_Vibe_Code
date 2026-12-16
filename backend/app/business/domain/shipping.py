"""Pure-Python Shipping and ShipmentEvent domain entities governing parcel milestones and redelivery."""
from dataclasses import dataclass, field
from datetime import datetime

from app.business.domain.customer import DomainRuleError


@dataclass
class ShipmentEvent:
    """Single shipment timeline milestone supporting exact status matching."""

    status: str
    description: str
    tracking_code: str | None = None
    actor_id: int | None = None
    created_at: datetime | None = None
    id: int | None = None

    def matches_status(self, status: str) -> bool:
        target = (status or "").strip().lower()
        return bool(target) and (self.status or "").strip().lower() == target


# Backward-compatible alias
ShipmentEventModel = ShipmentEvent


@dataclass
class Shipping:
    """Single shipment profile per shop order, managing delivery, redelivery, and return-to-sender."""

    id: int | None
    order_id: int
    tracking_code: str | None = None
    carrier: str = "Băng Express"
    status: str = "not_created"
    delivery_attempts: int = 0
    handover_at: datetime | None = None
    delivered_at: datetime | None = None
    return_received_at: datetime | None = None
    events: list[ShipmentEvent] = field(default_factory=list)

    def _record(self, status: str, description: str, actor_id: int | None, now: datetime) -> None:
        self.status = status
        self.events.append(
            ShipmentEvent(
                status=status,
                description=description,
                tracking_code=self.tracking_code,
                actor_id=actor_id,
                created_at=now,
            )
        )

    def find_events_by_status(self, status: str) -> list[ShipmentEvent]:
        return [ev for ev in self.events if ev.matches_status(status)]

    def has_milestone(self, status: str) -> bool:
        return any(ev.matches_status(status) for ev in self.events)

    def failed_delivery_count(self) -> int:
        return sum(1 for ev in self.events if ev.matches_status("delivery_failed"))

    def was_redelivered(self) -> bool:
        saw_failed = False
        for ev in self.events:
            if ev.matches_status("delivery_failed"):
                saw_failed = True
            elif saw_failed and (ev.matches_status("in_transit") or ev.matches_status("delivered")):
                return True
        return False

    def mark_ready(self, actor_id: int | None, description: str, now: datetime) -> None:
        self._record("ready_to_ship", description, actor_id, now)

    def set_packing_tracking(self, tracking_code: str | None, actor_id: int | None, now: datetime) -> None:
        if tracking_code and tracking_code.strip():
            self.tracking_code = tracking_code.strip().upper()
        self._record("ready_to_ship", "Gian hàng đang đóng gói sản phẩm", actor_id, now)

    def handover(self, order_code: str, tracking_code: str | None, actor_id: int | None, now: datetime) -> None:
        if self.status not in ("ready_to_ship", "not_created"):
            raise DomainRuleError("Trạng thái vận chuyển chưa sẵn sàng bàn giao.", code="INVALID_SHIPMENT_STATE", status_code=409)
        if tracking_code and tracking_code.strip():
            self.tracking_code = tracking_code.strip().upper()
        elif not self.tracking_code:
            self.tracking_code = f"BMX-{order_code[-6:]}"
        self.handover_at = now
        self._record("in_transit", f"Đã bàn giao kiện hàng ({self.tracking_code})", actor_id, now)

    def mark_delivered(self, actor_id: int | None, note: str | None, now: datetime) -> None:
        if self.status != "in_transit":
            raise DomainRuleError(
                "Chỉ cập nhật giao thành công cho kiện đang vận chuyển (in_transit).",
                code="INVALID_SHIPMENT_STATE",
                status_code=409,
            )
        self.delivery_attempts += 1
        self.delivered_at = now
        self._record("delivered", note or "Giao hàng thành công đến người nhận", actor_id, now)

    def mark_delivery_failed(self, actor_id: int | None, note: str | None, now: datetime) -> None:
        if self.status != "in_transit":
            raise DomainRuleError(
                "Chỉ ghi nhận giao thất bại cho kiện đang vận chuyển.",
                code="INVALID_SHIPMENT_STATE",
                status_code=409,
            )
        self.delivery_attempts += 1
        self._record("delivery_failed", note or "Giao hàng thất bại — chờ quyết định giao lại hoặc chuyển hoàn", actor_id, now)

    def schedule_redelivery(self, actor_id: int | None, note: str | None, now: datetime) -> None:
        if self.status != "delivery_failed":
            raise DomainRuleError(
                "Chỉ có thể cho giao lại khi kiện đang ở trạng thái giao thất bại.",
                code="INVALID_SHIPMENT_STATE",
                status_code=409,
            )
        self._record("in_transit", note or "Đơn vị vận chuyển đang tiến hành giao lại", actor_id, now)

    def start_return_to_sender(self, actor_id: int | None, note: str | None, now: datetime) -> None:
        if self.status != "delivery_failed":
            raise DomainRuleError(
                "Chỉ chuyển hoàn kiện hàng từ trạng thái giao thất bại.",
                code="INVALID_SHIPMENT_STATE",
                status_code=409,
            )
        self._record("returning_to_seller", note or "Đang chuyển hoàn kiện hàng về cho gian hàng", actor_id, now)

    def confirm_return_received(
        self,
        expected_quantities: dict[int, int],
        good_quantities: dict[int, int],
        actor_id: int | None,
        note: str | None,
        now: datetime,
    ) -> dict[int, int]:
        if self.status != "returning_to_seller":
            raise DomainRuleError(
                "Kiện hàng phải ở trạng thái đang chuyển hoàn mới có thể xác nhận nhận lại.",
                code="INVALID_SHIPMENT_STATE",
                status_code=409,
            )
        validated: dict[int, int] = {}
        for item_id, qty in expected_quantities.items():
            g = int(good_quantities.get(item_id, 0))
            if g < 0 or g > qty:
                raise DomainRuleError(
                    f"Số lượng đạt kiểm nhập lại cho dòng #{item_id} phải từ 0 đến {qty}.",
                    code="INVALID_INSPECTION_QTY",
                    status_code=422,
                )
            validated[item_id] = g
        self.return_received_at = now
        self._record(
            "returned_to_seller",
            note or "Gian hàng đã nhận và kiểm kiện chuyển hoàn",
            actor_id,
            now,
        )
        return validated
