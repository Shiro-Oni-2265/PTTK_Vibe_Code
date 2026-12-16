from datetime import datetime
from sqlalchemy import and_, func, or_, select, update

from app.core.time_utils import ensure_utc
from app.data.repositories.base import Repository
from app.data.entities.commerce import Order, Refund, ReturnRequest
from app.data.entities.user import Address, SessionRecord, User


class UserRepository(Repository[
    User | Address | SessionRecord
]):

    def get_by_id(self, user_id: int) -> User | None:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.lower().strip()))

    def create(self, user: User) -> User:
        self.db.add(user)
        self.db.flush()
        return user

    def create_session(self, session_rec: SessionRecord) -> SessionRecord:
        self.db.add(session_rec)
        self.db.flush()
        return session_rec

    def get_session_by_token_hash(self, token_hash: str) -> SessionRecord | None:
        return self.db.scalar(
            select(SessionRecord).where(SessionRecord.token_hash == token_hash)
        )

    def revoke_session(self, session_rec: SessionRecord, now: datetime) -> None:
        session_rec.revoked_at = now
        self.db.flush()

    def revoke_other_sessions(self, user_id: int, keep_session_id: int | None, now: datetime) -> None:
        stmt = (
            update(SessionRecord)
            .where(SessionRecord.user_id == user_id, SessionRecord.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        if keep_session_id is not None:
            stmt = stmt.where(SessionRecord.id != keep_session_id)
        self.db.execute(stmt)

    def list_addresses(self, user_id: int) -> list[Address]:
        return list(
            self.db.scalars(
                select(Address)
                .where(Address.user_id == user_id)
                .order_by(Address.is_default.desc(), Address.id.desc())
            ).all()
        )

    def get_address(self, address_id: int, user_id: int) -> Address | None:
        return self.db.scalar(
            select(Address).where(Address.id == address_id, Address.user_id == user_id)
        )

    def clear_default_addresses(self, user_id: int) -> None:
        self.db.execute(
            update(Address).where(Address.user_id == user_id).values(is_default=False)
        )

    def add_address(self, addr: Address) -> Address:
        self.db.add(addr)
        self.db.flush()
        return addr

    def delete_address(self, addr: Address) -> None:
        self.db.delete(addr)
        self.db.flush()

    def customer_spend_stats_365d(self, user_id: int, since_dt: datetime) -> tuple[int, int]:
        """Compute (all_time_valid_order_count, net_merchandise_spend_365d) from delivered & paid orders minus succeeded refunds."""
        delivered_paid_rows = self.db.execute(
            select(
                Order.id,
                (Order.subtotal - Order.voucher_discount).label("net_goods"),
                Order.delivered_at,
            ).where(
                Order.customer_id == user_id,
                Order.order_status.in_(["delivered", "return_requested", "returned"]),
                Order.shipment_status == "delivered",
                Order.delivered_at.is_not(None),
                Order.payment_status.in_(["paid", "partially_refunded", "refunded"]),
                or_(Order.payment_method != "cod", Order.cod_collected_at.is_not(None)),
            )
        ).all()
        if not delivered_paid_rows:
            return 0, 0

        order_ids = [int(r.id) for r in delivered_paid_rows]
        refund_rows = self.db.execute(
            select(Refund.order_id, func.coalesce(func.sum(Refund.merchandise_amount), 0))
            .where(Refund.order_id.in_(order_ids), Refund.status == "succeeded")
            .group_by(Refund.order_id)
        ).all()
        refund_by_order = {int(oid): int(amt or 0) for oid, amt in refund_rows}

        # Legacy fallback for orders without any Refund rows that have refunded ReturnRequests
        orders_with_any_refund_row = {
            int(oid)
            for (oid,) in self.db.execute(
                select(Refund.order_id).where(Refund.order_id.in_(order_ids)).distinct()
            ).all()
        }
        missing_refund_ids = [oid for oid in order_ids if oid not in orders_with_any_refund_row]
        if missing_refund_ids:
            legacy_rr = self.db.execute(
                select(ReturnRequest.order_id, func.coalesce(func.sum(ReturnRequest.refund_amount), 0))
                .where(ReturnRequest.order_id.in_(missing_refund_ids), ReturnRequest.status == "refunded")
                .group_by(ReturnRequest.order_id)
            ).all()
            for oid, amt in legacy_rr:
                refund_by_order[int(oid)] = int(amt or 0)

        since_utc = ensure_utc(since_dt)
        valid_order_count = 0
        net_spend_365d = 0
        for row in delivered_paid_rows:
            oid = int(row.id)
            gross_goods = max(0, int(row.net_goods or 0))
            order_net = max(0, gross_goods - refund_by_order.get(oid, 0))
            if order_net > 0:
                valid_order_count += 1
                delivered_utc = ensure_utc(row.delivered_at)
                if delivered_utc is not None and since_utc is not None and delivered_utc >= since_utc:
                    net_spend_365d += order_net

        return valid_order_count, net_spend_365d
