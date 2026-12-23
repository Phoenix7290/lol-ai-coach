<script lang="ts">
  import type { LiveSnapshot } from '../../lib/types';
  import { clock, gold } from '../../lib/format';
  import ChampBadge from '../../lib/ui/ChampBadge.svelte';

  let { s }: { s: LiveSnapshot } = $props();
  const wp = $derived(Math.round(s.winProb * 100));
  const wpTone = $derived(wp >= 55 ? 'text-hex-300' : wp <= 45 ? 'text-crimson-sig' : 'text-brass-300');
  const csMin = $derived(s.gameTimeSec > 60 ? (s.cs / (s.gameTimeSec / 60)).toFixed(1) : '—');
</script>

<div class="hex-panel grid grid-cols-2 items-center gap-3 p-4 sm:grid-cols-[auto_1fr_1fr_1fr_1.4fr]">
  <div class="col-span-2 flex items-center gap-3 sm:col-span-1">
    <ChampBadge name={s.champion} size={52} local />
    <div class="leading-tight">
      <p class="font-display text-lg font-bold text-brass-300">{s.champion}</p>
      <p class="text-micro uppercase tracking-wider text-ink-500">{s.role} · Lv {s.level}</p>
    </div>
  </div>
  <div>
    <p class="font-mono text-3xl font-bold">{clock(s.gameTimeSec)}</p>
    <p class="text-micro uppercase tracking-wider text-ink-500">game time</p>
  </div>
  <div>
    <p class="font-mono text-3xl font-bold">{s.kills}<span class="text-ink-500">/</span><span class="text-crimson-sig">{s.deaths}</span><span class="text-ink-500">/</span>{s.assists}</p>
    <p class="text-micro uppercase tracking-wider text-ink-500">KDA</p>
  </div>
  <div>
    <p class="font-mono text-3xl font-bold">{s.cs}<span class="ml-1 text-sm text-ink-500">{csMin}/m</span></p>
    <p class="text-micro uppercase tracking-wider text-ink-500">CS · {gold(s.totalGold)} total</p>
  </div>
  <div class="col-span-2 sm:col-span-1">
    <div class="flex items-baseline justify-between">
      <span class="glance {wpTone}">{wp}%</span>
      <span class="font-mono text-micro text-ink-500">{s.winProbLatencyMs.toFixed(1)}ms</span>
    </div>
    <div class="mt-1 flex h-2 overflow-hidden ring-1 ring-obsidian-500" aria-label="Win probability">
      <div class="bg-hex-400 transition-[width] duration-700" style="width:{wp}%"></div>
      <div class="flex-1 bg-crimson-sig/70"></div>
    </div>
    <p class="mt-0.5 text-micro uppercase tracking-wider text-ink-500">win probability</p>
  </div>
  {#if s.isDead}
    <div class="col-span-full flex items-center justify-between bg-crimson-deep/60 px-3 py-1.5 text-sm font-bold uppercase tracking-wider text-crimson-sig">
      <span>Dead — break time</span><span class="font-mono">Respawn {clock(s.respawnTimerSec)}</span>
    </div>
  {/if}
</div>
