from fastapi import APIRouter, Body, Depends, Query

from app.business.dto.catalog import (
    ProductCreateRequest,
    ProductDetailOut,
    ProductUpdateRequest,
    ProductVariantOut,
    ShopOut,
    ShopUpdateRequest,
    StockAdjustRequest,
    VariantHistoryOut,
    VariantInput,
    VariantUpdateRequest,
    VoucherCreateRequest,
    VoucherOut,
    VoucherUpdateRequest,
)
from app.business.dto.commerce import (
    CancelOrderRequest,
    OrderOut,
    ReturnRequestOut,
    SellerOrderActionRequest,
    SellerReceiveFailedReturnRequest,
    SellerReturnResponseRequest,
)
from app.business.services.catalog_service import CatalogService
from app.business.services.order_service import OrderService
from app.business.services.return_service import ReturnService
from app.business.services.seller_portal_service import SellerPortalService
from app.business.services.settlement_service import SettlementService
from app.presentation.dependencies import User, provide, require_roles


router = APIRouter(prefix="/api/v1/seller", tags=["Seller Portal"])


class SellerController:
    @staticmethod
    @router.post("/orders/{order_id}/reject", response_model=OrderOut)
    def reject_order(
        order_id: int,
        payload: CancelOrderRequest,
        user: User = Depends(require_roles("seller")),
        service: OrderService = Depends(provide(OrderService)),
    ):
        return service.reject_order(user, order_id, payload)

    @staticmethod
    @router.get("/overview")
    def seller_overview(
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.seller_overview(user)

    @staticmethod
    @router.get("/settlements")
    def seller_settlements(
        user: User = Depends(require_roles("seller")),
        service: SettlementService = Depends(provide(SettlementService)),
    ):
        return service.seller_statement(user)

    @staticmethod
    @router.get("/orders", response_model=list[OrderOut])
    def list_seller_orders(
        status: str | None = Query(default=None),
        q: str | None = Query(default=None),
        date_from: str | None = Query(default=None),
        date_to: str | None = Query(default=None),
        user: User = Depends(require_roles("seller")),
        service: OrderService = Depends(provide(OrderService)),
    ):
        return service.list_seller_orders(user, status, q=q, date_from=date_from, date_to=date_to)

    @staticmethod
    @router.post("/orders/{order_id}/receive-failed-return", response_model=OrderOut)
    def receive_failed_return(
        order_id: int,
        payload: SellerReceiveFailedReturnRequest,
        user: User = Depends(require_roles("seller")),
        service: OrderService = Depends(provide(OrderService)),
    ):
        return service.seller_receive_failed_return(user, order_id, payload)

    @staticmethod
    @router.post("/orders/{order_id}/{action}", response_model=OrderOut)
    def advance_seller_order(
        order_id: int,
        action: str,
        payload: SellerOrderActionRequest | None = Body(default=None),
        user: User = Depends(require_roles("seller")),
        service: OrderService = Depends(provide(OrderService)),
    ):
        return service.seller_advance_order(user, order_id, action, payload)

    @staticmethod
    @router.get("/returns", response_model=list[ReturnRequestOut])
    def list_seller_returns(
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.list_seller_returns(user)

    @staticmethod
    @router.post("/returns/{return_id}/respond", response_model=ReturnRequestOut)
    def respond_seller_return(
        return_id: int,
        payload: SellerReturnResponseRequest,
        user: User = Depends(require_roles("seller")),
        service: ReturnService = Depends(provide(ReturnService)),
    ):
        return service.seller_respond_return(user, return_id, payload)


class SellerShopController:
    @staticmethod
    @router.get("/shop", response_model=ShopOut)
    def get_seller_shop(user: User = Depends(require_roles("seller")), service: CatalogService = Depends(provide(CatalogService))):
        return service.get_seller_shop(user)

    @staticmethod
    @router.put("/shop", response_model=ShopOut)
    def update_seller_shop(
        payload: ShopUpdateRequest,
        user: User = Depends(require_roles("seller")),
        service: CatalogService = Depends(provide(CatalogService)),
    ):
        return service.update_seller_shop(user, payload)


class SellerProductController:
    @staticmethod
    @router.get("/products", response_model=list[ProductDetailOut])
    def list_seller_products(user: User = Depends(require_roles("seller")), service: CatalogService = Depends(provide(CatalogService))):
        return service.list_seller_products(user)

    @staticmethod
    @router.post("/products", response_model=ProductDetailOut, status_code=201)
    def create_seller_product(
        payload: ProductCreateRequest,
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.create_seller_product(payload, user)

    @staticmethod
    @router.put("/products/{product_id}", response_model=ProductDetailOut)
    def update_seller_product(
        product_id: int,
        payload: ProductUpdateRequest,
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.update_seller_product(product_id, payload, user)

    @staticmethod
    @router.post("/products/{product_id}/hide", response_model=ProductDetailOut)
    def hide_seller_product(
        product_id: int,
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.hide_seller_product(product_id, user)

    @staticmethod
    @router.post("/products/{product_id}/reopen", response_model=ProductDetailOut)
    def reopen_seller_product(
        product_id: int,
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.reopen_seller_product(product_id, user)

    @staticmethod
    @router.post("/products/{product_id}/resubmit", response_model=ProductDetailOut)
    def resubmit_seller_product(
        product_id: int,
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.resubmit_seller_product(product_id, user)

    @staticmethod
    @router.post("/products/{product_id}/images/{image_id}/primary", response_model=ProductDetailOut)
    def mark_primary_product_image(
        product_id: int,
        image_id: int,
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.mark_seller_product_primary_image(product_id, image_id, user)

    @staticmethod
    @router.delete("/products/{product_id}")
    def archive_seller_product(
        product_id: int,
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.archive_seller_product(product_id, user)

    @staticmethod
    @router.post("/products/{product_id}/variants", response_model=ProductVariantOut, status_code=201)
    def add_variant(
        product_id: int,
        payload: VariantInput,
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.add_seller_variant(product_id, payload, user)

    @staticmethod
    @router.put("/variants/{variant_id}", response_model=ProductVariantOut)
    def update_variant(
        variant_id: int,
        payload: VariantUpdateRequest,
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.update_seller_variant(variant_id, payload, user)

    @staticmethod
    @router.post("/variants/{variant_id}/stock", response_model=ProductVariantOut)
    def adjust_stock(
        variant_id: int,
        payload: StockAdjustRequest,
        user: User = Depends(require_roles("seller")),
        service: SellerPortalService = Depends(provide(SellerPortalService)),
    ):
        return service.adjust_seller_stock(variant_id, payload, user)

    @staticmethod
    @router.get("/variants/{variant_id}/history", response_model=VariantHistoryOut)
    def get_variant_history(
        variant_id: int,
        user: User = Depends(require_roles("seller")),
        service: CatalogService = Depends(provide(CatalogService)),
    ):
        return service.get_variant_history(user, variant_id)


class SellerVoucherController:
    @staticmethod
    @router.get("/vouchers", response_model=list[VoucherOut])
    def list_vouchers(
        user: User = Depends(require_roles("seller")),
        service: CatalogService = Depends(provide(CatalogService)),
    ):
        return service.list_seller_vouchers(user)

    @staticmethod
    @router.post("/vouchers", response_model=VoucherOut, status_code=201)
    def create_voucher(
        payload: VoucherCreateRequest,
        user: User = Depends(require_roles("seller")),
        service: CatalogService = Depends(provide(CatalogService)),
    ):
        return service.create_seller_voucher(user, payload)

    @staticmethod
    @router.patch("/vouchers/{voucher_id}", response_model=VoucherOut)
    def update_voucher(
        voucher_id: int,
        payload: VoucherUpdateRequest,
        user: User = Depends(require_roles("seller")),
        service: CatalogService = Depends(provide(CatalogService)),
    ):
        return service.update_seller_voucher(user, voucher_id, payload)
