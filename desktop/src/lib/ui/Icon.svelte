<script lang="ts" module>
  // Bespoke 24px stroke icon set (hextech-geometric, 1.6 stroke).
  export const ICONS = {
    hex: 'M12 2.5 20.5 7.25v9.5L12 21.5l-8.5-4.75v-9.5z',
    target: 'M12 3v3M12 18v3M3 12h3M18 12h3M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z',
    shield: 'M12 3 19 6v5c0 5-3.2 8.3-7 10-3.8-1.7-7-5-7-10V6z',
    sword: 'M14.5 4H20v5.5L10 19.5 4.5 14zM7 17l-3 3M5.5 13 11 18.5',
    coin: 'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v8M9.5 10h4a1.5 1.5 0 0 1 0 3h-3a1.5 1.5 0 0 0 0 3h4',
    bolt: 'M13 2 4 14h7l-1 8 9-12h-7z',
    brain: 'M9 4a3 3 0 0 0-3 3 3 3 0 0 0-2 5 3 3 0 0 0 2 5 3 3 0 0 0 3 3h0V4zM15 4a3 3 0 0 1 3 3 3 3 0 0 1 2 5 3 3 0 0 1-2 5 3 3 0 0 1-3 3V4z',
    clock: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3 2',
    alert: 'M12 3 2.5 20h19zM12 10v4M12 17h.01',
    skull: 'M12 3a8 8 0 0 0-8 8c0 3 1.5 4.5 3 5.5V20h10v-3.5c1.5-1 3-2.5 3-5.5a8 8 0 0 0-8-8zM9 11h.01M15 11h.01M10 20v-2M14 20v-2',
    eye: 'M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z',
    chart: 'M3 20h18M5 16l4-5 4 3 6-8',
    map: 'M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2zM9 4v14M15 6v14',
    trend: 'M3 17l6-6 4 4 8-8M15 7h6v6',
    crown: 'M3 8l4 4 5-7 5 7 4-4-2 11H5z',
    sync: 'M4 12a8 8 0 0 1 14-5.3L20 9M20 4v5h-5M20 12a8 8 0 0 1-14 5.3L4 15M4 20v-5h5',
    chip: 'M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4',
    flag: 'M5 21V4M5 4h11l-2 4 2 4H5',
    play: 'M7 4l13 8-13 8z',
    stop: 'M6 6h12v12H6z',
    ward: 'M12 3l3 6h-6zM9 9h6l-1 9h-4zM8 21h8',
    spark: 'M12 2v6M12 16v6M2 12h6M16 12h6M5 5l3 3M16 16l3 3M19 5l-3 3M8 16l-3 3',
  } as const;
  export type IconName = keyof typeof ICONS;
</script>

<script lang="ts">
  let { name, size = 18, class: cls = '', title }: { name: IconName; size?: number; class?: string; title?: string } = $props();
</script>

<svg
  width={size}
  height={size}
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width="1.6"
  stroke-linecap="round"
  stroke-linejoin="round"
  class={cls}
  role={title ? 'img' : undefined}
  aria-hidden={title ? undefined : 'true'}
  aria-label={title}
>
  <path d={ICONS[name]} />
</svg>
