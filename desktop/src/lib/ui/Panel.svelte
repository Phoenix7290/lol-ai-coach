<script lang="ts">
  import type { Snippet } from 'svelte';
  import Icon, { type IconName } from './Icon.svelte';

  let {
    title,
    icon,
    accent = 'brass',
    class: cls = '',
    actions,
    children,
  }: {
    title: string;
    icon?: IconName;
    accent?: 'brass' | 'hex' | 'crimson' | 'amber';
    class?: string;
    actions?: Snippet;
    children: Snippet;
  } = $props();

  const bar = {
    brass: 'bg-brass-500',
    hex: 'bg-hex-400 shadow-hex-glow',
    crimson: 'bg-crimson-sig shadow-crimson-glow',
    amber: 'bg-amber-sig',
  };
</script>

<section class="hex-panel flex flex-col gap-3 p-4 {cls}">
  <header class="flex items-center gap-2">
    <span class="h-4 w-1 {bar[accent]}"></span>
    {#if icon}<Icon name={icon} size={16} class="text-brass-400" />{/if}
    <h2 class="hex-label flex-1 truncate">{title}</h2>
    {#if actions}{@render actions()}{/if}
  </header>
  {@render children()}
</section>
