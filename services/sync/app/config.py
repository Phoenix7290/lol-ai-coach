"""Runtime configuration for lol-coach-sync. Never logs RIOT_API_KEY."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    riot_api_key: str
    riot_region: str
    riot_platform: str
    db_path: str
    patch_cache_ttl_hours: int
    auto_sync_on_startup: bool
    log_level: str

    @property
    def riot_api_enabled(self) -> bool:
        return bool(self.riot_api_key and self.riot_api_key.strip())


def load_settings() -> Settings:
    return Settings(
        riot_api_key=os.environ.get("RIOT_API_KEY", "").strip(),
        riot_region=os.environ.get("RIOT_REGION", "americas").strip().lower(),
        riot_platform=os.environ.get("RIOT_PLATFORM", "br1").strip().lower(),
        db_path=os.environ.get("DB_PATH", "data/lol_coach.db").strip(),
        patch_cache_ttl_hours=max(1, int(os.environ.get("PATCH_CACHE_TTL_HOURS", "6"))),
        auto_sync_on_startup=_as_bool(os.environ.get("AUTO_SYNC_ON_STARTUP"), True),
        log_level=os.environ.get("LOG_LEVEL", "INFO").strip().upper(),
    )
