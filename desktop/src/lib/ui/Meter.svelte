<script lang="ts">
  // Progress meter with threshold notch. `done` flips it to hex-cyan.
  let {
    label,
    value,
    max,
    unit = '',
    done = false,
    color = 'bg-brass-500',
  }: { label: string; value: number; max: number; unit?: string; done?: boolean; color?: string } = $props();

  const ratio = $derived(Math.min(1, Math.max(0, value / Math.max(1, max))));
</script>

<div class="flex flex-col gap-1">
  <div class="flex items-baseline justify-between text-xs">
    <span class="font-semibold uppercase tracking-wider text-ink-300">{label}</span>
    <span class="font-mono {done ? 'text-hex-300' : 'text-ink-100'}">
      {Math.round(value)}<span class="text-ink-500">/{max}{unit}</span>
    </span>
  </div>
  <div
    class="relative h-2.5 overflow-hidden bg-obsidian-700 ring-1 ring-obsidian-500"
    role="progressbar"
    aria-label={label}
    aria-valuenow={Math.round(value)}
    aria-valuemin={0}
    aria-valuemax={max}
  >
    <div
      class="h-full transition-[width] duration-500 {done ? 'bg-hex-400 shadow-hex-glow' : color}"
      style="width:{ratio * 100}%"
    ></div>
    {#each [0.25, 0.5, 0.75] as t (t)}
      <span class="absolute top-0 h-full w-px bg-obsidian-950/70" style="left:{t * 100}%"></span>
    {/each}
  </div>
</div>
