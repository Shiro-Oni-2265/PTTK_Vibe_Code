from fastapi import Cookie, Depends, Header, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import constant_time_compare, hash_session_token
from app.core.time_utils import ensure_utc, utc_now
from app.models.user import SessionRecord, User
from app.repositories.user_repo import UserRepository


MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _resolve_session(
    db: Session,
    session_cookie: str | None,
) -> tuple[User, SessionRecord] | None:
    if not session_cookie:
        return None
    repo = UserRepository(db)
    rec = repo.get_session_by_token_hash(hash_session_token(session_cookie))
    if not rec or rec.revoked_at is not None:
        return None
    if ensure_utc(rec.expires_at) <= utc_now():
        return None
    user = repo.get_by_id(rec.user_id)
    if not user or not user.is_active:
        return None
    return user, rec


def get_optional_user(
    db: Session = Depends(get_db),
    bm_session: str | None = Cookie(default=None, alias=settings.session_cookie_name),
) -> User | None:
    resolved = _resolve_session(db, bm_session)
    return resolved[0] if resolved else None


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
    bm_session: str | None = Cookie(default=None, alias=settings.session_cookie_name),
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> tuple[User, SessionRecord]:
    # Serialize read-modify-write operations before reading mutable order or stock state.
    if (request.method in MUTATING_METHODS and bm_session
            and request.url.path not in {"/api/v1/checkout", "/api/v1/uploads/image"}
            and db.get_bind().dialect.name == "sqlite"):
        db.execute(text("BEGIN IMMEDIATE"))
    resolved = _resolve_session(db, bm_session)
    if not resolved:
        raise UnauthorizedError("Vui lòng đăng nhập để tiếp tục.")
    user, rec = resolved
    if request.method in MUTATING_METHODS:
        if not x_csrf_token or not constant_time_compare(x_csrf_token, rec.csrf_token):
            raise ForbiddenError("Thiếu hoặc sai mã bảo mật CSRF. Vui lòng tải lại trang.")
    return user, rec


def get_current_user(
    pair: tuple[User, SessionRecord] = Depends(get_current_session),
) -> User:
    return pair[0]


def require_roles(*roles: str):
    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ForbiddenError("Tài khoản của bạn không có quyền truy cập chức năng này.")
        return user

    return _checker
