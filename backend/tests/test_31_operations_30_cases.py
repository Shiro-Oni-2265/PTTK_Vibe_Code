"""30 mandatory business test scenarios (TC-01 through TC-30) verifying all 31 Domain operations via HTTP."""
from __future__ import annotations

import concurrent.futures
import io
import json
import sys
import unicodedata
import uuid
import wave
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import hash_password  # noqa: E402
from app.core.time_utils import utc_now  # noqa: E402
from app.data.database import Base, get_db  # noqa: E402
from app.data.entities.catalog import Category, Product, ProductImage, ProductVariant, Shop  # noqa: E402
from app.data.entities.commerce import AuditLog, Order, Voucher  # noqa: E402
from app.data.entities.user import Address, User  # noqa: E402
from app.main import create_app  # noqa: E402

_HASH_ADMIN = hash_password("Admin@123")
_HASH_USER = hash_password("Pass@1234")


def _make_silent_wav_bytes(duration_sec: float = 0.6, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    n_frames = int(duration_sec * sample_rate)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * n_frames)
    return buf.getvalue()


def _build_env(tmp_path, monkeypatch):
    from app.business.ai.index_manager import hybrid_index
    from app.core.config import settings

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "local_ai_enabled", False)
    monkeypatch.setattr(hybrid_index, "index_dir", tmp_path / "ai_index")
    monkeypatch.setattr(hybrid_index, "docs_path", tmp_path / "ai_index/docs.json")
    monkeypatch.setattr(hybrid_index, "emb_path", tmp_path / "ai_index/embeddings.npy")
    monkeypatch.setattr(hybrid_index, "docs", [])
    monkeypatch.setattr(hybrid_index, "bm25", None)
    monkeypatch.setattr(hybrid_index, "embeddings", None)
    monkeypatch.setattr(hybrid_index, "_loaded", False)

    db_file = tmp_path / "ops31_tc30.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 20},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _pragma(conn, _):
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.execute("PRAGMA journal_mode=WAL;")
        cur.execute("PRAGMA busy_timeout=10000;")
        cur.close()

    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    now = utc_now()

    with Session() as db:
        admin = User(email="admin@bm.vn", password_hash=_HASH_ADMIN, full_name="Quản Trị Một", role="admin")
        admin2 = User(email="admin2@bm.vn", password_hash=_HASH_ADMIN, full_name="Quản Trị Hai", role="admin")
        c1 = User(email="c1@bm.vn", password_hash=_HASH_USER, full_name="Nguyễn Văn Khách", role="customer")
        c2 = User(email="c2@bm.vn", password_hash=_HASH_USER, full_name="Trần Thị Mua", role="customer")
        s1 = User(email="s1@bm.vn", password_hash=_HASH_USER, full_name="Chủ Shop Một", role="seller")
        s2 = User(email="s2@bm.vn", password_hash=_HASH_USER, full_name="Chủ Shop Hai", role="seller")
        db.add_all([admin, admin2, c1, c2, s1, s2])
        db.flush()

        a1 = Address(
            user_id=c1.id,
            recipient_name="Nguyễn Văn Khách",
            phone="0901112222",
            province="TP. Hồ Chí Minh",
            district="Quận 1",
            ward="Bến Nghé",
            street_address="12 Nguyễn Huệ",
            is_default=True,
        )
        a2 = Address(
            user_id=c2.id,
            recipient_name="Trần Thị Mua",
            phone="0903334444",
            province="TP. Hồ Chí Minh",
            district="Quận 3",
            ward="Võ Thị Sáu",
            street_address="88 Nam Kỳ Khởi Nghĩa",
            is_default=True,
        )
        db.add_all([a1, a2])

        cat_elec = Category(slug="dien-tu", name="Điện tử", icon_name="Cpu", default_product_type="electronics", sort_order=1, is_active=True)
        cat_cloth = Category(slug="thoi-trang", name="Thời trang", icon_name="Shirt", default_product_type="clothes", sort_order=2, is_active=True)
        cat_book = Category(slug="sach", name="Sách", icon_name="Book", default_product_type="book", sort_order=3, is_active=True)
        cat_inactive = Category(slug="ngung-hoat-dong", name="Danh mục cũ", icon_name="Archive", default_product_type="general", sort_order=4, is_active=False)
        db.add_all([cat_elec, cat_cloth, cat_book, cat_inactive])
        db.flush()

        sh1 = Shop(owner_id=s1.id, slug="shop-mot", name="Shop Một HCM", city="TP. Hồ Chí Minh", status="approved", approved_by=admin.id, approved_at=now)
        sh2 = Shop(owner_id=s2.id, slug="shop-hai", name="Shop Hai HN", city="Hà Nội", status="approved", approved_by=admin.id, approved_at=now)
        db.add_all([sh1, sh2])
        db.flush()

        p1 = Product(
            shop_id=sh1.id,
            category_id=cat_elec.id,
            product_type="headphone",
            slug="tai-nghe-studio-pro",
            name="Tai Nghe Studio Pro",
            brand="AudioVN",
            short_description="Tai nghe chống ồn Bluetooth 5.3",
            description="Tai nghe chụp tai chất lượng cao phục vụ học tập và làm việc.",
            specs_json=json.dumps({"connection_type": "Bluetooth 5.3", "Kiểu kết nối": "Bluetooth 5.3"}, ensure_ascii=False),
            status="approved",
            approved_at=now,
        )
        p2 = Product(
            shop_id=sh2.id,
            category_id=cat_cloth.id,
            product_type="clothes",
            slug="ao-khoac-gio-da-lat",
            name="Áo Khoác Gió Đi Đà Lạt Màu Đen",
            brand="ArcticVN",
            short_description="Áo khoác gió 2 lớp giữ ấm dưới 500k",
            description="Áo khoác nam nữ chống gió nhẹ phù hợp đi Đà Lạt.",
            specs_json=json.dumps({"size": "M, L", "material": "Polyester 2 lớp", "color": "Đen"}, ensure_ascii=False),
            status="approved",
            approved_at=now,
        )
        p_pending = Product(
            shop_id=sh1.id,
            category_id=cat_book.id,
            product_type="book",
            slug="sach-ooad-thuc-chien",
            name="Sách Phân Tích Thiết Kế Hệ Thống OOAD",
            brand="NXB Khoa Học",
            short_description="Sách OOAD tiếng Việt",
            description="Giáo trình phân tích thiết kế hướng đối tượng.",
            specs_json=json.dumps({"isbn": "9786049876543", "author": "Trần Minh Thiết Kế"}, ensure_ascii=False),
            status="pending",
        )
        db.add_all([p1, p2, p_pending])
        db.flush()

        img1_a = ProductImage(product_id=p1.id, url="/assets/products/p1-a.jpg", alt_text="Ảnh A", sort_order=0, is_primary=True)
        img1_b = ProductImage(product_id=p1.id, url="/assets/products/p1-b.jpg", alt_text="Ảnh B", sort_order=1, is_primary=False)
        img2_a = ProductImage(product_id=p2.id, url="/assets/products/p2-a.jpg", alt_text="Áo A", sort_order=0, is_primary=True)
        img_pend = ProductImage(product_id=p_pending.id, url="/assets/products/book-a.jpg", alt_text="Sách A", sort_order=0, is_primary=True)
        db.add_all([img1_a, img1_b, img2_a, img_pend])
        db.flush()

        v1 = ProductVariant(
            product_id=p1.id,
            sku="SKU-HP-PRO",
            name="Đen Tiêu Chuẩn",
            attributes_json=json.dumps({"color": "Đen"}, ensure_ascii=False),
            price=400_000,
            original_price=500_000,
            stock_available=15,
            stock_reserved=0,
            is_active=True,
            is_default=True,
        )
        v_last = ProductVariant(
            product_id=p1.id,
            sku="SKU-HP-LAST1",
            name="Bản Giới Hạn",
            attributes_json=json.dumps({"color": "Bạc"}, ensure_ascii=False),
            price=450_000,
            original_price=550_000,
            stock_available=1,
            stock_reserved=0,
            is_active=True,
            is_default=False,
        )
        v2 = ProductVariant(
            product_id=p2.id,
            sku="SKU-JACKET-BLK-L",
            name="Đen - Size L",
            attributes_json=json.dumps({"color": "Đen", "size": "L"}, ensure_ascii=False),
            price=380_000,
            original_price=480_000,
            stock_available=12,
            stock_reserved=0,
            is_active=True,
            is_default=True,
        )
        v_pend = ProductVariant(
            product_id=p_pending.id,
            sku="SKU-BOOK-OOAD",
            name="Bìa mềm",
            attributes_json="{}",
            price=180_000,
            original_price=220_000,
            stock_available=20,
            stock_reserved=0,
            is_active=True,
            is_default=True,
        )
        db.add_all([v1, v_last, v2, v_pend])

        vch_std = Voucher(
            shop_id=sh1.id,
            code="BM100K",
            title="Giảm 100K đơn từ 300K",
            discount_type="fixed",
            discount_value=100_000,
            min_order_amount=300_000,
            usage_limit_total=10,
            used_count=0,
            usage_limit_per_user=5,
            starts_at=now - timedelta(days=1),
            ends_at=now + timedelta(days=10),
            is_active=True,
        )
        vch_last1 = Voucher(
            shop_id=sh1.id,
            code="LASTVCH1",
            title="Voucher 1 lượt cuối",
            discount_type="fixed",
            discount_value=50_000,
            min_order_amount=200_000,
            usage_limit_total=1,
            used_count=0,
            usage_limit_per_user=1,
            starts_at=now - timedelta(days=1),
            ends_at=now + timedelta(days=10),
            is_active=True,
        )
        db.add_all([vch_std, vch_last1])
        db.commit()

        ids = {
            "admin_id": admin.id,
            "admin2_id": admin2.id,
            "c1_id": c1.id,
            "c2_id": c2.id,
            "a1_id": a1.id,
            "a2_id": a2.id,
            "sh1_id": sh1.id,
            "sh2_id": sh2.id,
            "cat_elec_id": cat_elec.id,
            "cat_cloth_id": cat_cloth.id,
            "cat_book_id": cat_book.id,
            "cat_inactive_id": cat_inactive.id,
            "p1_id": p1.id,
            "p2_id": p2.id,
            "p_pending_id": p_pending.id,
            "img1_a_id": img1_a.id,
            "img1_b_id": img1_b.id,
            "v1_id": v1.id,
            "v_last_id": v_last.id,
            "v2_id": v2.id,
            "v_pend_id": v_pend.id,
        }

    app = create_app()

    def _override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    return app, Session, ids


