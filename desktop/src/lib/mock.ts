// Realistic browser-preview fixtures. Used ONLY when the Tauri runtime is
// absent (vite dev / static preview) or a command fails. No RIOT_API_KEY,
// no hidden-information data: everything here is what the official LCU /
// Live Client Data / Match-V5 APIs would legitimately expose.
import type {
  ChampSelectState,
  ChampionModuleInsight,
  ChampionThreatProfile,
  KaisaEvolveStatus,
  LiveEnemyThreat,
  LiveSnapshot,
  PoolRecommendation,
  PostGameDossier,
  RuneRecommendation,
  SystemStatus,
  WinProbPoint,
  MatchMarker,
  DeathEvent,
  Mode,
} from './types';

export const POOL = ["Kai'Sa", 'Miss Fortune', 'Jax', 'Trundle'] as const;
export const PATCH = '16.24';

export function mockStatus(mode: Mode = 'demo'): SystemStatus {
  return {
    mode,
    patch: PATCH,
    syncConnected: true,
    syncUrl: 'http://192.168.1.220:8787',
    ollamaConnected: true,
    ollamaUrl: 'http://127.0.0.1:11434',
    ollamaLiveModel: 'qwen3:8b',
    ollamaPostModel: 'qwen3:14b',
    lcuConnected: false,
    lcuPhase: 'Preview',
    liveApiConnected: false,
    onnxLoaded: false,
    onnxLatencyMs: 0.8,
    updatedAt: new Date().toISOString(),
  };
}

const ROLE_OF: Record<string, string> = {
  "Kai'Sa": 'BOTTOM',
  'Miss Fortune': 'BOTTOM',
  Jax: 'TOP',
  Trundle: 'JUNGLE',
};

const RECS: PoolRecommendation[] = [
  {
    champion: "Kai'Sa",
    role: 'BOTTOM',
    fitScore: 86,
    verdict: 'BEST FIT',
    reason: 'Enemy backline is squishy and immobile (Jinx/Lux). Kai\'Sa R + W evolve punishes low-mobility carries.',
    keyCounters: ['Leona all-in Lv2', 'Malphite R'],
  },
  {
    champion: 'Miss Fortune',
    role: 'BOTTOM',
    fitScore: 78,
    verdict: 'STRONG',
    reason: 'Enemy front-to-back teamfight funnels into choke points — Bullet Time wins 5v5s in river.',
    keyCounters: ['Leona engage cancels R', 'Long-range poke'],
  },
  {
    champion: 'Jax',
    role: 'TOP',
    fitScore: 64,
    verdict: 'VIABLE',
    reason: 'Malphite armor stacking hurts Jax early; scales into side-lane split pressure after Trinity.',
    keyCounters: ['Malphite Thunderclap AS slow', 'Exhaust'],
  },
  {
    champion: 'Trundle',
    role: 'JUNGLE',
    fitScore: 71,
    verdict: 'STRONG',
    reason: 'Malphite + Leona = two tanks: Subjugate steals 40% of their resists on contact.',
    keyCounters: ['Kiting comps', 'Early invade by Lee Sin'],
  },
];

const RUNES: Record<string, RuneRecommendation> = {
  "Kai'Sa": {
    primaryTree: 'Precision',
    keystone: 'Lethal Tempo',
    primaryRunes: ['Presence of Mind', 'Legend: Alacrity', 'Cut Down'],
    secondaryTree: 'Domination',
    secondaryRunes: ['Sudden Impact', 'Treasure Hunter'],
    shards: ['Attack Speed', 'Adaptive Force', 'Health Scaling'],
  },
  'Miss Fortune': {
    primaryTree: 'Precision',
    keystone: 'Press the Attack',
    primaryRunes: ['Presence of Mind', 'Legend: Bloodline', 'Coup de Grace'],
    secondaryTree: 'Sorcery',
    secondaryRunes: ['Absolute Focus', 'Gathering Storm'],
    shards: ['Adaptive Force', 'Adaptive Force', 'Health Scaling'],
  },
  Jax: {
    primaryTree: 'Precision',
    keystone: 'Lethal Tempo',
    primaryRunes: ['Triumph', 'Legend: Alacrity', 'Last Stand'],
    secondaryTree: 'Resolve',
    secondaryRunes: ['Second Wind', 'Unflinching'],
    shards: ['Attack Speed', 'Adaptive Force', 'Health Scaling'],
  },
  Trundle: {
    primaryTree: 'Precision',
    keystone: 'Conqueror',
    primaryRunes: ['Triumph', 'Legend: Haste', 'Last Stand'],
    secondaryTree: 'Inspiration',
    secondaryRunes: ['Magical Footwear', 'Cosmic Insight'],
    shards: ['Attack Speed', 'Adaptive Force', 'Health Scaling'],
  },
};

