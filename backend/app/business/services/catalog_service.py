import json
import math
import uuid
from sqlalchemy.orm import Session

from app.business.domain.customer import DomainRuleError
from app.business.domain.products import (
    InventoryAdjustment as DomainInventoryAdjustment,
    ProductImage as DomainProductImage,
    ProductVariant as DomainProductVariant,
    VariantPriceHistory as DomainVariantPriceHistory,
    build_product_domain,
)
from app.business.mappers import ProductMapper
from app.business.dto.catalog import (
    CategoryOut,
    InventoryAdjustmentOut,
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
    VariantHistoryOut,
    VariantInput,
    VariantPriceHistoryOut,
    VariantUpdateRequest,
    VoucherCreateRequest,
    VoucherOut,
    VoucherUpdateRequest,
)
from app.business.services.auth_service import slugify_vi
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.time_utils import ensure_utc, utc_now
from app.data.entities.catalog import (
    InventoryAdjustment,
    Product,
    ProductImage,
    ProductVariant,
    Shop,
    VariantPriceHistory,
)
from app.data.entities.commerce import Voucher
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository


def _safe_json_dict(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else {}
    except Exception:
        return {}


def _to_voucher_out(v: Voucher) -> VoucherOut:
    return VoucherOut(
        id=v.id,
        shop_id=v.shop_id,
        code=v.code,
        title=v.title,
        discount_type=v.discount_type,
        discount_value=v.discount_value,
        min_order_amount=v.min_order_amount,
        max_discount_amount=v.max_discount_amount,
        usage_limit_total=v.usage_limit_total,
        used_count=v.used_count,
        usage_limit_per_user=v.usage_limit_per_user,
        starts_at=v.starts_at,
        ends_at=v.ends_at,
        is_active=v.is_active,
        created_at=v.created_at,
    )


def build_product_card(p: Product, rating_map: dict[int, tuple[float, int]]) -> ProductCardOut:
    active_vars = [v for v in p.variants if v.is_active]
    min_price = min((v.price for v in active_vars), default=0)
    max_price = max((v.price for v in active_vars), default=0)
    orig_candidates = [v.original_price for v in active_vars if v.original_price and v.original_price > v.price]
    original_price = min(orig_candidates) if orig_candidates else None
    total_stock = sum(v.stock_available for v in active_vars)
    primary_img = next((img.url for img in p.images if img.is_primary), None)
    thumb = primary_img or (p.images[0].url if p.images else None)
    avg_rating, rev_cnt = rating_map.get(p.id, (0.0, 0))
    return ProductCardOut(
        id=p.id,
        slug=p.slug,
        name=p.name,
        brand=p.brand,
        product_type=getattr(p, "product_type", "general") or "general",
        short_description=p.short_description,
        status=p.status,
        is_featured=p.is_featured,
        thumbnail_url=thumb,
        min_price=min_price,
        max_price=max_price,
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
        approved_at=getattr(p, "approved_at", None),
    )


def _to_variant_out(v: ProductVariant) -> ProductVariantOut:
    return ProductVariantOut(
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
        variants=[_to_variant_out(v) for v in p.variants],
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
                parent_id=c.parent_id,
                slug=c.slug,
                name=c.name,
                description=c.description,
                icon_name=c.icon_name,
                image_url=c.image_url,
                default_product_type=c.default_product_type or "general",
                sort_order=c.sort_order,
            )
            for c in self.repo.list_categories()
        ]

    def list_public_shops(self) -> list[ShopOut]:
        shops = self.repo.list_shops(status="approved")
        counts = dict(self.repo.active_counts_by_shop())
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
        cnt = int(self.repo.count_active_products(s.id) or 0)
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

    def list_public_shop_vouchers(self, slug: str) -> list[VoucherOut]:
        s = self.repo.get_shop_by_slug(slug)
        if not s or s.status != "approved":
            raise NotFoundError("Không tìm thấy gian hàng.")
        now = utc_now()
        vouchers = self.commerce_repo.list_shop_vouchers(s.id, active_only=True)
        visible = [
            _to_voucher_out(v)
            for v in vouchers
            if ensure_utc(v.starts_at) <= now <= ensure_utc(v.ends_at) and v.used_count < v.usage_limit_total
        ]
        return visible

    def list_public_products(
        self,
        *,
        q: str | None = None,
        category_slug: str | None = None,
        shop_slug: str | None = None,
        product_type: str | None = None,
        min_price: int | None = None,
        max_price: int | None = None,
        featured: bool | None = None,
        in_stock_only: bool = False,
        spec_filters: dict[str, str] | None = None,
        sort: str = "relevant",
        page: int = 1,
        page_size: int = 20,
        product_ids_ordered: list[int] | None = None,
    ) -> PaginatedProductsOut:
        products, total = self.repo.list_public_products(
            q=q,
            category_slug=category_slug,
            shop_slug=shop_slug,
            product_type=product_type,
            min_price=min_price,
            max_price=max_price,
            featured=featured,
            in_stock_only=in_stock_only,
            spec_filters=spec_filters,
            sort=sort,
            page=page,
            page_size=page_size,
            product_ids_ordered=product_ids_ordered,
        )
        rating_map = self.repo.get_rating_stats_map([p.id for p in products])
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return PaginatedProductsOut(
            items=[build_product_card(p, rating_map) for p in products],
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
        if not p or p.status != "approved" or p.is_archived or not p.shop or p.shop.status != "approved":
            raise NotFoundError("Sản phẩm không tồn tại hoặc chưa được mở bán.")
        rating_map = self.repo.get_rating_stats_map([p.id])
        raw_reviews = self.commerce_repo.list_product_reviews(p.id)
        reviews = [
            ReviewOut(
                id=r.id,
                order_item_id=r.order_item_id,
                product_id=r.product_id,
                customer_id=r.customer_id,
                customer_name=r.customer.full_name if r.customer else "Khách hàng",
                variant_name=r.order_item.variant_name_snapshot if r.order_item else "",
                rating=r.rating,
                comment=r.comment,
                created_at=r.created_at,
                updated_at=getattr(r, "updated_at", None),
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
        cnt = int(self.repo.count_products(s.id) or 0)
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
            suspended_reason=s.suspended_reason,
            created_at=s.created_at,
            product_count=cnt,
        )

    def update_seller_shop(self, user: User, payload: ShopUpdateRequest) -> ShopOut:
        s = self._require_seller_shop(user)
        s.name = payload.name.strip()
        s.description = payload.description.strip() if payload.description else None
        s.city = payload.city.strip()
        resubmit = s.status == "rejected"
        if resubmit:
            s.status = "pending"
            s.rejection_reason = None
            s.approved_at = s.approved_by = None
        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            entity_type="shop",
            entity_id=s.id,
            action="shop_resubmitted" if resubmit else "shop_updated",
        )
        self.db.commit()
        return self.get_seller_shop(user)

    def list_seller_products(self, user: User) -> list[ProductDetailOut]:
        shop = self._require_seller_shop(user)
        products = self.repo.list_shop_products(shop.id)
        rating_map = self.repo.get_rating_stats_map([p.id for p in products])
        return [build_product_detail(p, rating_map, []) for p in products]

    def _sync_product_default_sku(self, p: Product) -> None:
        variant_dicts = [
            {
                "id": v.id,
                "sku": v.sku,
                "is_active": bool(v.is_active),
                "is_default": bool(v.is_default),
                "attributes": _safe_json_dict(v.attributes_json),
            }
            for v in sorted(p.variants, key=lambda x: (x.id is None, x.id or 0))
        ]
        dom = build_product_domain(
            product_type=p.product_type or "general",
            id=p.id,
            shop_id=p.shop_id,
            category_id=p.category_id,
            slug=p.slug,
            name=p.name,
            brand=p.brand,
            status=p.status,
            specs=_safe_json_dict(p.specs_json),
            variants=variant_dicts,
        )
        validated = dom.validate_publication_variants()
        default_by_sku = {vd["sku"]: bool(vd.get("is_default", False)) for vd in validated}
        for v in p.variants:
            v.is_default = default_by_sku.get(v.sku, False)

    def _invalidate_product_approval(
        self,
        p: Product,
        actor: User,
        action: str,
        detail: dict | None = None,
    ) -> None:
        """Invalidate prior approval on content/SKU changes while preserving hidden visibility if currently hidden."""
        p.approved_at = None
        p.rejection_reason = None
        if p.status != "hidden":
            p.status = "pending"
            p.is_archived = False
        self.commerce_repo.add_audit(
            actor_id=actor.id,
            actor_role=actor.role,
            action=action,
            entity_type="product",
            entity_id=p.id,
            detail_json=json.dumps(detail or {"status": p.status}, ensure_ascii=False),
        )

    def create_seller_product(self, user: User, payload: ProductCreateRequest) -> ProductDetailOut:
        shop = self._require_seller_shop(user)
        cat = self.repo.get_category_by_id(payload.category_id)
        if not cat:
            raise ValidationAppError("Danh mục không hợp lệ.", field_errors={"category_id": "Danh mục không tồn tại."})

        variant_dicts = [v.model_dump() for v in payload.variants]
        ptype = payload.product_type.strip().lower() if payload.product_type else "general"
        img_doms = [
            DomainProductImage(url=url.strip(), alt_text=payload.name.strip(), sort_order=idx, is_primary=False)
            for idx, url in enumerate(payload.image_urls)
        ]
        try:
            cat_dom = ProductMapper.category_to_domain(cat)
            dom = build_product_domain(
                product_type=ptype,
                shop_id=shop.id,
                category_id=cat.id,
                name=payload.name,
                brand=payload.brand,
                specs=payload.specs,
                variants=variant_dicts,
                images=img_doms,
            )
            cat_dom.add_product(dom)
            normalized_specs = dom.validate_and_normalize_specs()
            validated_variants = dom.validate_publication_variants()
            dom.set_primary_image(url=payload.primary_image_url, index=0 if not payload.primary_image_url else None)
            for v_dom in validated_variants:
                if v_dom.original_price is not None and v_dom.original_price < v_dom.price:
                    raise DomainRuleError("Giá gốc (niêm yết) không được thấp hơn giá bán.", code="INVALID_ORIGINAL_PRICE", status_code=422)
        except DomainRuleError as exc:
            raise ValidationAppError(exc.message, code=exc.code)

        seen_skus = set()
        for v in payload.variants:
            sku = v.sku.strip().upper()
            if sku in seen_skus or self.repo.get_variant_by_sku(sku):
                raise ConflictError(f"Mã SKU '{sku}' đã tồn tại.", code="DUPLICATE_SKU")
            seen_skus.add(sku)

        slug = f"{slugify_vi(payload.name)}-{uuid.uuid4().hex[:6]}"
        p = Product(
            shop_id=shop.id,
            category_id=dom.category_id,
            product_type=dom.product_type,
            slug=slug,
            name=payload.name.strip(),
            brand=payload.brand.strip() or "Không thương hiệu",
            short_description=payload.short_description.strip(),
            description=payload.description.strip(),
            specs_json=json.dumps(normalized_specs, ensure_ascii=False),
            status="pending",
        )
        self.repo.add(p)
        self.db.flush()

        for img_dom in dom.images:
            self.repo.add(
                ProductImage(
                    product_id=p.id,
                    url=img_dom.url,
                    alt_text=p.name,
                    sort_order=img_dom.sort_order,
                    is_primary=img_dom.is_primary,
                )
            )

        for idx, v in enumerate(payload.variants):
            make_def = bool(validated_variants[idx].is_default)
            init_var_dom = DomainProductVariant(
                id=None,
                product_id=p.id,
                sku=v.sku.strip().upper(),
                name=v.name.strip() or "Mặc định",
                attributes=dict(v.attributes),
                price=v.price,
                original_price=v.original_price,
                stock_available=0,
                stock_reserved=0,
                is_active=v.is_active,
                is_default=make_def,
            )
            if v.stock_available > 0:
                init_adj_dom = DomainInventoryAdjustment(
                    variant_id=0,
                    actor_id=user.id,
                    delta_available=v.stock_available,
                    delta_reserved=0,
                    reason="Khởi tạo tồn kho khi tạo sản phẩm",
                    reference_type="manual",
                    reference_id=p.id,
                )
                init_adj_dom.apply_to(init_var_dom)

            var = ProductVariant(
                product_id=p.id,
                sku=init_var_dom.sku,
                name=init_var_dom.name,
                attributes_json=json.dumps(v.attributes, ensure_ascii=False),
                price=init_var_dom.price,
                original_price=init_var_dom.original_price,
                stock_available=init_var_dom.stock_available,
                stock_reserved=0,
                is_active=init_var_dom.is_active,
                is_default=init_var_dom.is_default,
            )
            self.repo.add(var)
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
            detail_json=json.dumps({"shop_id": shop.id, "name": p.name, "product_type": ptype}, ensure_ascii=False),
        )
        self.db.commit()
        created = self.repo.get_product_by_id(p.id)
        return build_product_detail(created, {}, [])

    def update_seller_product(self, user: User, product_id: int, payload: ProductUpdateRequest) -> ProductDetailOut:
        shop = self._require_seller_shop(user)
        p = self.repo.get_product_by_id(product_id)
        if not p or p.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền chỉnh sửa sản phẩm này.")

        old_snapshot = (
            p.category_id,
            p.product_type,
            p.name,
            p.brand,
            p.short_description,
            p.description,
            _safe_json_dict(p.specs_json),
            [img.url for img in sorted(p.images, key=lambda x: x.sort_order)],
        )

        target_cat_rec = None
        if payload.category_id is not None:
            category = self.repo.get_category_by_id(payload.category_id)
            if not category:
                raise ValidationAppError("Danh mục không tồn tại.")
            target_cat_rec = category
        if payload.product_type is not None:
            p.product_type = payload.product_type.strip().lower()
        if payload.name is not None:
            p.name = payload.name.strip()
        if payload.brand is not None:
            p.brand = payload.brand.strip()
        if payload.short_description is not None:
            p.short_description = payload.short_description.strip()
        if payload.description is not None:
            p.description = payload.description.strip()

        specs_data = payload.specs if payload.specs is not None else _safe_json_dict(p.specs_json)
        existing_primary_url = next((img.url for img in p.images if img.is_primary), None)
        img_doms = (
            [
                DomainProductImage(url=url.strip(), alt_text=p.name, sort_order=idx, is_primary=False)
                for idx, url in enumerate(payload.image_urls)
            ]
            if payload.image_urls is not None
            else [ProductMapper.image_to_domain(img) for img in sorted(p.images, key=lambda x: (x.sort_order, x.id or 0))]
        )
        try:
            dom = build_product_domain(
                product_type=p.product_type,
                id=p.id,
                shop_id=p.shop_id,
                category_id=p.category_id,
                slug=p.slug,
                name=p.name,
                brand=p.brand,
                status=p.status,
                specs=specs_data,
                variants=[ProductMapper.variant_to_domain(v) for v in p.variants],
                images=img_doms,
            )
            if target_cat_rec is not None:
                cat_dom = ProductMapper.category_to_domain(target_cat_rec)
                cat_dom.add_product(dom)
                p.category = target_cat_rec
                p.category_id = dom.category_id
                p.product_type = dom.product_type
            normalized_specs = dom.validate_and_normalize_specs()
            dom.validate_publication_variants()
            preferred_primary = payload.primary_image_url or existing_primary_url
            dom.set_primary_image(url=preferred_primary)
        except DomainRuleError as exc:
            raise ValidationAppError(exc.message, code=exc.code)
        p.specs_json = json.dumps(normalized_specs, ensure_ascii=False)

        if payload.image_urls is not None:
            p.images.clear()
            self.db.flush()
            for img_dom in dom.images:
                p.images.append(
                    ProductImage(
                        product_id=p.id,
                        url=img_dom.url,
                        alt_text=p.name,
                        sort_order=img_dom.sort_order,
                        is_primary=img_dom.is_primary,
                    )
                )
        elif payload.primary_image_url is not None:
            primary_by_id = {img_dom.id: img_dom.is_primary for img_dom in dom.images if img_dom.id is not None}
            for img_rec in p.images:
                img_rec.is_primary = primary_by_id.get(img_rec.id, False)

        new_images = (
            [u.strip() for u in payload.image_urls]
            if payload.image_urls is not None
            else [img.url for img in sorted(p.images, key=lambda x: x.sort_order)]
        )
        new_snapshot = (
            p.category_id,
            p.product_type,
            p.name,
            p.brand,
            p.short_description,
            p.description,
            normalized_specs,
            new_images,
        )
        content_changed = new_snapshot != old_snapshot

        if content_changed or p.status in ("rejected", "inactive"):
            self._invalidate_product_approval(
                p,
                user,
                "product_updated_approval_invalidated" if p.status == "hidden" else "product_updated_to_pending",
                {"status": p.status, "content_changed": content_changed},
            )
        else:
            self.commerce_repo.add_audit(
                actor_id=user.id,
                actor_role=user.role,
                action="product_updated_no_content_change",
                entity_type="product",
                entity_id=p.id,
            )
        self.db.commit()
        updated = self.repo.get_product_by_id(p.id)
        return build_product_detail(updated, {}, [])

    def resubmit_seller_product(self, user: User, product_id: int) -> ProductDetailOut:
        shop = self._require_seller_shop(user)
        p = self.repo.get_product_by_id(product_id)
        if not p or p.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền thao tác sản phẩm này.")
        if p.status != "rejected":
            raise ConflictError("Chỉ có thể gửi duyệt lại sản phẩm bị từ chối.", code="INVALID_PRODUCT_STATE")
        p.status = "pending"
        p.rejection_reason = None
        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="product_resubmitted",
            entity_type="product",
            entity_id=p.id,
        )
        self.db.commit()
        return build_product_detail(self.repo.get_product_by_id(p.id), {}, [])

    def hide_seller_product(self, user: User, product_id: int) -> ProductDetailOut:
        shop = self._require_seller_shop(user)
        p = self.repo.get_product_by_id(product_id)
        if not p or p.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền thao tác sản phẩm này.")
        if p.status != "approved":
            raise ConflictError("Chỉ có thể tạm ẩn sản phẩm đang mở bán.", code="INVALID_PRODUCT_STATE")
        p.status = "hidden"
        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="product_hidden",
            entity_type="product",
            entity_id=p.id,
        )
        self.db.commit()
        return build_product_detail(self.repo.get_product_by_id(p.id), {}, [])

    def mark_seller_product_primary_image(self, user: User, product_id: int, image_id: int) -> ProductDetailOut:
        shop = self._require_seller_shop(user)
        p = self.repo.get_product_by_id(product_id)
        if not p or p.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền thao tác sản phẩm này.")
        dom = ProductMapper.to_domain(p)
        try:
            chosen = dom.set_primary_image(image_id=image_id)
        except DomainRuleError as exc:
            if exc.status_code == 404:
                raise NotFoundError(exc.message)
            raise ValidationAppError(exc.message, code=exc.code)
        primary_map = {img.id: img.is_primary for img in dom.images if img.id is not None}
        for idx, img_rec in enumerate(sorted(p.images, key=lambda x: (not primary_map.get(x.id, False), x.sort_order, x.id))):
            img_rec.is_primary = primary_map.get(img_rec.id, False)
            img_rec.sort_order = idx
        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="product_primary_image_changed",
            entity_type="product",
            entity_id=p.id,
            detail_json=json.dumps({"image_id": chosen.id if chosen else image_id}),
        )
        self.db.commit()
        return build_product_detail(self.repo.get_product_by_id(p.id), {}, [])

    def reopen_seller_product(self, user: User, product_id: int) -> ProductDetailOut:
        shop = self._require_seller_shop(user)
        p = self.repo.get_product_by_id(product_id)
        if not p or p.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền thao tác sản phẩm này.")
        if p.status not in ("hidden", "inactive"):
            raise ConflictError("Chỉ mở bán lại được sản phẩm đang tạm ẩn.", code="INVALID_PRODUCT_STATE")
        shop_dom = ProductMapper.shop_to_domain(shop)
        prod_dom = ProductMapper.to_domain(p)
        try:
            published = shop_dom.publish_product(prod_dom)
        except DomainRuleError as exc:
            if exc.status_code == 409:
                raise ConflictError(exc.message, code=exc.code)
            if exc.status_code == 403:
                raise ForbiddenError(exc.message)
            raise ValidationAppError(exc.message, code=exc.code)
        default_by_sku = {v.sku: v.is_default for v in prod_dom.variants}
        for v_rec in p.variants:
            v_rec.is_default = default_by_sku.get(v_rec.sku, False)
        p.is_archived = prod_dom.is_archived
        p.status = "approved" if published else "pending"
        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="product_reopened",
            entity_type="product",
            entity_id=p.id,
            detail_json=json.dumps({"restored_status": p.status, "published": published}),
        )
        self.db.commit()
        return build_product_detail(self.repo.get_product_by_id(p.id), {}, [])

    def add_seller_variant(self, user: User, product_id: int, payload: VariantInput) -> ProductVariantOut:
        shop = self._require_seller_shop(user)
        p = self.repo.get_product_by_id(product_id)
        if not p or p.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền thao tác trên sản phẩm này.")
        if not payload.is_active and payload.is_default:
            raise ValidationAppError("SKU ngừng hoạt động không được đặt làm SKU mặc định.", code="INACTIVE_DEFAULT_SKU")
        sku = payload.sku.strip().upper()
        if len(p.variants) >= 30:
            raise ValidationAppError("Mỗi sản phẩm có tối đa 30 phân loại.")
        if self.repo.get_variant_by_sku(sku):
            raise ConflictError(f"Mã SKU '{sku}' đã tồn tại.", code="DUPLICATE_SKU")

        if payload.is_default and payload.is_active:
            for existing in p.variants:
                existing.is_default = False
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
            is_default=bool(payload.is_default and payload.is_active),
        )
        self.repo.add(var)
        self.db.flush()
        p = self.repo.get_product_by_id(p.id)
        try:
            self._sync_product_default_sku(p)
        except DomainRuleError as exc:
            self.db.rollback()
            raise ValidationAppError(exc.message, code=exc.code)

        if payload.stock_available > 0:
            var_dom = ProductMapper.variant_to_domain(var)
            var_dom.stock_available = 0
            adj_dom = DomainInventoryAdjustment(
                variant_id=var.id,
                actor_id=user.id,
                delta_available=payload.stock_available,
                delta_reserved=0,
                reason="Khởi tạo tồn kho khi thêm phân loại",
                reference_type="manual",
                reference_id=var.id,
            )
            adj_dom.apply_to(var_dom)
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
        self.repo.refresh(var)
        return _to_variant_out(var)

    def update_seller_variant(self, user: User, variant_id: int, payload: VariantUpdateRequest) -> ProductVariantOut:
        shop = self._require_seller_shop(user)
        var = self.repo.get_variant_by_id(variant_id)
        if not var or var.product.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền sửa phân loại này.")
        product = self.repo.get_product_by_id(var.product_id)
        var = next(v for v in product.variants if v.id == variant_id)

        next_active = var.is_active if payload.is_active is None else payload.is_active
        if payload.is_default is True and not next_active:
            raise ValidationAppError("SKU mặc định phải đang hoạt động.", code="INACTIVE_DEFAULT_SKU")

        if payload.is_active is False and not any(other.id != var.id and other.is_active for other in product.variants):
            raise ValidationAppError("Phải giữ ít nhất một phân loại đang hoạt động. Bạn có thể tạm ẩn cả sản phẩm.")

        characteristic_changed = False
        if payload.name is not None and payload.name.strip() != var.name:
            var.name = payload.name.strip()
            characteristic_changed = True
        if payload.attributes is not None and payload.attributes != _safe_json_dict(var.attributes_json):
            var.attributes_json = json.dumps(payload.attributes, ensure_ascii=False)
            characteristic_changed = True

        old_orig = var.original_price
        var_dom = ProductMapper.variant_to_domain(var)
        orig_updated = False
        if "original_price" in payload.model_fields_set and payload.original_price != var.original_price:
            var_dom.original_price = payload.original_price
            orig_updated = True

        target_price = payload.price if payload.price is not None else var_dom.price
        try:
            var_dom.change_price(target_price)
        except DomainRuleError as exc:
            self.db.rollback()
            raise ValidationAppError(exc.message, code=exc.code)

        var.original_price = var_dom.original_price
        var.price = var_dom.price
        if var_dom.price_history:
            for h_dom in var_dom.price_history:
                self.repo.add_price_history(
                    VariantPriceHistory(
                        variant_id=var.id,
                        actor_id=user.id,
                        old_price=h_dom.old_price,
                        new_price=h_dom.new_price,
                        old_original_price=old_orig,
                        new_original_price=var.original_price,
                    )
                )
        elif orig_updated:
            self.repo.add_price_history(
                VariantPriceHistory(
                    variant_id=var.id,
                    actor_id=user.id,
                    old_price=var.price,
                    new_price=var.price,
                    old_original_price=old_orig,
                    new_original_price=var.original_price,
                )
            )

        if payload.is_active is not None:
            var.is_active = payload.is_active
            if not var.is_active and var.is_default:
                var.is_default = False

        if payload.is_default is True:
            for other in product.variants:
                other.is_default = (other.id == var.id)
        elif payload.is_default is False and var.is_default:
            var.is_default = False

        try:
            self._sync_product_default_sku(product)
        except DomainRuleError as exc:
            self.db.rollback()
            raise ValidationAppError(exc.message, code=exc.code)

        if characteristic_changed and product.status in ("approved", "hidden", "rejected"):
            self._invalidate_product_approval(
                product,
                user,
                "variant_characteristics_approval_invalidated",
                {"variant_id": var.id, "status": product.status},
            )

        self.db.commit()
        self.repo.refresh(var)
        return _to_variant_out(var)

    def adjust_seller_stock(self, user: User, variant_id: int, payload: StockAdjustRequest) -> ProductVariantOut:
        shop = self._require_seller_shop(user)
        var = self.repo.get_variant_by_id(variant_id)
        if not var or var.product.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền điều chỉnh tồn kho phân loại này.")
        if payload.delta == 0:
            raise ValidationAppError("Số lượng điều chỉnh phải khác 0.")

        var_dom = ProductMapper.variant_to_domain(var)
        adj_dom = DomainInventoryAdjustment(
            variant_id=variant_id,
            actor_id=user.id,
            delta_available=payload.delta,
            delta_reserved=0,
            reason=payload.reason.strip(),
            reference_type="manual",
            reference_id=variant_id,
        )
        try:
            adj_dom.apply_to(var_dom)
        except DomainRuleError as exc:
            if exc.status_code == 409:
                raise ConflictError(exc.message, code=exc.code)
            raise ValidationAppError(exc.message, code=exc.code)

        adjusted = self.repo.adjust_stock(variant_id, payload.delta)
        if not adjusted:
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
        self.repo.refresh(var)
        return _to_variant_out(var)

    def get_variant_history(self, user: User, variant_id: int) -> VariantHistoryOut:
        shop = self._require_seller_shop(user)
        var = self.repo.get_variant_by_id(variant_id)
        if not var or var.product.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền xem lịch sử phân loại này.")
        prices = self.repo.list_variant_price_history(variant_id)
        inv = self.repo.list_variant_inventory_history(variant_id)
        return VariantHistoryOut(
            variant=_to_variant_out(var),
            price_history=[
                VariantPriceHistoryOut(
                    id=ph.id,
                    old_price=ph.old_price,
                    new_price=ph.new_price,
                    price_change=ProductMapper.price_history_to_domain(ph).price_change(),
                    old_original_price=ph.old_original_price,
                    new_original_price=ph.new_original_price,
                    actor_id=ph.actor_id,
                    created_at=ph.created_at,
                )
                for ph in prices
            ],
            inventory_history=[
                InventoryAdjustmentOut(
                    id=ia.id,
                    delta_available=ia.delta_available,
                    delta_reserved=ia.delta_reserved,
                    reason=ia.reason,
                    reference_type=ia.reference_type,
                    reference_id=ia.reference_id,
                    actor_id=ia.actor_id,
                    created_at=ia.created_at,
                )
                for ia in inv
            ],
        )

    def archive_or_deactivate_product(self, user: User, product_id: int) -> None:
        shop = self._require_seller_shop(user)
        p = self.repo.get_product_by_id(product_id)
        if not p or p.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền thao tác sản phẩm này.")
        has_orders = self.commerce_repo.count_order_items(p.id)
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

    # Shop Vouchers
    def list_seller_vouchers(self, user: User) -> list[VoucherOut]:
        shop = self._require_seller_shop(user)
        return [_to_voucher_out(v) for v in self.commerce_repo.list_shop_vouchers(shop.id)]

    def create_seller_voucher(self, user: User, payload: VoucherCreateRequest) -> VoucherOut:
        from app.business.mappers import VoucherMapper

        shop = self._require_seller_shop(user)
        code = payload.code.strip().upper()
        if self.commerce_repo.get_shop_voucher_by_code(shop.id, code):
            raise ConflictError(f"Mã voucher '{code}' đã tồn tại trong gian hàng.", code="DUPLICATE_VOUCHER")
        starts_at = ensure_utc(payload.starts_at) if payload.starts_at else utc_now()
        ends_at = ensure_utc(payload.ends_at)
        v = Voucher(
            shop_id=shop.id,
            code=code,
            title=payload.title.strip() or f"Ưu đãi {code}",
            discount_type=payload.discount_type,
            discount_value=payload.discount_value,
            min_order_amount=payload.min_order_amount,
            max_discount_amount=payload.max_discount_amount,
            usage_limit_total=payload.usage_limit_total,
            used_count=0,
            usage_limit_per_user=payload.usage_limit_per_user,
            starts_at=starts_at,
            ends_at=ends_at,
            is_active=payload.is_active,
        )
        try:
            VoucherMapper.to_domain(v).validate_definition()
        except DomainRuleError as exc:
            raise ValidationAppError(exc.message, code=exc.code)
        self.commerce_repo.add(v)
        self.db.flush()
        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="voucher_created",
            entity_type="voucher",
            entity_id=v.id,
            detail_json=json.dumps({"code": code, "shop_id": shop.id}),
        )
        self.db.commit()
        self.commerce_repo.refresh(v)
        return _to_voucher_out(v)

    def update_seller_voucher(self, user: User, voucher_id: int, payload: VoucherUpdateRequest) -> VoucherOut:
        from app.business.mappers import VoucherMapper

        shop = self._require_seller_shop(user)
        v = self.commerce_repo.get_voucher_by_id(voucher_id)
        if not v or v.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền chỉnh sửa voucher này.")
        if payload.title is not None:
            v.title = payload.title.strip() or v.title
        if payload.min_order_amount is not None:
            v.min_order_amount = payload.min_order_amount
        if "max_discount_amount" in payload.model_fields_set:
            v.max_discount_amount = payload.max_discount_amount
        if payload.usage_limit_total is not None:
            v.usage_limit_total = payload.usage_limit_total
        if payload.usage_limit_per_user is not None:
            v.usage_limit_per_user = payload.usage_limit_per_user
        if payload.ends_at is not None:
            v.ends_at = ensure_utc(payload.ends_at)
        if payload.is_active is not None:
            v.is_active = payload.is_active
        try:
            VoucherMapper.to_domain(v).validate_definition()
        except DomainRuleError as exc:
            self.db.rollback()
            raise ValidationAppError(exc.message, code=exc.code)
        self.commerce_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="voucher_updated",
            entity_type="voucher",
            entity_id=v.id,
            detail_json=json.dumps({"code": v.code}),
        )
        self.db.commit()
        self.commerce_repo.refresh(v)
        return _to_voucher_out(v)
