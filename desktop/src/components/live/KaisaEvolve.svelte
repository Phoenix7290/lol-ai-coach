<script lang="ts">
  import type { KaisaEvolveStatus } from '../../lib/types';
  import Panel from '../../lib/ui/Panel.svelte';
  import Meter from '../../lib/ui/Meter.svelte';

  let { evo }: { evo: KaisaEvolveStatus } = $props();

  const rows = $derived([
    { k: 'Q', name: 'Icathian Rain', label: 'Bonus AD', v: evo.bonusAd, max: evo.qThreshold, unit: '', done: evo.qEvolved, item: evo.cheapestQItem, color: 'bg-dmg-ad' },
    { k: 'W', name: 'Void Seeker', label: 'Ability Power', v: evo.bonusAp, max: evo.wThreshold, unit: '', done: evo.wEvolved, item: evo.cheapestWItem, color: 'bg-dmg-ap' },
    { k: 'E', name: 'Supercharge', label: 'Bonus AS', v: evo.bonusAsPct, max: evo.eThreshold, unit: '%', done: evo.eEvolved, item: evo.cheapestEItem, color: 'bg-brass-500' },
  ]);
  // Closest un-evolved ability = next recommended evolve.
  const next = $derived(
    rows.filter((r) => !r.done).sort((a, b) => b.v / b.max - a.v / a.max)[0] ?? null,
  );
</script>

<Panel title="Kai'Sa Evolve Tracker" icon="spark" accent="hex">
  <div class="flex flex-col gap-3">
    {#each rows as r (r.k)}
      <div class="flex items-center gap-3">
        <svg width="38" height="38" viewBox="0 0 40 40" class="shrink-0" role="img" aria-label="{r.k} {r.name}{r.done ? ' evolved' : ''}">
          <path d="M20 2 35.6 11v18L20 38 4.4 29V11z" class={r.done ? 'fill-hex-400 stroke-hex-200' : 'fill-obsidian-800 stroke-brass-600'} stroke-width="1.5" />
          <text x="20" y="26" text-anchor="middle" class="font-display text-[16px] font-bold {r.done ? 'fill-obsidian-950' : 'fill-brass-300'}">{r.k}</text>
        </svg>
        <div class="min-w-0 flex-1">
          <Meter label="{r.label}{r.done ? ' · EVOLVED' : ''}" value={r.v} max={r.max} unit={r.unit} done={r.done} color={r.color} />
          {#if !r.done}<p class="mt-0.5 text-micro text-ink-500">Cheapest: <span class="text-ink-300">{r.item}</span></p>{/if}
        </div>
      </div>
    {/each}
  </div>
  {#if next}
    <p class="border-t border-obsidian-600 pt-2 text-sm">
      <span class="hex-label">Next evolve</span>
      <b class="ml-2 text-hex-300">{next.k}</b> — {Math.max(0, next.max - next.v).toFixed(0)}{next.unit} {next.label} left → <b class="text-brass-300">{next.item}</b>
    </p>
  {:else}
    <p class="text-sm font-bold text-hex-300">All evolves online.</p>
  {/if}
</Panel>
