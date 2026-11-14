#!/usr/bin/env python3
"""
LoL AI Coach - Offline 20-Match Evaluator-Optimizer Benchmark (Zero Cloud Tokens).
1. Fetches up to N valid matches (or uses cached ones in data/).
2. Generates dossier + Coach report (qwen3:14b).
3. Runs Deterministic Audit + Local AI Judge (ryan-smart:14b).
4. If flags exist or score < 8, performs 1 self-correction pass with Judge feedback.
5. Writes qa_summary.md + proposed_rules.md for human review (never mutates lol_concepts.md).
"""

import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from analyze_match import (
    BASE_DIR,
    DATA_DIR,
    OLLAMA_MODEL,
    OLLAMA_URL,
    ask_ollama,
    build_match_dossier,
    fetch_json,
    load_ddragon_items,
    load_match_and_timeline,
)
from qa_judge import JUDGE_MODEL, ask_local_judge, deterministic_audit

DEFAULT_PUUID = "JWXsJxwckLJGcUPvppkqRHV6P_sdtpbIHLPLiT_56Z6iQX71KXQL5XcEWIVli1IZrKDkHqjfL2jxhQ"


def collect_match_ids(puuid: str, target: int, riot_key: str | None) -> list[str]:
    cached = sorted(
        p.name.replace("_match.json", "")
        for p in DATA_DIR.glob("*_match.json")
    )
    valid: list[str] = []

    def is_valid_match(m: dict) -> bool:
        info = m.get("info", {})
        return info.get("gameMode") == "CLASSIC" and info.get("gameDuration", 0) >= 600

    for mid in reversed(cached):
        m = json.loads((DATA_DIR / f"{mid}_match.json").read_text(encoding="utf-8"))
        if is_valid_match(m):
            valid.append(mid)
        if len(valid) >= target:
            return valid

    if riot_key and len(valid) < target:
        for start in (0, 20, 40):
            ids = fetch_json(
                f"https://americas.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids?start={start}&count=20",
                riot_key,
            )
            if not ids:
                break
            for mid in ids:
                if mid in valid:
                    continue
                try:
                    m, _ = load_match_and_timeline(mid, riot_key)
                    if is_valid_match(m):
                        valid.append(mid)
                        print(f"[FETCH] {mid} ({len(valid)}/{target})", flush=True)
                    time.sleep(0.15)
                except Exception as exc:
                    print(f"[WARN] {mid}: {exc}", flush=True)
                if len(valid) >= target:
                    return valid
    return valid


