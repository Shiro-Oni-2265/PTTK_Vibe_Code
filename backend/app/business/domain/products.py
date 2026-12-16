"""Pure-Python Catalog, Shop, Category, Product, ProductImage, ProductVariant, PriceHistory, and InventoryAdjustment domain model."""
from dataclasses import dataclass, field
from datetime import datetime
import re
from typing import Any

from app.business.domain.customer import DomainRuleError


PRODUCT_TYPE_SCHEMAS: dict[str, dict] = {
    "general": {
        "label": "Sản phẩm phổ thông",
        "fields": [],
    },
    "book": {
        "label": "Sách",
        "fields": [
            {"key": "isbn", "label": "Mã ISBN", "required": True, "placeholder": "VD: 9786041234567", "aliases": ("ISBN", "isbn")},
            {"key": "author", "label": "Tác giả", "required": True, "placeholder": "VD: Nguyễn Nhật Ánh", "aliases": ("Tác giả", "author")},
        ],
    },
    "electronics": {
        "label": "Điện tử",
        "fields": [
            {"key": "warranty_months", "label": "Bảo hành (tháng)", "required": True, "placeholder": "VD: 12 tháng", "aliases": ("Bảo hành", "warranty_months")},
        ],
    },
    "laptop": {
        "label": "Laptop",
        "fields": [
            {"key": "warranty_months", "label": "Bảo hành", "required": False, "placeholder": "VD: 24 tháng", "aliases": ("Bảo hành", "warranty_months")},
            {"key": "ram", "label": "RAM", "required": True, "placeholder": "VD: 16GB", "aliases": ("RAM", "ram")},
            {"key": "storage", "label": "Dung lượng SSD", "required": True, "placeholder": "VD: 512GB", "aliases": ("Dung lượng", "Ổ cứng", "storage")},
        ],
    },
    "mobile": {
        "label": "Thiết bị di động",
        "fields": [
            {"key": "warranty_months", "label": "Bảo hành", "required": False, "placeholder": "VD: 12 tháng", "aliases": ("Bảo hành", "warranty_months")},
            {"key": "screen_size", "label": "Màn hình", "required": True, "placeholder": "VD: 6.7 inch", "aliases": ("Màn hình", "screen_size")},
            {"key": "battery", "label": "Dung lượng pin", "required": False, "placeholder": "VD: 5000mAh", "aliases": ("Pin", "battery")},
        ],
    },
    "smartphone": {
        "label": "Smartphone",
        "fields": [
            {"key": "warranty_months", "label": "Bảo hành", "required": False, "placeholder": "VD: 12 tháng", "aliases": ("Bảo hành", "warranty_months")},
            {"key": "screen_size", "label": "Màn hình", "required": False, "placeholder": "VD: 6.5 inch", "aliases": ("Màn hình", "screen_size")},
            {"key": "os", "label": "Hệ điều hành", "required": True, "placeholder": "VD: Android 15 / iOS 18", "aliases": ("Hệ điều hành", "os")},
        ],
    },
    "feature_phone": {
        "label": "Điện thoại phổ thông",
        "fields": [
            {"key": "screen_size", "label": "Màn hình", "required": False, "placeholder": "VD: 2.4 inch", "aliases": ("Màn hình", "screen_size")},
            {"key": "standby_days", "label": "Thời gian chờ", "required": True, "placeholder": "VD: 14 ngày", "aliases": ("Thời gian chờ", "Pin chờ", "standby_days")},
        ],
    },
    "headphone": {
        "label": "Tai nghe",
        "fields": [
            {"key": "warranty_months", "label": "Bảo hành", "required": False, "placeholder": "VD: 12 tháng", "aliases": ("Bảo hành", "warranty_months")},
            {"key": "connection_type", "label": "Kiểu kết nối", "required": True, "placeholder": "VD: Bluetooth 5.3 / USB-C", "aliases": ("Kiểu kết nối", "Kết nối", "connection_type")},
        ],
    },
    "clothes": {
        "label": "Quần áo",
        "fields": [
            {"key": "material", "label": "Chất liệu", "required": True, "placeholder": "VD: Cotton 100%", "aliases": ("Chất liệu", "material")},
            {"key": "size", "label": "Kích cỡ", "required": True, "placeholder": "VD: S, M, L, XL", "aliases": ("Kích cỡ", "Cỡ", "size")},
        ],
    },
    "shoes": {
        "label": "Giày dép",
        "fields": [
            {"key": "sole_material", "label": "Chất liệu đế", "required": False, "placeholder": "VD: Cao su non EVA", "aliases": ("Chất liệu đế", "sole_material")},
            {"key": "size", "label": "Cỡ giày", "required": True, "placeholder": "VD: 39, 40, 41, 42", "aliases": ("Cỡ giày", "Kích cỡ", "Cỡ", "size")},
        ],
    },
}


