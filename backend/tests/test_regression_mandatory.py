"""Mandatory concurrency, rollback, boundary, partial-return, and single-SKU filter regression tests."""
import concurrent.futures
import json
import sys
import uuid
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
from app.data.entities.commerce import Order, Refund, Voucher  # noqa: E402
from app.data.entities.user import Address, User  # noqa: E402
from app.main import create_app  # noqa: E402


def _setup_world(tmp_path, monkeypatch):
    from app.business.ai.index_manager import hybrid_index
    from app.core.config import settings

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(hybrid_index, "index_dir", tmp_path / "ai_index")
    monkeypatch.setattr(hybrid_index, "docs_path", tmp_path / "ai_index/docs.json")
    monkeypatch.setattr(hybrid_index, "emb_path", tmp_path / "ai_index/embeddings.npy")
    monkeypatch.setattr(hybrid_index, "_loaded", False)

    db_file = tmp_path / "reg.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 15},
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
        admin = User(email="admin@r.vn", password_hash=hash_password("Admin@123"), full_name="Admin", role="admin")
        c1 = User(email="c1@r.vn", password_hash=hash_password("Pass@1234"), full_name="Khách Một", role="customer")
        c2 = User(email="c2@r.vn", password_hash=hash_password("Pass@1234"), full_name="Khách Hai", role="customer")
        s1 = User(email="s1@r.vn", password_hash=hash_password("Pass@1234"), full_name="Shop Một", role="seller")
        s2 = User(email="s2@r.vn", password_hash=hash_password("Pass@1234"), full_name="Shop Hai", role="seller")
        db.add_all([admin, c1, c2, s1, s2])
        db.flush()

        a1 = Address(user_id=c1.id, recipient_name="Khách Một", phone="0901111111", province="TP. Hồ Chí Minh", district="Quận 1", ward="BN", street_address="10 Lê Lợi", is_default=True)
        a2 = Address(user_id=c2.id, recipient_name="Khách Hai", phone="0902222222", province="Hà Nội", district="CG", ward="DV", street_address="20 Xuân Thủy", is_default=True)
        db.add_all([a1, a2])

        cat_c = Category(slug="quan-ao", name="Quần áo", icon_name="Shirt", default_product_type="clothes", sort_order=1, is_active=True)
        cat_l = Category(slug="laptop", name="Laptop", icon_name="Laptop", default_product_type="laptop", sort_order=2, is_active=True)
        db.add_all([cat_c, cat_l])
        db.flush()

        sh1 = Shop(owner_id=s1.id, slug="shop-mot", name="Shop Một", city="TP. Hồ Chí Minh", status="approved")
        sh2 = Shop(owner_id=s2.id, slug="shop-hai", name="Shop Hai", city="Hà Nội", status="approved")
        db.add_all([sh1, sh2])
        db.flush()

        p1 = Product(
            shop_id=sh1.id,
            category_id=cat_c.id,
            product_type="clothes",
            slug="ao-so-mi-split",
            name="Áo Sơ Mi Hai Biến Thể",
            brand="Việt",
            specs_json='{"Chất liệu": "Cotton", "Kích cỡ": "M, L"}',
            status="approved",
        )
        p2 = Product(
            shop_id=sh2.id,
            category_id=cat_l.id,
            product_type="laptop",
            slug="laptop-nhap-mon",
            name="Laptop Học Tập 14",
            brand="Tech",
            specs_json='{"RAM": "16GB", "Dung lượng": "512GB"}',
            status="approved",
        )
        db.add_all([p1, p2])
        db.flush()
        db.add_all([
            ProductImage(product_id=p1.id, url="/static/a.jpg", alt_text="a", sort_order=0, is_primary=True),
            ProductImage(product_id=p2.id, url="/static/b.jpg", alt_text="b", sort_order=0, is_primary=True),
        ])

        # Split-SKU product on p1:
        # - v1_cheap_oos: size M, 200k, stock=0 -> cheap but size M & out of stock!
        # - v1_m_cheap: size M, 250k, stock=5
        # - v1_l_exp: size L, 600k, stock=10 -> size L & in stock, but price > 300k!
        v1_m_oos = ProductVariant(product_id=p1.id, sku="SM-M-OOS", name="Size M - Xanh", attributes_json='{"size": "M", "color": "Xanh"}', price=200_000, stock_available=0, is_active=True, is_default=False)
        v1_l_exp = ProductVariant(product_id=p1.id, sku="SM-L-EXP", name="Size L - Đen", attributes_json='{"size": "L", "color": "Đen"}', price=600_000, stock_available=10, is_active=True, is_default=True)
        v1_last = ProductVariant(product_id=p1.id, sku="SM-LAST-1", name="Size S - Trắng", attributes_json='{"size": "S", "color": "Trắng"}', price=100_003, stock_available=3, is_active=True, is_default=False)
        v2_main = ProductVariant(product_id=p2.id, sku="LP-16-512", name="16GB/512GB", attributes_json='{"ram": "16GB"}', price=1_000_000, stock_available=5, is_active=True, is_default=True)
        db.add_all([v1_m_oos, v1_l_exp, v1_last, v2_main])
        db.flush()

        # Vouchers: one normal fixed 1000 VND (creates odd remainder when divided across qty=3!), one last-slot voucher
        vc_odd = Voucher(
            shop_id=sh1.id, code="LE1001", title="Giảm lẻ", discount_type="fixed", discount_value=1000,
            min_order_amount=50_000, max_discount_amount=None, usage_limit_total=50, used_count=0,
            usage_limit_per_user=10, starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=10), is_active=True,
        )
        vc_last = Voucher(
            shop_id=sh2.id, code="LAST1", title="Suất cuối", discount_type="fixed", discount_value=50_000,
            min_order_amount=100_000, max_discount_amount=None, usage_limit_total=1, used_count=0,
            usage_limit_per_user=1, starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=10), is_active=True,
        )
        db.add_all([vc_odd, vc_last])
        db.commit()

        ids = {
            "a1": a1.id, "a2": a2.id, "sh1": sh1.id, "sh2": sh2.id,
            "p1": p1.id, "p2": p2.id,
            "v1_m_oos": v1_m_oos.id, "v1_l_exp": v1_l_exp.id, "v1_last": v1_last.id, "v2_main": v2_main.id,
        }

    app = create_app()

    def override_get_db():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    return app, Session, ids


