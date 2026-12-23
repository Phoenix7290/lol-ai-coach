"""Timeline analyzers for Post-Game Dossier v2.

Extracts from Match-V5 Timeline:
- Exact damage-received breakdown per death (`victimDamageReceived`)
- Ward/vision proximity heuristic at death (`WARD_PLACED` + player frame positions)
- Pre-objective death flags (death <=90s before objective kill/spawn window OR <=75s before enemy objective)
- Recall economy (purchase bursts, gold spent per recall, avg interval, gold unspent before death)
"""

from __future__ import annotations

import math
from typing import Any

# Approximate ward active lifetimes in ms
WARD_LIFETIME_MS = {
    "YELLOW_TRINKET": 90_000,
    "SIGHT_WARD": 150_000,
    "CONTROL_WARD": 300_000,
    "BLUE_TRINKET": 300_000,
}

CONSUMABLE_AND_TRINKET_IDS = {2003, 2031, 2055, 3340, 3363, 3364}


def classify_map_zone(x: int, y: int) -> str:
    """Rough Summoner's Rift coordinate classifier (0..15000)."""
    if x < 4000 and y < 4000:
        return "Base Aliada/Blue"
    if x > 11000 and y > 11000:
        return "Base Vermelha/Red"
    if abs(x - y) < 2200:
        if 5500 <= x <= 9500:
            return "Mid Lane"
        if x < 5500:
            return "Mid (Lado Blue)"
        return "Mid (Lado Red)"
    if x < 4500 and y > 6000:
        return "Top Lane / Rio Top"
    if y < 4500 and x > 6000:
        return "Bot Lane / Rio Bot"
    if x + y < 14500:
        return "Jungle Lado Blue"
    return "Jungle Lado Red"


def _dist(p1: tuple[int, int], p2: tuple[int, int]) -> float:
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def _player_pos_at(frames: list[dict[str, Any]], pid: int, ts_ms: int) -> tuple[int, int] | None:
    if not frames:
        return None
    idx = max(0, min(len(frames) - 1, int(round(ts_ms / 60_000))))
    pf = frames[idx].get("participantFrames", {}).get(str(pid), {})
    pos = pf.get("position")
    if pos and "x" in pos and "y" in pos:
        return int(pos["x"]), int(pos["y"])
    return None


def _extract_damage_breakdown(ev: dict[str, Any]) -> dict[str, Any]:
    phys = 0
    magic = 0
    true = 0
    by_source: dict[str, int] = {}
    top_spells: dict[str, int] = {}

    for hit in ev.get("victimDamageReceived", []) or []:
        p = int(hit.get("physicalDamage", 0) or 0)
        m = int(hit.get("magicDamage", 0) or 0)
        t = int(hit.get("trueDamage", 0) or 0)
        total_hit = p + m + t
        phys += p
        magic += m
        true += t

        src = str(hit.get("name") or "Unknown")
        by_source[src] = by_source.get(src, 0) + total_hit

        spell = str(hit.get("spellName") or "")
        if spell:
            label = f"{src}:{spell}"
            top_spells[label] = top_spells.get(label, 0) + total_hit

    total = max(1, phys + magic + true)
    has_data = (phys + magic + true) > 0
    top_sources = sorted(by_source.items(), key=lambda x: x[1], reverse=True)[:3]
    top_spell_list = sorted(top_spells.items(), key=lambda x: x[1], reverse=True)[:4]

    return {
        "has_breakdown": has_data,
        "physical": phys,
        "magic": magic,
        "true": true,
        "total": phys + magic + true,
        "physical_pct": round(100 * phys / total, 1) if has_data else 0.0,
        "magic_pct": round(100 * magic / total, 1) if has_data else 0.0,
        "true_pct": round(100 * true / total, 1) if has_data else 0.0,
        "top_sources": [{"name": k, "damage": v} for k, v in top_sources],
        "top_spells": [{"spell": k, "damage": v} for k, v in top_spell_list],
    }


