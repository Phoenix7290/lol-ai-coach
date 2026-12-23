<script lang="ts">
  import { app, type View } from './state.svelte';
  import Icon, { type IconName } from './ui/Icon.svelte';

  const tabs: { id: View; label: string; icon: IconName; key: string }[] = [
    { id: 'champ', label: 'Champ Select', icon: 'target', key: '1' },
    { id: 'live', label: 'Live Companion', icon: 'bolt', key: '2' },
    { id: 'post', label: 'Stockfish do LoL', icon: 'chart', key: '3' },
  ];

  function onKey(e: KeyboardEvent) {
    if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLSelectElement) return;
    const t = tabs.find((x) => x.key === e.key);
    if (t) app.view = t.id;
  }
</script>

<svelte:window onkeydown={onKey} />

<nav class="grid grid-cols-3 border-b border-obsidian-600 bg-obsidian-900/80" aria-label="Views">
  {#each tabs as t (t.id)}
    {const active = $derived(app.view === t.id)}
    <button
      class="group relative flex items-center justify-center gap-2 py-3 text-xs font-bold uppercase tracking-[0.18em] transition-colors
        {active ? 'text-brass-300' : 'text-ink-500 hover:text-ink-300'}"
      aria-current={active ? 'page' : undefined}
      onclick={() => (app.view = t.id)}
    >
      <Icon name={t.icon} size={16} class={active ? 'text-hex-400' : ''} />
      <span>{t.label}</span>
      <kbd class="hidden font-mono text-micro text-ink-700 md:inline">{t.key}</kbd>
      <span class="absolute inset-x-6 bottom-0 h-0.5 transition-all {active ? 'bg-brass-400 shadow-[0_0_12px_rgb(226_194_122/0.7)]' : 'bg-transparent'}"></span>
    </button>
  {/each}
</nav>
