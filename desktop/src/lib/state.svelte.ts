// Global app state (Svelte 5 runes, module-level singleton).
import { ipc, isTauri } from './ipc';
import type { Mode, SystemStatus } from './types';
import { mockStatus } from './mock';

export type View = 'champ' | 'live' | 'post';

const VIEWS: View[] = ['champ', 'live', 'post'];
const initialView = (): View => {
  const h = typeof location !== 'undefined' ? location.hash.slice(1) : '';
  return (VIEWS as string[]).includes(h) ? (h as View) : 'live';
};

class AppState {
  #view = $state<View>(initialView());
  get view() {
    return this.#view;
  }
  set view(v: View) {
    this.#view = v;
    if (typeof history !== 'undefined') history.replaceState(null, '', `#${v}`);
  }
  mode = $state<Mode>('demo');
  demoChampion = $state<string>("Kai'Sa");
  scenarios = $state<string[]>(["Kai'Sa", 'Miss Fortune', 'Jax', 'Trundle']);
  status = $state<SystemStatus>(mockStatus('demo'));
  /** true when any IPC call fell back to mock data */
  fallback = $state(!isTauri());
  lastError = $state<string | null>(null);
  readonly runtime = isTauri() ? 'tauri' : 'browser-preview';

  /** Argument passed to backend: null in Live mode → backend reads real game. */
  demoArg = $derived(this.mode === 'demo' ? this.demoChampion : null);

  note<T>(r: { fallback: boolean; error?: string }, _?: T) {
    this.fallback = r.fallback;
    this.lastError = r.error ?? null;
  }

  async refreshStatus() {
    const r = await ipc.getSystemStatus(this.mode);
    this.status = r.data;
    if (!r.fallback) this.mode = r.data.mode;
    this.note(r);
  }

  async setMode(mode: Mode) {
    this.mode = mode;
    const r = await ipc.setMode(mode);
    this.status = r.data;
    this.note(r);
  }

  async loadScenarios() {
    const r = await ipc.getDemoScenarios();
    if (r.data.length) this.scenarios = r.data;
  }
}

export const app = new AppState();
