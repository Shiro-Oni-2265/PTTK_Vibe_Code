import hashlib
import json
import uuid
from collections import defaultdict
from datetime import timedelta
from sqlalchemy import text, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.upload_service import evidence_path
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.time_utils import ensure_utc, utc_now
from app.models.catalog import InventoryAdjustment, ProductVariant
from app.models.commerce import (
    CartItem,
    CheckoutIdempotency,
    Order,
    OrderItem,
    PaymentEvent,
    ReturnRequest,
    Review,
    ShipmentEvent,
)
from app.models.user import User
from app.repositories.catalog_repo import CatalogRepository
from app.repositories.commerce_repo import CommerceRepository
from app.repositories.user_repo import UserRepository
from app.schemas.commerce import (
    CancelOrderRequest,
    CheckoutRequest,
    CreateReturnRequest,
    CreateReviewRequest,
    OrderItemOut,
    OrderOut,
    PaymentEventOut,
    ReturnRequestOut,
    SellerReturnResponseRequest,
    ShipmentEventOut,
)


RETURN_WINDOW_DAYS = 7
PLATFORM_FEE_BPS = 500  # 5%


def build_return_out(rr: ReturnRequest) -> ReturnRequestOut:
    try:
        imgs = json.loads(rr.evidence_images_json) if rr.evidence_images_json else []
    except Exception:
        imgs = []
    return ReturnRequestOut(
        id=rr.id,
        order_id=rr.order_id,
        order_code=rr.order.order_code if rr.order else None,
        shop_name=rr.order.shop.name if (rr.order and rr.order.shop) else None,
        customer_id=rr.customer_id,
        reason=rr.reason,
        evidence_images=imgs,
        status=rr.status,
        seller_response=rr.seller_response,
        seller_responded_at=rr.seller_responded_at,
        admin_inspection_note=rr.admin_inspection_note,
        item_condition=rr.item_condition,
        restock_done_at=rr.restock_done_at,
        refund_amount=rr.refund_amount,
        refunded_at=rr.refunded_at,
        created_at=rr.created_at,
    )


def payout_blocker(order: Order, now) -> str | None:
    if order.settlement is not None or order.settlement_status == "settled":
        return "Đơn hàng này đã được quyết toán trước đó."
    if order.order_status != "delivered" or order.shipment_status != "delivered" or not order.delivered_at:
        return "Đơn hàng chưa giao thành công."
    if order.payment_status != "paid" or (order.payment_method == "cod" and not order.cod_collected_at):
        return "Chưa xác nhận thu tiền."
    if order.return_request and order.return_request.status != "rejected":
        return "Đơn hàng đang có yêu cầu trả hàng."
    if now - ensure_utc(order.delivered_at) <= timedelta(days=RETURN_WINDOW_DAYS):
        return "Đang trong thời hạn trả hàng 7 ngày."
    return None


