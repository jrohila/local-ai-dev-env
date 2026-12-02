# Local Agentic Coding Environment

A modular Docker Compose stack for local agentic coding featuring:
- **VS Code Web (`code-server`)** at [http://localhost:8080](http://localhost:8080) (passwordless, bound to `127.0.0.1`, workspace trust enabled by default, running internally on port `18080` so port `8080` inside the container is free for your apps)
- **Cline (`saoudrizwan.claude-dev`)** pre-installed and pre-configured (`openai` provider → `http://strata:8080/v1`, auto-approval, auto-condense, onboarding & promo banners dismissed)
- **Java 25 (Eclipse Temurin JDK 25)** + **Apache Maven 3.9.9** (with persistent `/home/coder/.m2` cache) + Java extensions (`redhat.java`, `vscjava.vscode-java-debug`), plus Node.js 22, Python 3, Git, and C/C++ build tools
- **Strata (`ghcr.io/niko1221/strata:latest-cuda13`)** serving **`Qwen3.6-35B-A3B` (`UD-Q4_K_XL`, 22.9 GB, 4-bit + MTP speculative decoding)** at **`56k` (`57,344`) context** (`int8` KV cache, `parallel=1`)
- **Global Cline Skills** pre-installed in `/home/coder/.cline/skills/`:
  - `code-server-web-preview` (previewing backends & frontends via `/proxy/<port>/` and `/absproxy/<port>/`)
  - `java-maven` (Java 25 + Maven non-interactive workflow)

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

3. **Watch the initial model download & load:**
   ```bash
   docker compose logs -f strata
   ```
   Models are stored in the permanent `strata-data` Docker volume (`/data`), so restarts and image rebuilds **will not** re-download them.

4. **Open VS Code Web:**
   Navigate to [http://localhost:8080](http://localhost:8080) and open **Cline** in the sidebar.

---

## Previewing Web Apps Built Inside the Container

`code-server` runs internally on port `18080`, leaving standard app ports (`8080`, `8081`, `3000`, `5173`) free inside `ide`:
- **Backend APIs / Spring Boot / static apps**: `http://localhost:8080/proxy/8080/`
- **SPAs (Vite/React/Next.js with `base: '/absproxy/<port>/'`)**: `http://localhost:8080/absproxy/5173/`

---

## Tuning & Switching Profiles in `.env`

- **Strata (Default, `COMPOSE_PROFILES=strata`)**:
  - `STRATA_TAG`: Defaults to `latest-cuda13` (NVIDIA RTX 20/30/40/50 on Windows WSL2 or Linux; Strata also publishes AMD ROCm and Intel Arc images for Linux hosts).
  - `STRATA_MODEL`: `UD-Q4_K_XL` (22.9 GB, 4-bit Unsloth Dynamic + MTP).
  - `STRATA_CONTEXT`: `56k` (fits comfortably inside 12 GB VRAM alongside `UD-Q4_K_XL`; `64k` exceeds 12 GB VRAM by ~0.12 GiB).
- **LM Studio Fallback (`COMPOSE_PROFILES=lmstudio`)**:
  - Switch `COMPOSE_PROFILES=lmstudio`, `LLM_PROVIDER=lmstudio`, `LLM_BASE_URL=http://lmstudio:1234`, and `LLM_MODEL_ID=qwen3-coder-30b-a3b-instruct` in `.env` if you want to run the `lmstudio` profile instead.
- **Workspace Storage (`WORKSPACE_SOURCE`)**:
  - Defaults to the `workspace-data` Docker volume; can be set to a host path outside `Documents` (e.g. `C:/dev/workspace`).

---

## Useful Commands

```bash
# Check Strata API health & loaded model
docker compose exec ide curl -fsS -H "Authorization: Bearer strata-local-dev" http://strata:8080/v1/models

# Check GPU memory usage inside Strata
docker compose exec strata nvidia-smi

# Check Java 25, Maven, and installed VS Code extensions
docker compose exec ide java -version
docker compose exec ide mvn -version
docker compose exec ide code-server --list-extensions

# Stop containers (keeps models, workspace, Cline state, and .m2 cache)
docker compose down

# Full wipe including all persistent volumes
docker compose down -v
```
