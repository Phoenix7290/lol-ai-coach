# ADR-0002: Hybrid Hardware Split and Tabular ONNX Scoring

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** `ryanslx`, LoL AI Coach Architecture

## Context

Running an LLM, Riot Match-V5 collection, patch syncing, and ML training on one machine causes VRAM contention during gameplay on the Windows desktop and wastes compute on the lower-powered Dell G15 (RTX 3050). Moreover, fine-tuning LLMs to memorize item/patch numbers goes stale every two weeks and hallucinates build thresholds.

## Decision

Split responsibilities across three environments: (1) **Windows Desktop (RTX 5070 Ti)** runs the Tauri v2 client, local Ollama (`qwen3:8b` live, `qwen3:14b` post-game), and low-latency ONNX scoring; (2) **Dell G15 (`192.168.1.220:8787`)** runs only `services/sync/` (FastAPI + SQLite, zero LLM); (3) **Google Colab (`colab-ml-lab`)** trains tabular LightGBM models exported to ONNX opset 15 (`winprob.onnx`, `build_ranker.onnx`) governed by `ml/contract.json`. LLMs only explain structured facts from Data Dragon, CommunityDragon, Meta DB, and ONNX outputs.

## Alternatives Considered

| Option | Pros | Cons / Why Rejected |
| :--- | :--- | :--- |
| **3-Node Split + Tabular ONNX (Chosen)** | Zero LLM VRAM waste on Dell G15; deterministic patch truth; reproducible Colab training | Requires contract parity between `ml/contract.json` and `onnx_engine.rs` |
| **LLM hosted on Dell G15** | Frees desktop GPU | RTX 3050 lacks VRAM/throughput for responsive `qwen3:14b` post-game coaching |
| **Fine-tune LLM on patch notes** | Single model | Stale every patch, slow to retrain, prone to hallucinating gold costs and stats |

## Consequences

- **Positive:** Fast live coaching, exact champion math (e.g., Kai'Sa Q/W/E evolves), always-on patch/threat cache independent of the gaming desktop.
- **Trade-offs / Risks:** Optional `onnx-runtime` Cargo feature requires locally provisioned native ONNX Runtime libraries; deterministic fallback keeps `score_winprob` working until deployed.
- **Follow-up / Invariants:** Keep `ml/contract.json` 1:1 with `ml/features.py` and `desktop/src-tauri/src/onnx_engine.rs`.

## Verification

- `curl -sf http://192.168.1.220:8787/health` confirms sync proxy without LLM dependencies.
- `python3 -m ml.validate_offline` and `tests/test_ml_pipeline.py` validate feature contracts.
