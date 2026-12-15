from fastapi import APIRouter, Depends, File, Form, Query, UploadFile

from app.business.dto.ai_search import (
    AICapabilitiesResponse,
    SearchExecuteRequest,
    SearchExecuteResponse,
    SearchInterpretResponse,
    TranscribeResponse,
)
from app.business.services.search_service import SearchService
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
        min_price: int | None = Query(default=None, ge=0),
        max_price: int | None = Query(default=None, ge=0),
        in_stock_only: bool = Query(default=False),
        sort: str = Query(default="relevant"),
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=60),
        service: SearchService = Depends(provide(SearchService)),
    ):
        return service.keyword_search(q, category, shop, min_price, max_price, in_stock_only, sort, page, page_size)

    @staticmethod
    @router.post("/transcribe", response_model=TranscribeResponse)
    def transcribe_voice(audio: UploadFile = File(...)):
        return SearchService.transcribe_voice(audio)

    @staticmethod
    @router.post("/interpret", response_model=SearchInterpretResponse)
    def interpret_search(
        text: str | None = Form(default=None, max_length=1000),
        image: UploadFile | None = File(default=None),
    ):
        return SearchService.interpret_search(text, image)

    @staticmethod
    @router.post("", response_model=SearchExecuteResponse)
    def execute_search(payload: SearchExecuteRequest, service: SearchService = Depends(provide(SearchService))):
        return service.execute_search(payload)
