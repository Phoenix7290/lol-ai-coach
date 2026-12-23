//! Vanguard-safe LCU (League Client Update) lockfile reader.
//!
//! Strictly read-only allowlist:
//! - `/lol-gameflow/v1/gameflow-phase`
//! - `/lol-champ-select/v1/session` (public picks/bans/role only — ZERO Ranked name de-anonymization)
//! - `/lol-end-of-game/v1/eog-stats-block` (trigger only)

use base64::engine::general_purpose::STANDARD as BASE64;
use base64::Engine;
use reqwest::Client;
use serde::{Deserialize, Serialize};
use std::path::{Path, PathBuf};
use std::time::Duration;

#[derive(Debug, Clone)]
pub struct LockfileInfo {
    pub port: u16,
    pub password: String,
    pub protocol: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LcuChampSelectPick {
    pub champion_id: i64,
    pub role: String,
    pub is_local_player: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LcuStatus {
    pub connected: bool,
    pub phase: String,
    pub ally_picks: Vec<LcuChampSelectPick>,
    pub enemy_picks: Vec<LcuChampSelectPick>,
    pub bans: Vec<i64>,
    pub end_of_game_ready: bool,
}

impl Default for LcuStatus {
    fn default() -> Self {
        Self {
            connected: false,
            phase: "Disconnected".to_string(),
            ally_picks: Vec::new(),
            enemy_picks: Vec::new(),
            bans: Vec::new(),
            end_of_game_ready: false,
        }
    }
}

/// Parse standard Riot lockfile content: `LeagueClient:<pid>:<port>:<password>:<protocol>`.
pub fn parse_lockfile(content: &str) -> Option<LockfileInfo> {
    let trimmed = content.trim();
    let parts: Vec<&str> = trimmed.split(':').collect();
    if parts.len() < 5 {
        return None;
    }
    let port: u16 = parts[2].parse().ok()?;
    let password = parts[3].to_string();
    let protocol = parts[4].to_string();
    if password.is_empty() || protocol != "https" {
        return None;
    }
    Some(LockfileInfo {
        port,
        password,
        protocol,
    })
}

/// Search standard OS installation paths for the League Client lockfile.
pub fn find_lockfile() -> Option<PathBuf> {
    if let Ok(custom) = std::env::var("LCU_LOCKFILE_PATH") {
        let p = PathBuf::from(custom);
        if p.exists() {
            return Some(p);
        }
    }

    let candidates = [
        r"C:\Riot Games\League of Legends\lockfile",
        r"D:\Riot Games\League of Legends\lockfile",
        "/Applications/League of Legends.app/Contents/LoL/lockfile",
    ];
    for c in candidates {
        let p = Path::new(c);
        if p.exists() {
            return Some(p.to_path_buf());
        }
    }
    None
}

/// Sanitize a Champ Select session JSON value so NO summoner names, PUUIDs,
/// or Ranked identity fields are ever retained or exposed.
pub fn sanitize_champ_select_json(raw: &serde_json::Value) -> (Vec<LcuChampSelectPick>, Vec<LcuChampSelectPick>, Vec<i64>) {
    let local_cell_id = raw.get("localPlayerCellId").and_then(|v| v.as_i64()).unwrap_or(-1);

    let extract_team = |key: &str| -> Vec<LcuChampSelectPick> {
        raw.get(key)
            .and_then(|v| v.as_array())
            .map(|arr| {
                arr.iter()
                    .map(|p| LcuChampSelectPick {
                        champion_id: p.get("championId").and_then(|v| v.as_i64()).unwrap_or(0),
                        role: p
                            .get("assignedPosition")
                            .and_then(|v| v.as_str())
                            .unwrap_or("")
                            .to_string(),
                        is_local_player: p.get("cellId").and_then(|v| v.as_i64()).unwrap_or(-99)
                            == local_cell_id,
                    })
                    .filter(|p| p.champion_id > 0)
                    .collect()
            })
            .unwrap_or_default()
    };

    let mut bans = Vec::new();
    if let Some(ban_obj) = raw.get("bans") {
        for team_key in ["myTeamBans", "theirTeamBans"] {
            if let Some(arr) = ban_obj.get(team_key).and_then(|v| v.as_array()) {
                for id in arr.iter().filter_map(|v| v.as_i64()) {
                    if id > 0 {
                        bans.push(id);
                    }
                }
            }
        }
    }

    (extract_team("myTeam"), extract_team("theirTeam"), bans)
}

pub struct LcuClient {
    http: Client,
}

impl LcuClient {
    pub fn new() -> Self {
        // Strictly scoped localhost client for Riot's local LCU self-signed cert.
        let http = Client::builder()
            .danger_accept_invalid_certs(true)
            .timeout(Duration::from_millis(1200))
            .build()
            .expect("Failed to build LCU loopback HTTP client");
        Self { http }
    }

