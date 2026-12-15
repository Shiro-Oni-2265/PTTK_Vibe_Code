from sqlalchemy.orm import Session

from app.business.ai.index_manager import hybrid_index
from app.business.dto.catalog import ProductUpdateRequest
from app.business.services.catalog_service import CatalogService
from app.business.services.order_service import build_return_out
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository
from app.data.repositories.report_repo import ReportRepository


class SellerPortalService:
    def __init__(self, db: Session):
        self.db = db

    def seller_overview(self, user: User):
        shop = CatalogRepository(self.db).get_shop_by_owner(user.id)
        if not shop:
            return {"shop": None}
        return ReportRepository(self.db).seller_totals(shop)

    def update_seller_product(self, product_id: int, payload: ProductUpdateRequest, user: User):
        res = CatalogService(self.db).update_seller_product(user, product_id, payload)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return res

    def archive_seller_product(self, product_id: int, user: User):
        CatalogService(self.db).archive_or_deactivate_product(user, product_id)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return {"ok": True}

    def list_seller_returns(self, user: User):
        shop = CatalogRepository(self.db).get_shop_by_owner(user.id)
        if not shop:
            return []
        return [build_return_out(r) for r in CommerceRepository(self.db).list_returns_shop(shop.id)]
