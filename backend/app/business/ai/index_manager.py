from app.data.repositories.catalog_repo import CatalogRepository
from collections import OrderedDict
import json
import os
import re
import threading
from pathlib import Path
import numpy as np
from rank_bm25 import BM25Okapi

from sqlalchemy.orm import Session

from app.business.ai.vi_rules import strip_accents
from app.core.config import settings
from app.data.entities.catalog import Product


_INDEX_LOCK = threading.Lock()
_EMBEDDER_LOCK = threading.Lock()
_CACHE_LOCK = threading.Lock()
_EMBEDDER = None
_EMBEDDER_FAILED = False
_QUERY_EMB_CACHE: OrderedDict[str, np.ndarray] = OrderedDict()
_QUERY_CACHE_MAX = 256


_VI_STOPWORDS = {
    "va", "cua", "cho", "voi", "khi", "di", "den", "tu", "duoi", "tren",
    "nay", "kia", "do", "cac", "nhung", "mot", "co", "la", "duoc", "rat",
    "tim", "mua", "can", "muon", "kieu", "loai", "hang", "san", "pham",
    "tam", "khoang", "gia", "re", "tot", "dep", "nhat", "nhieu", "khong",
    "va", "của", "cho", "với", "khi", "đi", "đến", "từ", "dưới", "trên",
    "này", "kia", "đó", "các", "những", "một", "có", "là", "được", "rất",
    "tìm", "mua", "cần", "muốn", "kiểu", "loại", "hàng", "sản", "phẩm",
    "tầm", "khoảng", "giá", "rẻ", "tốt", "đẹp", "nhất", "nhiều", "không",
}


def _tokenize(text: str, drop_stopwords: bool = False) -> list[str]:
    low = text.lower()
    no_acc = strip_accents(low)
    toks = re.findall(r"[a-z0-9à-ỹ]+", low)
    toks_ascii = re.findall(r"[a-z0-9]+", no_acc)
    combined = toks + toks_ascii
    if drop_stopwords:
        filtered = [t for t in combined if t not in _VI_STOPWORDS and len(t) >= 2]
        return filtered or combined
    return combined


def _get_embedder():
    global _EMBEDDER, _EMBEDDER_FAILED
    if _EMBEDDER is not None:
        return _EMBEDDER
    if _EMBEDDER_FAILED:
        return None
    with _EMBEDDER_LOCK:
        if _EMBEDDER is not None:
            return _EMBEDDER
        if _EMBEDDER_FAILED:
            return None
        try:
            os.environ["HF_HOME"] = settings.hf_home
            from sentence_transformers import SentenceTransformer

            try:
                _EMBEDDER = SentenceTransformer(
                    settings.embedding_model,
                    device="cpu",
                    cache_folder=settings.hf_home,
                    local_files_only=True,
                )
            except Exception:
                _EMBEDDER = SentenceTransformer(
                    settings.embedding_model,
                    device="cpu",
                    cache_folder=settings.hf_home,
                )
            return _EMBEDDER
        except Exception:
            _EMBEDDER_FAILED = True
            return None


def is_embedder_loaded() -> bool:
    return _EMBEDDER is not None


def _encode_query_cached(embedder, query: str) -> np.ndarray:
    key = re.sub(r"\s+", " ", query.strip().lower())
    with _CACHE_LOCK:
        cached = _QUERY_EMB_CACHE.get(key)
        if cached is not None:
            _QUERY_EMB_CACHE.move_to_end(key)
            return cached

    vec = embedder.encode(
        [f"query: {query}"],
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    )[0].astype(np.float32)

    with _CACHE_LOCK:
        _QUERY_EMB_CACHE[key] = vec
        _QUERY_EMB_CACHE.move_to_end(key)
        if len(_QUERY_EMB_CACHE) > _QUERY_CACHE_MAX:
            _QUERY_EMB_CACHE.popitem(last=False)
    return vec


def _enrich_docs_in_memory(docs: list[dict]) -> None:
    for d in docs:
        d["name_norm"] = re.sub(r"\s+", " ", strip_accents(d["name"])).strip()
        d["text_norm"] = strip_accents(d["text"])


