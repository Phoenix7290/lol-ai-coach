import type { Tone } from './types';

export const clock = (sec: number): string => {
  const s = Math.max(0, Math.round(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
};

export const pct = (v: number, digits = 0): string => `${(v * 100).toFixed(digits)}%`;

export const gold = (g: number): string => `${Math.round(g).toLocaleString('en-US')}g`;

export const signed = (v: number, suffix = ''): string => `${v > 0 ? '+' : ''}${v}${suffix}`;

/** Text + border + bg utility bundles for semantic tones (cyan=good, crimson=threat). */
export const toneClass: Record<Tone, string> = {
  cyan: 'text-hex-300 border-hex-500/50 bg-hex-900/40',
  gold: 'text-brass-300 border-brass-500/50 bg-brass-800/40',
  amber: 'text-amber-sig border-amber-sig/50 bg-amber-deep/50',
  crimson: 'text-crimson-sig border-crimson-sig/50 bg-crimson-deep/50',
  neutral: 'text-ink-300 border-obsidian-500 bg-obsidian-700/60',
};

export const toneText: Record<Tone, string> = {
  cyan: 'text-hex-300',
  gold: 'text-brass-300',
  amber: 'text-amber-sig',
  crimson: 'text-crimson-sig',
  neutral: 'text-ink-300',
};

/** Map a free-form threat tag to a tone so tags stay glanceable. */
export function tagTone(tag: string): Tone {
  const t = tag.toUpperCase();
  if (/FED|HYPER|BURST|ASSASSIN|DIVE|EXECUTE/.test(t)) return 'crimson';
  if (/CC|ENGAGE|ROOT|STUN|PICK|KNOCK/.test(t)) return 'amber';
  if (/HEAL|SHIELD|SUSTAIN|TANK|ARMOR|MR/.test(t)) return 'gold';
  if (/LOW|SAFE|WEAK/.test(t)) return 'cyan';
  return 'neutral';
}

export const threatTone = (score: number): Tone => (score >= 75 ? 'crimson' : score >= 50 ? 'amber' : 'gold');

export const champSlug = (name: string): string => name.replace(/[^A-Za-z]/g, '').slice(0, 2).toUpperCase();
