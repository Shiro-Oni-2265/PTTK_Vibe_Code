from fastapi.responses import FileResponse
from sqlalchemy import select
from app.core.exceptions import ForbiddenError
from app.models.commerce import Order, ReturnRequest
from app.models.catalog import Shop
from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.commerce import SupportTicket
from app.models.user import User
from app.repositories.commerce_repo import CommerceRepository
from app.schemas.commerce import (
    CancelOrderRequest,
    CartAddRequest,
    CartOut,
    CartUpdateRequest,
    CheckoutRequest,
    CreateReturnRequest,
    CreateReviewRequest,
    OrderOut,
    ReturnRequestOut,
    SupportTicketCreateRequest,
    SupportTicketOut,
)
from app.services.cart_service import CartService
from app.services.order_service import OrderService
from app.services.upload_service import evidence_path, save_validated_image

router = APIRouter(prefix="/api/v1", tags=["Cart, Checkout & Orders"])


@router.get("/cart", response_model=CartOut)
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return CartService(db).get_cart(user)


@router.post("/cart/items", response_model=CartOut)
def add_cart_item(
    payload: CartAddRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CartService(db).add_item(user, payload)


@router.patch("/cart/items/{item_id}", response_model=CartOut)
def update_cart_item(
    item_id: int,
    payload: CartUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CartService(db).update_item(user, item_id, payload)


@router.post("/cart/confirm-prices", response_model=CartOut)
def confirm_cart_prices(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return CartService(db).confirm_all_prices(user)


@router.delete("/cart/items/{item_id}", response_model=CartOut)
def remove_cart_item(
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return CartService(db).remove_item(user, item_id)


@router.post("/checkout", response_model=list[OrderOut], status_code=201)
def checkout(
    payload: CheckoutRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return OrderService(db).checkout(user, payload)


@router.get("/orders", response_model=list[OrderOut])
def list_orders(
    status: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return OrderService(db).list_customer_orders(user, status)


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return OrderService(db).get_customer_order(user, order_id)


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: int,
    payload: CancelOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return OrderService(db).cancel_order(user, order_id, payload)


@router.post("/orders/{order_id}/return", response_model=ReturnRequestOut, status_code=201)
def request_return(
    order_id: int,
    payload: CreateReturnRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return OrderService(db).create_return_request(user, order_id, payload)


@router.post("/reviews", status_code=201)
def create_review(
    payload: CreateReviewRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rev = OrderService(db).create_review(user, payload)
    return {"id": rev.id, "rating": rev.rating, "comment": rev.comment, "created_at": rev.created_at}


@router.post("/uploads/image")
async def upload_image(
    file: UploadFile = File(...),
    subfolder: str = Query(default="general"),
    user: User = Depends(get_current_user),
):
    safe_sub = subfolder if subfolder in ("products", "returns", "general") else "general"
    url = await save_validated_image(file, subfolder=safe_sub, owner_id=user.id)
    return {"url": url}


@router.get("/evidence/{owner_id}/{filename}")
def view_evidence(owner_id: int, filename: str, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    url = f"/api/v1/evidence/{owner_id}/{filename}"
    if user.id != owner_id and user.role != "admin":
        linked = db.scalar(
            select(ReturnRequest.id)
            .join(Order, Order.id == ReturnRequest.order_id)
            .join(Shop, Shop.id == Order.shop_id)
            .where(ReturnRequest.customer_id == owner_id, Shop.owner_id == user.id,
                   ReturnRequest.evidence_images_json.contains(f'"{url}"', autoescape=True))
            .limit(1)
        )
        if not linked:
            raise ForbiddenError()
    return FileResponse(evidence_path(owner_id, url), headers={"Cache-Control": "private, no-store"})


@router.get("/support/tickets", response_model=list[SupportTicketOut])
def list_my_tickets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tickets = CommerceRepository(db).list_user_tickets(user.id)
    return [
        SupportTicketOut(
            id=t.id,
            user_id=t.user_id,
            user_name=user.full_name,
            order_id=t.order_id,
            subject=t.subject,
            category=t.category,
            message=t.message,
            status=t.status,
            admin_reply=t.admin_reply,
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
        for t in tickets
    ]


@router.post("/support/tickets", response_model=SupportTicketOut, status_code=201)
def create_ticket(
    payload: SupportTicketCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.order_id is not None:
        OrderService(db).get_customer_order(user, payload.order_id)
    t = SupportTicket(
        user_id=user.id,
        order_id=payload.order_id,
        subject=payload.subject.strip(),
        category=payload.category.strip(),
        message=payload.message.strip(),
        status="open",
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return SupportTicketOut(
        id=t.id,
        user_id=t.user_id,
        user_name=user.full_name,
        order_id=t.order_id,
        subject=t.subject,
        category=t.category,
        message=t.message,
        status=t.status,
        admin_reply=t.admin_reply,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )
