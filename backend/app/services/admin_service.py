import json
from datetime import timedelta
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.time_utils import ensure_utc, utc_now
from app.models.catalog import InventoryAdjustment, Product, ProductVariant, Shop
from app.models.commerce import (
    Order,
    PaymentEvent,
    ReturnRequest,
    Settlement,
    ShipmentEvent,
    SupportTicket,
)
from app.models.user import User
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.commerce_repo import CommerceRepository
from app.schemas.commerce import (
    AdminModerationRequest,
    AdminPayoutRequest,
    AdminReconcilePaymentRequest,
    AdminReturnResolveRequest,
    AdminShipmentSimulateRequest,
    SupportTicketResolveRequest,
)
from app.services.order_service import RETURN_WINDOW_DAYS, OrderService, build_order_out, build_return_out


class AdminService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.cat_repo = CatalogRepository(db)
        self.order_service = OrderService(db)

    def moderate_shop(self, admin: User, shop_id: int, payload: AdminModerationRequest):
        shop = self.cat_repo.get_shop_by_id(shop_id)
        if not shop:
            raise NotFoundError("Không tìm thấy gian hàng.")
        if payload.action == "approve":
            shop.status = "approved"
            shop.rejection_reason = None
            shop.approved_by = admin.id
            shop.approved_at = utc_now()
        else:
            if not payload.reason or len(payload.reason.strip()) < 3:
                raise ValidationAppError("Vui lòng nhập lý do từ chối gian hàng.")
            shop.status = "rejected"
            shop.rejection_reason = payload.reason.strip()
        self.repo.add_audit(
            actor_id=admin.id,
            actor_role=admin.role,
            action=f"shop_{payload.action}",
            entity_type="shop",
            entity_id=shop.id,
            detail_json=json.dumps({"reason": payload.reason}, ensure_ascii=False),
        )
        self.db.commit()
        self.db.refresh(shop)
        return shop

    def moderate_product(self, admin: User, product_id: int, payload: AdminModerationRequest):
        product = self.cat_repo.get_product_by_id(product_id)
        if not product:
            raise NotFoundError("Không tìm thấy sản phẩm.")
        if payload.action == "approve":
            product.status = "approved"
            product.rejection_reason = None
        else:
            if not payload.reason or len(payload.reason.strip()) < 3:
                raise ValidationAppError("Vui lòng nhập lý do từ chối sản phẩm.")
            product.status = "rejected"
            product.rejection_reason = payload.reason.strip()
        self.repo.add_audit(
            actor_id=admin.id,
            actor_role=admin.role,
            action=f"product_{payload.action}",
            entity_type="product",
            entity_id=product.id,
            detail_json=json.dumps({"reason": payload.reason}, ensure_ascii=False),
        )
        self.db.commit()
        return product

    def reconcile_payment(self, admin: User, order_id: int, payload: AdminReconcilePaymentRequest):
        o = self.repo.get_order_by_id(order_id)
        if not o:
            raise NotFoundError("Không tìm thấy đơn hàng.")
        if o.payment_status != "unknown":
            raise ConflictError("Chỉ đối soát đơn có trạng thái thanh toán Unknown.", code="INVALID_PAYMENT_STATE")

        if payload.outcome == "paid":
            o.payment_status = "paid"
            o.order_status = "placed"
            o.shipment_status = "ready_to_ship"
            self.db.add(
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
            self.db.add(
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
            self.order_service._release_reserved_inventory_once(
                o, admin.id, f"Đối soát thanh toán thất bại đơn {o.order_code}"
            )
            self.db.add(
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

    def simulate_shipment(self, admin: User, order_id: int, payload: AdminShipmentSimulateRequest):
        o = self.repo.get_order_by_id(order_id)
        if not o:
            raise NotFoundError("Không tìm thấy đơn hàng.")
        if o.shipment_status != "in_transit":
            raise ConflictError("Chỉ cập nhật giao hàng cho đơn đang vận chuyển (in_transit).", code="INVALID_SHIPMENT_STATE")

        now = utc_now()
        if payload.outcome == "delivered":
            o.shipment_status = "delivered"
            o.order_status = "delivered"
            o.delivered_at = now
            o.settlement_status = "pending_window"
            self.db.add(
                ShipmentEvent(
                    order_id=o.id,
                    status="delivered",
                    description=payload.note or "Giao hàng thành công đến người nhận",
                    actor_id=admin.id,
                )
            )
        else:
            o.shipment_status = "delivery_failed"
            o.order_status = "cancelled"
            o.cancelled_at = now
            o.cancel_reason = payload.note or "Giao hàng thất bại, hoàn kiện về gian hàng"
            o.cancelled_by = admin.id
            self.order_service._release_reserved_inventory_once(
                o, admin.id, f"Giao hàng thất bại đơn {o.order_code}"
            )
            if o.payment_status == "paid":
                o.payment_status = "refunded"
                self.db.add(
                    PaymentEvent(
                        order_id=o.id,
                        method=o.payment_method,
                        event_type="refund_completed",
                        amount=o.total_amount,
                        status="refunded",
                        note="Ghi nhận hoàn tiền do giao hàng thất bại",
                        actor_id=admin.id,
                    )
                )
            self.db.add(
                ShipmentEvent(
                    order_id=o.id,
                    status="delivery_failed",
                    description=payload.note or "Giao hàng thất bại",
                    actor_id=admin.id,
                )
            )

        self.repo.add_audit(
            actor_id=admin.id,
            actor_role=admin.role,
            action=f"shipment_sim_{payload.outcome}",
            entity_type="order",
            entity_id=o.id,
        )
        self.db.commit()
        return build_order_out(self.repo.get_order_by_id(o.id))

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
        self.db.add(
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

    def resolve_return(self, admin: User, return_id: int, payload: AdminReturnResolveRequest):
        rr = self.db.get(ReturnRequest, return_id)
        if not rr:
            raise NotFoundError("Không tìm thấy yêu cầu trả hàng.")
        o = self.repo.get_order_by_id(rr.order_id)
        if rr.status in ("refunded", "rejected"):
            # Guard against duplicate refund/restock
            return build_return_out(rr)

        now = utc_now()
        rr.admin_inspection_note = payload.inspection_note.strip()
        rr.resolved_by = admin.id

        if payload.action == "approve_refund":
            if o.payment_status != "paid":
                raise ConflictError("Cần đối soát thu tiền trước khi hoàn.", code="PAYMENT_NOT_COLLECTED")
            if payload.item_condition not in ("good", "damaged"):
                raise ValidationAppError("Vui lòng chọn tình trạng hàng kiểm tra (good/damaged).")
            rr.item_condition = payload.item_condition
            rr.status = "refunded"
            rr.refund_amount = o.total_amount
            rr.refunded_at = now

            o.order_status = "returned"
            o.settlement_status = "blocked"
            if o.payment_status == "paid":
                o.payment_status = "refunded"
                self.db.add(
                    PaymentEvent(
                        order_id=o.id,
                        method=o.payment_method,
                        event_type="refund_completed",
                        amount=o.total_amount,
                        status="refunded",
                        note=f"Ghi nhận hoàn tiền sau kiểm hàng trả ({payload.item_condition})",
                        actor_id=admin.id,
                    )
                )

            # Restock available inventory ONCE if item condition is good
            if payload.item_condition == "good" and rr.restock_done_at is None:
                for it in o.items:
                    self.db.execute(
                        update(ProductVariant)
                        .where(ProductVariant.id == it.variant_id)
                        .values(stock_available=ProductVariant.stock_available + it.quantity)
                    )
                    self.cat_repo.add_inventory_adjustment(
                        InventoryAdjustment(
                            variant_id=it.variant_id,
                            actor_id=admin.id,
                            delta_available=it.quantity,
                            delta_reserved=0,
                            reason=f"Nhập lại tồn từ đơn trả hàng đạt chuẩn ({o.order_code})",
                            reference_type="return_restock",
                            reference_id=rr.id,
                        )
                    )
                rr.restock_done_at = now
        else:
            rr.status = "rejected"
            o.order_status = "delivered"
            o.settlement_status = "pending_window"

        self.repo.add_audit(
            actor_id=admin.id,
            actor_role=admin.role,
            action=f"return_{payload.action}",
            entity_type="return_request",
            entity_id=rr.id,
            detail_json=json.dumps({"condition": payload.item_condition, "note": payload.inspection_note}, ensure_ascii=False),
        )
        self.db.commit()
        self.db.refresh(rr)
        return build_return_out(rr)

    def create_payout(self, admin: User, order_id: int, payload: AdminPayoutRequest):
        o = self.repo.get_order_by_id(order_id)
        if not o:
            raise NotFoundError("Không tìm thấy đơn hàng.")
        if o.settlement is not None or o.settlement_status == "settled":
            raise ConflictError("Đơn hàng này đã được quyết toán trước đó.", code="ALREADY_SETTLED")
        if o.order_status != "delivered" or o.shipment_status != "delivered" or o.delivered_at is None:
            raise ConflictError("Chưa thể quyết toán: đơn hàng chưa giao thành công.", code="PAYOUT_NOT_ELIGIBLE")
        if o.payment_status != "paid" or (o.payment_method == "cod" and o.cod_collected_at is None):
            raise ConflictError("Chưa thể quyết toán: đơn hàng chưa thu tiền hoàn tất.", code="PAYOUT_NOT_ELIGIBLE")
        if o.return_request is not None and o.return_request.status != "rejected":
            raise ConflictError("Chưa thể quyết toán: đơn hàng đang có yêu cầu trả hàng/tranh chấp.", code="PAYOUT_NOT_ELIGIBLE")
        if (utc_now() - ensure_utc(o.delivered_at)) < timedelta(days=RETURN_WINDOW_DAYS):
            raise ConflictError("Chưa thể quyết toán: vẫn trong cửa sổ trả hàng 7 ngày.", code="PAYOUT_NOT_ELIGIBLE")

        settlement = Settlement(
            order_id=o.id,
            shop_id=o.shop_id,
            gross_amount=o.subtotal,
            platform_fee=o.platform_fee,
            net_payout_amount=o.seller_payout_amount,
            status="settled",
            settled_by=admin.id,
            note=payload.note,
        )
        o.settlement_status = "settled"
        self.db.add(settlement)
        self.db.flush()
        self.repo.add_audit(
            actor_id=admin.id,
            actor_role=admin.role,
            action="payout_settled",
            entity_type="settlement",
            entity_id=settlement.id,
            detail_json=json.dumps({"order_id": o.id, "net_payout": settlement.net_payout_amount}),
        )
        self.db.commit()
        return settlement

    def resolve_ticket(self, admin: User, ticket_id: int, payload: SupportTicketResolveRequest):
        t = self.db.get(SupportTicket, ticket_id)
        if not t:
            raise NotFoundError("Không tìm thấy phiếu hỗ trợ.")
        t.status = payload.status
        t.admin_reply = payload.admin_reply.strip()
        t.resolved_by = admin.id
        self.repo.add_audit(
            actor_id=admin.id,
            actor_role=admin.role,
            action="support_ticket_updated",
            entity_type="support_ticket",
            entity_id=t.id,
            detail_json=json.dumps({"status": t.status}),
        )
        self.db.commit()
        self.db.refresh(t)
        return t

    def get_reports(self) -> dict:
        # GMV: sum of subtotal for non-cancelled orders (placed..delivered..returned)
        gmv = int(
            self.db.scalar(
                select(func.coalesce(func.sum(Order.subtotal), 0)).where(Order.order_status != "cancelled")
            )
            or 0
        )
        delivered_gmv = int(
            self.db.scalar(
                select(func.coalesce(func.sum(Order.subtotal), 0)).where(Order.order_status == "delivered")
            )
            or 0
        )
        platform_fee_total = int(
            self.db.scalar(
                select(func.coalesce(func.sum(Order.platform_fee), 0)).where(Order.order_status == "delivered")
            )
            or 0
        )
        refund_total = int(
            self.db.scalar(
                select(func.coalesce(func.sum(ReturnRequest.refund_amount), 0)).where(
                    ReturnRequest.status == "refunded"
                )
            )
            or 0
        )
        payout_total = int(
            self.db.scalar(select(func.coalesce(func.sum(Settlement.net_payout_amount), 0))) or 0
        )
        total_orders = int(self.db.scalar(select(func.count(Order.id))) or 0)
        pending_shops = int(
            self.db.scalar(select(func.count(Shop.id)).where(Shop.status == "pending")) or 0
        )
        pending_products = int(
            self.db.scalar(select(func.count(Product.id)).where(Product.status == "pending")) or 0
        )
        unknown_payments = int(
            self.db.scalar(select(func.count(Order.id)).where(Order.payment_status == "unknown")) or 0
        )
        open_returns = int(
            self.db.scalar(
                select(func.count(ReturnRequest.id)).where(ReturnRequest.status.in_(["requested", "seller_responded"]))
            )
            or 0
        )
        return {
            "gmv": gmv,
            "delivered_gmv": delivered_gmv,
            "platform_fee_total": platform_fee_total,
            "refund_total": refund_total,
            "payout_total": payout_total,
            "total_orders": total_orders,
            "pending_shops": pending_shops,
            "pending_products": pending_products,
            "unknown_payments": unknown_payments,
            "open_returns": open_returns,
        }
