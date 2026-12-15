from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BASE_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'bang_market.db').as_posix()}"

    @property
    def production(self) -> bool:
        return self.app_env == "production"

    @model_validator(mode="after")
    def validate_deployment(self):
        if self.production:
            origin = urlsplit(self.frontend_origin)
            if (origin.scheme != "https" or not origin.hostname or origin.username is not None
                    or self.frontend_origin != f"https://{origin.netloc}"):
                raise ValueError("FRONTEND_ORIGIN must be an HTTPS origin without trailing slash")
            if not self.database_url.startswith("sqlite:///") or not Path(self.database_url[10:]).is_absolute():
                raise ValueError("Production requires an absolute SQLite path")
            if Path(self.database_url[10:]).resolve() == (BASE_DIR / "data/bang_market.db").resolve():
                raise ValueError("Use a separate production database")
            if "upload_dir" not in self.model_fields_set:
                self.upload_dir = str(Path(self.database_url[10:]).with_suffix(".uploads"))
            if "ai_index_dir" not in self.model_fields_set:
                self.ai_index_dir = str(Path(self.database_url[10:]).with_suffix(".index"))
        return self

    session_cookie_name: str = "bm_session"
    csrf_cookie_name: str = "bm_csrf"
    session_ttl_hours: int = 24 * 7
    frontend_origin: str = "http://localhost:5173"

    # AI settings
    local_ai_enabled: bool = True
    hf_home: str = str(ROOT_DIR / ".cache" / "huggingface")
    llama_server_url: str = "http://127.0.0.1:8081"
    llama_model_name: str = "Qwen3VL-4B-Instruct-Q4_K_M.gguf"
    llama_timeout_seconds: float = 25.0
    interpret_provider: Literal["auto", "gemini", "local"] = "auto"
    gemini_interpret_model: str = "gemini-3.5-flash-lite"
    stt_provider: Literal["auto", "gemini", "whisper"] = "auto"
    gemini_api_key: str | None = None
    gemini_stt_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: float = 15.0
    whisper_model: str = "small"
    whisper_compute_type: str = "int8"
    embedding_model: str = "intfloat/multilingual-e5-small"
    ai_index_dir: str = str(BASE_DIR / "data" / "ai_index")
    ai_warmup_on_startup: bool = True
    ai_max_audio_seconds: float = 20.0
    ai_max_image_edge: int = 512

    # Upload limits
    max_upload_bytes: int = 5 * 1024 * 1024  # 5MB
    upload_dir: str = str(BASE_DIR / "static" / "uploads")
    catalog_dir: str = str(BASE_DIR / "static" / "catalog")


settings = Settings()
