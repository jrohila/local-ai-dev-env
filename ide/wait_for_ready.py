#!/usr/bin/env python3
"""Hold port 18080 with a live status page until ai-proxy + default backend are ready."""

import http.client
import http.server
import json
import os
import socketserver
import threading
import time
import urllib.parse

LISTEN_HOST = "0.0.0.0"
LISTEN_PORT = int(os.environ.get("IDE_INTERNAL_PORT", "18080"))
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "http://ai-proxy:8080/v1").strip()
POLL_INTERVAL_SEC = 3

_parsed = urllib.parse.urlparse(LLM_BASE_URL)
PROXY_HOST = _parsed.hostname or "ai-proxy"
PROXY_PORT = _parsed.port or (443 if _parsed.scheme == "https" else 80)

_state_lock = threading.Lock()
_latest_status: dict = {
    "ready": False,
    "message": "Connecting to ai-proxy...",
    "default_backend": "lmstudio",
    "backends": {},
}

HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <noscript><meta http-equiv="refresh" content="10"></noscript>
  <title>Local AI Dev Env — Starting Up</title>
  <style>
    :root { color-scheme: dark; }
    body {
      margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #0d1117; color: #e6edf3; display: grid; place-items: center; min-height: 100vh;
    }
    .card {
      width: min(520px, 90vw); background: #161b22; border: 1px solid #30363d;
      border-radius: 12px; padding: 28px; box-shadow: 0 12px 32px rgba(0,0,0,.45);
    }
    .header { display: flex; align-items: center; gap: 14px; margin-bottom: 14px; }
    .spinner {
      width: 22px; height: 22px; border: 3px solid #30363d; border-top-color: #58a6ff;
      border-radius: 50%; animation: spin 0.9s linear infinite; flex-shrink: 0;
    }
    @keyframes spin { to { transform: rotate(360deg); } }
    h1 { font-size: 18px; margin: 0; }
    .msg { color: #8b949e; font-size: 14px; margin: 0 0 18px; line-height: 1.45; }
    .rows { display: grid; gap: 8px; }
    .row {
      display: flex; justify-content: space-between; align-items: center;
      padding: 10px 12px; background: #0d1117; border: 1px solid #21262d; border-radius: 8px;
      font-size: 13px;
    }
    .badge { padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; }
    .ready { background: #1f6feb33; color: #58a6ff; }
    .ok { background: #23863633; color: #3fb950; }
    .wait { background: #d2992233; color: #d29922; }
    .standby { background: #30363d66; color: #8b949e; }
    .foot { margin-top: 16px; font-size: 12px; color: #6e7681; text-align: right; }
  </style>
</head>
<body>
  <div class="card">
    <div class="header">
      <div class="spinner"></div>
      <h1>Starting Local AI Dev Environment</h1>
    </div>
    <p class="msg" id="msg">Checking system status...</p>
    <div class="rows" id="rows"></div>
    <div class="foot" id="foot">Refreshing every 5s — VS Code will open automatically when ready.</div>
  </div>
  <script>
    function badge(text, cls) {
      return '<span class="badge ' + cls + '">' + text + '</span>';
    }
    async function poll() {
      try {
        const res = await fetch('/__ready_status', { cache: 'no-store' });
        if (!res.ok) throw new Error('reloading');
        const data = await res.json();
        document.getElementById('msg').textContent = data.message || 'Starting...';
        const rows = [];
        const b = data.backends || {};
        for (const name of Object.keys(b)) {
          const info = b[name];
          let label = 'Standby', cls = 'standby';
          if (info.ready) { label = 'Ready'; cls = 'ok'; }
          else if (info.running) { label = 'Loading / Downloading'; cls = 'wait'; }
          rows.push('<div class="row"><span><strong>' + name + '</strong> (' + (info.model || '') + ')</span>' + badge(label, cls) + '</div>');
        }
        document.getElementById('rows').innerHTML = rows.join('');
        if (data.ready) {
          document.getElementById('msg').textContent = 'System ready! Launching VS Code...';
          setTimeout(() => window.location.reload(), 1500);
          return;
        }
      } catch (e) {
        document.getElementById('msg').textContent = 'Handing off to VS Code...';
        setTimeout(() => window.location.reload(), 1500);
        return;
      }
      setTimeout(poll, 5000);
    }
    poll();
  </script>
</body>
</html>
"""


def fetch_health() -> dict:
    conn = http.client.HTTPConnection(PROXY_HOST, PROXY_PORT, timeout=3)
    try:
        conn.request("GET", "/health")
        resp = conn.getresponse()
        body = resp.read()
        if resp.status != 200:
            return {"ready": False, "message": f"ai-proxy returned HTTP {resp.status}...", "backends": {}}
        data = json.loads(body)
        default_name = data.get("default_backend", "lmstudio")
        backends = data.get("backends", {})
        default_info = backends.get(default_name, {})
        ready = bool(data.get("default_ready", False)) or any(
            bool(info.get("ready")) for info in backends.values() if isinstance(info, dict)
        )
        if ready:
            msg = f"{default_name} ({default_info.get('model', '')}) is ready."
        elif default_info.get("running"):
            msg = f"Loading {default_info.get('model', default_name)} into {default_name} (first run downloads model weights)..."
        else:
            msg = f"Waiting for {default_name} container to start..."
        return {
            "ready": ready,
            "message": msg,
            "default_backend": default_name,
            "backends": backends,
        }
    except Exception as exc:
        return {
            "ready": False,
            "message": f"Waiting for ai-proxy ({PROXY_HOST}:{PROXY_PORT}): {exc}",
            "backends": {},
        }
    finally:
        conn.close()


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class GateHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        pass

    def do_GET(self) -> None:
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        if path == "/__ready_status":
            with _state_lock:
                payload = json.dumps(_latest_status).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        body = HTML_PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    initial = fetch_health()
    if initial.get("ready"):
        print("[wait_for_ready] Backend already ready; launching code-server immediately.", flush=True)
        return

    with _state_lock:
        _latest_status.update(initial)

    server = ThreadedHTTPServer((LISTEN_HOST, LISTEN_PORT), GateHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"[wait_for_ready] Serving loading screen on {LISTEN_HOST}:{LISTEN_PORT} until default backend is ready...", flush=True)

    try:
        while True:
            time.sleep(POLL_INTERVAL_SEC)
            status = fetch_health()
            with _state_lock:
                _latest_status.update(status)
            if status.get("ready"):
                print("[wait_for_ready] Default backend is ready! Handing off port 18080 to code-server.", flush=True)
                time.sleep(0.5)
                break
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
