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

# Seed any missing opinionated global Cline skills
SKILLS_DIR="/home/coder/.cline/skills"
mkdir -p "${SKILLS_DIR}"
if [ -d /etc/skel-ide/skills ]; then
  for skill_dir in /etc/skel-ide/skills/*; do
    [ -d "${skill_dir}" ] || continue
    skill_name=$(basename "${skill_dir}")
    if [ ! -d "${SKILLS_DIR}/${skill_name}" ]; then
      cp -r "${skill_dir}" "${SKILLS_DIR}/${skill_name}"
      echo "[ide] Installed global Cline skill: ${skill_name}"
    fi
  done
fi

python3 /usr/local/bin/seed_cline.py

exec code-server --bind-addr 0.0.0.0:18080 --auth none --skip-auth-preflight /home/coder/workspace
