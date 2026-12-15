import json

from sqlalchemy.orm import Session

from app.business.ai.index_manager import hybrid_index
from app.business.dto.catalog import ShopOut
from app.business.dto.commerce import AdminModerationRequest, SupportTicketOut
from app.business.services.admin_service import AdminService
from app.business.services.catalog_service import build_product_detail
from app.business.services.order_service import build_order_out, build_return_out
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository


class AdminPortalService:
    def __init__(self, db: Session):
        self.db = db

    def admin_list_shops(self, status: str | None):
        shops = CatalogRepository(self.db).list_shops(status=status)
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
            created_at=s.created_at,
        )

    def admin_list_products(self, status: str | None):
        prods = CatalogRepository(self.db).list_all_products_admin(status=status)
        return [build_product_detail(p, {}, []) for p in prods]

    def admin_moderate_product(self, product_id: int, payload: AdminModerationRequest, admin: User):
        p = AdminService(self.db).moderate_product(admin, product_id, payload)
        hybrid_index.rebuild(self.db, compute_embeddings=True)
        return build_product_detail(p, {}, [])

    def admin_list_orders(self, order_status: str | None, payment_status: str | None):
        orders = CommerceRepository(self.db).list_all_orders_admin(order_status=order_status, payment_status=payment_status)
        return [build_order_out(o) for o in orders]

    def admin_list_returns(self, status: str | None):
        return [build_return_out(r) for r in CommerceRepository(self.db).list_returns_admin(status=status)]

    def admin_list_settlements(self):
        items = CommerceRepository(self.db).list_settlements()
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

    def admin_list_tickets(self):
        tickets = CommerceRepository(self.db).list_all_tickets()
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

    def admin_audit_logs(self, limit: int):
        logs = CommerceRepository(self.db).list_audit_logs(limit=limit)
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
