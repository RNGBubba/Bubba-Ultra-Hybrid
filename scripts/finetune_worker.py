#!/usr/bin/env python3
"""Fine-tune run worker for the BubbaAI website.

Runs one saved run folder (written by scripts/finetune_service.py). Two engines:

  dry_run  No model is loaded and no GPU work is done. It walks the dataset
           examples, writes deterministic loss values, saves checkpoint text
           files (JSON) at the set interval, and honours pause and stop control
           files at the next step. This proves the whole flow.

  local    Adapter for a real trainer command set in config/finetune.json
           (local_trainer_command, scripts/bubba_trainer.py). The trainer writes
           progress.json each step, checkpoints into the run checkpoint folder
           and prints step=N loss=X lines. On pause/stop the trainer polls
           control.json, saves its checkpoint and exits; the worker waits up to
           PAUSE_GRACE_SECONDS before it terminates the process.

The worker never edits run.json. It writes progress.json, events.jsonl and
checkpoint files. State values: running, paused, stopped, completed, failed.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


PAUSE_GRACE_SECONDS = 30.0  # time the local trainer gets to save its checkpoint on pause/stop


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def atomic_json(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # On Windows a reader (the website polling progress.json) can block the
    # replace for a few milliseconds. Retry briefly instead of killing the run.
    for attempt in range(200):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 199:
                try:
                    tmp.unlink()
                except Exception:
                    pass
                raise
            time.sleep(0.01 if attempt < 20 else 0.05)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def append_event(run_dir, event):
    event = dict(event)
    event.setdefault("time", now_iso())
    with open(run_dir / "events.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def read_control(run_dir):
    data = read_json(run_dir / "control.json", {}) or {}
    action = str(data.get("action") or "").strip().lower()
    return action if action in ("pause", "stop") else None


def clear_control(run_dir):
    try:
        (run_dir / "control.json").unlink()
    except FileNotFoundError:
        pass
    except Exception:
        pass


def list_checkpoints(checkpoints_dir):
    d = Path(checkpoints_dir)
    if not d.is_dir():
        return []
    out = []
    for p in sorted(d.iterdir()):
        if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in (".json", ".txt", ".bin", ".gguf", ".safetensors", ".pt"):
            try:
                out.append({"name": p.name, "bytes": p.stat().st_size, "path": str(p)})
            except OSError:
                pass
    return out


def save_checkpoint(run_dir, run, checkpoints_dir, progress, reason):
    cdir = Path(checkpoints_dir)
    cdir.mkdir(parents=True, exist_ok=True)
    step = int(progress["step"])
    session = int(progress["session"])
    base = f"checkpoint_s{session:02d}_{step:05d}"
    name = base + ".json"
    n = 1
    while (cdir / name).exists():
        n += 1
        name = f"{base}_{n}.json"
    seed = hashlib.sha256(
        f"{run['run_id']}|{run['model']['path']}|{run['dataset']['path']}|{step}".encode("utf-8")
    ).hexdigest()[:16]
    doc = {
        "format": "bubba-finetune-checkpoint-v1",
        "run_id": run["run_id"],
        "engine": run["engine"],
        "dry_run": run["engine"] == "dry_run",
        "session": session,
        "step": step,
        "target_steps": int(run["target_steps"]),
        "loss": progress.get("loss"),
        "reason": reason,
        "created": now_iso(),
        "base_model": run["model"]["path"],
        "dataset": run["dataset"]["path"],
        "context": run["context"],
        "settings": run["settings"],
        "adapter_digest": seed,
        "note": ("Dry-run checkpoint: a text record only. It holds no trained weights."
                 if run["engine"] == "dry_run" else "Written by the local trainer or recorded on stop."),
    }
    path = cdir / name
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    append_event(run_dir, {"event": "checkpoint", "file": name, "step": step,
                           "session": session, "reason": reason})
    return name


def dry_loss(step, target, seed_text):
    """Deterministic falling loss curve for the dry run (not a real training value)."""
    frac = max(0.0, min(1.0, step / max(1, target)))
    base = 2.35 * (1.0 - frac) ** 1.35 + 0.08
    jitter = (int(hashlib.sha256(f"{seed_text}|{step}".encode("utf-8")).hexdigest()[:6], 16) % 1000) / 100000.0
    return round(base + jitter, 4)


def run_dry(run_dir, run, progress, checkpoints_dir, target, session):
    examples = max(1, int(run["dataset"].get("examples_count") or 1))
    delay = max(0, min(1000, int(run["settings"].get("dry_run_step_delay_ms", 60)))) / 1000.0
    checkpoint_every = max(1, int(run["settings"]["checkpoint_every"]))
    step = int(progress.get("step") or 0)
    accumulated = float(progress.get("elapsed_s") or 0.0)
    started = time.perf_counter()
    seed_text = run["run_id"]
    loss = progress.get("loss")
    last_saved_step = progress.get("last_saved_step")
    append_event(run_dir, {"event": "session_start", "session": session, "step": step,
                           "target_steps": target, "engine": "dry_run"})
    while step < target:
        action = read_control(run_dir)
        if action in ("pause", "stop"):
            state = "paused" if action == "pause" else "stopped"
            saved = save_checkpoint(run_dir, run, checkpoints_dir, progress, state)
            elapsed = round(accumulated + (time.perf_counter() - started), 2)
            final = {"state": state, "step": step, "target_steps": target,
                     "percent": round(100.0 * step / max(1, target), 1), "loss": loss,
                     "elapsed_s": elapsed, "session": session, "updated": now_iso(),
                     "message": ("Paused at step " + str(step)) if state == "paused"
                                else ("Stopped cleanly at step " + str(step)),
                     "last_checkpoint": saved}
            atomic_json(run_dir / "progress.json", final)
            append_event(run_dir, {"event": "session_end", "session": session, "state": state,
                                   "step": step, "last_checkpoint": saved})
            clear_control(run_dir)
            return 0
        if delay > 0:
            time.sleep(delay)
        step += 1
        loss = dry_loss(step, target, seed_text)
        elapsed = round(accumulated + (time.perf_counter() - started), 2)
        last_checkpoint = progress.get("last_checkpoint")
        if step % checkpoint_every == 0:
            saved = save_checkpoint(run_dir, run, checkpoints_dir,
                                    {"step": step, "session": session, "loss": loss}, "step")
            last_checkpoint = saved
            last_saved_step = step
        if step == 1 or step % 5 == 0 or step == target:
            append_event(run_dir, {"event": "progress", "session": session, "step": step,
                                   "target_steps": target, "loss": loss})
        progress = {"state": "running", "step": step, "target_steps": target,
                    "percent": round(100.0 * step / max(1, target), 1), "loss": loss,
                    "elapsed_s": elapsed, "session": session, "updated": now_iso(),
                    "message": f"Step {step} of {target}",
                    "last_checkpoint": last_checkpoint,
                    "examples_seen": step, "dataset_examples": examples,
                    "last_saved_step": last_saved_step}
        atomic_json(run_dir / "progress.json", progress)
    if last_saved_step != step:
        saved = save_checkpoint(run_dir, run, checkpoints_dir, progress, "final")
    else:
        saved = progress.get("last_checkpoint")
    progress = dict(progress)
    progress.update({"state": "completed", "percent": 100.0, "updated": now_iso(),
                     "message": f"Completed {target} steps", "last_checkpoint": saved})
    atomic_json(run_dir / "progress.json", progress)
    append_event(run_dir, {"event": "session_end", "session": session, "state": "completed",
                           "step": step, "last_checkpoint": saved})
    clear_control(run_dir)
    return 0


def split_command_line(text):
    """Split a command line into args; quotes group words and are removed.

    Backslashes are kept as written, so a Windows path such as
    "C:\\Program Files\\python.exe" stays one argument without literal quotes.
    """
    parts, cur, quote = [], [], None
    s = str(text)
    i = 0
    while i < len(s):
        ch = s[i]
        if quote:
            if ch == quote:
                quote = None
            elif ch == "\\" and quote == '"' and i + 1 < len(s) and s[i + 1] == '"':
                cur.append('"')
                i += 1
            else:
                cur.append(ch)
        elif ch in "\"'":
            quote = ch
        elif ch.isspace():
            if cur:
                parts.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
        i += 1
    if quote:
        raise ValueError("unclosed quote in command")
    if cur:
        parts.append("".join(cur))
    return parts


def build_trainer_command(template, values):
    if isinstance(template, list):
        parts = [str(x) for x in template]
    else:
        parts = split_command_line(template)
    if not parts:
        raise ValueError("command is empty")
    return [part.format(**values) for part in parts]


def run_local(run_dir, run, progress, checkpoints_dir, target, session):
    """Adapter for a real trainer command (needs a GPU and an installed trainer)."""
    template = run.get("trainer_command")
    if not template:
        append_event(run_dir, {"event": "error", "error": "local_trainer_command is not configured"})
        atomic_json(run_dir / "progress.json", {
            "state": "failed", "step": int(progress.get("step") or 0), "target_steps": target,
            "percent": 0.0, "loss": None, "elapsed_s": 0.0, "session": session,
            "updated": now_iso(), "message": "Local trainer command is not configured."})
        return 1
    cdir = Path(checkpoints_dir)
    cdir.mkdir(parents=True, exist_ok=True)
    checkpoints = list_checkpoints(cdir)
    resume_path = ""
    if checkpoints:
        resume_path = checkpoints[-1]["path"]
    dataset_path = run["dataset"].get("trainer_path") or run["dataset"]["path"]
    values = {
        "model": run["model"]["path"], "dataset": dataset_path,
        "target": run.get("target") or "main_4b", "base": run.get("base_hf") or "",
        "method": run.get("method") or "qlora",
        "context": run["context"], "rank": run["settings"]["lora_rank"],
        "lr": run["settings"]["learning_rate"], "batch": run["settings"]["batch_size"],
        "grad_accum": run["settings"]["grad_accum"], "steps": target,
        "checkpoint_every": run["settings"].get("checkpoint_every"),
        "step": int(progress.get("step") or 0), "checkpoint_dir": str(cdir),
        "resume_checkpoint": resume_path, "run_dir": str(run_dir),
        "ram_pct": run["settings"].get("ram_budget_pct", 60),
        "eval_dataset": (run.get("heldout") or {}).get("eval_path") or run["dataset"].get("heldout_path") or "",
    }
    try:
        cmd = build_trainer_command(template, values)
    except Exception as e:
        append_event(run_dir, {"event": "error", "error": f"bad local_trainer_command: {e}"})
        atomic_json(run_dir / "progress.json", {
            "state": "failed", "step": int(progress.get("step") or 0), "target_steps": target,
            "percent": 0.0, "loss": None, "elapsed_s": 0.0, "session": session,
            "updated": now_iso(), "message": f"Bad local trainer command: {e}"})
        return 1
    log_path = run_dir / f"trainer-session-{session}.log"
    append_event(run_dir, {"event": "session_start", "session": session,
                           "step": int(progress.get("step") or 0), "target_steps": target,
                           "engine": "local", "target": run.get("target") or "main_4b", "command": cmd})
    step = int(progress.get("step") or 0)
    loss = progress.get("loss")
    elapsed0 = float(progress.get("elapsed_s") or 0.0)
    t0 = time.perf_counter()
    step_re = re.compile(r"step\s*[=:]\s*(\d+)", re.I)
    loss_re = re.compile(r"loss\s*[=:]\s*([0-9]+(?:\.[0-9]+)?)", re.I)
    stopped = None
    with open(log_path, "ab") as logf:
        try:
            proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, cwd=str(run_dir))
        except Exception as e:
            error_text = f"Could not start the trainer command: {type(e).__name__}: {e}"
            append_event(run_dir, {"event": "error", "error": error_text})
            atomic_json(run_dir / "progress.json", {
                "state": "failed", "step": int(progress.get("step") or 0), "target_steps": target,
                "percent": 0.0, "loss": None, "elapsed_s": 0.0, "session": session,
                "updated": now_iso(), "message": error_text})
            clear_control(run_dir)
            return 1
        try:
            while proc.poll() is None:
                action = read_control(run_dir)
                if action in ("pause", "stop"):
                    stopped = "paused" if action == "pause" else "stopped"
                    # Save hook: the trainer polls control.json, saves its checkpoint and
                    # exits on its own. Give it a short grace time before the hard kill
                    # (terminate on Windows ends the process with no chance to save).
                    deadline = time.perf_counter() + PAUSE_GRACE_SECONDS
                    while proc.poll() is None and time.perf_counter() < deadline:
                        time.sleep(0.1)
                    if proc.poll() is None:
                        proc.terminate()
                        try:
                            proc.wait(timeout=10)
                        except Exception:
                            proc.kill()
                    break
                time.sleep(0.1)
        finally:
            if proc.poll() is None:
                proc.kill()
    for raw in log_path.read_bytes().decode("utf-8", errors="replace").splitlines()[-500:]:
        m = step_re.search(raw)
        if m:
            try:
                cand = int(m.group(1))
                if step < cand <= target:
                    step = cand
            except Exception:
                pass
        m = loss_re.search(raw)
        if m:
            try:
                loss = round(float(m.group(1)), 4)
            except Exception:
                pass
    final_progress = read_json(run_dir / "progress.json", {}) or {}
    trainer_state = str(final_progress.get("state") or "") if isinstance(final_progress, dict) else ""
    trainer_step = final_progress.get("step") if isinstance(final_progress, dict) else None
    if isinstance(trainer_step, int) and step < trainer_step <= target:
        step = trainer_step
    elapsed = round(elapsed0 + (time.perf_counter() - t0), 2)
    checkpoints = list_checkpoints(cdir)
    last_checkpoint = checkpoints[-1]["name"] if checkpoints else progress.get("last_checkpoint")
    if stopped:
        state = stopped
        message = ("Paused by control file; trainer stopped." if stopped == "paused"
                   else "Stopped cleanly; trainer stopped.")
    elif proc.returncode == 0:
        if trainer_state in ("paused", "stopped"):
            state = trainer_state
            message = final_progress.get("message") or f"Trainer ended as {trainer_state} at step {step}."
        elif trainer_state == "completed" or step >= target:
            state = "completed"
            message = f"Trainer finished with exit code 0 ({step} of {target} target steps)."
        else:
            state = "failed"
            message = (f"Trainer exited with code 0 at step {step} of {target} without completing "
                       f"(progress state {trainer_state or 'missing'}); see {log_path.name}.")
    else:
        state = "failed"
        message = (final_progress.get("message") if isinstance(final_progress, dict) else None) \
            or f"Trainer exited with code {proc.returncode}; see {log_path.name}."
    progress = dict(final_progress) if isinstance(final_progress, dict) else {}
    heldout_file = run_dir / "heldout_eval.json"
    heldout_expected = bool((run.get("heldout") or {}).get("eval_path") or run["dataset"].get("heldout_path"))
    heldout_status = "measured" if (heldout_file.is_file() and heldout_expected) else ("not_measured" if heldout_expected else "none")
    progress.update({"state": state, "step": step, "target_steps": target,
                "percent": round(100.0 * min(step, target) / max(1, target), 1),
                "loss": loss, "elapsed_s": elapsed, "session": session,
                "updated": now_iso(), "message": message, "last_checkpoint": last_checkpoint,
                "heldout_status": heldout_status})
    atomic_json(run_dir / "progress.json", progress)
    append_event(run_dir, {"event": "session_end", "session": session, "state": state,
                           "step": step, "returncode": proc.returncode})
    clear_control(run_dir)
    return 0 if state in ("completed", "paused", "stopped") else 1


def main():
    ap = argparse.ArgumentParser(description="Run one BubbaAI fine-tune job")
    ap.add_argument("--run-dir", required=True)
    args = ap.parse_args()
    run_dir = Path(args.run_dir).resolve()
    run = read_json(run_dir / "run.json")
    if not isinstance(run, dict):
        print("run.json is missing or unreadable", file=sys.stderr)
        return 2
    progress = read_json(run_dir / "progress.json", {}) or {}
    target = int(run.get("target_steps") or progress.get("target_steps") or 1)
    sessions = run.get("sessions") or []
    session = int(sessions[-1]["session"]) if sessions else 1
    checkpoints_dir = Path(run["checkpoints_dir"])
    if run.get("engine") == "local":
        return run_local(run_dir, run, progress, checkpoints_dir, target, session)
    return run_dry(run_dir, run, progress, checkpoints_dir, target, session)


if __name__ == "__main__":
    sys.exit(main())
