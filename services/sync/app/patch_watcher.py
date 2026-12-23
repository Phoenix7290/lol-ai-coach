"""Patch Watcher & Static Truth Sync (Data Dragon + CommunityDragon pt_BR / en_US)."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from .db import Database
from .threat_seed import infer_threat_from_ddragon, seed_curated_threats, seed_default_builds

logger = logging.getLogger("lol-coach-sync.patch_watcher")

DDRAGON_BASE = "https://ddragon.leagueoflegends.com"
CDRAGON_LATEST_URL = "https://raw.communitydragon.org/latest/content-metadata.json"


def _clean_html(desc: str) -> str:
    text = re.sub(r"<br\s*/?>", ", ", desc or "")
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()[:200]


def is_cache_fresh(meta: dict[str, Any] | None, ttl_hours: int) -> bool:
    if not meta or not meta.get("synced_at"):
        return False
    try:
        synced_at = datetime.fromisoformat(meta["synced_at"])
        if synced_at.tzinfo is None:
            synced_at = synced_at.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - synced_at < timedelta(hours=ttl_hours)
    except ValueError:
        return False


def sync_patch_data(
    db: Database,
    ttl_hours: int = 6,
    force: bool = False,
    http_client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Fetch latest Data Dragon version + champions + items (pt_BR & en_US) + CommunityDragon metadata.

    Enriches all ~170 champions in `champion_threats`, preserving curated profiles.
    """
    existing = db.get_patch_meta()
    if not force and is_cache_fresh(existing, ttl_hours):
        return {"status": "cached", "meta": existing}

    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=20.0, headers={"User-Agent": "lol-coach-sync/1.0"})
    try:
        versions = client.get(f"{DDRAGON_BASE}/api/versions.json").raise_for_status().json()
        latest_dd = str(versions[0])

        # CommunityDragon version is best-effort
        cdragon_ver: str | None = None
        try:
            cd_resp = client.get(CDRAGON_LATEST_URL, timeout=10.0)
            if cd_resp.status_code == 200:
                cd_meta = cd_resp.json()
                cdragon_ver = str(cd_meta.get("version") or latest_dd)
        except Exception as exc:
            logger.warning("CommunityDragon metadata unavailable: %s", exc)

        # Ensure curated threats exist first
        seed_curated_threats(db, patch_version=latest_dd)
        seed_default_builds(db, patch_version=latest_dd)

        # Fetch champion lists (en_US + pt_BR)
        champs_en = (
            client.get(f"{DDRAGON_BASE}/cdn/{latest_dd}/data/en_US/champion.json")
            .raise_for_status()
            .json()
            .get("data", {})
        )
        champs_pt = (
            client.get(f"{DDRAGON_BASE}/cdn/{latest_dd}/data/pt_BR/champion.json")
            .raise_for_status()
            .json()
            .get("data", {})
        )

        champ_count = 0
        for cid, cdata in champs_en.items():
            inferred = infer_threat_from_ddragon(cdata, patch_version=latest_dd)
            pt_name = champs_pt.get(cid, {}).get("name") or inferred["display_name_pt"]
            inferred["display_name_pt"] = pt_name
            db.upsert_threat(inferred, overwrite_curated=False)
            champ_count += 1

        # Fetch items for pt_BR and en_US
        total_items_pt = 0
        for lang in ("pt_BR", "en_US"):
            raw_items = (
                client.get(f"{DDRAGON_BASE}/cdn/{latest_dd}/data/{lang}/item.json")
                .raise_for_status()
                .json()
                .get("data", {})
            )
            item_rows: list[dict[str, Any]] = []
            for iid_str, meta in raw_items.items():
                if not iid_str.isdigit():
                    continue
                item_rows.append(
                    {
                        "item_id": int(iid_str),
                        "name": meta.get("name", f"Item {iid_str}"),
                        "gold_total": int(meta.get("gold", {}).get("total", 0)),
                        "is_completed": bool(meta.get("from")) and not bool(meta.get("into")),
                        "stats": meta.get("stats", {}),
                        "summary": meta.get("plaintext") or _clean_html(meta.get("description", "")),
                    }
                )
            db.upsert_items(lang, latest_dd, item_rows)
            if lang == "pt_BR":
                total_items_pt = len(item_rows)

        summary = {
            "languages": ["pt_BR", "en_US"],
            "ddragon_source": f"{DDRAGON_BASE}/cdn/{latest_dd}",
            "cdragon_available": cdragon_ver is not None,
        }
        db.upsert_patch_meta(
            ddragon_version=latest_dd,
            cdragon_version=cdragon_ver,
            champion_count=champ_count,
            item_count=total_items_pt,
            summary=summary,
        )
        logger.info("Synced patch %s (%d champions, %d pt_BR items)", latest_dd, champ_count, total_items_pt)
        return {"status": "synced", "meta": db.get_patch_meta()}
    finally:
        if owns_client:
            client.close()
