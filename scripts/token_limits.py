#!/usr/bin/env python3
"""Pass 105b: token limit catch and saved resume state.

A token limit is optional. Empty or None means OFF: there is no token limit
at all. A limit is set per chat, per agent or per mission and is stored under
website/data/usage/limits.json.

When the limit is reached the turn pauses and offers four choices:
  continue     raise the limit and carry on
  switch_model switch to another model and carry on
  use_bubba    continue with Bubba (the model's true top level plus our extras)
  save_state   save goal, done, in progress, next step and to-do list to memory
               so a later "continue" resumes on any model, even after a restart.

Numbers used are always reported: limit, prompt tokens, completion tokens,
total tokens and remaining tokens.
"""
import json
import os
import threading
from datetime import datetime
from pathlib import Path

LIMIT_CHOICES = (
    {"id": "continue", "label": "Continue", "hint": "Raise the limit and carry on."},
    {"id": "switch_model", "label": "Switch to another model", "hint": "Pick another model and carry on."},
    {"id": "use_bubba", "label": "Use Bubba to continue", "hint": "Run the model's true top level plus our extras."},
    {"id": "save_state", "label": "Save current state until I resume",
     "hint": "Save the goal, work done, work in progress, next step and to-do list."},
)
SCOPES = ("chat", "agent", "mission")


def normalize_limit(value, field="Token limit"):
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a whole number of 1 or more, or empty for no limit")
    if isinstance(value, str):
        s = value.strip()
        if s == "":
            return None
        try:
            value = int(s)
        except ValueError:
            raise ValueError(f"{field} must be a whole number of 1 or more, or empty for no limit")
    if not isinstance(value, int) or value < 1:
        raise ValueError(f"{field} must be a whole number of 1 or more, or empty for no limit")
    return int(value)


def _now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


class LimitStore:
    """Per chat, per agent and per mission token limits plus saved resume state."""

    def __init__(self, data_dir):
        self.base = Path(data_dir) / "usage"
        self.file = self.base / "limits.json"
        self.state_file = self.base / "resume_state.json"
        self._lock = threading.Lock()

    def _read(self, path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, path)

    @staticmethod
    def _key(scope, ident):
        if scope not in SCOPES:
            raise ValueError("scope must be one of: " + ", ".join(SCOPES))
        ident = str(ident or "").strip()
        if not ident:
            raise ValueError("an id is required for a token limit")
        return f"{scope}:{ident}"

    def get(self, scope, ident):
        with self._lock:
            data = self._read(self.file)
        val = data.get(self._key(scope, ident))
        return val if isinstance(val, int) and not isinstance(val, bool) and val >= 1 else None

    def set(self, scope, ident, limit):
        lim = normalize_limit(limit)
        key = self._key(scope, ident)
        with self._lock:
            data = self._read(self.file)
            if lim is None:
                data.pop(key, None)
            else:
                data[key] = lim
            self._write(self.file, data)
        return {"ok": True, "scope": scope, "id": str(ident), "token_limit": lim}

    def all_limits(self):
        with self._lock:
            return self._read(self.file)

    # ---------- saved state ----------
    @staticmethod
    def build_state(goal="", done=None, in_progress="", next_step="", todo=None, **extra):
        state = {
            "goal": str(goal or "").strip(),
            "done": [str(x) for x in (done or []) if str(x).strip()] if isinstance(done, list)
            else ([str(done)] if done else []),
            "in_progress": str(in_progress or "").strip(),
            "next": str(next_step or extra.get("next") or "").strip(),
            "todo": [str(x) for x in (todo or []) if str(x).strip()] if isinstance(todo, list)
            else ([str(todo)] if todo else []),
            "created": _now(),
        }
        for k in ("model", "reasoning", "limit", "tokens_used", "chat_id", "project_id", "tab"):
            if extra.get(k) not in (None, ""):
                state[k] = extra[k]
        return state

    def save_state(self, tab, chat_id, state):
        key = f"{str(tab or 'chat')}:{str(chat_id or 'latest')}"
        with self._lock:
            data = self._read(self.state_file)
            data[key] = state
            data[f"{str(tab or 'chat')}:latest"] = state
            self._write(self.state_file, data)
        return {"ok": True, "saved": True, "key": key, "state": state,
                "note": "Saved current state. Send continue later to resume on any model."}

    def load_state(self, tab, chat_id=None):
        data = self._read(self.state_file)
        t = str(tab or "chat")
        if chat_id:
            st = data.get(f"{t}:{chat_id}")
            if isinstance(st, dict):
                return st
        st = data.get(f"{t}:latest")
        return st if isinstance(st, dict) else None

    def pop_state(self, tab, chat_id=None):
        data = self._read(self.state_file)
        t = str(tab or "chat")
        keys = []
        if chat_id:
            keys.append(f"{t}:{chat_id}")
        keys.append(f"{t}:latest")
        found = None
        with self._lock:
            data = self._read(self.state_file)
            for key in keys:
                if isinstance(data.get(key), dict):
                    found = data[key]
                    data.pop(key, None)
            if found is not None:
                self._write(self.state_file, data)
        return found


def check_limit(limit, spent_total, prompt_tokens=0, completion_tokens=0):
    """Return pause info when the limit is set and reached, else None."""
    if limit is None:
        return None
    total = int(spent_total or 0)
    if total < int(limit):
        return None
    return {
        "active": True,
        "limit": int(limit),
        "used": total,
        "prompt_tokens": int(prompt_tokens or 0),
        "completion_tokens": int(completion_tokens or 0),
        "remaining": 0,
        "choices": [dict(c) for c in LIMIT_CHOICES],
        "message": (f"Token limit reached: used {total} of {limit} tokens "
                    f"(prompt {int(prompt_tokens or 0)}, completion {int(completion_tokens or 0)}). "
                    "The turn is paused until you choose."),
    }


def describe_resume(state):
    if not isinstance(state, dict):
        return ""
    parts = [f"Resumed saved work. Goal: {state.get('goal') or '(none)'}."]
    done = state.get("done") or []
    parts.append("Done: " + ("; ".join(done) if done else "(nothing yet)") + ".")
    parts.append(f"In progress: {state.get('in_progress') or '(nothing)'}.")
    parts.append(f"Next: {state.get('next') or '(not set)'}.")
    todo = state.get("todo") or []
    parts.append("To-do: " + ("; ".join(todo) if todo else "(empty)") + ".")
    if state.get("model"):
        parts.append(f"Saved on model {state['model']}.")
    return " ".join(parts)


def build_state(goal="", done=None, in_progress="", next_step="", todo=None, **extra):
    return LimitStore.build_state(goal, done, in_progress, next_step, todo, **extra)


def pause_context(goal, done=None, in_progress="", next_step="", todo=None, **extra):
    out = {"goal": goal, "done": list(done or []), "in_progress": in_progress,
           "next": next_step, "todo": list(todo or [])}
    for k in ("model", "reasoning", "limit", "tokens_used", "chat_id", "project_id", "tab"):
        if extra.get(k) not in (None, ""):
            out[k] = extra[k]
    return out