def analyze_deaths_v2(
    match: dict[str, Any],
    timeline: dict[str, Any],
    my_pid: int,
    my_team: int,
) -> tuple[list[dict[str, Any]], dict[int, int], dict[int, int]]:
    """Analyze every death of `my_pid` with damage breakdown, vision proximity, and pre-objective flags."""
    participants = match["info"]["participants"]
    by_pid = {p["participantId"]: p for p in participants}
    ally_pids = {p["participantId"] for p in participants if p["teamId"] == my_team}
    frames = timeline["info"]["frames"]

    objectives: list[dict[str, Any]] = []
    team_wards: list[dict[str, Any]] = []
    raw_deaths: list[dict[str, Any]] = []
    killed_me: dict[int, int] = {}
    assisted_me: dict[int, int] = {}

    for frame in frames:
        for ev in frame.get("events", []):
            etype = ev.get("type")
            ts_ms = int(ev.get("timestamp", 0))

            if etype == "WARD_PLACED":
                creator_id = int(ev.get("creatorId", 0) or 0)
                if creator_id in ally_pids:
                    wtype = str(ev.get("wardType", "YELLOW_TRINKET"))
                    pos = _player_pos_at(frames, creator_id, ts_ms)
                    team_wards.append(
                        {
                            "ts_ms": ts_ms,
                            "expires_ms": ts_ms + WARD_LIFETIME_MS.get(wtype, 90_000),
                            "creator_id": creator_id,
                            "is_player": creator_id == my_pid,
                            "ward_type": wtype,
                            "pos": pos,
                        }
                    )

            elif etype in ("ELITE_MONSTER_KILL", "BUILDING_KILL"):
                objectives.append(
                    {
                        "ts_ms": ts_ms,
                        "min": round(ts_ms / 60_000.0, 1),
                        "type": etype,
                        "sub": ev.get("monsterType") or ev.get("buildingType") or "",
                        "team": ev.get("killerTeamId") or ev.get("teamId"),
                    }
                )

            elif etype == "CHAMPION_KILL" and ev.get("victimId") == my_pid:
                killer_id = int(ev.get("killerId", 0) or 0)
                if killer_id in by_pid:
                    killed_me[killer_id] = killed_me.get(killer_id, 0) + 1
                killer = by_pid.get(killer_id, {}).get("championName", "Execução/Torre")
                assists: list[str] = []
                for aid in ev.get("assistingParticipantIds", []):
                    if aid in by_pid:
                        assisted_me[aid] = assisted_me.get(aid, 0) + 1
                        assists.append(by_pid[aid]["championName"])

                pos = ev.get("position", {})
                death_xy = (int(pos.get("x", 0)), int(pos.get("y", 0)))
                zone = classify_map_zone(death_xy[0], death_xy[1])
                raw_deaths.append(
                    {
                        "ts_ms": ts_ms,
                        "min": round(ts_ms / 60_000.0, 1),
                        "x": death_xy[0],
                        "y": death_xy[1],
                        "zone": zone,
                        "killer": killer,
                        "assists": assists,
                        "damage_breakdown": _extract_damage_breakdown(ev),
                    }
                )

    # Enrich deaths with vision proximity, pre-objective flags, post-death objectives, chain flag
    enriched: list[dict[str, Any]] = []
    for idx, d in enumerate(raw_deaths):
        ts = d["ts_ms"]
        d_xy = (d["x"], d["y"])

        # Active team wards near death location (radius <= 2500 units)
        nearby_wards = 0
        player_ward_nearby = False
        for w in team_wards:
            if w["ts_ms"] <= ts <= w["expires_ms"] and w["pos"] is not None:
                if _dist(w["pos"], d_xy) <= 2500.0:
                    nearby_wards += 1
                    if w["is_player"]:
                        player_ward_nearby = True

        # Enemy objectives taken within 75s after death
        post_objs = [
            f"{o['sub']}@{o['min']}m"
            for o in objectives
            if 0 <= (o["ts_ms"] - ts) <= 75_000
        ]

        # Pre-objective death flag: died within 90s before an elite monster objective event
        pre_objective_events = [
            f"{o['sub']}@{o['min']}m"
            for o in objectives
            if o["type"] == "ELITE_MONSTER_KILL" and 0 <= (o["ts_ms"] - ts) <= 90_000
        ]
        # Also flag deaths around standard river dragon/baron spawn windows when in river/jungle
        is_pre_objective = bool(pre_objective_events) or (
            ("Rio" in d["zone"] or "Jungle" in d["zone"])
            and any(abs(d["min"] - w) <= 1.2 for w in (5.0, 10.5, 16.0, 20.0, 25.0))
        )

        # Unspent gold right before death (nearest frame <= death)
        frame_idx = max(0, min(len(frames) - 1, int(ts // 60_000)))
        pf = frames[frame_idx].get("participantFrames", {}).get(str(my_pid), {})
        current_gold = int(pf.get("currentGold", 0) or 0)

        chain_death = idx > 0 and (ts - raw_deaths[idx - 1]["ts_ms"]) <= 240_000

        enriched.append(
            {
                **d,
                "nearby_ally_wards": nearby_wards,
                "player_ward_nearby": player_ward_nearby,
                "unscreened_blind_death": nearby_wards == 0 and ("Base" not in d["zone"]),
                "pre_objective_flag": is_pre_objective,
                "pre_objective_events": pre_objective_events,
                "post_death_objectives": post_objs,
                "chain_death": chain_death,
                "approx_unspent_gold": current_gold,
            }
        )

    return enriched, killed_me, assisted_me


def analyze_recall_economy(
    timeline: dict[str, Any],
    my_pid: int,
    items_map: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    """Infer recall/shop visits from ITEM_PURCHASED clusters and compute economy metrics."""
    frames = timeline["info"]["frames"]
    purchases: list[dict[str, Any]] = []

    for frame in frames:
        for ev in frame.get("events", []):
            if ev.get("type") == "ITEM_PURCHASED" and ev.get("participantId") == my_pid:
                iid = int(ev.get("itemId", 0) or 0)
                if iid in CONSUMABLE_AND_TRINKET_IDS:
                    continue
                meta = items_map.get(iid, {})
                purchases.append(
                    {
                        "ts_ms": int(ev.get("timestamp", 0)),
                        "min": round(int(ev.get("timestamp", 0)) / 60_000.0, 1),
                        "item_id": iid,
                        "name": meta.get("name", f"Item {iid}"),
                        "gold": int(meta.get("gold", 0) or 0),
                        "is_completed": bool(meta.get("is_completed", False)),
                    }
                )

    # Group purchases within 20s as a single base/recall shop visit
    recalls: list[dict[str, Any]] = []
    for p in purchases:
        if recalls and (p["ts_ms"] - recalls[-1]["last_ts_ms"]) <= 20_000:
            recalls[-1]["items"].append(p["name"])
            recalls[-1]["approx_gold_value"] += p["gold"]
            recalls[-1]["last_ts_ms"] = p["ts_ms"]
        else:
            recalls.append(
                {
                    "min": p["min"],
                    "first_ts_ms": p["ts_ms"],
                    "last_ts_ms": p["ts_ms"],
                    "items": [p["name"]],
                    "approx_gold_value": p["gold"],
                }
            )

    gaps_min = [
        round((recalls[i]["first_ts_ms"] - recalls[i - 1]["first_ts_ms"]) / 60_000.0, 1)
        for i in range(1, len(recalls))
    ]
    avg_gap = round(sum(gaps_min) / len(gaps_min), 1) if gaps_min else 0.0
    max_gap = max(gaps_min) if gaps_min else 0.0

    # Peak unspent gold from participant frames
    peak_unspent = 0
    peak_unspent_min = 0
    for idx, frame in enumerate(frames):
        pf = frame.get("participantFrames", {}).get(str(my_pid), {})
        cg = int(pf.get("currentGold", 0) or 0)
        if cg > peak_unspent:
            peak_unspent = cg
            peak_unspent_min = idx

    return {
        "total_recalls_detected": len(recalls),
        "avg_gap_between_recalls_min": avg_gap,
        "max_gap_between_recalls_min": max_gap,
        "peak_unspent_gold": peak_unspent,
        "peak_unspent_min": peak_unspent_min,
        "recalls": [
            {"min": r["min"], "items": r["items"], "approx_gold_value": r["approx_gold_value"]}
            for r in recalls
        ],
        "purchases": purchases,
    }
