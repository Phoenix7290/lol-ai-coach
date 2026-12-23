<script lang="ts">
  // Hexagonal champion monogram (no external art → zero asset/licensing risk offline).
  import { champSlug } from '../format';
  let { name, size = 40, ring = 'stroke-brass-500', local = false }: { name: string; size?: number; ring?: string; local?: boolean } = $props();
</script>

<svg width={size} height={size} viewBox="0 0 40 40" role="img" aria-label={name} class="shrink-0">
  <path d="M20 2 35.6 11v18L20 38 4.4 29V11z" class="fill-obsidian-700 {local ? 'stroke-hex-400' : ring}" stroke-width="1.5" />
  <path d="M20 7 31 13.3v13.4L20 33 9 26.7V13.3z" class="fill-obsidian-850" />
  <text x="20" y="24.5" text-anchor="middle" class="fill-brass-300 font-display text-[12px] font-bold">{champSlug(name)}</text>
</svg>
