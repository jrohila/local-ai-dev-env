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

# Seed any missing opinionated global Cline & Copilot skills
SKILLS_DIR="/home/coder/.cline/skills"
COPILOT_SKILLS_DIR="/home/coder/.copilot/skills"
mkdir -p "${SKILLS_DIR}" "${COPILOT_SKILLS_DIR}"
if [ -d /etc/skel-ide/skills ]; then
  for skill_dir in /etc/skel-ide/skills/*; do
    [ -d "${skill_dir}" ] || continue
    skill_name=$(basename "${skill_dir}")
    if [ ! -d "${SKILLS_DIR}/${skill_name}" ]; then
      cp -r "${skill_dir}" "${SKILLS_DIR}/${skill_name}"
      echo "[ide] Installed global Cline skill: ${skill_name}"
    fi
    if [ ! -d "${COPILOT_SKILLS_DIR}/${skill_name}" ]; then
      cp -r "${skill_dir}" "${COPILOT_SKILLS_DIR}/${skill_name}"
      echo "[ide] Installed global Copilot skill: ${skill_name}"
    fi
  done
fi

# Seed global Copilot instructions
COPILOT_INST_DIR="/home/coder/.copilot/instructions"
mkdir -p "${COPILOT_INST_DIR}"
if [ -d /etc/skel-ide/copilot-instructions ]; then
  for inst_file in /etc/skel-ide/copilot-instructions/*.md; do
    [ -f "${inst_file}" ] || continue
    inst_name=$(basename "${inst_file}")
    if [ ! -f "${COPILOT_INST_DIR}/${inst_name}" ]; then
      cp "${inst_file}" "${COPILOT_INST_DIR}/${inst_name}"
      echo "[ide] Installed global Copilot instruction: ${inst_name}"
    fi
  done
fi

# Seed any missing opinionated global Cline rules
RULES_DIR="/home/coder/.cline/rules"
mkdir -p "${RULES_DIR}"
if [ -d /etc/skel-ide/rules ]; then
  for rule_file in /etc/skel-ide/rules/*.md; do
    [ -f "${rule_file}" ] || continue
    rule_name=$(basename "${rule_file}")
    if [ ! -f "${RULES_DIR}/${rule_name}" ]; then
      cp "${rule_file}" "${RULES_DIR}/${rule_name}"
      echo "[ide] Installed global Cline rule: ${rule_name}"
    fi
  done
fi

python3 /usr/local/bin/seed_cline.py
python3 /usr/local/bin/seed_copilot.py
python3 /usr/local/bin/copilot_auth_proxy.py &
python3 /usr/local/bin/wait_for_ready.py

exec code-server --bind-addr 0.0.0.0:18080 --auth none --skip-auth-preflight /home/coder/workspace
