import json
from sqlalchemy.orm import Session

from app.business.domain.customer import DomainRuleError
from app.business.domain.support import SupportMessage as DomainSupportMessage
from app.business.domain.users import Administrator as DomainAdministrator
from app.business.dto.commerce import (
    AdminModerationRequest,
    AdminShipmentSimulateRequest,
    SupportTicketResolveRequest,
)
from app.business.mappers import ProductMapper, ShippingMapper, SupportMapper
from app.business.mappers.users import account_from_record
from app.business.services.inventory_service import InventoryService
from app.business.services.order_service import build_order_out
from app.business.services.settlement_service import SettlementService
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.time_utils import utc_now
from app.data.database import begin_write
from app.data.entities.commerce import ShipmentEvent, ShipmentRecord, SupportMessage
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
        shop_dom = ProductMapper.shop_to_domain(shop)
        now = utc_now()
        try:
            if payload.action == "approve":
                shop_dom.approve(admin.id, now)
            elif payload.action == "reject":
                shop_dom.reject(payload.reason or "")
            elif payload.action == "suspend":
                shop_dom.suspend(payload.reason or "")
            elif payload.action == "restore":
                shop_dom.restore()
            else:
                raise ValidationAppError("Hành động kiểm duyệt không hợp lệ.")
        except DomainRuleError as exc:
            if exc.status_code == 409:
                raise ConflictError(exc.message, code=exc.code)
            raise ValidationAppError(exc.message, code=exc.code)

        shop.status = shop_dom.status
        shop.rejection_reason = shop_dom.rejection_reason
        shop.suspended_reason = shop_dom.suspended_reason
        shop.approved_by = shop_dom.approved_by
        shop.approved_at = shop_dom.approved_at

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
        if product.status != "pending":
            raise ConflictError("Chỉ có thể duyệt hoặc từ chối sản phẩm đang chờ duyệt.", code="INVALID_MODERATION_STATE")
        if payload.action == "approve":
            if not product.shop:
                raise NotFoundError("Không tìm thấy gian hàng sở hữu sản phẩm.")
            shop_dom = ProductMapper.shop_to_domain(product.shop)
            prod_dom = ProductMapper.to_domain(product)
            try:
                published = shop_dom.publish_product(prod_dom)
            except DomainRuleError as exc:
                if exc.status_code == 409:
                    raise ConflictError(exc.message, code=exc.code)
                if exc.status_code == 403:
                    raise ConflictError(exc.message, code=exc.code)
                raise ValidationAppError(exc.message, code=exc.code)
            default_by_sku = {vd.sku: bool(vd.is_default) for vd in prod_dom.variants}
            for v in product.variants:
                v.is_default = default_by_sku.get(v.sku, False)
            primary_by_id = {img.id: img.is_primary for img in prod_dom.images if img.id is not None}
            for img_rec in product.images:
                if img_rec.id in primary_by_id:
                    img_rec.is_primary = primary_by_id[img_rec.id]
            product.specs_json = json.dumps(prod_dom.specs, ensure_ascii=False)
            product.status = "approved" if published else "pending"
            product.rejection_reason = None
            if published:
                product.approved_at = utc_now()
        elif payload.action == "reject":
            if not payload.reason or len(payload.reason.strip()) < 3:
                raise ValidationAppError("Vui lòng nhập lý do từ chối sản phẩm.")
            product.status = "rejected"
            product.rejection_reason = payload.reason.strip()
        else:
            raise ValidationAppError("Hành động kiểm duyệt sản phẩm không hợp lệ.")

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
        begin_write(self.db, restart=True)
        try:
            o = self.repo.get_order_by_id(order_id)
            if not o:
                raise NotFoundError("Không tìm thấy đơn hàng.")

            ship_dom = ShippingMapper.to_domain(o)
            ship_rec = o.shipment_record
            if ship_rec is None:
                ship_rec = ShipmentRecord(order_id=o.id, status=o.shipment_status)
                self.repo.add(ship_rec)
                self.db.flush()
                o.shipment_record = ship_rec

            now = utc_now()
            try:
                if payload.outcome == "delivered":
                    ship_dom.mark_delivered(admin.id, payload.note, now)
                    o.shipment_status = "delivered"
                    o.order_status = "delivered"
                    o.delivered_at = now
                    o.settlement_status = "pending_window"
                    ship_rec.status = "delivered"
                    ship_rec.delivery_attempts = ship_dom.delivery_attempts
                    ship_rec.delivered_at = now
                    ev_desc = payload.note or "Giao hàng thành công đến người nhận"
                elif payload.outcome == "delivery_failed":
                    ship_dom.mark_delivery_failed(admin.id, payload.note, now)
                    # Do NOT restock or refund on delivery_failed; wait for redeliver or return_to_sender + seller inspection!
                    o.shipment_status = "delivery_failed"
                    o.order_status = "delivery_failed"
                    ship_rec.status = "delivery_failed"
                    ship_rec.delivery_attempts = ship_dom.delivery_attempts
                    ev_desc = payload.note or "Giao hàng thất bại — chờ chọn giao lại hoặc chuyển hoàn"
                elif payload.outcome == "redeliver":
                    ship_dom.schedule_redelivery(admin.id, payload.note, now)
                    o.shipment_status = "in_transit"
                    o.order_status = "handed_over"
                    ship_rec.status = "in_transit"
                    ev_desc = payload.note or "Đang tiến hành giao lại cho người mua"
                elif payload.outcome == "return_to_sender":
                    ship_dom.start_return_to_sender(admin.id, payload.note, now)
                    # Still NO restock until seller receives & inspects returned parcel!
                    o.shipment_status = "returning_to_seller"
                    o.order_status = "delivery_failed"
                    ship_rec.status = "returning_to_seller"
                    ev_desc = payload.note or "Đang chuyển hoàn kiện hàng về cho gian hàng kiểm tra"
                else:
                    raise ValidationAppError("Trạng thái mô phỏng giao nhận không hợp lệ.")
            except DomainRuleError as exc:
                raise ConflictError(exc.message, code=exc.code)

            self.repo.add(
                ShipmentEvent(
                    order_id=o.id,
                    shipment_id=ship_rec.id,
                    status=ship_rec.status,
                    description=ev_desc,
                    tracking_code=ship_rec.tracking_code,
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
        except Exception:
            self.db.rollback()
            raise

    def resolve_ticket(self, admin: User, ticket_id: int, payload: SupportTicketResolveRequest):
        t = self.repo.get_ticket(ticket_id)
        if not t:
            raise NotFoundError("Không tìm thấy phiếu hỗ trợ.")
        ticket_dom = SupportMapper.ticket_to_domain(t)
        reply = (payload.admin_reply or "").strip()
        already_same_last_msg = ticket_dom.has_matching_latest_admin_message(reply)

        try:
            if payload.status == "resolved":
                ticket_dom.resolve(reply)
                admin_msg_dom = DomainSupportMessage(
                    id=None,
                    ticket_id=t.id,
                    sender_id=admin.id,
                    sender_role=admin.role,
                    body=ticket_dom.admin_reply or reply,
                )
            else:
                if len(reply) < 3:
                    raise ValidationAppError("Cần nhập nội dung phản hồi cho khách.")
                admin_msg_dom = DomainSupportMessage(
                    id=None,
                    ticket_id=t.id,
                    sender_id=admin.id,
                    sender_role=admin.role,
                    body=reply,
                )
                ticket_dom.add_message(admin_msg_dom)
                ticket_dom.status = payload.status
        except DomainRuleError as exc:
            if exc.status_code == 409:
                raise ConflictError(exc.message, code=exc.code)
            raise ValidationAppError(exc.message, code=exc.code)

        t.status = ticket_dom.status
        t.admin_reply = ticket_dom.admin_reply
        t.resolved_by = admin.id
        if admin_msg_dom.is_from_admin() and not already_same_last_msg:
            self.repo.add(
                SupportMessage(
                    ticket_id=t.id,
                    sender_id=admin.id,
                    sender_role=admin.role,
                    body=admin_msg_dom.body,
                )
            )
        self.repo.add_audit(
            actor_id=admin.id,
            actor_role=admin.role,
            action="support_ticket_resolved" if t.status == "resolved" else "support_ticket_updated",
            entity_type="support_ticket",
            entity_id=t.id,
            detail_json=json.dumps({"status": t.status}),
        )
        self.db.commit()
        return self.repo.get_ticket(t.id)

    def get_reports(self, admin: User | None = None) -> dict:
        rep_repo = ReportRepository(self.db)
        raw = rep_repo.get_reports()
        fin = SettlementService.summarize_financial_rows(raw["delivered_rows"], raw["merch_refund_map"])
        admin_stats = {
            "approved_shop_count": 0,
            "approved_product_count": 0,
            "resolved_ticket_count": 0,
            "processed_refund_count": 0,
            "settlement_count": 0,
        }
        if admin is not None:
            raw_admin_stats = rep_repo.admin_activity_stats(admin.id)
            admin_dom = account_from_record(admin, admin_stats=raw_admin_stats)
            if isinstance(admin_dom, DomainAdministrator):
                admin_stats = {
                    "approved_shop_count": admin_dom.approved_shop_count or 0,
                    "approved_product_count": admin_dom.approved_product_count or 0,
                    "resolved_ticket_count": admin_dom.resolved_ticket_count or 0,
                    "processed_refund_count": admin_dom.processed_refund_count or 0,
                    "settlement_count": admin_dom.settlement_count or 0,
                }
        return {
            "gmv": raw["gross_gmv"],
            "gross_gmv": raw["gross_gmv"],
            "collected_revenue": fin["collected_revenue"],
            "delivered_gmv": fin["collected_revenue"],
            "net_revenue": fin["net_revenue"],
            "refund_total": raw["refund_total"],
            "merchandise_refund_total": raw["merchandise_refund_total"],
            "shipping_refund_total": raw["shipping_refund_total"],
            "collected_shipping_total": fin["collected_shipping_total"],
            "estimated_platform_fee": fin["estimated_platform_fee"],
            "settled_platform_fee": raw["settled_platform_fee"],
            "platform_fee_total": fin["estimated_platform_fee"],
            "expected_seller_net": fin["expected_seller_net"],
            "payout_total": raw["payout_total"],
            "total_orders": raw["total_orders"],
            "pending_shops": raw["pending_shops"],
            "pending_products": raw["pending_products"],
            "unknown_payments": raw["unknown_payments"],
            "open_returns": raw["open_returns"],
            "failed_refunds": raw["failed_refunds"],
            **admin_stats,
        }
