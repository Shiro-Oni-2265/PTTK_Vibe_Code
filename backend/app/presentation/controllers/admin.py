from fastapi import APIRouter, Depends, Query

from app.business.dto.catalog import ProductDetailOut, ShopOut
from app.business.dto.commerce import (
    AdminModerationRequest,
    AdminPayoutRequest,
    AdminReconcilePaymentRequest,
    AdminReturnResolveRequest,
    AdminShipmentSimulateRequest,
    OrderOut,
    ReturnRequestOut,
    SupportTicketOut,
    SupportTicketResolveRequest,
)
from app.business.services.admin_portal_service import AdminPortalService
from app.business.services.admin_service import AdminService
from app.business.services.payment_service import PaymentService
from app.business.services.return_service import ReturnService
from app.business.services.settlement_service import SettlementService
from app.presentation.dependencies import User, provide, require_roles


router = APIRouter(prefix="/api/v1/admin", tags=["Admin Portal"])


class AdminController:
    @staticmethod
    @router.get("/reports")
    def admin_reports(
        admin: User = Depends(require_roles("admin")),
        service: AdminService = Depends(provide(AdminService)),
    ):
        return service.get_reports()

    @staticmethod
    @router.get("/shops", response_model=list[ShopOut])
    def admin_list_shops(
        status: str | None = Query(default=None),
        admin: User = Depends(require_roles("admin")),
        service: AdminPortalService = Depends(provide(AdminPortalService)),
    ):
        return service.admin_list_shops(status)

    @staticmethod
    @router.post("/shops/{shop_id}/moderate", response_model=ShopOut)
    def admin_moderate_shop(
        shop_id: int,
        payload: AdminModerationRequest,
        admin: User = Depends(require_roles("admin")),
        service: AdminPortalService = Depends(provide(AdminPortalService)),
    ):
        return service.admin_moderate_shop(shop_id, payload, admin)

    @staticmethod
    @router.get("/products", response_model=list[ProductDetailOut])
    def admin_list_products(
        status: str | None = Query(default=None),
        admin: User = Depends(require_roles("admin")),
        service: AdminPortalService = Depends(provide(AdminPortalService)),
    ):
        return service.admin_list_products(status)

    @staticmethod
    @router.post("/products/{product_id}/moderate", response_model=ProductDetailOut)
    def admin_moderate_product(
        product_id: int,
        payload: AdminModerationRequest,
        admin: User = Depends(require_roles("admin")),
        service: AdminPortalService = Depends(provide(AdminPortalService)),
    ):
        return service.admin_moderate_product(product_id, payload, admin)

    @staticmethod
    @router.get("/orders", response_model=list[OrderOut])
    def admin_list_orders(
        order_status: str | None = Query(default=None),
        payment_status: str | None = Query(default=None),
        admin: User = Depends(require_roles("admin")),
        service: AdminPortalService = Depends(provide(AdminPortalService)),
    ):
        return service.admin_list_orders(order_status, payment_status)

    @staticmethod
    @router.post("/orders/{order_id}/simulate-shipment", response_model=OrderOut)
    def admin_simulate_shipment(
        order_id: int,
        payload: AdminShipmentSimulateRequest,
        admin: User = Depends(require_roles("admin")),
        service: AdminService = Depends(provide(AdminService)),
    ):
        return service.simulate_shipment(admin, order_id, payload)

    @staticmethod
    @router.get("/returns", response_model=list[ReturnRequestOut])
    def admin_list_returns(
        status: str | None = Query(default=None),
        admin: User = Depends(require_roles("admin")),
        service: AdminPortalService = Depends(provide(AdminPortalService)),
    ):
        return service.admin_list_returns(status)

    @staticmethod
    @router.post("/returns/{return_id}/resolve", response_model=ReturnRequestOut)
    def admin_resolve_return(
        return_id: int,
        payload: AdminReturnResolveRequest,
        admin: User = Depends(require_roles("admin")),
        service: ReturnService = Depends(provide(ReturnService)),
    ):
        return service.resolve_return(admin, return_id, payload)

    @staticmethod
    @router.get("/settlements")
    def admin_list_settlements(
        admin: User = Depends(require_roles("admin")),
        service: AdminPortalService = Depends(provide(AdminPortalService)),
    ):
        return service.admin_list_settlements()

    @staticmethod
    @router.get("/tickets", response_model=list[SupportTicketOut])
    def admin_list_tickets(
        admin: User = Depends(require_roles("admin")),
        service: AdminPortalService = Depends(provide(AdminPortalService)),
    ):
        return service.admin_list_tickets()

    @staticmethod
    @router.post("/tickets/{ticket_id}/resolve", response_model=SupportTicketOut)
    def admin_resolve_ticket(
        ticket_id: int,
        payload: SupportTicketResolveRequest,
        admin: User = Depends(require_roles("admin")),
        service: AdminService = Depends(provide(AdminService)),
    ):
        t = service.resolve_ticket(admin, ticket_id, payload)
        return SupportTicketOut(
            id=t.id,
            user_id=t.user_id,
            user_name=t.user.full_name if t.user else None,
            order_id=t.order_id,
            subject=t.subject,
            category=t.category,
            message=t.message,
            status=t.status,
            admin_reply=t.admin_reply,
            created_at=t.created_at,
            updated_at=t.updated_at,
        )

    @staticmethod
    @router.get("/audit-logs")
    def admin_audit_logs(
        limit: int = Query(default=100, ge=1, le=500),
        admin: User = Depends(require_roles("admin")),
        service: AdminPortalService = Depends(provide(AdminPortalService)),
    ):
        return service.admin_audit_logs(limit)


class PaymentController:
    @staticmethod
    @router.post("/orders/{order_id}/reconcile-payment", response_model=OrderOut)
    def admin_reconcile_payment(
        order_id: int,
        payload: AdminReconcilePaymentRequest,
        admin: User = Depends(require_roles("admin")),
        service: PaymentService = Depends(provide(PaymentService)),
    ):
        return service.reconcile_payment(admin, order_id, payload)

    @staticmethod
    @router.post("/orders/{order_id}/collect-cod", response_model=OrderOut)
    def admin_collect_cod(
        order_id: int,
        admin: User = Depends(require_roles("admin")),
        service: PaymentService = Depends(provide(PaymentService)),
    ):
        return service.collect_cod(admin, order_id)

    @staticmethod
    @router.post("/orders/{order_id}/payout")
    def admin_payout(
        order_id: int,
        payload: AdminPayoutRequest,
        admin: User = Depends(require_roles("admin")),
        service: SettlementService = Depends(provide(SettlementService)),
    ):
        s = service.create_payout(admin, order_id, payload)
        return {
            "id": s.id,
            "order_id": s.order_id,
            "shop_id": s.shop_id,
            "gross_amount": s.gross_amount,
            "platform_fee": s.platform_fee,
            "net_payout_amount": s.net_payout_amount,
            "settled_at": s.settled_at,
        }