MIN_VARIANT_PRICE_VND = 1_000
MAX_VARIANT_PRICE_VND = 500_000_000


@dataclass
class ProductImage:
    """Product gallery image supporting primary designation coordinated by Product."""

    id: int | None = None
    product_id: int | None = None
    url: str = ""
    alt_text: str = ""
    sort_order: int = 0
    is_primary: bool = False

    def mark_primary(self) -> None:
        if not self.url or not self.url.strip():
            raise DomainRuleError("Đường dẫn ảnh đại diện không hợp lệ.", code="INVALID_IMAGE_URL", status_code=422)
        self.is_primary = True


@dataclass
class VariantPriceHistory:
    """Immutable price change record computing signed VND price delta."""

    id: int | None
    variant_id: int
    old_price: int
    new_price: int
    old_original_price: int | None = None
    new_original_price: int | None = None
    actor_id: int | None = None
    created_at: datetime | None = None

    def price_change(self) -> int:
        return self.new_price - self.old_price


@dataclass
class ProductVariant:
    """Sellable SKU owning price, original price, stock reservation, and price change rules."""

    id: int | None = None
    product_id: int | None = None
    sku: str = ""
    name: str = "Mặc định"
    attributes: dict[str, Any] = field(default_factory=dict)
    price: int = MIN_VARIANT_PRICE_VND
    original_price: int | None = None
    stock_available: int = 0
    stock_reserved: int = 0
    is_active: bool = True
    is_default: bool = False
    price_history: list[VariantPriceHistory] = field(default_factory=list)

    @classmethod
    def from_mapping(cls, data: "ProductVariant | dict[str, Any]") -> "ProductVariant":
        if isinstance(data, cls):
            return data
        return cls(
            id=data.get("id"),
            product_id=data.get("product_id"),
            sku=str(data.get("sku") or ""),
            name=str(data.get("name") or "Mặc định"),
            attributes=dict(data.get("attributes") or {}),
            price=int(data.get("price") if data.get("price") is not None else MIN_VARIANT_PRICE_VND),
            original_price=int(data["original_price"]) if data.get("original_price") is not None else None,
            stock_available=int(data.get("stock_available") or 0),
            stock_reserved=int(data.get("stock_reserved") or 0),
            is_active=bool(data.get("is_active", True)),
            is_default=bool(data.get("is_default", False)),
        )

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    def __getitem__(self, key: str) -> Any:
        if hasattr(self, key):
            return getattr(self, key)
        raise KeyError(key)

    def __setitem__(self, key: str, value: Any) -> None:
        if not hasattr(self, key):
            raise KeyError(key)
        setattr(self, key, value)

    def change_price(self, new_price: int) -> None:
        if isinstance(new_price, bool) or not isinstance(new_price, int):
            raise DomainRuleError("Giá bán phải là số nguyên VND.", code="INVALID_PRICE", status_code=422)
        if new_price < MIN_VARIANT_PRICE_VND or new_price > MAX_VARIANT_PRICE_VND:
            raise DomainRuleError(
                f"Giá bán phải nằm trong khoảng từ {MIN_VARIANT_PRICE_VND:,}₫ đến {MAX_VARIANT_PRICE_VND:,}₫.".replace(",", "."),
                code="INVALID_PRICE",
                status_code=422,
            )
        if self.original_price is not None and self.original_price < new_price:
            raise DomainRuleError(
                "Giá gốc (niêm yết) không được thấp hơn giá bán mới.",
                code="INVALID_ORIGINAL_PRICE",
                status_code=422,
            )
        if new_price != self.price:
            old_p = self.price
            self.price = new_price
            self.price_history.append(
                VariantPriceHistory(
                    id=None,
                    variant_id=self.id or 0,
                    old_price=old_p,
                    new_price=new_price,
                    old_original_price=self.original_price,
                    new_original_price=self.original_price,
                )
            )

    def reserve(self, quantity: int) -> bool:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise DomainRuleError("Số lượng giữ hàng phải là số nguyên dương.", code="INVALID_QUANTITY", status_code=422)
        if not self.is_active or self.stock_available < quantity:
            return False
        self.stock_available -= quantity
        self.stock_reserved += quantity
        return True

    def release_reserved(self, quantity: int) -> None:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise DomainRuleError("Số lượng giải phóng tồn phải là số nguyên dương.", code="INVALID_QUANTITY", status_code=422)
        if quantity > self.stock_reserved:
            raise DomainRuleError(
                "Số lượng giải phóng vượt quá tồn kho đang giữ chỗ.",
                code="EXCEEDS_RESERVED_STOCK",
                status_code=409,
            )
        self.stock_reserved -= quantity
        self.stock_available += quantity


