# Architecture & Decision Log

This document records the architecture, configuration, and key engineering decisions for `local-ai-dev-env`.

---

## System Overview

```mermaid
flowchart LR
    Browser["Browser on Windows Host\nhttp://localhost:8080\n(No Password)"] --> IDE["ide container (local-ai-ide)\ncode-server (:18080 internal) + Cline v4.1.28\nJava 25, Maven 3.9.9, Node 22, Python 3"]
    IDE -->|"OpenAI-compatible API\nhttp://strata:8080/v1"| STRATA["strata container (local-ai-strata)\nNiko1221/Strata (cuda13)\nQwen3.6-35B-A3B (UD-Q4_K_XL)\n56K Context, int8 KV, MTP"]
    STRATA --> GPU["NVIDIA RTX 5070 (12 GB VRAM)\nHot Experts + KV Cache + Attention"]
    STRATA --> RAM["Host / WSL2 RAM (~47 GiB)\nRemaining MoE Experts"]
    IDE --- WS[("workspace-data\n/home/coder/workspace")]
    IDE --- ClineVol[("cline-data\n/home/coder/.cline")]
    IDE --- M2Vol[("maven-repo\n/home/coder/.m2")]
    STRATA --- StrataVol[("strata-data\n/data (Weights + MTP)")]
```

---

## Key Decisions

### 1. Modular Two-Service Docker Compose Stack with Profiles
- **Decision**: Separate `ide` (`code-server` + dev tools + Cline) from the inference backend on a private bridge network (`ai-dev-net`), with host ports bound strictly to `127.0.0.1` (`8080` for IDE, `1234` for LLM API).
- **Profiles**: `COMPOSE_PROFILES=strata` is the default; an optional `lmstudio` profile remains available in [docker-compose.yml](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/docker-compose.yml).
- **Rationale**: Rebuilding or upgrading the IDE, Java tools, or Cline skills never interrupts or re-downloads model weights, and loopback bindings keep passwordless `code-server` inaccessible from the LAN.

### 2. Strata Inference Engine (`ghcr.io/niko1221/strata:latest-cuda13`) + `Qwen3.6-35B-A3B`
- **Evolution**:
  - Initially used headless LM Studio (`llmster`) with `Qwen3-Coder-30B-A3B-Instruct`: `Q4_K_M` (18.63 GB) spilled into Windows Shared GPU Memory (`2.8 tok/s`); `Q3_K_L` + SDK `flash_attention` + `q8_0` KV cache reached `16.6–17.0 tok/s`; `UD-IQ2_XXS` (10.33 GB) reached `33.9 tok/s` at 2-bit precision.
  - Switched default backend to **Strata** (`Niko1221/Strata`) serving **`Qwen3.6-35B-A3B` (`UD-Q4_K_XL`, 22.9 GB, 4-bit Unsloth Dynamic + MTP speculative decoding)**.
- **Why `UD-Q4_K_XL` over `Qwen3.8-Flash-Next` (125B)**: `Qwen3.8-Flash-Next` requires ~70–110 GB for standard quants, whereas 4-bit `Qwen3.6-35B-A3B` (22.9 GB) fits completely inside the host's ~47 GiB Docker RAM + 12 GB RTX 5070 VRAM with zero SSD thrashing.
- **Context Sizing (`56k`)**: `64k` (`65536`) required `2.93 GiB` KV cache vs `2.81 GiB` free VRAM (`62464` max fit). Setting `STRATA_CONTEXT=56k` (`57344`), `PARALLEL=1`, `KV=int8`, `VISION=off`, and `DRAFTING=auto` fits cleanly (`11,616 / 12,227 MiB` VRAM).
- **Verified Performance**: **`40.5 tok/s`** decode speed with clean OpenAI `tool_calls` parsing (`id: "qwen3.6-35b-a3b-ud-q4_k_xl"`).
- **Platform Note**: On Windows Docker Desktop, GPU passthrough via WSL2 supports NVIDIA (`cuda13`); Strata also publishes AMD ROCm (`rocm-*`) and Intel Arc (`sycl`) images for Linux hosts.

### 3. Moving `code-server` to Internal Port `18080`
- **Problem**: `code-server` originally listened on internal port `8080`, causing Spring Boot / web apps (and AI agents killing stuck `8080` processes) to collide with or terminate `code-server`.
- **Decision**: Moved `code-server` to internal port **`18080`** ([ide/entrypoint.sh](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/entrypoint.sh), [ide/Dockerfile](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/Dockerfile)) while keeping host mapping `127.0.0.1:8080->18080` in [docker-compose.yml](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/docker-compose.yml). Infrastructure tools should use high ports (`18000+`) so standard app ports (`8080`, `3000`, `5173`) remain free.

