#!/usr/bin/env bash
set -euo pipefail

export PATH="/root/.lmstudio/bin:${PATH}"

INIT_MARKER="/root/.lmstudio/models/.boot_initialized"
if [ "${IDLE_ON_FIRST_BOOT:-false}" = "true" ] && [ ! -f "${INIT_MARKER}" ]; then
  mkdir -p /root/.lmstudio/models
  touch "${INIT_MARKER}"
  echo "[lmstudio] First-boot standby complete; exiting so strata keeps the GPU until lmstudio is requested."
  exit 0
fi

cleanup() {
  echo "[lmstudio] Shutting down LM Studio daemon..."
  lms daemon down >/dev/null 2>&1 || true
  exit 0
}
trap cleanup SIGTERM SIGINT

echo "[lmstudio] Starting headless daemon (llmster)..."
lms daemon up

echo "[lmstudio] Starting OpenAI-compatible server on 0.0.0.0:1234..."
lms server start --bind 0.0.0.0 --port 1234

TARGET_QUANT=""
if [[ "${LLM_MODEL_SPEC}" == *"@"* ]]; then
  TARGET_QUANT="${LLM_MODEL_SPEC##*@}"
fi

HAS_MODEL=$(python3 - <<'PY'
import json, os, subprocess
spec = os.environ.get("LLM_MODEL_SPEC", "")
quant = spec.split("@")[-1].lower() if "@" in spec else ""
repo_part = spec.split("@")[0].rstrip("/").split("/")[-1].lower()
needle = repo_part.removesuffix("-gguf")
try:
    models = json.loads(subprocess.check_output(["lms", "ls", "--json"], text=True))
except Exception:
    models = []
found = False
for m in models if isinstance(models, list) else []:
    if m.get("type") == "embedding":
        continue
    blob = json.dumps(m).lower()
    if (not needle or needle in blob) and (not quant or quant in blob):
        found = True
        break
print("1" if found else "0")
PY
)

if [ "${HAS_MODEL}" = "0" ]; then
  if [ "${AUTO_DOWNLOAD:-true}" = "true" ]; then
    echo "[lmstudio] Target model (${LLM_MODEL_SPEC}) not found in permanent volume. Downloading..."
    lms get "${LLM_MODEL_SPEC}" --gguf --yes
  else
    echo "[lmstudio] AUTO_DOWNLOAD=false and target model not found. Waiting with server running."
  fi
else
  echo "[lmstudio] Found cached target model (${LLM_MODEL_SPEC}) in permanent volume. Skipping download."
fi

python3 /usr/local/bin/load_model.py

echo "[lmstudio] Ready. Streaming logs..."
lms log stream || tail -f /dev/null
