"""Specialized Post-Game Evaluators for the 4-Champion Calibrated Pool:
- Miss Fortune (Crit vs Lethality)
- Kai'Sa (exact Q/W/E Evolve threshold calculator)
- Jax (side-lane/core + matchup)
- Trundle (optimal R Subjugate target analysis)
"""

from __future__ import annotations

from typing import Any

# Common item stats for exact Kai'Sa evolve calculations when Data Dragon stats aren't cached
_FALLBACK_ITEM_STATS: dict[int, dict[str, float]] = {
    1036: {"ad": 10},                 # Long Sword
    1037: {"ad": 25},                 # Pickaxe
    1038: {"ad": 40},                 # B.F. Sword
    1042: {"as_pct": 10},             # Dagger
    1043: {"as_pct": 15},             # Recurve Bow
    1052: {"ap": 20},                 # Amplifying Tome
    1055: {"ad": 10},                 # Doran's Blade
    1056: {"ap": 18},                 # Doran's Ring
    2422: {"as_pct": 0},              # Slightly Magical Footwear
    3006: {"as_pct": 25},             # Berserker's Greaves
    3031: {"ad": 70},                 # Infinity Edge
    3046: {"as_pct": 60},             # Phantom Dancer
    3085: {"as_pct": 40},             # Runaan's Hurricane
    3091: {"as_pct": 50},             # Wit's End
    3095: {"ad": 50, "as_pct": 20},   # Stormrazor
    3115: {"ap": 80, "as_pct": 50},   # Nashor's Tooth
    3124: {"ad": 30, "ap": 30, "as_pct": 25},  # Guinsoo's Rageblade
    3153: {"ad": 40, "as_pct": 25},   # BotRK
    3157: {"ap": 105},                # Zhonya's Hourglass
    3302: {"ad": 30, "ap": 35, "as_pct": 35},  # Terminus
    6672: {"ad": 45, "as_pct": 40},   # Kraken Slayer
    6673: {"ad": 55},                 # Immortal Shieldbow
    6675: {"as_pct": 40},             # Navori
    6676: {"ad": 50},                 # The Collector
    6692: {"ad": 60},                 # Eclipse
    6701: {"ad": 55},                 # Opportunity
    3142: {"ad": 55},                 # Youmuu's Ghostblade
    3036: {"ad": 35},                 # Lord Dominik's
    3033: {"ad": 35},                 # Mortal Reminder
    6694: {"ad": 45},                 # Serylda's Grudge
    3134: {"ad": 20},                 # Serrated Dirk
    6670: {"ad": 20},                 # Noonquiver
    3108: {"ap": 25},                 # Fiendish Codex
    1026: {"ap": 45},                 # Blasting Wand
    1058: {"ap": 65},                 # Needlessly Large Rod
    3508: {"ad": 60},                 # Essence Reaver
    3072: {"ad": 80},                 # Bloodthirster
}

