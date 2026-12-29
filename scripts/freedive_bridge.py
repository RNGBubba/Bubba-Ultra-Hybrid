#!/usr/bin/env python3
"""FreeDive bridge for the website: toggle state, consent, deny list, approval.

A small stdlib client that the website service embeds. It owns:
- the toggle state and consent, saved in state.json and kept across restarts,
  helper restarts and crashes until the user turns FreeDive off (pass 142c);
- the consent record and the separate whole-screen consent line;
- the user do-not-touch list loaded at run time from the user's own settings
  file (empty by default): drives, folders, full paths and window titles;
- approval through the existing ask / ask_once / auto modes (pending actions
  wait in the change log; Keep sends the action, Undo drops it);
- calls to the loopback FreeDive service with its per-run token;
- Pass 110 extras: emergency stop that tells the model the stop came from the
  user, read-only mode, a step limit that asks the user to carry on, a per-chat
  action log, and per-chat screenshots with limits and cleanup.

It also keeps a clean hook for the later pass that will let FreeDive act as an
orchestrator (take a goal, split it and delegate to agents).
"""
import json
import math
import os
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import service_guard as sg  # noqa: E402
import do_not_touch as dnt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ACTING_TOOLS = ("freedive_click", "freedive_type", "freedive_key", "freedive_open")
SAFE_TOOLS = ("freedive_screenshot", "freedive_stop")
TOOL_NAMES = ACTING_TOOLS + SAFE_TOOLS
ACCEPTANCE_MODES = ("ask", "ask_once", "auto")
WHOLE_SCREEN_LINE = ("Whole-screen use (drive mode): let FreeDive use the real mouse and keyboard anywhere on the screen. "
                     "I agree to this too.")
EMERGENCY_TEXT = ("Emergency stop: press Esc twice within one second, or click Emergency stop. It stops every "
                  "running computer action at once and tells BubbaAI the stop came from the user.")
READ_ONLY_ERROR = "read-only mode is on: BubbaAI may look and read the screen but cannot click or type."
WINDOW_BLOCK_ERROR = "blocked by the deny list: the current window is on your do-not-touch list."


def _rel(value, root=None):
    p = Path(str(value))
    if p.is_absolute():
        return p
    return (Path(root) if root else ROOT) / p


