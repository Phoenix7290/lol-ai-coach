#!/usr/bin/env python3
"""
LoL AI Coach - Local Web Server for Windows 2nd Monitor (Live/Replay + Post-Game).
Zero external dependencies (Python 3.10+ stdlib only).
"""

import json
import os
import ssl
import threading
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
    load_champion_guide,
    load_ddragon_items,
    load_match_and_timeline,
)

BASE_DIR = Path(__file__).resolve().parent
UI_DIR = BASE_DIR / "ui"
LIVE_API_URL = "https://127.0.0.1:2999/liveclientdata/allgamedata"
SSL_NO_VERIFY = ssl._create_unverified_context()

# Cache Data Dragon items in memory on startup
DD_VERSION, DD_ITEMS = load_ddragon_items("pt_BR")

# Exact pt-BR shop catalog IDs for instant gold-based recommendations
SHOP_CATALOG = {
    "refil": (2031, "Poção com Refil", 150),
    "botas": (1001, "Botas", 300),
    "espada_longa": (1036, "Espada Longa", 350),
    "manto_mr": (1033, "Manto Anula-Magia", 400),
    "abatedora": (1083, "Abatedora", 450),
    "capa_crit": (1018, "Capa da Agilidade", 600),
    "carrasco": (3123, "Chamado do Carrasco", 800),
    "picareta": (1037, "Picareta", 875),
    "cetro": (1053, "Cetro Vampírico", 900),
    "punhal": (3134, "Punhal Serrilhado", 1000),
    "gpc": (1038, "Espada G. p. C.", 1300),
    "hexdrinker": (3155, "Hexdrinker", 1300),
}
BOOTS_IDS = {1001, 3006, 3009, 3020, 3047, 3111, 3117, 3158}

# In-memory live match tracker (tilt / chain deaths + Break Time auto-trigger)
_TRACKER_LOCK = threading.Lock()
_LIVE_TRACKER = {
    "last_game_time": 0.0,
    "last_hp_ratio": 1.0,
    "last_item_sig": (),
    "last_fountain_trigger": -10.0,
    "was_dead": False,
    "death_timestamps": [],
    "auto_tip": "",
    "auto_tip_time": None,
    "auto_tip_reason": "",
    "auto_running": False,
}


def compute_shop_options(gold: int, my_item_ids: set[int], game_time_min: float) -> list[dict]:
    """Deterministic, 0ms shop options based on current gold in pocket."""
    has_boots = bool(my_item_ids & BOOTS_IDS)
    has_refill = 2031 in my_item_ids
    opts: list[dict] = []

    def bundle(keys: list[str], tag: str) -> dict:
        items = []
        total = 0
        for k in keys:
            iid, name, cost = SHOP_CATALOG[k]
            items.append({"id": iid, "name": name, "cost": cost})
            total += cost
        return {"items": items, "totalCost": total, "tag": tag}

    if gold < 300:
        if not has_refill and gold >= 150:
            opts.append(bundle(["refil"], "Sustento barato na lane"))
        return opts

    if gold >= 1300:
        opts.append(bundle(["gpc"], "Maior AD bruto (Sedenta / Gume)"))
        if not has_boots:
            opts.append(bundle(["punhal", "botas"], "Letalidade + Mobilidade (Coletora / Húbris)"))
        else:
            opts.append(bundle(["punhal", "espada_longa"], "Letalidade + Dano (1350g)" if gold >= 1350 else "Letalidade"))
        if game_time_min >= 10.0:
            opts.append(bundle(["hexdrinker"], "Situacional contra burst AP"))
        return opts

    if gold >= 1000:
        if not has_boots and gold >= 1300:
            opts.append(bundle(["punhal", "botas"], "Letalidade + Botas"))
        else:
            opts.append(bundle(["punhal"], "Melhor pico de Letalidade (Coletora / Húbris)"))
        if gold >= 1150 and not has_refill:
            opts.append(bundle(["punhal", "refil"], "Letalidade + Sustento"))
        if not has_boots and gold >= 1175:
            opts.append(bundle(["picareta", "botas"], "AD + Mobilidade"))
        else:
            opts.append(bundle(["cetro"], "Roubo de Vida (caminho Sedenta)"))
        return opts

    if gold >= 875:
        opts.append(bundle(["cetro"] if gold >= 900 else ["picareta"], "Sustento (Sedenta)" if gold >= 900 else "Dano base (Gume / Coletora)"))
        opts.append(bundle(["espada_longa", "espada_longa"], "2x Espada Longa (700g) para fechar Punhal"))
        if gold >= 800:
            opts.append(bundle(["carrasco"], "Anti-Cura situacional (Soraka / Swain / Yuumi)"))
        return opts

    if gold >= 500:
        if gold >= 700:
            opts.append(bundle(["espada_longa", "espada_longa"], "Acelera Punhal Serrilhado / Húbris"))
        if not has_refill:
            opts.append(bundle(["espada_longa", "refil"], "Dano + Sustento na volta"))
        if not has_boots and gold >= 650:
            opts.append(bundle(["espada_longa", "botas"], "Dano + Mobilidade"))
        if game_time_min < 12.0:
            opts.append(bundle(["abatedora"], "Farm / Ouro extra se lane travada"))
        return opts

    # 300g - 499g
    if gold >= 450 and game_time_min < 12.0:
        opts.append(bundle(["abatedora"], "Farm / Ouro extra (450g)"))
    if gold >= 400:
        opts.append(bundle(["manto_mr"], "Situacional contra poke/double AP"))
    if gold >= 350:
        opts.append(bundle(["espada_longa"], "Padrão de AD (350g)"))
    if not has_boots:
        opts.append(bundle(["botas"], "Mobilidade para desviar de skillshots"))
    return opts


