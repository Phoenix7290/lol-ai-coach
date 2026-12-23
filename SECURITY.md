# Security Policy

## Supported Versions

| Version | Component | Supported |
| :--- | :--- | :---: |
| `v2.0` (`main`) | `desktop/` (Tauri v2 + Svelte 5), `services/sync/` (FastAPI), `engine/`, `ml/` | ✅ |
| `v1.x` (legacy) | `server.py`, `ui/index.html` (deprecated; kept for historical reference) | ❌ |

## Riot ToS & Vanguard Compliance Guarantees

LoL AI Coach `v2.0` is strictly designed to remain inside Riot Games' Third-Party Applications policy and Vanguard anti-cheat boundaries. The following red lines are enforced architecturally across all v2 modules and audited in `AGENTS.md`:

- **No memory reading, injection, or network interception:** zero `ReadProcessMemory`, `WriteProcessMemory`, `OpenProcess`, `CreateRemoteThread`, DLL injection, DirectX/Vulkan/OpenGL hooks, or packet sniffing (`scapy`/`pcap`/MITM).
- **No hidden real-time game information:** zero Fog-of-War tracking, zero minimap OCR, zero automatic enemy Flash/Summoner/Ultimate cooldown timers, and zero fogged jungle camp timers.
- **No Ranked Champ Select de-anonymization:** `desktop/src-tauri/src/lcu.rs` (`sanitize_champ_select_json`) strips all `summonerName` and `puuid` fields, retaining only `championId`, `assignedPosition`, and `isLocalPlayer`.
- **No gameplay or input automation:** zero auto-buy, auto-dodge, auto-smite, macros, or synthetic input (`pyautogui`/`SendInput`/`xdotool`).
- **Allowlisted data sources only:** LCU local lockfile (read-only), official Live Client Data API (`https://127.0.0.1:2999`), backend-proxied Match-V5/Timeline API, Data Dragon, and CommunityDragon.

## Secret Isolation Model

- **Zero keys in client bundles or Git:** `RIOT_API_KEY` and `RGAPI-*` tokens must never appear in `desktop/src-tauri/`, `desktop/src/`, `ml/`, compiled `.exe` bundles, logs, or committed files.
- **Backend-only secret residency:** Match-V5 collection runs exclusively inside `services/sync/` on the isolated homelab backend (Dell G15, `192.168.1.220:8787`). Only `services/sync/.env.example` (empty placeholder) is tracked in Git.
- **Restricted `.env` handling:** production secrets live in `/mnt/xs1000/stacks/lol-coach-sync/.env` (`chmod 600`, loaded via `compose.yaml` `env_file` with `required: false`). Local `.env` files are ignored by `.gitignore` (`.env*`, `*.key`, `*.pem`) and should only be inspected through masked brokers (`ai-env`).
- **Graceful unauthenticated mode:** when `RIOT_API_KEY` is absent, `services/sync/` disables Match-V5 polling cleanly (`mode: "disabled_no_api_key"`) without failing health checks or leaking errors.

## Loopback TLS Exception Rationale

Two dedicated Rust HTTP clients accept self-signed TLS certificates because Riot's local game/client services generate per-session/local self-signed certs on loopback:

1. **Live Client Data API (`desktop/src-tauri/src/live_api.rs:233`):** `danger_accept_invalid_certs(true)` is scoped exclusively to `LiveApiClient`, which enforces `is_allowed_live_api_url()` allowing only `https://127.0.0.1:2999/liveclientdata/`.
2. **LCU API (`desktop/src-tauri/src/lcu.rs:147`):** `danger_accept_invalid_certs(true)` is scoped exclusively to `LcuClient`, which connects strictly to `https://127.0.0.1:<port>` parsed from the local Riot `lockfile`.

All other HTTP clients enforce default TLS verification — `desktop/src-tauri/src/sync_client.rs` explicitly does **not** disable certificate validation, and `desktop/src-tauri/tauri.conf.json` restricts `connect-src` via CSP to `192.168.1.220:8787`, `127.0.0.1:11434`, `127.0.0.1:2999`, and `ipc:`.

