<script lang="ts">
  import type { PoolRecommendation } from '../../lib/types';
  import ChampBadge from '../../lib/ui/ChampBadge.svelte';
  import Chip from '../../lib/ui/Chip.svelte';
  import Icon from '../../lib/ui/Icon.svelte';

  let { recs, selected }: { recs: PoolRecommendation[]; selected: string } = $props();
  const best = $derived(recs.reduce<PoolRecommendation | null>((a, r) => (!a || r.fitScore > a.fitScore ? r : a), null));
</script>

<ol class="flex flex-col gap-2">
  {#each recs as r (r.champion)}
    {const isBest = $derived(best?.champion === r.champion)}
    <li class="relative flex gap-3 border p-3 {isBest ? 'border-hex-500/60 bg-hex-900/25 shadow-hex-glow' : 'border-obsidian-600 bg-obsidian-800/60'}">
      <ChampBadge name={r.champion} size={46} local={isBest} />
      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-center gap-2">
          <p class="font-display text-base font-bold text-ink-100">{r.champion}</p>
          <span class="text-micro uppercase tracking-wider text-ink-500">{r.role}</span>
          <Chip label={r.verdict} tone={isBest ? 'cyan' : r.fitScore >= 70 ? 'gold' : 'neutral'} />
          {#if r.champion === selected}<Chip label="Selected" tone="neutral" />{/if}
        </div>
        <p class="mt-1 text-sm leading-snug text-ink-300">{r.reason}</p>
        {#if r.keyCounters.length}
          <p class="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-amber-sig">
            <Icon name="alert" size={13} /> Watch:
            {#each r.keyCounters as k (k)}<span class="text-ink-300">{k}</span>{/each}
          </p>
        {/if}
      </div>
      <div class="flex w-16 flex-col items-end">
        <span class="font-mono text-3xl font-bold {isBest ? 'text-hex-300' : 'text-brass-300'}">{r.fitScore}</span>
        <span class="text-micro uppercase tracking-wider text-ink-500">fit</span>
      </div>
    </li>
  {/each}
</ol>
