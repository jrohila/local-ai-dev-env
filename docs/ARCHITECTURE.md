# Architecture & Decision Log

This document records the architecture, configuration, and key engineering decisions for `local-ai-dev-env`.

---

## System Overview

```mermaid
flowchart LR
    Browser["Browser on Windows Host\nhttp://localhost:8080\n(No Password)"] --> Gate["ide: wait_for_ready.py -> code-server (:18080)\nCline + Copilot Chat + Java 25 + Maven + Node 22"]
    Gate -->|"OpenAI-compatible API\nhttp://ai-proxy:8080/v1"| Proxy["ai-proxy container (local-ai-proxy)\nDynamic Model-Based Router (:8080)\n(/var/run/docker.sock)"]
    Proxy -->|"qwen3.5-9b (Default)"| LMS["lmstudio container (local-ai-lmstudio)\nQwen3.5-9B (Q4_K_M, 64K Context)\n100% in 12 GB VRAM"]
    Proxy -->|"qwen3.6-35b-a3b (On-Demand)"| STRATA["strata container (local-ai-strata)\nNiko1221/Strata (cuda13)\nQwen3.6-35B-A3B (56K Context, int8 KV, MTP)"]
    LMS --> GPU["NVIDIA RTX 5070 (12 GB VRAM)"]
    STRATA --> GPU
    STRATA --> RAM["Host / WSL2 RAM (~47 GiB)\nTiered MoE Experts"]
    Gate --- WS[("./workspace (host bind mount)\n/home/coder/workspace")]
    Gate --- ClineVol[("cline-data\n/home/coder/.cline")]
    Gate --- M2Vol[("maven-repo\n/home/coder/.m2")]
    LMS --- LmsVol[("lmstudio-models\n/root/.lmstudio/models")]
    STRATA --- StrataVol[("strata-data\n/data (Weights + MTP)")]
```

---

## Key Decisions

### 1. Turnkey Unified `ai-proxy` with Dynamic Model-Based Switching
- **Problem**: On a 12 GB RTX 5070, `Qwen3.6-35B-A3B` uses ~11.6 GiB VRAM and `Qwen3.5-9B` (`64k` context) uses ~8 GiB VRAM, so both cannot stay loaded simultaneously. Requiring manual `docker compose stop/up` commands breaks the IDE UX.
- **Decision**: Introduce `local-ai-proxy` ([switcher/switcher.py](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/switcher/switcher.py)) as a single OpenAI-compatible gateway (`http://ai-proxy:8080/v1` and `127.0.0.1:1234`):
  - `GET /v1/models` advertises both `qwen3.5-9b` and `qwen3.6-35b-a3b-ud-q4_k_xl`.
  - `POST /v1/chat/completions` inspects the JSON `"model"` field, acquires `_SWAP_LOCK`, stops the inactive container if needed, starts the target container, polls readiness, and streams the response (`600s` timeout, quiet `BrokenPipeError` handling on client disconnects).
- **Security Isolation**: `/var/run/docker.sock` is mounted **only** into `local-ai-proxy` (never inside `local-ai-ide` where AI agents run shell commands), and `ai-proxy` hardcodes the two allowed container names (`local-ai-lmstudio`, `local-ai-strata`).
- **Turnkey Startup**: `lmstudio` (`qwen3.5-9b`) is the default backend (`DEFAULT_BACKEND=lmstudio`). `strata` uses a first-boot standby marker (`/data/.strata_standby_ok`) and `_reconcile_startup_backends()` stops any non-default backend if both boot together on subsequent `docker compose up` runs.

### 2. Two-Tier Model Strategy (`Qwen3.5-9B` Default + `Qwen3.6-35B-A3B` Heavy)
- **Fast Daytime Default (`lmstudio` + `Qwen3.5-9B` `Q4_K_M`)**: Fits 100% inside 12 GB VRAM (`~7,986 / 12,227 MiB` at `65536` context with `flash_attention` and `q8_0` KV cache) for low-latency interactive coding.
  - Note: LM Studio's `/v1/models` lists its built-in `text-embedding-nomic-embed-text-v1.5` even before any LLM loads, and `/api/v0/models` can report `state: "loading"` even when `lms ps` is `IDLE`. `ai-proxy` checks `/api/v0/models` for a non-embedding model with `state == "loaded"` or `loaded_context_length` set.
