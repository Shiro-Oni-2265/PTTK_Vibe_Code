from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse

from app.business.dto.commerce import (
    CancelOrderRequest,
    CartAddRequest,
    CartOut,
    CartUpdateRequest,
    CheckoutRequest,
    CreateReturnRequest,
    CreateReviewRequest,
    OrderOut,
    ReturnProgressRequest,
    ReturnRequestOut,
    SupportTicketCreateRequest,
    SupportTicketOut,
)
from app.business.services.cart_service import CartService
from app.business.services.checkout_service import CheckoutService
from app.business.services.order_service import OrderService
from app.business.services.return_service import ReturnService
from app.business.services.review_service import ReviewService
from app.business.services.support_service import EvidenceService, SupportService
from app.business.services.upload_service import UploadService
from app.presentation.dependencies import User, get_current_user, provide


router = APIRouter(prefix="/api/v1", tags=["Cart, Checkout & Orders"])


class CartController:
    @staticmethod
    @router.get("/cart", response_model=CartOut)
    def get_cart(user: User = Depends(get_current_user), service: CartService = Depends(provide(CartService))):
        return service.get_cart(user)

    @staticmethod
    @router.post("/cart/items", response_model=CartOut)
    def add_cart_item(
        payload: CartAddRequest,
        user: User = Depends(get_current_user),
        service: CartService = Depends(provide(CartService)),
    ):
        return service.add_item(user, payload)

    @staticmethod
    @router.patch("/cart/items/{item_id}", response_model=CartOut)
    def update_cart_item(
        item_id: int,
        payload: CartUpdateRequest,
        user: User = Depends(get_current_user),
        service: CartService = Depends(provide(CartService)),
    ):
        return service.update_item(user, item_id, payload)

    @staticmethod
    @router.post("/cart/confirm-prices", response_model=CartOut)
    def confirm_cart_prices(user: User = Depends(get_current_user), service: CartService = Depends(provide(CartService))):
        return service.confirm_all_prices(user)

    @staticmethod
    @router.delete("/cart/items/{item_id}", response_model=CartOut)
    def remove_cart_item(
        item_id: int,
        user: User = Depends(get_current_user),
        service: CartService = Depends(provide(CartService)),
    ):
        return service.remove_item(user, item_id)


class OrderController:
    @staticmethod
    @router.get("/checkout/preview", response_model=CartOut)
    def preview_checkout(
        buy: str = Query(min_length=3, max_length=2400),
        user: User = Depends(get_current_user),
        service: CartService = Depends(provide(CartService)),
    ):
        return service.get_cart(user, buy)

    @staticmethod
    @router.post("/checkout", response_model=list[OrderOut], status_code=201)
    def checkout(
        payload: CheckoutRequest,
        user: User = Depends(get_current_user),
        service: CheckoutService = Depends(provide(CheckoutService)),
    ):
        return service.checkout(user, payload)

    @staticmethod
    @router.get("/orders", response_model=list[OrderOut])
    def list_orders(
        status: str | None = Query(default=None),
        user: User = Depends(get_current_user),
        service: OrderService = Depends(provide(OrderService)),
    ):
        return service.list_customer_orders(user, status)

    @staticmethod
    @router.get("/orders/{order_id}", response_model=OrderOut)
    def get_order(
        order_id: int,
        user: User = Depends(get_current_user),
        service: OrderService = Depends(provide(OrderService)),
    ):
        return service.get_customer_order(user, order_id)

    @staticmethod
    @router.post("/orders/{order_id}/cancel", response_model=OrderOut)
    def cancel_order(
        order_id: int,
        payload: CancelOrderRequest,
        user: User = Depends(get_current_user),
        service: OrderService = Depends(provide(OrderService)),
    ):
        return service.cancel_order(user, order_id, payload)


class ReturnController:
    @staticmethod
    @router.post("/returns/{return_id}/progress", response_model=ReturnRequestOut)
    def progress_return(
        return_id: int,
        payload: ReturnProgressRequest,
        user: User = Depends(get_current_user),
        service: ReturnService = Depends(provide(ReturnService)),
    ):
        return service.progress_return(user, return_id, payload)

    @staticmethod
    @router.post("/orders/{order_id}/return", response_model=ReturnRequestOut, status_code=201)
    def request_return(
        order_id: int,
        payload: CreateReturnRequest,
        user: User = Depends(get_current_user),
        service: ReturnService = Depends(provide(ReturnService)),
    ):
        return service.create_return_request(user, order_id, payload)


class ReviewController:
    @staticmethod
    @router.post("/reviews", status_code=201)
    def create_review(
        payload: CreateReviewRequest,
        user: User = Depends(get_current_user),
        service: ReviewService = Depends(provide(ReviewService)),
    ):
        rev = service.create_review(user, payload)
        return {"id": rev.id, "rating": rev.rating, "comment": rev.comment, "created_at": rev.created_at}


class UploadController:
    @staticmethod
    @router.post("/uploads/image")
    async def upload_image(
        file: UploadFile = File(...),
        subfolder: str = Query(default="general"),
        user: User = Depends(get_current_user),
    ):
        safe_sub = subfolder if subfolder in ("products", "returns", "general") else "general"
        url = await UploadService.save_validated_image(file, subfolder=safe_sub, owner_id=user.id)
        return {"url": url}

    @staticmethod
    @router.get("/evidence/{owner_id}/{filename}")
    def view_evidence(owner_id: int, filename: str, user: User = Depends(get_current_user),
                      service: EvidenceService = Depends(provide(EvidenceService))):
        return FileResponse(service.view_evidence(owner_id, filename, user), headers={"Cache-Control": "private, no-store"})


class SupportController:
    @staticmethod
    @router.get("/support/tickets", response_model=list[SupportTicketOut])
    def list_my_tickets(user: User = Depends(get_current_user), service: SupportService = Depends(provide(SupportService))):
        return service.list_my_tickets(user)

    @staticmethod
    @router.post("/support/tickets", response_model=SupportTicketOut, status_code=201)
    def create_ticket(
        payload: SupportTicketCreateRequest,
        user: User = Depends(get_current_user),
        service: SupportService = Depends(provide(SupportService)),
    ):
        return service.create_ticket(payload, user)
