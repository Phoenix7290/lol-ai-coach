//! Local Ollama streaming client (`http://127.0.0.1:11434`).
//!
//! Uses `qwen3:8b` for low-latency live / champ-select coaching and `qwen3:14b`
//! for deep post-game analysis. Emits Tauri event `"ollama:chunk"` per token.

use futures_util::StreamExt;
use reqwest::Client;
use serde::{Deserialize, Serialize};
use std::time::Duration;
use tauri::{AppHandle, Emitter};

pub const DEFAULT_OLLAMA_URL: &str = "http://127.0.0.1:11434";
pub const LIVE_MODEL: &str = "qwen3:8b";
pub const POST_GAME_MODEL: &str = "qwen3:14b";

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CoachPromptRequest {
    pub request_id: String,
    pub context_kind: String, // "champ_select" | "live" | "post_game"
    pub prompt: String,
    pub snapshot_json: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct OllamaChunkEvent {
    pub request_id: String,
    pub token: String,
    pub done: bool,
    pub model: String,
    pub error: Option<String>,
}

#[derive(Clone)]
pub struct OllamaClient {
    base_url: String,
    http: Client,
}

impl OllamaClient {
    pub fn new(base_url: Option<String>) -> Self {
        let url = base_url
            .or_else(|| std::env::var("OLLAMA_URL").ok())
            .unwrap_or_else(|| DEFAULT_OLLAMA_URL.to_string())
            .trim_end_matches('/')
            .to_string();

        let http = Client::builder()
            .timeout(Duration::from_secs(60))
            .build()
            .expect("Failed to build Ollama loopback client");

        Self { base_url: url, http }
    }

    pub fn base_url(&self) -> &str {
        &self.base_url
    }

    pub fn model_for_context(context_kind: &str) -> &'static str {
        if context_kind == "post_game" {
            POST_GAME_MODEL
        } else {
            LIVE_MODEL
        }
    }

    pub async fn health(&self) -> bool {
        let url = format!("{}/api/tags", self.base_url);
        let client = Client::builder()
            .timeout(Duration::from_millis(800))
            .build()
            .unwrap_or_else(|_| self.http.clone());
        matches!(client.get(&url).send().await, Ok(r) if r.status().is_success())
    }

    pub async fn stream_coach(
        &self,
        app: &AppHandle,
        request: CoachPromptRequest,
    ) -> String {
        let model = Self::model_for_context(&request.context_kind).to_string();
        let system = "You are a concise, Vanguard-safe League of Legends tactical coach. \
Never suggest fog-of-war tracking, automatic enemy spell timers, or gameplay automation. \
Give direct 1-3 bullet actionable advice grounded strictly in the provided structured stats.";

        let user_content = match &request.snapshot_json {
            Some(ctx) if !ctx.is_empty() => format!("{}\n\nStructured context:\n{}", request.prompt, ctx),
            _ => request.prompt.clone(),
        };

        let body = serde_json::json!({
            "model": model,
            "stream": true,
            "messages": [
                { "role": "system", "content": system },
                { "role": "user", "content": user_content }
            ]
        });

        let url = format!("{}/api/chat", self.base_url);
        let resp = match self.http.post(&url).json(&body).send().await {
            Ok(r) if r.status().is_success() => r,
            Ok(r) => {
                let err = format!("Ollama HTTP {}", r.status());
                let _ = app.emit(
                    "ollama:chunk",
                    OllamaChunkEvent {
                        request_id: request.request_id,
                        token: String::new(),
                        done: true,
                        model,
                        error: Some(err.clone()),
                    },
                );
                return err;
            }
            Err(_) => {
                let fallback = offline_coach_fallback(&request.context_kind);
                let _ = app.emit(
                    "ollama:chunk",
                    OllamaChunkEvent {
                        request_id: request.request_id,
                        token: fallback.clone(),
                        done: true,
                        model,
                        error: None,
                    },
                );
                return fallback;
            }
        };

        let mut full = String::new();
        let mut stream = resp.bytes_stream();
        let mut buffer = String::new();

        while let Some(chunk_res) = stream.next().await {
            let Ok(bytes) = chunk_res else {
                break;
            };
            buffer.push_str(&String::from_utf8_lossy(&bytes));
            while let Some(pos) = buffer.find('\n') {
                let line = buffer.drain(..=pos).collect::<String>();
                let line = line.trim();
                if line.is_empty() {
                    continue;
                }
                if let Ok(val) = serde_json::from_str::<serde_json::Value>(line) {
                    let token = val
                        .pointer("/message/content")
                        .and_then(|v| v.as_str())
                        .unwrap_or("")
                        .to_string();
                    let done = val.get("done").and_then(|v| v.as_bool()).unwrap_or(false);
                    if !token.is_empty() {
                        full.push_str(&token);
                    }
                    let _ = app.emit(
                        "ollama:chunk",
                        OllamaChunkEvent {
                            request_id: request.request_id.clone(),
                            token,
                            done,
                            model: model.clone(),
                            error: None,
                        },
                    );
                }
            }
        }

        if full.is_empty() {
            let fallback = offline_coach_fallback(&request.context_kind);
            let _ = app.emit(
                "ollama:chunk",
                OllamaChunkEvent {
                    request_id: request.request_id,
                    token: fallback.clone(),
                    done: true,
                    model,
                    error: None,
                },
            );
            return fallback;
        }

        full
    }
}

impl Default for OllamaClient {
    fn default() -> Self {
        Self::new(None)
    }
}

fn offline_coach_fallback(context_kind: &str) -> String {
    match context_kind {
        "champ_select" => "• Focus on enemy damage mix (heavy AP/heal threats).\n• Lock your comfort pick with highest lane stability and clear win condition.".to_string(),
        "post_game" => "• Review the biggest win-probability blunder before Dragon/Baron spawn.\n• Prioritize finishing core items within 1 minute of patch meta timing.".to_string(),
        _ => "• Spend unspent gold before the next objective timer.\n• Play front-to-back around your highest-threat enemy engage.\n• (Local Ollama offline — displaying tactical fallback.)".to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn selects_expected_model_per_context() {
        assert_eq!(OllamaClient::model_for_context("live"), "qwen3:8b");
        assert_eq!(OllamaClient::model_for_context("champ_select"), "qwen3:8b");
        assert_eq!(OllamaClient::model_for_context("post_game"), "qwen3:14b");
    }
}