def _client(app, email: str, pw: str = "Pass@1234") -> TestClient:
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    c.headers.update({"X-CSRF-Token": r.json()["csrf_token"]})
    return c


def test_single_sku_combined_filter_and_role_blocks(tmp_path, monkeypatch):
    app, _, ids = _setup_world(tmp_path, monkeypatch)
    anon = TestClient(app)
    # Filtering p1 (which has M@200k stock=0 AND L@600k stock=10) with size=M & in_stock_only=true MUST return 0!
    res_m_stock = anon.get("/api/v1/products", params={"spec_size": "M", "in_stock_only": True}).json()
    assert res_m_stock["total"] == 0
    # Filtering size=L & max_price=300000 MUST return 0 (no single SKU is BOTH size L and <= 300k)!
    res_l_cheap = anon.get("/api/v1/products", params={"spec_size": "L", "max_price": 300000}).json()
    assert res_l_cheap["total"] == 0
    # Filtering size=L & max_price=700000 & in_stock_only=true MUST match!
    res_l_ok = anon.get("/api/v1/products", params={"spec_size": "L", "max_price": 700000, "in_stock_only": True}).json()
    assert res_l_ok["total"] == 1

    # Seller & Admin blocked from buying
    s1 = _client(app, "s1@r.vn")
    adm = _client(app, "admin@r.vn", "Admin@123")
    for cl in (s1, adm):
        assert cl.post("/api/v1/cart/items", json={"variant_id": ids["v1_l_exp"], "quantity": 1}).status_code == 403
        assert cl.post("/api/v1/checkout", json={"buy": f"{ids['v1_l_exp']}:1", "address_id": ids["a1"], "payment_method": "cod", "idempotency_key": uuid.uuid4().hex}).status_code == 403


