"""Account identity and role-specific information independent of persistence."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import ClassVar


class DomainRuleError(ValueError):
    """Domain validation or state error raised by pure-Python business entities."""

    def __init__(self, message: str, code: str = "DOMAIN_ERROR", status_code: int = 422):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class FullName:
    """Value object normalizing whitespace while preserving Vietnamese diacritics."""

    value: str

    def __init__(self, raw: str):
        cleaned = " ".join((raw or "").strip().split())
        if len(cleaned) < 2 or len(cleaned) > 120:
            raise DomainRuleError("Họ và tên phải có từ 2 đến 120 ký tự.", code="INVALID_FULL_NAME", status_code=422)
        object.__setattr__(self, "value", cleaned)

    def __str__(self) -> str:
        return self.value


@dataclass
class User:
    """Common identity. An unrecognized account has no portal permissions."""

    id: int
    email: str
    full_name: FullName
    phone: str | None = None
    role: ClassVar[str] = ""
    is_active: bool = field(default=True, kw_only=True)
    avatar_url: str | None = field(default=None, kw_only=True)
    created_at: datetime | None = field(default=None, kw_only=True)
    updated_at: datetime | None = field(default=None, kw_only=True)

    def can_access(self, *roles: str) -> bool:
        return self.is_active and bool(self.role) and self.role in roles


@dataclass
class Seller(User):
    role: ClassVar[str] = "seller"
    shop_id: int | None = None
    shop_name: str | None = None
    shop_status: str | None = None
    shop_city: str | None = None
    approved_at: datetime | None = None
    active_listing_count: int | None = None
    pending_order_count: int | None = None

    def owns_shop(self, owner_id: int) -> bool:
        return self.id == owner_id


@dataclass
class Administrator(User):
    role: ClassVar[str] = "admin"
    approved_shop_count: int | None = None
    approved_product_count: int | None = None
    resolved_ticket_count: int | None = None
    processed_refund_count: int | None = None
    settlement_count: int | None = None
