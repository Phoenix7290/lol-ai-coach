<script lang="ts">
  import type { MatchMarker, MarkerKind, WinProbPoint } from '../../lib/types';
  import { signed } from '../../lib/format';

  let { curve, markers }: { curve: WinProbPoint[]; markers: MatchMarker[] } = $props();

  const W = 640, H = 260, P = { l: 36, r: 12, t: 16, b: 26 };
  const maxMin = $derived(Math.max(1, ...curve.map((p) => p.minute)));
  const x = (m: number) => P.l + (m / maxMin) * (W - P.l - P.r);
  const y = (wp: number) => P.t + (1 - wp) * (H - P.t - P.b);
  const y50 = y(0.5);

  const line = $derived(curve.map((p, i) => `${i ? 'L' : 'M'}${x(p.minute).toFixed(1)},${y(p.winProb).toFixed(1)}`).join(''));
  const area = $derived(curve.length ? `${line}L${x(curve.at(-1)!.minute)},${y50}L${x(curve[0].minute)},${y50}Z` : '');

  const KIND: Record<MarkerKind, { glyph: string; fill: string; label: string }> = {
    blunder: { glyph: '??', fill: 'fill-crimson-sig', label: 'Blunder' },
    inaccuracy: { glyph: '?!', fill: 'fill-amber-sig', label: 'Inaccuracy' },
    key_play: { glyph: '!!', fill: 'fill-hex-400', label: 'Key play' },
  };

  const wpAt = (m: number) => {
    const exact = curve.find((p) => p.minute === m);
    if (exact) return exact.winProb;
    const a = [...curve].reverse().find((p) => p.minute <= m), b = curve.find((p) => p.minute >= m);
    if (!a || !b) return 0.5;
    return a.winProb + ((b.winProb - a.winProb) * (m - a.minute)) / Math.max(1e-6, b.minute - a.minute);
  };

  let hover = $state<WinProbPoint | null>(null);
  let picked = $state<MatchMarker | null>(null);
  const selected = $derived(
    (picked && markers.includes(picked) ? picked : null) ?? markers.find((m) => m.kind === 'blunder') ?? markers[0] ?? null,
  );

  function onMove(e: PointerEvent) {
    const svg = e.currentTarget as SVGSVGElement;
    const r = svg.getBoundingClientRect();
    const m = (((e.clientX - r.left) / r.width) * W - P.l) / (W - P.l - P.r) * maxMin;
    const near = curve.reduce((a, p) => (Math.abs(p.minute - m) < Math.abs(a.minute - m) ? p : a), curve[0]);
    hover = near ?? null;
  }
</script>

