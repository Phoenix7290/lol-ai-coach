<script lang="ts">
  import type { ItemTiming } from '../../lib/types';
  import { signed } from '../../lib/format';

  let { items }: { items: ItemTiming[] } = $props();
  const maxMin = $derived(Math.max(1, ...items.flatMap((i) => [i.playerMin, i.metaMin])) * 1.08);
  const st = {
    ahead: { c: 'text-hex-300', b: 'bg-hex-400', l: 'Ahead' },
    on_pace: { c: 'text-brass-300', b: 'bg-brass-400', l: 'On pace' },
    behind: { c: 'text-crimson-sig', b: 'bg-crimson-sig', l: 'Behind' },
  };
</script>

<ul class="flex flex-col gap-3">
  {#each items as it (it.item)}
    {const s = $derived(st[it.status])}
    <li>
      <div class="flex items-baseline justify-between gap-2 text-sm">
        <span class="truncate font-semibold text-ink-100">{it.item}</span>
        <span class="font-mono text-xs {s.c}">{it.playerMin.toFixed(1)}' <span class="text-ink-500">vs {it.metaMin.toFixed(1)}'</span> · {signed(Number(it.diffMin.toFixed(1)), 'm')}</span>
      </div>
      <div class="relative mt-1 h-2 bg-obsidian-700">
        <div class="h-full {s.b} opacity-80" style="width:{(it.playerMin / maxMin) * 100}%"></div>
        <span class="absolute -top-1 h-4 w-0.5 bg-ink-100" style="left:{(it.metaMin / maxMin) * 100}%" title="Patch meta median"></span>
      </div>
    </li>
  {/each}
</ul>
<p class="text-micro text-ink-500">Bar = your timing · white tick = patch meta median (High-Elo, current patch).</p>