### 4. Passwordless IDE, Workspace Trust, and Windows Volume Handling
- **Decision**: Run `code-server` with `--auth none` on `127.0.0.1:8080` and disable workspace trust prompts (`"security.workspace.trust.enabled": false` in [ide/settings.json](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/settings.json)).
- **Windows Bind-Mount Workaround**: Docker Desktop on Windows returned `Access is denied` when bind-mounting `./workspace` inside `C:\Users\...\Documents`. `WORKSPACE_SOURCE` defaults to the persistent `workspace-data` named volume (configurable in `.env` to a non-`Documents` host path if desired).

### 5. Java 25 & Maven Toolchain
- **Decision**: Pre-install **Eclipse Temurin JDK 25** (`25.0.5.1`), **Apache Maven 3.9.9**, `redhat.java`, and `vscjava.vscode-java-debug` in [ide/Dockerfile](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/Dockerfile), alongside Node.js 22 LTS, Python 3, Git, and C/C++ build tools.
- **Persistence**: Persist `/home/coder/.m2` via the `maven-repo` Docker volume so Maven dependencies survive container rebuilds.

### 6. Automated Cline & Built-in Copilot Chat Pre-Configuration
- **Cline (`globalState.json` & `secrets.json`)**: Cline `v4.1.28` stores its state in `/home/coder/.cline/data/globalState.json` and API keys in `/home/coder/.cline/data/secrets.json` (not VS Code's `state.vscdb`). [ide/seed_cline.py](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/seed_cline.py) idempotently syncs these files (persisted via `cline-data` volume) from `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL_ID`, and configures:
  - `welcomeViewCompleted: true`, `isNewUser: false` (skips onboarding)
  - `dismissedBanners` containing `cline-pass-home-promo-v2` (hides ClinePass promo)
  - `autoApprovalSettings` (all read/edit/command/browser/MCP actions enabled) + `yoloModeToggled: true`
  - `useAutoCondense: true` (auto-compacts long conversations)
- **Built-in Copilot Chat (`chatLanguageModels.json`)**: `code-server` `4.146.0` (VS Code `1.146.0`) bundles `copilot-chat@0.74.0` as a built-in extension (`/usr/lib/code-server/lib/vscode/extensions/copilot`), supporting BYOK (`customendpoint`) without GitHub sign-in for Chat, Edit, and Agent modes. [ide/seed_copilot.py](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/seed_copilot.py) idempotently upserts the managed `"Local AI (Strata)"` / `"Local AI (LM Studio)"` entry in `/home/coder/.local/share/code-server/User/chatLanguageModels.json` (persisted via `code-server-data`) while preserving any user-added models. Note that inline ghost-text completions still require a GitHub login, and `PARALLEL=1` serializes concurrent requests across Cline and Copilot Chat.

### 7. Web Service Preview via `code-server` Proxy & Opinionated Global Skills
- **Decision**: Use `code-server`'s built-in `/proxy/<port>/` and `/absproxy/<port>/` routes instead of mapping extra host ports or running a virtual desktop:
  - Added `--skip-auth-preflight` to `code-server` and `VSCODE_PROXY_URI=http://localhost:8080/proxy/{{port}}`.
  - Baked opinionated global Cline skills into [ide/skills/](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/skills/) (synced non-destructively to `/home/coder/.cline/skills/` on boot; auto-activated or invoked via `/<skill-name>`):
    - `code-server-web-preview`: Port `18080` reserved for `code-server`; use `/proxy/8080/` for backends/relative static apps and `base: '/absproxy/<port>/'` for SPAs.
    - `java-maven`: Java 25 `<maven.compiler.release>25</maven.compiler.release>`, `mvn -B`, `./mvnw` preference, and `http://localhost:8080/proxy/8080/`.
    - `planning-with-files`: Compact single-file `.planning/task_plan.md` workflow (`<80` lines, 2-Action Rule, 3-Strike Error Protocol, auto-condense recovery) tuned for `32k`–`56k` context windows and `Qwen3.6-35B-A3B`.
    - On-demand slash skills: `grill-me`, `spec-plan`, `debug`, `review`, `handoff`, `retro`.
  - Baked a minimal global Cline rule ([ide/rules/planning.md](file:///c:/Users/Jukka/Documents/GitHub/local-ai-dev-env/ide/rules/planning.md), synced to `/home/coder/.cline/rules/` on boot) to reliably trigger `planning-with-files` on 3+ step tasks and resume `.planning/task_plan.md` if present.
