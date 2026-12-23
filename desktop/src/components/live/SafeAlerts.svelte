<script lang="ts">
  import type { ObjectiveTimer, VanguardSafeAlert } from '../../lib/types';
  import { clock } from '../../lib/format';
  import Panel from '../../lib/ui/Panel.svelte';
  import Icon, { type IconName } from '../../lib/ui/Icon.svelte';

  let { alerts, objectives }: { alerts: VanguardSafeAlert[]; objectives: ObjectiveTimer[] } = $props();

  const icon: Record<VanguardSafeAlert['kind'], IconName> = {
    unspent_gold: 'coin', anti_tilt: 'skull', objective: 'flag', evolve: 'spark', threat: 'alert',
  };
  const sev = {
    critical: 'border-crimson-sig/70 bg-crimson-deep/40 text-crimson-sig',
    warning: 'border-amber-sig/60 bg-amber-deep/40 text-amber-sig',
    info: 'border-hex-500/50 bg-hex-900/30 text-hex-300',
  };
  const sorted = $derived([...alerts].sort((a, b) => ['critical', 'warning', 'info'].indexOf(a.severity) - ['critical', 'warning', 'info'].indexOf(b.severity)));
</script>

<Panel title="Alerts · Objective Clock" icon="alert" accent={sorted[0]?.severity === 'critical' ? 'crimson' : 'amber'}>
  <ul class="flex flex-col gap-1.5">
    {#each sorted as a (a.id)}
      <li class="flex items-start gap-2.5 border-l-4 px-3 py-2 {sev[a.severity]}">
        <Icon name={icon[a.kind]} size={18} class="mt-0.5 shrink-0" />
        <div class="min-w-0">
          <p class="text-sm font-bold uppercase tracking-wide">{a.title}</p>
          <p class="text-xs leading-snug text-ink-300">{a.detail}</p>
        </div>
      </li>
    {:else}
      <li class="text-sm text-ink-500">No alerts — clean play.</li>
    {/each}
  </ul>
  <div class="grid grid-cols-3 gap-2 border-t border-obsidian-600 pt-3">
    {#each objectives as o (o.name)}
      <div class="flex flex-col items-center text-center">
        <span class="font-mono text-xl font-bold {o.status === 'alive' ? 'text-hex-300' : o.status === 'contested' ? 'text-crimson-sig' : o.nextSpawnSec <= 60 ? 'text-amber-sig' : 'text-ink-100'}">
          {o.status === 'upcoming' ? clock(o.nextSpawnSec) : o.status.toUpperCase()}
        </span>
        <span class="text-micro uppercase leading-tight tracking-wider text-ink-500">{o.name}</span>
      </div>
    {/each}
  </div>
  <p class="text-micro text-ink-700">Objective timers come from official game events only. Enemy spell timers are never tracked.</p>
</Panel>
