from datetime import datetime
import json
from sqlalchemy.orm import Session

from app.business.ai.index_manager import hybrid_index
from app.business.dto.catalog import ShopOut
from app.business.dto.commerce import AdminModerationRequest
from app.business.mappers import AuditMapper
from app.business.services.admin_service import AdminService
from app.business.services.catalog_service import build_product_detail
from app.business.services.order_service import OrderService, build_order_out, build_return_out
from app.business.services.payment_service import to_refund_out
from app.business.services.support_service import to_ticket_out
from app.core.time_utils import ensure_utc, parse_vn_date_bounds
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository


class AdminPortalService:
    def __init__(self, db: Session):
        self.db = db

    def admin_list_shops(self, status: str | None = None, q: str | None = None):
        shops = CatalogRepository(self.db).list_shops(status=status, q=q)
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
                suspended_reason=getattr(s, "suspended_reason", None),
                created_at=s.created_at,
            )
            for s in shops
        ]

    def admin_moderate_shop(self, shop_id: int, payload: AdminModerationRequest, admin: User):
        s = AdminService(self.db).moderate_shop(admin, shop_id, payload)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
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
            suspended_reason=getattr(s, "suspended_reason", None),
            created_at=s.created_at,
        )

    def admin_list_products(self, status: str | None = None, q: str | None = None):
        prods = CatalogRepository(self.db).list_all_products_admin(status=status, q=q)
        return [build_product_detail(p, {}, []) for p in prods]

    def admin_moderate_product(self, product_id: int, payload: AdminModerationRequest, admin: User):
        p = AdminService(self.db).moderate_product(admin, product_id, payload)
        hybrid_index.rebuild(self.db, compute_embeddings=True)
        return build_product_detail(p, {}, [])

    def admin_list_orders(
        self,
        order_status: str | None = None,
        payment_status: str | None = None,
        q: str | None = None,
        date_from: str | datetime | None = None,
        date_to: str | datetime | None = None,
    ):
        OrderService(self.db).expire_overdue_orders()
        start_utc, end_excl_utc = parse_vn_date_bounds(date_from, date_to)
        orders = CommerceRepository(self.db).list_all_orders_admin(
            order_status=order_status,
            payment_status=payment_status,
            q=q,
            date_from=start_utc,
            date_to=end_excl_utc,
        )
        return [build_order_out(o) for o in orders]

    def admin_list_returns(self, status: str | None = None, q: str | None = None):
        return [build_return_out(r) for r in CommerceRepository(self.db).list_returns_admin(status=status, q=q)]

    def admin_list_refunds(self, status: str | None = None, q: str | None = None):
        return [to_refund_out(rf) for rf in CommerceRepository(self.db).list_refunds(status=status, q=q)]

    def admin_list_settlements(self, q: str | None = None):
        items = CommerceRepository(self.db).list_settlements(q=q)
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
                "settled_at": ensure_utc(s.settled_at),
            }
            for s in items
        ]

    def admin_list_tickets(self, status: str | None = None, q: str | None = None):
        tickets = CommerceRepository(self.db).list_all_tickets(status=status, q=q)
        return [to_ticket_out(t) for t in tickets]

    def admin_audit_logs(
        self,
        limit: int,
        q: str | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
    ):
        logs = CommerceRepository(self.db).list_audit_logs(
            limit=limit,
            q=q,
            entity_type=entity_type,
            entity_id=entity_id,
        )
        dom_logs = [AuditMapper.to_domain(l) for l in logs]
        if entity_type and entity_type.strip() and entity_id is not None and str(entity_id).strip():
            dom_logs = [d for d in dom_logs if d.describes(entity_type, str(entity_id))]
        return [
            {
                "id": d.id,
                "actor_id": d.actor_id,
                "actor_role": d.actor_role,
                "action": d.action,
                "entity_type": d.entity_type,
                "entity_id": d.entity_id,
                "detail": d.detail,
                "created_at": ensure_utc(d.created_at) if d.created_at else None,
            }
            for d in dom_logs
        ]
