"""Post-Game Dossier v2 builder and text renderer."""

from __future__ import annotations

from typing import Any

from .champions import evaluate_champion_specific
from .timeline_analyzer import analyze_deaths_v2, analyze_recall_economy, detect_afk_players


def build_dossier_v2_data(
    match: dict[str, Any],
    timeline: dict[str, Any],
    puuid: str,
    items_map: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    info = match["info"]
    participants = info["participants"]
    me = next(p for p in participants if p["puuid"] == puuid)
    my_pid = int(me["participantId"])
    my_team = int(me["teamId"])
    dur_min = max(0.1, info["gameDuration"] / 60.0)

    allies = [p for p in participants if p["teamId"] == my_team]
    enemies = [p for p in participants if p["teamId"] != my_team]
    opp = next(
        (e for e in enemies if e.get("teamPosition") == me.get("teamPosition") and me.get("teamPosition")),
        None,
    )

    frames = timeline["info"]["frames"]
    ally_by_pos = {a["teamPosition"]: a for a in allies if a.get("teamPosition")}
    f15 = frames[15]["participantFrames"] if len(frames) > 15 else {}

    def gold_diff_15(enemy: dict[str, Any]) -> int:
        if not f15:
            return 0
        counterpart = ally_by_pos.get(enemy.get("teamPosition", ""))
        if not counterpart:
            return 0
        eg = int(f15.get(str(enemy["participantId"]), {}).get("totalGold", 0))
        ag = int(f15.get(str(counterpart["participantId"]), {}).get("totalGold", 0))
        return eg - ag

    my_gd15 = None
    if opp and f15:
        mg = int(f15.get(str(my_pid), {}).get("totalGold", 0))
        og = int(f15.get(str(opp["participantId"]), {}).get("totalGold", 0))
        my_gd15 = mg - og

    afk_map = detect_afk_players(match, timeline)
    deaths, killed_me, assisted_me = analyze_deaths_v2(match, timeline, my_pid, my_team)
    economy = analyze_recall_economy(timeline, my_pid, items_map)
    champ_eval = evaluate_champion_specific(
        me,
        enemies,
        opp=opp,
        gold_diff_15=my_gd15,
        items_map=items_map,
        duration_min=dur_min,
    )

    allies_summary = []
    for a in allies:
        apid = int(a["participantId"])
        if apid == my_pid:
            continue
        afk_info = afk_map.get(apid, {})
        allies_summary.append(
            {
                "champion": a["championName"],
                "position": a.get("teamPosition", ""),
                "kda": f"{a['kills']}/{a['deaths']}/{a['assists']}",
                "cs": a["totalMinionsKilled"] + a["neutralMinionsKilled"],
                "level": int(a.get("champLevel", 1) or 1),
                "gold_earned": int(a.get("goldEarned", 0) or 0),
                "damage_to_champions": int(a.get("totalDamageDealtToChampions", 0) or 0),
                "physical_damage": int(a.get("physicalDamageDealtToChampions", 0) or 0),
                "magic_damage": int(a.get("magicDamageDealtToChampions", 0) or 0),
                "items": [a[f"item{i}"] for i in range(6) if a.get(f"item{i}")],
                "is_afk": bool(afk_info.get("is_afk", False)),
                "afk_since_min": afk_info.get("afk_since_min"),
                "afk_minutes": int(afk_info.get("afk_minutes", 0) or 0),
            }
        )

    afk_alerts = []
    for p_info in participants:
        ppid = int(p_info["participantId"])
        afk_info = afk_map.get(ppid, {})
        if afk_info.get("is_afk"):
            afk_alerts.append(
                {
                    "champion": p_info["championName"],
                    "position": p_info.get("teamPosition", ""),
                    "team": "aliado" if int(p_info["teamId"]) == my_team else "inimigo",
                    "afk_since_min": afk_info.get("afk_since_min"),
                    "afk_minutes": int(afk_info.get("afk_minutes", 0) or 0),
                }
            )

    ally_active = [p_info for p_info in allies if not afk_map.get(int(p_info["participantId"]), {}).get("is_afk")]
    enemy_active = [p_info for p_info in enemies if not afk_map.get(int(p_info["participantId"]), {}).get("is_afk")]
    raw_gold_diff = sum(int(p_info.get("goldEarned", 0) or 0) for p_info in allies) - sum(
        int(p_info.get("goldEarned", 0) or 0) for p_info in enemies
    )
    active_gold_diff = sum(int(p_info.get("goldEarned", 0) or 0) for p_info in ally_active) - sum(
        int(p_info.get("goldEarned", 0) or 0) for p_info in enemy_active
    )
    team_state = {
        "ended_in_surrender": bool(me.get("gameEndedInSurrender", False)),
        "ally_active_count": len(ally_active),
        "enemy_active_count": len(enemy_active),
        "raw_gold_diff": raw_gold_diff,
        "active_gold_diff": active_gold_diff,
        "afk_alerts": afk_alerts,
    }

    # Enemy threat ordering
    def threat_score(e: dict[str, Any]) -> float:
        pid = e["participantId"]
        km = killed_me.get(pid, 0)
        am = assisted_me.get(pid, 0)
        gd = gold_diff_15(e)
        dmg = int(e.get("totalDamageDealtToChampions", 0) or 0)
        return km * 3.5 + am * 1.5 + max(-2.0, gd / 600.0) + (dmg / 15000.0)

    enemies_ranked = []
    for rank, e in enumerate(sorted(enemies, key=threat_score, reverse=True), start=1):
        pid = e["participantId"]
        enemies_ranked.append(
            {
                "champion": e["championName"],
                "position": e.get("teamPosition", ""),
                "kda": f"{e['kills']}/{e['deaths']}/{e['assists']}",
                "kills_on_me": killed_me.get(pid, 0),
                "assists_on_me": assisted_me.get(pid, 0),
                "gold_diff_15": gold_diff_15(e) if f15 else None,
                "damage_to_champions": e["totalDamageDealtToChampions"],
                "physical_damage": e["physicalDamageDealtToChampions"],
                "magic_damage": e["magicDamageDealtToChampions"],
                "true_damage": e["trueDamageDealtToChampions"],
                "damage_taken": e["totalDamageTaken"],
                "threat_rank": rank,
                "threat_score": round(threat_score(e), 2),
                "items": [e[f"item{i}"] for i in range(6) if e.get(f"item{i}")],
            }
        )

    # Checkpoints 10/15/20/30m
    checkpoints = []
    for target_m in (10, 15, 20, 30):
        if target_m < len(frames):
            pf = frames[target_m]["participantFrames"][str(my_pid)]
            my_g = pf["totalGold"]
            my_cs = pf["minionsKilled"] + pf["jungleMinionsKilled"]
            cp: dict[str, Any] = {"min": target_m, "gold": my_g, "cs": my_cs}
            if opp:
                opf = frames[target_m]["participantFrames"][str(opp["participantId"])]
                cp["gold_diff"] = my_g - opf["totalGold"]
                cp["cs_diff"] = my_cs - (opf["minionsKilled"] + opf["jungleMinionsKilled"])
                cp["opponent"] = opp["championName"]
            checkpoints.append(cp)

    return {
        "match_id": match["metadata"]["matchId"],
        "patch_version": info["gameVersion"],
        "duration_min": round(dur_min, 1),
        "win": bool(me["win"]),
        "player": {
            "champion": me["championName"],
            "position": me.get("teamPosition", ""),
            "kills": me["kills"],
            "deaths": me["deaths"],
            "assists": me["assists"],
            "cs": me["totalMinionsKilled"] + me["neutralMinionsKilled"],
            "cs_per_min": round((me["totalMinionsKilled"] + me["neutralMinionsKilled"]) / dur_min, 1),
            "gold_earned": me["goldEarned"],
            "damage_to_champions": me["totalDamageDealtToChampions"],
            "physical_taken": me["physicalDamageTaken"],
            "magic_taken": me["magicDamageTaken"],
            "true_taken": me["trueDamageTaken"],
            "items": [me[f"item{i}"] for i in range(6) if me.get(f"item{i}")],
        },
        "allies": allies,
        "allies_summary": allies_summary,
        "team_state": team_state,
        "enemies_ranked": enemies_ranked,
        "enemy_damage_totals": {
            "physical": sum(e["physicalDamageDealtToChampions"] for e in enemies),
            "magic": sum(e["magicDamageDealtToChampions"] for e in enemies),
            "true": sum(e["trueDamageDealtToChampions"] for e in enemies),
        },
        "teams_objectives": {t["teamId"]: t["objectives"] for t in info.get("teams", [])},
        "my_team_id": my_team,
        "deaths": deaths,
        "economy": economy,
        "checkpoints": checkpoints,
        "champion_evaluation": champ_eval,
    }


def render_dossier_v2(data: dict[str, Any], items_map: dict[int, dict[str, Any]]) -> str:
    def item_name(iid: int) -> str:
        return items_map.get(iid, {}).get("name", f"Item {iid}" if iid else "")

    def fmt_items(ids: list[int]) -> str:
        names = [item_name(i) for i in ids if i]
        return ", ".join(n for n in names if n) or "Nenhum"

    p = data["player"]
    en_tot = data["enemy_damage_totals"]
    en_sum = max(1, en_tot["physical"] + en_tot["magic"] + en_tot["true"])
    t_sum = max(1, p["physical_taken"] + p["magic_taken"] + p["true_taken"])

    my_obj = data["teams_objectives"].get(data["my_team_id"], {})
    en_team = 200 if data["my_team_id"] == 100 else 100
    en_obj = data["teams_objectives"].get(en_team, {})

    def fmt_obj(o: dict[str, Any]) -> str:
        return (
            f"Torres:{o.get('tower', {}).get('kills', 0)} | "
            f"Dragões:{o.get('dragon', {}).get('kills', 0)} | "
            f"Barões:{o.get('baron', {}).get('kills', 0)} | "
            f"Vastilarvas:{o.get('horde', {}).get('kills', 0)} | "
            f"Inibidores:{o.get('inhibitor', {}).get('kills', 0)}"
        )

    team_state = data.get("team_state") or {}
    res_label = "VITÓRIA" if data["win"] else "DERROTA"
    if team_state.get("ended_in_surrender"):
        res_label += " (FF/Surrender)"

    lines = [
        f"=== DOSSIÊ v2 DA PARTIDA {data['match_id']} ===",
        f"Duração: {data['duration_min']:.1f} min | Resultado: {res_label} | Patch: {data['patch_version']}",
        f"Jogador: {p['champion']} ({p['position']}) | KDA: {p['kills']}/{p['deaths']}/{p['assists']} | CS: {p['cs']} ({p['cs_per_min']:.1f}/min)",
        f"Dano Causado a Campeões: {p['damage_to_champions']:,} | Ouro: {p['gold_earned']:,}",
        f"Build Final do Jogador: {fmt_items(p['items'])}",
        "",
        "--- OBJETIVOS EXATOS DA PARTIDA ---",
        f"Aliado: {fmt_obj(my_obj)}",
        f"Inimigo: {fmt_obj(en_obj)}",
        "",
        "--- PERFIL DE DANO DO TIME INIMIGO ---",
        f"Dano Total Inimigo: {100*en_tot['physical']/en_sum:.0f}% Físico | {100*en_tot['magic']/en_sum:.0f}% Mágico | {100*en_tot['true']/en_sum:.0f}% Verdadeiro",
        f"Dano Recebido pelo Jogador: {100*p['physical_taken']/t_sum:.0f}% Físico | {100*p['magic_taken']/t_sum:.0f}% Mágico | {100*p['true_taken']/t_sum:.0f}% Verdadeiro",
    ]

    if data.get("champion_evaluation"):
        lines.extend(["", "--- AVALIAÇÃO ESPECIALIZADA DO CAMPEÃO ---", data["champion_evaluation"]["summary"]])

    if team_state.get("afk_alerts"):
        lines.extend(["", "--- ALERTA DE PARTIDA DESBALANCEADA (AFK / 4v5) ---"])
        lines.append(
            f"Ativos: {team_state['ally_active_count']}v{team_state['enemy_active_count']} | "
            f"Ouro Nominal: {team_state['raw_gold_diff']:+d}g | "
            f"Ouro Ativo (sem AFK): {team_state['active_gold_diff']:+d}g"
        )
        for alert in team_state["afk_alerts"]:
            lines.append(
                f"- {alert['champion']} ({alert['position']}, {alert['team']}) "
                f"[AFK desde {alert['afk_since_min']}m | {alert['afk_minutes']} min inativo]"
            )

    if data.get("allies_summary"):
        lines.extend(["", "--- TIME ALIADO (CONTEXTO DA COMP) ---"])
        for a in data["allies_summary"]:
            afk_tag = f" [AFK desde {a['afk_since_min']}m]" if a.get("is_afk") else ""
            lines.append(
                f"- {a['champion']} ({a['position']}){afk_tag}: {a['kda']} | Lvl {a['level']} | "
                f"CS: {a['cs']} | Ouro: {a['gold_earned']:,} | Dano: {a['damage_to_champions']:,} "
                f"(Fís:{a['physical_damage']:,} / Mág:{a['magic_damage']:,}) | Itens: {fmt_items(a['items'])}"
            )

    lines.extend(["", "--- TIME INIMIGO (ORDENADO POR AMEAÇA REAL AO JOGADOR) ---"])
    for e in data["enemies_ranked"]:
        gd = e["gold_diff_15"]
        gd_txt = "N/A" if gd is None else (f"GANHOU LANE (+{gd}g@15m)" if gd >= 300 else (f"PERDEU LANE ({gd}g@15m)" if gd <= -300 else f"EMPATE ({gd:+d}g@15m)"))
        tag = f" [AMEAÇA REAL #{e['threat_rank']}]" if e["threat_rank"] <= 2 else ""
        part = e["kills_on_me"] + e["assists_on_me"]
        lines.append(
            f"- {e['champion']} ({e['position']}){tag}: {e['kda']} | Matou/Assistiu você: {part}x | "
            f"Ouro vs oponente: {gd_txt} | Dano: {e['damage_to_champions']:,} "
            f"(Fís:{e['physical_damage']:,} / Mág:{e['magic_damage']:,}) | Itens: {fmt_items(e['items'])}"
        )

    cp_texts = []
    for cp in data["checkpoints"]:
        if "gold_diff" in cp:
            state = "NA FRENTE" if cp["gold_diff"] >= 300 else ("ATRÁS" if cp["gold_diff"] <= -300 else "EMPATE")
            cp_texts.append(
                f"{cp['min']}m: {cp['gold']}g ({state} {cp['gold_diff']:+d}g vs {cp['opponent']}), {cp['cs']} CS ({cp['cs_diff']:+d})"
            )
        else:
            cp_texts.append(f"{cp['min']}m: {cp['gold']}g, {cp['cs']} CS")

    lines.extend(["", "--- PROGRESSÃO (GOLD/CS) ---", " | ".join(cp_texts) if cp_texts else "N/A"])

    econ = data["economy"]
    lines.extend(
        [
            "",
            "--- ECONOMIA DE RECALL ---",
            f"Recalls detectados: {econ['total_recalls_detected']} | "
            f"Intervalo médio: {econ['avg_gap_between_recalls_min']}m (máx: {econ['max_gap_between_recalls_min']}m) | "
            f"Pico de ouro não gasto: {econ['peak_unspent_gold']}g @{econ['peak_unspent_min']}m",
        ]
    )

    purchases_txt = [f"{x['min']}m: {x['name']}" for x in econ["purchases"][:25]]
    lines.extend(["", "--- ORDEM DE COMPRA DE ITENS DO JOGADOR ---", " -> ".join(purchases_txt) or "N/A"])

    lines.extend(["", f"--- TODAS AS MORTES DO JOGADOR ({len(data['deaths'])}) ---"])
    if not data["deaths"]:
        lines.append("Nenhuma morte.")
    else:
        for d in data["deaths"]:
            db = d["damage_breakdown"]
            dmg_txt = (
                f" | Dano: {db['physical_pct']:.0f}%AD/{db['magic_pct']:.0f}%AP/{db['true_pct']:.0f}%True"
                if db["has_breakdown"]
                else ""
            )
            vision_txt = (
                " | [SEM VISÃO PRÓXIMA]" if d["unscreened_blind_death"] else f" | Wards próximas:{d['nearby_ally_wards']}"
            )
            pre_txt = " | [PRE-OBJETIVO]" if d["pre_objective_flag"] else ""
            chain_txt = " [CRISE: morte em cadeia <4m]" if d["chain_death"] else ""
            obj_txt = f" -> Pós-morte: {', '.join(d['post_death_objectives'])}" if d["post_death_objectives"] else ""
            assist_txt = f" (+{','.join(d['assists'])})" if d["assists"] else " (solo)"
            lines.append(
                f"- {d['min']}m em [{d['zone']}] morto por {d['killer']}{assist_txt}"
                f"{dmg_txt}{vision_txt}{pre_txt}{chain_txt}{obj_txt}"
            )

    return "\n".join(lines)
