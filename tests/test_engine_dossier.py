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
