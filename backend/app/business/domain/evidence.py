"""Private image attached to a customer's return request."""
from dataclasses import dataclass
from datetime import datetime
import re


@dataclass(frozen=True)
class ReturnEvidence:
    owner_id: int
    filename: str
    uploaded_at: datetime

    @staticmethod
    def filename_for(owner_id: int, url: str) -> str:
        prefix = f"/api/v1/evidence/{owner_id}/"
        name = url.removeprefix(prefix)
        if not url.startswith(prefix) or not re.fullmatch(r"[0-9a-f]{32}\.(jpg|png|webp)", name):
            raise ValueError("Đường dẫn ảnh minh chứng không hợp lệ.")
        return name

    @property
    def image_url(self) -> str:
        return f"/api/v1/evidence/{self.owner_id}/{self.filename}"

    @property
    def media_type(self) -> str:
        ext = self.filename.rsplit(".", 1)[1]
        return "image/jpeg" if ext == "jpg" else f"image/{ext}"
