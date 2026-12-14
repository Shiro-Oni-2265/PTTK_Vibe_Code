"""Shared operations views scoped to the current shop or the entire marketplace."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.exceptions import ForbiddenError
from app.models.user import User
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.commerce_repo import CommerceRepository
from app.services.order_service import build_order_out

router = APIRouter(prefix="/api/v1/operations", tags=["Operations"])


def shop_scope(
    user: User = Depends(require_roles("seller", "admin")),
    db: Session = Depends(get_db),
) -> int | None:
    if user.role == "admin":
        return None
    shop = CatalogRepository(db).get_shop_by_owner(user.id)
    if not shop:
        raise ForbiddenError("Tài khoản chưa có gian hàng.")
    return shop.id


@router.get("/deliveries")
def deliveries(
    days: int = Query(7, ge=1, le=30),
    shop_id: int | None = Depends(shop_scope),
    db: Session = Depends(get_db),
):
    return CommerceRepository(db).delivery_trend(days, shop_id)


@router.get("/orders")
def orders(
    status: str | None = Query(None, max_length=30),
    code: str = Query("", max_length=40),
    page: int = Query(1, ge=1, le=1_000_000),
    page_size: int = Query(20, ge=1, le=60),
    shop_id: int | None = Depends(shop_scope),
    db: Session = Depends(get_db),
):
    items, total = CommerceRepository(db).order_page(
        shop_id=shop_id, status=status, code=code, page=page, page_size=page_size,
    )
    return {"items": [build_order_out(o) for o in items], "total": total,
            "page": page, "total_pages": max(1, (total + page_size - 1) // page_size)}
