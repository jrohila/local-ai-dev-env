#!/usr/bin/env python3
"""Idempotently seed Cline's globalState.json with LM Studio settings."""

import json
import os
import pathlib
import time

GLOBAL_STATE_PATH = pathlib.Path("/home/coder/.cline/data/globalState.json")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://lmstudio:1234")
LLM_MODEL_ID = os.environ.get("LLM_MODEL_ID", "qwen3-coder-30b-a3b-instruct")


def main() -> None:
    GLOBAL_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)

    existing = {}
    if GLOBAL_STATE_PATH.exists():
        try:
            parsed = json.loads(GLOBAL_STATE_PATH.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                existing = parsed
        except Exception:
            pass

    # Ensure ClinePass home promo banner is dismissed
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
    else:
        changed = False

    # Ensure full auto-approval is pre-configured for the isolated container environment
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

    # If the user has already configured a provider and completed onboarding, only save if banner changed.
    if existing.get("welcomeViewCompleted") is True and existing.get("lmStudioBaseUrl"):
        if not changed:
            print("[seed_cline] Existing Cline globalState.json already configured; preserving.", flush=True)
            return
        GLOBAL_STATE_PATH.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
        print("[seed_cline] Updated dismissedBanners in existing globalState.json.", flush=True)
        return

    defaults = {
        "welcomeViewCompleted": True,
        "isNewUser": False,
        "__vscodeMigrationVersion": 3,
        "__openAiBaseUrlV1Migrated": True,
        "apiProvider": "lmstudio",
        "lmStudioBaseUrl": LLM_BASE_URL,
        "lmStudioModelId": LLM_MODEL_ID,
        "planModeApiProvider": "lmstudio",
        "actModeApiProvider": "lmstudio",
        "planModeLmStudioModelId": LLM_MODEL_ID,
        "actModeLmStudioModelId": LLM_MODEL_ID,
    }

    for k, v in defaults.items():
        if k not in existing or existing[k] is None or k == "welcomeViewCompleted":
            existing[k] = v

    GLOBAL_STATE_PATH.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    print(
        f"[seed_cline] Seeded {GLOBAL_STATE_PATH}: {LLM_BASE_URL} ({LLM_MODEL_ID})",
        flush=True,
    )


if __name__ == "__main__":
    main()
