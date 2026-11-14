#!/usr/bin/env python3
"""
LoL Coach PoC - Deterministic Match/Timeline Extractor + Local Ollama Analyzer.
Zero cloud tokens: uses Riot Match-V5 + Data Dragon + local Ollama (14B).
"""

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "lol-coach-poc/0.1"}
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:14b")


def fetch_json(url: str, riot_key: str | None = None) -> dict:
    headers = dict(HEADERS)
    if riot_key:
        headers["X-Riot-Token"] = riot_key
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _clean_ddragon_desc(desc: str) -> str:
    text = re.sub(r"<br\s*/?>", ", ", desc)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:180]


def load_ddragon_items(lang: str = "pt_BR") -> tuple[str, dict[int, dict]]:
    cache_path = DATA_DIR / f"ddragon_items_v3_{lang}.json"
    if cache_path.exists():
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
        return cached["version"], {int(k): v for k, v in cached["items"].items()}

    versions = fetch_json("https://ddragon.leagueoflegends.com/api/versions.json")
    latest = versions[0]
    raw = fetch_json(
        f"https://ddragon.leagueoflegends.com/cdn/{latest}/data/{lang}/item.json"
    )
    items = {}
    for k, v in raw["data"].items():
        items[int(k)] = {
            "name": v["name"],
            "gold": v.get("gold", {}).get("total", 0),
            "is_completed": bool(v.get("from")) and not bool(v.get("into")),
            "summary": v.get("plaintext") or _clean_ddragon_desc(v.get("description", "")),
        }
    cache_path.write_text(
        json.dumps({"version": latest, "items": items}, ensure_ascii=False),
        encoding="utf-8",
    )
    return latest, items


def load_match_and_timeline(match_id: str, riot_key: str | None) -> tuple[dict, dict]:
    m_path = DATA_DIR / f"{match_id}_match.json"
    t_path = DATA_DIR / f"{match_id}_timeline.json"

    if not m_path.exists():
        if not riot_key:
            raise RuntimeError(f"{m_path} not cached and RIOT_API_KEY not set.")
        m = fetch_json(
            f"https://americas.api.riotgames.com/lol/match/v5/matches/{match_id}",
            riot_key,
        )
        m_path.write_text(json.dumps(m), encoding="utf-8")
    else:
        m = json.loads(m_path.read_text(encoding="utf-8"))

    if not t_path.exists():
        if not riot_key:
            raise RuntimeError(f"{t_path} not cached and RIOT_API_KEY not set.")
        t = fetch_json(
            f"https://americas.api.riotgames.com/lol/match/v5/matches/{match_id}/timeline",
            riot_key,
        )
        t_path.write_text(json.dumps(t), encoding="utf-8")
    else:
        t = json.loads(t_path.read_text(encoding="utf-8"))

    return m, t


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


