#!/usr/bin/env python3
"""Idempotently seed VS Code / code-server chatLanguageModels.json for built-in Copilot Chat."""

import json
import os
import pathlib

USER_DIR = pathlib.Path("/home/coder/.local/share/code-server/User")
CHAT_MODELS_PATH = USER_DIR / "chatLanguageModels.json"
SETTINGS_PATH = USER_DIR / "settings.json"
MCP_PATH = USER_DIR / "mcp.json"

LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "openai").strip().lower()
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://strata:8080/v1").strip()
LLM_API_KEY = os.environ.get("LLM_API_KEY", "strata-local-dev").strip() or "local-dev"
LLM_MODEL_ID = os.environ.get("LLM_MODEL_ID", "qwen3.6-35b-a3b-ud-q4_k_xl").strip()
DEFAULT_BACKEND = os.environ.get("DEFAULT_BACKEND", "lmstudio").strip().lower()
STRATA_MODEL_ID = os.environ.get(
    "STRATA_MODEL_ID",
    "qwen3.6-35b-a3b-ud-q4_k_xl",
).strip()
LMSTUDIO_MODEL_ID = os.environ.get(
    "LMSTUDIO_MODEL_ID",
    "qwen3.5-9b",
).strip()
ACTIVE_MODEL_ID = LMSTUDIO_MODEL_ID if (DEFAULT_BACKEND == "lmstudio" or LLM_PROVIDER == "lmstudio") else STRATA_MODEL_ID
COPILOT_PROXY_PORT = int(os.environ.get("COPILOT_PROXY_PORT", "18081"))
STRATA_CONTEXT = os.environ.get("STRATA_CONTEXT", "56k").strip()
LLM_CONTEXT_LENGTH = os.environ.get("LLM_CONTEXT_LENGTH", "65536").strip()

MANAGED_NAMES = {"Local AI", "Local AI (ai-proxy)", "Local AI (Strata)", "Local AI (LM Studio)"}
DEFAULT_CHAT_SETTINGS = {
    "chat.defaultToCopilotHarness": False,
    "chat.editor.preferCopilotHarness": False,
    "chat.agentHost.remoteByokNotification.disabled": True,
    "chat.utilityModel": f"customendpoint/{ACTIVE_MODEL_ID}",
    "chat.utilitySmallModel": f"customendpoint/{ACTIVE_MODEL_ID}",
    "github.copilot.chat.reasoningEffortOverride": "none",
    "chat.permissions.default": "autoApprove",
    "chat.tools.global.autoApprove": True,
    "chat.agent.maxRequests": 200,
}


def parse_context_tokens(raw: str, default: int = 57344) -> int:
    """Parse context window sizes like '56k', '65536', or '98304' into token counts."""
    val = raw.strip().lower()
    if not val:
        return default
    try:
        if val.endswith("k"):
            return int(float(val[:-1]) * 1024)
        return int(val)
    except ValueError:
        return default


def build_completions_url(base_url: str, provider: str) -> str:
    """Normalize base URL to an OpenAI-compatible /chat/completions endpoint."""
    url = base_url.rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    if provider == "lmstudio" and not url.endswith("/v1"):
        return f"{url}/v1/chat/completions"
    return f"{url}/chat/completions"


def load_models_list(path: pathlib.Path) -> list:
    if path.exists():
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(parsed, list):
                return parsed
        except Exception:
            pass
    return []


