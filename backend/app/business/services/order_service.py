import json

from datetime import timedelta
from sqlalchemy.orm import Session

from app.business.dto.commerce import (
    CancelOrderRequest,
    OrderItemOut,
    OrderOut,
    PaymentEventOut,
    ReturnRequestOut,
    ShipmentEventOut,
)
from app.business.services.settlement_service import RETURN_WINDOW_DAYS, SettlementService
from app.business.services.inventory_service import InventoryService
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.time_utils import ensure_utc, utc_now
from app.data.entities.catalog import InventoryAdjustment
from app.data.entities.commerce import Order, PaymentEvent, ReturnRequest, ShipmentEvent
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository


def build_return_out(rr: ReturnRequest) -> ReturnRequestOut:
    try:
        imgs = json.loads(rr.evidence_images_json) if rr.evidence_images_json else []
    except Exception:
        imgs = []
    return ReturnRequestOut(
        id=rr.id,
        order_id=rr.order_id,
        order_code=rr.order.order_code if rr.order else None,
        shop_name=rr.order.shop.name if (rr.order and rr.order.shop) else None,
        customer_id=rr.customer_id,
        reason=rr.reason,
        evidence_images=imgs,
        status=rr.status,
        instructions=rr.instructions,
        tracking=rr.tracking,
        seller_response=rr.seller_response,
        seller_responded_at=rr.seller_responded_at,
        admin_inspection_note=rr.admin_inspection_note,
        item_condition=rr.item_condition,
        restock_done_at=rr.restock_done_at,
        refund_amount=rr.refund_amount,
        refunded_at=rr.refunded_at,
        created_at=rr.created_at,
    )


def build_order_out(o: Order) -> OrderOut:
    try:
        addr = json.loads(o.shipping_address_snapshot_json)
    except Exception:
        addr = {}
    now = utc_now()
    can_cancel = o.order_status in ("pending_payment", "placed", "confirmed", "packing") and o.inventory_consumed_at is None
    can_return = (
        o.order_status == "delivered"
        and o.delivered_at is not None
        and (now - ensure_utc(o.delivered_at)) <= timedelta(days=RETURN_WINDOW_DAYS)
        and o.settlement_status != "settled"
        and o.return_request is None
    )
    can_review = o.order_status == "delivered" and (
        o.return_request is None or o.return_request.status == "rejected"
    )
    available_at, block_reason = SettlementService.eligibility(o, now)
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
        shipping_fee=o.shipping_fee,
        platform_fee=o.platform_fee,
        total_amount=o.total_amount,
        seller_payout_amount=o.seller_payout_amount,
        shipping_address=addr,
        note=o.note,
        cod_collected_at=o.cod_collected_at,
        delivered_at=o.delivered_at,
        cancelled_at=o.cancelled_at,
        cancel_reason=o.cancel_reason,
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
                has_review=it.review is not None,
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
                note=pe.note,
                created_at=pe.created_at,
            )
            for pe in o.payment_events
        ],
        shipment_events=[
            ShipmentEventOut(
                id=se.id,
                status=se.status,
                description=se.description,
                created_at=se.created_at,
            )
            for se in o.shipment_events
        ],
        return_request=build_return_out(o.return_request) if o.return_request else None,
        can_cancel=can_cancel,
        can_return=can_return,
        can_review=can_review,
    )


