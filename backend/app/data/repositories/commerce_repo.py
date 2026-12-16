from datetime import datetime
from sqlalchemy import and_, desc, func, or_, select, update
from sqlalchemy.orm import selectinload

from app.core.time_utils import utc_now
from app.data.entities.catalog import Product, ProductVariant, Shop
from app.data.entities.commerce import (
    AuditLog,
    CartItem,
    CheckoutGroup,
    CheckoutIdempotency,
    Order,
    OrderItem,
    PaymentAttemptRecord,
    PaymentEvent,
    PaymentRecord,
    Refund,
    ReturnItem,
    ReturnRequest,
    Review,
    Settlement,
    ShipmentEvent,
    ShipmentRecord,
    SupportMessage,
    SupportTicket,
    Voucher,
    VoucherUsage,
)
from app.data.repositories.base import Repository


class CommerceRepository(Repository[
    CartItem
    | CheckoutGroup
    | CheckoutIdempotency
    | Order
    | OrderItem
    | PaymentRecord
    | PaymentAttemptRecord
    | PaymentEvent
    | Refund
    | ShipmentRecord
    | ShipmentEvent
    | ReturnRequest
    | ReturnItem
    | Settlement
    | Review
    | SupportTicket
    | SupportMessage
    | AuditLog
    | Voucher
    | VoucherUsage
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

    def select_shop_cart_items(self, user_id: int, shop_id: int, selected: bool) -> None:
        shop_variant_ids = select(ProductVariant.id).join(Product, ProductVariant.product_id == Product.id).where(Product.shop_id == shop_id)
        self.db.execute(
            update(CartItem)
            .where(CartItem.user_id == user_id, CartItem.variant_id.in_(shop_variant_ids))
            .values(selected=selected)
        )

    def delete_cart_item(self, item: CartItem) -> None:
        self.db.delete(item)

    # Vouchers & Usages
    def list_shop_vouchers(self, shop_id: int, *, active_only: bool = False) -> list[Voucher]:
        stmt = select(Voucher).where(Voucher.shop_id == shop_id)
        if active_only:
            stmt = stmt.where(Voucher.is_active == True)
        stmt = stmt.order_by(desc(Voucher.created_at), desc(Voucher.id))
        return list(self.db.scalars(stmt).all())

    def get_voucher_by_id(self, voucher_id: int) -> Voucher | None:
        return self.db.get(Voucher, voucher_id)

    def get_shop_voucher_by_code(self, shop_id: int, code: str) -> Voucher | None:
        return self.db.scalar(
            select(Voucher).where(Voucher.shop_id == shop_id, Voucher.code == code.strip().upper())
        )

    def count_user_voucher_usage(self, voucher_id: int, user_id: int) -> int:
        return int(
            self.db.scalar(
                select(func.count(VoucherUsage.id)).where(
                    VoucherUsage.voucher_id == voucher_id,
                    VoucherUsage.user_id == user_id,
                    VoucherUsage.status.in_(["reserved", "used"]),
                )
            )
            or 0
        )

    def reserve_voucher_slot(self, voucher_id: int) -> bool:
        return self.db.execute(
            update(Voucher)
            .where(
                Voucher.id == voucher_id,
                Voucher.is_active == True,
                Voucher.used_count < Voucher.usage_limit_total,
            )
            .values(used_count=Voucher.used_count + 1)
        ).rowcount == 1

    def release_voucher_slot(self, voucher_id: int) -> None:
        self.db.execute(
            update(Voucher)
            .where(Voucher.id == voucher_id, Voucher.used_count > 0)
            .values(used_count=Voucher.used_count - 1)
        )

    def get_voucher_usage_for_order(self, order_id: int) -> VoucherUsage | None:
        return self.db.scalar(select(VoucherUsage).where(VoucherUsage.order_id == order_id))

    # Idempotency & Checkout groups
    def get_idempotency(self, user_id: int, key: str) -> CheckoutIdempotency | None:
        return self.db.scalar(
            select(CheckoutIdempotency).where(
                CheckoutIdempotency.user_id == user_id,
                CheckoutIdempotency.idempotency_key == key,
            )
        )

    def get_checkout_group(self, group_id: str) -> CheckoutGroup | None:
        return self.db.get(CheckoutGroup, group_id)

    # Orders
    def _order_options(self):
        return (
            selectinload(Order.items).selectinload(OrderItem.review),
            selectinload(Order.items).selectinload(OrderItem.return_items),
            selectinload(Order.shop),
            selectinload(Order.customer),
            selectinload(Order.payment_record).selectinload(PaymentRecord.attempts),
            selectinload(Order.shipment_record),
            selectinload(Order.payment_events),
            selectinload(Order.shipment_events),
            selectinload(Order.return_requests).selectinload(ReturnRequest.items).selectinload(ReturnItem.order_item),
            selectinload(Order.refunds),
            selectinload(Order.settlement),
            selectinload(Order.voucher_usage),
        )

    def get_order_by_id(self, order_id: int) -> Order | None:
        return self.db.scalar(
            select(Order)
            .options(*self._order_options())
            .where(Order.id == order_id)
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

    def get_orders_by_group(self, group_id: str) -> list[Order]:
        return list(
            self.db.scalars(
                select(Order)
                .options(*self._order_options())
                .where(Order.checkout_group_id == group_id)
                .order_by(Order.id.asc())
            ).all()
        )

    def list_overdue_failed_orders(self, now: datetime, fallback_cutoff: datetime) -> list[Order]:
        return list(
            self.db.scalars(
                select(Order)
                .options(*self._order_options())
                .where(
                    Order.order_status == "pending_payment",
                    Order.payment_status == "failed",
                    or_(
                        and_(Order.payment_expires_at.is_not(None), Order.payment_expires_at < now),
                        Order.created_at < fallback_cutoff,
                    ),
                )
                .order_by(Order.id.asc())
                .execution_options(populate_existing=True)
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

    def list_shop_orders(
        self,
        shop_id: int,
        status: str | None = None,
        q: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[Order]:
        stmt = (
            select(Order)
            .options(*self._order_options())
            .where(Order.shop_id == shop_id)
            .order_by(desc(Order.created_at), desc(Order.id))
        )
        if status:
            stmt = stmt.where(Order.order_status == status)
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(Order.order_code.ilike(like))
        if date_from is not None:
            stmt = stmt.where(Order.created_at >= date_from)
        if date_to is not None:
            stmt = stmt.where(Order.created_at < date_to)
        return list(self.db.scalars(stmt).all())

    def list_all_orders_admin(
        self,
        order_status: str | None = None,
        payment_status: str | None = None,
        q: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[Order]:
        stmt = (
            select(Order)
            .join(Shop, Order.shop_id == Shop.id)
            .options(*self._order_options())
            .order_by(desc(Order.created_at), desc(Order.id))
        )
        if order_status:
            stmt = stmt.where(Order.order_status == order_status)
        if payment_status:
            stmt = stmt.where(Order.payment_status == payment_status)
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(Order.order_code.ilike(like), Shop.name.ilike(like), Order.checkout_group_id.ilike(like)))
        if date_from is not None:
            stmt = stmt.where(Order.created_at >= date_from)
        if date_to is not None:
            stmt = stmt.where(Order.created_at < date_to)
        return list(self.db.scalars(stmt).all())

    # Reviews
    def get_review_by_id(self, review_id: int) -> Review | None:
        return self.db.scalar(
            select(Review)
            .options(selectinload(Review.customer), selectinload(Review.order_item))
            .where(Review.id == review_id)
        )

    def list_product_reviews(self, product_id: int) -> list[Review]:
        return list(
            self.db.scalars(
                select(Review)
                .options(selectinload(Review.customer), selectinload(Review.order_item))
                .where(Review.product_id == product_id)
                .order_by(desc(Review.created_at))
            ).all()
        )

    # Returns & Refunds
    def get_return(self, return_id: int) -> ReturnRequest | None:
        return self.db.scalar(
            select(ReturnRequest)
            .options(
                selectinload(ReturnRequest.order).selectinload(Order.shop),
                selectinload(ReturnRequest.order).selectinload(Order.items),
                selectinload(ReturnRequest.order).selectinload(Order.refunds),
                selectinload(ReturnRequest.items).selectinload(ReturnItem.order_item),
            )
            .where(ReturnRequest.id == return_id)
        )

    def returned_quantities_by_item(
        self,
        order_id: int,
        *,
        include_open: bool = True,
        statuses: tuple[str, ...] | list[str] | None = None,
    ) -> dict[int, int]:
        if statuses is not None:
            filter_statuses = list(statuses)
        elif include_open:
            filter_statuses = [
                "approved",
                "refunded",
                "requested",
                "seller_responded",
                "authorized",
                "shipped",
                "received",
            ]
        else:
            filter_statuses = ["approved", "refunded"]
        rows = self.db.execute(
            select(ReturnItem.order_item_id, func.coalesce(func.sum(ReturnItem.quantity), 0))
            .join(ReturnRequest, ReturnItem.return_request_id == ReturnRequest.id)
            .where(ReturnRequest.order_id == order_id, ReturnRequest.status.in_(filter_statuses))
            .group_by(ReturnItem.order_item_id)
        ).all()
        return {int(oid): int(qty) for oid, qty in rows}

    def refunded_quantities_by_item(self, order_id: int) -> dict[int, int]:
        return self.returned_quantities_by_item(order_id, statuses=("refunded",))

    def succeeded_merchandise_refunds(self, order_id: int) -> int:
        return int(
            self.db.scalar(
                select(func.coalesce(func.sum(Refund.merchandise_amount), 0)).where(
                    Refund.order_id == order_id,
                    Refund.status == "succeeded",
                )
            )
            or 0
        )

    def list_returns_admin(self, status: str | None = None, q: str | None = None) -> list[ReturnRequest]:
        stmt = (
            select(ReturnRequest)
            .join(Order, ReturnRequest.order_id == Order.id)
            .options(
                selectinload(ReturnRequest.order).selectinload(Order.shop),
                selectinload(ReturnRequest.order).selectinload(Order.refunds),
                selectinload(ReturnRequest.items).selectinload(ReturnItem.order_item),
            )
            .order_by(desc(ReturnRequest.created_at), desc(ReturnRequest.id))
        )
        if status:
            stmt = stmt.where(ReturnRequest.status == status)
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(Order.order_code.ilike(like), ReturnRequest.tracking.ilike(like), ReturnRequest.reason.ilike(like)))
        return list(self.db.scalars(stmt).all())

    def list_returns_shop(self, shop_id: int) -> list[ReturnRequest]:
        return list(
            self.db.scalars(
                select(ReturnRequest)
                .join(Order, ReturnRequest.order_id == Order.id)
                .options(
                    selectinload(ReturnRequest.order).selectinload(Order.shop),
                    selectinload(ReturnRequest.order).selectinload(Order.refunds),
                    selectinload(ReturnRequest.items).selectinload(ReturnItem.order_item),
                )
                .where(Order.shop_id == shop_id)
                .order_by(desc(ReturnRequest.created_at), desc(ReturnRequest.id))
            ).all()
        )

    def get_refund(self, refund_id: int) -> Refund | None:
        return self.db.scalar(
            select(Refund).options(selectinload(Refund.order)).where(Refund.id == refund_id)
        )

    def list_refunds(self, status: str | None = None, q: str | None = None) -> list[Refund]:
        stmt = (
            select(Refund)
            .join(Order, Refund.order_id == Order.id)
            .options(selectinload(Refund.order))
            .order_by(desc(Refund.created_at), desc(Refund.id))
        )
        if status:
            stmt = stmt.where(Refund.status == status)
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(Order.order_code.ilike(like), Refund.reason.ilike(like)))
        return list(self.db.scalars(stmt).all())

    # Support tickets & messages
    def get_ticket(self, ticket_id: int) -> SupportTicket | None:
        return self.db.scalar(
            select(SupportTicket)
            .execution_options(populate_existing=True)
            .options(
                selectinload(SupportTicket.user),
                selectinload(SupportTicket.order),
                selectinload(SupportTicket.messages).selectinload(SupportMessage.sender),
            )
            .where(SupportTicket.id == ticket_id)
        )

    def list_user_tickets(self, user_id: int) -> list[SupportTicket]:
        return list(
            self.db.scalars(
                select(SupportTicket)
                .options(
                    selectinload(SupportTicket.user),
                    selectinload(SupportTicket.order),
                    selectinload(SupportTicket.messages).selectinload(SupportMessage.sender),
                )
                .where(SupportTicket.user_id == user_id)
                .order_by(desc(SupportTicket.updated_at), desc(SupportTicket.id))
            ).all()
        )

    def list_all_tickets(self, status: str | None = None, q: str | None = None) -> list[SupportTicket]:
        stmt = (
            select(SupportTicket)
            .options(
                selectinload(SupportTicket.user),
                selectinload(SupportTicket.order),
                selectinload(SupportTicket.messages).selectinload(SupportMessage.sender),
            )
            .order_by(desc(SupportTicket.updated_at), desc(SupportTicket.id))
        )
        if status:
            stmt = stmt.where(SupportTicket.status == status)
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(SupportTicket.subject.ilike(like), SupportTicket.message.ilike(like)))
        return list(self.db.scalars(stmt).all())

    # Settlements & Audit
    def list_settlements(self, shop_id: int | None = None, q: str | None = None) -> list[Settlement]:
        stmt = (
            select(Settlement)
            .join(Order, Settlement.order_id == Order.id)
            .options(selectinload(Settlement.order), selectinload(Settlement.shop))
            .order_by(desc(Settlement.settled_at), desc(Settlement.id))
        )
        if shop_id is not None:
            stmt = stmt.where(Settlement.shop_id == shop_id)
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(Order.order_code.ilike(like))
        return list(self.db.scalars(stmt).all())

    def list_audit_logs(
        self,
        limit: int = 100,
        q: str | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
    ) -> list[AuditLog]:
        stmt = select(AuditLog)
        if entity_type and entity_type.strip():
            stmt = stmt.where(AuditLog.entity_type == entity_type.strip().lower())
        if entity_id is not None and str(entity_id).strip():
            stmt = stmt.where(AuditLog.entity_id == str(entity_id).strip())
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(AuditLog.action.ilike(like), AuditLog.entity_id.ilike(like), AuditLog.detail_json.ilike(like)))
        stmt = stmt.order_by(desc(AuditLog.created_at), desc(AuditLog.id)).limit(limit)
        return list(self.db.scalars(stmt).all())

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

    def get_order_item(self, item_id: int) -> OrderItem | None:
        return self.db.get(OrderItem, item_id)

    def count_order_items(self, product_id: int):
        return self.db.scalar(select(func.count(OrderItem.id)).where(OrderItem.product_id == product_id))

    def seller_has_evidence(self, owner_id: int, seller_id: int, url: str) -> bool:
        return self.db.scalar(
            select(ReturnRequest.id)
            .join(Order, Order.id == ReturnRequest.order_id)
            .join(Shop, Shop.id == Order.shop_id)
            .where(
                ReturnRequest.customer_id == owner_id,
                Shop.owner_id == seller_id,
                ReturnRequest.evidence_images_json.contains(f'"{url}"', autoescape=True),
            )
            .limit(1)
        ) is not None
