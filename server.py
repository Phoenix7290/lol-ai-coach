#!/usr/bin/env python3
"""
LoL AI Coach - Local Web Server for Windows 2nd Monitor (Live/Replay + Post-Game).
Zero external dependencies (Python 3.10+ stdlib only).
"""

import json
import os
import ssl
import urllib.error
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from analyze_match import (
    DATA_DIR,
    OLLAMA_MODEL,
    OLLAMA_URL,
    ask_ollama,
    build_match_dossier,
    load_ddragon_items,
    load_match_and_timeline,
)

BASE_DIR = Path(__file__).resolve().parent
UI_DIR = BASE_DIR / "ui"
LIVE_API_URL = "https://127.0.0.1:2999/liveclientdata/allgamedata"
SSL_NO_VERIFY = ssl._create_unverified_context()

# Cache Data Dragon items in memory on startup
DD_VERSION, DD_ITEMS = load_ddragon_items("pt_BR")


def fetch_live_client_data() -> dict:
    req = urllib.request.Request(LIVE_API_URL)
    with urllib.request.urlopen(req, context=SSL_NO_VERIFY, timeout=2.0) as resp:
        return json.loads(resp.read().decode("utf-8"))


def summarize_live_state(live: dict) -> dict:
    active = live.get("activePlayer", {})
    all_players = live.get("allPlayers", [])
    game_stats = live.get("gameData", {})
    my_name = active.get("summonerName", "")

    me = next((p for p in all_players if p.get("summonerName") == my_name), None)
    my_team = me.get("team") if me else "ORDER"

    allies = []
    enemies = []
    for p in all_players:
        items = [
            it.get("displayName", "")
            for it in p.get("items", [])
            if it.get("itemID", 0) not in (2003, 2031, 3340, 3363, 3364)
        ]
        entry = {
            "champion": p.get("championName"),
            "position": p.get("position") or "-",
            "level": p.get("level", 1),
            "kda": f"{p.get('scores', {}).get('kills', 0)}/{p.get('scores', {}).get('deaths', 0)}/{p.get('scores', {}).get('assists', 0)}",
            "cs": p.get("scores", {}).get("creepScore", 0),
            "items": items,
            "isDead": p.get("isDead", False),
        }
        if p.get("team") == my_team:
            allies.append(entry)
        else:
            enemies.append(entry)

    return {
        "gameTimeMin": round(game_stats.get("gameTime", 0) / 60.0, 1),
        "gameMode": game_stats.get("gameMode", ""),
        "myChampion": me.get("championName") if me else "?",
        "currentGold": int(active.get("currentGold", 0)),
        "isDead": me.get("isDead", False) if me else False,
        "allies": allies,
        "enemies": enemies,
    }


def ask_ollama_live(summary: dict) -> str:
    concepts_path = BASE_DIR / "knowledge" / "lol_concepts.md"
    concepts = concepts_path.read_text(encoding="utf-8") if concepts_path.exists() else ""
    prompt = f"""Você é um Coach Challenger de LoL dando uma dica RÁPIDA em tempo real (para o jogador ler em 5 segundos no 2º monitor).
Siga estas regras:
{concepts}

Estado atual da partida ({summary['gameTimeMin']} min):
- Seu Campeão: {summary['myChampion']} | Ouro disponível na base: {summary['currentGold']}g
- Aliados: {json.dumps(summary['allies'], ensure_ascii=False)}
- Inimigos e Itens atuais: {json.dumps(summary['enemies'], ensure_ascii=False)}

Responda em no máximo 4 linhas curtas:
1) Maior ameaça inimiga AGORA (pelo KDA/itens).
2) O que comprar com {summary['currentGold']}g (ou próximo item alvo + item defensivo situacional se precisar).
3) Posicionamento/foco na próxima luta.
"""
    model = os.environ.get("OLLAMA_LIVE_MODEL", "qwen3:8b")
    payload = json.dumps(
        {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.2, "num_ctx": 4096},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8")).get("response", "").strip()


class CoachHandler(BaseHTTPRequestHandler):
    def _send_json(self, data: dict | list, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html_path: Path) -> None:
        body = html_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        pass  # Keep console clean

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_html(UI_DIR / "index.html")
            return

        if parsed.path == "/api/matches":
            reports = sorted(DATA_DIR.glob("*_match.json"), reverse=True)
            items = []
            for p in reports:
                mid = p.name.replace("_match.json", "")
                items.append(
                    {
                        "matchId": mid,
                        "hasReport": (DATA_DIR / f"{mid}_report.md").exists(),
                    }
                )
            self._send_json({"patch": DD_VERSION, "model": OLLAMA_MODEL, "matches": items})
            return

        if parsed.path == "/api/match":
            qs = parse_qs(parsed.query)
            mid = qs.get("id", [""])[0]
            if not mid:
                self._send_json({"error": "Missing id"}, 400)
                return
            dossier_p = DATA_DIR / f"{mid}_dossier.txt"
            report_p = DATA_DIR / f"{mid}_report.md"
            self._send_json(
                {
                    "matchId": mid,
                    "dossier": dossier_p.read_text(encoding="utf-8") if dossier_p.exists() else "",
                    "report": report_p.read_text(encoding="utf-8") if report_p.exists() else "",
                }
            )
            return

        if parsed.path == "/api/live":
            try:
                raw = fetch_live_client_data()
                self._send_json({"online": True, "summary": summarize_live_state(raw)})
            except Exception as exc:
                self._send_json({"online": False, "reason": str(exc)})
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}

        if parsed.path == "/api/live/coach":
            try:
                raw = fetch_live_client_data()
                summary = summarize_live_state(raw)
                tip = ask_ollama_live(summary)
                self._send_json({"tip": tip, "summary": summary})
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)
            return

        if parsed.path == "/api/match/analyze":
            mid = body.get("matchId", "").strip()
            puuid = body.get(
                "puuid",
                "JWXsJxwckLJGcUPvppkqRHV6P_sdtpbIHLPLiT_56Z6iQX71KXQL5XcEWIVli1IZrKDkHqjfL2jxhQ",
            )
            riot_key = body.get("riotKey") or os.environ.get("RIOT_API_KEY")
            if not mid:
                self._send_json({"error": "matchId required"}, 400)
                return
            try:
                match, timeline = load_match_and_timeline(mid, riot_key)
                dossier = build_match_dossier(match, timeline, puuid, DD_ITEMS)
                (DATA_DIR / f"{mid}_dossier.txt").write_text(dossier, encoding="utf-8")
                report = ask_ollama(dossier)
                (DATA_DIR / f"{mid}_report.md").write_text(report, encoding="utf-8")
                self._send_json({"matchId": mid, "dossier": dossier, "report": report})
            except Exception as exc:
                self._send_json({"error": str(exc)}, 500)
            return

        self.send_error(HTTPStatus.NOT_FOUND)


def main() -> None:
    host = os.environ.get("COACH_HOST", "127.0.0.1")
    port = int(os.environ.get("COACH_PORT", "8765"))
    print(f"LoL AI Coach rodando em http://{host}:{port} (Data Dragon {DD_VERSION})")
    ThreadingHTTPServer((host, port), CoachHandler).serve_forever()


if __name__ == "__main__":
    main()
