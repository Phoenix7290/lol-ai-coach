<script lang="ts">
  let { ok, label, detail = '' }: { ok: boolean; label: string; detail?: string } = $props();
</script>

<span class="flex items-center gap-1.5 whitespace-nowrap" title={detail || label}>
  <span class="relative flex size-2">
    {#if ok}<span class="absolute inline-flex size-full animate-hex-pulse rounded-full bg-hex-400/60"></span>{/if}
    <span class="relative inline-flex size-2 rounded-full {ok ? 'bg-hex-400' : 'bg-crimson-sig'}"></span>
  </span>
  <span class="text-micro font-semibold uppercase tracking-wider {ok ? 'text-ink-300' : 'text-crimson-sig'}">{label}</span>
  {#if detail}<span class="hidden font-mono text-micro text-ink-500 sm:inline">{detail}</span>{/if}
</span>