def test_concurrent_voucher_and_cancel_vs_handover_races(tmp_path, monkeypatch):
    app, Session, ids = _setup_world(tmp_path, monkeypatch)
    c1 = _client(app, "c1@r.vn")
    c2 = _client(app, "c2@r.vn")
    s2 = _client(app, "s2@r.vn")

    # Race 1: Two buyers compete for the single LAST1 voucher slot on sh2
    def buy_with_last_voucher(cl, addr):
        return cl.post("/api/v1/checkout", json={
            "buy": f"{ids['v2_main']}:1",
            "address_id": addr,
            "payment_method": "cod",
            "shop_vouchers": {str(ids["sh2"]): "LAST1"},
            "idempotency_key": f"v-race-{uuid.uuid4().hex}",
        })

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        r1, r2 = ex.submit(buy_with_last_voucher, c1, ids["a1"]).result(), ex.submit(buy_with_last_voucher, c2, ids["a2"]).result()
    assert sorted([r1.status_code, r2.status_code]) == [201, 409]

    # Race 2: Multi-shop rollback when sh2 voucher fails after sh1 reservation; plus idempotency changed-payload -> 409
    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v1_last"], "quantity": 1}).status_code == 200
    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v2_main"], "quantity": 1}).status_code == 200
    fail_multi = c1.post("/api/v1/checkout", json={
        "address_id": ids["a1"],
        "payment_method": "cod",
        "shop_vouchers": {str(ids["sh2"]): "LAST1"},  # already exhausted!
        "idempotency_key": "idem-key-payload-test",
    })
    assert fail_multi.status_code == 409
    with Session() as db:
        assert db.get(ProductVariant, ids["v1_last"]).stock_available == 3  # rolled back completely!

    ok_idem = c1.post("/api/v1/checkout", json={
        "buy": f"{ids['v1_last']}:1",
        "address_id": ids["a1"],
        "payment_method": "cod",
        "idempotency_key": "idem-key-stable",
    })
    assert ok_idem.status_code == 201
    # Reusing same idempotency_key with different payload -> 409!
    diff_idem = c1.post("/api/v1/checkout", json={
        "buy": f"{ids['v1_last']}:2",
        "address_id": ids["a1"],
        "payment_method": "cod",
        "idempotency_key": "idem-key-stable",
    })
    assert diff_idem.status_code == 409
    assert diff_idem.json()["code"] == "IDEMPOTENCY_CONFLICT"

    # Race 3: Concurrent customer cancel vs seller handover on a packing order
    ord_race = c2.post("/api/v1/checkout", json={
        "buy": f"{ids['v2_main']}:1",
        "address_id": ids["a2"],
        "payment_method": "cod",
        "idempotency_key": "cancel-vs-handover",
    }).json()[0]
    assert s2.post(f"/api/v1/seller/orders/{ord_race['id']}/confirm").status_code == 200
    assert s2.post(f"/api/v1/seller/orders/{ord_race['id']}/pack").status_code == 200

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        fc = ex.submit(lambda: c2.post(f"/api/v1/orders/{ord_race['id']}/cancel", json={"reason": "Hủy gấp"}).status_code)
        fh = ex.submit(lambda: s2.post(f"/api/v1/seller/orders/{ord_race['id']}/handover", json={"tracking_code": "BMX-RACE"}).status_code)
        codes = sorted([fc.result(), fh.result()])
    assert codes == [200, 409]


