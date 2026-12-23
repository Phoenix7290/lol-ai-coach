# ADR-0001: Vanguard Red Lines and Riot API Proxy Isolation

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** `ryanslx`, LoL AI Coach Architecture

## Context

League of Legends enforces kernel-level anti-cheat (Riot Vanguard) and strict Terms of Service rules against memory inspection, injected overlays, hidden live information, and input automation. Additionally, Riot prohibits embedding `RIOT_API_KEY` inside distributed or local client executables.

## Decision

Restrict all data collection to an explicit allowlist of official/read-only APIs: LCU (`lockfile`), Live Client Data API (`https://127.0.0.1:2999/liveclientdata/allgamedata`), Data Dragon/CommunityDragon, Match-V5/Timeline, and post-game Replay API (`:2999/replay/`). Isolate `RIOT_API_KEY` exclusively inside the LAN backend proxy (`services/sync/` on Dell G15 `192.168.1.220:8787`) via a `0600` `.env` file, and enforce a strict Content Security Policy in `desktop/src-tauri/tauri.conf.json`.

## Alternatives Considered

| Option | Pros | Cons / Why Rejected |
| :--- | :--- | :--- |
| **Allowlisted APIs + LAN Proxy (Chosen)** | Vanguard-safe, zero secrets in `.exe`/Git, matches Riot key-hygiene rules | Requires LAN sync service for Match-V5/Timeline features |
| **In-client `RIOT_API_KEY` env/config** | Fewer moving parts | Leaks key into client runtime/bundles; violates Riot key-isolation policy |
| **Injected DX/Vulkan overlay or screen OCR** | Can draw over game or read minimap | Direct Vanguard ban risk and violates hidden-info/Fog-of-War Red Lines |

## Consequences

- **Positive:** Safe long-term use with Vanguard; zero accidental secret commits; clear audit boundary between game telemetry and external Riot API calls.
- **Trade-offs / Risks:** Ranked Champ Select names remain anonymized; enemy summoner/ultimate cooldowns are never auto-tracked.
- **Follow-up / Invariants:** Any TLS certificate exception in `desktop/src-tauri/` must remain scoped strictly to loopback (`127.0.0.1:2999` / LCU). Guardrails are permanently codified in `AGENTS.md`.

## Verification

- Static & secret audit results documented in `SECURITY.md`.
- CSP allowlist checked in `desktop/src-tauri/tauri.conf.json`.
- `.env` / `.env.secrets` / `*.env` excluded in `.gitignore`.