- **Heavy / Overnight Tier (`strata` + `Qwen3.6-35B-A3B`)**: Tiers hot experts + KV cache in 12 GB VRAM and remaining experts in host/WSL2 RAM (`56k` context, `int8` KV cache, `VISION=off`, `DRAFTING=auto`).

### 3. Live IDE Loading / Readiness Gate (`wait_for_ready.py`)
- **Problem**: Opening `http://localhost:8080` while LM Studio is downloading or loading weights leads to `400 No models loaded` or premature timeouts in Copilot Chat.
- **Decision**: [ide/wait_for_ready.py](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/wait_for_ready.py) holds port `18080` before `code-server` starts whenever neither backend is ready, serving a dark-mode status page (polling `/health` every 5s) and handing off `:18080` to `code-server` + reloading the browser tab automatically once ready.

### 4. Moving `code-server` to Internal Port `18080` & Extension Host Stability
- **Port Isolation**: `code-server` listens on internal port **`18080`** ([ide/entrypoint.sh](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/entrypoint.sh)) with host mapping `127.0.0.1:8080->18080`, leaving `8080`, `3000`, and `5173` free for Spring Boot and React/Vite apps.
- **Extension Host OOM Prevention**: Excluded `**/node_modules/**`, `**/target/**`, and `.git/objects/**` via `files.watcherExclude` and `search.exclude` in [ide/settings.json](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/settings.json), and set `NODE_OPTIONS=--max-old-space-size=6144` in [docker-compose.yml](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/docker-compose.yml).

### 5. Passwordless IDE, Workspace Trust, and Windows Volume Handling
- **Decision**: Run `code-server` with `--auth none` on `127.0.0.1:8080` and disable workspace trust prompts (`"security.workspace.trust.enabled": false`).
- **Host Bind Mount Default**: `WORKSPACE_SOURCE` defaults to `./workspace` so all generated projects are directly accessible on the host (configurable to `workspace-data` or another path in `.env` if Docker Desktop restricts bind-mounting on a given host).

### 6. Java 25, Maven, Node.js 22, and RTK Toolchain
- **Decision**: Pre-install **Eclipse Temurin JDK 25**, **Apache Maven 3.9.9**, `redhat.java`, `vscjava.vscode-java-debug`, **Node.js 22**, Python 3, and **RTK (`rtk-ai/rtk`)** (`/usr/local/bin/rtk`) in [ide/Dockerfile](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/Dockerfile), with `/home/coder/.m2` persisted via `maven-repo`.
- **Token Compression (`rtk`)**: Copilot Chat is instructed via `environment.instructions.md` to prefix verbose terminal commands (`git`, `mvn`, `npm`, test runners, `ls`/`grep`) with `rtk` so noisy output is compressed inside `local-ai-ide` before entering the LLM prompt (`rtk gain` reports cumulative savings).

### 7. Automated Cline & Copilot Chat Pre-Configuration
- **Cline**: [ide/seed_cline.py](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/seed_cline.py) syncs `/home/coder/.cline/data/globalState.json` and `secrets.json` (`openai` provider → `http://ai-proxy:8080/v1`, auto-approval, auto-condense, onboarding/promo dismissed).
- **Copilot Chat (`chatLanguageModels.json` & `mcp.json`)**: [ide/seed_copilot.py](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/seed_copilot.py) registers a single **`Local AI (ai-proxy)`** provider group containing both `qwen3.5-9b (LM Studio)` and `qwen3.6-35b-a3b-ud-q4_k_xl (Strata)` routed through [ide/copilot_auth_proxy.py](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/copilot_auth_proxy.py) (`127.0.0.1:18081` → `http://ai-proxy:8080/v1`), sets `"chat.agent.maxRequests": 200` for long unattended runs, and seeds `mcp.json` with pre-installed **Playwright MCP** (`playwright-mcp --headless`) and **Context7** (`context7-mcp`).
- **Compaction Safety Margin**: `seed_copilot.py` reports `int(context_window * 0.85)` to Copilot Chat (`55,705` for `64k` LM Studio, `48,742` for `56k` Strata) so Copilot triggers history summarization before hitting the backend's hard context limit.

