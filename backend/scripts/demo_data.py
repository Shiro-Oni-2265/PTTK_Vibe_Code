"""Fictional marketplace fixtures. Only called on a newly created demo database."""
import json
import random
from datetime import timedelta

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.core.time_utils import utc_now
from app.data.entities.catalog import Product, ProductImage, ProductVariant, Shop
from app.data.entities.commerce import (AuditLog, CartItem, Order, OrderItem, PaymentEvent, Review,
                                 Settlement, ShipmentEvent, SupportTicket)
from app.data.entities.user import Address, User
from app.business.dto.commerce import (ReturnProgressRequest, AdminReturnResolveRequest, AdminShipmentSimulateRequest,
                                  CancelOrderRequest, CartAddRequest, CheckoutRequest,
                                  CreateReturnRequest, SellerReturnResponseRequest)
from app.business.services.return_service import ReturnService
from app.business.services.checkout_service import CheckoutService
from app.business.services.payment_service import PaymentService
from app.business.services.admin_service import AdminService
from app.business.services.cart_service import CartService
from app.business.services.order_service import OrderService
from scripts.seed_data import PRODUCTS

# Each kit contains the default variants of two real catalog entries.
KITS = [
    ("Mây Studio", "may-studio", "Đà Nẵng", "Phối đồ đi học, đi làm và du lịch", [
        ("Dạo phố cuối tuần", 3, 7), ("Đà Lạt hai ngày", 0, 37), ("Đi học nhẹ tênh", 2, 8),
        ("Văn phòng tối giản", 4, 5), ("Mùa đông ấm áp", 1, 2), ("Chuyến đi ngắn", 6, 44),
        ("Phong cách năng động", 3, 41)]),
    ("Góc Làm Việc", "goc-lam-viec", "Hà Nội", "Phụ kiện đồng bộ cho góc làm việc", [
        ("Bàn làm việc không dây", 11, 12), ("Họp trực tuyến", 10, 17), ("Kết nối laptop", 16, 17),
        ("Sạc nhanh công tác", 13, 14), ("Âm nhạc di động", 9, 15), ("Góc học tập nhỏ", 19, 52),
        ("Trọn bộ di chuyển", 9, 13)]),
    ("Nhà Mộc", "nha-moc", "Cần Thơ", "Đồ gia dụng cho căn hộ nhỏ và đồ dùng học tập", [
        ("Cơm trưa văn phòng", 21, 18), ("Bữa sáng tại nhà", 20, 24), ("Giấc ngủ êm", 26, 22),
        ("Học kỳ mới", 48, 49), ("Ghi chú nhiều màu", 50, 48), ("Đọc sách buổi tối", 45, 19),
        ("Sắp xếp bàn học", 51, 52)]),
    ("Nắng Mai", "nang-mai", "TP. Hồ Chí Minh", "Chăm sóc cá nhân và vận động mỗi ngày", [
        ("Làm sạch cuối ngày", 30, 28), ("Dưỡng ẩm hai bước", 29, 33), ("Túi đồ mùa hè", 27, 31),
        ("Tập yoga tại nhà", 36, 39), ("Khởi động mỗi sáng", 40, 43), ("Chăm sóc tóc", 34, 35),
        ("Dã ngoại cuối tuần", 42, 38)]),
]
CITIES = [
    ("Hà Nội", "Cầu Giấy", "Dịch Vọng", "Trần Thái Tông"),
    ("TP. Hồ Chí Minh", "Quận 3", "Võ Thị Sáu", "Võ Văn Tần"),
    ("Đà Nẵng", "Hải Châu", "Thạch Thang", "Lê Duẩn"),
    ("Cần Thơ", "Ninh Kiều", "An Khánh", "Nguyễn Văn Cừ"),
    ("Hải Phòng", "Ngô Quyền", "Đằng Giang", "Lạch Tray"),
    ("Lâm Đồng", "Đà Lạt", "Phường 3", "Ba Tháng Tư"),
]
NOTES = [
    "Giao sớm hơn dự kiến một ngày.", "Shop trả lời câu hỏi của mình khá nhanh.",
    "Đóng gói chắc chắn, không bị móp khi nhận.", "Mình đặt làm quà, người nhận rất thích.",
    "Đã dùng một tuần, nhìn chung hài lòng.", "Mình mua lần thứ hai cho người nhà.",
    "Nhận đúng mẫu đã đặt.", "Có thể kiểm tra hàng trước khi nhận, khá yên tâm.",
]
COMMENTS = [
    "Màu thực tế gần giống ảnh.", "Mình thấy giá hợp lý so với chất lượng.",
    "Phần mô tả giúp mình chọn đúng loại.", "Hàng nguyên vẹn, không có vết xước.",
    "Đúng thứ mình đang cần.", "Mình sẽ quay lại khi cần mua thêm.",
]


