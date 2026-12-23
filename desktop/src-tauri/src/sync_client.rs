//! LAN HTTP client to Dell G15 `lol-coach-sync` backend.
//!
//! ZERO `RIOT_API_KEY` anywhere in this crate. All Riot Match-V5 & patch truth
//! synchronization happens exclusively on `http://192.168.1.220:8787`.

use crate::champions::{curated_threat_profiles, ChampionThreatProfile, DamageProfile};
use reqwest::Client;
use serde::{Deserialize, Serialize};
use std::time::Duration;

pub const DEFAULT_SYNC_URL: &str = "http://192.168.1.220:8787";

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SyncHealth {
    pub connected: bool,
    pub url: String,
    pub patch: String,
}

#[derive(Clone)]
pub struct SyncClient {
    base_url: String,
    http: Client,
}

impl SyncClient {
    pub fn new(base_url: Option<String>) -> Self {
        let url = base_url
            .or_else(|| std::env::var("LOL_COACH_SYNC_URL").ok())
            .unwrap_or_else(|| DEFAULT_SYNC_URL.to_string())
            .trim_end_matches('/')
            .to_string();

        // Standard TLS verification enabled (no danger_accept_invalid_certs).
        let http = Client::builder()
            .timeout(Duration::from_millis(1800))
            .build()
            .expect("Failed to build LAN sync HTTP client");

        Self { base_url: url, http }
    }

    pub fn base_url(&self) -> &str {
        &self.base_url
    }

    pub async fn health(&self) -> SyncHealth {
        let url = format!("{}/health", self.base_url);
        let connected = matches!(
            self.http.get(&url).send().await,
            Ok(resp) if resp.status().is_success()
        );
        let patch = if connected {
            self.fetch_patch().await.unwrap_or_else(|| "15.24.1".to_string())
        } else {
            "15.24.1".to_string()
        };
        SyncHealth {
            connected,
            url: self.base_url.clone(),
            patch,
        }
    }

    pub async fn fetch_patch(&self) -> Option<String> {
        let url = format!("{}/api/v1/meta/patch", self.base_url);
        let resp = self.http.get(&url).send().await.ok()?;
        if !resp.status().is_success() {
            return None;
        }
        let val = resp.json::<serde_json::Value>().await.ok()?;
        val.get("ddragon_version")
            .or_else(|| val.get("patch"))
            .or_else(|| val.get("patch_version"))
            .or_else(|| val.get("version"))
            .and_then(|v| v.as_str())
            .map(String::from)
    }

    pub async fn fetch_threats(&self) -> Vec<ChampionThreatProfile> {
        let url = format!("{}/api/v1/threats", self.base_url);
        if let Ok(resp) = self.http.get(&url).send().await {
            if resp.status().is_success() {
                if let Ok(raw) = resp.json::<serde_json::Value>().await {
                    let list = parse_sync_threats(&raw);
                    if !list.is_empty() {
                        return list;
                    }
                }
            }
        }
        curated_threat_profiles()
    }
}

impl Default for SyncClient {
    fn default() -> Self {
        Self::new(None)
    }
}

