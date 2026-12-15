from sqlalchemy import inspect, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.data.entities.commerce import AuditLog
from app.data.entities.user import User


class SystemRepository:
    def __init__(self, db: Session):
        self.db = db

    def has_event(self, action: str) -> bool:
        return inspect(self.db.get_bind()).has_table("audit_logs") and self.db.scalar(
            select(AuditLog.id).filter_by(action=action).limit(1)
        ) is not None

    def has_admin(self) -> bool:
        return self.db.scalar(select(User.id).filter_by(role="admin", is_active=True).limit(1)) is not None

    def can_read_users(self) -> bool:
        try:
            self.db.execute(select(User.id).limit(1))
        except SQLAlchemyError:
            return False
        return True
