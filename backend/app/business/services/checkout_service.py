import json
import uuid

from collections import defaultdict
from sqlalchemy.orm import Session

from app.business.dto.commerce import CheckoutRequest, OrderOut
from app.business.services.cart_service import CartService
from app.business.services.inventory_service import InventoryService
from app.business.services.order_service import build_order_out
from app.core.config import settings
from app.core.exceptions import ConflictError, ValidationAppError
from app.core.time_utils import utc_now
from app.data.database import begin_write
from app.data.entities.catalog import InventoryAdjustment
from app.data.entities.commerce import (
    CartItem,
    CheckoutIdempotency,
    Order,
    OrderItem,
    PaymentEvent,
    ShipmentEvent,
)
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository
from app.data.repositories.user_repo import UserRepository


PLATFORM_FEE_BPS = 500  # 5%

class CheckoutService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.cat_repo = CatalogRepository(db)
        self.user_repo = UserRepository(db)
        self.inventory = InventoryService(db)

    def checkout(self, user: User, payload: CheckoutRequest) -> list[OrderOut]:
        if settings.production and (payload.payment_method != "cod" or payload.online_outcome is not None):
            raise ValidationAppError("Chỉ hỗ trợ thanh toán khi nhận hàng.", code="COD_ONLY")
        # 1. Check idempotency first
        existing_idem = self.repo.get_idempotency(user.id, payload.idempotency_key)
        if existing_idem:
            order_ids = json.loads(existing_idem.order_ids_json)
            orders = self.repo.get_orders_by_ids(order_ids)
            return [build_order_out(o) for o in orders]

        if payload.payment_method == "online" and payload.online_outcome not in ("paid", "failed", "unknown"):
            raise ValidationAppError(
                "Vui lòng chọn kết quả thanh toán trực tuyến mô phỏng.",
                field_errors={"online_outcome": "Chọn Paid, Failed hoặc Unknown."},
            )

        # Acquire SQLite write lock up-front for atomic concurrency safety
        begin_write(self.db, restart=True)

        try:
            # Re-check idempotency inside the write lock
            existing_idem = self.repo.get_idempotency(user.id, payload.idempotency_key)
            if existing_idem:
                self.db.rollback()
                order_ids = json.loads(existing_idem.order_ids_json)
                return [build_order_out(o) for o in self.repo.get_orders_by_ids(order_ids)]

            # 2. Validate address ownership
            addr = self.user_repo.get_address(payload.address_id, user.id)
            if not addr:
                raise ValidationAppError(
                    "Địa chỉ giao hàng không hợp lệ.",
                    field_errors={"address_id": "Vui lòng chọn địa chỉ giao hàng hợp lệ."},
                )

            if payload.buy is not None:
                cart_items = CartService(self.db).direct_items(user, payload.buy)
            else:
                cart_items = [ci for ci in self.repo.list_cart_items(user.id) if ci.selected]
            if not cart_items:
                raise ValidationAppError("Giỏ hàng chưa có sản phẩm nào được chọn để thanh toán.")

            if settings.production or payload.buy is not None or payload.expected_items is not None:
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
                if p.status != "approved" or p.is_archived or not v.is_active:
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
                reserved = self.cat_repo.reserve(ci.variant_id, ci.quantity)
                if not reserved:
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
                self.repo.add(order)
                self.db.flush()

                for ci in shop_items:
                    v = ci.variant
                    p = v.product
                    primary_img = next((img.url for img in p.images if img.is_primary), None)
                    thumb = primary_img or (p.images[0].url if p.images else None)
                    self.repo.add(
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
                    self.repo.add(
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
                    self.repo.add(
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
                    self.repo.add(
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
                        self.repo.add(
                            ShipmentEvent(
                                order_id=order.id,
                                status="ready_to_ship",
                                description="Đã thanh toán trực tuyến, chờ gian hàng xác nhận",
                                actor_id=user.id,
                            )
                        )
                    elif payload.online_outcome == "failed":
                        # Release reserved stock immediately for failed online payment
                        self.repo.refresh(order, ["items"])
                        self.inventory.release_reserved_once(
                            order, user.id, f"Giải phóng tồn do thanh toán thất bại ({order_code})"
                        )

                created_orders.append(order)

            failed = payload.payment_method == "online" and payload.online_outcome == "failed"
            if payload.buy is None and not failed:
                for ci in cart_items:
                    self.repo.delete_cart_item(ci)

            created_ids = [o.id for o in created_orders]
            self.repo.add(
                CheckoutIdempotency(
                    user_id=user.id,
                    idempotency_key=payload.idempotency_key,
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
