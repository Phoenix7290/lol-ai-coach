"""Rate-limit-safe High-Elo Match-V5 collector (Riot API key optional / graceful).

Strictly obeys Riot ToS:
- Reads RIOT_API_KEY solely from environment Settings.
- NEVER logs, prints, or returns the API key.
- Gracefully disables itself when RIOT_API_KEY is absent.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from typing import Any
from urllib.parse import quote

import httpx

from .config import Settings
from .db import Database
from .threat_seed import PRIORITY_POOL

logger = logging.getLogger("lol-coach-sync.collector")


class SlidingWindowRateLimiter:
    """Thread-safe Riot-style dual-window rate limiter (default: 20/1s and 100/120s)."""

    def __init__(self, per_second: int = 18, per_two_minutes: int = 90) -> None:
        self._per_second = per_second
        self._per_two_minutes = per_two_minutes
        self._lock = threading.Lock()
        self._short: deque[float] = deque()
        self._long: deque[float] = deque()

    def wait_slot(self) -> None:
        while True:
            sleep_for = 0.0
            with self._lock:
                now = time.monotonic()
                while self._short and now - self._short[0] >= 1.0:
                    self._short.popleft()
                while self._long and now - self._long[0] >= 120.0:
                    self._long.popleft()

                if len(self._short) < self._per_second and len(self._long) < self._per_two_minutes:
                    self._short.append(now)
                    self._long.append(now)
                    return

                if len(self._short) >= self._per_second:
                    sleep_for = max(sleep_for, 1.0 - (now - self._short[0]) + 0.02)
                if len(self._long) >= self._per_two_minutes:
                    sleep_for = max(sleep_for, 120.0 - (now - self._long[0]) + 0.05)

            time.sleep(min(sleep_for, 5.0))


class MatchCollector:
    """Safe Match-V5 collector prioritizing MissFortune, Kaisa, Jax, Trundle."""

    def __init__(self, settings: Settings, db: Database) -> None:
        self.settings = settings
        self.db = db
        self.limiter = SlidingWindowRateLimiter()

    @property
    def enabled(self) -> bool:
        return self.settings.riot_api_enabled

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "mode": "active" if self.enabled else "disabled_no_api_key",
            "region": self.settings.riot_region,
            "platform": self.settings.riot_platform,
            "priority_pool": list(PRIORITY_POOL),
            "stored_matches": self.db.count_matches(),
        }

    def _get(self, client: httpx.Client, url: str) -> dict[str, Any] | list[Any]:
        if not self.enabled:
            raise RuntimeError("RIOT_API_KEY is not configured; collector disabled.")
        headers = {
            "X-Riot-Token": self.settings.riot_api_key,
            "User-Agent": "lol-coach-sync/1.0",
        }
        for attempt in range(3):
            self.limiter.wait_slot()
            resp = client.get(url, headers=headers, timeout=20.0)
            if resp.status_code == 429:
                retry_after = float(resp.headers.get("Retry-After", "2"))
                logger.warning("Riot API rate-limited (429); backing off %.1fs", retry_after)
                time.sleep(min(retry_after, 30.0))
                continue
            resp.raise_for_status()
            return resp.json()
        raise RuntimeError("Exceeded retry limit due to Riot API rate limiting (429).")

    def collect_for_puuid(
        self,
        puuid: str,
        count: int = 10,
        tier: str = "HIGH_ELO",
        http_client: httpx.Client | None = None,
    ) -> dict[str, Any]:
        """Collect recent ranked Match-V5 matches for a PUUID, prioritizing our 4-champ pool."""
        if not self.enabled:
            return {"status": "skipped", "reason": "RIOT_API_KEY not set", "ingested": 0}

        owns_client = http_client is None
        client = http_client or httpx.Client()
        ingested = 0
        prioritized = 0
        region = self.settings.riot_region
        try:
            ids_url = (
                f"https://{region}.api.riotgames.com/lol/match/v5/matches/by-puuid/"
                f"{puuid}/ids?queue=420&start=0&count={max(1, min(count, 20))}"
            )
            match_ids = self._get(client, ids_url)
            if not isinstance(match_ids, list):
                return {"status": "error", "reason": "unexpected match id payload", "ingested": 0}

            for mid in match_ids:
                match_url = f"https://{region}.api.riotgames.com/lol/match/v5/matches/{mid}"
                match = self._get(client, match_url)
                if not isinstance(match, dict):
                    continue
                info = match.get("info", {})
                participants = info.get("participants", [])
                target = next((p for p in participants if p.get("puuid") == puuid), None)
                if not target:
                    continue

                champ = str(target.get("championName", ""))
                is_priority = champ in PRIORITY_POOL or any(
                    p.get("championName") in PRIORITY_POOL for p in participants
                )
                if is_priority:
                    prioritized += 1

                summary = {
                    "kills": target.get("kills", 0),
                    "deaths": target.get("deaths", 0),
                    "assists": target.get("assists", 0),
                    "cs": target.get("totalMinionsKilled", 0) + target.get("neutralMinionsKilled", 0),
                    "damage_to_champions": target.get("totalDamageDealtToChampions", 0),
                    "items": [target.get(f"item{i}", 0) for i in range(6)],
                    "priority_pool_match": is_priority,
                    "allies": [
                        p.get("championName")
                        for p in participants
                        if p.get("teamId") == target.get("teamId")
                    ],
                    "enemies": [
                        p.get("championName")
                        for p in participants
                        if p.get("teamId") != target.get("teamId")
                    ],
                }
                self.db.upsert_match(
                    {
                        "match_id": str(mid),
                        "patch_version": info.get("gameVersion"),
                        "queue_id": info.get("queueId"),
                        "region": self.settings.riot_platform,
                        "champion": champ,
                        "position": target.get("teamPosition"),
                        "win": bool(target.get("win")),
                        "game_duration": info.get("gameDuration"),
                        "tier": tier,
                        "source": "match-v5",
                        "summary": summary,
                    }
                )
                ingested += 1
            return {
                "status": "ok",
                "ingested": ingested,
                "prioritized": prioritized,
            }
        finally:
            if owns_client:
                client.close()

    def fetch_player_matches(
        self,
        game_name: str,
        tag_line: str,
        count: int = 5,
        queue: int | None = None,
        http_client: httpx.Client | None = None,
    ) -> dict[str, Any]:
        """Resolve Riot ID -> PUUID and return recent Match-V5 match IDs."""
        if not self.enabled:
            raise RuntimeError("RIOT_API_KEY is not configured; collector disabled.")

        owns_client = http_client is None
        client = http_client or httpx.Client()
        region = self.settings.riot_region
        clamped_count = max(1, min(count, 20))
        try:
            acct_url = (
                f"https://{region}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/"
                f"{quote(game_name, safe='')}/{quote(tag_line, safe='')}"
            )
            account = self._get(client, acct_url)
            if not isinstance(account, dict) or not account.get("puuid"):
                raise RuntimeError("Account lookup returned no puuid.")
            puuid = str(account["puuid"])

            ids_url = (
                f"https://{region}.api.riotgames.com/lol/match/v5/matches/by-puuid/"
                f"{puuid}/ids?start=0&count={clamped_count}"
            )
            if queue is not None:
                ids_url += f"&queue={queue}"
            match_ids = self._get(client, ids_url)
            return {
                "riot_id": f"{game_name}#{tag_line}",
                "puuid": puuid,
                "match_ids": [str(m) for m in (match_ids if isinstance(match_ids, list) else [])],
            }
        finally:
            if owns_client:
                client.close()

    def fetch_match_bundle(
        self,
        match_id: str,
        http_client: httpx.Client | None = None,
    ) -> dict[str, Any]:
        """Fetch raw Match-V5 match JSON and timeline JSON for a match ID."""
        if not self.enabled:
            raise RuntimeError("RIOT_API_KEY is not configured; collector disabled.")

        owns_client = http_client is None
        client = http_client or httpx.Client()
        region = self.settings.riot_region
        try:
            match_url = f"https://{region}.api.riotgames.com/lol/match/v5/matches/{match_id}"
            timeline_url = f"{match_url}/timeline"
            match_data = self._get(client, match_url)
            timeline_data = self._get(client, timeline_url)
            return {
                "match_id": match_id,
                "match": match_data,
                "timeline": timeline_data,
            }
        finally:
            if owns_client:
                client.close()
