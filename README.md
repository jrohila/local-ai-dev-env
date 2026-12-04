# Local Agentic Coding Environment

A turnkey Docker Compose stack for local agentic coding featuring dynamic model switching on a single 12 GB GPU:

## Motivation & Hardware Scaling
This project exists to **prove that local agentic development works on modest consumer hardware** (like a single 12 GB RTX 5070) before investing in expensive GPUs:
- **Validate the workflow first:** End-to-end full-stack coding (Java/Spring Boot + React, tool calling, planning, debugging) works today with `Qwen3.5-9B` (fast interactive tier) and `Qwen3.6-35B-A3B` (heavy/overnight tier).
- **Upgrading hardware is purely a speed multiplier:** Once you've proven the workflow fits how you build, moving to a 24 GB+ GPU (or multiple GPUs) simply gives you faster tokens/sec, larger contexts, and zero-swap residency for 30B+ models—without changing your IDE, skills, or proxy setup.

## What's Included
- **VS Code Web (`code-server`)** at [http://localhost:8080](http://localhost:8080) (passwordless, bound to `127.0.0.1`, workspace trust disabled, running internally on port `18080` so `8080`, `3000`, and `5173` inside the container are free for your apps)
- **Live Startup Loading Gate (`wait_for_ready.py`)**: Serves a live status page on [http://localhost:8080](http://localhost:8080) (polling every 5s) until `ai-proxy` reports that the active LLM backend is loaded and ready, then hands off to `code-server` automatically
- **Unified `ai-proxy` (`local-ai-proxy`)** at `http://ai-proxy:8080/v1` (and `http://localhost:1234/v1` on the host): Inspects the `"model"` field on incoming OpenAI-compatible requests and automatically swaps between:
  - **Default / Fast Daytime (`lmstudio`)**: **`Qwen3.5-9B`** (`unsloth/Qwen3.5-9B-GGUF@q4_k_m`, 7.50 GB) at **`64k` (`65,536`) context**, 100% resident in 12 GB VRAM (`q8_0` KV cache, flash attention)
  - **Heavy / Overnight (`strata`)**: **`Qwen3.6-35B-A3B`** (`ghcr.io/niko1221/strata:latest-cuda13`) at **`56k` (`57,344`) context** (`int8` KV cache, MTP speculative decoding, tiered across 12 GB VRAM + host RAM)
- **Built-in GitHub Copilot Chat (`copilot-chat` in `code-server`)**: Pre-configured via BYOK under a single **`Local AI (ai-proxy)`** provider (`chatLanguageModels.json`) with both **`qwen3.5-9b (LM Studio)`** and **`qwen3.6-35b-a3b-ud-q4_k_xl (Strata)`** selectable from the model dropdown (15% compaction headroom, `reasoning_effort: "none"` default, `chat.agent.maxRequests: 200`, and pre-installed **Playwright** + **Context7** MCP servers in `mcp.json`)
- **Cline (`saoudrizwan.claude-dev`)**: Pre-installed and pre-configured (`openai` provider → `http://ai-proxy:8080/v1`, auto-approval, auto-condense, onboarding & promo banners dismissed)
- **Toolchain**: **Java 25 (Eclipse Temurin JDK 25)** + **Apache Maven 3.9.9** (persistent `/home/coder/.m2`), **Node.js 22** + **npm**, Python 3, Git, **RTK (`rtk-ai/rtk`)** for compressed CLI output, and C/C++ build tools
- **Shared Global Skills & Instructions**:
  - Synced to both **Cline** (`/home/coder/.cline/skills/`) and **Copilot Chat** (`/home/coder/.copilot/skills/`): `code-server-web-preview`, `react-frontend`, `java-maven`, `planning-with-files`, `/grill-me`, `/spec-plan`, `/debug`, `/review`, `/handoff`, `/retro`
  - Always-applied global Copilot instructions (`/home/coder/.copilot/instructions/environment.instructions.md`) + Cline planning rule (`/home/coder/.cline/rules/planning.md`)

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full architecture and decision log.

---

## Quick Start

1. **Review configuration (optional):**
   ```bash
   cp .env.example .env
   ```
   *(A `.env` file is already included with defaults tuned for an RTX 5070 12 GB + 64 GB RAM.)*

2. **Build and start the stack:**
   ```bash
   docker compose up -d --build
   ```
   - `lmstudio` (`qwen3.5-9b`) starts by default while `strata` enters standby so there is no VRAM contention.
   - Model weights persist in the `lmstudio-models` and `strata-data` Docker volumes, so restarts and rebuilds **will not** re-download them.

3. **Open VS Code Web:**
   Navigate to [http://localhost:8080](http://localhost:8080). If `lmstudio` is still downloading or loading `qwen3.5-9b`, you will see a live status screen that transitions into VS Code automatically once ready.
   - **Copilot Chat:** Pick either **`qwen3.5-9b (LM Studio)`** or **`qwen3.6-35b-a3b-ud-q4_k_xl (Strata)`** in the model selector. Switching models automatically stops the inactive backend container and starts the requested one.
   - *(Note: inline ghost-text completions still require a signed-in GitHub Copilot subscription. Avoid running Cline and Copilot Chat requests simultaneously.)*

---

## Previewing Full-Stack Apps Built Inside the Container

`code-server` runs internally on port `18080`, leaving standard app ports (`8080`, `8081`, `3000`, `5173`) free inside `ide`:
- **Backend APIs (Spring Boot) / static apps** → `http://localhost:8080/proxy/8080/` (`code-server` strips `/proxy/8080`)
- **Vite React SPAs** (`base: '/absproxy/5173/'`) → `http://localhost:8080/absproxy/5173/`
- **Create React App (`react-scripts`)** (`PUBLIC_URL=/absproxy/3000`, `WDS_SOCKET_PATH=/absproxy/3000/ws`, `WDS_SOCKET_PORT=8080`, `<BrowserRouter basename="/absproxy/3000">`) → `http://localhost:8080/absproxy/3000/`
- **Frontend → Backend API calls**: Use same-origin **`/proxy/8080/<path>`** (e.g. `fetch('/proxy/8080/id')`), never `http://localhost:8080/<path>`.

---

## Tuning & Configuration in `.env`

- **Default Backend (`DEFAULT_BACKEND=lmstudio`)**:
  - `LLM_MODEL_SPEC`: Defaults to `https://huggingface.co/unsloth/Qwen3.5-9B-GGUF@q4_k_m` (`LMSTUDIO_MODEL_ID=qwen3.5-9b`).
  - `LLM_CONTEXT_LENGTH`: `65536` (`64k`, `LLM_GPU_OFFLOAD=1.0`, `LLM_KV_CACHE_QUANT=q8_0`).
- **Heavy / Overnight Backend (`strata`)**:
  - `STRATA_TAG`: Defaults to `latest-cuda13` (NVIDIA RTX 20/30/40/50 on Windows WSL2 or Linux; Strata also publishes AMD ROCm and Intel Arc images for Linux hosts).
  - `STRATA_CONTEXT`: `56k` (`57,344` tokens, `int8` KV cache, `parallel=1`).
- **Workspace Storage (`WORKSPACE_SOURCE`)**:
  - Defaults to `./workspace` on the host for direct access to your project files (can also be set to `workspace-data` or another path like `C:/dev/workspace`).

---

## Useful Commands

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
