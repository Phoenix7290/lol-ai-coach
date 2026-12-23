//! Exact Tauri v2 IPC command surface matching the contract posted to `@ui-svelte`.
//!
//! All commands provide seamless live-or-demo behavior so the companion UI works
//! cleanly even when League of Legends is not running.

use crate::champions::{
    build_champion_insight, curated_threat_profiles, score_enemy_threats, ChampionModuleInsight,
    ChampionThreatProfile, DamageProfile, KaisaEvolveStatus, LiveEnemyThreat,
};
use crate::live_api::LiveChampionStats;
use crate::ollama::{CoachPromptRequest, LIVE_MODEL, POST_GAME_MODEL};
use crate::onnx_engine::{OnnxEngine, OnnxScoreResult};
use crate::AppState;
use chrono::Utc;
use serde::{Deserialize, Serialize};
use tauri::{AppHandle, State};

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SystemStatus {
    pub mode: String, // "demo" | "live"
    pub patch: String,
    pub sync_connected: bool,
    pub sync_url: String,
    pub ollama_connected: bool,
    pub ollama_url: String,
    pub ollama_live_model: String,
    pub ollama_post_model: String,
    pub lcu_connected: bool,
    pub lcu_phase: String,
    pub live_api_connected: bool,
    pub onnx_loaded: bool,
    pub onnx_latency_ms: f64,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ChampPick {
    pub champion: String,
    pub role: String,
    pub is_local_player: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PoolRecommendation {
    pub champion: String,
    pub role: String,
    pub fit_score: f64,
    pub verdict: String,
    pub reason: String,
    pub key_counters: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RuneRecommendation {
    pub primary_tree: String,
    pub keystone: String,
    pub primary_runes: Vec<String>,
    pub secondary_tree: String,
    pub secondary_runes: Vec<String>,
    pub shards: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ChampSelectState {
    pub active: bool,
    pub queue_label: String,
    pub ally_picks: Vec<ChampPick>,
    pub enemy_picks: Vec<ChampPick>,
    pub bans: Vec<String>,
    pub enemy_damage_profile: DamageProfile,
    pub threat_tags: Vec<String>,
    pub recommendations: Vec<PoolRecommendation>,
    pub selected_champion: String,
    pub recommended_runes: RuneRecommendation,
    pub gameplan_first_10_min: Vec<String>,
    pub anonymized_notice: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ShopRecommendation {
    pub should_recall_now: bool,
    pub urgency: String, // "low" | "medium" | "high"
    pub current_gold: f64,
    pub next_core_item: String,
    pub gold_missing: f64,
    pub components_ready: Vec<String>,
    pub reason: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct VanguardSafeAlert {
    pub id: String,
    pub severity: String, // "info" | "warning" | "critical"
    pub kind: String,     // "unspent_gold" | "anti_tilt" | "objective" | "evolve" | "threat"
    pub title: String,
    pub detail: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ObjectiveTimer {
    pub name: String,
    pub next_spawn_sec: i64,
    pub status: String, // "upcoming" | "alive" | "contested"
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LiveSnapshot {
    pub active: bool,
    pub game_time_sec: f64,
    pub champion: String,
    pub role: String,
    pub level: u32,
    pub current_gold: f64,
    pub total_gold: f64,
    pub cs: u32,
    pub kills: u32,
    pub deaths: u32,
    pub assists: u32,
    pub is_dead: bool,
    pub respawn_timer_sec: f64,
    pub win_prob: f64,
    pub win_prob_latency_ms: f64,
    pub shop_card: ShopRecommendation,
    pub kaisa_evolve: Option<KaisaEvolveStatus>,
    pub champion_module: ChampionModuleInsight,
    pub enemy_threats: Vec<LiveEnemyThreat>,
    pub top_threats: Vec<LiveEnemyThreat>,
    pub alerts: Vec<VanguardSafeAlert>,
    pub objective_clock: Vec<ObjectiveTimer>,
    pub current_items: Vec<String>,
    pub source: String, // "live" | "demo"
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct WinProbPoint {
    pub minute: u32,
    pub win_prob: f64,
    pub gold_diff: i32,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MatchMarker {
    pub minute: u32,
    pub kind: String, // "blunder" | "inaccuracy" | "key_play"
    pub delta_pct: f64,
    pub title: String,
    pub explanation: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DamageBreakdownRow {
    pub source: String,
    pub physical: u32,
    pub magic: u32,
    pub true_dmg: u32,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DeathEvent {
    pub id: String,
    pub timestamp_sec: u32,
    pub x: u32,
    pub y: u32,
    pub killer: String,
    pub damage_breakdown: Vec<DamageBreakdownRow>,
    pub nearby_wards: u32,
    pub pre_objective_flag: bool,
    pub objective_context: Option<String>,
    pub lesson: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ItemTiming {
    pub item: String,
    pub player_min: f64,
    pub meta_min: f64,
    pub diff_min: f64,
    pub status: String, // "ahead" | "on_pace" | "behind"
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ChampionProgression {
    pub champion: String,
    pub role: String,
    pub games: u32,
    pub win_rate_pct: f64,
    pub avg_kda: String,
    pub avg_cs_per_min: f64,
    pub trend: String, // "up" | "flat" | "down"
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PostGameDossier {
    pub match_id: String,
    pub patch: String,
    pub champion: String,
    pub role: String,
    pub result: String, // "VICTORY" | "DEFEAT"
    pub duration_sec: u32,
    pub kda: String,
    pub cs_per_min: f64,
    pub damage_share_pct: f64,
    pub vision_score: u32,
    pub win_prob_curve: Vec<WinProbPoint>,
    pub markers: Vec<MatchMarker>,
    pub deaths: Vec<DeathEvent>,
    pub item_timings: Vec<ItemTiming>,
    pub pool_progression: Vec<ChampionProgression>,
    pub summary_note: String,
}

#[tauri::command]
pub async fn get_system_status(state: State<'_, AppState>) -> Result<SystemStatus, String> {
    let mode = state.mode.read().await.clone();
    let sync = state.sync.health().await;
    let ollama_ok = state.ollama.health().await;
    let lcu = state.lcu.poll().await;
    let live_ok = state.live_api.fetch_all_game_data().await.is_some();
    let bench = state.onnx.score_winprob(&[15.0; 16]);

    Ok(SystemStatus {
        mode,
        patch: sync.patch,
        sync_connected: sync.connected,
        sync_url: sync.url,
        ollama_connected: ollama_ok,
        ollama_url: state.ollama.base_url().to_string(),
        ollama_live_model: LIVE_MODEL.to_string(),
        ollama_post_model: POST_GAME_MODEL.to_string(),
        lcu_connected: lcu.connected,
        lcu_phase: lcu.phase,
        live_api_connected: live_ok,
        onnx_loaded: state.onnx.onnx_loaded,
        onnx_latency_ms: bench.latency_ms,
        updated_at: Utc::now().to_rfc3339(),
    })
}

#[tauri::command]
pub async fn set_mode(mode: String, state: State<'_, AppState>) -> Result<SystemStatus, String> {
    let normalized = if mode.eq_ignore_ascii_case("live") {
        "live".to_string()
    } else {
        "demo".to_string()
    };
    *state.mode.write().await = normalized;
    get_system_status(state).await
}

#[tauri::command]
pub fn get_demo_scenarios() -> Vec<String> {
    vec![
        "Kai'Sa".to_string(),
        "Miss Fortune".to_string(),
        "Jax".to_string(),
        "Trundle".to_string(),
    ]
}

#[tauri::command]
pub async fn get_champ_select_state(
    demo_champion: Option<String>,
    _state: State<'_, AppState>,
) -> Result<ChampSelectState, String> {
    let selected = demo_champion.unwrap_or_else(|| "Kai'Sa".to_string());
    Ok(demo_champ_select(&selected))
}

#[tauri::command]
pub async fn get_live_snapshot(
    demo_champion: Option<String>,
    state: State<'_, AppState>,
) -> Result<LiveSnapshot, String> {
    let mode = state.mode.read().await.clone();
    if mode == "live" {
        if let Some(live) = state.live_api.fetch_all_game_data().await {
            let catalog = state.sync.fetch_threats().await;
            return Ok(convert_live_to_snapshot(&live, &catalog, &state.onnx));
        }
    }
    let champ = demo_champion.unwrap_or_else(|| "Kai'Sa".to_string());
    Ok(demo_live_snapshot(&champ, &state.onnx))
}

#[tauri::command]
pub async fn get_post_game_dossier(match_id: Option<String>) -> Result<PostGameDossier, String> {
    Ok(demo_post_game_dossier(
        match_id.unwrap_or_else(|| "BR1_3297670363".to_string()),
    ))
}

#[tauri::command]
pub async fn ask_ollama_coach(
    app: AppHandle,
    request: CoachPromptRequest,
    state: State<'_, AppState>,
) -> Result<String, String> {
    Ok(state.ollama.stream_coach(&app, request).await)
}

#[tauri::command]
pub fn score_winprob(features: Vec<f32>, state: State<'_, AppState>) -> OnnxScoreResult {
    state.onnx.score_winprob(&features)
}

#[tauri::command]
pub async fn get_sync_threats(state: State<'_, AppState>) -> Result<Vec<ChampionThreatProfile>, String> {
    Ok(state.sync.fetch_threats().await)
}

fn convert_live_to_snapshot(
    live: &crate::live_api::LiveGameData,
    catalog: &[ChampionThreatProfile],
    onnx: &OnnxEngine,
) -> LiveSnapshot {
    let local_player = live
        .players
        .iter()
        .find(|p| p.champion_name == live.active_champion)
        .or_else(|| live.players.first());

    let local_team = local_player.map(|p| p.team.as_str()).unwrap_or("ORDER");
    let enemy_threats = score_enemy_threats(&live.players, local_team, catalog);
    let top_threats = enemy_threats.iter().take(2).cloned().collect();

    let (champion_module, kaisa_evolve) = build_champion_insight(
        &live.active_champion,
        live.active_level,
        &live.stats,
        &enemy_threats,
    );

    let ally_kills: i32 = live.players.iter().filter(|p| p.team == local_team).map(|p| p.kills as i32).sum();
    let enemy_kills: i32 = live.players.iter().filter(|p| p.team != local_team).map(|p| p.kills as i32).sum();
    let alive_diff: i32 = live
        .players
        .iter()
        .map(|p| if p.is_dead { 0 } else if p.team == local_team { 1 } else { -1 })
        .sum();
    let minute = (live.game_time_sec / 60.0) as f32;
    let features = vec![
        minute,
        ((ally_kills - enemy_kills) * 450) as f32,
        ((ally_kills - enemy_kills) * 280) as f32,
        0.0,
        (ally_kills - enemy_kills) as f32,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        alive_diff as f32,
    ];
    let score = onnx.score_winprob(&features);

    let should_recall = live.current_gold >= 1300.0;
    let mut alerts = Vec::new();
    if live.current_gold >= 1500.0 {
        alerts.push(VanguardSafeAlert {
            id: "gold-alert".into(),
            severity: "warning".into(),
            kind: "unspent_gold".into(),
            title: format!("{:.0}g unspent gold", live.current_gold),
            detail: "Reset on next cannon wave before contesting objective.".into(),
        });
    }

    let p = local_player.cloned().unwrap_or_default();
    LiveSnapshot {
        active: true,
        game_time_sec: live.game_time_sec,
        champion: live.active_champion.clone(),
        role: p.position,
        level: live.active_level,
        current_gold: live.current_gold,
        total_gold: live.current_gold,
        cs: p.creep_score,
        kills: p.kills,
        deaths: p.deaths,
        assists: p.assists,
        is_dead: p.is_dead,
        respawn_timer_sec: p.respawn_timer,
        win_prob: score.win_prob,
        win_prob_latency_ms: score.latency_ms,
        shop_card: ShopRecommendation {
            should_recall_now: should_recall,
            urgency: if live.current_gold >= 2100.0 {
                "high"
            } else if should_recall {
                "medium"
            } else {
                "low"
            }
            .into(),
            current_gold: live.current_gold,
            next_core_item: "Patch Core Item".into(),
            gold_missing: (3000.0 - live.current_gold).max(0.0),
            components_ready: vec![],
            reason: if should_recall {
                "You can complete a meaningful power spike on reset.".into()
            } else {
                "Stay for next wave to reach component breakpoint.".into()
            },
        },
        kaisa_evolve,
        champion_module,
        enemy_threats,
        top_threats,
        alerts,
        objective_clock: default_objective_clock(live.game_time_sec as i64),
        current_items: p.items,
        source: "live".into(),
    }
}

fn default_objective_clock(game_sec: i64) -> Vec<ObjectiveTimer> {
    let dragon_next = if game_sec < 300 { 300 - game_sec } else { 300 - (game_sec % 300) };
    let baron_next = if game_sec < 1200 { 1200 - game_sec } else { 360 - (game_sec % 360) };
    let grubs_next = if game_sec < 360 { 360 - game_sec } else { 0 };
    vec![
        ObjectiveTimer {
            name: "Dragon".into(),
            next_spawn_sec: dragon_next,
            status: if dragon_next <= 45 { "upcoming" } else { "alive" }.into(),
        },
        ObjectiveTimer {
            name: "Voidgrubs".into(),
            next_spawn_sec: grubs_next,
            status: if grubs_next == 0 { "contested" } else { "upcoming" }.into(),
        },
        ObjectiveTimer {
            name: "Baron Nashor".into(),
            next_spawn_sec: baron_next,
            status: if game_sec < 1200 { "upcoming" } else { "alive" }.into(),
        },
    ]
}

fn demo_champ_select(selected: &str) -> ChampSelectState {
    let runes = match selected {
        "Miss Fortune" => RuneRecommendation {
            primary_tree: "Precision".into(),
            keystone: "Press the Attack".into(),
            primary_runes: vec!["Presence of Mind".into(), "Legend: Bloodline".into(), "Cut Down".into()],
            secondary_tree: "Inspiration".into(),
            secondary_runes: vec!["Magical Footwear".into(), "Biscuit Delivery".into()],
            shards: vec!["+10% AS".into(), "+9 Adaptive".into(), "+65 HP".into()],
        },
        "Jax" => RuneRecommendation {
            primary_tree: "Precision".into(),
            keystone: "Lethal Tempo".into(),
            primary_runes: vec!["Triumph".into(), "Legend: Alacrity".into(), "Last Stand".into()],
            secondary_tree: "Resolve".into(),
            secondary_runes: vec!["Second Wind".into(), "Unflinching".into()],
            shards: vec!["+10% AS".into(), "+9 Adaptive".into(), "+10-180 HP".into()],
        },
        "Trundle" => RuneRecommendation {
            primary_tree: "Precision".into(),
            keystone: "Lethal Tempo".into(),
            primary_runes: vec!["Triumph".into(), "Legend: Alacrity".into(), "Last Stand".into()],
            secondary_tree: "Inspiration".into(),
            secondary_runes: vec!["Magical Footwear".into(), "Approach Velocity".into()],
            shards: vec!["+10% AS".into(), "+9 Adaptive".into(), "+65 HP".into()],
        },
        _ => RuneRecommendation {
            primary_tree: "Precision".into(),
            keystone: "Hail of Blades".into(),
            primary_runes: vec!["Taste of Blood".into(), "Eyeball Collection".into(), "Treasure Hunter".into()],
            secondary_tree: "Inspiration".into(),
            secondary_runes: vec!["Magical Footwear".into(), "Biscuit Delivery".into()],
            shards: vec!["+10% AS".into(), "+9 Adaptive".into(), "+65 HP".into()],
        },
    };

    ChampSelectState {
        active: true,
        queue_label: "Ranked Solo/Duo (Demo Preview)".into(),
        ally_picks: vec![
            ChampPick { champion: "Aatrox".into(), role: "TOP".into(), is_local_player: false },
            ChampPick { champion: "Jarvan IV".into(), role: "JUNGLE".into(), is_local_player: false },
            ChampPick { champion: "Orianna".into(), role: "MID".into(), is_local_player: false },
            ChampPick { champion: selected.into(), role: "BOTTOM".into(), is_local_player: true },
            ChampPick { champion: "Nautilus".into(), role: "UTILITY".into(), is_local_player: false },
        ],
        enemy_picks: vec![
            ChampPick { champion: "Ornn".into(), role: "TOP".into(), is_local_player: false },
            ChampPick { champion: "Vi".into(), role: "JUNGLE".into(), is_local_player: false },
            ChampPick { champion: "Syndra".into(), role: "MID".into(), is_local_player: false },
            ChampPick { champion: "Jinx".into(), role: "BOTTOM".into(), is_local_player: false },
            ChampPick { champion: "Lulu".into(), role: "UTILITY".into(), is_local_player: false },
        ],
        bans: vec!["Draven".into(), "Blitzcrank".into(), "Skarner".into(), "Yone".into()],
        enemy_damage_profile: DamageProfile { ad_pct: 48.0, ap_pct: 45.0, true_pct: 7.0 },
        threat_tags: vec!["hp_tank".into(), "point_click_cc_suppress".into(), "heavy_shield".into(), "global_dive".into()],
        recommendations: vec![
            PoolRecommendation {
                champion: "Kai'Sa".into(),
                role: "BOTTOM".into(),
                fit_score: 92.0,
                verdict: "BEST FIT".into(),
                reason: "Hybrid damage shreds Ornn; R reposition answers Vi lockdown alongside Nautilus engage.".into(),
                key_counters: vec!["Ornn".into(), "Vi".into()],
            },
            PoolRecommendation {
                champion: "Miss Fortune".into(),
                role: "BOTTOM".into(),
                fit_score: 79.0,
                verdict: "STRONG".into(),
                reason: "Synergizes with Jarvan/Orianna/Nautilus wombo, but vulnerable to Vi dive without Flash.".into(),
                key_counters: vec!["Jinx".into(), "Lulu".into()],
            },
            PoolRecommendation {
                champion: "Trundle".into(),
                role: "JUNGLE".into(),
                fit_score: 84.0,
                verdict: "COUNTER".into(),
                reason: "Subjugate deletes Ornn resistances in every river fight.".into(),
                key_counters: vec!["Ornn".into()],
            },
            PoolRecommendation {
                champion: "Jax".into(),
                role: "TOP".into(),
                fit_score: 76.0,
                verdict: "SITUATIONAL".into(),
                reason: "Outscales side lane vs Ornn; avoid early grouped skirmishes.".into(),
                key_counters: vec!["Ornn".into(), "Jinx".into()],
            },
        ],
        selected_champion: selected.into(),
        recommended_runes: runes,
        gameplan_first_10_min: vec![
            "Levels 1-3: Hold lane trim near tower against Lulu push; track Nautilus Q window.".into(),
            "First Reset (~1300g): Spike on Noonquiver/Pickaxe for fast Q evolve progress.".into(),
            "Dragon 5:00: Crash wave 4:25 and rotate first with Jarvan IV before Vi hits level 6.".into(),
        ],
        anonymized_notice: "Vanguard-safe: Ranked summoner names are never de-anonymized.".into(),
    }
}

fn demo_live_snapshot(champion: &str, onnx: &OnnxEngine) -> LiveSnapshot {
    let catalog = curated_threat_profiles();
    let enemies = vec![
        LiveEnemyThreat {
            champion: "Vi".into(),
            role: "JUNGLE".into(),
            kills: 5, deaths: 1, assists: 4, cs: 118,
            threat_score: 88.5,
            damage_profile: catalog[2].damage_profile.clone(),
            tags: catalog[2].tags.clone(),
            counter_item: catalog[2].counter_item.clone(),
            positioning_rule: catalog[2].positioning_rule.clone(),
            is_fed: true,
        },
        LiveEnemyThreat {
            champion: "Ornn".into(),
            role: "TOP".into(),
            kills: 1, deaths: 2, assists: 5, cs: 132,
            threat_score: 74.0,
            damage_profile: catalog[0].damage_profile.clone(),
            tags: catalog[0].tags.clone(),
            counter_item: catalog[0].counter_item.clone(),
            positioning_rule: catalog[0].positioning_rule.clone(),
            is_fed: false,
        },
        LiveEnemyThreat {
            champion: "Syndra".into(),
            role: "MID".into(),
            kills: 3, deaths: 2, assists: 3, cs: 146,
            threat_score: 69.5,
            damage_profile: catalog[4].damage_profile.clone(),
            tags: catalog[4].tags.clone(),
            counter_item: catalog[4].counter_item.clone(),
            positioning_rule: catalog[4].positioning_rule.clone(),
            is_fed: false,
        },
        LiveEnemyThreat {
            champion: "Jinx".into(),
            role: "BOTTOM".into(),
            kills: 2, deaths: 3, assists: 2, cs: 138,
            threat_score: 61.0,
            damage_profile: catalog[6].damage_profile.clone(),
            tags: catalog[6].tags.clone(),
            counter_item: catalog[6].counter_item.clone(),
            positioning_rule: catalog[6].positioning_rule.clone(),
            is_fed: false,
        },
        LiveEnemyThreat {
            champion: "Lulu".into(),
            role: "UTILITY".into(),
            kills: 0, deaths: 2, assists: 7, cs: 18,
            threat_score: 52.0,
            damage_profile: catalog[5].damage_profile.clone(),
            tags: catalog[5].tags.clone(),
            counter_item: catalog[5].counter_item.clone(),
            positioning_rule: catalog[5].positioning_rule.clone(),
            is_fed: false,
        },
    ];

    let stats = LiveChampionStats {
        attack_damage: 171.0,
        ability_power: 45.0,
        attack_speed: 1.24,
        armor: 66.0,
        magic_resist: 42.0,
        current_health: 1290.0,
        max_health: 1420.0,
    };

    let (champion_module, kaisa_evolve) = build_champion_insight(champion, 11, &stats, &enemies);
    let score = onnx.score_winprob(&[16.0, 1450.0, 900.0, 14.0, 2.0, 1.0, 1.0, 0.0, 1.0, 0.0, 0.0, 3.0, 0.0, 0.0, 0.4, 1.0]);

    let top_threats = enemies.iter().take(2).cloned().collect();
    let role = match champion {
        "Jax" => "TOP",
        "Trundle" => "JUNGLE",
        _ => "BOTTOM",
    };

    LiveSnapshot {
        active: true,
        game_time_sec: 964.0,
        champion: champion.into(),
        role: role.into(),
        level: 11,
        current_gold: 1625.0,
        total_gold: 7425.0,
        cs: 148,
        kills: 4,
        deaths: 2,
        assists: 5,
        is_dead: false,
        respawn_timer_sec: 0.0,
        win_prob: score.win_prob,
        win_prob_latency_ms: score.latency_ms,
        shop_card: ShopRecommendation {
            should_recall_now: true,
            urgency: "high".into(),
            current_gold: 1625.0,
            next_core_item: if champion == "Kai'Sa" {
                "Guinsoo's Rageblade".into()
            } else if champion == "Miss Fortune" {
                "Infinity Edge".into()
            } else if champion == "Jax" {
                "Sundered Sky".into()
            } else {
                "Blade of the Ruined King".into()
            },
            gold_missing: 1375.0,
            components_ready: vec!["Pickaxe (875g)".into(), "Long Sword (350g)".into(), "Control Ward (75g)".into()],
            reason: "Unspent gold > 1500g with Dragon spawning in 36s — reset now to unlock power spike.".into(),
        },
        kaisa_evolve,
        champion_module,
        enemy_threats: enemies,
        top_threats,
        alerts: vec![
            VanguardSafeAlert {
                id: "unspent-gold".into(),
                severity: "warning".into(),
                kind: "unspent_gold".into(),
                title: "1,625g Unspent Before Dragon".into(),
                detail: "Recall on the incoming wave to convert gold into Q evolve / core components.".into(),
            },
            VanguardSafeAlert {
                id: "fed-vi".into(),
                severity: "critical".into(),
                kind: "threat".into(),
                title: "Fed Enemy: Vi (5/1/4)".into(),
                detail: "Respect Cease and Desist lockdown range during river setup.".into(),
            },
            VanguardSafeAlert {
                id: "obj-clock".into(),
                severity: "info".into(),
                kind: "objective".into(),
                title: "Dragon Spawn in 0:36".into(),
                detail: "Official objective clock — secure vision on pit entrance after reset.".into(),
            },
        ],
        objective_clock: default_objective_clock(964),
        current_items: vec!["Kraken Slayer".into(), "Berserker's Greaves".into(), "Doran's Blade".into(), "Pickaxe".into()],
        source: "demo".into(),
    }
}

fn demo_post_game_dossier(match_id: String) -> PostGameDossier {
    PostGameDossier {
        match_id,
        patch: "15.24.1".into(),
        champion: "Kai'Sa".into(),
        role: "BOTTOM".into(),
        result: "VICTORY".into(),
        duration_sec: 1842,
        kda: "9/4/7".into(),
        cs_per_min: 8.1,
        damage_share_pct: 29.4,
        vision_score: 26,
        win_prob_curve: vec![
            WinProbPoint { minute: 0, win_prob: 0.50, gold_diff: 0 },
            WinProbPoint { minute: 5, win_prob: 0.53, gold_diff: 350 },
            WinProbPoint { minute: 10, win_prob: 0.61, gold_diff: 1450 },
            WinProbPoint { minute: 14, win_prob: 0.49, gold_diff: 200 },
            WinProbPoint { minute: 18, win_prob: 0.63, gold_diff: 2150 },
            WinProbPoint { minute: 22, win_prob: 0.51, gold_diff: 450 },
            WinProbPoint { minute: 25, win_prob: 0.72, gold_diff: 4200 },
            WinProbPoint { minute: 28, win_prob: 0.84, gold_diff: 6100 },
            WinProbPoint { minute: 31, win_prob: 0.96, gold_diff: 8800 },
        ],
        markers: vec![
            MatchMarker {
                minute: 14,
                kind: "blunder".into(),
                delta_pct: -12.0,
                title: "Pre-Dragon Facecheck".into(),
                explanation: "Died 24s before 2nd Dragon spawn with 1,750g unspent and 0 nearby allied wards.".into(),
            },
            MatchMarker {
                minute: 22,
                kind: "inaccuracy".into(),
                delta_pct: -7.5,
                title: "Overextended Mid Wave".into(),
                explanation: "Pushed past river line without Flash; caught by Vi R -> Syndra combo.".into(),
            },
            MatchMarker {
                minute: 25,
                kind: "key_play".into(),
                delta_pct: 21.0,
                title: "Baron Clean-Up Triple".into(),
                explanation: "Held R until Ornn knockup whiffed, then dove backline Jinx to swing Baron control.".into(),
            },
        ],
        deaths: vec![
            DeathEvent {
                id: "d1".into(),
                timestamp_sec: 512,
                x: 11800,
                y: 3400,
                killer: "Vi".into(),
                damage_breakdown: vec![
                    DamageBreakdownRow { source: "Vi".into(), physical: 610, magic: 0, true_dmg: 0 },
                    DamageBreakdownRow { source: "Jinx".into(), physical: 390, magic: 0, true_dmg: 0 },
                ],
                nearby_wards: 1,
                pre_objective_flag: false,
                objective_context: None,
                lesson: "Early gank absorbed; consider trimming wave slightly slower after cannon crashes.".into(),
            },
            DeathEvent {
                id: "d2".into(),
                timestamp_sec: 842,
                x: 9600,
                y: 4450,
                killer: "Syndra".into(),
                damage_breakdown: vec![
                    DamageBreakdownRow { source: "Syndra".into(), physical: 40, magic: 880, true_dmg: 140 },
                    DamageBreakdownRow { source: "Vi".into(), physical: 420, magic: 0, true_dmg: 0 },
                ],
                nearby_wards: 0,
                pre_objective_flag: true,
                objective_context: Some("Dragon spawn in 24s".into()),
                lesson: "High-cost pre-objective death with unspent gold. Wait for Nautilus to facecheck river brush.".into(),
            },
            DeathEvent {
                id: "d3".into(),
                timestamp_sec: 1324,
                x: 7450,
                y: 7200,
                killer: "Vi".into(),
                damage_breakdown: vec![
                    DamageBreakdownRow { source: "Vi".into(), physical: 740, magic: 0, true_dmg: 0 },
                    DamageBreakdownRow { source: "Ornn".into(), physical: 190, magic: 380, true_dmg: 0 },
                ],
                nearby_wards: 1,
                pre_objective_flag: true,
                objective_context: Some("Baron setup window".into()),
                lesson: "Caught mid without Flash; respect Vi ultimate engage range during Baron dance.".into(),
            },
        ],
        item_timings: vec![
            ItemTiming { item: "Kraken Slayer".into(), player_min: 11.4, meta_min: 11.8, diff_min: -0.4, status: "ahead".into() },
            ItemTiming { item: "Guinsoo's Rageblade".into(), player_min: 18.6, meta_min: 18.0, diff_min: 0.6, status: "behind".into() },
            ItemTiming { item: "Nashor's Tooth".into(), player_min: 24.8, meta_min: 24.9, diff_min: -0.1, status: "on_pace".into() },
            ItemTiming { item: "Zhonya's Hourglass".into(), player_min: 29.2, meta_min: 29.5, diff_min: -0.3, status: "ahead".into() },
        ],
        pool_progression: vec![
            ChampionProgression { champion: "Kai'Sa".into(), role: "BOTTOM".into(), games: 24, win_rate_pct: 58.3, avg_kda: "3.42".into(), avg_cs_per_min: 7.9, trend: "up".into() },
            ChampionProgression { champion: "Miss Fortune".into(), role: "BOTTOM".into(), games: 19, win_rate_pct: 57.9, avg_kda: "3.15".into(), avg_cs_per_min: 7.6, trend: "up".into() },
            ChampionProgression { champion: "Jax".into(), role: "TOP".into(), games: 11, win_rate_pct: 54.5, avg_kda: "2.48".into(), avg_cs_per_min: 7.4, trend: "flat".into() },
            ChampionProgression { champion: "Trundle".into(), role: "JUNGLE".into(), games: 9, win_rate_pct: 55.6, avg_kda: "2.81".into(), avg_cs_per_min: 6.8, trend: "up".into() },
        ],
        summary_note: "Strong laning & teamfight execution (+8.1 CS/min). Eliminating pre-objective deaths with unspent gold unlocks ~+12% win probability consistency.".into(),
    }
}