def account(db, email, name, role, number, joined):
    password = "Customer@123" if role == "customer" else "Seller@123456"
    user = User(email=email + "@bangmarket.vn", full_name=name, role=role,
                phone=f"000000{number:04}", password_hash=hash_password(password), created_at=joined)
    db.add(user)
    db.flush()
    return user


def add_kits(db, admin, base, joined):
    for i, (name, slug, city, description, kits) in enumerate(KITS, 5):
        owner = account(db, f"seller{i}", ["Trần Mai Chi", "Lê Gia Minh", "Phan Thảo Vy", "Lý Minh Hà"][i-5],
                        "seller", i, joined)
        shop = Shop(owner_id=owner.id, name=name, city=city, slug=slug, description=description,
                    status="approved", approved_by=admin.id, approved_at=joined,
                    created_at=joined, logo_url=base[kits[0][1]].images[1].url,
                    banner_url="/static/catalog/banners/hero-main.jpg")
        db.add(shop)
        db.flush()
        for j, (title, first, second) in enumerate(kits):
            left, right = base[first], base[second]
            a, b = left.variants[0], right.variants[0]
            total = a.price + b.price
            price = (total * (88 + j) // 100000) * 1000
            pending = j == 6
            product = Product(shop_id=shop.id, category_id=left.category_id, slug=f"{slug}-combo-{j+1}",
                              name=f"Combo {title} – {name}",
                              brand=name, short_description=f"{left.name} và {right.name}.",
                              description=f"Bộ gồm 01 {left.name} ({a.name}) và 01 {right.name} ({b.name}). "
                                          "Hai món được đóng chung một kiện. Giá hiển thị áp dụng cho cả bộ.",
                              specs_json=json.dumps({"Món thứ nhất": left.name, "Món thứ hai": right.name,
                                                     "Quy cách": "Một bộ gồm hai món"}, ensure_ascii=False),
                              status="pending" if pending else "approved", is_featured=j < 2,
                              created_at=utc_now() if pending else joined)
            product.images = [ProductImage(url=p.images[0].url, alt_text=p.name, is_primary=k == 0, sort_order=k)
                              for k, p in enumerate([left, right])]
            product.variants = [ProductVariant(sku=f"KIT-{i}-{j}", name="Bộ hai món", attributes_json="{}",
                                               price=price, original_price=total, stock_available=12 + j,
                                               is_default=True)]
            db.add(product)
    db.flush()


def history(db, admin, customers, products, now, rng):
    # Finished sales precede the current stock snapshot.
    for index, product in enumerate(products):
        buyers = rng.sample(customers, 4 + index % 5)
        for j, buyer in enumerate(buyers):
            variant = rng.choice(product.variants)
            created = now - timedelta(days=rng.randint(12, 89), minutes=rng.randrange(1440))
            delivered = created + timedelta(days=2)
            code = f"BM-{created:%Y%m%d}-H{index:03}{j:02}"
            address = buyer.addresses[0]
            snapshot = {key: getattr(address, key) for key in
                        ("recipient_name", "phone", "province", "district", "ward", "street_address")}
            qty = 2 if rng.random() < 0.13 else 1
            total = variant.price * qty
            fee = total * 5 // 100
            cod = rng.random() < 0.65
            method = "cod" if cod else "online"
            paid = delivered if cod else created
            order = Order(order_code=code, customer_id=buyer.id, shop_id=product.shop_id,
                          checkout_group_id=code, order_status="delivered", payment_method=method,
                          payment_status="paid", shipment_status="delivered", settlement_status="settled",
                          subtotal=total, shipping_fee=0, platform_fee=fee, total_amount=total,
                          seller_payout_amount=total-fee, shipping_address_snapshot_json=json.dumps(snapshot, ensure_ascii=False),
                          inventory_consumed_at=created + timedelta(days=1), cod_collected_at=paid if cod else None,
                          delivered_at=delivered, created_at=created, updated_at=delivered + timedelta(days=8))
            item = OrderItem(product_id=product.id, variant_id=variant.id, product_name_snapshot=product.name,
                             variant_name_snapshot=variant.name, sku_snapshot=variant.sku,
                             image_url_snapshot=product.images[0].url, unit_price_snapshot=variant.price,
                             quantity=qty, line_total=total)
            order.items = [item]
            order.payment_events = [PaymentEvent(method=method, event_type="cod_collected" if cod else "online_paid",
                                                  amount=total, status="paid", actor_id=admin.id if cod else buyer.id,
                                                  note="Đã nhận đủ tiền hàng", created_at=paid)]
            order.shipment_events = [
                ShipmentEvent(status="in_transit", description="Đã bàn giao kiện hàng", actor_id=product.shop.owner_id,
                              created_at=order.inventory_consumed_at),
                ShipmentEvent(status="delivered", description="Người mua đã nhận hàng", actor_id=admin.id, created_at=delivered)]
            order.settlement = Settlement(shop_id=product.shop_id, gross_amount=total, platform_fee=fee,
                                          net_payout_amount=total-fee, status="settled", settled_by=admin.id,
                                          note="Đối soát theo tuần", settled_at=order.updated_at)
            db.add(order)
            db.flush()
            if j != len(buyers)-1:
                rating = rng.choice([3, 4, 4, 5, 5, 5, 5, 5, 5])
                comment = (NOTES[(index + j) % len(NOTES)] + " " + COMMENTS[(index * 3 + j) % len(COMMENTS)]
                           if rating > 3 else "Hàng đúng mô tả nhưng giao chậm hai ngày, mong shop cải thiện.")
                db.add(Review(order_item_id=item.id, order_id=order.id, product_id=product.id,
                              customer_id=buyer.id, rating=rating, comment=comment,
                              created_at=delivered + timedelta(hours=12 + j)))


def active_orders(db, admin, buyer, other, base):
    returns = ReturnService(db)
    checkout = CheckoutService(db)
    payments = PaymentService(db)
    orders, cart, staff = OrderService(db), CartService(db), AdminService(db)
    scenarios = [
        (11, "requested"), (3, "responded"), (18, "refunded"), (28, "rejected"),
        (14, "failed"), (7, "cancelled"), (48, "uncollected"), (21, "delivered"),
        (12, "shipping"), (11, "packing"), (10, "confirmed"), (9, "placed"),
        (39, "placed"), (4, "packing"), (22, "shipping"), (27, "confirmed"),
    ]
    for index, (pid, state) in enumerate(scenarios):
        user = buyer if index < 12 else other
        p = base[pid]
        seller = db.get(User, p.shop.owner_id)
        variant = max(p.variants, key=lambda v: v.stock_available)
        cart.add_item(user, CartAddRequest(variant_id=variant.id, quantity=1))
        order = checkout.checkout(user, CheckoutRequest(address_id=user.addresses[0].id, payment_method="cod",
                                idempotency_key=f"scenario-{index}", note="Gọi trước khi giao giúp mình."))[0]
        if state == "cancelled":
            orders.cancel_order(user, order.id, CancelOrderRequest(reason="Mình cần đổi kích cỡ."))
            continue
        steps = {"placed": 0, "confirmed": 1, "packing": 2}.get(state, 3)
        for action in ["confirm", "pack", "handover"][:steps]:
            orders.seller_advance_order(seller, order.id, action)
        if steps < 3 or state == "shipping":
            continue
        staff.simulate_shipment(admin, order.id, AdminShipmentSimulateRequest(
            outcome="delivery_failed" if state == "failed" else "delivered"))
        if state in ("failed", "uncollected"):
            continue
        payments.collect_cod(admin, order.id)
        if state == "delivered":
            continue
        reason = ["Bàn phím bị kẹt một phím khi gõ.", "Shop giao nhầm màu áo đã chọn.",
                  "Bình không đúng dung tích đã đặt.", "Hộp bên ngoài bị móp khi giao."][index]
        rr = returns.create_return_request(user, order.id, CreateReturnRequest(reason=reason))
        if state == "requested":
            continue
        returns.seller_respond_return(seller, rr.id, SellerReturnResponseRequest(
            response="Shop đã tiếp nhận và gửi thông tin kiểm tra cho bộ phận hỗ trợ."))
        if state == "refunded":
            returns.progress_return(seller, rr.id, ReturnProgressRequest(
                action="authorize", note="Gửi bưu kiện về 28 Lê Lợi, Quận 1, TP. Hồ Chí Minh."))
            returns.progress_return(user, rr.id, ReturnProgressRequest(action="ship", note="BM-TRA-001"))
            returns.progress_return(seller, rr.id, ReturnProgressRequest(action="receive"))
        if state in ("refunded", "rejected"):
            returns.resolve_return(admin, rr.id, AdminReturnResolveRequest(
                action="approve_refund" if state == "refunded" else "reject", item_condition="good",
                inspection_note="Đã nhận lại hàng và hoàn tiền." if state == "refunded" else "Sản phẩm nguyên vẹn, khách đồng ý giữ lại."))


def populate(db):
    if settings.app_env != "test" or db.scalar(select(AuditLog.id).filter_by(action="demo_ready")):
        raise RuntimeError("Only use with a new demo database")
    now = utc_now()
    joined = now - timedelta(days=105)
    rng = random.Random(342)
    admin = db.scalar(select(User).filter_by(role="admin"))
    buyer, other = db.scalars(select(User).filter_by(role="customer").order_by(User.id)).all()
    base = [db.scalar(select(Product).filter_by(slug=p["slug"])) for p in PRODUCTS]
    for record in [*db.scalars(select(User)), *db.scalars(select(Shop)), *base]:
        record.created_at = joined
        if isinstance(record, Shop) and record.status == "approved":
            record.approved_at = joined
    # Correct snapshots and reserve open orders inherited from the small development seed.
    for order in db.scalars(select(Order)):
        addr = order.customer.addresses[0]
        order.shipping_address_snapshot_json = json.dumps({k: getattr(addr, k) for k in
            ("recipient_name", "phone", "province", "district", "ward", "street_address")}, ensure_ascii=False)
        order.order_code = f"BM-{order.created_at:%Y%m%d}-{order.order_code.split('-')[-1]}"
        if order.order_status in ("placed", "pending_payment"):
            for item in order.items:
                v = db.get(ProductVariant, item.variant_id)
                v.stock_available -= item.quantity
                v.stock_reserved += item.quantity
        if order.payment_method == "cod" and order.payment_status == "paid":
            event = order.payment_events[0]
            event.event_type, event.created_at, event.actor_id = "cod_collected", order.cod_collected_at, admin.id
        if order.delivered_at:
            for item in order.items:
                if item.review and item.review.created_at > now.replace(tzinfo=None):
                    item.review.created_at = order.delivered_at
        if order.payment_status == "unknown":
            ticket = db.scalar(select(SupportTicket))
            ticket.order_id = order.id
            ticket.message = f"Đơn {order.order_code} đang chờ đối soát. Nhờ sàn kiểm tra giao dịch giúp mình."
    add_kits(db, admin, base, joined)
    customers = []
    for i in range(38):
        name = ["Phạm", "Hoàng", "Trần", "Võ", "Ngô", "Bùi"][i//7] + " " + [
            "Thanh Tâm", "Anh Tuấn", "Hồng Nhung", "Gia Hân", "Đức Minh", "Khánh Linh", "Quốc Việt"][i%7]
        user = account(db, f"khach{i+3}", name, "customer", 100+i, joined)
        city, district, ward, street = CITIES[i % len(CITIES)]
        user.addresses.append(Address(recipient_name=name, phone=user.phone, province=city, district=district,
                                      ward=ward, street_address=f"{10+i} {street}", is_default=True, created_at=joined))
        customers.append(user)
    db.flush()
    history(db, admin, customers, db.scalars(select(Product).filter_by(status="approved").order_by(Product.id)).all(), now, rng)
    db.commit()
    active_orders(db, admin, buyer, other, base)
    for i, (subject, message, status, reply) in enumerate([
        ("Xin hóa đơn mua hàng", "Mình cần bản sao hóa đơn cho đơn hàng gần đây.", "in_progress", "Sàn đang liên hệ với gian hàng."),
        ("Đổi địa chỉ nhận hàng", "Mình chuyển văn phòng, cập nhật địa chỉ ở đâu?", "resolved", "Bạn vào Tài khoản, chọn Sổ địa chỉ để cập nhật."),
        ("Kiểm tra tình trạng vận chuyển", "Đơn đã bàn giao nhưng chưa có lịch giao, nhờ shop kiểm tra.", "open", None),
        ("Thời gian nhận tiền hoàn", "Mình cần chờ bao lâu sau khi shop nhận lại hàng?", "open", None),
    ]):
        db.add(SupportTicket(user_id=[buyer, other][i%2].id, category="order", subject=subject, message=message,
                             status=status, admin_reply=reply, resolved_by=admin.id if status=="resolved" else None))
    for p in [base[25], base[50]]:
        for v in p.variants:
            v.stock_available = 0
    for v in base[17].variants:
        v.stock_available = int(v.id == base[17].variants[0].id)
    for user, ids in [(buyer, [9, 0, 18]), (other, [17, 25, 27])]:
        for pid in ids:
            v = max(base[pid].variants, key=lambda v: v.stock_available)
            db.add(CartItem(user_id=user.id, variant_id=v.id, quantity=1, selected=pid!=25,
                            added_price=v.price-10000 if pid==27 else v.price))
    db.add(AuditLog(action="demo_ready", entity_type="system", entity_id="demo"))
    db.commit()
