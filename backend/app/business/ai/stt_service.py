import base64
import os
import tempfile
import threading
import time
from pathlib import Path
import httpx

from app.core.config import settings
from app.core.exceptions import ValidationAppError


_STT_LOCK = threading.Lock()
_WHISPER_INSTANCE = None
_HTTP_LOCK = threading.Lock()
_GEMINI_HTTP_CLIENT: httpx.Client | None = None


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

MIME_BY_SUFFIX = {
    ".webm": "audio/webm",
    ".wav": "audio/wav",
    ".mp3": "audio/mp3",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".flac": "audio/flac",
}

GEMINI_STT_PROMPT = (
    "Nhiệm vụ: Chép lại nguyên văn lời nói tiếng Việt có trong tệp âm thanh (Speech-to-Text). "
    "TUYỆT ĐỐI không tự bịa, không gợi ý hay đoán từ khóa mua sắm nếu không nghe rõ giọng người nói. "
    "Nếu đoạn âm thanh im lặng, chỉ có tiếng ồn hoặc không có giọng nói rõ ràng, hãy trả về chính xác chuỗi: [EMPTY]. "
    "Nếu có giọng nói, giữ nguyên dấu tiếng Việt, từ tiếng Anh và con số/đơn vị tiền (ví dụ 500k, nửa triệu, 1tr5). "
    "Chỉ trả về đúng lời thoại nghe được, không thêm dấu ngoặc kép hay lời giải thích."
)


def _get_whisper():
    global _WHISPER_INSTANCE
    if _WHISPER_INSTANCE is not None:
        return _WHISPER_INSTANCE
    os.environ["HF_HOME"] = settings.hf_home
    from faster_whisper import WhisperModel

    # Strictly multilingual Whisper small on CPU int8 (never .en)
    model_name = settings.whisper_model
    if model_name.endswith(".en"):
        model_name = model_name[:-3]
    _WHISPER_INSTANCE = WhisperModel(
        model_name,
        device="cpu",
        compute_type=settings.whisper_compute_type,
        download_root=str(Path(settings.hf_home) / "whisper"),
    )
    return _WHISPER_INSTANCE


def is_gemini_stt_configured() -> bool:
    return bool((settings.gemini_api_key or "").strip()) and settings.stt_provider in ("auto", "gemini")


def is_whisper_available() -> bool:
    if not settings.local_ai_enabled:
        return False
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def _probe_audio_metrics(file_path: str) -> tuple[float, bool]:
    """Return (duration_seconds, is_silent). Falls back to (0.0, False) if container cannot be probed."""
    try:
        import av
        import numpy as np

        dur = 0.0
        sum_sq = 0.0
        total_samples = 0
        peak = 0.0
        with av.open(file_path) as container:
            if container.duration:
                dur = float(container.duration) / 1_000_000.0
            audio_streams = [s for s in container.streams if s.type == "audio"]
            if not dur and audio_streams:
                st = audio_streams[0]
                if st.duration and st.time_base:
                    dur = float(st.duration * st.time_base)
            if audio_streams:
                resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
                speech_detected = False
                for frame in container.decode(audio_streams[0]):
                    if speech_detected:
                        if dur > 0:
                            break
                        total_samples += int(frame.samples or 0)
                        continue
                    for rf in resampler.resample(frame):
                        arr = rf.to_ndarray().astype(np.float32).ravel()
                        if arr.size:
                            sum_sq += float(np.dot(arr, arr))
                            total_samples += arr.size
                            fpeak = float(np.max(np.abs(arr)))
                            if fpeak > peak:
                                peak = fpeak
                            if peak >= 0.005:
                                speech_detected = True
                                if dur > 0:
                                    return dur, False
                if not dur and total_samples:
                    dur = total_samples / 16000.0
                if speech_detected:
                    return dur, False
        if total_samples > 0:
            rms = (sum_sq / total_samples) ** 0.5
            is_silent = (rms < 0.0005 and peak < 0.002)
            return dur, is_silent
        return dur, False
    except Exception:
        return 0.0, False


