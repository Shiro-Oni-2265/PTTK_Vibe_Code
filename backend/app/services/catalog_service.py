import json
import math
import uuid
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.models.catalog import (
    Category,
    InventoryAdjustment,
    Product,
    ProductImage,
    ProductVariant,
    Shop,
)
from app.models.commerce import OrderItem
from app.models.user import User
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.commerce_repo import CommerceRepository
from app.schemas.catalog import (
    CategoryOut,
    PaginatedProductsOut,
    ProductCardOut,
    ProductCreateRequest,
    ProductDetailOut,
    ProductImageOut,
    ProductUpdateRequest,
    ProductVariantOut,
    ReviewOut,
    ShopOut,
    ShopUpdateRequest,
    StockAdjustRequest,
    VariantInput,
    VariantUpdateRequest,
)
from app.services.auth_service import slugify_vi


def _safe_json_dict(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else {}
    except Exception:
        return {}


def build_product_card(
    p: Product,
    rating_map: dict[int, tuple[float, int]],
    *,
    min_price: int | None = None,
    max_price: int | None = None,
    in_stock_only: bool = False,
) -> ProductCardOut:
    matches = [
        v for v in p.variants
        if v.is_active
        and (min_price is None or v.price >= min_price)
        and (max_price is None or v.price <= max_price)
        and (not in_stock_only or v.stock_available > 0)
    ]
    cheapest = min(matches, key=lambda v: (v.price, v.stock_available == 0, v.id), default=None)
    original_price = cheapest.original_price if cheapest else None
    if original_price is not None and original_price <= cheapest.price:
        original_price = None
    filtered = min_price is not None or max_price is not None or in_stock_only
    total_stock = sum(v.stock_available for v in matches)
    primary_img = next((img.url for img in p.images if img.is_primary), None)
    thumb = primary_img or (p.images[0].url if p.images else None)
    avg_rating, rev_cnt = rating_map.get(p.id, (0.0, 0))
    return ProductCardOut(
        id=p.id,
        slug=p.slug,
        name=p.name,
        brand=p.brand,
        short_description=p.short_description,
        status=p.status,
        is_featured=p.is_featured,
        thumbnail_url=thumb,
        min_price=cheapest.price if cheapest else 0,
        matched_variant_id=cheapest.id if filtered and cheapest else None,
        max_price=max((v.price for v in matches), default=0),
        original_price=original_price,
        total_stock=total_stock,
        rating_avg=avg_rating,
        review_count=rev_cnt,
        category_id=p.category_id,
        category_slug=p.category.slug if p.category else "",
        category_name=p.category.name if p.category else "",
        shop_id=p.shop_id,
        shop_slug=p.shop.slug if p.shop else "",
        shop_name=p.shop.name if p.shop else "",
        shop_city=p.shop.city if p.shop else "",
    )


def build_product_detail(
    p: Product,
    rating_map: dict[int, tuple[float, int]],
    reviews: list[ReviewOut],
) -> ProductDetailOut:
    card = build_product_card(p, rating_map)
    return ProductDetailOut(
        **card.model_dump(),
        description=p.description,
        specs=_safe_json_dict(p.specs_json),
        rejection_reason=p.rejection_reason,
        images=[
            ProductImageOut(
                id=img.id,
                url=img.url,
                alt_text=img.alt_text,
                sort_order=img.sort_order,
                is_primary=img.is_primary,
            )
            for img in sorted(p.images, key=lambda x: (x.sort_order, x.id))
        ],
        variants=[
            ProductVariantOut(
                id=v.id,
                sku=v.sku,
                name=v.name,
                attributes=_safe_json_dict(v.attributes_json),
                price=v.price,
                original_price=v.original_price,
                stock_available=v.stock_available,
                stock_reserved=v.stock_reserved,
                is_active=v.is_active,
                is_default=v.is_default,
            )
            for v in p.variants
        ],
        reviews=reviews,
    )


class CatalogService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CatalogRepository(db)
        self.commerce_repo = CommerceRepository(db)

    def list_categories(self) -> list[CategoryOut]:
        return [
            CategoryOut(
                id=c.id,
                slug=c.slug,
                name=c.name,
                description=c.description,
                icon_name=c.icon_name,
                image_url=c.image_url,
                sort_order=c.sort_order,
            )
            for c in self.repo.list_categories()
        ]

    def list_public_shops(self) -> list[ShopOut]:
        shops = self.repo.list_shops(status="approved")
        counts = dict(
            self.db.execute(
                select(Product.shop_id, func.count(Product.id)).join(Product.category)
                .where(Product.status == "approved", Product.is_archived.is_(False), Category.is_active.is_(True),
                       Product.variants.any(ProductVariant.is_active.is_(True)))
                .group_by(Product.shop_id)
            ).all()
        )
        return [
            ShopOut(
                id=s.id,
                owner_id=s.owner_id,
                slug=s.slug,
                name=s.name,
                description=s.description,
                logo_url=s.logo_url,
                banner_url=s.banner_url,
                city=s.city,
                status=s.status,
                created_at=s.created_at,
                product_count=int(counts.get(s.id, 0)),
            )
            for s in shops
        ]

    def get_public_shop(self, slug: str) -> ShopOut:
        s = self.repo.get_shop_by_slug(slug)
        if not s or s.status != "approved":
            raise NotFoundError("Không tìm thấy gian hàng.")
        cnt = int(
            self.db.scalar(
                select(func.count(Product.id)).join(Product.category).where(
                    Category.is_active.is_(True),
                    Product.variants.any(ProductVariant.is_active.is_(True)),
                    Product.shop_id == s.id,
                    Product.status == "approved",
                    Product.is_archived == False,
                )
            )
            or 0
        )
        return ShopOut(
            id=s.id,
            owner_id=s.owner_id,
            slug=s.slug,
            name=s.name,
            description=s.description,
            logo_url=s.logo_url,
            banner_url=s.banner_url,
            city=s.city,
            status=s.status,
            created_at=s.created_at,
            product_count=cnt,
        )

    def list_public_products(
        self,
        *,
        q: str | None = None,
        category_slug: str | None = None,
        shop_slug: str | None = None,
        min_price: int | None = None,
        max_price: int | None = None,
        featured: bool | None = None,
        in_stock_only: bool = False,
        sort: str = "relevant",
        page: int = 1,
        page_size: int = 20,
        product_ids_ordered: list[int] | None = None,
    ) -> PaginatedProductsOut:
        products, total = self.repo.list_public_products(
            q=q,
            category_slug=category_slug,
            shop_slug=shop_slug,
            min_price=min_price,
            max_price=max_price,
            featured=featured,
            in_stock_only=in_stock_only,
            sort=sort,
            page=page,
            page_size=page_size,
            product_ids_ordered=product_ids_ordered,
        )
        rating_map = self.repo.get_rating_stats_map([p.id for p in products])
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedProductsOut(
            items=[
                build_product_card(p, rating_map, min_price=min_price, max_price=max_price, in_stock_only=in_stock_only)
                for p in products
            ],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_public_product_detail(self, slug_or_id: str) -> ProductDetailOut:
        p = (
            self.repo.get_product_by_id(int(slug_or_id))
            if slug_or_id.isdigit()
            else self.repo.get_product_by_slug(slug_or_id)
        )
        if (not p or p.status != "approved" or p.is_archived or not p.shop or p.shop.status != "approved"
                or not p.category.is_active or not any(v.is_active for v in p.variants)):
            raise NotFoundError("Sản phẩm không tồn tại hoặc chưa được mở bán.")
        rating_map = self.repo.get_rating_stats_map([p.id])
        raw_reviews = self.commerce_repo.list_product_reviews(p.id)
        reviews = [
            ReviewOut(
                id=r.id,
                order_item_id=r.order_item_id,
                product_id=r.product_id,
                customer_name=r.customer.full_name if r.customer else "Khách hàng",
                variant_name=r.order_item.variant_name_snapshot if r.order_item else "",
                rating=r.rating,
                comment=r.comment,
                created_at=r.created_at,
            )
            for r in raw_reviews
        ]
        return build_product_detail(p, rating_map, reviews)

    # Seller operations
    def _require_seller_shop(self, user: User) -> Shop:
        shop = self.repo.get_shop_by_owner(user.id)
        if not shop:
            raise NotFoundError("Tài khoản người bán chưa có gian hàng.")
        return shop

    def get_seller_shop(self, user: User) -> ShopOut:
        s = self._require_seller_shop(user)
        cnt = int(self.db.scalar(select(func.count(Product.id)).where(Product.shop_id == s.id)) or 0)
        return ShopOut(
            id=s.id,
            owner_id=s.owner_id,
            slug=s.slug,
            name=s.name,
            description=s.description,
            logo_url=s.logo_url,
            banner_url=s.banner_url,
            city=s.city,
            status=s.status,
            rejection_reason=s.rejection_reason,
            created_at=s.created_at,
            product_count=cnt,
        )

    def update_seller_shop(self, user: User, payload: ShopUpdateRequest) -> ShopOut:
        s = self._require_seller_shop(user)
        s.name = payload.name.strip()
        s.description = payload.description.strip() if payload.description else None
        s.city = payload.city.strip()
        self.db.commit()
        return self.get_seller_shop(user)

    def list_seller_products(self, user: User) -> list[ProductDetailOut]:
        shop = self._require_seller_shop(user)
        products = self.repo.list_shop_products(shop.id)
        rating_map = self.repo.get_rating_stats_map([p.id for p in products])
        return [build_product_detail(p, rating_map, []) for p in products]

    def create_seller_product(self, user: User, payload: ProductCreateRequest) -> ProductDetailOut:
        shop = self._require_seller_shop(user)
        cat = self.repo.get_category_by_id(payload.category_id)
        if not cat or not cat.is_active:
            raise ValidationAppError("Danh mục không hợp lệ.", field_errors={"category_id": "Danh mục không tồn tại."})

        # Validate unique SKUs
        seen_skus = set()
        for v in payload.variants:
            sku = v.sku.strip().upper()
            if sku in seen_skus or self.repo.get_variant_by_sku(sku):
                raise ConflictError(f"Mã SKU '{sku}' đã tồn tại.", code="DUPLICATE_SKU")
            seen_skus.add(sku)

        slug = f"{slugify_vi(payload.name)}-{uuid.uuid4().hex[:6]}"
        p = Product(
            shop_id=shop.id,
            category_id=cat.id,
            slug=slug,
            name=payload.name.strip(),
            brand=payload.brand.strip() or "Không thương hiệu",
            short_description=payload.short_description.strip(),
            description=payload.description.strip(),
            specs_json=json.dumps(payload.specs, ensure_ascii=False),
            status="pending",
        )
        self.db.add(p)
        self.db.flush()

        for idx, url in enumerate(payload.image_urls):
            self.db.add(
                ProductImage(
                    product_id=p.id,
                    url=url.strip(),
                    alt_text=p.name,
                    sort_order=idx,
                    is_primary=(idx == 0),
                )
            )

        for idx, v in enumerate(payload.variants):
            var = ProductVariant(
                product_id=p.id,
                sku=v.sku.strip().upper(),
                name=v.name.strip() or "Mặc định",
                attributes_json=json.dumps(v.attributes, ensure_ascii=False),
                price=v.price,
                original_price=v.original_price,
                stock_available=v.stock_available,
                stock_reserved=0,
                is_active=v.is_active,
                is_default=(v.is_default or (idx == 0 and len(payload.variants) == 1)),
            )
            self.db.add(var)
            self.db.flush()
            if v.stock_available > 0:
                self.repo.add_inventory_adjustment(
                    InventoryAdjustment(
                        variant_id=var.id,
                        actor_id=user.id,
                        delta_available=v.stock_available,
                        delta_reserved=0,
                        reason="Khởi tạo tồn kho khi tạo sản phẩm",
                        reference_type="manual",
                        reference_id=p.id,
                    )
                )

        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="product_created",
            entity_type="product",
            entity_id=p.id,
            detail_json=json.dumps({"shop_id": shop.id, "name": p.name}, ensure_ascii=False),
        )
        self.db.commit()
        created = self.repo.get_product_by_id(p.id)
        return build_product_detail(created, {}, [])

    def update_seller_product(self, user: User, product_id: int, payload: ProductUpdateRequest) -> ProductDetailOut:
        shop = self._require_seller_shop(user)
        p = self.repo.get_product_by_id(product_id)
        if not p or p.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền chỉnh sửa sản phẩm này.")

        if payload.category_id is not None:
            category = self.repo.get_category_by_id(payload.category_id)
            if not category or not category.is_active:
                raise ValidationAppError("Danh mục không tồn tại.")
            p.category = category
        if payload.name is not None:
            p.name = payload.name.strip()
        if payload.brand is not None:
            p.brand = payload.brand.strip()
        if payload.short_description is not None:
            p.short_description = payload.short_description.strip()
        if payload.description is not None:
            p.description = payload.description.strip()
        if payload.specs is not None:
            p.specs_json = json.dumps(payload.specs, ensure_ascii=False)
        if payload.image_urls is not None:
            p.images.clear()
            self.db.flush()
            for idx, url in enumerate(payload.image_urls):
                p.images.append(
                    ProductImage(
                        product_id=p.id,
                        url=url.strip(),
                        alt_text=p.name,
                        sort_order=idx,
                        is_primary=(idx == 0),
                    )
                )

        # Business rule: editing listing content sends it back to pending approval
        p.status = "pending"
        p.rejection_reason = None

        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="product_updated_to_pending",
            entity_type="product",
            entity_id=p.id,
        )
        self.db.commit()
        updated = self.repo.get_product_by_id(p.id)
        return build_product_detail(updated, {}, [])

    def add_seller_variant(self, user: User, product_id: int, payload: VariantInput) -> ProductVariantOut:
        shop = self._require_seller_shop(user)
        p = self.repo.get_product_by_id(product_id)
        if not p or p.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền thao tác trên sản phẩm này.")
        sku = payload.sku.strip().upper()
        if self.repo.get_variant_by_sku(sku):
            raise ConflictError(f"Mã SKU '{sku}' đã tồn tại.", code="DUPLICATE_SKU")

        var = ProductVariant(
            product_id=p.id,
            sku=sku,
            name=payload.name.strip(),
            attributes_json=json.dumps(payload.attributes, ensure_ascii=False),
            price=payload.price,
            original_price=payload.original_price,
            stock_available=payload.stock_available,
            stock_reserved=0,
            is_active=payload.is_active,
            is_default=payload.is_default,
        )
        self.db.add(var)
        self.db.flush()
        if payload.stock_available > 0:
            self.repo.add_inventory_adjustment(
                InventoryAdjustment(
                    variant_id=var.id,
                    actor_id=user.id,
                    delta_available=payload.stock_available,
                    delta_reserved=0,
                    reason="Khởi tạo tồn kho khi thêm phân loại",
                    reference_type="manual",
                    reference_id=var.id,
                )
            )
        self.db.commit()
        return ProductVariantOut(
            id=var.id,
            sku=var.sku,
            name=var.name,
            attributes=_safe_json_dict(var.attributes_json),
            price=var.price,
            original_price=var.original_price,
            stock_available=var.stock_available,
            stock_reserved=var.stock_reserved,
            is_active=var.is_active,
            is_default=var.is_default,
        )

    def update_seller_variant(self, user: User, variant_id: int, payload: VariantUpdateRequest) -> ProductVariantOut:
        shop = self._require_seller_shop(user)
        var = self.repo.get_variant_by_id(variant_id)
        if not var or var.product.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền sửa phân loại này.")
        if payload.name is not None:
            var.name = payload.name.strip()
        if payload.attributes is not None:
            var.attributes_json = json.dumps(payload.attributes, ensure_ascii=False)
        if payload.price is not None:
            var.price = payload.price
        if payload.original_price is not None:
            var.original_price = payload.original_price
        if payload.is_active is not None:
            var.is_active = payload.is_active
        self.db.commit()
        self.db.refresh(var)
        return ProductVariantOut(
            id=var.id,
            sku=var.sku,
            name=var.name,
            attributes=_safe_json_dict(var.attributes_json),
            price=var.price,
            original_price=var.original_price,
            stock_available=var.stock_available,
            stock_reserved=var.stock_reserved,
            is_active=var.is_active,
            is_default=var.is_default,
        )

    def adjust_seller_stock(self, user: User, variant_id: int, payload: StockAdjustRequest) -> ProductVariantOut:
        shop = self._require_seller_shop(user)
        var = self.repo.get_variant_by_id(variant_id)
        if not var or var.product.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền điều chỉnh tồn kho phân loại này.")
        if payload.delta == 0:
            raise ValidationAppError("Số lượng điều chỉnh phải khác 0.")

        res = self.db.execute(
            update(ProductVariant)
            .where(
                ProductVariant.id == variant_id,
                ProductVariant.stock_available + payload.delta >= 0,
            )
            .values(stock_available=ProductVariant.stock_available + payload.delta)
        )
        if res.rowcount != 1:
            raise ConflictError("Tồn khả dụng không đủ để giảm theo số lượng yêu cầu.", code="INSUFFICIENT_STOCK")

        self.repo.add_inventory_adjustment(
            InventoryAdjustment(
                variant_id=variant_id,
                actor_id=user.id,
                delta_available=payload.delta,
                delta_reserved=0,
                reason=payload.reason.strip(),
                reference_type="manual",
                reference_id=variant_id,
            )
        )
        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="stock_adjusted",
            entity_type="variant",
            entity_id=variant_id,
            detail_json=json.dumps({"delta": payload.delta, "reason": payload.reason}, ensure_ascii=False),
        )
        self.db.commit()
        self.db.refresh(var)
        return ProductVariantOut(
            id=var.id,
            sku=var.sku,
            name=var.name,
            attributes=_safe_json_dict(var.attributes_json),
            price=var.price,
            original_price=var.original_price,
            stock_available=var.stock_available,
            stock_reserved=var.stock_reserved,
            is_active=var.is_active,
            is_default=var.is_default,
        )

    def archive_or_deactivate_product(self, user: User, product_id: int) -> None:
        shop = self._require_seller_shop(user)
        p = self.repo.get_product_by_id(product_id)
        if not p or p.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền thao tác sản phẩm này.")
        has_orders = self.db.scalar(
            select(func.count(OrderItem.id)).where(OrderItem.product_id == p.id)
        )
        # Never hard delete commercial data that appeared in orders
        p.status = "inactive"
        p.is_archived = True
        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="product_archived",
            entity_type="product",
            entity_id=p.id,
            detail_json=json.dumps({"had_orders": bool(has_orders)}),
        )
        self.db.commit()