def _client_for(app, email: str, password: str) -> tuple[TestClient, dict[str, str]]:
    client = TestClient(app)
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    csrf = client.cookies.get("bm_csrf", "")
    return client, {"X-CSRF-Token": csrf}


def _direct_checkout(
    client: TestClient,
    headers: dict[str, str],
    *,
    address_id: int,
    variant_id: int,
    quantity: int = 1,
    payment_method: str = "online",
    online_outcome: str | None = "paid",
    shop_vouchers: dict[str, str] | None = None,
    idem_key: str | None = None,
):
    buy = f"{variant_id}:{quantity}"
    q = client.post(
        "/api/v1/checkout/quote",
        headers=headers,
        json={"address_id": address_id, "buy": buy, "shop_vouchers": shop_vouchers or {}},
    )
    assert q.status_code == 200, q.text
    q_data = q.json()
    payload = {
        "address_id": address_id,
        "payment_method": payment_method,
        "idempotency_key": idem_key or f"idem-{uuid.uuid4().hex[:14]}",
        "quote_hash": q_data["quote_hash"],
        "buy": buy,
        "shop_vouchers": shop_vouchers or {},
    }
    if payment_method == "online" and online_outcome is not None:
        payload["online_outcome"] = online_outcome
    res = client.post("/api/v1/checkout", headers=headers, json=payload)
    return res, q_data


def _deliver_order(
    seller_c: TestClient,
    seller_h: dict[str, str],
    admin_c: TestClient,
    admin_h: dict[str, str],
    order_id: int,
) -> dict:
    for act, body in (
        ("confirm", None),
        ("pack", {"tracking_code": f"TRK-{order_id}-001"}),
        ("handover", {"tracking_code": f"TRK-{order_id}-001"}),
    ):
        r = seller_c.post(f"/api/v1/seller/orders/{order_id}/{act}", headers=seller_h, json=body)
        assert r.status_code == 200, r.text
    d = admin_c.post(
        f"/api/v1/admin/orders/{order_id}/simulate-shipment",
        headers=admin_h,
        json={"outcome": "delivered", "note": "Giao thành công"},
    )
    assert d.status_code == 200, d.text
    return d.json()


# ==============================================================================
# PHASE 1: TC-01 .. TC-05 (OP-01 .. OP-05, OP-09)
# ==============================================================================


def test_tc01_admin_approves_product_and_seller_reopens(tmp_path, monkeypatch):
    """TC-01 -> OP-01: Shop.publish_product() on admin product approval and seller reopen."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    admin_c, admin_h = _client_for(app, "admin@bm.vn", "Admin@123")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")

    # Approve pending book product via OP-01
    res = admin_c.post(
        f"/api/v1/admin/products/{ids['p_pending_id']}/moderate",
        headers=admin_h,
        json={"action": "approve"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "approved"
    assert res.json()["approved_at"] is not None

    # Hide and reopen without content modification -> OP-01 restores approved status
    hide = seller_c.post(f"/api/v1/seller/products/{ids['p_pending_id']}/hide", headers=seller_h)
    assert hide.status_code == 200 and hide.json()["status"] == "hidden"

    reopen = seller_c.post(f"/api/v1/seller/products/{ids['p_pending_id']}/reopen", headers=seller_h)
    assert reopen.status_code == 200 and reopen.json()["status"] == "approved"


def test_tc02_suspend_and_restore_shop(tmp_path, monkeypatch):
    """TC-02 -> OP-02: Shop.suspend() blocks new purchases while preserving existing order fulfilment, and restores cleanly."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    admin_c, admin_h = _client_for(app, "admin@bm.vn", "Admin@123")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")

    # Create an active order BEFORE suspending shop
    pre_res, _ = _direct_checkout(cust_c, cust_h, address_id=ids["a1_id"], variant_id=ids["v1_id"], quantity=1)
    assert pre_res.status_code == 201
    existing_order_id = pre_res.json()[0]["id"]

    # Reject short/empty reason
    bad = admin_c.post(
        f"/api/v1/admin/shops/{ids['sh1_id']}/moderate",
        headers=admin_h,
        json={"action": "suspend", "reason": "x"},
    )
    assert bad.status_code in (400, 422)

    # Suspend shop via OP-02
    sus = admin_c.post(
        f"/api/v1/admin/shops/{ids['sh1_id']}/moderate",
        headers=admin_h,
        json={"action": "suspend", "reason": "Tạm đình chỉ kiểm tra nguồn gốc hàng hóa"},
    )
    assert sus.status_code == 200, sus.text
    assert sus.json()["status"] == "suspended"
    assert "kiểm tra nguồn gốc" in sus.json()["suspended_reason"]

    # Block new purchases from suspended shop
    q = cust_c.post(
        "/api/v1/checkout/quote",
        headers=cust_h,
        json={"address_id": ids["a1_id"], "buy": f"{ids['v1_id']}:1", "shop_vouchers": {}},
    )
    assert q.status_code == 200
    assert q.json()["has_unavailable_items"] is True

    # Existing order can still be confirmed/fulfilled by seller
    conf = seller_c.post(f"/api/v1/seller/orders/{existing_order_id}/confirm", headers=seller_h)
    assert conf.status_code == 200 and conf.json()["order_status"] == "confirmed"

    # Restore shop
    rest = admin_c.post(
        f"/api/v1/admin/shops/{ids['sh1_id']}/moderate",
        headers=admin_h,
        json={"action": "restore"},
    )
    assert rest.status_code == 200 and rest.json()["status"] == "approved"