def _transcribe_with_gemini(raw_bytes: bytes, mime_type: str) -> str:
    api_key = (settings.gemini_api_key or "").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_stt_model}:generateContent"
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": GEMINI_STT_PROMPT},
                    {
                        "inlineData": {
                            "mimeType": mime_type,
                            "data": base64.b64encode(raw_bytes).decode("ascii"),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 128,
            "thinkingConfig": {"thinkingLevel": "MINIMAL"},
        },
    }
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }

    resp = _get_gemini_http_client().post(url, headers=headers, json=payload)
    resp.raise_for_status()
    data = resp.json()

    candidates = data.get("candidates") or []
    if not candidates:
        return ""
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = " ".join(
        str(p.get("text") or "").strip()
        for p in parts
        if not p.get("thought")
    ).strip()
    cleaned = text.strip("\"'“” \n\r\t")
    if cleaned.upper() in ("[EMPTY]", "EMPTY", "NONE", "NULL"):
        return ""
    return cleaned


def _transcribe_with_whisper(tmp_path: str) -> tuple[str, float]:
    with _STT_LOCK:
        model = _get_whisper()
        segments, info = model.transcribe(
            tmp_path,
            language="vi",
            beam_size=2,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500},
        )
        duration = float(getattr(info, "duration", 0.0) or 0.0)
        if duration > settings.ai_max_audio_seconds + 0.5:
            raise ValidationAppError(
                f"Đoạn ghi âm dài {duration:.1f} giây, vượt quá giới hạn tối đa {int(settings.ai_max_audio_seconds)} giây.",
                code="AUDIO_TOO_LONG",
            )
        text_parts = [seg.text.strip() for seg in segments if seg.text and seg.text.strip()]
        return " ".join(text_parts).strip(), duration


def transcribe_audio_bytes(
    raw_bytes: bytes,
    filename: str = "audio.webm",
    content_type: str | None = None,
) -> tuple[str, float, int, str, str | None]:
    """Decode & transcribe Vietnamese audio (<= 20s) via Hybrid STT (Gemini -> Whisper fallback), then delete temp file."""
    if not raw_bytes:
        raise ValidationAppError("Tệp âm thanh trống.")
    if len(raw_bytes) > 10 * 1024 * 1024:
        raise ValidationAppError("Tệp âm thanh vượt quá 10MB.")

    suffix = Path(filename).suffix.lower()
    if suffix not in MIME_BY_SUFFIX:
        suffix = ".webm"
    mime_type = (content_type or "").split(";")[0].strip().lower()
    if not mime_type.startswith("audio/"):
        mime_type = MIME_BY_SUFFIX[suffix]

    t0 = time.perf_counter()
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(raw_bytes)
            tmp_path = tmp.name

        probed_duration, is_silent = _probe_audio_metrics(tmp_path)
        if probed_duration > settings.ai_max_audio_seconds + 0.5:
            raise ValidationAppError(
                f"Đoạn ghi âm dài {probed_duration:.1f} giây, vượt quá giới hạn tối đa {int(settings.ai_max_audio_seconds)} giây.",
                code="AUDIO_TOO_LONG",
            )

        use_gemini = settings.stt_provider in ("auto", "gemini") and bool((settings.gemini_api_key or "").strip())
        if is_silent:
            latency_ms = int((time.perf_counter() - t0) * 1000)
            return "", round(probed_duration, 2), latency_ms, ("gemini" if use_gemini else "whisper_local"), None
        fallback_notice: str | None = None

        if use_gemini:
            try:
                transcript = _transcribe_with_gemini(raw_bytes, mime_type)
                latency_ms = int((time.perf_counter() - t0) * 1000)
                return transcript, round(probed_duration, 2), latency_ms, "gemini", None
            except Exception:
                if settings.stt_provider == "gemini":
                    raise ValidationAppError(
                        "Không thể kết nối Gemini API để nhận diện giọng nói. Vui lòng thử lại hoặc nhập văn bản.",
                        code="GEMINI_STT_FAILED",
                    )
                fallback_notice = "Gemini API tạm thời không khả dụng; đã tự động chuyển sang Whisper cục bộ."

        if not settings.local_ai_enabled:
            raise ValidationAppError(
                "Nhận diện giọng nói cục bộ (Whisper) đang tạm tắt và Gemini STT hiện không khả dụng.",
                code="STT_DISABLED",
            )

        transcript, whisper_dur = _transcribe_with_whisper(tmp_path)
        duration = whisper_dur or probed_duration
        latency_ms = int((time.perf_counter() - t0) * 1000)
        return transcript, round(duration, 2), latency_ms, "whisper_local", fallback_notice
    except ValidationAppError:
        raise
    except Exception:
        raise ValidationAppError(
            "Không thể nhận diện giọng nói từ tệp âm thanh này. Vui lòng thử ghi âm lại hoặc nhập văn bản.",
            code="STT_FAILED",
        )
    finally:
        # Privacy rule: delete query audio immediately after processing
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
