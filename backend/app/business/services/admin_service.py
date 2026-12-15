import json

from sqlalchemy.orm import Session

from app.business.dto.commerce import (
    AdminModerationRequest,
    AdminShipmentSimulateRequest,
    SupportTicketResolveRequest,
)
from app.business.services.inventory_service import InventoryService
from app.business.services.order_service import build_order_out
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.time_utils import utc_now
from app.data.entities.commerce import PaymentEvent, ShipmentEvent
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository
from app.data.repositories.report_repo import ReportRepository


class AdminService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.cat_repo = CatalogRepository(db)
        self.inventory = InventoryService(db)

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
        self.cat_repo.refresh(shop)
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
            self.repo.add(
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
            self.inventory.release_reserved_once(
                o, admin.id, f"Giao hàng thất bại đơn {o.order_code}"
            )
            if o.payment_status == "paid":
                o.payment_status = "refunded"
                self.repo.add(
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
            self.repo.add(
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

    def resolve_ticket(self, admin: User, ticket_id: int, payload: SupportTicketResolveRequest):
        t = self.repo.get_ticket(ticket_id)
        if not t:
            raise NotFoundError("Không tìm thấy phiếu hỗ trợ.")
        if t.status == "resolved":
            raise ConflictError("Phiếu hỗ trợ đã được xử lý.", code="TICKET_CLOSED")
        if len(payload.admin_reply.strip()) < 3:
            raise ValidationAppError("Cần nhập nội dung phản hồi cho khách.")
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
        self.repo.refresh(t)
        return t

    def get_reports(self) -> dict:
        return ReportRepository(self.db).get_reports()
