<script lang="ts">
  import { ipc } from '../lib/ipc';
  import { app } from '../lib/state.svelte';
  import { Polled } from '../lib/poll.svelte';
  import Panel from '../lib/ui/Panel.svelte';
  import GlanceStrip from '../components/live/GlanceStrip.svelte';
  import ShopNow from '../components/live/ShopNow.svelte';
  import KaisaEvolve from '../components/live/KaisaEvolve.svelte';
  import ThreatCard from '../components/live/ThreatCard.svelte';
  import AutoCoach from '../components/live/AutoCoach.svelte';
  import SafeAlerts from '../components/live/SafeAlerts.svelte';
  import ChampionModule from '../components/live/ChampionModule.svelte';

  const live = new Polled(ipc.getLiveSnapshot, () => app.demoArg, 1000);
  const s = $derived(live.data);
  const top = $derived(s ? (s.topThreats.length ? s.topThreats : [...s.enemyThreats].sort((a, b) => b.threatScore - a.threatScore)).slice(0, 2) : []);
  // Break time = dead or shop window → auto-coach once per transition.
  const breakTime = $derived(!!s && (s.isDead || s.shopCard.shouldRecallNow));
  const coachPrompt = $derived(
    s
      ? `Live ${s.champion} ${s.role} at ${Math.floor(s.gameTimeSec / 60)} min, ${s.kills}/${s.deaths}/${s.assists}, ${s.currentGold}g. Top threats: ${top.map((t) => t.champion).join(', ')}. Give 3 short actionable lines for the next 60s.`
      : '',
  );
</script>

{#if !s}
  <p class="p-8 text-center text-ink-500">Connecting to Live Client Data API…</p>
{:else if !s.active}
  <Panel title="Live Companion" icon="bolt">
    <p class="text-ink-300">No game in progress (Live Client Data API on 127.0.0.1:2999 idle). Switch to <b>Demo</b> to preview.</p>
  </Panel>
{:else}
  <div class="flex flex-col gap-3">
    <GlanceStrip {s} />
    <div class="grid gap-3 md:grid-cols-2 landscape:xl:grid-cols-3">
      <ShopNow shop={s.shopCard} />
      {#if s.kaisaEvolve}
        <KaisaEvolve evo={s.kaisaEvolve} />
      {:else}
        <ChampionModule mod={s.championModule} />
      {/if}
      <SafeAlerts alerts={s.alerts} objectives={s.objectiveClock} />
      {#each top as t, i (t.champion)}
        <ThreatCard threat={t} rank={i + 1} />
      {/each}
      {#if s.kaisaEvolve}<ChampionModule mod={s.championModule} />{/if}
      <AutoCoach contextKind="live" prompt={coachPrompt} snapshot={s} autoTrigger={breakTime} class="md:col-span-2 landscape:xl:col-span-1" />
    </div>
    {#if s.currentItems.length}
      <p class="text-xs text-ink-500">Inventory: {s.currentItems.join(' · ')}</p>
    {/if}
  </div>
{/if}
