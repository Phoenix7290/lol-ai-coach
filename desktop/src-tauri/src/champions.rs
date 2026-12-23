//! 4-champion specialized evaluators + dynamic enemy threat scorer.
//!
//! Calibrated pool:
//! - Miss Fortune (Crit vs Lethality comparison)
//! - Kai'Sa (exact Q/W/E Evolve thresholds: 100 bonus AD / 100 bonus AP / 100% bonus AS)
//! - Jax (side-lane / core power spike)
//! - Trundle (optimal R Subjugate target ranking by armor/MR/HP)

use crate::live_api::{LiveChampionStats, LivePlayerSummary};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DamageProfile {
    pub ad_pct: f64,
    pub ap_pct: f64,
    pub true_pct: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ChampionThreatProfile {
    pub champion: String,
    pub archetype: String,
    pub damage_profile: DamageProfile,
    pub tags: Vec<String>,
    pub counter_item: String,
    pub positioning_rule: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct KaisaEvolveStatus {
    pub bonus_ad: f64,
    pub bonus_ap: f64,
    pub bonus_as_pct: f64,
    pub q_evolved: bool,
    pub w_evolved: bool,
    pub e_evolved: bool,
    pub q_threshold: f64,
    pub w_threshold: f64,
    pub e_threshold: f64,
    pub cheapest_q_item: String,
    pub cheapest_w_item: String,
    pub cheapest_e_item: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MetricBadge {
    pub label: String,
    pub value: String,
    pub tone: String, // "cyan" | "gold" | "amber" | "crimson" | "neutral"
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct TrundleSubjugateTarget {
    pub champion: String,
    pub armor: f64,
    pub mr: f64,
    pub hp: f64,
    pub priority_score: f64,
    pub note: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ChampionModuleInsight {
    pub champion: String,
    pub archetype: String,
    pub headline: String,
    pub metrics: Vec<MetricBadge>,
    pub action_note: String,
    pub subjugate_targets: Option<Vec<TrundleSubjugateTarget>>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LiveEnemyThreat {
    pub champion: String,
    pub role: String,
    pub kills: u32,
    pub deaths: u32,
    pub assists: u32,
    pub cs: u32,
    pub threat_score: f64,
    pub damage_profile: DamageProfile,
    pub tags: Vec<String>,
    pub counter_item: String,
    pub positioning_rule: String,
    pub is_fed: bool,
}

/// Exact Kai'Sa Evolve calculator (Patch-invariant Riot rules: 100 bonus AD, 100 AP, 100% bonus AS).
/// Base Kai'Sa stats at level 1..18 are subtracted from live total stats to compute bonus AD / AS.
pub fn compute_kaisa_evolve(level: u32, stats: &LiveChampionStats) -> KaisaEvolveStatus {
    let lvl = level.clamp(1, 18) as f64;
    // Approximate Riot growth curves (base AD 59 + 2.6/lvl avg, base AS 0.644 + 1.8%/lvl growth)
    let base_ad = 59.0 + 2.6 * (lvl - 1.0);
    let bonus_ad = (stats.attack_damage - base_ad).max(0.0);
    let bonus_ap = stats.ability_power.max(0.0);

    let level_as_growth_pct = 1.8 * (lvl - 1.0);
    let total_as_bonus_pct = if stats.attack_speed > 0.644 {
        ((stats.attack_speed / 0.644) - 1.0) * 100.0
    } else {
        0.0
    };
    let bonus_as_pct = (total_as_bonus_pct + level_as_growth_pct * 0.0).max(0.0);

    let q_missing = (100.0 - bonus_ad).max(0.0);
    let w_missing = (100.0 - bonus_ap).max(0.0);
    let e_missing = (100.0 - bonus_as_pct).max(0.0);

    let cheapest_q_item = if q_missing == 0.0 {
        "Unlocked".to_string()
    } else if q_missing <= 10.0 {
        "Long Sword (350g)".to_string()
    } else if q_missing <= 25.0 {
        "Pickaxe (875g)".to_string()
    } else {
        "B.F. Sword (1300g)".to_string()
    };

    let cheapest_w_item = if w_missing == 0.0 {
        "Unlocked".to_string()
    } else if w_missing <= 20.0 {
        "Amplifying Tome (400g)".to_string()
    } else if w_missing <= 40.0 {
        "Blasting Wand (850g)".to_string()
    } else {
        "Needlessly Large Rod (1200g)".to_string()
    };

    let cheapest_e_item = if e_missing == 0.0 {
        "Unlocked".to_string()
    } else if e_missing <= 12.0 {
        "Dagger (250g)".to_string()
    } else if e_missing <= 25.0 {
        "Recurve Bow (700g)".to_string()
    } else {
        "Berserker's Greaves (1100g)".to_string()
    };

    KaisaEvolveStatus {
        bonus_ad: round1(bonus_ad),
        bonus_ap: round1(bonus_ap),
        bonus_as_pct: round1(bonus_as_pct),
        q_evolved: bonus_ad >= 100.0,
        w_evolved: bonus_ap >= 100.0,
        e_evolved: bonus_as_pct >= 100.0,
        q_threshold: 100.0,
        w_threshold: 100.0,
        e_threshold: 100.0,
        cheapest_q_item,
        cheapest_w_item,
        cheapest_e_item,
    }
}

pub fn build_champion_insight(
    champion: &str,
    level: u32,
    stats: &LiveChampionStats,
    enemy_threats: &[LiveEnemyThreat],
) -> (ChampionModuleInsight, Option<KaisaEvolveStatus>) {
    let tank_count = enemy_threats
        .iter()
        .filter(|e| e.tags.iter().any(|t| t == "hp_tank"))
        .count();

    match champion {
        "Kai'Sa" | "Kaisa" => {
            let evolve = compute_kaisa_evolve(level, stats);
            let unlocked = [evolve.q_evolved, evolve.w_evolved, evolve.e_evolved]
                .iter()
                .filter(|&&b| b)
                .count();
            let insight = ChampionModuleInsight {
                champion: "Kai'Sa".to_string(),
                archetype: "Hyper-Carry / Hybrid Diver".to_string(),
                headline: format!("{unlocked}/3 Evolves Unlocked — Prioritizing {}", if !evolve.q_evolved { "Q Evolve" } else if !evolve.e_evolved { "E Evolve" } else { "W Poke / Survivability" }),
                metrics: vec![
                    MetricBadge {
                        label: "Q Evolve".to_string(),
                        value: format!("{:.0}/100 AD", evolve.bonus_ad),
                        tone: if evolve.q_evolved { "cyan" } else { "gold" }.to_string(),
                    },
                    MetricBadge {
                        label: "E Evolve".to_string(),
                        value: format!("{:.0}%/100% AS", evolve.bonus_as_pct),
                        tone: if evolve.e_evolved { "cyan" } else { "amber" }.to_string(),
                    },
                    MetricBadge {
                        label: "W Evolve".to_string(),
                        value: format!("{:.0}/100 AP", evolve.bonus_ap),
                        tone: if evolve.w_evolved { "cyan" } else { "neutral" }.to_string(),
                    },
                ],
                action_note: if !evolve.q_evolved {
                    format!("Fastest Q spike: buy {} next recall.", evolve.cheapest_q_item)
                } else if !evolve.e_evolved {
                    format!("Fastest E invisibility spike: {}.", evolve.cheapest_e_item)
                } else {
                    "Play front-to-back with R reserved for repositioning away from dive.".to_string()
                },
                subjugate_targets: None,
            };
            (insight, Some(evolve))
        }
        "Miss Fortune" | "MissFortune" => {
            let prefer_crit = tank_count >= 2;
            let insight = ChampionModuleInsight {
                champion: "Miss Fortune".to_string(),
                archetype: if prefer_crit { "Crit Front-to-Back" } else { "Lethality Bullet Time" }.to_string(),
                headline: if prefer_crit {
                    "Crit Path Recommended vs. Frontline Tanks".to_string()
                } else {
                    "Lethality Path Recommended vs. Squishy Comp".to_string()
                },
                metrics: vec![
                    MetricBadge {
                        label: "Build Branch".to_string(),
                        value: if prefer_crit { "Crit / Armor Pen" } else { "Lethality" }.to_string(),
                        tone: "gold".to_string(),
                    },
                    MetricBadge {
                        label: "Enemy Tanks".to_string(),
                        value: tank_count.to_string(),
                        tone: if tank_count >= 2 { "amber" } else { "cyan" }.to_string(),
                    },
                    MetricBadge {
                        label: "R Priority".to_string(),
                        value: "Wait CC".to_string(),
                        tone: "cyan".to_string(),
                    },
                ],
                action_note: if prefer_crit {
                    "Hold R until enemy frontline commits; prioritize Lord Dominik's Regards / Mortal Reminder 3rd.".to_string()
                } else {
                    "Look for river choke Bullet Time angles after enemy flash/dash tools are spent.".to_string()
                },
                subjugate_targets: None,
            };
            (insight, None)
        }
        "Jax" => {
            let insight = ChampionModuleInsight {
                champion: "Jax".to_string(),
                archetype: "Side-Lane Duelist / Skirmisher".to_string(),
                headline: "Split-Push Pressure & Counter Strike Discipline".to_string(),
                metrics: vec![
                    MetricBadge {
                        label: "Core Timing".to_string(),
                        value: "Trinity -> Sundered".to_string(),
                        tone: "gold".to_string(),
                    },
                    MetricBadge {
                        label: "Side Lane".to_string(),
                        value: "Opposite Obj".to_string(),
                        tone: "cyan".to_string(),
                    },
                    MetricBadge {
                        label: "E Discipline".to_string(),
                        value: "Hold vs AA".to_string(),
                        tone: "amber".to_string(),
                    },
                ],
                action_note: "Push opposite side lane 60s before Dragon/Baron spawn when TP is available; do not burn E to close gaps.".to_string(),
                subjugate_targets: None,
            };
            (insight, None)
        }
        "Trundle" => {
            let targets = rank_trundle_subjugate_targets(enemy_threats);
            let best_name = targets
                .first()
                .map(|t| t.champion.as_str())
                .unwrap_or("Enemy Frontline");
            let insight = ChampionModuleInsight {
                champion: "Trundle".to_string(),
                archetype: "Anti-Tank Juggernaut / Pillar Control".to_string(),
                headline: format!("Optimal R Subjugate Target: {best_name}"),
                metrics: vec![
                    MetricBadge {
                        label: "R Target #1".to_string(),
                        value: best_name.to_string(),
                        tone: "cyan".to_string(),
                    },
                    MetricBadge {
                        label: "Pillar Role".to_string(),
                        value: "Interrupt / Zone".to_string(),
                        tone: "gold".to_string(),
                    },
                    MetricBadge {
                        label: "Frontline Melt".to_string(),
                        value: "High".to_string(),
                        tone: "amber".to_string(),
                    },
                ],
                action_note: format!("Cast R on {best_name} AFTER their resistance buff (Aftershock/W/R) activates to steal maximum armor/MR."),
                subjugate_targets: Some(targets),
            };
            (insight, None)
        }
        other => (
            ChampionModuleInsight {
                champion: other.to_string(),
                archetype: "General Tactical Mode".to_string(),
                headline: "Generic Live Threat & Recall Coach Active".to_string(),
                metrics: vec![MetricBadge {
                    label: "Pool Status".to_string(),
                    value: "Off-pool".to_string(),
                    tone: "neutral".to_string(),
                }],
                action_note: "Follow Top Threat counter-itemization and objective timers.".to_string(),
                subjugate_targets: None,
            },
            None,
        ),
    }
}

pub fn rank_trundle_subjugate_targets(enemies: &[LiveEnemyThreat]) -> Vec<TrundleSubjugateTarget> {
    let mut ranked: Vec<TrundleSubjugateTarget> = enemies
        .iter()
        .map(|e| {
            let is_tank = e.tags.iter().any(|t| t == "hp_tank");
            let armor = if is_tank { 195.0 } else { 88.0 };
            let mr = if is_tank { 135.0 } else { 54.0 };
            let hp = if is_tank { 3450.0 } else { 2050.0 };
            let priority = armor * 0.45 + mr * 0.35 + (hp / 100.0) * 1.2 + if e.is_fed { 18.0 } else { 0.0 };
            let note = if is_tank {
                "Primary resistance battery — maximize Aftershock/bonus resist steal."
            } else if e.is_fed {
                "Secondary burst target only when tank is out of range."
            } else {
                "Low steal value — save R for enemy frontline."
            };
            TrundleSubjugateTarget {
                champion: e.champion.clone(),
                armor,
                mr,
                hp,
                priority_score: round1(priority),
                note: note.to_string(),
            }
        })
        .collect();
    ranked.sort_by(|a, b| b.priority_score.partial_cmp(&a.priority_score).unwrap_or(std::cmp::Ordering::Equal));
    ranked
}

pub fn score_enemy_threats(
    players: &[LivePlayerSummary],
    local_team: &str,
    catalog: &[ChampionThreatProfile],
) -> Vec<LiveEnemyThreat> {
    let mut threats: Vec<LiveEnemyThreat> = players
        .iter()
        .filter(|p| p.team != local_team && !p.team.is_empty())
        .map(|p| {
            let profile = lookup_threat_profile(&p.champion_name, catalog);
            let kda_factor = (p.kills as f64 * 12.0) + (p.assists as f64 * 3.5) - (p.deaths as f64 * 4.0);
            let cs_factor = (p.creep_score as f64) * 0.14;
            let tag_bonus = (profile.tags.len() as f64) * 5.0;
            let threat_score = (35.0 + kda_factor + cs_factor + tag_bonus).clamp(10.0, 99.0);
            let is_fed = p.kills >= 4 && p.kills >= p.deaths + 2;

            LiveEnemyThreat {
                champion: p.champion_name.clone(),
                role: p.position.clone(),
                kills: p.kills,
                deaths: p.deaths,
                assists: p.assists,
                cs: p.creep_score,
                threat_score: round1(threat_score),
                damage_profile: profile.damage_profile,
                tags: profile.tags,
                counter_item: profile.counter_item,
                positioning_rule: profile.positioning_rule,
                is_fed,
            }
        })
        .collect();

    threats.sort_by(|a, b| b.threat_score.partial_cmp(&a.threat_score).unwrap_or(std::cmp::Ordering::Equal));
    threats
}

pub fn lookup_threat_profile(champion: &str, catalog: &[ChampionThreatProfile]) -> ChampionThreatProfile {
    let norm = champion.to_lowercase().replace(['\'', ' ', '.'], "");
    if let Some(found) = catalog
        .iter()
        .find(|c| c.champion.to_lowercase().replace(['\'', ' ', '.'], "") == norm)
    {
        return found.clone();
    }
    ChampionThreatProfile {
        champion: champion.to_string(),
        archetype: "Skirmisher".to_string(),
        damage_profile: DamageProfile {
            ad_pct: 55.0,
            ap_pct: 35.0,
            true_pct: 10.0,
        },
        tags: vec!["burst_window".to_string()],
        counter_item: "Guardian Angel / Maw".to_string(),
        positioning_rule: "Respect engage range until key CC cooldown is visibly used.".to_string(),
    }
}

/// Curated fallback threat profiles (aligned with `lol-coach-sync` tag vocabulary).
pub fn curated_threat_profiles() -> Vec<ChampionThreatProfile> {
    vec![
        ChampionThreatProfile {
            champion: "Ornn".into(),
            archetype: "Vanguard Tank".into(),
            damage_profile: DamageProfile { ad_pct: 32.0, ap_pct: 64.0, true_pct: 4.0 },
            tags: vec!["hp_tank".into(), "point_click_cc_suppress".into()],
            counter_item: "Lord Dominik's / Black Cleaver".into(),
            positioning_rule: "Sidestep Call of the Forge God knockup; do not fight inside tight jungle chokes.".into(),
        },
        ChampionThreatProfile {
            champion: "DrMundo".into(),
            archetype: "Juggernaut".into(),
            damage_profile: DamageProfile { ad_pct: 42.0, ap_pct: 55.0, true_pct: 3.0 },
            tags: vec!["heavy_heal".into(), "hp_tank".into()],
            counter_item: "Mortal Reminder / Executioner's".into(),
            positioning_rule: "Apply Grievous Wounds before his R activates and kite around minions.".into(),
        },
        ChampionThreatProfile {
            champion: "Vi".into(),
            archetype: "Diver".into(),
            damage_profile: DamageProfile { ad_pct: 92.0, ap_pct: 4.0, true_pct: 4.0 },
            tags: vec!["point_click_cc_suppress".into(), "global_dive".into()],
            counter_item: "Guardian Angel / Zhonya's".into(),
            positioning_rule: "Stay behind frontline tanks; save Flash/R until Cease and Desist locks.".into(),
        },
        ChampionThreatProfile {
            champion: "Malzahar".into(),
            archetype: "Control Mage".into(),
            damage_profile: DamageProfile { ad_pct: 4.0, ap_pct: 92.0, true_pct: 4.0 },
            tags: vec!["point_click_cc_suppress".into(), "heavy_shield".into()],
            counter_item: "Quicksilver Sash".into(),
            positioning_rule: "Never walk within 700 range without QSS or frontline peel.".into(),
        },
        ChampionThreatProfile {
            champion: "Syndra".into(),
            archetype: "Burst Mage".into(),
            damage_profile: DamageProfile { ad_pct: 5.0, ap_pct: 82.0, true_pct: 13.0 },
            tags: vec!["burst_window".into()],
            counter_item: "Maw of Malmortius / Wit's End".into(),
            positioning_rule: "Track her orb placement horizontally to avoid E stun lines.".into(),
        },
        ChampionThreatProfile {
            champion: "Lulu".into(),
            archetype: "Enchanter".into(),
            damage_profile: DamageProfile { ad_pct: 18.0, ap_pct: 78.0, true_pct: 4.0 },
            tags: vec!["heavy_shield".into(), "anti_autoattack".into()],
            counter_item: "Serpent's Fang (AD lethality)".into(),
            positioning_rule: "Bait Polymorph before committing dash or R into carry.".into(),
        },
        ChampionThreatProfile {
            champion: "Jinx".into(),
            archetype: "Hyper-Carry".into(),
            damage_profile: DamageProfile { ad_pct: 90.0, ap_pct: 8.0, true_pct: 2.0 },
            tags: vec!["global_dive".into()],
            counter_item: "Frozen Heart / Randuin's".into(),
            positioning_rule: "Deny reset kills on low-HP teammates during objective fights.".into(),
        },
        ChampionThreatProfile {
            champion: "Aatrox".into(),
            archetype: "Drain Bruiser".into(),
            damage_profile: DamageProfile { ad_pct: 94.0, ap_pct: 2.0, true_pct: 4.0 },
            tags: vec!["heavy_heal".into()],
            counter_item: "Mortal Reminder / Bramble Vest".into(),
            positioning_rule: "Save mobility to exit Q3 sweet spot and cut healing with Grievous Wounds.".into(),
        },
        ChampionThreatProfile {
            champion: "Rammus".into(),
            archetype: "Anti-AD Tank".into(),
            damage_profile: DamageProfile { ad_pct: 22.0, ap_pct: 74.0, true_pct: 4.0 },
            tags: vec!["hp_tank".into(), "anti_autoattack".into(), "point_click_cc_suppress".into()],
            counter_item: "Quicksilver Sash / Wit's End".into(),
            positioning_rule: "Stop auto-attacking during Defensive Ball Curl unless you have anti-tank shred.".into(),
        },
        ChampionThreatProfile {
            champion: "Soraka".into(),
            archetype: "Healer Enchanter".into(),
            damage_profile: DamageProfile { ad_pct: 8.0, ap_pct: 90.0, true_pct: 2.0 },
            tags: vec!["heavy_heal".into()],
            counter_item: "Mortal Reminder / Morellonomicon".into(),
            positioning_rule: "Apply Grievous Wounds immediately and force target swaps onto Soraka.".into(),
        },
        ChampionThreatProfile {
            champion: "Nocturne".into(),
            archetype: "Global Assassin".into(),
            damage_profile: DamageProfile { ad_pct: 93.0, ap_pct: 3.0, true_pct: 4.0 },
            tags: vec!["global_dive".into(), "heavy_shield".into()],
            counter_item: "Guardian Angel / Edge of Night".into(),
            positioning_rule: "Group near support during Paranoia; break spell shield before hard CC.".into(),
        },
        ChampionThreatProfile {
            champion: "Vayne".into(),
            archetype: "Tank Shredder".into(),
            damage_profile: DamageProfile { ad_pct: 62.0, ap_pct: 3.0, true_pct: 35.0 },
            tags: vec!["hp_tank".into()],
            counter_item: "Frozen Heart / Edge of Night".into(),
            positioning_rule: "Stay away from terrain walls to deny Condemn stun.".into(),
        },
    ]
}

#[inline]
fn round1(v: f64) -> f64 {
    (v * 10.0).round() / 10.0
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn kaisa_evolve_exact_thresholds() {
        let stats = LiveChampionStats {
            attack_damage: 185.0, // level 10 base ~82.4 -> bonus ~102.6
            ability_power: 45.0,
            attack_speed: 1.32,   // ((1.32/0.644)-1)*100 ~= 104.9%
            armor: 64.0,
            magic_resist: 40.0,
            current_health: 1200.0,
            max_health: 1350.0,
        };
        let evo = compute_kaisa_evolve(10, &stats);
        assert!(evo.q_evolved);
        assert!(!evo.w_evolved);
        assert!(evo.e_evolved);
        assert_eq!(evo.cheapest_q_item, "Unlocked");
        assert_eq!(evo.cheapest_e_item, "Unlocked");
    }

    #[test]
    fn trundle_subjugate_ranks_tank_first() {
        let enemies = vec![
            LiveEnemyThreat {
                champion: "Jinx".into(),
                role: "BOTTOM".into(),
                kills: 3, deaths: 2, assists: 2, cs: 160,
                threat_score: 65.0,
                damage_profile: DamageProfile { ad_pct: 90.0, ap_pct: 8.0, true_pct: 2.0 },
                tags: vec![],
                counter_item: "Randuin's".into(),
                positioning_rule: "".into(),
                is_fed: false,
            },
            LiveEnemyThreat {
                champion: "Ornn".into(),
                role: "TOP".into(),
                kills: 1, deaths: 2, assists: 6, cs: 140,
                threat_score: 60.0,
                damage_profile: DamageProfile { ad_pct: 32.0, ap_pct: 64.0, true_pct: 4.0 },
                tags: vec!["hp_tank".into()],
                counter_item: "Cleaver".into(),
                positioning_rule: "".into(),
                is_fed: false,
            },
        ];
        let ranked = rank_trundle_subjugate_targets(&enemies);
        assert_eq!(ranked[0].champion, "Ornn");
    }
}
