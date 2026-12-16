"""Explicitly qualified boundary mappers between app.data.entities / DTOs and app.business.domain."""
import json

from app.business.domain.audit import AuditLog as DomainAuditLog
from app.business.domain.cart_order import (
    Cart as DomainCart,
    CartItem as DomainCartItem,
    CheckoutGroup as DomainCheckoutGroup,
    Order as DomainOrder,
    OrderItem as DomainOrderItem,
)
from app.business.domain.customer import (
    Address as DomainAddress,
    Customer as DomainCustomer,
    FullName as DomainFullName,
    classify_customer,
)
from app.business.domain.payment import (
    PayCash as DomainPayCash,
    PayCredit as DomainPayCredit,
    Payment as DomainPayment,
    PaymentAttempt as DomainPaymentAttempt,
    PaymentEvent as DomainPaymentEvent,
)
from app.business.domain.products import (
    Category as DomainCategory,
    InventoryAdjustment as DomainInventoryAdjustment,
    Product as DomainProduct,
    ProductImage as DomainProductImage,
    ProductVariant as DomainProductVariant,
    Shop as DomainShop,
    VariantPriceHistory as DomainVariantPriceHistory,
    build_product_domain,
)
from app.business.domain.returns import (
    ReturnItem as DomainReturnItem,
    ReturnRequest as DomainReturnRequest,
)
from app.business.domain.review import Review as DomainReview
from app.business.domain.search import SearchIntent as DomainSearchIntent
from app.business.domain.settlement import Settlement as DomainSettlement
from app.business.domain.shipping import (
    ShipmentEvent as DomainShipmentEvent,
    Shipping as DomainShipping,
)
from app.business.domain.support import (
    SupportMessage as DomainSupportMessage,
    SupportTicket as DomainSupportTicket,
)
from app.business.domain.voucher import (
    VoucherPolicy as DomainVoucherPolicy,
    VoucherUsage as DomainVoucherUsage,
)
from app.business.dto.ai_search import SearchIntent as SearchIntentDto
from app.core.time_utils import ensure_utc
from app.data.entities.catalog import (
    Category as CategoryRecord,
    InventoryAdjustment as InventoryAdjustmentRecord,
    Product as ProductRecord,
    ProductImage as ProductImageRecord,
    ProductVariant as ProductVariantRecord,
    Shop as ShopRecord,
    VariantPriceHistory as VariantPriceHistoryRecord,
)
from app.data.entities.commerce import (
    AuditLog as AuditLogRecord,
    CartItem as CartItemRecord,
    CheckoutGroup as CheckoutGroupRecord,
    Order as OrderRecord,
    OrderItem as OrderItemRecord,
    PaymentAttemptRecord as PaymentAttemptOrmRecord,
    PaymentEvent as PaymentEventRecord,
    PaymentRecord as PaymentOrmRecord,
    ReturnItem as ReturnItemRecord,
    ReturnRequest as ReturnRequestRecord,
    Review as ReviewRecord,
    Settlement as SettlementRecord,
    ShipmentRecord as ShipmentOrmRecord,
    SupportMessage as SupportMessageRecord,
    SupportTicket as SupportTicketRecord,
    Voucher as VoucherRecord,
    VoucherUsage as VoucherUsageRecord,
)
from app.data.entities.user import Address as AddressRecord, User as UserRecord


