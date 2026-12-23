<script lang="ts">
  let { steps }: { steps: string[] } = $props();
</script>

<ol class="relative ml-2 border-l border-brass-700/70">
  {#each steps as step, i (i)}
    {const [head, ...rest] = $derived(step.split(':'))}
    <li class="relative pb-3 pl-5 last:pb-0">
      <span class="absolute -left-[7px] top-1 size-3 rotate-45 border border-brass-500 {i === 0 ? 'bg-hex-400' : 'bg-obsidian-800'}"></span>
      {#if rest.length}
        <p class="font-mono text-xs font-bold text-brass-300">{head}</p>
        <p class="text-sm leading-snug text-ink-100">{rest.join(':').trim()}</p>
      {:else}
        <p class="text-sm leading-snug text-ink-100">{step}</p>
      {/if}
    </li>
  {/each}
</ol>
