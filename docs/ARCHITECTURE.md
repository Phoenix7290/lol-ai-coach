# Architecture — LoL AI Coach v2

High-level architecture, hardware boundaries, module map, IPC contract, and data flow for **LoL AI Coach v2**. Decisions behind these boundaries are recorded in [docs/adr/README.md](./adr/README.md).

---

## 1. System Topology & Data Flow

```mermaid
flowchart LR
    subgraph WIN["Windows Desktop (RTX 5070 Ti)"]
        LCU["LCU API<br/>(lockfile, read-only)"]
        LIVE["Live Client Data API<br/>https://127.0.0.1:2999"]
        TAURI["Tauri v2 Backend<br/>desktop/src-tauri/"]
        UI["Svelte 5 + Tailwind v4<br/>1080x1440 Vertical UI"]
        OLLAMA["Local Ollama<br/>127.0.0.1:11434<br/>(qwen3:8b / qwen3:14b)"]
        ONNX["ONNX Scoring Engine<br/>(deterministic fallback)"]

        LCU --> TAURI
        LIVE --> TAURI
        TAURI <-->|"IPC invoke +<br/>ollama:chunk event"| UI
        TAURI <--> OLLAMA
        TAURI <--> ONNX
    end

    subgraph G15["Dell G15 (192.168.1.220:8787) — NO LLM"]
        SYNC["lol-coach-sync<br/>FastAPI + SQLite"]
        ENV[(".env (0600)<br/>RIOT_API_KEY")]
        ENV -.-> SYNC
    end

    subgraph EXT["Official Riot / Public CDNs"]
        RIOT["Riot Match-V5 &<br/>Timeline API"]
        CDN["Data Dragon &<br/>CommunityDragon"]
    end

    subgraph COLAB["Google Colab (colab-ml-lab)"]
        ML["LightGBM Training<br/>ml/notebooks/*.ipynb"]
        EXP["winprob.onnx<br/>build_ranker.onnx"]
        ML --> EXP
    end

    TAURI -->|"GET/POST /api/v1/*"| SYNC
    SYNC --> RIOT
    SYNC --> CDN
    EXP -.->|"ml/contract.json"| ONNX
```

> **Trust boundary:** `RIOT_API_KEY` never leaves the Dell G15 container environment. The Windows client communicates only with loopback (`127.0.0.1`) Riot APIs, local Ollama, and the LAN sync proxy (`192.168.1.220:8787`), as enforced by `desktop/src-tauri/tauri.conf.json` CSP.

---

## 2. Live Coaching & Streaming Sequence

```mermaid
sequenceDiagram
    participant UI as Svelte 5 UI
    participant RS as Tauri v2 (Rust)
    participant API as Live API (:2999)
    participant SYNC as Sync Proxy (:8787)
    participant AI as Ollama (:11434)

    UI->>RS: invoke("get_live_snapshot", { demoChampion })
    RS->>API: GET /liveclientdata/allgamedata (loopback TLS)
    API-->>RS: Official game telemetry JSON
    RS->>SYNC: GET /api/v1/threats/{champ} (cached)
    SYNC-->>RS: Threat tags, counters, positioning
    RS-->>UI: LiveSnapshot (evolve math, threats, shop recs)

    UI->>RS: listen("ollama:chunk")
    UI->>RS: invoke("ask_ollama_coach", { request })
    RS->>AI: POST /api/chat (stream=true)
    loop Token stream
        AI-->>RS: partial token
        RS-->>UI: emit("ollama:chunk", { requestId, token, done: false })
    end
    RS-->>UI: emit("ollama:chunk", { requestId, done: true })
```

---

## 3. Module Map

