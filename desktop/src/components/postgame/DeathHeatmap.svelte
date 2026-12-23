<script lang="ts">
  import type { DeathEvent } from '../../lib/types';
  import { clock } from '../../lib/format';
  import Icon from '../../lib/ui/Icon.svelte';

  let { deaths }: { deaths: DeathEvent[] } = $props();

  // Summoner's Rift game units ≈ 0..14870 (x) / 0..14980 (y), origin bottom-left.
  const S = 400, MAP = 14900;
  const px = (v: number) => (v / MAP) * S;
  const py = (v: number) => S - (v / MAP) * S;

  let selId = $state<string | null>(null);
  const sel = $derived(deaths.find((d) => d.id === selId) ?? deaths.find((d) => d.preObjectiveFlag) ?? deaths[0] ?? null);
  const totals = $derived(
    sel
      ? sel.damageBreakdown.reduce((a, d) => ({ p: a.p + d.physical, m: a.m + d.magic, t: a.t + d.trueDmg }), { p: 0, m: 0, t: 0 })
      : { p: 0, m: 0, t: 0 },
  );
  const sum = $derived(Math.max(1, totals.p + totals.m + totals.t));
  const maxSrc = $derived(sel ? Math.max(1, ...sel.damageBreakdown.map((d) => d.physical + d.magic + d.trueDmg)) : 1);
</script>

