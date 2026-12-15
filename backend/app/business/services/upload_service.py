import io
import re
import uuid
from pathlib import Path
from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError

from app.core.config import settings
from app.core.exceptions import ValidationAppError


ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


def evidence_path(owner_id: int, url: str) -> Path:
    prefix = f"/api/v1/evidence/{owner_id}/"
    name = url.removeprefix(prefix)
    if not url.startswith(prefix) or not re.fullmatch(r"[0-9a-f]{32}\.(jpg|png|webp)", name):
        raise ValidationAppError("Đường dẫn ảnh minh chứng không hợp lệ.")
    path = Path(settings.upload_dir) / "returns" / str(owner_id) / name
    if not path.is_file():
        raise ValidationAppError("Không tìm thấy ảnh minh chứng.")
    return path


class UploadService:
    @staticmethod
    async def save_validated_image(file: UploadFile, subfolder: str, owner_id: int) -> str:
        raw = await file.read(settings.max_upload_bytes + 1)
        if not raw:
            raise ValidationAppError("Tệp ảnh trống.", field_errors={"file": "Vui lòng chọn tệp ảnh."})
        if len(raw) > settings.max_upload_bytes:
            raise ValidationAppError(
                "Ảnh vượt quá dung lượng tối đa 5MB.",
                field_errors={"file": "Dung lượng tối đa là 5MB."},
            )

        try:
            with Image.open(io.BytesIO(raw)) as img:
                if img.width * img.height > 16_000_000:
                    raise ValidationAppError("Ảnh vượt quá 16 triệu điểm ảnh.")
                img.verify()
            with Image.open(io.BytesIO(raw)) as img:
                fmt = (img.format or "").upper()
                if fmt not in ALLOWED_FORMATS:
                    raise ValidationAppError(
                        "Chỉ chấp nhận ảnh định dạng JPG, PNG hoặc WEBP.",
                        field_errors={"file": "Định dạng ảnh không hợp lệ."},
                    )
                # Re-encode cleanly to strip any malformed metadata
                if fmt == "JPEG" and img.mode not in ("RGB", "L"):
                    img = img.convert("RGB")
                elif fmt in ("PNG", "WEBP") and img.mode not in ("RGB", "RGBA", "L"):
                    img = img.convert("RGBA")

                max_dim = 1600
                if max(img.size) > max_dim:
                    img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

                target_dir = Path(settings.upload_dir) / subfolder
                if subfolder == "returns":
                    target_dir /= str(owner_id)
                target_dir.mkdir(parents=True, exist_ok=True)
                ext = ALLOWED_FORMATS[fmt]
                filename = f"{uuid.uuid4().hex}{ext}"
                out_path = target_dir / filename
                save_kwargs = {"quality": 88} if fmt in ("JPEG", "WEBP") else {}
                img.info.clear()
                img.save(out_path, format=fmt, **save_kwargs)
        except ValidationAppError:
            raise
        except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError):
            raise ValidationAppError(
                "Tệp tải lên không phải là ảnh hợp lệ.",
                field_errors={"file": "Không thể giải mã ảnh."},
            )

        if subfolder == "returns":
            return f"/api/v1/evidence/{owner_id}/{filename}"
        return f"/static/uploads/{subfolder}/{filename}"
