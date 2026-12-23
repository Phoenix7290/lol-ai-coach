// Tauri v2 IPC bridge with seamless browser-preview fallback.
// Command names/payloads match @tauri-rust's contract (board #6) exactly.
// Rule: never throw to the UI — on missing runtime or command error we
// return realistic mock data and flag `fallback` so the status bar can show it.
import { invoke } from '@tauri-apps/api/core';
import { listen, type UnlistenFn } from '@tauri-apps/api/event';
import * as mock from './mock';
import type {
  ChampSelectState,
  ChampionThreatProfile,
  LiveSnapshot,
  Mode,
  OllamaChunk,
  OllamaCoachRequest,
  PostGameDossier,
  SystemStatus,
  WinProbScore,
} from './types';

export const isTauri = (): boolean =>
  typeof window !== 'undefined' && '__TAURI_INTERNALS__' in window;

export interface IpcResult<T> {
  data: T;
  fallback: boolean;
  error?: string;
}

let previewTick = 0;

async function call<T>(cmd: string, args: Record<string, unknown> | undefined, fb: () => T): Promise<IpcResult<T>> {
  if (!isTauri()) return { data: fb(), fallback: true };
  try {
    return { data: await invoke<T>(cmd, args), fallback: false };
  } catch (e) {
    const error = e instanceof Error ? e.message : String(e);
    console.warn(`[ipc] ${cmd} failed → mock fallback:`, error);
    return { data: fb(), fallback: true, error };
  }
}

export const ipc = {
  getSystemStatus: (mode: Mode) => call<SystemStatus>('get_system_status', undefined, () => mock.mockStatus(mode)),
  setMode: (mode: Mode) => call<SystemStatus>('set_mode', { mode }, () => mock.mockStatus(mode)),
  getDemoScenarios: () => call<string[]>('get_demo_scenarios', undefined, () => [...mock.POOL]),
  getChampSelectState: (demoChampion: string | null) =>
    call<ChampSelectState>('get_champ_select_state', { demoChampion }, () => mock.mockChampSelect(demoChampion)),
  getLiveSnapshot: (demoChampion: string | null) =>
    call<LiveSnapshot>('get_live_snapshot', { demoChampion }, () => mock.mockLive(demoChampion, previewTick++)),
  getPostGameDossier: (matchId: string | null = null) =>
    call<PostGameDossier>('get_post_game_dossier', { matchId }, () => mock.mockPostGame(matchId)),
  scoreWinprob: (features: number[]) =>
    call<WinProbScore>('score_winprob', { features }, () => ({ winProb: 0.5, latencyMs: 0, backend: 'deterministic_fallback' })),
  getSyncThreats: () => call<ChampionThreatProfile[]>('get_sync_threats', undefined, mock.mockThreatProfiles),
};

/**
 * Streams an Ollama coach answer. Subscribes to `ollama:chunk` BEFORE invoking
 * `ask_ollama_coach` so no early tokens are lost. Returns a cancel function.
 */
export async function streamCoach(
  request: OllamaCoachRequest,
  onChunk: (c: OllamaChunk) => void,
): Promise<() => void> {
  if (!isTauri()) return simulateStream(request, onChunk);

  let unlisten: UnlistenFn | null = null;
  const stop = () => {
    unlisten?.();
    unlisten = null;
  };
  try {
    unlisten = await listen<OllamaChunk>('ollama:chunk', (ev) => {
      if (ev.payload.requestId !== request.requestId) return;
      onChunk(ev.payload);
      if (ev.payload.done) stop();
    });
    await invoke<string>('ask_ollama_coach', { request });
  } catch (e) {
    stop();
    const msg = e instanceof Error ? e.message : String(e);
    onChunk({ requestId: request.requestId, token: '', done: true, model: 'offline', error: msg });
  }
  return stop;
}

function simulateStream(req: OllamaCoachRequest, onChunk: (c: OllamaChunk) => void): () => void {
  const model = req.contextKind === 'post_game' ? 'qwen3:14b (preview)' : 'qwen3:8b (preview)';
  const tokens = (mock.MOCK_COACH_REPLY[req.contextKind] ?? mock.MOCK_COACH_REPLY.live).split(/(\s+)/);
  let i = 0;
  const timer = setInterval(() => {
    if (i >= tokens.length) {
      clearInterval(timer);
      onChunk({ requestId: req.requestId, token: '', done: true, model });
      return;
    }
    onChunk({ requestId: req.requestId, token: tokens[i++], done: false, model });
  }, 28);
  return () => clearInterval(timer);
}