def test_payment_retry_window_late_payment_and_cart_snapshot_cleanup(tmp_path, monkeypatch):
    app, Session, ids = _setup_world(tmp_path, monkeypatch)
    c1 = _client(app, "c1@r.vn")
    adm = _client(app, "admin@r.vn", "Admin@123")

    # Add two items to cart -> checkout one failing & check edited cart preservation when paid
    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v1_l_exp"], "quantity": 1}).status_code == 200
    ci_id = c1.get("/api/v1/cart").json()["groups"][0]["items"][0]["id"]

    # 1. Online payment fails -> resources released, cart preserved, can retry within 15m keeping SAME order_code!
    failed_ord = c1.post("/api/v1/checkout", json={
        "address_id": ids["a1"],
        "payment_method": "online",
        "online_outcome": "failed",
        "idempotency_key": "retry-flow-1",
    }).json()[0]
    assert failed_ord["payment_status"] == "failed"
    assert failed_ord["can_retry_payment"] is True
    assert len(c1.get("/api/v1/cart").json()["groups"]) == 1  # cart item preserved!
    with Session() as db:
        assert db.get(ProductVariant, ids["v1_l_exp"]).stock_available == 10  # released on failure!

    # Customer edits cart item qty to 2 BEFORE retrying failed order -> paid retry removes ONLY matching snapshot (qty 1), so edited qty=2 stays!
    assert c1.patch(f"/api/v1/cart/items/{ci_id}", json={"quantity": 2}).status_code == 200
    retried = c1.post(f"/api/v1/orders/{failed_ord['id']}/payments/retry", json={"online_outcome": "paid"})
    assert retried.status_code == 200
    retried_body = retried.json()
    assert retried_body["order_code"] == failed_ord["order_code"]
    assert retried_body["payment_status"] == "paid"
    assert len(retried_body["payment_attempts"]) == 2
    assert c1.get("/api/v1/cart").json()["groups"][0]["items"][0]["quantity"] == 2  # modified line untouched!

    # 2. Unknown payment -> retry MUST be blocked; cancelling + late payment creates refund & keeps cancelled!
    unk = c1.post("/api/v1/checkout", json={
        "buy": f"{ids['v2_main']}:1",
        "address_id": ids["a1"],
        "payment_method": "online",
        "online_outcome": "unknown",
        "idempotency_key": "unknown-late-1",
    }).json()[0]
    assert unk["can_retry_payment"] is False
    assert c1.post(f"/api/v1/orders/{unk['id']}/payments/retry", json={"online_outcome": "paid"}).status_code == 409
    assert c1.post(f"/api/v1/orders/{unk['id']}/cancel", json={"reason": "Hủy khi đang chờ"}).status_code == 200
    late = adm.post(f"/api/v1/admin/orders/{unk['id']}/reconcile-payment", json={"outcome": "paid", "note": "Cổng báo trễ"}).json()
    assert late["order_status"] == "cancelled"
    assert late["payment_status"] == "refunded"
    assert any(rf["trigger_type"] == "late_payment" and rf["status"] == "succeeded" for rf in late["refunds"])

    # 3. Expired (>15m) failed order -> retry blocked with 409
    exp_ord = c1.post("/api/v1/checkout", json={
        "buy": f"{ids['v1_l_exp']}:1",
        "address_id": ids["a1"],
        "payment_method": "online",
        "online_outcome": "failed",
        "idempotency_key": "expired-retry-1",
    }).json()[0]
    with Session() as db:
        o = db.get(Order, exp_ord["id"])
        o.created_at = utc_now() - timedelta(minutes=16)
        db.commit()
    assert c1.post(f"/api/v1/orders/{exp_ord['id']}/payments/retry", json={"online_outcome": "paid"}).status_code == 409


