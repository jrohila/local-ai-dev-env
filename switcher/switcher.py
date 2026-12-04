#!/usr/bin/env python3
"""Unified OpenAI-compatible AI gateway that dynamically swaps Strata and LM Studio."""

import http.client
import http.server
import json
import os
import socket
import socketserver
import threading
import time
import urllib.parse

LISTEN_HOST = "0.0.0.0"
LISTEN_PORT = int(os.environ.get("PROXY_PORT", "8080"))
DOCKER_SOCK = os.environ.get("DOCKER_SOCK", "/var/run/docker.sock")
STRATA_API_KEY = os.environ.get("STRATA_API_KEY", "strata-local-dev").strip()
STRATA_MODEL_ID = os.environ.get("STRATA_MODEL_ID", "qwen3.6-35b-a3b-ud-q4_k_xl").strip()
LMSTUDIO_MODEL_ID = os.environ.get("LMSTUDIO_MODEL_ID", "qwen3.5-9b").strip()
DEFAULT_BACKEND = os.environ.get("DEFAULT_BACKEND", "lmstudio").strip().lower()
SWITCH_TIMEOUT_SEC = int(os.environ.get("SWITCH_TIMEOUT_SEC", "300"))

BACKENDS = {
    "strata": {
        "container": os.environ.get("STRATA_CONTAINER", "local-ai-strata"),
        "host": os.environ.get("STRATA_HOST", "strata"),
        "port": int(os.environ.get("STRATA_PORT", "8080")),
        "health_path": "/v1/models",
        "model_id": STRATA_MODEL_ID,
    },
    "lmstudio": {
        "container": os.environ.get("LMSTUDIO_CONTAINER", "local-ai-lmstudio"),
        "host": os.environ.get("LMSTUDIO_HOST", "lmstudio"),
        "port": int(os.environ.get("LMSTUDIO_PORT", "1234")),
        "health_path": "/api/v0/models",
        "model_id": LMSTUDIO_MODEL_ID,
    },
}

_SWAP_LOCK = threading.Lock()
_active_backend: str | None = None


class UnixHTTPConnection(http.client.HTTPConnection):
    """HTTP/1.1 connection over a Unix domain socket."""

    def __init__(self, socket_path: str, timeout: float = 60.0) -> None:
        super().__init__("localhost", timeout=timeout)
        self.socket_path = socket_path

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect(self.socket_path)
        self.sock = sock


def _docker_request(method: str, path: str, timeout: float = 60.0) -> tuple[int, bytes]:
    conn = UnixHTTPConnection(DOCKER_SOCK, timeout=timeout)
    try:
        conn.request(method, path, headers={"Host": "docker"})
        resp = conn.getresponse()
        return resp.status, resp.read()
    finally:
        conn.close()


def _container_running(name: str) -> tuple[bool, bool]:
    """Return (exists, running) for a Docker container."""
    status, body = _docker_request("GET", f"/containers/{name}/json")
    if status == 404:
        return False, False
    if status != 200:
        raise RuntimeError(f"Docker inspect {name} failed ({status}): {body.decode('utf-8', 'replace')}")
    info = json.loads(body)
    return True, bool(info.get("State", {}).get("Running", False))


def _is_backend_ready(target: str) -> bool:
    cfg = BACKENDS[target]
    headers = {}
    if target == "strata" and STRATA_API_KEY:
        headers["Authorization"] = f"Bearer {STRATA_API_KEY}"

    conn = http.client.HTTPConnection(cfg["host"], cfg["port"], timeout=2)
    try:
        conn.request("GET", cfg["health_path"], headers=headers)
        resp = conn.getresponse()
        body = resp.read()
        if resp.status != 200:
            return False
        if target == "lmstudio":
            data = json.loads(body)
            models = data.get("data", [])
            return any(
                m.get("type") != "embeddings"
                and (
                    m.get("state") == "loaded"
                    or (m.get("state") != "not-loaded" and bool(m.get("loaded_context_length")))
                )
                for m in models
                if isinstance(m, dict)
            )
        return True
    except Exception:
        return False
    finally:
        conn.close()


