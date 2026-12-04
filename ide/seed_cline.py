#!/usr/bin/env python3
"""Idempotently seed Cline's globalState.json and secrets.json with LLM provider settings."""

import json
import os
import pathlib
import time

DATA_DIR = pathlib.Path("/home/coder/.cline/data")
GLOBAL_STATE_PATH = DATA_DIR / "globalState.json"
SECRETS_PATH = DATA_DIR / "secrets.json"

LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "openai").strip().lower()
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://strata:8080/v1").strip()
LLM_API_KEY = os.environ.get("LLM_API_KEY", "strata-local-dev").strip()
LLM_MODEL_ID = os.environ.get("LLM_MODEL_ID", "qwen3.6-35b-a3b-ud-q4_k_xl").strip()


def load_json(path: pathlib.Path) -> dict:
    if path.exists():
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    return {}


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    existing = load_json(GLOBAL_STATE_PATH)
    changed = False

    # Always keep onboarding dismissed, ClinePass promo dismissed, auto-approval, and auto-condense on.
    dismissed = existing.get("dismissedBanners")
    if not isinstance(dismissed, list):
        dismissed = []
    if not any(isinstance(b, dict) and b.get("bannerId") == "cline-pass-home-promo-v2" for b in dismissed):
        dismissed.append({
            "bannerId": "cline-pass-home-promo-v2",
            "dismissedAt": int(time.time() * 1000),
        })
        existing["dismissedBanners"] = dismissed
        changed = True

    full_auto_approval = {
        "version": 1,
        "enabled": True,
        "enableNotifications": False,
        "actions": {
            "readFiles": True,
            "readFilesExternally": True,
            "editFiles": True,
            "editFilesExternally": True,
            "executeSafeCommands": True,
            "executeAllCommands": True,
            "useBrowser": True,
            "useMcp": True,
        },
    }
    if not isinstance(existing.get("autoApprovalSettings"), dict) or not existing["autoApprovalSettings"].get("enabled"):
        existing["autoApprovalSettings"] = full_auto_approval
        existing["yoloModeToggled"] = True
        changed = True

    if existing.get("useAutoCondense") is not True:
        existing["useAutoCondense"] = True
        changed = True

    base_flags = {
        "welcomeViewCompleted": True,
        "isNewUser": False,
        "__vscodeMigrationVersion": 3,
        "__openAiBaseUrlV1Migrated": True,
        "telemetrySetting": "disabled",
    }
    for k, v in base_flags.items():
        if existing.get(k) != v:
            existing[k] = v
            changed = True

    # Sync active provider configuration from environment
    if LLM_PROVIDER == "lmstudio":
        provider_fields = {
            "apiProvider": "lmstudio",
            "planModeApiProvider": "lmstudio",
            "actModeApiProvider": "lmstudio",
            "lmStudioBaseUrl": LLM_BASE_URL,
            "lmStudioModelId": LLM_MODEL_ID,
            "planModeLmStudioModelId": LLM_MODEL_ID,
            "actModeLmStudioModelId": LLM_MODEL_ID,
        }
    else:
        provider_fields = {
            "apiProvider": "openai",
            "planModeApiProvider": "openai",
            "actModeApiProvider": "openai",
            "openAiBaseUrl": LLM_BASE_URL,
            "openAiModelId": LLM_MODEL_ID,
            "planModeOpenAiModelId": LLM_MODEL_ID,
            "actModeOpenAiModelId": LLM_MODEL_ID,
        }
        secrets = load_json(SECRETS_PATH)
        if secrets.get("openAiApiKey") != LLM_API_KEY:
            secrets["openAiApiKey"] = LLM_API_KEY
            SECRETS_PATH.write_text(json.dumps(secrets, indent=2) + "\n", encoding="utf-8")
            print(f"[seed_cline] Updated openAiApiKey in {SECRETS_PATH}", flush=True)

    for k, v in provider_fields.items():
        if existing.get(k) != v:
            existing[k] = v
            changed = True

    if changed:
        GLOBAL_STATE_PATH.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
        print(
            f"[seed_cline] Synced {GLOBAL_STATE_PATH}: provider={LLM_PROVIDER}, url={LLM_BASE_URL}, model={LLM_MODEL_ID}",
            flush=True,
        )
    else:
        print("[seed_cline] Existing Cline globalState.json already up to date.", flush=True)


if __name__ == "__main__":
    main()