const PLANS: Record<string, string[]> = {
  "Kai'Sa": [
    '0–3 min: Concede Lv2 to Leona; stand behind casters, never in her E line.',
    '3–6 min: Farm with Q isolation on casters; W only on rooted/CC\'d targets.',
    '6 min: Lv6 R threat — look for Lux E-miss windows, track your jungler gank path.',
    '7–10 min: First back at 1300g → Kraken Slayer components / Noonquiver.',
  ],
  'Miss Fortune': [
    '0–3 min: Q bounce on last-hit casters for free poke on Jinx.',
    '3–6 min: Press the Attack trades when Leona E is down (manual note only).',
    '6 min: Bullet Time from fog-safe angle on dragon pit.',
    '7–10 min: First back at 1100g → Serrated Dirk / Long Sword.',
  ],
  Jax: [
    '0–3 min: Respect Malphite Q poke; take tower farm with W reset.',
    '3–6 min: All-in only after Malphite Q misses or when Lv3 E advantage.',
    '6 min: Ward river tri-bush; Malphite R threat to bot.',
    '7–10 min: Sheen first back; Teleport to dragon if bot is 2v2 ahead.',
  ],
  Trundle: [
    '0–3 min: Full clear blue-side → gank top (Malphite has no escape before 6).',
    '3–6 min: Track your Scuttle timer 3:30; pillar wall to cut enemy retreat.',
    '6 min: Subjugate the highest-resist tank in fights.',
    '7–10 min: Contest Void Grubs with top priority.',
  ],
};

export function mockChampSelect(demoChampion?: string | null): ChampSelectState {
  const sel = demoChampion && ROLE_OF[demoChampion] ? demoChampion : "Kai'Sa";
  return {
    active: true,
    queueLabel: 'Ranked Solo/Duo · Preview',
    allyPicks: [
      { champion: 'Ornn', role: 'TOP', isLocalPlayer: sel === 'Jax' },
      { champion: 'Viego', role: 'JUNGLE', isLocalPlayer: sel === 'Trundle' },
      { champion: 'Ahri', role: 'MIDDLE', isLocalPlayer: false },
      { champion: sel === 'Miss Fortune' ? 'Miss Fortune' : "Kai'Sa", role: 'BOTTOM', isLocalPlayer: ROLE_OF[sel] === 'BOTTOM' },
      { champion: 'Nautilus', role: 'UTILITY', isLocalPlayer: false },
    ],
    enemyPicks: [
      { champion: 'Malphite', role: 'TOP', isLocalPlayer: false },
      { champion: 'Lee Sin', role: 'JUNGLE', isLocalPlayer: false },
      { champion: 'Lux', role: 'MIDDLE', isLocalPlayer: false },
      { champion: 'Jinx', role: 'BOTTOM', isLocalPlayer: false },
      { champion: 'Leona', role: 'UTILITY', isLocalPlayer: false },
    ],
    bans: ['Zed', 'Draven', 'Yasuo', 'Blitzcrank', 'Fiora', 'Kayn', 'Caitlyn', 'Rell', 'Smolder', 'Skarner'],
    enemyDamageProfile: { adPct: 46, apPct: 47, truePct: 7 },
    threatTags: ['HARD CC ×3', 'ENGAGE', 'SHIELD', 'POKE', 'LOW HEAL'],
    recommendations: [...RECS].sort((a, b) => b.fitScore - a.fitScore),
    selectedChampion: sel,
    recommendedRunes: RUNES[sel],
    gameplanFirst10Min: PLANS[sel],
    anonymizedNotice: 'Ranked lobby names stay anonymized — only public picks/bans are read.',
  };
}

