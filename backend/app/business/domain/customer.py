"""Pure-Python customer, full name, address, and polymorphic tier pricing rules."""
from dataclasses import dataclass, field
from datetime import datetime
import re
import unicodedata
from typing import ClassVar

from app.business.domain.users import DomainRuleError as DomainRuleError, FullName, User


VIP_THRESHOLD_VND = 10_000_000
VIP_WINDOW_DAYS = 365
SAME_PROVINCE_SHIPPING_VND = 20_000
CROSS_PROVINCE_SHIPPING_VND = 35_000
VIP_SHIPPING_DISCOUNT_CAP = 20_000


def _strip_vi_accents(value: str) -> str:
    value = value.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def canonical_province(value: str | None) -> str:
    """Normalize Vietnamese province/city names for shipping zone comparison."""
    if not value:
        return ""
    norm = re.sub(r"[^a-z0-9]+", " ", _strip_vi_accents(value)).strip()
    norm = re.sub(r"\b(tp|thanh pho|tinh)\b", " ", norm)
    norm = re.sub(r"\s+", " ", norm).strip()
    aliases = {
        "hcm": "ho chi minh",
        "tphcm": "ho chi minh",
        "sai gon": "ho chi minh",
        "saigon": "ho chi minh",
        "hn": "ha noi",
        "hanoi": "ha noi",
        "dn": "da nang",
        "danang": "da nang",
        "ct": "can tho",
        "hp": "hai phong",
        "da lat": "lam dong",
        "dalat": "lam dong",
    }
    return aliases.get(norm, norm)


@dataclass
class Address:
    """Shipping address entity with province comparison and immutable snapshot export."""

    id: int
    user_id: int
    recipient_name: FullName
    phone: str
    province: str
    district: str
    ward: str
    street_address: str
    is_default: bool = False

    def same_province_as(self, shop_city: str) -> bool:
        return bool(self.province) and canonical_province(self.province) == canonical_province(shop_city)

    def shipping_zone_label(self, shop_city: str) -> str:
        return "Cùng tỉnh/thành" if self.same_province_as(shop_city) else "Liên tỉnh"

    def to_snapshot(self) -> dict[str, str]:
        return {
            "recipient_name": str(self.recipient_name),
            "phone": self.phone,
            "province": self.province,
            "district": self.district,
            "ward": self.ward,
            "street_address": self.street_address,
        }


@dataclass
class Customer(User):
    """Base customer domain object owning FullName, Address list, and tier behavior."""

    role: ClassVar[str] = "customer"
    total_orders: int | None = field(default=None, kw_only=True)
    last_order_at: datetime | None = field(default=None, kw_only=True)
    addresses: list[Address] = field(default_factory=list)
    valid_order_count: int = 0
    net_valid_spend_365d: int = 0

    def tier_code(self) -> str:
        return "base"

    def tier_label(self) -> str:
        return "Khách hàng"

    def base_shipping_fee(self, address: Address | None, shop_city: str) -> int:
        if address is None:
            return CROSS_PROVINCE_SHIPPING_VND
        return SAME_PROVINCE_SHIPPING_VND if address.same_province_as(shop_city) else CROSS_PROVINCE_SHIPPING_VND

    def vip_shipping_discount(self, base_fee: int) -> int:
        return 0

    def quote_shipping(self, address: Address | None, shop_city: str) -> tuple[int, int, int]:
        base = self.base_shipping_fee(address, shop_city)
        discount = self.vip_shipping_discount(base)
        return base, discount, max(0, base - discount)

    def default_address(self) -> Address | None:
        for addr in self.addresses:
            if addr.is_default:
                return addr
        return self.addresses[0] if self.addresses else None

    def resolve_default_address_after_delete(self, deleted_id: int) -> int | None:
        remaining = [a for a in self.addresses if a.id != deleted_id]
        if not remaining:
            return None
        for addr in remaining:
            if addr.is_default:
                return addr.id
        return remaining[0].id


@dataclass
class CustomerNew(Customer):
    """Customer without any valid completed paid transaction yet."""

    def tier_code(self) -> str:
        return "new"

    def tier_label(self) -> str:
        return "Khách hàng mới"


@dataclass
class CustomerRegular(Customer):
    """Customer with at least one valid order under the 10M VND VIP threshold."""

    def tier_code(self) -> str:
        return "regular"

    def tier_label(self) -> str:
        return "Khách hàng thân thiết"


@dataclass
class CustomerVIP(Customer):
    """Customer reaching >= 10,000,000 VND net valid spend in 365 days."""

    def tier_code(self) -> str:
        return "vip"

    def tier_label(self) -> str:
        return "Khách hàng VIP"

    def vip_shipping_discount(self, base_fee: int) -> int:
        if base_fee <= 0:
            return 0
        return min(VIP_SHIPPING_DISCOUNT_CAP, base_fee)


def classify_customer(
    *,
    user_id: int,
    email: str,
    full_name: str,
    phone: str | None,
    addresses: list[Address],
    valid_order_count: int,
    net_valid_spend_365d: int,
    is_active: bool = True,
    avatar_url: str | None = None,
    created_at: datetime | None = None,
    updated_at: datetime | None = None,
) -> Customer:
    """Instantiate the appropriate Customer subclass while keeping user ID and history."""
    fn = FullName(full_name)
    kwargs = dict(
        id=user_id,
        email=email,
        full_name=fn,
        phone=phone,
        addresses=addresses,
        is_active=is_active,
        avatar_url=avatar_url,
        created_at=created_at,
        updated_at=updated_at,
        valid_order_count=max(0, int(valid_order_count)),
        net_valid_spend_365d=max(0, int(net_valid_spend_365d)),
    )
    if kwargs["net_valid_spend_365d"] >= VIP_THRESHOLD_VND and kwargs["valid_order_count"] > 0:
        return CustomerVIP(**kwargs)
    if kwargs["valid_order_count"] > 0:
        return CustomerRegular(**kwargs)
    return CustomerNew(**kwargs)
