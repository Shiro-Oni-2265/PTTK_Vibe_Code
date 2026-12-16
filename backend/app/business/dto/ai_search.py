from typing import Any
from pydantic import BaseModel, Field

from app.business.dto.catalog import ProductCardOut


class SearchIntent(BaseModel):
    normalized_query: str = ""
    category_slug: str | None = None
    attributes: dict[str, str] = Field(default_factory=dict)
    min_price: int | None = None
    max_price: int | None = None
    exclude_terms: list[str] = Field(default_factory=list)
    clarification_needed: str | None = None
    image_description: str | None = None
    source: str = "keyword"  # qwen_vl | rule_fallback | keyword
    fallback_notice: str | None = None


class SearchInterpretResponse(BaseModel):
    intent: SearchIntent
    chips: list[dict[str, Any]] = Field(default_factory=list)
    requires_clarification: bool = False
    latency_ms: int = 0


class SearchExecuteRequest(BaseModel):
    intent: SearchIntent
    category_slug: str | None = None
    shop_slug: str | None = None
    product_type: str | None = None
    min_price: int | None = None
    max_price: int | None = None
    in_stock_only: bool = False
    spec_filters: dict[str, str] = Field(default_factory=dict)
    sort: str = "relevant"
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=60)


class SearchExecuteResponse(BaseModel):
    items: list[ProductCardOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    applied_intent: SearchIntent
    chips: list[dict[str, Any]] = Field(default_factory=list)
    requires_clarification: bool = False
    retrieval_mode: str = "hybrid_rrf"  # hybrid_rrf | bm25_fallback | sql_filter


class TranscribeResponse(BaseModel):
    transcript: str
    language: str = "vi"
    duration_seconds: float = 0.0
    latency_ms: int = 0
    provider: str = "whisper_local"  # gemini | whisper_local
    fallback_notice: str | None = None


class AICapabilitiesResponse(BaseModel):
    text_ai_ready: bool
    vision_ai_ready: bool
    voice_stt_ready: bool
    gemini_stt_ready: bool = False
    stt_provider: str = "whisper_local"
    embedding_ready: bool
    index_document_count: int
    llama_model: str
    whisper_model: str
    embedding_model: str
    message: str
