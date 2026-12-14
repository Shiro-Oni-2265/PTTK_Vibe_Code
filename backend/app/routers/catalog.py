from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.catalog import CategoryOut, PaginatedProductsOut, ProductDetailOut, ShopOut
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/api/v1", tags=["Public Catalog"])


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return CatalogService(db).list_categories()


@router.get("/shops", response_model=list[ShopOut])
def list_shops(db: Session = Depends(get_db)):
    return CatalogService(db).list_public_shops()


@router.get("/shops/{slug}", response_model=ShopOut)
def get_shop(slug: str, db: Session = Depends(get_db)):
    return CatalogService(db).get_public_shop(slug)


@router.get("/products", response_model=PaginatedProductsOut)
def list_products(
    q: str | None = Query(default=None, max_length=1000),
    category: str | None = Query(default=None),
    shop: str | None = Query(default=None),
    min_price: int | None = Query(default=None, ge=0, le=10**12),
    max_price: int | None = Query(default=None, ge=0, le=10**12),
    featured: bool | None = Query(default=None),
    in_stock_only: bool = Query(default=False),
    sort: str = Query(default="relevant"),
    page: int = Query(default=1, ge=1, le=1_000_000),
    page_size: int = Query(default=20, ge=1, le=60),
    db: Session = Depends(get_db),
):
    return CatalogService(db).list_public_products(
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


@router.get("/products/{slug_or_id}", response_model=ProductDetailOut)
def get_product(slug_or_id: str, db: Session = Depends(get_db)):
    return CatalogService(db).get_public_product_detail(slug_or_id)
