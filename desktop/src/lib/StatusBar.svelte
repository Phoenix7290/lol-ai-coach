<script lang="ts">
  import { app } from './state.svelte';
  import StatusDot from './ui/StatusDot.svelte';
  import type { Mode } from './types';

  const s = $derived(app.status);
  const modes: Mode[] = ['demo', 'live'];
</script>

<header class="sticky top-0 z-30 border-b border-brass-700/60 bg-obsidian-950/95 backdrop-blur">
  <div class="flex flex-wrap items-center gap-x-5 gap-y-2 px-4 py-2.5">
    <!-- Brand -->
    <div class="flex items-center gap-2.5">
      <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
        <path d="M16 2 29 9.5v13L16 30 3 22.5v-13z" class="fill-obsidian-800 stroke-brass-500" stroke-width="1.5" />
        <path d="M16 8l7 4v8l-7 4-7-4v-8z" class="fill-none stroke-brass-700" />
        <path d="M16 11.5l4 2.3v4.4l-4 2.3-4-2.3v-4.4z" class="fill-hex-400" />
      </svg>
      <div class="leading-none">
        <p class="font-display text-sm font-bold tracking-[0.2em] text-brass-300">LOL AI COACH</p>
        <p class="text-micro uppercase tracking-[0.3em] text-ink-500">Hextech Tactical · v2</p>
      </div>
    </div>

    <!-- Telemetry -->
    <div class="flex flex-1 flex-wrap items-center gap-x-4 gap-y-1">
      <span class="chip border-brass-600/60 bg-brass-800/40 text-brass-300">Patch {s.patch}</span>
      <StatusDot ok={s.syncConnected} label="Sync G15" detail={s.syncUrl.replace('http://', '')} />
      <StatusDot ok={s.ollamaConnected} label="Ollama · RTX 5070 Ti" detail={s.ollamaLiveModel} />
      <StatusDot ok={s.lcuConnected} label="LCU" detail={s.lcuPhase} />
      <StatusDot ok={s.liveApiConnected} label="Live API" />
      <span class="font-mono text-micro text-ink-500" title="Win-prob scorer latency">
        {s.onnxLoaded ? 'ONNX' : 'Heuristic'} {s.onnxLatencyMs.toFixed(1)}ms
      </span>
      {#if app.fallback}
        <span class="chip border-amber-sig/50 bg-amber-deep/40 text-amber-sig" title={app.lastError ?? 'Tauri runtime not detected'}>
          {app.runtime === 'browser-preview' ? 'Browser preview · mock data' : 'IPC fallback · mock data'}
        </span>
      {/if}
    </div>

    <!-- Mode switch -->
    <div class="flex items-center gap-2">
      {#if app.mode === 'demo'}
        <label class="sr-only" for="demo-champ">Demo champion</label>
        <select
          id="demo-champ"
          class="border border-obsidian-500 bg-obsidian-800 px-2 py-1 text-xs font-semibold text-ink-100 focus:border-hex-400"
          bind:value={app.demoChampion}
        >
          {#each app.scenarios as c (c)}<option value={c}>{c}</option>{/each}
        </select>
      {/if}
      <div class="flex border border-brass-600/60 p-0.5" role="radiogroup" aria-label="Data mode">
        {#each modes as m (m)}
          <button
            role="radio"
            aria-checked={app.mode === m}
            class="px-3 py-1 text-micro font-bold uppercase tracking-[0.2em] transition-colors
              {app.mode === m
                ? m === 'live' ? 'bg-hex-400 text-obsidian-950 shadow-hex-glow' : 'bg-brass-500 text-obsidian-950'
                : 'text-ink-500 hover:text-ink-100'}"
            onclick={() => app.setMode(m)}
          >
            {m}
          </button>
        {/each}
      </div>
    </div>
  </div>
</header>
