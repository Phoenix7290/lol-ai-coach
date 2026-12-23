// 1:1 mirror of the Tauri v2 IPC contract posted by @tauri-rust (board #6).
// All fields camelCase. Keep in sync with desktop/src-tauri/src/commands.rs.

export type Mode = 'demo' | 'live';
export type Tone = 'cyan' | 'gold' | 'amber' | 'crimson' | 'neutral';

export interface SystemStatus {
  mode: Mode;
  patch: string;
  syncConnected: boolean;
  syncUrl: string;
  ollamaConnected: boolean;
  ollamaUrl: string;
  ollamaLiveModel: string;
  ollamaPostModel: string;
  lcuConnected: boolean;
  lcuPhase: string;
  liveApiConnected: boolean;
  onnxLoaded: boolean;
  onnxLatencyMs: number;
  updatedAt: string;
}

export interface DamageProfile {
  adPct: number;
  apPct: number;
  truePct: number;
}

export interface ChampPick {
  champion: string;
  role: string;
  isLocalPlayer: boolean;
}

export interface PoolRecommendation {
  champion: string;
  role: string;
  fitScore: number;
  verdict: string;
  reason: string;
  keyCounters: string[];
}

export interface RuneRecommendation {
  primaryTree: string;
  keystone: string;
  primaryRunes: string[];
  secondaryTree: string;
  secondaryRunes: string[];
  shards: string[];
}

export interface ChampSelectState {
  active: boolean;
  queueLabel: string;
  allyPicks: ChampPick[];
  enemyPicks: ChampPick[];
  bans: string[];
  enemyDamageProfile: DamageProfile;
  threatTags: string[];
  recommendations: PoolRecommendation[];
  selectedChampion: string;
  recommendedRunes: RuneRecommendation;
  gameplanFirst10Min: string[];
  anonymizedNotice: string;
}

export interface ShopRecommendation {
  shouldRecallNow: boolean;
  urgency: 'low' | 'medium' | 'high';
  currentGold: number;
  nextCoreItem: string;
  goldMissing: number;
  componentsReady: string[];
  reason: string;
}

export interface KaisaEvolveStatus {
  bonusAd: number;
  bonusAp: number;
  bonusAsPct: number;
  qEvolved: boolean;
  wEvolved: boolean;
  eEvolved: boolean;
  qThreshold: number;
  wThreshold: number;
  eThreshold: number;
  cheapestQItem: string;
  cheapestWItem: string;
  cheapestEItem: string;
}

export interface TrundleSubjugateTarget {
  champion: string;
  armor: number;
  mr: number;
  hp: number;
  priorityScore: number;
  note: string;
}

export interface ChampionModuleInsight {
  champion: string;
  archetype: string;
  headline: string;
  metrics: { label: string; value: string; tone: Tone }[];
  actionNote: string;
  subjugateTargets?: TrundleSubjugateTarget[] | null;
}

export interface LiveEnemyThreat {
  champion: string;
  role: string;
  kills: number;
  deaths: number;
  assists: number;
  cs: number;
  threatScore: number;
  damageProfile: DamageProfile;
  tags: string[];
  counterItem: string;
  positioningRule: string;
  isFed: boolean;
}

export interface VanguardSafeAlert {
  id: string;
  severity: 'info' | 'warning' | 'critical';
  kind: 'unspent_gold' | 'anti_tilt' | 'objective' | 'evolve' | 'threat';
  title: string;
  detail: string;
}

export interface ObjectiveTimer {
  name: string;
  nextSpawnSec: number;
  status: 'upcoming' | 'alive' | 'contested';
}

export interface LiveSnapshot {
  active: boolean;
  gameTimeSec: number;
  champion: string;
  role: string;
  level: number;
  currentGold: number;
  totalGold: number;
  cs: number;
  kills: number;
  deaths: number;
  assists: number;
  isDead: boolean;
  respawnTimerSec: number;
  winProb: number;
  winProbLatencyMs: number;
  shopCard: ShopRecommendation;
  kaisaEvolve?: KaisaEvolveStatus | null;
  championModule: ChampionModuleInsight;
  enemyThreats: LiveEnemyThreat[];
  topThreats: LiveEnemyThreat[];
  alerts: VanguardSafeAlert[];
  objectiveClock: ObjectiveTimer[];
  currentItems: string[];
  source: 'live' | 'demo';
}

export interface WinProbPoint {
  minute: number;
  winProb: number;
  goldDiff: number;
}

export type MarkerKind = 'blunder' | 'inaccuracy' | 'key_play';

export interface MatchMarker {
  minute: number;
  kind: MarkerKind;
  deltaPct: number;
  title: string;
  explanation: string;
}

export interface DamageSlice {
  source: string;
  physical: number;
  magic: number;
  trueDmg: number;
}

export interface DeathEvent {
  id: string;
  timestampSec: number;
  x: number;
  y: number;
  killer: string;
  damageBreakdown: DamageSlice[];
  nearbyWards: number;
  preObjectiveFlag: boolean;
  objectiveContext?: string | null;
  lesson: string;
}

export interface ItemTiming {
  item: string;
  playerMin: number;
  metaMin: number;
  diffMin: number;
  status: 'ahead' | 'on_pace' | 'behind';
}

export interface ChampionProgression {
  champion: string;
  role: string;
  games: number;
  winRatePct: number;
  avgKda: string;
  avgCsPerMin: number;
  trend: 'up' | 'flat' | 'down';
}

export interface PostGameDossier {
  matchId: string;
  patch: string;
  champion: string;
  role: string;
  result: 'VICTORY' | 'DEFEAT';
  durationSec: number;
  kda: string;
  csPerMin: number;
  damageSharePct: number;
  visionScore: number;
  winProbCurve: WinProbPoint[];
  markers: MatchMarker[];
  deaths: DeathEvent[];
  itemTimings: ItemTiming[];
  poolProgression: ChampionProgression[];
  summaryNote: string;
}

export type CoachContextKind = 'champ_select' | 'live' | 'post_game';

export interface OllamaCoachRequest {
  requestId: string;
  contextKind: CoachContextKind;
  prompt: string;
  snapshotJson?: string | null;
}

export interface OllamaChunk {
  requestId: string;
  token: string;
  done: boolean;
  model: string;
  error?: string | null;
}

export interface WinProbScore {
  winProb: number;
  latencyMs: number;
  backend: 'onnx' | 'deterministic_fallback';
}

export interface ChampionThreatProfile {
  champion: string;
  archetype: string;
  damageProfile: DamageProfile;
  tags: string[];
  counterItem: string;
  positioningRule: string;
}
