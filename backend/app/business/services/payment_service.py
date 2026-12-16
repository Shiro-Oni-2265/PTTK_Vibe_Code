import json
from sqlalchemy.orm import Session

from app.business.domain.customer import DomainRuleError
from app.business.domain.payment import RefundModel
from app.business.dto.commerce import AdminReconcilePaymentRequest, RefundOut, RefundRetryRequest
from app.business.mappers import CartOrderMapper, PaymentMapper
from app.business.services.inventory_service import InventoryService
from app.business.services.order_service import build_order_out, recompute_order_financial_and_return_state
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.time_utils import utc_now
from app.data.database import begin_write
from app.data.entities.commerce import PaymentAttemptRecord, PaymentEvent, PaymentRecord, Refund, ShipmentEvent, ShipmentRecord
from app.data.entities.user import User
from app.data.repositories.commerce_repo import CommerceRepository


def to_refund_out(rf: Refund) -> RefundOut:
    return RefundOut(
        id=rf.id,
        order_id=rf.order_id,
        order_code=rf.order.order_code if rf.order else None,
        return_request_id=rf.return_request_id,
        amount=rf.amount,
        merchandise_amount=rf.merchandise_amount,
        shipping_amount=rf.shipping_amount,
        reason=rf.reason,
        trigger_type=rf.trigger_type,
        status=rf.status,
        last_outcome=rf.status,
        attempt_count=rf.attempt_count,
        last_error=rf.last_error,
        can_retry=rf.status in ("failed", "pending"),
        processed_at=rf.processed_at,
        created_at=rf.created_at,
    )


