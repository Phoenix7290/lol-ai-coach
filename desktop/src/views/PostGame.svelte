<script lang="ts">
  import { ipc } from '../lib/ipc';
  import { Polled } from '../lib/poll.svelte';
  import { clock } from '../lib/format';
  import Panel from '../lib/ui/Panel.svelte';
  import ChampBadge from '../lib/ui/ChampBadge.svelte';
  import WinProbChart from '../components/postgame/WinProbChart.svelte';
  import DeathHeatmap from '../components/postgame/DeathHeatmap.svelte';
  import ItemTimingAudit from '../components/postgame/ItemTimingAudit.svelte';
  import PoolProgression from '../components/postgame/PoolProgression.svelte';
  import AutoCoach from '../components/live/AutoCoach.svelte';

  let matchId = $state<string | null>(null);
  const dossier = new Polled(ipc.getPostGameDossier, () => matchId, 0);
  const d = $derived(dossier.data);
  const counts = $derived(
    d ? { b: d.markers.filter((m) => m.kind === 'blunder').length, i: d.markers.filter((m) => m.kind === 'inaccuracy').length, k: d.markers.filter((m) => m.kind === 'key_play').length } : null,
  );
</script>

{#if !d}
  <p class="p-8 text-center text-ink-500">Building post-game dossier…</p>
{:else}
  <div class="flex flex-col gap-3">
    <div class="hex-panel flex flex-wrap items-center gap-4 p-4">
      <ChampBadge name={d.champion} size={56} local />
      <div class="leading-tight">
        <p class="font-display text-2xl font-bold tracking-wide {d.result === 'VICTORY' ? 'text-hex-300' : 'text-crimson-sig'}">{d.result}</p>
        <p class="text-xs text-ink-500">{d.champion} · {d.role} · {clock(d.durationSec)} · Patch {d.patch} · <span class="font-mono">{d.matchId}</span></p>
      </div>
      <dl class="ml-auto grid grid-cols-4 gap-4 text-center">
        <div><dt class="text-micro uppercase tracking-wider text-ink-500">KDA</dt><dd class="font-mono text-lg font-bold">{d.kda}</dd></div>
        <div><dt class="text-micro uppercase tracking-wider text-ink-500">CS/min</dt><dd class="font-mono text-lg font-bold">{d.csPerMin.toFixed(1)}</dd></div>
        <div><dt class="text-micro uppercase tracking-wider text-ink-500">Dmg share</dt><dd class="font-mono text-lg font-bold">{d.damageSharePct}%</dd></div>
        <div><dt class="text-micro uppercase tracking-wider text-ink-500">Vision</dt><dd class="font-mono text-lg font-bold">{d.visionScore}</dd></div>
      </dl>
      {#if counts}
        <p class="w-full font-mono text-sm">
          <span class="text-crimson-sig">{counts.b} ?? blunders</span> ·
          <span class="text-amber-sig">{counts.i} ?! inaccuracies</span> ·
          <span class="text-hex-300">{counts.k} !! key plays</span>
          <span class="ml-2 font-sans text-ink-300">— {d.summaryNote}</span>
        </p>
      {/if}
    </div>

    <div class="grid gap-3 landscape:xl:grid-cols-2">
      <Panel title="Win Probability · Blunder Detector" icon="chart" accent="hex">
        <WinProbChart curve={d.winProbCurve} markers={d.markers} />
      </Panel>
      <Panel title="Death Map · Summoner's Rift" icon="map" accent="crimson">
        <DeathHeatmap deaths={d.deaths} />
      </Panel>
      <Panel title="Item Timing Audit vs Patch Meta" icon="clock">
        <ItemTimingAudit items={d.itemTimings} />
      </Panel>
      <AutoCoach
        contextKind="post_game"
        title="Post-Game Coach"
        prompt={`Post-game ${d.champion} ${d.result} ${d.kda}. ${d.summaryNote} Give the top 3 habits to fix next game.`}
        snapshot={{ matchId: d.matchId, markers: d.markers, deaths: d.deaths, itemTimings: d.itemTimings }}
      />
      <Panel title="Pool Progression · MF / Kai'Sa / Jax / Trundle" icon="trend" class="landscape:xl:col-span-2">
        <PoolProgression pool={d.poolProgression} />
      </Panel>
    </div>
  </div>
{/if}