### 8. Full-Stack Preview Proxy & Shared Skills / Instructions
- **Web Preview**: Backend APIs use `/proxy/<port>/`; SPAs use `/absproxy/<port>/` (with `base` for Vite, `basePath` for Next.js, or `PUBLIC_URL`, `WDS_SOCKET_PATH`, `WDS_SOCKET_PORT`, and single `<BrowserRouter basename="...">` + `<Link>` for Create React App). Frontend-to-backend API calls use same-origin `/proxy/<backend-port>/...` (never `http://localhost:8080/...`).
- **Shared Skills & Instructions**: [ide/entrypoint.sh](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/entrypoint.sh) syncs [ide/skills/](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/skills/) (including `code-server-web-preview`, `react-frontend`, `java-maven`, `planning-with-files`, etc.) to both `/home/coder/.cline/skills/` and `/home/coder/.copilot/skills/`, syncs [ide/copilot-instructions/environment.instructions.md](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/copilot-instructions/environment.instructions.md) to `/home/coder/.copilot/instructions/`, and syncs [ide/rules/planning.md](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/rules/planning.md) to `/home/coder/.cline/rules/`.

---

## Configuration & Commands Reference

### Previewing Full-Stack Apps Built Inside the Container

`code-server` runs internally on port `18080`, leaving standard app ports (`8080`, `8081`, `3000`, `5173`) free inside `ide`:
- **Backend APIs (Spring Boot) / static apps** → `http://localhost:8080/proxy/8080/` (`code-server` strips `/proxy/8080`)
- **Vite React SPAs** (`base: '/absproxy/5173/'`) → `http://localhost:8080/absproxy/5173/`
- **Create React App (`react-scripts`)** (`PUBLIC_URL=/absproxy/3000`, `WDS_SOCKET_PATH=/absproxy/3000/ws`, `WDS_SOCKET_PORT=8080`, `<BrowserRouter basename="/absproxy/3000">`) → `http://localhost:8080/absproxy/3000/`
- **Frontend → Backend API calls**: Use same-origin `/proxy/8080/<path>` (for example `fetch('/proxy/8080/id')`), never `http://localhost:8080/<path>`.

### Tuning & Configuration in `.env`

- **Default Backend (`DEFAULT_BACKEND=lmstudio`)**:
  - `LLM_MODEL_SPEC`: Defaults to `https://huggingface.co/unsloth/Qwen3.5-9B-GGUF@q4_k_m` (`LMSTUDIO_MODEL_ID=qwen3.5-9b`).
  - `LLM_CONTEXT_LENGTH`: `65536` (`64k`, `LLM_GPU_OFFLOAD=1.0`, `LLM_KV_CACHE_QUANT=q8_0`).
- **Heavy / Overnight Backend (`strata`)**:
  - `STRATA_TAG`: Defaults to `latest-cuda13` (NVIDIA RTX 20/30/40/50 on Windows WSL2 or Linux; Strata also publishes AMD ROCm and Intel Arc images for Linux hosts).
  - `STRATA_CONTEXT`: `56k` (`57,344` tokens, `int8` KV cache, `parallel=1`).
- **Workspace Storage (`WORKSPACE_SOURCE`)**:
  - Defaults to `./workspace` on the host for direct access to your project files (can also be set to `workspace-data` or another path like `C:/dev/workspace`).

### Useful Commands

```bash
# Check unified ai-proxy health & which backend/model is currently active
curl http://localhost:1234/health
curl http://localhost:1234/v1/models

# Follow logs for the active backend or proxy
docker compose logs -f lmstudio
docker compose logs -f strata
docker compose logs -f ai-proxy

# Check GPU memory usage
docker compose exec lmstudio nvidia-smi
docker compose exec strata nvidia-smi

# Check Java 25, Maven, Node.js, RTK, and installed VS Code extensions
docker compose exec ide java -version
docker compose exec ide mvn -version
docker compose exec ide node -v
docker compose exec ide rtk --version
docker compose exec ide rtk gain
docker compose exec ide code-server --list-extensions

# Stop containers (keeps models, workspace, Cline state, and .m2 cache)
docker compose down

# Full wipe including all persistent volumes
docker compose down -v
```
