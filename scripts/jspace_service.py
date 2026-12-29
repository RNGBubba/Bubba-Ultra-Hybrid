#!/usr/bin/env python3
r"""Bubba J-Space service (Phase 6) on 127.0.0.1:8087.

J-Space is a lightweight workspace store for multi-step tasks and scratch steps.
It adds NO model weights: it is one Python HTTP process with JSON files in the J-Space folder from config/paths.json.
Data stays under the jspace folder set in config/paths.json and config/jspace.json.

Tools (the cloud API vendor function schemas at GET /tools):
  POST /tools/jspace_open       {"task": "..."}   (always creates a fresh workspace)
  POST /tools/jspace_write_step {"workspace": "...", "text": "..."}
  POST /tools/jspace_read       {"workspace": "..."}
  POST /tools/jspace_list       {}
Aliases: /jspace/open, /jspace/write_step, /jspace/read, /jspace/list.
Limits: step text must be at most max_text_chars (8000); longer text is refused
with HTTP 400. When max_workspaces (200) files exist (or the folder is over the
cap), jspace_open plans every workspace it must remove, oldest first, enough to
get below the cap. The prune is all or nothing: each planned workspace must
have been idle for workspace_idle_seconds (300 by default), and each must move
into a trash folder inside the data folder first (proof that it can be
removed). If any planned workspace is still in use or cannot be moved, nothing
is deleted, files already moved are restored, and jspace_open refuses with
HTTP 409. A planned file that vanished is treated as already gone (no 409). If
saving the new workspace fails, the moved files are restored. Moved files are
deleted only after the new workspace saves cleanly. The reply lists the removed
ids in pruned_workspaces and says whether the requested label existed before
the call and whether it was pruned. Fix pass 10: if a restore itself fails,
the 409 (or the save error) names the stranded workspace ids that stay in the
trash folder and does not say "nothing was pruned"; an unlink failure after a
clean save is logged and listed in trash_left in the reply; a missing or
blocked trash folder is named, not shown as workspace None.

Phase 9 fix (2026-12-20): jspace_open always creates a NEW workspace and never
reopens an existing one. The model-facing schema does not offer a workspace
name; a direct HTTP call may pass "workspace" as a label for a new workspace,
but if that label already exists a fresh unique id is created instead. The
jspace_write_step schema tells the model to save the computed result or answer
of the step, not the task wording or instruction text.
Admin: GET /health, GET /stats, POST /admin/shutdown.

Each workspace is one JSON file: <workspace-id>.json with task, created/updated
timestamps and an ordered list of numbered steps. Writes use a temp file in the
same folder and os.replace, so a crash cannot leave a half-written workspace.
Fix pass 11: each new record also stores a monotonic `seq` counter, so workspaces
created in the same clock tick sort and prune in real creation order instead of
by the random part of their id. Fix pass 12: the counter is persisted in
`.seq_counter` under the data folder, so a restart cannot reuse a value after
the newest workspace is removed. Decision (fix pass 12): a file left in `.trash`
by a hard process kill is not swept at startup; it is the only remaining copy
of a workspace moved during a failed prune, so it is kept for manual recovery
(a space leak only, no data loss).

Run: python -B scripts/jspace_service.py [--config PATH] [--port N] [--data-dir PATH]
"""
import argparse
import atexit
import json
import os
import re
import secrets
import sys
import threading
import time
import traceback
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402

