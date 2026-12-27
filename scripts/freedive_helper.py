#!/usr/bin/env python3
"""FreeDive helper: one JSON request per line on stdin, one JSON reply per line.

Runs under FreeDive's own runtime Python (config/freedive.json pythonExe). It
uses FreeDive's own capture (mss, Pillow) and input (WindowsBackend, Executor)
with our own line building. No network call is made. Nothing of ours is written
outside the data folder pointed to by the FREEDIVE_* environment variables,
which the launcher sets under data/freedive (not the user profile folder).

Line protocol:
  {"op":"ping"}
  {"op":"shot","max_edge":1280}
  {"op":"click","x":100,"y":200,"button":"left","count":1}
  {"op":"type","text":"hello"}
  {"op":"key","name":"enter"}
  {"op":"open","target":"notepad"}
  {"op":"stop"}
  {"op":"lines","lines":["click 1 2"]}

Stop is release-first: held keys and mouse buttons are released and checked
before the helper reports stopped. The service kills the process only after
that reply, so a hard kill never leaves input held.
"""
import asyncio
import base64
import json
import os
import re
import sys
import time
from pathlib import Path

VERSION = "0.6.2"
OPS = ("ping", "shot", "click", "type", "key", "open", "stop", "lines", "selfcheck", "window")


def _err(msg):
    return {"ok": False, "error": msg}


def _resolved_env(name):
    raw = os.environ.get(name)
    if not raw:
        raise RuntimeError(f"{name} is not set; the launcher must set it")
    return Path(raw).expanduser().resolve()


def _prepare_dirs():
    data = _resolved_env("FREEDIVE_DATA_DIR")
    home = _resolved_env("FREEDIVE_HOME")
    cache = _resolved_env("FREEDIVE_CACHE_DIR")
    temp = _resolved_env("FREEDIVE_TMP_DIR")
    for label, p in (("home", home), ("cache", cache), ("temp", temp)):
        try:
            p.relative_to(data)
        except Exception:
            raise RuntimeError(f"FREEDIVE_{label.upper()}_DIR must stay inside FREEDIVE_DATA_DIR")
        p.mkdir(parents=True, exist_ok=True)
    # Point every runtime path FreeDive may use at our data folder.
    os.environ.setdefault("FREEDIVE_HOME", str(home))
    os.environ.setdefault("HOME", str(home))
    os.environ.setdefault("USERPROFILE", str(home))
    os.environ.setdefault("APPDATA", str(home))
    os.environ.setdefault("LOCALAPPDATA", str(cache))
    os.environ.setdefault("XDG_CACHE_HOME", str(cache))
    os.environ.setdefault("XDG_CONFIG_HOME", str(home))
    os.environ["TMP"] = str(temp)
    os.environ["TEMP"] = str(temp)
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    marker = home / "helper.json"
    marker.write_text(json.dumps({"pid": os.getpid(), "started": time.time(), "version": VERSION}),
                      encoding="utf-8")
    return data, home, cache, temp


def _load_deny():
    out = {"drives": [], "folders": [], "paths": []}
    for env_name in ("FREEDIVE_DENY_FILE", "FREEDIVE_DENY_EXTRA_FILE"):
        raw = os.environ.get(env_name) or ""
        if not raw:
            continue
        p = Path(raw)
        if not p.is_file():
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        for key in ("drives", "folders", "paths"):
            for item in data.get(key) or []:
                s = str(item).strip()
                if s and s not in out[key]:
                    out[key].append(s)
    return out


def denied_text(text):
    """Return True when the text names a protected drive or folder from the list."""
    s = str(text or "")
    low = s.lower()
    deny = _load_deny()
    for d in deny["drives"]:
        d = d.strip()
        if not d:
            continue
        if re.search(r"(?i)(?<![a-z0-9])" + re.escape(d) + r"(?=[\\/\s]|$)", s):
            return True
    for folder in deny["folders"]:
        if folder.lower() in low:
            return True
    for path in deny["paths"]:
        if path.lower() in low:
            return True
    return False