## Security & Compliance Audit Summary (`v2.0`)

**Static & Dependency Scanners Run:**

- `npm audit` & `npm audit --omit=dev` (`desktop/`): **0 vulnerabilities**.
- `rg` secret, unsafe-sink, SQL, CORS/TLS, and Riot ToS/Vanguard red-line scans across all source files (excluding `.git`, `node_modules`, `target`, `data`, `dist`, `__pycache__`): **0 CRITICAL / 0 HIGH findings**.
- `git ls-files` & filesystem `.env*` hygiene check: **0 tracked secret files**; only `services/sync/.env.example` exists on disk.
- Container & Tauri config inspection (`services/sync/Dockerfile`, `services/sync/compose.yaml`, `desktop/src-tauri/tauri.conf.json`, `capabilities/default.json`): non-root `USER 1000:1000`, no `privileged: true`, no Docker socket mount, minimal Tauri capabilities (`core:default`, `core:event:default`), parameterized SQLite queries throughout `services/sync/app/db.py`.
- **Scanners unavailable on audit host (skipped):** `pip-audit`, `bandit`, `cargo-audit`, `gitleaks`, `semgrep`, `hadolint`, `trivy`.

**False Positives Filtered (Adversarial Evidence Review):**

- `desktop/src-tauri/src/live_api.rs:82,140` references `summonerName`/`riotIdGameName` solely in memory to match `activePlayer` inside `allPlayers`; names are never stored in `LivePlayerSummary` or exposed via IPC.
- `desktop/src-tauri/src/lcu.rs:256,259` contains literal `"HIDDEN_NAME"` / `"ENEMY_HIDDEN"` strings only inside unit tests verifying that `sanitize_champ_select_json` strips them.

**Remaining Hardening Notes (Non-Blocking):**

| ID | Severity | Location | Finding & Recommended Hardening |
| :--- | :---: | :--- | :--- |
| `LOW-1` | `LOW` | `services/sync/app/main.py:62` | `CORSMiddleware` uses `allow_origins=["*"]` (with `allow_credentials=False`). Tighten via env-configurable allowlist (e.g., `tauri://localhost`, `http://localhost:1420`, `http://127.0.0.1:1420`). |
| `LOW-2` | `LOW` | `services/sync/app/main.py:103` | `POST /api/v1/meta/sync` returns raw exception text (`f"Patch sync failed: {exc}"`) in HTTP 502 responses. Return a generic error message and keep details in server logs. |
| `INFO-1` | `INFO` | `server.py:441`, `ui/index.html:113,169,176,188,196` | Legacy `v1` server accepts `riotKey` in POST body and legacy UI uses `innerHTML`. Deprecated paths — do not expose beyond `127.0.0.1` and prefer `v2.0`. |
| `INFO-2` | `INFO` | `services/sync/Dockerfile:1`, `compose.yaml:8` | Base image `python:3.12-slim` is not digest-pinned, and port `8787` binds all interfaces for LAN sync. Restrict access via host firewall/LAN ACL and consider pinning the image digest. |

## Reporting a Vulnerability

**Please do not report security vulnerabilities or Riot ToS/Vanguard compliance concerns through public GitHub issues.**

Report them privately via one of the following channels:

- **GitHub Private Vulnerability Reporting** (preferred): repository **Security** tab → **Advisories** → **Report a vulnerability**.
- **Repository owner:** direct private contact with the maintainer (`ryanslx`).

### What to Include

- Description of the vulnerability (or Vanguard/ToS red-line violation) and potential impact.
- Exact steps to reproduce or a minimal proof-of-concept.
- Affected file path(s), line numbers, version/commit, and OS/environment details.

### Response Timeline

- **Acknowledgment:** within 72 hours.
- **Triage & severity assessment:** within 7 days.
- **Fix & coordinated disclosure:** prioritized strictly by severity (`CRITICAL` / `HIGH` / Vanguard compliance violations first).
