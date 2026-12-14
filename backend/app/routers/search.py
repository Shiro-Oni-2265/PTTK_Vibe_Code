from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.ai.index_manager import hybrid_index
from app.ai.llama_client import LlamaVLClient, is_gemini_interpret_configured
from app.ai.stt_service import is_gemini_stt_configured, is_whisper_available, transcribe_audio_bytes
from app.ai.vi_rules import build_intent_chips, rule_parse_intent
from app.core.config import settings
from app.core.database import get_db
from app.schemas.ai_search import (
    AICapabilitiesResponse,
    SearchExecuteRequest,
    SearchExecuteResponse,
    SearchIntent,
    SearchInterpretResponse,
    TranscribeResponse,
)
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/api/v1/search", tags=["AI Search"])
_llama_client = LlamaVLClient()


@router.get("/capabilities", response_model=AICapabilitiesResponse)
def search_capabilities(db: Session = Depends(get_db)):
    hybrid_index.ensure_loaded(db)
    llama_ok = _llama_client.is_healthy()
    gemini_interp_ok = is_gemini_interpret_configured()
    whisper_ok = is_whisper_available()
    gemini_stt_ok = is_gemini_stt_configured()
    emb_ok = hybrid_index.embeddings is not None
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
        gemini_interpret_enabled=gemini_interp_ok,
        stt_provider=stt_mode,
        embedding_ready=emb_ok,
        index_document_count=len(hybrid_index.docs),
        llama_model=settings.llama_model_name,
        whisper_model=settings.whisper_model,
        embedding_model=settings.embedding_model,
        message=msg,
    )


@router.get("", response_model=SearchExecuteResponse)
def keyword_search(
    q: str | None = Query(default=None, max_length=1000),
    category: str | None = Query(default=None),
    shop: str | None = Query(default=None),
    min_price: int | None = Query(default=None, ge=0, le=10**12),
    max_price: int | None = Query(default=None, ge=0, le=10**12),
    in_stock_only: bool = Query(default=False),
    sort: str = Query(default="relevant"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=60),
    db: Session = Depends(get_db),
):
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
    if search_query or intent.exclude_terms:
        ids_ordered, mode = hybrid_index.search_rrf(
            db,
            search_query,
            exclude_terms=applied_intent.exclude_terms,
            top_k=None,
        )

    res = CatalogService(db).list_public_products(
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


@router.post("/transcribe", response_model=TranscribeResponse)
def transcribe_voice(audio: UploadFile = File(...)):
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


@router.post("/interpret", response_model=SearchInterpretResponse)
def interpret_search(
    text: str | None = Form(default=None, max_length=1000),
    image: UploadFile | None = File(default=None),
):
    img_bytes = image.file.read(settings.max_upload_bytes + 1) if image is not None else None
    intent, latency_ms = _llama_client.interpret(text=text, image_bytes=img_bytes)
    return SearchInterpretResponse(
        intent=intent,
        chips=build_intent_chips(intent),
        latency_ms=latency_ms,
    )


@router.post("", response_model=SearchExecuteResponse)
def execute_search(payload: SearchExecuteRequest, db: Session = Depends(get_db)):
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
    if retrieval_query or intent.exclude_terms:
        ids_ordered, mode = hybrid_index.search_rrf(
            db,
            retrieval_query,
            exclude_terms=intent.exclude_terms,
            top_k=None,
        )

    res = CatalogService(db).list_public_products(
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
