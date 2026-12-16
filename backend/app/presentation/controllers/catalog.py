import json
from fastapi import APIRouter, Depends, Query

from app.business.domain.products import PRODUCT_TYPE_SCHEMAS
from app.business.dto.catalog import CategoryOut, PaginatedProductsOut, ProductDetailOut, ShopOut, VoucherOut
from app.business.services.catalog_service import CatalogService
from app.presentation.dependencies import provide


router = APIRouter(prefix="/api/v1", tags=["Public Catalog"])


def _collect_spec_filters(
    *,
    attrs: str | None = None,
    size: str | None = None,
    color: str | None = None,
    ram: str | None = None,
    storage: str | None = None,
    os: str | None = None,
    connection_type: str | None = None,
    author: str | None = None,
    isbn: str | None = None,
) -> dict[str, str] | None:
    filters: dict[str, str] = {}
    if attrs:
        try:
            parsed = json.loads(attrs)
            if isinstance(parsed, dict):
                for k, v in parsed.items():
                    if v is not None and str(v).strip():
                        filters[str(k)] = str(v).strip()
        except Exception:
            pass
    for key, val in (
        ("size", size),
        ("color", color),
        ("ram", ram),
        ("storage", storage),
        ("os", os),
        ("connection_type", connection_type),
        ("author", author),
        ("isbn", isbn),
    ):
        if val and val.strip():
            filters[key] = val.strip()
    return filters or None


class CatalogController:
    @staticmethod
    @router.get("/categories", response_model=list[CategoryOut])
    def list_categories(service: CatalogService = Depends(provide(CatalogService))):
        return service.list_categories()

    @staticmethod
    @router.get("/product-types")
    def list_product_types():
        return PRODUCT_TYPE_SCHEMAS


class ShopController:
    @staticmethod
    @router.get("/shops", response_model=list[ShopOut])
    def list_shops(service: CatalogService = Depends(provide(CatalogService))):
        return service.list_public_shops()

    @staticmethod
    @router.get("/shops/{slug}", response_model=ShopOut)
    def get_shop(slug: str, service: CatalogService = Depends(provide(CatalogService))):
        return service.get_public_shop(slug)

    @staticmethod
    @router.get("/shops/{slug}/vouchers", response_model=list[VoucherOut])
    def list_shop_vouchers(slug: str, service: CatalogService = Depends(provide(CatalogService))):
        return service.list_public_shop_vouchers(slug)


class ProductController:
    @staticmethod
    @router.get("/products", response_model=PaginatedProductsOut)
    def list_products(
        q: str | None = Query(default=None),
        category: str | None = Query(default=None),
        shop: str | None = Query(default=None),
        product_type: str | None = Query(default=None),
        min_price: int | None = Query(default=None, ge=0),
        max_price: int | None = Query(default=None, ge=0),
        featured: bool | None = Query(default=None),
        in_stock_only: bool = Query(default=False),
        attrs: str | None = Query(default=None),
        spec_size: str | None = Query(default=None),
        spec_color: str | None = Query(default=None),
        spec_ram: str | None = Query(default=None),
        spec_storage: str | None = Query(default=None),
        spec_os: str | None = Query(default=None),
        spec_connection_type: str | None = Query(default=None),
        spec_author: str | None = Query(default=None),
        spec_isbn: str | None = Query(default=None),
        sort: str = Query(default="relevant"),
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=60),
        service: CatalogService = Depends(provide(CatalogService)),
    ):
        spec_filters = _collect_spec_filters(
            attrs=attrs,
            size=spec_size,
            color=spec_color,
            ram=spec_ram,
            storage=spec_storage,
            os=spec_os,
            connection_type=spec_connection_type,
            author=spec_author,
            isbn=spec_isbn,
        )
        return service.list_public_products(
            q=q,
            category_slug=category,
            shop_slug=shop,
            product_type=product_type,
            min_price=min_price,
            max_price=max_price,
            featured=featured,
            in_stock_only=in_stock_only,
            spec_filters=spec_filters,
            sort=sort,
            page=page,
            page_size=page_size,
        )

    @staticmethod
    @router.get("/products/{slug_or_id}", response_model=ProductDetailOut)
    def get_product(slug_or_id: str, service: CatalogService = Depends(provide(CatalogService))):
        return service.get_public_product_detail(slug_or_id)
