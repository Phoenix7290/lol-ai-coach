<script lang="ts">
  import type { Tone } from '../types';
  import { toneClass } from '../format';
  let { label, tone = 'neutral' }: { label: string; tone?: Tone } = $props();
</script>

<span class="chip {toneClass[tone]}">{label}</span>