<div class="grid gap-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
  <svg viewBox="0 0 {S} {S}" class="w-full" role="img" aria-label="Summoner's Rift death map">
    <defs>
      <radialGradient id="heat"><stop offset="0" stop-color="var(--color-crimson-sig)" stop-opacity="0.75" /><stop offset="0.5" stop-color="var(--color-amber-sig)" stop-opacity="0.25" /><stop offset="1" stop-color="var(--color-amber-sig)" stop-opacity="0" /></radialGradient>
      <pattern id="rift-grid" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M20 0H0V20" fill="none" stroke="rgb(255 255 255 / 0.03)" /></pattern>
    </defs>
    <!-- terrain -->
    <rect width={S} height={S} class="fill-obsidian-800" />
    <rect width={S} height={S} fill="url(#rift-grid)" />
    <!-- river (top-left → bottom-right) -->
    <path d="M40 40 Q200 170 360 360" fill="none" class="stroke-hex-900" stroke-width="34" stroke-linecap="round" />
    <path d="M40 40 Q200 170 360 360" fill="none" class="stroke-hex-600/25" stroke-width="2" />
    <!-- lanes -->
    <g class="fill-none stroke-obsidian-500" stroke-width="12" stroke-linecap="round" stroke-linejoin="round">
      <path d="M38 362 L38 38 L362 38" />
      <path d="M38 362 L362 38" />
      <path d="M38 362 L362 362 L362 38" />
    </g>
    <!-- bases -->
    <path d="M0 {S} L0 {S - 72} A72 72 0 0 1 72 {S} Z" class="fill-hex-900 stroke-hex-600" />
    <path d="M{S} 0 L{S} 72 A72 72 0 0 1 {S - 72} 0 Z" class="fill-crimson-deep stroke-crimson-sig/60" />
    <!-- epic monster pits -->
    <circle cx={px(9866)} cy={py(4414)} r="12" class="fill-obsidian-900 stroke-amber-sig/60" stroke-dasharray="3 2" />
    <text x={px(9866)} y={py(4414) + 3} text-anchor="middle" class="fill-amber-sig font-mono text-[8px]">DRG</text>
    <circle cx={px(5007)} cy={py(10471)} r="12" class="fill-obsidian-900 stroke-dmg-ap/60" stroke-dasharray="3 2" />
    <text x={px(5007)} y={py(10471) + 3} text-anchor="middle" class="fill-dmg-ap font-mono text-[8px]">BAR</text>

    <!-- heat -->
    {#each deaths as d (d.id)}<circle cx={px(d.x)} cy={py(d.y)} r="38" fill="url(#heat)" class="pointer-events-none" />{/each}
    <!-- death pins -->
    {#each deaths as d, i (d.id)}
      {const active = $derived(sel?.id === d.id)}
      <g
        role="button" tabindex="0" class="cursor-pointer outline-none"
        aria-label="Death {i + 1} at {clock(d.timestampSec)} to {d.killer}"
        onclick={() => (selId = d.id)}
        onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && (selId = d.id)}
      >
        <circle cx={px(d.x)} cy={py(d.y)} r={active ? 11 : 8} class="{d.preObjectiveFlag ? 'fill-crimson-sig' : 'fill-amber-sig'} stroke-obsidian-950 transition-all" stroke-width={active ? 3 : 2} />
        {#if active}<circle cx={px(d.x)} cy={py(d.y)} r="16" class="fill-none stroke-brass-300" stroke-width="1.2" />{/if}
        <text x={px(d.x)} y={py(d.y) + 3.5} text-anchor="middle" class="pointer-events-none fill-obsidian-950 font-mono text-[10px] font-black">{i + 1}</text>
      </g>
    {/each}
  </svg>

  {#if sel}
    <div class="flex flex-col gap-3">
      <div class="flex flex-wrap items-center gap-2">
        <Icon name="skull" size={20} class="text-crimson-sig" />
        <span class="font-mono text-lg font-bold">{clock(sel.timestampSec)}</span>
        <span class="text-ink-300">killed by</span>
        <b class="font-display text-lg text-crimson-sig">{sel.killer}</b>
      </div>

      <div>
        <p class="hex-label mb-1">Damage received · {sum.toLocaleString('en-US')}</p>
        <div class="flex h-3 overflow-hidden ring-1 ring-obsidian-500">
          <div class="bg-dmg-ad" style="width:{(totals.p / sum) * 100}%"></div>
          <div class="bg-dmg-ap" style="width:{(totals.m / sum) * 100}%"></div>
          <div class="bg-dmg-true" style="width:{(totals.t / sum) * 100}%"></div>
        </div>
        <ul class="mt-2 flex flex-col gap-1.5">
          {#each sel.damageBreakdown as d (d.source)}
            {const tot = $derived(d.physical + d.magic + d.trueDmg)}
            <li class="grid grid-cols-[5.5rem_1fr_3.5rem] items-center gap-2 text-xs">
              <span class="truncate font-semibold text-ink-100">{d.source}</span>
              <span class="flex h-2" style="width:{(tot / maxSrc) * 100}%">
                <span class="bg-dmg-ad" style="flex:{d.physical}"></span>
                <span class="bg-dmg-ap" style="flex:{d.magic}"></span>
                <span class="bg-dmg-true" style="flex:{d.trueDmg}"></span>
              </span>
              <span class="text-right font-mono text-ink-300">{tot}</span>
            </li>
          {/each}
        </ul>
      </div>

      <div class="grid grid-cols-2 gap-2 text-sm">
        <div class="flex items-center gap-2 border border-obsidian-600 px-2 py-1.5 {sel.nearbyWards === 0 ? 'text-crimson-sig' : 'text-hex-300'}">
          <Icon name="ward" size={16} /> <b class="font-mono">{sel.nearbyWards}</b> <span class="text-xs text-ink-500">nearby wards</span>
        </div>
        <div class="flex items-center gap-2 border px-2 py-1.5 text-xs font-bold uppercase {sel.preObjectiveFlag ? 'border-crimson-sig/60 bg-crimson-deep/40 text-crimson-sig' : 'border-obsidian-600 text-ink-500'}">
          <Icon name="flag" size={16} /> {sel.preObjectiveFlag ? 'Pre-objective death' : 'No objective at stake'}
        </div>
      </div>
      {#if sel.objectiveContext}<p class="text-xs text-amber-sig">{sel.objectiveContext}</p>{/if}
      <p class="border-l-2 border-hex-500/60 pl-2 text-sm leading-snug text-ink-100">{sel.lesson}</p>
    </div>
  {:else}
    <p class="text-sm text-hex-300">Deathless game. Nothing to review.</p>
  {/if}
</div>
