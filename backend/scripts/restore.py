"""Restore a trusted snapshot into a fresh production location while the API is stopped."""
import os
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile

from app.core.config import settings


def restore(snapshot: Path) -> None:
    if not settings.production:
        raise RuntimeError("Set APP_ENV=production first")
    database = Path(settings.database_url.removeprefix("sqlite:///"))
    uploads = Path(settings.upload_dir)
    source = snapshot / "market.db"
    images = snapshot / "market.uploads"
    if not (snapshot / "COMPLETE").is_file() or not source.is_file() or not images.is_dir():
        raise ValueError("Incomplete backup")
    if any(p.is_symlink() for p in (source, images)) or any(p.is_symlink() for p in images.rglob("*")):
        raise ValueError("Backup contains symbolic links")
    for target in (database, uploads, Path(settings.ai_index_dir)):
        if target.resolve().is_relative_to(snapshot.resolve()):
            raise ValueError("Choose a destination outside the backup")
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
    for suffix in ("-wal", "-shm", "-journal"):
        if Path(str(database) + suffix).exists():
            raise FileExistsError("SQLite sidecars already exist")

    database.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=database.parent) as tmp:
        staged = Path(tmp) / "market.db"
        with closing(sqlite3.connect(source.resolve().as_uri() + "?immutable=1", uri=True)) as src:
            with closing(sqlite3.connect(staged)) as db:
                src.backup(db)
                if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise RuntimeError("Invalid database")
                if db.execute("PRAGMA foreign_key_check").fetchone():
                    raise RuntimeError("Invalid foreign keys")
                if not db.execute("SELECT 1 FROM audit_logs WHERE action='production_initialized'").fetchone():
                    raise RuntimeError("Expected a production snapshot")
                # Never reactivate a session revoked after the snapshot.
                db.execute("DELETE FROM sessions")
                db.commit()
        shutil.copytree(images, uploads)
        # Publish the checked database last, without replacing an existing file.
        os.link(staged, database)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("python -m scripts.restore <snapshot-directory>")
    restore(Path(sys.argv[1]))
    print("Restored. Run migrations and verify orders and uploads before accepting traffic.")
