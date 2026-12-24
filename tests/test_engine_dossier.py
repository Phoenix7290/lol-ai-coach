"""Tests for Post-Game Dossier v2 engine & 4-champion evaluators."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import (
    build_dossier_v2_data,
    evaluate_jax,
    evaluate_kaisa,
    evaluate_miss_fortune,
    evaluate_trundle,
    render_dossier_v2,
)


def _sample_items_map() -> dict[int, dict]:
    return {
        3031: {"name": "Infinity Edge", "gold": 3400, "is_completed": True},
        3036: {"name": "Lord Dominik's Regards", "gold": 3000, "is_completed": True},
        3072: {"name": "Bloodthirster", "gold": 3400, "is_completed": True},
        3142: {"name": "Youmuu's Ghostblade", "gold": 2800, "is_completed": True},
        3115: {"name": "Nashor's Tooth", "gold": 3000, "is_completed": True},
        6672: {"name": "Kraken Slayer", "gold": 3100, "is_completed": True},
        3124: {"name": "Guinsoo's Rageblade", "gold": 3000, "is_completed": True},
        3006: {"name": "Berserker's Greaves", "gold": 1100, "is_completed": True},
        3078: {"name": "Trinity Force", "gold": 3333, "is_completed": True},
        3157: {"name": "Zhonya's Hourglass", "gold": 3250, "is_completed": True},
    }


def test_miss_fortune_evaluator() -> None:
    me_crit = {"championName": "MissFortune", "item0": 3072, "item1": 3031, "item2": 3036}
    enemies_tanky = [
        {"totalDamageTaken": 35000},
        {"totalDamageTaken": 31000},
        {"totalDamageTaken": 18000},
    ]
    res = evaluate_miss_fortune(me_crit, enemies_tanky)
    assert res["detected_style"] == "crit"
    assert res["recommended_style"] == "crit"
    assert res["style_fit_ok"] is True
    assert res["has_armor_pen"] is True


def test_kaisa_evolve_calculator() -> None:
    me = {
        "championName": "Kaisa",
        "champLevel": 11,
        "item0": 6672,  # Kraken: 45 AD, 40% AS
        "item1": 3124,  # Guinsoo: 30 AD, 30 AP, 25% AS
        "item2": 3115,  # Nashor: 80 AP, 50% AS
        "item3": 3006,  # Berserker: 25% AS
    }
    res = evaluate_kaisa(me)
    # Level 11 bonus AD = 26.0 + 75 = 101.0 -> Q evolved
    # Total AP = 110.0 -> W evolved
    # Level 11 bonus AS = 18.0 + 140 = 158.0 -> E evolved
    assert res["evolves"]["Q"]["evolved"] is True
    assert res["evolves"]["W"]["evolved"] is True
    assert res["evolves"]["E"]["evolved"] is True
    assert res["evolved_count"] == 3


def test_kaisa_missing_evolves() -> None:
    me = {"championName": "Kaisa", "champLevel": 6, "item0": 1037}  # Pickaxe 25 AD
    res = evaluate_kaisa(me)
    assert res["evolves"]["Q"]["evolved"] is False
    assert res["evolves"]["Q"]["missing"] > 0
    assert res["evolved_count"] == 0


def test_jax_evaluator() -> None:
    me = {"championName": "Jax", "item0": 3078, "item1": 3157, "damageDealtToTurrets": 8500}
    opp = {"championName": "Aatrox"}
    res = evaluate_jax(me, opp, gold_diff_15=650)
    assert res["playstyle"] == "split-push"
    assert res["has_trinity_force"] is True
    assert res["has_zhonya"] is True
    assert res["gold_diff_15"] == 650


def test_trundle_subjugate_target_analysis() -> None:
    enemies = [
        {"championName": "Jinx", "teamPosition": "BOTTOM", "damageSelfMitigated": 6000, "totalDamageTaken": 16000},
        {"championName": "Ornn", "teamPosition": "TOP", "damageSelfMitigated": 48000, "totalDamageTaken": 39000},
        {"championName": "Ahri", "teamPosition": "MIDDLE", "damageSelfMitigated": 9000, "totalDamageTaken": 20000},
    ]
    res = evaluate_trundle(enemies)
    assert res["optimal_r_target"]["champion"] == "Ornn"


def test_dossier_v2_on_real_cached_match() -> None:
    m_path = ROOT / "data" / "BR1_3299826312_match.json"
    t_path = ROOT / "data" / "BR1_3299826312_timeline.json"
    if not (m_path.exists() and t_path.exists()):
        return
    match = json.loads(m_path.read_text(encoding="utf-8"))
    timeline = json.loads(t_path.read_text(encoding="utf-8"))
    puuid = match["info"]["participants"][0]["puuid"]
    items_map = _sample_items_map()

    data = build_dossier_v2_data(match, timeline, puuid, items_map)
    assert data["match_id"] == "BR1_3299826312"
    assert "economy" in data
    assert "deaths" in data
    assert data["economy"]["total_recalls_detected"] >= 1

    rendered = render_dossier_v2(data, items_map)
    assert "DOSSIÊ v2 DA PARTIDA BR1_3299826312" in rendered
    assert "ECONOMIA DE RECALL" in rendered


def test_miss_fortune_detects_tanks_in_short_match_via_mitigated_and_items() -> None:
    me_crit = {"championName": "MissFortune", "item0": 6697, "item1": 6676, "item2": 3156, "item3": 3036}
    enemies = [
        {"championName": "Malphite", "totalDamageTaken": 13672, "damageSelfMitigated": 24130, "item0": 3047, "item1": 3050, "item2": 3075},
        {"championName": "TahmKench", "totalDamageTaken": 26336, "damageSelfMitigated": 16122, "item0": 3869, "item1": 3084},
        {"championName": "Mordekaiser", "totalDamageTaken": 22825, "damageSelfMitigated": 20378, "item0": 3047},
        {"championName": "Veigar", "totalDamageTaken": 15672, "damageSelfMitigated": 4096, "item0": 3089},
        {"championName": "Akali", "totalDamageTaken": 22273, "damageSelfMitigated": 9540, "item0": 3146},
    ]
    res = evaluate_miss_fortune(me_crit, enemies, duration_min=26.2)
    assert res["tanky_enemies"] == 3
    assert set(res["tanky_enemy_names"]) == {"Malphite", "TahmKench", "Mordekaiser"}
    assert res["recommended_style"] == "crit"
    assert "Malphite" in res["summary"]


def test_afk_detection_and_active_gold_in_dossier() -> None:
    participants = [
        {"participantId": 1, "puuid": "e1", "teamId": 100, "championName": "Mordekaiser", "teamPosition": "TOP", "kills": 3, "deaths": 1, "assists": 1, "totalMinionsKilled": 100, "neutralMinionsKilled": 0, "goldEarned": 8000, "champLevel": 12, "totalDamageDealtToChampions": 12000, "physicalDamageDealtToChampions": 2000, "magicDamageDealtToChampions": 9500, "trueDamageDealtToChampions": 500, "totalDamageTaken": 20000, "damageSelfMitigated": 15000, "physicalDamageTaken": 10000, "magicDamageTaken": 9000, "trueDamageTaken": 1000, "win": True},
        {"participantId": 6, "puuid": "a1", "teamId": 200, "championName": "Sett", "teamPosition": "TOP", "kills": 0, "deaths": 2, "assists": 0, "totalMinionsKilled": 30, "neutralMinionsKilled": 0, "goldEarned": 4000, "champLevel": 6, "totalDamageDealtToChampions": 2000, "physicalDamageDealtToChampions": 1800, "magicDamageDealtToChampions": 0, "trueDamageDealtToChampions": 200, "totalDamageTaken": 8000, "damageSelfMitigated": 3000, "physicalDamageTaken": 4000, "magicDamageTaken": 3500, "trueDamageTaken": 500, "win": False},
        {"participantId": 9, "puuid": "me", "teamId": 200, "championName": "MissFortune", "teamPosition": "BOTTOM", "kills": 8, "deaths": 2, "assists": 1, "totalMinionsKilled": 120, "neutralMinionsKilled": 0, "goldEarned": 10000, "champLevel": 11, "totalDamageDealtToChampions": 20000, "physicalDamageDealtToChampions": 19000, "magicDamageDealtToChampions": 500, "trueDamageDealtToChampions": 500, "totalDamageTaken": 9000, "damageSelfMitigated": 4000, "physicalDamageTaken": 4000, "magicDamageTaken": 4500, "trueDamageTaken": 500, "win": False, "gameEndedInSurrender": True},
    ]
    frames = []
    for m in range(15):
        sett_in_base = m >= 4
        frames.append(
            {
                "timestamp": m * 60_000,
                "events": [],
                "participantFrames": {
                    "1": {"totalGold": 500 + m * 400, "xp": m * 500, "minionsKilled": m * 7, "jungleMinionsKilled": 0, "position": {"x": 2000 + m * 100, "y": 11000}, "damageStats": {"totalDamageDoneToChampions": m * 500}},
                    "6": {"totalGold": 500 + min(m, 4) * 300, "xp": min(m, 4) * 400, "minionsKilled": min(m, 4) * 5, "jungleMinionsKilled": 0, "position": {"x": 14340 if sett_in_base else 3000, "y": 14391 if sett_in_base else 11000}, "damageStats": {"totalDamageDoneToChampions": min(m, 4) * 200}},
                    "9": {"totalGold": 500 + m * 500, "xp": m * 500, "minionsKilled": m * 8, "jungleMinionsKilled": 0, "position": {"x": 10000 + m * 50, "y": 2000}, "damageStats": {"totalDamageDoneToChampions": m * 700}},
                },
            }
        )
    match = {"metadata": {"matchId": "TEST_AFK"}, "info": {"gameDuration": 900, "gameVersion": "16.24.1", "participants": participants, "teams": [{"teamId": 100, "objectives": {}}, {"teamId": 200, "objectives": {}}]}}
    timeline = {"info": {"frames": frames}}
    items_map = _sample_items_map()
    data = build_dossier_v2_data(match, timeline, "me", items_map)

    assert data["team_state"]["ended_in_surrender"] is True
    assert data["team_state"]["ally_active_count"] == 1
    assert data["team_state"]["enemy_active_count"] == 1
    assert data["team_state"]["raw_gold_diff"] == 6000
    assert data["team_state"]["active_gold_diff"] == 2000
    assert len(data["team_state"]["afk_alerts"]) == 1
    assert data["team_state"]["afk_alerts"][0]["champion"] == "Sett"
    assert data["allies_summary"][0]["is_afk"] is True

    rendered = render_dossier_v2(data, items_map)
    assert "(FF/Surrender)" in rendered
    assert "ALERTA DE PARTIDA DESBALANCEADA (AFK / 4v5)" in rendered
    assert "TIME ALIADO (CONTEXTO DA COMP)" in rendered
    assert "[AFK desde" in rendered


def test_post_death_objectives_ignore_ally_gains_and_undo_items() -> None:
    participants = [
        {"participantId": 4, "puuid": "e4", "teamId": 100, "championName": "Veigar", "teamPosition": "BOTTOM", "kills": 1, "deaths": 0, "assists": 0, "totalMinionsKilled": 50, "neutralMinionsKilled": 0, "goldEarned": 4000, "champLevel": 7, "totalDamageDealtToChampions": 4000, "physicalDamageDealtToChampions": 100, "magicDamageDealtToChampions": 3900, "trueDamageDealtToChampions": 0, "totalDamageTaken": 4000, "damageSelfMitigated": 1000, "physicalDamageTaken": 2000, "magicDamageTaken": 2000, "trueDamageTaken": 0, "win": False},
        {"participantId": 9, "puuid": "me", "teamId": 200, "championName": "MissFortune", "teamPosition": "BOTTOM", "kills": 0, "deaths": 1, "assists": 0, "totalMinionsKilled": 60, "neutralMinionsKilled": 0, "goldEarned": 4500, "champLevel": 7, "totalDamageDealtToChampions": 4500, "physicalDamageDealtToChampions": 4300, "magicDamageDealtToChampions": 200, "trueDamageDealtToChampions": 0, "totalDamageTaken": 4500, "damageSelfMitigated": 1000, "physicalDamageTaken": 2000, "magicDamageTaken": 2500, "trueDamageTaken": 0, "win": True},
    ]
    events = [
        {"type": "ITEM_PURCHASED", "participantId": 9, "itemId": 3031, "timestamp": 60_000},
        {"type": "ITEM_UNDO", "participantId": 9, "beforeId": 3031, "afterId": 0, "timestamp": 62_000},
        {"type": "ITEM_PURCHASED", "participantId": 9, "itemId": 3036, "timestamp": 65_000},
        {"type": "CHAMPION_KILL", "killerId": 4, "victimId": 9, "assistingParticipantIds": [], "position": {"x": 11500, "y": 1500}, "timestamp": 600_000},
        # Ally (team 200) destroys enemy (team 100) tower + takes Herald -> must NOT appear in post_death_objectives
        {"type": "BUILDING_KILL", "teamId": 100, "buildingType": "TOWER_BUILDING", "timestamp": 620_000},
        {"type": "ELITE_MONSTER_KILL", "killerTeamId": 200, "killerId": 9, "monsterType": "RIFTHERALD", "timestamp": 635_000},
        # Enemy (team 100) takes Dragon + destroys ally (team 200) tower -> MUST appear
        {"type": "ELITE_MONSTER_KILL", "killerTeamId": 100, "killerId": 4, "monsterType": "DRAGON", "timestamp": 640_000},
        {"type": "BUILDING_KILL", "teamId": 200, "buildingType": "TOWER_BUILDING", "timestamp": 650_000},
    ]
    frames = [{"timestamp": m * 60_000, "events": events if m == 10 else [], "participantFrames": {"4": {"totalGold": 4000, "xp": 3000, "minionsKilled": 50, "jungleMinionsKilled": 0, "currentGold": 200}, "9": {"totalGold": 4500, "xp": 3200, "minionsKilled": 60, "jungleMinionsKilled": 0, "currentGold": 500}}} for m in range(12)]
    match = {"metadata": {"matchId": "TEST_OBJ"}, "info": {"gameDuration": 720, "gameVersion": "16.24.1", "participants": participants, "teams": [{"teamId": 100, "objectives": {}}, {"teamId": 200, "objectives": {}}]}}
    timeline = {"info": {"frames": frames}}
    data = build_dossier_v2_data(match, timeline, "me", _sample_items_map())

    assert [p["item_id"] for p in data["economy"]["purchases"]] == [3036]
    post_objs = data["deaths"][0]["post_death_objectives"]
    assert any("DRAGON" in o for o in post_objs)
    assert any("TOWER_BUILDING@10.8m" in o for o in post_objs)
    assert not any("RIFTHERALD" in o for o in post_objs)
    assert not any("TOWER_BUILDING@10.3m" in o for o in post_objs)
