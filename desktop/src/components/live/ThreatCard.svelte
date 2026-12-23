<script lang="ts">
  import type { LiveEnemyThreat } from '../../lib/types';
  import { tagTone, threatTone, toneText } from '../../lib/format';
  import ChampBadge from '../../lib/ui/ChampBadge.svelte';
  import Chip from '../../lib/ui/Chip.svelte';
  import DamageBar from '../../lib/ui/DamageBar.svelte';
  import Icon from '../../lib/ui/Icon.svelte';

  let { threat, rank }: { threat: LiveEnemyThreat; rank: number } = $props();
  const tone = $derived(threatTone(threat.threatScore));
  const arc = $derived(2 * Math.PI * 20);
</script>

<article class="hex-panel flex flex-col gap-3 p-4 {tone === 'crimson' ? 'ring-1 ring-crimson-sig/40' : ''}">
  <div class="flex items-center gap-3">
    <span class="font-display text-2xl font-bold {toneText[tone]}">#{rank}</span>
    <ChampBadge name={threat.champion} size={44} ring={tone === 'crimson' ? 'stroke-crimson-sig' : 'stroke-amber-sig'} />
    <div class="min-w-0 flex-1 leading-tight">
      <p class="truncate font-display text-lg font-bold">{threat.champion}</p>
      <p class="font-mono text-xs text-ink-300">
        {threat.kills}/{threat.deaths}/{threat.assists} · {threat.cs} CS · <span class="text-ink-500">{threat.role}</span>
      </p>
    </div>
    <!-- threat score ring -->
    <svg width="54" height="54" viewBox="0 0 48 48" role="img" aria-label="Threat score {threat.threatScore}">
      <circle cx="24" cy="24" r="20" class="fill-none stroke-obsidian-600" stroke-width="4" />
      <circle
        cx="24" cy="24" r="20" fill="none" stroke-width="4" stroke-linecap="butt" transform="rotate(-90 24 24)"
        class={tone === 'crimson' ? 'stroke-crimson-sig' : tone === 'amber' ? 'stroke-amber-sig' : 'stroke-brass-400'}
        stroke-dasharray={arc} stroke-dashoffset={arc * (1 - threat.threatScore / 100)}
      />
      <text x="24" y="28.5" text-anchor="middle" class="fill-ink-100 font-mono text-[13px] font-bold">{threat.threatScore}</text>
    </svg>
  </div>
  <div class="flex flex-wrap gap-1.5">
    {#if threat.isFed}<Chip label="FED" tone="crimson" />{/if}
    {#each threat.tags.filter((t) => !(threat.isFed && t === 'FED')) as t (t)}<Chip label={t} tone={tagTone(t)} />{/each}
  </div>
  <DamageBar profile={threat.damageProfile} compact />
  <div class="grid gap-2 text-sm">
    <p class="flex items-start gap-2"><Icon name="shield" size={16} class="mt-0.5 shrink-0 text-hex-400" /><span><span class="text-ink-500">Counter:</span> <b class="text-hex-300">{threat.counterItem}</b></span></p>
    <p class="flex items-start gap-2"><Icon name="target" size={16} class="mt-0.5 shrink-0 text-amber-sig" /><span class="leading-snug text-ink-100">{threat.positioningRule}</span></p>
  </div>
</article>