def fetch_live_client_data() -> dict:
    req = urllib.request.Request(LIVE_API_URL)
    with urllib.request.urlopen(req, context=SSL_NO_VERIFY, timeout=2.0) as resp:
        return json.loads(resp.read().decode("utf-8"))


def summarize_live_state(live: dict) -> dict:
    active = live.get("activePlayer", {})
    all_players = live.get("allPlayers", [])
    game_stats = live.get("gameData", {})
    my_name = active.get("summonerName", "")
    stats = active.get("championStats", {})
    cur_hp = float(stats.get("currentHealth", 0))
    max_hp = max(1.0, float(stats.get("maxHealth", 1)))

    me = next((p for p in all_players if p.get("summonerName") == my_name), None)
    my_team = me.get("team") if me else "ORDER"

    allies = []
    enemies = []
    my_item_ids: set[int] = set()
    my_item_sig: list[int] = []

    for p in all_players:
        raw_items = p.get("items", [])
        items = [
            {"id": it.get("itemID", 0), "name": it.get("displayName", "")}
            for it in raw_items
            if it.get("itemID", 0) not in (2003, 3340, 3363, 3364)
        ]
        if p is me:
            my_item_ids = {it.get("itemID", 0) for it in raw_items}
            my_item_sig = sorted(it.get("itemID", 0) for it in raw_items)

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

    gt_min = round(game_stats.get("gameTime", 0) / 60.0, 1)
    gold = int(active.get("currentGold", 0))
    return {
        "gameTimeMin": gt_min,
        "gameMode": game_stats.get("gameMode", ""),
        "myChampion": me.get("championName") if me else "?",
        "currentGold": gold,
        "hpRatio": round(cur_hp / max_hp, 3),
        "isDead": me.get("isDead", False) if me else False,
        "myItemIds": sorted(my_item_ids),
        "myItemSig": tuple(my_item_sig),
        "shopOptions": compute_shop_options(gold, my_item_ids, gt_min),
        "allies": allies,
        "enemies": enemies,
    }


