"""Idempotent database seed for Băng Market: accounts, 6 root categories + subcategories, 4+1 shops, 58 products across 10 types, vouchers, orders, payments, shipments, and support threads."""
import json
import sys
import uuid
from datetime import timedelta
from pathlib import Path
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from app.business.domain.products import build_product_domain  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.core.time_utils import utc_now  # noqa: E402
from app.data.database import Base, SessionLocal, engine  # noqa: E402
from app.data.entities.catalog import Category, Product, ProductImage, ProductVariant, Shop  # noqa: E402
from app.data.entities.commerce import (  # noqa: E402
    AuditLog,
    CheckoutGroup,
    Order,
    OrderItem,
    PaymentAttemptRecord,
    PaymentEvent,
    PaymentRecord,
    Review,
    Settlement,
    ShipmentEvent,
    ShipmentRecord,
    SupportMessage,
    SupportTicket,
    Voucher,
)
from app.data.entities.user import Address, User  # noqa: E402
from scripts.seed_data import CATEGORIES, PRODUCTS, SHOPS, SUBCATEGORIES, VOUCHERS  # noqa: E402


def _address_snapshot(addr: Address) -> str:
    return json.dumps(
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


def seed():
    from app.core.config import settings

    if settings.production:
        raise RuntimeError("Demo seed is disabled in production")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.scalar(select(AuditLog.id).filter_by(action="production_initialized").limit(1)):
            raise RuntimeError("Cannot seed a production database")

        now = utc_now()

        # 1. Users (Admin, Customers across New/Regular/VIP tiers, Sellers)
        def get_or_create_user(email: str, password: str, full_name: str, role: str, phone: str) -> User:
            u = db.scalar(select(User).where(User.email == email))
            if u:
                return u
            u = User(
                email=email,
                password_hash=hash_password(password),
                full_name=full_name,
                phone=phone,
                role=role,
                is_active=True,
            )
            db.add(u)
            db.flush()
            return u

        def ensure_address(
            user: User,
            *,
            recipient: str,
            phone: str,
            province: str,
            district: str,
            ward: str,
            street: str,
            is_default: bool = True,
        ) -> None:
            if db.scalar(select(Address).where(Address.user_id == user.id)):
                return
            db.add(
                Address(
                    user_id=user.id,
                    recipient_name=recipient,
                    phone=phone,
                    province=province,
                    district=district,
                    ward=ward,
                    street_address=street,
                    is_default=is_default,
                )
            )

        admin = get_or_create_user("admin@bangmarket.vn", "Admin@123456", "Quản trị viên Băng Market", "admin", "0900000001")
        cust1 = get_or_create_user("khach1@bangmarket.vn", "Customer@123", "Nguyễn Lan Anh", "customer", "0912345678")
        cust2 = get_or_create_user("khach2@bangmarket.vn", "Customer@123", "Trần Quốc Bảo", "customer", "0987654321")
        cust_vip = get_or_create_user("vip@bangmarket.vn", "Customer@123", "Phạm Minh Châu", "customer", "0918889999")
        cust_reg = get_or_create_user("regular@bangmarket.vn", "Customer@123", "Hoàng Gia Huy", "customer", "0917778888")
        cust_new = get_or_create_user("newcust@bangmarket.vn", "Customer@123", "Lê Thảo My", "customer", "0916667777")
        pending_seller = get_or_create_user("seller.pending@bangmarket.vn", "Seller@123456", "Đỗ Hải Đăng", "seller", "0905556677")

        if not db.scalar(select(Address).where(Address.user_id == cust1.id)):
            db.add_all([
                Address(
                    user_id=cust1.id,
                    recipient_name="Nguyễn Lan Anh",
                    phone="0912345678",
                    province="TP. Hồ Chí Minh",
                    district="Quận 1",
                    ward="Phường Bến Nghé",
                    street_address="45 Lê Lợi, Tòa nhà Băng Xanh",
                    is_default=True,
                ),
                Address(
                    user_id=cust1.id,
                    recipient_name="Nguyễn Lan Anh (Nhà riêng)",
                    phone="0912345678",
                    province="TP. Hồ Chí Minh",
                    district="TP. Thủ Đức",
                    ward="Phường Thảo Điền",
                    street_address="18 Xuân Thủy",
                    is_default=False,
                ),
            ])
        ensure_address(
            cust2,
            recipient="Trần Quốc Bảo",
            phone="0987654321",
            province="Hà Nội",
            district="Quận Cầu Giấy",
            ward="Phường Dịch Vọng",
            street="102 Xuân Thủy",
        )
        ensure_address(
            cust_vip,
            recipient="Phạm Minh Châu",
            phone="0918889999",
            province="TP. Hồ Chí Minh",
            district="Quận 3",
            ward="Phường Võ Thị Sáu",
            street="88 Nguyễn Thị Minh Khai",
        )
        ensure_address(
            cust_reg,
            recipient="Hoàng Gia Huy",
            phone="0917778888",
            province="Hà Nội",
            district="Quận Hoàn Kiếm",
            ward="Phường Tràng Tiền",
            street="24 Hai Bà Trưng",
        )
        ensure_address(
            cust_new,
            recipient="Lê Thảo My",
            phone="0916667777",
            province="Đà Nẵng",
            district="Quận Hải Châu",
            ward="Phường Thạch Thang",
            street="56 Bạch Đằng",
        )
        db.flush()

        # 2. Root Categories (6) + Subcategories
        cat_map: dict[str, Category] = {}
        for c in CATEGORIES:
            existing = db.scalar(select(Category).where(Category.slug == c["slug"]))
            if not existing:
                existing = Category(
                    slug=c["slug"],
                    name=c["name"],
                    description=c["description"],
                    icon_name=c["icon_name"],
                    sort_order=c["sort_order"],
                    is_active=True,
                )
                db.add(existing)
                db.flush()
            cat_map[c["slug"]] = existing

        for sub in SUBCATEGORIES:
            existing = db.scalar(select(Category).where(Category.slug == sub["slug"]))
            if not existing:
                existing = Category(
                    parent_id=cat_map[sub["parent"]].id,
                    slug=sub["slug"],
                    name=sub["name"],
                    description=sub["description"],
                    icon_name=sub["icon_name"],
                    default_product_type=sub["default_product_type"],
                    sort_order=sub["sort_order"],
                    is_active=True,
                )
                db.add(existing)
                db.flush()
            cat_map[sub["slug"]] = existing

        # 3. Shops (4 approved + 1 pending)
        shop_map: dict[str, Shop] = {}
        for s in SHOPS:
            owner = get_or_create_user(s["email"], "Seller@123456", s["full_name"], "seller", s["phone"])
            existing = db.scalar(select(Shop).where(Shop.slug == s["slug"]))
            if not existing:
                existing = Shop(
                    owner_id=owner.id,
                    slug=s["slug"],
                    name=s["name"],
                    description=s["description"],
                    logo_url=f"/static/catalog/shops/{s['slug']}.jpg",
                    banner_url="/static/catalog/banners/hero-main.jpg",
                    city=s["city"],
                    status=s["status"],
                    approved_by=admin.id,
                    approved_at=now - timedelta(days=30),
                )
                db.add(existing)
                db.flush()
            shop_map[s["slug"]] = existing

        if not db.scalar(select(Shop).where(Shop.owner_id == pending_seller.id)):
            db.add(
                Shop(
                    owner_id=pending_seller.id,
                    slug="goc-nho-handmade",
                    name="Góc Nhỏ Handmade",
                    description="Đồ thủ công gốm sứ và quà tặng thiết kế thủ công tại Đà Lạt.",
                    logo_url="/static/catalog/shops/to-am-xanh-home.jpg",
                    banner_url="/static/catalog/banners/hero-side-1.jpg",
                    city="Lâm Đồng",
                    status="pending",
                )
            )
            db.flush()

        # 3b. Active Shop Vouchers
        for v_cfg in VOUCHERS:
            shop_rec = shop_map[v_cfg["shop"]]
            existing_v = db.scalar(
                select(Voucher).where(Voucher.shop_id == shop_rec.id, Voucher.code == v_cfg["code"])
            )
            if not existing_v:
                db.add(
                    Voucher(
                        shop_id=shop_rec.id,
                        code=v_cfg["code"],
                        title=v_cfg["title"],
                        discount_type=v_cfg["discount_type"],
                        discount_value=v_cfg["discount_value"],
                        min_order_amount=v_cfg["min_order_amount"],
                        max_discount_amount=v_cfg["max_discount_amount"],
                        usage_limit_total=v_cfg["usage_limit_total"],
                        used_count=0,
                        usage_limit_per_user=v_cfg["usage_limit_per_user"],
                        starts_at=now - timedelta(days=5),
                        ends_at=now + timedelta(days=v_cfg["days_valid"]),
                        is_active=True,
                    )
                )
        db.flush()

        # 4. Products (58 approved products across all 10 product_type classes)
        prod_map: dict[str, Product] = {}
        for p in PRODUCTS:
            ptype = p.get("product_type", "general")
            dom = build_product_domain(
                product_type=ptype,
                slug=p["slug"],
                name=p["name"],
                brand=p["brand"],
                status="approved",
                specs=p["specs"],
                variants=[
                    {
                        "sku": v["sku"],
                        "name": v["name"],
                        "attributes": v["attrs"],
                        "price": v["price"],
                        "is_active": True,
                        "is_default": bool(v.get("default", idx == 0 and len(p["variants"]) == 1)),
                    }
                    for idx, v in enumerate(p["variants"])
                ],
            )
            normalized_specs = dom.validate_and_normalize_specs()
            cat_key = p.get("subcategory") or p["category"]
            existing = db.scalar(select(Product).where(Product.slug == p["slug"]))
            if existing:
                existing.product_type = ptype
                existing.category_id = cat_map[cat_key].id
                existing.specs_json = json.dumps(normalized_specs, ensure_ascii=False)
                prod_map[p["slug"]] = existing
                continue
            prod = Product(
                shop_id=shop_map[p["shop"]].id,
                category_id=cat_map[cat_key].id,
                product_type=ptype,
                slug=p["slug"],
                name=p["name"],
                brand=p["brand"],
                short_description=p["short_desc"],
                description=p["desc"],
                specs_json=json.dumps(normalized_specs, ensure_ascii=False),
                status="approved",
                approved_at=now - timedelta(days=20),
                is_featured=bool(p["featured"]),
                is_archived=False,
            )
            db.add(prod)
            db.flush()

            img_base = p.get("image_slug") or p["slug"]
            for img_idx in (1, 2):
                db.add(
                    ProductImage(
                        product_id=prod.id,
                        url=f"/static/catalog/products/{img_base}-{img_idx}.jpg",
                        alt_text=f"{p['name']} - ảnh {img_idx}",
                        sort_order=img_idx - 1,
                        is_primary=(img_idx == 1),
                    )
                )

            for v_idx, v in enumerate(p["variants"]):
                db.add(
                    ProductVariant(
                        product_id=prod.id,
                        sku=v["sku"],
                        name=v["name"],
                        attributes_json=json.dumps(v["attrs"], ensure_ascii=False),
                        price=v["price"],
                        original_price=v.get("orig"),
                        stock_available=v["stock"],
                        stock_reserved=0,
                        is_active=True,
                        is_default=bool(v.get("default", v_idx == 0)),
                    )
                )
            db.flush()
            prod_map[p["slug"]] = prod

        # 5. Historical Orders, CheckoutGroups, Payments, Shipments, Reviews, Settlements
        def create_hist_order(
            code: str,
            customer: User,
            prod_slug: str,
            qty: int,
            *,
            days_ago: int,
            order_status: str,
            payment_method: str,
            payment_status: str,
            shipment_status: str,
            settlement_status: str,
            cod_collected: bool = False,
            settled: bool = False,
            customer_tier: str = "regular",
            review_rating: int | None = None,
            review_comment: str = "",
        ):
            if db.scalar(select(Order).where(Order.order_code == code)):
                return
            prod = prod_map[prod_slug]
            var = db.scalar(select(ProductVariant).where(ProductVariant.product_id == prod.id))
            addr = db.scalar(select(Address).where(Address.user_id == customer.id).order_by(Address.is_default.desc()))
            subtotal = var.price * qty
            fee = (subtotal * 500) // 10000
            created_ts = now - timedelta(days=days_ago)
            delivered_ts = (now - timedelta(days=max(0, days_ago - 2))) if order_status == "delivered" else None
            group_id = uuid.uuid4().hex
            img_url = (prod.images[0].url if prod.images else f"/static/catalog/products/{prod.slug}-1.jpg")

            db.add(
                CheckoutGroup(
                    id=group_id,
                    customer_id=customer.id,
                    customer_tier_snapshot=customer_tier,
                    payment_method=payment_method,
                    total_subtotal=subtotal,
                    total_voucher_discount=0,
                    total_shipping_fee=0,
                    total_vip_shipping_discount=0,
                    total_payable=subtotal,
                    created_at=created_ts,
                )
            )

            o = Order(
                order_code=code,
                customer_id=customer.id,
                shop_id=prod.shop_id,
                checkout_group_id=group_id,
                order_status=order_status,
                payment_method=payment_method,
                payment_status=payment_status,
                shipment_status=shipment_status,
                settlement_status=settlement_status,
                subtotal=subtotal,
                voucher_discount=0,
                base_shipping_fee=0,
                vip_shipping_discount=0,
                shipping_fee=0,
                platform_fee=fee,
                total_amount=subtotal,
                seller_payout_amount=subtotal - fee,
                customer_tier_snapshot=customer_tier,
                source_type="cart",
                shipping_address_snapshot_json=_address_snapshot(addr),
                inventory_consumed_at=created_ts if order_status in ("handed_over", "delivered") else None,
                cod_collected_at=delivered_ts if cod_collected else None,
                delivered_at=delivered_ts,
                created_at=created_ts,
                updated_at=created_ts,
            )
            db.add(o)
            db.flush()

            oi = OrderItem(
                order_id=o.id,
                product_id=prod.id,
                variant_id=var.id,
                product_name_snapshot=prod.name,
                variant_name_snapshot=var.name,
                sku_snapshot=var.sku,
                image_url_snapshot=img_url,
                unit_price_snapshot=var.price,
                quantity=qty,
                line_total=subtotal,
                allocated_voucher_discount=0,
                net_line_total=subtotal,
            )
            db.add(oi)
            db.flush()

            paid_at = (delivered_ts if cod_collected else created_ts) if payment_status == "paid" else None
            pay_rec = PaymentRecord(
                order_id=o.id,
                method=payment_method,
                status=payment_status,
                amount=subtotal,
                paid_at=paid_at,
                cod_collected_at=delivered_ts if cod_collected else None,
                created_at=created_ts,
            )
            db.add(pay_rec)
            db.flush()

            if payment_method == "online":
                db.add(
                    PaymentAttemptRecord(
                        payment_id=pay_rec.id,
                        order_id=o.id,
                        attempt_number=1,
                        outcome=payment_status if payment_status in ("paid", "failed", "unknown") else "paid",
                        amount=subtotal,
                        actor_id=customer.id,
                        note="Giao dịch trực tuyến khởi tạo mẫu",
                        created_at=created_ts,
                    )
                )

            ship_rec = ShipmentRecord(
                order_id=o.id,
                tracking_code=f"BMX-{code[-6:]}" if shipment_status in ("in_transit", "delivered") else None,
                carrier="Băng Express",
                status=shipment_status,
                delivery_attempts=1 if shipment_status == "delivered" else 0,
                handover_at=created_ts + timedelta(hours=12) if shipment_status in ("in_transit", "delivered") else None,
                delivered_at=delivered_ts,
                created_at=created_ts,
            )
            db.add(ship_rec)
            db.flush()

            db.add(
                PaymentEvent(
                    order_id=o.id,
                    method=payment_method,
                    event_type=(
                        "cod_collected"
                        if (payment_method == "cod" and payment_status == "paid")
                        else ("online_paid" if payment_status == "paid" else ("online_unknown" if payment_status == "unknown" else "init"))
                    ),
                    amount=subtotal,
                    status=payment_status,
                    note="Dữ liệu đơn hàng lịch sử demo",
                    actor_id=admin.id if cod_collected else customer.id,
                    created_at=paid_at or created_ts,
                )
            )
            db.add(
                ShipmentEvent(
                    order_id=o.id,
                    shipment_id=ship_rec.id,
                    status=shipment_status,
                    description="Cập nhật trạng thái vận chuyển",
                    tracking_code=ship_rec.tracking_code,
                    actor_id=admin.id,
                    created_at=delivered_ts or created_ts,
                )
            )

            if settled:
                db.add(
                    Settlement(
                        order_id=o.id,
                        shop_id=prod.shop_id,
                        gross_amount=subtotal,
                        platform_fee=fee,
                        net_payout_amount=subtotal - fee,
                        status="settled",
                        settled_by=admin.id,
                        note="Quyết toán định kỳ đợt trước",
                        settled_at=now - timedelta(days=3),
                    )
                )

            if review_rating is not None and order_status == "delivered":
                db.add(
                    Review(
                        order_item_id=oi.id,
                        order_id=o.id,
                        product_id=prod.id,
                        customer_id=customer.id,
                        rating=review_rating,
                        comment=review_comment,
                        created_at=(delivered_ts or now) + timedelta(hours=6),
                    )
                )

        # Eligible for Admin payout right away (>10 days old, delivered, paid, no return)
        create_hist_order(
            "BM-20261125-PAY001", cust1, "ao-khoac-gio-2-lop-da-lat-arctic", 1,
            days_ago=14, order_status="delivered", payment_method="online", payment_status="paid",
            shipment_status="delivered", settlement_status="eligible",
            review_rating=5, review_comment="Áo nhẹ, chắn gió tốt, mặc đi Đà Lạt buổi tối rất ấm và vừa vặn."
        )
        create_hist_order(
            "BM-20261126-PAY002", cust2, "tai-nghe-bluetooth-chong-on-anc-icepod", 1,
            days_ago=13, order_status="delivered", payment_method="cod", payment_status="paid",
            shipment_status="delivered", settlement_status="eligible", cod_collected=True,
            review_rating=5, review_comment="Chống ồn ổn trong tầm giá, pin trâu, đóng gói cẩn thận."
        )
        # Already settled historical orders (including VIP & Regular tier exemplars)
        create_hist_order(
            "BM-20261118-SET001", cust1, "binh-giu-nhiet-inox-304-600ml-giu-lanh-24h", 2,
            days_ago=21, order_status="delivered", payment_method="online", payment_status="paid",
            shipment_status="delivered", settlement_status="settled", settled=True,
            review_rating=5, review_comment="Giữ đá từ sáng tới tối không tan, màu xanh băng rất đẹp."
        )
        create_hist_order(
            "BM-20261120-VIP001", cust_vip, "laptop-ultrabook-bangbook-14-pro", 1,
            days_ago=18, order_status="delivered", payment_method="online", payment_status="paid",
            shipment_status="delivered", settlement_status="settled", settled=True, customer_tier="vip",
            review_rating=5, review_comment="Máy nhẹ, màn hình 2.5K sắc nét, pin dùng cả ngày làm việc."
        )
        create_hist_order(
            "BM-20261122-REG001", cust_reg, "ao-thun-cotton-compact-co-tron", 1,
            days_ago=15, order_status="delivered", payment_method="online", payment_status="paid",
            shipment_status="delivered", settlement_status="settled", settled=True, customer_tier="regular",
            review_rating=4, review_comment="Vải cotton dày dặn, thoáng mát."
        )
        # Recent delivered orders (within 7-day window -> ready for return/review demo, blocked for payout)
        create_hist_order(
            "BM-20261208-REC001", cust1, "ban-phim-co-khong-day-75-phan-tram-hotswap", 1,
            days_ago=3, order_status="delivered", payment_method="online", payment_status="paid",
            shipment_status="delivered", settlement_status="pending_window",
            review_rating=4, review_comment="Gõ êm, kết nối 3 thiết bị mượt, giao hàng nhanh."
        )
        create_hist_order(
            "BM-20261209-REC002", cust2, "kem-chong-nang-kiem-dau-spf50-pa-sunshield", 1,
            days_ago=2, order_status="delivered", payment_method="cod", payment_status="paid",
            shipment_status="delivered", settlement_status="pending_window", cod_collected=True,
            review_rating=5, review_comment="Thấm nhanh không bết rít, kiềm dầu tốt suốt buổi sáng."
        )
        # Online UNKNOWN payment order -> ready for Admin reconciliation demo
        create_hist_order(
            "BM-20261210-UNK001", cust1, "tui-deo-cheo-da-pu-toi-gian-hang-ngay", 1,
            days_ago=1, order_status="pending_payment", payment_method="online", payment_status="unknown",
            shipment_status="not_created", settlement_status="not_eligible",
        )
        # Placed COD order -> ready for Seller fulfilment demo
        create_hist_order(
            "BM-20261210-COD001", cust2, "tham-tap-yoga-tpe-2-lop-chong-truot-6mm", 1,
            days_ago=1, order_status="placed", payment_method="cod", payment_status="unpaid",
            shipment_status="ready_to_ship", settlement_status="not_eligible",
        )

        # Support ticket + SupportMessage thread
        if not db.scalar(select(SupportTicket)):
            unk_order = db.scalar(select(Order).where(Order.order_code == "BM-20261210-UNK001"))
            t1 = SupportTicket(
                user_id=cust1.id,
                order_id=unk_order.id if unk_order else None,
                subject="Hỏi về đối soát đơn thanh toán trực tuyến",
                category="payment",
                message="Mình đặt đơn BM-20261210-UNK001 nhưng trạng thái đang chờ đối soát, nhờ Băng Market kiểm tra giúp.",
                status="open",
            )
            db.add(t1)
            db.flush()
            db.add(
                SupportMessage(
                    ticket_id=t1.id,
                    sender_id=cust1.id,
                    sender_role="customer",
                    body=t1.message,
                )
            )

        db.add(
            AuditLog(
                actor_id=admin.id,
                actor_role="admin",
                action="seed_initialized",
                entity_type="system",
                entity_id="bang_market",
                detail_json=json.dumps({"products": len(PRODUCTS), "shops": len(SHOPS), "categories": len(CATEGORIES)}),
            )
        )
        db.commit()
        print(f"SEED_COMPLETE: categories={len(CATEGORIES)}+{len(SUBCATEGORIES)}sub, shops={len(SHOPS)}+1 pending, products={len(PRODUCTS)}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