@dataclass
class InventoryAdjustment:
    """Stock movement command validating and applying deltas onto a target ProductVariant."""

    id: int | None = None
    variant_id: int = 0
    delta_available: int = 0
    delta_reserved: int = 0
    reason: str = ""
    reference_type: str = "manual"
    reference_id: int | None = None
    actor_id: int | None = None
    created_at: datetime | None = None

    def apply_to(self, variant: ProductVariant) -> None:
        if self.variant_id and variant.id and self.variant_id != variant.id:
            raise DomainRuleError("Biến động tồn kho không khớp mã phân loại SKU.", code="VARIANT_MISMATCH", status_code=422)
        if not (self.reason or "").strip():
            raise DomainRuleError("Cần ghi rõ lý do biến động tồn kho.", code="INVALID_ADJUSTMENT_REASON", status_code=422)
        if self.delta_available == 0 and self.delta_reserved == 0:
            raise DomainRuleError("Biến động tồn kho phải có thay đổi khác 0.", code="ZERO_STOCK_DELTA", status_code=422)

        # 1. Stock reservation (-Q available, +Q reserved)
        if self.delta_available < 0 and self.delta_reserved == -self.delta_available:
            if not variant.reserve(self.delta_reserved):
                raise DomainRuleError(
                    "Phân loại SKU ngừng bán hoặc không đủ tồn khả dụng để giữ hàng.",
                    code="OUT_OF_STOCK",
                    status_code=409,
                )
            return

        # 2. Release reserved stock (+Q available, -Q reserved)
        if self.delta_available > 0 and self.delta_reserved == -self.delta_available:
            variant.release_reserved(self.delta_available)
            return

        # 3. Handover consumption (0 available, -Q reserved)
        if self.delta_available == 0 and self.delta_reserved < 0:
            consume_qty = -self.delta_reserved
            if consume_qty > variant.stock_reserved:
                raise DomainRuleError("Không đủ hàng giữ chỗ để bàn giao vận chuyển.", code="RESERVATION_MISSING", status_code=409)
            variant.stock_reserved -= consume_qty
            return

        # 4. Restock / manual adjustment (+/- available, 0 reserved)
        if self.delta_reserved == 0 and self.delta_available != 0:
            if variant.stock_available + self.delta_available < 0:
                raise DomainRuleError(
                    "Tồn khả dụng không đủ để giảm theo số lượng yêu cầu.",
                    code="INSUFFICIENT_STOCK",
                    status_code=409,
                )
            variant.stock_available += self.delta_available
            return

        raise DomainRuleError("Tổ hợp biến động tồn khả dụng và tồn giữ không hợp lệ.", code="INVALID_STOCK_DELTA", status_code=422)


