<script lang="ts">
  import type { ChampionModuleInsight } from '../../lib/types';
  import { toneClass } from '../../lib/format';
  import Panel from '../../lib/ui/Panel.svelte';

  let { mod }: { mod: ChampionModuleInsight } = $props();
</script>

<Panel title="{mod.champion} Module · {mod.archetype}" icon="sword">
  <p class="font-display text-base font-bold leading-snug text-brass-300">{mod.headline}</p>
  <div class="grid grid-cols-3 gap-2">
    {#each mod.metrics as m (m.label)}
      <div class="border px-2 py-1.5 {toneClass[m.tone]}">
        <p class="font-mono text-lg font-bold">{m.value}</p>
        <p class="text-micro uppercase tracking-wider text-ink-500">{m.label}</p>
      </div>
    {/each}
  </div>
  {#if mod.subjugateTargets?.length}
    <div>
      <p class="hex-label mb-1">R Subjugate priority</p>
      <ul class="flex flex-col gap-1">
        {#each mod.subjugateTargets as t, i (t.champion)}
          <li class="flex items-center gap-2 text-sm {i === 0 ? 'text-hex-300' : 'text-ink-300'}">
            <span class="w-5 font-mono font-bold">{i + 1}.</span>
            <span class="w-24 truncate font-semibold">{t.champion}</span>
            <span class="font-mono text-xs text-ink-500">{t.armor} AR · {t.mr} MR · {t.hp} HP</span>
            <span class="ml-auto font-mono font-bold">{t.priorityScore}</span>
          </li>
        {/each}
      </ul>
    </div>
  {/if}
  <p class="border-l-2 border-hex-500/60 pl-2 text-sm text-ink-100">{mod.actionNote}</p>
</Panel>
