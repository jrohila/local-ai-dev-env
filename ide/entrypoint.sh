#!/usr/bin/env bash
set -euo pipefail

USER_DIR="/home/coder/.local/share/code-server/User"
mkdir -p "${USER_DIR}"

if [ ! -f "${USER_DIR}/settings.json" ]; then
  cp /etc/skel-ide/settings.json "${USER_DIR}/settings.json"
  echo "[ide] Initialized default VS Code settings.json"
fi

# Ensure Cline extension is present even if volume predated the image build
if ! code-server --list-extensions | grep -qi "^saoudrizwan\.claude-dev$"; then
  echo "[ide] Installing Cline extension..."
  code-server --install-extension saoudrizwan.claude-dev
fi

python3 /usr/local/bin/seed_cline.py

exec code-server --bind-addr 0.0.0.0:8080 --auth none /home/coder/workspace
