from sqlalchemy import desc, select, func
from sqlalchemy.orm import selectinload

from app.data.repositories.base import Repository
from app.data.entities.catalog import Product, ProductVariant, Shop
from app.data.entities.commerce import (
    AuditLog,
    CartItem,
    CheckoutIdempotency,
    Order,
    OrderItem,
    PaymentEvent,
    ShipmentEvent,
    ReturnRequest,
    Review,
    Settlement,
    SupportTicket,
)


class CommerceRepository(Repository[
    CartItem | CheckoutIdempotency | Order | OrderItem | PaymentEvent | ShipmentEvent
    | ReturnRequest | Review | Settlement | SupportTicket | AuditLog
]):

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
            .execution_options(populate_existing=True)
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

    def get_return(self, return_id: int):
        return self.db.get(ReturnRequest, return_id)

    def get_ticket(self, ticket_id: int):
        return self.db.get(SupportTicket, ticket_id)

    def get_order_item(self, item_id: int):
        return self.db.get(OrderItem, item_id)

    def count_order_items(self, product_id: int):
        return self.db.scalar(select(func.count(OrderItem.id)).where(OrderItem.product_id == product_id))

    def seller_has_evidence(self, owner_id: int, seller_id: int, url: str) -> bool:
        return self.db.scalar(
            select(ReturnRequest.id)
            .join(Order, Order.id == ReturnRequest.order_id)
            .join(Shop, Shop.id == Order.shop_id)
            .where(ReturnRequest.customer_id == owner_id, Shop.owner_id == seller_id,
                   ReturnRequest.evidence_images_json.contains(f'"{url}"', autoescape=True))
            .limit(1)
        ) is not None

    def delete_cart_item(self, item: CartItem) -> None:
        self.db.delete(item)
