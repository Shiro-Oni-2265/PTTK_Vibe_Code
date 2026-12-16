from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings


class UploadRepository:
    @staticmethod
    def save(folder: str, owner_id: int, filename: str, content: bytes) -> Path:
        directory = Path(settings.upload_dir) / folder
        if folder == "returns":
            directory /= str(owner_id)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / filename
        path.write_bytes(content)
        return path

    @staticmethod
    def evidence(owner_id: int, filename: str) -> tuple[Path, datetime]:
        path = Path(settings.upload_dir) / "returns" / str(owner_id) / filename
        if not path.is_file():
            raise FileNotFoundError(filename)
        return path, datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
