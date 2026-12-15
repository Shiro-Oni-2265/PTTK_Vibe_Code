from sqlalchemy.orm import Session

from app.core.time_utils import utc_now
from app.data.entities.catalog import InventoryAdjustment
from app.data.entities.commerce import Order
from app.data.repositories.catalog_repo import CatalogRepository


class InventoryService:
    def __init__(self, db: Session):
        self.cat_repo = CatalogRepository(db)

    def release_reserved_once(self, order: Order, actor_id: int | None, reason: str) -> None:
        if order.inventory_released_at is not None:
            return
        if order.inventory_consumed_at is not None:
            # Already handed over; restock available instead of touching reserved
            for it in order.items:
                self.cat_repo.restock(it.variant_id, it.quantity)
                self.cat_repo.add_inventory_adjustment(
                    InventoryAdjustment(
                        variant_id=it.variant_id,
                        actor_id=actor_id,
                        delta_available=it.quantity,
                        delta_reserved=0,
                        reason=reason,
                        reference_type="cancel",
                        reference_id=order.id,
                    )
                )
        else:
            for it in order.items:
                self.cat_repo.release_reserved(it.variant_id, it.quantity)
                self.cat_repo.add_inventory_adjustment(
                    InventoryAdjustment(
                        variant_id=it.variant_id,
                        actor_id=actor_id,
                        delta_available=it.quantity,
                        delta_reserved=-it.quantity,
                        reason=reason,
                        reference_type="cancel",
                        reference_id=order.id,
                    )
                )
        order.inventory_released_at = utc_now()
