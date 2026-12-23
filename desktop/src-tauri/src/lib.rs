pub mod champions;
pub mod commands;
pub mod lcu;
pub mod live_api;
pub mod ollama;
pub mod onnx_engine;
pub mod sync_client;

use lcu::LcuClient;
use live_api::LiveApiClient;
use ollama::OllamaClient;
use onnx_engine::OnnxEngine;
use sync_client::SyncClient;
use tokio::sync::RwLock;

pub struct AppState {
    pub mode: RwLock<String>,
    pub lcu: LcuClient,
    pub live_api: LiveApiClient,
    pub sync: SyncClient,
    pub onnx: OnnxEngine,
    pub ollama: OllamaClient,
}

impl Default for AppState {
    fn default() -> Self {
        Self {
            mode: RwLock::new("demo".to_string()),
            lcu: LcuClient::new(),
            live_api: LiveApiClient::new(),
            sync: SyncClient::new(None),
            onnx: OnnxEngine::new(),
            ollama: OllamaClient::new(None),
        }
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .manage(AppState::default())
        .invoke_handler(tauri::generate_handler![
            commands::get_system_status,
            commands::set_mode,
            commands::get_demo_scenarios,
            commands::get_champ_select_state,
            commands::get_live_snapshot,
            commands::get_post_game_dossier,
            commands::ask_ollama_coach,
            commands::score_winprob,
            commands::get_sync_threats,
        ])
        .run(tauri::generate_context!())
        .expect("error while running LoL AI Coach v2");
}
