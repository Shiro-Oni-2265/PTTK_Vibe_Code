"""Provision a clean, migrated production database from an interactive terminal."""
from getpass import getpass

from sqlalchemy import select, text

from app.core.config import settings
from app.data.database import SessionLocal
from app.core.security import hash_password
from app.data.entities.catalog import Category
from app.data.entities.user import User
from app.data.entities.commerce import AuditLog
from app.business.dto.auth import RegisterRequest
from scripts.seed_data import CATEGORIES


def bootstrap(email: str, password: str) -> None:
    if not settings.production:
        raise RuntimeError("Set APP_ENV=production first")
    if len(password) < 16 or not password.strip():
        raise ValueError("Use at least 16 characters")
    account = RegisterRequest(email=email, password=password, full_name="Quản trị viên")
    with SessionLocal.begin() as db:
        db.execute(text("BEGIN IMMEDIATE"))
        if db.scalar(select(User.id).limit(1)) or db.scalar(select(AuditLog.id).limit(1)):
            raise RuntimeError("Refusing to bootstrap an existing installation")
        db.add_all(Category(**category, is_active=True) for category in CATEGORIES)
        admin = User(email=account.email, full_name=account.full_name,
                     password_hash=hash_password(password), role="admin")
        db.add(admin)
        db.flush()
        db.add(AuditLog(action="production_initialized", entity_type="user", entity_id=str(admin.id)))


if __name__ == "__main__":
    email = input("Admin email: ")
    password = getpass("Password (16+ characters): ")
    if password != getpass("Repeat password: "):
        raise SystemExit("Passwords differ")
    bootstrap(email, password)
    print("Admin and categories created.")
