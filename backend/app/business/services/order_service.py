import json
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.business.domain.cart_order import (
    APPROVED_OR_REFUNDED_RETURN_STATUSES,
    OPEN_RETURN_STATUSES,
    REFUNDED_RETURN_STATUSES,
)
from app.business.domain.customer import DomainRuleError
from app.business.domain.payment import PAYMENT_RETRY_WINDOW_MINUTES
from app.business.dto.commerce import (
    CancelOrderRequest,
    OrderItemOut,
    OrderOut,
    PaymentAttemptOut,
    PaymentEventOut,
    RefundOut,
    ReturnItemOut,
    ReturnRequestOut,
    SellerOrderActionRequest,
    SellerReceiveFailedReturnRequest,
    ShipmentEventOut,
    ShipmentSummaryOut,
)
from app.business.mappers import (
    CartOrderMapper,
    PaymentMapper,
    ReturnMapper,
    SettlementMapper,
    ShippingMapper,
    VoucherMapper,
)
from app.business.services.inventory_service import InventoryService
from app.business.services.settlement_service import PLATFORM_FEE_PERCENT, RETURN_WINDOW_DAYS, SettlementService
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.time_utils import ensure_utc, parse_vn_date_bounds, utc_now
from app.data.database import begin_write
from app.data.entities.catalog import InventoryAdjustment
from app.data.entities.commerce import (
    Order,
    PaymentEvent,
    Refund,
    ReturnRequest,
    ShipmentEvent,
    ShipmentRecord,
)
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository


def effective_payment_deadline(o: Order) -> datetime:
    created_deadline = ensure_utc(o.created_at) + timedelta(minutes=PAYMENT_RETRY_WINDOW_MINUTES)
    raw_exp = ensure_utc(getattr(o, "payment_expires_at", None))
    return min(raw_exp, created_deadline) if raw_exp is not None else created_deadline


def recompute_order_financial_and_return_state(o: Order) -> None:
    """Synchronize Order, PaymentRecord, fee/payout snapshots, and return state from actual Refund and ReturnRequest outcomes."""
    gross_net = max(0, int(o.subtotal or 0) - int(getattr(o, "voucher_discount", 0) or 0))
    refunds = list(getattr(o, "refunds", []) or [])
    returns = list(getattr(o, "return_requests", []) or [])

    if refunds:
        succeeded_merch = sum(int(rf.merchandise_amount or 0) for rf in refunds if rf.status == "succeeded")
        has_unsettled_refund = any(rf.status != "succeeded" for rf in refunds)
    else:
        succeeded_merch = sum(int(rr.refund_amount or 0) for rr in returns if rr.status == "refunded")
        has_unsettled_refund = False

    has_open_return = any(rr.status in OPEN_RETURN_STATUSES for rr in returns)
    refunded_qty_map: dict[int, int] = {}
    for rr in returns:
        if rr.status in REFUNDED_RETURN_STATUSES:
            for ri in getattr(rr, "items", []):
                refunded_qty_map[ri.order_item_id] = refunded_qty_map.get(ri.order_item_id, 0) + ri.quantity

    all_units_refunded = bool(o.items) and all(refunded_qty_map.get(it.id, 0) >= it.quantity for it in o.items)

    if o.order_status == "cancelled":
        if any(rf.status == "succeeded" for rf in refunds):
            o.payment_status = "refunded"
            if o.payment_record:
                o.payment_record.status = "refunded"
        return

    was_collected = (
        o.payment_status in ("paid", "partially_refunded", "refunded")
        or (o.payment_method == "cod" and o.cod_collected_at is not None)
        or (o.payment_record is not None and o.payment_record.paid_at is not None)
    )
    if was_collected:
        if succeeded_merch <= 0:
            o.payment_status = "paid"
        elif succeeded_merch < gross_net and not all_units_refunded:
            o.payment_status = "partially_refunded"
        else:
            o.payment_status = "refunded"
        if o.payment_record:
            o.payment_record.status = o.payment_status

    if all_units_refunded and o.payment_status == "refunded":
        o.order_status = "returned"
        if o.settlement_status != "settled":
            o.settlement_status = "blocked"
    elif has_open_return:
        o.order_status = "return_requested"
        if o.settlement_status != "settled":
            o.settlement_status = "blocked"
    elif o.order_status in ("delivered", "return_requested", "returned"):
        o.order_status = "delivered"
        if o.settlement_status != "settled":
            o.settlement_status = "blocked" if has_unsettled_refund else "pending_window"

    if o.settlement_status != "settled":
        rem_net = max(0, gross_net - succeeded_merch)
        fee = (rem_net * PLATFORM_FEE_PERCENT) // 100
        o.platform_fee = fee
        o.seller_payout_amount = max(0, rem_net - fee)


