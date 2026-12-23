<script lang="ts">
  import { ipc } from '../lib/ipc';
  import { app } from '../lib/state.svelte';
  import { Polled } from '../lib/poll.svelte';
  import { tagTone } from '../lib/format';
  import Panel from '../lib/ui/Panel.svelte';
  import Chip from '../lib/ui/Chip.svelte';
  import DamageBar from '../lib/ui/DamageBar.svelte';
  import TeamColumn from '../components/champselect/TeamColumn.svelte';
  import RecommendationList from '../components/champselect/RecommendationList.svelte';
  import RunePlan from '../components/champselect/RunePlan.svelte';
  import Gameplan from '../components/champselect/Gameplan.svelte';
  import AutoCoach from '../components/live/AutoCoach.svelte';

  const cs = new Polled(ipc.getChampSelectState, () => app.demoArg, 3000);
  const s = $derived(cs.data);
</script>

{#if !s}
  <p class="p-8 text-center text-ink-500">Reading Champ Select…</p>
{:else if !s.active}
  <Panel title="Champ Select" icon="target">
    <p class="text-ink-300">No active Champ Select. Lobby phase: <b class="text-brass-300">{app.status.lcuPhase}</b>. Switch to <b>Demo</b> to preview.</p>
  </Panel>
{:else}
  <div class="grid gap-3 md:grid-cols-2 landscape:xl:grid-cols-3">
    <Panel title="Lobby · {s.queueLabel}" icon="hex" class="md:col-span-2 landscape:xl:col-span-1">
      <div class="grid grid-cols-2 gap-3">
        <div><p class="hex-label mb-1.5 text-hex-300!">Allies</p><TeamColumn side="ally" picks={s.allyPicks} /></div>
        <div><p class="hex-label mb-1.5 text-right text-crimson-sig!">Enemies</p><TeamColumn side="enemy" picks={s.enemyPicks} /></div>
      </div>
      {#if s.bans.length}
        <div class="flex flex-wrap items-center gap-1.5 text-xs">
          <span class="hex-label">Bans</span>
          {#each s.bans as b (b)}<span class="text-ink-500 line-through decoration-crimson-sig/70">{b}</span>{/each}
        </div>
      {/if}
      <p class="text-micro text-ink-500">🔒 {s.anonymizedNotice}</p>
    </Panel>

    <Panel title="Enemy Damage Profile" icon="shield" accent="crimson">
      <DamageBar profile={s.enemyDamageProfile} />
      <div class="flex flex-wrap gap-1.5">
        {#each s.threatTags as t (t)}<Chip label={t} tone={tagTone(t)} />{/each}
      </div>
      <p class="text-xs text-ink-500">
        Itemize vs the dominant type:
        <b class="text-ink-300">{s.enemyDamageProfile.adPct >= s.enemyDamageProfile.apPct ? 'Armor first' : 'Magic resist first'}</b>
        {#if Math.abs(s.enemyDamageProfile.adPct - s.enemyDamageProfile.apPct) < 12}· mixed comp, prioritize HP{/if}
      </p>
    </Panel>

    <Panel title="Best Fit · Your Pool" icon="crown" accent="hex" class="md:row-span-2">
      <RecommendationList recs={s.recommendations} selected={s.selectedChampion} />
    </Panel>

    <Panel title="Patch Runes · {s.selectedChampion}" icon="spark">
      <RunePlan runes={s.recommendedRunes} />
    </Panel>

    <Panel title="First 10 Minutes" icon="clock">
      <Gameplan steps={s.gameplanFirst10Min} />
    </Panel>

    <AutoCoach
      contextKind="champ_select"
      title="Draft Coach"
      prompt={`Champ select: I play ${s.selectedChampion}. Enemy: ${s.enemyPicks.map((p) => p.champion).join(', ')}. Give a 3-line draft plan.`}
      snapshot={s}
    />
  </div>
{/if}
