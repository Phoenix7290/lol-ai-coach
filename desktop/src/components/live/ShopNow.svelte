<script lang="ts">
  import type { ShopRecommendation } from '../../lib/types';
  import { gold } from '../../lib/format';
  import Panel from '../../lib/ui/Panel.svelte';
  import Icon from '../../lib/ui/Icon.svelte';

  let { shop }: { shop: ShopRecommendation } = $props();
  const accent = $derived(shop.urgency === 'high' ? 'hex' : shop.urgency === 'medium' ? 'brass' : 'amber');
  const ready = $derived(shop.goldMissing <= 0);
</script>

<Panel title="Shop Now" icon="coin" accent={accent}>
  <div class="flex items-center gap-4">
    <div class="flex flex-col">
      <span class="glance {shop.shouldRecallNow ? 'text-hex-300' : 'text-brass-300'}">{gold(shop.currentGold)}</span>
      <span class="text-micro uppercase tracking-wider text-ink-500">current gold</span>
    </div>
    <div class="flex-1 border-l border-obsidian-600 pl-4">
      <p class="text-micro uppercase tracking-wider text-ink-500">Next core</p>
      <p class="font-display text-lg font-bold text-ink-100">{shop.nextCoreItem}</p>
      <p class="font-mono text-sm {ready ? 'text-hex-300' : 'text-amber-sig'}">
        {ready ? '✓ Affordable now' : `${gold(shop.goldMissing)} missing`}
      </p>
    </div>
  </div>
  <div
    class="flex items-center gap-2 px-3 py-2 text-sm font-bold uppercase tracking-wider
      {shop.shouldRecallNow ? 'bg-hex-400 text-obsidian-950 shadow-hex-glow' : 'border border-obsidian-500 text-ink-300'}"
  >
    <Icon name={shop.shouldRecallNow ? 'bolt' : 'clock'} size={16} />
    {shop.shouldRecallNow ? 'Recall window — buy now' : 'Hold — not yet'}
    <span class="ml-auto text-micro">{shop.urgency}</span>
  </div>
  {#if shop.componentsReady.length}
    <p class="text-xs text-ink-300">Buy: {#each shop.componentsReady as c, i (c)}<b class="text-brass-300">{c}</b>{i < shop.componentsReady.length - 1 ? ' + ' : ''}{/each}</p>
  {/if}
  <p class="text-xs leading-snug text-ink-500">{shop.reason}</p>
</Panel>
