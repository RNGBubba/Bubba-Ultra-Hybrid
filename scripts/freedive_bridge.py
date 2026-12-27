#!/usr/bin/env python3
"""FreeDive bridge for the website: toggle state, consent, deny list, approval.

A small stdlib client that the website service embeds. It owns:
- the off-by-default toggle state (never saved on across a restart);
- the every-time consent record and the separate whole-screen consent line;
- the user deny list loaded at run time from config/freedive.json (empty by default);
- approval through the existing ask / ask_once / auto modes (pending actions
  wait in the change log; Keep sends the action, Undo drops it);
- calls to the loopback FreeDive service with its per-run token.

It also keeps a clean hook for the later pass that will let FreeDive act as an
orchestrator (take a goal, split it and delegate to agents).
"""
import json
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

ROOT = Path(__file__).resolve().parent.parent
ACTING_TOOLS = ("freedive_click", "freedive_type", "freedive_key", "freedive_open")
SAFE_TOOLS = ("freedive_screenshot", "freedive_stop")
TOOL_NAMES = ACTING_TOOLS + SAFE_TOOLS
ACCEPTANCE_MODES = ("ask", "ask_once", "auto")
SWITCH_TEXT = "Computer use is on (FreeDive). It can see your screen, move the mouse and type. Press Esc twice or click Stop."
WHOLE_SCREEN_LINE = ("Whole-screen use (drive mode): let FreeDive use the real mouse and keyboard anywhere on the screen. "
                     "I agree to this too.")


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
        self.install_home = _rel(self.config.get("installHome") or "tools/freedive", self.root)
        self.python_exe = _rel(self.config.get("pythonExe") or "tools/freedive/vendor/venv/python.exe", self.root)
        self.helper_script = _rel(self.config.get("helperScript") or "scripts/freedive_helper.py", self.root)
        self.deny_file = _rel(self.config.get("denyListFile") or "config/computer-scope.json", self.root)
        self.fd_dir = self.data_dir / "freedive"
        self.fd_dir.mkdir(parents=True, exist_ok=True)
        self.service_dir = _rel(self.config.get("dataDir") or "data/freedive", self.root)
        self.service_dir.mkdir(parents=True, exist_ok=True)
        self.shots_dir = _rel(self.config.get("shotsDir") or "data/freedive/shots", self.root)
        self.shots_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.fd_dir / "state.json"
        self.pending_file = self.fd_dir / "pending.json"
        self.browser_path = self._resolve_browser()
        self.runtime_ready = (self.python_exe.is_file() and self.helper_script.is_file()
                              and self.install_home.is_dir() and bool(self.browser_path))
        self.service_url = None
        self.actions_this_turn = {}
        self.max_actions_per_turn = int(self.config.get("maxActionsPerTurn", 12))
        self.call_timeout_s = float(self.config.get("callTimeoutS", 12))
        self.require_whole = bool(self.config.get("requireWholeScreenConsent", True))
        self._lock = threading.Lock()
        # Off by default on every start; never read a saved "on".
        self.state = {"on": False, "whole_screen_consent": False, "model": "auto",
                      "turned_on_at": None, "consent": False}
        self._write_state()
        self._pending = self._load_pending()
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

    def _write_state(self):
        try:
            self.state_file.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
        except Exception:
            pass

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

    def _deny_files(self):
        # The user list plus an optional owner-private list if it exists on this PC.
        files = [self.deny_file]
        extra = _rel("private/computer-scope.json", self.root)
        try:
            if extra.is_file() and extra.resolve() != self.deny_file.resolve():
                files.append(extra)
        except Exception:
            pass
        return files

    def load_deny(self):
        out = {"drives": [], "folders": [], "paths": []}
        for path in self._deny_files():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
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

    def scope_state(self):
        deny = self.load_deny()
        names = [Path(p).name or p for p in deny.get("paths") or []] or list(deny.get("folders") or [])
        for n in deny.get("folders") or []:
            if n not in names:
                names.append(n)
        return {
            "ok": True,
            "loaded": bool(deny.get("drives") or deny.get("folders") or deny.get("paths")),
            "static": ("Scope rule: FreeDive must not touch the places in your deny list for this PC. "
                       "The list is shown when the page connects to the local server."),
            "places": names,
            "drives": len(deny.get("drives") or []),
            "note": ("This site refuses any request that names these places. FreeDive itself has no folder lock, "
                     "so this is a rule, not a guarantee."),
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

    # ---------- public state / toggle / stop ----------
    def state_public(self):
        port, _token = self._service_target()
        return {
            "ok": True, "on": self.enabled, "consent": bool(self.state.get("consent")),
            "whole_screen_consent": bool(self.state.get("whole_screen_consent")),
            "model": self.state.get("model") or "auto",
            "installed": bool(self.runtime_ready), "service_online": self.service_online(),
            "service_port": port, "turned_on_at": self.state.get("turned_on_at"),
            "banner": SWITCH_TEXT, "whole_screen_line": WHOLE_SCREEN_LINE,
            "deny_loaded": any(self.load_deny().get(k) for k in ("drives", "folders", "paths")),
            "orchestrator_hook": "reserved for a later pass",
            "tools": list(TOOL_NAMES),
        }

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

    def shutdown(self):
        try:
            self._service_call("POST", "/tools/freedive_stop", {}, timeout=5)
        except Exception:
            pass
        try:
            self._service_call("POST", "/admin/shutdown", {}, timeout=3)
        except Exception:
            pass
        with self._lock:
            self.state["on"] = False
            self.state["consent"] = False
            self.state["whole_screen_consent"] = False
            self._write_state()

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

    def dispatch(self, name, args, chat_id="", message_id="", acceptance="ask", project_id=None):
        """Run one FreeDive tool for the model. Returns a result dict (never raises)."""
        if name not in TOOL_NAMES:
            return {"ok": False, "error": f"unknown FreeDive tool {name}"}
        if not self.enabled:
            return {"ok": False, "error": "FreeDive is off. Turn on the computer-use toggle in the chat first."}
        if not isinstance(args, dict):
            return {"ok": False, "error": "tool arguments must be a JSON object"}
        blob = " ".join(str(v) for v in args.values() if isinstance(v, (str, int)))
        if self.denied(blob):
            return {"ok": False, "error": "blocked by the deny list: the request names a protected place."}
        if name == "freedive_stop":
            return self.stop()
        if name in ACTING_TOOLS:
            if self.require_whole and not self.state.get("whole_screen_consent"):
                return {"ok": False, "error": ("whole-screen consent is not on. Turn on FreeDive again and tick the "
                                               "whole-screen consent line before acting.")}
            if acceptance not in ACCEPTANCE_MODES:
                acceptance = "ask"
            if self._needs_approval(chat_id, name, acceptance):
                return self._create_pending(name, args, chat_id, message_id, project_id)
        if not self._check_action_budget(chat_id, message_id):
            return {"ok": False, "error": "too many FreeDive actions in this turn; send another message to continue."}
        res = self._service_call("POST", f"/tools/{name}", args)
        if not isinstance(res, dict):
            res = {"ok": False, "error": "FreeDive is off: the FreeDive service did not answer."}
        res.setdefault("tool", name)
        return res

    def _create_pending(self, name, args, chat_id, message_id, project_id):
        with self._lock:
            rid = f"fd-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
            rec = {"id": rid, "tool": name, "action": name, "args": args, "chat_id": chat_id,
                   "message_id": message_id, "project_id": project_id or "", "state": "pending",
                   "applied": False, "created": time.strftime("%Y-%m-%d %H:%M:%S")}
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
        if self.denied(" ".join(str(v) for v in (rec.get("args") or {}).values())):
            return {"ok": False, "error": "blocked by the deny list: the request names a protected place."}
        res = self._service_call("POST", f"/tools/{rec['tool']}", rec.get("args") or {})
        if res.get("ok") is True:
            rec["state"] = "kept"
            rec["applied"] = True
            rec["kept"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self._save_pending()
            self.log(f"freedive keep id={change_id} tool={rec['tool']}")
            if rec.get("project_id") and callable(self.mark_change_hook):
                try:
                    self.mark_change_hook(rec["project_id"], change_id, "kept")
                except Exception:
                    pass
            return {"ok": True, "result": res, "change": self.public_pending(rec)}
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
