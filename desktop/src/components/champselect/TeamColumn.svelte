<script lang="ts">
  import type { ChampPick } from '../../lib/types';
  import ChampBadge from '../../lib/ui/ChampBadge.svelte';
  let { side, picks }: { side: 'ally' | 'enemy'; picks: ChampPick[] } = $props();
</script>

<ul class="flex flex-col gap-1.5">
  {#each picks as p (p.role + p.champion)}
    <li
      class="flex items-center gap-2.5 border-l-2 bg-obsidian-800/70 px-2 py-1.5
        {side === 'ally' ? 'border-hex-500/70' : 'border-crimson-sig/70 flex-row-reverse text-right'}
        {p.isLocalPlayer ? 'ring-1 ring-hex-400/60' : ''}"
    >
      <ChampBadge name={p.champion} size={34} local={p.isLocalPlayer} ring={side === 'ally' ? 'stroke-hex-600' : 'stroke-crimson-sig/70'} />
      <div class="min-w-0 flex-1 leading-tight">
        <p class="truncate text-sm font-semibold">{p.champion}{p.isLocalPlayer ? ' · You' : ''}</p>
        <p class="text-micro uppercase tracking-wider text-ink-500">{p.role}</p>
      </div>
    </li>
  {/each}
</ul>
