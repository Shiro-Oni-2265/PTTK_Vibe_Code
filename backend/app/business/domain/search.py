"""Search domain entities (SearchFilter, VoiceTranscript, SearchIntent, SearchResult) independent of HTTP and persistence."""
from dataclasses import dataclass, field, replace
import re
from typing import Generic, TypeVar
import unicodedata


_VAGUE_STOPWORDS: frozenset[str] = frozenset(
    {
        "mua",
        "tim",
        "kiem",
        "giup",
        "toi",
        "cho",
        "minh",
        "em",
        "anh",
        "chi",
        "ban",
        "shop",
        "san",
        "pham",
        "do",
        "mon",
        "cai",
        "nay",
        "kia",
        "gi",
        "nao",
        "dep",
        "tot",
        "re",
        "xin",
        "tu",
        "van",
        "nen",
        "co",
        "khong",
        "loai",
        "kieu",
        "hang",
        "cua",
        "mot",
        "vai",
        "nhung",
        "va",
        "hoac",
        "voi",
        "tam",
        "gia",
        "duoi",
        "tren",
        "khoang",
    }
)


def _strip_accents_domain(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


@dataclass(frozen=True)
class SearchFilter:
    category_slug: str | None = None
    shop_slug: str | None = None
    product_type: str | None = None
    min_price: int | None = None
    max_price: int | None = None
    in_stock_only: bool = False
    spec_filters: dict[str, str] | None = None
    sort: str = "relevant"

    def with_price_defaults(self, minimum: int | None, maximum: int | None) -> "SearchFilter":
        """An explicit bound, including zero, takes precedence over a parsed price."""
        return replace(
            self,
            min_price=minimum if self.min_price is None else self.min_price,
            max_price=maximum if self.max_price is None else self.max_price,
        )

    def matching_criteria(self) -> dict:
        """Use identical constraints before ranking and when fetching the page."""
        return dict(
            category_slug=self.category_slug,
            shop_slug=self.shop_slug,
            product_type=self.product_type,
            min_price=self.min_price,
            max_price=self.max_price,
            in_stock_only=self.in_stock_only,
            spec_filters=self.spec_filters,
        )


@dataclass(frozen=True)
class VoiceTranscript:
    transcript: str
    duration_seconds: float
    provider: str
    fallback_notice: str | None = None
    language: str = "vi"

    def __post_init__(self):
        # Silent recordings are valid and carry an empty transcript.
        object.__setattr__(self, "transcript", self.normalized_text())

    def normalized_text(self) -> str:
        raw = self.transcript or ""
        if not raw.strip():
            return ""
        nfc = unicodedata.normalize("NFC", raw)
        single_line = nfc.replace("\r\n", "\n").replace("\r", "\n").replace("\n", " ")
        return re.sub(r"\s+", " ", single_line).strip()


@dataclass
class SearchIntent:
    """Domain SearchIntent evaluating ambiguity/clarification needs and supporting context-preserving refinement."""

    normalized_query: str = ""
    category_slug: str | None = None
    attributes: dict[str, str] = field(default_factory=dict)
    min_price: int | None = None
    max_price: int | None = None
    exclude_terms: list[str] = field(default_factory=list)
    clarification_needed: str | None = None
    image_description: str | None = None
    source: str = "keyword"
    fallback_notice: str | None = None

    def _has_specific_product_signal(self) -> bool:
        if self.category_slug and self.category_slug.strip():
            return True
        for text in (self.normalized_query, self.image_description or ""):
            norm = _strip_accents_domain(text or "")
            tokens = [
                tok
                for tok in re.findall(r"[a-z0-9]+", norm)
                if len(tok) >= 2
                and not tok.isdigit()
                and not re.fullmatch(r"\d+(?:[.,]\d+)?(?:k|tr|trieu|nghin|ngan|d|vnd|dong)?", tok)
            ]
            meaningful = [tok for tok in tokens if tok not in _VAGUE_STOPWORDS]
            if meaningful:
                return True
        # Concrete technical specs like ISBN, RAM, OS, connection_type identify a product group even without category
        specific_attr_keys = {"isbn", "ram", "storage", "os", "connection_type", "author", "dung lượng", "hệ điều hành", "tác giả"}
        for k, v in (self.attributes or {}).items():
            if (v or "").strip() and (k or "").strip().lower() in specific_attr_keys:
                return True
        return False

    def requires_clarification(self) -> bool:
        if self.clarification_needed and self.clarification_needed.strip():
            return True
        if (self.source or "keyword").strip().lower() == "keyword":
            return False
        return not self._has_specific_product_signal()

    def merge_follow_up(self, follow_up: "SearchIntent") -> "SearchIntent":
        merged_attrs = dict(self.attributes or {})
        for k, v in (follow_up.attributes or {}).items():
            if v and str(v).strip():
                merged_attrs[k] = str(v).strip()

        merged_excludes = list(dict.fromkeys([*(self.exclude_terms or []), *(follow_up.exclude_terms or [])]))
        base_q = "" if self.requires_clarification() else self.normalized_query.strip()
        next_q = (follow_up.normalized_query or "").strip()
        if next_q and base_q and next_q.lower() not in base_q.lower():
            combined_q = f"{base_q} {next_q}".strip()
        else:
            combined_q = next_q or base_q

        merged = SearchIntent(
            normalized_query=combined_q,
            category_slug=follow_up.category_slug or self.category_slug,
            attributes=merged_attrs,
            min_price=follow_up.min_price if follow_up.min_price is not None else self.min_price,
            max_price=follow_up.max_price if follow_up.max_price is not None else self.max_price,
            exclude_terms=merged_excludes,
            clarification_needed=follow_up.clarification_needed,
            image_description=follow_up.image_description or self.image_description,
            source=follow_up.source or self.source,
            fallback_notice=follow_up.fallback_notice or self.fallback_notice,
        )
        if merged._has_specific_product_signal() and not follow_up.clarification_needed:
            merged.clarification_needed = None
        return merged


ProductT = TypeVar("ProductT")
IntentT = TypeVar("IntentT")


@dataclass(frozen=True)
class SearchResult(Generic[ProductT, IntentT]):
    items: list[ProductT]
    applied_intent: IntentT
    applied_filters: SearchFilter
    total: int
    page: int
    page_size: int
    retrieval_mode: str

    @property
    def total_pages(self) -> int:
        return max(1, (self.total + self.page_size - 1) // self.page_size)
