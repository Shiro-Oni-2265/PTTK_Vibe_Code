from dataclasses import asdict
import json
from typing import BinaryIO, Protocol

from sqlalchemy.orm import Session

from app.business.ai.index_manager import hybrid_index
from app.business.ai.llama_client import LlamaVLClient, is_gemini_interpret_configured
from app.business.ai.stt_service import is_gemini_stt_configured, is_whisper_available, transcribe_audio_bytes
from app.business.ai.vi_rules import build_intent_chips, rule_parse_intent
from app.business.domain.search import SearchFilter, SearchResult, VoiceTranscript
from app.business.dto.ai_search import (
    AICapabilitiesResponse,
    SearchExecuteRequest,
    SearchExecuteResponse,
    SearchIntent,
    SearchInterpretResponse,
    TranscribeResponse,
)
from app.business.mappers import SearchIntentMapper
from app.business.services.catalog_service import CatalogService
from app.core.config import settings
from app.core.exceptions import ValidationAppError
from app.core.spec_matcher import canonical_spec_key
from app.data.repositories.catalog_repo import CatalogRepository


_llama_client = LlamaVLClient()


class SearchUpload(Protocol):
    file: BinaryIO
    filename: str | None

    @property
    def content_type(self) -> str | None: ...


class SearchService:
    def __init__(self, db: Session):
        self.db = db

    def search_capabilities(self):
        hybrid_index.ensure_loaded(self.db)
        llama_ok = _llama_client.is_healthy()
        gemini_interp_ok = is_gemini_interpret_configured()
        whisper_ok = is_whisper_available()
        gemini_stt_ok = is_gemini_stt_configured()
        emb_ok = settings.local_ai_enabled and (hybrid_index.embeddings is not None)
        if not settings.local_ai_enabled:
            stt_mode = "gemini_only" if gemini_stt_ok else "disabled"
            if gemini_interp_ok or gemini_stt_ok:
                msg = "AI cục bộ đang tạm tắt — đang dùng BM25 nhanh + Gemini API."
            else:
                msg = "AI cục bộ đang tạm tắt — tìm kiếm từ khóa tiếng Việt (BM25) vẫn hoạt động."
        else:
            stt_mode = "hybrid_gemini_whisper" if gemini_stt_ok else "whisper_local"
            if gemini_interp_ok or gemini_stt_ok:
                msg = "AI Tăng tốc (Gemini Flash-Lite + Qwen3-VL/Whisper fallback + E5 Cache) đang sẵn sàng."
            elif llama_ok:
                msg = "AI cục bộ (Qwen3-VL + Whisper cục bộ + E5 Hybrid) đang sẵn sàng."
            else:
                msg = "AI Qwen3-VL chưa khởi động — tìm kiếm từ khóa tiếng Việt và hybrid index vẫn hoạt động."
        return AICapabilitiesResponse(
            text_ai_ready=llama_ok or gemini_interp_ok,
            vision_ai_ready=llama_ok or gemini_interp_ok,
            voice_stt_ready=gemini_stt_ok or whisper_ok,
            gemini_stt_ready=gemini_stt_ok,
            stt_provider=stt_mode,
            embedding_ready=emb_ok,
            index_document_count=len(hybrid_index.docs),
            llama_model=settings.llama_model_name,
            whisper_model=settings.whisper_model,
            embedding_model=settings.embedding_model,
            message=msg,
        )

    def keyword_search(
        self,
        q: str | None,
        category: str | None,
        shop: str | None,
        min_price: int | None,
        max_price: int | None,
        in_stock_only: bool,
        sort: str,
        page: int,
        page_size: int,
        product_type: str | None = None,
        spec_filters: dict[str, str] | None = None,
    ):
        intent = rule_parse_intent(q, source="keyword") if (q and q.strip()) else SearchIntent(source="keyword")
        filters = SearchFilter(
            category_slug=category,
            shop_slug=shop,
            product_type=product_type,
            min_price=min_price,
            max_price=max_price,
            in_stock_only=in_stock_only,
            spec_filters=spec_filters,
            sort=sort,
        )
        return self._search(intent, filters, intent.normalized_query.strip(), page, page_size)

    @staticmethod
    def transcribe_voice(audio: SearchUpload):
        raw = audio.file.read(10 * 1024 * 1024 + 1)
        transcript, duration, latency_ms, provider, fallback_notice = transcribe_audio_bytes(
            raw,
            filename=audio.filename or "audio.webm",
            content_type=audio.content_type,
        )
        voice = VoiceTranscript(
            transcript=transcript,
            duration_seconds=duration,
            provider=provider,
            fallback_notice=fallback_notice,
        )
        normalized_transcript = voice.normalized_text()
        payload = asdict(voice)
        payload["transcript"] = normalized_transcript
        return TranscribeResponse(**payload, latency_ms=latency_ms)

    @staticmethod
    def interpret_search(
        text: str | None,
        image: SearchUpload | None,
        previous_intent: str | None = None,
    ):
        clean_text = VoiceTranscript(transcript=text or "", duration_seconds=0.0, provider="text").normalized_text() if text else None
        img_bytes = image.file.read(settings.max_upload_bytes + 1) if image is not None else None
        intent_dto, latency_ms = _llama_client.interpret(text=clean_text, image_bytes=img_bytes)
        intent_dom = SearchIntentMapper.to_domain(intent_dto)

        if previous_intent and previous_intent.strip():
            try:
                prev_raw = json.loads(previous_intent)
                prev_dto = SearchIntent.model_validate(prev_raw)
                prev_dom = SearchIntentMapper.to_domain(prev_dto)
                intent_dom = prev_dom.merge_follow_up(intent_dom)
            except Exception:
                raise ValidationAppError("Ngữ cảnh tìm kiếm trước đó không hợp lệ.")

        needs_clarification = intent_dom.requires_clarification()
        if needs_clarification and not intent_dom.clarification_needed:
            intent_dom.clarification_needed = "Bạn muốn tìm loại sản phẩm cụ thể nào (ví dụ: áo khoác, tai nghe, laptop, sách)?"
        final_dto = SearchIntentMapper.to_dto(intent_dom)
        return SearchInterpretResponse(
            intent=final_dto,
            chips=build_intent_chips(final_dto),
            requires_clarification=needs_clarification,
            latency_ms=latency_ms,
        )

    def execute_search(self, payload: SearchExecuteRequest):
        intent = payload.intent
        merged_specs: dict[str, str] = {}
        for ak, av in (intent.attributes or {}).items():
            if av and str(av).strip():
                canon, _ = canonical_spec_key(ak)
                if canon in ("ram", "storage", "size", "isbn", "os", "connection_type", "author", "material"):
                    merged_specs[canon] = str(av).strip()
        for fk, fv in (payload.spec_filters or {}).items():
            if fv and str(fv).strip():
                canon, _ = canonical_spec_key(fk)
                merged_specs[canon if canon != "text" else fk] = str(fv).strip()

        filters = SearchFilter(
            category_slug=payload.category_slug or intent.category_slug,
            shop_slug=payload.shop_slug,
            product_type=payload.product_type,
            min_price=payload.min_price,
            max_price=payload.max_price,
            in_stock_only=payload.in_stock_only,
            spec_filters=merged_specs or None,
            sort=payload.sort,
        )

        parts = [intent.normalized_query]
        for v in intent.attributes.values():
            if v and v.lower() not in intent.normalized_query.lower():
                parts.append(v)
        if intent.image_description and not intent.normalized_query:
            parts.append(intent.image_description)
        retrieval_query = " ".join(p.strip() for p in parts if p and p.strip()).strip()

        return self._search(intent, filters, retrieval_query, payload.page, payload.page_size)

    def _search(
        self, intent: SearchIntent, filters: SearchFilter, retrieval_query: str, page: int, page_size: int
    ) -> SearchExecuteResponse:
        filters = filters.with_price_defaults(intent.min_price, intent.max_price)
        criteria = filters.matching_criteria()
        ids_ordered = None
        mode = "sql_filter"
        if retrieval_query:
            # Filter candidates before the index truncates its ranking.
            candidate_ids = CatalogRepository(self.db).matching_public_product_ids(**criteria)
            ids_ordered, mode = hybrid_index.search_rrf(
                self.db,
                retrieval_query,
                exclude_terms=intent.exclude_terms,
                candidate_ids=candidate_ids,
                top_k=80,
            )

        products = CatalogService(self.db).list_public_products(
            **criteria,
            sort=filters.sort,
            page=page,
            page_size=page_size,
            product_ids_ordered=ids_ordered,
        )
        applied = intent.model_copy(update={
            "category_slug": filters.category_slug,
            "min_price": filters.min_price,
            "max_price": filters.max_price,
        })
        applied_dom = SearchIntentMapper.to_domain(applied)
        needs_clarification = applied_dom.requires_clarification()
        result = SearchResult(
            items=products.items,
            total=products.total,
            page=products.page,
            page_size=products.page_size,
            applied_intent=applied,
            applied_filters=filters,
            retrieval_mode=mode,
        )
        return SearchExecuteResponse(
            items=result.items,
            total=result.total,
            page=result.page,
            page_size=result.page_size,
            total_pages=result.total_pages,
            applied_intent=result.applied_intent,
            chips=build_intent_chips(result.applied_intent),
            requires_clarification=needs_clarification,
            retrieval_mode=result.retrieval_mode,
        )
