"""Exercise the real migration, provisioning and API in a fresh process."""
import os
import subprocess
import sys
from pathlib import Path


def test_production_install(tmp_path):
    env = dict(os.environ, APP_ENV="production", FRONTEND_ORIGIN="https://shop.example",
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
    assert restored.execute("SELECT COUNT(*) FROM users").fetchone() == (1,)
    assert restored.execute("SELECT COUNT(*) FROM categories").fetchone() == (6,)
settings.app_env = "development"
with pytest.raises(RuntimeError):
    with TestClient(app):
        pass
"""
    subprocess.run([sys.executable, "-c", check], cwd=Path(__file__).resolve().parents[1],
                   env=env, check=True, timeout=90)