def test_failed_delivery_partial_returns_boundary_and_payout_race(tmp_path, monkeypatch):
    app, Session, ids = _setup_world(tmp_path, monkeypatch)
    c1 = _client(app, "c1@r.vn")
    s1 = _client(app, "s1@r.vn")
    adm = _client(app, "admin@r.vn", "Admin@123")

    # Part A: Failed delivery -> return_to_sender does NOT restock; Seller inspect restocks ONLY good_qty & refunds shipping fee!
    o_fail = c1.post("/api/v1/checkout", json={
        "buy": f"{ids['v1_l_exp']}:2",
        "address_id": ids["a1"],
        "payment_method": "online",
        "online_outcome": "paid",
        "idempotency_key": "fail-deliv-1",
    }).json()[0]
    for act in ("confirm", "pack", "handover"):
        assert s1.post(f"/api/v1/seller/orders/{o_fail['id']}/{act}").status_code == 200
    assert adm.post(f"/api/v1/admin/orders/{o_fail['id']}/simulate-shipment", json={"outcome": "delivery_failed", "note": "Khách hẹn lại"}).status_code == 200
    with Session() as db:
        assert db.get(ProductVariant, ids["v1_l_exp"]).stock_available == 8  # NOT restocked yet!
    assert adm.post(f"/api/v1/admin/orders/{o_fail['id']}/simulate-shipment", json={"outcome": "return_to_sender"}).status_code == 200
    with Session() as db:
        assert db.get(ProductVariant, ids["v1_l_exp"]).stock_available == 8  # still NOT restocked!
    oi_fail_id = o_fail["items"][0]["id"]
    rec_res = s1.post(f"/api/v1/seller/orders/{o_fail['id']}/receive-failed-return", json={
        "items": [{"order_item_id": oi_fail_id, "good_quantity": 1}],
        "note": "1 đạt, 1 móp hộp",
    }).json()
    assert rec_res["shipment_status"] == "returned_to_seller"
    assert rec_res["refunds"][0]["shipping_amount"] == o_fail["shipping_fee"]
    with Session() as db:
        assert db.get(ProductVariant, ids["v1_l_exp"]).stock_available == 9  # +1 good only!

    # Part B: Multi-batch sequential partial return with odd remainder + failed refund retry + exact 7d boundary!
    # Order qty=3 * 100,003 - 1,000 voucher = 299,009 net -> 299,009 // 3 = 99,669 rem 2 -> units: 99,670, 99,670, 99,669
    o_ret = c1.post("/api/v1/checkout", json={
        "buy": f"{ids['v1_last']}:3",
        "address_id": ids["a1"],
        "payment_method": "online",
        "online_outcome": "paid",
        "shop_vouchers": {str(ids["sh1"]): "LE1001"},
        "idempotency_key": "seq-partial-1",
    }).json()[0]
    assert o_ret["subtotal"] == 300_009 and o_ret["voucher_discount"] == 1_000
    oi_id = o_ret["items"][0]["id"]
    for act in ("confirm", "pack", "handover"):
        assert s1.post(f"/api/v1/seller/orders/{o_ret['id']}/{act}").status_code == 200
    assert adm.post(f"/api/v1/admin/orders/{o_ret['id']}/simulate-shipment", json={"outcome": "delivered"}).status_code == 200

    # Batch 1: return 1 unit; attempt creating a 2nd concurrent open return -> blocked with 409!
    rr1 = c1.post(f"/api/v1/orders/{o_ret['id']}/return", json={"reason": "Trả đợt 1 (1 chiếc)", "items": [{"order_item_id": oi_id, "quantity": 1}]})
    assert rr1.status_code == 201
    rr1_id = rr1.json()["id"]
    assert c1.post(f"/api/v1/orders/{o_ret['id']}/return", json={"reason": "Mở song song", "items": [{"order_item_id": oi_id, "quantity": 1}]}).status_code == 409
    assert s1.post(f"/api/v1/returns/{rr1_id}/progress", json={"action": "authorize", "note": "Kho HCM"}).status_code == 200
    assert c1.post(f"/api/v1/returns/{rr1_id}/progress", json={"action": "ship", "note": "RET-1"}).status_code == 200
    assert s1.post(f"/api/v1/returns/{rr1_id}/progress", json={"action": "receive", "note": ""}).status_code == 200
    res1 = adm.post(f"/api/v1/admin/returns/{rr1_id}/resolve", json={
        "action": "approve_refund", "inspection_note": "Đạt 1",
        "items": [{"order_item_id": oi_id, "good_quantity": 1}],
        "simulate_refund_failure": True,
    }).json()
    assert res1["refund_amount"] == 99_670  # first unit gets +1 remainder!
    # Retry failed refund -> succeeds!
    rf_id = c1.get(f"/api/v1/orders/{o_ret['id']}").json()["refunds"][0]["id"]
    assert adm.post(f"/api/v1/admin/refunds/{rf_id}/retry", json={"simulate_failure": False}).json()["status"] == "succeeded"

    # Over-return remaining (only 2 left, asking for 3) -> 409!
    assert c1.post(f"/api/v1/orders/{o_ret['id']}/return", json={"reason": "Trả vượt số", "items": [{"order_item_id": oi_id, "quantity": 3}]}).status_code == 409

    # Window boundary check: set delivered_at to 7 days + 2 seconds ago -> MUST fail with 409 RETURN_WINDOW_EXPIRED
    with Session() as db:
        o_db = db.get(Order, o_ret["id"])
        o_db.delivered_at = utc_now() - timedelta(days=7, seconds=2)
        db.commit()
    expired_ret = c1.post(f"/api/v1/orders/{o_ret['id']}/return", json={"reason": "Quá hạn 2s", "items": [{"order_item_id": oi_id, "quantity": 1}]})
    assert expired_ret.status_code == 409
    assert expired_ret.json()["code"] == "RETURN_WINDOW_EXPIRED"

    # Set delivered_at to 6 days 23 hours 59 min 55 sec (within 7d!) -> Batch 2 return 2 units succeeds & sums exact 299,009!
    with Session() as db:
        o_db = db.get(Order, o_ret["id"])
        o_db.delivered_at = utc_now() - timedelta(days=6, hours=23, minutes=59, seconds=55)
        db.commit()
    rr2 = c1.post(f"/api/v1/orders/{o_ret['id']}/return", json={"reason": "Trả đợt 2 (2 chiếc cuối)", "items": [{"order_item_id": oi_id, "quantity": 2}]})
    assert rr2.status_code == 201
    rr2_id = rr2.json()["id"]
    assert s1.post(f"/api/v1/returns/{rr2_id}/progress", json={"action": "authorize", "note": "Kho HCM"}).status_code == 200
    assert c1.post(f"/api/v1/returns/{rr2_id}/progress", json={"action": "ship", "note": "RET-2"}).status_code == 200
    assert s1.post(f"/api/v1/returns/{rr2_id}/progress", json={"action": "receive", "note": ""}).status_code == 200
    res2 = adm.post(f"/api/v1/admin/returns/{rr2_id}/resolve", json={
        "action": "approve_refund", "inspection_note": "Đạt 2",
        "items": [{"order_item_id": oi_id, "good_quantity": 2}],
    }).json()
    assert res1["refund_amount"] + res2["refund_amount"] == 299_009

    # Part C: Concurrent return request vs settlement payout at window boundary -> mutually exclusive!
    o_race = c1.post("/api/v1/checkout", json={
        "buy": f"{ids['v2_main']}:1",
        "address_id": ids["a1"],
        "payment_method": "online",
        "online_outcome": "paid",
        "idempotency_key": "ret-vs-payout-1",
    }).json()[0]
    s2 = _client(app, "s2@r.vn")
    for act in ("confirm", "pack", "handover"):
        assert s2.post(f"/api/v1/seller/orders/{o_race['id']}/{act}").status_code == 200
    assert adm.post(f"/api/v1/admin/orders/{o_race['id']}/simulate-shipment", json={"outcome": "delivered"}).status_code == 200
    with Session() as db:
        o_db = db.get(Order, o_race["id"])
        o_db.delivered_at = utc_now() - timedelta(days=7, seconds=5)
        db.commit()
    r_pay = adm.post(f"/api/v1/admin/orders/{o_race['id']}/payout", json={"note": "Đủ hạn"})
    assert r_pay.status_code == 200
    # Return after payout MUST be blocked (ALREADY_SETTLED -> 409)
    r_late_ret = c1.post(f"/api/v1/orders/{o_race['id']}/return", json={"reason": "Trả sau payout", "items": []})
    assert r_late_ret.status_code == 409