def build_return_out(rr: ReturnRequest) -> ReturnRequestOut:
    try:
        imgs = json.loads(rr.evidence_images_json) if rr.evidence_images_json else []
    except Exception:
        imgs = []
    linked_refund: Refund | None = None
    if rr.order and getattr(rr.order, "refunds", None):
        matches = [rf for rf in rr.order.refunds if rf.return_request_id == rr.id]
        if matches:
            linked_refund = matches[-1]
    refund_status = linked_refund.status if linked_refund else ("succeeded" if rr.status == "refunded" else None)
    return ReturnRequestOut(
        id=rr.id,
        order_id=rr.order_id,
        order_code=rr.order.order_code if rr.order else None,
        shop_name=rr.order.shop.name if (rr.order and rr.order.shop) else None,
        customer_id=rr.customer_id,
        reason=rr.reason,
        evidence_images=imgs,
        status=rr.status,
        refund_id=linked_refund.id if linked_refund else None,
        refund_status=refund_status,
        refund_attempt_count=linked_refund.attempt_count if linked_refund else (1 if rr.status == "refunded" else 0),
        refund_last_error=linked_refund.last_error if linked_refund else None,
        can_retry_refund=bool(linked_refund and linked_refund.status in ("failed", "pending")),
        instructions=rr.instructions,
        tracking=rr.tracking,
        received_at=getattr(rr, "received_at", None),
        seller_response=rr.seller_response,
        seller_responded_at=rr.seller_responded_at,
        admin_inspection_note=rr.admin_inspection_note,
        item_condition=rr.item_condition,
        restock_done_at=rr.restock_done_at,
        refund_amount=rr.refund_amount,
        refunded_at=rr.refunded_at,
        is_legacy=bool(getattr(rr, "is_legacy", False)),
        items=[
            ReturnItemOut(
                id=ri.id,
                order_item_id=ri.order_item_id,
                product_name_snapshot=ri.order_item.product_name_snapshot if ri.order_item else "",
                variant_name_snapshot=ri.order_item.variant_name_snapshot if ri.order_item else "",
                sku_snapshot=ri.order_item.sku_snapshot if ri.order_item else "",
                quantity=ri.quantity,
                good_quantity=ri.good_quantity,
                damaged_quantity=ri.damaged_quantity,
                remaining_quantity=ReturnMapper.item_to_domain(ri).remaining_quantity(),
                item_condition=ri.item_condition,
                inspection_note=ri.inspection_note,
                refund_amount=ri.refund_amount,
            )
            for ri in getattr(rr, "items", [])
        ],
        created_at=rr.created_at,
    )


