from sqlalchemy.orm import Session

from app.business.ai.index_manager import hybrid_index
from app.business.domain.users import Seller as DomainSeller
from app.business.dto.catalog import ProductCreateRequest, ProductUpdateRequest, StockAdjustRequest, VariantInput, VariantUpdateRequest
from app.business.mappers.users import account_from_record
from app.business.services.catalog_service import CatalogService
from app.business.services.order_service import build_return_out
from app.business.services.settlement_service import SettlementService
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
        raw = ReportRepository(self.db).seller_raw_financials(shop)
        fin = SettlementService.summarize_financial_rows(raw["delivered_rows"], raw["merch_refund_map"])
        seller_dom = account_from_record(
            user,
            shop,
            seller_stats={
                "active_listing_count": raw["active_listing_count"],
                "pending_order_count": raw["pending_order_count"],
            },
        )
        assert isinstance(seller_dom, DomainSeller)
        return {
            "shop_id": shop.id,
            "shop_name": shop.name,
            "shop_status": shop.status,
            "rejection_reason": shop.rejection_reason,
            "suspended_reason": shop.suspended_reason,
            "total_products": raw["total_products"],
            "approved_products": raw["approved_products"],
            "active_listing_count": seller_dom.active_listing_count or 0,
            "pending_order_count": seller_dom.pending_order_count or 0,
            "total_orders": raw["total_orders"],
            "pending_orders": seller_dom.pending_order_count or 0,
            "gross_gmv": raw["gross_gmv"],
            "collected_revenue": fin["collected_revenue"],
            "delivered_revenue": fin["collected_revenue"],
            "net_revenue": fin["net_revenue"],
            "refund_total": raw["refund_total"],
            "merchandise_refund_total": raw["merchandise_refund_total"],
            "shipping_refund_total": raw["shipping_refund_total"],
            "collected_shipping_total": fin["collected_shipping_total"],
            "estimated_platform_fee": fin["estimated_platform_fee"],
            "settled_platform_fee": raw["settled_platform_fee"],
            "expected_seller_net": fin["expected_seller_net"],
            "settled_payout": raw["settled_payout"],
            "open_returns": raw["open_returns"],
            "failed_refunds": raw["failed_refunds"],
        }

    def create_seller_product(self, payload: ProductCreateRequest, user: User):
        res = CatalogService(self.db).create_seller_product(user, payload)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return res

    def update_seller_product(self, product_id: int, payload: ProductUpdateRequest, user: User):
        res = CatalogService(self.db).update_seller_product(user, product_id, payload)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return res

    def add_seller_variant(self, product_id: int, payload: VariantInput, user: User):
        res = CatalogService(self.db).add_seller_variant(user, product_id, payload)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return res

    def adjust_seller_stock(self, variant_id: int, payload: StockAdjustRequest, user: User):
        res = CatalogService(self.db).adjust_seller_stock(user, variant_id, payload)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return res

    def hide_seller_product(self, product_id: int, user: User):
        res = CatalogService(self.db).hide_seller_product(user, product_id)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return res

    def reopen_seller_product(self, product_id: int, user: User):
        res = CatalogService(self.db).reopen_seller_product(user, product_id)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return res

    def resubmit_seller_product(self, product_id: int, user: User):
        return CatalogService(self.db).resubmit_seller_product(user, product_id)

    def update_seller_variant(self, variant_id: int, payload: VariantUpdateRequest, user: User):
        res = CatalogService(self.db).update_seller_variant(user, variant_id, payload)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return res

    def archive_seller_product(self, product_id: int, user: User):
        CatalogService(self.db).archive_or_deactivate_product(user, product_id)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return {"ok": True}

    def mark_seller_product_primary_image(self, product_id: int, image_id: int, user: User):
        res = CatalogService(self.db).mark_seller_product_primary_image(user, product_id, image_id)
        hybrid_index.rebuild(self.db, compute_embeddings=False)
        return res

    def list_seller_returns(self, user: User):
        shop = CatalogRepository(self.db).get_shop_by_owner(user.id)
        if not shop:
            return []
        return [build_return_out(r) for r in CommerceRepository(self.db).list_returns_shop(shop.id)]