def build_match_dossier(
    match: dict, timeline: dict, puuid: str, items_map: dict[int, dict]
) -> str:
    info = match["info"]
    participants = info["participants"]
    by_pid = {p["participantId"]: p for p in participants}

    me = next(p for p in participants if p["puuid"] == puuid)
    my_pid = me["participantId"]
    my_team = me["teamId"]
    dur_min = info["gameDuration"] / 60.0

    allies = [p for p in participants if p["teamId"] == my_team]
    enemies = [p for p in participants if p["teamId"] != my_team]

    # Opponent in same position
    opp = next(
        (e for e in enemies if e["teamPosition"] == me["teamPosition"] and me["teamPosition"]),
        None,
    )

    # Enemy damage breakdown
    en_phys = sum(e["physicalDamageDealtToChampions"] for e in enemies)
    en_magic = sum(e["magicDamageDealtToChampions"] for e in enemies)
    en_true = sum(e["trueDamageDealtToChampions"] for e in enemies)
    en_total = max(1, en_phys + en_magic + en_true)

    # My damage taken breakdown
    taken_phys = me["physicalDamageTaken"]
    taken_magic = me["magicDamageTaken"]
    taken_true = me["trueDamageTaken"]
    taken_total = max(1, taken_phys + taken_magic + taken_true)

    def item_name(iid: int) -> str:
        return items_map.get(iid, {}).get("name", f"Item {iid}" if iid else "")

    def fmt_items(p: dict) -> str:
        names = [item_name(p[f"item{i}"]) for i in range(6) if p[f"item{i}"]]
        return ", ".join(n for n in names if n) or "Nenhum"

    # Exact team objectives from Match-V5
    teams_by_id = {t["teamId"]: t["objectives"] for t in info.get("teams", [])}
    my_obj = teams_by_id.get(my_team, {})
    en_team = 200 if my_team == 100 else 100
    en_obj = teams_by_id.get(en_team, {})

    def fmt_obj(o: dict) -> str:
        return (
            f"Torres:{o.get('tower', {}).get('kills', 0)} | "
            f"Dragões:{o.get('dragon', {}).get('kills', 0)} | "
            f"Barões:{o.get('baron', {}).get('kills', 0)} | "
            f"Vastilarvas:{o.get('horde', {}).get('kills', 0)} | "
            f"Inibidores:{o.get('inhibitor', {}).get('kills', 0)}"
        )

    # Parse timeline events
    frames = timeline["info"]["frames"]
    purchases: list[str] = []
    deaths: list[dict] = []
    objectives: list[dict] = []

    # Track enemy participation in player's deaths
    killed_me: dict[int, int] = {}
    assisted_me: dict[int, int] = {}

    for frame in frames:
        for ev in frame.get("events", []):
            etype = ev.get("type")
            ts_ms = ev.get("timestamp", 0)
            ts_min = ts_ms / 60000.0

            if etype == "ITEM_PURCHASED" and ev.get("participantId") == my_pid:
                iid = ev.get("itemId", 0)
                meta = items_map.get(iid, {})
                iname = meta.get("name", f"Item {iid}")
                # Skip consumables/trinkets for clarity if desired, keep wards/boots/components
                if iid not in (2003, 2031, 2055, 3340, 3363, 3364):
                    tag = "Fechado" if meta.get("is_completed") else "Comp"
                    g = meta.get("gold", 0)
                    g_txt = f" {g}g" if g else ""
                    purchases.append(f"{ts_min:.1f}m: {iname} [{tag}{g_txt}]")

            elif etype == "CHAMPION_KILL" and ev.get("victimId") == my_pid:
                killer_id = ev.get("killerId", 0)
                if killer_id in by_pid:
                    killed_me[killer_id] = killed_me.get(killer_id, 0) + 1
                killer = by_pid.get(killer_id, {}).get("championName", "Execução/Torre")
                assists = []
                for aid in ev.get("assistingParticipantIds", []):
                    if aid in by_pid:
                        assisted_me[aid] = assisted_me.get(aid, 0) + 1
                        assists.append(by_pid[aid]["championName"])
                pos = ev.get("position", {})
                zone = classify_map_zone(pos.get("x", 0), pos.get("y", 0))
                deaths.append(
                    {
                        "ts_ms": ts_ms,
                        "min": round(ts_min, 1),
                        "killer": killer,
                        "assists": assists,
                        "zone": zone,
                    }
                )

            elif etype in ("ELITE_MONSTER_KILL", "BUILDING_KILL"):
                objectives.append(
                    {
                        "ts_ms": ts_ms,
                        "min": round(ts_min, 1),
                        "type": etype,
                        "sub": ev.get("monsterType") or ev.get("buildingType") or "",
                        "team": ev.get("killerTeamId") or ev.get("teamId"),
                    }
                )

    # Correlate deaths with enemy objectives taken within 75s after death + chain deaths
    death_lines = []
    for idx, d in enumerate(deaths):
        near_objs = [
            f"{o['sub']}@{o['min']}m"
            for o in objectives
            if 0 <= (o["ts_ms"] - d["ts_ms"]) <= 75000
        ]
        chain = ""
        if idx > 0 and (d["ts_ms"] - deaths[idx - 1]["ts_ms"]) <= 240000:
            chain = " [CRISE: morte em cadeia <4m]"
        assist_txt = f" (+{','.join(d['assists'])})" if d["assists"] else " (solo)"
        obj_txt = f" -> Objetivos logo após: {', '.join(near_objs)}" if near_objs else ""
        death_lines.append(
            f"- {d['min']}m em [{d['zone']}] morto por {d['killer']}{assist_txt}{chain}{obj_txt}"
        )

    # Gold/CS checkpoints at 10m, 15m, 20m, 30m
    checkpoints = []
    for target_m in (10, 15, 20, 30):
        if target_m < len(frames):
            pf = frames[target_m]["participantFrames"][str(my_pid)]
            my_g = pf["totalGold"]
            my_cs = pf["minionsKilled"] + pf["jungleMinionsKilled"]
            if opp:
                opf = frames[target_m]["participantFrames"][str(opp["participantId"])]
                opp_g = opf["totalGold"]
                opp_cs = opf["minionsKilled"] + opf["jungleMinionsKilled"]
                diff_g = my_g - opp_g
                state = "NA FRENTE" if diff_g >= 300 else ("ATRÁS" if diff_g <= -300 else "EMPATE")
                checkpoints.append(
                    f"{target_m}m: {my_g}g ({state} {diff_g:+d}g vs {opp['championName']}), {my_cs} CS ({my_cs - opp_cs:+d})"
                )
            else:
                checkpoints.append(f"{target_m}m: {my_g}g, {my_cs} CS")

    lines = [
        f"=== DOSSIÊ DA PARTIDA {match['metadata']['matchId']} ===",
        f"Duração: {dur_min:.1f} min | Resultado: {'VITÓRIA' if me['win'] else 'DERROTA'} | Patch: {info['gameVersion']}",
        f"Jogador: {me['championName']} ({me['teamPosition']}) | KDA: {me['kills']}/{me['deaths']}/{me['assists']} | CS: {me['totalMinionsKilled'] + me['neutralMinionsKilled']} ({(me['totalMinionsKilled'] + me['neutralMinionsKilled'])/dur_min:.1f}/min)",
        f"Dano Causado a Campeões: {me['totalDamageDealtToChampions']:,} | Ouro: {me['goldEarned']:,}",
        f"Build Final do Jogador: {fmt_items(me)}",
        "",
        "--- OBJETIVOS EXATOS DA PARTIDA ---",
        f"Aliado: {fmt_obj(my_obj)}",
        f"Inimigo: {fmt_obj(en_obj)}",
        "",
        "--- PERFIL DE DANO DO TIME INIMIGO ---",
        f"Dano Total Inimigo: {100*en_phys/en_total:.0f}% Físico | {100*en_magic/en_total:.0f}% Mágico | {100*en_true/en_total:.0f}% Verdadeiro",
        f"Dano Recebido pelo Jogador: {100*taken_phys/taken_total:.0f}% Físico | {100*taken_magic/taken_total:.0f}% Mágico | {100*taken_true/taken_total:.0f}% Verdadeiro",
        "",
        "--- TIME ALIADO ---",
    ]
    for p in allies:
        lines.append(
            f"- {p['championName']} ({p['teamPosition']}): {p['kills']}/{p['deaths']}/{p['assists']} | Dano: {p['totalDamageDealtToChampions']:,} | Itens: {fmt_items(p)}"
        )

    # Compute 15m gold diff vs direct lane opponent for each enemy
    ally_by_pos = {a["teamPosition"]: a for a in allies if a.get("teamPosition")}
    f15 = frames[15]["participantFrames"] if len(frames) > 15 else {}

    def enemy_gold_diff_15(e: dict) -> int:
        if not f15:
            return 0
        counterpart = ally_by_pos.get(e.get("teamPosition", ""))
        if not counterpart:
            return 0
        eg = f15.get(str(e["participantId"]), {}).get("totalGold", 0)
        ag = f15.get(str(counterpart["participantId"]), {}).get("totalGold", 0)
        return eg - ag

    def threat_score(e: dict) -> float:
        pid = e["participantId"]
        km = killed_me.get(pid, 0)
        am = assisted_me.get(pid, 0)
        gd15 = enemy_gold_diff_15(e)
        dmg = e["totalDamageDealtToChampions"]
        return km * 3.5 + am * 1.5 + max(-2.0, gd15 / 600.0) + (dmg / 15000.0)

    lines.append("")
    lines.append("--- TIME INIMIGO (ORDENADO POR AMEAÇA REAL AO JOGADOR) ---")
    enemies_sorted = sorted(enemies, key=threat_score, reverse=True)
    for rank, p in enumerate(enemies_sorted, start=1):
        pid = p["participantId"]
        part_count = killed_me.get(pid, 0) + assisted_me.get(pid, 0)
        gd15 = enemy_gold_diff_15(p)
        if not f15:
            gd_txt = "N/A"
        elif gd15 >= 300:
            gd_txt = f"GANHOU LANE (+{gd15}g@15m)"
        elif gd15 <= -300:
            gd_txt = f"PERDEU LANE ({gd15}g@15m)"
        else:
            gd_txt = f"EMPATE ({gd15:+d}g@15m)"
        tag = f" [AMEAÇA REAL #{rank}]" if rank <= 2 else ""
        lines.append(
            f"- {p['championName']} ({p['teamPosition']}){tag}: {p['kills']}/{p['deaths']}/{p['assists']} | Matou/Assistiu você: {part_count}x | Ouro vs oponente: {gd_txt} | Dano: {p['totalDamageDealtToChampions']:,} (Fís:{p['physicalDamageDealtToChampions']:,} / Mág:{p['magicDamageDealtToChampions']:,}) | Tanqueou:{p['totalDamageTaken']:,} | Itens: {fmt_items(p)}"
        )

    lines.append("")
    lines.append("--- PROGRESSÃO (GOLD/CS) ---")
    lines.append(" | ".join(checkpoints) if checkpoints else "N/A")

    lines.append("")
    lines.append("--- ORDEM DE COMPRA DE ITENS DO JOGADOR ---")
    lines.append(" -> ".join(purchases[:25]))

    lines.append("")
    lines.append(f"--- TODAS AS MORTES DO JOGADOR ({len(deaths)}) ---")
    lines.extend(death_lines if death_lines else ["Nenhuma morte."])

    # Inject exact Data Dragon stats for player's items + key situational AD/defensive items
    key_item_ids = {
        me[f"item{i}"] for i in range(6) if me[f"item{i}"]
    } | {3155, 3156, 3033, 3036, 3026, 3139, 6676, 6697, 3031, 3072}
    lines.append("")
    lines.append("--- FICHA TÉCNICA DE ITENS (DATA DRAGON DO PATCH) ---")
    for iid in sorted(key_item_ids):
        meta = items_map.get(iid)
        if meta:
            lines.append(f"- {meta['name']} ({meta['gold']}g): {meta['summary']}")

    return "\n".join(lines)