_MF_CRIT_IDS = {3031, 3032, 3033, 3036, 3046, 3072, 3094, 3508, 6673, 6676}
_MF_LETHALITY_IDS = {3142, 3814, 6694, 6695, 6696, 6697, 6698, 6699, 6701, 3179}
_JAX_CORE_IDS = {3078, 6610, 3153, 3053, 3157, 3110, 6665, 3161, 6333}
_JAX_SIDELANE_IDS = {3181, 3074, 3748, 3078, 3153}
_HARD_TANK_ITEM_IDS = {
    3047,  # Plated Steelcaps
    3075,  # Thornmail
    3050,  # Zeke's Convergence
    3084,  # Heartsteel
    3110,  # Frozen Heart
    3143,  # Randuin's Omen
    3068,  # Sunfire Aegis
    3083,  # Warmog's Armor
    3742,  # Dead Man's Plate
    6665,  # Jak'Sho, The Protean
    3065,  # Spirit Visage
    3190,  # Locket of the Iron Solari
    3109,  # Knight's Vow
    3076,  # Bramble Vest
    3082,  # Warden's Mail
    6662,  # Iceborn Gauntlet
    2502,  # Unending Despair
    2504,  # Kaenic Rookern
    3869,  # Celestial Opposition
    3748,  # Titanic Hydra
    3053,  # Sterak's Gage
}
_KNOWN_TANK_JUGGERNAUT_CHAMPS = {
    "Malphite", "TahmKench", "Mordekaiser", "Ornn", "Sion", "Chogath", "DrMundo",
    "Skarner", "Sejuani", "Zac", "Rammus", "Shen", "Nautilus", "Leona", "Braum",
    "Alistar", "Maokai", "Poppy", "Amumu", "Galio", "Ksante", "Sett", "Darius",
    "Garen", "Nasus", "Urgot", "Illaoi", "Volibear", "Udyr", "Trundle", "Aatrox",
    "Swain", "Rell", "Blitzcrank", "Taric", "Singed", "Gragas", "Nunu", "JarvanIV",
}


def _player_item_ids(me: dict[str, Any]) -> list[int]:
    return [int(me.get(f"item{i}", 0) or 0) for i in range(6) if me.get(f"item{i}")]


def _item_stats_for(iid: int, items_map: dict[int, dict[str, Any]] | None = None) -> dict[str, float]:
    if items_map and iid in items_map and items_map[iid].get("stats"):
        s = items_map[iid]["stats"]
        return {
            "ad": float(s.get("FlatPhysicalDamageMod", 0.0) or 0.0),
            "ap": float(s.get("FlatMagicDamageMod", 0.0) or 0.0),
            "as_pct": float(s.get("PercentAttackSpeedMod", 0.0) or 0.0) * 100.0,
        }
    return _FALLBACK_ITEM_STATS.get(iid, {"ad": 0.0, "ap": 0.0, "as_pct": 0.0})


def evaluate_miss_fortune(
    me: dict[str, Any],
    enemies: list[dict[str, Any]],
    items_map: dict[int, dict[str, Any]] | None = None,
    duration_min: float | None = None,
) -> dict[str, Any]:
    item_ids = _player_item_ids(me)
    crit_count = sum(1 for i in item_ids if i in _MF_CRIT_IDS)
    leth_count = sum(1 for i in item_ids if i in _MF_LETHALITY_IDS)

    if leth_count > crit_count:
        detected_style = "lethality"
    elif crit_count > leth_count:
        detected_style = "crit"
    else:
        detected_style = "hybrid"

    denom_min = max(15.0, float(duration_min) if duration_min else 30.0)
    tanky_enemy_names: list[str] = []
    for e in enemies:
        dmg_taken = int(e.get("totalDamageTaken", 0) or 0)
        mitigated = int(e.get("damageSelfMitigated", 0) or 0)
        enemy_items = set(_player_item_ids(e))
        tank_item_hits = len(enemy_items & _HARD_TANK_ITEM_IDS)
        champ_name = str(e.get("championName", "") or "")
        effective_soak_per_min = (dmg_taken + mitigated * 1.15) / denom_min

        is_tanky = (
            dmg_taken >= 28_000
            or effective_soak_per_min >= 1350.0
            or tank_item_hits >= 2
            or (
                champ_name in _KNOWN_TANK_JUGGERNAUT_CHAMPS
                and (tank_item_hits >= 1 or mitigated >= 12_000)
            )
        )
        if is_tanky:
            tanky_enemy_names.append(champ_name or "Desconhecido")

    tanky_enemies = len(tanky_enemy_names)
    recommended_style = "crit" if tanky_enemies >= 2 else "lethality"
    fit_ok = detected_style == recommended_style or (detected_style == "crit" and tanky_enemies >= 1)

    has_armor_pen = any(i in {3033, 3036, 6694} for i in item_ids)
    names_txt = f" ({', '.join(tanky_enemy_names)})" if tanky_enemy_names else ""
    note = (
        f"Build detectada: {detected_style.upper()} (crit={crit_count}, lethality={leth_count}). "
        f"Recomendada vs {tanky_enemies} inimigos resistentes{names_txt}: {recommended_style.upper()}."
    )
    if tanky_enemies >= 2 and not has_armor_pen:
        note += " Faltou item de penetração de armadura (LDR / Mortal Reminder / Serylda)."

    return {
        "champion": "MissFortune",
        "detected_style": detected_style,
        "recommended_style": recommended_style,
        "style_fit_ok": fit_ok,
        "crit_items": crit_count,
        "lethality_items": leth_count,
        "has_armor_pen": has_armor_pen,
        "tanky_enemies": tanky_enemies,
        "tanky_enemy_names": tanky_enemy_names,
        "summary": note,
    }