| Area | Path | Responsibility |
| :--- | :--- | :--- |
| **Sync Proxy** | `services/sync/app/main.py` | FastAPI endpoints (`/health`, `/api/v1/meta/patch`, `/api/v1/meta/sync`, `/api/v1/threats`, `/api/v1/threats/{champion}`, `/api/v1/matches`, `/api/v1/builds/{champion}`, `/api/v1/riot/player-matches`, `/api/v1/riot/match/{match_id}`) |
| | `services/sync/app/config.py`, `db.py` | Env config and SQLite persistence (`/app/data/lol_coach.db`) |
| | `services/sync/app/match_collector.py` | Match-V5 collection using isolated `RIOT_API_KEY` |
| | `services/sync/app/patch_watcher.py` | Data Dragon / CommunityDragon patch sync (`pt_BR` items & champs) |
| | `services/sync/app/threat_seed.py` | Priority pool (`Miss Fortune`, `Kai'Sa`, `Jax`, `Trundle`) and curated threat seed |
| | `services/sync/compose.yaml`, `Dockerfile` | Containerized deployment on port `8787` (`user: "1000:1000"`) |
| **Post-Game Engine** | `engine/champions.py` | Champion mechanics & pool calibration |
| | `engine/timeline_analyzer.py` | Match-V5 timeline parsing (deaths, objectives, gold/XP diffs) |
| | `engine/dossier.py` | Deterministic post-game dossier builder |
| **ML Pipeline** | `ml/contract.json` | Canonical schema (`winprob.onnx` 16 features, `build_ranker.onnx` 18 features, blunder thresholds) |
| | `ml/features.py` | Feature extraction aligned with Match-V5 Timeline & Live API |
| | `ml/train_winprob.py`, `train_build_ranker.py` | LightGBM training & ONNX opset 15 export scripts |
| | `ml/notebooks/` | Colab notebooks (`01_train_winprob_onnx.ipynb`, `02_train_build_ranker_onnx.ipynb`) |
| | `ml/validate_offline.py` | Offline contract & sanity validation |
| **Tauri v2 Backend** | `desktop/src-tauri/src/lib.rs` | `AppState` wiring and `invoke_handler` registration |
| | `desktop/src-tauri/src/commands.rs` | IPC command handlers |
| | `desktop/src-tauri/src/lcu.rs` | Read-only LCU `lockfile` client (Champ Select & EoG) |
| | `desktop/src-tauri/src/live_api.rs` | Loopback `https://127.0.0.1:2999/liveclientdata/allgamedata` client |
| | `desktop/src-tauri/src/sync_client.rs` | HTTP client to `http://192.168.1.220:8787` |
| | `desktop/src-tauri/src/ollama.rs` | Streaming client to local Ollama (`127.0.0.1:11434`) |
| | `desktop/src-tauri/src/onnx_engine.rs` | Win-probability scoring (`onnx-runtime` feature flag + deterministic fallback) |
| | `desktop/src-tauri/src/champions.rs` | Pool calibration logic (e.g. Kai'Sa Q/W/E evolve thresholds, Trundle R) |
| **Frontend UI** | `desktop/src/app.css` | Tailwind v4 `@theme` design tokens (*Hextech Tactical*: Obsidian / Brass / Hex-Cyan) |
| | `desktop/src/lib/ipc.ts` | Typed IPC wrapper with browser-preview mock fallback |
| | `desktop/src/lib/types.ts`, `state.svelte.ts`, `poll.svelte.ts` | TypeScript contracts and Svelte 5 rune stores/polling |
| | `desktop/src/views/ChampSelect.svelte` | Team columns, gameplan, recommendations, rune plan |
| | `desktop/src/views/Live.svelte` | Glance strip, Kai'Sa evolve, shop now, threat cards, safe alerts, auto-coach |
| | `desktop/src/views/PostGame.svelte` | WinProb chart, death heatmap, item-timing audit, pool progression |
| **Tests** | `tests/` | `test_engine_dossier.py`, `test_ml_pipeline.py`, `test_sync_api.py` |
| **Legacy (v1)** | `server.py`, `ui/index.html`, `analyze_match.py`, `batch_eval.py`, `qa_judge.py` | Original zero-dependency web/CLI prototype |

---

## 4. Tauri v2 IPC Contract

Commands registered in `desktop/src-tauri/src/lib.rs` and wrapped 1:1 in `desktop/src/lib/ipc.ts`:

| Command | Arguments | Return / Event | Purpose |
| :--- | :--- | :--- | :--- |
| `get_system_status` | *(none)* | `SystemStatus` | Health of LCU, Live API, Sync proxy, Ollama, ONNX, and mode |
| `set_mode` | `{ mode }` | `SystemStatus` | Switch between `demo` and live modes |
| `get_demo_scenarios` | *(none)* | `string[]` | Available pool scenarios for offline preview |
| `get_champ_select_state` | `{ demoChampion }` | `ChampSelectState` | Read-only Champ Select state (respecting Ranked anonymity) |
| `get_live_snapshot` | `{ demoChampion }` | `LiveSnapshot` | Real-time telemetry, evolve math, threats, shop advice |
| `get_post_game_dossier` | `{ matchId }` | `PostGameDossier` | WinProb curve, blunder markers, death heatmap, timing audit |
| `ask_ollama_coach` | `{ request }` | `string` + event `ollama:chunk` | Streams local LLM coaching tokens (`qwen3:8b` / `qwen3:14b`) |
| `score_winprob` | `{ features }` | `WinProbScore` | Scores 16-feature vector (`ml/contract.json`) |
| `get_sync_threats` | *(none)* | `ChampionThreatProfile[]` | Fetches dynamic threat matrix from Dell G15 proxy |

---

## 5. ML Contract Summary (`ml/contract.json`)

- **`winprob.onnx`** (LightGBM binary classification, opset 15): input `features` `float32[batch, 16]` (`ally_minus_enemy` diffs including gold, XP, CS, kills, deaths, towers, inhibs, dragons, barons, heralds, voidgrubs, elder, dragon soul, avg level, alive diff). Thresholds: inaccuracy `<= -0.05`, blunder `<= -0.10`, key play `>= +0.08`.
- **`build_ranker.onnx`** (LightGBM regression ranking, opset 15): input `features` `float32[batch, 18]` (champion ID, minute, gold ratio, enemy AD/AP/true shares, enemy threat-tag fractions, candidate item metadata).
