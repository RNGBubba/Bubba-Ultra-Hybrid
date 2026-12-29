#!/usr/bin/env python3
"""Local bridge between llama-swap and one chat-completions compatible endpoint (pass 138).

When an app model id is swapped to an endpoint, the generated llama-swap config
gives that model id a small `cmd` that starts this script on 127.0.0.1:${PORT}.
llama-swap proxies requests for the swapped id to this bridge. The bridge answers
GET /health with 200 and forwards every other request to the saved endpoint base
URL, adding `Authorization: Bearer <key>` from the BUBBA_ENDPOINT_KEY environment
variable when it is set.

The key is read from the process environment only. It is never written to disk,
never logged and never sent back in an error message. Standard library only.
"""
import argparse
import http.client
import http.server
import json
import os
import ssl
import sys
from urllib.parse import urlsplit

CONNECT_TIMEOUT = 15.0
READ_TIMEOUT = 3600.0
CHUNK = 8192
HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailer", "transfer-encoding", "upgrade", "host", "content-length",
}


def upstream_target(base_url, path):
    """Return (urlsplit(base), upstream path+query) for one incoming request path."""
    base = str(base_url or "").rstrip("/")
    if not base:
        raise ValueError("endpoint base URL is empty")
    u = urlsplit(base)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("endpoint base URL must start with http:// or https://")
    if not path.startswith("/"):
        path = "/" + path
    base_path = u.path.rstrip("/")
    if base_path.lower().endswith("/v1") and (path == "/v1" or path.startswith("/v1/")
                                              or path.startswith("/v1?")):
        full_path = base_path[:-3] + path
    else:
        full_path = base_path + path
    return u, full_path


class BridgeHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "BubbaEndpointBridge/1.0"
    timeout = 30
    MAX_BODY_BYTES = 8 * 1024 * 1024
    base_url = ""
    upstream_key = ""

    def log_message(self, *args):
        return

    def _send_json(self, code, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(raw)
            self.wfile.flush()
        except Exception:
            pass
        self.close_connection = True

    def _read_body(self):
        te = str(self.headers.get("Transfer-Encoding") or "").lower().strip()
        if "chunked" in te:
            chunks = []
            total = 0
            while True:
                line = self.rfile.readline(65536)
                if not line:
                    break
                try:
                    size = int(line.split(b";", 1)[0].strip() or b"0", 16)
                except ValueError:
                    raise ValueError("invalid chunked request body")
                if size < 0:
                    raise ValueError("invalid chunked request body")
                if size == 0:
                    while True:
                        trailer = self.rfile.readline(65536)
                        if trailer in (b"\r\n", b"\n", b""):
                            break
                    break
                total += size
                if total > self.MAX_BODY_BYTES:
                    raise ValueError("request body is too large")
                chunk = self.rfile.read(size)
                if len(chunk) != size:
                    raise ValueError("request body ended early")
                chunks.append(chunk)
                self.rfile.read(2)
            return b"".join(chunks)
        if te:
            raise ValueError("unsupported Transfer-Encoding")
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("invalid Content-Length")
        if n < 0:
            raise ValueError("invalid Content-Length")
        if n > self.MAX_BODY_BYTES:
            raise ValueError("request body is too large")
        return self.rfile.read(n) if n > 0 else b""

    def _proxy(self, method):
        if method == "GET" and self.path.split("?", 1)[0] == "/health":
            self._send_json(200, {"ok": True, "service": "bubba-endpoint-bridge"})
            return
        try:
            u, full_path = upstream_target(type(self).base_url, self.path)
        except Exception as e:
            self._send_json(502, {"error": {"message": str(e), "type": "upstream_unreachable"}})
            return
        try:
            body = self._read_body() if method in ("POST", "PUT", "PATCH", "DELETE") else b""
        except ValueError as e:
            self._send_json(413, {"error": {"message": str(e), "type": "invalid_request_error"}})
            return
        headers = {}
        for k, v in self.headers.items():
            if k.lower() in HOP_HEADERS:
                continue
            headers[k] = v
        headers["Host"] = u.netloc
        if type(self).upstream_key:
            headers["Authorization"] = "Bearer " + type(self).upstream_key
            headers["x-api-key"] = type(self).upstream_key
        if body or method in ("POST", "PUT", "PATCH"):
            headers["Content-Length"] = str(len(body))
        port = u.port or (443 if u.scheme == "https" else 80)
        conn = None
        try:
            if u.scheme == "https":
                conn = http.client.HTTPSConnection(u.hostname, port, timeout=CONNECT_TIMEOUT,
                                                   context=ssl.create_default_context())
            else:
                conn = http.client.HTTPConnection(u.hostname, port, timeout=CONNECT_TIMEOUT)
            conn.connect()
            if conn.sock is not None:
                conn.sock.settimeout(READ_TIMEOUT)
            conn.request(method, full_path, body=body if body else None, headers=headers)
            resp = conn.getresponse()
        except Exception as e:
            try:
                if conn is not None:
                    conn.close()
            except Exception:
                pass
            reason = f"{type(e).__name__}: {e}"
            msg = (f"The endpoint at {type(self).base_url} did not answer ({reason}). "
                   "Check that the endpoint server is running and that its base URL is right.")
            self._send_json(502, {"error": {"message": msg, "type": "upstream_unreachable"}})
            return
        try:
            self.send_response(resp.status, resp.reason)
            length = resp.getheader("Content-Length")
            for k, v in resp.getheaders():
                if k.lower() in HOP_HEADERS:
                    continue
                self.send_header(k, v)
            if length is not None and not getattr(resp, "chunked", False):
                self.send_header("Content-Length", length)
            else:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            reader = getattr(resp, "read1", resp.read)
            while True:
                chunk = reader(CHUNK)
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                    self.wfile.flush()
                except Exception:
                    break
        except Exception:
            self.close_connection = True
        finally:
            try:
                resp.close()
            except Exception:
                pass
            try:
                conn.close()
            except Exception:
                pass

    def do_GET(self):
        self._proxy("GET")

    def do_POST(self):
        self._proxy("POST")

    def do_PUT(self):
        self._proxy("PUT")

    def do_PATCH(self):
        self._proxy("PATCH")

    def do_DELETE(self):
        self._proxy("DELETE")

    def do_OPTIONS(self):
        self._proxy("OPTIONS")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Local bridge from llama-swap to one endpoint")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--base", required=True)
    args = ap.parse_args(argv)
    BridgeHandler.base_url = args.base
    BridgeHandler.upstream_key = os.environ.get("BUBBA_ENDPOINT_KEY", "")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), BridgeHandler)
    srv.daemon_threads = True
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
