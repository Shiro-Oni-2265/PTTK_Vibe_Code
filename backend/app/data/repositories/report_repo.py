from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from app.data.entities.catalog import Product, ProductVariant, Shop
from app.data.entities.commerce import AuditLog, Order, Refund, ReturnRequest, Settlement, SupportTicket


OPEN_RETURN_FILTER = ("requested", "seller_responded", "authorized", "shipped", "received")


class ReportRepository:
    def __init__(self, db: Session):
        self.db = db

    def seller_activity_stats(self, shop_id: int) -> dict[str, int]:
        active_listing_count = int(
            self.db.scalar(
                select(func.count(Product.id)).where(
                    Product.shop_id == shop_id,
                    Product.status == "approved",
                    Product.is_archived == False,
                    exists(
                        select(1).where(
                            ProductVariant.product_id == Product.id,
                            ProductVariant.is_active == True,
                        )
                    ),
                )
            )
            or 0
        )
        pending_order_count = int(
            self.db.scalar(
                select(func.count(Order.id)).where(
                    Order.shop_id == shop_id,
                    Order.order_status.in_(["placed", "confirmed", "packing"]),
                )
            )
            or 0
        )
        return {
            "active_listing_count": active_listing_count,
            "pending_order_count": pending_order_count,
        }

    def admin_activity_stats(self, admin_id: int) -> dict[str, int]:
        direct_shop_ids = {
            str(sid)
            for (sid,) in self.db.execute(select(Shop.id).where(Shop.approved_by == admin_id)).all()
        }
        audit_shop_ids = {
            str(eid)
            for (eid,) in self.db.execute(
                select(func.distinct(AuditLog.entity_id)).where(
                    AuditLog.actor_id == admin_id,
                    AuditLog.entity_type == "shop",
                    AuditLog.action == "shop_approve",
                )
            ).all()
            if eid is not None
        }
        approved_shop_count = len(direct_shop_ids | audit_shop_ids)

        approved_product_count = int(
            self.db.scalar(
                select(func.count(func.distinct(AuditLog.entity_id))).where(
                    AuditLog.actor_id == admin_id,
                    AuditLog.entity_type == "product",
                    AuditLog.action == "product_approve",
                )
            )
            or 0
        )
        resolved_ticket_count = int(
            self.db.scalar(
                select(func.count(SupportTicket.id)).where(
                    SupportTicket.resolved_by == admin_id,
                    SupportTicket.status == "resolved",
                )
            )
            or 0
        )
        processed_refund_count = int(
            self.db.scalar(
                select(func.count(Refund.id)).where(
                    Refund.processed_by == admin_id,
                    Refund.status == "succeeded",
                )
            )
            or 0
        )
        settlement_count = int(
            self.db.scalar(
                select(func.count(Settlement.id)).where(
                    Settlement.settled_by == admin_id,
                    Settlement.status == "settled",
                )
            )
            or 0
        )
        return {
            "approved_shop_count": approved_shop_count,
            "approved_product_count": approved_product_count,
            "resolved_ticket_count": resolved_ticket_count,
            "processed_refund_count": processed_refund_count,
            "settlement_count": settlement_count,
        }

    def _delivered_paid_order_rows(self, shop_id: int | None = None) -> tuple[list[tuple[int, int, int]], dict[int, int]]:
        stmt = select(
            Order.id,
            (Order.subtotal - Order.voucher_discount).label("net_goods"),
            Order.shipping_fee,
        ).where(
            Order.order_status.in_(["delivered", "return_requested", "returned"]),
            Order.shipment_status == "delivered",
            Order.payment_status.in_(["paid", "partially_refunded", "refunded"]),
            or_(Order.payment_method != "cod", Order.cod_collected_at.is_not(None)),
        )
        if shop_id is not None:
            stmt = stmt.where(Order.shop_id == shop_id)
        rows = [(int(r[0]), max(0, int(r[1] or 0)), int(r[2] or 0)) for r in self.db.execute(stmt).all()]
        if not rows:
            return [], {}
        oids = [r[0] for r in rows]
        ref_rows = self.db.execute(
            select(Refund.order_id, func.coalesce(func.sum(Refund.merchandise_amount), 0))
            .where(Refund.order_id.in_(oids), Refund.status == "succeeded")
            .group_by(Refund.order_id)
        ).all()
        merch_refund_by_order = {int(oid): int(amt or 0) for oid, amt in ref_rows}
        return rows, merch_refund_by_order

    def seller_raw_financials(self, shop: Shop) -> dict:
        total_products = int(
            self.db.scalar(
                select(func.count(Product.id)).where(Product.shop_id == shop.id, Product.is_archived == False)
            )
            or 0
        )
        approved_products = int(
            self.db.scalar(
                select(func.count(Product.id)).where(
                    Product.shop_id == shop.id, Product.status == "approved", Product.is_archived == False
                )
            )
            or 0
        )
        activity = self.seller_activity_stats(shop.id)
        total_orders = int(self.db.scalar(select(func.count(Order.id)).where(Order.shop_id == shop.id)) or 0)
        gross_gmv = int(
            self.db.scalar(
                select(func.coalesce(func.sum(Order.subtotal - Order.voucher_discount), 0)).where(
                    Order.shop_id == shop.id,
                    Order.order_status != "cancelled",
                )
            )
            or 0
        )
        delivered_rows, merch_refund_map = self._delivered_paid_order_rows(shop.id)
        refund_agg = self.db.execute(
            select(
                func.coalesce(func.sum(Refund.amount), 0),
                func.coalesce(func.sum(Refund.merchandise_amount), 0),
                func.coalesce(func.sum(Refund.shipping_amount), 0),
            )
            .join(Order, Refund.order_id == Order.id)
            .where(Order.shop_id == shop.id, Refund.status == "succeeded")
        ).one()
        settlement_agg = self.db.execute(
            select(
                func.coalesce(func.sum(Settlement.net_payout_amount), 0),
                func.coalesce(func.sum(Settlement.platform_fee), 0),
            ).where(Settlement.shop_id == shop.id, Settlement.status == "settled")
        ).one()
        open_returns = int(
            self.db.scalar(
                select(func.count(ReturnRequest.id))
                .join(Order, ReturnRequest.order_id == Order.id)
                .where(Order.shop_id == shop.id, ReturnRequest.status.in_(OPEN_RETURN_FILTER))
            )
            or 0
        )
        failed_refunds = int(
            self.db.scalar(
                select(func.count(Refund.id))
                .join(Order, Refund.order_id == Order.id)
                .where(Order.shop_id == shop.id, Refund.status.in_(["failed", "pending"]))
            )
            or 0
        )
        return {
            "shop_id": shop.id,
            "shop_name": shop.name,
            "shop_status": shop.status,
            "rejection_reason": shop.rejection_reason,
            "suspended_reason": shop.suspended_reason,
            "total_products": total_products,
            "approved_products": approved_products,
            "active_listing_count": activity["active_listing_count"],
            "pending_order_count": activity["pending_order_count"],
            "total_orders": total_orders,
            "pending_orders": activity["pending_order_count"],
            "gross_gmv": gross_gmv,
            "delivered_rows": delivered_rows,
            "merch_refund_map": merch_refund_map,
            "refund_total": int(refund_agg[0] or 0),
            "merchandise_refund_total": int(refund_agg[1] or 0),
            "shipping_refund_total": int(refund_agg[2] or 0),
            "settled_payout": int(settlement_agg[0] or 0),
            "settled_platform_fee": int(settlement_agg[1] or 0),
            "open_returns": open_returns,
            "failed_refunds": failed_refunds,
        }

    def seller_totals(self, shop: Shop) -> dict:
        return self.seller_raw_financials(shop)

    def get_reports(self) -> dict:
        gross_gmv = int(
            self.db.scalar(
                select(func.coalesce(func.sum(Order.subtotal - Order.voucher_discount), 0)).where(
                    Order.order_status != "cancelled"
                )
            )
            or 0
        )
        delivered_rows, merch_refund_map = self._delivered_paid_order_rows(None)
        refund_agg = self.db.execute(
            select(
                func.coalesce(func.sum(Refund.amount), 0),
                func.coalesce(func.sum(Refund.merchandise_amount), 0),
                func.coalesce(func.sum(Refund.shipping_amount), 0),
            ).where(Refund.status == "succeeded")
        ).one()
        settlement_agg = self.db.execute(
            select(
                func.coalesce(func.sum(Settlement.net_payout_amount), 0),
                func.coalesce(func.sum(Settlement.platform_fee), 0),
            ).where(Settlement.status == "settled")
        ).one()
        total_orders = int(self.db.scalar(select(func.count(Order.id))) or 0)
        pending_shops = int(
            self.db.scalar(select(func.count(Shop.id)).where(Shop.status == "pending")) or 0
        )
        pending_products = int(
            self.db.scalar(select(func.count(Product.id)).where(Product.status == "pending", Product.is_archived == False)) or 0
        )
        unknown_payments = int(
            self.db.scalar(select(func.count(Order.id)).where(Order.payment_status == "unknown")) or 0
        )
        open_returns = int(
            self.db.scalar(
                select(func.count(ReturnRequest.id)).where(ReturnRequest.status.in_(OPEN_RETURN_FILTER))
            )
            or 0
        )
        failed_refunds = int(
            self.db.scalar(
                select(func.count(Refund.id)).where(Refund.status.in_(["failed", "pending"]))
            )
            or 0
        )
        return {
            "gross_gmv": gross_gmv,
            "delivered_rows": delivered_rows,
            "merch_refund_map": merch_refund_map,
            "refund_total": int(refund_agg[0] or 0),
            "merchandise_refund_total": int(refund_agg[1] or 0),
            "shipping_refund_total": int(refund_agg[2] or 0),
            "payout_total": int(settlement_agg[0] or 0),
            "settled_platform_fee": int(settlement_agg[1] or 0),
            "total_orders": total_orders,
            "pending_shops": pending_shops,
            "pending_products": pending_products,
            "unknown_payments": unknown_payments,
            "open_returns": open_returns,
            "failed_refunds": failed_refunds,
        }
