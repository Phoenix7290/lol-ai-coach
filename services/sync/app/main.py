"""FastAPI application for lol-coach-sync."""

from __future__ import annotations

import logging
import re
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import Settings, load_settings
from .db import Database
from .match_collector import MatchCollector
from .patch_watcher import sync_patch_data
from .threat_seed import PRIORITY_POOL, seed_curated_threats, seed_default_builds

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("lol-coach-sync")


class MatchIngestPayload(BaseModel):
    match_id: str = Field(..., min_length=3, max_length=64)
    patch_version: str | None = None
    queue_id: int | None = 420
    region: str | None = "br1"
    champion: str | None = None
    position: str | None = None
    win: bool | None = None
    game_duration: int | None = None
    tier: str | None = None
    source: str = "client-upload"
    summary: dict[str, Any] = Field(default_factory=dict)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()
    db = Database(cfg.db_path)
    collector = MatchCollector(cfg, db)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        seed_curated_threats(db)
        seed_default_builds(db)
        if cfg.auto_sync_on_startup:
            try:
                sync_patch_data(db, ttl_hours=cfg.patch_cache_ttl_hours, force=False)
            except Exception as exc:
                logger.warning("Startup patch sync skipped (offline or CDN error): %s", exc)
        yield
        db.close()

    app = FastAPI(
        title="lol-coach-sync",
        version="1.0.0",
        description="Vanguard-compliant static truth, enemy threat matrix, and Match-V5 sync backend.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    app.state.db = db
    app.state.settings = cfg
    app.state.collector = collector

    @app.get("/health")
    def health() -> dict[str, Any]:
        meta = db.get_patch_meta()
        return {
            "status": "ok",
            "service": "lol-coach-sync",
            "patch_version": meta["ddragon_version"] if meta else None,
            "threat_count": db.count_threats(),
            "match_count": db.count_matches(),
            "item_count_pt_br": db.count_items("pt_BR"),
            "collector": collector.status(),
        }

    @app.get("/api/v1/meta/patch")
    def get_meta_patch() -> dict[str, Any]:
        meta = db.get_patch_meta()
        if not meta:
            return {
                "ddragon_version": None,
                "cdragon_version": None,
                "champion_count": db.count_threats(),
                "item_count": db.count_items("pt_BR"),
                "synced_at": None,
                "status": "seed_only",
            }
        return {**meta, "status": "synced"}

    @app.post("/api/v1/meta/sync")
    def trigger_meta_sync(force: bool = Query(default=False)) -> dict[str, Any]:
        try:
            return sync_patch_data(db, ttl_hours=cfg.patch_cache_ttl_hours, force=force)
        except Exception as exc:
            logger.warning("Patch sync failed: %s", type(exc).__name__)
            raise HTTPException(status_code=502, detail="Patch sync failed.") from exc

    @app.get("/api/v1/threats")
    def list_threats(
        tag: str | None = Query(default=None),
        archetype: str | None = Query(default=None),
        search: str | None = Query(default=None),
    ) -> dict[str, Any]:
        items = db.list_threats(tag=tag, archetype=archetype, search=search)
        return {
            "count": len(items),
            "filters": {"tag": tag, "archetype": archetype, "search": search},
            "champions": items,
        }

    @app.get("/api/v1/threats/{champion}")
    def get_threat(champion: str) -> dict[str, Any]:
        item = db.get_threat(champion)
        if not item:
            raise HTTPException(status_code=404, detail=f"Champion '{champion}' not found in threat matrix.")
        return item

    @app.get("/api/v1/matches")
    def list_matches(
        champion: str | None = Query(default=None),
        limit: int = Query(default=25, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        rows = db.list_matches(champion=champion, limit=limit, offset=offset)
        return {
            "total": db.count_matches(),
            "count": len(rows),
            "matches": rows,
        }

    @app.post("/api/v1/matches", status_code=201)
    def create_match(payload: MatchIngestPayload) -> dict[str, Any]:
        record = db.upsert_match(payload.model_dump())
        return {"status": "stored", "match": record}

    @app.get("/api/v1/riot/player-matches")
    def get_riot_player_matches(
        game_name: str = Query(..., min_length=1, max_length=64),
        tag_line: str = Query(..., min_length=1, max_length=16),
        count: int = Query(default=5, ge=1, le=20),
        queue: int | None = Query(default=None),
    ) -> dict[str, Any]:
        if not collector.enabled:
            raise HTTPException(status_code=503, detail="RIOT_API_KEY is not configured on sync backend.")
        try:
            return collector.fetch_player_matches(
                game_name=game_name,
                tag_line=tag_line,
                count=count,
                queue=queue,
            )
        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Riot API returned HTTP {exc.response.status_code}",
            ) from exc
        except Exception as exc:
            logger.warning("Riot player-matches proxy error: %s", type(exc).__name__)
            raise HTTPException(status_code=502, detail="Riot API proxy request failed.") from exc

    @app.get("/api/v1/riot/match/{match_id}")
    def get_riot_match_bundle(match_id: str) -> dict[str, Any]:
        if not re.fullmatch(r"[A-Z0-9]+_[0-9]+", match_id):
            raise HTTPException(status_code=400, detail="Invalid match_id format.")
        if not collector.enabled:
            raise HTTPException(status_code=503, detail="RIOT_API_KEY is not configured on sync backend.")
        try:
            return collector.fetch_match_bundle(match_id)
        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Riot API returned HTTP {exc.response.status_code}",
            ) from exc
        except Exception as exc:
            logger.warning("Riot match proxy error: %s", type(exc).__name__)
            raise HTTPException(status_code=502, detail="Riot API proxy request failed.") from exc

    @app.get("/api/v1/builds/{champion}")
    def get_builds(
        champion: str,
        enemy: str | None = Query(default=None, description="Comma-separated enemy champions for situational counters"),
    ) -> dict[str, Any]:
        builds = db.get_builds(champion)
        if not builds:
            threat = db.get_threat(champion)
            if not threat:
                raise HTTPException(status_code=404, detail=f"No build profile found for '{champion}'.")
            builds = [
                {
                    "champion_id": threat["champion_id"],
                    "position": "FLEX",
                    "style": threat["archetype"],
                    "patch_version": threat["patch_version"] or "seed",
                    "core_items": [],
                    "situational_items": threat["counter_items"],
                    "runes": {},
                    "sample_size": 0,
                    "win_rate": 0.0,
                    "notes": "No dedicated build template yet; see curated/inferred threat profile.",
                }
            ]

        enemy_counters: list[dict[str, Any]] = []
        if enemy:
            for raw in enemy.split(","):
                name = raw.strip()
                if not name:
                    continue
                et = db.get_threat(name)
                if et and (et["special_threats"] or et["counter_items"]):
                    enemy_counters.append(
                        {
                            "champion": et["champion_name"],
                            "special_threats": et["special_threats"],
                            "counter_items": et["counter_items"],
                            "positioning_rule": et["positioning_rule"],
                        }
                    )

        return {
            "champion": champion,
            "priority_pool": champion in PRIORITY_POOL,
            "patch_version": (db.get_patch_meta() or {}).get("ddragon_version"),
            "builds": builds,
            "enemy_counters": enemy_counters,
        }

    return app


app = create_app()
