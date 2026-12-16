from datetime import datetime
from sqlalchemy.orm import Session

from app.business.domain.customer import DomainRuleError
from app.business.domain.products import InventoryAdjustment as DomainInventoryAdjustment
from app.business.mappers import ProductMapper, VoucherMapper
from app.core.time_utils import utc_now
from app.data.entities.catalog import InventoryAdjustment
from app.data.entities.commerce import Order
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository


class InventoryService:
    def __init__(self, db: Session):
        self.cat_repo = CatalogRepository(db)
        self.commerce_repo = CommerceRepository(db)

    def reserve_variant_atomically(
        self,
        variant_id: int,
        quantity: int,
        *,
        actor_id: int | None = None,
        reason: str = "Giữ tồn khi đặt hàng",
        reference_type: str = "checkout",
    ) -> bool:
        var_rec = self.cat_repo.get_fresh_variant(variant_id)
        if var_rec is None:
            return False
        var_dom = ProductMapper.variant_to_domain(var_rec)
        adj_dom = DomainInventoryAdjustment(
            variant_id=variant_id,
            actor_id=actor_id,
            delta_available=-quantity,
            delta_reserved=quantity,
            reason=reason,
            reference_type=reference_type,
        )
        try:
            adj_dom.apply_to(var_dom)
        except DomainRuleError:
            return False
        return self.cat_repo.reserve(variant_id, quantity)

    def record_reservation_ledger(
        self,
        *,
        variant_id: int,
        quantity: int,
        order_id: int,
        actor_id: int | None,
        reason: str,
        reference_type: str = "checkout",
    ) -> None:
        self.cat_repo.add_inventory_adjustment(
            InventoryAdjustment(
                variant_id=variant_id,
                actor_id=actor_id,
                delta_available=-quantity,
                delta_reserved=quantity,
                reason=reason,
                reference_type=reference_type,
                reference_id=order_id,
            )
        )

    def reserve_order_items_for_retry(
        self,
        order: Order,
        actor_id: int | None,
        reason: str,
    ) -> tuple[bool, str | None]:
        for it in sorted(order.items, key=lambda x: x.variant_id):
            if not self.reserve_variant_atomically(
                it.variant_id,
                it.quantity,
                actor_id=actor_id,
                reason=reason,
                reference_type="payment_retry",
            ):
                return False, it.product_name_snapshot
            self.record_reservation_ledger(
                variant_id=it.variant_id,
                quantity=it.quantity,
                order_id=order.id,
                actor_id=actor_id,
                reason=reason,
                reference_type="payment_retry",
            )
        order.inventory_released_at = None
        return True, None

    def consume_for_handover_once(self, order: Order, actor_id: int | None, reason: str) -> bool:
        if order.inventory_consumed_at is not None:
            return True
        for it in order.items:
            var_rec = self.cat_repo.get_fresh_variant(it.variant_id)
            if var_rec is None:
                return False
            var_dom = ProductMapper.variant_to_domain(var_rec)
            adj_dom = DomainInventoryAdjustment(
                variant_id=it.variant_id,
                actor_id=actor_id,
                delta_available=0,
                delta_reserved=-it.quantity,
                reason=reason,
                reference_type="handover",
                reference_id=order.id,
            )
            try:
                adj_dom.apply_to(var_dom)
            except DomainRuleError:
                return False
            if not self.cat_repo.consume_reserved(it.variant_id, it.quantity):
                return False
            self.cat_repo.add_inventory_adjustment(
                InventoryAdjustment(
                    variant_id=it.variant_id,
                    actor_id=actor_id,
                    delta_available=adj_dom.delta_available,
                    delta_reserved=adj_dom.delta_reserved,
                    reason=adj_dom.reason,
                    reference_type=adj_dom.reference_type,
                    reference_id=adj_dom.reference_id,
                )
            )
        order.inventory_consumed_at = utc_now()
        return True

    def restock_good_items(
        self,
        *,
        items: list[tuple[int, int]],
        actor_id: int | None,
        reason: str,
        reference_type: str,
        reference_id: int,
    ) -> None:
        for variant_id, good_qty in items:
            if good_qty > 0:
                var_rec = self.cat_repo.get_fresh_variant(variant_id)
                if var_rec is not None:
                    var_dom = ProductMapper.variant_to_domain(var_rec)
                    adj_dom = DomainInventoryAdjustment(
                        variant_id=variant_id,
                        actor_id=actor_id,
                        delta_available=good_qty,
                        delta_reserved=0,
                        reason=reason,
                        reference_type=reference_type,
                        reference_id=reference_id,
                    )
                    adj_dom.apply_to(var_dom)
                self.cat_repo.restock(variant_id, good_qty)
                self.cat_repo.add_inventory_adjustment(
                    InventoryAdjustment(
                        variant_id=variant_id,
                        actor_id=actor_id,
                        delta_available=good_qty,
                        delta_reserved=0,
                        reason=reason,
                        reference_type=reference_type,
                        reference_id=reference_id,
                    )
                )

    def release_reserved_once(
        self,
        order: Order,
        actor_id: int | None,
        reason: str,
        *,
        reference_type: str = "cancel",
    ) -> None:
        if order.inventory_released_at is not None:
            return
        if order.inventory_consumed_at is not None:
            for it in order.items:
                var_rec = self.cat_repo.get_fresh_variant(it.variant_id)
                if var_rec is not None:
                    var_dom = ProductMapper.variant_to_domain(var_rec)
                    adj_dom = DomainInventoryAdjustment(
                        variant_id=it.variant_id,
                        actor_id=actor_id,
                        delta_available=it.quantity,
                        delta_reserved=0,
                        reason=reason,
                        reference_type=reference_type,
                        reference_id=order.id,
                    )
                    adj_dom.apply_to(var_dom)
                self.cat_repo.restock(it.variant_id, it.quantity)
                self.cat_repo.add_inventory_adjustment(
                    InventoryAdjustment(
                        variant_id=it.variant_id,
                        actor_id=actor_id,
                        delta_available=it.quantity,
                        delta_reserved=0,
                        reason=reason,
                        reference_type=reference_type,
                        reference_id=order.id,
                    )
                )
        else:
            for it in order.items:
                var_rec = self.cat_repo.get_fresh_variant(it.variant_id)
                if var_rec is not None:
                    var_dom = ProductMapper.variant_to_domain(var_rec)
                    adj_dom = DomainInventoryAdjustment(
                        variant_id=it.variant_id,
                        actor_id=actor_id,
                        delta_available=it.quantity,
                        delta_reserved=-it.quantity,
                        reason=reason,
                        reference_type=reference_type,
                        reference_id=order.id,
                    )
                    adj_dom.apply_to(var_dom)
                self.cat_repo.release_reserved(it.variant_id, it.quantity)
                self.cat_repo.add_inventory_adjustment(
                    InventoryAdjustment(
                        variant_id=it.variant_id,
                        actor_id=actor_id,
                        delta_available=it.quantity,
                        delta_reserved=-it.quantity,
                        reason=reason,
                        reference_type=reference_type,
                        reference_id=order.id,
                    )
                )
        order.inventory_released_at = utc_now()

    def release_voucher_once(self, order: Order, now: datetime | None = None) -> None:
        usage = self.commerce_repo.get_voucher_usage_for_order(order.id)
        if usage and usage.status in ("reserved", "used"):
            usage_dom = VoucherMapper.usage_to_domain(usage)
            usage_dom.release(now or utc_now())
            usage.status = usage_dom.status
            usage.released_at = usage_dom.released_at
            self.commerce_repo.release_voucher_slot(usage.voucher_id)
