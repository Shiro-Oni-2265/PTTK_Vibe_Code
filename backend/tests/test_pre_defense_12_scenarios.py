"""12 mandatory pre-defense regression scenarios (TEST-01 through TEST-12) covering BUG-01..BUG-18 and 7 role stats."""
import concurrent.futures
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.business.services.order_service import OrderService  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.core.time_utils import utc_now  # noqa: E402
from app.data.database import Base, get_db  # noqa: E402
from app.data.entities.catalog import Category, Product, ProductImage, ProductVariant, Shop  # noqa: E402
from app.data.entities.commerce import Order, SupportTicket, Voucher  # noqa: E402
from app.data.entities.user import Address, User  # noqa: E402
from app.main import create_app  # noqa: E402


def _build_env(tmp_path, monkeypatch):
    from app.business.ai.index_manager import hybrid_index
    from app.core.config import settings

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(hybrid_index, "index_dir", tmp_path / "ai_index")
    monkeypatch.setattr(hybrid_index, "docs_path", tmp_path / "ai_index/docs.json")
    monkeypatch.setattr(hybrid_index, "emb_path", tmp_path / "ai_index/embeddings.npy")
    monkeypatch.setattr(hybrid_index, "_loaded", False)

    db_file = tmp_path / "defense12.db"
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
        admin = User(email="admin@bm.vn", password_hash=hash_password("Admin@123"), full_name="Quản Trị Một", role="admin")
        admin2 = User(email="admin2@bm.vn", password_hash=hash_password("Admin@123"), full_name="Quản Trị Hai", role="admin")
        c1 = User(email="c1@bm.vn", password_hash=hash_password("Pass@1234"), full_name="Nguyễn Văn Khách", role="customer")
        c2 = User(email="c2@bm.vn", password_hash=hash_password("Pass@1234"), full_name="Trần Thị Mua", role="customer")
        s1 = User(email="s1@bm.vn", password_hash=hash_password("Pass@1234"), full_name="Chủ Shop Một", role="seller")
        s2 = User(email="s2@bm.vn", password_hash=hash_password("Pass@1234"), full_name="Chủ Shop Hai", role="seller")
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
            province="Hà Nội",
            district="Cầu Giấy",
            ward="Dịch Vọng",
            street_address="88 Xuân Thủy",
            is_default=True,
        )
        db.add_all([a1, a2])

        cat_elec = Category(slug="dien-tu", name="Điện tử", icon_name="Cpu", default_product_type="electronics", sort_order=1, is_active=True)
        cat_cloth = Category(slug="quan-ao", name="Quần áo", icon_name="Shirt", default_product_type="clothes", sort_order=2, is_active=True)
        cat_book = Category(slug="sach", name="Sách", icon_name="Book", default_product_type="book", sort_order=3, is_active=True)
        db.add_all([cat_elec, cat_cloth, cat_book])
        db.flush()

        sh1 = Shop(owner_id=s1.id, slug="shop-mot", name="Shop Một HCM", city="TP. Hồ Chí Minh", status="approved", approved_by=admin.id, approved_at=now)
        sh2 = Shop(owner_id=s2.id, slug="shop-hai", name="Shop Hai HN", city="Hà Nội", status="approved", approved_by=admin.id, approved_at=now)
        db.add_all([sh1, sh2])
        db.flush()

        p_600 = Product(
            shop_id=sh1.id,
            category_id=cat_elec.id,
            product_type="headphone",
            slug="tai-nghe-600k",
            name="Tai Nghe Studio 600K",
            brand="AudioVN",
            specs_json='{"Kiểu kết nối": "Bluetooth 5.3 / USB-C", "Bảo hành": "12 tháng"}',
            status="approved",
            approved_at=now,
        )
        p_400 = Product(
            shop_id=sh1.id,
            category_id=cat_elec.id,
            product_type="electronics",
            slug="loa-mini-400k",
            name="Loa Mini 400K",
            brand="AudioVN",
            specs_json='{"Bảo hành": "12 tháng"}',
            status="approved",
            approved_at=now,
        )
        p_vip = Product(
            shop_id=sh1.id,
            category_id=cat_elec.id,
            product_type="laptop",
            slug="laptop-vip-pro",
            name="Laptop VIP Pro 16GB",
            brand="TechVN",
            specs_json='{"RAM": "16GB", "Dung lượng": "512GB"}',
            status="approved",
            approved_at=now,
        )
        p_s2 = Product(
            shop_id=sh2.id,
            category_id=cat_book.id,
            product_type="book",
            slug="sach-kien-truc-phan-mem",
            name="Sách Kiến Trúc Phần Mềm",
            brand="NXB Trẻ",
            specs_json='{"ISBN": "9786041234567", "Tác giả": "Nguyễn Văn A"}',
            status="approved",
            approved_at=now,
        )
        db.add_all([p_600, p_400, p_vip, p_s2])
        db.flush()

        for prod in (p_600, p_400, p_vip, p_s2):
            db.add(ProductImage(product_id=prod.id, url="/static/demo.jpg", alt_text=prod.name, sort_order=0, is_primary=True))

        v_600 = ProductVariant(product_id=p_600.id, sku="HP-600K", name="Đen", attributes_json='{"color": "Đen"}', price=600_000, stock_available=20, is_active=True, is_default=True)
        v_400 = ProductVariant(product_id=p_400.id, sku="SPK-400K", name="Trắng", attributes_json='{"color": "Trắng"}', price=400_000, stock_available=20, is_active=True, is_default=True)
        v_vip_4m = ProductVariant(product_id=p_vip.id, sku="LP-4M", name="Bản 4M", attributes_json='{"ram": "16GB", "storage": "512GB"}', price=4_000_000, stock_available=10, is_active=True, is_default=True)
        v_vip_6m2 = ProductVariant(product_id=p_vip.id, sku="LP-6M2", name="Bản 6.2M", attributes_json='{"ram": "16GB", "storage": "512GB"}', price=6_200_000, stock_available=10, is_active=True, is_default=False)
        v_s2_book = ProductVariant(product_id=p_s2.id, sku="BK-300K", name="Bìa mềm", attributes_json="{}", price=300_000, stock_available=15, is_active=True, is_default=True)
        db.add_all([v_600, v_400, v_vip_4m, v_vip_6m2, v_s2_book])
        db.flush()

        vc_odd = Voucher(
            shop_id=sh1.id,
            code="ODD30001",
            title="Giảm lẻ 30.001đ",
            discount_type="fixed",
            discount_value=30_001,
            min_order_amount=500_000,
            max_discount_amount=None,
            usage_limit_total=20,
            used_count=0,
            usage_limit_per_user=10,
            starts_at=now - timedelta(days=1),
            ends_at=now + timedelta(days=15),
            is_active=True,
        )
        vc_pct = Voucher(
            shop_id=sh2.id,
            code="S2PCT10",
            title="Giảm 10%",
            discount_type="percent",
            discount_value=10,
            min_order_amount=100_000,
            max_discount_amount=100_000,
            usage_limit_total=2,
            used_count=0,
            usage_limit_per_user=2,
            starts_at=now - timedelta(days=1),
            ends_at=now + timedelta(days=15),
            is_active=True,
        )
        db.add_all([vc_odd, vc_pct])
        db.commit()

        ids = {
            "admin": admin.id,
            "admin2": admin2.id,
            "c1": c1.id,
            "c2": c2.id,
            "s1": s1.id,
            "s2": s2.id,
            "a1": a1.id,
            "a2": a2.id,
            "sh1": sh1.id,
            "sh2": sh2.id,
            "cat_elec": cat_elec.id,
            "cat_cloth": cat_cloth.id,
            "cat_book": cat_book.id,
            "p_600": p_600.id,
            "p_400": p_400.id,
            "p_vip": p_vip.id,
            "p_s2": p_s2.id,
            "v_600": v_600.id,
            "v_400": v_400.id,
            "v_vip_4m": v_vip_4m.id,
            "v_vip_6m2": v_vip_6m2.id,
            "v_s2_book": v_s2_book.id,
            "vc_odd": vc_odd.id,
            "vc_pct": vc_pct.id,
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


def _login(app, email: str, pw: str = "Pass@1234") -> TestClient:
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    c.headers.update({"X-CSRF-Token": r.json()["csrf_token"]})
    return c


def _deliver_order(seller: TestClient, admin: TestClient, order_id: int) -> dict:
    assert seller.post(f"/api/v1/seller/orders/{order_id}/confirm", json={}).status_code == 200
    assert seller.post(f"/api/v1/seller/orders/{order_id}/pack", json={}).status_code == 200
    assert seller.post(f"/api/v1/seller/orders/{order_id}/handover", json={"tracking_code": f"BMX-{order_id:04d}"}).status_code == 200
    r = admin.post(f"/api/v1/admin/orders/{order_id}/simulate-shipment", json={"outcome": "delivered"})
    assert r.status_code == 200, r.text
    return r.json()


def _progress_return_to_received(buyer: TestClient, seller: TestClient, return_id: int) -> None:
    assert seller.post(f"/api/v1/returns/{return_id}/progress", json={"action": "authorize", "note": "Gửi về kho Q1"}).status_code == 200
    assert buyer.post(f"/api/v1/returns/{return_id}/progress", json={"action": "ship", "note": f"RET-{return_id}"}).status_code == 200
    assert seller.post(f"/api/v1/returns/{return_id}/progress", json={"action": "receive", "note": "Đã nhận đủ kiện"}).status_code == 200


def test_01_sequential_return_after_failed_refund_and_status_separation(tmp_path, monkeypatch):
    """TEST-01: 1.2M order with Batch 1 (600k) failed refund allows Batch 2 (600k) -> partially_refunded -> retry -> refunded."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    c1 = _login(app, "c1@bm.vn")
    s1 = _login(app, "s1@bm.vn")
    adm = _login(app, "admin@bm.vn", "Admin@123")

    # Buy 2 x 600,000 VND = 1,200,000 VND merchandise
    co = c1.post(
        "/api/v1/checkout",
        json={
            "buy": f"{ids['v_600']}:2",
            "address_id": ids["a1"],
            "payment_method": "online",
            "online_outcome": "paid",
            "idempotency_key": f"t01-{uuid.uuid4().hex}",
        },
    )
    assert co.status_code == 201, co.text
    oid = co.json()[0]["id"]
    oi_id = co.json()[0]["items"][0]["id"]
    _deliver_order(s1, adm, oid)

    # Batch 1: return 1 unit (600k), simulate refund gateway failure
    rr1 = c1.post(
        f"/api/v1/orders/{oid}/return",
        json={"reason": "Tai nghe chiếc 1 bị rè nhẹ bên trái", "evidence_images": [], "items": [{"order_item_id": oi_id, "quantity": 1}]},
    )
    assert rr1.status_code == 201, rr1.text
    rid1 = rr1.json()["id"]
    _progress_return_to_received(c1, s1, rid1)

    res1 = adm.post(
        f"/api/v1/admin/returns/{rid1}/resolve",
        json={
            "action": "approve_refund",
            "inspection_note": "Đạt chuẩn nhưng cổng hoàn tiền lỗi tạm thời",
            "items": [{"order_item_id": oi_id, "good_quantity": 1}],
            "simulate_refund_failure": True,
        },
    )
    assert res1.status_code == 200, res1.text
    assert res1.json()["status"] == "approved"
    assert res1.json()["refund_status"] == "failed"
    assert res1.json()["can_retry_refund"] is True
    ref1_id = res1.json()["refund_id"]

    # Order must still be 'paid' (0 succeeded refunds) and allow Batch 2 for the remaining 1 unit!
    o_after_b1 = c1.get(f"/api/v1/orders/{oid}").json()
    assert o_after_b1["payment_status"] == "paid"
    assert o_after_b1["order_status"] == "delivered"
    assert o_after_b1["failed_refund_amount"] == 600_000
    assert o_after_b1["refunded_merchandise_amount"] == 0
    assert o_after_b1["items"][0]["approved_return_qty"] == 1
    assert o_after_b1["items"][0]["refunded_qty"] == 0
    assert o_after_b1["items"][0]["returnable_qty"] == 1
    assert o_after_b1["can_return"] is True

    # Batch 2: return remaining 1 unit (600k) while Batch 1 refund is STILL failed
    rr2 = c1.post(
        f"/api/v1/orders/{oid}/return",
        json={"reason": "Trả nốt chiếc thứ 2 trong hạn 7 ngày", "evidence_images": [], "items": [{"order_item_id": oi_id, "quantity": 1}]},
    )
    assert rr2.status_code == 201, rr2.text
    rid2 = rr2.json()["id"]
    _progress_return_to_received(c1, s1, rid2)

    res2 = adm.post(
        f"/api/v1/admin/returns/{rid2}/resolve",
        json={
            "action": "approve_refund",
            "inspection_note": "Chiếc 2 đạt chuẩn, hoàn tiền thành công",
            "items": [{"order_item_id": oi_id, "good_quantity": 1}],
            "simulate_refund_failure": False,
        },
    )
    assert res2.status_code == 200, res2.text
    assert res2.json()["status"] == "refunded"
    assert res2.json()["refund_status"] == "succeeded"

    # Stage 1 acceptance criterion: 1.2M order with one 600k failed & one 600k succeeded -> partially_refunded!
    o_after_b2 = c1.get(f"/api/v1/orders/{oid}").json()
    assert o_after_b2["payment_status"] == "partially_refunded"
    assert o_after_b2["order_status"] == "delivered"
    assert o_after_b2["refunded_merchandise_amount"] == 600_000
    assert o_after_b2["failed_refund_amount"] == 600_000
    assert o_after_b2["remaining_merchandise_amount"] == 600_000
    assert o_after_b2["items"][0]["returnable_qty"] == 0

    # Retry Batch 1 failed refund -> transitions Batch 1 to refunded and Order to refunded + returned
    retry_r = adm.post(f"/api/v1/admin/refunds/{ref1_id}/retry", json={"simulate_failure": False})
    assert retry_r.status_code == 200, retry_r.text
    assert retry_r.json()["status"] == "succeeded"

    o_final = c1.get(f"/api/v1/orders/{oid}").json()
    assert o_final["payment_status"] == "refunded"
    assert o_final["order_status"] == "returned"
    assert o_final["refunded_merchandise_amount"] == 1_200_000
    assert o_final["failed_refund_amount"] == 0
    assert o_final["remaining_merchandise_amount"] == 0
    assert all(r["status"] == "refunded" for r in o_final["return_requests"])


def test_02_multiple_failed_refunds_out_of_order_concurrent_retry_and_inspection_validation(tmp_path, monkeypatch):
    """TEST-02: Odd voucher remainder across 3 failed refunds, inspection validation, out-of-order & concurrent retry, payout lock."""
    app, Session, ids = _build_env(tmp_path, monkeypatch)
    c1 = _login(app, "c1@bm.vn")
    s1 = _login(app, "s1@bm.vn")
    adm = _login(app, "admin@bm.vn", "Admin@123")

    # 3 x 400,000 = 1,200,000 - voucher 30,001 = 1,169,999 net merchandise
    co = c1.post(
        "/api/v1/checkout",
        json={
            "buy": f"{ids['v_400']}:3",
            "address_id": ids["a1"],
            "payment_method": "online",
            "online_outcome": "paid",
            "shop_vouchers": {str(ids["sh1"]): "ODD30001"},
            "idempotency_key": f"t02-{uuid.uuid4().hex}",
        },
    )
    assert co.status_code == 201, co.text
    oid = co.json()[0]["id"]
    oi_id = co.json()[0]["items"][0]["id"]
    _deliver_order(s1, adm, oid)

    # Backdate delivered_at by 6 days (still inside 7d return window)
    with Session() as db:
        o_rec = db.get(Order, oid)
        o_rec.delivered_at = utc_now() - timedelta(days=6)
        db.commit()

    stock_before_returns = adm.get(f"/api/v1/products/{ids['p_400']}").json()["variants"][0]["stock_available"]
    failed_refund_ids = []

    for batch_no in (1, 2, 3):
        rr = c1.post(
            f"/api/v1/orders/{oid}/return",
            json={"reason": f"Trả đợt {batch_no} kiểm tra phần dư", "evidence_images": [], "items": [{"order_item_id": oi_id, "quantity": 1}]},
        )
        assert rr.status_code == 201, rr.text
        rid = rr.json()["id"]
        _progress_return_to_received(c1, s1, rid)

        if batch_no == 1:
            # BUG-14: Reject duplicate order_item_id, foreign order_item_id, and out-of-range good_quantity
            dup = adm.post(
                f"/api/v1/admin/returns/{rid}/resolve",
                json={
                    "action": "approve_refund",
                    "inspection_note": "Trùng dòng",
                    "items": [{"order_item_id": oi_id, "good_quantity": 1}, {"order_item_id": oi_id, "good_quantity": 0}],
                },
            )
            assert dup.status_code == 422
            bad_fk = adm.post(
                f"/api/v1/admin/returns/{rid}/resolve",
                json={"action": "approve_refund", "inspection_note": "Sai dòng", "items": [{"order_item_id": 999999, "good_quantity": 1}]},
            )
            assert bad_fk.status_code == 422
            bad_qty = adm.post(
                f"/api/v1/admin/returns/{rid}/resolve",
                json={"action": "approve_refund", "inspection_note": "Vượt SL", "items": [{"order_item_id": oi_id, "good_quantity": 2}]},
            )
            assert bad_qty.status_code == 422

        res = adm.post(
            f"/api/v1/admin/returns/{rid}/resolve",
            json={
                "action": "approve_refund",
                "inspection_note": f"Duyệt đợt {batch_no} lỗi cổng hoàn",
                "items": [{"order_item_id": oi_id, "good_quantity": 1}],
                "simulate_refund_failure": True,
            },
        )
        assert res.status_code == 200, res.text
        failed_refund_ids.append(res.json()["refund_id"])

        if batch_no == 1:
            # Repeat resolve call is idempotent (no double restock or extra refund)
            rep = adm.post(
                f"/api/v1/admin/returns/{rid}/resolve",
                json={"action": "approve_refund", "inspection_note": "Gọi lặp", "items": [{"order_item_id": oi_id, "good_quantity": 1}]},
            )
            assert rep.status_code == 200
            assert rep.json()["refund_id"] == failed_refund_ids[0]

    # Restock happened once per batch (+3 total), even though all 3 refunds failed
    stock_after_inspect = adm.get(f"/api/v1/products/{ids['p_400']}").json()["variants"][0]["stock_available"]
    assert stock_after_inspect == stock_before_returns + 3

    # Even after 8 days past delivery, payout MUST be blocked while failed refunds remain unresolved
    with Session() as db:
        o_rec = db.get(Order, oid)
        o_rec.delivered_at = utc_now() - timedelta(days=8)
        db.commit()
    assert adm.post(f"/api/v1/admin/orders/{oid}/payout", json={}).status_code == 409

    # Retry out-of-order: #3 first, then concurrent double-retry on #1, then #2
    assert adm.post(f"/api/v1/admin/refunds/{failed_refund_ids[2]}/retry", json={"simulate_failure": False}).status_code == 200
    assert c1.get(f"/api/v1/orders/{oid}").json()["payment_status"] == "partially_refunded"

    def _concurrent_retry():
        cl = _login(app, "admin@bm.vn", "Admin@123")
        return cl.post(f"/api/v1/admin/refunds/{failed_refund_ids[0]}/retry", json={"simulate_failure": False}).status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        codes = sorted(f.result() for f in [pool.submit(_concurrent_retry), pool.submit(_concurrent_retry)])
    assert codes == [200, 409]

    assert adm.post(f"/api/v1/admin/refunds/{failed_refund_ids[1]}/retry", json={"simulate_failure": False}).status_code == 200

    # Total refunded across the 3 batches equals exact net merchandise 1,169,999 VND without 1-VND drift or extra restock
    o_done = c1.get(f"/api/v1/orders/{oid}").json()
    assert o_done["refunded_merchandise_amount"] == 1_169_999
    assert o_done["payment_status"] == "refunded"
    assert adm.get(f"/api/v1/products/{ids['p_400']}").json()["variants"][0]["stock_available"] == stock_before_returns + 3


def test_03_failed_payments_then_retry_success_inventory_ledger_reconciliation(tmp_path, monkeypatch):
    """TEST-03: Multiple failed payments + retry success + handover must keep InventoryAdjustment ledger 100% balanced."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    c1 = _login(app, "c1@bm.vn")
    s1 = _login(app, "s1@bm.vn")
    vid = ids["v_600"]

    def _assert_ledger_matches_stock(initial_avail: int = 20):
        hist = s1.get(f"/api/v1/seller/variants/{vid}/history").json()
        v_out = hist["variant"]
        sum_avail = sum(row["delta_available"] for row in hist["inventory_history"])
        sum_res = sum(row["delta_reserved"] for row in hist["inventory_history"])
        assert initial_avail + sum_avail == v_out["stock_available"]
        assert 0 + sum_res == v_out["stock_reserved"]
        return v_out, hist["inventory_history"]

    # Initial failed online checkout (qty=2): reserve (-2, +2) then release (+2, -2)
    co = c1.post(
        "/api/v1/checkout",
        json={
            "buy": f"{vid}:2",
            "address_id": ids["a1"],
            "payment_method": "online",
            "online_outcome": "failed",
            "idempotency_key": f"t03-{uuid.uuid4().hex}",
        },
    )
    assert co.status_code == 201, co.text
    oid = co.json()[0]["id"]
    v_state, logs = _assert_ledger_matches_stock()
    assert (v_state["stock_available"], v_state["stock_reserved"]) == (20, 0)
    assert len(logs) == 2

    # Retry #1 fails again: reserve (-2, +2) then release (+2, -2)
    r1 = c1.post(f"/api/v1/orders/{oid}/payments/retry", json={"online_outcome": "failed"})
    assert r1.status_code == 200, r1.text
    v_state, logs = _assert_ledger_matches_stock()
    assert (v_state["stock_available"], v_state["stock_reserved"]) == (20, 0)
    assert len(logs) == 4
    assert any(row["reference_type"] == "payment_retry" for row in logs)

    # Retry #2 succeeds: reserve (-2, +2) -> avail=18, reserved=2
    r2 = c1.post(f"/api/v1/orders/{oid}/payments/retry", json={"online_outcome": "paid"})
    assert r2.status_code == 200, r2.text
    v_state, logs = _assert_ledger_matches_stock()
    assert (v_state["stock_available"], v_state["stock_reserved"]) == (18, 2)
    assert len(logs) == 5

    # Seller confirms, packs, and hands over: consume reserved (0, -2) -> avail=18, reserved=0
    assert s1.post(f"/api/v1/seller/orders/{oid}/confirm", json={}).status_code == 200
    assert s1.post(f"/api/v1/seller/orders/{oid}/pack", json={}).status_code == 200
    assert s1.post(f"/api/v1/seller/orders/{oid}/handover", json={"tracking_code": "BMX-T03"}).status_code == 200
    v_state, logs = _assert_ledger_matches_stock()
    assert (v_state["stock_available"], v_state["stock_reserved"]) == (18, 0)
    assert len(logs) == 6


def test_04_multishop_checkout_payment_outcome_validation_and_rollback(tmp_path, monkeypatch):
    """TEST-04: Multi-shop payment outcome validation rejects missing/unknown shop outcomes and rolls back atomically."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    c1 = _login(app, "c1@bm.vn")

    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v_600"], "quantity": 1}).status_code == 200
    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v_s2_book"], "quantity": 1}).status_code == 200

    # 1. Partial shop_online_outcomes without global online_outcome -> 422 & zero orders/reservations
    missing_shop = c1.post(
        "/api/v1/checkout",
        json={
            "address_id": ids["a1"],
            "payment_method": "online",
            "shop_online_outcomes": {str(ids["sh1"]): "paid"},
            "idempotency_key": f"t04a-{uuid.uuid4().hex}",
        },
    )
    assert missing_shop.status_code == 422

    # 2. Both online_outcome and shop_online_outcomes omitted -> 422 (no silent default 'paid')
    no_outcome = c1.post(
        "/api/v1/checkout",
        json={
            "address_id": ids["a1"],
            "payment_method": "online",
            "idempotency_key": f"t04b-{uuid.uuid4().hex}",
        },
    )
    assert no_outcome.status_code == 422

    # 3. Unknown shop ID in shop_online_outcomes -> 422 & full rollback
    foreign_shop = c1.post(
        "/api/v1/checkout",
        json={
            "address_id": ids["a1"],
            "payment_method": "online",
            "online_outcome": "paid",
            "shop_online_outcomes": {"999999": "failed"},
            "idempotency_key": f"t04c-{uuid.uuid4().hex}",
        },
    )
    assert foreign_shop.status_code == 422
    assert c1.get("/api/v1/orders").json() == []

    # 4. Global online_outcome='paid' with explicit override for shop 2='failed' -> succeeds!
    ok = c1.post(
        "/api/v1/checkout",
        json={
            "address_id": ids["a1"],
            "payment_method": "online",
            "online_outcome": "paid",
            "shop_online_outcomes": {str(ids["sh2"]): "failed"},
            "idempotency_key": f"t04d-{uuid.uuid4().hex}",
        },
    )
    assert ok.status_code == 201, ok.text
    orders = {o["shop_id"]: o for o in ok.json()}
    assert orders[ids["sh1"]]["payment_status"] == "paid"
    assert orders[ids["sh2"]]["payment_status"] == "failed"


def test_05_payment_retry_keeps_order_identity_snapshot_and_group_summary(tmp_path, monkeypatch):
    """TEST-05: Unified payment retry preserves order_id, order_code, checkout_group_id, price snapshot, and group summary."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    c1 = _login(app, "c1@bm.vn")
    s2 = _login(app, "s2@bm.vn")

    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v_600"], "quantity": 1}).status_code == 200
    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v_s2_book"], "quantity": 1}).status_code == 200

    ok = c1.post(
        "/api/v1/checkout",
        json={
            "address_id": ids["a1"],
            "payment_method": "online",
            "online_outcome": "paid",
            "shop_online_outcomes": {str(ids["sh2"]): "failed"},
            "idempotency_key": f"t05-{uuid.uuid4().hex}",
        },
    )
    assert ok.status_code == 201, ok.text
    orders = {o["shop_id"]: o for o in ok.json()}
    o_sh2 = orders[ids["sh2"]]
    assert o_sh2["can_retry_payment"] is True

    # Checkout group summary reflects mixed multi-shop status & retry availability
    grp = c1.get(f"/api/v1/checkout-groups/{o_sh2['checkout_group_id']}").json()
    assert grp["summary_status"] == "partial_issue"
    assert grp["can_retry_any"] is True
    assert grp["status_counts"]["pending_payment"] == 1
    assert grp["status_counts"]["placed"] == 1

    # Seller 2 changes SKU price from 300k -> 450k before buyer retries
    assert s2.put(f"/api/v1/seller/variants/{ids['v_s2_book']}", json={"price": 450_000}).status_code == 200

    # Retry preserves order_id, order_code, checkout_group_id, and locked 300k snapshot while incrementing attempts
    retried = c1.post(f"/api/v1/orders/{o_sh2['id']}/payments/retry", json={"online_outcome": "paid"})
    assert retried.status_code == 200, retried.text
    r_data = retried.json()
    assert r_data["id"] == o_sh2["id"]
    assert r_data["order_code"] == o_sh2["order_code"]
    assert r_data["checkout_group_id"] == o_sh2["checkout_group_id"]
    assert r_data["subtotal"] == 300_000
    assert r_data["total_amount"] == o_sh2["total_amount"]
    assert len(r_data["payment_attempts"]) == 2
    assert r_data["payment_status"] == "paid"
    assert r_data["order_status"] == "placed"


def test_06_auto_expire_overdue_failed_orders_once_and_preserve_unknown(tmp_path, monkeypatch):
    """TEST-06: Background/on-demand expiration cancels overdue failed orders once while keeping unknown orders intact."""
    app, Session, ids = _build_env(tmp_path, monkeypatch)
    c1 = _login(app, "c1@bm.vn")

    co_fail = c1.post(
        "/api/v1/checkout",
        json={
            "buy": f"{ids['v_600']}:1",
            "address_id": ids["a1"],
            "payment_method": "online",
            "online_outcome": "failed",
            "idempotency_key": f"t06f-{uuid.uuid4().hex}",
        },
    )
    co_unk = c1.post(
        "/api/v1/checkout",
        json={
            "buy": f"{ids['v_400']}:1",
            "address_id": ids["a1"],
            "payment_method": "online",
            "online_outcome": "unknown",
            "idempotency_key": f"t06u-{uuid.uuid4().hex}",
        },
    )
    fid = co_fail.json()[0]["id"]
    uid = co_unk.json()[0]["id"]

    # Backdate both orders past 15-minute window
    past = utc_now() - timedelta(minutes=20)
    with Session() as db:
        for oid in (fid, uid):
            o = db.get(Order, oid)
            o.created_at = past
            o.payment_expires_at = past + timedelta(minutes=15)
        db.commit()

    # Sweep 1 expires ONLY the failed order; Sweep 2 is a no-op (0 expired)
    with Session() as db:
        expired_1 = OrderService(db).expire_overdue_orders()
    with Session() as db:
        expired_2 = OrderService(db).expire_overdue_orders()
    assert expired_1 == 1
    assert expired_2 == 0

    o_f = c1.get(f"/api/v1/orders/{fid}").json()
    o_u = c1.get(f"/api/v1/orders/{uid}").json()
    assert o_f["order_status"] == "cancelled"
    assert o_f["can_retry_payment"] is False
    assert o_u["order_status"] == "pending_payment"
    assert o_u["payment_status"] == "unknown"


def test_07_customer_vip_promotion_and_demotion_across_return_states(tmp_path, monkeypatch):
    """TEST-07: VIP promotion/demotion uses net merchandise spend minus succeeded refunds only, keeping historical snapshots."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    c1 = _login(app, "c1@bm.vn")
    c2 = _login(app, "c2@bm.vn")
    s1 = _login(app, "s1@bm.vn")
    adm = _login(app, "admin@bm.vn", "Admin@123")

    assert c1.get("/api/v1/auth/me").json()["user"]["customer_tier"] == "new"

    # Order 1: 4,000,000 VND goods (+20k shipping excluded from VIP spend) -> regular
    o1 = c1.post(
        "/api/v1/checkout",
        json={"buy": f"{ids['v_vip_4m']}:1", "address_id": ids["a1"], "payment_method": "online", "online_outcome": "paid", "idempotency_key": f"t07a-{uuid.uuid4().hex}"},
    ).json()[0]
    _deliver_order(s1, adm, o1["id"])
    me_reg = c1.get("/api/v1/auth/me").json()["user"]
    assert me_reg["customer_tier"] == "regular"
    assert me_reg["net_valid_spend_365d"] == 4_000_000

    # Order 2: 6,200,000 VND goods -> total 10,200,000 VND -> VIP!
    o2 = c1.post(
        "/api/v1/checkout",
        json={"buy": f"{ids['v_vip_6m2']}:1", "address_id": ids["a1"], "payment_method": "online", "online_outcome": "paid", "idempotency_key": f"t07b-{uuid.uuid4().hex}"},
    ).json()[0]
    _deliver_order(s1, adm, o2["id"])
    me_vip = c1.get("/api/v1/auth/me").json()["user"]
    assert me_vip["customer_tier"] == "vip"
    assert me_vip["net_valid_spend_365d"] == 10_200_000

    # Order 3 placed while VIP gets 20,000 VND VIP shipping discount locked on its snapshot
    o3 = c1.post(
        "/api/v1/checkout",
        json={"buy": f"{ids['v_s2_book']}:1", "address_id": ids["a1"], "payment_method": "cod", "idempotency_key": f"t07c-{uuid.uuid4().hex}"},
    ).json()[0]
    assert o3["customer_tier_snapshot"] == "vip"
    assert o3["vip_shipping_discount"] == 20_000

    # Open return on Order 2 & fail refund -> MUST stay VIP while return is open or refund has failed!
    oi2_id = o2["items"][0]["id"]
    rr = c1.post(
        f"/api/v1/orders/{o2['id']}/return",
        json={"reason": "Đổi cấu hình máy khác", "evidence_images": [], "items": [{"order_item_id": oi2_id, "quantity": 1}]},
    ).json()
    assert c1.get("/api/v1/auth/me").json()["user"]["customer_tier"] == "vip"

    _progress_return_to_received(c1, s1, rr["id"])
    res_fail = adm.post(
        f"/api/v1/admin/returns/{rr['id']}/resolve",
        json={"action": "approve_refund", "inspection_note": "Đạt", "items": [{"order_item_id": oi2_id, "good_quantity": 1}], "simulate_refund_failure": True},
    ).json()
    assert c1.get("/api/v1/auth/me").json()["user"]["customer_tier"] == "vip"

    # Once refund succeeds (-6.2M), spend drops to 4.0M -> demotes to 'regular', while Order 3 snapshot stays 'vip'!
    assert adm.post(f"/api/v1/admin/refunds/{res_fail['refund_id']}/retry", json={"simulate_failure": False}).status_code == 200
    me_demoted = c1.get("/api/v1/auth/me").json()["user"]
    assert me_demoted["customer_tier"] == "regular"
    assert me_demoted["net_valid_spend_365d"] == 4_000_000
    o3_reload = c1.get(f"/api/v1/orders/{o3['id']}").json()
    assert o3_reload["customer_tier_snapshot"] == "vip"
    assert o3_reload["vip_shipping_discount"] == 20_000

    # Customer 2 with a single order that gets 100% refunded returns to 'new' (0 valid net orders)
    oc2 = c2.post(
        "/api/v1/checkout",
        json={"buy": f"{ids['v_600']}:1", "address_id": ids["a2"], "payment_method": "online", "online_outcome": "paid", "idempotency_key": f"t07d-{uuid.uuid4().hex}"},
    ).json()[0]
    _deliver_order(s1, adm, oc2["id"])
    assert c2.get("/api/v1/auth/me").json()["user"]["customer_tier"] == "regular"
    rrc2 = c2.post(
        f"/api/v1/orders/{oc2['id']}/return",
        json={"reason": "Trả toàn bộ đơn duy nhất", "evidence_images": [], "items": [{"order_item_id": oc2["items"][0]["id"], "quantity": 1}]},
    ).json()
    _progress_return_to_received(c2, s1, rrc2["id"])
    assert adm.post(
        f"/api/v1/admin/returns/{rrc2['id']}/resolve",
        json={"action": "approve_refund", "inspection_note": "Hoàn đủ", "items": [{"order_item_id": oc2["items"][0]["id"], "good_quantity": 1}]},
    ).status_code == 200
    assert c2.get("/api/v1/auth/me").json()["user"]["customer_tier"] == "new"


def test_08_financial_reconciliation_settlement_and_7_role_attributes(tmp_path, monkeypatch):
    """TEST-08: 1.2M order with 600k refund -> net 600k, fee 30k, payout 570k reconciled across portals + 7 role attributes."""
    app, Session, ids = _build_env(tmp_path, monkeypatch)
    c1 = _login(app, "c1@bm.vn")
    s1 = _login(app, "s1@bm.vn")
    adm = _login(app, "admin@bm.vn", "Admin@123")

    # Place 1,200,000 VND order (2 x 600k), deliver, and refund 1 unit (600,000 VND)
    order = c1.post(
        "/api/v1/checkout",
        json={"buy": f"{ids['v_600']}:2", "address_id": ids["a1"], "payment_method": "online", "online_outcome": "paid", "idempotency_key": f"t08-{uuid.uuid4().hex}"},
    ).json()[0]
    oid = order["id"]
    oi_id = order["items"][0]["id"]
    _deliver_order(s1, adm, oid)

    rr = c1.post(
        f"/api/v1/orders/{oid}/return",
        json={"reason": "Hoàn 1 sản phẩm 600k", "evidence_images": [], "items": [{"order_item_id": oi_id, "quantity": 1}]},
    ).json()
    _progress_return_to_received(c1, s1, rr["id"])
    assert adm.post(
        f"/api/v1/admin/returns/{rr['id']}/resolve",
        json={"action": "approve_refund", "inspection_note": "Hoàn 600k", "items": [{"order_item_id": oi_id, "good_quantity": 1}]},
    ).status_code == 200

    # Advance past 7-day return window so payout becomes eligible
    with Session() as db:
        o_rec = db.get(Order, oid)
        o_rec.delivered_at = utc_now() - timedelta(days=8)
        db.commit()

    # Check Stage 3.2 exact acceptance criterion before payout
    o_det = c1.get(f"/api/v1/orders/{oid}").json()
    assert o_det["net_merchandise_amount"] == 600_000
    assert o_det["platform_fee"] == 30_000
    assert o_det["seller_payout_amount"] == 570_000
    assert o_det["payout_eligible"] is True

    s_ov_before = s1.get("/api/v1/seller/overview").json()
    a_rp_before = adm.get("/api/v1/admin/reports").json()
    assert s_ov_before["collected_revenue"] == 1_200_000
    assert s_ov_before["merchandise_refund_total"] == 600_000
    assert s_ov_before["net_revenue"] == 600_000
    assert s_ov_before["estimated_platform_fee"] == 30_000
    assert s_ov_before["expected_seller_net"] == 570_000
    assert s_ov_before["settled_payout"] == 0
    assert a_rp_before["net_revenue"] == 600_000
    assert a_rp_before["estimated_platform_fee"] == 30_000
    assert a_rp_before["settled_platform_fee"] == 0

    # Execute payout and verify settled vs estimated reconciliation across all endpoints
    po = adm.post(f"/api/v1/admin/orders/{oid}/payout", json={})
    assert po.status_code == 200, po.text
    assert po.json()["platform_fee"] == 30_000
    assert po.json()["net_payout_amount"] == 570_000

    s_ov_after = s1.get("/api/v1/seller/overview").json()
    s_st_after = s1.get("/api/v1/seller/settlements").json()
    a_rp_after = adm.get("/api/v1/admin/reports").json()
    assert s_ov_after["settled_payout"] == 570_000
    assert s_ov_after["settled_platform_fee"] == 30_000
    assert s_st_after["settled_total"] == 570_000
    assert s_st_after["platform_fee_total"] == 30_000
    assert a_rp_after["payout_total"] == 570_000
    assert a_rp_after["settled_platform_fee"] == 30_000

    # Resolve 1 ticket and re-approve 1 edited product twice -> verify 7 Seller/Admin attributes & distinct product count!
    tk = c1.post("/api/v1/support/tickets", json={"subject": "Đối soát đơn", "category": "order", "message": "Kiểm tra giúp tôi", "order_id": oid}).json()
    assert adm.post(f"/api/v1/admin/tickets/{tk['id']}/resolve", json={"admin_reply": "Đã hoàn tất", "status": "resolved"}).status_code == 200

    for idx in (1, 2):
        assert s1.put(f"/api/v1/seller/products/{ids['p_400']}", json={"short_description": f"Cập nhật lần {idx}"}).status_code == 200
        assert adm.post(f"/api/v1/admin/products/{ids['p_400']}/moderate", json={"action": "approve"}).status_code == 200

    # Place 1 pending order for s1 to verify Seller.pending_order_count == 1
    c1.post("/api/v1/checkout", json={"buy": f"{ids['v_400']}:1", "address_id": ids["a1"], "payment_method": "cod", "idempotency_key": f"t08p-{uuid.uuid4().hex}"})

    # /auth/session stays lightweight (no stats queries), while /auth/me, /seller/overview, /admin/reports populate all 7 stats
    assert s1.get("/api/v1/auth/session").json()["user"]["active_listing_count"] is None
    s1_me = s1.get("/api/v1/auth/me").json()["user"]
    assert s1_me["active_listing_count"] == 3
    assert s1_me["pending_order_count"] == 1

    adm_me = adm.get("/api/v1/auth/me").json()["user"]
    assert adm_me["approved_shop_count"] == 2
    assert adm_me["approved_product_count"] == 1  # Deduplicated across 2 approvals of p_400!
    assert adm_me["resolved_ticket_count"] == 1
    assert adm_me["processed_refund_count"] == 1
    assert adm_me["settlement_count"] == 1


def test_09_default_sku_invariants_and_moderation_on_hidden_edit(tmp_path, monkeypatch):
    """TEST-09: Default SKU invariants and moderation invalidation when editing approved vs hidden products."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    s1 = _login(app, "s1@bm.vn")
    adm = _login(app, "admin@bm.vn", "Admin@123")
    anon = TestClient(app)

    # 1. Reject creating a product with inactive default SKU
    bad_create = s1.post(
        "/api/v1/seller/products",
        json={
            "category_id": ids["cat_cloth"],
            "product_type": "clothes",
            "name": "Áo Khoác Gió Test SKU",
            "brand": "BM",
            "specs": {"Chất liệu": "Polyester", "Kích cỡ": "M, L"},
            "image_urls": ["/static/demo.jpg"],
            "variants": [
                {"sku": "AK-M-BAD", "name": "Size M", "attributes": {"size": "M"}, "price": 250_000, "stock_available": 5, "is_active": False, "is_default": True},
                {"sku": "AK-L-OK", "name": "Size L", "attributes": {"size": "L"}, "price": 250_000, "stock_available": 5, "is_active": True, "is_default": False},
            ],
        },
    )
    assert bad_create.status_code == 422

    # 2. Valid create with 3 active SKUs -> approve
    created = s1.post(
        "/api/v1/seller/products",
        json={
            "category_id": ids["cat_cloth"],
            "product_type": "clothes",
            "name": "Áo Khoác Gió Chuẩn",
            "brand": "BM",
            "specs": {"Chất liệu": "Polyester", "Kích cỡ": "S, M, L"},
            "image_urls": ["/static/demo.jpg"],
            "variants": [
                {"sku": "AK-S", "name": "Size S", "attributes": {"size": "S"}, "price": 250_000, "stock_available": 5, "is_active": True, "is_default": False},
                {"sku": "AK-M", "name": "Size M", "attributes": {"size": "M"}, "price": 250_000, "stock_available": 5, "is_active": True, "is_default": True},
                {"sku": "AK-L", "name": "Size L", "attributes": {"size": "L"}, "price": 250_000, "stock_available": 5, "is_active": True, "is_default": False},
            ],
        },
    )
    assert created.status_code == 201, created.text
    pid = created.json()["id"]
    v_s, v_m, v_l = created.json()["variants"]
    assert adm.post(f"/api/v1/admin/products/{pid}/moderate", json={"action": "approve"}).status_code == 200

    # Reject setting inactive + default simultaneously on update
    assert s1.put(f"/api/v1/seller/variants/{v_l['id']}", json={"is_active": False, "is_default": True}).status_code == 422

    # Disabling current default SKU (v_m) automatically promotes lowest-ID remaining active SKU (v_s)!
    assert s1.put(f"/api/v1/seller/variants/{v_m['id']}", json={"is_active": False}).status_code == 200
    detail = s1.get("/api/v1/seller/products").json()
    p_cur = next(p for p in detail if p["id"] == pid)
    by_id = {v["id"]: v for v in p_cur["variants"]}
    assert by_id[v_s["id"]]["is_default"] is True
    assert by_id[v_m["id"]]["is_default"] is False

    # Disabling v_l leaves only v_s active; disabling last active SKU v_s MUST be rejected!
    assert s1.put(f"/api/v1/seller/variants/{v_l['id']}", json={"is_active": False}).status_code == 200
    assert s1.put(f"/api/v1/seller/variants/{v_s['id']}", json={"is_active": False}).status_code == 422

    # 3. Hide -> Reopen WITHOUT content changes restores 'approved' immediately
    assert s1.post(f"/api/v1/seller/products/{pid}/hide").json()["status"] == "hidden"
    assert anon.get(f"/api/v1/products/{pid}").status_code == 404
    assert s1.post(f"/api/v1/seller/products/{pid}/reopen").json()["status"] == "approved"
    assert anon.get(f"/api/v1/products/{pid}").status_code == 200

    # 4. Hide -> Edit content while hidden -> stays 'hidden' (approved_at cleared) -> Reopen transitions to 'pending'!
    assert s1.post(f"/api/v1/seller/products/{pid}/hide").json()["status"] == "hidden"
    edited_hidden = s1.put(f"/api/v1/seller/products/{pid}", json={"name": "Áo Khoác Gió Đã Sửa Khi Ẩn"})
    assert edited_hidden.status_code == 200
    assert edited_hidden.json()["status"] == "hidden"
    assert edited_hidden.json()["approved_at"] is None

    reopened = s1.post(f"/api/v1/seller/products/{pid}/reopen")
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "pending"
    assert anon.get(f"/api/v1/products/{pid}").status_code == 404


def test_10_voucher_create_update_policy_and_retry_slot_handling(tmp_path, monkeypatch):
    """TEST-10: Shared voucher validation on create & update, usage slot release/re-reserve, and locked discount on retry."""
    app, _, ids = _build_env(tmp_path, monkeypatch)
    s2 = _login(app, "s2@bm.vn")
    c1 = _login(app, "c1@bm.vn")
    now = utc_now()

    # Reject ends_at <= starts_at on create
    bad_vc = s2.post(
        "/api/v1/seller/vouchers",
        json={
            "code": "BADTIME",
            "title": "Sai hạn",
            "discount_type": "fixed",
            "discount_value": 20_000,
            "min_order_amount": 100_000,
            "usage_limit_total": 5,
            "usage_limit_per_user": 1,
            "starts_at": (now + timedelta(days=5)).isoformat(),
            "ends_at": (now + timedelta(days=2)).isoformat(),
        },
    )
    assert bad_vc.status_code == 422

    # Reject ends_at <= starts_at on PATCH update too (BUG-12)
    bad_patch = s2.patch(
        f"/api/v1/seller/vouchers/{ids['vc_pct']}",
        json={"ends_at": (now - timedelta(days=2)).isoformat()},
    )
    assert bad_patch.status_code == 422

    # Checkout with 10% voucher S2PCT10 on 300k book (= 30,000 VND discount) -> payment fails -> slot released (used_count == 0)
    co = c1.post(
        "/api/v1/checkout",
        json={
            "buy": f"{ids['v_s2_book']}:1",
            "address_id": ids["a1"],
            "payment_method": "online",
            "online_outcome": "failed",
            "shop_vouchers": {str(ids["sh2"]): "S2PCT10"},
            "idempotency_key": f"t10-{uuid.uuid4().hex}",
        },
    )
    assert co.status_code == 201, co.text
    oid = co.json()[0]["id"]
    assert co.json()[0]["voucher_discount"] == 30_000
    vc_list = s2.get("/api/v1/seller/vouchers").json()
    assert next(v for v in vc_list if v["id"] == ids["vc_pct"])["used_count"] == 0

    # Seller changes book price to 400k; customer retries -> keeps locked 30k discount and re-reserves slot (used_count == 1)
    assert s2.put(f"/api/v1/seller/variants/{ids['v_s2_book']}", json={"price": 400_000}).status_code == 200
    rt = c1.post(f"/api/v1/orders/{oid}/payments/retry", json={"online_outcome": "paid"})
    assert rt.status_code == 200, rt.text
    assert rt.json()["voucher_discount"] == 30_000
    vc_after = next(v for v in s2.get("/api/v1/seller/vouchers").json() if v["id"] == ids["vc_pct"])
    assert vc_after["used_count"] == 1

    # Reject reducing usage_limit_total below current used_count (1) or per-user limit
    assert s2.patch(f"/api/v1/seller/vouchers/{ids['vc_pct']}", json={"usage_limit_total": 1, "usage_limit_per_user": 2}).status_code == 422

    # If voucher is deactivated before retry on a second failed order, retry is blocked with 409
    co2 = c1.post(
        "/api/v1/checkout",
        json={
            "buy": f"{ids['v_s2_book']}:1",
            "address_id": ids["a1"],
            "payment_method": "online",
            "online_outcome": "failed",
            "shop_vouchers": {str(ids["sh2"]): "S2PCT10"},
            "idempotency_key": f"t10b-{uuid.uuid4().hex}",
        },
    ).json()[0]
    assert s2.patch(f"/api/v1/seller/vouchers/{ids['vc_pct']}", json={"is_active": False}).status_code == 200
    assert c1.post(f"/api/v1/orders/{co2['id']}/payments/retry", json={"online_outcome": "paid"}).status_code == 409


def test_11_exact_same_sku_specification_search_regular_and_ai(tmp_path, monkeypatch):
    """TEST-11: 6GB!=16GB, 8GB!=128GB, L!=XL, hyphenated ISBN, versioned OS, and combined filters on the SAME SKU."""
    app, Session, ids = _build_env(tmp_path, monkeypatch)
    now = utc_now()
    with Session() as db:
        p_phone = Product(
            shop_id=ids["sh1"],
            category_id=ids["cat_elec"],
            product_type="smartphone",
            slug="phone-8-128-a14",
            name="Điện Thoại 8GB 128GB Android 14",
            brand="PhoneVN",
            specs_json='{"Hệ điều hành": "Android 14", "RAM": "8GB", "Dung lượng": "128GB"}',
            status="approved",
            approved_at=now,
        )
        p_shirt = Product(
            shop_id=ids["sh1"],
            category_id=ids["cat_cloth"],
            product_type="clothes",
            slug="ao-split-xl-l",
            name="Áo Thun Split Size",
            brand="WearVN",
            specs_json='{"Chất liệu": "Cotton", "Kích cỡ": "L, XL"}',
            status="approved",
            approved_at=now,
        )
        p_xl_only = Product(
            shop_id=ids["sh1"],
            category_id=ids["cat_cloth"],
            product_type="clothes",
            slug="ao-chi-co-xl",
            name="Áo Khoác Chỉ Có XL",
            brand="WearVN",
            specs_json='{"Chất liệu": "Nỉ", "Kích cỡ": "XL"}',
            status="approved",
            approved_at=now,
        )
        db.add_all([p_phone, p_shirt, p_xl_only])
        db.flush()
        for pr in (p_phone, p_shirt, p_xl_only):
            db.add(ProductImage(product_id=pr.id, url="/static/demo.jpg", alt_text=pr.name, sort_order=0, is_primary=True))

        db.add_all(
            [
                ProductVariant(product_id=p_phone.id, sku="PH-8-128", name="8GB/128GB", attributes_json='{"ram": "8GB", "storage": "128GB"}', price=5_000_000, stock_available=5, is_active=True, is_default=True),
                # Split SKU trap on p_shirt: L@200k is out of stock; XL@200k is in stock; L@500k is in stock (> 300k)!
                ProductVariant(product_id=p_shirt.id, sku="SH-L-OOS", name="L Hết", attributes_json='{"size": "L"}', price=200_000, stock_available=0, is_active=True, is_default=False),
                ProductVariant(product_id=p_shirt.id, sku="SH-XL-200", name="XL Rẻ", attributes_json='{"size": "XL"}', price=200_000, stock_available=6, is_active=True, is_default=True),
                ProductVariant(product_id=p_shirt.id, sku="SH-L-500", name="L Đắt", attributes_json='{"size": "L"}', price=500_000, stock_available=6, is_active=True, is_default=False),
                ProductVariant(product_id=p_xl_only.id, sku="XO-XL", name="Size XL", attributes_json='{"size": "XL"}', price=220_000, stock_available=4, is_active=True, is_default=True),
            ]
        )
        db.commit()

    anon = TestClient(app)

    # 6GB must NOT match 16GB laptop; 16GB DOES match
    assert anon.get("/api/v1/search", params={"spec_ram": "6GB"}).json()["total"] == 0
    assert anon.get("/api/v1/search", params={"spec_ram": "16GB"}).json()["total"] == 1

    # 8GB storage must NOT match 128GB storage
    assert anon.get("/api/v1/search", params={"spec_storage": "8GB"}).json()["total"] == 0
    assert anon.get("/api/v1/search", params={"spec_storage": "128GB"}).json()["total"] == 1

    # Size L must NOT match XL-only product
    slugs_l = {it["slug"] for it in anon.get("/api/v1/search", params={"spec_size": "L"}).json()["items"]}
    assert "ao-chi-co-xl" not in slugs_l
    assert "ao-split-xl-l" in slugs_l

    # Normalized ISBN with hyphens matches 9786041234567
    isbn_res = anon.get("/api/v1/search", params={"spec_isbn": "978-604-1-23456-7"}).json()
    assert [it["slug"] for it in isbn_res["items"]] == ["sach-kien-truc-phan-mem"]

    # OS version check: Android 15 must NOT match Android 14
    assert anon.get("/api/v1/search", params={"spec_os": "Android 15"}).json()["total"] == 0
    assert anon.get("/api/v1/search", params={"spec_os": "Android 14"}).json()["total"] == 1

    # Combined price + stock + size on the EXACT SAME SKU across both GET /search and POST /search (AI execute)
    assert anon.get("/api/v1/search", params={"spec_size": "L", "max_price": 300_000, "in_stock_only": True}).json()["total"] == 0
    ai_exec = anon.post(
        "/api/v1/search",
        json={
            "intent": {"normalized_query": "áo thun", "attributes": {"Kích cỡ": "L"}, "max_price": 300_000, "source": "rule_fallback"},
            "in_stock_only": True,
        },
    )
    assert ai_exec.status_code == 200
    assert ai_exec.json()["total"] == 0


def test_12_near_midnight_vn_date_bounds_utc_serialization_and_note_idempotency(tmp_path, monkeypatch):
    """TEST-12: Near-midnight Asia/Ho_Chi_Minh half-open date filtering, UTC ISO-8601 output, and note-aware idempotency."""
    app, Session, ids = _build_env(tmp_path, monkeypatch)
    c1 = _login(app, "c1@bm.vn")
    s1 = _login(app, "s1@bm.vn")
    adm = _login(app, "admin@bm.vn", "Admin@123")

    # Note-aware idempotency: whitespace-equivalent note returns identical order, different note -> 409!
    idem_key = f"t12-idem-{uuid.uuid4().hex}"
    r_first = c1.post(
        "/api/v1/checkout",
        json={"buy": f"{ids['v_600']}:1", "address_id": ids["a1"], "payment_method": "cod", "note": "Giao giờ hành chính", "idempotency_key": idem_key},
    )
    assert r_first.status_code == 201
    o_d1_id = r_first.json()[0]["id"]

    r_same_note = c1.post(
        "/api/v1/checkout",
        json={"buy": f"{ids['v_600']}:1", "address_id": ids["a1"], "payment_method": "cod", "note": "  Giao   giờ hành chính ", "idempotency_key": idem_key},
    )
    assert r_same_note.status_code == 201
    assert r_same_note.json()[0]["id"] == o_d1_id

    r_diff_note = c1.post(
        "/api/v1/checkout",
        json={"buy": f"{ids['v_600']}:1", "address_id": ids["a1"], "payment_method": "cod", "note": "Giao sau 19h tối", "idempotency_key": idem_key},
    )
    assert r_diff_note.status_code == 409

    # Create second order for boundary comparison across midnight VN time (UTC+7)
    o_d2_id = c1.post(
        "/api/v1/checkout",
        json={"buy": f"{ids['v_400']}:1", "address_id": ids["a1"], "payment_method": "cod", "idempotency_key": f"t12-d2-{uuid.uuid4().hex}"},
    ).json()[0]["id"]

    # 2026-12-15 23:59:59.950 +07:00 == 2026-12-15 16:59:59.950 UTC
    # 2026-12-16 00:00:00.050 +07:00 == 2026-12-15 17:00:00.050 UTC
    with Session() as db:
        o1 = db.get(Order, o_d1_id)
        o2 = db.get(Order, o_d2_id)
        o1.created_at = datetime(2026, 12, 15, 16, 59, 59, 950000, tzinfo=timezone.utc)
        o2.created_at = datetime(2026, 12, 15, 17, 0, 0, 50000, tzinfo=timezone.utc)
        db.commit()

    # UTC ISO-8601 serialization check
    created_str = c1.get(f"/api/v1/orders/{o_d1_id}").json()["created_at"]
    assert created_str.endswith("Z") or created_str.endswith("+00:00")

    # Both Admin and Seller order endpoints share half-open VN date bounds [start, next_day_start)
    adm_d15 = [o["id"] for o in adm.get("/api/v1/admin/orders", params={"date_from": "2026-12-15", "date_to": "2026-12-15"}).json()]
    sel_d15 = [o["id"] for o in s1.get("/api/v1/seller/orders", params={"date_from": "2026-12-15", "date_to": "2026-12-15"}).json()]
    assert adm_d15 == [o_d1_id]
    assert sel_d15 == [o_d1_id]

    adm_d16 = [o["id"] for o in adm.get("/api/v1/admin/orders", params={"date_from": "2026-12-16", "date_to": "2026-12-16"}).json()]
    sel_d16 = [o["id"] for o in s1.get("/api/v1/seller/orders", params={"date_from": "2026-12-16", "date_to": "2026-12-16"}).json()]
    assert adm_d16 == [o_d2_id]
    assert sel_d16 == [o_d2_id]
