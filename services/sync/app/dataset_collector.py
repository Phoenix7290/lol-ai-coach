"""Resumable High-Elo Match-V5 + Timeline dataset collector (runs inside Dell G15 container).

Strictly obeys Riot ToS:
- Reads RIOT_API_KEY exclusively from environment Settings.
- NEVER logs, prints, or writes the API key.
- Rate-limited via SlidingWindowRateLimiter (18 req/s, 90 req/120s).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

from .config import load_settings
from .db import Database
from .match_collector import MatchCollector, SlidingWindowRateLimiter


def _write_json_atomic(path: Path, data: Any) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def _fetch_high_elo_puuids(
    collector: MatchCollector,
    client: httpx.Client,
    platform: str,
    max_players: int = 80,
) -> list[str]:
    tiers = ["challenger", "grandmaster", "master"]
    puuids: list[str] = []
    seen: set[str] = set()

    for tier in tiers:
        if len(puuids) >= max_players:
            break
        url = f"https://{platform}.api.riotgames.com/lol/league/v4/{tier}leagues/by-queue/RANKED_SOLO_5x5"
        data = collector._get(client, url)
        entries = data.get("entries", []) if isinstance(data, dict) else []
        entries = sorted(entries, key=lambda e: e.get("leaguePoints", 0), reverse=True)
        print(f"[collector] {tier}: {len(entries)} entries", flush=True)
        for entry in entries:
            if len(puuids) >= max_players:
                break
            puuid = entry.get("puuid")
            if not puuid and entry.get("summonerId"):
                sid = entry["summonerId"]
                s_url = f"https://{platform}.api.riotgames.com/lol/summoner/v4/summoners/{sid}"
                s_data = collector._get(client, s_url)
                if isinstance(s_data, dict):
                    puuid = s_data.get("puuid")
            if puuid and puuid not in seen:
                seen.add(puuid)
                puuids.append(str(puuid))
    return puuids


def collect_dataset(
    target: int,
    out_dir: Path,
    matches_per_player: int = 10,
    max_players: int = 0,
) -> int:
    if max_players <= 0:
        max_players = max(120, target // 2)
    cfg = load_settings()
    if not cfg.riot_api_enabled:
        print("[collector] ERROR: RIOT_API_KEY is not configured.", flush=True)
        return 2

    out_dir.mkdir(parents=True, exist_ok=True)
    db = Database(cfg.db_path)
    collector = MatchCollector(cfg, db)
    collector.limiter = SlidingWindowRateLimiter(per_second=18, per_two_minutes=90)

    existing = {
        p.name[: -len("_match.json")]
        for p in out_dir.glob("*_match.json")
        if (out_dir / f"{p.name[:-len('_match.json')]}_timeline.json").exists()
    }
    print(f"[collector] Existing cached matches: {len(existing)} | target: {target}", flush=True)
    if len(existing) >= target:
        db.close()
        return 0

    region = cfg.riot_region
    platform = cfg.riot_platform
    saved = len(existing)
    skipped_short = 0
    seen_ids = set(existing)
    candidate_ids: list[str] = []

    try:
        with httpx.Client() as client:
            puuids = _fetch_high_elo_puuids(collector, client, platform=platform, max_players=max_players)
            print(f"[collector] Resolved {len(puuids)} High-Elo players", flush=True)

            # Gather match IDs until we have enough buffer (1.4x target to absorb remakes/dupes)
            desired_candidates = max(target * 2, target + 40)
            for idx, puuid in enumerate(puuids, start=1):
                if len(seen_ids) >= desired_candidates:
                    break
                ids_url = (
                    f"https://{region}.api.riotgames.com/lol/match/v5/matches/by-puuid/"
                    f"{puuid}/ids?queue=420&start=0&count={matches_per_player}"
                )
                mids = collector._get(client, ids_url)
                if isinstance(mids, list):
                    for mid in mids:
                        s_mid = str(mid)
                        if s_mid not in seen_ids:
                            seen_ids.add(s_mid)
                            candidate_ids.append(s_mid)
                if idx % 20 == 0:
                    print(f"[collector] Scanned {idx}/{len(puuids)} players -> {len(candidate_ids)} new match IDs", flush=True)

            print(f"[collector] Downloading up to {len(candidate_ids)} candidates (stopping at {target} saved)...", flush=True)
            t0 = time.monotonic()
            for mid in candidate_ids:
                if saved >= target:
                    break
                m_path = out_dir / f"{mid}_match.json"
                t_path = out_dir / f"{mid}_timeline.json"
                if m_path.exists() and t_path.exists():
                    continue
                match_url = f"https://{region}.api.riotgames.com/lol/match/v5/matches/{mid}"
                timeline_url = f"{match_url}/timeline"
                match_data = collector._get(client, match_url)
                if not isinstance(match_data, dict):
                    continue
                duration = match_data.get("info", {}).get("gameDuration", 0)
                if duration < 900:
                    skipped_short += 1
                    continue
                timeline_data = collector._get(client, timeline_url)
                if not isinstance(timeline_data, dict):
                    continue
                _write_json_atomic(m_path, match_data)
                _write_json_atomic(t_path, timeline_data)
                saved += 1
                if saved % 10 == 0 or saved == target:
                    elapsed = time.monotonic() - t0
                    print(f"[collector] Saved {saved}/{target} (skipped_short={skipped_short}, elapsed={elapsed:.0f}s)", flush=True)
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        if code in (401, 403):
            print(f"[collector] ERROR: Riot API HTTP {code} (key invalid or expired).", flush=True)
            return 3
        print(f"[collector] ERROR: Riot API HTTP {code}.", flush=True)
        return 1
    except Exception as exc:
        print(f"[collector] ERROR: {type(exc).__name__}", flush=True)
        return 1
    finally:
        db.close()

    print(f"[collector] DONE: saved={saved} skipped_short={skipped_short} out={out_dir}", flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect High-Elo Match-V5 + Timeline dataset.")
    parser.add_argument("--target", type=int, default=120)
    parser.add_argument("--out", type=Path, default=Path("/app/data/dataset"))
    parser.add_argument("--matches-per-player", type=int, default=10)
    parser.add_argument("--max-players", type=int, default=0)
    args = parser.parse_args()
    return collect_dataset(
        target=args.target,
        out_dir=args.out,
        matches_per_player=args.matches_per_player,
        max_players=args.max_players,
    )


if __name__ == "__main__":
    sys.exit(main())
