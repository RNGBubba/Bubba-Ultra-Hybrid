#!/usr/bin/env python3
"""Pass 100b: long coding missions owned by the website service.

A mission is one goal the model works through over many steps. The server keeps
one record per mission under website/data/coding/missions/<project id>/ plus an
append-only event log and a checkpoint file. A server-side worker thread runs the
mission step by step through WebsiteService.coding_chat (the same loop and file
tools as POST /api/coding/chat). One mission at a time per project, and one
mission at a time on the machine through the shared GPU/service lock.

Files (never served by the website):
  <mission id>.json             mission record (goal, plan, status, counters, resume prompt)
  <mission id>.events.jsonl     append-only event log (one JSON object per line)
  <mission id>.checkpoint.json  plan, progress and last good state after a passing check

Statuses: queued, planning, running, paused, waiting_user, verifying, done, failed, cancelled.
Done only when a check step passes; the log shows "claimed done" and "verified done" as two lines.
"""
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime
from pathlib import Path

import coding_workspace as cw

STATUSES = ("queued", "planning", "running", "paused", "waiting_user", "verifying",
            "done", "failed", "cancelled")
ACTIVE_STATUSES = ("queued", "planning", "running", "paused", "waiting_user", "verifying")
FINISHED_STATUSES = ("done", "failed", "cancelled")
CLAIM_RE = re.compile(r"\b(done|complete|completed|finished|all set)\b", re.I)
CHECK_PASS = "CHECK: PASS"
CHECK_FAIL = "CHECK: FAIL"
PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
GOAL_MAX_CHARS = 8000
PLAN_MAX_STEPS = 40
EVENTS_VIEW = 60


def _now_iso():
    return datetime.now().isoformat(timespec="seconds")


def _now_iso_us():
    # Pass 102: microsecond timestamps keep same-second missions in true order.
    return datetime.now().isoformat(timespec="microseconds")


def _atomic_write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}-{secrets.token_hex(3)}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(str(tmp), str(path))


def _read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def parse_plan_text(text, limit=PLAN_MAX_STEPS):
    """Read step titles from a model plan reply. Returns a list of step dicts."""
    titles = []
    raw = str(text or "")
    start = raw.find("[")
    end = raw.rfind("]")
    if start >= 0 and end > start:
        try:
            arr = json.loads(raw[start:end + 1])
            if isinstance(arr, list):
                for item in arr:
                    if isinstance(item, str) and item.strip():
                        titles.append(item.strip())
                    elif isinstance(item, dict):
                        t = item.get("title") or item.get("step") or item.get("name")
                        if isinstance(t, str) and t.strip():
                            titles.append(t.strip())
        except Exception:
            titles = []
    if not titles:
        for line in raw.splitlines():
            m = re.match(r"^\s*(?:\d+[.)]|[-*])\s+(.{2,200})$", line)
            if m:
                title = m.group(1).strip()
                if len(title) >= 2:
                    titles.append(title)
    titles = [t for t in titles if t][:limit]
    if not titles:
        titles = ["Work on the goal", "Check the goal is complete"]
    if not re.search(r"\b(check|verify)\b", titles[-1], re.I):
        titles.append("Check the goal is complete")
    plan = []
    for i, title in enumerate(titles):
        kind = "check" if i == len(titles) - 1 else "work"
        plan.append({"index": i, "title": title, "kind": kind, "state": "pending",
                     "rounds": 0, "elapsed_s": 0.0, "note": ""})
    return plan


def parse_check_reply(text):
    """Return (passed, reason) for a check step reply."""
    raw = str(text or "")
    up = raw.upper()
    if CHECK_PASS in up and CHECK_FAIL not in up:
        return True, ""
    if CHECK_FAIL in up:
        idx = up.find(CHECK_FAIL)
        reason = raw[idx + len(CHECK_FAIL):].strip().lstrip(":").strip()
        return False, reason[:400] or "the check replied with a fail line"
    return False, ("the check reply had no CHECK: PASS line: "
                   + (raw.strip().replace("\n", " ")[:300] or "(empty reply)"))


