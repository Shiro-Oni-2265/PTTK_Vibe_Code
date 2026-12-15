from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.data.entities.catalog import Product, Shop
from app.data.entities.commerce import Order, ReturnRequest, Settlement


class ReportRepository:
    def __init__(self, db: Session):
        self.db = db

    def seller_totals(self, shop: Shop) -> dict:
        total_products = int(self.db.scalar(select(func.count(Product.id)).where(Product.shop_id == shop.id)) or 0)
        approved_products = int(
            self.db.scalar(select(func.count(Product.id)).where(Product.shop_id == shop.id, Product.status == "approved")) or 0
        )
        total_orders = int(self.db.scalar(select(func.count(Order.id)).where(Order.shop_id == shop.id)) or 0)
        pending_orders = int(
            self.db.scalar(
                select(func.count(Order.id)).where(Order.shop_id == shop.id, Order.order_status.in_(["placed", "confirmed", "packing"]))
            )
            or 0
        )
        delivered_revenue = int(
            self.db.scalar(
                select(func.coalesce(func.sum(Order.subtotal), 0)).where(Order.shop_id == shop.id, Order.order_status == "delivered")
            )
            or 0
        )
        settled_payout = int(
            self.db.scalar(select(func.coalesce(func.sum(Settlement.net_payout_amount), 0)).where(Settlement.shop_id == shop.id)) or 0
        )
        open_returns = int(
            self.db.scalar(
                select(func.count(ReturnRequest.id))
                .join(Order, ReturnRequest.order_id == Order.id)
                .where(Order.shop_id == shop.id, ReturnRequest.status.notin_(["rejected", "refunded"]))
            )
            or 0
        )
        return {
            "shop_id": shop.id,
            "shop_name": shop.name,
            "shop_status": shop.status,
            "total_products": total_products,
            "approved_products": approved_products,
            "total_orders": total_orders,
            "pending_orders": pending_orders,
            "delivered_revenue": delivered_revenue,
            "settled_payout": settled_payout,
            "open_returns": open_returns,
        }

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
                select(func.count(ReturnRequest.id)).where(ReturnRequest.status.notin_(["rejected", "refunded"]))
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