const THREATS: LiveEnemyThreat[] = [
  {
    champion: 'Jinx', role: 'BOTTOM', kills: 6, deaths: 1, assists: 3, cs: 168, threatScore: 88,
    damageProfile: { adPct: 92, apPct: 6, truePct: 2 }, tags: ['FED', 'HYPERCARRY', 'RESET'],
    counterItem: 'Randuin\'s Omen', positioningRule: 'Dive only after Chompers are down; never stand in a straight line to her W.', isFed: true,
  },
  {
    champion: 'Leona', role: 'UTILITY', kills: 1, deaths: 2, assists: 8, cs: 24, threatScore: 71,
    damageProfile: { adPct: 10, apPct: 70, truePct: 20 }, tags: ['HARD CC', 'ENGAGE', 'TANK'],
    counterItem: 'Mercury\'s Treads', positioningRule: 'Keep a minion between you and Leona; E range ≈ 900 units.', isFed: false,
  },
  {
    champion: 'Lux', role: 'MIDDLE', kills: 3, deaths: 3, assists: 4, cs: 141, threatScore: 58,
    damageProfile: { adPct: 4, apPct: 96, truePct: 0 }, tags: ['POKE', 'ROOT', 'BURST'],
    counterItem: 'Maw of Malmortius', positioningRule: 'Side-step Q at max range; fight after her binding is used.', isFed: false,
  },
  {
    champion: 'Malphite', role: 'TOP', kills: 1, deaths: 2, assists: 2, cs: 132, threatScore: 52,
    damageProfile: { adPct: 15, apPct: 80, truePct: 5 }, tags: ['ENGAGE', 'ARMOR STACK', 'AOE CC'],
    counterItem: 'Lord Dominik\'s Regards', positioningRule: 'Spread from allies ≥ 300 units around objectives.', isFed: false,
  },
  {
    champion: 'Lee Sin', role: 'JUNGLE', kills: 2, deaths: 4, assists: 3, cs: 98, threatScore: 41,
    damageProfile: { adPct: 85, apPct: 0, truePct: 15 }, tags: ['DIVE', 'PICK'],
    counterItem: 'Plated Steelcaps', positioningRule: 'Hug allies; Lee kick needs a ward/ally to reach you.', isFed: false,
  },
];

function kaisa(tick: number): KaisaEvolveStatus {
  const ad = Math.min(100, 62 + tick * 0.6);
  return {
    bonusAd: Math.round(ad), bonusAp: 18, bonusAsPct: 78,
    qEvolved: ad >= 100, wEvolved: false, eEvolved: false,
    qThreshold: 100, wThreshold: 100, eThreshold: 100,
    cheapestQItem: 'Pickaxe (875g)', cheapestWItem: 'Needlessly Large Rod (1200g)', cheapestEItem: 'Recurve Bow (700g)',
  };
}