@dataclass
class Product:
    """Base product domain class for general items and polymorphic spec validation."""

    product_type: str = "general"
    id: int | None = None
    shop_id: int = 0
    category_id: int = 0
    slug: str = ""
    name: str = ""
    brand: str = "Không thương hiệu"
    status: str = "pending"
    specs: dict[str, str] = field(default_factory=dict)
    variants: list[ProductVariant] = field(default_factory=list)
    images: list[ProductImage] = field(default_factory=list)
    approved_at: datetime | None = None
    is_archived: bool = False
    rejection_reason: str | None = None

    def __post_init__(self) -> None:
        self.variants = [ProductVariant.from_mapping(v) for v in (self.variants or [])]
        self.images = [
            img if isinstance(img, ProductImage) else ProductImage(**img)
            for img in (self.images or [])
        ]

    def set_primary_image(self, *, image_id: int | None = None, url: str | None = None, index: int | None = None) -> ProductImage | None:
        """Coordinate unmarking old primary image and marking exactly one primary image via ProductImage.mark_primary()."""
        if not self.images:
            return None
        ordered = sorted(self.images, key=lambda img: (img.sort_order, img.id or 0))
        target: ProductImage | None = None
        if image_id is not None:
            target = next((img for img in ordered if img.id == image_id), None)
            if target is None:
                raise DomainRuleError("Không tìm thấy hình ảnh thuộc sản phẩm này.", code="IMAGE_NOT_FOUND", status_code=404)
        elif url is not None:
            clean_u = url.strip()
            target = next((img for img in ordered if img.url.strip() == clean_u), None)
        elif index is not None and 0 <= index < len(ordered):
            target = ordered[index]

        if target is None:
            target = next((img for img in ordered if img.is_primary), None) or ordered[0]

        for img in self.images:
            img.is_primary = False
        target.mark_primary()
        return target

    def type_label(self) -> str:
        return PRODUCT_TYPE_SCHEMAS.get(self.product_type, PRODUCT_TYPE_SCHEMAS["general"])["label"]

    def _lookup_spec(self, *keys: str) -> str:
        lower_map = {str(k).strip().lower(): str(v).strip() for k, v in self.specs.items() if str(v).strip()}
        for k in keys:
            val = lower_map.get(k.strip().lower(), "")
            if val:
                return val
        # Also allow variant attributes to satisfy SKU-level fields like size
        for v in self.variants:
            attrs = v.get("attributes") or {}
            v_lower = {str(k).strip().lower(): str(val).strip() for k, val in attrs.items() if str(val).strip()}
            for k in keys:
                val = v_lower.get(k.strip().lower(), "")
                if val:
                    return val
        return ""

    def validate_and_normalize_specs(self) -> dict[str, str]:
        normalized = {str(k).strip(): str(v).strip() for k, v in self.specs.items() if str(k).strip() and str(v).strip()}
        return normalized

    def validate_publication_variants(self) -> list[ProductVariant]:
        """Enforce default SKU invariants: no inactive default, >=1 active SKU, and exactly 1 active default (lowest ID fallback)."""
        self.variants = [ProductVariant.from_mapping(v) for v in self.variants]
        for v in self.variants:
            if not v.is_active and v.is_default:
                raise DomainRuleError(
                    "SKU ngừng hoạt động không được đặt làm SKU mặc định.",
                    code="INACTIVE_DEFAULT_SKU",
                    status_code=422,
                )
        active = [v for v in self.variants if v.is_active]
        if not active:
            raise DomainRuleError("Sản phẩm phải có ít nhất một SKU đang hoạt động.", code="NO_ACTIVE_SKU", status_code=422)
        defaults = [v for v in active if v.is_default]
        if len(defaults) == 0:
            active_sorted = sorted(
                enumerate(active),
                key=lambda pair: (pair[1].id is None, pair[1].id or 0, pair[0]),
            )
            active_sorted[0][1].is_default = True
        elif len(defaults) > 1:
            raise DomainRuleError(
                "Mỗi sản phẩm chỉ được có một SKU mặc định đang hoạt động.",
                code="MULTIPLE_DEFAULT_SKUS",
                status_code=422,
            )
        return self.variants

    def display_specs(self) -> dict[str, str]:
        return self.validate_and_normalize_specs()


