"""Pure-Python business domain model hierarchy for Băng Market."""

from app.business.domain.audit import AuditLog
from app.business.domain.cart_order import Cart, CartItem, CheckoutGroup, Order, OrderItem
from app.business.domain.customer import (
    Address,
    Customer,
    CustomerNew,
    CustomerRegular,
    CustomerVIP,
    FullName,
    VIP_SHIPPING_DISCOUNT_CAP,
    VIP_THRESHOLD_VND,
    classify_customer,
)
from app.business.domain.payment import PayCash, PayCredit, Payment, PaymentAttempt, PaymentEvent, RefundModel
from app.business.domain.products import (
    Book,
    Category,
    Clothes,
    Electronics,
    FeaturePhone,
    Headphone,
    InventoryAdjustment,
    Laptop,
    Mobile,
    PRODUCT_TYPE_SCHEMAS,
    Product,
    ProductImage,
    ProductVariant,
    Shoes,
    Shop,
    Smartphone,
    VariantPriceHistory,
    build_product_domain,
)
from app.business.domain.returns import ReturnItem, ReturnRequest
from app.business.domain.review import Review
from app.business.domain.settlement import Settlement
from app.business.domain.shipping import ShipmentEvent, ShipmentEventModel, Shipping
from app.business.domain.support import SupportMessage, SupportTicket
from app.business.domain.voucher import VoucherPolicy, VoucherUsage

from app.business.domain.users import Administrator, Seller, User
from app.business.domain.evidence import ReturnEvidence
from app.business.domain.search import SearchFilter, SearchIntent, SearchResult, VoiceTranscript
from app.business.domain.quote import CheckoutQuote, QuoteLine, ShopQuote

__all__ = [
    "User", "Seller", "Administrator",
    "AuditLog",
    "ReturnEvidence", "SearchFilter", "SearchIntent", "SearchResult", "VoiceTranscript",
    "CheckoutQuote", "QuoteLine", "ShopQuote",
    "FullName",
    "Address",
    "Customer",
    "CustomerNew",
    "CustomerRegular",
    "CustomerVIP",
    "VIP_THRESHOLD_VND",
    "VIP_SHIPPING_DISCOUNT_CAP",
    "classify_customer",
    "Cart",
    "CartItem",
    "CheckoutGroup",
    "Order",
    "OrderItem",
    "Payment",
    "PayCash",
    "PayCredit",
    "PaymentAttempt",
    "PaymentEvent",
    "RefundModel",
    "Shipping",
    "ShipmentEvent",
    "ShipmentEventModel",
    "Category",
    "Shop",
    "Product",
    "ProductImage",
    "ProductVariant",
    "InventoryAdjustment",
    "VariantPriceHistory",
    "Book",
    "Electronics",
    "Clothes",
    "Shoes",
    "Laptop",
    "Mobile",
    "Headphone",
    "Smartphone",
    "FeaturePhone",
    "PRODUCT_TYPE_SCHEMAS",
    "build_product_domain",
    "VoucherPolicy",
    "VoucherUsage",
    "ReturnItem",
    "ReturnRequest",
    "Settlement",
    "Review",
    "SupportMessage",
    "SupportTicket",
]
