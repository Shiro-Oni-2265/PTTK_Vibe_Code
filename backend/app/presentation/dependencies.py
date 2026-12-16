from typing import Callable, TypeVar

from fastapi import Cookie, Depends, Header, Request
from sqlalchemy.orm import Session

from app.business.services.auth_service import AuthService
from app.core.config import settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import constant_time_compare
from app.data.database import begin_write
from app.data.database import get_db
from app.data.entities.user import SessionRecord, User


MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _resolve_session(db: Session, session_cookie: str | None):
    return AuthService(db).resolve_session(session_cookie)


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
    if (
        request.method in MUTATING_METHODS
        and bm_session
        and request.url.path not in {"/api/v1/checkout", "/api/v1/checkout/quote", "/api/v1/uploads/image"}
        and not request.url.path.endswith("/repurchase-preview")
    ):
        begin_write(db)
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
        if not AuthService.can_access(user, *roles):
            raise ForbiddenError("Tài khoản của bạn không có quyền truy cập chức năng này.")
        return user

    return _checker


ServiceType = TypeVar("ServiceType")


def provide(service_type: Callable[[Session], ServiceType]) -> Callable[..., ServiceType]:
    """Build a request-scoped service with the same session as authentication."""
    def create(db: Session = Depends(get_db)) -> ServiceType:
        return service_type(db)

    return create