def test_tc03_create_product_and_switch_category(tmp_path, monkeypatch):
    """TC-03 -> OP-03: Category.add_product() validates active category and syncs category assignment on create & update."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")

    # Reject inactive category via OP-03
    bad = seller_c.post(
        "/api/v1/seller/products",
        headers=seller_h,
        json={
            "name": "Sản phẩm danh mục ngưng",
            "brand": "BM",
            "category_id": ids["cat_inactive_id"],
            "product_type": "general",
            "short_description": "Thử nghiệm",
            "description": "Chi tiết sản phẩm thử nghiệm",
            "specs": {},
            "image_urls": ["/assets/products/test-1.jpg"],
            "variants": [{"sku": "SKU-INACT-CAT", "name": "Mặc định", "attributes": {}, "price": 120_000, "stock_available": 5, "is_default": True}],
        },
    )
    assert bad.status_code == 422

    # Create in Electronics category
    created = seller_c.post(
        "/api/v1/seller/products",
        headers=seller_h,
        json={
            "name": "Tai nghe Bluetooth Mini",
            "brand": "AudioVN",
            "category_id": ids["cat_elec_id"],
            "product_type": "headphone",
            "short_description": "Tai nghe mini",
            "description": "Tai nghe Bluetooth nhỏ gọn",
            "specs": {"connection_type": "Bluetooth 5.2"},
            "image_urls": ["/assets/products/hp-mini-1.jpg", "/assets/products/hp-mini-2.jpg"],
            "variants": [{"sku": "SKU-HP-MINI", "name": "Trắng", "attributes": {"color": "Trắng"}, "price": 250_000, "stock_available": 10, "is_default": True}],
        },
    )
    assert created.status_code == 201, created.text
    prod_id = created.json()["id"]
    assert created.json()["category_id"] == ids["cat_elec_id"]

    # Switch category to Clothes with compatible product_type -> OP-03 re-assigns category & resets moderation to pending
    switched = seller_c.put(
        f"/api/v1/seller/products/{prod_id}",
        headers=seller_h,
        json={
            "name": "Áo thun thể thao AudioVN",
            "category_id": ids["cat_cloth_id"],
            "product_type": "clothes",
            "specs": {"size": "M, L", "material": "Cotton"},
        },
    )
    assert switched.status_code == 200, switched.text
    assert switched.json()["category_id"] == ids["cat_cloth_id"]
    assert switched.json()["status"] == "pending"


def test_tc04_change_primary_product_image(tmp_path, monkeypatch):
    """TC-04 -> OP-04: ProductImage.mark_primary() switches primary image and enforces single primary invariant."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")

    res = seller_c.post(
        f"/api/v1/seller/products/{ids['p1_id']}/images/{ids['img1_b_id']}/primary",
        headers=seller_h,
    )
    assert res.status_code == 200, res.text
    images = res.json()["images"]
    primaries = [img for img in images if img["is_primary"]]
    assert len(primaries) == 1
    assert primaries[0]["id"] == ids["img1_b_id"]
    assert res.json()["thumbnail_url"] == "/assets/products/p1-b.jpg"


def test_tc05_change_price_cart_warning_and_price_history_delta(tmp_path, monkeypatch):
    """TC-05 -> OP-05, OP-09: ProductVariant.change_price() & VariantPriceHistory.price_change() + cart warning + old order snapshot preserved."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")

    # Place an order before price change to verify snapshot preservation
    old_order_res, _ = _direct_checkout(cust_c, cust_h, address_id=ids["a1_id"], variant_id=ids["v1_id"], quantity=1)
    assert old_order_res.status_code == 201
    old_order_id = old_order_res.json()[0]["id"]

    # Add same SKU to cart at 400,000 VND
    add_cart = cust_c.post("/api/v1/cart/items", headers=cust_h, json={"variant_id": ids["v1_id"], "quantity": 1})
    assert add_cart.status_code == 200
    assert add_cart.json()["has_price_changes"] is False

    # Reject price higher than original_price (500,000 VND)
    bad = seller_c.put(f"/api/v1/seller/variants/{ids['v1_id']}", headers=seller_h, json={"price": 550_000})
    assert bad.status_code == 422

    # Increase price from 400,000 -> 460,000 (+60,000) then decrease 460,000 -> 390,000 (-70,000)
    up = seller_c.put(f"/api/v1/seller/variants/{ids['v1_id']}", headers=seller_h, json={"price": 460_000})
    assert up.status_code == 200 and up.json()["price"] == 460_000

    down = seller_c.put(f"/api/v1/seller/variants/{ids['v1_id']}", headers=seller_h, json={"price": 390_000})
    assert down.status_code == 200 and down.json()["price"] == 390_000

    hist = seller_c.get(f"/api/v1/seller/variants/{ids['v1_id']}/history", headers=seller_h)
    assert hist.status_code == 200, hist.text
    ph = hist.json()["price_history"]
    assert len(ph) >= 2
    deltas = [row["price_change"] for row in ph]
    assert 60_000 in deltas and -70_000 in deltas

    # Cart flags price change
    cart = cust_c.get("/api/v1/cart", headers=cust_h)
    assert cart.status_code == 200 and cart.json()["has_price_changes"] is True

    # Historical order snapshot unchanged at 400,000 VND
    old_ord = cust_c.get(f"/api/v1/orders/{old_order_id}", headers=cust_h)
    assert old_ord.status_code == 200
    assert old_ord.json()["items"][0]["unit_price_snapshot"] == 400_000


# ==============================================================================
# PHASE 2 & 3 & 4: TC-06 .. TC-14 (OP-06 .. OP-08, OP-10 .. OP-16)
# ==============================================================================


def test_tc06_two_customers_compete_for_last_sku(tmp_path, monkeypatch):
    """TC-06 -> OP-06, OP-08: Concurrent checkout on last 1 unit reserves stock once and rolls back loser cleanly."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    c1_client, c1_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    c2_client, c2_h = _client_for(app, "c2@bm.vn", "Pass@1234")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")

    buy = f"{ids['v_last_id']}:1"
    q1 = c1_client.post("/api/v1/checkout/quote", headers=c1_h, json={"address_id": ids["a1_id"], "buy": buy, "shop_vouchers": {}}).json()
    q2 = c2_client.post("/api/v1/checkout/quote", headers=c2_h, json={"address_id": ids["a2_id"], "buy": buy, "shop_vouchers": {}}).json()

    def _attempt(client_obj, hdrs, addr_id, q_hash, key):
        return client_obj.post(
            "/api/v1/checkout",
            headers=hdrs,
            json={
                "address_id": addr_id,
                "payment_method": "cod",
                "idempotency_key": key,
                "quote_hash": q_hash,
                "buy": buy,
                "shop_vouchers": {},
            },
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_attempt, c1_client, c1_h, ids["a1_id"], q1["quote_hash"], "race-sku-c1")
        f2 = pool.submit(_attempt, c2_client, c2_h, ids["a2_id"], q2["quote_hash"], "race-sku-c2")
        r1, r2 = f1.result(), f2.result()

    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [201, 409], (r1.text, r2.text)

    hist = seller_c.get(f"/api/v1/seller/variants/{ids['v_last_id']}/history", headers=seller_h).json()
    assert hist["variant"]["stock_available"] == 0
    assert hist["variant"]["stock_reserved"] == 1
    assert sum(row["delta_available"] for row in hist["inventory_history"]) == -1
    assert sum(row["delta_reserved"] for row in hist["inventory_history"]) == 1


