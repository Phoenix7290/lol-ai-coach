"""SQLite storage layer for lol-coach-sync."""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta_patch (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    ddragon_version TEXT NOT NULL,
    cdragon_version TEXT,
    champion_count INTEGER NOT NULL DEFAULT 0,
    item_count INTEGER NOT NULL DEFAULT 0,
    synced_at TEXT NOT NULL,
    raw_summary_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS champion_threats (
    champion_id TEXT PRIMARY KEY,
    champion_name TEXT NOT NULL,
    display_name_pt TEXT NOT NULL,
    archetype TEXT NOT NULL,
    ad_pct INTEGER NOT NULL,
    ap_pct INTEGER NOT NULL,
    true_pct INTEGER NOT NULL,
    special_threats_json TEXT NOT NULL,
    counter_items_json TEXT NOT NULL,
    positioning_rule TEXT NOT NULL,
    source TEXT NOT NULL,
    patch_version TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS matches (
    match_id TEXT PRIMARY KEY,
    patch_version TEXT,
    queue_id INTEGER,
    region TEXT,
    champion TEXT,
    position TEXT,
    win INTEGER,
    game_duration INTEGER,
    tier TEXT,
    source TEXT NOT NULL DEFAULT 'api',
    summary_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_matches_champion ON matches(champion);
CREATE INDEX IF NOT EXISTS idx_matches_created ON matches(created_at DESC);

CREATE TABLE IF NOT EXISTS high_elo_builds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    champion_id TEXT NOT NULL,
    position TEXT NOT NULL,
    style TEXT NOT NULL,
    patch_version TEXT NOT NULL,
    core_items_json TEXT NOT NULL,
    situational_items_json TEXT NOT NULL,
    runes_json TEXT NOT NULL,
    sample_size INTEGER NOT NULL DEFAULT 0,
    win_rate REAL NOT NULL DEFAULT 0.0,
    notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL,
    UNIQUE(champion_id, position, style, patch_version)
);

CREATE TABLE IF NOT EXISTS items_cache (
    item_id INTEGER NOT NULL,
    lang TEXT NOT NULL,
    patch_version TEXT NOT NULL,
    name TEXT NOT NULL,
    gold_total INTEGER NOT NULL DEFAULT 0,
    is_completed INTEGER NOT NULL DEFAULT 0,
    stats_json TEXT NOT NULL DEFAULT '{}',
    summary TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (item_id, lang)
);
"""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Thread-safe SQLite wrapper."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript("PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;")
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    # --- Patch Metadata ---

    def get_patch_meta(self) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM meta_patch WHERE id = 1").fetchone()
            if not row:
                return None
            return {
                "ddragon_version": row["ddragon_version"],
                "cdragon_version": row["cdragon_version"],
                "champion_count": row["champion_count"],
                "item_count": row["item_count"],
                "synced_at": row["synced_at"],
                "summary": json.loads(row["raw_summary_json"] or "{}"),
            }

    def upsert_patch_meta(
        self,
        ddragon_version: str,
        cdragon_version: str | None,
        champion_count: int,
        item_count: int,
        summary: dict[str, Any] | None = None,
    ) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO meta_patch (id, ddragon_version, cdragon_version, champion_count, item_count, synced_at, raw_summary_json)
                VALUES (1, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    ddragon_version=excluded.ddragon_version,
                    cdragon_version=excluded.cdragon_version,
                    champion_count=excluded.champion_count,
                    item_count=excluded.item_count,
                    synced_at=excluded.synced_at,
                    raw_summary_json=excluded.raw_summary_json
                """,
                (
                    ddragon_version,
                    cdragon_version,
                    champion_count,
                    item_count,
                    utc_now_iso(),
                    json.dumps(summary or {}, ensure_ascii=False),
                ),
            )

    # --- Threat Matrix ---

    def upsert_threat(self, threat: dict[str, Any], overwrite_curated: bool = False) -> None:
        now = utc_now_iso()
        with self.connection() as conn:
            if not overwrite_curated:
                existing = conn.execute(
                    "SELECT source FROM champion_threats WHERE champion_id = ?",
                    (threat["champion_id"],),
                ).fetchone()
                if existing and existing["source"] == "curated" and threat.get("source") != "curated":
                    # Update patch_version/display_name_pt only, preserving curated tags
                    conn.execute(
                        """
                        UPDATE champion_threats
                        SET display_name_pt = ?, patch_version = COALESCE(?, patch_version), updated_at = ?
                        WHERE champion_id = ?
                        """,
                        (
                            threat.get("display_name_pt", threat["champion_name"]),
                            threat.get("patch_version"),
                            now,
                            threat["champion_id"],
                        ),
                    )
                    return

            dp = threat["damage_profile"]
            conn.execute(
                """
                INSERT INTO champion_threats (
                    champion_id, champion_name, display_name_pt, archetype,
                    ad_pct, ap_pct, true_pct, special_threats_json,
                    counter_items_json, positioning_rule, source, patch_version, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(champion_id) DO UPDATE SET
                    champion_name=excluded.champion_name,
                    display_name_pt=excluded.display_name_pt,
                    archetype=excluded.archetype,
                    ad_pct=excluded.ad_pct,
                    ap_pct=excluded.ap_pct,
                    true_pct=excluded.true_pct,
                    special_threats_json=excluded.special_threats_json,
                    counter_items_json=excluded.counter_items_json,
                    positioning_rule=excluded.positioning_rule,
                    source=excluded.source,
                    patch_version=excluded.patch_version,
                    updated_at=excluded.updated_at
                """,
                (
                    threat["champion_id"],
                    threat["champion_name"],
                    threat.get("display_name_pt", threat["champion_name"]),
                    threat["archetype"],
                    int(dp["ad_pct"]),
                    int(dp["ap_pct"]),
                    int(dp["true_pct"]),
                    json.dumps(threat.get("special_threats", []), ensure_ascii=False),
                    json.dumps(threat.get("counter_items", []), ensure_ascii=False),
                    threat.get("positioning_rule", ""),
                    threat.get("source", "auto"),
                    threat.get("patch_version"),
                    now,
                ),
            )

    @staticmethod
    def _row_to_threat(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "champion_id": row["champion_id"],
            "champion_name": row["champion_name"],
            "display_name_pt": row["display_name_pt"],
            "archetype": row["archetype"],
            "damage_profile": {
                "ad_pct": row["ad_pct"],
                "ap_pct": row["ap_pct"],
                "true_pct": row["true_pct"],
            },
            "special_threats": json.loads(row["special_threats_json"]),
            "counter_items": json.loads(row["counter_items_json"]),
            "positioning_rule": row["positioning_rule"],
            "source": row["source"],
            "patch_version": row["patch_version"],
            "updated_at": row["updated_at"],
        }

    def list_threats(
        self,
        tag: str | None = None,
        archetype: str | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM champion_threats WHERE 1=1"
        params: list[Any] = []
        if archetype:
            query += " AND lower(archetype) = lower(?)"
            params.append(archetype)
        if search:
            query += " AND (lower(champion_id) LIKE lower(?) OR lower(champion_name) LIKE lower(?) OR lower(display_name_pt) LIKE lower(?))"
            like = f"%{search}%"
            params.extend([like, like, like])
        query += " ORDER BY champion_name ASC"

        with self.connection() as conn:
            rows = conn.execute(query, params).fetchall()
            results = [self._row_to_threat(r) for r in rows]
        if tag:
            t_low = tag.lower()
            results = [r for r in results if any(t.lower() == t_low for t in r["special_threats"])]
        return results

    def get_threat(self, champion: str) -> dict[str, Any] | None:
        key = champion.strip().lower().replace(" ", "").replace("'", "").replace(".", "")
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT * FROM champion_threats
                WHERE lower(champion_id) = ?
                   OR lower(replace(replace(replace(champion_name, ' ', ''), '''', ''), '.', '')) = ?
                LIMIT 1
                """,
                (key, key),
            ).fetchone()
            return self._row_to_threat(row) if row else None

    def count_threats(self) -> int:
        with self.connection() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM champion_threats").fetchone()[0])

    # --- Items Cache ---

    def upsert_items(self, lang: str, patch_version: str, items: list[dict[str, Any]]) -> None:
        with self.connection() as conn:
            conn.executemany(
                """
                INSERT INTO items_cache (item_id, lang, patch_version, name, gold_total, is_completed, stats_json, summary)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_id, lang) DO UPDATE SET
                    patch_version=excluded.patch_version,
                    name=excluded.name,
                    gold_total=excluded.gold_total,
                    is_completed=excluded.is_completed,
                    stats_json=excluded.stats_json,
                    summary=excluded.summary
                """,
                [
                    (
                        int(it["item_id"]),
                        lang,
                        patch_version,
                        it["name"],
                        int(it.get("gold_total", 0)),
                        1 if it.get("is_completed") else 0,
                        json.dumps(it.get("stats", {}), ensure_ascii=False),
                        it.get("summary", ""),
                    )
                    for it in items
                ],
            )

    def count_items(self, lang: str = "pt_BR") -> int:
        with self.connection() as conn:
            return int(
                conn.execute("SELECT COUNT(*) FROM items_cache WHERE lang = ?", (lang,)).fetchone()[0]
            )

    # --- Matches ---

    def upsert_match(self, record: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        summary = record.get("summary") or {}
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO matches (
                    match_id, patch_version, queue_id, region, champion,
                    position, win, game_duration, tier, source, summary_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(match_id) DO UPDATE SET
                    patch_version=COALESCE(excluded.patch_version, matches.patch_version),
                    queue_id=COALESCE(excluded.queue_id, matches.queue_id),
                    region=COALESCE(excluded.region, matches.region),
                    champion=COALESCE(excluded.champion, matches.champion),
                    position=COALESCE(excluded.position, matches.position),
                    win=COALESCE(excluded.win, matches.win),
                    game_duration=COALESCE(excluded.game_duration, matches.game_duration),
                    tier=COALESCE(excluded.tier, matches.tier),
                    summary_json=excluded.summary_json
                """,
                (
                    record["match_id"],
                    record.get("patch_version"),
                    record.get("queue_id"),
                    record.get("region"),
                    record.get("champion"),
                    record.get("position"),
                    None if record.get("win") is None else (1 if record["win"] else 0),
                    record.get("game_duration"),
                    record.get("tier"),
                    record.get("source", "api"),
                    json.dumps(summary, ensure_ascii=False),
                    now,
                ),
            )
            row = conn.execute(
                "SELECT * FROM matches WHERE match_id = ?", (record["match_id"],)
            ).fetchone()
            return self._row_to_match(row)

    @staticmethod
    def _row_to_match(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "match_id": row["match_id"],
            "patch_version": row["patch_version"],
            "queue_id": row["queue_id"],
            "region": row["region"],
            "champion": row["champion"],
            "position": row["position"],
            "win": None if row["win"] is None else bool(row["win"]),
            "game_duration": row["game_duration"],
            "tier": row["tier"],
            "source": row["source"],
            "summary": json.loads(row["summary_json"] or "{}"),
            "created_at": row["created_at"],
        }

    def list_matches(
        self, champion: str | None = None, limit: int = 25, offset: int = 0
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM matches WHERE 1=1"
        params: list[Any] = []
        if champion:
            query += " AND lower(champion) = lower(?)"
            params.append(champion)
        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([max(1, min(limit, 200)), max(0, offset)])
        with self.connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [self._row_to_match(r) for r in rows]

    def count_matches(self) -> int:
        with self.connection() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0])

    # --- Builds ---

    def upsert_build(self, build: dict[str, Any]) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO high_elo_builds (
                    champion_id, position, style, patch_version,
                    core_items_json, situational_items_json, runes_json,
                    sample_size, win_rate, notes, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(champion_id, position, style, patch_version) DO UPDATE SET
                    core_items_json=excluded.core_items_json,
                    situational_items_json=excluded.situational_items_json,
                    runes_json=excluded.runes_json,
                    sample_size=excluded.sample_size,
                    win_rate=excluded.win_rate,
                    notes=excluded.notes,
                    updated_at=excluded.updated_at
                """,
                (
                    build["champion_id"],
                    build["position"],
                    build["style"],
                    build["patch_version"],
                    json.dumps(build["core_items"], ensure_ascii=False),
                    json.dumps(build["situational_items"], ensure_ascii=False),
                    json.dumps(build["runes"], ensure_ascii=False),
                    int(build.get("sample_size", 0)),
                    float(build.get("win_rate", 0.0)),
                    build.get("notes", ""),
                    utc_now_iso(),
                ),
            )

    def get_builds(self, champion: str) -> list[dict[str, Any]]:
        key = champion.strip().lower().replace(" ", "").replace("'", "").replace(".", "")
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM high_elo_builds
                WHERE lower(replace(replace(replace(champion_id, ' ', ''), '''', ''), '.', '')) = ?
                ORDER BY win_rate DESC, sample_size DESC
                """,
                (key,),
            ).fetchall()
            return [
                {
                    "champion_id": r["champion_id"],
                    "position": r["position"],
                    "style": r["style"],
                    "patch_version": r["patch_version"],
                    "core_items": json.loads(r["core_items_json"]),
                    "situational_items": json.loads(r["situational_items_json"]),
                    "runes": json.loads(r["runes_json"]),
                    "sample_size": r["sample_size"],
                    "win_rate": r["win_rate"],
                    "notes": r["notes"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]