def activate_backend(target: str) -> tuple[int, dict]:
    """Ensure `target` is the sole running backend and is ready to serve."""
    global _active_backend
    if target not in BACKENDS:
        return 400, {"error": f"Unknown backend '{target}'"}

    other = "lmstudio" if target == "strata" else "strata"
    target_cfg = BACKENDS[target]
    other_cfg = BACKENDS[other]

    with _SWAP_LOCK:
        if _active_backend == target and _is_backend_ready(target):
            return 200, {"status": "already_active", "backend": target}

        target_exists, target_running = _container_running(target_cfg["container"])
        if not target_exists:
            return 409, {"error": f"Container '{target_cfg['container']}' does not exist."}

        other_exists, other_running = _container_running(other_cfg["container"])
        if target_running and not other_running and _is_backend_ready(target):
            _active_backend = target
            return 200, {"status": "already_active", "backend": target}

        if other_exists and other_running:
            print(f"[ai-proxy] Stopping '{other_cfg['container']}' to free VRAM...", flush=True)
            status, body = _docker_request("POST", f"/containers/{other_cfg['container']}/stop?t=30", timeout=45)
            if status not in (204, 304):
                return 502, {"error": f"Failed to stop {other_cfg['container']} ({status}): {body.decode('utf-8', 'replace')}"}

        if not target_running:
            print(f"[ai-proxy] Starting '{target_cfg['container']}'...", flush=True)
            status, body = _docker_request("POST", f"/containers/{target_cfg['container']}/start", timeout=30)
            if status not in (204, 304):
                return 502, {"error": f"Failed to start {target_cfg['container']} ({status}): {body.decode('utf-8', 'replace')}"}

        deadline = time.time() + SWITCH_TIMEOUT_SEC
        while time.time() < deadline:
            if _is_backend_ready(target):
                _active_backend = target
                print(f"[ai-proxy] Backend '{target}' is ready.", flush=True)
                return 200, {"status": "activated", "backend": target}
            time.sleep(2)

        return 504, {"error": f"Timed out waiting {SWITCH_TIMEOUT_SEC}s for '{target}' to become ready."}


def _resolve_target_from_body(body: bytes | None) -> str:
    """Inspect the JSON 'model' field to determine which backend should serve the request."""
    if body:
        try:
            payload = json.loads(body)
            model = str(payload.get("model", "")).strip().lower()
            if model:
                if model == LMSTUDIO_MODEL_ID.lower() or "lmstudio" in model or "qwen3.5" in model:
                    return "lmstudio"
                if model == STRATA_MODEL_ID.lower() or "strata" in model or "qwen3.6" in model:
                    return "strata"
        except Exception:
            pass
    if _active_backend in BACKENDS:
        return _active_backend
    for candidate in (DEFAULT_BACKEND, "lmstudio", "strata"):
        if candidate in BACKENDS and _is_backend_ready(candidate):
            return candidate
    return DEFAULT_BACKEND if DEFAULT_BACKEND in BACKENDS else "lmstudio"


def get_health_status() -> dict:
    """Return live status of both backends for the IDE loading gate."""
    backends_status = {}
    for name, cfg in BACKENDS.items():
        try:
            exists, running = _container_running(cfg["container"])
        except Exception:
            exists, running = False, False
        ready = _is_backend_ready(name) if running else False
        backends_status[name] = {
            "exists": exists,
            "running": running,
            "ready": ready,
            "model": cfg["model_id"],
        }
    default_name = DEFAULT_BACKEND if DEFAULT_BACKEND in BACKENDS else "lmstudio"
    return {
        "status": "ok",
        "default_backend": default_name,
        "active_backend": _active_backend,
        "default_ready": backends_status[default_name]["ready"],
        "backends": backends_status,
    }