@dataclass
class Book(Product):
    product_type: str = "book"

    def validate_and_normalize_specs(self) -> dict[str, str]:
        specs = super().validate_and_normalize_specs()
        isbn = self._lookup_spec("isbn", "ISBN", "Mã ISBN")
        author = self._lookup_spec("author", "Tác giả")
        if not isbn or not author:
            raise DomainRuleError("Sách cần có đầy đủ mã ISBN và Tác giả.", code="INVALID_PRODUCT_SPECS", status_code=422)
        digits = re.sub(r"[^0-9Xx]", "", isbn)
        if len(digits) not in (10, 13):
            raise DomainRuleError("Mã ISBN phải gồm 10 hoặc 13 ký tự số.", code="INVALID_ISBN", status_code=422)
        specs["ISBN"] = isbn
        specs["Tác giả"] = author
        return specs


@dataclass
class Electronics(Product):
    product_type: str = "electronics"

    def validate_and_normalize_specs(self) -> dict[str, str]:
        specs = super().validate_and_normalize_specs()
        warranty = self._lookup_spec("warranty_months", "Bảo hành", "Bảo hành (tháng)")
        if self.__class__ is Electronics and not warranty:
            raise DomainRuleError("Sản phẩm điện tử cần có thông tin Bảo hành.", code="INVALID_PRODUCT_SPECS", status_code=422)
        if warranty:
            specs["Bảo hành"] = warranty
        return specs


@dataclass
class Clothes(Product):
    product_type: str = "clothes"

    def validate_and_normalize_specs(self) -> dict[str, str]:
        specs = super().validate_and_normalize_specs()
        material = self._lookup_spec("material", "Chất liệu")
        size = self._lookup_spec("size", "Kích cỡ", "Cỡ")
        if not material or not size:
            raise DomainRuleError("Quần áo cần có Chất liệu và Kích cỡ.", code="INVALID_PRODUCT_SPECS", status_code=422)
        specs["Chất liệu"] = material
        specs["Kích cỡ"] = size
        return specs


@dataclass
class Shoes(Product):
    product_type: str = "shoes"

    def validate_and_normalize_specs(self) -> dict[str, str]:
        specs = super().validate_and_normalize_specs()
        size = self._lookup_spec("size", "Cỡ giày", "Kích cỡ", "Cỡ")
        sole = self._lookup_spec("sole_material", "Chất liệu đế")
        if not size:
            raise DomainRuleError("Giày dép cần có thông số Cỡ giày.", code="INVALID_PRODUCT_SPECS", status_code=422)
        specs["Cỡ giày"] = size
        if sole:
            specs["Chất liệu đế"] = sole
        return specs


@dataclass
class Laptop(Electronics):
    product_type: str = "laptop"

    def validate_and_normalize_specs(self) -> dict[str, str]:
        specs = super().validate_and_normalize_specs()
        ram = self._lookup_spec("ram", "RAM")
        storage = self._lookup_spec("storage", "Dung lượng", "Ổ cứng", "Dung lượng SSD")
        if not ram or not storage:
            raise DomainRuleError("Laptop cần có thông số RAM và Dung lượng.", code="INVALID_PRODUCT_SPECS", status_code=422)
        specs["RAM"] = ram
        specs["Dung lượng"] = storage
        return specs


@dataclass
class Mobile(Electronics):
    product_type: str = "mobile"

    def validate_and_normalize_specs(self) -> dict[str, str]:
        specs = super().validate_and_normalize_specs()
        screen = self._lookup_spec("screen_size", "Màn hình")
        if self.__class__ is Mobile and not screen:
            raise DomainRuleError("Thiết bị di động cần có kích thước Màn hình.", code="INVALID_PRODUCT_SPECS", status_code=422)
        if screen:
            specs["Màn hình"] = screen
        battery = self._lookup_spec("battery", "Pin")
        if battery:
            specs["Pin"] = battery
        return specs


