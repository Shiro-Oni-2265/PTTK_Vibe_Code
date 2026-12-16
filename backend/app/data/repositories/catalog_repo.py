from sqlalchemy import asc, desc, exists, func, or_, select, update
from sqlalchemy.orm import selectinload

from app.core.spec_matcher import SPEC_FILTER_ALIASES, canonical_spec_key
from app.data.entities.catalog import (
    Category,
    InventoryAdjustment,
    Product,
    ProductImage,
    ProductVariant,
    Shop,
    VariantPriceHistory,
)
from app.data.entities.commerce import Review
from app.data.repositories.base import Repository


class CatalogRepository(Repository[
    Product | ProductVariant | ProductImage | Shop | Category | InventoryAdjustment | VariantPriceHistory
]):

    def list_categories(self) -> list[Category]:
        return list(
            self.db.scalars(
                select(Category)
                .where(Category.is_active == True)
                .order_by(Category.parent_id.asc().nullsfirst(), Category.sort_order.asc(), Category.id.asc())
            ).all()
        )

    def get_category_by_slug(self, slug: str) -> Category | None:
        return self.db.scalar(select(Category).where(Category.slug == slug))

    def get_category_by_id(self, cat_id: int) -> Category | None:
        return self.db.get(Category, cat_id)

    def category_tree_ids(self, category_slug: str) -> list[int]:
        cats = self.list_categories()
        root = next((c for c in cats if c.slug == category_slug), None)
        if not root:
            return []
        ids = {root.id}
        changed = True
        while changed:
            changed = False
            for c in cats:
                if c.parent_id in ids and c.id not in ids:
                    ids.add(c.id)
                    changed = True
        return sorted(ids)

    def list_shops(self, status: str | None = "approved", q: str | None = None) -> list[Shop]:
        stmt = select(Shop)
        if status:
            stmt = stmt.where(Shop.status == status)
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(Shop.name.ilike(like), Shop.slug.ilike(like), Shop.city.ilike(like)))
        stmt = stmt.order_by(Shop.id.asc())
        return list(self.db.scalars(stmt).all())

    def get_shop_by_slug(self, slug: str) -> Shop | None:
        return self.db.scalar(select(Shop).where(Shop.slug == slug))

    def get_shop_by_id(self, shop_id: int) -> Shop | None:
        return self.db.get(Shop, shop_id)

    def get_shop_by_owner(self, owner_id: int) -> Shop | None:
        return self.db.scalar(select(Shop).where(Shop.owner_id == owner_id))

    def get_product_by_id(self, product_id: int) -> Product | None:
        return self.db.scalar(
            select(Product)
            .options(
                selectinload(Product.images),
                selectinload(Product.variants),
                selectinload(Product.shop),
                selectinload(Product.category),
            )
            .where(Product.id == product_id)
        )

    def get_product_by_slug(self, slug: str) -> Product | None:
        return self.db.scalar(
            select(Product)
            .options(
                selectinload(Product.images),
                selectinload(Product.variants),
                selectinload(Product.shop),
                selectinload(Product.category),
            )
            .where(Product.slug == slug)
        )

    def get_variant_by_id(self, variant_id: int) -> ProductVariant | None:
        return self.db.scalar(
            select(ProductVariant)
            .options(
                selectinload(ProductVariant.product).selectinload(Product.shop),
                selectinload(ProductVariant.product).selectinload(Product.images),
            )
            .where(ProductVariant.id == variant_id)
        )

    def get_variant_by_sku(self, sku: str) -> ProductVariant | None:
        return self.db.scalar(select(ProductVariant).where(ProductVariant.sku == sku))

    def get_fresh_variant(self, variant_id: int) -> ProductVariant | None:
        v = self.db.get(ProductVariant, variant_id)
        if v is not None:
            self.db.refresh(v)
        return v

    def _same_sku_clause(
        self,
        *,
        min_price: int | None,
        max_price: int | None,
        in_stock_only: bool,
        spec_filters: dict[str, str] | None,
    ):
        conds = [
            ProductVariant.product_id == Product.id,
            ProductVariant.is_active == True,
        ]
        if min_price is not None:
            conds.append(ProductVariant.price >= min_price)
        if max_price is not None:
            conds.append(ProductVariant.price <= max_price)
        if in_stock_only:
            conds.append(ProductVariant.stock_available > 0)
        if spec_filters:
            for raw_k, raw_v in spec_filters.items():
                val = (raw_v or "").strip()
                if not val:
                    continue
                kind, keys = canonical_spec_key(raw_k)
                sku_keys, sku_matches, product_matches = [], [], []
                for k in keys:
                    path = f'$."{k}"'
                    variant = func.json_extract(ProductVariant.attributes_json, path)
                    product = func.json_extract(Product.specs_json, path)
                    sku_keys.append(variant.is_not(None) & (func.trim(func.cast(variant, Product.slug.type)) != ""))
                    sku_matches.append(func.bm_spec_match(kind, variant, val) == 1)
                    product_matches.append(func.bm_spec_match(kind, product, val) == 1)
                # SKU-level attribute overrides product-level fallback; all constraints hold on the SAME SKU row.
                conds.append(or_(*sku_matches, (~or_(*sku_keys)) & or_(*product_matches)))
        return exists(select(1).where(*conds))

    def _apply_public_filters(
        self,
        stmt,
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
    ):
        stmt = stmt.where(
            Product.status == "approved",
            Product.is_archived == False,
            Shop.status == "approved",
            self._same_sku_clause(
                min_price=min_price,
                max_price=max_price,
                in_stock_only=in_stock_only,
                spec_filters=spec_filters,
            ),
        )
        if q and q.strip():
            like_q = f"%{q.strip()}%"
            stmt = stmt.where(
                Product.name.ilike(like_q)
                | Product.short_description.ilike(like_q)
                | Product.brand.ilike(like_q)
                | Category.name.ilike(like_q)
            )
        if category_slug:
            cat_ids = self.category_tree_ids(category_slug)
            if not cat_ids:
                stmt = stmt.where(Product.id == -1)
            else:
                stmt = stmt.where(Product.category_id.in_(cat_ids))
        if shop_slug:
            stmt = stmt.where(Shop.slug == shop_slug)
        if product_type:
            stmt = stmt.where(Product.product_type == product_type.strip().lower())
        if featured is not None:
            stmt = stmt.where(Product.is_featured == featured)
        return stmt

    def matching_public_product_ids(
        self,
        *,
        category_slug: str | None = None,
        shop_slug: str | None = None,
        product_type: str | None = None,
        min_price: int | None = None,
        max_price: int | None = None,
        in_stock_only: bool = False,
        spec_filters: dict[str, str] | None = None,
    ) -> set[int]:
        stmt = (
            select(Product.id)
            .join(Shop, Product.shop_id == Shop.id)
            .join(Category, Product.category_id == Category.id)
        )
        stmt = self._apply_public_filters(
            stmt,
            category_slug=category_slug,
            shop_slug=shop_slug,
            product_type=product_type,
            min_price=min_price,
            max_price=max_price,
            in_stock_only=in_stock_only,
            spec_filters=spec_filters,
        )
        return {int(pid) for pid in self.db.scalars(stmt).all()}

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
    ) -> tuple[list[Product], int]:
        var_subq = (
            select(
                ProductVariant.product_id.label("pid"),
                func.min(ProductVariant.price).label("min_price"),
                func.max(ProductVariant.price).label("max_price"),
                func.sum(ProductVariant.stock_available).label("total_stock"),
            )
            .where(ProductVariant.is_active == True)
            .group_by(ProductVariant.product_id)
            .subquery()
        )

        stmt = (
            select(Product)
            .join(Shop, Product.shop_id == Shop.id)
            .join(Category, Product.category_id == Category.id)
            .join(var_subq, var_subq.c.pid == Product.id)
            .options(
                selectinload(Product.images),
                selectinload(Product.variants),
                selectinload(Product.shop),
                selectinload(Product.category),
            )
        )

        if product_ids_ordered is not None:
            if not product_ids_ordered:
                return [], 0
            stmt = stmt.where(Product.id.in_(product_ids_ordered))

        stmt = self._apply_public_filters(
            stmt,
            q=q,
            category_slug=category_slug,
            shop_slug=shop_slug,
            product_type=product_type,
            min_price=min_price,
            max_price=max_price,
            featured=featured,
            in_stock_only=in_stock_only,
            spec_filters=spec_filters,
        )

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(self.db.scalar(count_stmt) or 0)

        if product_ids_ordered is not None and sort == "relevant":
            rows = list(self.db.scalars(stmt).all())
            order_map = {pid: idx for idx, pid in enumerate(product_ids_ordered)}
            rows.sort(key=lambda p: order_map.get(p.id, 999999))
            start = (page - 1) * page_size
            return rows[start : start + page_size], total

        if sort == "newest":
            stmt = stmt.order_by(desc(Product.created_at), desc(Product.id))
        elif sort == "price_asc":
            stmt = stmt.order_by(asc(var_subq.c.min_price), desc(Product.id))
        elif sort == "price_desc":
            stmt = stmt.order_by(desc(var_subq.c.min_price), desc(Product.id))
        else:
            stmt = stmt.order_by(desc(Product.is_featured), desc(Product.id))

        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        return list(self.db.scalars(stmt).all()), total

    def get_rating_stats_map(self, product_ids: list[int]) -> dict[int, tuple[float, int]]:
        if not product_ids:
            return {}
        rows = self.db.execute(
            select(
                Review.product_id,
                func.avg(Review.rating),
                func.count(Review.id),
            )
            .where(Review.product_id.in_(product_ids))
            .group_by(Review.product_id)
        ).all()
        return {int(pid): (round(float(avg or 0.0), 1), int(cnt or 0)) for pid, avg, cnt in rows}

    def list_shop_products(self, shop_id: int) -> list[Product]:
        return list(
            self.db.scalars(
                select(Product)
                .options(
                    selectinload(Product.images),
                    selectinload(Product.variants),
                    selectinload(Product.category),
                    selectinload(Product.shop),
                )
                .where(Product.shop_id == shop_id)
                .order_by(desc(Product.updated_at), desc(Product.id))
            ).all()
        )

    def list_all_products_admin(self, status: str | None = None, q: str | None = None) -> list[Product]:
        stmt = (
            select(Product)
            .join(Shop, Product.shop_id == Shop.id)
            .options(
                selectinload(Product.images),
                selectinload(Product.variants),
                selectinload(Product.shop),
                selectinload(Product.category),
            )
            .order_by(desc(Product.updated_at), desc(Product.id))
        )
        if status:
            stmt = stmt.where(Product.status == status)
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(Product.name.ilike(like), Product.slug.ilike(like), Shop.name.ilike(like)))
        return list(self.db.scalars(stmt).all())

    def add_inventory_adjustment(self, adj: InventoryAdjustment) -> InventoryAdjustment:
        self.db.add(adj)
        self.db.flush()
        return adj

    def add_price_history(self, rec: VariantPriceHistory) -> VariantPriceHistory:
        self.db.add(rec)
        self.db.flush()
        return rec

    def list_variant_price_history(self, variant_id: int) -> list[VariantPriceHistory]:
        return list(
            self.db.scalars(
                select(VariantPriceHistory)
                .where(VariantPriceHistory.variant_id == variant_id)
                .order_by(desc(VariantPriceHistory.created_at), desc(VariantPriceHistory.id))
            ).all()
        )

    def list_variant_inventory_history(self, variant_id: int) -> list[InventoryAdjustment]:
        return list(
            self.db.scalars(
                select(InventoryAdjustment)
                .where(InventoryAdjustment.variant_id == variant_id)
                .order_by(desc(InventoryAdjustment.created_at), desc(InventoryAdjustment.id))
            ).all()
        )

    def list_index_products(self) -> list[Product]:
        return list(
            self.db.scalars(
                select(Product)
                .join(Shop, Product.shop_id == Shop.id)
                .options(
                    selectinload(Product.category),
                    selectinload(Product.variants),
                )
                .where(
                    Product.status == "approved",
                    Product.is_archived == False,
                    Shop.status == "approved",
                )
                .order_by(Product.id.asc())
            ).all()
        )

    def consume_reserved(self, variant_id: int, quantity: int) -> bool:
        return self.db.execute(
            update(ProductVariant)
            .where(
                ProductVariant.id == variant_id,
                ProductVariant.stock_reserved >= quantity,
            )
            .values(stock_reserved=ProductVariant.stock_reserved - quantity)
        ).rowcount == 1

    def reserve(self, variant_id: int, quantity: int) -> bool:
        return self.db.execute(
            update(ProductVariant)
            .where(
                ProductVariant.id == variant_id,
                ProductVariant.stock_available >= quantity,
            )
            .values(
                stock_available=ProductVariant.stock_available - quantity,
                stock_reserved=ProductVariant.stock_reserved + quantity,
            )
        ).rowcount == 1

    def release_reserved(self, variant_id: int, quantity: int):
        return self.db.execute(
            update(ProductVariant)
            .where(ProductVariant.id == variant_id, ProductVariant.stock_reserved >= quantity)
            .values(
                stock_available=ProductVariant.stock_available + quantity,
                stock_reserved=ProductVariant.stock_reserved - quantity,
            )
        )

    def restock(self, variant_id: int, quantity: int):
        return self.db.execute(
            update(ProductVariant)
            .where(ProductVariant.id == variant_id)
            .values(stock_available=ProductVariant.stock_available + quantity)
        )

    def adjust_stock(self, variant_id: int, delta: int) -> bool:
        return self.db.execute(
            update(ProductVariant)
            .where(
                ProductVariant.id == variant_id,
                ProductVariant.stock_available + delta >= 0,
            )
            .values(stock_available=ProductVariant.stock_available + delta)
        ).rowcount == 1

    def count_products(self, shop_id: int):
        return self.db.scalar(select(func.count(Product.id)).where(Product.shop_id == shop_id))

    def count_active_products(self, shop_id: int):
        return self.db.scalar(
            select(func.count(Product.id)).where(
                Product.shop_id == shop_id,
                Product.status == "approved",
                Product.is_archived == False,
            )
        )

    def active_counts_by_shop(self):
        return self.db.execute(
            select(Product.shop_id, func.count(Product.id))
            .where(Product.status == "approved", Product.is_archived == False)
            .group_by(Product.shop_id)
        ).all()
