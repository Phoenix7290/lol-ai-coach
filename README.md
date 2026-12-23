# LoL AI Coach v2

![Vanguard Safe](https://img.shields.io/badge/Vanguard-100%25_Compliant-12c3ba?style=flat-square)
![Platform](https://img.shields.io/badge/Desktop-Tauri_v2_%2B_Svelte_5-c8a35a?style=flat-square)
![AI](https://img.shields.io/badge/Inference-Local_Ollama_%2B_ONNX-34e4d8?style=flat-square)

Vanguard-safe League of Legends coaching companion designed for a **vertical 2nd monitor (1080×1440)**, combining real-time situational coaching, Champ Select planning, and post-game **"Stockfish do LoL"** blunder & death-heatmap review.

- **Architecture:** [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)
- **ADRs:** [docs/adr/README.md](./docs/adr/README.md)
- **Agent & Compliance Rules:** [AGENTS.md](./AGENTS.md)
- **Security & ToS Audit:** [SECURITY.md](./SECURITY.md)

---

## Vanguard & Riot ToS Red Lines

This project enforces strict architectural boundaries to remain safe with Riot Vanguard and the Riot Terms of Service:

- **Zero memory reading, injection, or MITM:** no `ReadProcessMemory`, no DLL/DirectX/Vulkan/OpenGL hooks, no packet sniffing.
- **Zero hidden live info:** no Fog-of-War tracking (or live OCR), no automatic enemy Flash/Summoner/Ultimate cooldown timers, no unspotted jungle timers, no Ranked Champ Select de-anonymization.
- **Zero gameplay automation:** no auto-buy, auto-dodge, auto-smite, macros, or simulated inputs.
- **Zero `RIOT_API_KEY` in client builds:** the API key lives exclusively in the isolated backend `.env` on the Dell G15 proxy.

Allowed sources only: **LCU API** (read-only `lockfile`), **Live Client Data API** (`https://127.0.0.1:2999/liveclientdata/allgamedata`), **Match-V5 / Timeline** (via backend proxy), **Data Dragon / CommunityDragon**, and **Replay API** (strictly post-game).

---

## Hardware Split

| Node | Role | Stack / Endpoint |
| :--- | :--- | :--- |
| **Windows Desktop (RTX 5070 Ti)** | Primary companion, local AI & scoring | Tauri v2 + Svelte 5 UI, local Ollama (`qwen3:8b` live / `qwen3:14b` post-game), ONNX inference |
| **Dell G15 (`192.168.1.220:8787`)** | Always-on sync proxy & static truth (NO LLM) | `services/sync/` (FastAPI + SQLite in Docker Compose, isolated `RIOT_API_KEY`) |
| **Google Colab (`colab-ml-lab`)** | Offline tabular ML training | `ml/notebooks/` (LightGBM → ONNX opset 15 export) |

---

## Calibrated Features

- **Champion Pool (deep calibration):** `Miss Fortune`, `Kai'Sa` (exact Q/W/E evolve thresholds), `Jax`, `Trundle` (`R` Subjugate target analysis).
- **Dynamic Enemy Threat Matrix (~170 champions):** archetype, damage profile, special threat tags, counter-items, and positioning rules.
- **Post-Game "Stockfish do LoL":** win-probability curve, blunder/inaccuracy/key-play delta markers, death heatmap with damage-received breakdown, and item-timing audit.

---

## Quickstart

### 1. Sync Backend (Dell G15 — `192.168.1.220:8787`)

```bash
cd services/sync
cp .env.example .env   # chmod 600 .env and set RIOT_API_KEY on the backend host only
docker compose up -d --build
curl -sf http://192.168.1.220:8787/health
```

### 2. ML Pipeline (Google Colab / Local Validation)

Train `winprob.onnx` and `build_ranker.onnx` using the notebooks in `ml/notebooks/` (`01_train_winprob_onnx.ipynb`, `02_train_build_ranker_onnx.ipynb`).

```bash
pip install -r ml/requirements.txt
python3 -m ml.validate_offline
```

See [ml/contract.json](./ml/contract.json) for exact input shapes, feature indices, and blunder thresholds.

### 3. Desktop Companion (Tauri v2 + Svelte 5)

Prerequisites: **Node.js**, **Rust / Cargo**, **Ollama** (`ollama pull qwen3:8b && ollama pull qwen3:14b`).

```bash
cd desktop
npm install
npm run check          # Svelte 5 + TypeScript typecheck
npm run build          # Production frontend bundle -> desktop/dist/
npm run tauri dev      # Launch desktop window (or npm run tauri build)
```

> **Preview / Demo Mode:** Running `npm run dev` in a browser works without the Tauri runtime via built-in mock fallbacks in `desktop/src/lib/ipc.ts`.

---

## Verification & Tests

```bash
# Python unit/integration tests (engine, ML pipeline, sync API)
uv run --no-project --with pytest --with numpy --with fastapi --with httpx python -m pytest

# Desktop frontend check & build
cd desktop && npm run check && npm run build

# Rust backend check & tests
cd desktop/src-tauri && cargo check && cargo test --lib
```

---

## Legacy CLI / Web UI (v1)

The original zero-dependency v1 web companion remains available at the repo root (`server.py`, `ui/index.html`, `analyze_match.py`, `batch_eval.py`, `qa_judge.py`) for standalone Python experiments.
