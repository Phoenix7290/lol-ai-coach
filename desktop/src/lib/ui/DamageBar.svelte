<script lang="ts">
  import type { DamageProfile } from '../types';
  let { profile, compact = false }: { profile: DamageProfile; compact?: boolean } = $props();

  const total = $derived(Math.max(1, profile.adPct + profile.apPct + profile.truePct));
  const segs = $derived([
    { k: 'AD', v: profile.adPct, c: 'bg-dmg-ad', t: 'text-dmg-ad' },
    { k: 'AP', v: profile.apPct, c: 'bg-dmg-ap', t: 'text-dmg-ap' },
    { k: 'TRUE', v: profile.truePct, c: 'bg-dmg-true', t: 'text-dmg-true' },
  ]);
</script>

<div class="flex flex-col gap-1.5">
  <div class="flex overflow-hidden ring-1 ring-obsidian-500 {compact ? 'h-1.5' : 'h-4'}" aria-label="Damage profile">
    {#each segs as s (s.k)}
      <div class="{s.c} transition-[width] duration-500" style="width:{(s.v / total) * 100}%" title="{s.k} {s.v}%"></div>
    {/each}
  </div>
  {#if !compact}
    <div class="flex justify-between font-mono text-xs">
      {#each segs as s (s.k)}
        <span class={s.t}><b class="text-sm">{Math.round(s.v)}%</b> {s.k}</span>
      {/each}
    </div>
  {/if}
</div>
