// Reactive polling resource: re-fetches when `key()` changes and every `ms`.
import { app } from './state.svelte';
import type { IpcResult } from './ipc';

export class Polled<T> {
  data = $state<T | null>(null);
  loading = $state(true);

  constructor(fetcher: (key: string | null) => Promise<IpcResult<T>>, key: () => string | null, ms: number) {
    $effect(() => {
      const k = key();
      let alive = true;
      const run = async () => {
        const r = await fetcher(k);
        if (!alive) return;
        this.data = r.data;
        this.loading = false;
        app.note(r);
      };
      run();
      const id = ms > 0 ? setInterval(run, ms) : undefined;
      return () => {
        alive = false;
        if (id) clearInterval(id);
      };
    });
  }
}
