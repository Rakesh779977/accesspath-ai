from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./accesspath.db")
    network_path: str = os.getenv("ACCESSPATH_NETWORK_PATH", "app/data/demo_network.json")
    demo_network: bool = os.getenv("DEMO_NETWORK", "true").lower() == "true"
    cors_origins: tuple[str, ...] = tuple(
        item.strip()
        for item in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if item.strip()
    )
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY") or None
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-helium")
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "5"))
    admin_api_key: str | None = os.getenv("ADMIN_API_KEY") or None
    verified_report_max_age_hours: int = int(os.getenv("VERIFIED_REPORT_MAX_AGE_HOURS", "72"))

    @property
    def resolved_network_path(self) -> Path:
        candidate = Path(self.network_path)
        if candidate.is_absolute():
            return candidate
        return Path(__file__).resolve().parents[1] / candidate


settings = Settings()
