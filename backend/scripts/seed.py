"""Idempotent database seed for Băng Market: accounts, 6 categories, 4+1 shops, 54 products, historical orders, reviews."""
import json
import sys
import uuid
from datetime import timedelta
from pathlib import Path
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.core.time_utils import utc_now  # noqa: E402
from app.models.catalog import Category, Product, ProductImage, ProductVariant, Shop  # noqa: E402
from app.models.commerce import (  # noqa: E402
    AuditLog,
    Order,
    OrderItem,
    PaymentEvent,
    Review,
    Settlement,
    ShipmentEvent,
    SupportTicket,
)
from app.models.user import Address, User  # noqa: E402
from scripts.seed_data import CATEGORIES, PRODUCTS, SHOPS  # noqa: E402


def seed():
    from app.core.config import settings
    if settings.production:
        raise RuntimeError("Demo seed is disabled in production")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.scalar(select(AuditLog.id).filter_by(action="production_initialized").limit(1)):
            raise RuntimeError("Cannot seed a production database")
        # 1. Users (Admin, Customers, Sellers)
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

        admin = get_or_create_user("admin@bangmarket.vn", "Admin@123456", "Quản trị viên Băng Market", "admin", "0900000001")
        cust1 = get_or_create_user("khach1@bangmarket.vn", "Customer@123", "Nguyễn Lan Anh", "customer", "0912345678")
        cust2 = get_or_create_user("khach2@bangmarket.vn", "Customer@123", "Trần Quốc Bảo", "customer", "0987654321")
        pending_seller = get_or_create_user("seller.pending@bangmarket.vn", "Seller@123456", "Đỗ Hải Đăng", "seller", "0905556677")

        # Addresses for customers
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
        if not db.scalar(select(Address).where(Address.user_id == cust2.id)):
            db.add(
                Address(
                    user_id=cust2.id,
                    recipient_name="Trần Quốc Bảo",
                    phone="0987654321",
                    province="Hà Nội",
                    district="Quận Cầu Giấy",
                    ward="Phường Dịch Vọng",
                    street_address="102 Xuân Thủy",
                    is_default=True,
                )
            )

        # 2. Categories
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
                    approved_at=utc_now() - timedelta(days=30),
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
                    city="Lâm Đồng",
                    status="pending",
                )
            )

        # 4. Products (54 approved products)
        prod_map: dict[str, Product] = {}
        for p in PRODUCTS:
            existing = db.scalar(select(Product).where(Product.slug == p["slug"]))
            if existing:
                prod_map[p["slug"]] = existing
                continue
            prod = Product(
                shop_id=shop_map[p["shop"]].id,
                category_id=cat_map[p["category"]].id,
                slug=p["slug"],
                name=p["name"],
                brand=p["brand"],
                short_description=p["short_desc"],
                description=p["desc"],
                specs_json=json.dumps(p["specs"], ensure_ascii=False),
                status="approved",
                is_featured=bool(p["featured"]),
                is_archived=False,
            )
            db.add(prod)
            db.flush()

            # 2 local images per product
            for img_idx in (1, 2):
                db.add(
                    ProductImage(
                        product_id=prod.id,
                        url=f"/static/catalog/products/{p['slug']}-{img_idx}.jpg",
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
                        is_default=bool(v.get("default", v_idx == 0 and len(p["variants"]) == 1)),
                    )
                )
            db.flush()
            prod_map[p["slug"]] = prod

        # 5. Historical Orders, Reviews, Settlement, Support Ticket (idempotent check by order_code)
        now = utc_now()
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
            review_rating: int | None = None,
            review_comment: str = "",
        ):
            if db.scalar(select(Order).where(Order.order_code == code)):
                return
            prod = prod_map[prod_slug]
            var = db.scalar(select(ProductVariant).where(ProductVariant.product_id == prod.id))
            if order_status in ("pending_payment", "placed"):
                var.stock_available -= qty
                var.stock_reserved += qty
            address = next((a for a in customer.addresses if a.is_default), customer.addresses[0])
            snapshot = {key: getattr(address, key) for key in (
                "recipient_name", "phone", "province", "district", "ward", "street_address",
            )}
            subtotal = var.price * qty
            fee = (subtotal * 500) // 10000
            created_ts = now - timedelta(days=days_ago)
            delivered_ts = (now - timedelta(days=max(0, days_ago - 2))) if order_status == "delivered" else None

            o = Order(
                order_code=code,
                customer_id=customer.id,
                shop_id=prod.shop_id,
                checkout_group_id=uuid.uuid4().hex,
                order_status=order_status,
                payment_method=payment_method,
                payment_status=payment_status,
                shipment_status=shipment_status,
                settlement_status=settlement_status,
                subtotal=subtotal,
                shipping_fee=0,
                platform_fee=fee,
                total_amount=subtotal,
                seller_payout_amount=subtotal - fee,
                shipping_address_snapshot_json=json.dumps(snapshot, ensure_ascii=False),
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
                image_url_snapshot=f"/static/catalog/products/{prod.slug}-1.jpg",
                unit_price_snapshot=var.price,
                quantity=qty,
                line_total=subtotal,
            )
            db.add(oi)
            db.flush()

            db.add(
                PaymentEvent(
                    order_id=o.id,
                    method=payment_method,
                    event_type="online_paid" if payment_status == "paid" else ("online_unknown" if payment_status == "unknown" else "init"),
                    amount=subtotal,
                    status=payment_status,
                    note="Dữ liệu đơn hàng lịch sử demo",
                    actor_id=customer.id,
                    created_at=created_ts,
                )
            )
            db.add(
                ShipmentEvent(
                    order_id=o.id,
                    status=shipment_status,
                    description="Cập nhật trạng thái vận chuyển",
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
                        created_at=min(now, (delivered_ts or now) + timedelta(hours=6)),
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
        # Already settled historical order
        create_hist_order(
            "BM-20261118-SET001", cust1, "binh-giu-nhiet-inox-304-600ml-giu-lanh-24h", 2,
            days_ago=21, order_status="delivered", payment_method="online", payment_status="paid",
            shipment_status="delivered", settlement_status="settled", settled=True,
            review_rating=5, review_comment="Giữ đá từ sáng tới tối không tan, màu xanh băng rất đẹp."
        )
        # Recent delivered order (within 7-day window -> ready for return/review demo, blocked for payout)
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

        # Support ticket demo
        if not db.scalar(select(SupportTicket)):
            db.add(
                SupportTicket(
                    user_id=cust1.id,
                    subject="Hỏi về đối soát đơn thanh toán trực tuyến",
                    category="payment",
                    message="Mình đặt đơn BM-20261210-UNK001 nhưng trạng thái đang chờ đối soát, nhờ Băng Market kiểm tra giúp.",
                    status="open",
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
        print(f"SEED_COMPLETE: categories={len(CATEGORIES)}, shops={len(SHOPS)}+1 pending, products={len(PRODUCTS)}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