def test_tc07_cancel_order_releases_reserved_stock_once(tmp_path, monkeypatch):
    """TC-07 -> OP-07, OP-08: Customer cancel releases reserved stock via ProductVariant.release_reserved() & InventoryAdjustment.apply_to()."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")

    res, _ = _direct_checkout(cust_c, cust_h, address_id=ids["a1_id"], variant_id=ids["v1_id"], quantity=2, payment_method="cod", online_outcome=None)
    assert res.status_code == 201
    order_id = res.json()[0]["id"]

    canc = cust_c.post(f"/api/v1/orders/{order_id}/cancel", headers=cust_h, json={"reason": "Đổi địa chỉ nhận hàng"})
    assert canc.status_code == 200, canc.text
    assert canc.json()["order_status"] == "cancelled"

    # Repeat cancel is idempotent and does not release stock twice
    canc2 = cust_c.post(f"/api/v1/orders/{order_id}/cancel", headers=cust_h, json={"reason": "Đổi địa chỉ nhận hàng"})
    assert canc2.status_code == 200

    hist = seller_c.get(f"/api/v1/seller/variants/{ids['v1_id']}/history", headers=seller_h).json()
    assert hist["variant"]["stock_available"] == 15
    assert hist["variant"]["stock_reserved"] == 0


def test_tc08_online_payment_fails_multiple_times_then_succeeds(tmp_path, monkeypatch):
    """TC-08 -> OP-06, OP-07, OP-08, OP-14, OP-15: Multiple failed attempts then paid retry keep ledger & payment flags exact."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")

    res, _ = _direct_checkout(
        cust_c,
        cust_h,
        address_id=ids["a1_id"],
        variant_id=ids["v1_id"],
        quantity=2,
        payment_method="online",
        online_outcome="failed",
    )
    assert res.status_code == 201, res.text
    order_id = res.json()[0]["id"]
    order_code = res.json()[0]["order_code"]

    # Retry #2 still fails
    r2 = cust_c.post(f"/api/v1/orders/{order_id}/payments/retry", headers=cust_h, json={"online_outcome": "failed"})
    assert r2.status_code == 200 and r2.json()["payment_status"] == "failed"

    # Retry #3 succeeds
    r3 = cust_c.post(f"/api/v1/orders/{order_id}/payments/retry", headers=cust_h, json={"online_outcome": "paid"})
    assert r3.status_code == 200, r3.text
    ord_data = r3.json()
    assert ord_data["order_code"] == order_code
    assert ord_data["payment_status"] == "paid"
    assert [a["is_successful"] for a in ord_data["payment_attempts"]] == [False, False, True]
    assert any(ev["is_successful"] is True for ev in ord_data["payment_events"])
    assert any(ev["is_successful"] is False for ev in ord_data["payment_events"])

    hist = seller_c.get(f"/api/v1/seller/variants/{ids['v1_id']}/history", headers=seller_h).json()
    assert hist["variant"]["stock_available"] == 13
    assert hist["variant"]["stock_reserved"] == 2
    assert 15 + sum(row["delta_available"] for row in hist["inventory_history"]) == 13
    assert sum(row["delta_reserved"] for row in hist["inventory_history"]) == 2


def test_tc09_multi_shop_checkout_mixed_payment_statuses(tmp_path, monkeypatch):
    """TC-09 -> OP-10, OP-11: CheckoutGroup.total_due() and failed_orders() on multi-shop checkout with paid + failed outcomes."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")

    buy = f"{ids['v1_id']}:1,{ids['v2_id']}:1"
    q = cust_c.post(
        "/api/v1/checkout/quote",
        headers=cust_h,
        json={"address_id": ids["a1_id"], "buy": buy, "shop_vouchers": {}},
    )
    assert q.status_code == 200, q.text
    q_data = q.json()

    res = cust_c.post(
        "/api/v1/checkout",
        headers=cust_h,
        json={
            "address_id": ids["a1_id"],
            "payment_method": "online",
            "shop_online_outcomes": {
                str(ids["sh1_id"]): "paid",
                str(ids["sh2_id"]): "failed",
            },
            "idempotency_key": "multi-shop-mixed-tc09",
            "quote_hash": q_data["quote_hash"],
            "buy": buy,
            "shop_vouchers": {},
        },
    )
    assert res.status_code == 201, res.text
    orders = res.json()
    assert len(orders) == 2
    group_id = orders[0]["checkout_group_id"]
    sh2_order = next(o for o in orders if o["shop_id"] == ids["sh2_id"])

    grp = cust_c.get(f"/api/v1/checkout-groups/{group_id}", headers=cust_h)
    assert grp.status_code == 200, grp.text
    g = grp.json()
    assert g["total_payable"] == sum(o["total_amount"] for o in orders)
    assert g["total_due"] == sh2_order["total_amount"]
    assert g["failed_order_ids"] == [sh2_order["id"]]
    assert g["failed_order_codes"] == [sh2_order["order_code"]]

    # Retry only the failed shop order -> total_due drops to 0 and failed_orders becomes empty
    ret = cust_c.post(f"/api/v1/orders/{sh2_order['id']}/payments/retry", headers=cust_h, json={"online_outcome": "paid"})
    assert ret.status_code == 200
    grp_after = cust_c.get(f"/api/v1/checkout-groups/{group_id}", headers=cust_h).json()
    assert grp_after["total_due"] == 0
    assert grp_after["failed_order_ids"] == []


def test_tc10_voucher_consumed_on_handover(tmp_path, monkeypatch):
    """TC-10 -> OP-12: VoucherUsage.consume() transitions reserved -> used at shipment handover."""
    app, Session, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")

    res, _ = _direct_checkout(
        cust_c,
        cust_h,
        address_id=ids["a1_id"],
        variant_id=ids["v1_id"],
        quantity=1,
        shop_vouchers={str(ids["sh1_id"]): "BM100K"},
    )
    assert res.status_code == 201, res.text
    order_id = res.json()[0]["id"]
    assert res.json()[0]["voucher_discount"] == 100_000

    for act, body in (("confirm", None), ("pack", {"tracking_code": "TRK-VCH-10"}), ("handover", {"tracking_code": "TRK-VCH-10"})):
        r = seller_c.post(f"/api/v1/seller/orders/{order_id}/{act}", headers=seller_h, json=body)
        assert r.status_code == 200, r.text

    from app.data.entities.commerce import VoucherUsage as OrmVoucherUsage

    with Session() as db:
        usage = db.query(OrmVoucherUsage).filter_by(order_id=order_id).one()
        assert usage.status == "used"
        assert usage.consumed_at is not None


def test_tc11_cancel_order_releases_voucher_usage(tmp_path, monkeypatch):
    """TC-11 -> OP-13: VoucherUsage.release() releases reserved voucher quota once upon order cancellation."""
    app, Session, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")

    res, _ = _direct_checkout(
        cust_c,
        cust_h,
        address_id=ids["a1_id"],
        variant_id=ids["v1_id"],
        quantity=1,
        payment_method="cod",
        online_outcome=None,
        shop_vouchers={str(ids["sh1_id"]): "BM100K"},
    )
    assert res.status_code == 201
    order_id = res.json()[0]["id"]

    canc = cust_c.post(f"/api/v1/orders/{order_id}/cancel", headers=cust_h, json={"reason": "Muốn đổi sản phẩm khác"})
    assert canc.status_code == 200

    from app.data.entities.commerce import VoucherUsage as OrmVoucherUsage

    with Session() as db:
        usage = db.query(OrmVoucherUsage).filter_by(order_id=order_id).one()
        vch = db.query(Voucher).filter_by(code="BM100K").one()
        assert usage.status == "released"
        assert usage.released_at is not None
        assert vch.used_count == 0


def test_tc12_two_customers_compete_for_last_voucher_slot(tmp_path, monkeypatch):
    """TC-12 -> OP-12, OP-13: Concurrent checkout for last 1 voucher slot allows 1 winner; releasing frees it for the second customer."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    c1_client, c1_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    c2_client, c2_h = _client_for(app, "c2@bm.vn", "Pass@1234")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")

    buy = f"{ids['v1_id']}:1"
    vmap = {str(ids["sh1_id"]): "LASTVCH1"}
    q1 = c1_client.post("/api/v1/checkout/quote", headers=c1_h, json={"address_id": ids["a1_id"], "buy": buy, "shop_vouchers": vmap}).json()
    q2 = c2_client.post("/api/v1/checkout/quote", headers=c2_h, json={"address_id": ids["a2_id"], "buy": buy, "shop_vouchers": vmap}).json()

    def _try_vch(client_obj, hdrs, addr_id, q_hash, key):
        return client_obj.post(
            "/api/v1/checkout",
            headers=hdrs,
            json={
                "address_id": addr_id,
                "payment_method": "cod",
                "idempotency_key": key,
                "quote_hash": q_hash,
                "buy": buy,
                "shop_vouchers": vmap,
            },
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_try_vch, c1_client, c1_h, ids["a1_id"], q1["quote_hash"], "race-vch-1")
        f2 = pool.submit(_try_vch, c2_client, c2_h, ids["a2_id"], q2["quote_hash"], "race-vch-2")
        r1, r2 = f1.result(), f2.result()

    assert sorted([r1.status_code, r2.status_code]) == [201, 409]
    winner_client, winner_h, winner_res = (c1_client, c1_h, r1) if r1.status_code == 201 else (c2_client, c2_h, r2)
    loser_client, loser_h, loser_addr = (c2_client, c2_h, ids["a2_id"]) if r1.status_code == 201 else (c1_client, c1_h, ids["a1_id"])

    # Winner cancels -> OP-13 releases voucher -> Loser can now checkout & seller hands over (OP-12 consumes)
    win_order_id = winner_res.json()[0]["id"]
    assert winner_client.post(f"/api/v1/orders/{win_order_id}/cancel", headers=winner_h, json={"reason": "Nhường voucher"}).status_code == 200

    re_res, _ = _direct_checkout(loser_client, loser_h, address_id=loser_addr, variant_id=ids["v1_id"], quantity=1, shop_vouchers=vmap)
    assert re_res.status_code == 201, re_res.text
    new_order_id = re_res.json()[0]["id"]
    for act, body in (("confirm", None), ("pack", {"tracking_code": "TRK-VCH-12"}), ("handover", {"tracking_code": "TRK-VCH-12"})):
        assert seller_c.post(f"/api/v1/seller/orders/{new_order_id}/{act}", headers=seller_h, json=body).status_code == 200