ROOT = bp.ROOT
DEFAULT_CONFIG = bp.CONFIG / "jspace.json"
DEFAULT_TOOLS = ["jspace_open", "jspace_write_step", "jspace_read", "jspace_list"]

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "jspace_open",
            "description": (
                "Open a NEW empty J-Space workspace for a multi-step task. Every call always creates "
                "a separate fresh workspace on disk and returns its new workspace id; it never reuses "
                "or reopens an earlier workspace. Call this first for a new task, then pass the returned "
                "workspace id to jspace_write_step and jspace_read. In each step, save the computed "
                "result or answer, not the task wording."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {"type": "string", "description": "The task or goal for this workspace."},
                },
                "required": ["task"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "jspace_write_step",
            "description": (
                "Append one numbered step to a saved J-Space workspace. Save the RESULT of each step: "
                "the computed value or answer, not the task wording or instruction text. For a "
                "calculation, do the math and write the final numeric result, not the expression "
                "or instruction text. Call it once per step, using the exact workspace id from jspace_open."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "workspace": {"type": "string", "description": "Workspace id returned by jspace_open."},
                    "text": {"type": "string", "description": "The computed result or outcome of this step (the value or answer), not the instruction text."},
                },
                "required": ["workspace", "text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "jspace_read",
            "description": (
                "Read a saved J-Space workspace: its task and all saved steps. "
                "Use this to reuse earlier work before answering."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "workspace": {"type": "string", "description": "Workspace id to read."},
                },
                "required": ["workspace"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "jspace_list",
            "description": "List saved J-Space workspaces with workspace id, task and step count.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def now_str():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def iso_now():
    return datetime.now().isoformat(timespec="seconds")


def clip(s, n=600):
    s = str(s or "").replace("\r", " ").replace("\n", " ").strip()
    return s if len(s) <= n else s[: n - 3] + "..."


class WorkspaceNotFound(Exception):
    pass


class WorkspaceCapBusy(Exception):
    """The workspace limit is reached and a planned prune cannot run: a planned workspace is still in use or could not be moved to the trash folder."""
    pass


class JSpaceStore:
    # Fix pass 14: the seq lock is mandatory. A process that cannot take the lock
    # retries for this bounded wait, then fails loudly instead of handing out a
    # duplicate seq. A lock older than the stale limit is treated as left behind
    # by a crashed process and removed.
    _SEQ_LOCK_WAIT_SECONDS = 5.0
    _SEQ_LOCK_STALE_SECONDS = 30.0

    def __init__(self, config_path, host=None, port=None, data_dir=None, log_file=None):
        self.config_path = Path(config_path)
        self.cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.svc = dict(self.cfg.get("service") or {})
        if not self.svc:
            raise SystemExit("jspace.json must hold a 'service' object")
        if host:
            self.svc["host"] = host
        if port is not None:
            self.svc["port"] = int(port)
        if data_dir:
            self.svc["data_dir"] = str(data_dir)
        self.host = str(self.svc.get("host", "127.0.0.1"))
        if self.host != "127.0.0.1":
            raise SystemExit("J-Space must bind to 127.0.0.1 only")
        self.port = int(self.svc["port"])
        self.root, self.dirs, self.raw_paths = bp.load_paths()
        self.data_dir = bp.resolve_value(self.svc["data_dir"], self.root)
        bp.validate_inside(self.data_dir, self.root, "J-Space data_dir")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.max_workspaces = int(self.svc.get("max_workspaces", 200))
        self.max_steps = int(self.svc.get("max_steps_per_workspace", 200))
        self.max_text = int(self.svc.get("max_text_chars", 8000))
        self.workspace_idle_seconds = float(self.svc.get("workspace_idle_seconds", 300))
        if self.workspace_idle_seconds < 0:
            raise SystemExit(f"workspace_idle_seconds must be zero or more, got {self.workspace_idle_seconds}")
        self.request_timeout_s = float(self.svc.get("request_timeout_s", 30))
        if self.request_timeout_s <= 0:
            raise SystemExit(f"request_timeout_s must be positive, got {self.request_timeout_s}")
        self.tools = list(self.cfg.get("tools") or DEFAULT_TOOLS)
        self.lock = threading.RLock()
        self._log_lock = threading.Lock()
        self.log_path = Path(log_file) if log_file else bp.resolve_value(
            self.svc.get("log_file", "logs/phase6-jspace-service.log"), self.root)
        if not self.log_path.is_absolute():
            self.log_path = bp.resolve_value(self.log_path, self.root)
        bp.validate_inside(self.log_path, self.root, "J-Space log_file")
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.request_log = bp.resolve_value(
            self.svc.get("request_log", "logs/phase6-jspace-requests.jsonl"), self.root)
        bp.validate_inside(self.request_log, self.root, "J-Space request_log")
        self.request_log.parent.mkdir(parents=True, exist_ok=True)
        self.started = now_str()
        self.request_count = 0
        self.pruned_total = 0
        self.seq_counter = 0
        # Fix pass 12: the counter is persisted in .seq_counter under the data
        # folder, so removing the newest workspace cannot make a restart reuse
        # its seq value. The highest seq in any workspace file is also read.
        self.seq_counter_file = self.data_dir / ".seq_counter"
        try:
            stored_seq = int(self.seq_counter_file.read_text(encoding="utf-8").strip())
            if stored_seq > 0:
                self.seq_counter = stored_seq
        except Exception:
            pass
        for p in sorted(self.data_dir.glob("*.json")):
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            seq_val = rec.get("seq") if isinstance(rec, dict) else None
            if isinstance(seq_val, int) and not isinstance(seq_val, bool) and seq_val > self.seq_counter:
                self.seq_counter = seq_val

    def _persist_seq_counter(self, value):
        """Save the seq counter atomically; a failed save raises loudly.

        Fix pass 15: a failed counter save must not issue a duplicate seq. The
        temporary file is removed and RuntimeError is raised, so the caller gives
        no seq value and writes no workspace.
        """
        tmp = self.seq_counter_file.with_name(".seq_counter.tmp-" + secrets.token_hex(3))
        try:
            tmp.write_text(str(value), encoding="utf-8")
            os.replace(tmp, self.seq_counter_file)
        except Exception as e:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            msg = (f"seq counter save failed: {type(e).__name__}: {e}; "
                   "refusing to issue an unpersisted seq")
            self.log(msg)
            raise RuntimeError(msg) from e

    def _next_seq(self):
        """Return the next seq value; safe across stores on one data folder.

        Fix pass 13: a lock file makes read-increment-persist one step, so two
        JSpaceStore instances (same process or two processes) never issue the
        same seq value.
        Fix pass 14: the lock is mandatory. Lock creation and lock waiting are
        retried up to _SEQ_LOCK_WAIT_SECONDS; after that the call raises
        RuntimeError (loud failure) instead of continuing unlocked and writing
        a duplicate seq value. A lock older than _SEQ_LOCK_STALE_SECONDS is
        treated as left behind by a crashed process and removed.
        """
        lock = self.seq_counter_file.with_name(".seq_counter.lock")
        fd = None
        deadline = time.monotonic() + self._SEQ_LOCK_WAIT_SECONDS
        while True:
            try:
                fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except FileExistsError:
                try:
                    if time.time() - lock.stat().st_mtime > self._SEQ_LOCK_STALE_SECONDS:
                        lock.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                if time.monotonic() >= deadline:
                    raise RuntimeError(
                        f"seq counter lock busy: {lock.name} was not released within "
                        f"{self._SEQ_LOCK_WAIT_SECONDS:.1f} s; refusing to issue an unlocked seq")
                time.sleep(0.01)
            except OSError as e:
                if time.monotonic() >= deadline:
                    raise RuntimeError(
                        f"seq counter lock cannot be created: {type(e).__name__}: {e}; "
                        "refusing to issue an unlocked seq") from e
                time.sleep(0.01)
        try:
            cur = self.seq_counter
            try:
                stored = int(self.seq_counter_file.read_text(encoding="utf-8").strip())
                if stored > cur:
                    cur = stored
            except Exception:
                pass
            for p in sorted(self.data_dir.glob("*.json")):
                try:
                    rec = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    continue
                val = rec.get("seq") if isinstance(rec, dict) else None
                if isinstance(val, int) and not isinstance(val, bool) and val > cur:
                    cur = val
            new_seq = cur + 1
            self._persist_seq_counter(new_seq)
            self.seq_counter = new_seq
            return new_seq
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
                try:
                    lock.unlink()
                except OSError:
                    pass

    def log(self, msg):
        line = f"{now_str()} {msg}"
        print(line, flush=True)
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    def _session_log(self, entry):
        try:
            with self._log_lock:
                with open(self.request_log, "a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception:
            pass

    # ---------- file helpers ----------
    def _workspace_id(self, workspace):
        ws = str(workspace or "").strip().lower()
        if not ws or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", ws):
            raise ValueError("workspace must be a lowercase id (letters, numbers, . _ -), max 64 chars")
        return ws

    def _load(self, workspace):
        ws = self._workspace_id(workspace)
        path = self.data_dir / f"{ws}.json"
        if not path.exists():
            raise WorkspaceNotFound(f"workspace {ws!r} not found")
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            raise RuntimeError(f"workspace {ws!r} file is not valid JSON: {e}")
        if not isinstance(rec, dict) or rec.get("workspace") != ws:
            raise RuntimeError(f"workspace {ws!r} file has an unexpected format")
        return rec, path

    def _save(self, rec, path):
        rec["updated"] = iso_now()
        tmp = path.with_suffix(".json.tmp-" + secrets.token_hex(3))
        try:
            tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except Exception:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise

    def _files(self):
        return sorted([p for p in self.data_dir.glob("*.json") if p.is_file()])

    def _sorted_workspaces(self):
        """Workspace files ordered oldest first (stamp, seq counter, mtime, name).

        Fix pass 11: a new record stores a monotonic `seq` counter, so two
        workspaces created in the same clock tick sort in real creation order
        instead of by the random part of their id. Older records without `seq`
        use -1 and keep the mtime and name order.
        """
        files = self._files()

        def key(p):
            stamp = ""
            seq_val = -1
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(rec, dict):
                    stamp = str(rec.get("updated") or rec.get("created") or "")
                    raw_seq = rec.get("seq")
                    if isinstance(raw_seq, int) and not isinstance(raw_seq, bool):
                        seq_val = raw_seq
            except Exception:
                pass
            try:
                mtime = p.stat().st_mtime
            except OSError:
                mtime = 0.0
            return (stamp == "", stamp, seq_val, mtime, p.name)

        return sorted(files, key=key)

    def _workspace_age_seconds(self, path):
        """Age in seconds since the last update, or None when the file is gone."""
        try:
            st = path.stat()
        except OSError:
            return None
        stamp = ""
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(rec, dict):
                stamp = str(rec.get("updated") or rec.get("created") or "")
        except FileNotFoundError:
            return None
        except Exception:
            pass
        if stamp:
            try:
                then = datetime.fromisoformat(stamp)
                return max(0.0, (datetime.now() - then).total_seconds())
            except Exception:
                pass
        return max(0.0, time.time() - st.st_mtime)

    def _new_id(self):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        for _ in range(20):
            cand = f"ws-{stamp}-{secrets.token_hex(2)}"
            if not (self.data_dir / f"{cand}.json").exists():
                return cand
        raise RuntimeError("could not create a unique workspace id")

    # ---------- operations ----------
    def open_workspace(self, req):
        with self.lock:
            task = str(req.get("task") or req.get("goal") or "").strip()
            if not task:
                raise ValueError("task is required")
            if len(task) > self.max_text:
                raise ValueError(f"task is too long (max {self.max_text} chars)")
            requested = req.get("workspace")
            requested_label = None
            if requested:
                requested_label = self._workspace_id(requested)
            # Fix pass 7: the flag reflects whether the requested id existed
            # before this call, before any prune runs.
            requested_existed_before = bool(requested_label) and (
                self.data_dir / f"{requested_label}.json").exists()
            # Fix pass 7: in-use guard. A workspace is prunable only when it has
            # been idle for workspace_idle_seconds. Fix pass 8: all or nothing.
            # Plan the whole prune first; if any workspace that must be removed
            # is still in use (also when the folder is already over the cap),
            # refuse with 409 and delete nothing.
            # Fix pass 9: the prune is atomic. Each planned workspace is moved to
            # a trash folder first (proof that it can be removed) and restored on
            # any failure; moved workspaces are deleted only after the new
            # workspace file saves cleanly. A file that vanished is already gone.
            keep = max(1, self.max_workspaces)
            files = self._sorted_workspaces()
            need = len(files) - keep + 1 if len(files) >= keep else 0
            victims = []
            for victim in files[:need]:
                age = self._workspace_age_seconds(victim)
                if age is None:
                    continue  # vanished since the listing: already gone
                if age < self.workspace_idle_seconds:
                    raise WorkspaceCapBusy(
                        f"workspace limit reached ({keep}) and workspace {victim.stem!r} is still in use "
                        f"(idle {int(age)} s < {int(self.workspace_idle_seconds)} s grace); "
                        "nothing was pruned; retry later")
                victims.append((victim, age))
            trash = self.data_dir / ".trash"
            moved = []  # (trash path, original path, age)
            current_stem = None

            def restore_moved():
                """Restore moved files; return the workspace ids that stay in trash."""
                stranded = []
                for trash_path, victim_path, _age in reversed(moved):
                    try:
                        os.replace(trash_path, victim_path)
                    except OSError as restore_error:
                        stranded.append(victim_path.stem)
                        self.log(f"prune restore failed workspace={victim_path.stem} "
                                 f"error={type(restore_error).__name__}: {restore_error} "
                                 f"file={trash_path.name}")
                return stranded

            try:
                if victims:
                    trash.mkdir(exist_ok=True)
                for victim, age in victims:
                    current_stem = victim.stem
                    trash_path = trash / f"{victim.stem}.{secrets.token_hex(3)}.json"
                    try:
                        os.replace(victim, trash_path)
                    except FileNotFoundError:
                        continue  # vanished since the age check: already gone
                    moved.append((trash_path, victim, age))
            except OSError as e:
                stranded = restore_moved()
                if stranded:
                    raise WorkspaceCapBusy(
                        f"workspace limit reached ({keep}) and workspace {current_stem!r} could not be removed "
                        f"({type(e).__name__}: {e}); restore failed for {', '.join(stranded)}; "
                        f"{len(stranded)} file(s) remain in the trash folder; retry later")
                if current_stem is None:
                    raise WorkspaceCapBusy(
                        f"workspace limit reached ({keep}) and the trash folder could not be prepared "
                        f"({type(e).__name__}: {e}); nothing was pruned; retry later")
                raise WorkspaceCapBusy(
                    f"workspace limit reached ({keep}) and workspace {current_stem!r} could not be removed "
                    f"({type(e).__name__}: {e}); nothing was pruned; retry later")
            requested_pruned = bool(requested_label) and any(
                victim.stem == requested_label for _t, victim, _a in moved)
            # Phase 9 fix: jspace_open always creates a fresh workspace. A requested
            # label is only used when free; an existing or just-pruned label is never
            # reused in this call.
            try:
                ws = requested_label if (requested_label and not requested_existed_before and not requested_pruned) \
                    else self._new_id()
                path = self.data_dir / f"{ws}.json"
                self.seq_counter = self._next_seq()
                rec = {"workspace": ws, "task": task, "created": iso_now(), "updated": iso_now(),
                       "seq": self.seq_counter, "steps": []}
                self._save(rec, path)
            except Exception as save_error:
                stranded = restore_moved()
                if stranded:
                    self.log(f"prune save restore failed stranded={','.join(stranded)}")
                    raise RuntimeError(
                        f"workspace save failed ({type(save_error).__name__}: {save_error}) and "
                        f"restore failed for {', '.join(stranded)}; those files remain in the trash "
                        f"folder; retry later") from save_error
                raise
            pruned = []
            trash_left = []
            for trash_path, victim, age in moved:
                pruned.append(victim.stem)
                self.pruned_total += 1
                self.log(f"prune workspace={victim.stem} reason=workspace_limit max={keep} "
                         f"idle_s={int(age)} grace_s={int(self.workspace_idle_seconds)}")
                try:
                    trash_path.unlink()
                except OSError as unlink_error:
                    trash_left.append(victim.stem)
                    self.log(f"trash unlink failed workspace={victim.stem} "
                             f"error={type(unlink_error).__name__}: {unlink_error} "
                             f"file={trash_path.name}")
            note = None
            if requested_existed_before:
                note = (f"workspace label {requested_label!r} existed before this call; "
                        f"created fresh workspace {ws!r} instead (jspace_open never reuses a workspace)")
                if requested_pruned:
                    note += " (the requested label was also pruned in this call and was not reused)"
            self.log(f"open workspace={rec['workspace']} created=True steps={len(rec['steps'])}"
                     + (f" requested_label={requested_label} existed=True" if requested_existed_before else ""))
            out = {
                "ok": True, "workspace": rec["workspace"], "task": rec["task"],
                "created": True, "fresh_workspace": True,
                "step_count": len(rec["steps"]), "steps": rec["steps"],
                "created_at": rec["created"], "updated_at": rec["updated"], "path": str(path),
                "hint": ("Pass this workspace id to jspace_write_step and jspace_read. "
                         "In each step, save the computed result or answer, not the task wording."),
            }
            if requested_label:
                out["requested_workspace"] = requested_label
                out["requested_workspace_existed"] = requested_existed_before
                if requested_pruned:
                    out["requested_workspace_pruned"] = True
            if pruned:
                out["pruned_workspaces"] = pruned
            if trash_left:
                out["trash_left"] = trash_left
            out["prune_idle_seconds"] = self.workspace_idle_seconds
            if note:
                out["note"] = note
            return out

    def write_step(self, req):
        with self.lock:
            workspace = req.get("workspace")
            if not workspace:
                raise ValueError("workspace is required (use the id returned by jspace_open)")
            rec, path = self._load(workspace)
            text = req.get("text")
            if text is None:
                text = req.get("step")
            if text is None:
                text = req.get("content")
            if isinstance(text, (dict, list)):
                text = json.dumps(text, ensure_ascii=False)
            text = str(text or "").strip()
            if not text:
                raise ValueError("text is required")
            if len(text) > self.max_text:
                raise ValueError(f"text is too long (max {self.max_text} chars)")
            if len(rec["steps"]) >= self.max_steps:
                raise ValueError(f"step limit reached ({self.max_steps})")
            step = {"n": len(rec["steps"]) + 1, "text": text, "ts": iso_now()}
            rec["steps"].append(step)
            self._save(rec, path)
            self.log(f"write_step workspace={rec['workspace']} n={step['n']} chars={len(text)}")
            return {
                "ok": True, "workspace": rec["workspace"], "step": step,
                "step_count": len(rec["steps"]), "path": str(path),
            }

    def read_workspace(self, req):
        with self.lock:
            workspace = req.get("workspace")
            if not workspace:
                raise ValueError("workspace is required")
            rec, path = self._load(workspace)
            self.log(f"read workspace={rec['workspace']} steps={len(rec['steps'])}")
            return {
                "ok": True, "workspace": rec["workspace"], "task": rec["task"],
                "created_at": rec["created"], "updated_at": rec["updated"],
                "step_count": len(rec["steps"]), "steps": rec["steps"], "path": str(path),
            }

    def list_workspaces(self, _req=None):
        with self.lock:
            items = []
            for p in self._files():
                try:
                    rec = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    continue
                # Fix pass 13 (round-12 N3): a non-object JSON file is skipped.
                if not isinstance(rec, dict):
                    continue
                raw_seq = rec.get("seq")
                items.append({
                    "workspace": rec.get("workspace", p.stem),
                    "task": clip(rec.get("task", ""), 240),
                    "step_count": len(rec.get("steps") or []),
                    "updated_at": rec.get("updated"),
                    "_seq": raw_seq if isinstance(raw_seq, int) and not isinstance(raw_seq, bool) else -1,
                })
            items.sort(key=lambda x: (x.get("updated_at") or "", x.get("_seq", -1),
                                      x.get("workspace") or ""), reverse=True)
            for item in items:
                item.pop("_seq", None)
            return {"ok": True, "count": len(items), "workspaces": items}

    def stats(self):
        with self.lock:
            files = self._files()
            total_steps = 0
            data_bytes = 0
            for p in files:
                try:
                    data_bytes += p.stat().st_size
                    rec = json.loads(p.read_text(encoding="utf-8"))
                    if not isinstance(rec, dict):
                        continue
                    total_steps += len(rec.get("steps") or [])
                except Exception:
                    continue
            return {
                "service": self.svc.get("name", "bubba-jspace"),
                "version": "phase6",
                "host": self.host, "port": self.port,
                "data_dir": str(self.data_dir),
                "workspaces": len(files), "total_steps": total_steps,
                "data_bytes": data_bytes,
                "max_workspaces": self.max_workspaces, "max_steps_per_workspace": self.max_steps,
                "pruned_total": self.pruned_total,
                "workspace_idle_seconds": self.workspace_idle_seconds,
                "tools": self.tools,
                "model_weights": "none",
                "hosted_on": "CPU/RAM only; no GPU or llama-server child",
                "ram_limit_gb": self.svc.get("ram_limit_gb", 19.2),
                "request_count": self.request_count,
                "started": self.started,
            }


def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        server_version = "BubbaJSpace/1.0"
        timeout = store.request_timeout_s

        def setup(self):
            # Fix pass 12: whole-request deadline starts at the connection, so it
            # covers header reads and body reads together.
            super().setup()
            self._request_deadline = time.monotonic() + float(self.timeout or 30)
            # Fix pass 13: header reads share the same request deadline.
            sg.install_deadline_reader(self)

        def log_message(self, fmt, *args):
            return

        def _send(self, status, obj, action=None, workspace=None):
            if hasattr(self, "_t0"):
                self._elapsed_ms = round((time.perf_counter() - self._t0) * 1000, 2)
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            # Fix pass 10: tell a client with an unread body that the connection closes.
            # Fix pass 11: a 400 for an incomplete chunked body also closes.
            close_reply = self.command == "POST" and (
                status in (403, 413, 415)
                or (status == 400 and getattr(self, "_body_incomplete", False)))
            if close_reply:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            self.wfile.write(raw)
            self._log_entry = {
                "ts": iso_now(), "method": self.command, "path": self.path,
                "action": action, "workspace": workspace, "status": status,
                "elapsed_ms": getattr(self, "_elapsed_ms", None),
                "ok": bool(obj.get("ok", status == 200)) if isinstance(obj, dict) else None,
            }
            store._session_log(self._log_entry)
            if self.command == "POST" and (
                    status in (403, 413, 415)
                    or (status == 400 and getattr(self, "_body_incomplete", False))):
                sg.close_after_reply(self)

        def _host_ok(self):
            return sg.host_allowed(self.headers.get("Host"), store.port)

        def _body(self):
            return sg.read_json_object(self)

        def do_GET(self):
            t0 = self._t0 = time.perf_counter()
            try:
                if not self._host_ok():
                    self._send(403, {"ok": False, "error": "local host only (127.0.0.1)"}, action="blocked")
                    return
                if not sg.origin_allowed(self.headers.get("Origin"), store.port,
                                         allowed_ports=(sg.WEBSITE_PORT,)):
                    self._send(403, {"ok": False, "error": "cross-origin GET blocked; only the local website (8089) may call this service"}, action="blocked")
                    return
                path = self.path.split("?", 1)[0]
                store.request_count += 1
                if path == "/health":
                    st = store.stats()
                    self._send(200, {"status": "ok", "service": st["service"], "port": st["port"],
                                     "data_dir": st["data_dir"], "workspaces": st["workspaces"],
                                     "total_steps": st["total_steps"], "model_weights": "none"}, action="health")
                elif path in ("/tools", "/v1/tools"):
                    self._send(200, {"tools": TOOL_SCHEMAS}, action="tools")
                elif path in ("/stats", "/jspace/stats"):
                    self._send(200, store.stats(), action="stats")
                elif path in ("/", "/docs"):
                    self._send(200, {
                        "service": store.svc.get("name", "bubba-jspace"), "port": store.port,
                        "data_dir": str(store.data_dir),
                        "endpoints": ["/health", "/tools", "/stats", "/tools/jspace_open",
                                      "/tools/jspace_write_step", "/tools/jspace_read",
                                      "/tools/jspace_list", "/admin/shutdown"],
                    }, action="index")
                else:
                    self._send(404, {"ok": False, "error": "not found"})
            except Exception as e:
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
            finally:
                self._elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

        def do_POST(self):
            t0 = self._t0 = time.perf_counter()
            path = self.path.split("?", 1)[0]
            action = None
            ws = None
            try:
                if not self._host_ok():
                    sg.drain_body(self)
                    self._send(403, {"ok": False, "error": "local host only (127.0.0.1)"}, action="blocked")
                    return
                if not sg.origin_allowed(self.headers.get("Origin"), store.port,
                                         allowed_ports=(sg.WEBSITE_PORT,)):
                    sg.drain_body(self)
                    self._send(403, {"ok": False, "error": "cross-origin POST blocked; only the local website (8089) may call this service"}, action="blocked")
                    return
                if not sg.content_type_is_json(self.headers.get("Content-Type")):
                    sg.drain_body(self)
                    self._send(415, {"ok": False, "error": "POST requests must use Content-Type: application/json"}, action="blocked")
                    return
                body = self._body()
                store.request_count += 1
                if path in ("/tools/jspace_open", "/jspace/open", "/open"):
                    action = "jspace_open"
                    res = store.open_workspace(body)
                    ws = res.get("workspace")
                elif path in ("/tools/jspace_write_step", "/jspace/write_step", "/jspace/step", "/step"):
                    action = "jspace_write_step"
                    ws = body.get("workspace")
                    res = store.write_step(body)
                elif path in ("/tools/jspace_read", "/jspace/read", "/read"):
                    action = "jspace_read"
                    ws = body.get("workspace")
                    res = store.read_workspace(body)
                elif path in ("/tools/jspace_list", "/jspace/list", "/list"):
                    action = "jspace_list"
                    res = store.list_workspaces(body)
                elif path == "/admin/shutdown":
                    res = {"ok": True, "shutting_down": True}
                    self._send(200, res, action="shutdown")
                    threading.Thread(target=self._do_shutdown, daemon=True).start()
                    return
                else:
                    self._send(404, {"ok": False, "error": "not found"})
                    return
                self._send(200 if res.get("ok") is True else 400, res, action=action, workspace=ws)
            except sg.BodyTooLarge as e:
                sg.drain_body(self)
                self._send(413, {"ok": False, "error": str(e)}, action=action, workspace=ws)
            except ValueError as e:
                self._send(400, {"ok": False, "error": str(e)}, action=action, workspace=ws)
            except WorkspaceCapBusy as e:
                self._send(409, {"ok": False, "error": str(e)}, action=action, workspace=ws)
            except WorkspaceNotFound as e:
                self._send(404, {"ok": False, "error": str(e)}, action=action, workspace=ws)
            except Exception as e:
                store.log(f"request error {path}: {type(e).__name__}: {e}\n{traceback.format_exc()}")
                self._send(500, {"ok": False, "error": f"{type(e).__name__}: {e}"}, action=action, workspace=ws)
            finally:
                self._elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

        def _do_shutdown(self):
            time.sleep(0.1)
            try:
                self.server.shutdown()
            except Exception:
                pass

    return Handler


def main():
    ap = argparse.ArgumentParser(description="Bubba J-Space service on 127.0.0.1:8087")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--log-file", default=None)
    args = ap.parse_args()
    store = JSpaceStore(args.config, host=args.host, port=args.port,
                        data_dir=args.data_dir, log_file=args.log_file)
    atexit.register(lambda: store.log("Bubba J-Space service process exit"))
    sg.require_port_free(store.port, "J-Space service", store.host)
    server = sg.LocalHTTPServer((store.host, store.port), make_handler(store))
    server.daemon_threads = True
    store.log(f"Bubba J-Space service listening on http://{store.host}:{store.port} data={store.data_dir}")
    print(json.dumps({"service": store.svc.get("name", "bubba-jspace"), "host": store.host,
                      "port": store.port, "data_dir": str(store.data_dir),
                      "tools": store.tools, "model_weights": "none"}, ensure_ascii=False), flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            server.server_close()
        except Exception:
            pass
        store.log("Bubba J-Space service stopped")


if __name__ == "__main__":
    main()
