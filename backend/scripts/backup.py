"""Create a verified SQLite snapshot and copy immutable user uploads."""
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from app.core.config import settings


def backup(destination: Path) -> None:
    if not settings.production:
        raise RuntimeError("Set APP_ENV=production first")
    source = Path(settings.database_url.removeprefix("sqlite:///")).resolve(strict=True)
    uploads = Path(settings.upload_dir).resolve(strict=True)
    if destination.resolve().is_relative_to(uploads):
        raise ValueError("Use a backup location outside the upload tree")
    destination.mkdir(parents=True, exist_ok=False)
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
        with closing(sqlite3.connect(destination / "market.db")) as copy:
            db.backup(copy)
            if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("SQLite integrity check failed")
            if copy.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Invalid foreign keys")
    shutil.copytree(uploads, destination / "market.uploads")
    (destination / "COMPLETE").touch()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("python -m scripts.backup <new-directory>")
    backup(Path(sys.argv[1]))
