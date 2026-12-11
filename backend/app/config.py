from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    environment: Literal["local", "production", "test"] = "production"
    database_url: str
    redis_url: str
    secret_key: str = Field(min_length=32)
    token_key: str
    admin_username: str = "producer"
    admin_password: str = Field(min_length=14)
    origin: str = "http://127.0.0.1:8080"
    instagram_app_id: str = ""
    instagram_app_secret: str = ""
    meta_login_mode: Literal["instagram", "unified"] = "instagram"
    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_config_id: str = ""
    graph_version: str = Field(default="v27.0", pattern=r"^v\d+\.0$")
    s3_endpoint: str = ""
    s3_public_endpoint: str = ""
    s3_bucket: str = "cutroom"
    s3_region: str = "us-east-1"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    openai_api_key: str = ""
    media_backend: Literal["local", "hosted"] = "local"
    local_model_dir: Path = Path(".runtime/models")
    export_root: Path = Path("exports")
    local_voice: str = Field("af_heart", pattern=r"^[ab][fm]_[a-z0-9_]{1,40}$")
    local_voice_speed: float = Field(1.0, ge=0.65, le=1.5)
    diffusion_cli: str = "sd-cli"
    reviewer_cli: str = "llama-server"
    local_review_device: str = ""
    local_diffusion_backend: str = ""
    local_video_width: int = Field(384, ge=128, le=832, multiple_of=16)
    local_video_height: int = Field(672, ge=128, le=1024, multiple_of=16)
    local_video_steps: int = Field(20, ge=1, le=40)
    local_video_frames: int = Field(33, ge=5, le=81)
    gemini_api_key: str = ""
    review_model: str = "gemini-3.5-flash-lite"
    llm_model: str = "gpt-6-luna"
    image_model: str = "gpt-image-2.6-flare"
    runway_api_key: str = ""
    video_model: str = "gen4.5"
    visual_mode: Literal["image", "video", "mixed"] = "mixed"
    tts_model: str = "neural"
    tts_voice: str = "Joanna"
    polly_region: str = "us-east-1"
    asset_rights_record: str = ""
    music_file: str = ""
    music_license: str = ""
    research_feed: str = "https://science.nasa.gov/feed/"
    public_discussion_signals: bool = True
    niche: str = "space science"
    ffmpeg: str = "ffmpeg"
    ffprobe: str = "ffprobe"
    render_engine: Literal["ffmpeg", "remotion"] = "ffmpeg"
    chrome_binary: str = ""
    width: int = Field(1080, ge=180, le=1920, multiple_of=2)
    height: int = Field(1920, ge=320, le=3840, multiple_of=2)
    fps: int = Field(30, ge=23, le=60)
    duration: int = Field(28, ge=6, le=90)
    crf: int = Field(20, ge=15, le=28)
    upload_mb: int = Field(80, ge=1, le=300)
    timezone: str = "Asia/Kolkata"
    interval_hours: int = Field(4, ge=1, le=24)
    buffer_slots: int = Field(3, ge=1, le=12)
    observation_hours: list[int] = [1, 6, 24, 72]
    max_provider_calls: int = Field(100, ge=1, le=500)
    completion_token_limit: int = Field(6000, ge=512, le=20000)
    sentry_dsn: str = ""
    otlp_endpoint: str = ""

    @model_validator(mode="after")
    def secure(self):
        from cryptography.fernet import Fernet

        Fernet(self.token_key)
        if self.environment == "production":
            if not self.origin.startswith("https://") or not self.database_url.startswith("postgresql"):
                raise ValueError("Production requires an HTTPS origin and PostgreSQL")
        if self.width * 16 != self.height * 9:
            raise ValueError("Use a 9:16 frame")
        return self

    @property
    def voice_sample(self):
        return self.local_model_dir / "samples" / f"kokoro-{self.local_voice}-{self.local_voice_speed:g}.wav"

    @property
    def redirect_uri(self):
        return self.origin.rstrip("/") + "/api/oauth/callback"


settings = lru_cache(maxsize=1)(Settings)