def build_order_out(o: Order) -> OrderOut:
    try:
        addr = json.loads(o.shipping_address_snapshot_json)
    except Exception:
        addr = {}
    now = utc_now()
    can_cancel = o.order_status in ("pending_payment", "placed", "confirmed", "packing") and o.inventory_consumed_at is None
    can_return = (
        o.order_status == "delivered"
        and o.delivered_at is not None
        and (now - ensure_utc(o.delivered_at)) <= timedelta(days=RETURN_WINDOW_DAYS)
        and o.settlement_status != "settled"
        and o.return_request is None
    )
    can_review = o.order_status == "delivered" and (
        o.return_request is None or o.return_request.status == "rejected"
    )
    return OrderOut(
        id=o.id,
        order_code=o.order_code,
        checkout_group_id=o.checkout_group_id,
        customer_id=o.customer_id,
        customer_name=o.customer.full_name if o.customer else "",
        shop_id=o.shop_id,
        shop_slug=o.shop.slug if o.shop else "",
        shop_name=o.shop.name if o.shop else "",
        order_status=o.order_status,
        payment_method=o.payment_method,
        payment_status=o.payment_status,
        shipment_status=o.shipment_status,
        settlement_status=o.settlement_status,
        payout_blocker=payout_blocker(o, now),
        subtotal=o.subtotal,
        shipping_fee=o.shipping_fee,
        platform_fee=o.platform_fee,
        total_amount=o.total_amount,
        seller_payout_amount=o.seller_payout_amount,
        shipping_address=addr,
        note=o.note,
        cod_collected_at=o.cod_collected_at,
        delivered_at=o.delivered_at,
        cancelled_at=o.cancelled_at,
        cancel_reason=o.cancel_reason,
        created_at=o.created_at,
        updated_at=o.updated_at,
        items=[
            OrderItemOut(
                id=it.id,
                product_id=it.product_id,
                variant_id=it.variant_id,
                product_name_snapshot=it.product_name_snapshot,
                variant_name_snapshot=it.variant_name_snapshot,
                sku_snapshot=it.sku_snapshot,
                image_url_snapshot=it.image_url_snapshot,
                unit_price_snapshot=it.unit_price_snapshot,
                quantity=it.quantity,
                line_total=it.line_total,
                has_review=it.review is not None,
            )
            for it in o.items
        ],
        payment_events=[
            PaymentEventOut(
                id=pe.id,
                method=pe.method,
                event_type=pe.event_type,
                amount=pe.amount,
                status=pe.status,
                note=pe.note,
                created_at=pe.created_at,
            )
            for pe in o.payment_events
        ],
        shipment_events=[
            ShipmentEventOut(
                id=se.id,
                status=se.status,
                description=se.description,
                created_at=se.created_at,
            )
            for se in o.shipment_events
        ],
        return_request=build_return_out(o.return_request) if o.return_request else None,
        can_cancel=can_cancel,
        can_return=can_return,
        can_review=can_review,
    )