def test_seller_catalog_product_types(tmp_path, monkeypatch):
    app, _, ids = _setup_world(tmp_path, monkeypatch)
    seller = _client(app, "s1@r.vn")
    category = seller.get("/api/v1/categories").json()[0]["id"]
    specs_by_type = {
        "book": {"isbn": "9780132350884", "author": "Robert Martin"},
        "electronics": {"warranty_months": "12"},
        "clothes": {"material": "Cotton", "size": "M"},
        "shoes": {"size": "42"},
        "laptop": {"ram": "16GB", "storage": "512GB"},
        "mobile": {"screen_size": "6 inch", "battery": "4000mAh"},
        "headphone": {"connection_type": "Bluetooth"},
        "smartphone": {"os": "Android", "screen_size": "6 inch"},
        "feature_phone": {"standby_days": "14"},
    }
    for kind, specs in specs_by_type.items():
        payload = {
            "category_id": category, "name": f"Sản phẩm {kind}", "product_type": kind,
            "specs": specs, "image_urls": ["/static/test.jpg"],
            "variants": [{"name": "Bản chuẩn", "sku": f"SP-{kind.upper().replace('_', '-')}",
                          "price": 200000, "stock_available": 5, "is_default": True}],
        }
        res = seller.post("/api/v1/seller/products", json=payload)
        assert res.is_success, (kind, res.text)
        assert res.json()["product_type"] == kind
        assert res.json()["specs"]