def _reconcile_startup_backends() -> None:
    """Ensure only the default backend holds the GPU if both containers booted together."""
    global _active_backend
    default_name = DEFAULT_BACKEND if DEFAULT_BACKEND in BACKENDS else "lmstudio"
    other_name = "strata" if default_name == "lmstudio" else "lmstudio"
    try:
        _, def_running = _container_running(BACKENDS[default_name]["container"])
        other_exists, other_running = _container_running(BACKENDS[other_name]["container"])
        if def_running and other_exists and other_running:
            print(f"[ai-proxy] Startup reconcile: stopping non-default '{BACKENDS[other_name]['container']}'...", flush=True)
            _docker_request("POST", f"/containers/{BACKENDS[other_name]['container']}/stop?t=30", timeout=45)
        if def_running and _is_backend_ready(default_name):
            _active_backend = default_name
    except Exception as exc:
        print(f"[ai-proxy] Startup reconcile warning: {exc}", flush=True)


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address) -> None:
        import sys
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


class AIProxyHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        pass

    def _send_json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _forward_to_backend(self, target: str, body: bytes | None) -> None:
        global _active_backend
        status, err_payload = activate_backend(target)
        if status != 200:
            self._send_json(status, err_payload)
            return

        cfg = BACKENDS[target]
        headers = {
            k: v
            for k, v in self.headers.items()
            if k.lower() not in {"host", "connection", "content-length", "authorization"}
        }
        if target == "strata" and STRATA_API_KEY:
            headers["Authorization"] = f"Bearer {STRATA_API_KEY}"
        if body is not None:
            headers["Content-Length"] = str(len(body))

        conn = http.client.HTTPConnection(cfg["host"], cfg["port"], timeout=600)
        try:
            try:
                conn.request(self.command, self.path, body=body, headers=headers)
                resp = conn.getresponse()
            except OSError:
                conn.close()
                with _SWAP_LOCK:
                    _active_backend = None
                status, err_payload = activate_backend(target)
                if status != 200:
                    self._send_json(status, err_payload)
                    return
                conn = http.client.HTTPConnection(cfg["host"], cfg["port"], timeout=600)
                conn.request(self.command, self.path, body=body, headers=headers)
                resp = conn.getresponse()

            self.send_response(resp.status, resp.reason)
            is_chunked = False
            for k, v in resp.getheaders():
                kl = k.lower()
                if kl in {"transfer-encoding", "connection"}:
                    if kl == "transfer-encoding" and "chunked" in v.lower():
                        is_chunked = True
                    continue
                self.send_header(k, v)

            if is_chunked:
                self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()

            while True:
                chunk = resp.read1(4096)
                if not chunk:
                    break
                if is_chunked:
                    self.wfile.write(f"{len(chunk):x}\r\n".encode("ascii") + chunk + b"\r\n")
                else:
                    self.wfile.write(chunk)
                self.wfile.flush()

            if is_chunked:
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            try:
                self._send_json(502, {"error": f"Upstream '{target}' error: {exc}"})
            except (BrokenPipeError, ConnectionResetError):
                pass
        finally:
            conn.close()

    def do_GET(self) -> None:
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        if path == "/health":
            self._send_json(200, get_health_status())
            return
        if path == "/v1/models":
            self._send_json(
                200,
                {
                    "object": "list",
                    "data": [
                        {"id": STRATA_MODEL_ID, "object": "model", "owned_by": "strata"},
                        {"id": LMSTUDIO_MODEL_ID, "object": "model", "owned_by": "lmstudio"},
                    ],
                },
            )
            return
        target = _active_backend if _active_backend in BACKENDS else "strata"
        self._forward_to_backend(target, None)

    def do_POST(self) -> None:
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        if path.startswith("/activate/"):
            target = path.split("/", 2)[2]
            try:
                status, payload = activate_backend(target)
                self._send_json(status, payload)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(length) if length > 0 else None
        target = _resolve_target_from_body(body)
        self._forward_to_backend(target, body)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.end_headers()


if __name__ == "__main__":
    _reconcile_startup_backends()
    server = ThreadedHTTPServer((LISTEN_HOST, LISTEN_PORT), AIProxyHandler)
    print(
        f"[ai-proxy] Listening on http://{LISTEN_HOST}:{LISTEN_PORT} "
        f"(default={DEFAULT_BACKEND}, strata={STRATA_MODEL_ID}, lmstudio={LMSTUDIO_MODEL_ID})",
        flush=True,
    )
    server.serve_forever()
