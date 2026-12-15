from datetime import datetime
from sqlalchemy import select, update

from app.data.repositories.base import Repository
from app.data.entities.user import User, SessionRecord, Address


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
