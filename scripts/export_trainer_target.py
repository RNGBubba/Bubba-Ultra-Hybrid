#!/usr/bin/env python3
"""Export path for a finished fine-tune run, by target.

Reads {run_dir}/run.json and config/finetune.json (targets[target].export) and
writes {run_dir}/export_plan.json: what export produces, how it is installed and
how to switch back.

  chat_gguf       main_4b, drafter_08b, drafter_2b: merge + convert + quantize
                  through scripts/export_finetune_model.py (Q4_K_M, new file name).
  lora_gguf       sidecar_9b: LoRA GGUF adapter (llama-server --lora) or a
                  sharded merge. NEVER a normal bf16 merge on this PC (about
                  38.6 GB RAM needed). Plan only: the --lora option in the
                  config generator and the adapter conversion are not built.
  embedding_gguf  embedder_06b: adapter is saved; merge/convert waits for the
                  Qwen3 embedding converter path. Plan only, and the memory
                  database must be backed up and re-embedded after a swap.
  reranking_gguf  reranker_06b: same placeholder; the GGUF must keep the
                  cls.output.weight classifier head or scores are near zero.
  mtp_gguf / mmproj_gguf: placeholder entries (trainer not built yet).

--plan-only writes the plan and exits; it imports no torch and loads no model.
A real export only runs when the owner presses Export (or runs this script).
Design: GamePlan/49-trainer-sidecars-design.md, GamePlan/52-trainer-sidecars-build.md.
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def atomic_json(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + f".tmp{__import__('os').getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    __import__("os").replace(tmp, path)


def name_prefix(target_id):
    return {
        "main_4b": "Bubba-4B-FT",
        "drafter_08b": "Qwen3.5-0.8B-FT",
        "drafter_2b": "Qwen3.5-2B-FT",
        "sidecar_9b": "Ornith-1.5-9B-FT",
    }.get(target_id, target_id + "-FT")


def build_plan(run_dir, cfg, name=None):
    run = read_json(run_dir / "run.json", {}) or {}
    target_id = str(run.get("target") or "main_4b")
    targets = cfg.get("targets") if isinstance(cfg.get("targets"), dict) else {}
    tcfg = targets.get(target_id) or {}
    export = tcfg.get("export") if isinstance(tcfg.get("export"), dict) else run.get("export_plan") or {}
    etype = str(export.get("type") or ("chat_gguf" if target_id == "main_4b" else "unknown"))
    adapter = Path(run.get("checkpoints_dir") or "") / "adapter_final"
    stamp = time.strftime("%Y%m%d-%H%M")
    new_name = name or f"{name_prefix(target_id)}-{stamp}"
    base_hf = run.get("base_hf") or (str(ROOT / str(tcfg.get("base_hf") or "")) if tcfg.get("base_hf") else "")
    plan = {
        "format": "bubba-export-plan-v1",
        "run_id": run_dir.name,
        "target": target_id,
        "target_title": run.get("target_title") or tcfg.get("title") or target_id,
        "export_type": etype,
        "title": export.get("title") or "Export",
        "tool": export.get("tool") or "export_trainer_target.py",
        "implemented": bool(export.get("implemented")),
        "adapter_dir": str(adapter),
        "adapter_present": adapter.is_dir() and (adapter / "adapter_config.json").is_file(),
        "base": base_hf,
        "produces": export.get("files") or "",
        "files_on_disk": [],
        "install": export.get("install") or "No install plan recorded for this target.",
        "switch_back": export.get("switch_back") or "Restore the previous file and config entry.",
        "needs_reembed": bool(export.get("needs_reembed")),
        "note": export.get("note") or "",
        "command": None,
        "made": now_iso(),
    }
    if target_id == "sidecar_9b":
        plan["route"] = "lora_gguf_adapter_or_sharded_merge"
        plan["note"] = ("Never a normal bf16 merge on this PC (about 38.6 GB RAM needed). "
                        "Use a LoRA GGUF adapter with llama-server --lora, or a sharded merge script. "
                        "The --lora option in scripts/phase3_slot_config.py and the adapter conversion are not built yet.")
        plan["implemented"] = False
    elif etype == "chat_gguf":
        plan["route"] = "export_finetune_model"
        script = ROOT / "scripts" / "export_finetune_model.py"
        plan["command"] = [str(script), "--base", base_hf, "--adapter", str(adapter),
                           "--name", new_name, "--quant", str(export.get("quant") or "Q4_K_M")]
        plan["produces"] = f"models/{new_name}-{export.get('quant') or 'Q4_K_M'}.gguf (new name; the base file is never overwritten)"
    elif etype in ("embedding_gguf", "reranking_gguf"):
        plan["route"] = "plan_only_waiting_for_converter"
        plan["note"] = ("Placeholder: the trainer saved the adapter. The merge and convert step waits for the "
                        "Qwen3 embedding/reranker converter path in llama.cpp; this PC does no heavy export now.")
        plan["implemented"] = False
    else:
        plan["route"] = "placeholder"
        plan["note"] = plan["note"] or "Placeholder entry: this target's trainer and export are not built yet."
        plan["implemented"] = False
    return run, plan


def main(argv=None):
    ap = argparse.ArgumentParser(description="Export plan and export for one fine-tune run target")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--config", default=str(ROOT / "config" / "finetune.json"))
    ap.add_argument("--name", default="", help="new model name (default: <prefix>-<timestamp>)")
    ap.add_argument("--plan-only", action="store_true", help="write export_plan.json and stop; no torch, no model")
    ap.add_argument("--python", default="", help="Python for export_finetune_model.py (default: training venv)")
    args = ap.parse_args(argv)
    run_dir = Path(args.run_dir).resolve()
    if not run_dir.is_dir():
        raise SystemExit(f"run folder not found: {run_dir}")
    cfg = read_json(args.config, {}) or {}
    run, plan = build_plan(run_dir, cfg, name=args.name or None)
    atomic_json(run_dir / "export_plan.json", plan)
    if args.plan_only:
        print(json.dumps({"ok": True, "plan_only": True, "plan": plan}, indent=2, ensure_ascii=False))
        return 0

    if not plan["implemented"]:
        record = {"ok": False, "time": now_iso(), "status": "placeholder", "plan": plan,
                  "message": plan["note"] or "Export for this target is not built yet."}
        atomic_json(run_dir / "export_record.json", record)
        print(json.dumps(record, indent=2, ensure_ascii=False))
        return 2
    if not plan["adapter_present"]:
        record = {"ok": False, "time": now_iso(), "status": "no_adapter", "plan": plan,
                  "message": f"No finished adapter folder at {plan['adapter_dir']}. Finish the run first."}
        atomic_json(run_dir / "export_record.json", record)
        print(json.dumps(record, indent=2, ensure_ascii=False))
        return 2

    python = args.python
    if not python:
        cmd0 = cfg.get("local_trainer_command")
        if isinstance(cmd0, list) and cmd0:
            python = str(cmd0[0])
        elif isinstance(cmd0, str) and cmd0.strip():
            python = cmd0.strip().split()[0].strip('"')
        else:
            python = sys.executable
    cmd = [python, "-B"] + list(plan["command"])
    script = Path(plan["command"][0])
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    tail = (proc.stdout or "")[-4000:] + (("\n" + proc.stderr[-2000:]) if proc.stderr else "")
    record = {"ok": proc.returncode == 0, "time": now_iso(), "status": "ran" if proc.returncode == 0 else "failed",
              "command": cmd, "returncode": proc.returncode, "elapsed_s": round(time.perf_counter() - t0, 1),
              "output_tail": tail, "plan": plan}
    atomic_json(run_dir / "export_record.json", record)
    print(json.dumps(record, indent=2, ensure_ascii=False))
    print(f"Next: {plan['install']}")
    return 0 if proc.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
