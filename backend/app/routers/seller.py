from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.index_manager import hybrid_index
from app.core.database import get_db
from app.core.deps import require_roles
from app.models.catalog import Product
from app.models.commerce import Order, ReturnRequest, Settlement
from app.models.user import User
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.commerce_repo import CommerceRepository
from app.schemas.catalog import (
    ProductCreateRequest,
    ProductDetailOut,
    ProductUpdateRequest,
    ProductVariantOut,
    ShopOut,
    ShopUpdateRequest,
    StockAdjustRequest,
    VariantInput,
    VariantUpdateRequest,
)
from app.schemas.commerce import OrderOut, ReturnRequestOut, SellerReturnResponseRequest
from app.services.catalog_service import CatalogService
from app.services.order_service import OrderService, build_return_out

router = APIRouter(prefix="/api/v1/seller", tags=["Seller Portal"])


@router.get("/overview")
def seller_overview(
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    shop = CatalogRepository(db).get_shop_by_owner(user.id)
    if not shop:
        return {"shop": None}
    total_products = int(db.scalar(select(func.count(Product.id)).where(Product.shop_id == shop.id)) or 0)
    approved_products = int(
        db.scalar(select(func.count(Product.id)).where(Product.shop_id == shop.id, Product.status == "approved")) or 0
    )
    total_orders = int(db.scalar(select(func.count(Order.id)).where(Order.shop_id == shop.id)) or 0)
    pending_orders = int(
        db.scalar(
            select(func.count(Order.id)).where(Order.shop_id == shop.id, Order.order_status.in_(["placed", "confirmed", "packing"]))
        )
        or 0
    )
    delivered_revenue = int(
        db.scalar(
            select(func.coalesce(func.sum(Order.subtotal), 0)).where(Order.shop_id == shop.id, Order.order_status == "delivered")
        )
        or 0
    )
    settled_payout = int(
        db.scalar(select(func.coalesce(func.sum(Settlement.net_payout_amount), 0)).where(Settlement.shop_id == shop.id)) or 0
    )
    open_returns = int(
        db.scalar(
            select(func.count(ReturnRequest.id))
            .join(Order, ReturnRequest.order_id == Order.id)
            .where(Order.shop_id == shop.id, ReturnRequest.status.in_(["requested", "seller_responded"]))
        )
        or 0
    )
    return {
        "shop_id": shop.id,
        "shop_name": shop.name,
        "shop_status": shop.status,
        "total_products": total_products,
        "approved_products": approved_products,
        "total_orders": total_orders,
        "pending_orders": pending_orders,
        "delivered_revenue": delivered_revenue,
        "settled_payout": settled_payout,
        "open_returns": open_returns,
    }


@router.get("/shop", response_model=ShopOut)
def get_seller_shop(user: User = Depends(require_roles("seller")), db: Session = Depends(get_db)):
    return CatalogService(db).get_seller_shop(user)


@router.put("/shop", response_model=ShopOut)
def update_seller_shop(
    payload: ShopUpdateRequest,
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    return CatalogService(db).update_seller_shop(user, payload)


@router.get("/products", response_model=list[ProductDetailOut])
def list_seller_products(user: User = Depends(require_roles("seller")), db: Session = Depends(get_db)):
    return CatalogService(db).list_seller_products(user)


@router.post("/products", response_model=ProductDetailOut, status_code=201)
def create_seller_product(
    payload: ProductCreateRequest,
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    return CatalogService(db).create_seller_product(user, payload)


@router.put("/products/{product_id}", response_model=ProductDetailOut)
def update_seller_product(
    product_id: int,
    payload: ProductUpdateRequest,
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    res = CatalogService(db).update_seller_product(user, product_id, payload)
    hybrid_index.refresh_catalog(db)
    return res


@router.delete("/products/{product_id}")
def archive_seller_product(
    product_id: int,
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    CatalogService(db).archive_or_deactivate_product(user, product_id)
    hybrid_index.refresh_catalog(db)
    return {"ok": True}


@router.post("/products/{product_id}/variants", response_model=ProductVariantOut, status_code=201)
def add_variant(
    product_id: int,
    payload: VariantInput,
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    variant = CatalogService(db).add_seller_variant(user, product_id, payload)
    hybrid_index.refresh_catalog(db)
    return variant


@router.put("/variants/{variant_id}", response_model=ProductVariantOut)
def update_variant(
    variant_id: int,
    payload: VariantUpdateRequest,
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    variant = CatalogService(db).update_seller_variant(user, variant_id, payload)
    hybrid_index.refresh_catalog(db)
    return variant


@router.post("/variants/{variant_id}/stock", response_model=ProductVariantOut)
def adjust_stock(
    variant_id: int,
    payload: StockAdjustRequest,
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    return CatalogService(db).adjust_seller_stock(user, variant_id, payload)


@router.get("/orders", response_model=list[OrderOut])
def list_seller_orders(
    status: str | None = Query(default=None),
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    return OrderService(db).list_seller_orders(user, status)


@router.post("/orders/{order_id}/{action}", response_model=OrderOut)
def advance_seller_order(
    order_id: int,
    action: str,
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    return OrderService(db).seller_advance_order(user, order_id, action)


@router.get("/returns", response_model=list[ReturnRequestOut])
def list_seller_returns(user: User = Depends(require_roles("seller")), db: Session = Depends(get_db)):
    shop = CatalogRepository(db).get_shop_by_owner(user.id)
    if not shop:
        return []
    return [build_return_out(r) for r in CommerceRepository(db).list_returns_shop(shop.id)]


@router.post("/returns/{return_id}/respond", response_model=ReturnRequestOut)
def respond_seller_return(
    return_id: int,
    payload: SellerReturnResponseRequest,
    user: User = Depends(require_roles("seller")),
    db: Session = Depends(get_db),
):
    return OrderService(db).seller_respond_return(user, return_id, payload)