def test_tc13_payment_success_failure_and_unknown_reconciliation(tmp_path, monkeypatch):
    """TC-13 -> OP-14, OP-15: Unknown online payment blocks retry until Admin reconciles to paid/failed."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    admin_c, admin_h = _client_for(app, "admin@bm.vn", "Admin@123")

    res, _ = _direct_checkout(
        cust_c,
        cust_h,
        address_id=ids["a1_id"],
        variant_id=ids["v1_id"],
        quantity=1,
        payment_method="online",
        online_outcome="unknown",
    )
    assert res.status_code == 201
    ord_unknown = res.json()[0]
    assert ord_unknown["payment_status"] == "unknown"
    assert ord_unknown["can_retry_payment"] is False
    assert ord_unknown["payment_attempts"][0]["is_successful"] is False
    assert all(ev["is_successful"] is False for ev in ord_unknown["payment_events"])

    # Retry while unknown must be blocked
    blocked = cust_c.post(f"/api/v1/orders/{ord_unknown['id']}/payments/retry", headers=cust_h, json={"online_outcome": "paid"})
    assert blocked.status_code == 409

    # Admin reconciles to paid
    rec = admin_c.post(
        f"/api/v1/admin/orders/{ord_unknown['id']}/reconcile-payment",
        headers=admin_h,
        json={"outcome": "paid", "note": "Ngân hàng xác nhận đã thu tiền"},
    )
    assert rec.status_code == 200, rec.text
    rec_data = rec.json()
    assert rec_data["payment_status"] == "paid"
    assert rec_data["payment_attempts"][-1]["is_successful"] is True
    assert rec_data["payment_events"][-1]["is_successful"] is True


def test_tc14_delivery_failed_and_redelivery_tracking(tmp_path, monkeypatch):
    """TC-14 -> OP-16: ShipmentEvent.matches_status() tracks failed delivery milestones and redelivery."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")
    admin_c, admin_h = _client_for(app, "admin@bm.vn", "Admin@123")

    res, _ = _direct_checkout(cust_c, cust_h, address_id=ids["a1_id"], variant_id=ids["v1_id"], quantity=1)
    assert res.status_code == 201
    order_id = res.json()[0]["id"]

    for act, body in (("confirm", None), ("pack", {"tracking_code": "TRK-TC14"}), ("handover", {"tracking_code": "TRK-TC14"})):
        assert seller_c.post(f"/api/v1/seller/orders/{order_id}/{act}", headers=seller_h, json=body).status_code == 200

    fail_res = admin_c.post(
        f"/api/v1/admin/orders/{order_id}/simulate-shipment",
        headers=admin_h,
        json={"outcome": "delivery_failed", "note": "Khách vắng nhà lần 1"},
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["shipment"]["failed_delivery_count"] == 1
    assert fail_res.json()["shipment"]["was_redelivered"] is False

    redel = admin_c.post(
        f"/api/v1/admin/orders/{order_id}/simulate-shipment",
        headers=admin_h,
        json={"outcome": "redeliver", "note": "Phát lại ca chiều"},
    )
    assert redel.status_code == 200
    assert redel.json()["shipment"]["was_redelivered"] is True

    done = admin_c.post(
        f"/api/v1/admin/orders/{order_id}/simulate-shipment",
        headers=admin_h,
        json={"outcome": "delivered", "note": "Đã giao thành công ở lần phát lại"},
    )
    assert done.status_code == 200
    assert done.json()["shipment"]["failed_delivery_count"] == 1
    assert done.json()["shipment"]["was_redelivered"] is True


# ==============================================================================
# PHASE 5: TC-15 .. TC-20 (OP-17 .. OP-22)
# ==============================================================================


def test_tc15_tc16_tc17_return_authorize_ship_and_receive_flow(tmp_path, monkeypatch):
    """TC-15, TC-16, TC-17 -> OP-17, OP-18, OP-19: authorize(), ship(), receive() enforce state order and record received_at."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")
    admin_c, admin_h = _client_for(app, "admin@bm.vn", "Admin@123")

    res, _ = _direct_checkout(cust_c, cust_h, address_id=ids["a1_id"], variant_id=ids["v1_id"], quantity=2)
    order_id = res.json()[0]["id"]
    delivered = _deliver_order(seller_c, seller_h, admin_c, admin_h, order_id)
    oi_id = delivered["items"][0]["id"]

    rr_res = cust_c.post(
        f"/api/v1/orders/{order_id}/return",
        headers=cust_h,
        json={"reason": "Tai nghe bị rè bên trái cần gửi bảo hành trả hàng", "evidence_images": [], "items": [{"order_item_id": oi_id, "quantity": 1}]},
    )
    assert rr_res.status_code == 201, rr_res.text
    rr_id = rr_res.json()["id"]

    # Customer cannot ship before authorization
    early_ship = cust_c.post(f"/api/v1/returns/{rr_id}/progress", headers=cust_h, json={"action": "ship", "note": "GHN-EARLY"})
    assert early_ship.status_code == 409

    # TC-15: Seller authorizes return (OP-17)
    auth = seller_c.post(
        f"/api/v1/returns/{rr_id}/progress",
        headers=seller_h,
        json={"action": "authorize", "note": "Gửi kiện hàng về Kho Quận 1 kèm phụ kiện đầy đủ"},
    )
    assert auth.status_code == 200, auth.text
    assert auth.json()["status"] == "authorized"
    assert "Kho Quận 1" in auth.json()["instructions"]

    # TC-16: Customer submits return tracking (OP-18)
    shipped = cust_c.post(
        f"/api/v1/returns/{rr_id}/progress",
        headers=cust_h,
        json={"action": "ship", "note": "GHN-RET-889900"},
    )
    assert shipped.status_code == 200, shipped.text
    assert shipped.json()["status"] == "shipped"
    assert shipped.json()["tracking"] == "GHN-RET-889900"

    # TC-17: Seller confirms receipt of returned package (OP-19) -> sets received_at
    received = seller_c.post(
        f"/api/v1/returns/{rr_id}/progress",
        headers=seller_h,
        json={"action": "receive", "note": ""},
    )
    assert received.status_code == 200, received.text
    assert received.json()["status"] == "received"
    assert received.json()["received_at"] is not None


def test_tc18_tc19_tc20_multi_batch_voucher_return_partial_inspection_and_failed_refund_retry(tmp_path, monkeypatch):
    """TC-18, TC-19, TC-20 -> OP-20, OP-21, OP-22: Multi-batch voucher-allocated refund, partial good/damaged inspection, failed refund & retry."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")
    admin_c, admin_h = _client_for(app, "admin@bm.vn", "Admin@123")

    # 3 units * 400,000 = 1,200,000 subtotal, minus 100,000 voucher (BM100K) = 1,100,000 net merchandise!
    # Unit net values: 366,667 + 366,667 + 366,666 = 1,100,000 exact to the single VND!
    res, _ = _direct_checkout(
        cust_c,
        cust_h,
        address_id=ids["a1_id"],
        variant_id=ids["v1_id"],
        quantity=3,
        shop_vouchers={str(ids["sh1_id"]): "BM100K"},
    )
    assert res.status_code == 201, res.text
    order_id = res.json()[0]["id"]
    delivered = _deliver_order(seller_c, seller_h, admin_c, admin_h, order_id)
    oi_id = delivered["items"][0]["id"]

    stock_before_returns = seller_c.get(f"/api/v1/seller/variants/{ids['v1_id']}/history", headers=seller_h).json()["variant"]["stock_available"]

    # Batch 1: Return 2 units -> estimated refund = 366,667 + 366,667 = 733,334 VND (OP-20)
    rr1 = cust_c.post(
        f"/api/v1/orders/{order_id}/return",
        headers=cust_h,
        json={"reason": "Trả đợt 1 gồm 2 chiếc", "evidence_images": [], "items": [{"order_item_id": oi_id, "quantity": 2}]},
    )
    assert rr1.status_code == 201, rr1.text
    rr1_data = rr1.json()
    rr1_id = rr1_data["id"]
    assert rr1_data["refund_amount"] == 733_334
    assert rr1_data["items"][0]["remaining_quantity"] == 2  # OP-21 before inspection

    assert seller_c.post(f"/api/v1/returns/{rr1_id}/progress", headers=seller_h, json={"action": "authorize", "note": "Gửi về kho Q1"}).status_code == 200
    assert cust_c.post(f"/api/v1/returns/{rr1_id}/progress", headers=cust_h, json={"action": "ship", "note": "GHN-B1"}).status_code == 200
    assert seller_c.post(f"/api/v1/returns/{rr1_id}/progress", headers=seller_h, json={"action": "receive", "note": ""}).status_code == 200

    # TC-19 & TC-20: Inspect 1 good + 1 damaged (OP-22), simulate gateway refund failure!
    insp1 = admin_c.post(
        f"/api/v1/admin/returns/{rr1_id}/resolve",
        headers=admin_h,
        json={
            "action": "approve_refund",
            "inspection_note": "1 chiếc nguyên vẹn nhập kho, 1 chiếc trầy vỏ không nhập kho",
            "simulate_refund_failure": True,
            "items": [{"order_item_id": oi_id, "good_quantity": 1, "note": "1 đạt, 1 hư"}],
        },
    )
    assert insp1.status_code == 200, insp1.text
    insp1_data = insp1.json()
    assert insp1_data["status"] == "approved"
    assert insp1_data["refund_status"] == "failed"
    assert insp1_data["items"][0]["good_quantity"] == 1
    assert insp1_data["items"][0]["damaged_quantity"] == 1
    assert insp1_data["items"][0]["remaining_quantity"] == 0
    refund1_id = insp1_data["refund_id"]

    # Stock increased by ONLY the 1 good unit (not 2)
    stock_after_b1 = seller_c.get(f"/api/v1/seller/variants/{ids['v1_id']}/history", headers=seller_h).json()["variant"]["stock_available"]
    assert stock_after_b1 == stock_before_returns + 1

    # Batch 2 (TC-18): Customer can STILL open return for remaining 1 unit even while Batch 1 refund is failed!
    rr2 = cust_c.post(
        f"/api/v1/orders/{order_id}/return",
        headers=cust_h,
        json={"reason": "Trả nốt chiếc thứ 3 đợt 2", "evidence_images": [], "items": [{"order_item_id": oi_id, "quantity": 1}]},
    )
    assert rr2.status_code == 201, rr2.text
    rr2_id = rr2.json()["id"]
    assert rr2.json()["refund_amount"] == 366_666
    assert 733_334 + 366_666 == 1_100_000  # Exact match with net merchandise total!

    assert seller_c.post(f"/api/v1/returns/{rr2_id}/progress", headers=seller_h, json={"action": "authorize", "note": "Gửi về kho Q1"}).status_code == 200
    assert cust_c.post(f"/api/v1/returns/{rr2_id}/progress", headers=cust_h, json={"action": "ship", "note": "GHN-B2"}).status_code == 200
    assert seller_c.post(f"/api/v1/returns/{rr2_id}/progress", headers=seller_h, json={"action": "receive", "note": ""}).status_code == 200

    insp2 = admin_c.post(
        f"/api/v1/admin/returns/{rr2_id}/resolve",
        headers=admin_h,
        json={
            "action": "approve_refund",
            "inspection_note": "Chiếc thứ 3 nguyên vẹn",
            "simulate_refund_failure": False,
            "items": [{"order_item_id": oi_id, "good_quantity": 1}],
        },
    )
    assert insp2.status_code == 200 and insp2.json()["status"] == "refunded"

    # Before retrying Batch 1 refund, order payment_status must be partially_refunded (only 366,666 succeeded so far)
    ord_mid = cust_c.get(f"/api/v1/orders/{order_id}", headers=cust_h).json()
    assert ord_mid["payment_status"] == "partially_refunded"
    assert ord_mid["refunded_merchandise_amount"] == 366_666

    # TC-20: Retry Batch 1 failed refund -> financial status completes WITHOUT restocking again!
    stock_before_retry = seller_c.get(f"/api/v1/seller/variants/{ids['v1_id']}/history", headers=seller_h).json()["variant"]["stock_available"]
    ret_rf = admin_c.post(f"/api/v1/admin/refunds/{refund1_id}/retry", headers=admin_h, json={"simulate_failure": False, "note": "Cổng thanh toán hoạt động lại"})
    assert ret_rf.status_code == 200 and ret_rf.json()["status"] == "succeeded"

    stock_after_retry = seller_c.get(f"/api/v1/seller/variants/{ids['v1_id']}/history", headers=seller_h).json()["variant"]["stock_available"]
    assert stock_after_retry == stock_before_retry == stock_before_returns + 2

    ord_final = cust_c.get(f"/api/v1/orders/{order_id}", headers=cust_h).json()
    assert ord_final["payment_status"] == "refunded"
    assert ord_final["refunded_merchandise_amount"] == 1_100_000


