import concurrent.futures
import io
import json
import sys
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.data.database import Base, get_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.core.time_utils import utc_now  # noqa: E402
from app.main import create_app  # noqa: E402
from app.data.entities.catalog import Category, Product, ProductImage, ProductVariant, Shop  # noqa: E402
from app.data.entities.commerce import Order  # noqa: E402
from app.data.entities.user import Address, User  # noqa: E402


@pytest.fixture()
def test_env(tmp_path, monkeypatch):
    from app.business.ai.index_manager import hybrid_index

    from app.core.config import settings
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    test_idx_dir = tmp_path / "ai_index"
    monkeypatch.setattr(hybrid_index, "index_dir", test_idx_dir)
    monkeypatch.setattr(hybrid_index, "docs_path", test_idx_dir / "docs.json")
    monkeypatch.setattr(hybrid_index, "emb_path", test_idx_dir / "embeddings.npy")
    monkeypatch.setattr(hybrid_index, "_loaded", False)

    db_file = tmp_path / "test_bm.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 15},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _pragma(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.execute("PRAGMA journal_mode=WAL;")
        cur.execute("PRAGMA busy_timeout=10000;")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    # Seed minimal isolated test world
    db = TestingSession()
    admin = User(email="admin@test.vn", password_hash=hash_password("Admin@123"), full_name="Admin", role="admin")
    c1 = User(email="c1@test.vn", password_hash=hash_password("Pass@1234"), full_name="Cust 1", role="customer")
    c2 = User(email="c2@test.vn", password_hash=hash_password("Pass@1234"), full_name="Cust 2", role="customer")
    s1 = User(email="s1@test.vn", password_hash=hash_password("Pass@1234"), full_name="Seller 1", role="seller")
    s2 = User(email="s2@test.vn", password_hash=hash_password("Pass@1234"), full_name="Seller 2", role="seller")
    db.add_all([admin, c1, c2, s1, s2])
    db.flush()

    addr1 = Address(user_id=c1.id, recipient_name="Cust 1", phone="0901111111", province="HCM", district="Q1", ward="BN", street_address="1 Le Loi", is_default=True)
    addr2 = Address(user_id=c2.id, recipient_name="Cust 2", phone="0902222222", province="HN", district="CG", ward="DV", street_address="2 Xuan Thuy", is_default=True)
    db.add_all([addr1, addr2])

    cat = Category(slug="thoi-trang", name="Thời trang", icon_name="Shirt", sort_order=1, is_active=True)
    db.add(cat)
    db.flush()

    shop1 = Shop(owner_id=s1.id, slug="shop-1", name="Shop Một", city="HCM", status="approved")
    shop2 = Shop(owner_id=s2.id, slug="shop-2", name="Shop Hai", city="HN", status="approved")
    db.add_all([shop1, shop2])
    db.flush()

    p1 = Product(shop_id=shop1.id, category_id=cat.id, slug="ao-test-1", name="Áo Khoác Test 1", brand="B1", status="approved")
    p2 = Product(shop_id=shop2.id, category_id=cat.id, slug="tui-test-2", name="Túi Xách Test 2", brand="B2", status="approved")
    db.add_all([p1, p2])
    db.flush()

    db.add_all([
        ProductImage(product_id=p1.id, url="/static/a.jpg", alt_text="a", sort_order=0, is_primary=True),
        ProductImage(product_id=p2.id, url="/static/b.jpg", alt_text="b", sort_order=0, is_primary=True),
    ])

    v1 = ProductVariant(product_id=p1.id, sku="SKU-LAST-1", name="Đen", price=300000, stock_available=1, stock_reserved=0, is_active=True, is_default=True)
    v2 = ProductVariant(product_id=p2.id, sku="SKU-SHOP-2", name="Trắng", price=200000, stock_available=5, stock_reserved=0, is_active=True, is_default=True)
    db.add_all([v1, v2])
    db.commit()

    ids = {
        "c1_addr": addr1.id,
        "c2_addr": addr2.id,
        "v1": v1.id,
        "v2": v2.id,
        "p1": p1.id,
        "p2": p2.id,
    }
    db.close()

    app = create_app()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    return app, TestingSession, ids