class Runtime:
    """Lazy FreeDive runtime wrapper; keeps one Executor so held keys persist."""

    def __init__(self):
        self.executor = None
        self.clock = None
        self._executor_error = None

    def _imports(self):
        src = os.environ.get("FREEDIVE_SRC_DIR") or ""
        if src and src not in sys.path:
            sys.path.insert(0, src)
        try:
            from freedive.clock import SessionClock
            from freedive.commands import parse_line
            from freedive.act.backend import live_backend
            from freedive.act.executor import Executor
            from freedive.capture.backends import make_backend
            from freedive.capture.displays import pick_display
            from freedive.capture.gate import encode_jpeg
        except Exception as exc:
            raise RuntimeError(f"FreeDive is off: the FreeDive Python modules are not available ({exc})")
        return SessionClock, parse_line, live_backend, Executor, make_backend, pick_display, encode_jpeg

    def _get_executor(self):
        if self.executor is not None:
            return self.executor
        SessionClock, _parse, live_backend, Executor, _mb, _pd, _ej = self._imports()
        self.clock = SessionClock()
        self.executor = Executor(live_backend(), self.clock, live=True)
        return self.executor

    def shot(self, max_edge):
        _SC, _pl, _lb, _Ex, make_backend, pick_display, encode_jpeg = self._imports()
        backend = make_backend("mss")
        display = pick_display(0)
        img = backend.grab(display, int(max_edge or 1280))
        data = encode_jpeg(img)
        return {"ok": True, "jpeg_b64": base64.b64encode(data).decode("ascii"),
                "width": int(img.width), "height": int(img.height), "bytes": len(data)}

    def run_line(self, line, width=None, height=None):
        _SC, parse_line, _lb, _Ex, _mb, _pd, _ej = self._imports()
        allowed = ("click", "double", "type", "press", "key", "hold", "release", "move", "scroll", "drag", "wait")
        parsed = parse_line(str(line), width=width, height=height)
        if parsed is None:
            return {"ok": False, "error": "line was not a command"}
        if isinstance(parsed, Exception) or parsed.__class__.__name__ == "Rejected":
            return {"ok": False, "error": getattr(parsed, "reason", "line rejected")}
        verb = getattr(parsed, "verb", "")
        if verb not in allowed:
            return {"ok": False, "error": f"line verb {verb!r} is not allowed in the helper"}
        ex = self._get_executor()
        res = asyncio.run(ex.execute(parsed, None))
        out = {"ok": getattr(res, "error", None) is None, "verb": verb, "line": getattr(parsed, "raw", line)}
        if getattr(res, "error", None):
            out["error"] = res.error
        return out

    def selfcheck(self):
        """Harmless check: import modules, detect browser, verify data paths. No screen or input."""
        self._imports()
        import freedive
        names = [
            "freedive.clock", "freedive.commands", "freedive.act.backend",
            "freedive.act.executor", "freedive.capture.backends",
            "freedive.capture.displays", "freedive.capture.gate",
        ]
        browser = None
        browser_source = "none"
        configured = os.environ.get("FREEDIVE_BROWSER_PATH") or ""
        if configured and Path(configured).is_file():
            browser, browser_source = configured, "browserPath"
        if browser is None:
            raw = os.environ.get("FREEDIVE_BROWSER_CANDIDATES") or ""
            try:
                candidates = json.loads(raw) if raw else []
            except Exception:
                candidates = []
            for cand in candidates:
                if cand and Path(str(cand)).is_file():
                    browser, browser_source = str(cand), "browserCandidates"
                    break
        data = _resolved_env("FREEDIVE_DATA_DIR")
        paths = {}
        inside = True
        for key in ("FREEDIVE_DATA_DIR", "FREEDIVE_HOME", "FREEDIVE_CACHE_DIR", "FREEDIVE_TMP_DIR",
                    "FREEDIVE_MODELS_DIR", "FREEDIVE_SHOTS_DIR"):
            raw = os.environ.get(key) or ""
            if not raw:
                inside = False
                continue
            p = Path(raw).expanduser().resolve()
            paths[key] = str(p)
            try:
                p.relative_to(data)
            except Exception:
                if key != "FREEDIVE_DATA_DIR":
                    inside = False
        ok = bool(browser) and inside
        return {"ok": ok, "checked": "selfcheck", "imports": names, "version": getattr(freedive, "__version__", ""),
                "browser": browser, "browser_source": browser_source,
                "data_paths": paths, "data_paths_inside": inside,
                "note": "self-check only: no screenshot, no mouse, no keyboard, no window"}

    def window(self):
        """Return the focused window title, process name, path, PID and elevation. No input, no picture."""
        if os.name != "nt":
            return {"ok": True, "window": ""}
        import ctypes
        import ctypes.wintypes as wt
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass
        hwnd = user32.GetForegroundWindow()
        buf = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, buf, 512)
        out = {"ok": True, "window": buf.value or "", "process": "", "exe_path": "",
               "pid": None, "elevated": False}
        try:
            pid = wt.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            out["pid"] = int(pid.value)
            if pid.value:
                handle = kernel32.OpenProcess(0x1000, False, pid.value)
                if handle:
                    try:
                        pbuf = ctypes.create_unicode_buffer(32768)
                        size = wt.DWORD(32768)
                        if kernel32.QueryFullProcessImageNameW(handle, 0, pbuf, ctypes.byref(size)):
                            out["exe_path"] = pbuf.value or ""
                            out["process"] = os.path.basename(out["exe_path"])
                        tok = wt.HANDLE()
                        if ctypes.windll.advapi32.OpenProcessToken(handle, 0x0008, ctypes.byref(tok)):
                            try:
                                elev = wt.DWORD(0)
                                ret = wt.DWORD(0)
                                if ctypes.windll.advapi32.GetTokenInformation(
                                        tok, 20, ctypes.byref(elev), ctypes.sizeof(elev), ctypes.byref(ret)):
                                    out["elevated"] = bool(elev.value)
                            finally:
                                kernel32.CloseHandle(tok)
                    finally:
                        kernel32.CloseHandle(handle)
        except Exception:
            pass
        return out

    def stop(self):
        """Release held keys and mouse buttons first, then confirm the release."""
        released = []
        if self.executor is not None:
            try:
                events = self.executor.release_all() or []
                for ev in events:
                    kind = getattr(ev, "kind", "")
                    if kind in ("key_up", "mouse_up"):
                        released.append(f"{kind}:{getattr(ev, 'key', None) or getattr(ev, 'button', None)}")
                held = getattr(self.executor, "held", None)
                keys = list(getattr(held, "keys", []) or [])
                button = getattr(held, "button", None)
                if keys or button:
                    return {"ok": False, "stopped": False, "released": released,
                            "confirmed": False, "error": "held input could not be released"}
            except Exception as exc:
                return {"ok": False, "stopped": False, "released": released,
                        "confirmed": False, "error": f"release failed: {exc}"}
        return {"ok": True, "stopped": True, "released": released, "confirmed": True}