class CodingMissionService:
    """Job store, worker and controls for long coding missions (pass 100b)."""

    def __init__(self, data_dir, workspace, chat_fn, gpu_acquire=None, gpu_release=None,
                 log=None, allowed_models=None, soft_cap=None, extra_steps=None, hard_cap=None,
                 call_timeout_s=None, max_seconds=None, poll_s=None):
        self.workspace = workspace
        self.chat_fn = chat_fn
        self.gpu_acquire = gpu_acquire or (lambda owner: (True, ""))
        self.gpu_release = gpu_release or (lambda owner: None)
        self.log_fn = log or (lambda msg: None)
        self.allowed_models = list(allowed_models or [])
        self.base = Path(data_dir) / "coding" / "missions"
        self.soft_cap = int(cw.MISSION_SOFT_CAP_STEPS if soft_cap is None else soft_cap)
        self.extra_steps = int(cw.MISSION_EXTRA_STEPS if extra_steps is None else extra_steps)
        self.hard_cap = int(cw.MISSION_HARD_CAP_STEPS if hard_cap is None else hard_cap)
        self.call_timeout_s = float(cw.MISSION_CALL_TIMEOUT_S if call_timeout_s is None else call_timeout_s)
        self.max_seconds = float(cw.MISSION_MAX_SECONDS if max_seconds is None else max_seconds)
        self.poll_s = float(cw.MISSION_POLL_S if poll_s is None else poll_s)
        self._lock = threading.RLock()
        self._threads = {}
        self._closed = False
        self._recover_on_start()

    # ---------- store helpers ----------

    def _log(self, msg):
        try:
            self.log_fn(msg)
        except Exception:
            pass

    def _check_pid(self, pid):
        if not isinstance(pid, str) or not pid.strip():
            raise ValueError("project_id is required")
        pid = pid.strip()
        if not PROJECT_ID_RE.match(pid):
            raise ValueError("project_id is not valid")
        return pid

    def _proj_dir(self, pid):
        return self.base / self._check_pid(pid)

    def _record_path(self, pid, mid):
        return self._proj_dir(pid) / f"{mid}.json"

    def _events_path(self, pid, mid):
        return self._proj_dir(pid) / f"{mid}.events.jsonl"

    def _checkpoint_path(self, pid, mid):
        return self._proj_dir(pid) / f"{mid}.checkpoint.json"

    def _read_record(self, pid, mid):
        if (not isinstance(mid, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", mid)
                or ".." in mid):
            raise ValueError("mission_id is not valid")
        rec = _read_json(self._record_path(pid, mid))
        if not isinstance(rec, dict) or rec.get("id") != mid:
            raise ValueError(f"mission not found: {mid}")
        return rec

    def _write_record(self, rec):
        rec["updated"] = _now_iso()
        _atomic_write_json(self._record_path(rec["project_id"], rec["id"]), rec)

    def _all_records(self):
        out = []
        if not self.base.is_dir():
            return out
        for pdir in sorted(self.base.iterdir()):
            if not pdir.is_dir():
                continue
            for path in sorted(pdir.glob("*.json")):
                if path.name.endswith(".checkpoint.json"):
                    continue
                rec = _read_json(path)
                if isinstance(rec, dict) and rec.get("id") and rec.get("project_id"):
                    out.append(rec)
                elif rec is None:
                    self._log(f"mission record is unreadable and was skipped: {path}")
        return out

    def _project_records(self, pid):
        pdir = self._proj_dir(pid)
        out = []
        if not pdir.is_dir():
            return out
        for path in sorted(pdir.glob("*.json")):
            if path.name.endswith(".checkpoint.json"):
                continue
            rec = _read_json(path)
            if isinstance(rec, dict) and rec.get("id") and rec.get("project_id") == pid:
                out.append(rec)
            elif rec is None:
                self._log(f"mission record is unreadable and was skipped: {path}")
        out.sort(key=lambda r: (r.get("created") or "", r.get("id") or ""))
        return out

    def _latest_record(self, pid):
        recs = self._project_records(pid)
        return recs[-1] if recs else None

    def _resolve(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        pid = self._check_pid(body.get("project_id"))
        self.workspace.project_record(pid)
        mid = body.get("mission_id")
        if mid not in (None, ""):
            rec = self._read_record(pid, mid)
        else:
            rec = self._latest_record(pid)
            if rec is None:
                raise ValueError("there is no mission for this project")
        return pid, rec["id"]

    def _events(self, pid, mid, limit=EVENTS_VIEW):
        path = self._events_path(pid, mid)
        if not path.is_file():
            return []
        rows = []
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except Exception:
            return []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            if isinstance(ev, dict):
                rows.append(ev)
        return rows[-limit:] if limit else rows

    def _append_event(self, rec, typ, text, **extra):
        ev = {"ts": _now_iso(), "mission_id": rec["id"], "project_id": rec["project_id"],
              "type": typ, "text": text}
        for k, v in extra.items():
            if v is not None:
                ev[k] = v
        path = self._events_path(rec["project_id"], rec["id"])
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
        self._log(f"mission {rec['project_id']}/{rec['id']} {typ}: {text}")
        return ev

    def _read_checkpoint(self, pid, mid):
        cp = _read_json(self._checkpoint_path(pid, mid))
        return cp if isinstance(cp, dict) else None

    def _write_checkpoint(self, rec, last_good_state):
        cp = {
            "mission_id": rec["id"], "project_id": rec["project_id"], "saved_at": _now_iso(),
            "plan": json.loads(json.dumps(rec.get("plan") or [])),
            "current_step": rec.get("current", -1),
            "steps_used": rec.get("steps_used", 0),
            "counters": dict(rec.get("counters") or {}),
            "pending_changes": list(rec.get("pending_changes") or []),
            "resume_prompt": rec.get("resume_prompt") or "",
            "last_good_state": last_good_state,
        }
        _atomic_write_json(self._checkpoint_path(rec["project_id"], rec["id"]), cp)
        return cp

    def _public(self, rec, with_events=False):
        pid, mid = rec["project_id"], rec["id"]
        counters = dict(rec.get("counters") or {})
        plan = json.loads(json.dumps(rec.get("plan") or []))
        for step in plan:
            if isinstance(step, dict):
                step["elapsed_s"] = round(float(step.get("elapsed_s") or 0.0), 2)
                step["rounds"] = int(step.get("rounds") or 0)
        out = {
            "id": mid, "project_id": pid, "goal": rec.get("goal") or "",
            "plan": plan,
            "current": rec.get("current", -1), "status": rec.get("status") or "queued",
            "created": rec.get("created"), "updated": rec.get("updated"),
            "model": rec.get("model"), "thinking": rec.get("thinking"),
            "acceptance": rec.get("acceptance"),
            "steps_used": rec.get("steps_used", 0),
            "rounds_used": counters.get("rounds_used", 0),
            "wall_time_s": round(float(counters.get("wall_time_s", 0.0)), 3),
            "actions_applied": counters.get("actions_applied", 0),
            "counters": {"rounds_used": counters.get("rounds_used", 0),
                         "wall_time_s": round(float(counters.get("wall_time_s", 0.0)), 3),
                         "actions_applied": counters.get("actions_applied", 0)},
            "resume_prompt": rec.get("resume_prompt") or "",
            "pause_requested": bool(rec.get("pause_requested")),
            "stop_requested": bool(rec.get("stop_requested")),
            "pending_changes": list(rec.get("pending_changes") or []),
            "last_error": rec.get("last_error"),
            "checkpoint_saved": self._checkpoint_path(pid, mid).is_file(),
            "caps": {"soft_steps": self.soft_cap, "extra_steps": self.extra_steps,
                     "hard_steps": self.hard_cap, "call_timeout_s": self.call_timeout_s,
                     "max_seconds": self.max_seconds},
        }
        if with_events:
            out["events"] = self._events(pid, mid)
        return out

    def _recover_on_start(self):
        """On service start, any mission that was running becomes paused with a plain note."""
        with self._lock:
            for rec in self._all_records():
                if rec.get("status") in ("queued", "planning", "running", "waiting_user", "verifying"):
                    old = rec.get("status")
                    rec["status"] = "paused"
                    rec["pause_requested"] = False
                    rec["stop_requested"] = False
                    self._append_event(
                        rec, "restart",
                        "Service restart: this mission was " + str(old)
                        + " when the service stopped, so it is now paused. "
                          "Nothing is running in the background. Press Resume to carry on from the last checkpoint.")
                    self._write_record(rec)
                    self._log(f"mission restart recovery {rec['project_id']}/{rec['id']} {old} -> paused")

    # ---------- public actions ----------

    def start(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        pid = self._check_pid(body.get("project_id"))
        self.workspace.project_record(pid)
        goal = body.get("goal")
        if not isinstance(goal, str) or not goal.strip():
            raise ValueError("goal is required: type the mission goal first")
        goal = goal.strip()
        if len(goal) > GOAL_MAX_CHARS:
            raise ValueError(f"goal is too long (max {GOAL_MAX_CHARS} chars)")
        model = str(body.get("model") or "auto").strip() or "auto"
        if model != "auto" and self.allowed_models and model not in self.allowed_models:
            raise ValueError(f"model {model!r} is not in the website chat_models list: "
                             f"use auto or one of: {', '.join(self.allowed_models)}")
        acceptance = body.get("acceptance")
        if acceptance in (None, ""):
            acceptance = cw.DEFAULT_ACCEPTANCE_MODE
        if not isinstance(acceptance, str) or acceptance.strip().lower() not in cw.ACCEPTANCE_MODES:
            raise ValueError("acceptance must be one of: " + ", ".join(cw.ACCEPTANCE_MODES))
        acceptance = acceptance.strip().lower()
        thinking = body.get("thinking")
        if thinking in (None, ""):
            thinking = cw.DEFAULT_THINKING_MODE
        if not isinstance(thinking, str) or thinking.strip().lower() not in cw.THINKING_TIERS:
            raise ValueError("thinking must be one of: " + ", ".join(cw.THINKING_TIERS))
        thinking = thinking.strip().lower()
        with self._lock:
            if self._closed:
                raise ValueError("The website is shutting down; no mission started.")
            for rec in self._project_records(pid):
                if rec.get("status") in ACTIVE_STATUSES:
                    raise ValueError(
                        f"A mission is already active for this project ({rec['id']}, status {rec.get('status')}). "
                        "Stop it or finish it first; one mission at a time per project.")
            mid = f"m-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
            rec = {
                "id": mid, "project_id": pid, "goal": goal, "plan": [], "current": -1,
                "status": "queued", "created": _now_iso_us(), "updated": _now_iso(),
                "model": model, "thinking": thinking, "acceptance": acceptance,
                "subagent": str(body.get("subagent") or ""),
                "skills": [s for s in (body.get("skills") or [])
                           if isinstance(s, str) and s.strip()][:20]
                if isinstance(body.get("skills"), list) else [],
                "counters": {"rounds_used": 0, "wall_time_s": 0.0, "actions_applied": 0},
                "steps_used": 0, "resume_prompt": "", "pending_changes": [],
                "pause_requested": False, "stop_requested": False, "soft_noted": False,
                "chat_id": f"mission-{mid}", "last_error": None, "last_good_state": {},
            }
            self._write_record(rec)
            self._append_event(rec, "created",
                               f"Mission created for project {pid} with goal: {goal[:200]}")
            self._spawn(pid, mid)
            return {"ok": True, "project_id": pid, "mission": self._public(rec)}

    def state(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        pid = self._check_pid(body.get("project_id"))
        self.workspace.project_record(pid)
        with self._lock:
            recs = self._project_records(pid)
            latest = recs[-1] if recs else None
            finished = sum(1 for r in recs if r.get("status") in FINISHED_STATUSES)
            mission = self._public(latest, with_events=True) if latest else None
            return {"ok": True, "project_id": pid, "mission": mission,
                    "events": (mission.get("events") if mission else []),
                    "finished_count": finished, "mission_count": len(recs),
                    "queue_note": ("One mission at a time on the machine. A mission started while "
                                   "another runs waits as queued and holds the shared GPU/service lock.")}

    def pause(self, body):
        pid, mid = self._resolve(body)
        with self._lock:
            rec = self._read_record(pid, mid)
            st = rec.get("status")
            if st in FINISHED_STATUSES:
                raise ValueError(f"Mission is already {st}; it cannot be paused.")
            if st == "paused":
                return {"ok": True, "project_id": pid, "mission": self._public(rec, with_events=True)}
            rec["pause_requested"] = True
            self._append_event(rec, "pause_requested",
                               "Pause requested: it takes effect at the end of the current step, never mid-write.")
            self._write_record(rec)
            if not self._thread_alive(mid):
                rec["status"] = "paused"
                rec["pause_requested"] = False
                self._append_event(rec, "pause", "Mission paused. No work is running; press Resume to carry on from the last checkpoint.")
                self._write_record(rec)
            return {"ok": True, "project_id": pid, "mission": self._public(rec, with_events=True)}

    def stop(self, body):
        pid, mid = self._resolve(body)
        with self._lock:
            rec = self._read_record(pid, mid)
            st = rec.get("status")
            if st in FINISHED_STATUSES:
                raise ValueError(f"Mission is already {st}; it cannot be stopped again.")
            rec["stop_requested"] = True
            rec["pause_requested"] = False
            self._append_event(rec, "stop_requested",
                               "Stop requested: it takes effect at the end of the current step, never mid-write; "
                               "completed work is kept.")
            self._write_record(rec)
            if not self._thread_alive(mid):
                rec["status"] = "cancelled"
                self._append_event(rec, "stop", "Mission cancelled. Completed steps and kept files are kept.")
                self._write_record(rec)
                self.gpu_release(f"coding-mission:{mid}")
            return {"ok": True, "project_id": pid, "mission": self._public(rec, with_events=True)}

    def resume(self, body):
        pid, mid = self._resolve(body)
        with self._lock:
            if self._closed:
                raise ValueError("The website is shutting down; no mission resumed.")
            rec = self._read_record(pid, mid)
            st = rec.get("status")
            if st not in ("paused", "failed"):
                raise ValueError(f"Mission can be resumed only when it is paused or failed, not {st}.")
            if self._thread_alive(mid):
                raise ValueError("The mission worker is still running; wait until it stops, then try again.")
            cp = self._read_checkpoint(pid, mid)
            if cp:
                rec["plan"] = json.loads(json.dumps(cp.get("plan") or rec.get("plan") or []))
                rec["current"] = int(cp.get("current_step", rec.get("current", -1)))
                rec["steps_used"] = int(cp.get("steps_used", rec.get("steps_used", 0)))
                counters = cp.get("counters")
                if isinstance(counters, dict):
                    old_counters = rec.get("counters") if isinstance(rec.get("counters"), dict) else {}
                    rec["counters"] = {"rounds_used": max(int(counters.get("rounds_used", 0)), int(old_counters.get("rounds_used", 0) or 0)),
                                       "wall_time_s": max(float(counters.get("wall_time_s", 0.0)), float(old_counters.get("wall_time_s", 0.0) or 0.0)),
                                       "actions_applied": max(int(counters.get("actions_applied", 0)), int(old_counters.get("actions_applied", 0) or 0))}
                if cp.get("resume_prompt"):
                    rec["resume_prompt"] = cp["resume_prompt"]
                rec["pending_changes"] = list(cp.get("pending_changes") or [])
                if isinstance(cp.get("last_good_state"), dict):
                    rec["last_good_state"] = cp["last_good_state"]
            rec["status"] = "queued"
            rec["pause_requested"] = False
            rec["stop_requested"] = False
            rec["last_error"] = None
            step_no = int(rec.get("current", -1)) + 1
            self._append_event(rec, "resume",
                               f"Resumed from the last checkpoint at step {step_no + 1} of the plan."
                               if cp else "Resumed; no checkpoint has been saved yet, so the mission starts from its plan.")
            self._write_record(rec)
            self._spawn(pid, mid)
            return {"ok": True, "project_id": pid, "mission": self._public(rec, with_events=True)}

    def clear(self, body):
        if not isinstance(body, dict):
            raise ValueError("request body must be a JSON object")
        pid = self._check_pid(body.get("project_id"))
        self.workspace.project_record(pid)
        with self._lock:
            cleared = 0
            kept = 0
            for rec in self._project_records(pid):
                if rec.get("status") not in FINISHED_STATUSES or self._thread_alive(rec["id"]):
                    kept += 1
                    continue
                for path in (self._record_path(pid, rec["id"]),
                             self._events_path(pid, rec["id"]),
                             self._checkpoint_path(pid, rec["id"])):
                    try:
                        if path.is_file():
                            path.unlink()
                    except Exception:
                        pass
                cleared += 1
            # Pass 102: an unreadable mission record can still be cleared.
            pdir = self._proj_dir(pid)
            if pdir.is_dir():
                for path in sorted(pdir.glob("*.json")):
                    if path.name.endswith(".checkpoint.json"):
                        continue
                    if _read_json(path) is None:
                        mid_bad = path.name[:-5]
                        for extra in (path, self._events_path(pid, mid_bad),
                                      self._checkpoint_path(pid, mid_bad)):
                            try:
                                if extra.is_file():
                                    extra.unlink()
                            except Exception:
                                pass
                        cleared += 1
            return {"ok": True, "project_id": pid, "cleared": cleared, "kept_active": kept,
                    "note": "Finished mission records, logs and checkpoints were cleared; active missions stay."}

    def count_for_chat(self, pid, chat_id):
        """Pass 103b: count mission records that belong to one chat id."""
        if not isinstance(pid, str) or not isinstance(chat_id, str) or not chat_id.strip():
            return 0
        chat_id = chat_id.strip()
        count = 0
        with self._lock:
            for rec in self._project_records(pid):
                mid = rec.get("id")
                if not mid:
                    continue
                if rec.get("chat_id") == chat_id or chat_id == f"mission-{mid}":
                    count += 1
        return count

    def delete_for_chat(self, pid, chat_id):
        """Pass 103b: delete mission records that belong to one chat id (chat delete)."""
        if not isinstance(pid, str) or not isinstance(chat_id, str) or not chat_id.strip():
            return 0
        chat_id = chat_id.strip()
        count = 0
        with self._lock:
            pdir = self._proj_dir(pid)
            if not pdir.is_dir():
                return 0
            for rec in self._project_records(pid):
                mid = rec.get("id")
                if not mid:
                    continue
                if rec.get("chat_id") != chat_id and chat_id != f"mission-{mid}":
                    continue
                if self._thread_alive(mid):
                    continue
                for path in (self._record_path(pid, mid), self._events_path(pid, mid),
                             self._checkpoint_path(pid, mid)):
                    try:
                        if path.is_file():
                            path.unlink()
                    except Exception:
                        pass
                count += 1
        return count

    def shutdown(self):
        self._closed = True
        for t in list(self._threads.values()):
            try:
                if t.is_alive():
                    t.join(timeout=1.0)
            except Exception:
                pass

    # ---------- worker ----------

    def _thread_alive(self, mid):
        t = self._threads.get(mid)
        return bool(t is not None and t.is_alive())

    def _spawn(self, pid, mid):
        t = threading.Thread(target=self._worker, args=(pid, mid),
                             name=f"coding-mission-{mid}", daemon=True)
        self._threads[mid] = t
        t.start()

    def _sleep(self):
        time.sleep(max(0.01, min(self.poll_s, 0.5)))

    def _record(self, pid, mid):
        with self._lock:
            return self._read_record(pid, mid)

    def _update(self, pid, mid, fn, event=None):
        with self._lock:
            rec = self._read_record(pid, mid)
            fn(rec)
            if event:
                extra = event[2] if len(event) > 2 and isinstance(event[2], dict) else {}
                self._append_event(rec, event[0], event[1], **extra)
            self._write_record(rec)
            return rec

    def _set_status(self, pid, mid, status, event=None, **fields):
        def fn(rec):
            rec["status"] = status
            for k, v in fields.items():
                rec[k] = v
        return self._update(pid, mid, fn, event=event)

    def _time_left(self, rec):
        used = float((rec.get("counters") or {}).get("wall_time_s", 0.0))
        return self.max_seconds - used

    def _call_timeout(self, rec):
        left = self._time_left(rec)
        if left <= 0:
            return 0.0
        return max(0.1, min(self.call_timeout_s, left))

    def _chat(self, body, timeout_s, deadline_ts=None):
        body = dict(body)
        if deadline_ts is not None:
            body["deadline_ts"] = deadline_ts
        return self.chat_fn(body, timeout_override=timeout_s)

    def _budget_error(self, pid, mid, e, step_index=None):
        """Fail with the budget line when a model call ran past the mission wall-time budget."""
        self._fail(pid, mid,
                   f"Time budget reached: the mission used its full wall-time budget "
                   f"({self.max_seconds:.0f} s) and stopped. Completed work is kept; "
                   "press Resume to carry on from the last checkpoint.", typ="budget", step_index=step_index)
        return "failed"

    def _add_model_result(self, pid, mid, step_index, res, elapsed_s):
        """Add one chat reply's rounds and wall time to the record (and step when given)."""
        rounds = int(res.get("round_count") or 0)
        if (res.get("self_check") or {}).get("ran"):
            rounds += 1
        changes = res.get("changes") or []
        applied = sum(1 for c in changes
                      if c.get("applied") is True and c.get("isUndo") is not True
                      and c.get("state") != "undone")
        def fn(rec):
            c = rec.setdefault("counters", {})
            c["rounds_used"] = int(c.get("rounds_used", 0)) + rounds
            c["wall_time_s"] = float(c.get("wall_time_s", 0.0)) + max(0.0, float(elapsed_s))
            c["actions_applied"] = int(c.get("actions_applied", 0)) + applied
            if step_index is not None and 0 <= step_index < len(rec.get("plan") or []):
                step = rec["plan"][step_index]
                step["rounds"] = int(step.get("rounds", 0)) + rounds
                step["elapsed_s"] = float(step.get("elapsed_s", 0.0)) + max(0.0, float(elapsed_s))
        return self._update(pid, mid, fn)

    def _add_actions(self, pid, mid, count):
        def fn(rec):
            c = rec.setdefault("counters", {})
            c["actions_applied"] = int(c.get("actions_applied", 0)) + int(count)
        return self._update(pid, mid, fn)

    def _plan_prompt(self, rec):
        name = rec["project_id"]
        try:
            name = self.workspace.project_record(rec["project_id"]).get("name") or name
        except Exception:
            pass
        return (
            f"You are planning a long coding mission for project \"{name}\".\n"
            f"Goal: {rec['goal']}\n\n"
            "Write a short numbered plan of 3 to 8 concrete steps to finish the goal in this project. "
            "The last step must be \"Check the goal is complete\".\n"
            "Reply with only a JSON array of step title strings, for example:\n"
            "[\"Step one\", \"Step two\", \"Check the goal is complete\"]"
        )

    def _work_prompt(self, rec, idx, step):
        plan = rec.get("plan") or []
        return (
            f"Mission step {idx + 1} of {len(plan)}: {step['title']}\n"
            f"Goal: {rec['goal']}\n"
            f"{rec.get('resume_prompt') or ''}\n\n"
            "Work on this step only. Use the file tools inside the project. "
            "When you finish this step, reply with a short summary of what you did."
        )

    def _check_prompt(self, rec, step, summary, final=False):
        if final:
            what = "the mission goal is complete in the project files"
        else:
            what = f"the result of step \"{step['title']}\" is really present in the project files"
        return (
            "This is a check step for a long coding mission. Do not change any files.\n"
            f"Goal: {rec['goal']}\n"
            f"Step under check: {step['title']}\n"
            f"Recent work summary: {summary or '(none)'}\n\n"
            "Use the read tools to inspect the project files if you need to. Then reply with exactly one line:\n"
            f"{CHECK_PASS}\n"
            f"if {what}, or\n"
            f"{CHECK_FAIL}: <one plain sentence>\n"
            "if it is not."
        )

    def _build_resume_prompt(self, rec):
        plan = rec.get("plan") or []
        done = [f"{s['index'] + 1}. {s['title']} (done)" for s in plan if s.get("state") == "done"]
        nxt = int(rec.get("current", -1)) + 1
        next_title = plan[nxt]["title"] if 0 <= nxt < len(plan) else ""
        good = rec.get("last_good_state") or {}
        good_txt = str(good.get("summary") or "(none yet)")
        return (
            f"Mission goal: {rec['goal']}\n"
            f"Progress: {rec.get('steps_used', 0)} step(s) done.\n"
            "Done steps:\n" + ("\n".join(done) if done else "(none)") + "\n"
            f"Next step: {next_title or '(none)'}\n"
            f"Last good state: {good_txt[:600]}\n"
            "A checkpoint holds the plan and progress; continue from the next step."
        )

    def _fail(self, pid, mid, message, typ="error", step_index=None):
        with self._lock:
            rec = self._read_record(pid, mid)
            if step_index is not None and 0 <= step_index < len(rec.get("plan") or []):
                step = rec["plan"][step_index]
                if step.get("state") in ("running", "waiting", "verifying"):
                    step["state"] = "failed"
                step["error"] = message[:400]
            rec["status"] = "failed"
            rec["last_error"] = message
            rec["pause_requested"] = False
            self._append_event(rec, typ, message)
            self._write_record(rec)
            return rec

    def _cancel(self, pid, mid):
        with self._lock:
            rec = self._read_record(pid, mid)
            rec["status"] = "cancelled"
            rec["stop_requested"] = False
            rec["pause_requested"] = False
            self._append_event(rec, "stop", "Mission cancelled at the step boundary; completed steps and kept files are kept.")
            self._write_record(rec)
            return rec

    def _mark_done(self, pid, mid):
        with self._lock:
            rec = self._read_record(pid, mid)
            rec["status"] = "done"
            rec["pause_requested"] = False
            rec["pending_changes"] = []
            self._append_event(rec, "verified_done",
                               f"verified done: the check step passed for goal: {rec['goal'][:200]}")
            self._append_event(rec, "done",
                               f"Mission done: the check step passed after {rec.get('steps_used', 0)} step(s). "
                               "Done was set by the passing check, not by a model claim.")
            self._write_record(rec)
            return rec

    def _pause_now(self, pid, mid):
        with self._lock:
            rec = self._read_record(pid, mid)
            rec["status"] = "paused"
            rec["pause_requested"] = False
            self._append_event(rec, "pause", "Mission paused at the step boundary. Press Resume to carry on from the last checkpoint.")
            self._write_record(rec)
            return rec

    def _boundary_control(self, pid, mid):
        """Return 'stop', 'pause' or '' from the flags set by the API."""
        rec = self._record(pid, mid)
        if rec.get("stop_requested"):
            return "stop"
        if rec.get("pause_requested"):
            return "pause"
        return ""

    def _handle_control(self, pid, mid, what):
        if what == "stop":
            self._cancel(pid, mid)
            return True
        if what == "pause":
            self._pause_now(pid, mid)
            return True
        return False

    def _wait_for_changes(self, pid, mid, idx, step):
        """Wait while pending (not applied) changes need Keep or Undo. Returns '', 'stop', 'pause'."""
        rec = self._record(pid, mid)
        pending = list(rec.get("pending_changes") or [])
        if pending:
            self._set_status(pid, mid, "waiting_user")
        while True:
            rec = self._record(pid, mid)
            if self._closed:
                self._pause_now(pid, mid)
                return "pause"
            if rec.get("stop_requested"):
                return "stop"
            if rec.get("pause_requested"):
                return "pause"
            still = []
            kept = 0
            rejected = 0
            for cid in pending:
                ch = None
                try:
                    ch = self.workspace.change_public(pid, cid)
                except Exception:
                    ch = None
                if ch is None:
                    # Pass 102: a change id that cannot be read counts as rejected, never hangs the wait.
                    rejected += 1
                    continue
                state = ch.get("state")
                if state == "pending" and ch.get("applied") is False:
                    still.append(cid)
                elif state == "kept":
                    kept += 1
                else:
                    rejected += 1
            if not still:
                def fn(r):
                    r["pending_changes"] = []
                    if 0 <= idx < len(r.get("plan") or []):
                        r["plan"][idx]["state"] = "running"
                        r["plan"][idx]["note"] = ""
                    if kept:
                        c = r.setdefault("counters", {})
                        c["actions_applied"] = int(c.get("actions_applied", 0)) + kept
                self._update(pid, mid, fn, event=(
                    "changes_resolved",
                    f"Change review finished: {kept} kept, {rejected} rejected. The mission carries on."))
                return ""
            self._sleep()

    def _checkpoint_and_advance(self, pid, mid, idx, summary, extra_event=None):
        """Mark step idx done, advance, write the checkpoint and the resume prompt."""
        with self._lock:
            rec = self._read_record(pid, mid)
            plan = rec.get("plan") or []
            if not (0 <= idx < len(plan)):
                raise ValueError("step index is not in the plan")
            step = plan[idx]
            step["state"] = "done"
            step["error"] = None
            step["note"] = (step.get("note") or "").strip()[:300]
            rec["current"] = idx
            rec["steps_used"] = int(rec.get("steps_used", 0)) + 1
            rec["pending_changes"] = []
            rec["last_good_state"] = {"step": idx + 1, "title": step["title"],
                                      "summary": str(summary or "")[:600], "at": _now_iso()}
            rec["resume_prompt"] = self._build_resume_prompt(rec)
            self._append_event(rec, "step_done",
                               f"Step {idx + 1} passed its check and is done: {step['title']}",
                               step=idx + 1)
            if extra_event:
                self._append_event(rec, extra_event[0], extra_event[1], step=idx + 1)
            self._write_checkpoint(rec, rec["last_good_state"])
            self._append_event(rec, "checkpoint",
                               f"Checkpoint saved after step {idx + 1}: plan, progress and last good state written.",
                               step=idx + 1)
            self._write_record(rec)
            return rec

    def _worker(self, pid, mid):
        owner = f"coding-mission:{mid}"
        acquired = False
        try:
            # Wait as queued until the shared GPU/service lock is free.
            while not self._closed:
                rec = self._record(pid, mid)
                if rec.get("stop_requested"):
                    self._cancel(pid, mid)
                    return
                if rec.get("pause_requested"):
                    self._pause_now(pid, mid)
                    return
                ok, _why = self.gpu_acquire(owner)
                if ok:
                    acquired = True
                    break
                self._sleep()
            if not acquired:
                return

            rec = self._record(pid, mid)
            # ---------- planning ----------
            if not rec.get("plan"):
                self._set_status(pid, mid, "planning", event=("status", "Planning started: asking the model for a step plan."))
                rec = self._record(pid, mid)
                timeout = self._call_timeout(rec)
                if timeout <= 0:
                    self._fail(pid, mid, "Time budget reached before planning started.", typ="budget")
                    return
                t0 = time.perf_counter()
                try:
                    res = self._chat({"project_id": pid, "message": self._plan_prompt(rec),
                                      "model": rec["model"], "tool": "auto", "read_only": True,
                                      "thinking": rec.get("thinking") or "low", "acceptance": "auto", "chat_id": rec["chat_id"],
                                      "subagent": rec.get("subagent") or "",
                                      "history": []}, timeout, time.time() + max(0.0, self._time_left(rec)))
                except Exception as e:
                    if "Time budget reached" in str(e):
                        self._budget_error(pid, mid, e)
                        return
                    self._fail(pid, mid, f"Planning failed: {type(e).__name__}: {e}")
                    return
                elapsed = time.perf_counter() - t0
                self._add_model_result(pid, mid, None, res, elapsed)
                plan = parse_plan_text(res.get("reply") or "")
                def set_plan(r):
                    r["plan"] = plan
                    r["current"] = -1
                    r["resume_prompt"] = self._build_resume_prompt(r)
                self._update(pid, mid, set_plan, event=(
                    "plan", f"Plan ready with {len(plan)} step(s): "
                            + "; ".join(f"{s['index'] + 1}. {s['title']}" for s in plan)))
                # A pause or stop asked during planning lands here, before the first step.
                ctrl = self._boundary_control(pid, mid)
                if self._handle_control(pid, mid, ctrl):
                    return

            # ---------- step loop ----------
            while True:
                rec = self._record(pid, mid)
                ctrl = self._boundary_control(pid, mid)
                if self._handle_control(pid, mid, ctrl):
                    return
                if self._time_left(rec) <= 0:
                    self._fail(pid, mid,
                               f"Time budget reached: the mission used its full wall-time budget "
                               f"({self.max_seconds:.0f} s) and stopped. Completed work is kept; "
                               "press Resume to carry on from the last checkpoint.", typ="budget")
                    return
                plan = rec.get("plan") or []
                idx = int(rec.get("current", -1)) + 1
                if idx >= len(plan):
                    last = plan[-1] if plan else None
                    if isinstance(last, dict) and last.get("kind") == "check" and last.get("state") == "done":
                        # Paused after the final check passed; the next resume marks it done.
                        self._mark_done(pid, mid)
                        return
                    self._fail(pid, mid, "The plan ended without a passing check step, so the mission is not marked done.")
                    return
                used = int(rec.get("steps_used", 0))
                if used >= self.hard_cap:
                    self._fail(pid, mid,
                               f"Hard cap reached: {used} steps used (hard cap {self.hard_cap}). "
                               "The mission stopped; done work is kept.", typ="budget")
                    return
                step_limit = min(self.hard_cap, self.soft_cap + self.extra_steps)
                if used >= step_limit:
                    self._fail(pid, mid,
                               f"Step cap reached: {used} steps used (soft cap {self.soft_cap} plus "
                               f"{self.extra_steps} extra steps). The mission stopped; done work is kept.",
                               typ="budget")
                    return
                if used >= self.soft_cap and not rec.get("soft_noted"):
                    extra = max(0, min(self.hard_cap, self.soft_cap + self.extra_steps) - self.soft_cap)
                    def note_soft(r):
                        r["soft_noted"] = True
                    self._update(pid, mid, note_soft, event=(
                        "budget",
                        f"Soft cap reached: {used} steps used (soft cap {self.soft_cap}). "
                        f"{extra} more steps are allowed with this note; the hard cap is {self.hard_cap} steps."))
                    rec = self._record(pid, mid)

                step = plan[idx]
                if step.get("kind") == "check":
                    if not self._run_check_step(pid, mid, idx):
                        return
                    # done only when the final check step passes
                    if idx == len(plan) - 1:
                        # Pass 102: a Stop or Pause pressed during the final check still counts.
                        if self._handle_control(pid, mid, self._boundary_control(pid, mid)):
                            return
                        self._mark_done(pid, mid)
                        return
                    continue

                outcome = self._run_work_step(pid, mid, idx)
                if outcome != "ok":
                    if outcome == "stop":
                        self._cancel(pid, mid)
                    elif outcome == "pause":
                        self._pause_now(pid, mid)
                    return
        except Exception as e:
            try:
                self._fail(pid, mid, f"Mission worker error: {type(e).__name__}: {e}")
            except Exception:
                pass
        finally:
            with self._lock:
                self._threads.pop(mid, None)
            if acquired:
                try:
                    self.gpu_release(owner)
                except Exception:
                    pass

    def _run_work_step(self, pid, mid, idx):
        """Run one work step and its check. Returns 'ok', 'stop', 'pause' or 'failed'."""
        rec = self._record(pid, mid)
        plan = rec.get("plan") or []
        step = plan[idx]
        if step.get("state") == "waiting":
            # Resume after pause or restart while waiting for the user to Keep or Undo changes.
            outcome = self._wait_for_changes(pid, mid, idx, step)
            if outcome:
                return outcome
            summary = (step.get("note") or "").strip() or "the user resolved the pending changes"
            return self._verify_work_step(pid, mid, idx, summary)

        def start_step(r):
            r["status"] = "running"
            if 0 <= idx < len(r.get("plan") or []):
                r["plan"][idx]["state"] = "running"
                r["plan"][idx]["note"] = ""
        self._update(pid, mid, start_step, event=(
            "step_start", f"Step {idx + 1} of {len(plan)} started: {step['title']}", {"step": idx + 1}))
        rec = self._record(pid, mid)
        timeout = self._call_timeout(rec)
        if timeout <= 0:
            self._fail(pid, mid, "Time budget reached before the step started.", typ="budget", step_index=idx)
            return "failed"
        t0 = time.perf_counter()
        try:
            res = self._chat({"project_id": pid, "message": self._work_prompt(rec, idx, step),
                              "model": rec["model"], "tool": "auto",
                              "thinking": rec["thinking"], "acceptance": rec["acceptance"],
                              "subagent": rec.get("subagent") or "",
                              "skills": rec.get("skills") or [],
                              "chat_id": rec["chat_id"], "history": []}, timeout,
                             time.time() + max(0.0, self._time_left(rec)))
        except Exception as e:
            if "Time budget reached" in str(e):
                return self._budget_error(pid, mid, e, step_index=idx)
            self._fail(pid, mid, f"Step {idx + 1} model call failed: {type(e).__name__}: {e}",
                       step_index=idx)
            return "failed"
        elapsed = time.perf_counter() - t0
        rec = self._add_model_result(pid, mid, idx, res, elapsed)
        reply = res.get("reply") or ""
        changes = res.get("changes") or []
        summary = reply.strip().replace("\n", " ")[:400]

        if CLAIM_RE.search(reply):
            self._update(pid, mid, lambda r: None, event=(
                "claimed_done",
                f"claimed done: the model reply for step {idx + 1} says the work is done; "
                "no check has passed yet.", {"step": idx + 1}))

        pending = [c.get("id") for c in changes
                   if c.get("id") and c.get("state") == "pending" and c.get("applied") is False]
        if pending:
            def wait_prep(r):
                if 0 <= idx < len(r.get("plan") or []):
                    st = r["plan"][idx]
                    st["state"] = "waiting"
                    st["note"] = summary
                r["pending_changes"] = pending
                r["status"] = "waiting_user"
                r["resume_prompt"] = self._build_resume_prompt(r)
                # Pass 102: keep the last passing check's state; the waiting summary lives in the step note.
                self._write_checkpoint(r, r.get("last_good_state") or {})
            self._update(pid, mid, wait_prep, event=(
                "waiting_user",
                f"Waiting for you: {len(pending)} change(s) in the Change log need Keep or Undo "
                f"before step {idx + 1} can carry on.", {"step": idx + 1}))
            outcome = self._wait_for_changes(pid, mid, idx, step)
            if outcome:
                return outcome
            rec = self._record(pid, mid)
            summary = summary or "the user resolved the pending changes"
        return self._verify_work_step(pid, mid, idx, summary)

    def _verify_work_step(self, pid, mid, idx, summary):
        rec = self._record(pid, mid)
        plan = rec.get("plan") or []
        step = plan[idx]
        timeout = self._call_timeout(rec)
        if timeout <= 0:
            self._fail(pid, mid, "Time budget reached before the step check.", typ="budget", step_index=idx)
            return "failed"
        t0 = time.perf_counter()
        try:
            vres = self._chat({"project_id": pid, "message": self._check_prompt(rec, step, summary, final=False),
                               "model": rec["model"], "tool": "auto", "read_only": True,
                               "thinking": rec["thinking"], "acceptance": "auto",
                               "subagent": rec.get("subagent") or "",
                               "skills": rec.get("skills") or [],
                               "chat_id": rec["chat_id"], "history": []}, timeout,
                              time.time() + max(0.0, self._time_left(rec)))
        except Exception as e:
            if "Time budget reached" in str(e):
                return self._budget_error(pid, mid, e, step_index=idx)
            self._fail(pid, mid, f"Step {idx + 1} check call failed: {type(e).__name__}: {e}",
                       step_index=idx)
            return "failed"
        elapsed = time.perf_counter() - t0
        self._add_model_result(pid, mid, idx, vres, elapsed)
        ok, reason = parse_check_reply(vres.get("reply"))
        if ok:
            self._checkpoint_and_advance(pid, mid, idx, summary)
            return "ok"
        self._fail(pid, mid, f"Check failed for step {idx + 1} ({step['title']}): {reason}",
                   typ="step_failed", step_index=idx)
        return "failed"

    def _run_check_step(self, pid, mid, idx):
        """Run the final check step. Returns True only when CHECK: PASS."""
        rec = self._record(pid, mid)
        plan = rec.get("plan") or []
        step = plan[idx]
        done_titles = [s["title"] for s in plan[:idx] if s.get("state") == "done"]
        summary = "Completed steps: " + ("; ".join(done_titles) if done_titles else "(none)")

        def start_step(r):
            r["status"] = "verifying"
            if 0 <= idx < len(r.get("plan") or []):
                r["plan"][idx]["state"] = "verifying"
                r["plan"][idx]["note"] = ""
        self._update(pid, mid, start_step, event=(
            "step_start", f"Step {idx + 1} of {len(plan)} (check) started: {step['title']}", {"step": idx + 1}))
        timeout = self._call_timeout(self._record(pid, mid))
        if timeout <= 0:
            self._fail(pid, mid, "Time budget reached before the check step.", typ="budget", step_index=idx)
            return False
        t0 = time.perf_counter()
        try:
            res = self._chat({"project_id": pid, "message": self._check_prompt(rec, step, summary, final=True),
                              "model": rec["model"], "tool": "auto", "read_only": True,
                              "thinking": rec["thinking"], "acceptance": "auto",
                              "subagent": rec.get("subagent") or "",
                              "skills": rec.get("skills") or [],
                              "chat_id": rec["chat_id"], "history": []}, timeout,
                             time.time() + max(0.0, self._time_left(rec)))
        except Exception as e:
            if "Time budget reached" in str(e):
                self._budget_error(pid, mid, e, step_index=idx)
                return False
            self._fail(pid, mid, f"Check step model call failed: {type(e).__name__}: {e}", step_index=idx)
            return False
        elapsed = time.perf_counter() - t0
        self._add_model_result(pid, mid, idx, res, elapsed)
        ok, reason = parse_check_reply(res.get("reply"))
        if not ok:
            self._fail(pid, mid, f"Check step failed: {reason}", typ="step_failed", step_index=idx)
            return False
        self._checkpoint_and_advance(pid, mid, idx, summary)
        return True
