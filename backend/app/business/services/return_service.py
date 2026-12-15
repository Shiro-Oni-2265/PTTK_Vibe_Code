import json

from datetime import timedelta
from sqlalchemy.orm import Session

from app.business.dto.commerce import (
    AdminReturnResolveRequest,
    CreateReturnRequest,
    ReturnProgressRequest,
    ReturnRequestOut,
    SellerReturnResponseRequest,
)
from app.business.services.order_service import RETURN_WINDOW_DAYS, build_return_out
from app.business.services.upload_service import evidence_path
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.time_utils import ensure_utc, utc_now
from app.data.entities.catalog import InventoryAdjustment
from app.data.entities.commerce import PaymentEvent, ReturnRequest
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository


class ReturnService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.cat_repo = CatalogRepository(db)

    def create_return_request(self, user: User, order_id: int, payload: CreateReturnRequest) -> ReturnRequestOut:
        o = self.repo.get_order_by_id(order_id)
        if not o or o.customer_id != user.id:
            raise ForbiddenError("Bạn không có quyền yêu cầu trả hàng cho đơn này.")
        if o.order_status != "delivered" or o.delivered_at is None:
            raise ConflictError("Chỉ có thể yêu cầu trả hàng sau khi đơn đã giao thành công.", code="INVALID_ORDER_STATE")
        if o.settlement_status == "settled":
            raise ConflictError("Đơn hàng đã được quyết toán, không thể mở yêu cầu trả hàng.", code="ALREADY_SETTLED")
        if (utc_now() - ensure_utc(o.delivered_at)) > timedelta(days=RETURN_WINDOW_DAYS):
            raise ConflictError("Đã quá thời hạn 7 ngày kể từ lúc giao hàng.", code="RETURN_WINDOW_EXPIRED")
        if o.return_request is not None:
            raise ConflictError("Đơn hàng này đã có yêu cầu trả hàng.", code="RETURN_EXISTS")

        for url in payload.evidence_images:
            evidence_path(user.id, url)
        rr = ReturnRequest(
            order_id=o.id,
            customer_id=user.id,
            reason=payload.reason.strip(),
            evidence_images_json=json.dumps(payload.evidence_images, ensure_ascii=False),
            status="requested",
            refund_amount=o.total_amount,
        )
        o.order_status = "return_requested"
        o.settlement_status = "blocked"
        self.repo.add(rr)
        self.db.flush()
        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="return_requested",
            entity_type="return_request",
            entity_id=rr.id,
            detail_json=json.dumps({"order_id": o.id}, ensure_ascii=False),
        )
        self.db.commit()
        self.repo.refresh(rr)
        return build_return_out(rr)

    def seller_respond_return(self, user: User, return_id: int, payload: SellerReturnResponseRequest) -> ReturnRequestOut:
        shop = self.cat_repo.get_shop_by_owner(user.id)
        if not shop:
            raise NotFoundError("Không tìm thấy gian hàng.")
        rr = self.repo.get_return(return_id)
        if not rr or rr.order.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền phản hồi yêu cầu trả hàng này.")
        if rr.status not in ("requested", "seller_responded"):
            raise ConflictError("Yêu cầu trả hàng đã được xử lý xong.", code="RETURN_CLOSED")

        rr.seller_response = payload.response.strip()
        rr.seller_responded_at = utc_now()
        rr.status = "seller_responded"
        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="seller_return_responded",
            entity_type="return_request",
            entity_id=rr.id,
        )
        self.db.commit()
        self.repo.refresh(rr)
        return build_return_out(rr)

    def progress_return(self, user: User, return_id: int, payload: ReturnProgressRequest) -> ReturnRequestOut:
        rr = self.repo.get_return(return_id)
        if not rr:
            raise NotFoundError("Không tìm thấy yêu cầu trả hàng.")
        seller = user.role == "seller" and rr.order.shop.owner_id == user.id
        note = payload.note.strip()
        if payload.action == "authorize":
            allowed = seller or user.role == "admin"
            previous, target = ("requested", "seller_responded"), "authorized"
        elif payload.action == "ship":
            allowed = user.id == rr.customer_id
            previous, target = ("authorized",), "shipped"
        else:
            allowed = seller
            previous, target = ("shipped",), "received"
        if not allowed:
            raise ForbiddenError("Bạn không thể thực hiện bước trả hàng này.")
        if rr.status not in previous:
            raise ConflictError("Trạng thái trả hàng đã thay đổi. Vui lòng tải lại.", code="INVALID_RETURN_STATE")
        if payload.action != "receive" and len(note) < 3:
            raise ValidationAppError("Cần nhập hướng dẫn gửi hàng hoặc mã vận đơn.")
        if payload.action == "authorize":
            rr.instructions = note
        elif payload.action == "ship":
            rr.tracking = note
        rr.status = target
        self.repo.add_audit(actor_id=user.id, actor_role=user.role, action=f"return_{target}",
                            entity_type="return_request", entity_id=rr.id,
                            detail_json=json.dumps({"note": note}, ensure_ascii=False))
        self.db.commit()
        self.repo.refresh(rr)
        return build_return_out(rr)

    def resolve_return(self, admin: User, return_id: int, payload: AdminReturnResolveRequest):
        rr = self.repo.get_return(return_id)
        if not rr:
            raise NotFoundError("Không tìm thấy yêu cầu trả hàng.")
        o = self.repo.get_order_by_id(rr.order_id)
        if rr.status in ("refunded", "rejected"):
            # Guard against duplicate refund/restock
            return build_return_out(rr)

        if rr.status == "shipped" or (payload.action == "approve_refund" and rr.status != "received"):
            raise ConflictError("Gian hàng cần xác nhận đã nhận kiện trả trước khi kiểm hàng.",
                                code="RETURN_NOT_RECEIVED")
        if len(payload.inspection_note.strip()) < 3:
            raise ValidationAppError("Cần ghi rõ kết quả xử lý.")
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
                self.repo.add(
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
                    self.cat_repo.restock(it.variant_id, it.quantity)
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
        self.repo.refresh(rr)
        return build_return_out(rr)
