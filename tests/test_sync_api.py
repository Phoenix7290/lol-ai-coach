"""Tests for lol-coach-sync FastAPI backend."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

SYNC_DIR = Path(__file__).resolve().parents[1] / "services" / "sync"
if str(SYNC_DIR) not in sys.path:
    sys.path.insert(0, str(SYNC_DIR))

from app.config import Settings
from app.main import create_app


def _make_client(tmp_path: Path, riot_key: str = "") -> TestClient:
    settings = Settings(
        riot_api_key=riot_key,
        riot_region="americas",
        riot_platform="br1",
        db_path=str(tmp_path / "test_sync.db"),
        patch_cache_ttl_hours=6,
        auto_sync_on_startup=False,
        log_level="WARNING",
    )
    app = create_app(settings)
    return TestClient(app)


def test_health_and_graceful_no_riot_key(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["service"] == "lol-coach-sync"
        assert body["threat_count"] >= 50
        assert body["collector"]["enabled"] is False
        assert body["collector"]["mode"] == "disabled_no_api_key"


def test_meta_patch_seed_only(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        resp = client.get("/api/v1/meta/patch")
        assert resp.status_code == 200
        assert resp.json()["status"] == "seed_only"


def test_threats_list_filter_and_lookup(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        all_resp = client.get("/api/v1/threats")
        assert all_resp.status_code == 200
        data = all_resp.json()
        assert data["count"] >= 50

        heal_resp = client.get("/api/v1/threats", params={"tag": "heavy_heal"})
        assert heal_resp.status_code == 200
        names = {c["champion_id"] for c in heal_resp.json()["champions"]}
        assert "Aatrox" in names
        assert "DrMundo" in names

        suppress_resp = client.get("/api/v1/threats/Malzahar")
        assert suppress_resp.status_code == 200
        malz = suppress_resp.json()
        assert "point_click_cc_suppress" in malz["special_threats"]
        assert malz["damage_profile"]["ap_pct"] == 100

        missing_resp = client.get("/api/v1/threats/NonExistentChampionXYZ")
        assert missing_resp.status_code == 404


def test_matches_post_and_get(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        payload = {
            "match_id": "BR1_9999999991",
            "patch_version": "16.21.1",
            "queue_id": 420,
            "region": "br1",
            "champion": "Kaisa",
            "position": "BOTTOM",
            "win": True,
            "game_duration": 1820,
            "summary": {"kills": 11, "deaths": 3, "assists": 7},
        }
        post_resp = client.post("/api/v1/matches", json=payload)
        assert post_resp.status_code == 201
        assert post_resp.json()["status"] == "stored"

        get_resp = client.get("/api/v1/matches", params={"champion": "Kaisa"})
        assert get_resp.status_code == 200
        body = get_resp.json()
        assert body["total"] == 1
        assert body["count"] == 1
        assert body["matches"][0]["match_id"] == "BR1_9999999991"
        assert body["matches"][0]["win"] is True


def test_builds_endpoint_with_enemy_counters(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        resp = client.get(
            "/api/v1/builds/MissFortune",
            params={"enemy": "Aatrox,Malzahar"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["priority_pool"] is True
        styles = {b["style"] for b in body["builds"]}
        assert "crit" in styles
        assert "lethality" in styles
        counter_champs = {c["champion"] for c in body["enemy_counters"]}
        assert "Aatrox" in counter_champs
        assert "Malzahar" in counter_champs