function moduleFor(champ: string): ChampionModuleInsight {
  switch (champ) {
    case 'Miss Fortune':
      return {
        champion: champ, archetype: 'Lethality / Crit', headline: 'Bullet Time lands on 3 targets in dragon pit',
        metrics: [
          { label: 'Love Tap bonus', value: '+82', tone: 'cyan' },
          { label: 'Q bounce crit', value: '412', tone: 'gold' },
          { label: 'R total', value: '1,840', tone: 'cyan' },
        ],
        actionNote: 'Hold R for dragon fight in 1:20 — channel from behind Nautilus.',
      };
    case 'Jax':
      return {
        champion: champ, archetype: 'Side-lane duelist', headline: 'Trinity spike: you win 1v1 vs Malphite now',
        metrics: [
          { label: 'Grandmaster stacks', value: '3rd hit', tone: 'cyan' },
          { label: 'Counter Strike', value: 'Ready', tone: 'cyan' },
          { label: 'Side-lane pressure', value: 'High', tone: 'gold' },
        ],
        actionNote: 'Push bot side wave to river, then reset before Herald.',
      };
    case 'Trundle':
      return {
        champion: champ, archetype: 'Anti-tank skirmisher', headline: 'Subjugate Malphite — 168 armor to steal',
        metrics: [
          { label: 'Resist steal', value: '40%', tone: 'cyan' },
          { label: 'Pillar', value: 'Ready', tone: 'cyan' },
          { label: 'Smite', value: '2 charges', tone: 'gold' },
        ],
        actionNote: 'Pillar behind Leona when she engages to cut her retreat.',
        subjugateTargets: [
          { champion: 'Malphite', armor: 168, mr: 64, hp: 2810, priorityScore: 92, note: 'Armor stacker — maximum resist steal' },
          { champion: 'Leona', armor: 121, mr: 88, hp: 2440, priorityScore: 81, note: 'Engage tank — neutralize frontline' },
          { champion: 'Jinx', armor: 62, mr: 38, hp: 1720, priorityScore: 55, note: 'Squishy — only if reachable' },
        ],
      };
    default:
      return {
        champion: "Kai'Sa", archetype: 'Hybrid hyper-carry', headline: 'Q Evolve is 1 item away — Isolation burst online',
        metrics: [
          { label: 'Plasma stacks', value: '4/5', tone: 'gold' },
          { label: 'Isolated Q', value: '685', tone: 'cyan' },
          { label: 'R shield', value: '312', tone: 'cyan' },
        ],
        actionNote: 'Flank Jinx only after Leona burns E — R onto Plasma-marked target.',
      };
  }
}

export function mockLive(demoChampion?: string | null, tick = 0): LiveSnapshot {
  const champ = demoChampion && ROLE_OF[demoChampion] ? demoChampion : "Kai'Sa";
  const gold = 1180 + ((tick * 23) % 900);
  const t = 14 * 60 + 32 + tick;
  const objT = (base: number) => Math.max(0, base - tick);
  return {
    active: true,
    gameTimeSec: t,
    champion: champ,
    role: ROLE_OF[champ],
    level: 11, currentGold: gold, totalGold: 6420 + tick * 6, cs: 128 + Math.floor(tick / 6),
    kills: 3, deaths: 3, assists: 4, isDead: false, respawnTimerSec: 0,
    winProb: 0.46 + Math.sin(tick / 8) * 0.03, winProbLatencyMs: 0.9,
    shopCard: {
      shouldRecallNow: gold >= 1300,
      urgency: gold >= 1600 ? 'high' : gold >= 1300 ? 'medium' : 'low',
      currentGold: gold,
      nextCoreItem: champ === 'Jax' ? 'Trinity Force' : champ === 'Trundle' ? 'Sundered Sky' : champ === 'Miss Fortune' ? 'The Collector' : 'Kraken Slayer',
      goldMissing: Math.max(0, 1300 - gold),
      componentsReady: gold >= 1300 ? ['Pickaxe', 'Dagger'] : ['Dagger'],
      reason: gold >= 1300 ? 'Wave is crashing into enemy tower — safe recall window, component completes Q evolve.' : 'Hold: shove the next wave first; 1 component short.',
    },
    kaisaEvolve: champ === "Kai'Sa" ? kaisa(tick) : null,
    championModule: moduleFor(champ),
    enemyThreats: THREATS,
    topThreats: THREATS.slice(0, 2),
    alerts: [
      ...(gold >= 1300 ? [{ id: 'gold', severity: 'warning' as const, kind: 'unspent_gold' as const, title: `${gold}g unspent`, detail: 'A completed component would add ~8% damage to the next fight.' }] : []),
      { id: 'tilt', severity: 'critical', kind: 'anti_tilt', title: '2 deaths in 90s', detail: 'Chain-death pattern: play for farm under tower until your jungler is topside.' },
      { id: 'drag', severity: 'info', kind: 'objective', title: 'Dragon in 1:20', detail: 'Official timer from game events. Shove bot wave by 0:40 and group.' },
    ],
    objectiveClock: [
      { name: 'Dragon', nextSpawnSec: objT(80), status: objT(80) === 0 ? 'alive' : 'upcoming' },
      { name: 'Void Grubs / Herald', nextSpawnSec: 0, status: 'alive' },
      { name: 'Baron Nashor', nextSpawnSec: objT(328), status: 'upcoming' },
    ],
    currentItems: ['Doran\'s Blade', 'Berserker\'s Greaves', 'Pickaxe', 'Stealth Ward'],
    source: 'demo',
  };
}

