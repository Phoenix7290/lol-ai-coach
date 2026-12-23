<script lang="ts">
  import { untrack } from 'svelte';
  import { app } from './lib/state.svelte';
  import StatusBar from './lib/StatusBar.svelte';
  import NavTabs from './lib/NavTabs.svelte';
  import ChampSelect from './views/ChampSelect.svelte';
  import Live from './views/Live.svelte';
  import PostGame from './views/PostGame.svelte';

  $effect(() => {
    untrack(() => {
      app.loadScenarios();
      app.refreshStatus();
    });
    const id = setInterval(() => app.refreshStatus(), 5000);
    return () => clearInterval(id);
  });
</script>

<div class="flex min-h-full flex-col">
  <StatusBar />
  <NavTabs />
  <main class="mx-auto w-full max-w-[1800px] flex-1 p-3 sm:p-4">
    {#if app.view === 'champ'}
      <ChampSelect />
    {:else if app.view === 'live'}
      <Live />
    {:else}
      <PostGame />
    {/if}
  </main>
  <footer class="border-t border-obsidian-700 px-4 py-2 text-center text-micro uppercase tracking-[0.2em] text-ink-700">
    Vanguard-safe · Official LCU / Live Client Data / Match-V5 only · No hidden info · No automation · No API key in client
  </footer>
</div>
