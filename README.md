# LoL AI Coach (Local-First / Windows 2º Monitor)

Coach situacional de League of Legends focado em **economia de tokens (100% IA local via Ollama)**, **segurança com o Vanguard** (usa apenas APIs oficiais da Riot) e **análise real de contexto** (itens, componentes, perfil de dano e timeline).

## Arquitetura
- `analyze_match.py`: Motor determinístico em Python (Match-V5 + Data Dragon) + chamada ao Ollama local (`qwen3:14b`).
- `server.py` + `ui/index.html`: Servidor Web sem dependências externas (`http://127.0.0.1:8765`) para o **2º monitor no Windows**.
  - **Aba Ao Vivo / Replay:** Lê a `Live Client Data API` (`https://127.0.0.1:2999/liveclientdata/allgamedata`) e usa `qwen3:8b` para recomendações rápidas de itens e componentes.
  - **Aba Pós-Partida:** Lê o dossiê determinístico e gera análise macro e de build.
- `knowledge/lol_concepts.md`: Regras de domínio (identidade de classe, timing de componentes como Manto Anula-Magia / Hexdrinker / Carrasco).

## Como rodar (Windows ou Linux)
1. Instale **Python 3.10+** e **Ollama** (`ollama pull qwen3:8b` e `ollama pull qwen3:14b`).
2. Rode o servidor:
   ```bash
   python server.py
   ```
3. Abra `http://127.0.0.1:8765` no navegador do **2º monitor**.
4. Para buscar novas partidas pós-jogo pela API da Riot, defina a variável de ambiente `RIOT_API_KEY`.
