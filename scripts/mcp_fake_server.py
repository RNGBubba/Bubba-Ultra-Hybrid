#!/usr/bin/env python3
"""Pass 108: tiny fake MCP tool server for tests (stdio only, no network).

Speaks the same stdio JSON-RPC protocol a real tool server uses: newline-delimited
JSON on stdin and stdout. Modes come from the first argument:

  normal        initialize, tools/list (echo, add), tools/call, resources/list
  slow          handshake works; tools/call sleeps 5 s (for timeout tests)
  dead          exits at once with code 3 and a short message on stderr (dead server)
  noname        like normal, but tools/call of "add" returns isError with a message

Every tools/call appends one line to the call log file named by environment
variable MCP_FAKE_LOG (if set), so a test can prove a tool did or did not run.
"""
import json
import os
import sys
import time

SERVER_NAME = "fake-tools"
SERVER_VERSION = "1.2.3"


def log_call(tool, args):
    path = os.environ.get("MCP_FAKE_LOG") or ""
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"tool": tool, "args": args}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def send(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "normal"
    if mode == "dead":
        sys.stderr.write("fake tool server: refusing to start\n")
        sys.stderr.flush()
        return 3
    while True:
        line = sys.stdin.readline()
        if line == "":
            return 0
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        method = msg.get("method")
        rid = msg.get("id")
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": rid, "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION}}})
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": rid, "result": {"tools": [
                {"name": "echo", "description": "Say the same text back.",
                 "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}},
                                 "required": ["text"]}},
                {"name": "add", "description": "Add two whole numbers.",
                 "inputSchema": {"type": "object", "properties": {
                     "a": {"type": "integer"}, "b": {"type": "integer"}},
                     "required": ["a", "b"]}},
            ]}})
        elif method == "resources/list":
            send({"jsonrpc": "2.0", "id": rid, "result": {"resources": [
                {"uri": "fake://notes/one", "name": "Note One", "description": "A sample note",
                 "mimeType": "text/plain"}]}})
        elif method == "tools/call":
            params = msg.get("params") or {}
            name = params.get("name")
            args = params.get("arguments") or {}
            if mode == "slow":
                time.sleep(5)
            log_call(name, args)
            if name == "echo":
                text = str(args.get("text") or "")
                send({"jsonrpc": "2.0", "id": rid, "result": {
                    "content": [{"type": "text", "text": "echo: " + text}], "isError": False}})
            elif name == "add":
                if mode == "noname":
                    send({"jsonrpc": "2.0", "id": rid, "result": {
                        "content": [{"type": "text", "text": "add failed on purpose"}], "isError": True}})
                else:
                    try:
                        total = int(args.get("a", 0)) + int(args.get("b", 0))
                    except (TypeError, ValueError):
                        send({"jsonrpc": "2.0", "id": rid, "result": {
                            "content": [{"type": "text", "text": "a and b must be whole numbers"}],
                            "isError": True}})
                        continue
                    send({"jsonrpc": "2.0", "id": rid, "result": {
                        "content": [{"type": "text", "text": str(total)}], "isError": False}})
            else:
                send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": f"unknown tool {name}"}})
        elif rid is not None:
            send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "method not found"}})


if __name__ == "__main__":
    sys.exit(main())