def retry_with_critique(dossier: str, prev_report: str, flags: list[str], verdict: dict) -> str:
    concepts_path = BASE_DIR / "knowledge" / "lol_concepts.md"
    concepts = concepts_path.read_text(encoding="utf-8") if concepts_path.exists() else ""
    critique = {
        "flags_python": flags,
        "errors": verdict.get("errors", []),
        "threat_accuracy": verdict.get("threat_accuracy"),
        "build_accuracy": verdict.get("build_accuracy"),
    }
    prompt = f"""Você é um Coach Challenger de League of Legends.
Seu relatório anterior teve os seguintes apontamentos da auditoria técnica:
{json.dumps(critique, ensure_ascii=False, indent=2)}

REGRAS DE DOMÍNIO:
{concepts}

Reescreva o relatório corrigindo TODOS os erros apontados acima, mantendo as 4 seções (1. Diagnóstico da Comp & Ameaças Reais, 2. Análise Situacional de Build, 3. Momentos Decisivos, 4. 2 Ajustes Concretos) e baseando-se estritamente nos fatos do dossiê.

DOSSIÊ:
{dossier}
"""
    payload = json.dumps(
        {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.2, "num_ctx": 8192},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode("utf-8")).get("response", "").strip()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=20)
    parser.add_argument("--puuid", default=DEFAULT_PUUID)
    args = parser.parse_args()

    riot_key = os.environ.get("RIOT_API_KEY")
    ver, items_map = load_ddragon_items("pt_BR")
    match_ids = collect_match_ids(args.puuid, args.target, riot_key)
    print(f"Iniciando bateria de {len(match_ids)} partidas (Patch {ver} | Coach: {OLLAMA_MODEL} | Juiz: {JUDGE_MODEL})", flush=True)

    results = []
    proposed_rules = []

    for idx, mid in enumerate(match_ids, start=1):
        t0 = time.time()
        try:
            m, tl = load_match_and_timeline(mid, riot_key)
            dossier = build_match_dossier(m, tl, args.puuid, items_map)
            (DATA_DIR / f"{mid}_dossier.txt").write_text(dossier, encoding="utf-8")

            report = ask_ollama(dossier)
            flags = deterministic_audit(dossier, report)
            verdict = ask_local_judge(dossier, report, flags)
            score = int(verdict.get("score", 0))
            retried = False

            if flags or score < 8:
                retried = True
                report = retry_with_critique(dossier, report, flags, verdict)
                flags = deterministic_audit(dossier, report)
                verdict = ask_local_judge(dossier, report, flags)
                score = int(verdict.get("score", 0))

            (DATA_DIR / f"{mid}_report.md").write_text(report, encoding="utf-8")
            rule = verdict.get("suggested_rule")
            if rule and str(rule).lower() != "null":
                proposed_rules.append({"matchId": mid, "score": score, "rule": rule})

            dt = time.time() - t0
            entry = {
                "matchId": mid,
                "score": score,
                "retried": retried,
                "flags": flags,
                "errors": verdict.get("errors", []),
                "elapsed_s": round(dt, 1),
            }
            results.append(entry)
            print(f"[{idx}/{len(match_ids)}] {mid} | Score={score}/10 | Retried={retried} | Flags={len(flags)} | {dt:.1f}s", flush=True)
        except Exception as exc:
            print(f"[{idx}/{len(match_ids)}] {mid} ERROR: {exc}", flush=True)
            results.append({"matchId": mid, "error": str(exc)})

    (DATA_DIR / "qa_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    valid_scores = [r["score"] for r in results if "score" in r]
    avg = sum(valid_scores) / max(1, len(valid_scores))
    summary_lines = [
        f"# QA Benchmark Summary ({len(valid_scores)}/{len(match_ids)} partidas)",
        f"- **Média de Score:** {avg:.2f}/10",
        f"- **Coach:** `{OLLAMA_MODEL}` | **Juiz:** `{JUDGE_MODEL}`",
        "",
        "| Match ID | Score | Retry | Flags Python | Erros do Juiz | Tempo |",
        "|---|---:|:---:|---|---|---:|",
    ]
    for r in results:
        if "error" in r:
            summary_lines.append(f"| {r['matchId']} | ERR | - | {r['error']} | - | - |")
        else:
            f_txt = "; ".join(r["flags"]) or "OK"
            e_txt = "; ".join(r["errors"][:2]) or "Nenhum"
            summary_lines.append(f"| {r['matchId']} | {r['score']}/10 | {'Sim' if r['retried'] else 'Não'} | {f_txt} | {e_txt} | {r['elapsed_s']}s |")

    (DATA_DIR / "qa_summary.md").write_text("\n".join(summary_lines), encoding="utf-8")

    rules_lines = ["# Regras Propostas pelo Juiz Local (Para Revisão Humana)", ""]
    for pr in proposed_rules:
        rules_lines.append(f"- **[{pr['matchId']} | Score {pr['score']}/10]:** {pr['rule']}")
    (DATA_DIR / "proposed_rules.md").write_text("\n".join(rules_lines), encoding="utf-8")
    print(f"\nCONCLUÍDO! Média: {avg:.2f}/10 | Resumo em {DATA_DIR / 'qa_summary.md'}", flush=True)


if __name__ == "__main__":
    main()
