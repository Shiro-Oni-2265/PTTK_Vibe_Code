"""Immutable pricing snapshots for a multi-shop checkout."""
from dataclasses import dataclass


@dataclass(frozen=True)
class QuoteLine:
    id: int
    variant_id: int
    product_id: int
    product_name: str
    variant_name: str
    sku: str
    image_url: str | None
    unit_price: int
    added_price: int
    quantity: int
    unavailable_reason: str | None = None

    @property
    def line_total(self) -> int:
        return self.unit_price * self.quantity

    @property
    def price_changed(self) -> bool:
        return self.added_price != self.unit_price

    @property
    def is_available(self) -> bool:
        return self.unavailable_reason is None


@dataclass(frozen=True)
class ShopQuote:
    shop_id: int
    shop_slug: str
    shop_name: str
    shop_city: str
    shipping_zone_label: str
    items: tuple[QuoteLine, ...]
    base_shipping_fee: int
    vip_shipping_discount: int
    shipping_fee: int
    platform_fee_percent: int
    voucher_code: str | None = None
    voucher_id: int | None = None
    voucher_discount: int = 0
    voucher_error: str | None = None

    @property
    def subtotal(self) -> int:
        return sum(line.line_total for line in self.items)

    @property
    def net_goods(self) -> int:
        return max(0, self.subtotal - self.voucher_discount)

    @property
    def platform_fee_estimate(self) -> int:
        return self.net_goods * self.platform_fee_percent // 100

    @property
    def total_amount(self) -> int:
        return self.net_goods + self.shipping_fee


@dataclass(frozen=True)
class CheckoutQuote:
    source_type: str
    customer_tier: str
    customer_tier_label: str
    net_valid_spend_365d: int
    shops: tuple[ShopQuote, ...]

    @property
    def total_subtotal(self) -> int:
        return sum(shop.subtotal for shop in self.shops)

    @property
    def total_voucher_discount(self) -> int:
        return sum(shop.voucher_discount for shop in self.shops)

    @property
    def total_shipping_fee(self) -> int:
        return sum(shop.shipping_fee for shop in self.shops)

    @property
    def total_vip_shipping_discount(self) -> int:
        return sum(shop.vip_shipping_discount for shop in self.shops)

    @property
    def total_payable(self) -> int:
        return sum(shop.total_amount for shop in self.shops)

    @property
    def has_unavailable_items(self) -> bool:
        return any(not line.is_available for shop in self.shops for line in shop.items)

    @property
    def has_price_changes(self) -> bool:
        return any(line.price_changed for shop in self.shops for line in shop.items)
