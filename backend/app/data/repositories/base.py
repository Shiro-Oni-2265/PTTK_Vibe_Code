from typing import Generic, TypeVar

from sqlalchemy.orm import Session

from app.data.database import Base


Record = TypeVar("Record", bound=Base)


class Repository(Generic[Record]):
    """Stage changes in the caller's transaction. Only the service decides when to commit."""

    def __init__(self, db: Session):
        self.db = db

    def add(self, record: Record) -> None:
        self.db.add(record)

    def refresh(self, record: Record, fields: list[str] | None = None) -> None:
        self.db.refresh(record, attribute_names=fields)

