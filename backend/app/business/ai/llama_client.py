import base64
import io
import json
import re
import threading
import time
import httpx
from PIL import Image, UnidentifiedImageError

from app.business.ai.vi_rules import extract_price_bounds_vi, rule_parse_intent, strip_accents
from app.core.config import settings
from app.core.exceptions import ValidationAppError
from app.business.dto.ai_search import SearchIntent


# Enforce single active local AI task at a time to protect 6GB VRAM & 16GB RAM
_AI_LOCK = threading.Semaphore(1)
_HTTP_LOCK = threading.Lock()
_LLAMA_HTTP_CLIENT: httpx.Client | None = None
_GEMINI_HTTP_CLIENT: httpx.Client | None = None
_HEALTH_CACHE: tuple[float, bool] = (0.0, False)

_COMPLEX_QUERY_RE = re.compile(
    r"(?:\b(?:nhung|ngoai tru|khong lay|khong can|tru|bo qua|hoac|tu van|nen mua)\b|\?)"
)


def _get_llama_http_client() -> httpx.Client:
    global _LLAMA_HTTP_CLIENT
    if _LLAMA_HTTP_CLIENT is not None:
        return _LLAMA_HTTP_CLIENT
    with _HTTP_LOCK:
        if _LLAMA_HTTP_CLIENT is None:
            _LLAMA_HTTP_CLIENT = httpx.Client(
                timeout=settings.llama_timeout_seconds,
                limits=httpx.Limits(max_keepalive_connections=2, max_connections=4, keepalive_expiry=60.0),
            )
    return _LLAMA_HTTP_CLIENT


def _get_gemini_http_client() -> httpx.Client:
    global _GEMINI_HTTP_CLIENT
    if _GEMINI_HTTP_CLIENT is not None:
        return _GEMINI_HTTP_CLIENT
    with _HTTP_LOCK:
        if _GEMINI_HTTP_CLIENT is None:
            _GEMINI_HTTP_CLIENT = httpx.Client(
                timeout=settings.gemini_timeout_seconds,
                limits=httpx.Limits(max_keepalive_connections=4, max_connections=8, keepalive_expiry=60.0),
            )
    return _GEMINI_HTTP_CLIENT


def is_gemini_interpret_configured() -> bool:
    return bool((settings.gemini_api_key or "").strip()) and settings.interpret_provider in ("auto", "gemini")


def _can_use_text_fast_path(clean_text: str) -> bool:
    if not clean_text:
        return False
    words = clean_text.split()
    if len(words) > 12:
        return False
    norm = strip_accents(clean_text)
    return _COMPLEX_QUERY_RE.search(norm) is None

VALID_CATEGORIES = [
    "thoi-trang",
    "dien-tu-phu-kien",
    "nha-cua-doi-song",
    "sac-dep-cham-soc",
    "the-thao-du-lich",
    "sach-van-phong-pham",
]

SYSTEM_PROMPT = """Bạn là trợ lý phân tích ý định tìm kiếm sản phẩm cho sàn thương mại điện tử tiếng Việt Băng Market.
Chỉ trả về DUY NHẤT một đối tượng JSON hợp lệ (không markdown, không giải thích ngoài JSON) theo schema:
{
  "normalized_query": "từ khóa tìm kiếm tiếng Việt chuẩn hóa, rõ loại sản phẩm",
  "category_slug": one of ["thoi-trang", "dien-tu-phu-kien", "nha-cua-doi-song", "sac-dep-cham-soc", "the-thao-du-lich", "sach-van-phong-pham"] or null,
  "attributes": {"Màu sắc": "...", "Chất liệu": "...", "Kiểu dáng": "..."},
  "min_price": integer VND or null,
  "max_price": integer VND or null,
  "exclude_terms": ["..."],
  "image_description": "mô tả ngắn gọn sản phẩm thấy trong ảnh nếu có, ngược lại null",
  "clarification_needed": "câu hỏi làm rõ ngắn nếu yêu cầu quá mơ hồ, ngược lại null"
}
Quy tắc bắt buộc:
- Không suy đoán chắc chắn SKU, giá bán, thương hiệu hoặc tính chính hãng từ ảnh.
- Nếu có cả ảnh và văn bản người dùng, văn bản người dùng luôn ưu tiên hơn thuộc tính suy từ ảnh (ví dụ ảnh màu trắng nhưng người dùng ghi 'màu đen' thì Màu sắc là 'Đen').
- Đổi giá tiếng Việt sang số nguyên VND: 500k = 500000, nửa triệu = 500000, 1tr5 = 1500000.
- Trả JSON gọn, dưới 300 token."""


