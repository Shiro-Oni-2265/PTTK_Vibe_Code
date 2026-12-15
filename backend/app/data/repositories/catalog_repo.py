from sqlalchemy import func, update, select, asc, desc
from sqlalchemy.orm import selectinload

from app.data.repositories.base import Repository
from app.data.entities.catalog import (
    Category,
    Shop,
    Product,
    ProductImage,
    ProductVariant,
    InventoryAdjustment,
)
from app.data.entities.commerce import Review


class CatalogRepository(Repository[
    Product | ProductVariant | ProductImage | Shop | Category | InventoryAdjustment
]):

    def list_categories(self) -> list[Category]:
        return list(
            self.db.scalars(
                select(Category).where(Category.is_active == True).order_by(Category.sort_order.asc(), Category.id.asc())
            ).all()
        )

    def get_category_by_slug(self, slug: str) -> Category | None:
        return self.db.scalar(select(Category).where(Category.slug == slug))

    def get_category_by_id(self, cat_id: int) -> Category | None:
        return self.db.get(Category, cat_id)

    def list_shops(self, status: str | None = "approved") -> list[Shop]:
        stmt = select(Shop)
        if status:
            stmt = stmt.where(Shop.status == status)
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
    ) -> tuple[list[Product], int]:
        # Subquery for min active variant price and total stock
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
            .where(
                Product.status == "approved",
                Product.is_archived == False,
                Shop.status == "approved",
            )
        )

        if product_ids_ordered is not None:
            if not product_ids_ordered:
                return [], 0
            stmt = stmt.where(Product.id.in_(product_ids_ordered))

        if q and q.strip():
            like_q = f"%{q.strip()}%"
            stmt = stmt.where(
                Product.name.ilike(like_q)
                | Product.short_description.ilike(like_q)
                | Product.brand.ilike(like_q)
                | Category.name.ilike(like_q)
            )
        if category_slug:
            stmt = stmt.where(Category.slug == category_slug)
        if shop_slug:
            stmt = stmt.where(Shop.slug == shop_slug)
        if min_price is not None:
            stmt = stmt.where(var_subq.c.max_price >= min_price)
        if max_price is not None:
            stmt = stmt.where(var_subq.c.min_price <= max_price)
        if featured is not None:
            stmt = stmt.where(Product.is_featured == featured)
        if in_stock_only:
            stmt = stmt.where(var_subq.c.total_stock > 0)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(self.db.scalar(count_stmt) or 0)

        if product_ids_ordered is not None and sort == "relevant":
            # Fetch matching and sort in Python according to RRF order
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
                )
                .where(Product.shop_id == shop_id)
                .order_by(desc(Product.updated_at), desc(Product.id))
            ).all()
        )

    def list_all_products_admin(self, status: str | None = None) -> list[Product]:
        stmt = (
            select(Product)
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
        return list(self.db.scalars(stmt).all())

    def add_inventory_adjustment(self, adj: InventoryAdjustment) -> InventoryAdjustment:
        self.db.add(adj)
        self.db.flush()
        return adj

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
            .where(ProductVariant.id == variant_id)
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
