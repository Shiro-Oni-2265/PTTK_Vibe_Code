import json

from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.business.dto.commerce import AdminPayoutRequest
from app.data.entities.commerce import Order
from app.core.exceptions import ConflictError, NotFoundError
from app.core.time_utils import ensure_utc, utc_now
from app.data.entities.commerce import Settlement
from app.data.entities.user import User
from app.data.repositories.commerce_repo import CommerceRepository


RETURN_WINDOW_DAYS = 7


class SettlementService:
    @staticmethod
    def eligibility(o: Order, now: datetime) -> tuple[datetime | None, str | None]:
        end = ensure_utc(o.delivered_at) + timedelta(days=RETURN_WINDOW_DAYS) if o.delivered_at else None
        if o.settlement_status == "settled":
            return end, "Đã quyết toán."
        if o.order_status in ("cancelled", "returned"):
            return end, "Đơn đã hủy hoặc hoàn hàng."
        if o.return_request and o.return_request.status != "rejected":
            return end, "Đang xử lý trả hàng."
        if not end or o.order_status != "delivered" or o.shipment_status != "delivered":
            return end, "Chưa giao hàng thành công."
        if o.payment_status != "paid" or (o.payment_method == "cod" and not o.cod_collected_at):
            return end, "Chưa xác nhận thu tiền."
        if now <= end:
            return end, "Chưa hết hạn trả hàng 7 ngày."
        return end, None

    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)

    def create_payout(self, admin: User, order_id: int, payload: AdminPayoutRequest):
        o = self.repo.get_order_by_id(order_id)
        if not o:
            raise NotFoundError("Không tìm thấy đơn hàng.")
        if o.settlement is not None or o.settlement_status == "settled":
            raise ConflictError("Đơn hàng này đã được quyết toán trước đó.", code="ALREADY_SETTLED")
        _, reason = self.eligibility(o, utc_now())
        if reason:
            raise ConflictError(reason, code="PAYOUT_NOT_ELIGIBLE")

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
        self.repo.add(settlement)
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