function curve(): WinProbPoint[] {
  const pts: WinProbPoint[] = [];
  const shape = [50, 52, 55, 54, 51, 47, 49, 53, 58, 56, 42, 40, 44, 48, 52, 57, 61, 60, 63, 55, 38, 41, 47, 54, 62, 70, 74, 79, 85, 91, 96];
  shape.forEach((wp, m) => pts.push({ minute: m, winProb: wp / 100, goldDiff: Math.round((wp - 50) * 95 + Math.sin(m) * 120) }));
  return pts;
}

const MARKERS: MatchMarker[] = [
  { minute: 5, kind: 'inaccuracy', deltaPct: -4, title: 'Lv3 trade into Leona Lv3', explanation: 'Traded with Leona E available; lost 40% HP and a wave.' },
  { minute: 8, kind: 'key_play', deltaPct: 5, title: 'Double kill bot', explanation: 'Waited for Leona E cooldown (seen on-screen), engaged with W → R.' },
  { minute: 10, kind: 'blunder', deltaPct: -14, title: 'Facecheck pre-dragon', explanation: 'Walked into an unwarded river bush 40s before dragon; died to Lee + Leona, enemy took dragon free.' },
  { minute: 16, kind: 'key_play', deltaPct: 4, title: 'Herald → first tower', explanation: 'Used Herald on mid; 650g plates share.' },
  { minute: 20, kind: 'blunder', deltaPct: -17, title: 'Isolated side-lane death', explanation: 'Pushed bot at 20:00 with 3 enemies missing and Baron up in 40s. Team lost 4v5 Baron.' },
  { minute: 25, kind: 'key_play', deltaPct: 8, title: 'Ace from flank', explanation: 'R onto Jinx after Malphite R used — triple kill, Elder secured.' },
];

const DEATHS: DeathEvent[] = [
  { id: 'd1', timestampSec: 312, x: 11900, y: 2200, killer: 'Leona', damageBreakdown: [{ source: 'Leona', physical: 120, magic: 410, trueDmg: 60 }, { source: 'Jinx', physical: 520, magic: 0, trueDmg: 0 }], nearbyWards: 1, preObjectiveFlag: false, objectiveContext: null, lesson: 'Lv3 all-in with Leona E up. Track her E cooldown visually before trading.' },
  { id: 'd2', timestampSec: 598, x: 9300, y: 4400, killer: 'Lee Sin', damageBreakdown: [{ source: 'Lee Sin', physical: 610, magic: 0, trueDmg: 85 }, { source: 'Leona', physical: 60, magic: 280, trueDmg: 40 }], nearbyWards: 0, preObjectiveFlag: true, objectiveContext: 'Dragon spawned 38s later — taken by enemy', lesson: 'Never facecheck river within 60s of dragon. Sweep with Oracle or walk with support.' },
  { id: 'd3', timestampSec: 1205, x: 12900, y: 6200, killer: 'Malphite', damageBreakdown: [{ source: 'Malphite', physical: 140, magic: 690, trueDmg: 0 }, { source: 'Jinx', physical: 780, magic: 0, trueDmg: 0 }, { source: 'Lux', physical: 0, magic: 540, trueDmg: 0 }], nearbyWards: 0, preObjectiveFlag: true, objectiveContext: 'Baron spawned 40s later — 4v5 lost', lesson: '3 enemies missing + Baron soon = back off the side lane. Ping and group.' },
  { id: 'd4', timestampSec: 1430, x: 6800, y: 7300, killer: 'Jinx', damageBreakdown: [{ source: 'Jinx', physical: 1180, magic: 0, trueDmg: 0 }, { source: 'Lux', physical: 0, magic: 320, trueDmg: 0 }], nearbyWards: 2, preObjectiveFlag: false, objectiveContext: null, lesson: 'Flanked before Malphite R was used; wait for engage tool to be spent.' },
];

