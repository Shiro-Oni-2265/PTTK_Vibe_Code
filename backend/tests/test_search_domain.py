from io import BytesIO
from unittest.mock import Mock

import pytest
from fastapi import UploadFile

from app.business.domain.search import SearchFilter, SearchResult
from app.business.dto.ai_search import SearchExecuteRequest, SearchIntent
from app.business.services import search_service as search


@pytest.mark.parametrize("ai", [True, False])
def test_filters_before_ranking_and_paging(monkeypatch, ai):
    intent = SearchIntent(normalized_query="áo", attributes={"color": "đỏ"}, min_price=10, max_price=90)
    monkeypatch.setattr(search, "rule_parse_intent", Mock(return_value=intent))
    candidates = Mock(return_value={4})
    rank = Mock(return_value=([4], "bm25_fallback"))
    listing = Mock(return_value=Mock(items=[], total=1, page=2, page_size=20))
    monkeypatch.setattr(search.CatalogRepository, "matching_public_product_ids", candidates)
    monkeypatch.setattr(search.hybrid_index, "search_rrf", rank)
    monkeypatch.setattr(search.CatalogService, "list_public_products", listing)
    service = search.SearchService(None)
    specs = {"size": "M"}
    if ai:
        response = service.execute_search(SearchExecuteRequest(
            intent=intent, min_price=0, spec_filters=specs, page=2,
        ))
    else:
        response = service.keyword_search("áo", None, None, 0, None, False, "relevant", 2, 20, spec_filters=specs)
    criteria = candidates.call_args.kwargs
    assert criteria["spec_filters"] == specs
    assert criteria["min_price"] == 0 and criteria["max_price"] == 90
    rank.assert_called_once_with(None, "áo đỏ" if ai else "áo", exclude_terms=[], candidate_ids={4}, top_k=80)
    listing.assert_called_once_with(**criteria, sort="relevant", page=2, page_size=20, product_ids_ordered=[4])
    assert response.applied_intent.min_price == 0 and intent.min_price == 10
    assert response.retrieval_mode == "bm25_fallback"


@pytest.mark.parametrize("total,pages", [(0, 1), (20, 1), (21, 2)])
def test_result_pages(total, pages):
    result = SearchResult([], SearchIntent(), SearchFilter(), total, 1, 20, "sql_filter")
    assert result.total_pages == pages


def test_empty_query_skips_ranking(monkeypatch):
    rank = Mock()
    monkeypatch.setattr(search.hybrid_index, "search_rrf", rank)
    listing = Mock(return_value=Mock(items=[], total=0, page=1, page_size=20))
    monkeypatch.setattr(search.CatalogService, "list_public_products", listing)
    response = search.SearchService(None).execute_search(SearchExecuteRequest(intent=SearchIntent()))
    rank.assert_not_called()
    assert response.retrieval_mode == "sql_filter" and response.total_pages == 1


@pytest.mark.parametrize("raw", ["  áo đỏ ", " "])
def test_voice_response_preserves_fallback_metadata(monkeypatch, raw):
    stt = Mock(return_value=(raw, 1.4, 30, "whisper_local", "fallback"))
    monkeypatch.setattr(search, "transcribe_audio_bytes", stt)
    result = search.SearchService.transcribe_voice(UploadFile(BytesIO(b"audio")))
    assert result.transcript == raw.strip()
    assert result.language == "vi" and result.duration_seconds == 1.4
    assert result.provider == "whisper_local" and result.fallback_notice == "fallback"
    assert result.latency_ms == 30