# ==============================================================================
# PHASE 6: TC-21 .. TC-22 (OP-23, OP-24)
# ==============================================================================


def test_tc21_tc22_valid_and_concurrent_settlement_payout(tmp_path, monkeypatch):
    """TC-21, TC-22 -> OP-23, OP-24: Settlement.net_payout() & Settlement.settle() after partial refund and concurrent payout race."""
    app, Session, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")
    admin1_c, admin1_h = _client_for(app, "admin@bm.vn", "Admin@123")
    admin2_c, admin2_h = _client_for(app, "admin2@bm.vn", "Admin@123")

    # 3 units * 400,000 = 1,200,000; return 1 unit (400,000) -> net merchandise = 800,000; fee 5% = 40,000; net payout = 760,000
    res, _ = _direct_checkout(cust_c, cust_h, address_id=ids["a1_id"], variant_id=ids["v1_id"], quantity=3)
    order_id = res.json()[0]["id"]
    delivered = _deliver_order(seller_c, seller_h, admin1_c, admin1_h, order_id)
    oi_id = delivered["items"][0]["id"]

    rr = cust_c.post(
        f"/api/v1/orders/{order_id}/return",
        headers=cust_h,
        json={"reason": "Trả 1 sản phẩm trước quyết toán", "evidence_images": [], "items": [{"order_item_id": oi_id, "quantity": 1}]},
    ).json()
    assert seller_c.post(f"/api/v1/returns/{rr['id']}/progress", headers=seller_h, json={"action": "authorize", "note": "Kho Q1"}).status_code == 200
    assert cust_c.post(f"/api/v1/returns/{rr['id']}/progress", headers=cust_h, json={"action": "ship", "note": "GHN-21"}).status_code == 200
    assert seller_c.post(f"/api/v1/returns/{rr['id']}/progress", headers=seller_h, json={"action": "receive", "note": ""}).status_code == 200
    assert admin1_c.post(
        f"/api/v1/admin/returns/{rr['id']}/resolve",
        headers=admin1_h,
        json={"action": "approve_refund", "inspection_note": "Đạt chuẩn", "items": [{"order_item_id": oi_id, "good_quantity": 1}]},
    ).status_code == 200

    # Blocked before 7-day return window expires
    early = admin1_c.post(f"/api/v1/admin/orders/{order_id}/payout", headers=admin1_h, json={"note": "Sớm"})
    assert early.status_code == 409

    # Move delivered_at past 7 days
    with Session() as db:
        ord_row = db.get(Order, order_id)
        ord_row.delivered_at = utc_now() - timedelta(days=8)
        db.commit()

    # Check seller statement estimate uses OP-23 (760,000 VND)
    stmt_before = seller_c.get("/api/v1/seller/settlements", headers=seller_h).json()
    pending_row = next(r for r in stmt_before["pending_orders"] if r["order_id"] == order_id)
    assert pending_row["estimated_platform_fee"] == 40_000
    assert pending_row["estimated_net_payout"] == 760_000

    # TC-22: Concurrent payout by 2 admins -> exactly 1 succeeds (200) and 1 gets 409 ALREADY_SETTLED
    def _do_payout(c_obj, h_obj, note_txt):
        return c_obj.post(f"/api/v1/admin/orders/{order_id}/payout", headers=h_obj, json={"note": note_txt})

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_do_payout, admin1_c, admin1_h, "Admin 1 quyết toán")
        f2 = pool.submit(_do_payout, admin2_c, admin2_h, "Admin 2 quyết toán đồng thời")
        p1, p2 = f1.result(), f2.result()

    assert sorted([p1.status_code, p2.status_code]) == [200, 409], (p1.text, p2.text)
    win = p1.json() if p1.status_code == 200 else p2.json()
    assert win["gross_amount"] == 800_000
    assert win["platform_fee"] == 40_000
    assert win["net_payout_amount"] == 760_000


