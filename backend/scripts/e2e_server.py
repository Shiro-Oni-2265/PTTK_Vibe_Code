"""Run an ephemeral test server without touching the local shop database."""
import os
import sys
from threading import Thread
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from alembic import command
from alembic.config import Config


if __name__ == "__main__":
    with TemporaryDirectory(prefix="bang-e2e-") as folder:
        root = Path(folder)
        os.environ.update(
            APP_ENV="test",
            DATABASE_URL=f"sqlite:///{root.as_posix()}/shop.db",
            UPLOAD_DIR=str(root / "uploads"),
            AI_INDEX_DIR=str(root / "index"),
            HF_HUB_OFFLINE="1",
            # This fixture indexes only text. Avoid loading an unused embedding model
            # in a background thread during browser tests.
            AI_WARMUP_ON_STARTUP="false",
            INTERPRET_PROVIDER="local",
            GEMINI_API_KEY="",
            LLAMA_SERVER_URL="http://127.0.0.1:1",
        )
        command.upgrade(Config("alembic.ini"), "head")
        from scripts.seed import seed
        seed()
        from app.data.database import SessionLocal
        from app.business.ai.index_manager import hybrid_index
        with SessionLocal() as db:
            hybrid_index.rebuild(db, compute_embeddings=False)
        from app.data.database import engine
        server = uvicorn.Server(uvicorn.Config(
            "app.main:app", host="127.0.0.1", port=int(os.environ["E2E_API_PORT"]), access_log=False
        ))

        def stop_on_parent_exit():
            sys.stdin.buffer.read()
            server.should_exit = True

        Thread(target=stop_on_parent_exit, daemon=True).start()
        try:
            server.run()
        finally:
            engine.dispose()