class OrderService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.cat_repo = CatalogRepository(db)
        self.inventory = InventoryService(db)

    def list_customer_orders(self, user: User, status: str | None = None) -> list[OrderOut]:
        return [build_order_out(o) for o in self.repo.list_customer_orders(user.id, status)]

    def get_customer_order(self, user: User, order_id: int) -> OrderOut:
        o = self.repo.get_order_by_id(order_id)
        if not o or o.customer_id != user.id:
            raise ForbiddenError("Bạn không có quyền xem đơn hàng này.")
        return build_order_out(o)

    def cancel_order(self, user: User, order_id: int, payload: CancelOrderRequest) -> OrderOut:
        o = self.repo.get_order_by_id(order_id)
        if not o or o.customer_id != user.id:
            raise ForbiddenError("Bạn không có quyền hủy đơn hàng này.")
        return self._cancel(user, o, payload.reason, seller=False)

    def reject_order(self, user: User, order_id: int, payload: CancelOrderRequest) -> OrderOut:
        shop = self.cat_repo.get_shop_by_owner(user.id)
        order = self.repo.get_order_by_id(order_id)
        if not shop or not order or shop.id != order.shop_id:
            raise ForbiddenError("Đơn không thuộc gian hàng của bạn.")
        if order.order_status not in ("placed", "confirmed", "packing"):
            raise ConflictError("Chỉ từ chối đơn đang chuẩn bị hoặc chờ xác nhận.", code="CANNOT_CANCEL")
        return self._cancel(user, order, payload.reason, seller=True)

    def _cancel(self, user: User, o: Order, reason: str, *, seller: bool) -> OrderOut:
        if len(reason.strip()) < 3:
            raise ValidationAppError("Vui lòng ghi rõ lý do hủy đơn.")
        if o.order_status == "cancelled":
            return build_order_out(o)  # Idempotent: already cancelled, never double release
        if o.order_status not in ("pending_payment", "placed", "confirmed", "packing") or o.inventory_consumed_at is not None:
            raise ConflictError("Đơn hàng đã bàn giao vận chuyển hoặc hoàn tất, không thể hủy.", code="CANNOT_CANCEL")

        o.order_status = "cancelled"
        o.cancelled_at = utc_now()
        o.cancel_reason = ("Gian hàng từ chối: " if seller else "") + reason.strip()
        o.shipment_status = "cancelled"
        o.settlement_status = "blocked"
        self.repo.add(ShipmentEvent(order_id=o.id, status="cancelled",
                                    description=o.cancel_reason, actor_id=user.id))
        o.cancelled_by = user.id
        self.inventory.release_reserved_once(o, user.id, f"Hủy đơn {o.order_code}: {o.cancel_reason}")

        if o.payment_status == "paid":
            o.payment_status = "refunded"
            self.repo.add(
                PaymentEvent(
                    order_id=o.id,
                    method=o.payment_method,
                    event_type="refund_completed",
                    amount=o.total_amount,
                    status="refunded",
                    note="Hoàn tiền mô phỏng do hủy đơn trước bàn giao",
                    actor_id=user.id,
                )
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
    def list_seller_orders(self, user: User, status: str | None = None) -> list[OrderOut]:
        shop = self.cat_repo.get_shop_by_owner(user.id)
        if not shop:
            raise NotFoundError("Không tìm thấy gian hàng.")
        return [build_order_out(o) for o in self.repo.list_shop_orders(shop.id, status)]

    def seller_advance_order(self, user: User, order_id: int, action: str) -> OrderOut:
        shop = self.cat_repo.get_shop_by_owner(user.id)
        if not shop:
            raise NotFoundError("Không tìm thấy gian hàng.")
        o = self.repo.get_order_by_id(order_id)
        if not o or o.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền thao tác đơn hàng của gian hàng khác.")

        if action == "confirm":
            if o.order_status != "placed":
                raise ConflictError("Chỉ có thể xác nhận đơn đang ở trạng thái chờ xác nhận.", code="INVALID_TRANSITION")
            if o.payment_method == "online" and o.payment_status != "paid":
                raise ConflictError("Đơn trực tuyến chưa thanh toán thành công, không thể xác nhận.", code="UNPAID_ONLINE")
            o.order_status = "confirmed"
            self.repo.add(
                ShipmentEvent(
                    order_id=o.id,
                    status="ready_to_ship",
                    description="Gian hàng đã xác nhận đơn hàng",
                    actor_id=user.id,
                )
            )
        elif action == "pack":
            if o.order_status != "confirmed":
                raise ConflictError("Cần xác nhận đơn trước khi chuẩn bị hàng.", code="INVALID_TRANSITION")
            o.order_status = "packing"
            self.repo.add(
                ShipmentEvent(
                    order_id=o.id,
                    status="ready_to_ship",
                    description="Gian hàng đang đóng gói sản phẩm",
                    actor_id=user.id,
                )
            )
        elif action == "handover":
            if o.order_status != "packing":
                raise ConflictError("Cần đóng gói đơn trước khi bàn giao vận chuyển.", code="INVALID_TRANSITION")
            o.order_status = "handed_over"
            o.shipment_status = "in_transit"
            # Consume reserved inventory exactly once
            if o.inventory_consumed_at is None:
                for it in o.items:
                    if not self.cat_repo.consume_reserved(it.variant_id, it.quantity):
                        raise ConflictError("Không đủ hàng giữ chỗ để bàn giao.", code="RESERVATION_MISSING")
                    self.cat_repo.add_inventory_adjustment(
                        InventoryAdjustment(
                            variant_id=it.variant_id,
                            actor_id=user.id,
                            delta_available=0,
                            delta_reserved=-it.quantity,
                            reason=f"Bàn giao vận chuyển đơn {o.order_code}",
                            reference_type="handover",
                            reference_id=o.id,
                        )
                    )
                o.inventory_consumed_at = utc_now()
            self.repo.add(
                ShipmentEvent(
                    order_id=o.id,
                    status="in_transit",
                    description="Gian hàng đã bàn giao kiện hàng cho đơn vị vận chuyển",
                    actor_id=user.id,
                )
            )
        else:
            raise ValidationAppError("Hành động không hợp lệ.")

        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action=f"seller_order_{action}",
            entity_type="order",
            entity_id=o.id,
        )
        self.db.commit()
        return build_order_out(self.repo.get_order_by_id(o.id))
