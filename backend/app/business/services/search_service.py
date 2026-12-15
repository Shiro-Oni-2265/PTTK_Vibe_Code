from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.business.ai.index_manager import hybrid_index
from app.business.ai.llama_client import LlamaVLClient, is_gemini_interpret_configured
from app.business.ai.stt_service import is_gemini_stt_configured, is_whisper_available, transcribe_audio_bytes
from app.business.ai.vi_rules import build_intent_chips, rule_parse_intent
from app.business.dto.ai_search import (
    AICapabilitiesResponse,
    SearchExecuteRequest,
    SearchExecuteResponse,
    SearchIntent,
    SearchInterpretResponse,
    TranscribeResponse,
)
from app.business.services.catalog_service import CatalogService
from app.core.config import settings


_llama_client = LlamaVLClient()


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

    def keyword_search(self, q: str | None, category: str | None, shop: str | None, min_price: int | None, max_price: int | None, in_stock_only: bool, sort: str, page: int, page_size: int):
        intent = rule_parse_intent(q, source="keyword") if (q and q.strip()) else SearchIntent(source="keyword")
        # UI filters ALWAYS override intent; inferred category stays as a chip, not a hard SQL drop
        eff_cat = category
        eff_min = min_price if min_price is not None else intent.min_price
        eff_max = max_price if max_price is not None else intent.max_price

        applied_intent = intent.model_copy(
            update={"category_slug": eff_cat, "min_price": eff_min, "max_price": eff_max}
        )

        ids_ordered = None
        mode = "sql_filter"
        search_query = applied_intent.normalized_query.strip()
        if search_query:
            ids_ordered, mode = hybrid_index.search_rrf(
                self.db,
                search_query,
                exclude_terms=applied_intent.exclude_terms,
                top_k=80,
            )

        res = CatalogService(self.db).list_public_products(
            category_slug=eff_cat,
            shop_slug=shop,
            min_price=eff_min,
            max_price=eff_max,
            in_stock_only=in_stock_only,
            sort=sort,
            page=page,
            page_size=page_size,
            product_ids_ordered=ids_ordered,
        )
        return SearchExecuteResponse(
            items=res.items,
            total=res.total,
            page=res.page,
            page_size=res.page_size,
            total_pages=res.total_pages,
            applied_intent=applied_intent,
            chips=build_intent_chips(applied_intent),
            retrieval_mode=mode,
        )

    @staticmethod
    def transcribe_voice(audio: UploadFile):
        raw = audio.file.read(10 * 1024 * 1024 + 1)
        transcript, duration, latency_ms, provider, fallback_notice = transcribe_audio_bytes(
            raw,
            filename=audio.filename or "audio.webm",
            content_type=audio.content_type,
        )
        return TranscribeResponse(
            transcript=transcript,
            language="vi",
            duration_seconds=duration,
            latency_ms=latency_ms,
            provider=provider,
            fallback_notice=fallback_notice,
        )

    @staticmethod
    def interpret_search(text: str | None, image: UploadFile | None):
        img_bytes = image.file.read(settings.max_upload_bytes + 1) if image is not None else None
        intent, latency_ms = _llama_client.interpret(text=text, image_bytes=img_bytes)
        return SearchInterpretResponse(
            intent=intent,
            chips=build_intent_chips(intent),
            latency_ms=latency_ms,
        )

    def execute_search(self, payload: SearchExecuteRequest):
        intent = payload.intent
        # UI filters are the final hard constraint (never relaxed on 0 results).
        # AI-inferred category_slug is surfaced as a chip for the user, not a hard SQL drop
        # so cross-category products (e.g. laptop backpack in travel vs fashion) are never lost.
        eff_cat = payload.category_slug
        eff_min = payload.min_price if payload.min_price is not None else intent.min_price
        eff_max = payload.max_price if payload.max_price is not None else intent.max_price

        # Compose retrieval query from normalized_query + confirmed attributes + image_description
        parts = [intent.normalized_query]
        for v in intent.attributes.values():
            if v and v.lower() not in intent.normalized_query.lower():
                parts.append(v)
        if intent.image_description and not intent.normalized_query:
            parts.append(intent.image_description)
        retrieval_query = " ".join(p.strip() for p in parts if p and p.strip()).strip()

        ids_ordered = None
        mode = "sql_filter"
        if retrieval_query:
            ids_ordered, mode = hybrid_index.search_rrf(
                self.db,
                retrieval_query,
                exclude_terms=intent.exclude_terms,
                top_k=80,
            )

        res = CatalogService(self.db).list_public_products(
            category_slug=eff_cat,
            shop_slug=payload.shop_slug,
            min_price=eff_min,
            max_price=eff_max,
            in_stock_only=payload.in_stock_only,
            sort=payload.sort,
            page=payload.page,
            page_size=payload.page_size,
            product_ids_ordered=ids_ordered,
        )
        applied = intent.model_copy(
            update={"category_slug": eff_cat, "min_price": eff_min, "max_price": eff_max}
        )
        return SearchExecuteResponse(
            items=res.items,
            total=res.total,
            page=res.page,
            page_size=res.page_size,
            total_pages=res.total_pages,
            applied_intent=applied,
            chips=build_intent_chips(applied),
            retrieval_mode=mode,
        )