def test_deliveries_change_quote_tier_and_allow_review_and_support(tmp_path, monkeypatch):
    app, _, ids = _setup_world(tmp_path, monkeypatch)
    customer = _client(app, "c1@r.vn")
    seller = _client(app, "s2@r.vn")
    admin = _client(app, "admin@r.vn", "Admin@123")
    selection = {"buy": f"{ids['v2_main']}:1", "address_id": ids["a1"]}

    def quote():
        result = customer.post("/api/v1/checkout/quote", json=selection)
        assert result.is_success, result.text
        return result.json()

    def delivered(key):
        result = customer.post("/api/v1/checkout", json={
            **selection, "payment_method": "online", "online_outcome": "paid", "idempotency_key": key,
        })
        assert result.status_code == 201, result.text
        order = result.json()[0]
        oid = order["id"]
        for act in ("confirm", "pack", "handover"):
            assert seller.post(f"/api/v1/seller/orders/{oid}/{act}").is_success
        assert admin.post(f"/api/v1/admin/orders/{oid}/simulate-shipment",
                          json={"outcome": "delivered"}).is_success
        return order

    assert quote()["customer_tier"] == "new"
    first = delivered("first-delivery")
    assert quote()["customer_tier"] == "regular"
    assert seller.put(f"/api/v1/seller/variants/{ids['v2_main']}", json={"price": 9_000_000}).is_success
    delivered("second-delivery")
    vip = quote()
    assert vip["customer_tier"] == "vip"
    assert vip["net_valid_spend_365d"] == 10_000_000
    assert vip["total_vip_shipping_discount"] == 20_000

    review = {"order_item_id": first["items"][0]["id"], "rating": 5, "comment": "Giao đúng mẫu"}
    assert customer.post("/api/v1/reviews", json=review).status_code == 201
    assert customer.post("/api/v1/reviews", json=review).status_code == 409
    ticket = customer.post("/api/v1/support/tickets", json={
        "order_id": first["id"], "subject": "Bảo hành", "message": "Xin phiếu bảo hành",
    })
    assert ticket.status_code == 201, ticket.text
    reply = admin.post(f"/api/v1/support/tickets/{ticket.json()['id']}/messages",
                       json={"body": "Đã gửi phiếu bảo hành"})
    assert reply.is_success, reply.text
    assert reply.json()["status"] == "waiting_customer"