def _prepare_query_image(raw_bytes: bytes) -> tuple[bytes, str]:
    """Validate, decode once, resize to max_edge<=512px, and return (jpeg_bytes, data_url)."""
    if not raw_bytes:
        raise ValidationAppError("Ảnh tìm kiếm trống.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise ValidationAppError("Ảnh tìm kiếm vượt quá 5MB.")
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            if img.width * img.height > 16_000_000:
                raise ValidationAppError("Ảnh vượt quá 16 triệu điểm ảnh.")
            img.load()
            img = img.convert("RGB")
            max_edge = settings.ai_max_image_edge
            if max(img.size) > max_edge:
                img.thumbnail((max_edge, max_edge), Image.Resampling.BILINEAR)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=82)
            jpeg_bytes = buf.getvalue()
            b64 = base64.b64encode(jpeg_bytes).decode("ascii")
            return jpeg_bytes, f"data:image/jpeg;base64,{b64}"
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError, ValueError):
        raise ValidationAppError("Không thể giải mã ảnh tìm kiếm. Vui lòng dùng JPG, PNG hoặc WEBP.")


def preprocess_query_image(raw_bytes: bytes) -> str:
    return _prepare_query_image(raw_bytes)[1]


def _extract_json_object(raw_text: str) -> dict | None:
    text = raw_text.strip()
    # Strip markdown code fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start == -1 or end == -1 or end <= start:
            continue
        try:
            obj = json.loads(text[start : end + 1])
            if isinstance(obj, dict):
                return obj
            if isinstance(obj, list) and len(obj) > 0 and isinstance(obj[0], dict):
                return obj[0]
        except Exception:
            pass
    return None


def _build_search_intent_from_parsed(parsed: dict, clean_text: str, source: str) -> SearchIntent:
    cat = parsed.get("category_slug")
    if cat not in VALID_CATEGORIES:
        cat = None

    attrs_raw = parsed.get("attributes")
    attrs = (
        {str(k): str(v) for k, v in attrs_raw.items() if v}
        if isinstance(attrs_raw, dict)
        else {}
    )

    min_p = parsed.get("min_price")
    max_p = parsed.get("max_price")
    min_p = int(min_p) if isinstance(min_p, (int, float)) and min_p > 0 else None
    max_p = int(max_p) if isinstance(max_p, (int, float)) and max_p > 0 else None

    # Re-verify explicit Vietnamese price expressions from confirmed text
    if clean_text:
        r_min, r_max, _ = extract_price_bounds_vi(clean_text)
        if r_min is not None or r_max is not None:
            min_p = r_min
            max_p = r_max
        # Confirmed text overrides image color if user explicitly stated one
        rule_txt = rule_parse_intent(clean_text)
        if "Màu sắc" in rule_txt.attributes:
            attrs["Màu sắc"] = rule_txt.attributes["Màu sắc"]

    excludes = parsed.get("exclude_terms")
    exclude_list = [str(x).strip() for x in excludes if str(x).strip()] if isinstance(excludes, list) else []

    norm_q = str(parsed.get("normalized_query") or "").strip()
    img_desc = str(parsed.get("image_description") or "").strip() or None
    if not norm_q:
        norm_q = clean_text or img_desc or ""

    return SearchIntent(
        normalized_query=norm_q,
        category_slug=cat,
        attributes=attrs,
        min_price=min_p,
        max_price=max_p,
        exclude_terms=exclude_list,
        clarification_needed=str(parsed.get("clarification_needed") or "").strip() or None,
        image_description=img_desc,
        source=source,
    )