def _login(client: TestClient, email: str, password: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["csrf_token"]


def test_block_privilege_escalation_and_cross_access(test_env):
    app, _, ids = test_env
    c = TestClient(app)

    # 1. Public registration cannot register admin
    r = c.post(
        "/api/v1/auth/register",
        json={"email": "hacker@test.vn", "password": "Password@123", "full_name": "Hacker", "role": "admin"},
    )
    assert r.status_code == 422

    # 2. Seller 2 cannot modify Seller 1's product or stock
    csrf_s2 = _login(c, "s2@test.vn", "Pass@1234")
    r_edit = c.put(
        f"/api/v1/seller/products/{ids['p1']}",
        json={"name": "Hacked"},
        headers={"X-CSRF-Token": csrf_s2},
    )
    assert r_edit.status_code == 403
    r_stock = c.post(
        f"/api/v1/seller/variants/{ids['v1']}/stock",
        json={"delta": 10, "reason": "hack"},
        headers={"X-CSRF-Token": csrf_s2},
    )
    assert r_stock.status_code == 403

    # 3. Customer cannot access Admin or Seller portals
    c_cust = TestClient(app)
    _login(c_cust, "c1@test.vn", "Pass@1234")
    assert c_cust.get("/api/v1/admin/reports").status_code == 403
    assert c_cust.get("/api/v1/seller/overview").status_code == 403


def test_concurrent_last_unit_only_one_succeeds(test_env):
    app, TestingSession, ids = test_env
    c1 = TestClient(app)
    c2 = TestClient(app)
    csrf1 = _login(c1, "c1@test.vn", "Pass@1234")
    csrf2 = _login(c2, "c2@test.vn", "Pass@1234")

    # Both add the last unit (stock_available = 1) to cart
    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v1"], "quantity": 1}, headers={"X-CSRF-Token": csrf1}).status_code == 200
    assert c2.post("/api/v1/cart/items", json={"variant_id": ids["v1"], "quantity": 1}, headers={"X-CSRF-Token": csrf2}).status_code == 200

    def do_checkout(client, csrf, addr_id):
        return client.post(
            "/api/v1/checkout",
            json={
                "address_id": addr_id,
                "payment_method": "cod",
                "idempotency_key": f"race-{uuid.uuid4().hex}",
            },
            headers={"X-CSRF-Token": csrf},
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        f1 = ex.submit(do_checkout, c1, csrf1, ids["c1_addr"])
        f2 = ex.submit(do_checkout, c2, csrf2, ids["c2_addr"])
        res = [f1.result(), f2.result()]

    statuses = sorted([r.status_code for r in res])
    assert statuses == [201, 409], f"Expected one 201 and one 409, got {statuses}"

    db = TestingSession()
    v1 = db.get(ProductVariant, ids["v1"])
    assert v1.stock_available == 0
    assert v1.stock_reserved == 1
    db.close()


def test_multishop_rollback_and_idempotency_and_snapshot_and_cancel_once(test_env):
    app, TestingSession, ids = test_env
    c1 = TestClient(app)
    csrf1 = _login(c1, "c1@test.vn", "Pass@1234")

    # Add items from BOTH shops
    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v1"], "quantity": 1}, headers={"X-CSRF-Token": csrf1}).status_code == 200
    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v2"], "quantity": 2}, headers={"X-CSRF-Token": csrf1}).status_code == 200

    cart = c1.get("/api/v1/cart").json()
    items = [i for g in cart["groups"] for i in g["items"]]
    items[0]["current_price"] += 1
    stale = c1.post("/api/v1/checkout", headers={"X-CSRF-Token": csrf1}, json={
        "expected_items": items, "confirm_current_prices": True, "payment_method": "cod",
        "address_id": ids["c1_addr"], "idempotency_key": "stale-cart",
    })
    assert stale.status_code == 409 and stale.json()["code"] == "CART_CHANGED"

    # Reduce v1 stock to 0 behind the scenes -> multi-shop checkout MUST roll back BOTH shops (v2 stock stays 5)
    db = TestingSession()
    v1 = db.get(ProductVariant, ids["v1"])
    v1.stock_available = 0
    db.commit()
    db.close()

    r_fail = c1.post(
        "/api/v1/checkout",
        json={"address_id": ids["c1_addr"], "payment_method": "cod", "idempotency_key": "multi-fail-1"},
        headers={"X-CSRF-Token": csrf1},
    )
    assert r_fail.status_code == 409
    db = TestingSession()
    assert db.get(ProductVariant, ids["v2"]).stock_available == 5
    assert db.query(Order).count() == 0
    # Restore v1 stock to 2 and succeed
    db.get(ProductVariant, ids["v1"]).stock_available = 2
    db.commit()
    db.close()

    # Idempotent checkout: call TWICE with same key -> creates 2 orders (1 per shop), retry returns same 2 orders
    idem_key = "multi-ok-idem-1"
    r_ok1 = c1.post(
        "/api/v1/checkout",
        json={"address_id": ids["c1_addr"], "payment_method": "cod", "idempotency_key": idem_key},
        headers={"X-CSRF-Token": csrf1},
    )
    assert r_ok1.status_code == 201
    orders1 = r_ok1.json()
    assert len(orders1) == 2

    r_ok2 = c1.post(
        "/api/v1/checkout",
        json={"address_id": ids["c1_addr"], "payment_method": "cod", "idempotency_key": idem_key},
        headers={"X-CSRF-Token": csrf1},
    )
    assert r_ok2.status_code == 201
    assert [o["id"] for o in r_ok2.json()] == [o["id"] for o in orders1]

    # Cross-customer order access blocked
    c2 = TestClient(app)
    _login(c2, "c2@test.vn", "Pass@1234")
    assert c2.get(f"/api/v1/orders/{orders1[0]['id']}").status_code == 403

    # Snapshot immutability: Seller 1 edits product name & price -> order snapshot stays unchanged
    s1 = TestClient(app)
    csrf_s1 = _login(s1, "s1@test.vn", "Pass@1234")
    assert s1.put(f"/api/v1/seller/products/{ids['p1']}", json={"name": "Tên Mới Đã Sửa"}, headers={"X-CSRF-Token": csrf_s1}).status_code == 200
    assert s1.put(f"/api/v1/seller/variants/{ids['v1']}", json={"price": 999000}, headers={"X-CSRF-Token": csrf_s1}).status_code == 200

    shop1_order = next(o for o in orders1 if o["items"][0]["variant_id"] == ids["v1"])
    r_ord = c1.get(f"/api/v1/orders/{shop1_order['id']}")
    assert r_ord.status_code == 200
    assert r_ord.json()["items"][0]["product_name_snapshot"] == "Áo Khoác Test 1"
    assert r_ord.json()["items"][0]["unit_price_snapshot"] == 300000

    # Cancel TWICE -> stock released EXACTLY ONCE (back to 2, not 3)
    assert c1.post(f"/api/v1/orders/{shop1_order['id']}/cancel", json={"reason": "Đổi ý"}, headers={"X-CSRF-Token": csrf1}).status_code == 200
    assert c1.post(f"/api/v1/orders/{shop1_order['id']}/cancel", json={"reason": "Đổi ý lần 2"}, headers={"X-CSRF-Token": csrf1}).status_code == 200
    db = TestingSession()
    v1_after = db.get(ProductVariant, ids["v1"])
    assert v1_after.stock_available == 2
    assert v1_after.stock_reserved == 0
    db.close()


def test_payout_gating_and_return_restock_once_and_upload_validation(test_env):
    app, TestingSession, ids = test_env
    c1 = TestClient(app)
    s2 = TestClient(app)
    adm = TestClient(app)
    csrf_c1 = _login(c1, "c1@test.vn", "Pass@1234")
    csrf_s2 = _login(s2, "s2@test.vn", "Pass@1234")
    csrf_adm = _login(adm, "admin@test.vn", "Admin@123")

    # Upload invalid image disguised as .jpg -> rejected with 422
    r_bad = c1.post(
        "/api/v1/uploads/image",
        files={"file": ("evil.jpg", b"not-a-real-image-bytes", "image/jpeg")},
        headers={"X-CSRF-Token": csrf_c1},
    )
    assert r_bad.status_code == 422

    # Valid PNG upload -> succeeds
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (8, 124, 191)).save(buf, format="PNG")
    r_good = c1.post(
        "/api/v1/uploads/image",
        files={"file": ("ok.png", buf.getvalue(), "image/png")},
        headers={"X-CSRF-Token": csrf_c1},
    )
    assert r_good.status_code == 200

    evidence = c1.post("/api/v1/uploads/image?subfolder=returns",
                       files={"file": ("proof.png", buf.getvalue(), "image/png")},
                       headers={"X-CSRF-Token": csrf_c1}).json()["url"]
    assert TestClient(app).get(evidence).status_code == 401
    proof = c1.get(evidence)
    assert proof.status_code == 200
    assert proof.headers["content-type"] == "image/png"
    assert s2.get(evidence).status_code == 403
    assert c1.get(evidence.replace("/api/v1/evidence/", "/static/uploads/returns/")).status_code == 404

    # Place COD order on Shop 2
    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v2"], "quantity": 1}, headers={"X-CSRF-Token": csrf_c1}).status_code == 200
    r_ord = c1.post(
        "/api/v1/checkout",
        json={"address_id": ids["c1_addr"], "payment_method": "cod", "idempotency_key": "payout-test-1"},
        headers={"X-CSRF-Token": csrf_c1},
    )
    assert r_ord.status_code == 201
    oid = r_ord.json()[0]["id"]

    # Seller confirm -> pack -> handover
    assert s2.post(f"/api/v1/seller/orders/{oid}/confirm", headers={"X-CSRF-Token": csrf_s2}).status_code == 200
    assert s2.post(f"/api/v1/seller/orders/{oid}/pack", headers={"X-CSRF-Token": csrf_s2}).status_code == 200
    assert s2.post(f"/api/v1/seller/orders/{oid}/handover", headers={"X-CSRF-Token": csrf_s2}).status_code == 200

    # Admin simulates delivered
    assert adm.post(f"/api/v1/admin/orders/{oid}/simulate-shipment", json={"outcome": "delivered"}, headers={"X-CSRF-Token": csrf_adm}).status_code == 200

    # Payout MUST be blocked before COD collection
    assert adm.post(f"/api/v1/admin/orders/{oid}/payout", json={"note": "try1"}, headers={"X-CSRF-Token": csrf_adm}).status_code == 409

    # Collect COD
    assert adm.post(f"/api/v1/admin/orders/{oid}/collect-cod", headers={"X-CSRF-Token": csrf_adm}).status_code == 200

    # Payout STILL blocked within 7-day return window!
    assert adm.post(f"/api/v1/admin/orders/{oid}/payout", json={"note": "try2"}, headers={"X-CSRF-Token": csrf_adm}).status_code == 409

    # A URL from a different owner or a missing image must not open a return.
    for url in ["/api/v1/evidence/999/" + evidence.split("/")[-1], evidence.rsplit("/", 1)[0] + "/" + "0"*32 + ".png"]:
        invalid = c1.post(f"/api/v1/orders/{oid}/return",
                          json={"reason": "Sai ảnh minh chứng", "evidence_images": [url]},
                          headers={"X-CSRF-Token": csrf_c1})
        assert invalid.status_code == 422

    # Customer requests return -> Admin approves refund twice -> restocks ONCE
    r_ret = c1.post(f"/api/v1/orders/{oid}/return", json={"reason": "Sản phẩm không đúng mô tả", "evidence_images": [evidence]}, headers={"X-CSRF-Token": csrf_c1})
    assert r_ret.status_code == 201
    assert s2.get(evidence).status_code == 200
    assert adm.get(evidence).status_code == 200
    rid = r_ret.json()["id"]
    progress = f"/api/v1/returns/{rid}/progress"
    assert adm.post(
        f"/api/v1/admin/returns/{rid}/resolve",
        json={"action": "approve_refund", "item_condition": "good", "inspection_note": "Too early"},
        headers={"X-CSRF-Token": csrf_adm},
    ).status_code == 409
    assert c1.post(progress, json={"action": "authorize", "note": "invalid"},
                   headers={"X-CSRF-Token": csrf_c1}).status_code == 403
    for client, token, action, state in (
        (s2, csrf_s2, "authorize", "authorized"),
        (c1, csrf_c1, "ship", "shipped"),
        (s2, csrf_s2, "receive", "received"),
    ):
        step = client.post(progress, json={"action": action, "note": "Tracking BM123"},
                           headers={"X-CSRF-Token": token})
        assert step.status_code == 200 and step.json()["status"] == state
    assert step.json()["tracking"] == "Tracking BM123"

    assert adm.post(
        f"/api/v1/admin/returns/{rid}/resolve",
        json={"action": "approve_refund", "item_condition": "good", "inspection_note": "Hàng còn nguyên"},
        headers={"X-CSRF-Token": csrf_adm},
    ).status_code == 200
    replay = adm.post(f"/api/v1/admin/orders/{oid}/collect-cod", headers={"X-CSRF-Token": csrf_adm})
    assert replay.status_code == 409
    assert replay.json()["code"] == "INVALID_COD_STATE"
    # Second resolve call must NOT double restock
    assert adm.post(
        f"/api/v1/admin/returns/{rid}/resolve",
        json={"action": "approve_refund", "item_condition": "good", "inspection_note": "Repeat"},
        headers={"X-CSRF-Token": csrf_adm},
    ).status_code == 200

    db = TestingSession()
    assert db.get(ProductVariant, ids["v2"]).stock_available == 5  # back to original 5, not 6!
    db.close()

    # Now test eligible payout on a second order aged > 7 days
    assert c1.post("/api/v1/cart/items", json={"variant_id": ids["v2"], "quantity": 1}, headers={"X-CSRF-Token": csrf_c1}).status_code == 200
    r_ord2 = c1.post(
        "/api/v1/checkout",
        json={"address_id": ids["c1_addr"], "payment_method": "online", "online_outcome": "paid", "idempotency_key": "payout-ok-2"},
        headers={"X-CSRF-Token": csrf_c1},
    )
    oid2 = r_ord2.json()[0]["id"]
    assert s2.post(f"/api/v1/seller/orders/{oid2}/confirm", headers={"X-CSRF-Token": csrf_s2}).status_code == 200
    assert s2.post(f"/api/v1/seller/orders/{oid2}/pack", headers={"X-CSRF-Token": csrf_s2}).status_code == 200
    assert s2.post(f"/api/v1/seller/orders/{oid2}/handover", headers={"X-CSRF-Token": csrf_s2}).status_code == 200
    assert adm.post(f"/api/v1/admin/orders/{oid2}/simulate-shipment", json={"outcome": "delivered"}, headers={"X-CSRF-Token": csrf_adm}).status_code == 200

    # Backdate delivered_at by 8 days to simulate window elapsed
    db = TestingSession()
    o2 = db.get(Order, oid2)
    o2.delivered_at = utc_now() - timedelta(days=8)
    db.commit()
    db.close()

    r_pay = adm.post(f"/api/v1/admin/orders/{oid2}/payout", json={"note": "Eligible payout"}, headers={"X-CSRF-Token": csrf_adm})
    assert r_pay.status_code == 200
    data = r_pay.json()
    assert data["gross_amount"] == 200000
    assert data["platform_fee"] == 10000  # 5%
    assert data["net_payout_amount"] == 190000


def test_production_rejects_client_payment_results(test_env, monkeypatch):
    from app.core.config import settings

    app, _, ids = test_env
    client = TestClient(app)
    token = _login(client, "c1@test.vn", "Pass@1234")
    monkeypatch.setattr(settings, "app_env", "production")
    for method in ("online", "cod"):
        response = client.post("/api/v1/checkout", headers={"X-CSRF-Token": token}, json={
            "address_id": ids["c1_addr"], "payment_method": method,
            "online_outcome": "paid", "idempotency_key": "production-checkout",
        })
        assert response.status_code == 422
        assert response.json()["code"] == "COD_ONLY"


def test_hybrid_stt_gemini_primary_and_whisper_fallback(test_env, monkeypatch):
    from app.core.config import settings
    from app.business.ai import stt_service

    app, _, _ = test_env
    client = TestClient(app)

    monkeypatch.setattr(settings, "local_ai_enabled", True)
    monkeypatch.setattr(settings, "stt_provider", "auto")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-gemini-key")
    monkeypatch.setattr(stt_service, "_probe_audio_metrics", lambda _p: (2.4, False))

    # 1. Primary path: Gemini succeeds
    monkeypatch.setattr(
        stt_service,
        "_transcribe_with_gemini",
        lambda raw, mime: "áo khoác đi Đà Lạt dưới 500k",
    )
    r1 = client.post(
        "/api/v1/search/transcribe",
        files={"audio": ("voice.webm", b"fake-audio-bytes-1234", "audio/webm")},
    )
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["transcript"] == "áo khoác đi Đà Lạt dưới 500k"
    assert b1["provider"] == "gemini"
    assert b1["fallback_notice"] is None

    # 2. Fallback path: Gemini raises network error -> falls back cleanly to Whisper local
    def _boom(_raw, _mime):
        raise RuntimeError("Network offline")

    monkeypatch.setattr(stt_service, "_transcribe_with_gemini", _boom)
    monkeypatch.setattr(
        stt_service,
        "_transcribe_with_whisper",
        lambda _p: ("bình giữ nhiệt dưới 300k", 2.4),
    )
    r2 = client.post(
        "/api/v1/search/transcribe",
        files={"audio": ("voice.webm", b"fake-audio-bytes-1234", "audio/webm")},
    )
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["transcript"] == "bình giữ nhiệt dưới 300k"
    assert b2["provider"] == "whisper_local"
    assert b2["fallback_notice"] is not None


def test_fast_search_optimizations(test_env, monkeypatch):
    import numpy as np
    from app.core.config import settings
    from app.business.ai import index_manager, llama_client

    app, _, _ = test_env
    client = TestClient(app)

    # 1. Text fast-path: simple query skips LLM call and runs in milliseconds
    r_text = client.post(
        "/api/v1/search/interpret",
        data={"text": "áo khoác đi Đà Lạt dưới 500k"},
    )
    assert r_text.status_code == 200
    body_t = r_text.json()
    assert body_t["intent"]["source"] == "fast_rule"
    assert body_t["intent"]["max_price"] == 500000
    assert body_t["intent"]["category_slug"] == "thoi-trang"
    assert body_t["latency_ms"] < 100

    # 2. _extract_json_object unwraps 1-element list returned by Gemini JSON mode
    unwrapped = llama_client._extract_json_object('[{"normalized_query": "balo đen", "max_price": 300000}]')
    assert unwrapped == {"normalized_query": "balo đen", "max_price": 300000}

    # 3. Image interpret routes through Hybrid Gemini when configured
    monkeypatch.setattr(settings, "interpret_provider", "auto")
    monkeypatch.setattr(settings, "gemini_api_key", "fake-gemini-key")
    monkeypatch.setattr(
        llama_client.LlamaVLClient,
        "_interpret_with_gemini",
        lambda self, clean_text, jpeg_bytes: {
            "normalized_query": "túi đeo chéo",
            "category_slug": "thoi-trang",
            "attributes": {"Màu sắc": "Trắng"},
            "min_price": None,
            "max_price": 300000,
            "exclude_terms": [],
            "image_description": "Túi đeo chéo nhỏ gọn",
        },
    )
    buf = io.BytesIO()
    Image.new("RGB", (800, 600), (20, 40, 60)).save(buf, format="JPEG")
    r_img = client.post(
        "/api/v1/search/interpret",
        data={"text": "màu đen dưới 300k"},
        files={"image": ("bag.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert r_img.status_code == 200
    body_i = r_img.json()
    assert body_i["intent"]["source"] == "gemini_vl"
    assert body_i["intent"]["attributes"]["Màu sắc"] == "Đen"  # confirmed text overrides image color
    assert body_i["intent"]["max_price"] == 300000

    # 4. Query embedding LRU cache avoids repeated encode calls
    index_manager._QUERY_EMB_CACHE.clear()
    calls = {"n": 0}

    class FakeEmbedder:
        def encode(self, texts, **_kwargs):
            calls["n"] += 1
            return np.ones((len(texts), 4), dtype=np.float32)

    fake = FakeEmbedder()
    v1 = index_manager._encode_query_cached(fake, "Áo Khoác   Đà Lạt")
    v2 = index_manager._encode_query_cached(fake, "áo khoác đà lạt")
    assert calls["n"] == 1
    assert np.array_equal(v1, v2)

def test_direct_checkout_rejection_and_late_payment(test_env):
    app, sessions, ids = test_env

    def client(name, password="Pass@1234"):
        c = TestClient(app)
        c.headers.update({"X-CSRF-Token": _login(c, name + "@test.vn", password)})
        return c

    customer, seller, admin = client("c1"), client("s2"), client("admin", "Admin@123")
    original = customer.post("/api/v1/cart/items", json={"variant_id": ids["v1"], "quantity": 1}).json()

    def stock():
        with sessions() as db:
            v = db.get(ProductVariant, ids["v2"])
            return (v.stock_available, v.stock_reserved)

    def checkout(key, outcome, direct=True):
        body = dict(address_id=ids["c1_addr"], payment_method="online",
                    online_outcome=outcome, idempotency_key=key)
        if direct:
            body["buy"] = f"{ids['v2']}:2"
            preview = customer.get("/api/v1/checkout/preview", params={"buy": body["buy"]}).json()
            body["expected_items"] = [preview["groups"][0]["items"][0]]
        response = customer.post("/api/v1/checkout", json=body)
        assert response.status_code == 201, response.text
        assert len(response.json()) == 1
        return response.json()[0]

    assert checkout("failed-cart", "failed", False)["payment_status"] == "failed"
    assert customer.get("/api/v1/cart").json() == original
    order = checkout("pending-pay", "unknown")
    assert stock() == (3, 2)
    assert customer.get("/api/v1/cart").json() == original
    oid = order["id"]
    assert customer.post(f"/api/v1/orders/{oid}/cancel", json={"reason": "Đổi nhu cầu"}).is_success
    assert stock() == (5, 0)
    endpoint = f"/api/v1/admin/orders/{oid}/reconcile-payment"
    payload = {"outcome": "paid", "note": "Tiền về muộn"}
    late = admin.post(endpoint, json=payload).json()
    assert (late["order_status"], late["payment_status"]) == ("cancelled", "refunded")
    assert admin.post(endpoint, json=payload).status_code == 409
    assert stock() == (5, 0)
    paid = checkout("paid-purchase", "paid")
    assert checkout("paid-purchase", "paid")["id"] == paid["id"]
    assert stock() == (3, 2)
    reject = f"/api/v1/seller/orders/{paid['id']}/reject"
    result = seller.post(reject, json={"reason": "Hàng bị hỏng"}).json()
    assert result["payment_status"] == "refunded" and result["order_status"] == "cancelled"
    assert not result["payout_eligible"] and "Hàng bị hỏng" in result["cancel_reason"]
    assert stock() == (5, 0)
    assert seller.post(reject, json={"reason": "Không còn hàng"}).status_code == 409
    assert customer.get("/api/v1/cart").json() == original
    assert customer.get("/api/v1/checkout/preview?buy=1:1,1:2").status_code == 422


def test_seller_moderation_resubmission_variants_and_visibility(test_env, monkeypatch):
    app, _, _ = test_env
    seller, admin = TestClient(app), TestClient(app)
    seller.headers.update({"X-CSRF-Token": _login(seller, "s1@test.vn", "Pass@1234")})
    admin.headers.update({"X-CSRF-Token": _login(admin, "admin@test.vn", "Admin@123")})
    from app.business.ai.index_manager import hybrid_index
    monkeypatch.setattr(hybrid_index, "rebuild", lambda *a, **kw: 0)
    profile = seller.get("/api/v1/seller/shop").json()
    shop_url = f"/api/v1/admin/shops/{profile['id']}/moderate"
    rejected = {"action": "reject", "reason": "Thiếu mô tả"}
    assert admin.post(shop_url, json=rejected).json()["status"] == "rejected"
    profile["description"] = "Gian hàng địa phương"
    assert seller.put("/api/v1/seller/shop", json=profile).json()["status"] == "pending"
    assert admin.post(shop_url, json={"action": "approve"}).json()["status"] == "approved"

    category = seller.get("/api/v1/categories").json()[0]
    payload = {
        "name": "Áo kẻ ngang", "category_id": category["id"], "image_urls": ["/static/test.jpg"],
        "variants": [
            {"sku": "KE-M", "name": "M", "price": 150000, "stock_available": 9, "is_default": True},
            {"sku": "KE-L", "name": "L", "price": 160000, "stock_available": 4},
        ],
    }
    product = seller.post("/api/v1/seller/products", json=payload).json()
    assert product["status"] == "pending" and len(product["variants"]) == 2
    pid = product["id"]
    edit_url = f"/api/v1/seller/products/{pid}"
    moderate = f"/api/v1/admin/products/{pid}/moderate"
    assert admin.post(moderate, json=rejected).json()["rejection_reason"] == rejected["reason"]
    updated = seller.put(edit_url, json={"description": "Chất liệu cotton", "image_urls": ["/static/new.jpg"]}).json()
    assert updated["status"] == "pending" and updated["rejection_reason"] is None
    assert admin.post(moderate, json={"action": "approve"}).json()["status"] == "approved"
    added = seller.post(edit_url + "/variants", json={"name": "XL", "price": 180000, "sku": "KE-XL"})
    assert added.is_success, added.text
    variant = f"/api/v1/seller/variants/{added.json()['id']}"
    assert seller.put(variant, json={"price": 181000}).json()["price"] == 181000
    assert seller.post(variant + "/stock", json={"delta": 7, "reason": "Nhập kho"}).json()["stock_available"] == 7
    public_url = "/api/v1/products/" + product["slug"]
    assert seller.get(public_url).status_code == 200
    assert seller.delete(edit_url).is_success
    assert seller.get(public_url).status_code == 404
    assert seller.put(edit_url, json={"name": "Áo kẻ ngang mới"}).json()["status"] == "pending"
    assert seller.get(public_url).status_code == 404
    assert admin.post(moderate, json={"action": "approve"}).is_success
    assert seller.get(public_url).status_code == 200


def test_local_ai_disabled_flag(test_env, monkeypatch):
    from app.core.config import settings
    from app.business.ai import stt_service

    app, _, _ = test_env
    client = TestClient(app)

    monkeypatch.setattr(settings, "local_ai_enabled", False)
    monkeypatch.setattr(settings, "gemini_api_key", None)
    monkeypatch.setattr(stt_service, "_probe_audio_metrics", lambda _p: (1.5, False))

    caps = client.get("/api/v1/search/capabilities")
    assert caps.status_code == 200
    c = caps.json()
    assert c["text_ai_ready"] is False
    assert c["vision_ai_ready"] is False
    assert c["voice_stt_ready"] is False
    assert c["embedding_ready"] is False
    assert c["stt_provider"] == "disabled"

    res = client.get("/api/v1/search", params={"q": "Áo Khoác"})
    assert res.status_code == 200
    s = res.json()
    assert s["retrieval_mode"] == "bm25_only"
    assert s["total"] >= 1

    tr = client.post(
        "/api/v1/search/transcribe",
        files={"audio": ("voice.webm", b"fake-audio-bytes-1234", "audio/webm")},
    )
    assert tr.status_code == 422
    assert tr.json()["code"] == "STT_DISABLED"
