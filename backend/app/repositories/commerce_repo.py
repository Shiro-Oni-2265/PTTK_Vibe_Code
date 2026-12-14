from datetime import datetime, time, timedelta, timezone

from sqlalchemy import desc, func, select

from app.core.time_utils import VN_TZ, utc_now
from sqlalchemy.orm import Session, selectinload

from app.models.catalog import Product, ProductVariant
from app.models.commerce import (
    AuditLog,
    CartItem,
    CheckoutIdempotency,
    Order,
    OrderItem,
    ReturnRequest,
    Review,
    Settlement,
    SupportTicket,
)


class CommerceRepository:
    def __init__(self, db: Session):
        self.db = db

    # Cart
    def list_cart_items(self, user_id: int) -> list[CartItem]:
        return list(
            self.db.scalars(
                select(CartItem)
                .options(
                    selectinload(CartItem.variant)
                    .selectinload(ProductVariant.product)
                    .selectinload(Product.shop),
                    selectinload(CartItem.variant)
                    .selectinload(ProductVariant.product)
                    .selectinload(Product.images),
                    selectinload(CartItem.variant).selectinload(ProductVariant.product).selectinload(Product.category),
                )
                .where(CartItem.user_id == user_id)
                .order_by(CartItem.created_at.desc(), CartItem.id.desc())
            ).all()
        )

    def get_cart_item(self, user_id: int, variant_id: int) -> CartItem | None:
        return self.db.scalar(
            select(CartItem).where(CartItem.user_id == user_id, CartItem.variant_id == variant_id)
        )

    def get_cart_item_by_id(self, item_id: int, user_id: int) -> CartItem | None:
        return self.db.scalar(
            select(CartItem).where(CartItem.id == item_id, CartItem.user_id == user_id)
        )

    # Idempotency
    def get_idempotency(self, user_id: int, key: str) -> CheckoutIdempotency | None:
        return self.db.scalar(
            select(CheckoutIdempotency).where(
                CheckoutIdempotency.user_id == user_id,
                CheckoutIdempotency.idempotency_key == key,
            )
        )

    # Orders
    def _order_options(self):
        return (
            selectinload(Order.items).selectinload(OrderItem.review),
            selectinload(Order.shop),
            selectinload(Order.customer),
            selectinload(Order.payment_events),
            selectinload(Order.shipment_events),
            selectinload(Order.return_request),
            selectinload(Order.settlement),
        )

    def get_order_by_id(self, order_id: int) -> Order | None:
        return self.db.scalar(
            select(Order).options(*self._order_options()).where(Order.id == order_id)
        )

    def get_orders_by_ids(self, order_ids: list[int]) -> list[Order]:
        if not order_ids:
            return []
        return list(
            self.db.scalars(
                select(Order)
                .options(*self._order_options())
                .where(Order.id.in_(order_ids))
                .order_by(Order.id.asc())
            ).all()
        )

    def list_customer_orders(self, customer_id: int, status: str | None = None) -> list[Order]:
        stmt = (
            select(Order)
            .options(*self._order_options())
            .where(Order.customer_id == customer_id)
            .order_by(desc(Order.created_at), desc(Order.id))
        )
        if status:
            stmt = stmt.where(Order.order_status == status)
        return list(self.db.scalars(stmt).all())

    def list_shop_orders(self, shop_id: int, status: str | None = None) -> list[Order]:
        stmt = (
            select(Order)
            .options(*self._order_options())
            .where(Order.shop_id == shop_id)
            .order_by(desc(Order.created_at), desc(Order.id))
        )
        if status:
            stmt = stmt.where(Order.order_status == status)
        return list(self.db.scalars(stmt).all())

    def list_all_orders_admin(
        self,
        order_status: str | None = None,
        payment_status: str | None = None,
    ) -> list[Order]:
        stmt = (
            select(Order)
            .options(*self._order_options())
            .order_by(desc(Order.created_at), desc(Order.id))
        )
        if order_status:
            stmt = stmt.where(Order.order_status == order_status)
        if payment_status:
            stmt = stmt.where(Order.payment_status == payment_status)
        return list(self.db.scalars(stmt).all())

    def delivery_trend(self, days: int, shop_id: int | None = None) -> list[dict]:
        # SQLite stores timestamps in UTC. Filter on the indexed column before grouping by VN day.
        today = utc_now().astimezone(VN_TZ).date()
        first = today - timedelta(days=days - 1)
        start = datetime.combine(first, time.min, tzinfo=VN_TZ).astimezone(timezone.utc)
        day = func.date(Order.delivered_at, "+7 hours")
        stmt = (
            select(day, func.count(Order.id), func.sum(Order.subtotal))
            .where(Order.order_status == "delivered", Order.delivered_at >= start,
                   Order.delivered_at < start + timedelta(days=days))
            .group_by(day)
        )
        if shop_id is not None:
            stmt = stmt.where(Order.shop_id == shop_id)
        totals = {date: (count, amount) for date, count, amount in self.db.execute(stmt)}
        result = []
        for offset in range(days):
            date = (first + timedelta(days=offset)).isoformat()
            count, amount = totals.get(date, (0, 0))
            result.append({"date": date, "orders": count, "amount": amount})
        return result

    def order_page(
        self, *, shop_id: int | None, status: str | None, code: str, page: int, page_size: int
    ) -> tuple[list[Order], int]:
        filters = []
        if shop_id is not None:
            filters.append(Order.shop_id == shop_id)
        if status == "unknown":
            filters.append(Order.payment_status == "unknown")
        elif status == "cod_due":
            filters.extend([Order.shipment_status == "delivered", Order.payment_method == "cod",
                            Order.payment_status == "unpaid"])
        elif status:
            filters.append(Order.order_status == status)
        if code.strip():
            filters.append(Order.order_code.contains(code.strip().upper(), autoescape=True))
        total = self.db.scalar(select(func.count(Order.id)).where(*filters))
        stmt = (
            select(Order).where(*filters).options(*self._order_options())
            .order_by(desc(Order.created_at), desc(Order.id))
            .offset((page - 1) * page_size).limit(page_size)
        )
        return list(self.db.scalars(stmt)), total

    # Reviews
    def list_product_reviews(self, product_id: int) -> list[Review]:
        return list(
            self.db.scalars(
                select(Review)
                .options(selectinload(Review.customer), selectinload(Review.order_item))
                .where(Review.product_id == product_id)
                .order_by(desc(Review.created_at))
            ).all()
        )

    # Returns
    def list_returns_admin(self, status: str | None = None) -> list[ReturnRequest]:
        stmt = (
            select(ReturnRequest)
            .options(selectinload(ReturnRequest.order).selectinload(Order.shop))
            .order_by(desc(ReturnRequest.created_at))
        )
        if status:
            stmt = stmt.where(ReturnRequest.status == status)
        return list(self.db.scalars(stmt).all())

    def list_returns_shop(self, shop_id: int) -> list[ReturnRequest]:
        return list(
            self.db.scalars(
                select(ReturnRequest)
                .join(Order, ReturnRequest.order_id == Order.id)
                .options(selectinload(ReturnRequest.order))
                .where(Order.shop_id == shop_id)
                .order_by(desc(ReturnRequest.created_at))
            ).all()
        )

    # Support tickets
    def list_user_tickets(self, user_id: int) -> list[SupportTicket]:
        return list(
            self.db.scalars(
                select(SupportTicket)
                .where(SupportTicket.user_id == user_id)
                .order_by(desc(SupportTicket.created_at))
            ).all()
        )

    def list_all_tickets(self) -> list[SupportTicket]:
        return list(
            self.db.scalars(
                select(SupportTicket)
                .options(selectinload(SupportTicket.user))
                .order_by(desc(SupportTicket.created_at))
            ).all()
        )

    # Settlements & Audit
    def list_settlements(self) -> list[Settlement]:
        return list(
            self.db.scalars(
                select(Settlement)
                .options(selectinload(Settlement.order), selectinload(Settlement.shop))
                .order_by(desc(Settlement.settled_at))
            ).all()
        )

    def list_audit_logs(self, limit: int = 100) -> list[AuditLog]:
        return list(
            self.db.scalars(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)).all()
        )

    def add_audit(
        self,
        *,
        actor_id: int | None,
        actor_role: str,
        action: str,
        entity_type: str,
        entity_id: str | int,
        detail_json: str = "{}",
    ) -> AuditLog:
        rec = AuditLog(
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            detail_json=detail_json,
        )
        self.db.add(rec)
        self.db.flush()
        return rec