def _build_model(
    model_id: str,
    display_suffix: str,
    completions_url: str,
    context_window: int,
    display_name: str | None = None,
) -> dict:
    # Leave ~15% headroom so Copilot triggers compaction before hitting the backend's hard limit
    effective_window = max(8192, int(context_window * 0.85))
    max_output_tokens = min(8192, max(1024, effective_window // 4))
    label = display_name or model_id
    return {
        "id": model_id,
        "name": f"{label} ({display_suffix})",
        "url": completions_url,
        "toolCalling": True,
        "vision": False,
        "thinking": True,
        "supportsReasoningEffort": ["none", "low", "medium", "high"],
        "reasoningEffortFormat": "chat-completions",
        "contextWindow": effective_window,
        "maxOutputTokens": max_output_tokens,
    }


def main() -> None:
    USER_DIR.mkdir(parents=True, exist_ok=True)
    existing = load_models_list(CHAT_MODELS_PATH)

    strata_ctx = parse_context_tokens(STRATA_CONTEXT, default=57344)
    lmstudio_ctx = parse_context_tokens(LLM_CONTEXT_LENGTH, default=65536)

    # Route both models through the single unified ai-proxy provider
    completions_url = f"http://127.0.0.1:{COPILOT_PROXY_PORT}/v1/chat/completions"
    strata_display_name = (
        "qwen3.6-35b-a3b" if STRATA_MODEL_ID == "qwen3.6-35b-a3b-ud-q4_k_xl" else STRATA_MODEL_ID
    )
    strata_model = _build_model(
        STRATA_MODEL_ID,
        "Strata",
        completions_url,
        strata_ctx,
        display_name=strata_display_name,
    )
    lmstudio_model = _build_model(LMSTUDIO_MODEL_ID, "LM Studio", completions_url, lmstudio_ctx)

    models = (
        [lmstudio_model, strata_model]
        if (DEFAULT_BACKEND == "lmstudio" or LLM_PROVIDER == "lmstudio")
        else [strata_model, lmstudio_model]
    )

    managed_entry = {
        "name": "Local AI (ai-proxy)",
        "vendor": "customendpoint",
        "apiKey": LLM_API_KEY,
        "apiType": "chat-completions",
        "models": models,
    }

    preserved = [
        entry
        for entry in existing
        if not (isinstance(entry, dict) and entry.get("name") in MANAGED_NAMES)
    ]
    updated = [managed_entry, *preserved]

    if updated != existing:
        CHAT_MODELS_PATH.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
        print(
            f"[seed_copilot] Synced {CHAT_MODELS_PATH}: active={ACTIVE_MODEL_ID}, strata={STRATA_MODEL_ID} ({strata_ctx}), lmstudio={LMSTUDIO_MODEL_ID} ({lmstudio_ctx})",
            flush=True,
        )
    else:
        print("[seed_copilot] Existing chatLanguageModels.json already up to date.", flush=True)

    sync_settings()
    sync_mcp()


def sync_mcp() -> None:
    """Idempotently seed Playwright and Context7 MCP servers in mcp.json."""
    config = {"servers": {}}
    if MCP_PATH.exists():
        try:
            parsed = json.loads(MCP_PATH.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                config = parsed
        except Exception:
            pass

    servers = config.get("servers")
    if not isinstance(servers, dict):
        servers = {}
        config["servers"] = servers

    desired = {
        "playwright": {
            "type": "stdio",
            "command": "playwright-mcp",
            "args": ["--headless", "--no-sandbox"],
        },
        "context7": {
            "type": "stdio",
            "command": "context7-mcp",
        },
    }

    changed = False
    for name, entry in desired.items():
        if name not in servers or (
            name == "playwright"
            and (
                servers[name].get("command") == "mcp-server-playwright"
                or "--no-sandbox" not in (servers[name].get("args") or [])
            )
        ):
            servers[name] = entry
            changed = True

    if changed or not MCP_PATH.exists():
        MCP_PATH.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        print(f"[seed_copilot] Synced MCP servers in {MCP_PATH}", flush=True)
    else:
        print("[seed_copilot] Existing mcp.json already up to date.", flush=True)


def sync_settings() -> None:
    """Ensure Copilot Chat defaults to the Local harness and uses mainAgent for utility tasks."""
    settings = {}
    if SETTINGS_PATH.exists():
        try:
            parsed = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                settings = parsed
        except Exception:
            pass

    changed = False
    for key, value in DEFAULT_CHAT_SETTINGS.items():
        if settings.get(key) != value:
            settings[key] = value
            changed = True

    if changed:
        SETTINGS_PATH.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        print(f"[seed_copilot] Synced chat defaults in {SETTINGS_PATH}", flush=True)
    else:
        print("[seed_copilot] Existing settings.json chat defaults already up to date.", flush=True)


if __name__ == "__main__":
    main()