export function mockPostGame(matchId?: string | null): PostGameDossier {
  return {
    matchId: matchId ?? 'BR1_3299826312',
    patch: PATCH,
    champion: "Kai'Sa",
    role: 'BOTTOM',
    result: 'VICTORY',
    durationSec: 30 * 60 + 41,
    kda: '11 / 4 / 7',
    csPerMin: 7.6,
    damageSharePct: 31,
    visionScore: 24,
    winProbCurve: curve(),
    markers: MARKERS,
    deaths: DEATHS,
    itemTimings: [
      { item: 'Kraken Slayer', playerMin: 12.8, metaMin: 11.5, diffMin: 1.3, status: 'behind' },
      { item: 'Nashor\'s Tooth', playerMin: 19.2, metaMin: 19.6, diffMin: -0.4, status: 'on_pace' },
      { item: 'Guinsoo\'s Rageblade', playerMin: 23.1, metaMin: 25.0, diffMin: -1.9, status: 'ahead' },
      { item: 'Zhonya\'s Hourglass', playerMin: 29.4, metaMin: 28.8, diffMin: 0.6, status: 'on_pace' },
    ],
    poolProgression: [
      { champion: "Kai'Sa", role: 'BOTTOM', games: 34, winRatePct: 55.9, avgKda: '3.4', avgCsPerMin: 7.4, trend: 'up' },
      { champion: 'Miss Fortune', role: 'BOTTOM', games: 41, winRatePct: 51.2, avgKda: '2.9', avgCsPerMin: 7.1, trend: 'flat' },
      { champion: 'Jax', role: 'TOP', games: 18, winRatePct: 44.4, avgKda: '2.1', avgCsPerMin: 6.6, trend: 'down' },
      { champion: 'Trundle', role: 'JUNGLE', games: 12, winRatePct: 58.3, avgKda: '3.8', avgCsPerMin: 5.9, trend: 'up' },
    ],
    summaryNote: 'Two pre-objective deaths cost ~31% win probability. Your teamfight execution (min 25) is top-tier; the leak is map awareness 60s before Dragon/Baron.',
  };
}

export function mockThreatProfiles(): ChampionThreatProfile[] {
  return THREATS.map(({ champion, damageProfile, tags, counterItem, positioningRule }) => ({
    champion, archetype: tags[0] ?? 'UNKNOWN', damageProfile, tags, counterItem, positioningRule,
  }));
}

export const MOCK_COACH_REPLY: Record<string, string> = {
  live: 'Respawn check: you died 2× in 90s to Leona engage. Next 60s → farm the bot wave under tower, buy Pickaxe (Q evolve: 100 bonus AD). Group for Dragon at 15:52 behind Nautilus; flank Jinx only AFTER Leona uses E.',
  champ_select: 'Enemy is 47% AP / 46% AD with 3 hard-CC sources. Lock Kai\'Sa: Lethal Tempo, rush Kraken → Nashor for W evolve. Play for Lv6 when Leona\'s E is down.',
  post_game: 'Your biggest leak: 2 of 4 deaths happened <60s before an objective with zero nearby wards. Fix: at 1:00 before Dragon/Baron, buy Control Ward and walk river with your support.',
};
