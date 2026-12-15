import json

from sqlalchemy.orm import Session

from app.business.dto.commerce import AdminReconcilePaymentRequest
from app.business.services.inventory_service import InventoryService
from app.business.services.order_service import build_order_out
from app.core.exceptions import ConflictError, NotFoundError
from app.core.time_utils import utc_now
from app.data.entities.commerce import PaymentEvent, ShipmentEvent
from app.data.entities.user import User
from app.data.repositories.commerce_repo import CommerceRepository


class PaymentService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.inventory = InventoryService(db)

    def collect_cod(self, admin: User, order_id: int):
        o = self.repo.get_order_by_id(order_id)
        if not o:
            raise NotFoundError("Không tìm thấy đơn hàng.")
        if o.payment_method != "cod":
            raise ConflictError("Đơn hàng này không dùng phương thức COD.", code="NOT_COD")
        if o.shipment_status != "delivered":
            raise ConflictError("Chỉ xác nhận thu tiền COD sau khi đơn đã giao thành công.", code="NOT_DELIVERED")
        if o.payment_status == "paid" and o.cod_collected_at is not None:
            return build_order_out(o)

        if o.payment_status != "unpaid" or o.order_status == "returned":
            raise ConflictError("Không thể ghi nhận COD cho đơn đã hoàn.", code="INVALID_COD_STATE")
        o.payment_status = "paid"
        o.cod_collected_at = utc_now()
        self.repo.add(
            PaymentEvent(
                order_id=o.id,
                method="cod",
                event_type="cod_collected",
                amount=o.total_amount,
                status="paid",
                note="Đơn vị vận chuyển đã đối soát thu hộ COD thành công",
                actor_id=admin.id,
            )
        )
        self.repo.add_audit(
            actor_id=admin.id,
            actor_role=admin.role,
            action="cod_collected",
            entity_type="order",
            entity_id=o.id,
        )
        self.db.commit()
        return build_order_out(self.repo.get_order_by_id(o.id))

    def reconcile_payment(self, admin: User, order_id: int, payload: AdminReconcilePaymentRequest):
        o = self.repo.get_order_by_id(order_id)
        if not o:
            raise NotFoundError("Không tìm thấy đơn hàng.")
        if o.payment_status != "unknown":
            raise ConflictError("Chỉ đối soát đơn có trạng thái thanh toán Unknown.", code="INVALID_PAYMENT_STATE")

        # A late payment must never reactivate a cancelled order or touch stock twice.
        if o.order_status == "cancelled":
            paid = payload.outcome == "paid"
            o.payment_status = "refunded" if paid else "failed"
            o.settlement_status = "blocked"
            self.repo.add(PaymentEvent(
                order_id=o.id, method="online", event_type=f"reconcile_{payload.outcome}",
                amount=o.total_amount, status=payload.outcome, note=payload.note, actor_id=admin.id,
            ))
            if paid:
                self.repo.add(PaymentEvent(
                    order_id=o.id, method="online", event_type="refund_completed",
                    amount=o.total_amount, status="refunded",
                    note="Hoàn khoản thanh toán đến sau khi đơn đã hủy", actor_id=admin.id,
                ))
        elif o.order_status != "pending_payment" or o.inventory_released_at or o.cancelled_at:
            raise ConflictError("Đơn không còn chờ thanh toán.", code="INVALID_PAYMENT_STATE")
        elif payload.outcome == "paid":
            o.payment_status = "paid"
            o.order_status = "placed"
            o.shipment_status = "ready_to_ship"
            self.repo.add(
                PaymentEvent(
                    order_id=o.id,
                    method="online",
                    event_type="reconcile_paid",
                    amount=o.total_amount,
                    status="paid",
                    note=f"Admin đối soát: {payload.note}",
                    actor_id=admin.id,
                )
            )
            self.repo.add(
                ShipmentEvent(
                    order_id=o.id,
                    status="ready_to_ship",
                    description="Đã đối soát thanh toán thành công, chờ gian hàng xác nhận",
                    actor_id=admin.id,
                )
            )
        else:
            o.payment_status = "failed"
            o.order_status = "cancelled"
            o.cancelled_at = utc_now()
            o.cancel_reason = f"Đối soát thanh toán thất bại: {payload.note}"
            o.cancelled_by = admin.id
            self.inventory.release_reserved_once(
                o, admin.id, f"Đối soát thanh toán thất bại đơn {o.order_code}"
            )
            self.repo.add(
                PaymentEvent(
                    order_id=o.id,
                    method="online",
                    event_type="reconcile_failed",
                    amount=o.total_amount,
                    status="failed",
                    note=f"Admin đối soát: {payload.note}",
                    actor_id=admin.id,
                )
            )

        self.repo.add_audit(
            actor_id=admin.id,
            actor_role=admin.role,
            action=f"payment_reconcile_{payload.outcome}",
            entity_type="order",
            entity_id=o.id,
            detail_json=json.dumps({"note": payload.note}, ensure_ascii=False),
        )
        self.db.commit()
        return build_order_out(self.repo.get_order_by_id(o.id))