def handle(req, runtime):
    if not isinstance(req, dict):
        return _err("request must be a JSON object")
    op = str(req.get("op") or "").strip().lower()
    if op not in OPS:
        return _err(f"unknown op {op!r}")
    if op == "ping":
        return {"ok": True, "helper": "freedive-helper", "version": VERSION, "pid": os.getpid()}
    if op == "stop":
        return runtime.stop()
    if op == "selfcheck":
        try:
            return runtime.selfcheck()
        except Exception as exc:
            return _err(f"FreeDive is off: {exc}")
    if op == "window":
        try:
            return runtime.window()
        except Exception as exc:
            return _err(f"FreeDive is off: {exc}")
    if op == "window_extras":
        try:
            return runtime.window()
        except Exception as exc:
            return _err(f"FreeDive is off: {exc}")
    text_blob = " ".join(str(req.get(k) or "") for k in ("text", "name", "target", "lines"))
    if denied_text(text_blob):
        return _err("blocked by the deny list: request names a protected place")
    if op == "shot":
        try:
            return runtime.shot(req.get("max_edge") or 1280)
        except Exception as exc:
            return _err(f"FreeDive is off: {exc}")
    if op in ("click", "type", "key", "open"):
        try:
            if op == "click":
                x = int(req.get("x"))
                y = int(req.get("y"))
                if x < 0 or y < 0:
                    return _err("click coordinates must be zero or more")
                button = str(req.get("button") or "left").lower()
                count = int(req.get("count") or 1)
                verb = "double" if count == 2 else "click"
                line = f"{verb} {x} {y}" + (f" {button}" if button in ("right", "middle") else "")
                return runtime.run_line(line)
            if op == "type":
                text = str(req.get("text") or "")
                if not text:
                    return _err("text is required")
                text = text.replace("\\", "\\\\").replace('"', '\\"')
                return runtime.run_line(f'type "{text}"')
            if op == "key":
                name = str(req.get("name") or "").strip()
                if not name:
                    return _err("key name is required")
                return runtime.run_line(f"press {name}")
            target = str(req.get("target") or "").strip()
            if not target:
                return _err("app or url is required")
            if os.name == "nt":
                os.startfile(target)  # noqa: S606 - approved by the bridge and deny list
                return {"ok": True, "opened": target}
            return _err("open is only supported on Windows in this helper")
        except Exception as exc:
            return _err(f"FreeDive is off: {exc}")
    if op == "lines":
        lines = req.get("lines")
        if not isinstance(lines, list) or not lines:
            return _err("lines must be a non-empty list")
        results = [runtime.run_line(line) for line in lines]
        return {"ok": all(r.get("ok") for r in results), "results": results}
    return _err("unsupported op")


def main():
    try:
        _prepare_dirs()
    except Exception as exc:
        print(json.dumps(_err(f"FreeDive is off: {exc}")), flush=True)
        return 2
    runtime = Runtime()
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            out = handle(req, runtime)
        except Exception as exc:
            out = _err(f"helper error: {exc}")
        print(json.dumps(out, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