fn parse_sync_threats(raw: &serde_json::Value) -> Vec<ChampionThreatProfile> {
    let items_opt = raw
        .as_array()
        .or_else(|| raw.get("champions").and_then(|v| v.as_array()))
        .or_else(|| raw.get("threats").and_then(|v| v.as_array()))
        .or_else(|| raw.get("items").and_then(|v| v.as_array()));

    let Some(items) = items_opt else {
        return Vec::new();
    };

    items
        .iter()
        .filter_map(|item| {
            let champion = item
                .get("champion")
                .or_else(|| item.get("champion_name"))
                .or_else(|| item.get("championName"))
                .or_else(|| item.get("champion_id"))
                .or_else(|| item.get("championId"))?
                .as_str()?
                .to_string();
            let archetype = item
                .get("archetype")
                .and_then(|v| v.as_str())
                .unwrap_or("Skirmisher")
                .to_string();

            let dp = item.get("damage_profile").or_else(|| item.get("damageProfile"));
            let ad = dp
                .and_then(|d| d.get("ad_pct").or_else(|| d.get("adPct")))
                .and_then(|v| v.as_f64())
                .unwrap_or(50.0);
            let ap = dp
                .and_then(|d| d.get("ap_pct").or_else(|| d.get("apPct")))
                .and_then(|v| v.as_f64())
                .unwrap_or(40.0);
            let true_p = dp
                .and_then(|d| d.get("true_pct").or_else(|| d.get("truePct")))
                .and_then(|v| v.as_f64())
                .unwrap_or(10.0);

            let tags = item
                .get("special_threats")
                .or_else(|| item.get("tags"))
                .and_then(|v| v.as_array())
                .map(|arr| {
                    arr.iter()
                        .filter_map(|t| t.as_str().map(String::from))
                        .collect()
                })
                .unwrap_or_default();

            let counter_item = item
                .get("counter_item")
                .or_else(|| item.get("counterItem"))
                .and_then(|v| v.as_str())
                .map(String::from)
                .or_else(|| {
                    item.get("counter_items")
                        .or_else(|| item.get("counterItems"))
                        .and_then(|v| v.as_array())
                        .map(|arr| {
                            arr.iter()
                                .filter_map(|s| s.as_str())
                                .take(2)
                                .collect::<Vec<_>>()
                                .join(" / ")
                        })
                        .filter(|s| !s.is_empty())
                })
                .unwrap_or_else(|| "Guardian Angel / Zhonya's".to_string());

            let positioning_rule = item
                .get("positioning_rule")
                .or_else(|| item.get("positioningRule"))
                .and_then(|v| v.as_str())
                .unwrap_or("Track key engage before committing forward.")
                .to_string();

            Some(ChampionThreatProfile {
                champion,
                archetype,
                damage_profile: DamageProfile {
                    ad_pct: ad,
                    ap_pct: ap,
                    true_pct: true_p,
                },
                tags,
                counter_item,
                positioning_rule,
            })
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_snake_and_camel_threat_payloads() {
        let raw = serde_json::json!({
            "threats": [
                {
                    "champion": "DrMundo",
                    "archetype": "Juggernaut",
                    "damage_profile": { "ad_pct": 45.0, "ap_pct": 52.0, "true_pct": 3.0 },
                    "special_threats": ["heavy_heal", "hp_tank"],
                    "counter_item": "Mortal Reminder",
                    "positioning_rule": "Apply anti-heal early and kite."
                }
            ]
        });
        let parsed = parse_sync_threats(&raw);
        assert_eq!(parsed.len(), 1);
        assert_eq!(parsed[0].champion, "DrMundo");
        assert_eq!(parsed[0].damage_profile.ap_pct, 52.0);
        assert!(parsed[0].tags.contains(&"heavy_heal".to_string()));
    }

    #[test]
    fn parses_live_dell_g15_champions_payload() {
        let raw = serde_json::json!({
            "count": 1,
            "champions": [
                {
                    "champion_id": "Kaisa",
                    "champion_name": "Kai'Sa",
                    "archetype": "Hyper-Carry",
                    "damage_profile": { "ad_pct": 50.0, "ap_pct": 50.0, "true_pct": 0.0 },
                    "special_threats": ["global_dive"],
                    "counter_items": ["Randuin's Omen", "Maw of Malmortius"],
                    "positioning_rule": "Do not get isolated for R dive."
                }
            ]
        });
        let parsed = parse_sync_threats(&raw);
        assert_eq!(parsed.len(), 1);
        assert_eq!(parsed[0].champion, "Kai'Sa");
        assert_eq!(parsed[0].counter_item, "Randuin's Omen / Maw of Malmortius");
        assert_eq!(parsed[0].tags, vec!["global_dive"]);
    }
}
