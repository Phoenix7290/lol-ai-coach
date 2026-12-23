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

from engine.dossier import build_dossier_v2_data, render_dossier_v2
from engine.timeline_analyzer import classify_map_zone as _classify_map_zone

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
    return _classify_map_zone(x, y)


def build_match_dossier_v2(
    match: dict, timeline: dict, puuid: str, items_map: dict[int, dict]
) -> dict:
    """Return structured Post-Game Dossier v2 dict."""
    return build_dossier_v2_data(match, timeline, puuid, items_map)


def build_match_dossier(
    match: dict, timeline: dict, puuid: str, items_map: dict[int, dict]
) -> str:
    """Build Post-Game Dossier v2 formatted text (backward-compatible signature)."""
    data = build_dossier_v2_data(match, timeline, puuid, items_map)
    return render_dossier_v2(data, items_map)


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
