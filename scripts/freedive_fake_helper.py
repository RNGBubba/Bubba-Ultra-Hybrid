#!/usr/bin/env python3
"""Fake FreeDive helper for tests: same line protocol, no screen, no real input.

Reads one JSON request per line on stdin and writes one JSON reply per line.
Every call is logged as one JSON line to the file in FREEDIVEFAKE_LOG (or
FREEDIVE_DATA_DIR/fake-helper.log when unset). No ctypes, no OS input, no
screen capture. It returns a tiny fixed JPEG for a shot so the round trip can
be checked without touching the desktop.
"""
import base64
import json
import os
import sys
import time
from pathlib import Path

# 1x1 white JPEG.
TINY_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAx"
    "NDQ0Hyc5PTgyPC4zNDL/wAALCAABAAEBAREA/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIE"
    "BAUDAwQAAAABAAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElK"
    "U1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU"
    "1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oACAEBAAA/APn+v//Z")


def main():
    data_dir = Path(os.environ.get("FREEDIVE_DATA_DIR") or ".").resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    log_path = Path(os.environ["FREEDIVEFAKE_LOG"]) if os.environ.get("FREEDIVEFAKE_LOG") \
        else data_dir / "fake-helper.log"
    held = []

    def log(entry):
        entry["ts"] = time.time()
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def reply(obj):
        print(json.dumps(obj, ensure_ascii=False), flush=True)

    def handle(req):
        op = str(req.get("op") or "").lower()
        if op == "ping":
            log({"op": "ping"})
            return {"ok": True, "helper": "freedive-fake-helper", "version": "0.6.2", "pid": os.getpid()}
        if op == "window":
            # Window title, process and PID; not logged so action-count checks stay clean.
            title = os.environ.get("FREEDIVEFAKE_WINDOW") or "Fake Test Window"
            wf = os.environ.get("FREEDIVEFAKE_WINDOW_FILE") or ""
            if wf:
                try:
                    text = Path(wf).read_text(encoding="utf-8").strip()
                    if text:
                        title = text
                except Exception:
                    pass
            info = {"process": "", "pid": None, "exe_path": "", "elevated": False}
            pf = os.environ.get("FREEDIVEFAKE_PROCESS_FILE") or ""
            if pf:
                try:
                    raw = json.loads(Path(pf).read_text(encoding="utf-8"))
                    if isinstance(raw, dict):
                        for key in ("process", "pid", "exe_path", "elevated", "window"):
                            if key in raw:
                                if key == "window":
                                    if raw.get(key):
                                        title = str(raw.get(key))
                                else:
                                    info[key] = raw.get(key)
                except Exception:
                    pass
            out = {"ok": True, "window": title, "fake": True}
            out.update(info)
            return out
        if op == "shot":
            log({"op": "shot", "max_edge": req.get("max_edge")})
            return {"ok": True, "jpeg_b64": base64.b64encode(TINY_JPEG).decode("ascii"),
                    "width": 1, "height": 1, "bytes": len(TINY_JPEG)}
        if op == "click":
            entry = {"op": "click", "x": int(req.get("x")), "y": int(req.get("y")),
                     "button": req.get("button") or "left", "count": int(req.get("count") or 1)}
            log(entry)
            return {"ok": True, "verb": "click", "line": f"click {entry['x']} {entry['y']}",
                    "fake": True, "x": entry["x"], "y": entry["y"], "button": entry["button"], "count": entry["count"]}
        if op == "type":
            text = str(req.get("text") or "")
            log({"op": "type", "text": text})
            return {"ok": True, "verb": "type", "line": f'type "{text}"', "fake": True, "text": text}
        if op == "key":
            name = str(req.get("name") or "")
            if name.startswith("hold:"):
                held.append(name.split(":", 1)[1])
            log({"op": "key", "name": name})
            return {"ok": True, "verb": "press", "line": f"press {name}", "fake": True, "name": name}
        if op == "open":
            target = str(req.get("target") or "")
            log({"op": "open", "target": target})
            return {"ok": True, "opened": target, "fake": True}
        if op == "stop":
            released = list(held)
            held.clear()
            log({"op": "stop", "released": released})
            return {"ok": True, "stopped": True, "released": released, "confirmed": True, "fake": True}
        if op == "window_extras":
            return handle({"op": "window"})
        if op == "lines":
            lines = req.get("lines") or []
            log({"op": "lines", "lines": lines})
            return {"ok": True, "results": [{"ok": True, "line": ln} for ln in lines], "fake": True}
        return {"ok": False, "error": f"unknown op {op!r}"}

    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            if str(req.get("op") or "").lower() in ("text", "name", "target"):
                pass
            reply(handle(req))
        except Exception as exc:
            reply({"ok": False, "error": f"fake helper error: {exc}"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
