"""Exercise the real migration, provisioning and API in a fresh process."""
import os
import subprocess
import sys
from pathlib import Path


def test_production_install(tmp_path):
    env = dict(os.environ, APP_ENV="production", FRONTEND_ORIGIN="https://shop.example",
               AI_WARMUP_ON_STARTUP="false", HF_HUB_OFFLINE="1", GEMINI_API_KEY="",
               DATABASE_URL=f"sqlite:///{tmp_path.as_posix()}/production.db")
    env["UPLOAD_DIR"] = str(tmp_path / "uploads")
    env["AI_INDEX_DIR"] = str(tmp_path / "index")
    check = """
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from scripts.bootstrap_admin import bootstrap
from scripts.seed import seed
from app.main import app
from app.core.config import settings
import pytest

command.upgrade(Config("alembic.ini"), "head")
with pytest.raises(RuntimeError):
    seed()
with pytest.raises(RuntimeError):
    with TestClient(app):
        pass
bootstrap("owner@example.org", "testing-only-password")
with pytest.raises(RuntimeError):
    bootstrap("other@example.org", "testing-only-password")
with TestClient(app, base_url=settings.frontend_origin) as client:
    assert client.get("/api/v1/ready").status_code == 200
    assert client.get("/api/docs").status_code == 404
    login = "/api/v1/auth/login"
    denied = client.post(login, headers={"Origin":"https://other.example"})
    assert denied.status_code == 403
    assert denied.headers["cache-control"] == "no-store"
    assert denied.headers["x-content-type-options"] == "nosniff"
    response = client.post(login, json={"email":"owner@example.org","password":"testing-only-password"})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert all("Secure" in value for value in response.headers.get_list("set-cookie"))
    # Start with an empty installation and exercise the actual production COD flow.
    from io import BytesIO
    from PIL import Image

    def post(actor, path, data):
        result = actor.post("/api/v1/" + path, json=data)
        assert result.is_success, result.text
        return result.json()

    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    seller = TestClient(app, base_url=settings.frontend_origin)
    buyer = TestClient(app, base_url=settings.frontend_origin)
    for actor, role in ((seller, "seller"), (buyer, "customer")):
        auth = post(actor, "auth/register", dict(email=role+"@example.org",
                    password="testing-only-password", role=role, full_name="Người dùng"))
        actor.headers["X-CSRF-Token"] = auth["csrf_token"]
    shop = seller.get("/api/v1/seller/shop").json()
    post(client, f"admin/shops/{shop['id']}/moderate", {"action": "approve"})
    png = BytesIO()
    Image.new("RGB", (20, 20), "blue").save(png, format="PNG")
    uploaded = seller.post("/api/v1/uploads/image?subfolder=products",
                           files={"file": ("product.png", png.getvalue(), "image/png")})
    image_url = uploaded.json()["url"]
    category = client.get("/api/v1/categories").json()[0]
    product = post(seller, "seller/products", dict(category_id=category["id"], name="Áo gió",
                   image_urls=[image_url], variants=[dict(sku="A01", price=199000, stock_available=3)]))
    post(client, f"admin/products/{product['id']}/moderate", {"action": "approve"})
    address = post(buyer, "addresses", dict(recipient_name="Người mua", phone="0902222222",
                   province="Hà Nội", district="Cầu Giấy", ward="Dịch Vọng", street_address="16 Phố Mới"))
    cart = post(buyer, "cart/items", dict(variant_id=product["variants"][0]["id"], quantity=2))
    item = cart["groups"][0]["items"][0]
    order = post(buyer, "checkout", dict(payment_method="cod", address_id=address["id"],
                 idempotency_key="first-cod", expected_items=[item]))[0]
    assert order["total_amount"] == 398000
    assert order["payment_status"] == "unpaid"
    del client.headers["X-CSRF-Token"]
    assert client.post("/api/v1/auth/logout").status_code == 403
    headers = {"X-CSRF-Token":response.json()["csrf_token"]}
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401
    for i in range(11):
        assert client.post(login, json={}).status_code == 422
    assert client.post(login, json={}).status_code == 429

from scripts.backup import backup
from pathlib import Path
import sqlite3

target = Path(settings.upload_dir).parent / "snapshot"
backup(target)
assert (target / "COMPLETE").exists()
with sqlite3.connect(target / "market.db") as restored:
    assert restored.execute("SELECT COUNT(*) FROM users").fetchone() == (3,)
    assert restored.execute("SELECT COUNT(*) FROM categories").fetchone() == (6,)
from scripts.restore import restore
with pytest.raises(FileExistsError):
    restore(target)
original_url = settings.database_url
recovery = target.parent / "recovery"
settings.database_url = "sqlite:///" + (recovery / "market.db").as_posix()
settings.upload_dir = str(recovery / "market.uploads")
settings.ai_index_dir = str(recovery / "market.index")
with pytest.raises(ValueError):
    restore(target / "missing")
restore(target)
assert (Path(settings.upload_dir) / "products" / Path(image_url).name).is_file()
with sqlite3.connect(recovery / "market.db") as db:
    assert db.execute("SELECT order_code, total_amount FROM orders").fetchall() == [(order["order_code"], 398000)]
    assert db.execute("SELECT stock_available, stock_reserved FROM product_variants").fetchall() == [(1, 2)]
    assert db.execute("SELECT COUNT(*) FROM sessions").fetchone() == (0,)
with pytest.raises(FileExistsError):
    restore(target)
settings.database_url = original_url
settings.app_env = "development"
with pytest.raises(RuntimeError):
    with TestClient(app):
        pass
"""
    subprocess.run([sys.executable, "-c", check], cwd=Path(__file__).resolve().parents[1],
                   env=env, check=True, timeout=90)
