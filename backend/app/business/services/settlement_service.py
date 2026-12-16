import json
from datetime import datetime, timedelta
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.business.domain.cart_order import OPEN_RETURN_STATUSES
from app.business.domain.customer import DomainRuleError
from app.business.domain.settlement import Settlement as DomainSettlement
from app.business.dto.commerce import AdminPayoutRequest
from app.business.mappers import SettlementMapper
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.time_utils import ensure_utc, utc_now
from app.data.database import begin_write
from app.data.entities.commerce import Order, Settlement
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository


RETURN_WINDOW_DAYS = 7
PLATFORM_FEE_PERCENT = 5


class SettlementService:
    @staticmethod
    def summarize_financial_rows(
        delivered_rows: list[tuple[int, int, int]],
        merch_refund_map: dict[int, int],
    ) -> dict[str, int]:
        """Shared Business Layer financial aggregation formula across Admin Reports, Seller Overview, and Settlements."""
        collected_revenue = 0
        collected_shipping_total = 0
        delivered_merchandise_refund = 0
        net_revenue = 0
        estimated_platform_fee = 0
        expected_seller_net = 0
        for oid, order_gross_goods, shipping_fee in delivered_rows:
            collected_revenue += order_gross_goods
            collected_shipping_total += shipping_fee
            refunded_on_order = min(order_gross_goods, max(0, int(merch_refund_map.get(oid, 0))))
            delivered_merchandise_refund += refunded_on_order
            cand_dom = DomainSettlement(
                id=None,
                order_id=oid,
                shop_id=0,
                subtotal=order_gross_goods,
                voucher_discount=0,
                succeeded_merchandise_refund=refunded_on_order,
                fee_percent=PLATFORM_FEE_PERCENT,
            )
            order_payout = cand_dom.net_payout()
            net_revenue += cand_dom.gross_amount
            estimated_platform_fee += cand_dom.platform_fee
            expected_seller_net += order_payout
        return {
            "collected_revenue": collected_revenue,
            "collected_shipping_total": collected_shipping_total,
            "delivered_merchandise_refund": delivered_merchandise_refund,
            "net_revenue": net_revenue,
            "estimated_platform_fee": estimated_platform_fee,
            "expected_seller_net": expected_seller_net,
        }

    @staticmethod
    def net_merchandise_amount(o: Order) -> int:
        refunds = list(getattr(o, "refunds", []) or [])
        if refunds:
            succeeded_merch_refunds = sum(
                int(r.merchandise_amount or 0)
                for r in refunds
                if r.status == "succeeded"
            )
        else:
            # Fallback for legacy refunded returns if refunds list is empty
            succeeded_merch_refunds = sum(
                int(rr.refund_amount or 0)
                for rr in getattr(o, "return_requests", [])
                if rr.status == "refunded"
            )
        return max(0, (o.subtotal - int(getattr(o, "voucher_discount", 0) or 0)) - succeeded_merch_refunds)

    @staticmethod
    def eligibility(o: Order, now: datetime) -> tuple[datetime | None, str | None]:
        end = ensure_utc(o.delivered_at) + timedelta(days=RETURN_WINDOW_DAYS) if o.delivered_at else None
        if o.settlement_status == "settled" or o.settlement is not None:
            return end, "Đã quyết toán."
        if o.order_status in ("cancelled", "returned", "delivery_failed"):
            return end, "Đơn đã hủy hoặc hoàn hàng."
        open_returns = [rr for rr in getattr(o, "return_requests", []) if rr.status in OPEN_RETURN_STATUSES]
        if open_returns:
            return end, "Đang xử lý trả hàng."
        pending_refunds = [rf for rf in getattr(o, "refunds", []) if rf.status != "succeeded"]
        if pending_refunds:
            return end, "Đang có khoản hoàn tiền chưa hoàn tất."
        approved_unrefunded = [rr for rr in getattr(o, "return_requests", []) if rr.status == "approved"]
        if approved_unrefunded:
            return end, "Đang có yêu cầu trả hàng đã duyệt chờ hoàn tiền."
        if not end or o.order_status != "delivered" or o.shipment_status != "delivered":
            return end, "Chưa giao hàng thành công."
        if o.payment_status not in ("paid", "partially_refunded") or (o.payment_method == "cod" and not o.cod_collected_at):
            return end, "Chưa xác nhận thu tiền."
        if now <= end:
            return end, "Chưa hết hạn trả hàng 7 ngày."
        if SettlementService.net_merchandise_amount(o) <= 0:
            return end, "Tiền hàng ròng bằng 0 sau khi hoàn trả."
        return end, None

    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)

    def create_payout(self, admin: User, order_id: int, payload: AdminPayoutRequest):
        begin_write(self.db, restart=True)
        try:
            o = self.repo.get_order_by_id(order_id)
            if not o:
                raise NotFoundError("Không tìm thấy đơn hàng.")
            if o.settlement is not None or o.settlement_status == "settled":
                raise ConflictError("Đơn hàng này đã được quyết toán trước đó.", code="ALREADY_SETTLED")
            now = utc_now()
            _, reason = self.eligibility(o, now)
            if reason:
                raise ConflictError(reason, code="PAYOUT_NOT_ELIGIBLE")

            succeeded_refunds = sum(
                int(r.merchandise_amount or 0)
                for r in getattr(o, "refunds", [])
                if r.status == "succeeded"
            )
            settlement_dom = SettlementMapper.from_order_candidate(
                o,
                succeeded_merch_refund=succeeded_refunds,
                fee_percent=PLATFORM_FEE_PERCENT,
            )
            try:
                settlement_dom.settle(now)
            except DomainRuleError as exc:
                if exc.status_code == 409:
                    raise ConflictError(exc.message, code=exc.code)
                raise ValidationAppError(exc.message, code=exc.code)

            net_merchandise = settlement_dom.gross_amount
            platform_fee = settlement_dom.platform_fee
            net_payout = settlement_dom.net_payout_amount

            settlement = Settlement(
                order_id=o.id,
                shop_id=o.shop_id,
                gross_amount=net_merchandise,
                platform_fee=platform_fee,
                net_payout_amount=net_payout,
                status=settlement_dom.status,
                settled_by=admin.id,
                note=payload.note,
                settled_at=settlement_dom.settled_at,
            )
            o.settlement_status = "settled"
            o.platform_fee = platform_fee
            o.seller_payout_amount = net_payout
            self.repo.add(settlement)
            self.db.flush()
            self.repo.add_audit(
                actor_id=admin.id,
                actor_role=admin.role,
                action="payout_settled",
                entity_type="settlement",
                entity_id=settlement.id,
                detail_json=json.dumps(
                    {
                        "order_id": o.id,
                        "net_merchandise": net_merchandise,
                        "platform_fee": platform_fee,
                        "net_payout": net_payout,
                    }
                ),
            )
            self.db.commit()
            return settlement
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Đơn hàng này đã được quyết toán trước đó.", code="ALREADY_SETTLED")
        except Exception:
            self.db.rollback()
            raise

    def seller_statement(self, user: User) -> dict:
        shop = CatalogRepository(self.db).get_shop_by_owner(user.id)
        if not shop:
            raise NotFoundError("Không tìm thấy gian hàng.")
        settled = self.repo.list_settlements(shop_id=shop.id)
        orders = self.repo.list_shop_orders(shop.id)
        now = utc_now()
        pending_items = []
        settled_items = [
            {
                "id": s.id,
                "order_id": s.order_id,
                "order_code": s.order.order_code if s.order else "",
                "gross_amount": s.gross_amount,
                "platform_fee": s.platform_fee,
                "net_payout_amount": s.net_payout_amount,
                "note": s.note,
                "settled_at": ensure_utc(s.settled_at),
            }
            for s in settled
        ]
        for o in orders:
            if o.settlement_status == "settled" or o.order_status == "cancelled":
                continue
            avail_at, reason = self.eligibility(o, now)
            succeeded_refunds = sum(
                int(r.merchandise_amount or 0)
                for r in getattr(o, "refunds", [])
                if r.status == "succeeded"
            )
            cand_dom = SettlementMapper.from_order_candidate(
                o,
                succeeded_merch_refund=succeeded_refunds,
                fee_percent=PLATFORM_FEE_PERCENT,
            )
            est_payout = cand_dom.net_payout()
            pending_items.append(
                {
                    "order_id": o.id,
                    "order_code": o.order_code,
                    "order_status": o.order_status,
                    "payment_status": o.payment_status,
                    "delivered_at": ensure_utc(o.delivered_at),
                    "payout_available_at": ensure_utc(avail_at),
                    "payout_eligible": reason is None,
                    "block_reason": reason,
                    "subtotal": o.subtotal,
                    "voucher_discount": o.voucher_discount,
                    "net_merchandise_amount": cand_dom.gross_amount,
                    "estimated_platform_fee": cand_dom.platform_fee,
                    "estimated_net_payout": est_payout,
                }
            )
        return {
            "shop_id": shop.id,
            "shop_name": shop.name,
            "settled_total": sum(x["net_payout_amount"] for x in settled_items),
            "platform_fee_total": sum(x["platform_fee"] for x in settled_items),
            "pending_estimated_total": sum(x["estimated_net_payout"] for x in pending_items if x["payout_eligible"]),
            "settlements": settled_items,
            "pending_orders": pending_items,
        }