@dataclass
class Headphone(Electronics):
    product_type: str = "headphone"

    def validate_and_normalize_specs(self) -> dict[str, str]:
        specs = super().validate_and_normalize_specs()
        conn = self._lookup_spec("connection_type", "Kiểu kết nối", "Kết nối")
        if not conn:
            raise DomainRuleError("Tai nghe cần có thông số Kiểu kết nối.", code="INVALID_PRODUCT_SPECS", status_code=422)
        specs["Kiểu kết nối"] = conn
        return specs


@dataclass
class Smartphone(Mobile):
    product_type: str = "smartphone"

    def validate_and_normalize_specs(self) -> dict[str, str]:
        specs = super().validate_and_normalize_specs()
        os_name = self._lookup_spec("os", "Hệ điều hành")
        if not os_name:
            raise DomainRuleError("Smartphone cần có thông số Hệ điều hành.", code="INVALID_PRODUCT_SPECS", status_code=422)
        specs["Hệ điều hành"] = os_name
        return specs


@dataclass
class FeaturePhone(Mobile):
    product_type: str = "feature_phone"

    def validate_and_normalize_specs(self) -> dict[str, str]:
        specs = super().validate_and_normalize_specs()
        standby = self._lookup_spec("standby_days", "Thời gian chờ", "Pin chờ", "Pin")
        if not standby:
            raise DomainRuleError("Điện thoại phổ thông cần có Thời gian chờ hoặc Pin.", code="INVALID_PRODUCT_SPECS", status_code=422)
        specs["Thời gian chờ"] = standby
        return specs


_PRODUCT_TYPE_MAP: dict[str, type[Product]] = {
    "general": Product,
    "book": Book,
    "electronics": Electronics,
    "clothes": Clothes,
    "shoes": Shoes,
    "laptop": Laptop,
    "mobile": Mobile,
    "headphone": Headphone,
    "smartphone": Smartphone,
    "feature_phone": FeaturePhone,
}


def build_product_domain(
    *,
    product_type: str,
    id: int | None = None,
    shop_id: int = 0,
    category_id: int = 0,
    slug: str = "",
    name: str = "",
    brand: str = "Không thương hiệu",
    status: str = "pending",
    specs: dict[str, str] | None = None,
    variants: list[ProductVariant | dict] | None = None,
    images: list[ProductImage | dict] | None = None,
    approved_at: datetime | None = None,
    is_archived: bool = False,
    rejection_reason: str | None = None,
) -> Product:
    """Factory instantiating the concrete Product subclass from stable product_type key."""
    key = (product_type or "general").strip().lower()
    cls = _PRODUCT_TYPE_MAP.get(key)
    if cls is None:
        raise DomainRuleError(f"Loại sản phẩm '{product_type}' không hợp lệ.", code="INVALID_PRODUCT_TYPE", status_code=422)
    return cls(
        product_type=key,
        id=id,
        shop_id=shop_id,
        category_id=category_id,
        slug=slug,
        name=name,
        brand=brand,
        status=status,
        specs=dict(specs or {}),
        variants=[ProductVariant.from_mapping(v) for v in (variants or [])],
        images=list(images or []),
        approved_at=approved_at,
        is_archived=is_archived,
        rejection_reason=rejection_reason,
    )


@dataclass
class Category:
    """Catalog category node validating product assignment and avoiding duplicate membership."""

    id: int
    slug: str
    name: str
    parent_id: int | None = None
    description: str | None = None
    icon_name: str = "Package"
    image_url: str | None = None
    default_product_type: str = "general"
    sort_order: int = 0
    is_active: bool = True
    products: list[Product] = field(default_factory=list)

    def add_product(self, product: Product) -> None:
        if not self.is_active:
            raise DomainRuleError(
                f"Danh mục '{self.name}' hiện đang ngừng hoạt động, không thể gán sản phẩm.",
                code="INACTIVE_CATEGORY",
                status_code=422,
            )
        ptype = (product.product_type or self.default_product_type or "general").strip().lower()
        if ptype not in _PRODUCT_TYPE_MAP:
            raise DomainRuleError(
                f"Loại sản phẩm '{product.product_type}' không tương thích với danh mục.",
                code="INVALID_PRODUCT_TYPE",
                status_code=422,
            )
        product.product_type = ptype
        product.category_id = self.id
        already_present = any(
            (existing is product)
            or (product.id is not None and existing.id == product.id)
            or (bool(product.slug) and existing.slug == product.slug)
            for existing in self.products
        )
        if not already_present:
            self.products.append(product)


