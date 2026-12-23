<script lang="ts">
  import type { RuneRecommendation } from '../../lib/types';
  let { runes }: { runes: RuneRecommendation } = $props();
</script>

<div class="grid grid-cols-2 gap-3 text-sm">
  <div class="col-span-2 flex items-center gap-3 border border-brass-600/50 bg-brass-800/20 p-3">
    <svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true">
      <circle cx="20" cy="20" r="17" class="fill-obsidian-800 stroke-brass-500" stroke-width="1.5" />
      <path d="M20 8l4 8 8 4-8 4-4 8-4-8-8-4 8-4z" class="fill-brass-400" />
    </svg>
    <div>
      <p class="text-micro uppercase tracking-wider text-ink-500">{runes.primaryTree} · Keystone</p>
      <p class="font-display text-lg font-bold text-brass-300">{runes.keystone}</p>
    </div>
  </div>
  <div>
    <p class="hex-label mb-1">{runes.primaryTree}</p>
    <ul class="space-y-1">{#each runes.primaryRunes as r (r)}<li class="text-ink-100">◆ {r}</li>{/each}</ul>
  </div>
  <div>
    <p class="hex-label mb-1">{runes.secondaryTree}</p>
    <ul class="space-y-1">{#each runes.secondaryRunes as r (r)}<li class="text-ink-100">◇ {r}</li>{/each}</ul>
  </div>
  <div class="col-span-2 flex flex-wrap gap-1.5">
    {#each runes.shards as sh, i (i)}<span class="chip border-obsidian-500 bg-obsidian-700/60 text-ink-300">{sh}</span>{/each}
  </div>
</div>
