from collections import OrderedDict
import json
import logging
import os
import re
import threading
from pathlib import Path
import numpy as np
from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ai.vi_rules import strip_accents
from app.core.config import settings
from app.models.catalog import Product, Shop


_INDEX_LOCK = threading.Lock()
logger = logging.getLogger(__name__)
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
        self._build_lock = threading.RLock()

    def _build_doc_text(self, p: Product) -> str:
        var_parts = []
        for v in p.variants:
            if v.is_active:
                var_parts.append(f"{v.name} {v.attributes_json}")
        cat_name = p.category.name if p.category else ""
        return (
            f"{p.name}. Thương hiệu: {p.brand}. Danh mục: {cat_name}. "
            f"{p.short_description}. {p.description[:350]}. "
            f"Phân loại: {' ; '.join(var_parts)}"
        )

    def _cached_embeddings(self, docs: list[dict]) -> np.ndarray | None:
        if not docs or not self.emb_path.exists() or not self.docs_path.exists():
            return None
        try:
            cache = json.loads(self.docs_path.read_text(encoding="utf-8"))
            if not isinstance(cache, dict) or cache.get("model") != settings.embedding_model:
                return None
            if cache.get("documents") != docs:
                return None
            matrix = np.load(self.emb_path, allow_pickle=False)
            if matrix.ndim == 2 and len(matrix) == len(docs) and np.isfinite(matrix).all():
                return matrix
        except (OSError, ValueError, EOFError):
            logger.warning("Ignoring unreadable search cache")
        return None

    def rebuild(self, db: Session, compute_embeddings: bool = True) -> int:
        with self._build_lock:
            return self._rebuild(db, compute_embeddings)

    def _rebuild(self, db: Session, compute_embeddings: bool) -> int:
        products = list(
            db.scalars(
                select(Product)
                .join(Shop, Product.shop_id == Shop.id)
                .options(
                    selectinload(Product.category),
                    selectinload(Product.variants),
                )
                .where(
                    Product.status == "approved",
                    Product.is_archived == False,
                    Shop.status == "approved",
                )
                .execution_options(populate_existing=True)
                .order_by(Product.id.asc())
            ).all()
        )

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

        # Always read the current catalog. A restored DB or a changed model can
        # have the same number of rows but a different mapping to vectors.
        matrix = self._cached_embeddings(docs)
        _enrich_docs_in_memory(docs)
        with _INDEX_LOCK:
            self.docs = docs
            self.bm25 = bm25
            self.embeddings = matrix
            self._loaded = True
        if compute_embeddings and matrix is None and docs:
            self._encode_documents(docs)
        return len(docs)

    def _encode_documents(self, docs: list[dict]) -> None:
        embedder = _get_embedder()
        if embedder is None:
            return
        try:
            matrix = embedder.encode(
                [f"passage: {d['text']}" for d in docs],
                normalize_embeddings=True,
                show_progress_bar=False,
                convert_to_numpy=True,
            ).astype(np.float32)
        except Exception:
            logger.exception("Embedding failed, retaining keyword search")
            return

        with self._build_lock:
            # Discard an older generation if another edit arrived during inference.
            if self.docs is not docs:
                return
            with _INDEX_LOCK:
                self.embeddings = matrix
            cache = {
                "model": settings.embedding_model,
                "documents": [
                    {key: d[key] for key in ("product_id", "category_slug", "name", "text")}
                    for d in docs
                ],
            }
            try:
                self.index_dir.mkdir(parents=True, exist_ok=True)
                # Invalidate the manifest before replacing its matrix.
                self.docs_path.unlink(missing_ok=True)
                np.save(self.emb_path, matrix)
                self.docs_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            except OSError:
                logger.warning("Search cache unavailable, using in-memory index")

    def refresh_catalog(self, db: Session) -> None:
        self.rebuild(db, compute_embeddings=False)
        if settings.ai_warmup_on_startup and settings.app_env != "test":
            self.start_background_warmup()

    def ensure_loaded(self, db: Session) -> None:
        if self._loaded:
            return
        with self._build_lock:
            if not self._loaded:
                self._rebuild(db, compute_embeddings=True)

    def start_background_warmup(self) -> None:
        with _INDEX_LOCK:
            if self._warming_up or not self.docs:
                return
            self._warming_up = True

        def _worker():
            try:
                while True:
                    with _INDEX_LOCK:
                        docs = self.docs
                        needs_matrix = self.embeddings is None
                    if docs and needs_matrix:
                        self._encode_documents(docs)
                    elif docs:
                        embedder = _get_embedder()
                        if embedder is not None:
                            _encode_query_cached(embedder, "áo khoác")
                    with _INDEX_LOCK:
                        if self.docs is docs:
                            self._warming_up = False
                            return
            except Exception:
                logger.exception("Search warmup failed")
                with _INDEX_LOCK:
                    self._warming_up = False

        threading.Thread(target=_worker, daemon=True, name="bm-e5-warmup").start()

    def search_rrf(
        self,
        db: Session,
        query: str,
        *,
        exclude_terms: list[str] | None = None,
        top_k: int | None = 60,
        use_embeddings: bool = True,
    ) -> tuple[list[int], str]:
        self.ensure_loaded(db)
        with _INDEX_LOCK:
            docs, bm25, embeddings = self.docs, self.bm25, self.embeddings
        if not docs:
            return [], "sql_filter"
        exclusions = [strip_accents(t.strip()) for t in (exclude_terms or []) if t.strip()]

        def excluded(doc: dict) -> bool:
            return any(re.search(rf"\b{re.escape(term)}\b", doc["text_norm"]) for term in exclusions)

        if not query.strip():
            return [doc["product_id"] for doc in docs if not excluded(doc)][:top_k], "sql_filter"

        q_tokens = _tokenize(query, drop_stopwords=True)
        n = len(docs)

        # 1. BM25 ranking
        bm25_scores = bm25.get_scores(q_tokens) if bm25 and q_tokens else np.zeros(n)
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
            for idx, doc in enumerate(docs):
                name_norm = doc.get("name_norm") or re.sub(r"\s+", " ", strip_accents(doc["name"])).strip()
                if re.search(rf"\b{re.escape(q_norm)}\b", name_norm):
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
        mode = "bm25_fallback"
        if use_embeddings and embeddings is not None and len(embeddings) == n:
            if self._warming_up and not is_embedder_loaded():
                mode = "bm25_warmup"
            else:
                embedder = _get_embedder()
                if embedder is not None:
                    try:
                        q_vec = _encode_query_cached(embedder, query)
                        cos_scores = embeddings @ q_vec
                    except (RuntimeError, ValueError, OSError):
                        logger.warning("Query embedding failed, using keyword search")
                        return self.search_rrf(db, query, exclude_terms=exclude_terms,
                                               top_k=top_k, use_embeddings=False)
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

        # If exact title matches exist for a multi-word query, dampen items that neither match title nor strong E5
        has_strong_title_hits = len(title_rank) > 0

        for idx in candidate_indices:
            if excluded(docs[idx]):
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
        return [docs[i]["product_id"] for i in ranked_indices], mode


hybrid_index = HybridSearchIndex()