class PaymentService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.inventory = InventoryService(db)

    def collect_cod(self, admin: User, order_id: int):
        begin_write(self.db, restart=True)
        try:
            o = self.repo.get_order_by_id(order_id)
            if not o:
                raise NotFoundError("Không tìm thấy đơn hàng.")
            pay_dom = PaymentMapper.to_domain(o)
            now = utc_now()
            try:
                changed = pay_dom.collect_after_delivery(o.shipment_status, o.order_status, now)
            except DomainRuleError as exc:
                raise ConflictError(exc.message, code=exc.code)

            if not changed:
                self.db.rollback()
                return build_order_out(o)

            o.payment_status = "paid"
            o.cod_collected_at = now
            pay_rec = o.payment_record
            if pay_rec is None:
                pay_rec = PaymentRecord(
                    order_id=o.id,
                    method="cod",
                    status="paid",
                    amount=o.total_amount,
                    paid_at=now,
                    cod_collected_at=now,
                )
                self.repo.add(pay_rec)
            else:
                pay_rec.status = "paid"
                pay_rec.paid_at = now
                pay_rec.cod_collected_at = now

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
        except Exception:
            self.db.rollback()
            raise

    def reconcile_payment(self, admin: User, order_id: int, payload: AdminReconcilePaymentRequest):
        begin_write(self.db, restart=True)
        try:
            o = self.repo.get_order_by_id(order_id)
            if not o:
                raise NotFoundError("Không tìm thấy đơn hàng.")
            if o.order_status != "cancelled" and (
                o.order_status != "pending_payment" or o.inventory_released_at or o.cancelled_at
            ):
                raise ConflictError("Đơn không còn chờ thanh toán.", code="INVALID_PAYMENT_STATE")

            now = utc_now()
            pay_dom = PaymentMapper.to_domain(o)
            try:
                refund_dom = pay_dom.reconcile(payload.outcome, o.order_status, now)
            except DomainRuleError as exc:
                raise ConflictError(exc.message, code=exc.code)

            pay_rec = o.payment_record
            if pay_rec is None:
                pay_rec = PaymentRecord(
                    order_id=o.id,
                    method="online",
                    status=pay_dom.status,
                    amount=o.total_amount,
                )
                self.repo.add(pay_rec)
                self.db.flush()
                o.payment_record = pay_rec
            pay_rec.status = pay_dom.status
            if pay_dom.paid_at:
                pay_rec.paid_at = pay_dom.paid_at

            next_attempt = max((a.attempt_number for a in pay_rec.attempts), default=0) + 1
            self.repo.add(
                PaymentAttemptRecord(
                    payment_id=pay_rec.id,
                    order_id=o.id,
                    attempt_number=next_attempt,
                    outcome=payload.outcome,
                    amount=o.total_amount,
                    actor_id=admin.id,
                    note=f"Đối soát Admin: {payload.note}",
                )
            )

            # A late payment must never reactivate a cancelled order or touch stock twice.
            last_attempt_ok = bool(getattr(pay_dom, "attempts", None)) and pay_dom.attempts[-1].is_successful()
            if o.order_status == "cancelled":
                paid = last_attempt_ok
                o.payment_status = "refunded" if paid else "failed"
                o.settlement_status = "blocked"
                self.repo.add(
                    PaymentEvent(
                        order_id=o.id,
                        method="online",
                        event_type=f"reconcile_{payload.outcome}",
                        amount=o.total_amount,
                        status=payload.outcome,
                        note=payload.note,
                        actor_id=admin.id,
                    )
                )
                if paid:
                    self.repo.add(
                        PaymentEvent(
                            order_id=o.id,
                            method="online",
                            event_type="refund_completed",
                            amount=o.total_amount,
                            status="refunded",
                            note="Hoàn khoản thanh toán đến sau khi đơn đã hủy",
                            actor_id=admin.id,
                        )
                    )
                    late_ref = Refund(
                        order_id=o.id,
                        payment_id=pay_rec.id,
                        amount=refund_dom.amount if refund_dom else o.total_amount,
                        merchandise_amount=max(0, o.subtotal - o.voucher_discount),
                        shipping_amount=o.shipping_fee,
                        reason=f"Tiền đến muộn sau khi đơn đã hủy: {payload.note}",
                        trigger_type="late_payment",
                        status="succeeded",
                        attempt_count=1,
                        processed_by=admin.id,
                        processed_at=now,
                    )
                    self.repo.add(late_ref)
                    self.db.flush()
                    self.repo.add_audit(
                        actor_id=admin.id,
                        actor_role=admin.role,
                        action="refund_created",
                        entity_type="refund",
                        entity_id=late_ref.id,
                        detail_json=json.dumps({"order_id": o.id, "trigger_type": "late_payment", "status": "succeeded"}),
                    )
            elif last_attempt_ok:
                o.payment_status = "paid"
                o.order_status = "placed"
                o.shipment_status = "ready_to_ship"
                if o.shipment_record is None:
                    self.repo.add(ShipmentRecord(order_id=o.id, status="ready_to_ship"))
                    self.db.flush()
                else:
                    o.shipment_record.status = "ready_to_ship"
                if o.source_type == "cart":
                    all_cart = self.repo.list_cart_items(o.customer_id)
                    domain_cart = CartOrderMapper.cart_to_domain(o.customer_id, all_cart)
                    purchased_snaps = [(it.variant_id, it.quantity, it.unit_price_snapshot) for it in o.items]
                    remove_ids = set(domain_cart.items_to_remove_after_payment(purchased_snaps))
                    for ci in all_cart:
                        if ci.id in remove_ids:
                            self.repo.delete_cart_item(ci)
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
                        shipment_id=o.shipment_record.id if o.shipment_record else None,
                        status="ready_to_ship",
                        description="Đã đối soát thanh toán thành công, chờ gian hàng xác nhận",
                        actor_id=admin.id,
                    )
                )
            else:
                o.payment_status = "failed"
                o.order_status = "cancelled"
                o.cancelled_at = now
                o.cancel_reason = f"Đối soát thanh toán thất bại: {payload.note}"
                o.cancelled_by = admin.id
                o.shipment_status = "cancelled"
                o.settlement_status = "blocked"
                if o.shipment_record:
                    o.shipment_record.status = "cancelled"
                self.inventory.release_reserved_once(
                    o, admin.id, f"Đối soát thanh toán thất bại đơn {o.order_code}"
                )
                self.inventory.release_voucher_once(o, now)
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
        except Exception:
            self.db.rollback()
            raise

    def retry_refund(self, admin: User, refund_id: int, payload: RefundRetryRequest) -> RefundOut:
        begin_write(self.db, restart=True)
        try:
            rf = self.repo.get_refund(refund_id)
            if not rf:
                raise NotFoundError("Không tìm thấy khoản hoàn tiền.")
            model = RefundModel(
                id=rf.id,
                order_id=rf.order_id,
                amount=rf.amount,
                merchandise_amount=rf.merchandise_amount,
                shipping_amount=rf.shipping_amount,
                trigger_type=rf.trigger_type,
                status=rf.status,
                attempt_count=rf.attempt_count,
                last_error=rf.last_error,
            )
            try:
                model.retry(fail=payload.simulate_failure)
            except DomainRuleError as exc:
                raise ConflictError(exc.message, code=exc.code)

            now = utc_now()
            rf.status = model.status
            rf.attempt_count = model.attempt_count
            rf.last_error = model.last_error
            rf.processed_by = admin.id
            if rf.status == "succeeded":
                rf.processed_at = now
                if rf.return_request_id:
                    rr = self.repo.get_return(rf.return_request_id)
                    if rr:
                        rr.status = "refunded"
                        rr.refunded_at = now
                # Flush before loading order so populate_existing sees updated Refund and ReturnRequest statuses
                self.db.flush()
                o = self.repo.get_order_by_id(rf.order_id)
                if o:
                    recompute_order_financial_and_return_state(o)
                    self.repo.add(
                        PaymentEvent(
                            order_id=o.id,
                            method=o.payment_method,
                            event_type="refund_completed",
                            amount=rf.amount,
                            status=o.payment_status,
                            note=payload.note or f"Hoàn tiền thành công ở lần thử #{rf.attempt_count}",
                            actor_id=admin.id,
                        )
                    )
            self.repo.add_audit(
                actor_id=admin.id,
                actor_role=admin.role,
                action="refund_retried",
                entity_type="refund",
                entity_id=rf.id,
                detail_json=json.dumps({"status": rf.status, "attempt_count": rf.attempt_count}),
            )
            self.db.commit()
            return to_refund_out(self.repo.get_refund(rf.id))
        except Exception:
            self.db.rollback()
            raise
