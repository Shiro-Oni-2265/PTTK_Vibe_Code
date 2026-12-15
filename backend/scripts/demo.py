"""Run a persistent local demo without modifying development or production stores."""
import argparse
import os
from pathlib import Path
import subprocess
import threading
import uuid

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "backend/data/demo"
ORIGIN = "http://127.0.0.1:5190"
API_PORT = 8019


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh", action="store_true", help="Start a new copy while retaining the previous one")
    parser.add_argument("--prepare", action="store_true", help="Prepare the data and exit")
    args = parser.parse_args()
    os.chdir(ROOT / "backend")
    DATA.mkdir(exist_ok=True, parents=True)
    pointer = DATA / "current"
    create = args.fresh or not pointer.exists()
    key = uuid.uuid4().hex if create else uuid.UUID(pointer.read_text().strip()).hex
    folder = DATA / key
    if create:
        folder.mkdir()
    dbfile = folder / "demo.db"
    if not create and not dbfile.is_file():
        raise RuntimeError("Demo database missing. Use --fresh for a new demo.")
    os.environ.update(APP_ENV="test", DATABASE_URL=f"sqlite:///{dbfile.as_posix()}",
                      AI_INDEX_DIR=str(folder / "index"), UPLOAD_DIR=str(folder / "uploads"),
                      FRONTEND_ORIGIN=ORIGIN, HF_HUB_OFFLINE="1",
                      SESSION_COOKIE_NAME="bm_demo_session", CSRF_COOKIE_NAME="bm_demo_csrf")
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text
    from app.data.database import SessionLocal
    from app.business.ai.index_manager import hybrid_index
    from scripts.demo_data import populate
    from scripts.seed import seed
    command.upgrade(Config("alembic.ini"), "head")
    if create:
        seed()
    with SessionLocal() as db:
        if create:
            populate(db)
            hybrid_index.rebuild(db, compute_embeddings=False)
        if not db.scalar(text("select count(*) from audit_logs where action='demo_ready'")):
            raise RuntimeError("Incomplete demo")
        if db.execute(text("pragma foreign_key_check")).first():
            raise RuntimeError("Invalid foreign keys")
        for table in ("users", "shops", "products", "product_variants", "orders", "reviews",
                      "cart_items", "return_requests", "support_tickets", "settlements"):
            print(table, db.scalar(text(f"select count(*) from {table}")))
    if create:
        tmp = DATA / (key + ".tmp")
        tmp.write_text(key)
        tmp.replace(pointer)
    print("Database:", dbfile, flush=True)
    if args.prepare:
        return
    import uvicorn
    server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=API_PORT, access_log=False))
    sock = server.config.bind_socket()
    frontend = subprocess.Popen(["node", "node_modules/vite/bin/vite.js", "--port", "5190", "--strictPort"],
                                 cwd=ROOT / "frontend",
                                 env={**os.environ, "VITE_API_TARGET": f"http://127.0.0.1:{API_PORT}"})
    def watch():
        frontend.wait()
        server.should_exit = True
    threading.Thread(target=watch, daemon=True).start()
    try:
        server.run(sockets=[sock])
    finally:
        if frontend.poll() is None:
            frontend.terminate()
            frontend.wait()


if __name__ == "__main__":
    main()