def ask_ollama_live(summary: dict) -> str:
    concepts_path = BASE_DIR / "knowledge" / "lol_concepts.md"
    concepts = concepts_path.read_text(encoding="utf-8") if concepts_path.exists() else ""
    champ_guide = load_champion_guide(summary.get("myChampion", ""))
    guide_block = f"\nGUIA DO CAMPEÃO ({summary.get('myChampion')}):\n{champ_guide}\n" if champ_guide else ""

    shop_txt = json.dumps(summary.get("shopOptions", []), ensure_ascii=False)
    enemies_txt = json.dumps(
        [{k: v for k, v in e.items() if k != "isDead"} for e in summary["enemies"]],
        ensure_ascii=False,
    )

    prompt = f"""Você é um Coach Challenger de LoL dando uma dica RÁPIDA de "Break Time" em português do Brasil (pt-BR), para o jogador ler em 5 segundos no 2º monitor.
USE SEMPRE NOMES DE ITENS EM PORTUGUÊS (pt-BR).
{concepts}
{guide_block}
Estado atual ({summary['gameTimeMin']} min):
- Seu Campeão: {summary['myChampion']} | Ouro no bolso: {summary['currentGold']}g
- Opções que cabem no bolso AGORA: {shop_txt}
- Inimigos e Itens atuais: {enemies_txt}

Responda em no máximo 4 linhas curtas e diretas:
1) Rota de Build ideal para esta comp (ex.: Crítico vs Letalidade) e Maior Ameaça inimiga AGORA.
2) O QUE COMPRAR AGORA com {summary['currentGold']}g (escolha a melhor opção da lista acima ou próximo item alvo).
3) Foco tático nos próximos 2 minutos.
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


def _run_auto_live_coach(summary: dict, reason: str) -> None:
    try:
        tip = ask_ollama_live(summary)
        with _TRACKER_LOCK:
            _LIVE_TRACKER["auto_tip"] = tip
            _LIVE_TRACKER["auto_tip_time"] = summary["gameTimeMin"]
            _LIVE_TRACKER["auto_tip_reason"] = reason
    except Exception as exc:
        with _TRACKER_LOCK:
            _LIVE_TRACKER["auto_tip"] = f"[Erro auto-coach]: {exc}"
    finally:
        with _TRACKER_LOCK:
            _LIVE_TRACKER["auto_running"] = False


def update_live_tracker(summary: dict) -> dict:
    gt = summary["gameTimeMin"]
    is_dead = summary["isDead"]
    hp_ratio = summary.get("hpRatio", 1.0)
    item_sig = summary.get("myItemSig", ())
    gold = summary["currentGold"]
    trigger_reason = ""

    with _TRACKER_LOCK:
        # Reset if a new match or replay started
        if gt + 0.5 < _LIVE_TRACKER["last_game_time"]:
            _LIVE_TRACKER["death_timestamps"] = []
            _LIVE_TRACKER["was_dead"] = False
            _LIVE_TRACKER["auto_tip"] = ""
            _LIVE_TRACKER["auto_tip_time"] = None
            _LIVE_TRACKER["auto_tip_reason"] = ""
            _LIVE_TRACKER["last_fountain_trigger"] = -10.0
            _LIVE_TRACKER["last_item_sig"] = item_sig

        _LIVE_TRACKER["last_game_time"] = gt

        # 1. Death transition (False -> True)
        if is_dead and not _LIVE_TRACKER["was_dead"]:
            _LIVE_TRACKER["death_timestamps"].append(gt)
            trigger_reason = "Morte"

        # 2. Fountain rapid heal (Recall landed in base)
        elif (
            not is_dead
            and (hp_ratio - _LIVE_TRACKER["last_hp_ratio"]) >= 0.12
            and gold >= 450
            and (gt - _LIVE_TRACKER["last_fountain_trigger"]) >= 0.4
        ):
            _LIVE_TRACKER["last_fountain_trigger"] = gt
            trigger_reason = "Base/Fonte"

        # 3. Item bought in shop while still holding >= 350g
        elif (
            _LIVE_TRACKER["last_item_sig"]
            and item_sig != _LIVE_TRACKER["last_item_sig"]
            and gold >= 350
        ):
            trigger_reason = "Compra na Loja"

        _LIVE_TRACKER["was_dead"] = is_dead
        _LIVE_TRACKER["last_hp_ratio"] = hp_ratio
        _LIVE_TRACKER["last_item_sig"] = item_sig

        should_run = bool(trigger_reason) and not _LIVE_TRACKER["auto_running"]
        if should_run:
            _LIVE_TRACKER["auto_running"] = True

        deaths = _LIVE_TRACKER["death_timestamps"]
        chain_alert = len(deaths) >= 2 and (deaths[-1] - deaths[-2]) <= 4.0
        alerts = []
        if chain_alert:
            alerts.append(
                f"CABEÇA QUENTE: {len(deaths)} mortes (últimas duas em {deaths[-2]}m e {deaths[-1]}m). Respire, evite jungle sem visão!"
            )
        if gold >= 1500 and not is_dead:
            alerts.append(
                f"OURO PARADO: {gold}g no bolso — procure um recall antes do próximo objetivo."
            )

        state = {
            "alerts": alerts,
            "deathTimestamps": list(deaths),
            "autoTip": _LIVE_TRACKER["auto_tip"],
            "autoTipTime": _LIVE_TRACKER["auto_tip_time"],
            "autoTipReason": _LIVE_TRACKER["auto_tip_reason"],
            "autoRunning": _LIVE_TRACKER["auto_running"],
        }

    if should_run:
        threading.Thread(
            target=_run_auto_live_coach, args=(summary, trigger_reason), daemon=True
        ).start()

    return state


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
        pass

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_html(UI_DIR / "index.html")
            return

        if parsed.path == "/api/matches":
            reports = sorted(DATA_DIR.glob("*_match.json"), reverse=True)
            items = [
                {
                    "matchId": p.name.replace("_match.json", ""),
                    "hasReport": (DATA_DIR / f"{p.name.replace('_match.json', '')}_report.md").exists(),
                }
                for p in reports
            ]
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
                summary = summarize_live_state(raw)
                tracker = update_live_tracker(summary)
                # Remove internal tuple before JSON serialization
                summary.pop("myItemSig", None)
                self._send_json(
                    {"online": True, "patch": DD_VERSION, "summary": summary, "tracker": tracker}
                )
            except Exception as exc:
                self._send_json({"online": False, "patch": DD_VERSION, "reason": str(exc)})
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
                summary.pop("myItemSig", None)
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
