import json
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.ai.index_manager import hybrid_index
from app.core.database import get_db
from app.core.deps import require_roles
from app.models.user import User
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.commerce_repo import CommerceRepository
from app.schemas.catalog import ProductDetailOut, ShopOut
from app.schemas.commerce import (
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
from app.services.admin_service import AdminService
from app.services.catalog_service import build_product_detail
from app.services.order_service import build_order_out, build_return_out

router = APIRouter(prefix="/api/v1/admin", tags=["Admin Portal"])


@router.get("/reports")
def admin_reports(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return AdminService(db).get_reports()


@router.get("/shops", response_model=list[ShopOut])
def admin_list_shops(
    status: str | None = Query(default=None),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    shops = CatalogRepository(db).list_shops(status=status)
    return [
        ShopOut(
            id=s.id,
            owner_id=s.owner_id,
            slug=s.slug,
            name=s.name,
            description=s.description,
            logo_url=s.logo_url,
            banner_url=s.banner_url,
            city=s.city,
            status=s.status,
            rejection_reason=s.rejection_reason,
            created_at=s.created_at,
        )
        for s in shops
    ]


@router.post("/shops/{shop_id}/moderate", response_model=ShopOut)
def admin_moderate_shop(
    shop_id: int,
    payload: AdminModerationRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    s = AdminService(db).moderate_shop(admin, shop_id, payload)
    hybrid_index.rebuild(db, compute_embeddings=False)
    return ShopOut(
        id=s.id,
        owner_id=s.owner_id,
        slug=s.slug,
        name=s.name,
        description=s.description,
        logo_url=s.logo_url,
        banner_url=s.banner_url,
        city=s.city,
        status=s.status,
        rejection_reason=s.rejection_reason,
        created_at=s.created_at,
    )


@router.get("/products", response_model=list[ProductDetailOut])
def admin_list_products(
    status: str | None = Query(default=None),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    prods = CatalogRepository(db).list_all_products_admin(status=status)
    return [build_product_detail(p, {}, []) for p in prods]


@router.post("/products/{product_id}/moderate", response_model=ProductDetailOut)
def admin_moderate_product(
    product_id: int,
    payload: AdminModerationRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    p = AdminService(db).moderate_product(admin, product_id, payload)
    hybrid_index.rebuild(db, compute_embeddings=True)
    return build_product_detail(p, {}, [])


@router.get("/orders", response_model=list[OrderOut])
def admin_list_orders(
    order_status: str | None = Query(default=None),
    payment_status: str | None = Query(default=None),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    orders = CommerceRepository(db).list_all_orders_admin(order_status=order_status, payment_status=payment_status)
    return [build_order_out(o) for o in orders]


@router.post("/orders/{order_id}/reconcile-payment", response_model=OrderOut)
def admin_reconcile_payment(
    order_id: int,
    payload: AdminReconcilePaymentRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return AdminService(db).reconcile_payment(admin, order_id, payload)


@router.post("/orders/{order_id}/simulate-shipment", response_model=OrderOut)
def admin_simulate_shipment(
    order_id: int,
    payload: AdminShipmentSimulateRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return AdminService(db).simulate_shipment(admin, order_id, payload)


@router.post("/orders/{order_id}/collect-cod", response_model=OrderOut)
def admin_collect_cod(
    order_id: int,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return AdminService(db).collect_cod(admin, order_id)


@router.post("/orders/{order_id}/payout")
def admin_payout(
    order_id: int,
    payload: AdminPayoutRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    s = AdminService(db).create_payout(admin, order_id, payload)
    return {
        "id": s.id,
        "order_id": s.order_id,
        "shop_id": s.shop_id,
        "gross_amount": s.gross_amount,
        "platform_fee": s.platform_fee,
        "net_payout_amount": s.net_payout_amount,
        "settled_at": s.settled_at,
    }


@router.get("/returns", response_model=list[ReturnRequestOut])
def admin_list_returns(
    status: str | None = Query(default=None),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return [build_return_out(r) for r in CommerceRepository(db).list_returns_admin(status=status)]


@router.post("/returns/{return_id}/resolve", response_model=ReturnRequestOut)
def admin_resolve_return(
    return_id: int,
    payload: AdminReturnResolveRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return AdminService(db).resolve_return(admin, return_id, payload)


@router.get("/settlements")
def admin_list_settlements(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    items = CommerceRepository(db).list_settlements()
    return [
        {
            "id": s.id,
            "order_id": s.order_id,
            "order_code": s.order.order_code if s.order else "",
            "shop_id": s.shop_id,
            "shop_name": s.shop.name if s.shop else "",
            "gross_amount": s.gross_amount,
            "platform_fee": s.platform_fee,
            "net_payout_amount": s.net_payout_amount,
            "note": s.note,
            "settled_at": s.settled_at,
        }
        for s in items
    ]


@router.get("/tickets", response_model=list[SupportTicketOut])
def admin_list_tickets(
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    tickets = CommerceRepository(db).list_all_tickets()
    return [
        SupportTicketOut(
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
        for t in tickets
    ]


@router.post("/tickets/{ticket_id}/resolve", response_model=SupportTicketOut)
def admin_resolve_ticket(
    ticket_id: int,
    payload: SupportTicketResolveRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    t = AdminService(db).resolve_ticket(admin, ticket_id, payload)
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


@router.get("/audit-logs")
def admin_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    logs = CommerceRepository(db).list_audit_logs(limit=limit)
    return [
        {
            "id": l.id,
            "actor_id": l.actor_id,
            "actor_role": l.actor_role,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "detail": json.loads(l.detail_json) if l.detail_json else {},
            "created_at": l.created_at,
        }
        for l in logs
    ]