class LlamaVLClient:
    def __init__(self):
        self.base_url = settings.llama_server_url.rstrip("/")
        self.timeout = settings.llama_timeout_seconds

    def is_healthy(self) -> bool:
        if not settings.local_ai_enabled:
            return False
        global _HEALTH_CACHE
        now = time.monotonic()
        cached_ts, cached_ok = _HEALTH_CACHE
        if now - cached_ts < 5.0:
            return cached_ok
        try:
            r = _get_llama_http_client().get(
                f"{self.base_url}/health",
                timeout=httpx.Timeout(0.35, connect=0.25),
            )
            ok = r.status_code == 200
        except Exception:
            ok = False
        _HEALTH_CACHE = (now, ok)
        return ok

    def _interpret_with_gemini(self, clean_text: str, jpeg_bytes: bytes | None) -> dict:
        api_key = (settings.gemini_api_key or "").strip()
        if not api_key:
            raise RuntimeError("Missing GEMINI_API_KEY")

        if jpeg_bytes is not None:
            prompt_text = (
                f'Người dùng tải ảnh lên kèm mô tả ưu tiên: "{clean_text}". Hãy phân tích ý định tìm kiếm.'
                if clean_text
                else "Người dùng tải ảnh lên để tìm sản phẩm tương tự. Hãy mô tả ngắn loại sản phẩm và phân tích ý định tìm kiếm."
            )
            parts: list[dict] = [
                {"text": f"{SYSTEM_PROMPT}\n\n{prompt_text}"},
                {
                    "inlineData": {
                        "mimeType": "image/jpeg",
                        "data": base64.b64encode(jpeg_bytes).decode("ascii"),
                    }
                },
            ]
        else:
            parts = [{"text": f'{SYSTEM_PROMPT}\n\nYêu cầu tìm kiếm của người dùng: "{clean_text}"'}]

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_interpret_model}:generateContent"
        resp = _get_gemini_http_client().post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={
                "contents": [{"parts": parts}],
                "generationConfig": {
                    "temperature": 0.0,
                    "maxOutputTokens": 220,
                    "responseMimeType": "application/json",
                    "thinkingConfig": {"thinkingLevel": "MINIMAL"},
                },
            },
        )
        resp.raise_for_status()
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise ValueError("Empty Gemini candidates")
        resp_parts = (candidates[0].get("content") or {}).get("parts") or []
        raw_text = " ".join(
            str(p.get("text") or "").strip()
            for p in resp_parts
            if not p.get("thought")
        ).strip()
        parsed = _extract_json_object(raw_text)
        if not parsed:
            raise ValueError("Invalid JSON from Gemini")
        return parsed

    def interpret(
        self,
        text: str | None = None,
        image_bytes: bytes | None = None,
    ) -> tuple[SearchIntent, int]:
        t0 = time.perf_counter()
        clean_text = (text or "").strip()
        jpeg_bytes: bytes | None = None
        image_data_url: str | None = None
        if image_bytes is not None:
            jpeg_bytes, image_data_url = _prepare_query_image(image_bytes)

        if not clean_text and not image_data_url:
            raise ValidationAppError("Vui lòng nhập từ khóa hoặc tải lên một ảnh để tìm kiếm.")

        # Tier 1: Fast-path for simple Vietnamese text queries without image
        if image_data_url is None and _can_use_text_fast_path(clean_text):
            intent = rule_parse_intent(clean_text, source="fast_rule")
            latency_ms = int((time.perf_counter() - t0) * 1000)
            return intent, latency_ms

        # Tier 2: Hybrid Gemini Vision/Intent (fast ~500ms warm)
        if is_gemini_interpret_configured():
            try:
                parsed = self._interpret_with_gemini(clean_text, jpeg_bytes)
                intent = _build_search_intent_from_parsed(parsed, clean_text, source="gemini_vl")
                latency_ms = int((time.perf_counter() - t0) * 1000)
                return intent, latency_ms
            except Exception:
                if settings.interpret_provider == "gemini":
                    if clean_text:
                        intent = rule_parse_intent(
                            clean_text,
                            source="rule_fallback",
                            fallback_notice="Gemini AI tạm thời không phản hồi; đã chuyển sang phân tích từ khóa thông minh.",
                        )
                        return intent, int((time.perf_counter() - t0) * 1000)
                    raise ValidationAppError(
                        "Dịch vụ AI phân tích ảnh hiện không khả dụng. Vui lòng nhập mô tả sản phẩm bằng văn bản để tiếp tục tìm kiếm.",
                        code="VISION_AI_UNAVAILABLE",
                    )

        # Tier 3: Local Qwen3-VL-4B fallback
        if not settings.local_ai_enabled:
            latency_ms = int((time.perf_counter() - t0) * 1000)
            if clean_text:
                intent = rule_parse_intent(
                    clean_text,
                    source="rule_fallback",
                    fallback_notice="AI cục bộ đang tạm tắt; đã dùng phân tích từ khóa tiếng Việt.",
                )
                return intent, latency_ms
            raise ValidationAppError(
                "AI cục bộ đang tạm tắt và dịch vụ AI phân tích ảnh không khả dụng. Vui lòng nhập mô tả bằng văn bản.",
                code="VISION_AI_UNAVAILABLE",
            )

        if image_data_url:
            prompt_text = (
                f"Người dùng tải ảnh lên kèm mô tả ưu tiên: \"{clean_text}\". Hãy phân tích ý định tìm kiếm."
                if clean_text
                else "Người dùng tải ảnh lên để tìm sản phẩm tương tự. Hãy mô tả ngắn loại sản phẩm và phân tích ý định tìm kiếm."
            )
            user_content: list[dict] | str = [
                {"type": "image_url", "image_url": {"url": image_data_url}},
                {"type": "text", "text": prompt_text},
            ]
        else:
            user_content = f"Yêu cầu tìm kiếm của người dùng: \"{clean_text}\""

        payload = {
            "model": settings.llama_model_name,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.1,
            "max_tokens": 200,
        }

        with _AI_LOCK:
            try:
                if not self.is_healthy():
                    raise RuntimeError("llama-server offline")
                client = _get_llama_http_client()
                resp = client.post(f"{self.base_url}/v1/chat/completions", json=payload)
                if resp.status_code >= 500:
                    time.sleep(0.5)
                    resp = client.post(f"{self.base_url}/v1/chat/completions", json=payload)
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                parsed = _extract_json_object(content)
                if not parsed:
                    raise ValueError("Invalid JSON from Qwen3-VL")
                intent = _build_search_intent_from_parsed(parsed, clean_text, source="qwen_vl")
                latency_ms = int((time.perf_counter() - t0) * 1000)
                return intent, latency_ms
            except Exception:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                if clean_text:
                    intent = rule_parse_intent(
                        clean_text,
                        source="rule_fallback",
                        fallback_notice="AI cục bộ đang bận hoặc chưa khởi động; đã chuyển sang phân tích từ khóa thông minh.",
                    )
                    return intent, latency_ms
                raise ValidationAppError(
                    "Dịch vụ AI phân tích ảnh hiện không khả dụng. Vui lòng nhập mô tả sản phẩm bằng văn bản để tiếp tục tìm kiếm.",
                    code="VISION_AI_UNAVAILABLE",
                )