def _safe_json_dict(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


class CustomerMapper:
    @staticmethod
    def address_to_domain(record: AddressRecord) -> DomainAddress:
        return DomainAddress(
            id=record.id,
            user_id=record.user_id,
            recipient_name=DomainFullName(record.recipient_name),
            phone=record.phone,
            province=record.province,
            district=record.district,
            ward=record.ward,
            street_address=record.street_address,
            is_default=record.is_default,
        )

    @staticmethod
    def user_to_domain(
        user: UserRecord,
        address_records: list[AddressRecord],
        *,
        valid_order_count: int,
        net_valid_spend_365d: int,
    ) -> DomainCustomer:
        addresses = [CustomerMapper.address_to_domain(a) for a in address_records]
        return classify_customer(
            is_active=user.is_active,
            avatar_url=user.avatar_url,
            created_at=user.created_at,
            updated_at=user.updated_at,
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
            addresses=addresses,
            valid_order_count=valid_order_count,
            net_valid_spend_365d=net_valid_spend_365d,
        )


class CartOrderMapper:
    @staticmethod
    def cart_to_domain(user_id: int, records: list[CartItemRecord]) -> DomainCart:
        items: list[DomainCartItem] = []
        for r in records:
            v = r.variant
            p = v.product
            s = p.shop
            items.append(
                DomainCartItem(
                    id=r.id,
                    user_id=r.user_id,
                    variant_id=r.variant_id,
                    product_id=p.id,
                    shop_id=s.id,
                    sku=v.sku,
                    product_name=p.name,
                    variant_name=v.name,
                    quantity=r.quantity,
                    selected=r.selected,
                    added_price=r.added_price,
                    current_price=v.price,
                    stock_available=v.stock_available,
                )
            )
        return DomainCart(user_id=user_id, items=items)

    @staticmethod
    def order_item_to_domain(record: OrderItemRecord, *, returned_qty: int = 0) -> DomainOrderItem:
        return DomainOrderItem(
            id=record.id,
            order_id=record.order_id,
            product_id=record.product_id,
            variant_id=record.variant_id,
            product_name_snapshot=record.product_name_snapshot,
            variant_name_snapshot=record.variant_name_snapshot,
            sku_snapshot=record.sku_snapshot,
            image_url_snapshot=record.image_url_snapshot,
            unit_price_snapshot=record.unit_price_snapshot,
            quantity=record.quantity,
            line_total=record.line_total,
            allocated_voucher_discount=record.allocated_voucher_discount,
            net_line_total=record.net_line_total or record.line_total,
            returned_qty=returned_qty,
        )

    @staticmethod
    def order_to_domain(record: OrderRecord, *, returned_qty_by_item: dict[int, int] | None = None) -> DomainOrder:
        rmap = returned_qty_by_item or {}
        return DomainOrder(
            id=record.id,
            order_code=record.order_code,
            checkout_group_id=record.checkout_group_id,
            customer_id=record.customer_id,
            shop_id=record.shop_id,
            order_status=record.order_status,
            payment_method=record.payment_method,
            payment_status=record.payment_status,
            shipment_status=record.shipment_status,
            settlement_status=record.settlement_status,
            subtotal=record.subtotal,
            voucher_discount=record.voucher_discount,
            base_shipping_fee=record.base_shipping_fee,
            vip_shipping_discount=record.vip_shipping_discount,
            shipping_fee=record.shipping_fee,
            platform_fee=record.platform_fee,
            total_amount=record.total_amount,
            seller_payout_amount=record.seller_payout_amount,
            inventory_consumed_at=ensure_utc(record.inventory_consumed_at) if record.inventory_consumed_at else None,
            inventory_released_at=ensure_utc(record.inventory_released_at) if record.inventory_released_at else None,
            delivered_at=ensure_utc(record.delivered_at) if record.delivered_at else None,
            items=[
                CartOrderMapper.order_item_to_domain(it, returned_qty=rmap.get(it.id, 0))
                for it in record.items
            ],
        )

    @staticmethod
    def checkout_group_to_domain(
        group_rec: CheckoutGroupRecord | None,
        order_records: list[OrderRecord],
        *,
        group_id: str | None = None,
    ) -> DomainCheckoutGroup:
        dom_orders = [CartOrderMapper.order_to_domain(o) for o in order_records]
        if group_rec is not None:
            return DomainCheckoutGroup(
                id=group_rec.id,
                customer_id=group_rec.customer_id,
                customer_tier_snapshot=group_rec.customer_tier_snapshot,
                payment_method=group_rec.payment_method,
                total_subtotal=group_rec.total_subtotal,
                total_voucher_discount=group_rec.total_voucher_discount,
                total_shipping_fee=group_rec.total_shipping_fee,
                total_vip_shipping_discount=group_rec.total_vip_shipping_discount,
                total_payable=group_rec.total_payable,
                created_at=ensure_utc(group_rec.created_at) if group_rec.created_at else None,
                orders=dom_orders,
            )
        first = order_records[0]
        return DomainCheckoutGroup(
            id=group_id or first.checkout_group_id,
            customer_id=first.customer_id,
            customer_tier_snapshot=first.customer_tier_snapshot,
            payment_method=first.payment_method,
            total_subtotal=sum(o.subtotal for o in order_records),
            total_voucher_discount=sum(o.voucher_discount for o in order_records),
            total_shipping_fee=sum(o.shipping_fee for o in order_records),
            total_vip_shipping_discount=sum(o.vip_shipping_discount for o in order_records),
            total_payable=sum(o.total_amount for o in order_records),
            created_at=ensure_utc(first.created_at) if first.created_at else None,
            orders=dom_orders,
        )


class PaymentMapper:
    @staticmethod
    def attempt_to_domain(record: PaymentAttemptOrmRecord) -> DomainPaymentAttempt:
        return DomainPaymentAttempt(
            attempt_number=record.attempt_number,
            outcome=record.outcome,
            amount=record.amount,
            actor_id=record.actor_id,
            note=record.note,
            created_at=ensure_utc(record.created_at) if record.created_at else None,
        )

    @staticmethod
    def event_to_domain(record: PaymentEventRecord) -> DomainPaymentEvent:
        return DomainPaymentEvent(
            id=record.id,
            order_id=record.order_id,
            method=record.method,
            event_type=record.event_type,
            amount=record.amount,
            status=record.status,
            note=record.note,
            actor_id=record.actor_id,
            created_at=ensure_utc(record.created_at) if record.created_at else None,
        )

    @staticmethod
    def to_domain(order: OrderRecord, payment_rec: PaymentOrmRecord | None = None) -> DomainPayment:
        rec = payment_rec or order.payment_record
        method = rec.method if rec else order.payment_method
        status = rec.status if rec else order.payment_status
        amount = rec.amount if rec else order.total_amount
        pid = rec.id if rec else None
        paid_at = ensure_utc(rec.paid_at) if rec and rec.paid_at else None
        cod_collected_at = ensure_utc(rec.cod_collected_at) if rec and rec.cod_collected_at else (
            ensure_utc(order.cod_collected_at) if order.cod_collected_at else None
        )
        if method == "cod":
            return DomainPayCash(
                id=pid,
                order_id=order.id,
                method="cod",
                status=status,
                amount=amount,
                paid_at=paid_at,
                cod_collected_at=cod_collected_at,
            )
        attempts = []
        if rec and rec.attempts:
            attempts = [
                DomainPaymentAttempt(
                    attempt_number=a.attempt_number,
                    outcome=a.outcome,
                    amount=a.amount,
                    actor_id=a.actor_id,
                    note=a.note,
                    created_at=ensure_utc(a.created_at),
                )
                for a in rec.attempts
            ]
        return DomainPayCredit(
            id=pid,
            order_id=order.id,
            method="online",
            status=status,
            amount=amount,
            paid_at=paid_at,
            attempts=attempts,
        )


class ShippingMapper:
    @staticmethod
    def to_domain(order: OrderRecord, shipment_rec: ShipmentOrmRecord | None = None) -> DomainShipping:
        rec = shipment_rec or order.shipment_record
        events = [
            DomainShipmentEvent(
                id=se.id,
                status=se.status,
                description=se.description,
                tracking_code=se.tracking_code,
                actor_id=se.actor_id,
                created_at=ensure_utc(se.created_at),
            )
            for se in order.shipment_events
        ]
        if rec is None:
            return DomainShipping(
                id=None,
                order_id=order.id,
                status=order.shipment_status,
                events=events,
            )
        return DomainShipping(
            id=rec.id,
            order_id=rec.order_id,
            tracking_code=rec.tracking_code,
            carrier=rec.carrier,
            status=rec.status,
            delivery_attempts=rec.delivery_attempts,
            handover_at=ensure_utc(rec.handover_at) if rec.handover_at else None,
            delivered_at=ensure_utc(rec.delivered_at) if rec.delivered_at else None,
            return_received_at=ensure_utc(rec.return_received_at) if rec.return_received_at else None,
            events=events,
        )


class ProductMapper:
    @staticmethod
    def shop_to_domain(record: ShopRecord) -> DomainShop:
        return DomainShop(
            id=record.id,
            owner_id=record.owner_id,
            slug=record.slug,
            name=record.name,
            city=record.city,
            status=record.status,
            description=record.description,
            logo_url=record.logo_url,
            banner_url=record.banner_url,
            rejection_reason=record.rejection_reason,
            suspended_reason=record.suspended_reason,
            approved_by=record.approved_by,
            approved_at=ensure_utc(record.approved_at) if record.approved_at else None,
        )

    @staticmethod
    def category_to_domain(record: CategoryRecord) -> DomainCategory:
        return DomainCategory(
            id=record.id,
            slug=record.slug,
            name=record.name,
            parent_id=record.parent_id,
            description=record.description,
            icon_name=record.icon_name,
            image_url=record.image_url,
            default_product_type=record.default_product_type or "general",
            sort_order=record.sort_order,
            is_active=record.is_active,
        )

    @staticmethod
    def image_to_domain(record: ProductImageRecord) -> DomainProductImage:
        return DomainProductImage(
            id=record.id,
            product_id=record.product_id,
            url=record.url,
            alt_text=record.alt_text,
            sort_order=record.sort_order,
            is_primary=record.is_primary,
        )

    @staticmethod
    def variant_to_domain(record: ProductVariantRecord) -> DomainProductVariant:
        return DomainProductVariant(
            id=record.id,
            product_id=record.product_id,
            sku=record.sku,
            name=record.name,
            attributes=_safe_json_dict(record.attributes_json),
            price=record.price,
            original_price=record.original_price,
            stock_available=record.stock_available,
            stock_reserved=record.stock_reserved,
            is_active=record.is_active,
            is_default=record.is_default,
        )

    @staticmethod
    def price_history_to_domain(record: VariantPriceHistoryRecord) -> DomainVariantPriceHistory:
        return DomainVariantPriceHistory(
            id=record.id,
            variant_id=record.variant_id,
            old_price=record.old_price,
            new_price=record.new_price,
            old_original_price=record.old_original_price,
            new_original_price=record.new_original_price,
            actor_id=record.actor_id,
            created_at=ensure_utc(record.created_at) if record.created_at else None,
        )

    @staticmethod
    def inventory_adjustment_to_domain(record: InventoryAdjustmentRecord) -> DomainInventoryAdjustment:
        return DomainInventoryAdjustment(
            id=record.id,
            variant_id=record.variant_id,
            delta_available=record.delta_available,
            delta_reserved=record.delta_reserved,
            reason=record.reason,
            reference_type=record.reference_type,
            reference_id=record.reference_id,
            actor_id=record.actor_id,
            created_at=ensure_utc(record.created_at) if record.created_at else None,
        )

    @staticmethod
    def to_domain(record: ProductRecord) -> DomainProduct:
        return build_product_domain(
            product_type=getattr(record, "product_type", "general") or "general",
            id=record.id,
            shop_id=record.shop_id,
            category_id=record.category_id,
            slug=record.slug,
            name=record.name,
            brand=record.brand,
            status=record.status,
            specs=_safe_json_dict(record.specs_json),
            variants=[ProductMapper.variant_to_domain(v) for v in sorted(record.variants, key=lambda x: (x.id is None, x.id or 0))],
            images=[ProductMapper.image_to_domain(img) for img in sorted(record.images, key=lambda x: (x.sort_order, x.id or 0))],
            approved_at=ensure_utc(record.approved_at) if record.approved_at else None,
            is_archived=bool(record.is_archived),
            rejection_reason=record.rejection_reason,
        )


class VoucherMapper:
    @staticmethod
    def to_domain(record: VoucherRecord) -> DomainVoucherPolicy:
        return DomainVoucherPolicy(
            id=record.id,
            shop_id=record.shop_id,
            code=record.code,
            discount_type=record.discount_type,
            discount_value=record.discount_value,
            min_order_amount=record.min_order_amount,
            max_discount_amount=record.max_discount_amount,
            usage_limit_total=record.usage_limit_total,
            used_count=record.used_count,
            usage_limit_per_user=record.usage_limit_per_user,
            starts_at=ensure_utc(record.starts_at),
            ends_at=ensure_utc(record.ends_at),
            is_active=record.is_active,
        )

    @staticmethod
    def usage_to_domain(record: VoucherUsageRecord) -> DomainVoucherUsage:
        return DomainVoucherUsage(
            id=record.id,
            voucher_id=record.voucher_id,
            user_id=record.user_id,
            order_id=record.order_id,
            status=record.status,
            discount_amount=record.discount_amount,
            created_at=ensure_utc(record.created_at) if record.created_at else None,
            consumed_at=ensure_utc(record.consumed_at) if record.consumed_at else None,
            released_at=ensure_utc(record.released_at) if record.released_at else None,
        )


class ReturnMapper:
    @staticmethod
    def item_to_domain(record: ReturnItemRecord) -> DomainReturnItem:
        return DomainReturnItem(
            id=record.id,
            order_item_id=record.order_item_id,
            quantity=record.quantity,
            good_quantity=record.good_quantity,
            damaged_quantity=record.damaged_quantity,
            item_condition=record.item_condition,
            inspection_note=record.inspection_note,
            refund_amount=record.refund_amount,
        )

    @staticmethod
    def to_domain(
        record: ReturnRequestRecord,
        *,
        order_items_by_id: dict[int, DomainOrderItem] | None = None,
        approved_offset_by_item: dict[int, int] | None = None,
        max_refundable_balance: int | None = None,
    ) -> DomainReturnRequest:
        return DomainReturnRequest(
            id=record.id,
            order_id=record.order_id,
            customer_id=record.customer_id,
            reason=record.reason,
            status=record.status,
            instructions=record.instructions,
            tracking=record.tracking,
            received_at=ensure_utc(record.received_at) if getattr(record, "received_at", None) else None,
            seller_response=record.seller_response,
            seller_responded_at=ensure_utc(record.seller_responded_at) if record.seller_responded_at else None,
            admin_inspection_note=record.admin_inspection_note,
            item_condition=record.item_condition,
            restock_done_at=ensure_utc(record.restock_done_at) if record.restock_done_at else None,
            refund_amount=record.refund_amount,
            refunded_at=ensure_utc(record.refunded_at) if record.refunded_at else None,
            items=[ReturnMapper.item_to_domain(ri) for ri in getattr(record, "items", [])],
            order_items_by_id=dict(order_items_by_id or {}),
            approved_offset_by_item=dict(approved_offset_by_item or {}),
            max_refundable_balance=max_refundable_balance,
        )


class SettlementMapper:
    @staticmethod
    def to_domain(record: SettlementRecord) -> DomainSettlement:
        return DomainSettlement(
            id=record.id,
            order_id=record.order_id,
            shop_id=record.shop_id,
            gross_amount=record.gross_amount,
            platform_fee=record.platform_fee,
            net_payout_amount=record.net_payout_amount,
            status=record.status,
            settled_by=record.settled_by,
            note=record.note,
            settled_at=ensure_utc(record.settled_at) if record.settled_at else None,
        )

    @staticmethod
    def from_order_candidate(
        order: OrderRecord,
        *,
        succeeded_merch_refund: int,
        fee_percent: int = 5,
    ) -> DomainSettlement:
        return DomainSettlement(
            id=None,
            order_id=order.id,
            shop_id=order.shop_id,
            subtotal=order.subtotal,
            voucher_discount=int(getattr(order, "voucher_discount", 0) or 0),
            succeeded_merchandise_refund=max(0, int(succeeded_merch_refund)),
            status="pending",
            fee_percent=fee_percent,
        )


class ReviewMapper:
    @staticmethod
    def to_domain(record: ReviewRecord) -> DomainReview:
        return DomainReview(
            id=record.id,
            order_item_id=record.order_item_id,
            order_id=record.order_id,
            product_id=record.product_id,
            customer_id=record.customer_id,
            rating=record.rating,
            comment=record.comment,
            created_at=ensure_utc(record.created_at) if record.created_at else None,
            updated_at=ensure_utc(record.updated_at) if getattr(record, "updated_at", None) else None,
        )


class SupportMapper:
    @staticmethod
    def message_to_domain(record: SupportMessageRecord) -> DomainSupportMessage:
        return DomainSupportMessage(
            id=record.id,
            ticket_id=record.ticket_id,
            sender_id=record.sender_id,
            sender_role=record.sender_role,
            body=record.body,
            created_at=ensure_utc(record.created_at) if record.created_at else None,
        )

    @staticmethod
    def ticket_to_domain(record: SupportTicketRecord) -> DomainSupportTicket:
        return DomainSupportTicket(
            id=record.id,
            user_id=record.user_id,
            order_id=record.order_id,
            subject=record.subject,
            category=record.category,
            message=record.message,
            status=record.status,
            admin_reply=record.admin_reply,
            resolved_by=record.resolved_by,
            created_at=ensure_utc(record.created_at) if record.created_at else None,
            updated_at=ensure_utc(record.updated_at) if record.updated_at else None,
            messages=[SupportMapper.message_to_domain(m) for m in getattr(record, "messages", [])],
        )


class AuditMapper:
    @staticmethod
    def to_domain(record: AuditLogRecord) -> DomainAuditLog:
        return DomainAuditLog(
            id=record.id,
            actor_id=record.actor_id,
            actor_role=record.actor_role,
            action=record.action,
            entity_type=record.entity_type,
            entity_id=str(record.entity_id),
            detail=_safe_json_dict(record.detail_json),
            created_at=ensure_utc(record.created_at) if record.created_at else None,
        )


class SearchIntentMapper:
    @staticmethod
    def to_domain(dto: SearchIntentDto) -> DomainSearchIntent:
        return DomainSearchIntent(
            normalized_query=dto.normalized_query or "",
            category_slug=dto.category_slug,
            attributes=dict(dto.attributes or {}),
            min_price=dto.min_price,
            max_price=dto.max_price,
            exclude_terms=list(dto.exclude_terms or []),
            clarification_needed=dto.clarification_needed,
            image_description=dto.image_description,
            source=dto.source or "keyword",
            fallback_notice=dto.fallback_notice,
        )

    @staticmethod
    def to_dto(dom: DomainSearchIntent) -> SearchIntentDto:
        return SearchIntentDto(
            normalized_query=dom.normalized_query,
            category_slug=dom.category_slug,
            attributes=dict(dom.attributes or {}),
            min_price=dom.min_price,
            max_price=dom.max_price,
            exclude_terms=list(dom.exclude_terms or []),
            clarification_needed=dom.clarification_needed,
            image_description=dom.image_description,
            source=dom.source,
            fallback_notice=dom.fallback_notice,
        )
