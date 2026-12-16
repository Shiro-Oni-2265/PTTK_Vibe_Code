import io
import uuid
from pathlib import Path
from typing import Protocol

from app.business.domain.evidence import ReturnEvidence
from app.data.repositories.upload_repo import UploadRepository
from PIL import Image, UnidentifiedImageError

from app.core.config import settings
from app.core.exceptions import ValidationAppError


ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


class ImageUpload(Protocol):
    async def read(self, size: int) -> bytes: ...


def resolve_evidence(owner_id: int, url: str) -> tuple[ReturnEvidence, Path]:
    try:
        filename = ReturnEvidence.filename_for(owner_id, url)
        path, uploaded_at = UploadRepository.evidence(owner_id, filename)
    except ValueError as exc:
        raise ValidationAppError(str(exc)) from exc
    except FileNotFoundError as exc:
        raise ValidationAppError("Không tìm thấy ảnh minh chứng.") from exc
    return ReturnEvidence(owner_id, filename, uploaded_at), path


class UploadService:
    @staticmethod
    async def save_validated_image(file: ImageUpload, subfolder: str, owner_id: int) -> str:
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

                ext = ALLOWED_FORMATS[fmt]
                filename = f"{uuid.uuid4().hex}{ext}"
                buffer = io.BytesIO()
                save_kwargs = {"quality": 88} if fmt in ("JPEG", "WEBP") else {}
                img.info.clear()
                img.save(buffer, format=fmt, **save_kwargs)
                UploadRepository.save(subfolder, owner_id, filename, buffer.getvalue())
        except ValidationAppError:
            raise
        except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError):
            raise ValidationAppError(
                "Tệp tải lên không phải là ảnh hợp lệ.",
                field_errors={"file": "Không thể giải mã ảnh."},
            )

        if subfolder == "returns":
            _, uploaded_at = UploadRepository.evidence(owner_id, filename)
            return ReturnEvidence(owner_id, filename, uploaded_at).image_url
        return f"/static/uploads/{subfolder}/{filename}"