def load_champion_guide(champion_name: str) -> str:
    slug = re.sub(r"([a-z])([A-Z])", r"\1_\2", champion_name).lower()
    guide_path = BASE_DIR / "knowledge" / "champions" / f"{slug}.md"
    return guide_path.read_text(encoding="utf-8") if guide_path.exists() else ""


def ask_ollama(dossier: str) -> str:
    concepts_path = BASE_DIR / "knowledge" / "lol_concepts.md"
    concepts = (
        concepts_path.read_text(encoding="utf-8") if concepts_path.exists() else ""
    )
    m_champ = re.search(r"Jogador:\s*(\w+)", dossier)
    champ_guide = load_champion_guide(m_champ.group(1)) if m_champ else ""
    guide_block = f"\nGUIA DO CAMPEÃO:\n{champ_guide}\n" if champ_guide else ""
    prompt = f"""Você é um Coach Challenger de League of Legends focado em análise situacional profunda (não dê dicas genéricas de "farme mais" ou "compre ward").
Siga ESTRITAMENTE as regras de domínio abaixo antes de responder:

{concepts}
{guide_block}

REGRAS DE PRECISÃO:
- Nunca diga que o jogador "não comprou" um item que já aparece na "Build Final do Jogador" ou na "Ordem de Compra"; se ele comprou, avalie se o TIMING (minuto) foi bom ou tardio.
- Baseie-se apenas nos fatos e números do dossiê abaixo.

Analise o dossiê real abaixo e responda em português do Brasil, de forma direta, técnica e acionável:

1. **Diagnóstico da Comp & Ameaças Reais:** Qual era a condição de vitória dos dois times e quem eram os 2 inimigos (olhando para [TOP 1 DANO] / [TOP 2 DANO] e KDA) que definiam o jogo?
2. **Análise Situacional de Build (Item por Item):** Avalie a ordem de compras e a build final diante dos itens e do perfil de dano dos inimigos. Houve erro de timing (ex: item defensivo tarde demais ou cedo demais), falta de penetração ou anti-cura?
3. **Momentos Decisivos (Mortes & Macro):** Analise o padrão das mortes (especialmente as que geraram objetivos logo em seguida) e a progressão de ouro/CS nos checkpoints. Onde o jogo virou?
4. **2 Ajustes Concretos para a Próxima Partida:** Ações específicas e mensuráveis.

DOSSIÊ:
{dossier}
"""
    payload = json.dumps(
        {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.3, "num_ctx": 8192},
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("response", "").strip()


def main():
    if len(sys.argv) < 2:
        print("Usage: analyze_match.py <MATCH_ID> [PUUID]")
        sys.exit(1)

    match_id = sys.argv[1]
    puuid = (
        sys.argv[2]
        if len(sys.argv) > 2
        else "JWXsJxwckLJGcUPvppkqRHV6P_sdtpbIHLPLiT_56Z6iQX71KXQL5XcEWIVli1IZrKDkHqjfL2jxhQ"
    )
    riot_key = os.environ.get("RIOT_API_KEY")

    ver, items_map = load_ddragon_items("pt_BR")
    match, timeline = load_match_and_timeline(match_id, riot_key)
    dossier = build_match_dossier(match, timeline, puuid, items_map)

    dossier_path = DATA_DIR / f"{match_id}_dossier.txt"
    dossier_path.write_text(dossier, encoding="utf-8")
    print(f"[Data Dragon {ver}] Dossiê salvo em {dossier_path} ({len(dossier)} chars)\n")
    print(dossier)
    print("\n" + "=" * 60)
    print(f"Chamando Ollama local ({OLLAMA_MODEL})... (0 tokens na nuvem!)")
    print("=" * 60 + "\n")
    analysis = ask_ollama(dossier)
    report_path = DATA_DIR / f"{match_id}_report.md"
    report_path.write_text(analysis, encoding="utf-8")
    print(analysis)
    print(f"\n[Salvo em {report_path}]")


if __name__ == "__main__":
    main()
