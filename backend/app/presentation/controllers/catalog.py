from fastapi import APIRouter, Depends, Query

from app.business.dto.catalog import CategoryOut, PaginatedProductsOut, ProductDetailOut, ShopOut
from app.business.services.catalog_service import CatalogService
from app.presentation.dependencies import provide


router = APIRouter(prefix="/api/v1", tags=["Public Catalog"])


class CatalogController:
    @staticmethod
    @router.get("/categories", response_model=list[CategoryOut])
    def list_categories(service: CatalogService = Depends(provide(CatalogService))):
        return service.list_categories()


class ShopController:
    @staticmethod
    @router.get("/shops", response_model=list[ShopOut])
    def list_shops(service: CatalogService = Depends(provide(CatalogService))):
        return service.list_public_shops()

    @staticmethod
    @router.get("/shops/{slug}", response_model=ShopOut)
    def get_shop(slug: str, service: CatalogService = Depends(provide(CatalogService))):
        return service.get_public_shop(slug)


class ProductController:
    @staticmethod
    @router.get("/products", response_model=PaginatedProductsOut)
    def list_products(
        q: str | None = Query(default=None),
        category: str | None = Query(default=None),
        shop: str | None = Query(default=None),
        min_price: int | None = Query(default=None, ge=0),
        max_price: int | None = Query(default=None, ge=0),
        featured: bool | None = Query(default=None),
        in_stock_only: bool = Query(default=False),
        sort: str = Query(default="relevant"),
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=60),
        service: CatalogService = Depends(provide(CatalogService)),
    ):
        return service.list_public_products(
            q=q,
            category_slug=category,
            shop_slug=shop,
            min_price=min_price,
            max_price=max_price,
            featured=featured,
            in_stock_only=in_stock_only,
            sort=sort,
            page=page,
            page_size=page_size,
        )

    @staticmethod
    @router.get("/products/{slug_or_id}", response_model=ProductDetailOut)
    def get_product(slug_or_id: str, service: CatalogService = Depends(provide(CatalogService))):
        return service.get_public_product_detail(slug_or_id)