class HybridSearchIndex:
    def __init__(self):
        self.index_dir = Path(settings.ai_index_dir)
        self.docs_path = self.index_dir / "docs.json"
        self.emb_path = self.index_dir / "embeddings.npy"
        self.docs: list[dict] = []
        self.bm25: BM25Okapi | None = None
        self.embeddings: np.ndarray | None = None
        self._loaded = False
        self._warming_up = False

    def _build_doc_text(self, p: Product) -> str:
        var_parts = []
        for v in p.variants:
            if v.is_active:
                var_parts.append(f"{v.name} {v.attributes_json}")
        cat_name = p.category.name if p.category else ""
        ptype = getattr(p, "product_type", "general") or "general"
        return (
            f"{p.name}. Thương hiệu: {p.brand}. Danh mục: {cat_name}. Loại: {ptype}. "
            f"Thông số: {p.specs_json}. "
            f"{p.short_description}. {p.description[:350]}. "
            f"Phân loại: {' ; '.join(var_parts)}"
        )

    def load_from_disk(self) -> bool:
        with _INDEX_LOCK:
            if not self.docs_path.exists():
                return False
            try:
                docs = json.loads(self.docs_path.read_text(encoding="utf-8"))
                _enrich_docs_in_memory(docs)
                self.docs = docs
                corpus = [_tokenize(d["text"]) for d in self.docs]
                self.bm25 = BM25Okapi(corpus) if corpus else None
                if self.emb_path.exists():
                    arr = np.load(self.emb_path)
                    if len(arr) == len(self.docs):
                        self.embeddings = arr
                self._loaded = True
                return True
            except Exception:
                return False

    def rebuild(self, db: Session, compute_embeddings: bool = True) -> int:
        products = CatalogRepository(db).list_index_products()

        docs = [
            {
                "product_id": p.id,
                "category_slug": p.category.slug if p.category else "",
                "name": p.name,
                "text": self._build_doc_text(p),
            }
            for p in products
        ]

        corpus = [_tokenize(d["text"]) for d in docs]
        bm25 = BM25Okapi(corpus) if corpus else None

        emb_matrix = None
        if compute_embeddings and settings.local_ai_enabled and docs:
            embedder = _get_embedder()
            if embedder is not None:
                # Strictly use "passage: " prefix for multilingual-e5-small
                passages = [f"passage: {d['text']}" for d in docs]
                emb_matrix = embedder.encode(
                    passages,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                    convert_to_numpy=True,
                ).astype(np.float32)

        with _INDEX_LOCK:
            self.index_dir.mkdir(parents=True, exist_ok=True)
            self.docs_path.write_text(json.dumps(docs, ensure_ascii=False), encoding="utf-8")
            _enrich_docs_in_memory(docs)
            self.docs = docs
            self.bm25 = bm25
            self.embeddings = emb_matrix
            self._loaded = True
            if emb_matrix is not None:
                np.save(self.emb_path, emb_matrix)
            elif self.emb_path.exists():
                self.emb_path.unlink()

        return len(docs)

    def ensure_loaded(self, db: Session) -> None:
        if not self._loaded:
            if not self.load_from_disk():
                self.rebuild(db, compute_embeddings=True)

    def warmup(self) -> None:
        if not self._loaded:
            self.load_from_disk()
        emb = _get_embedder()
        if emb is not None:
            _encode_query_cached(emb, "áo khoác")

    def start_background_warmup(self) -> None:
        if self._warming_up or is_embedder_loaded():
            return
        self._warming_up = True

        def _worker():
            try:
                self.warmup()
            except Exception:
                pass
            finally:
                self._warming_up = False

        threading.Thread(target=_worker, daemon=True, name="bm-e5-warmup").start()

    def search_rrf(
        self,
        db: Session,
        query: str,
        *,
        exclude_terms: list[str] | None = None,
        candidate_ids: set[int] | None = None,
        top_k: int = 60,
        use_embeddings: bool = True,
    ) -> tuple[list[int], str]:
        self.ensure_loaded(db)
        if not self.docs or not query.strip():
            return [], "sql_filter"
        if candidate_ids is not None and not candidate_ids:
            return [], "sql_filter"

        q_tokens = _tokenize(query, drop_stopwords=True)
        n = len(self.docs)

        # 1. BM25 ranking
        bm25_scores = self.bm25.get_scores(q_tokens) if self.bm25 and q_tokens else np.zeros(n)
        max_bm25 = float(np.max(bm25_scores)) if n > 0 else 0.0
        bm25_cutoff = max(4.2, 0.30 * max_bm25) if max_bm25 > 0 else 0.0
        bm25_order = np.argsort(-bm25_scores)
        bm25_rank = {
            int(idx): rank + 1
            for rank, idx in enumerate(bm25_order)
            if bm25_scores[idx] >= bm25_cutoff and bm25_scores[idx] > 0
        }

        # 1b. Title / exact-phrase match ranking (ensures title hits rank above incidental description hits)
        q_norm = re.sub(r"\s+", " ", strip_accents(query)).strip()
        q_words = [
            w for w in re.findall(r"[a-z0-9]+", q_norm)
            if len(w) >= 2 and w not in _VI_STOPWORDS
        ]
        title_rank: dict[int, int] = {}
        if q_words:
            title_scored: list[tuple[float, int]] = []
            for idx, doc in enumerate(self.docs):
                name_norm = doc.get("name_norm") or re.sub(r"\s+", " ", strip_accents(doc["name"])).strip()
                if q_norm in name_norm:
                    title_scored.append((2.0, idx))
                else:
                    matched_words = sum(1 for w in q_words if re.search(rf"\b{re.escape(w)}\b", name_norm))
                    if matched_words == len(q_words) and len(q_words) >= 2:
                        title_scored.append((1.5, idx))
                    elif matched_words > 0 and len(q_words) <= 2 and matched_words / len(q_words) >= 0.5:
                        # Only weak tie-break if single/2-word partial match; don't elevate partial hits over phrase hits
                        title_scored.append((0.3 * (matched_words / len(q_words)), idx))
            title_scored.sort(key=lambda x: -x[0])
            for rank, (sc, idx) in enumerate(title_scored):
                if sc >= 1.0:
                    title_rank[idx] = rank + 1

        # 2. Dense E5 cosine similarity ranking ("query: " prefix) with adaptive distribution gate
        e5_rank: dict[int, int] = {}
        mode = "bm25_only" if not settings.local_ai_enabled else "bm25_fallback"
        if settings.local_ai_enabled and use_embeddings and self.embeddings is not None and len(self.embeddings) == n:
            if self._warming_up and not is_embedder_loaded():
                mode = "bm25_warmup"
            else:
                embedder = _get_embedder()
                if embedder is not None:
                    q_vec = _encode_query_cached(embedder, query)
                    cos_scores = self.embeddings @ q_vec
                    max_cos = float(np.max(cos_scores))
                    med_cos = float(np.median(cos_scores))
                    # E5 scores cluster tightly around ~0.80; require both high absolute similarity and clear margin above corpus median
                    cos_cutoff = max(0.848, max_cos - 0.030, med_cos + 0.035)
                    cos_order = np.argsort(-cos_scores)
                    e5_rank = {
                        int(idx): rank + 1
                        for rank, idx in enumerate(cos_order)
                        if float(cos_scores[idx]) >= cos_cutoff
                    }
                    mode = "hybrid_rrf"

        # 3. Reciprocal Rank Fusion (k = 60)
        rrf_scores: dict[int, float] = {}
        k = 60.0
        candidate_indices = set(bm25_rank.keys()) | set(e5_rank.keys()) | set(title_rank.keys())
        ex_norm = [strip_accents(t) for t in (exclude_terms or []) if t.strip()]

        # If exact title matches exist for a multi-word query, dampen items that neither match title nor strong E5
        has_strong_title_hits = len(title_rank) > 0

        for idx in candidate_indices:
            if candidate_ids is not None and self.docs[idx]["product_id"] not in candidate_ids:
                continue
            doc_norm = self.docs[idx].get("text_norm") or strip_accents(self.docs[idx]["text"])
            if any(ex in doc_norm for ex in ex_norm):
                continue
            if has_strong_title_hits and idx not in title_rank and idx not in e5_rank:
                # Avoid noisy partial single-token BM25 matches (e.g. "Áo sơ mi" when searching "áo khoác")
                continue
            score = 0.0
            if idx in title_rank:
                score += 1.6 / (k + title_rank[idx])
            if idx in bm25_rank:
                score += 1.0 / (k + bm25_rank[idx])
            if idx in e5_rank:
                score += 1.0 / (k + e5_rank[idx])
            rrf_scores[idx] = score

        ranked_indices = sorted(rrf_scores.keys(), key=lambda i: -rrf_scores[i])[:top_k]
        return [self.docs[i]["product_id"] for i in ranked_indices], mode


hybrid_index = HybridSearchIndex()
