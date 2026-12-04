#!/usr/bin/env python3
"""Minimal localhost HTTP proxy for Copilot Chat BYOK (reasoning defaults + auth)."""

import http.client
import http.server
import json
import os
import socketserver
import urllib.parse

LISTEN_HOST = "127.0.0.1"
LISTEN_PORT = int(os.environ.get("COPILOT_PROXY_PORT", "18081"))
UPSTREAM_BASE = os.environ.get("LLM_BASE_URL", "http://ai-proxy:8080/v1").strip().rstrip("/")
API_KEY = os.environ.get("LLM_API_KEY", "strata-local-dev").strip()

_parsed = urllib.parse.urlparse(UPSTREAM_BASE)
UPSTREAM_HOST = _parsed.hostname or "ai-proxy"
UPSTREAM_PORT = _parsed.port or (443 if _parsed.scheme == "https" else 80)
UPSTREAM_SCHEME = _parsed.scheme or "http"


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address) -> None:
        import sys
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


def _normalize_reasoning_payload(body: bytes | None, path: str) -> bytes | None:
    """Default reasoning_effort to 'none' unless the user picks low/medium/high."""
    if not body or not path.rstrip("/").endswith("/chat/completions"):
        return body
    try:
        payload = json.loads(body)
    except Exception:
        return body
    if not isinstance(payload, dict):
        return body

    changed = False
    if "reasoning_effort" not in payload and "chat_template_kwargs" not in payload:
        payload["reasoning_effort"] = "none"
        payload["chat_template_kwargs"] = {"enable_thinking": False}
        changed = True
    elif payload.get("reasoning_effort") == "none" and "chat_template_kwargs" not in payload:
        payload["chat_template_kwargs"] = {"enable_thinking": False}
        changed = True

    return json.dumps(payload).encode("utf-8") if changed else body


class AuthProxyHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        pass

    def _forward(self) -> None:
        length = int(self.headers.get("Content-Length", "0") or "0")
        body = self.rfile.read(length) if length > 0 else None
        if self.command == "POST":
            body = _normalize_reasoning_payload(body, self.path)

        headers = {
            k: v
            for k, v in self.headers.items()
            if k.lower() not in {"host", "connection", "content-length", "authorization"}
        }
        if API_KEY:
            headers["Authorization"] = f"Bearer {API_KEY}"
        if body is not None:
            headers["Content-Length"] = str(len(body))

        conn_cls = http.client.HTTPSConnection if UPSTREAM_SCHEME == "https" else http.client.HTTPConnection
        conn = conn_cls(UPSTREAM_HOST, UPSTREAM_PORT, timeout=600)
        try:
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
                err = str(exc).encode("utf-8", errors="replace")
                self.send_response(502)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(err)))
                self.end_headers()
                self.wfile.write(err)
            except (BrokenPipeError, ConnectionResetError):
                pass
        finally:
            conn.close()

    def do_GET(self) -> None:
        self._forward()

    def do_POST(self) -> None:
        self._forward()

    def do_OPTIONS(self) -> None:
        self._forward()


if __name__ == "__main__":
    server = ThreadedHTTPServer((LISTEN_HOST, LISTEN_PORT), AuthProxyHandler)
    print(f"[copilot_auth_proxy] Listening on http://{LISTEN_HOST}:{LISTEN_PORT} -> {UPSTREAM_BASE}", flush=True)
    server.serve_forever()