def tool_schemas():
    return [
        {"type": "function", "function": {
            "name": "freedive_screenshot",
            "description": "Look at the screen on this PC with FreeDive and return a saved picture id, width, height and bytes. Safe; no approval needed.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}},
        {"type": "function", "function": {
            "name": "freedive_click",
            "description": "Click at screenshot coordinates x, y on this PC with the real mouse. Needs approval and whole-screen consent.",
            "parameters": {"type": "object", "properties": {
                "x": {"type": "integer"}, "y": {"type": "integer"},
                "button": {"type": "string", "enum": ["left", "right", "middle"]},
                "count": {"type": "integer", "enum": [1, 2]}},
                "required": ["x", "y"], "additionalProperties": False}}},
        {"type": "function", "function": {
            "name": "freedive_type",
            "description": "Type text with the real keyboard on this PC. Needs approval and whole-screen consent.",
            "parameters": {"type": "object", "properties": {"text": {"type": "string"}},
                           "required": ["text"], "additionalProperties": False}}},
        {"type": "function", "function": {
            "name": "freedive_key",
            "description": "Press one key or key combo such as enter, escape or ctrl+s on this PC. Needs approval and whole-screen consent.",
            "parameters": {"type": "object", "properties": {"name": {"type": "string"}},
                           "required": ["name"], "additionalProperties": False}}},
        {"type": "function", "function": {
            "name": "freedive_open",
            "description": "Open an app, folder or link on this PC. Needs approval and whole-screen consent; protected places are refused.",
            "parameters": {"type": "object", "properties": {"target": {"type": "string"}},
                           "required": ["target"], "additionalProperties": False}}},
        {"type": "function", "function": {
            "name": "freedive_stop",
            "description": "Stop FreeDive now. Releases held keys and mouse buttons first and confirms stopped. Safe; no approval needed.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}},
    ]


class FreediveBridge:
    def __init__(self, root, data_dir, log=None, config_path=None):
        self.root = Path(root)
        self.data_dir = Path(data_dir)
        self.log = log or (lambda msg: None)
        self.config_path = Path(config_path) if config_path else (self.root / "config" / "freedive.json")
        try:
            cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
        except Exception:
            cfg = {}
        self.config = cfg if isinstance(cfg, dict) else {}
        self._shipped_config = _is_shipped_freedive_config(self.root, self.config_path)
        self.install_home = _rel(self.config.get("installHome") or "tools/freedive", self.root)
        self.python_exe = _rel(self.config.get("pythonExe") or "tools/freedive/vendor/venv/python.exe", self.root)
        self.helper_script = _rel(self.config.get("helperScript") or "scripts/freedive_helper.py", self.root)
        self.fd_dir = self.data_dir / "freedive"
        self.fd_dir.mkdir(parents=True, exist_ok=True)
        # Pass 142o: a non-shipped config falls back to an empty temp scope file, never the real owner list.
        real_scope = (self.root / "config" / "computer-scope.json").resolve()
        if self.config.get("denyListFile"):
            self.deny_file = _rel(self.config.get("denyListFile"), self.root)
            try:
                if not self._shipped_config and Path(self.deny_file).resolve() == real_scope:
                    self.deny_file = _empty_scope_file(self.fd_dir)
            except Exception:
                pass
        elif self._shipped_config:
            self.deny_file = _rel("config/computer-scope.json", self.root)
        else:
            self.deny_file = _empty_scope_file(self.fd_dir)
        # Pass 110b: built-in do-not-touch default rules plus the owner file (additive only).
        self.guard = dnt.DoNotTouchGuard(
            root=self.root,
            defaults_path=dnt.defaults_path_for(self.root),
            owner_path=self.deny_file,
            log_path=self.fd_dir / "safety" / "do-not-touch-log.jsonl")
        # Pass 142o: a non-shipped config with no data paths stays inside its own data_dir.
        if self.config.get("dataDir"):
            self.service_dir = _rel(self.config.get("dataDir"), self.root)
        elif self._shipped_config:
            self.service_dir = _rel("data/freedive", self.root)
        else:
            self.service_dir = self.fd_dir / "service"
        self.service_dir.mkdir(parents=True, exist_ok=True)
        if self.config.get("shotsDir"):
            self.shots_dir = _rel(self.config.get("shotsDir"), self.root)
        elif self._shipped_config:
            self.shots_dir = _rel("data/freedive/shots", self.root)
        else:
            self.shots_dir = self.fd_dir / "shots"
        self.shots_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.fd_dir / "state.json"
        self.pending_file = self.fd_dir / "pending.json"
        self.browser_path = self._resolve_browser()
        self.runtime_ready = (self.python_exe.is_file() and self.helper_script.is_file()
                              and self.install_home.is_dir() and bool(self.browser_path))
        self.service_url = None
        self.actions_this_turn = {}
        self.max_actions_per_turn = int(self.config.get("maxActionsPerTurn", 12))
        self.max_actions_in_row = int(self.config.get("maxActionsInARow", 20))
        self.read_only = bool(self.config.get("readOnlyMode", False))
        self.max_shots_per_chat = max(1, int(self.config.get("maxShotsPerChat", 20)))
        self.min_shot_interval_s = float(self.config.get("minShotIntervalS", 0))
        self.call_timeout_s = float(self.config.get("callTimeoutS", 12))
        self.require_whole = bool(self.config.get("requireWholeScreenConsent", True))
        self._lock = threading.Lock()
        # Pass 142c: a fresh install starts off and consent needs a saved true from the user.
        # Once saved, on, consent and whole_screen_consent stay across restarts and crashes.
        self.state = {"on": False, "whole_screen_consent": False, "model": "auto",
                      "turned_on_at": None, "consent": False}
        saved = self._load_saved_state()
        if saved and saved.get("on") is True and saved.get("consent") is True:
            self.state = {"on": True, "consent": True,
                          "whole_screen_consent": bool(saved.get("whole_screen_consent")),
                          "model": str(saved.get("model") or "auto"),
                          "turned_on_at": saved.get("turned_on_at")}
        self._write_state()
        self._pending = self._load_pending()
        # Pass 110 extras: per-chat log, action counts, screenshot index and emergency stop.
        self._action_log = []
        self._log_lock = threading.Lock()
        self._run_actions = {}
        self._needs_continue = {}
        self._last_stop = None
        self.shot_index_file = self.shots_dir / "index.json"
        self._shot_index = self._load_shot_index()
        self._shot_last = {}
        self.usage_sink = None
        # Clean hook for the later FreeDive orchestrator pass: set a callable to take a goal and
        # split it into agent tasks. This pass does not call FreeDive's own planner.
        self.orchestrator_hook = None
        # Website service sets these to mirror pending actions in the project Change log.
        self.record_change_hook = None
        self.mark_change_hook = None

    # ---------- state and paths ----------
    def _resolve_browser(self):
        configured = str(self.config.get("browserPath") or "").strip()
        if configured:
            p = _rel(os.path.expandvars(configured), self.root)
            return str(p) if p.is_file() else None
        for cand in self.config.get("browserCandidates") or []:
            p = _rel(os.path.expandvars(str(cand)), self.root)
            if p.is_file():
                return str(p)
        return None

    @property
    def enabled(self):
        return bool(self.state.get("on"))

    def _load_saved_state(self):
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
        except Exception:
            return None
        return data if isinstance(data, dict) else None

    def _write_state(self):
        try:
            tmp = self.state_file.with_name(self.state_file.name + f".tmp-{os.getpid()}")
            tmp.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
            os.replace(tmp, self.state_file)
        except Exception:
            pass

    def reload_config(self):
        """Re-read the FreeDive config file so Settings changes apply at once."""
        try:
            cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
        except Exception:
            return self.config
        if isinstance(cfg, dict):
            self.config = cfg
            self.read_only = bool(cfg.get("readOnlyMode", self.read_only))
            self.max_actions_in_row = int(cfg.get("maxActionsInARow", self.max_actions_in_row))
            self.max_shots_per_chat = max(1, int(cfg.get("maxShotsPerChat", self.max_shots_per_chat)))
            self.min_shot_interval_s = float(cfg.get("minShotIntervalS", self.min_shot_interval_s))
            self.max_actions_per_turn = int(cfg.get("maxActionsPerTurn", self.max_actions_per_turn))
            self.require_whole = bool(cfg.get("requireWholeScreenConsent", self.require_whole))
        return self.config

    def _write_config(self):
        try:
            doc = json.loads(self.config_path.read_text(encoding="utf-8"))
            if not isinstance(doc, dict):
                doc = dict(self.config)
        except Exception:
            doc = dict(self.config)
        doc["readOnlyMode"] = bool(self.read_only)
        tmp = self.config_path.with_name(self.config_path.name + f".tmp-{os.getpid()}")
        tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, self.config_path)
        self.config = doc

    def set_read_only(self, on):
        with self._lock:
            self.read_only = bool(on)
            self.config["readOnlyMode"] = self.read_only
            try:
                self._write_config()
            except Exception as e:
                self.log(f"freedive read-only save error: {type(e).__name__}: {e}")
        self.log("freedive read_only=" + str(self.read_only))
        return {"ok": True, "read_only": self.read_only, "message":
                ("Read-only mode is on. BubbaAI may look and read the screen but cannot click or type."
                 if self.read_only else "Read-only mode is off. BubbaAI may act again.")}

    def _load_pending(self):
        try:
            data = json.loads(self.pending_file.read_text(encoding="utf-8"))
            rows = data.get("pending") if isinstance(data, dict) else None
            return [r for r in rows if isinstance(r, dict) and r.get("id")] if isinstance(rows, list) else []
        except Exception:
            return []

    def _save_pending(self):
        try:
            self.pending_file.write_text(json.dumps({"pending": self._pending}, indent=2, ensure_ascii=False),
                                         encoding="utf-8")
        except Exception:
            pass

    def _load_shot_index(self):
        try:
            data = json.loads(self.shot_index_file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_shot_index(self):
        try:
            self.shots_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.shot_index_file.with_name(self.shot_index_file.name + f".tmp-{os.getpid()}")
            tmp.write_text(json.dumps(self._shot_index, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.shot_index_file)
        except Exception:
            pass

    def reload_guard(self):
        """Re-read the shipped defaults and owner entries at run time."""
        self.guard = dnt.DoNotTouchGuard(
            root=self.root,
            defaults_path=dnt.defaults_path_for(self.root),
            owner_path=self.deny_file,
            log_path=self.fd_dir / "safety" / "do-not-touch-log.jsonl")
        return self.guard

    def _deny_files(self, include_private=True):
        # The user list plus an optional owner-private list if it exists on this PC.
        # The private local list still blocks actions, but it is not shown in the
        # Settings card or consent list (pass 110k).
        files = [self.deny_file]
        if include_private:
            extra = _rel("private/computer-scope.json", self.root)
            try:
                if extra.is_file() and extra.resolve() != self.deny_file.resolve():
                    files.append(extra)
            except Exception:
                pass
        return files

    def load_deny(self, include_private=True):
        out = {"drives": [], "folders": [], "paths": [], "windows": []}
        for path in self._deny_files(include_private=include_private):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            for key in ("drives", "folders", "paths", "windows"):
                for item in data.get(key) or []:
                    s = str(item).strip()
                    if s and s not in out[key]:
                        out[key].append(s)
        return out

    def scope_state(self):
        # Show only the user-visible owner list, never a local private list.
        deny = self.load_deny(include_private=False)
        names = [Path(p).name or p for p in deny.get("paths") or []] or list(deny.get("folders") or [])
        for n in deny.get("folders") or []:
            if n not in names:
                names.append(n)
        for n in deny.get("windows") or []:
            label = "window: " + n
            if label not in names:
                names.append(label)
        try:
            self.reload_guard()
        except Exception as e:
            self.log(f"freedive guard reload error: {type(e).__name__}: {e}")
        defaults = self.guard.default_rules()
        owner = self.guard.owner_state()
        return {
            "ok": True,
            "loaded": bool(any(deny.get(k) for k in ("drives", "folders", "paths", "windows"))),
            "static": ("Scope rule: FreeDive must not touch the places on the built-in do-not-touch list "
                       "or in your own list for this PC. The list is shown when the page connects to the local server."),
            "places": names,
            "drives": len(deny.get("drives") or []),
            "windows": len(deny.get("windows") or []),
            "note": ("This site refuses any request that names these places. The built-in default rules "
                     "cannot be removed or weakened; your own entries only add protection. No allow entries exist."),
            "defaults": defaults,
            "default_count": len(defaults),
            "os": self.guard.os_name,
            "active_list": self.guard.active_list_label(),
            "defaults_error": self.guard.defaults_error,
            "owner": owner,
            "owner_errors": list(owner.get("errors") or []),
        }

    def denied(self, text):
        s = str(text or "")
        low = s.lower()
        deny = self.load_deny()
        for d in deny["drives"]:
            if re.search(r"(?i)(?<![a-z0-9])" + re.escape(d) + r"(?=[\\/\s]|$)", s):
                return True
        for folder in deny["folders"]:
            if folder.lower() in low:
                return True
        for item in deny["paths"]:
            if item.lower() in low:
                return True
        for title in deny["windows"]:
            if title.lower() in low:
                return True
        return False

    def window_blocked(self, title):
        low = str(title or "").lower()
        if not low:
            return False
        for w in self.load_deny().get("windows") or []:
            if w.lower() in low:
                return True
        return False

    # ---------- service client ----------
    def _service_target(self):
        port_file = self.service_dir / "service-port.txt"
        token_file = self.service_dir / "service-token.txt"
        try:
            port = int(port_file.read_text(encoding="utf-8").strip())
            token = token_file.read_text(encoding="utf-8").strip()
        except Exception:
            return None, None
        if not port or not token:
            return None, None
        return port, token

    def service_online(self):
        port, _token = self._service_target()
        if not port:
            return False
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=0.6) as r:
                return r.status == 200
        except Exception:
            return False

    def _service_call(self, method, path, body=None, timeout=None):
        port, token = self._service_target()
        if not port or not token:
            return {"ok": False, "error": "FreeDive is off: the FreeDive service is not running."}
        url = f"http://127.0.0.1:{port}{path}"
        data = None
        headers = {"X-Bubba-Token": token}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=float(timeout or self.call_timeout_s)) as r:
                raw = r.read()
                try:
                    out = json.loads(raw.decode("utf-8"))
                    return out if isinstance(out, dict) else {"ok": False, "error": "FreeDive is off: bad service reply."}
                except Exception:
                    return {"ok": False, "error": "FreeDive is off: bad service reply."}
        except urllib.error.HTTPError as e:
            try:
                raw = e.read().decode("utf-8")
                out = json.loads(raw)
                if isinstance(out, dict):
                    out.setdefault("ok", False)
                    return out
            except Exception:
                pass
            return {"ok": False, "error": f"FreeDive service answered HTTP {e.code}."}
        except Exception:
            return {"ok": False, "error": "FreeDive is off: the FreeDive service is not running."}

    def _current_window_info(self):
        res = self._service_call("GET", "/window")
        if isinstance(res, dict) and res.get("ok") is True:
            return {"title": str(res.get("window") or ""), "process": str(res.get("process") or ""),
                    "pid": res.get("pid"), "exe_path": str(res.get("exe_path") or ""),
                    "elevated": bool(res.get("elevated"))}
        return {"title": "", "process": "", "pid": None, "exe_path": "", "elevated": False}

    def _current_window(self):
        return self._current_window_info().get("title") or ""

    def _guard_refusal(self, decision, chat_id, name, detail, win=""):
        """Log one guard refusal row (guard log) and return the tool result."""
        err = decision.message
        self._log_action(chat_id, name, detail, win, False, "refused", err[:200])
        self._emit_usage(name, detail, False)
        return {"ok": False, "error": err, "rule_id": decision.rule_id,
                "rule_ids": list(decision.rule_ids), "blocked_path": decision.resolved or decision.normalised}

    # ---------- action log, usage, shots ----------
    @staticmethod
    def _describe(name, args):
        a = args if isinstance(args, dict) else {}
        if name == "freedive_click":
            return f"click x={a.get('x')}, y={a.get('y')}, button={a.get('button') or 'left'}, count={a.get('count') or 1}"
        if name == "freedive_type":
            return 'type "' + str(a.get("text") or "")[:200] + '"'
        if name == "freedive_key":
            return "key " + str(a.get("name") or a.get("keys") or "")
        if name == "freedive_open":
            return "open " + str(a.get("target") or a.get("app") or a.get("url") or "")
        if name == "freedive_screenshot":
            return "screenshot"
        if name == "freedive_stop":
            return "stop"
        return name

    def _log_action(self, chat_id, action, detail, window, allowed, approval, error=""):
        row = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "ts": time.time(),
               "chat_id": str(chat_id or ""), "action": str(action), "detail": str(detail)[:300],
               "window": str(window or ""), "allowed": bool(allowed), "approval": str(approval),
               "error": str(error or "")[:200]}
        with self._log_lock:
            self._action_log.append(row)
            if len(self._action_log) > 2000:
                del self._action_log[:1000]
        return row

    def action_log(self, chat_id="", limit=200):
        cid = str(chat_id or "")
        with self._log_lock:
            rows = [r for r in self._action_log if not cid or r.get("chat_id") == cid]
        rows.reverse()
        return rows[:max(1, int(limit or 200))]

    def save_action_log(self, chat_id):
        cid = str(chat_id or "")
        rows = self.action_log(cid, 1000)
        lines = ["BubbaAI computer action log",
                 "Chat: " + (cid or "(all chats)"),
                 "Saved: " + time.strftime("%Y-%m-%d %H:%M:%S"),
                 ""]
        for r in rows:
            line = (f"{r.get('time')} | {r.get('action')} | allowed={'yes' if r.get('allowed') else 'no'}"
                    f" | approval={r.get('approval')} | window={r.get('window') or '(unknown)'}"
                    f" | {r.get('detail')}")
            if r.get("error"):
                line += " | error=" + str(r.get("error"))
            lines.append(line)
        text = "\n".join(lines) + "\n"
        safe = re.sub(r"[^A-Za-z0-9_-]", "_", cid or "all")[:60] or "all"
        out_dir = self.fd_dir / "action-logs"
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"action-log-{safe}.txt"
        path.write_text(text, encoding="utf-8")
        return {"ok": True, "path": str(path), "file": path.name, "lines": len(rows), "text": text}

    def _emit_usage(self, action, detail, allowed):
        sink = self.usage_sink
        if callable(sink):
            try:
                sink(str(action), str(detail), bool(allowed))
            except Exception as e:
                self.log(f"freedive usage sink error: {type(e).__name__}: {e}")

    def register_shot(self, shot_id, chat_id):
        cid = str(chat_id or "")
        now = time.time()
        self._shot_index[shot_id] = {"shot_id": shot_id, "chat_id": cid,
                                     "created": time.strftime("%Y-%m-%d %H:%M:%S"), "ts": now}
        self._shot_last[cid] = now
        mine = sorted([(rid, r) for rid, r in self._shot_index.items() if r.get("chat_id") == cid],
                      key=lambda kv: kv[1].get("ts", 0))
        removed = []
        while len(mine) > self.max_shots_per_chat:
            rid, _rec = mine.pop(0)
            self._shot_index.pop(rid, None)
            if re.fullmatch(r"[A-Za-z0-9_-]+", str(rid)):
                try:
                    (self.shots_dir / f"{rid}.jpg").unlink(missing_ok=True)
                except Exception:
                    pass
            removed.append(rid)
        self._save_shot_index()
        return removed

    def shots_for_chat(self, chat_id):
        cid = str(chat_id or "")
        return [r for r in self._shot_index.values() if r.get("chat_id") == cid]

    def delete_chat_shots(self, chat_id):
        cid = str(chat_id or "")
        ids = [rid for rid, r in self._shot_index.items() if r.get("chat_id") == cid]
        removed = 0
        for rid in ids:
            if not re.fullmatch(r"[A-Za-z0-9_-]+", str(rid)):
                continue
            try:
                (self.shots_dir / f"{rid}.jpg").unlink(missing_ok=True)
            except Exception:
                pass
            self._shot_index.pop(rid, None)
            removed += 1
        self._shot_last.pop(cid, None)
        self._run_actions.pop(cid, None)
        self._needs_continue.pop(cid, None)
        self._save_shot_index()
        return removed

    def clear_all_shots(self):
        # Pass 142n: delete only shot files this bridge recorded in its own index.
        # No blind *.jpg sweep, so files the app did not record are never deleted.
        # The index file itself is ours; it is removed after the indexed shots.
        removed = 0
        for rid in list(self._shot_index.keys()):
            if not re.fullmatch(r"[A-Za-z0-9_-]+", str(rid)):
                continue
            try:
                (self.shots_dir / f"{rid}.jpg").unlink(missing_ok=True)
            except Exception:
                pass
            self._shot_index.pop(rid, None)
            removed += 1
        try:
            self.shot_index_file.unlink(missing_ok=True)
        except Exception:
            pass
        self._shot_last.clear()
        return removed

    # ---------- public state / toggle / stop ----------
    def state_public(self):
        port, _token = self._service_target()
        return {
            "ok": True, "on": self.enabled, "consent": bool(self.state.get("consent")),
            "whole_screen_consent": bool(self.state.get("whole_screen_consent")),
            "model": self.state.get("model") or "auto",
            "installed": bool(self.runtime_ready), "service_online": self.service_online(),
            "service_port": port, "turned_on_at": self.state.get("turned_on_at"),
            "whole_screen_line": WHOLE_SCREEN_LINE,
            "emergency_text": EMERGENCY_TEXT,
            "read_only": bool(self.read_only),
            "max_actions_in_row": self.max_actions_in_row,
            "max_shots_per_chat": self.max_shots_per_chat,
            "min_shot_interval_s": self.min_shot_interval_s,
            "deny_loaded": bool(any(self.load_deny().get(k) for k in ("drives", "folders", "paths", "windows"))),
            "orchestrator_hook": "reserved for a later pass",
            "tools": list(TOOL_NAMES),
            "stopped_by_user": bool(self._last_stop and self._last_stop.get("by") == "user"),
        }

    def panel_state(self, chat_id=""):
        cid = str(chat_id or "")
        st = self.state_public()
        st.update({
            "chat_id": cid,
            "window": self._current_window() if self.enabled else "",
            "needs_continue": bool(self._needs_continue.get(cid, False)),
            "steps_used": int(self._run_actions.get(cid, 0)),
            "action_log": self.action_log(cid, 200),
            "action_count": len(self.action_log(cid, 100000)),
            "shot_count": len(self.shots_for_chat(cid)),
        })
        return st

    def toggle(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        on = bool(body.get("on"))
        if on:
            if not bool(body.get("consent")):
                raise ValueError("consent is required to turn on FreeDive")
            with self._lock:
                self.state = {"on": True, "consent": True,
                              "whole_screen_consent": bool(body.get("whole_screen_consent")),
                              "model": str(body.get("model") or self.state.get("model") or "auto"),
                              "turned_on_at": time.strftime("%Y-%m-%d %H:%M:%S")}
                self._last_stop = None
                self._write_state()
            self.log("freedive toggle on whole_screen_consent=" + str(self.state["whole_screen_consent"]))
            return self.state_public()
        # Turning off always stops at once. FreeDive itself stays installed.
        res = self.stop()
        res["service_stays_installed"] = True
        return res

    def stop(self):
        """Stop at once: release held input first, confirm, then end the helper."""
        res = self._service_call("POST", "/tools/freedive_stop", {}, timeout=8)
        # Pass 142c: stop() is the user's off action (toggle off, Stop now, Esc twice,
        # emergency stop). It clears consent because the user chose to turn FreeDive off.
        with self._lock:
            self.state["on"] = False
            self.state["consent"] = False
            self.state["whole_screen_consent"] = False
            self.state["turned_on_at"] = None
            self._write_state()
        out = {"ok": bool(res.get("ok")), "stopped": bool(res.get("stopped")),
               "confirmed": bool(res.get("confirmed")), "released": list(res.get("released") or []),
               "on": False, "message": res.get("message") or "FreeDive stopped."}
        if not res.get("ok"):
            out["error"] = res.get("error") or "FreeDive is off: the FreeDive service did not answer."
        self.log("freedive stop stopped=" + str(out["stopped"]) + " confirmed=" + str(out["confirmed"]))
        return out

    def release_input(self):
        """Release held input without changing on or consent (pass 142c)."""
        res = self._service_call("POST", "/tools/freedive_stop", {}, timeout=8)
        out = {"ok": bool(res.get("ok")), "stopped": bool(res.get("stopped")),
               "confirmed": bool(res.get("confirmed")), "released": list(res.get("released") or []),
               "on": self.enabled, "state_changed": False,
               "message": res.get("message") or "Computer action stopped. FreeDive is still on."}
        if not res.get("ok"):
            out["error"] = res.get("error") or "FreeDive is off: the FreeDive service did not answer."
        self.log("freedive release confirmed=" + str(out["confirmed"]) + " on=" + str(self.enabled))
        return out

    def emergency_stop(self, chat_id=""):
        """Stop every running computer action at once and record that the user stopped it."""
        win = self._current_window() if self.enabled else ""
        res = self.stop()
        released = list(res.get("released") or [])
        with self._lock:
            self._last_stop = {"by": "user", "at": time.time(), "reason": "emergency_stop",
                               "message": "The user pressed Emergency stop."}
            self._run_actions.clear()
            self._needs_continue.clear()
        tail = f" Released: {', '.join(r for r in released if r)}." if released else ""
        msg = "Stopped by the user: emergency stop. Every computer action stopped." + tail
        out = dict(res)
        out.update({"stopped_by_user": True, "stop_source": "user", "on": False,
                    "message": msg, "ok": True, "stopped": True})
        self._log_action(chat_id, "emergency_stop", "emergency stop pressed by the user",
                         win, True, "user_emergency_stop")
        self.log("freedive emergency stop released=" + str(released))
        return out

    def shutdown(self):
        try:
            self._service_call("POST", "/tools/freedive_stop", {}, timeout=5)
        except Exception:
            pass
        try:
            self._service_call("POST", "/admin/shutdown", {}, timeout=3)
        except Exception:
            pass
        # Pass 142c: a stop, restart, crash or helper restart must not turn FreeDive off
        # or clear consent. Keep the saved state as it is and write it back unchanged.
        with self._lock:
            self._write_state()
        # Screenshots are kept only while the chat is open and the service runs.
        self.clear_all_shots()

    # ---------- approval ----------
    def _approved_action(self, chat_id, action):
        for r in self._pending:
            if (r.get("chat_id") == chat_id and r.get("action") == action
                    and r.get("state") == "kept" and r.get("applied") is True):
                return True
        return False

    def _needs_approval(self, chat_id, action, acceptance):
        if acceptance == "auto":
            return False
        if acceptance == "ask_once":
            return not self._approved_action(chat_id, action)
        return True

    def _check_action_budget(self, chat_id, message_id):
        key = f"{chat_id}:{message_id}"
        n = int(self.actions_this_turn.get(key, 0))
        if n >= self.max_actions_per_turn:
            return False
        self.actions_this_turn[key] = n + 1
        return True

    def _note_step(self, chat_id):
        """Count one action in a row; False when the user must allow carrying on."""
        cid = str(chat_id or "")
        n = int(self._run_actions.get(cid, 0))
        if self.max_actions_in_row > 0 and n >= self.max_actions_in_row:
            self._needs_continue[cid] = True
            return False
        self._run_actions[cid] = n + 1
        return True

    def continue_chat(self, chat_id):
        cid = str(chat_id or "")
        self._run_actions[cid] = 0
        self._needs_continue.pop(cid, None)
        self._log_action(cid, "continue", "user allowed BubbaAI to carry on", "", True, "user_continue")
        self.log(f"freedive continue chat={cid}")
        return {"ok": True, "chat_id": cid, "needs_continue": False,
                "message": "Carry on allowed by the user."}

    def _step_limit_result(self, chat_id, name, detail, win):
        err = (f"step limit reached: BubbaAI did the most computer actions in a row "
               f"({self.max_actions_in_row}). BubbaAI must ask the user to carry on before more actions.")
        self._log_action(chat_id, name, detail, win, False, "step_limit", err)
        return {"ok": False, "error": err, "need_continue": True, "ask_user": True,
                "step_limit": self.max_actions_in_row}

    @staticmethod
    def _cancelled(cancel):
        return bool(cancel is not None and getattr(cancel, "is_set", lambda: False)())

    def dispatch(self, name, args, chat_id="", message_id="", acceptance="ask", project_id=None, cancel=None):
        """Run one FreeDive tool for the model. Returns a result dict (never raises).

        cancel is an optional threading.Event-like object from the turn control.
        When it is set the action does not start and the turn stops cleanly.
        """
        if self._cancelled(cancel):
            return {"ok": False, "stopped": True, "stopped_by_user": True,
                    "error": "Stopped by you before the computer action ran."}
        if name not in TOOL_NAMES:
            return {"ok": False, "error": f"unknown FreeDive tool {name}"}
        if not isinstance(args, dict):
            return {"ok": False, "error": "tool arguments must be a JSON object"}
        if not self.enabled:
            if self._last_stop and self._last_stop.get("by") == "user":
                return {"ok": False, "stopped_by_user": True, "stop_source": "user",
                        "error": ("FreeDive is off. The user stopped computer use with the emergency stop; "
                                  "the stop came from the user. Do not continue acting.")}
            return {"ok": False, "error": "FreeDive is off. Turn on the computer-use toggle in the chat first."}
        detail = self._describe(name, args)
        blob = " ".join(str(v) for v in args.values() if isinstance(v, (str, int)))
        if self.denied(blob):
            err = "blocked by the deny list: the request names a protected place."
            self._log_action(chat_id, name, detail, "", False, "refused", err)
            self._emit_usage(name, detail, False)
            return {"ok": False, "error": err}
        if name == "freedive_stop":
            # Pass 142c: the model may stop held input, but only the user turns FreeDive off.
            out = self.release_input()
            self._log_action(chat_id, "stop", "stop", "", bool(out.get("ok")), "stop")
            return out
        if name in ACTING_TOOLS and self.read_only:
            self._log_action(chat_id, name, detail, self._current_window(), False, "read_only", READ_ONLY_ERROR)
            self._emit_usage(name, detail, False)
            return {"ok": False, "error": READ_ONLY_ERROR, "read_only": True}
        win_info = self._current_window_info()
        win = str(win_info.get("title") or "")
        if self.window_blocked(win):
            self._log_action(chat_id, name, detail, win, False, "refused", WINDOW_BLOCK_ERROR)
            self._emit_usage(name, detail, False)
            return {"ok": False, "error": WINDOW_BLOCK_ERROR, "window": win, "blocked_window": True}
        # Pass 110b: built-in default window rules (by process and PID) and owner entries.
        try:
            wdec = self.guard.check_window(title=win, process=win_info.get("process") or "",
                                           pid=win_info.get("pid"), exe_path=win_info.get("exe_path") or "",
                                           elevated=bool(win_info.get("elevated")), action=name,
                                           feature="Computer Use")
            if wdec.blocked:
                out = self._guard_refusal(wdec, chat_id, name, detail, win)
                out["window"] = win
                out["blocked_window"] = True
                return out
            # Pass 110b: opening a protected path or protected program is refused before anything runs.
            if name == "freedive_open":
                target = str(args.get("target") or args.get("app") or args.get("url") or "").strip()
                if target and not target.lower().startswith(("http://", "https://")):
                    tdec = self.guard.check_action_text(target, action="open target", feature="Computer Use")
                    if not tdec.blocked:
                        tdec = self.guard.check_path(target, action="open target", feature="Computer Use", log=False) \
                            if (re.match(r"^[A-Za-z]:", target) or target.startswith("\\\\") or "\\" in target) else tdec
                    if tdec.blocked:
                        return self._guard_refusal(tdec, chat_id, name, detail, win)
                    pdec = self.guard.check_window(title="", process=target, action="open target",
                                                   feature="Computer Use", log=False)
                    if pdec.blocked:
                        self.guard.log_refusal(pdec)
                        return self._guard_refusal(pdec, chat_id, name, detail, win)
        except Exception as e:
            self.log(f"freedive guard error: {type(e).__name__}: {e}")
            err = f"Blocked by Do-Not-Touch guard: the check failed closed ({type(e).__name__}). No action was started."
            self._log_action(chat_id, name, detail, win, False, "refused", err)
            return {"ok": False, "error": err}
        if name in ACTING_TOOLS:
            if self.require_whole and not self.state.get("whole_screen_consent"):
                err = ("whole-screen consent is not on. Turn on FreeDive again and tick the "
                       "whole-screen consent line before acting.")
                self._log_action(chat_id, name, detail, win, False, "refused", err)
                self._emit_usage(name, detail, False)
                return {"ok": False, "error": err}
            if acceptance not in ACCEPTANCE_MODES:
                acceptance = "ask"
            if self._needs_approval(chat_id, name, acceptance):
                res = self._create_pending(name, args, chat_id, message_id, project_id, detail, win)
                self._log_action(chat_id, name, detail, win, False, "pending",
                                 "waiting for user approval")
                return res
        if not self._note_step(chat_id):
            return self._step_limit_result(chat_id, name, detail, win)
        if name == "freedive_screenshot" and self.min_shot_interval_s > 0:
            cid = str(chat_id or "")
            last = float(self._shot_last.get(cid, 0) or 0)
            if last and (time.time() - last) < self.min_shot_interval_s:
                wait = max(1, int(math.ceil(self.min_shot_interval_s - (time.time() - last))))
                err = f"screenshot too soon: wait {wait} s between screenshots (setting minShotIntervalS)."
                self._log_action(chat_id, name, detail, win, False, "refused", err)
                self._emit_usage(name, detail, False)
                return {"ok": False, "error": err}
        if not self._check_action_budget(chat_id, message_id):
            err = "too many FreeDive actions in this turn; send another message to continue."
            self._log_action(chat_id, name, detail, win, False, "refused", err)
            return {"ok": False, "error": err}
        if self._cancelled(cancel):
            return {"ok": False, "stopped": True, "stopped_by_user": True,
                    "error": "Stopped by you before the computer action ran."}
        res = self._service_call("POST", f"/tools/{name}", args)
        if not isinstance(res, dict):
            res = {"ok": False, "error": "FreeDive is off: the FreeDive service did not answer."}
        if self._cancelled(cancel):
            return {"ok": False, "stopped": True, "stopped_by_user": True,
                    "error": "Stopped by you; the computer action result was dropped."}
        ok = res.get("ok") is True
        if name == "freedive_screenshot" and ok and res.get("shot_id"):
            try:
                self.register_shot(str(res.get("shot_id")), chat_id)
            except Exception as e:
                self.log(f"freedive shot index error: {type(e).__name__}: {e}")
        self._log_action(chat_id, name, detail, win, ok, "allowed" if ok else "refused",
                         "" if ok else (res.get("error") or ""))
        self._emit_usage(name, detail, ok)
        res.setdefault("tool", name)
        return res

    def _create_pending(self, name, args, chat_id, message_id, project_id, detail="", window=""):
        with self._lock:
            rid = f"fd-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
            rec = {"id": rid, "tool": name, "action": name, "args": args, "chat_id": chat_id,
                   "message_id": message_id, "project_id": project_id or "", "state": "pending",
                   "applied": False, "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "detail": detail, "window": window}
            self._pending.append(rec)
            self._save_pending()
        if project_id and callable(self.record_change_hook):
            try:
                self.record_change_hook(project_id, chat_id, message_id, name, rid)
            except Exception as e:
                self.log(f"freedive change mirror error: {type(e).__name__}: {e}")
        return {"ok": True, "pending_approval": True, "tool": name, "change_id": rid,
                "note": f"{name} is waiting for your approval. Nothing was sent to FreeDive yet. Keep it to run, or Undo to drop it."}

    def keep(self, change_id):
        rec = next((r for r in self._pending if r.get("id") == change_id), None)
        if not rec:
            return {"ok": False, "error": "pending FreeDive action not found"}
        if rec.get("state") != "pending":
            return {"ok": False, "error": f"this FreeDive action is already {rec.get('state')}, so it was not kept again"}
        args = rec.get("args") or {}
        detail = rec.get("detail") or self._describe(rec.get("tool") or "", args)
        if self.denied(" ".join(str(v) for v in args.values())):
            err = "blocked by the deny list: the request names a protected place."
            self._log_action(rec.get("chat_id") or "", rec.get("tool") or "", detail, "", False, "refused", err)
            return {"ok": False, "error": err}
        if rec.get("tool") in ACTING_TOOLS and self.read_only:
            self._log_action(rec.get("chat_id") or "", rec.get("tool") or "", detail, "", False,
                             "read_only", READ_ONLY_ERROR)
            return {"ok": False, "error": READ_ONLY_ERROR, "read_only": True}
        win_info = self._current_window_info()
        win = str(win_info.get("title") or "")
        if self.window_blocked(win):
            self._log_action(rec.get("chat_id") or "", rec.get("tool") or "", detail, win, False,
                             "refused", WINDOW_BLOCK_ERROR)
            return {"ok": False, "error": WINDOW_BLOCK_ERROR, "window": win}
        try:
            wdec = self.guard.check_window(title=win, process=win_info.get("process") or "",
                                           pid=win_info.get("pid"), exe_path=win_info.get("exe_path") or "",
                                           elevated=bool(win_info.get("elevated")),
                                           action=rec.get("tool") or "window action",
                                           feature="Computer Use")
            if wdec.blocked:
                out = self._guard_refusal(wdec, rec.get("chat_id") or "", rec.get("tool") or "", detail, win)
                out["window"] = win
                return out
            if rec.get("tool") == "freedive_open":
                target = str(args.get("target") or args.get("app") or args.get("url") or "").strip()
                if target and not target.lower().startswith(("http://", "https://")):
                    tdec = self.guard.check_action_text(target, action="open target", feature="Computer Use")
                    if tdec.blocked:
                        return self._guard_refusal(tdec, rec.get("chat_id") or "", rec.get("tool") or "", detail, win)
        except Exception as e:
            self.log(f"freedive guard error: {type(e).__name__}: {e}")
            err = f"Blocked by Do-Not-Touch guard: the check failed closed ({type(e).__name__}). No action was started."
            return {"ok": False, "error": err}
        if not self._note_step(rec.get("chat_id") or ""):
            return self._step_limit_result(rec.get("chat_id") or "", rec.get("tool") or "", detail, win)
        res = self._service_call("POST", f"/tools/{rec['tool']}", args)
        if res.get("ok") is True:
            rec["state"] = "kept"
            rec["applied"] = True
            rec["kept"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self._save_pending()
            self._log_action(rec.get("chat_id") or "", rec.get("tool") or "", detail, win, True,
                             "kept_by_user")
            self._emit_usage(rec.get("tool") or "", detail, True)
            self.log(f"freedive keep id={change_id} tool={rec['tool']}")
            if rec.get("project_id") and callable(self.mark_change_hook):
                try:
                    self.mark_change_hook(rec["project_id"], change_id, "kept")
                except Exception:
                    pass
            return {"ok": True, "result": res, "change": self.public_pending(rec)}
        self._log_action(rec.get("chat_id") or "", rec.get("tool") or "", detail, win, False, "refused",
                         res.get("error") or "FreeDive did not run the action.")
        return {"ok": False, "error": res.get("error") or "FreeDive did not run the action."}

    def undo(self, change_id):
        rec = next((r for r in self._pending if r.get("id") == change_id), None)
        if not rec:
            return {"ok": False, "error": "pending FreeDive action not found"}
        if rec.get("state") != "pending":
            return {"ok": False, "error": f"this FreeDive action is already {rec.get('state')}, so it cannot be undone"}
        rec["state"] = "undone"
        rec["applied"] = False
        rec["undone"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self._save_pending()
        detail = rec.get("detail") or self._describe(rec.get("tool") or "", rec.get("args") or {})
        self._log_action(rec.get("chat_id") or "", rec.get("tool") or "", detail, rec.get("window") or "",
                         False, "denied_by_user")
        self._emit_usage(rec.get("tool") or "", detail, False)
        self.log(f"freedive undo id={change_id} tool={rec['tool']}")
        if rec.get("project_id") and callable(self.mark_change_hook):
            try:
                self.mark_change_hook(rec["project_id"], change_id, "undone")
            except Exception:
                pass
        return {"ok": True, "undone": 1, "change": self.public_pending(rec)}

    @staticmethod
    def public_pending(rec):
        return {"id": rec.get("id"), "project_id": rec.get("project_id") or "", "chat_id": rec.get("chat_id"),
                "message_id": rec.get("message_id"), "path": rec.get("tool"), "kind": "freedive",
                "tool": "freedive", "state": rec.get("state"), "action": rec.get("action"),
                "tool_name": rec.get("tool"), "createdAt": rec.get("created"), "snapshots": False,
                "applied": bool(rec.get("applied")), "added": 0, "removed": 0}

    def pending_for_message(self, message_id):
        return [self.public_pending(r) for r in self._pending if r.get("message_id") == message_id]


def _is_shipped_freedive_config(root, config_path):
    """Pass 142o: True only when config_path is the shipped config/freedive.json."""
    try:
        return Path(config_path).resolve() == (Path(root) / "config" / "freedive.json").resolve()
    except Exception:
        return False


def _empty_scope_file(folder):
    """Pass 142o: write an empty scope file under folder and return its path."""
    path = Path(folder) / "computer-scope-empty.json"
    try:
        if not path.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"drives": [], "folders": [], "paths": [], "windows": []},
                                       indent=2) + "\n", encoding="utf-8")
    except Exception:
        pass
    return path
