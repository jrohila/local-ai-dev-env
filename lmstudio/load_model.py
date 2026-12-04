#!/usr/bin/env python3
"""Load the target GGUF model into LM Studio with optimized GPU/KV-cache settings."""

import json
import os
import subprocess
import sys
import time
import requests


API_BASE = "http://127.0.0.1:1234"
MODEL_SPEC = os.environ.get(
    "LLM_MODEL_SPEC",
    "https://huggingface.co/unsloth/Qwen3.5-9B-GGUF@q4_k_m",
)
MODEL_ID = os.environ.get("LLM_MODEL_ID", "qwen3.5-9b")
CONTEXT_LENGTH = int(os.environ.get("LLM_CONTEXT_LENGTH", "65536"))
PARALLEL_SLOTS = int(os.environ.get("LLM_PARALLEL", "1"))
GPU_OFFLOAD = os.environ.get("LLM_GPU_OFFLOAD", "1.0")
GPU_STRICT_VRAM_CAP = os.environ.get("LLM_GPU_STRICT_VRAM_CAP", "true").lower() == "true"
FLASH_ATTENTION = os.environ.get("LLM_FLASH_ATTENTION", "true").lower() == "true"
KV_CACHE_QUANT = os.environ.get("LLM_KV_CACHE_QUANT", "q8_0")
EVAL_BATCH_SIZE = int(os.environ.get("LLM_EVAL_BATCH_SIZE", "1024"))


def wait_for_server(timeout_sec: int = 60) -> None:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            resp = requests.get(f"{API_BASE}/v1/models", timeout=2)
            if resp.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    raise RuntimeError("LM Studio API server did not become ready in time.")


def is_model_loaded() -> bool:
    """Check `lms ps --json` to see if MODEL_ID is actually loaded in memory."""
    try:
        out = subprocess.check_output(["lms", "ps", "--json"], text=True)
        loaded = json.loads(out)
        if isinstance(loaded, list):
            return any(
                (m.get("identifier") == MODEL_ID or m.get("modelKey") == MODEL_ID)
                for m in loaded
            )
    except Exception as exc:
        print(f"[load_model] Warning: could not parse `lms ps --json`: {exc}", flush=True)
    return False


def get_installed_model_key() -> str:
    """Resolve the downloaded model key matching MODEL_SPEC's name and quantization."""
    target_quant = MODEL_SPEC.split("@")[-1].lower() if "@" in MODEL_SPEC else ""
    repo_part = MODEL_SPEC.split("@")[0].rstrip("/").split("/")[-1].lower()
    needle = repo_part.removesuffix("-gguf") or MODEL_ID.lower()
    try:
        out = subprocess.check_output(["lms", "ls", "--json"], text=True)
        models = json.loads(out)
        if isinstance(models, list):
            candidates = [
                m for m in models
                if m.get("type") != "embedding" and needle in json.dumps(m).lower()
            ]
            if target_quant:
                for m in candidates:
                    if target_quant in json.dumps(m).lower():
                        return m.get("modelKey") or m.get("path") or m.get("id") or MODEL_ID
            if candidates:
                m = candidates[0]
                return m.get("modelKey") or m.get("path") or m.get("id") or MODEL_ID
    except Exception as exc:
        print(f"[load_model] Warning: could not parse `lms ls --json`: {exc}", flush=True)
    return MODEL_ID


def load_via_sdk(model_key: str) -> bool:
    """Load model via lmstudio Python SDK to apply Flash Attention, KV quant, and eval_batch_size."""
    try:
        import lmstudio as lms
        from lmstudio._sdk_models import GpuSetting

        gpu_ratio = GPU_OFFLOAD if GPU_OFFLOAD in ("max", "off") else float(GPU_OFFLOAD)
        cfg_kwargs = {
            "context_length": CONTEXT_LENGTH,
            "flash_attention": FLASH_ATTENTION,
            "offload_kv_cache_to_gpu": True,
            "eval_batch_size": EVAL_BATCH_SIZE,
            "keep_model_in_memory": True,
            "gpu_strict_vram_cap": GPU_STRICT_VRAM_CAP,
            "gpu": GpuSetting(ratio=gpu_ratio),
        }
        if KV_CACHE_QUANT and KV_CACHE_QUANT.lower() != "f16":
            cfg_kwargs["llama_k_cache_quantization_type"] = KV_CACHE_QUANT.lower()
            cfg_kwargs["llama_v_cache_quantization_type"] = KV_CACHE_QUANT.lower()

        config = lms.LlmLoadModelConfig(**cfg_kwargs)
        print(f"[load_model] Loading '{model_key}' via SDK with config: {cfg_kwargs}", flush=True)
        client = lms.get_default_client()
        client.llm.load_new_instance(
            model_key,
            instance_identifier=MODEL_ID,
            ttl=None,
            config=config,
        )
        print(f"[load_model] SDK load succeeded for '{MODEL_ID}'.", flush=True)
        return True
    except Exception as exc:
        print(f"[load_model] SDK load failed ({exc}); falling back to `lms load` CLI.", flush=True)
        return False


def load_via_cli(model_key: str) -> None:
    cmd = [
        "lms",
        "load",
        model_key,
        "--identifier",
        MODEL_ID,
        "--context-length",
        str(CONTEXT_LENGTH),
        "--parallel",
        str(PARALLEL_SLOTS),
        "--gpu",
        GPU_OFFLOAD,
        "--yes",
    ]
    print(f"[load_model] Running CLI fallback: {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, check=True)


def main() -> int:
    wait_for_server()

    if is_model_loaded():
        print(f"[load_model] Model '{MODEL_ID}' is already loaded in memory.", flush=True)
        return 0

    model_key = get_installed_model_key()
    # Use `lms load --parallel <N>` so LM Studio does not default to parallel=4 (which splits context)
    load_via_cli(model_key)
    return 0


if __name__ == "__main__":
    sys.exit(main())