# ==============================================================================
# PHASE 7: TC-23 .. TC-24 (OP-25)
# ==============================================================================


def test_tc23_tc24_edit_review_updates_average_and_blocks_non_author(tmp_path, monkeypatch):
    """TC-23, TC-24 -> OP-25: Review.edit() updates rating/comment/updated_at & product rating_avg, and blocks other customers."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    c1_c, c1_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    c2_c, c2_h = _client_for(app, "c2@bm.vn", "Pass@1234")
    seller_c, seller_h = _client_for(app, "s1@bm.vn", "Pass@1234")
    admin_c, admin_h = _client_for(app, "admin@bm.vn", "Admin@123")

    # Both customers buy & receive p1
    r1, _ = _direct_checkout(c1_c, c1_h, address_id=ids["a1_id"], variant_id=ids["v1_id"], quantity=1)
    r2, _ = _direct_checkout(c2_c, c2_h, address_id=ids["a2_id"], variant_id=ids["v1_id"], quantity=1)
    d1 = _deliver_order(seller_c, seller_h, admin_c, admin_h, r1.json()[0]["id"])
    d2 = _deliver_order(seller_c, seller_h, admin_c, admin_h, r2.json()[0]["id"])

    rev1 = c1_c.post("/api/v1/reviews", headers=c1_h, json={"order_item_id": d1["items"][0]["id"], "rating": 3, "comment": "Tạm ổn lúc mới nhận"})
    rev2 = c2_c.post("/api/v1/reviews", headers=c2_h, json={"order_item_id": d2["items"][0]["id"], "rating": 5, "comment": "Âm thanh rất hay"})
    assert rev1.status_code == 201 and rev2.status_code == 201
    rev1_id = rev1.json()["id"]
    assert rev1.json()["updated_at"] is None

    prod_before = c1_c.get("/api/v1/products/tai-nghe-studio-pro").json()
    assert prod_before["rating_avg"] == 4.0  # (3 + 5) / 2

    # TC-24: Customer 2 cannot edit Customer 1's review
    forbidden = c2_c.patch(f"/api/v1/reviews/{rev1_id}", headers=c2_h, json={"rating": 1, "comment": "Sửa trái phép"})
    assert forbidden.status_code == 403

    # TC-23: Customer 1 edits their review from 3 -> 5 stars (multiple edits supported)
    edited = c1_c.patch(
        f"/api/v1/reviews/{rev1_id}",
        headers=c1_h,
        json={"rating": 5, "comment": "  Sau 1 tuần burn-in âm thanh rất tuyệt vời!  "},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["rating"] == 5
    assert edited.json()["comment"] == "Sau 1 tuần burn-in âm thanh rất tuyệt vời!"
    assert edited.json()["updated_at"] is not None

    prod_after = c1_c.get("/api/v1/products/tai-nghe-studio-pro").json()
    assert prod_after["rating_avg"] == 5.0
    assert prod_after["review_count"] == 2

    ord_detail = c1_c.get(f"/api/v1/orders/{d1['id']}", headers=c1_h).json()
    assert ord_detail["items"][0]["review_id"] == rev1_id
    assert ord_detail["items"][0]["review_rating"] == 5
    assert ord_detail["items"][0]["can_edit_review"] is True


# ==============================================================================
# PHASE 8: TC-25 .. TC-27 (OP-26 .. OP-29)
# ==============================================================================


def test_tc25_tc26_support_ticket_conversation_resolve_and_reopen(tmp_path, monkeypatch):
    """TC-25, TC-26 -> OP-26, OP-27, OP-28: Multi-message thread, admin resolve without duplicate final message, and customer reopen."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    cust_c, cust_h = _client_for(app, "c1@bm.vn", "Pass@1234")
    admin_c, admin_h = _client_for(app, "admin@bm.vn", "Admin@123")

    order_res, _ = _direct_checkout(cust_c, cust_h, address_id=ids["a1_id"], variant_id=ids["v1_id"], quantity=1)
    order_id = order_res.json()[0]["id"]

    t_res = cust_c.post(
        "/api/v1/support/tickets",
        headers=cust_h,
        json={"order_id": order_id, "subject": "Cần xuất hóa đơn VAT", "category": "order", "message": "Cho mình xin hóa đơn điện tử đơn này."},
    )
    assert t_res.status_code == 201, t_res.text
    tid = t_res.json()["id"]
    assert t_res.json()["messages"][0]["is_from_admin"] is False

    # Admin replies in thread -> status becomes waiting_customer
    m_adm = admin_c.post(
        f"/api/v1/support/tickets/{tid}/messages",
        headers=admin_h,
        json={"body": "Bạn vui lòng cung cấp mã số thuế công ty nhé."},
    )
    assert m_adm.status_code == 200
    assert m_adm.json()["status"] == "waiting_customer"
    assert m_adm.json()["messages"][-1]["is_from_admin"] is True

    # Customer replies -> ticket reopens to open for admin attention via OP-26
    m_cus = cust_c.post(
        f"/api/v1/support/tickets/{tid}/messages",
        headers=cust_h,
        json={"body": "MST công ty mình là 0312345678."},
    )
    assert m_cus.status_code == 200
    assert m_cus.json()["status"] == "open"

    # TC-26: Admin resolves ticket via OP-27
    resolved = admin_c.post(
        f"/api/v1/admin/tickets/{tid}/resolve",
        headers=admin_h,
        json={"status": "resolved", "admin_reply": "Đã phát hành và gửi hóa đơn VAT qua email của bạn."},
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["admin_reply"] == "Đã phát hành và gửi hóa đơn VAT qua email của bạn."
    assert len([m for m in resolved.json()["messages"] if m["body"] == "Đã phát hành và gửi hóa đơn VAT qua email của bạn."]) == 1

    # Customer sends follow-up on resolved ticket -> reopens to open via OP-26
    reopened = cust_c.post(
        f"/api/v1/support/tickets/{tid}/messages",
        headers=cust_h,
        json={"body": "Mình cần điều chỉnh thêm địa chỉ công ty trên hóa đơn."},
    )
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "open"


def test_tc27_audit_log_lookup_by_exact_entity_type_and_id(tmp_path, monkeypatch):
    """TC-27 -> OP-29: AuditLog.describes() filters exact entity_type + entity_id (distinguishing '12' vs '123') before limit."""
    app, Session, ids = _build_env(tmp_path, monkeypatch)
    admin_c, admin_h = _client_for(app, "admin@bm.vn", "Admin@123")

    with Session() as db:
        db.add(
            AuditLog(
                actor_id=ids["admin_id"],
                actor_role="admin",
                action="order_custom_check_12",
                entity_type="order",
                entity_id="12",
                detail_json='{"target": 12}',
            )
        )
        db.add(
            AuditLog(
                actor_id=ids["admin_id"],
                actor_role="admin",
                action="order_custom_check_123",
                entity_type="order",
                entity_id="123",
                detail_json='{"target": 123}',
            )
        )
        # Add 25 newer unrelated logs to prove repository filters BEFORE limit!
        for idx in range(25):
            db.add(
                AuditLog(
                    actor_id=ids["admin_id"],
                    actor_role="admin",
                    action=f"product_noise_{idx}",
                    entity_type="product",
                    entity_id=str(500 + idx),
                    detail_json="{}",
                )
            )
        db.commit()

    res_12 = admin_c.get("/api/v1/admin/audit-logs?entity_type=order&entity_id=12&limit=5", headers=admin_h)
    assert res_12.status_code == 200, res_12.text
    logs_12 = res_12.json()
    assert len(logs_12) == 1
    assert logs_12[0]["entity_type"] == "order"
    assert str(logs_12[0]["entity_id"]) == "12"
    assert logs_12[0]["action"] == "order_custom_check_12"

    res_123 = admin_c.get("/api/v1/admin/audit-logs?entity_type=order&entity_id=123&limit=5", headers=admin_h)
    assert res_123.status_code == 200
    logs_123 = res_123.json()
    assert len(logs_123) == 1
    assert str(logs_123[0]["entity_id"]) == "123"


# ==============================================================================
# PHASE 9: TC-28 .. TC-30 (OP-30, OP-31)
# ==============================================================================


def test_tc28_vietnamese_voice_transcript_nfc_and_silent_audio(tmp_path, monkeypatch):
    """TC-28 -> OP-30: VoiceTranscript.normalized_text() normalizes NFD Vietnamese, collapses whitespace/newlines, and handles silence."""
    app, _, _ = _build_env(tmp_path, monkeypatch)
    client = TestClient(app)

    from app.business.services import search_service

    # Decomposed NFD Vietnamese with extra spaces, tabs, and newlines + price & specs
    nfd_raw = unicodedata.normalize("NFD", "  Áo   khoác\n\ngió   đi Đà Lạt\t16GB   dưới  500k  ")
    monkeypatch.setattr(
        search_service,
        "transcribe_audio_bytes",
        lambda raw, filename="voice.webm", content_type=None: (nfd_raw, 2.4, 35, "whisper_local", None),
    )

    wav_bytes = _make_silent_wav_bytes()
    res = client.post(
        "/api/v1/search/transcribe",
        files={"audio": ("voice.wav", wav_bytes, "audio/wav")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    expected = "Áo khoác gió đi Đà Lạt 16GB dưới 500k"
    assert body["transcript"] == expected
    assert unicodedata.is_normalized("NFC", body["transcript"])

    # Silent recording -> empty normalized string without error
    monkeypatch.setattr(
        search_service,
        "transcribe_audio_bytes",
        lambda raw, filename="silent.wav", content_type=None: ("   \n\t  ", 1.0, 12, "whisper_local", None),
    )
    res_silent = client.post(
        "/api/v1/search/transcribe",
        files={"audio": ("silent.wav", wav_bytes, "audio/wav")},
    )
    assert res_silent.status_code == 200
    assert res_silent.json()["transcript"] == ""


def test_tc29_tc30_ambiguous_ai_query_clarification_and_followup_merge(tmp_path, monkeypatch):
    """TC-29, TC-30 -> OP-30, OP-31: Ambiguous AI query triggers requires_clarification() and follow-up preserves previous context."""
    app, _, _ = _build_env(tmp_path, monkeypatch)
    client = TestClient(app)

    # TC-29: Budget-only / vague AI query ("tư vấn mua đồ dưới 500k") lacks concrete product/category -> requires_clarification = True
    r1 = client.post(
        "/api/v1/search/interpret",
        data={"text": unicodedata.normalize("NFD", "  tư vấn   mua đồ  dưới 500k ")},
    )
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    assert d1["requires_clarification"] is True
    assert d1["intent"]["max_price"] == 500_000
    assert d1["intent"]["clarification_needed"]

    # TC-30: Customer supplies follow-up product & color ("áo khoác gió màu đen") while keeping previous_intent (max_price=500,000)!
    r2 = client.post(
        "/api/v1/search/interpret",
        data={
            "text": "áo khoác gió màu đen",
            "previous_intent": json.dumps(d1["intent"], ensure_ascii=False),
        },
    )
    assert r2.status_code == 200, r2.text
    d2 = r2.json()
    assert d2["requires_clarification"] is False
    assert d2["intent"]["clarification_needed"] is None
    assert d2["intent"]["max_price"] == 500_000  # Preserved from first turn!
    assert d2["intent"]["category_slug"] == "thoi-trang"
    assert d2["intent"]["attributes"].get("Màu sắc") == "Đen"

    # Execute merged AI search -> finds "Áo Khoác Gió Đi Đà Lạt Màu Đen" (380,000 VND <= 500,000 VND)
    exec_res = client.post("/api/v1/search", json={"intent": d2["intent"]})
    assert exec_res.status_code == 200, exec_res.text
    exec_data = exec_res.json()
    assert exec_data["requires_clarification"] is False
    assert exec_data["total"] >= 1
    slugs = [item["slug"] for item in exec_data["items"]]
    assert "ao-khoac-gio-da-lat" in slugs
