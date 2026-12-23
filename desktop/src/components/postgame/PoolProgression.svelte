<script lang="ts">
  import type { ChampionProgression } from '../../lib/types';
  import ChampBadge from '../../lib/ui/ChampBadge.svelte';
  import Icon from '../../lib/ui/Icon.svelte';

  let { pool }: { pool: ChampionProgression[] } = $props();
  const trend = {
    up: { c: 'text-hex-300', r: '' },
    flat: { c: 'text-brass-300', r: 'rotate-45' },
    down: { c: 'text-crimson-sig', r: 'rotate-90' },
  };
</script>

<div class="grid grid-cols-2 gap-2 landscape:xl:grid-cols-4">
  {#each pool as p (p.champion)}
    {const t = $derived(trend[p.trend])}
    <div class="flex flex-col gap-2 border border-obsidian-600 bg-obsidian-800/60 p-3">
      <div class="flex items-center gap-2">
        <ChampBadge name={p.champion} size={36} />
        <div class="min-w-0 flex-1 leading-tight">
          <p class="truncate font-display text-sm font-bold">{p.champion}</p>
          <p class="text-micro uppercase tracking-wider text-ink-500">{p.role} · {p.games} g</p>
        </div>
        <span class="{t.c} {t.r} transition-transform" title="Trend {p.trend}"><Icon name="trend" size={18} /></span>
      </div>
      <div class="flex items-end justify-between">
        <span class="font-mono text-2xl font-bold {p.winRatePct >= 52 ? 'text-hex-300' : p.winRatePct < 48 ? 'text-crimson-sig' : 'text-brass-300'}">{p.winRatePct.toFixed(1)}%</span>
        <span class="text-right font-mono text-xs text-ink-300">KDA {p.avgKda}<br />{p.avgCsPerMin.toFixed(1)} cs/m</span>
      </div>
      <div class="h-1 bg-obsidian-700"><div class="h-full bg-brass-500" style="width:{p.winRatePct}%"></div></div>
    </div>
  {/each}
</div>
