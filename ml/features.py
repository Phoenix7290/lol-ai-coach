"""Contract-driven tabular feature extraction for Match-V5 & Timeline JSONs.

Strictly Riot ToS / Vanguard compliant:
- Uses only observable Match-V5 & Match-V5 Timeline telemetry.
- Zero Riot API keys, zero hidden live info, zero fog-of-war features.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

CONTRACT_PATH = Path(__file__).resolve().parent / "contract.json"


def load_contract(path: Path | str = CONTRACT_PATH) -> Dict[str, Any]:
    """Load ml/contract.json and validate core invariants."""
    with Path(path).open("r", encoding="utf-8") as f:
        contract = json.load(f)
    if "models" not in contract or "winprob" not in contract["models"] or "build_ranker" not in contract["models"]:
        raise ValueError("Invalid contract.json: missing models.winprob or models.build_ranker")
    return contract


CONTRACT = load_contract()
CHAMPION_POOL: Dict[str, int] = dict(CONTRACT["champion_pool"])
WINPROB_FEATURES: List[str] = [f["name"] for f in CONTRACT["models"]["winprob"]["features"]]
BUILD_RANKER_FEATURES: List[str] = [f["name"] for f in CONTRACT["models"]["build_ranker"]["features"]]
BLUNDER_THRESHOLDS: Dict[str, float] = dict(CONTRACT["models"]["winprob"]["blunder_thresholds"])

# Compact curated enemy threat tags for offline build-ranker training when
# services/sync is not running locally. Covers common threats + champion pool.
KNOWN_ITEM_META: Dict[int, Tuple[int, Tuple[str, ...]]] = {
    # (gold_cost, tags)
    3033: (3000, ("grievous_wounds", "armor_pen", "anti_hp_tank", "crit")),  # Mortal Reminder
    3036: (3000, ("armor_pen", "anti_hp_tank", "crit")),                     # Lord Dominik's Regards
    3153: (3200, ("anti_hp_tank", "on_hit", "lifesteal")),                   # Blade of the Ruined King
    3139: (3200, ("qss", "mr", "lifesteal")),                                # Mercurial Scimitar
    3156: (3100, ("anti_ap", "lifeline", "mr")),                             # Maw of Malmortius
    3026: (3200, ("anti_dive", "armor", "revive")),                          # Guardian Angel
    3091: (2800, ("anti_ap", "on_hit", "mr")),                               # Wit's End
    3065: (2700, ("anti_ap", "hp", "heal_amp")),                             # Spirit Visage
    3075: (2450, ("grievous_wounds", "anti_aa", "armor")),                   # Thornmail
    3110: (2500, ("anti_aa", "armor")),                                      # Frozen Heart
    3143: (2700, ("anti_aa", "anti_crit", "armor")),                         # Randuin's Omen
    3161: (3100, ("bruiser", "hp", "ability_haste")),                        # Spear of Shojin
    3078: (3333, ("spellblade", "bruiser", "core")),                         # Trinity Force
    3071: (3000, ("armor_pen", "anti_hp_tank", "hp")),                       # Black Cleaver
    3074: (3300, ("waveclear", "lifesteal", "core")),                        # Ravenous Hydra
    6692: (2900, ("lethality", "shield", "dueling")),                        # Eclipse
    6676: (3000, ("crit", "lethality", "core")),                             # The Collector
    3031: (3400, ("crit", "core", "burst")),                                 # Infinity Edge
    3095: (3200, ("crit", "energized", "core")),                             # Stormrazor
    3124: (3000, ("on_hit", "anti_hp_tank", "core")),                        # Guinsoo's Rageblade
    6672: (3100, ("on_hit", "core", "attack_speed")),                        # Kraken Slayer
    3157: (3250, ("anti_dive", "armor", "ap")),                              # Zhonya's Hourglass
    3115: (3000, ("ap", "on_hit", "attack_speed")),                          # Nashor's Tooth
    6695: (2500, ("anti_shield", "lethality")),                              # Serpent's Fang
    6609: (3100, ("grievous_wounds", "bruiser", "hp")),                      # Chempunk Chainsword
    6610: (3100, ("bruiser", "heal", "hp")),                                 # Sundered Sky
    3053: (3200, ("anti_dive", "tenacity", "hp")),                           # Sterak's Gage
    # Season 16 / expanded roster
    6697: (2800, ("lethality", "core", "snowball")),                         # Hubris
    3814: (3000, ("lethality", "anti_dive", "spellshield")),                 # Edge of Night
    3072: (3400, ("crit", "lifesteal", "core")),                             # Bloodthirster
    6694: (3000, ("armor_pen", "anti_hp_tank", "lethality")),                # Serylda's Grudge
    3142: (2800, ("lethality", "mobility", "core")),                         # Youmuu's Ghostblade
    6701: (2700, ("lethality", "burst")),                                    # Opportunity
    3508: (3150, ("crit", "core", "spellblade")),                            # Essence Reaver
    3094: (2650, ("crit", "range", "attack_speed")),                         # Rapid Firecannon
    3046: (2650, ("crit", "attack_speed", "mobility")),                      # Phantom Dancer
    3085: (2650, ("crit", "attack_speed", "on_hit")),                        # Runaan's Hurricane
    3302: (3000, ("on_hit", "armor_pen", "anti_hp_tank", "anti_ap")),        # Terminus
    6673: (3000, ("crit", "lifeline", "anti_dive")),                         # Immortal Shieldbow
    6675: (2650, ("crit", "attack_speed", "ability_haste")),                 # Navori Flickerblade
    6333: (3300, ("bruiser", "anti_dive", "armor")),                         # Death's Dance
    6665: (3200, ("tank", "armor", "mr", "anti_ap")),                        # Jak'Sho, The Protean
    3748: (3300, ("bruiser", "hp", "waveclear")),                            # Titanic Hydra
    3084: (3000, ("tank", "hp")),                                            # Heartsteel
    3181: (3000, ("bruiser", "hp", "sidelane")),                             # Hullbreaker
    3032: (2900, ("crit", "core", "attack_speed")),                          # Yun Tal Wildarrows
    2510: (3100, ("ap", "spellblade", "hp")),                                # Dawn and Dusk
    3146: (3000, ("ap", "ad", "lifesteal")),                                 # Hextech Gunblade
}

KNOWN_CHAMP_THREATS: Dict[str, Tuple[Tuple[float, float, float], Tuple[str, ...]]] = {
    # champ -> ((ad_share, ap_share, true_share), threat_tags)
    "Aatrox": ((0.90, 0.05, 0.05), ("heavy_heal", "hp_tank")),
    "DrMundo": ((0.55, 0.40, 0.05), ("heavy_heal", "hp_tank")),
    "Soraka": ((0.10, 0.90, 0.00), ("heavy_heal",)),
    "Vladimir": ((0.05, 0.95, 0.00), ("heavy_heal",)),
    "Sylas": ((0.10, 0.90, 0.00), ("heavy_heal",)),
    "Warwick": ((0.55, 0.45, 0.00), ("heavy_heal",)),
    "Briar": ((0.90, 0.05, 0.05), ("heavy_heal", "global_dive")),
    "Lulu": ((0.15, 0.85, 0.00), ("heavy_shield",)),
    "Janna": ((0.15, 0.85, 0.00), ("heavy_shield",)),
    "Karma": ((0.15, 0.85, 0.00), ("heavy_shield",)),
    "Sett": ((0.65, 0.00, 0.35), ("heavy_shield", "hp_tank")),
    "Malzahar": ((0.05, 0.95, 0.00), ("point_click_cc_suppress",)),
    "Skarner": ((0.65, 0.35, 0.00), ("point_click_cc_suppress", "hp_tank")),
    "Vi": ((0.90, 0.05, 0.05), ("point_click_cc_suppress", "global_dive")),
    "Lissandra": ((0.05, 0.95, 0.00), ("point_click_cc_suppress",)),
    "Nautilus": ((0.20, 0.80, 0.00), ("point_click_cc_suppress", "hp_tank")),
    "Nocturne": ((0.95, 0.05, 0.00), ("global_dive",)),
    "Shen": ((0.35, 0.65, 0.00), ("global_dive", "anti_autoattack", "hp_tank")),
    "Karthus": ((0.05, 0.95, 0.00), ("global_dive",)),
    "Jax": ((0.60, 0.35, 0.05), ("anti_autoattack",)),
    "Rammus": ((0.40, 0.60, 0.00), ("anti_autoattack", "hp_tank")),
    "Malphite": ((0.20, 0.80, 0.00), ("anti_autoattack", "hp_tank")),
    "Teemo": ((0.15, 0.85, 0.00), ("anti_autoattack",)),
    "Nil": ((0.95, 0.05, 0.00), ("anti_autoattack",)),
    "ChoGath": ((0.20, 0.60, 0.20), ("hp_tank",)),
    "Sion": ((0.70, 0.25, 0.05), ("hp_tank",)),
    "Ornn": ((0.30, 0.70, 0.00), ("hp_tank",)),
    "TahmKench": ((0.25, 0.75, 0.00), ("hp_tank", "heavy_shield")),
    "Zac": ((0.15, 0.85, 0.00), ("hp_tank", "heavy_heal")),
    "Vayne": ((0.65, 0.00, 0.35), ()),
    "Fiora": ((0.65, 0.00, 0.35), ("heavy_heal",)),
    "Camille": ((0.65, 0.00, 0.35), ("global_dive",)),
    "Darius": ((0.80, 0.00, 0.20), ("heavy_heal",)),
    "MissFortune": ((0.88, 0.12, 0.00), ()),
    "Kaisa": ((0.55, 0.40, 0.05), ()),
    "Trundle": ((0.82, 0.18, 0.00), ("heavy_heal",)),
}


CHAMPION_THREATS_PATH = Path(__file__).resolve().parent / "champion_threats.json"


def _load_champion_threats() -> Dict[str, Dict[str, Any]]:
    threats: Dict[str, Dict[str, Any]] = {}
    if CHAMPION_THREATS_PATH.exists():
        with CHAMPION_THREATS_PATH.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            for cid, entry in raw.items():
                if not isinstance(entry, dict):
                    continue
                threats[str(cid)] = {
                    "ad_share": float(entry.get("ad_share", 0.5)),
                    "ap_share": float(entry.get("ap_share", 0.45)),
                    "true_share": float(entry.get("true_share", 0.05)),
                    "tags": list(entry.get("tags", [])),
                    "archetype": str(entry.get("archetype", "specialist")),
                }
    for cid, ((ad, ap, tr), tags) in KNOWN_CHAMP_THREATS.items():
        if cid not in threats:
            threats[cid] = {
                "ad_share": float(ad),
                "ap_share": float(ap),
                "true_share": float(tr),
                "tags": list(tags),
                "archetype": "specialist",
            }
    return threats


CHAMPION_THREATS: Dict[str, Dict[str, Any]] = _load_champion_threats()


def compute_tag_match_score(item_tags: Sequence[str], enemy_threat_rates: Dict[str, float]) -> float:
    """Deterministic counter-tag synergy score in [0.0, 1.0].

    Matches the exact formula intended for Rust desktop/src-tauri scoring.
    """
    score = 0.35
    tag_set = set(item_tags)
    if "core" in tag_set:
        score += 0.18
    if "grievous_wounds" in tag_set and enemy_threat_rates.get("heavy_heal", 0.0) > 0.0:
        score += 0.30 * min(1.0, enemy_threat_rates["heavy_heal"] * 2.5)
    if "anti_shield" in tag_set and enemy_threat_rates.get("heavy_shield", 0.0) > 0.0:
        score += 0.28 * min(1.0, enemy_threat_rates["heavy_shield"] * 2.5)
    if "qss" in tag_set and enemy_threat_rates.get("point_click_cc_suppress", 0.0) > 0.0:
        score += 0.30 * min(1.0, enemy_threat_rates["point_click_cc_suppress"] * 2.5)
    if ("anti_hp_tank" in tag_set or "armor_pen" in tag_set) and enemy_threat_rates.get("hp_tank", 0.0) > 0.0:
        score += 0.26 * min(1.0, enemy_threat_rates["hp_tank"] * 2.5)
    dive_threat = max(
        enemy_threat_rates.get("global_dive", 0.0),
        enemy_threat_rates.get("point_click_cc_suppress", 0.0),
    )
    if "anti_dive" in tag_set and dive_threat > 0.0:
        score += 0.24 * min(1.0, dive_threat * 2.5)
    if "anti_aa" in tag_set and enemy_threat_rates.get("ad_share", 0.5) >= 0.55:
        score += 0.20 * min(1.0, enemy_threat_rates.get("ad_share", 0.5))
    ap_share = enemy_threat_rates.get("ap_share", 0.4)
    if "anti_ap" in tag_set and ap_share >= 0.45:
        score += 0.34 * min(1.0, max(0.0, (ap_share - 0.35) / 0.45))
    return float(max(0.0, min(1.0, score)))


@dataclass
class BlunderEvent:
    minute: float
    win_prob_before: float
    win_prob_after: float
    delta: float
    severity: str  # "blunder" | "inaccuracy" | "key_play"


def classify_winprob_deltas(
    curve: Sequence[Tuple[float, float]],
    thresholds: Optional[Dict[str, float]] = None,
) -> List[BlunderEvent]:
    """Classify consecutive (minute, win_prob) steps using contract thresholds."""
    th = thresholds or BLUNDER_THRESHOLDS
    blunder_d = float(th.get("blunder_delta", -0.10))
    inacc_d = float(th.get("inaccuracy_delta", -0.05))
    key_d = float(th.get("key_play_delta", 0.08))

    events: List[BlunderEvent] = []
    for i in range(1, len(curve)):
        _, p_prev = curve[i - 1]
        minute, p_curr = curve[i]
        delta = p_curr - p_prev
        if delta <= blunder_d:
            severity = "blunder"
        elif delta <= inacc_d:
            severity = "inaccuracy"
        elif delta >= key_d:
            severity = "key_play"
        else:
            continue
        events.append(
            BlunderEvent(
                minute=float(minute),
                win_prob_before=float(p_prev),
                win_prob_after=float(p_curr),
                delta=float(delta),
                severity=severity,
            )
        )
    return events


def _team_of_participant(pid: int) -> int:
    return 100 if 1 <= pid <= 5 else (200 if 6 <= pid <= 10 else 0)


def extract_winprob_rows_from_match(
    match_data: Dict[str, Any],
    timeline_data: Dict[str, Any],
    perspective_team: Optional[int] = None,
) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, Any]]]:
    """Extract minute-by-minute winprob feature vectors (shape [T, 16]).

    If perspective_team is None, extracts rows for both team 100 and team 200
    to keep training balanced and symmetric.
    """
    info = match_data.get("info", {})
    participants = info.get("participants", [])
    if not participants:
        return np.zeros((0, len(WINPROB_FEATURES)), dtype=np.float32), np.zeros((0,), dtype=np.int64), []

    team_wins: Dict[int, int] = {100: 0, 200: 0}
    for p in participants:
        tid = int(p.get("teamId", 0))
        if tid in (100, 200):
            team_wins[tid] = 1 if p.get("win") else 0

    teams = [perspective_team] if perspective_team in (100, 200) else [100, 200]
    match_id = match_data.get("metadata", {}).get("matchId", "unknown")

    frames = timeline_data.get("info", {}).get("frames", [])
    if not frames:
        return np.zeros((0, len(WINPROB_FEATURES)), dtype=np.float32), np.zeros((0,), dtype=np.int64), []

    # Cumulative event counters by teamId (100 / 200)
    kills = {100: 0, 200: 0}
    deaths = {100: 0, 200: 0}
    towers_destroyed = {100: 0, 200: 0}
    inhibs_destroyed = {100: 0, 200: 0}
    dragons = {100: 0, 200: 0}
    barons = {100: 0, 200: 0}
    heralds = {100: 0, 200: 0}
    voidgrubs = {100: 0, 200: 0}
    elders = {100: 0, 200: 0}
    soul_holder = 0  # 100, 200, or 0

    X_rows: List[List[float]] = []
    y_rows: List[int] = []
    meta_rows: List[Dict[str, Any]] = []
    respawn_until_ms: Dict[int, int] = {}
    last_level: Dict[int, int] = {int(p.get("participantId", 0)): 1 for p in participants if p.get("participantId")}
    prev_pf_by_pid: Dict[int, Dict[str, Any]] = {}
    inactive_streak: Dict[int, int] = {int(p.get("participantId", 0)): 0 for p in participants if p.get("participantId")}

    for f_idx, frame in enumerate(frames):
        frame_ts = int(frame.get("timestamp", 0) or 0)
        for ev in frame.get("events", []):
            ev_type = ev.get("type")
            if ev_type == "CHAMPION_KILL":
                killer_team = _team_of_participant(int(ev.get("killerId", 0)))
                vid = int(ev.get("victimId", 0))
                victim_team = _team_of_participant(vid)
                if killer_team in (100, 200):
                    kills[killer_team] += 1
                if victim_team in (100, 200):
                    deaths[victim_team] += 1
                if vid:
                    lvl = max(1, int(last_level.get(vid, 1)))
                    ev_ts = int(ev.get("timestamp", frame_ts) or frame_ts)
                    respawn_until_ms[vid] = ev_ts + int((10.0 + 2.5 * lvl) * 1000)
            elif ev_type == "BUILDING_KILL":
                # In Riot Match-V5 Timeline, ev["teamId"] is the team that LOST the building.
                lost_team = int(ev.get("teamId", 0))
                attacker_team = 200 if lost_team == 100 else (100 if lost_team == 200 else 0)
                b_type = ev.get("buildingType")
                if attacker_team in (100, 200):
                    if b_type == "TOWER_BUILDING":
                        towers_destroyed[attacker_team] += 1
                    elif b_type == "INHIBITOR_BUILDING":
                        inhibs_destroyed[attacker_team] += 1
            elif ev_type == "ELITE_MONSTER_KILL":
                k_team = int(ev.get("killerTeamId", 0))
                if k_team not in (100, 200):
                    k_team = _team_of_participant(int(ev.get("killerId", 0)))
                m_type = ev.get("monsterType")
                m_sub = ev.get("monsterSubType", "")
                if k_team in (100, 200):
                    if m_type == "DRAGON":
                        if m_sub == "ELDER_DRAGON":
                            elders[k_team] += 1
                        else:
                            dragons[k_team] += 1
                    elif m_type == "BARON_NASHOR":
                        barons[k_team] += 1
                    elif m_type == "RIFTHERALD":
                        heralds[k_team] += 1
                    elif m_type == "HORDE":
                        voidgrubs[k_team] += 1
            elif ev_type == "DRAGON_SOUL_GIVEN":
                t_id = int(ev.get("teamId", 0))
                if t_id in (100, 200):
                    soul_holder = t_id

        pframes = frame.get("participantFrames", {})
        if not pframes:
            continue

        gold = {100: 0.0, 200: 0.0}
        xp = {100: 0.0, 200: 0.0}
        cs = {100: 0.0, 200: 0.0}
        lvl_sum = {100: 0.0, 200: 0.0}
        cnt = {100: 0, 200: 0}

        alive_active = {100: 0, 200: 0}
        for pid_str, pf in pframes.items():
            try:
                pid = int(pid_str)
            except ValueError:
                continue
            tid = _team_of_participant(pid)
            if tid not in (100, 200):
                continue
            gold[tid] += float(pf.get("totalGold", 0.0))
            xp[tid] += float(pf.get("xp", 0.0))
            cs[tid] += float(pf.get("minionsKilled", 0.0)) + float(pf.get("jungleMinionsKilled", 0.0))
            lvl = int(pf.get("level", 1) or 1)
            lvl_sum[tid] += float(lvl)
            last_level[pid] = lvl
            cnt[tid] += 1

            # Track AFK streak (minute 2+ with position present, zero XP/CS/dmg gain in fountain or <=150u)
            if f_idx >= 2 and pid in prev_pf_by_pid:
                curr_pos = pf.get("position")
                prev_pf = prev_pf_by_pid[pid]
                prev_pos = prev_pf.get("position")
                if curr_pos and "x" in curr_pos and "y" in curr_pos:
                    cx, cy = int(curr_pos["x"]), int(curr_pos["y"])
                    in_fountain = (tid == 100 and cx <= 2200 and cy <= 2200) or (
                        tid == 200 and cx >= 12800 and cy >= 12800
                    )
                    moved = (
                        math.hypot(cx - int(prev_pos["x"]), cy - int(prev_pos["y"]))
                        if (prev_pos and "x" in prev_pos and "y" in prev_pos)
                        else 9999.0
                    )
                    xp_d = int(pf.get("xp", 0) or 0) - int(prev_pf.get("xp", 0) or 0)
                    cs_d = (int(pf.get("minionsKilled", 0) or 0) + int(pf.get("jungleMinionsKilled", 0) or 0)) - (
                        int(prev_pf.get("minionsKilled", 0) or 0) + int(prev_pf.get("jungleMinionsKilled", 0) or 0)
                    )
                    dmg_d = int((pf.get("damageStats") or {}).get("totalDamageDoneToChampions", 0) or 0) - int(
                        (prev_pf.get("damageStats") or {}).get("totalDamageDoneToChampions", 0) or 0
                    )
                    if xp_d == 0 and cs_d == 0 and dmg_d == 0 and (in_fountain or moved <= 150.0):
                        inactive_streak[pid] = inactive_streak.get(pid, 0) + 1
                    else:
                        inactive_streak[pid] = 0
                else:
                    inactive_streak[pid] = 0
            prev_pf_by_pid[pid] = pf

            is_alive = frame_ts >= respawn_until_ms.get(pid, -1)
            is_not_afk = inactive_streak.get(pid, 0) < 4
            if is_alive and is_not_afk:
                alive_active[tid] += 1

        game_minute = float(frame_ts) / 60000.0
        for ally in teams:
            enemy = 200 if ally == 100 else 100
            ally_avg_lvl = lvl_sum[ally] / max(1, cnt[ally])
            enemy_avg_lvl = lvl_sum[enemy] / max(1, cnt[enemy])
            soul_val = 1.0 if soul_holder == ally else (-1.0 if soul_holder == enemy else 0.0)
            alive_diff = float(max(-5, min(5, alive_active[ally] - alive_active[enemy])))
            row = [
                game_minute,
                gold[ally] - gold[enemy],
                xp[ally] - xp[enemy],
                cs[ally] - cs[enemy],
                float(kills[ally] - kills[enemy]),
                float(deaths[ally] - deaths[enemy]),
                float(towers_destroyed[ally] - towers_destroyed[enemy]),
                float(inhibs_destroyed[ally] - inhibs_destroyed[enemy]),
                float(dragons[ally] - dragons[enemy]),
                float(barons[ally] - barons[enemy]),
                float(heralds[ally] - heralds[enemy]),
                float(voidgrubs[ally] - voidgrubs[enemy]),
                float(elders[ally] - elders[enemy]),
                soul_val,
                ally_avg_lvl - enemy_avg_lvl,
                alive_diff,
            ]
            X_rows.append(row)
            y_rows.append(int(team_wins[ally]))
            meta_rows.append({"match_id": match_id, "team_id": ally, "minute": round(game_minute, 2)})

    return (
        np.asarray(X_rows, dtype=np.float32),
        np.asarray(y_rows, dtype=np.int64),
        meta_rows,
    )


def _summarize_enemy_profile(enemy_champions: Sequence[str]) -> Dict[str, float]:
    if not enemy_champions:
        return {
            "ad_share": 0.5,
            "ap_share": 0.4,
            "true_share": 0.1,
            "heavy_heal": 0.0,
            "heavy_shield": 0.0,
            "point_click_cc_suppress": 0.0,
            "hp_tank": 0.0,
            "anti_autoattack": 0.0,
            "global_dive": 0.0,
        }
    n = float(len(enemy_champions))
    ad = ap = tr = 0.0
    tags = {
        "heavy_heal": 0.0,
        "heavy_shield": 0.0,
        "point_click_cc_suppress": 0.0,
        "hp_tank": 0.0,
        "anti_autoattack": 0.0,
        "global_dive": 0.0,
    }
    for champ in enemy_champions:
        entry = CHAMPION_THREATS.get(champ)
        if entry is not None:
            c_ad = float(entry["ad_share"])
            c_ap = float(entry["ap_share"])
            c_tr = float(entry["true_share"])
            c_tags = entry["tags"]
        else:
            (c_ad, c_ap, c_tr), c_tags = KNOWN_CHAMP_THREATS.get(champ, ((0.50, 0.45, 0.05), ()))
        ad += c_ad
        ap += c_ap
        tr += c_tr
        for t in c_tags:
            if t in tags:
                tags[t] += 1.0
    total = max(1e-6, ad + ap + tr)
    return {
        "ad_share": ad / total,
        "ap_share": ap / total,
        "true_share": tr / total,
        **{k: v / n for k, v in tags.items()},
    }


def make_build_ranker_vector(
    champion_name: str,
    game_minute: float,
    team_gold_diff: float,
    enemy_champions: Sequence[str],
    player_deaths: int,
    completed_item_count: int,
    candidate_item_id: int,
    candidate_gold_cost: Optional[int] = None,
    candidate_tags: Optional[Sequence[str]] = None,
) -> np.ndarray:
    """Build exact 18-dim float32 feature vector matching ml/contract.json."""
    if champion_name in CHAMPION_POOL:
        champ_norm = float(CHAMPION_POOL[champion_name]) / 3.0
    else:
        arch = str((CHAMPION_THREATS.get(champion_name) or {}).get("archetype", "specialist")).lower()
        if arch == "marksman":
            champ_norm = -0.25
        elif arch in ("bruiser", "skirmisher"):
            champ_norm = -0.50
        elif arch == "assassin":
            champ_norm = -0.75
        else:
            champ_norm = -1.0
    denom = max(10000.0, game_minute * 1000.0)
    gold_ratio = max(-1.0, min(1.0, team_gold_diff / denom))
    profile = _summarize_enemy_profile(enemy_champions)

    meta_cost, meta_tags = KNOWN_ITEM_META.get(int(candidate_item_id), (3000, ()))
    cost = int(candidate_gold_cost) if candidate_gold_cost is not None else meta_cost
    tags = candidate_tags if candidate_tags is not None else meta_tags
    tag_score = compute_tag_match_score(tags, profile)

    vec = np.asarray(
        [
            champ_norm,
            float(game_minute),
            float(gold_ratio),
            float(profile["ad_share"]),
            float(profile["ap_share"]),
            float(profile["true_share"]),
            float(profile["heavy_heal"]),
            float(profile["heavy_shield"]),
            float(profile["point_click_cc_suppress"]),
            float(profile["hp_tank"]),
            float(profile["anti_autoattack"]),
            float(profile["global_dive"]),
            1.0 if team_gold_diff >= 1500.0 else 0.0,
            min(float(player_deaths) / 10.0, 1.0),
            min(float(completed_item_count) / 5.0, 1.0),
            float(int(candidate_item_id) % 10000) / 10000.0,
            float(cost) / 4000.0,
            float(tag_score),
        ],
        dtype=np.float32,
    )
    return vec


def extract_build_ranker_rows_with_meta(
    match_data: Dict[str, Any],
    timeline_data: Dict[str, Any],
) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, Any]]]:
    """Extract (state, candidate_item) -> target_score rows plus per-row metadata.

    Skips purchases undone via ITEM_UNDO and returns (X, y, metas) where each meta
    contains match_id, champion, archetype, in_pool, and item_id.
    """
    info = match_data.get("info", {})
    participants = info.get("participants", [])
    if not participants:
        return (
            np.zeros((0, len(BUILD_RANKER_FEATURES)), dtype=np.float32),
            np.zeros((0,), dtype=np.float32),
            [],
        )

    match_id = str(match_data.get("metadata", {}).get("matchId", "unknown"))
    pid_map: Dict[int, Dict[str, Any]] = {}
    team_champs: Dict[int, List[str]] = {100: [], 200: []}
    for p in participants:
        pid = int(p.get("participantId", 0))
        tid = int(p.get("teamId", 0))
        cname = str(p.get("championName", ""))
        pid_map[pid] = p
        if tid in (100, 200):
            team_champs[tid].append(cname)

    frames = timeline_data.get("info", {}).get("frames", [])
    X_rows: List[np.ndarray] = []
    y_rows: List[float] = []
    meta_rows: List[Dict[str, Any]] = []

    team_gold = {100: 0.0, 200: 0.0}
    deaths_by_pid: Dict[int, int] = {pid: 0 for pid in pid_map}
    completed_by_pid: Dict[int, int] = {pid: 0 for pid in pid_map}

    for frame in frames:
        pframes = frame.get("participantFrames", {})
        if pframes:
            team_gold = {100: 0.0, 200: 0.0}
            for pid_str, pf in pframes.items():
                try:
                    pid = int(pid_str)
                except ValueError:
                    continue
                tid = _team_of_participant(pid)
                if tid in (100, 200):
                    team_gold[tid] += float(pf.get("totalGold", 0.0))

        for ev in frame.get("events", []):
            ev_type = ev.get("type")
            if ev_type == "CHAMPION_KILL":
                vid = int(ev.get("victimId", 0))
                if vid in deaths_by_pid:
                    deaths_by_pid[vid] += 1
            elif ev_type == "ITEM_UNDO":
                pid = int(ev.get("participantId", 0))
                before_id = int(ev.get("beforeId", 0) or 0)
                if pid in pid_map and before_id:
                    for idx in range(len(meta_rows) - 1, -1, -1):
                        if meta_rows[idx].get("pid") == pid and meta_rows[idx].get("item_id") == before_id:
                            X_rows.pop(idx)
                            y_rows.pop(idx)
                            meta_rows.pop(idx)
                            completed_by_pid[pid] = max(0, completed_by_pid.get(pid, 1) - 1)
                            break
            elif ev_type == "ITEM_PURCHASED":
                pid = int(ev.get("participantId", 0))
                item_id = int(ev.get("itemId", 0))
                if pid not in pid_map or item_id not in KNOWN_ITEM_META:
                    continue
                p = pid_map[pid]
                tid = int(p.get("teamId", 0))
                if tid not in (100, 200):
                    continue
                enemy_tid = 200 if tid == 100 else 100
                minute = float(ev.get("timestamp", 0.0)) / 60000.0
                gold_diff = team_gold[tid] - team_gold[enemy_tid]
                cname = str(p.get("championName", ""))
                vec = make_build_ranker_vector(
                    champion_name=cname,
                    game_minute=minute,
                    team_gold_diff=gold_diff,
                    enemy_champions=team_champs[enemy_tid],
                    player_deaths=deaths_by_pid.get(pid, 0),
                    completed_item_count=completed_by_pid.get(pid, 0),
                    candidate_item_id=item_id,
                )
                completed_by_pid[pid] = completed_by_pid.get(pid, 0) + 1
                win_label = 1.0 if p.get("win") else 0.0
                target = 0.65 * win_label + 0.35 * float(vec[17])
                archetype = str((CHAMPION_THREATS.get(cname) or {}).get("archetype", "specialist"))
                X_rows.append(vec)
                y_rows.append(float(target))
                meta_rows.append(
                    {
                        "match_id": match_id,
                        "pid": pid,
                        "champion": cname,
                        "archetype": archetype,
                        "in_pool": cname in CHAMPION_POOL,
                        "item_id": item_id,
                    }
                )

    if not X_rows:
        return (
            np.zeros((0, len(BUILD_RANKER_FEATURES)), dtype=np.float32),
            np.zeros((0,), dtype=np.float32),
            [],
        )
    return np.stack(X_rows, axis=0).astype(np.float32), np.asarray(y_rows, dtype=np.float32), meta_rows


def extract_build_ranker_rows_from_match(
    match_data: Dict[str, Any],
    timeline_data: Dict[str, Any],
) -> Tuple[np.ndarray, np.ndarray]:
    """Extract (state, candidate_item) -> target_score rows for build_ranker training."""
    X, y, _ = extract_build_ranker_rows_with_meta(match_data, timeline_data)
    return X, y


def load_cached_matches(data_dir: Path | str) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
    """Load paired BR1_*_match.json and BR1_*_timeline.json files."""
    d = Path(data_dir)
    pairs: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    if not d.exists():
        return pairs
    for match_path in sorted(d.glob("BR1_*_match.json")):
        tl_path = match_path.with_name(match_path.name.replace("_match.json", "_timeline.json"))
        if not tl_path.exists():
            continue
        with match_path.open("r", encoding="utf-8") as fm, tl_path.open("r", encoding="utf-8") as ft:
            pairs.append((json.load(fm), json.load(ft)))
    return pairs


def make_synthetic_match_pair() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Generate a clean synthetic Match-V5 + Timeline pair for offline tests."""
    participants = []
    champs_blue = ["Jax", "Trundle", "Ahri", "Kaisa", "Lulu"]
    champs_red = ["Aatrox", "Nocturne", "Malzahar", "MissFortune", "Nautilus"]
    for i, c in enumerate(champs_blue, start=1):
        participants.append({"participantId": i, "teamId": 100, "championName": c, "win": True})
    for i, c in enumerate(champs_red, start=6):
        participants.append({"participantId": i, "teamId": 200, "championName": c, "win": False})

    frames = []
    for m in range(0, 26):
        ts = m * 60000
        pframes = {}
        for pid in range(1, 11):
            is_blue = pid <= 5
            gold = 500 + m * (440 if is_blue else 360)
            xp = m * (480 if is_blue else 410)
            pframes[str(pid)] = {
                "totalGold": gold,
                "xp": xp,
                "minionsKilled": m * (7 if is_blue else 6),
                "jungleMinionsKilled": 0,
                "level": min(18, 1 + m // 2),
            }
        events = []
        if m == 8:
            events.append({"type": "CHAMPION_KILL", "killerId": 4, "victimId": 9, "timestamp": ts})
        if m == 12:
            events.append({"type": "ELITE_MONSTER_KILL", "killerTeamId": 100, "killerId": 2, "monsterType": "DRAGON", "timestamp": ts})
            events.append({"type": "ITEM_PURCHASED", "participantId": 4, "itemId": 3153, "timestamp": ts})
        if m == 16:
            events.append({"type": "BUILDING_KILL", "teamId": 200, "buildingType": "TOWER_BUILDING", "killerId": 1, "timestamp": ts})
            events.append({"type": "ITEM_PURCHASED", "participantId": 1, "itemId": 3078, "timestamp": ts})
        if m == 22:
            events.append({"type": "ELITE_MONSTER_KILL", "killerTeamId": 100, "killerId": 2, "monsterType": "BARON_NASHOR", "timestamp": ts})
            events.append({"type": "ITEM_PURCHASED", "participantId": 4, "itemId": 3139, "timestamp": ts})
        frames.append({"timestamp": ts, "participantFrames": pframes, "events": events})

    match_data = {"metadata": {"matchId": "SYNTH_0001"}, "info": {"gameVersion": "16.21.0", "participants": participants}}
    timeline_data = {"info": {"frameInterval": 60000, "frames": frames}}
    return match_data, timeline_data


def baseline_winprob_score(X: np.ndarray) -> np.ndarray:
    """Deterministic sigmoid baseline aligned with ml/contract.json winprob features.

    Used for offline verification/fallback when winprob.onnx is not yet trained.
    """
    arr = np.asarray(X, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr[None, :]
    z = (
        0.00024 * arr[:, 1]   # gold_diff
        + 0.00010 * arr[:, 2] # xp_diff
        + 0.0040 * arr[:, 3]  # cs_diff
        + 0.060 * arr[:, 4]   # kills_diff
        - 0.055 * arr[:, 5]   # deaths_diff
        + 0.220 * arr[:, 6]   # towers_diff
        + 0.450 * arr[:, 7]   # inhibs_diff
        + 0.250 * arr[:, 8]   # dragons_diff
        + 0.550 * arr[:, 9]   # barons_diff
        + 0.150 * arr[:, 10]  # heralds_diff
        + 0.090 * arr[:, 11]  # voidgrubs_diff
        + 0.850 * arr[:, 12]  # elder_diff
        + 0.700 * arr[:, 13]  # dragon_soul
        + 0.280 * arr[:, 14]  # avg_level_diff
        + 0.200 * arr[:, 15]  # alive_diff
    )
    z = np.clip(z, -20.0, 20.0)
    return (1.0 / (1.0 + np.exp(-z))).astype(np.float32)


def baseline_build_ranker_score(X: np.ndarray) -> np.ndarray:
    """Deterministic baseline aligned with ml/contract.json build_ranker features."""
    arr = np.asarray(X, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr[None, :]
    score = (
        0.60 * arr[:, 17]              # candidate_tag_match_score
        + 0.18 * (1.0 - np.clip(arr[:, 16], 0.0, 1.0)) * 0.5  # cost efficiency
        + 0.08 * arr[:, 12]            # ally_ahead_flag
        - 0.06 * arr[:, 13]            # player_deaths_norm
    )
    return np.clip(score, 0.0, 1.0).astype(np.float32)


def build_winprob_dataset(pairs: Iterable[Tuple[Dict[str, Any], Dict[str, Any]]]) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, Any]]]:
    Xs, ys, metas = [], [], []
    for match_data, timeline_data in pairs:
        X, y, meta = extract_winprob_rows_from_match(match_data, timeline_data)
        if len(X):
            Xs.append(X)
            ys.append(y)
            metas.extend(meta)
    if not Xs:
        return np.zeros((0, len(WINPROB_FEATURES)), dtype=np.float32), np.zeros((0,), dtype=np.int64), []
    return np.concatenate(Xs, axis=0), np.concatenate(ys, axis=0), metas


def build_ranker_dataset_with_meta(
    pairs: Iterable[Tuple[Dict[str, Any], Dict[str, Any]]],
) -> Tuple[np.ndarray, np.ndarray, List[Dict[str, Any]]]:
    Xs, ys, metas = [], [], []
    for match_data, timeline_data in pairs:
        X, y, meta = extract_build_ranker_rows_with_meta(match_data, timeline_data)
        if len(X):
            Xs.append(X)
            ys.append(y)
            metas.extend(meta)
    if not Xs:
        return (
            np.zeros((0, len(BUILD_RANKER_FEATURES)), dtype=np.float32),
            np.zeros((0,), dtype=np.float32),
            [],
        )
    return np.concatenate(Xs, axis=0), np.concatenate(ys, axis=0), metas


def build_ranker_dataset(pairs: Iterable[Tuple[Dict[str, Any], Dict[str, Any]]]) -> Tuple[np.ndarray, np.ndarray]:
    X, y, _ = build_ranker_dataset_with_meta(pairs)
    return X, y


def assert_finite(X: np.ndarray, name: str = "X") -> None:
    if not np.isfinite(X).all():
        raise ValueError(f"Non-finite values detected in {name}")


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, x))))