def evaluate_kaisa(
    me: dict[str, Any],
    items_map: dict[int, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Exact Kai'Sa evolve threshold calculator: Q=100 bonus AD, W=100 AP, E=100% bonus AS."""
    level = max(1, min(18, int(me.get("champLevel", 1) or 1)))
    # Riot wiki growth approximation for bonus stats from levels alone
    level_bonus_ad = round((level - 1) * 2.6, 1)
    level_bonus_as = round((level - 1) * 1.8, 1)

    item_ids = _player_item_ids(me)
    item_ad = 0.0
    item_ap = 0.0
    item_as = 0.0
    for iid in item_ids:
        st = _item_stats_for(iid, items_map)
        item_ad += st.get("ad", 0.0)
        item_ap += st.get("ap", 0.0)
        item_as += st.get("as_pct", 0.0)

    bonus_ad = round(item_ad + level_bonus_ad, 1)
    total_ap = round(item_ap, 1)
    bonus_as = round(item_as + level_bonus_as, 1)

    q_evolved = bonus_ad >= 100.0
    w_evolved = total_ap >= 100.0
    e_evolved = bonus_as >= 100.0

    missing_q = round(max(0.0, 100.0 - bonus_ad), 1)
    missing_w = round(max(0.0, 100.0 - total_ap), 1)
    missing_e = round(max(0.0, 100.0 - bonus_as), 1)

    recs: list[str] = []
    if not q_evolved:
        recs.append(f"Q: faltam {missing_q} bonus AD (ex: Pickaxe 875g ou B.F. Sword 1300g).")
    if not e_evolved:
        recs.append(f"E: faltam {missing_e}% bonus AS (ex: Recurve Bow 700g ou Dagger 250g).")
    if not w_evolved:
        recs.append(f"W: faltam {missing_w} AP (ex: Nashor's Tooth ou Blasting Wand/Zhonya).")

    return {
        "champion": "Kaisa",
        "level": level,
        "bonus_ad": bonus_ad,
        "total_ap": total_ap,
        "bonus_as_pct": bonus_as,
        "evolves": {
            "Q": {"evolved": q_evolved, "current": bonus_ad, "threshold": 100.0, "missing": missing_q},
            "W": {"evolved": w_evolved, "current": total_ap, "threshold": 100.0, "missing": missing_w},
            "E": {"evolved": e_evolved, "current": bonus_as, "threshold": 100.0, "missing": missing_e},
        },
        "evolved_count": sum((q_evolved, w_evolved, e_evolved)),
        "recommendations": recs,
        "summary": (
            f"Kai'Sa Evolves (Lv{level}): "
            f"Q {'OK' if q_evolved else f'-{missing_q} AD'} ({bonus_ad}/100) | "
            f"E {'OK' if e_evolved else f'-{missing_e}% AS'} ({bonus_as}/100) | "
            f"W {'OK' if w_evolved else f'-{missing_w} AP'} ({total_ap}/100)"
        ),
    }


def evaluate_jax(
    me: dict[str, Any],
    opp: dict[str, Any] | None,
    gold_diff_15: int | None = None,
) -> dict[str, Any]:
    item_ids = _player_item_ids(me)
    core_hits = sum(1 for i in item_ids if i in _JAX_CORE_IDS)
    sidelane_hits = sum(1 for i in item_ids if i in _JAX_SIDELANE_IDS)
    has_zhonya = 3157 in item_ids
    has_trinity = 3078 in item_ids

    turret_dmg = int(me.get("damageDealtToTurrets", 0) or 0)
    playstyle = "split-push" if turret_dmg >= 6000 or sidelane_hits >= 2 else "teamfight-flex"

    matchup_name = opp.get("championName", "Desconhecido") if opp else "Desconhecido"
    gd_txt = f"{gold_diff_15:+d}g@15m" if gold_diff_15 is not None else "N/A"
    summary = (
        f"Jax ({playstyle}) vs {matchup_name} ({gd_txt}) | "
        f"Dano em torres: {turret_dmg:,} | Trinity: {'Sim' if has_trinity else 'Não'} | "
        f"Zhonya: {'Sim' if has_zhonya else 'Não'}."
    )
    return {
        "champion": "Jax",
        "playstyle": playstyle,
        "core_item_hits": core_hits,
        "sidelane_item_hits": sidelane_hits,
        "has_trinity_force": has_trinity,
        "has_zhonya": has_zhonya,
        "turret_damage": turret_dmg,
        "matchup_opponent": matchup_name,
        "gold_diff_15": gold_diff_15,
        "summary": summary,
    }


def evaluate_trundle(enemies: list[dict[str, Any]]) -> dict[str, Any]:
    """Rank enemy champions as optimal R (Subjugate) targets based on tankiness/resists proxy."""
    ranked: list[dict[str, Any]] = []
    for e in enemies:
        dmg_taken = int(e.get("totalDamageTaken", 0) or 0)
        mitigated = int(e.get("damageSelfMitigated", 0) or 0)
        role = str(e.get("teamPosition", "") or "")
        # Score prioritizes high mitigated damage (Armor/MR proxy) + damage soaked
        score = round((mitigated * 1.4 + dmg_taken * 0.6) / 1000.0, 1)
        ranked.append(
            {
                "champion": e.get("championName", "Unknown"),
                "position": role,
                "damage_self_mitigated": mitigated,
                "total_damage_taken": dmg_taken,
                "subjugate_score": score,
            }
        )
    ranked.sort(key=lambda x: x["subjugate_score"], reverse=True)
    best = ranked[0] if ranked else None
    summary = (
        f"Alvo ideal para R (Subjugar): {best['champion']} ({best['position']}) "
        f"[mitigado: {best['damage_self_mitigated']:,}, tanqueado: {best['total_damage_taken']:,}]."
        if best
        else "Sem alvos inimigos disponíveis."
    )
    return {
        "champion": "Trundle",
        "optimal_r_target": best,
        "targets_ranked": ranked,
        "summary": summary,
    }


def evaluate_champion_specific(
    me: dict[str, Any],
    enemies: list[dict[str, Any]],
    opp: dict[str, Any] | None = None,
    gold_diff_15: int | None = None,
    items_map: dict[int, dict[str, Any]] | None = None,
    duration_min: float | None = None,
) -> dict[str, Any] | None:
    champ = str(me.get("championName", "") or "").lower().replace(" ", "").replace("'", "")
    if champ in ("missfortune", "mf"):
        return evaluate_miss_fortune(me, enemies, items_map=items_map, duration_min=duration_min)
    if champ in ("kaisa", "kai'sa"):
        return evaluate_kaisa(me, items_map=items_map)
    if champ == "jax":
        return evaluate_jax(me, opp, gold_diff_15=gold_diff_15)
    if champ == "trundle":
        return evaluate_trundle(enemies)
    return None