class OrderService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.cat_repo = CatalogRepository(db)
        self.user_repo = UserRepository(db)

    def _debit_reserved_stock(self, variant_id: int, quantity: int, *, restock: bool) -> None:
        stmt = (
            update(ProductVariant)
            .where(ProductVariant.id == variant_id, ProductVariant.stock_reserved >= quantity)
            .values(stock_reserved=ProductVariant.stock_reserved - quantity)
        )
        if restock:
            stmt = stmt.values(stock_available=ProductVariant.stock_available + quantity)
        if self.db.execute(stmt).rowcount != 1:
            raise ConflictError(
                "Số lượng hàng đã giữ không đủ. Vui lòng kiểm tra tồn kho.",
                code="RESERVATION_MISMATCH",
            )

    def _release_reserved_inventory_once(self, order: Order, actor_id: int | None, reason: str) -> None:
        if order.inventory_released_at is not None:
            return
        if order.inventory_consumed_at is not None:
            # Already handed over; restock available instead of touching reserved
            for it in order.items:
                self.db.execute(
                    update(ProductVariant)
                    .where(ProductVariant.id == it.variant_id)
                    .values(stock_available=ProductVariant.stock_available + it.quantity)
                )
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
                self._debit_reserved_stock(it.variant_id, it.quantity, restock=True)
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

    def checkout(self, user: User, payload: CheckoutRequest) -> list[OrderOut]:
        if settings.production and (payload.payment_method != "cod" or payload.online_outcome is not None):
            raise ValidationAppError("Chỉ hỗ trợ thanh toán khi nhận hàng.", code="COD_ONLY")
        request = payload.model_dump(exclude={"idempotency_key"})
        if request["expected_items"]:
            request["expected_items"].sort(key=lambda item: item["id"])
        request_hash = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()

        if payload.payment_method == "online" and payload.online_outcome not in ("paid", "failed", "unknown"):
            raise ValidationAppError(
                "Vui lòng chọn kết quả thanh toán trực tuyến mô phỏng.",
                field_errors={"online_outcome": "Chọn Paid, Failed hoặc Unknown."},
            )

        # Acquire SQLite write lock up-front for atomic concurrency safety
        if self.db.bind and self.db.bind.dialect.name == "sqlite":
            self.db.rollback()
            self.db.execute(text("BEGIN IMMEDIATE"))

        try:
            # Check only within the write lock so parallel requests cannot both create orders.
            existing_idem = self.repo.get_idempotency(user.id, payload.idempotency_key)
            if existing_idem:
                # Old records predate request hashes. Preserve replay for those keys.
                if existing_idem.request_hash and existing_idem.request_hash != request_hash:
                    raise ConflictError(
                        "Yêu cầu này đã được dùng cho một đơn khác. Vui lòng kiểm tra đơn đã đặt.",
                        code="CHECKOUT_KEY_REUSED",
                    )
                order_ids = json.loads(existing_idem.order_ids_json)
                self.db.rollback()
                return [build_order_out(o) for o in self.repo.get_orders_by_ids(order_ids)]

            # 2. Validate address ownership
            addr = self.user_repo.get_address(payload.address_id, user.id)
            if not addr:
                raise ValidationAppError(
                    "Địa chỉ giao hàng không hợp lệ.",
                    field_errors={"address_id": "Vui lòng chọn địa chỉ giao hàng hợp lệ."},
                )

            cart_items = [ci for ci in self.repo.list_cart_items(user.id) if ci.selected]
            if not cart_items:
                raise ValidationAppError("Giỏ hàng chưa có sản phẩm nào được chọn để thanh toán.")

            if settings.production or payload.expected_items is not None:
                expected = sorted((i.id, i.variant_id, i.quantity, i.current_price)
                                  for i in payload.expected_items or [])
                actual = sorted((i.id, i.variant_id, i.quantity, i.variant.price) for i in cart_items)
                if expected != actual:
                    raise ConflictError("Giỏ hàng đã thay đổi. Vui lòng kiểm tra lại trước khi đặt.",
                                        code="CART_CHANGED")

            # Validate all selected items before mutating anything
            price_changes = []
            by_shop: dict[int, list[CartItem]] = defaultdict(list)

            for ci in cart_items:
                v = ci.variant
                p = v.product
                s = p.shop
                if s.status != "approved":
                    raise ConflictError(
                        f"Gian hàng '{s.name}' hiện không còn hoạt động.",
                        code="SHOP_UNAVAILABLE",
                    )
                if p.status != "approved" or p.is_archived or not p.category.is_active or not v.is_active:
                    raise ConflictError(
                        f"Sản phẩm '{p.name} - {v.name}' hiện không còn mở bán.",
                        code="LISTING_UNAVAILABLE",
                    )
                if ci.added_price != v.price and not payload.confirm_current_prices:
                    price_changes.append(
                        {
                            "cart_item_id": ci.id,
                            "product_name": p.name,
                            "variant_name": v.name,
                            "old_price": ci.added_price,
                            "new_price": v.price,
                        }
                    )
                if ci.quantity > v.stock_available:
                    raise ConflictError(
                        f"Sản phẩm '{p.name} ({v.name})' chỉ còn {v.stock_available} sản phẩm khả dụng.",
                        code="OUT_OF_STOCK",
                    )
                by_shop[s.id].append(ci)

            if price_changes:
                raise ConflictError(
                    "Giá sản phẩm trong giỏ đã thay đổi. Vui lòng xác nhận lại giá mới trước khi đặt hàng.",
                    code="PRICE_CHANGED",
                    extra={"price_changes": price_changes},
                )

            # Atomic stock reservation across ALL shops; any single failure rolls back all
            for ci in cart_items:
                res = self.db.execute(
                    update(ProductVariant)
                    .where(
                        ProductVariant.id == ci.variant_id,
                        ProductVariant.stock_available >= ci.quantity,
                    )
                    .values(
                        stock_available=ProductVariant.stock_available - ci.quantity,
                        stock_reserved=ProductVariant.stock_reserved + ci.quantity,
                    )
                )
                if res.rowcount != 1:
                    raise ConflictError(
                        f"Sản phẩm '{ci.variant.product.name} ({ci.variant.name})' vừa hết hàng.",
                        code="OUT_OF_STOCK",
                    )

            addr_snapshot = json.dumps(
                {
                    "recipient_name": addr.recipient_name,
                    "phone": addr.phone,
                    "province": addr.province,
                    "district": addr.district,
                    "ward": addr.ward,
                    "street_address": addr.street_address,
                },
                ensure_ascii=False,
            )

            checkout_group_id = uuid.uuid4().hex
            created_orders: list[Order] = []
            now = utc_now()

            for shop_id, shop_items in by_shop.items():
                subtotal = sum(ci.variant.price * ci.quantity for ci in shop_items)
                shipping_fee = 0
                platform_fee = (subtotal * PLATFORM_FEE_BPS) // 10000
                total_amount = subtotal + shipping_fee
                seller_payout_amount = subtotal - platform_fee
                order_code = f"BM-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

                if payload.payment_method == "cod":
                    order_status = "placed"
                    payment_status = "unpaid"
                    shipment_status = "ready_to_ship"
                else:
                    if payload.online_outcome == "paid":
                        order_status = "placed"
                        payment_status = "paid"
                        shipment_status = "ready_to_ship"
                    elif payload.online_outcome == "failed":
                        order_status = "cancelled"
                        payment_status = "failed"
                        shipment_status = "not_created"
                    else:  # unknown
                        order_status = "pending_payment"
                        payment_status = "unknown"
                        shipment_status = "not_created"

                order = Order(
                    order_code=order_code,
                    customer_id=user.id,
                    shop_id=shop_id,
                    checkout_group_id=checkout_group_id,
                    order_status=order_status,
                    payment_method=payload.payment_method,
                    payment_status=payment_status,
                    shipment_status=shipment_status,
                    settlement_status="not_eligible",
                    subtotal=subtotal,
                    shipping_fee=shipping_fee,
                    platform_fee=platform_fee,
                    total_amount=total_amount,
                    seller_payout_amount=seller_payout_amount,
                    shipping_address_snapshot_json=addr_snapshot,
                    note=payload.note.strip() if payload.note else None,
                    cancelled_at=now if order_status == "cancelled" else None,
                    cancel_reason="Thanh toán trực tuyến thất bại" if order_status == "cancelled" else None,
                )
                self.db.add(order)
                self.db.flush()

                for ci in shop_items:
                    v = ci.variant
                    p = v.product
                    primary_img = next((img.url for img in p.images if img.is_primary), None)
                    thumb = primary_img or (p.images[0].url if p.images else None)
                    self.db.add(
                        OrderItem(
                            order_id=order.id,
                            product_id=p.id,
                            variant_id=v.id,
                            product_name_snapshot=p.name,
                            variant_name_snapshot=v.name,
                            sku_snapshot=v.sku,
                            image_url_snapshot=thumb,
                            unit_price_snapshot=v.price,
                            quantity=ci.quantity,
                            line_total=v.price * ci.quantity,
                        )
                    )
                    self.cat_repo.add_inventory_adjustment(
                        InventoryAdjustment(
                            variant_id=v.id,
                            actor_id=user.id,
                            delta_available=-ci.quantity,
                            delta_reserved=ci.quantity,
                            reason=f"Giữ tồn cho đơn {order_code}",
                            reference_type="checkout",
                            reference_id=order.id,
                        )
                    )
                self.db.flush()

                # Record payment & shipment events
                if payload.payment_method == "cod":
                    self.db.add(
                        PaymentEvent(
                            order_id=order.id,
                            method="cod",
                            event_type="init",
                            amount=total_amount,
                            status="unpaid",
                            note="Đơn COD — thanh toán khi nhận hàng",
                            actor_id=user.id,
                        )
                    )
                    self.db.add(
                        ShipmentEvent(
                            order_id=order.id,
                            status="ready_to_ship",
                            description="Đơn hàng đã tạo, chờ gian hàng xác nhận và chuẩn bị",
                            actor_id=user.id,
                        )
                    )
                else:
                    ev_type = f"online_{payload.online_outcome}"
                    ev_note = {
                        "paid": "Thanh toán trực tuyến mô phỏng thành công",
                        "failed": "Thanh toán trực tuyến mô phỏng thất bại — đã giải phóng tồn kho",
                        "unknown": "Giao dịch trực tuyến chưa rõ kết quả — chờ Admin đối soát",
                    }[payload.online_outcome]
                    self.db.add(
                        PaymentEvent(
                            order_id=order.id,
                            method="online",
                            event_type=ev_type,
                            amount=total_amount,
                            status=payment_status,
                            note=ev_note,
                            actor_id=user.id,
                        )
                    )
                    if payload.online_outcome == "paid":
                        self.db.add(
                            ShipmentEvent(
                                order_id=order.id,
                                status="ready_to_ship",
                                description="Đã thanh toán trực tuyến, chờ gian hàng xác nhận",
                                actor_id=user.id,
                            )
                        )
                    elif payload.online_outcome == "failed":
                        # Release reserved stock immediately for failed online payment
                        self.db.refresh(order, ["items"])
                        self._release_reserved_inventory_once(
                            order, user.id, f"Giải phóng tồn do thanh toán thất bại ({order_code})"
                        )

                created_orders.append(order)

            # Remove checked-out cart items
            for ci in cart_items:
                self.db.delete(ci)

            created_ids = [o.id for o in created_orders]
            self.db.add(
                CheckoutIdempotency(
                    user_id=user.id,
                    idempotency_key=payload.idempotency_key,
                    request_hash=request_hash,
                    order_ids_json=json.dumps(created_ids),
                )
            )
            self.repo.add_audit(
                actor_id=user.id,
                actor_role=user.role,
                action="checkout_created",
                entity_type="checkout_group",
                entity_id=checkout_group_id,
                detail_json=json.dumps({"order_ids": created_ids, "payment_method": payload.payment_method}),
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        full_orders = self.repo.get_orders_by_ids(created_ids)
        return [build_order_out(o) for o in full_orders]

    def list_customer_orders(self, user: User, status: str | None = None) -> list[OrderOut]:
        return [build_order_out(o) for o in self.repo.list_customer_orders(user.id, status)]

    def get_customer_order(self, user: User, order_id: int) -> OrderOut:
        o = self.repo.get_order_by_id(order_id)
        if not o or o.customer_id != user.id:
            raise ForbiddenError("Bạn không có quyền xem đơn hàng này.")
        return build_order_out(o)

    def refund_cancelled_order(self, order: Order, actor_id: int) -> None:
        order.payment_status = "refunded"
        order.payment_events.append(
            PaymentEvent(
                method=order.payment_method,
                event_type="refund_completed",
                amount=order.total_amount,
                status="refunded",
                note="Hoàn tiền mô phỏng do hủy đơn trước bàn giao",
                actor_id=actor_id,
            )
        )

    def cancel_order(self, user: User, order_id: int, payload: CancelOrderRequest) -> OrderOut:
        o = self.repo.get_order_by_id(order_id)
        if not o or o.customer_id != user.id:
            raise ForbiddenError("Bạn không có quyền hủy đơn hàng này.")
        if o.order_status == "cancelled":
            return build_order_out(o)  # Idempotent: already cancelled, never double release
        if o.order_status not in ("pending_payment", "placed", "confirmed", "packing") or o.inventory_consumed_at is not None:
            raise ConflictError("Đơn hàng đã bàn giao vận chuyển hoặc hoàn tất, không thể hủy.", code="CANNOT_CANCEL")

        o.order_status = "cancelled"
        o.cancelled_at = utc_now()
        o.cancel_reason = payload.reason.strip()
        o.cancelled_by = user.id
        self._release_reserved_inventory_once(o, user.id, f"Khách hủy đơn {o.order_code}: {o.cancel_reason}")

        if o.payment_status == "paid":
            self.refund_cancelled_order(o, user.id)

        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="order_cancelled_by_customer",
            entity_type="order",
            entity_id=o.id,
            detail_json=json.dumps({"reason": o.cancel_reason}, ensure_ascii=False),
        )
        self.db.commit()
        self.db.expire(o, ["payment_events", "shipment_events"])
        return build_order_out(o)

    def create_return_request(self, user: User, order_id: int, payload: CreateReturnRequest) -> ReturnRequestOut:
        o = self.repo.get_order_by_id(order_id)
        if not o or o.customer_id != user.id:
            raise ForbiddenError("Bạn không có quyền yêu cầu trả hàng cho đơn này.")
        if o.order_status != "delivered" or o.delivered_at is None:
            raise ConflictError("Chỉ có thể yêu cầu trả hàng sau khi đơn đã giao thành công.", code="INVALID_ORDER_STATE")
        if o.settlement_status == "settled":
            raise ConflictError("Đơn hàng đã được quyết toán, không thể mở yêu cầu trả hàng.", code="ALREADY_SETTLED")
        if (utc_now() - ensure_utc(o.delivered_at)) > timedelta(days=RETURN_WINDOW_DAYS):
            raise ConflictError("Đã quá thời hạn 7 ngày kể từ lúc giao hàng.", code="RETURN_WINDOW_EXPIRED")
        if o.return_request is not None:
            raise ConflictError("Đơn hàng này đã có yêu cầu trả hàng.", code="RETURN_EXISTS")

        for url in payload.evidence_images:
            evidence_path(user.id, url)
        rr = ReturnRequest(
            order_id=o.id,
            customer_id=user.id,
            reason=payload.reason.strip(),
            evidence_images_json=json.dumps(payload.evidence_images, ensure_ascii=False),
            status="requested",
            refund_amount=o.total_amount,
        )
        o.order_status = "return_requested"
        o.settlement_status = "blocked"
        self.db.add(rr)
        self.db.flush()
        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="return_requested",
            entity_type="return_request",
            entity_id=rr.id,
            detail_json=json.dumps({"order_id": o.id}, ensure_ascii=False),
        )
        self.db.commit()
        self.db.refresh(rr)
        return build_return_out(rr)

    def create_review(self, user: User, payload: CreateReviewRequest):
        item = self.db.get(OrderItem, payload.order_item_id)
        if not item:
            raise NotFoundError("Không tìm thấy dòng sản phẩm trong đơn hàng.")
        o = self.repo.get_order_by_id(item.order_id)
        if not o or o.customer_id != user.id:
            raise ForbiddenError("Bạn chỉ có thể đánh giá sản phẩm từ đơn hàng của mình.")
        if o.order_status != "delivered":
            raise ConflictError("Chỉ có thể đánh giá đơn hàng đã giao thành công và không hoàn trả.", code="CANNOT_REVIEW")
        if o.return_request and o.return_request.status != "rejected":
            raise ConflictError("Không thể đánh giá đơn hàng đang hoặc đã hoàn trả.", code="CANNOT_REVIEW")
        if item.review is not None:
            raise ConflictError("Bạn đã đánh giá sản phẩm này cho đơn hàng rồi.", code="REVIEW_EXISTS")

        rev = Review(
            order_item_id=item.id,
            order_id=o.id,
            product_id=item.product_id,
            customer_id=user.id,
            rating=payload.rating,
            comment=payload.comment.strip(),
        )
        self.db.add(rev)
        self.db.commit()
        self.db.refresh(rev)
        return rev

    # Seller fulfilment
    def list_seller_orders(self, user: User, status: str | None = None) -> list[OrderOut]:
        shop = self.cat_repo.get_shop_by_owner(user.id)
        if not shop:
            raise NotFoundError("Không tìm thấy gian hàng.")
        return [build_order_out(o) for o in self.repo.list_shop_orders(shop.id, status)]

    def seller_advance_order(self, user: User, order_id: int, action: str) -> OrderOut:
        shop = self.cat_repo.get_shop_by_owner(user.id)
        if not shop:
            raise NotFoundError("Không tìm thấy gian hàng.")
        o = self.repo.get_order_by_id(order_id)
        if not o or o.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền thao tác đơn hàng của gian hàng khác.")

        if action == "confirm":
            if o.order_status != "placed":
                raise ConflictError("Chỉ có thể xác nhận đơn đang ở trạng thái chờ xác nhận.", code="INVALID_TRANSITION")
            if o.payment_method == "online" and o.payment_status != "paid":
                raise ConflictError("Đơn trực tuyến chưa thanh toán thành công, không thể xác nhận.", code="UNPAID_ONLINE")
            o.order_status = "confirmed"
            self.db.add(
                ShipmentEvent(
                    order_id=o.id,
                    status="ready_to_ship",
                    description="Gian hàng đã xác nhận đơn hàng",
                    actor_id=user.id,
                )
            )
        elif action == "pack":
            if o.order_status != "confirmed":
                raise ConflictError("Cần xác nhận đơn trước khi chuẩn bị hàng.", code="INVALID_TRANSITION")
            o.order_status = "packing"
            self.db.add(
                ShipmentEvent(
                    order_id=o.id,
                    status="ready_to_ship",
                    description="Gian hàng đang đóng gói sản phẩm",
                    actor_id=user.id,
                )
            )
        elif action == "handover":
            if o.order_status != "packing":
                raise ConflictError("Cần đóng gói đơn trước khi bàn giao vận chuyển.", code="INVALID_TRANSITION")
            o.order_status = "handed_over"
            o.shipment_status = "in_transit"
            # Consume reserved inventory exactly once
            if o.inventory_consumed_at is None:
                for it in o.items:
                    self._debit_reserved_stock(it.variant_id, it.quantity, restock=False)
                    self.cat_repo.add_inventory_adjustment(
                        InventoryAdjustment(
                            variant_id=it.variant_id,
                            actor_id=user.id,
                            delta_available=0,
                            delta_reserved=-it.quantity,
                            reason=f"Bàn giao vận chuyển đơn {o.order_code}",
                            reference_type="handover",
                            reference_id=o.id,
                        )
                    )
                o.inventory_consumed_at = utc_now()
            self.db.add(
                ShipmentEvent(
                    order_id=o.id,
                    status="in_transit",
                    description="Gian hàng đã bàn giao kiện hàng cho đơn vị vận chuyển",
                    actor_id=user.id,
                )
            )
        else:
            raise ValidationAppError("Hành động không hợp lệ.")

        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action=f"seller_order_{action}",
            entity_type="order",
            entity_id=o.id,
        )
        self.db.commit()
        self.db.expire(o, ["payment_events", "shipment_events"])
        return build_order_out(o)

    def seller_respond_return(self, user: User, return_id: int, payload: SellerReturnResponseRequest) -> ReturnRequestOut:
        shop = self.cat_repo.get_shop_by_owner(user.id)
        if not shop:
            raise NotFoundError("Không tìm thấy gian hàng.")
        rr = self.db.get(ReturnRequest, return_id)
        if not rr or rr.order.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền phản hồi yêu cầu trả hàng này.")
        if rr.status not in ("requested", "seller_responded"):
            raise ConflictError("Yêu cầu trả hàng đã được xử lý xong.", code="RETURN_CLOSED")

        rr.seller_response = payload.response.strip()
        rr.seller_responded_at = utc_now()
        rr.status = "seller_responded"
        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="seller_return_responded",
            entity_type="return_request",
            entity_id=rr.id,
        )
        self.db.commit()
        self.db.refresh(rr)
        return build_return_out(rr)