def build_order_out(o: Order) -> OrderOut:
    try:
        addr = json.loads(o.shipping_address_snapshot_json)
    except Exception:
        addr = {}
    now = utc_now()

    returning_qty_map: dict[int, int] = {}
    approved_qty_map: dict[int, int] = {}
    returned_qty_map: dict[int, int] = {}
    refunded_qty_map: dict[int, int] = {}
    for rr in getattr(o, "return_requests", []):
        if rr.status == "rejected":
            continue
        for ri in getattr(rr, "items", []):
            returned_qty_map[ri.order_item_id] = returned_qty_map.get(ri.order_item_id, 0) + ri.quantity
            if rr.status in OPEN_RETURN_STATUSES:
                returning_qty_map[ri.order_item_id] = returning_qty_map.get(ri.order_item_id, 0) + ri.quantity
            if rr.status in APPROVED_OR_REFUNDED_RETURN_STATUSES:
                approved_qty_map[ri.order_item_id] = approved_qty_map.get(ri.order_item_id, 0) + ri.quantity
            if rr.status in REFUNDED_RETURN_STATUSES:
                refunded_qty_map[ri.order_item_id] = refunded_qty_map.get(ri.order_item_id, 0) + ri.quantity

    order_dom = CartOrderMapper.order_to_domain(o, returned_qty_by_item=returned_qty_map)
    payment_dom = PaymentMapper.to_domain(o)
    open_returns = [rr for rr in getattr(o, "return_requests", []) if rr.status in OPEN_RETURN_STATUSES]

    can_cancel = order_dom.can_customer_cancel()
    can_return = (
        o.order_status in ("delivered", "return_requested")
        and o.shipment_status == "delivered"
        and o.delivered_at is not None
        and (now - ensure_utc(o.delivered_at)) <= timedelta(days=RETURN_WINDOW_DAYS)
        and o.settlement_status != "settled"
        and not open_returns
        and any(it.quantity - returned_qty_map.get(it.id, 0) > 0 for it in o.items)
    )
    can_review = (
        o.order_status == "delivered"
        and not open_returns
        and any((it.quantity - approved_qty_map.get(it.id, 0)) > 0 and it.review is None for it in o.items)
    )
    effective_expires = effective_payment_deadline(o)
    can_retry_payment, retry_block_reason = payment_dom.can_retry(
        now,
        ensure_utc(o.created_at),
        o.order_status,
        expires_at=effective_expires,
    )
    available_at, block_reason = SettlementService.eligibility(o, now)

    payment_rec = getattr(o, "payment_record", None)
    attempts_out = [
        PaymentAttemptOut(
            id=a.id,
            attempt_number=a.attempt_number,
            outcome=a.outcome,
            is_successful=PaymentMapper.attempt_to_domain(a).is_successful(),
            amount=a.amount,
            note=a.note,
            created_at=a.created_at,
        )
        for a in (payment_rec.attempts if payment_rec else [])
    ]

    ship_dom = ShippingMapper.to_domain(o)
    ship_rec = getattr(o, "shipment_record", None)
    shipment_out = (
        ShipmentSummaryOut(
            id=ship_rec.id,
            tracking_code=ship_rec.tracking_code,
            carrier=ship_rec.carrier,
            status=ship_rec.status,
            delivery_attempts=ship_rec.delivery_attempts,
            failed_delivery_count=ship_dom.failed_delivery_count(),
            was_redelivered=ship_dom.was_redelivered(),
            handover_at=ship_rec.handover_at,
            delivered_at=ship_rec.delivered_at,
            return_received_at=ship_rec.return_received_at,
            return_inspected_good_qty=ship_rec.return_inspected_good_qty,
            return_inspection_note=ship_rec.return_inspection_note,
        )
        if ship_rec
        else None
    )

    returns_out = [build_return_out(rr) for rr in getattr(o, "return_requests", [])]
    active_return_out = returns_out[0] if returns_out else None
    for rr_out in returns_out:
        if rr_out.status in OPEN_RETURN_STATUSES:
            active_return_out = rr_out
            break
    else:
        for rr_out in returns_out:
            if rr_out.status == "approved":
                active_return_out = rr_out
                break

    raw_refunds = list(getattr(o, "refunds", []) or [])
    refunds_out = [
        RefundOut(
            id=rf.id,
            order_id=rf.order_id,
            order_code=o.order_code,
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
        for rf in raw_refunds
    ]

    gross_net_merch = max(0, o.subtotal - int(getattr(o, "voucher_discount", 0) or 0))
    refunded_amount = sum(int(rf.amount or 0) for rf in raw_refunds if rf.status == "succeeded")
    refunded_merch_amount = sum(int(rf.merchandise_amount or 0) for rf in raw_refunds if rf.status == "succeeded")
    refunded_ship_amount = sum(int(rf.shipping_amount or 0) for rf in raw_refunds if rf.status == "succeeded")
    failed_refund_amount = sum(int(rf.amount or 0) for rf in raw_refunds if rf.status in ("failed", "pending"))
    net_merch_amount = SettlementService.net_merchandise_amount(o)
    remaining_merch_amount = max(0, gross_net_merch - refunded_merch_amount)
    if o.settlement_status == "settled" and getattr(o, "settlement", None) is not None:
        settled_dom = SettlementMapper.to_domain(o.settlement)
        effective_seller_payout = settled_dom.net_payout()
        effective_platform_fee = settled_dom.platform_fee
    elif o.settlement_status == "settled":
        effective_platform_fee = o.platform_fee
        effective_seller_payout = o.seller_payout_amount
    else:
        cand_dom = SettlementMapper.from_order_candidate(o, succeeded_merch_refund=refunded_merch_amount)
        effective_seller_payout = cand_dom.net_payout()
        effective_platform_fee = cand_dom.platform_fee

    return OrderOut(
        payout_eligible=block_reason is None,
        payout_available_at=available_at,
        payout_block_reason=block_reason,
        id=o.id,
        order_code=o.order_code,
        checkout_group_id=o.checkout_group_id,
        customer_id=o.customer_id,
        customer_name=o.customer.full_name if o.customer else "",
        shop_id=o.shop_id,
        shop_slug=o.shop.slug if o.shop else "",
        shop_name=o.shop.name if o.shop else "",
        order_status=o.order_status,
        payment_method=o.payment_method,
        payment_status=o.payment_status,
        shipment_status=o.shipment_status,
        settlement_status=o.settlement_status,
        subtotal=o.subtotal,
        voucher_code_snapshot=getattr(o, "voucher_code_snapshot", None),
        voucher_discount=int(getattr(o, "voucher_discount", 0) or 0),
        base_shipping_fee=int(getattr(o, "base_shipping_fee", o.shipping_fee) or 0),
        vip_shipping_discount=int(getattr(o, "vip_shipping_discount", 0) or 0),
        shipping_fee=o.shipping_fee,
        platform_fee=effective_platform_fee,
        total_amount=o.total_amount,
        seller_payout_amount=effective_seller_payout,
        net_merchandise_amount=net_merch_amount,
        refunded_amount=refunded_amount,
        refunded_merchandise_amount=refunded_merch_amount,
        refunded_shipping_amount=refunded_ship_amount,
        failed_refund_amount=failed_refund_amount,
        remaining_merchandise_amount=remaining_merch_amount,
        customer_tier_snapshot=getattr(o, "customer_tier_snapshot", "new") or "new",
        source_type=getattr(o, "source_type", "cart") or "cart",
        shipping_address=addr,
        note=o.note,
        payment_expires_at=getattr(o, "payment_expires_at", None),
        cod_collected_at=o.cod_collected_at,
        delivered_at=o.delivered_at,
        cancelled_at=o.cancelled_at,
        cancel_reason=o.cancel_reason,
        is_legacy=bool(getattr(o, "is_legacy", False)),
        created_at=o.created_at,
        updated_at=o.updated_at,
        items=[
            OrderItemOut(
                id=it.id,
                product_id=it.product_id,
                variant_id=it.variant_id,
                product_name_snapshot=it.product_name_snapshot,
                variant_name_snapshot=it.variant_name_snapshot,
                sku_snapshot=it.sku_snapshot,
                image_url_snapshot=it.image_url_snapshot,
                unit_price_snapshot=it.unit_price_snapshot,
                quantity=it.quantity,
                line_total=it.line_total,
                allocated_voucher_discount=int(getattr(it, "allocated_voucher_discount", 0) or 0),
                net_line_total=int(getattr(it, "net_line_total", 0) or it.line_total),
                returning_qty=returning_qty_map.get(it.id, 0),
                approved_return_qty=approved_qty_map.get(it.id, 0),
                returned_qty=returned_qty_map.get(it.id, 0),
                refunded_qty=refunded_qty_map.get(it.id, 0),
                returnable_qty=max(0, it.quantity - returned_qty_map.get(it.id, 0)),
                has_review=it.review is not None,
                review_id=it.review.id if it.review is not None else None,
                review_rating=it.review.rating if it.review is not None else None,
                review_comment=it.review.comment if it.review is not None else None,
                review_updated_at=getattr(it.review, "updated_at", None) if it.review is not None else None,
                can_edit_review=bool(
                    it.review is not None
                    and o.order_status == "delivered"
                    and not open_returns
                    and (it.quantity - approved_qty_map.get(it.id, 0)) > 0
                ),
            )
            for it in o.items
        ],
        payment_events=[
            PaymentEventOut(
                id=pe.id,
                method=pe.method,
                event_type=pe.event_type,
                amount=pe.amount,
                status=pe.status,
                is_successful=PaymentMapper.event_to_domain(pe).is_successful(),
                note=pe.note,
                created_at=pe.created_at,
            )
            for pe in o.payment_events
        ],
        payment_attempts=attempts_out,
        shipment=shipment_out,
        shipment_events=[
            ShipmentEventOut(
                id=se.id,
                status=se.status,
                description=se.description,
                tracking_code=getattr(se, "tracking_code", None),
                created_at=se.created_at,
            )
            for se in o.shipment_events
        ],
        return_request=active_return_out,
        return_requests=returns_out,
        refunds=refunds_out,
        can_cancel=can_cancel,
        can_return=can_return,
        can_review=can_review,
        can_retry_payment=can_retry_payment,
        retry_block_reason=retry_block_reason,
    )


class OrderService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.cat_repo = CatalogRepository(db)
        self.inventory = InventoryService(db)

    def list_customer_orders(self, user: User, status: str | None = None) -> list[OrderOut]:
        self.expire_overdue_orders()
        return [build_order_out(o) for o in self.repo.list_customer_orders(user.id, status)]

    def get_customer_order(self, user: User, order_id: int) -> OrderOut:
        self.expire_overdue_orders()
        o = self.repo.get_order_by_id(order_id)
        if not o or o.customer_id != user.id:
            raise ForbiddenError("Bạn không có quyền xem đơn hàng này.")
        return build_order_out(o)

    def expire_single_order_in_tx(self, o: Order, now: datetime, *, actor_id: int | None = None) -> bool:
        """Expire a single pending_payment + failed order inside an active write transaction; idempotent."""
        if o.order_status != "pending_payment" or o.payment_status != "failed":
            return False
        deadline = effective_payment_deadline(o)
        if now <= deadline:
            return False

        reason = "Tự động hủy do quá thời hạn 15 phút thanh toán lại"
        o.order_status = "cancelled"
        o.cancelled_at = now
        o.cancel_reason = reason
        o.cancelled_by = actor_id
        o.shipment_status = "cancelled"
        o.settlement_status = "blocked"
        if o.shipment_record is None:
            ship_rec = ShipmentRecord(order_id=o.id, status="cancelled")
            self.repo.add(ship_rec)
            self.db.flush()
            o.shipment_record = ship_rec
        else:
            o.shipment_record.status = "cancelled"

        self.inventory.release_reserved_once(
            o,
            actor_id,
            f"Hết thời hạn thanh toán lại đơn {o.order_code}",
            reference_type="payment_expired",
        )
        self.inventory.release_voucher_once(o, now)

        self.repo.add(
            ShipmentEvent(
                order_id=o.id,
                shipment_id=o.shipment_record.id if o.shipment_record else None,
                status="cancelled",
                description=reason,
                tracking_code=o.shipment_record.tracking_code if o.shipment_record else None,
                actor_id=actor_id,
            )
        )
        self.repo.add(
            PaymentEvent(
                order_id=o.id,
                method=o.payment_method,
                event_type="payment_expired",
                amount=o.total_amount,
                status="failed",
                note=reason,
                actor_id=actor_id,
            )
        )
        self.repo.add_audit(
            actor_id=actor_id,
            actor_role="system" if actor_id is None else "customer",
            action="order_payment_expired",
            entity_type="order",
            entity_id=o.id,
            detail_json=json.dumps({"order_code": o.order_code, "expired_at": now.isoformat()}),
        )
        return True

    def expire_overdue_orders(self, now: datetime | None = None) -> int:
        """Scan and cancel overdue pending_payment + failed orders atomically, leaving unknown payments intact."""
        check_now = ensure_utc(now) or utc_now()
        fallback_cutoff = check_now - timedelta(minutes=PAYMENT_RETRY_WINDOW_MINUTES)
        begin_write(self.db, restart=True)
        try:
            candidates = self.repo.list_overdue_failed_orders(check_now, fallback_cutoff)
            if not candidates:
                self.db.rollback()
                return 0
            expired_count = 0
            for o in candidates:
                if self.expire_single_order_in_tx(o, check_now, actor_id=None):
                    expired_count += 1
            if expired_count > 0:
                self.db.commit()
            else:
                self.db.rollback()
            return expired_count
        except Exception:
            self.db.rollback()
            raise

    def cancel_order(self, user: User, order_id: int, payload: CancelOrderRequest) -> OrderOut:
        begin_write(self.db, restart=True)
        try:
            o = self.repo.get_order_by_id(order_id)
            if not o or o.customer_id != user.id:
                raise ForbiddenError("Bạn không có quyền hủy đơn hàng này.")
            return self._cancel(user, o, payload.reason, seller=False)
        except Exception:
            self.db.rollback()
            raise

    def reject_order(self, user: User, order_id: int, payload: CancelOrderRequest) -> OrderOut:
        begin_write(self.db, restart=True)
        try:
            shop = self.cat_repo.get_shop_by_owner(user.id)
            order = self.repo.get_order_by_id(order_id)
            if not shop or not order or shop.id != order.shop_id:
                raise ForbiddenError("Đơn không thuộc gian hàng của bạn.")
            order_dom = CartOrderMapper.order_to_domain(order)
            if order.order_status == "cancelled":
                raise ConflictError("Đơn hàng đã bị hủy trước đó.", code="CANNOT_CANCEL")
            if not order_dom.can_seller_reject():
                raise ConflictError("Chỉ từ chối đơn đang chuẩn bị hoặc chờ xác nhận.", code="CANNOT_CANCEL")
            return self._cancel(user, order, payload.reason, seller=True)
        except Exception:
            self.db.rollback()
            raise

    def _cancel(self, user: User, o: Order, reason: str, *, seller: bool) -> OrderOut:
        if len(reason.strip()) < 3:
            raise ValidationAppError("Vui lòng ghi rõ lý do hủy đơn.")
        if o.order_status == "cancelled":
            return build_order_out(o)
        order_dom = CartOrderMapper.order_to_domain(o)
        if not order_dom.can_customer_cancel():
            raise ConflictError("Đơn hàng đã bàn giao vận chuyển hoặc hoàn tất, không thể hủy.", code="CANNOT_CANCEL")

        now = utc_now()
        o.order_status = "cancelled"
        o.cancelled_at = now
        o.cancel_reason = ("Gian hàng từ chối: " if seller else "") + reason.strip()
        o.shipment_status = "cancelled"
        o.settlement_status = "blocked"
        if o.shipment_record:
            o.shipment_record.status = "cancelled"
        self.repo.add(
            ShipmentEvent(
                order_id=o.id,
                shipment_id=o.shipment_record.id if o.shipment_record else None,
                status="cancelled",
                description=o.cancel_reason,
                tracking_code=o.shipment_record.tracking_code if o.shipment_record else None,
                actor_id=user.id,
            )
        )
        o.cancelled_by = user.id
        self.inventory.release_reserved_once(o, user.id, f"Hủy đơn {o.order_code}: {o.cancel_reason}")
        self.inventory.release_voucher_once(o, now)

        if o.payment_status == "paid":
            o.payment_status = "refunded"
            if o.payment_record:
                o.payment_record.status = "refunded"
            self.repo.add(
                PaymentEvent(
                    order_id=o.id,
                    method=o.payment_method,
                    event_type="refund_completed",
                    amount=o.total_amount,
                    status="refunded",
                    note="Hoàn tiền mô phỏng do hủy đơn trước bàn giao (bao gồm phí giao đã thu)",
                    actor_id=user.id,
                )
            )
            refund_rec = Refund(
                order_id=o.id,
                payment_id=o.payment_record.id if o.payment_record else None,
                amount=o.total_amount,
                merchandise_amount=max(0, o.subtotal - o.voucher_discount),
                shipping_amount=o.shipping_fee,
                reason=o.cancel_reason,
                trigger_type="cancel_before_delivery",
                status="succeeded",
                attempt_count=1,
                processed_by=user.id,
                processed_at=now,
            )
            self.repo.add(refund_rec)
            self.db.flush()
            self.repo.add_audit(
                actor_id=user.id,
                actor_role=user.role,
                action="refund_created",
                entity_type="refund",
                entity_id=refund_rec.id,
                detail_json=json.dumps({"order_id": o.id, "amount": o.total_amount, "trigger": "cancel_before_delivery"}, ensure_ascii=False),
            )

        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="order_rejected_by_seller" if seller else "order_cancelled_by_customer",
            entity_type="order",
            entity_id=o.id,
            detail_json=json.dumps({"reason": o.cancel_reason}, ensure_ascii=False),
        )
        self.db.commit()
        return build_order_out(self.repo.get_order_by_id(o.id))

    # Seller fulfilment
    def list_seller_orders(
        self,
        user: User,
        status: str | None = None,
        q: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[OrderOut]:
        shop = self.cat_repo.get_shop_by_owner(user.id)
        if not shop:
            raise NotFoundError("Không tìm thấy gian hàng.")
        try:
            dt_from, dt_to = parse_vn_date_bounds(date_from, date_to)
        except ValueError as exc:
            raise ValidationAppError(str(exc))
        return [
            build_order_out(o)
            for o in self.repo.list_shop_orders(shop.id, status, q=q, date_from=dt_from, date_to=dt_to)
        ]

    def seller_advance_order(
        self,
        user: User,
        order_id: int,
        action: str,
        payload: SellerOrderActionRequest | None = None,
    ) -> OrderOut:
        begin_write(self.db, restart=True)
        try:
            shop = self.cat_repo.get_shop_by_owner(user.id)
            if not shop:
                raise NotFoundError("Không tìm thấy gian hàng.")
            o = self.repo.get_order_by_id(order_id)
            if not o or o.shop_id != shop.id:
                raise ForbiddenError("Bạn không có quyền thao tác đơn hàng của gian hàng khác.")

            now = utc_now()
            order_dom = CartOrderMapper.order_to_domain(o)
            ship_dom = ShippingMapper.to_domain(o)
            ship_rec = o.shipment_record
            if ship_rec is None:
                ship_rec = ShipmentRecord(order_id=o.id, status=o.shipment_status)
                self.repo.add(ship_rec)
                self.db.flush()
                o.shipment_record = ship_rec

            tracking_input = payload.tracking_code if payload else None
            try:
                if action == "confirm":
                    order_dom.assert_can_confirm()
                    o.order_status = "confirmed"
                    ev = ShipmentEvent(
                        order_id=o.id,
                        shipment_id=ship_rec.id,
                        status="ready_to_ship",
                        description="Gian hàng đã xác nhận đơn hàng",
                        tracking_code=ship_rec.tracking_code,
                        actor_id=user.id,
                    )
                    self.repo.add(ev)
                elif action == "pack":
                    order_dom.assert_can_pack()
                    ship_dom.set_packing_tracking(tracking_input, user.id, now)
                    o.order_status = "packing"
                    ship_rec.tracking_code = ship_dom.tracking_code
                    ship_rec.status = "ready_to_ship"
                    self.repo.add(
                        ShipmentEvent(
                            order_id=o.id,
                            shipment_id=ship_rec.id,
                            status="ready_to_ship",
                            description=f"Gian hàng đang đóng gói sản phẩm"
                            + (f" (Mã vận đơn: {ship_rec.tracking_code})" if ship_rec.tracking_code else ""),
                            tracking_code=ship_rec.tracking_code,
                            actor_id=user.id,
                        )
                    )
                elif action == "handover":
                    order_dom.assert_can_handover()
                    ship_dom.handover(o.order_code, tracking_input, user.id, now)
                    o.order_status = "handed_over"
                    o.shipment_status = "in_transit"
                    ship_rec.tracking_code = ship_dom.tracking_code
                    ship_rec.status = "in_transit"
                    ship_rec.handover_at = now
                    if not self.inventory.consume_for_handover_once(
                        o, user.id, f"Bàn giao vận chuyển đơn {o.order_code}"
                    ):
                        raise ConflictError("Không đủ hàng giữ chỗ để bàn giao.", code="RESERVATION_MISSING")
                    usage = self.repo.get_voucher_usage_for_order(o.id)
                    if usage and usage.status == "reserved":
                        usage_dom = VoucherMapper.usage_to_domain(usage)
                        usage_dom.consume(now)
                        usage.status = usage_dom.status
                        usage.consumed_at = usage_dom.consumed_at
                    self.repo.add(
                        ShipmentEvent(
                            order_id=o.id,
                            shipment_id=ship_rec.id,
                            status="in_transit",
                            description=f"Gian hàng đã bàn giao kiện hàng ({ship_rec.tracking_code}) cho đơn vị vận chuyển",
                            tracking_code=ship_rec.tracking_code,
                            actor_id=user.id,
                        )
                    )
                else:
                    raise ValidationAppError("Hành động không hợp lệ.")
            except DomainRuleError as exc:
                if exc.status_code == 409:
                    raise ConflictError(exc.message, code=exc.code)
                raise ValidationAppError(exc.message, code=exc.code)

            self.repo.add_audit(
                actor_id=user.id,
                actor_role=user.role,
                action=f"seller_order_{action}",
                entity_type="order",
                entity_id=o.id,
                detail_json=json.dumps({"tracking_code": ship_rec.tracking_code}, ensure_ascii=False),
            )
            self.db.commit()
            return build_order_out(self.repo.get_order_by_id(o.id))
        except Exception:
            self.db.rollback()
            raise

    def seller_receive_failed_return(
        self,
        user: User,
        order_id: int,
        payload: SellerReceiveFailedReturnRequest,
    ) -> OrderOut:
        begin_write(self.db, restart=True)
        try:
            shop = self.cat_repo.get_shop_by_owner(user.id)
            if not shop:
                raise NotFoundError("Không tìm thấy gian hàng.")
            o = self.repo.get_order_by_id(order_id)
            if not o or o.shop_id != shop.id:
                raise ForbiddenError("Đơn không thuộc gian hàng của bạn.")
            ship_dom = ShippingMapper.to_domain(o)
            ship_rec = o.shipment_record
            if ship_rec is None:
                raise ConflictError("Đơn hàng chưa có hồ sơ vận chuyển.", code="INVALID_SHIPMENT_STATE")

            expected = {it.id: it.quantity for it in o.items}
            if payload.items:
                good_map = {item.order_item_id: item.good_quantity for item in payload.items}
            else:
                good_map = {it.id: it.quantity for it in o.items}

            now = utc_now()
            try:
                validated_good = ship_dom.confirm_return_received(
                    expected,
                    good_map,
                    user.id,
                    payload.note,
                    now,
                )
            except DomainRuleError as exc:
                if exc.status_code == 409:
                    raise ConflictError(exc.message, code=exc.code)
                raise ValidationAppError(exc.message, code=exc.code)

            total_good = sum(validated_good.values())
            ship_rec.status = "returned_to_seller"
            ship_rec.return_received_at = now
            ship_rec.return_inspected_good_qty = total_good
            ship_rec.return_inspection_note = payload.note.strip()

            o.shipment_status = "returned_to_seller"
            o.order_status = "cancelled"
            o.cancelled_at = o.cancelled_at or now
            o.cancelled_by = o.cancelled_by or user.id
            o.cancel_reason = o.cancel_reason or f"Chuyển hoàn sau giao thất bại: {payload.note.strip()}"
            o.settlement_status = "blocked"

            # Restock ONLY inspected good_quantity ONCE
            if o.inventory_released_at is None:
                self.inventory.restock_good_items(
                    items=[(it.variant_id, validated_good.get(it.id, 0)) for it in o.items],
                    actor_id=user.id,
                    reason=f"Nhập kho kiện chuyển hoàn đạt chuẩn ({o.order_code})",
                    reference_type="failed_delivery_restock",
                    reference_id=o.id,
                )
                o.inventory_released_at = now

            self.inventory.release_voucher_once(o, now)

            if o.payment_status == "paid":
                o.payment_status = "refunded"
                if o.payment_record:
                    o.payment_record.status = "refunded"
                self.repo.add(
                    PaymentEvent(
                        order_id=o.id,
                        method=o.payment_method,
                        event_type="refund_completed",
                        amount=o.total_amount,
                        status="refunded",
                        note="Hoàn tiền hàng và phí giao do đơn giao thất bại đã chuyển hoàn",
                        actor_id=user.id,
                    )
                )
                refund_rec = Refund(
                    order_id=o.id,
                    payment_id=o.payment_record.id if o.payment_record else None,
                    amount=o.total_amount,
                    merchandise_amount=max(0, o.subtotal - o.voucher_discount),
                    shipping_amount=o.shipping_fee,
                    reason=payload.note.strip(),
                    trigger_type="failed_delivery_return",
                    status="succeeded",
                    attempt_count=1,
                    processed_by=user.id,
                    processed_at=now,
                )
                self.repo.add(refund_rec)
                self.db.flush()
                self.repo.add_audit(
                    actor_id=user.id,
                    actor_role=user.role,
                    action="refund_created",
                    entity_type="refund",
                    entity_id=refund_rec.id,
                    detail_json=json.dumps({"order_id": o.id, "amount": o.total_amount, "trigger": "failed_delivery_return"}, ensure_ascii=False),
                )

            self.repo.add(
                ShipmentEvent(
                    order_id=o.id,
                    shipment_id=ship_rec.id,
                    status="returned_to_seller",
                    description=f"Gian hàng đã nhận và kiểm kiện chuyển hoàn (đạt: {total_good} sản phẩm)",
                    tracking_code=ship_rec.tracking_code,
                    actor_id=user.id,
                )
            )
            self.repo.add_audit(
                actor_id=user.id,
                actor_role=user.role,
                action="seller_failed_return_received",
                entity_type="order",
                entity_id=o.id,
                detail_json=json.dumps({"good_quantities": validated_good}, ensure_ascii=False),
            )
            self.db.commit()
            return build_order_out(self.repo.get_order_by_id(o.id))
        except Exception:
            self.db.rollback()
            raise
