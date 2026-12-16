from collections import defaultdict
from dataclasses import replace
import hashlib
import json
import uuid
from datetime import timedelta
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.business.domain.cart_order import Order as DomainOrder
from app.business.domain.customer import DomainRuleError
from app.business.domain.payment import (
    PAYMENT_RETRY_WINDOW_MINUTES,
    PayCredit as DomainPayCredit,
    PaymentAttempt as DomainPaymentAttempt,
)
from app.business.domain.quote import CheckoutQuote, QuoteLine, ShopQuote
from app.business.dto.auth import AddressOut
from app.business.dto.commerce import (
    CheckoutGroupOut,
    CheckoutQuoteOut,
    CheckoutQuoteRequest,
    CheckoutRequest,
    OrderOut,
    PaymentRetryRequest,
    QuoteShopOut,
)
from app.business.mappers import CartOrderMapper, CustomerMapper, PaymentMapper, VoucherMapper
from app.business.services.auth_service import build_customer_domain
from app.business.services.cart_service import CartService
from app.business.services.inventory_service import InventoryService
from app.business.services.order_service import OrderService, build_order_out, effective_payment_deadline
from app.business.services.settlement_service import PLATFORM_FEE_PERCENT
from app.core.config import settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.time_utils import ensure_utc, utc_now
from app.data.database import begin_write
from app.data.entities.commerce import (
    CartItem,
    CheckoutGroup,
    CheckoutIdempotency,
    Order,
    OrderItem,
    PaymentAttemptRecord,
    PaymentEvent,
    PaymentRecord,
    ShipmentEvent,
    ShipmentRecord,
    VoucherUsage,
)
from app.data.entities.user import Address as AddressRecord, User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository
from app.data.repositories.user_repo import UserRepository


def _to_address_out(a: AddressRecord) -> AddressOut:
    return AddressOut(
        id=a.id,
        recipient_name=a.recipient_name,
        phone=a.phone,
        province=a.province,
        district=a.district,
        ward=a.ward,
        street_address=a.street_address,
        is_default=a.is_default,
        created_at=a.created_at,
    )


