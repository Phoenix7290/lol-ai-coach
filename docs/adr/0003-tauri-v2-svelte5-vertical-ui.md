# ADR-0003: Tauri v2 + Svelte 5 Vertical 2nd-Monitor UI

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** `ryanslx`, LoL AI Coach Architecture

## Context

The v1 prototype (`server.py` + `ui/index.html`) lacked typed IPC, native LCU `lockfile` discovery, streaming Rust HTTP clients, and a layout tailored to a vertical **1080×1440** secondary monitor. The replacement needs low idle RAM/CPU footprint while League of Legends is running, clear glanceability during matches, and seamless browser-preview support for development.

## Decision

Build the desktop companion (`desktop/`) with **Tauri v2** (Rust backend in `desktop/src-tauri/`) and **Svelte 5 (runes) + Tailwind v4** (`@theme` *Hextech Tactical* tokens: obsidian, brass/gold, hex-cyan, amber, crimson). Configure the default window to `1080×1440` (`minWidth: 420`, `minHeight: 640`) and route all backend calls through `desktop/src/lib/ipc.ts` with automatic mock fallbacks when `__TAURI_INTERNALS__` is absent.

## Alternatives Considered

| Option | Pros | Cons / Why Rejected |
| :--- | :--- | :--- |
| **Tauri v2 + Svelte 5 (Chosen)** | Small binary, low RAM overhead during gaming, native Rust async I/O & streaming events | Requires Rust toolchain alongside Node.js |
| **Electron + React** | Familiar ecosystem | Higher memory footprint and bundle size while gaming |
| **Local Python Web Server (v1)** | Zero build step | Manual browser tabs, weaker LCU integration, no typed IPC or native window sizing |

## Consequences

- **Positive:** Fast reactive updates via Svelte 5 runes, token-by-token coaching via `ollama:chunk` events, and UI iteration in any browser using built-in demo mocks.
- **Trade-offs / Risks:** IPC command names and payloads must stay synchronized across Rust and TypeScript.
- **Follow-up / Invariants:** Every command registered in `desktop/src-tauri/src/lib.rs` must have a 1:1 wrapper in `desktop/src/lib/ipc.ts`.

## Verification

- `cd desktop && npm run check && npm run build` passes with zero Svelte/TS warnings.
- `cd desktop/src-tauri && cargo check && cargo test --lib` succeeds cleanly.