<div class="flex flex-col gap-3">
  <svg viewBox="0 0 {W} {H}" class="w-full select-none" role="img" aria-label="Win probability curve" onpointermove={onMove} onpointerleave={() => (hover = null)}>
    <defs>
      <clipPath id="wp-above"><rect x="0" y="0" width={W} height={y50} /></clipPath>
      <clipPath id="wp-below"><rect x="0" y={y50} width={W} height={H - y50} /></clipPath>
      <linearGradient id="wp-g-up" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="var(--color-hex-400)" stop-opacity="0.45" /><stop offset="1" stop-color="var(--color-hex-400)" stop-opacity="0.02" /></linearGradient>
      <linearGradient id="wp-g-dn" x1="0" x2="0" y1="1" y2="0"><stop offset="0" stop-color="var(--color-crimson-sig)" stop-opacity="0.45" /><stop offset="1" stop-color="var(--color-crimson-sig)" stop-opacity="0.02" /></linearGradient>
    </defs>

    {#each [0, 0.25, 0.5, 0.75, 1] as g (g)}
      <line x1={P.l} x2={W - P.r} y1={y(g)} y2={y(g)} class={g === 0.5 ? 'stroke-brass-600' : 'stroke-obsidian-600'} stroke-dasharray={g === 0.5 ? '4 3' : '2 4'} />
      <text x={P.l - 6} y={y(g) + 3} text-anchor="end" class="fill-ink-500 font-mono text-[10px]">{g * 100}%</text>
    {/each}
    {#each Array.from({ length: Math.floor(maxMin / 5) + 1 }, (_, i) => i * 5) as m (m)}
      <text x={x(m)} y={H - 8} text-anchor="middle" class="fill-ink-500 font-mono text-[10px]">{m}'</text>
    {/each}

    <path d={area} fill="url(#wp-g-up)" clip-path="url(#wp-above)" />
    <path d={area} fill="url(#wp-g-dn)" clip-path="url(#wp-below)" />
    <path d={line} fill="none" class="stroke-brass-300" stroke-width="2" stroke-linejoin="round" />

    {#if hover}
      <line x1={x(hover.minute)} x2={x(hover.minute)} y1={P.t} y2={H - P.b} class="stroke-ink-500" stroke-dasharray="2 2" />
      <circle cx={x(hover.minute)} cy={y(hover.winProb)} r="4" class="fill-obsidian-950 stroke-brass-300" stroke-width="2" />
      <g transform="translate({Math.min(x(hover.minute) + 8, W - 120)},{P.t + 2})">
        <rect width="112" height="36" class="fill-obsidian-950/90 stroke-brass-700" />
        <text x="8" y="15" class="fill-ink-100 font-mono text-[11px]">{hover.minute}' · {Math.round(hover.winProb * 100)}% WP</text>
        <text x="8" y="29" class="font-mono text-[11px] {hover.goldDiff >= 0 ? 'fill-hex-300' : 'fill-crimson-sig'}">{signed(hover.goldDiff, 'g')} gold</text>
      </g>
    {/if}

    {#each markers as mk (mk.minute + mk.kind)}
      {const k = $derived(KIND[mk.kind])}
      {const cx = $derived(x(mk.minute))}
      {const cy = $derived(y(wpAt(mk.minute)))}
      <g
        class="cursor-pointer outline-none"
        role="button"
        tabindex="0"
        aria-label="{k.label} at minute {mk.minute}: {mk.title}"
        onclick={() => (picked = mk)}
        onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && (picked = mk)}
      >
        <circle {cx} {cy} r={selected === mk ? 11 : 9} class="{k.fill} stroke-obsidian-950 transition-all" stroke-width="2" />
        <text x={cx} y={cy + 3.5} text-anchor="middle" class="pointer-events-none fill-obsidian-950 font-mono text-[9px] font-black">{k.glyph}</text>
      </g>
    {/each}
  </svg>

  <div class="flex flex-wrap gap-3 text-micro uppercase tracking-wider text-ink-500">
    {#each Object.entries(KIND) as [kind, k] (kind)}
      <span class="flex items-center gap-1"><svg width="10" height="10"><circle cx="5" cy="5" r="5" class={k.fill} /></svg>{k.glyph} {k.label} ({markers.filter((m) => m.kind === kind).length})</span>
    {/each}
  </div>

  {#if selected}
    {const k = $derived(KIND[selected.kind])}
    <div class="border-l-4 bg-obsidian-950/60 p-3 {selected.kind === 'blunder' ? 'border-crimson-sig' : selected.kind === 'inaccuracy' ? 'border-amber-sig' : 'border-hex-400'}">
      <p class="flex flex-wrap items-baseline gap-2">
        <span class="font-mono text-sm font-bold">{selected.minute}'</span>
        <span class="font-display font-bold text-ink-100">{selected.title}</span>
        <span class="font-mono text-sm {selected.deltaPct >= 0 ? 'text-hex-300' : 'text-crimson-sig'}">{signed(selected.deltaPct, '%')} WP</span>
        <span class="text-micro uppercase tracking-wider text-ink-500">{k.label}</span>
      </p>
      <p class="mt-1 text-sm leading-snug text-ink-300">{selected.explanation}</p>
    </div>
  {/if}
</div>
