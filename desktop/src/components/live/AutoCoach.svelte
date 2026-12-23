<script lang="ts">
  // Break Time Auto-Coach: streams an Ollama answer token-by-token.
  // Auto-fires when `autoTrigger` flips to true (e.g. player died / shop open).
  import { untrack } from 'svelte';
  import { streamCoach } from '../../lib/ipc';
  import { app } from '../../lib/state.svelte';
  import type { CoachContextKind } from '../../lib/types';
  import Panel from '../../lib/ui/Panel.svelte';
  import Icon from '../../lib/ui/Icon.svelte';

  let {
    contextKind,
    prompt,
    snapshot,
    title = 'Break Time Auto-Coach',
    autoTrigger = false,
    class: cls = '',
  }: { contextKind: CoachContextKind; prompt: string; snapshot?: unknown; title?: string; autoTrigger?: boolean; class?: string } = $props();

  let text = $state('');
  let model = $state('');
  let error = $state<string | null>(null);
  let streaming = $state(false);
  let cancel: (() => void) | null = null;

  async function ask() {
    cancel?.();
    text = '';
    error = null;
    streaming = true;
    const requestId = `${contextKind}-${Date.now().toString(36)}`;
    cancel = await streamCoach(
      { requestId, contextKind, prompt, snapshotJson: snapshot ? JSON.stringify(snapshot) : null },
      (c) => {
        if (c.model) model = c.model;
        if (c.error) error = c.error;
        text += c.token;
        if (c.done) streaming = false;
      },
    );
  }

  function stop() {
    cancel?.();
    cancel = null;
    streaming = false;
  }

  $effect(() => {
    if (autoTrigger) untrack(ask);
  });
  $effect(() => () => cancel?.());

  const fallbackModel = $derived(contextKind === 'post_game' ? app.status.ollamaPostModel : app.status.ollamaLiveModel);
</script>

<Panel {title} icon="brain" accent="hex" class={cls}>
  {#snippet actions()}
    <span class="font-mono text-micro text-ink-500">{model || fallbackModel}</span>
    {#if streaming}
      <button class="flex items-center gap-1 border border-crimson-sig/50 px-2 py-0.5 text-micro font-bold uppercase text-crimson-sig" onclick={stop}>
        <Icon name="stop" size={11} /> Stop
      </button>
    {:else}
      <button class="flex items-center gap-1 border border-hex-500/60 px-2 py-0.5 text-micro font-bold uppercase text-hex-300 hover:bg-hex-900/50" onclick={ask}>
        <Icon name="play" size={11} /> {text ? 'Re-ask' : 'Ask coach'}
      </button>
    {/if}
  {/snippet}
  <div class="min-h-20 border-l-2 border-hex-500/40 bg-obsidian-950/60 p-3 text-sm leading-relaxed text-ink-100" aria-live="polite">
    {#if error}
      <p class="text-amber-sig">Coach offline: {error}</p>
    {:else if text}
      {text}{#if streaming}<span class="ml-0.5 inline-block h-4 w-1.5 translate-y-0.5 animate-caret bg-hex-400"></span>{/if}
    {:else if streaming}
      <span class="text-ink-500">Thinking on {fallbackModel}…</span>
    {:else}
      <span class="text-ink-500">{contextKind === 'live' ? 'Auto-fires on death timers & recall windows.' : 'Structured facts in, coaching out.'} Press <b class="text-hex-300">Ask coach</b> anytime.</span>
    {/if}
  </div>
</Panel>
