//! Official Riot Live Client Data API poller (`https://127.0.0.1:2999`).
//!
//! Strictly accepts self-signed localhost TLS ONLY for `https://127.0.0.1:2999`.
//! Reads only official real-time fields: `activePlayer`, `allPlayers`, `events.Events`,
//! `gameData`, `championStats`, `abilities`, and `fullRunes`.

use reqwest::Client;
use serde::{Deserialize, Serialize};
use std::time::Duration;

const LIVE_API_HOST: &str = "127.0.0.1";
const LIVE_API_PORT: u16 = 2999;
pub const LIVE_API_URL: &str = "https://127.0.0.1:2999/liveclientdata/allgamedata";

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LiveChampionStats {
    pub attack_damage: f64,
    pub ability_power: f64,
    pub attack_speed: f64,
    pub armor: f64,
    pub magic_resist: f64,
    pub current_health: f64,
    pub max_health: f64,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LivePlayerSummary {
    pub champion_name: String,
    pub team: String,
    pub position: String,
    pub level: u32,
    pub kills: u32,
    pub deaths: u32,
    pub assists: u32,
    pub creep_score: u32,
    pub is_dead: bool,
    pub respawn_timer: f64,
    pub items: Vec<String>,
    pub item_ids: Vec<i64>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LiveEvent {
    pub event_name: String,
    pub event_time: f64,
    pub killer_name: Option<String>,
    pub victim_name: Option<String>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LiveGameData {
    pub connected: bool,
    pub game_time_sec: f64,
    pub active_champion: String,
    pub active_level: u32,
    pub current_gold: f64,
    pub stats: LiveChampionStats,
    pub keystone: String,
    pub ability_levels: [u32; 4], // Q, W, E, R
    pub players: Vec<LivePlayerSummary>,
    pub events: Vec<LiveEvent>,
}

/// Ensures TLS override is strictly restricted to loopback Live Client Data API.
pub fn is_allowed_live_api_url(url: &str) -> bool {
    url.starts_with(&format!("https://{LIVE_API_HOST}:{LIVE_API_PORT}/liveclientdata/"))
}

/// Parse official `allgamedata` JSON payload into normalized structs.
pub fn parse_allgamedata(raw: &serde_json::Value) -> LiveGameData {
    let game_time_sec = raw
        .pointer("/gameData/gameTime")
        .and_then(|v| v.as_f64())
        .unwrap_or(0.0);

    let active_player = raw.get("activePlayer");
    let active_name = active_player
        .and_then(|p| p.get("summonerName").or_else(|| p.get("riotIdGameName")))
        .and_then(|v| v.as_str())
        .unwrap_or("");
    let active_level = active_player
        .and_then(|p| p.get("level"))
        .and_then(|v| v.as_u64())
        .unwrap_or(1) as u32;
    let current_gold = active_player
        .and_then(|p| p.get("currentGold"))
        .and_then(|v| v.as_f64())
        .unwrap_or(0.0);

    let stats_json = active_player.and_then(|p| p.get("championStats"));
    let fstat = |key: &str| {
        stats_json
            .and_then(|s| s.get(key))
            .and_then(|v| v.as_f64())
            .unwrap_or(0.0)
    };
    let stats = LiveChampionStats {
        attack_damage: fstat("attackDamage"),
        ability_power: fstat("abilityPower"),
        attack_speed: fstat("attackSpeed"),
        armor: fstat("armor"),
        magic_resist: fstat("magicResist"),
        current_health: fstat("currentHealth"),
        max_health: fstat("maxHealth"),
    };

    let keystone = active_player
        .and_then(|p| p.pointer("/fullRunes/keystone/displayName"))
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .to_string();

    let ability_level = |slot: &str| {
        active_player
            .and_then(|p| p.pointer(&format!("/abilities/{slot}/abilityLevel")))
            .and_then(|v| v.as_u64())
            .unwrap_or(0) as u32
    };
    let ability_levels = [
        ability_level("Q"),
        ability_level("W"),
        ability_level("E"),
        ability_level("R"),
    ];

    let mut active_champion = String::new();
    let mut players = Vec::new();
    if let Some(arr) = raw.get("allPlayers").and_then(|v| v.as_array()) {
        for p in arr {
            let champ = p
                .get("championName")
                .and_then(|v| v.as_str())
                .unwrap_or("")
                .to_string();
            let sname = p
                .get("summonerName")
                .or_else(|| p.get("riotIdGameName"))
                .and_then(|v| v.as_str())
                .unwrap_or("");
            if !active_name.is_empty() && sname == active_name {
                active_champion = champ.clone();
            }

            let scores = p.get("scores");
            let items_arr = p.get("items").and_then(|v| v.as_array());
            let items = items_arr
                .map(|a| {
                    a.iter()
                        .filter_map(|it| it.get("displayName").and_then(|v| v.as_str()).map(String::from))
                        .collect()
                })
                .unwrap_or_default();
            let item_ids = items_arr
                .map(|a| {
                    a.iter()
                        .filter_map(|it| it.get("itemID").and_then(|v| v.as_i64()))
                        .collect()
                })
                .unwrap_or_default();

            players.push(LivePlayerSummary {
                champion_name: champ,
                team: p.get("team").and_then(|v| v.as_str()).unwrap_or("").to_string(),
                position: p.get("position").and_then(|v| v.as_str()).unwrap_or("").to_string(),
                level: p.get("level").and_then(|v| v.as_u64()).unwrap_or(1) as u32,
                kills: scores.and_then(|s| s.get("kills")).and_then(|v| v.as_u64()).unwrap_or(0) as u32,
                deaths: scores.and_then(|s| s.get("deaths")).and_then(|v| v.as_u64()).unwrap_or(0) as u32,
                assists: scores.and_then(|s| s.get("assists")).and_then(|v| v.as_u64()).unwrap_or(0) as u32,
                creep_score: scores
                    .and_then(|s| s.get("creepScore"))
                    .and_then(|v| v.as_u64())
                    .unwrap_or(0) as u32,
                is_dead: p.get("isDead").and_then(|v| v.as_bool()).unwrap_or(false),
                respawn_timer: p.get("respawnTimer").and_then(|v| v.as_f64()).unwrap_or(0.0),
                items,
                item_ids,
            });
        }
    }

    if active_champion.is_empty() {
        if let Some(first) = players.first() {
            active_champion = first.champion_name.clone();
        }
    }

    let events = raw
        .pointer("/events/Events")
        .and_then(|v| v.as_array())
        .map(|arr| {
            arr.iter()
                .map(|e| LiveEvent {
                    event_name: e
                        .get("EventName")
                        .and_then(|v| v.as_str())
                        .unwrap_or("")
                        .to_string(),
                    event_time: e.get("EventTime").and_then(|v| v.as_f64()).unwrap_or(0.0),
                    killer_name: e.get("KillerName").and_then(|v| v.as_str()).map(String::from),
                    victim_name: e.get("VictimName").and_then(|v| v.as_str()).map(String::from),
                })
                .collect()
        })
        .unwrap_or_default();

    LiveGameData {
        connected: true,
        game_time_sec,
        active_champion,
        active_level,
        current_gold,
        stats,
        keystone,
        ability_levels,
        players,
        events,
    }
}

pub struct LiveApiClient {
    http: Client,
}

impl LiveApiClient {
    pub fn new() -> Self {
        // Self-signed TLS acceptance is STRICTLY scoped to 127.0.0.1:2999.
        // Do NOT reuse this client for any LAN or external host.
        let http = Client::builder()
            .danger_accept_invalid_certs(true)
            .timeout(Duration::from_millis(900))
            .build()
            .expect("Failed to build Live Client Data loopback client");
        Self { http }
    }

    pub async fn fetch_all_game_data(&self) -> Option<LiveGameData> {
        if !is_allowed_live_api_url(LIVE_API_URL) {
            return None;
        }
        let resp = self.http.get(LIVE_API_URL).send().await.ok()?;
        if !resp.status().is_success() {
            return None;
        }
        let raw = resp.json::<serde_json::Value>().await.ok()?;
        Some(parse_allgamedata(&raw))
    }
}

impl Default for LiveApiClient {
    fn default() -> Self {
        Self::new()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn enforces_loopback_live_api_url() {
        assert!(is_allowed_live_api_url("https://127.0.0.1:2999/liveclientdata/allgamedata"));
        assert!(!is_allowed_live_api_url("https://192.168.1.220:8787/health"));
        assert!(!is_allowed_live_api_url("https://example.com/liveclientdata/allgamedata"));
    }

    #[test]
    fn parses_live_allgamedata_snapshot() {
        let raw = serde_json::json!({
            "gameData": { "gameTime": 842.5 },
            "activePlayer": {
                "summonerName": "PlayerOne",
                "level": 10,
                "currentGold": 1525.0,
                "championStats": {
                    "attackDamage": 185.0,
                    "abilityPower": 45.0,
                    "attackSpeed": 1.62,
                    "armor": 64.0,
                    "magicResist": 40.0,
                    "currentHealth": 1100.0,
                    "maxHealth": 1350.0
                },
                "fullRunes": { "keystone": { "displayName": "Lethal Tempo" } },
                "abilities": {
                    "Q": { "abilityLevel": 5 },
                    "W": { "abilityLevel": 2 },
                    "E": { "abilityLevel": 2 },
                    "R": { "abilityLevel": 1 }
                }
            },
            "allPlayers": [
                {
                    "summonerName": "PlayerOne",
                    "championName": "Kai'Sa",
                    "team": "ORDER",
                    "position": "BOTTOM",
                    "level": 10,
                    "isDead": false,
                    "respawnTimer": 0.0,
                    "scores": { "kills": 4, "deaths": 1, "assists": 3, "creepScore": 112 },
                    "items": [{ "displayName": "Kraken Slayer", "itemID": 6672 }]
                }
            ],
            "events": {
                "Events": [{ "EventName": "DragonKill", "EventTime": 612.0, "KillerName": "PlayerOne" }]
            }
        });

        let data = parse_allgamedata(&raw);
        assert!(data.connected);
        assert_eq!(data.active_champion, "Kai'Sa");
        assert_eq!(data.current_gold, 1525.0);
        assert_eq!(data.keystone, "Lethal Tempo");
        assert_eq!(data.ability_levels, [5, 2, 2, 1]);
        assert_eq!(data.events.len(), 1);
        assert_eq!(data.players[0].items, vec!["Kraken Slayer"]);
    }
}
