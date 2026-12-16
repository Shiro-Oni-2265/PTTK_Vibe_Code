"""Pure-Python Review domain entity supporting creation validation and immutable-identity editing."""
from dataclasses import dataclass
from datetime import datetime, timezone

from app.business.domain.users import DomainRuleError


@dataclass
class Review:
    """Buyer product review tied to a delivered OrderItem."""

    id: int | None
    order_item_id: int
    order_id: int
    product_id: int
    customer_id: int
    rating: int
    comment: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @staticmethod
    def _normalize_comment(raw: str) -> str:
        text = (raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
        if not text:
            return ""
        lines = [" ".join(line.split()) for line in text.split("\n")]
        cleaned_lines: list[str] = []
        prev_blank = False
        for ln in lines:
            if not ln:
                if not prev_blank:
                    cleaned_lines.append("")
                prev_blank = True
            else:
                cleaned_lines.append(ln)
                prev_blank = False
        return "\n".join(cleaned_lines).strip()

    def edit(self, rating: int, comment: str) -> None:
        if isinstance(rating, bool) or not isinstance(rating, int) or not (1 <= rating <= 5):
            raise DomainRuleError(
                "Điểm đánh giá phải là số nguyên từ 1 đến 5 sao.",
                code="INVALID_RATING",
                status_code=422,
            )
        cleaned = self._normalize_comment(comment)
        if len(cleaned) > 1500:
            raise DomainRuleError(
                "Nội dung đánh giá không được vượt quá 1.500 ký tự.",
                code="COMMENT_TOO_LONG",
                status_code=422,
            )
        self.rating = rating
        self.comment = cleaned
        self.updated_at = datetime.now(timezone.utc)
