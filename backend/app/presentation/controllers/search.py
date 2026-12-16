from fastapi import APIRouter, Depends, File, Form, Query, UploadFile

from app.business.dto.ai_search import (
    AICapabilitiesResponse,
    SearchExecuteRequest,
    SearchExecuteResponse,
    SearchInterpretResponse,
    TranscribeResponse,
)
from app.business.services.search_service import SearchService
from app.presentation.controllers.catalog import _collect_spec_filters
from app.presentation.dependencies import provide


router = APIRouter(prefix="/api/v1/search", tags=["AI Search"])


class SearchController:
    @staticmethod
    @router.get("/capabilities", response_model=AICapabilitiesResponse)
    def search_capabilities(service: SearchService = Depends(provide(SearchService))):
        return service.search_capabilities()

    @staticmethod
    @router.get("", response_model=SearchExecuteResponse)
    def keyword_search(
        q: str | None = Query(default=None),
        category: str | None = Query(default=None),
        shop: str | None = Query(default=None),
        product_type: str | None = Query(default=None),
        min_price: int | None = Query(default=None, ge=0),
        max_price: int | None = Query(default=None, ge=0),
        in_stock_only: bool = Query(default=False),
        attrs: str | None = Query(default=None),
        spec_size: str | None = Query(default=None),
        spec_color: str | None = Query(default=None),
        spec_ram: str | None = Query(default=None),
        spec_storage: str | None = Query(default=None),
        spec_os: str | None = Query(default=None),
        spec_connection_type: str | None = Query(default=None),
        spec_author: str | None = Query(default=None),
        spec_isbn: str | None = Query(default=None),
        sort: str = Query(default="relevant"),
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=60),
        service: SearchService = Depends(provide(SearchService)),
    ):
        spec_filters = _collect_spec_filters(
            attrs=attrs,
            size=spec_size,
            color=spec_color,
            ram=spec_ram,
            storage=spec_storage,
            os=spec_os,
            connection_type=spec_connection_type,
            author=spec_author,
            isbn=spec_isbn,
        )
        return service.keyword_search(
            q,
            category,
            shop,
            min_price,
            max_price,
            in_stock_only,
            sort,
            page,
            page_size,
            product_type=product_type,
            spec_filters=spec_filters,
        )

    @staticmethod
    @router.post("/transcribe", response_model=TranscribeResponse)
    def transcribe_voice(audio: UploadFile = File(...)):
        return SearchService.transcribe_voice(audio)

    @staticmethod
    @router.post("/interpret", response_model=SearchInterpretResponse)
    def interpret_search(
        text: str | None = Form(default=None, max_length=1000),
        image: UploadFile | None = File(default=None),
        previous_intent: str | None = Form(default=None, max_length=4000),
    ):
        return SearchService.interpret_search(text, image, previous_intent=previous_intent)

    @staticmethod
    @router.post("", response_model=SearchExecuteResponse)
    def execute_search(payload: SearchExecuteRequest, service: SearchService = Depends(provide(SearchService))):
        return service.execute_search(payload)