    fn auth_header(password: &str) -> String {
        let encoded = BASE64.encode(format!("riot:{password}"));
        format!("Basic {encoded}")
    }

    pub async fn poll(&self) -> LcuStatus {
        let Some(path) = find_lockfile() else {
            return LcuStatus::default();
        };
        let Ok(content) = std::fs::read_to_string(path) else {
            return LcuStatus::default();
        };
        let Some(info) = parse_lockfile(&content) else {
            return LcuStatus::default();
        };

        let base = format!("{}://127.0.0.1:{}", info.protocol, info.port);
        let auth = Self::auth_header(&info.password);

        let phase = match self
            .http
            .get(format!("{base}/lol-gameflow/v1/gameflow-phase"))
            .header("Authorization", &auth)
            .send()
            .await
        {
            Ok(resp) if resp.status().is_success() => resp
                .json::<String>()
                .await
                .unwrap_or_else(|_| "None".to_string()),
            _ => return LcuStatus::default(),
        };

        let mut status = LcuStatus {
            connected: true,
            phase: phase.clone(),
            ..Default::default()
        };

        if phase == "ChampSelect" {
            if let Ok(resp) = self
                .http
                .get(format!("{base}/lol-champ-select/v1/session"))
                .header("Authorization", &auth)
                .send()
                .await
            {
                if resp.status().is_success() {
                    if let Ok(raw) = resp.json::<serde_json::Value>().await {
                        let (allies, enemies, bans) = sanitize_champ_select_json(&raw);
                        status.ally_picks = allies;
                        status.enemy_picks = enemies;
                        status.bans = bans;
                    }
                }
            }
        } else if phase == "EndOfGame" || phase == "PreEndOfGame" {
            if let Ok(resp) = self
                .http
                .get(format!("{base}/lol-end-of-game/v1/eog-stats-block"))
                .header("Authorization", &auth)
                .send()
                .await
            {
                status.end_of_game_ready = resp.status().is_success();
            }
        }

        status
    }
}

impl Default for LcuClient {
    fn default() -> Self {
        Self::new()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_valid_lockfile() {
        let info = parse_lockfile("LeagueClient:1234:54321:secret_tok:https").unwrap();
        assert_eq!(info.port, 54321);
        assert_eq!(info.password, "secret_tok");
        assert_eq!(info.protocol, "https");
    }

    #[test]
    fn rejects_invalid_lockfile() {
        assert!(parse_lockfile("bad").is_none());
        assert!(parse_lockfile("LeagueClient:1:8080:tok:http").is_none());
        assert!(parse_lockfile("LeagueClient:1:notaport:tok:https").is_none());
    }

    #[test]
    fn sanitizes_ranked_champ_select_without_names() {
        let raw = serde_json::json!({
            "localPlayerCellId": 2,
            "myTeam": [
                { "cellId": 2, "championId": 145, "assignedPosition": "bottom", "summonerName": "HIDDEN_NAME", "puuid": "abc-123" }
            ],
            "theirTeam": [
                { "cellId": 6, "championId": 81, "assignedPosition": "bottom", "summonerName": "ENEMY_HIDDEN" }
            ],
            "bans": {
                "myTeamBans": [53, 0],
                "theirTeamBans": [119]
            }
        });
        let (allies, enemies, bans) = sanitize_champ_select_json(&raw);
        assert_eq!(allies.len(), 1);
        assert!(allies[0].is_local_player);
        assert_eq!(allies[0].champion_id, 145);
        assert_eq!(enemies.len(), 1);
        assert_eq!(enemies[0].champion_id, 81);
        assert_eq!(bans, vec![53, 119]);
        let serialized = serde_json::to_string(&allies).unwrap();
        assert!(!serialized.contains("HIDDEN_NAME"));
        assert!(!serialized.contains("puuid"));
    }
}
