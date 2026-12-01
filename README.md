# Local Agentic Coding Environment

A modular Docker Compose stack for local agentic coding featuring:
- **VS Code Web (`code-server`)** at `http://localhost:8080` (passwordless, bound to `127.0.0.1`)
- **Cline** (`saoudrizwan.claude-dev`) pre-installed and pre-configured
- **Java 25 (Eclipse Temurin JDK 25)** + Maven + Java extensions (`redhat.java`, `vscjava.vscode-java-debug`), plus Python 3, Node.js 22, Git, and C/C++ build tools
- **Headless LM Studio (`llmster` / `lms`)** in a CUDA container serving **`Qwen3-Coder-30B-A3B-Instruct` (`Q4_K_M`)** with MoE CPU expert offloading (`--n-cpu-moe` / `numCpuExpertLayersRatio`)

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

3. **Watch the initial ~18.6 GB model download & load:**
   ```bash
   docker compose logs -f lmstudio
   ```
   The model is saved into the permanent `lmstudio-models` Docker volume (`/root/.lmstudio/models`), so subsequent restarts and rebuilds **will not** re-download it.

4. **Open VS Code Web:**
   Navigate to [http://localhost:8080](http://localhost:8080).

5. **Verify Cline settings:**
   Open the **Cline** sidebar in VS Code Web. It is pre-seeded for:
   - **API Provider**: `LM Studio`
   - **Base URL**: `http://lmstudio:1234`
   - **Model ID**: `qwen3-coder-30b-a3b-instruct`

---

## Tuning MoE Offloading (`--n-cpu-moe`)

`Qwen3-Coder-30B-A3B-Instruct` (`Q4_K_M`) is ~18.6 GB across 48 layers (30.5B total parameters, 3.3B active per token).
In `.env`:
- `LLM_GPU_OFFLOAD=max`: Keeps attention layers, KV cache, and remaining layers on your GPU.
- `LLM_N_CPU_MOE=36` (out of `LLM_TOTAL_LAYERS=48`): Offloads 75% (`0.75`) of MoE expert layers to host RAM so VRAM stays comfortably under 12 GB.
  - Increase `LLM_N_CPU_MOE` (up to `48`) if you hit VRAM OOM or want larger context (`LLM_CONTEXT_LENGTH=65536`).
  - Decrease `LLM_N_CPU_MOE` (e.g. `28` or `32`) if you have spare VRAM for faster token generation.

> **WSL2 RAM Note:** On Windows, Docker Desktop defaults WSL2's memory cap to 50% of host RAM (32 GB on a 64 GB system). If you increase `LLM_CONTEXT_LENGTH` to `65536`+, consider adding `memory=40GB` to `%USERPROFILE%\.wslconfig` and running `wsl --shutdown`.

---

## Useful Commands

```bash
# Check loaded models & API health
curl http://localhost:1234/v1/models

# Check GPU memory usage inside the LM Studio container
docker compose exec lmstudio nvidia-smi

# Check Java 25 and installed VS Code extensions
docker compose exec ide java -version
docker compose exec ide code-server --list-extensions

# Stop containers (keeps downloaded model and workspace)
docker compose down

# Full wipe including downloaded model volume
docker compose down -v
```