@dataclass
class Shop:
    """Seller storefront aggregate managing shop moderation, suspension, and product publication."""

    id: int
    owner_id: int
    slug: str
    name: str
    city: str = "TP. Hồ Chí Minh"
    status: str = "pending"
    description: str | None = None
    logo_url: str | None = None
    banner_url: str | None = None
    rejection_reason: str | None = None
    suspended_reason: str | None = None
    approved_by: int | None = None
    approved_at: datetime | None = None

    def approve(self, admin_id: int, approved_at: datetime) -> None:
        if self.status != "pending":
            raise DomainRuleError(
                "Chỉ có thể duyệt gian hàng đang ở trạng thái chờ duyệt.",
                code="INVALID_MODERATION_STATE",
                status_code=409,
            )
        self.status = "approved"
        self.rejection_reason = None
        self.suspended_reason = None
        self.approved_by = admin_id
        self.approved_at = approved_at

    def reject(self, reason: str) -> None:
        if self.status not in ("pending", "approved"):
            raise DomainRuleError(
                "Chỉ có thể từ chối gian hàng đang chờ duyệt hoặc chưa bị khóa.",
                code="INVALID_MODERATION_STATE",
                status_code=409,
            )
        cleaned = (reason or "").strip()
        if len(cleaned) < 3:
            raise DomainRuleError("Vui lòng nhập lý do từ chối gian hàng.", code="INVALID_REASON", status_code=422)
        self.status = "rejected"
        self.rejection_reason = cleaned

    def suspend(self, reason: str) -> None:
        if self.status != "approved":
            raise DomainRuleError(
                "Chỉ tạm ngưng được gian hàng đang hoạt động.",
                code="INVALID_MODERATION_STATE",
                status_code=409,
            )
        cleaned = (reason or "").strip()
        if len(cleaned) < 3:
            raise DomainRuleError("Vui lòng nhập lý do tạm ngưng gian hàng.", code="INVALID_REASON", status_code=422)
        self.status = "suspended"
        self.suspended_reason = cleaned

    def restore(self) -> None:
        if self.status != "suspended":
            raise DomainRuleError(
                "Chỉ khôi phục được gian hàng đang bị tạm ngưng.",
                code="INVALID_MODERATION_STATE",
                status_code=409,
            )
        self.status = "approved"
        self.suspended_reason = None

    def publish_product(self, product: Product) -> bool:
        if self.status != "approved":
            raise DomainRuleError(
                "Gian hàng chưa ở trạng thái đang hoạt động nên không thể mở bán sản phẩm.",
                code="SHOP_NOT_ACTIVE",
                status_code=409,
            )
        if product.shop_id != self.id:
            raise DomainRuleError(
                "Sản phẩm không thuộc quyền sở hữu của gian hàng này.",
                code="FORBIDDEN_SHOP_PRODUCT",
                status_code=403,
            )
        if len((product.name or "").strip()) < 3:
            raise DomainRuleError("Tên sản phẩm phải có ít nhất 3 ký tự.", code="INVALID_PRODUCT_NAME", status_code=422)

        product.specs = product.validate_and_normalize_specs()
        product.validate_publication_variants()
        if product.images:
            product.set_primary_image()

        if product.status == "pending":
            product.status = "approved"
            product.is_archived = False
            product.rejection_reason = None
            return True

        if product.status in ("hidden", "inactive"):
            product.is_archived = False
            # Preserve re-moderation rule: if content/SKU changed while hidden (approved_at cleared), move to pending!
            if product.approved_at is not None:
                product.status = "approved"
                return True
            product.status = "pending"
            return False

        raise DomainRuleError(
            "Chỉ có thể mở bán sản phẩm từ trạng thái chờ duyệt hoặc đang tạm ẩn.",
            code="INVALID_PRODUCT_STATE",
            status_code=409,
        )
