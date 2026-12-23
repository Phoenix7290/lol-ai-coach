# AGENTS.md — LoL AI Coach v2 (Context Map & Vanguard Guardrails)

> Personal LoL coaching companion (`ryanslx`): Windows (RTX 5070 Ti) + Dell G15 (`192.168.1.220:8787`) + Google Colab (`colab-ml-lab`).

## Vanguard & Riot ToS Red Lines (ABSOLUTE BLOCK)

Refuse and block any change that introduces:
- Memory reading (`ReadProcessMemory`, `OpenProcess`), DLL/DirectX/Vulkan/OpenGL hooks, internal overlays, or packet sniffing/MITM.
- Hidden live info: Fog-of-War tracking (incl. live OCR), automatic enemy Flash/Summoner/Ult timers, unspotted jungle timers, or Ranked Champ Select de-anonymization.
- Gameplay/input automation: auto-buy, auto-dodge, auto-smite, combo macros, orbwalker, or simulated clicks/keys.
- `RIOT_API_KEY` inside client bundles (`.exe` / Tauri), source code, logs, or Git (must live only in isolated backend `.env`).

**Allowed Data Sources:** LCU API (read-only `lockfile`), Live Client Data API (`https://127.0.0.1:2999/liveclientdata/allgamedata`), Match-V5 + Timeline (via sync proxy), Data Dragon / CommunityDragon, and Replay API (`:2999/replay/`) strictly post-game.

## Commands

- **Tests (Python):** `uv run --no-project --with pytest --with numpy --with fastapi --with httpx python -m pytest`
- **Sync Backend:** `cd services/sync && docker compose up -d --build` (health: `curl -sf http://192.168.1.220:8787/health`)
- **Desktop Check & Build:** `cd desktop && npm run check && npm run build`
- **Tauri Dev / Check:** `cd desktop/src-tauri && cargo check && cargo test --lib`
- **ML Validation:** `python3 -m ml.validate_offline` (train in Colab notebooks under `ml/notebooks/`)

## Repository Layout

- `services/sync/` — FastAPI Match-V5/patch/threat proxy (runs on Dell G15, no LLM, holds `RIOT_API_KEY`)
- `engine/` — Deterministic Python post-game analyzer (`champions.py`, `dossier.py`, `timeline_analyzer.py`)
- `ml/` — Tabular LightGBM→ONNX pipeline & `contract.json` (`winprob.onnx`, `build_ranker.onnx`)
- `desktop/src-tauri/` — Rust/Tauri v2 backend (LCU, Live API `:2999`, Ollama, ONNX engine, sync client)
- `desktop/src/` — Svelte 5 (runes) + Tailwind v4 vertical 2nd-monitor UI (*Hextech Tactical*)
- `tests/` — Pytest suites (`test_engine_dossier.py`, `test_ml_pipeline.py`, `test_sync_api.py`)
- `knowledge/` — Curated LoL domain concepts & champion notes (no patch-number fine-tuning)
- `docs/ARCHITECTURE.md` — System diagram, module map, IPC & ML contracts
- `docs/adr/` — Architecture Decision Records ([index](./docs/adr/README.md))

## Non-Negotiable Invariants

- **Calibrated pool:** `Miss Fortune`, `Kai'Sa` (exact Q/W/E evolves), `Jax`, `Trundle` (R target analysis); dynamic threat matrix covers all ~170 opponents.
- **No LLM patch memorization:** numbers/items come from Data Dragon, CommunityDragon, Meta DB, and ONNX; Ollama only explains structured facts.
- **Contract parity:** keep `desktop/src/lib/ipc.ts` 1:1 with `desktop/src-tauri/src/lib.rs`, and `ml/contract.json` 1:1 with `desktop/src-tauri/src/onnx_engine.rs`.
- **Loopback TLS exception:** invalid-cert bypass in Rust is allowed strictly for `127.0.0.1:2999` (Riot self-signed cert) and local LCU.

## Change Checklist

- Add/update an ADR in `docs/adr/` for architectural changes.
- Verify tests, `npm run check`, and `cargo test --lib` before concluding.
