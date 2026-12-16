import re
from collections import defaultdict
from sqlalchemy.orm import Session

from app.business.domain.customer import DomainRuleError
from app.business.dto.commerce import (
    CartAddRequest,
    CartItemOut,
    CartOut,
    CartShopGroupOut,
    CartUpdateRequest,
)
from app.business.mappers import CartOrderMapper
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.data.entities.commerce import CartItem
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository


class CartService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.cat_repo = CatalogRepository(db)

    def direct_items(self, user: User, buy: str) -> list[CartItem]:
        """Build transient lines without modifying persistent cart. Prices come from catalog."""
        tokens = buy.split(",")
        if len(tokens) > 100:
            raise ValidationAppError("Chỉ mua trực tiếp tối đa 100 phân loại mỗi lần.")
        items: list[CartItem] = []
        seen: set[int] = set()
        for token in tokens:
            if not re.fullmatch(r"[1-9][0-9]{0,17}:[1-9][0-9]?", token):
                raise ValidationAppError("Phân loại hoặc số lượng mua không hợp lệ.")
            variant_id, quantity = map(int, token.split(":"))
            if variant_id in seen:
                raise ValidationAppError("Phân loại bị lặp trong danh sách mua.")
            seen.add(variant_id)
            variant = self.cat_repo.get_variant_by_id(variant_id)
            if not variant:
                raise NotFoundError("Không tìm thấy phân loại đã chọn.")
            items.append(
                CartItem(
                    id=-variant_id,
                    user_id=user.id,
                    variant=variant,
                    variant_id=variant_id,
                    selected=True,
                    quantity=quantity,
                    added_price=variant.price,
                )
            )
        return items

    def get_cart(self, user: User, buy: str | None = None) -> CartOut:
        items = self.direct_items(user, buy) if buy is not None else self.repo.list_cart_items(user.id)
        by_shop: dict[int, list[CartItemOut]] = defaultdict(list)
        shop_meta: dict[int, tuple[str, str, str]] = {}

        has_price_changes = False
        has_unavailable_selected = False
        selected_count = 0
        selected_subtotal = 0

        for ci in items:
            v = ci.variant
            p = v.product
            s = p.shop
            shop_meta[s.id] = (s.slug, s.name, s.city)

            unavailable_reason = None
            if s.status != "approved":
                unavailable_reason = "Gian hàng đang tạm ngưng hoạt động."
            elif p.status != "approved" or p.is_archived:
                unavailable_reason = "Sản phẩm hiện không còn mở bán."
            elif not v.is_active:
                unavailable_reason = "Phân loại này đã ngừng bán."
            elif v.stock_available <= 0:
                unavailable_reason = "Phân loại này đã hết hàng."
            elif ci.quantity > v.stock_available:
                unavailable_reason = f"Chỉ còn {v.stock_available} sản phẩm khả dụng."

            is_available = unavailable_reason is None
            price_changed = ci.added_price != v.price
            if price_changed and ci.selected:
                has_price_changes = True
            if not is_available and ci.selected:
                has_unavailable_selected = True

            primary_img = next((img.url for img in p.images if img.is_primary), None)
            thumb = primary_img or (p.images[0].url if p.images else None)
            line_total = v.price * ci.quantity

            if ci.selected:
                selected_count += ci.quantity
                selected_subtotal += line_total

            by_shop[s.id].append(
                CartItemOut(
                    id=ci.id,
                    variant_id=v.id,
                    product_id=p.id,
                    product_slug=p.slug,
                    product_name=p.name,
                    variant_name=v.name,
                    sku=v.sku,
                    image_url=thumb,
                    current_price=v.price,
                    added_price=ci.added_price,
                    price_changed=price_changed,
                    quantity=ci.quantity,
                    selected=ci.selected,
                    stock_available=v.stock_available,
                    is_available=is_available,
                    unavailable_reason=unavailable_reason,
                    line_total=line_total,
                )
            )

        groups = []
        for shop_id, shop_items in by_shop.items():
            slug, name, city = shop_meta[shop_id]
            sel_sub = sum(i.line_total for i in shop_items if i.selected)
            groups.append(
                CartShopGroupOut(
                    shop_id=shop_id,
                    shop_slug=slug,
                    shop_name=name,
                    shop_city=city,
                    items=shop_items,
                    selected_subtotal=sel_sub,
                )
            )

        return CartOut(
            groups=groups,
            total_items=sum(ci.quantity for ci in items),
            selected_count=selected_count,
            selected_subtotal=selected_subtotal,
            has_price_changes=has_price_changes,
            has_unavailable_selected=has_unavailable_selected,
        )

    def add_item(self, user: User, payload: CartAddRequest) -> CartOut:
        v = self.cat_repo.get_variant_by_id(payload.variant_id)
        if (
            not v
            or not v.is_active
            or v.product.status != "approved"
            or v.product.is_archived
            or v.product.shop.status != "approved"
        ):
            raise NotFoundError("Sản phẩm hoặc phân loại không khả dụng.")
        if v.stock_available <= 0:
            raise ConflictError("Phân loại sản phẩm này đã hết hàng.", code="OUT_OF_STOCK")

        records = self.repo.list_cart_items(user.id)
        domain_cart = CartOrderMapper.cart_to_domain(user.id, records)
        try:
            merged = domain_cart.add_or_merge(
                variant_id=v.id,
                product_id=v.product.id,
                shop_id=v.product.shop_id,
                sku=v.sku,
                product_name=v.product.name,
                variant_name=v.name,
                quantity=payload.quantity,
                current_price=v.price,
                stock_available=v.stock_available,
            )
        except DomainRuleError as exc:
            if exc.status_code == 409:
                raise ConflictError(exc.message, code=exc.code)
            raise ValidationAppError(exc.message, code=exc.code)

        existing = self.repo.get_cart_item(user.id, v.id)
        if existing:
            existing.quantity = merged.quantity
            existing.added_price = merged.added_price
            existing.selected = True
        else:
            self.repo.add(
                CartItem(
                    user_id=user.id,
                    variant_id=v.id,
                    quantity=merged.quantity,
                    selected=True,
                    added_price=v.price,
                )
            )
        self.db.commit()
        return self.get_cart(user)

    def update_item(self, user: User, item_id: int, payload: CartUpdateRequest) -> CartOut:
        ci = self.repo.get_cart_item_by_id(item_id, user.id)
        if not ci:
            raise NotFoundError("Không tìm thấy sản phẩm trong giỏ hàng.")
        v = self.cat_repo.get_variant_by_id(ci.variant_id)
        if not v:
            raise NotFoundError("Phân loại sản phẩm không còn tồn tại.")

        records = self.repo.list_cart_items(user.id)
        domain_cart = CartOrderMapper.cart_to_domain(user.id, records)
        try:
            if payload.quantity is not None:
                domain_cart.update_quantity(item_id, payload.quantity, v.stock_available)
                ci.quantity = payload.quantity
        except DomainRuleError as exc:
            if exc.status_code == 409:
                raise ConflictError(exc.message, code=exc.code)
            raise ValidationAppError(exc.message, code=exc.code)

        if payload.selected is not None:
            ci.selected = payload.selected
        if payload.confirm_price:
            ci.added_price = v.price

        self.db.commit()
        return self.get_cart(user)

    def select_shop(self, user: User, shop_id: int, selected: bool) -> CartOut:
        self.repo.select_shop_cart_items(user.id, shop_id, selected)
        self.db.commit()
        return self.get_cart(user)

    def confirm_all_prices(self, user: User, *, only_selected: bool = True) -> CartOut:
        items = self.repo.list_cart_items(user.id)
        for ci in items:
            if not only_selected or ci.selected:
                ci.added_price = ci.variant.price
        self.db.commit()
        return self.get_cart(user)

    def remove_item(self, user: User, item_id: int) -> CartOut:
        ci = self.repo.get_cart_item_by_id(item_id, user.id)
        if not ci:
            raise NotFoundError("Không tìm thấy sản phẩm trong giỏ hàng.")
        self.repo.delete_cart_item(ci)
        self.db.commit()
        return self.get_cart(user)

    def repurchase_preview(self, user: User, order_id: int) -> dict:
        o = self.repo.get_order_by_id(order_id)
        if not o or o.customer_id != user.id:
            raise NotFoundError("Không tìm thấy đơn hàng.")
        tokens = []
        warnings = []
        for it in o.items:
            v = self.cat_repo.get_variant_by_id(it.variant_id)
            if not v or not v.is_active or v.product.status != "approved" or v.product.is_archived or v.product.shop.status != "approved":
                warnings.append(f"{it.product_name_snapshot} ({it.variant_name_snapshot}) hiện không còn mở bán.")
                continue
            if v.stock_available <= 0:
                warnings.append(f"{it.product_name_snapshot} ({it.variant_name_snapshot}) đã hết hàng.")
                continue
            qty = min(it.quantity, v.stock_available)
            if qty < it.quantity:
                warnings.append(f"{it.product_name_snapshot} ({it.variant_name_snapshot}) chỉ còn {v.stock_available} sản phẩm.")
            if v.price != it.unit_price_snapshot:
                warnings.append(f"Giá của {it.product_name_snapshot} đã thay đổi từ {it.unit_price_snapshot}đ thành {v.price}đ.")
            tokens.append(f"{v.id}:{qty}")
        if not tokens:
            raise ConflictError(
                warnings[0] if warnings else "Không có sản phẩm nào trong đơn còn khả dụng để mua lại.",
                code="REPURCHASE_UNAVAILABLE",
            )
        buy = ",".join(tokens)
        return {"buy": buy, "warnings": warnings, "cart": self.get_cart(user, buy)}
