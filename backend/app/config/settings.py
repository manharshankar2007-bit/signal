from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]


class SignalSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SIGNAL_",
        env_file=(ROOT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    database_url: str = f"sqlite:///{BACKEND_DIR / 'signal.db'}"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:4b"
    ollama_timeout_seconds: int = 180
    ollama_num_predict: int = 1024
    min_analysis_text_chars: int = 200
    ai_enabled: bool = False
    min_publication_score: int = 80

    collect_interval_minutes: int = 60
    scheduler_source_tick_minutes: int = 5
    ai_processing_interval_minutes: int = 1
    ai_processing_batch_size: int = 6
    briefing_hour: int = 7
    briefing_minute: int = 0
    scheduler_timezone: str = "Asia/Kolkata"
    request_timeout_seconds: int = 20
    source_delay_seconds: float = 1.5
    max_items_per_source: int = 40
    user_agent: str = "SIGNAL-Personal-Intelligence/0.1 (+local research)"

    min_importance_for_briefing: int = 55
    relevance_threshold: int = 40
    importance_event_weight: float = 0.35
    importance_relevance_weight: float = 0.25
    importance_credibility_weight: float = 0.20
    importance_corroboration_weight: float = 0.20
    recency_adjustment_max: float = 7.5

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    sources_path: Path = ROOT_DIR / "config" / "sources.yaml"
    people_path: Path = ROOT_DIR / "config" / "people.yaml"

    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def load_settings() -> SignalSettings:
    return SignalSettings()


# Compatibility aliases for callers that used the earlier settings helpers.
Settings = SignalSettings
get_settings = load_settings
settings = load_settings()