def _hash_canonical(data: dict) -> str:
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class CheckoutService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.cat_repo = CatalogRepository(db)
        self.user_repo = UserRepository(db)
        self.inventory = InventoryService(db)

    def _compute_quote(
        self,
        user: User,
        *,
        buy: str | None,
        address_id: int | None,
        shop_vouchers: dict[str, str] | None,
        strict_address: bool = False,
        strict_voucher: bool = False,
    ) -> tuple[CheckoutQuote, list[CartItem], AddressRecord | None, bool]:
        customer_dom = build_customer_domain(self.db, user)

        # Resolve shipping address and handle deleted address safely
        address_deleted = False
        addr_rec: AddressRecord | None = None
        if address_id is not None:
            addr_rec = self.user_repo.get_address(address_id, user.id)
            if not addr_rec:
                address_deleted = True
                if strict_address:
                    raise ConflictError(
                        "Địa chỉ giao hàng đã chọn không còn tồn tại. Vui lòng chọn địa chỉ khác để cập nhật báo giá.",
                        code="ADDRESS_DELETED",
                    )
        if addr_rec is None:
            all_addrs = self.user_repo.list_addresses(user.id)
            addr_rec = next((a for a in all_addrs if a.is_default), all_addrs[0] if all_addrs else None)
            if strict_address and addr_rec is None:
                raise ValidationAppError(
                    "Địa chỉ giao hàng không hợp lệ.",
                    field_errors={"address_id": "Vui lòng thêm và chọn địa chỉ giao hàng hợp lệ."},
                )

        addr_dom = CustomerMapper.address_to_domain(addr_rec) if addr_rec else None

        if buy is not None:
            cart_items = CartService(self.db).direct_items(user, buy)
            source_type = "direct"
        else:
            cart_items = [ci for ci in self.repo.list_cart_items(user.id) if ci.selected]
            source_type = "cart"

        by_shop: dict[int, list[CartItem]] = defaultdict(list)
        for ci in cart_items:
            by_shop[ci.variant.product.shop_id].append(ci)

        voucher_map = {str(k): v.strip().upper() for k, v in (shop_vouchers or {}).items() if v and v.strip()}
        now = utc_now()

        shops: list[ShopQuote] = []
        for shop_id in sorted(by_shop.keys()):
            shop_items = by_shop[shop_id]
            s = shop_items[0].variant.product.shop
            lines: list[QuoteLine] = []
            for ci in sorted(shop_items, key=lambda x: (x.variant_id, x.id)):
                v = ci.variant
                p = v.product
                unavail = None
                if s.status != "approved":
                    unavail = f"Gian hàng '{s.name}' hiện không còn hoạt động."
                elif p.status != "approved" or p.is_archived or not v.is_active:
                    unavail = f"Sản phẩm '{p.name} - {v.name}' hiện không còn mở bán."
                elif ci.quantity > v.stock_available:
                    unavail = f"Sản phẩm '{p.name} ({v.name})' chỉ còn {v.stock_available} sản phẩm khả dụng."
                primary_img = next((img.url for img in p.images if img.is_primary), None)
                thumb = primary_img or (p.images[0].url if p.images else None)
                lines.append(
                    QuoteLine(
                        id=ci.id,
                        variant_id=v.id,
                        product_id=p.id,
                        product_name=p.name,
                        variant_name=v.name,
                        sku=v.sku,
                        image_url=thumb,
                        unit_price=v.price,
                        added_price=ci.added_price,
                        quantity=ci.quantity,
                        unavailable_reason=unavail,
                    )
                )

            base_fee, vip_disc, ship_fee = customer_dom.quote_shipping(addr_dom, s.city)
            shop = ShopQuote(
                shop_id=shop_id,
                shop_slug=s.slug,
                shop_name=s.name,
                shop_city=s.city,
                shipping_zone_label=addr_dom.shipping_zone_label(s.city) if addr_dom else "Liên tỉnh",
                items=tuple(lines),
                base_shipping_fee=base_fee,
                vip_shipping_discount=vip_disc,
                shipping_fee=ship_fee,
                platform_fee_percent=PLATFORM_FEE_PERCENT,
            )
            voucher_code = voucher_map.get(str(shop_id))
            voucher_id = None
            voucher_discount = 0
            voucher_error = None
            if voucher_code:
                v_rec = self.repo.get_shop_voucher_by_code(shop_id, voucher_code)
                if not v_rec:
                    voucher_error = f"Mã voucher '{voucher_code}' không tồn tại ở gian hàng {s.name}."
                else:
                    try:
                        v_dom = VoucherMapper.to_domain(v_rec)
                        user_used = self.repo.count_user_voucher_usage(v_rec.id, user.id)
                        voucher_discount = v_dom.calculate_discount(
                            shop_subtotal=shop.subtotal,
                            user_used_count=user_used,
                            now=now,
                        )
                        voucher_id = v_rec.id
                    except DomainRuleError as exc:
                        voucher_error = exc.message
                if voucher_error and strict_voucher:
                    raise ConflictError(voucher_error, code="VOUCHER_INVALID")

                shop = replace(
                    shop,
                    voucher_code=voucher_code if voucher_id else None,
                    voucher_id=voucher_id,
                    voucher_discount=voucher_discount,
                    voucher_error=voucher_error,
                )
            shops.append(shop)

        quote = CheckoutQuote(
            source_type=source_type,
            customer_tier=customer_dom.tier_code(),
            customer_tier_label=customer_dom.tier_label(),
            net_valid_spend_365d=customer_dom.net_valid_spend_365d,
            shops=tuple(shops),
        )
        return quote, cart_items, addr_rec, address_deleted

    @staticmethod
    def _quote_hash(quote: CheckoutQuote, addr_rec: AddressRecord | None) -> str:
        hash_payload = {
            "source_type": quote.source_type,
            "customer_tier": quote.customer_tier,
            "address_id": addr_rec.id if addr_rec else None,
            "shops": [
                {
                    "shop_id": sh.shop_id,
                    "subtotal": sh.subtotal,
                    "voucher_id": sh.voucher_id,
                    "voucher_discount": sh.voucher_discount,
                    "shipping_fee": sh.shipping_fee,
                    "total_amount": sh.total_amount,
                    "items": [(li.variant_id, li.quantity, li.unit_price) for li in sh.items],
                }
                for sh in quote.shops
            ],
        }
        return _hash_canonical(hash_payload)

    def _quote_out(self, quote: CheckoutQuote, addr_rec: AddressRecord | None, address_deleted: bool) -> CheckoutQuoteOut:
        return CheckoutQuoteOut(
            quote_hash=self._quote_hash(quote, addr_rec),
            source_type=quote.source_type,
            customer_tier=quote.customer_tier,
            customer_tier_label=quote.customer_tier_label,
            net_valid_spend_365d=quote.net_valid_spend_365d,
            address=_to_address_out(addr_rec) if addr_rec else None,
            address_deleted=address_deleted,
            total_subtotal=quote.total_subtotal,
            total_voucher_discount=quote.total_voucher_discount,
            total_shipping_fee=quote.total_shipping_fee,
            total_vip_shipping_discount=quote.total_vip_shipping_discount,
            total_payable=quote.total_payable,
            has_unavailable_items=quote.has_unavailable_items,
            has_price_changes=quote.has_price_changes,
            shops=[QuoteShopOut.model_validate(shop, from_attributes=True) for shop in quote.shops],
        )

    def quote(self, user: User, payload: CheckoutQuoteRequest) -> CheckoutQuoteOut:
        quote, _, addr_rec, address_deleted = self._compute_quote(
            user,
            buy=payload.buy,
            address_id=payload.address_id,
            shop_vouchers=payload.shop_vouchers,
            strict_address=False,
            strict_voucher=False,
        )
        return self._quote_out(quote, addr_rec, address_deleted)

    @staticmethod
    def _normalize_note(note: str | None) -> str | None:
        cleaned = " ".join((note or "").strip().split())
        return cleaned or None

    def _build_legacy_request_hash(self, payload: CheckoutRequest) -> str:
        return _hash_canonical(
            {
                "buy": payload.buy,
                "address_id": payload.address_id,
                "payment_method": payload.payment_method,
                "online_outcome": payload.online_outcome,
                "quote_hash": payload.quote_hash,
                "expected_items": [i.model_dump() for i in payload.expected_items] if payload.expected_items else None,
                "shop_online_outcomes": dict(sorted((payload.shop_online_outcomes or {}).items())),
                "shop_vouchers": {str(k): v.strip().upper() for k, v in sorted((payload.shop_vouchers or {}).items()) if v},
            }
        )

    def _build_request_hash(self, payload: CheckoutRequest) -> str:
        return "v2:" + _hash_canonical(
            {
                "buy": payload.buy,
                "address_id": payload.address_id,
                "payment_method": payload.payment_method,
                "online_outcome": payload.online_outcome,
                "quote_hash": payload.quote_hash,
                "expected_items": [i.model_dump() for i in payload.expected_items] if payload.expected_items else None,
                "shop_online_outcomes": dict(sorted((payload.shop_online_outcomes or {}).items())),
                "shop_vouchers": {str(k): v.strip().upper() for k, v in sorted((payload.shop_vouchers or {}).items()) if v},
                "note": self._normalize_note(payload.note),
            }
        )

    def _matches_idempotency_hash(self, stored_hash: str | None, payload: CheckoutRequest) -> bool:
        if not stored_hash:
            return True
        if stored_hash.startswith("v2:"):
            return stored_hash == self._build_request_hash(payload)
        return stored_hash == self._build_legacy_request_hash(payload)

    def _clean_cart_lines_for_orders(self, user: User, orders: list[Order]) -> None:
        all_cart = self.repo.list_cart_items(user.id)
        domain_cart = CartOrderMapper.cart_to_domain(user.id, all_cart)
        purchased_snaps = [
            (it.variant_id, it.quantity, it.unit_price_snapshot)
            for o in orders
            for it in o.items
        ]
        remove_ids = set(domain_cart.items_to_remove_after_payment(purchased_snaps))
        for ci in all_cart:
            if ci.id in remove_ids:
                self.repo.delete_cart_item(ci)

    def checkout(self, user: User, payload: CheckoutRequest) -> list[OrderOut]:
        if settings.production and (
            payload.payment_method != "cod" or payload.online_outcome is not None or payload.shop_online_outcomes
        ):
            raise ValidationAppError("Chỉ hỗ trợ thanh toán khi nhận hàng.", code="COD_ONLY")

        if payload.payment_method == "cod" and (payload.online_outcome is not None or payload.shop_online_outcomes):
            raise ValidationAppError(
                "Đơn COD không nhận tham số kết quả thanh toán trực tuyến.",
                field_errors={"payment_method": "Không truyền online_outcome cho đơn COD."},
            )

        if payload.payment_method == "online":
            if payload.online_outcome is not None and payload.online_outcome not in ("paid", "failed", "unknown"):
                raise ValidationAppError(
                    "Kết quả thanh toán trực tuyến không hợp lệ.",
                    field_errors={"online_outcome": "Chọn Paid, Failed hoặc Unknown."},
                )
            if payload.online_outcome is None and not payload.shop_online_outcomes:
                raise ValidationAppError(
                    "Vui lòng chọn kết quả thanh toán trực tuyến mô phỏng.",
                    field_errors={"online_outcome": "Chọn Paid, Failed hoặc Unknown."},
                )

        begin_write(self.db, restart=True)
        try:
            # 1. Check idempotency BEFORE checking cart/stock (a retry after cart cleanup must return old orders)
            req_hash = self._build_request_hash(payload)
            existing_idem = self.repo.get_idempotency(user.id, payload.idempotency_key)
            if existing_idem:
                if not self._matches_idempotency_hash(existing_idem.request_hash, payload):
                    raise ConflictError(
                        "Khóa idempotency đã được sử dụng với nội dung đặt hàng khác.",
                        code="IDEMPOTENCY_CONFLICT",
                    )
                self.db.rollback()
                order_ids = json.loads(existing_idem.order_ids_json)
                return [build_order_out(o) for o in self.repo.get_orders_by_ids(order_ids)]

            quote, cart_items, addr_rec, address_deleted = self._compute_quote(
                user,
                buy=payload.buy,
                address_id=payload.address_id,
                shop_vouchers=payload.shop_vouchers,
                strict_address=True,
                strict_voucher=False,
            )

            if not cart_items:
                raise ValidationAppError("Giỏ hàng chưa có sản phẩm nào được chọn để thanh toán.")

            # Strictly validate multi-shop online outcomes BEFORE reserving stock/vouchers or writing orders (BUG-05)
            resolved_shop_outcomes: dict[int, str] = {}
            if payload.payment_method == "online":
                expected_shop_keys = {str(sh.shop_id) for sh in quote.shops}
                raw_shop_map = {str(k).strip(): v for k, v in (payload.shop_online_outcomes or {}).items()}
                unknown_shops = sorted(set(raw_shop_map.keys()) - expected_shop_keys)
                if unknown_shops:
                    raise ValidationAppError(
                        f"Gian hàng không thuộc đơn thanh toán hiện tại: {', '.join(unknown_shops)}.",
                        field_errors={"shop_online_outcomes": "Chứa gian hàng không thuộc đơn đặt hàng."},
                    )
                for sk, sv in raw_shop_map.items():
                    if sv not in ("paid", "failed", "unknown"):
                        raise ValidationAppError(
                            f"Kết quả thanh toán của gian hàng #{sk} không hợp lệ.",
                            field_errors={"shop_online_outcomes": "Chỉ chấp nhận paid, failed hoặc unknown."},
                        )
                if payload.online_outcome is None:
                    missing_shops = sorted(expected_shop_keys - set(raw_shop_map.keys()))
                    if missing_shops:
                        raise ValidationAppError(
                            f"Thiếu kết quả thanh toán trực tuyến cho gian hàng: {', '.join(missing_shops)}.",
                            field_errors={"shop_online_outcomes": "Cần chỉ định đầy đủ tất cả gian hàng khi không chọn kết quả chung."},
                        )
                    for sh in quote.shops:
                        resolved_shop_outcomes[sh.shop_id] = raw_shop_map[str(sh.shop_id)]
                else:
                    for sh in quote.shops:
                        resolved_shop_outcomes[sh.shop_id] = raw_shop_map.get(str(sh.shop_id), payload.online_outcome)

            quote_hash = self._quote_hash(quote, addr_rec)
            if payload.quote_hash and payload.quote_hash != quote_hash:
                raise ConflictError(
                    "Báo giá đơn hàng đã thay đổi. Vui lòng xem lại báo giá mới nhất trước khi xác nhận.",
                    code="QUOTE_CHANGED",
                    extra={"quote": self._quote_out(quote, addr_rec, address_deleted).model_dump(mode="json")},
                )

            if settings.production or payload.buy is not None or payload.expected_items is not None:
                if payload.expected_items is not None:
                    expected = sorted((i.id, i.variant_id, i.quantity, i.current_price) for i in payload.expected_items)
                    actual = sorted((i.id, i.variant_id, i.quantity, i.variant.price) for i in cart_items)
                    if expected != actual:
                        raise ConflictError(
                            "Giỏ hàng đã thay đổi. Vui lòng kiểm tra lại trước khi đặt.",
                            code="CART_CHANGED",
                        )

            # Check voucher validity strictly now after quote check
            for sh in quote.shops:
                if sh.voucher_error:
                    raise ConflictError(sh.voucher_error, code="VOUCHER_INVALID")

            # Check item availability, price changes, and shop status
            price_changes = []
            for ci in cart_items:
                v = ci.variant
                p = v.product
                s = p.shop
                if s.status != "approved":
                    raise ConflictError(f"Gian hàng '{s.name}' hiện không còn hoạt động.", code="SHOP_UNAVAILABLE")
                if p.status != "approved" or p.is_archived or not v.is_active:
                    raise ConflictError(f"Sản phẩm '{p.name} - {v.name}' hiện không còn mở bán.", code="LISTING_UNAVAILABLE")
                if ci.added_price != v.price and not payload.confirm_current_prices and not payload.quote_hash:
                    price_changes.append(
                        {
                            "cart_item_id": ci.id,
                            "product_name": p.name,
                            "variant_name": v.name,
                            "old_price": ci.added_price,
                            "new_price": v.price,
                        }
                    )
                if ci.quantity > v.stock_available:
                    raise ConflictError(
                        f"Sản phẩm '{p.name} ({v.name})' chỉ còn {v.stock_available} sản phẩm khả dụng.",
                        code="OUT_OF_STOCK",
                    )

            if price_changes:
                raise ConflictError(
                    "Giá sản phẩm trong giỏ đã thay đổi. Vui lòng xác nhận lại giá mới trước khi đặt hàng.",
                    code="PRICE_CHANGED",
                    extra={"price_changes": price_changes},
                )

            # 2. Reserve stock & vouchers atomically across ALL shops
            for ci in sorted(cart_items, key=lambda x: x.variant_id):
                if not self.inventory.reserve_variant_atomically(ci.variant_id, ci.quantity):
                    raise ConflictError(
                        f"Sản phẩm '{ci.variant.product.name} ({ci.variant.name})' vừa hết hàng.",
                        code="OUT_OF_STOCK",
                    )

            for shop in quote.shops:
                vid = shop.voucher_id
                if vid is not None:
                    v_rec = self.repo.get_voucher_by_id(vid)
                    if not v_rec or self.repo.count_user_voucher_usage(vid, user.id) >= v_rec.usage_limit_per_user:
                        raise ConflictError("Bạn đã hết lượt sử dụng mã voucher này.", code="VOUCHER_USER_LIMIT")
                    if not self.repo.reserve_voucher_slot(vid):
                        raise ConflictError("Mã voucher vừa hết lượt sử dụng.", code="VOUCHER_EXHAUSTED")

            addr_dom = CustomerMapper.address_to_domain(addr_rec)
            addr_snapshot = json.dumps(addr_dom.to_snapshot(), ensure_ascii=False)

            checkout_group_id = uuid.uuid4().hex
            now = utc_now()

            group_rec = CheckoutGroup(
                id=checkout_group_id,
                customer_id=user.id,
                customer_tier_snapshot=quote.customer_tier,
                quote_hash=quote_hash,
                payment_method=payload.payment_method,
                total_subtotal=quote.total_subtotal,
                total_voucher_discount=quote.total_voucher_discount,
                total_shipping_fee=quote.total_shipping_fee,
                total_vip_shipping_discount=quote.total_vip_shipping_discount,
                total_payable=quote.total_payable,
            )
            self.repo.add(group_rec)
            self.db.flush()

            created_orders: list[Order] = []
            for sh_q in quote.shops:
                shop_id = sh_q.shop_id
                platform_fee = sh_q.platform_fee_estimate
                seller_payout_amount = max(0, sh_q.net_goods - platform_fee)
                order_code = f"BM-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

                shop_outcome = resolved_shop_outcomes.get(shop_id) if payload.payment_method == "online" else None
                if payload.payment_method == "cod":
                    order_status = "placed"
                    payment_status = "unpaid"
                    shipment_status = "ready_to_ship"
                elif shop_outcome == "paid":
                    order_status = "placed"
                    payment_status = "paid"
                    shipment_status = "ready_to_ship"
                elif shop_outcome == "failed":
                    order_status = "pending_payment"
                    payment_status = "failed"
                    shipment_status = "not_created"
                elif shop_outcome == "unknown":
                    order_status = "pending_payment"
                    payment_status = "unknown"
                    shipment_status = "not_created"
                else:
                    raise ValidationAppError("Thiếu kết quả thanh toán trực tuyến cho gian hàng.")

                order = Order(
                    order_code=order_code,
                    customer_id=user.id,
                    shop_id=shop_id,
                    checkout_group_id=checkout_group_id,
                    order_status=order_status,
                    payment_method=payload.payment_method,
                    payment_status=payment_status,
                    shipment_status=shipment_status,
                    settlement_status="not_eligible",
                    subtotal=sh_q.subtotal,
                    voucher_id=sh_q.voucher_id,
                    voucher_code_snapshot=sh_q.voucher_code,
                    voucher_discount=sh_q.voucher_discount,
                    base_shipping_fee=sh_q.base_shipping_fee,
                    vip_shipping_discount=sh_q.vip_shipping_discount,
                    shipping_fee=sh_q.shipping_fee,
                    platform_fee=platform_fee,
                    total_amount=sh_q.total_amount,
                    seller_payout_amount=seller_payout_amount,
                    customer_tier_snapshot=quote.customer_tier,
                    source_type=quote.source_type,
                    shipping_address_snapshot_json=addr_snapshot,
                    note=self._normalize_note(payload.note),
                    payment_expires_at=(
                        now + timedelta(minutes=PAYMENT_RETRY_WINDOW_MINUTES)
                        if payload.payment_method == "online" and shop_outcome != "paid"
                        else None
                    ),
                )
                self.repo.add(order)
                self.db.flush()

                # Allocate voucher discount stably across items
                line_totals = [line.line_total for line in sh_q.items]
                allocs = DomainOrder.allocate_voucher_across_items(
                    sh_q.subtotal,
                    sh_q.voucher_discount,
                    line_totals,
                )

                for line, alloc in zip(sh_q.items, allocs, strict=True):
                    self.repo.add(
                        OrderItem(
                            order_id=order.id,
                            product_id=line.product_id,
                            variant_id=line.variant_id,
                            product_name_snapshot=line.product_name,
                            variant_name_snapshot=line.variant_name,
                            sku_snapshot=line.sku,
                            image_url_snapshot=line.image_url,
                            unit_price_snapshot=line.unit_price,
                            quantity=line.quantity,
                            line_total=line.line_total,
                            allocated_voucher_discount=alloc,
                            net_line_total=max(0, line.line_total - alloc),
                        )
                    )
                    self.inventory.record_reservation_ledger(
                        variant_id=line.variant_id,
                        quantity=line.quantity,
                        order_id=order.id,
                        actor_id=user.id,
                        reason=f"Giữ tồn cho đơn {order_code}",
                        reference_type="checkout",
                    )

                if sh_q.voucher_id is not None:
                    self.repo.add(
                        VoucherUsage(
                            voucher_id=sh_q.voucher_id,
                            user_id=user.id,
                            order_id=order.id,
                            status="reserved",
                            discount_amount=sh_q.voucher_discount,
                        )
                    )

                pay_rec = PaymentRecord(
                    order_id=order.id,
                    method=payload.payment_method,
                    status=payment_status,
                    amount=sh_q.total_amount,
                    paid_at=now if payment_status == "paid" else None,
                )
                self.repo.add(pay_rec)
                ship_rec = ShipmentRecord(
                    order_id=order.id,
                    status=shipment_status,
                )
                self.repo.add(ship_rec)
                self.db.flush()

                if payload.payment_method == "cod":
                    self.repo.add(
                        PaymentEvent(
                            order_id=order.id,
                            method="cod",
                            event_type="init",
                            amount=sh_q.total_amount,
                            status="unpaid",
                            note="Đơn COD — thanh toán khi nhận hàng",
                            actor_id=user.id,
                        )
                    )
                    self.repo.add(
                        ShipmentEvent(
                            order_id=order.id,
                            shipment_id=ship_rec.id,
                            status="ready_to_ship",
                            description="Đơn hàng đã tạo, chờ gian hàng xác nhận và chuẩn bị",
                            actor_id=user.id,
                        )
                    )
                else:
                    first_attempt_dom = DomainPaymentAttempt(
                        attempt_number=1,
                        outcome=shop_outcome,
                        amount=sh_q.total_amount,
                        actor_id=user.id,
                        note={
                            "paid": "Thanh toán trực tuyến mô phỏng thành công",
                            "failed": "Thanh toán trực tuyến mô phỏng thất bại — giải phóng tồn và voucher tạm giữ",
                            "unknown": "Giao dịch trực tuyến chưa rõ kết quả — chờ Admin đối soát",
                        }[shop_outcome],
                        created_at=now,
                    )
                    self.repo.add(
                        PaymentAttemptRecord(
                            payment_id=pay_rec.id,
                            order_id=order.id,
                            attempt_number=first_attempt_dom.attempt_number,
                            outcome=first_attempt_dom.outcome,
                            amount=first_attempt_dom.amount,
                            actor_id=user.id,
                            note=first_attempt_dom.note,
                        )
                    )
                    self.repo.add(
                        PaymentEvent(
                            order_id=order.id,
                            method="online",
                            event_type=f"online_{shop_outcome}",
                            amount=sh_q.total_amount,
                            status=payment_status,
                            note={
                                "paid": "Thanh toán trực tuyến mô phỏng thành công",
                                "failed": "Thanh toán trực tuyến mô phỏng thất bại — có thể thử thanh toán lại trong 15 phút",
                                "unknown": "Giao dịch trực tuyến chưa rõ kết quả — chờ Admin đối soát",
                            }[shop_outcome],
                            actor_id=user.id,
                        )
                    )
                    if first_attempt_dom.is_successful():
                        self.repo.add(
                            ShipmentEvent(
                                order_id=order.id,
                                shipment_id=ship_rec.id,
                                status="ready_to_ship",
                                description="Đã thanh toán trực tuyến, chờ gian hàng xác nhận",
                                actor_id=user.id,
                            )
                        )
                    elif shop_outcome == "failed":
                        self.repo.refresh(order, ["items"])
                        self.inventory.release_reserved_once(
                            order,
                            user.id,
                            f"Giải phóng tồn do thanh toán thất bại ({order_code})",
                            reference_type="payment_failed",
                        )
                        self.inventory.release_voucher_once(order, now)

                created_orders.append(order)

            # Clean ONLY cart lines belonging to confirmed COD or paid orders still matching snapshot!
            if payload.buy is None:
                cleanable_orders = [
                    o for o in created_orders if o.payment_method == "cod" or o.payment_status == "paid"
                ]
                if cleanable_orders:
                    self._clean_cart_lines_for_orders(user, cleanable_orders)

            created_ids = [o.id for o in created_orders]
            self.repo.add(
                CheckoutIdempotency(
                    user_id=user.id,
                    idempotency_key=payload.idempotency_key,
                    request_hash=req_hash,
                    checkout_group_id=checkout_group_id,
                    order_ids_json=json.dumps(created_ids),
                )
            )
            self.repo.add_audit(
                actor_id=user.id,
                actor_role=user.role,
                action="checkout_created",
                entity_type="checkout_group",
                entity_id=checkout_group_id,
                detail_json=json.dumps(
                    {
                        "order_ids": created_ids,
                        "payment_method": payload.payment_method,
                        "customer_tier": quote.customer_tier,
                    }
                ),
            )
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            existing_idem = self.repo.get_idempotency(user.id, payload.idempotency_key)
            if existing_idem:
                if not self._matches_idempotency_hash(existing_idem.request_hash, payload):
                    raise ConflictError(
                        "Khóa idempotency đã được sử dụng với nội dung đặt hàng khác.",
                        code="IDEMPOTENCY_CONFLICT",
                    )
                order_ids = json.loads(existing_idem.order_ids_json)
                return [build_order_out(o) for o in self.repo.get_orders_by_ids(order_ids)]
            raise
        except Exception:
            self.db.rollback()
            raise

        full_orders = self.repo.get_orders_by_ids(created_ids)
        return [build_order_out(o) for o in full_orders]

    @staticmethod
    def _summarize_group_orders(orders_out: list[OrderOut]) -> tuple[str, str, dict[str, int], bool]:
        counts: dict[str, int] = {}
        for o in orders_out:
            counts[o.order_status] = counts.get(o.order_status, 0) + 1
        can_retry_any = any(o.can_retry_payment for o in orders_out)
        total = len(orders_out)
        if total == 0:
            return "empty", "Không có đơn hàng trong nhóm.", counts, False
        if all(o.order_status == "cancelled" for o in orders_out):
            return "cancelled", "Tất cả đơn hàng trong nhóm đã hủy hoặc hết thời hạn thanh toán.", counts, False
        if any(o.payment_status == "unknown" for o in orders_out):
            return (
                "awaiting_reconciliation",
                "Đang có giao dịch chờ Admin đối soát. Vui lòng không thanh toán lại trên đơn đang đối soát.",
                counts,
                can_retry_any,
            )
        if all(o.payment_status == "failed" and o.order_status == "pending_payment" for o in orders_out):
            return (
                "payment_failed",
                "Thanh toán trực tuyến chưa thành công. Bạn có thể bấm Thanh toán lại ngay trên từng đơn trong thời hạn 15 phút (giữ nguyên mã đơn).",
                counts,
                can_retry_any,
            )
        if any(
            o.order_status == "cancelled"
            or o.payment_status == "failed"
            or o.failed_refund_amount > 0
            for o in orders_out
        ):
            return (
                "partial_issue",
                "Nhóm đơn nhiều gian hàng có trạng thái khác nhau giữa các shop. Kiểm tra từng đơn bên dưới để xử lý riêng.",
                counts,
                can_retry_any,
            )
        if all(o.order_status in ("delivered", "returned") for o in orders_out):
            return "completed", f"Đã hoàn tất xử lý giao nhận cho {total} đơn hàng.", counts, False
        return "active", f"Đã ghi nhận {total} đơn hàng theo từng gian hàng.", counts, can_retry_any

    def get_checkout_group(self, user: User, group_id: str) -> CheckoutGroupOut:
        OrderService(self.db).expire_overdue_orders()
        group = self.repo.get_checkout_group(group_id)
        orders = self.repo.get_orders_by_group(group_id)
        if not group and not orders:
            raise NotFoundError("Không tìm thấy nhóm đơn hàng.")
        owner_id = group.customer_id if group else orders[0].customer_id
        if owner_id != user.id:
            raise ForbiddenError("Bạn không có quyền xem nhóm đơn hàng này.")
        orders_out = [build_order_out(o) for o in orders]
        group_dom = CartOrderMapper.checkout_group_to_domain(group, orders, group_id=group_id)
        total_due = group_dom.total_due()
        awaiting_recon = group_dom.awaiting_reconciliation_amount()
        failed_dom_orders = group_dom.failed_orders()
        failed_ids = [fo.id for fo in failed_dom_orders]
        failed_codes = [fo.order_code for fo in failed_dom_orders]
        sum_status, sum_msg, status_counts, can_retry_any = self._summarize_group_orders(orders_out)
        if failed_dom_orders and sum_status == "active":
            sum_status = "partial_issue"
        return CheckoutGroupOut(
            id=group_dom.id,
            customer_tier_snapshot=group_dom.customer_tier_snapshot,
            payment_method=group_dom.payment_method,
            total_subtotal=group_dom.total_subtotal,
            total_voucher_discount=group_dom.total_voucher_discount,
            total_shipping_fee=group_dom.total_shipping_fee,
            total_vip_shipping_discount=group_dom.total_vip_shipping_discount,
            total_payable=group_dom.total_payable,
            total_due=total_due,
            awaiting_reconciliation_amount=awaiting_recon,
            failed_order_ids=failed_ids,
            failed_order_codes=failed_codes,
            summary_status=sum_status,
            summary_message=sum_msg,
            status_counts=status_counts,
            can_retry_any=can_retry_any,
            created_at=group.created_at if group else orders[0].created_at,
            orders=orders_out,
        )

    def retry_payment(self, user: User, order_id: int, payload: PaymentRetryRequest) -> OrderOut:
        if settings.production:
            raise ValidationAppError("Chỉ hỗ trợ thanh toán khi nhận hàng.", code="COD_ONLY")
        begin_write(self.db, restart=True)
        try:
            o = self.repo.get_order_by_id(order_id)
            if not o or o.customer_id != user.id:
                raise ForbiddenError("Bạn không có quyền thanh toán lại đơn hàng này.")
            if o.payment_method != "online":
                raise ConflictError("Đơn hàng này không dùng phương thức thanh toán trực tuyến.", code="NOT_ONLINE_PAYMENT")

            now = utc_now()
            effective_expires = effective_payment_deadline(o)
            if OrderService(self.db).expire_single_order_in_tx(o, now, actor_id=user.id):
                self.db.commit()
                raise ConflictError("Đã quá thời hạn 15 phút để thanh toán lại đơn hàng này.", code="PAYMENT_RETRY_EXPIRED")

            pay_dom = PaymentMapper.to_domain(o)
            can_retry, block_reason = pay_dom.can_retry(
                now,
                ensure_utc(o.created_at),
                o.order_status,
                expires_at=effective_expires,
            )
            if not can_retry:
                raise ConflictError(block_reason or "Không thể thanh toán lại đơn hàng này.", code="CANNOT_RETRY_PAYMENT")

            next_attempt_no = len(pay_dom.attempts) + 1 if isinstance(pay_dom, DomainPayCredit) else 2

            # Re-validate catalog availability before touching stock
            for it in sorted(o.items, key=lambda x: x.variant_id):
                v = self.cat_repo.get_variant_by_id(it.variant_id)
                if not v or not v.is_active or v.product.status != "approved" or v.product.is_archived or v.product.shop.status != "approved":
                    raise ConflictError(f"Sản phẩm '{it.product_name_snapshot}' hiện không còn mở bán.", code="LISTING_UNAVAILABLE")

            # Re-reserve stock AND record InventoryAdjustment in the same transaction (BUG-04)
            reserved_ok, failed_name = self.inventory.reserve_order_items_for_retry(
                o,
                user.id,
                f"Giữ lại tồn khi thanh toán lại lần #{next_attempt_no} đơn {o.order_code}",
            )
            if not reserved_ok:
                raise ConflictError(f"Sản phẩm '{failed_name}' hiện không đủ tồn để thanh toán lại.", code="OUT_OF_STOCK")

            if o.voucher_id is not None:
                v_rec = self.repo.get_voucher_by_id(o.voucher_id)
                if not v_rec:
                    raise ConflictError("Mã voucher áp dụng cho đơn này không còn tồn tại.", code="VOUCHER_INVALID")
                v_dom = VoucherMapper.to_domain(v_rec)
                user_used = self.repo.count_user_voucher_usage(o.voucher_id, user.id)
                try:
                    # Validate full policy (active, starts_at..ends_at, min_order_amount, total & per-user limits) while keeping locked o.voucher_discount!
                    v_dom.calculate_discount(shop_subtotal=o.subtotal, user_used_count=user_used, now=now)
                except DomainRuleError as exc:
                    raise ConflictError(exc.message, code=exc.code)
                if not self.repo.reserve_voucher_slot(o.voucher_id):
                    raise ConflictError("Mã voucher đã hết lượt sử dụng.", code="VOUCHER_EXHAUSTED")
                usage = self.repo.get_voucher_usage_for_order(o.id)
                if usage:
                    usage_dom = VoucherMapper.usage_to_domain(usage)
                    usage_dom.re_reserve()
                    usage.status = usage_dom.status
                    usage.released_at = usage_dom.released_at

            assert isinstance(pay_dom, DomainPayCredit)
            attempt = pay_dom.apply_attempt(
                outcome=payload.online_outcome,
                amount=o.total_amount,
                actor_id=user.id,
                note=f"Thử thanh toán lại lần #{next_attempt_no}",
                now=now,
            )

            pay_rec = o.payment_record
            if pay_rec is None:
                pay_rec = PaymentRecord(order_id=o.id, method="online", status=payload.online_outcome, amount=o.total_amount)
                self.repo.add(pay_rec)
                self.db.flush()
                o.payment_record = pay_rec

            pay_rec.status = payload.online_outcome
            if attempt.is_successful():
                pay_rec.paid_at = now
                o.payment_status = "paid"
                o.order_status = "placed"
                o.shipment_status = "ready_to_ship"
                o.inventory_released_at = None
                if o.shipment_record:
                    o.shipment_record.status = "ready_to_ship"
                if o.source_type == "cart":
                    self._clean_cart_lines_for_orders(user, [o])
                self.repo.add(
                    ShipmentEvent(
                        order_id=o.id,
                        shipment_id=o.shipment_record.id if o.shipment_record else None,
                        status="ready_to_ship",
                        description="Thanh toán lại thành công, chờ gian hàng xác nhận",
                        actor_id=user.id,
                    )
                )
            elif payload.online_outcome == "unknown":
                o.payment_status = "unknown"
                o.order_status = "pending_payment"
                o.inventory_released_at = None
            else:
                o.payment_status = "failed"
                o.order_status = "pending_payment"
                o.inventory_released_at = None
                self.inventory.release_reserved_once(
                    o,
                    user.id,
                    f"Giải phóng tồn do thanh toán lại lần #{attempt.attempt_number} thất bại ({o.order_code})",
                    reference_type="payment_failed",
                )
                self.inventory.release_voucher_once(o, now)

            self.repo.add(
                PaymentAttemptRecord(
                    payment_id=pay_rec.id,
                    order_id=o.id,
                    attempt_number=attempt.attempt_number,
                    outcome=attempt.outcome,
                    amount=attempt.amount,
                    actor_id=user.id,
                    note=attempt.note,
                )
            )
            self.repo.add(
                PaymentEvent(
                    order_id=o.id,
                    method="online",
                    event_type=f"online_retry_{payload.online_outcome}",
                    amount=o.total_amount,
                    status=payload.online_outcome,
                    note=attempt.note,
                    actor_id=user.id,
                )
            )
            self.repo.add_audit(
                actor_id=user.id,
                actor_role=user.role,
                action=f"payment_retry_{payload.online_outcome}",
                entity_type="order",
                entity_id=o.id,
                detail_json=json.dumps({"attempt_number": attempt.attempt_number}),
            )
            self.db.commit()
            return build_order_out(self.repo.get_order_by_id(o.id))
        except Exception:
            self.db.rollback()
            raise
