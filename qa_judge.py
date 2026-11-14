#!/usr/bin/env python3
"""
LoL AI Coach - Automated QA Validator & Local LLM Judge (Zero Cloud Tokens).
Audits generated match reports against deterministic dossier facts + LoL rules.
"""

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
JUDGE_MODEL = os.environ.get("OLLAMA_JUDGE_MODEL", "ryan-smart:14b")


def deterministic_audit(dossier: str, report: str) -> list[str]:
    """Fast, zero-token rule checks against dossier facts."""
    flags: list[str] = []
    rep_low = report.lower()

    # Extract final build line
    m_build = re.search(r"Build Final do Jogador:\s*(.+)", dossier)
    final_items = (
        [i.strip().lower() for i in m_build.group(1).split(",") if i.strip()]
        if m_build
        else []
    )

    for item in final_items:
        if len(item) < 4:
            continue
        if f"não comprou {item}" in rep_low or f"faltou {item}" in rep_low:
            flags.append(
                f"CONTRADIÇÃO: relatório disse que não comprou '{item}', mas ele está na Build Final."
            )

    # Check player class vs nonsense recommendations
    m_champ = re.search(r"Jogador:\s*(\w+)", dossier)
    champ = m_champ.group(1) if m_champ else ""
    if champ in ("MissFortune", "Tristana", "Jinx", "Caitlyn", "Lucian"):
        if "item de dano mágico" in rep_low or "compre ap" in rep_low:
            flags.append(f"ERRO DE CLASSE: sugeriu dano mágico/AP para ADC físico ({champ}).")
    if champ in ("Jax", "Trundle", "Renekton", "Darius"):
        if "gume do infinito" in rep_low and "inimig" not in rep_low:
            flags.append(f"SUSPEITA DE CLASSE: mencionou Gume do Infinito para bruiser ({champ}).")

    if "antes de 15m" in rep_low and "2º item" in rep_low:
        flags.append("TIMING IRREAL: exigiu 2º item fechado antes de 15 minutos.")

    return flags


def ask_local_judge(dossier: str, report: str, flags: list[str]) -> dict:
    prompt = f"""Você é um Auditor Técnico Sênior de League of Legends.
Sua função é revisar o RELATÓRIO gerado por outro modelo comparando-o com os FATOS DO DOSSIÊ.

ALERTAS AUTOMÁTICOS DO VALIDADOR PYTHON:
{json.dumps(flags, ensure_ascii=False) if flags else "Nenhum alerta automático."}

FATOS DO DOSSIÊ:
{dossier}

RELATÓRIO PARA AUDITAR:
{report}

Responda APENAS em JSON válido (sem markdown extra) com este formato exato:
{{
  "score": <inteiro de 0 a 10>,
  "threat_accuracy": "<ok ou erro: explique se identificou a ameaça real corretamente>",
  "build_accuracy": "<ok ou erro: explique se a análise de build/preços/classe faz sentido>",
  "errors": ["lista curta de erros factuais ou lógicos encontrados"],
  "suggested_rule": "<1 regra curta para adicionar em lol_concepts.md que evitaria esse erro, ou null se nota >= 9>"
}}"""

    payload = json.dumps(
        {
            "model": JUDGE_MODEL,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.1, "num_ctx": 8192},
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        raw = json.loads(resp.read().decode("utf-8")).get("response", "{}")
        return json.loads(raw)


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: qa_judge.py <MATCH_ID> [MATCH_ID ...]")
        sys.exit(1)

    for mid in sys.argv[1:]:
        d_path = DATA_DIR / f"{mid}_dossier.txt"
        r_path = DATA_DIR / f"{mid}_report.md"
        if not d_path.exists() or not r_path.exists():
            print(f"[SKIP] {mid}: dossier ou report ausente.")
            continue
        dossier = d_path.read_text(encoding="utf-8")
        report = r_path.read_text(encoding="utf-8")
        flags = deterministic_audit(dossier, report)
        verdict = ask_local_judge(dossier, report, flags)
        print(f"\n=== QA AUDIT {mid} (Juiz: {JUDGE_MODEL}) ===")
        print(f"Flags Python: {flags or 'OK'}")
        print(json.dumps(verdict, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
