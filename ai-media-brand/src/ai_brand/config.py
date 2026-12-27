"""Central configuration for the AI media brand system."""

from pathlib import Path
from typing import Any
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    project_root: Path = Path(__file__).resolve().parents[2]
    database_url: str = "sqlite:///data/ai_brand.db"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_script_model: str = "gemini-2.5-flash"
    gemini_verifier_model: str = "gemini-2.5-flash"
    github_token: str = ""
    github_repo: str = "Garvit-7-Agarwal/auto_reel_workflow"
    github_workflow_file: str = "autonomous_pipeline.yml"

    daily_video_target: int = 3
    timezone: str = "Asia/Kolkata"
    max_topic_age_days: int = 14
    min_quality_score: float = 52.0
    http_timeout_seconds: float = 12.0

    reel_engine: str = "bespoke"
    use_m4_3d_hook: bool = False

    tts_provider: str = "edge"
    tts_engine: str = "edge-tts"
    tts_language: str = "en-IN"
    tts_default_voice: str = "en-IN-PrabhatNeural"
    tts_en_in_voice: str = "en-IN-PrabhatNeural"
    tts_hindi_voice: str = "hi-IN-MadhurNeural"
    tts_rate: str = "+2%"
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = "TX3LPaxmHKxFdv7VOQHJ"  # Liam (free premade API voice)
    elevenlabs_model_id: str = "eleven_v4"
    elevenlabs_language_code: str = ""  # Empty = auto ("hi" for hi-*, "en" for en-*)
    elevenlabs_fallback_to_edge: bool = True
    sarvam_api_key: str = ""
    auto_publish_enabled: bool = False
    meta_access_token: str = ""
    meta_ig_user_id: str = ""
    meta_graph_api_version: str = "v22.0"
    ist_publish_slots: tuple[str, ...] = ("17:00", "18:00", "20:00")
    dashboard_password: str = ""

    # Cloud Object Storage (Cloudflare R2 / Supabase Storage S3 / GCS S3-interop)
    s3_endpoint_url: str = ""
    s3_bucket: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_region: str = "auto"
    s3_public_base_url: str = ""

    # Optional Discord/Slack/Telegram webhook for worker alerts
    notify_webhook_url: str = ""

    @field_validator("*", mode="before")
    @classmethod
    def _strip_string_env_values(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith(("postgresql://", "postgres://"))

    @property
    def storage_configured(self) -> bool:
        return bool(
            self.s3_bucket.strip()
            and self.s3_access_key_id.strip()
            and self.s3_secret_access_key.strip()
        )

    @property
    def sqlite_path(self) -> Path:
        """Resolve local SQLite file path from database_url."""
        raw = self.database_url
        if raw.startswith("sqlite:///"):
            rel = raw[len("sqlite:///") :]
            path = Path(rel)
            if not path.is_absolute():
                path = self.project_root / path
            return path
        return self.project_root / "data" / "ai_brand.db"


def get_settings() -> Settings:
    """Return a fresh Settings instance."""
    return Settings()
