#!/usr/bin/env python3
"""Export path for a finished fine-tune run, by target.

Reads {run_dir}/run.json and config/finetune.json (targets[target].export) and
writes {run_dir}/export_plan.json: what export produces (files and folders),
the steps and commands, which tools are on disk, what the site or memory
service loads after, and how to switch back.

  chat_gguf        main_4b, drafter_08b, drafter_2b: merge + convert + quantize
                   through scripts/export_finetune_model.py (Q4_K_M, new name).
  embedding_gguf   embedder_06b: merge the LoRA adapter into the bf16 base (CPU),
                   convert to GGUF, quantize Q8_0, copy to models/, then set
                   config/memory.json models.embed.path and re-embed the memory
                   database after a backup. Output numbers stay 1024.
  reranking_gguf   reranker_06b: same merge/convert/quantize to Q8_0; the GGUF
                   must keep the classifier head and the yes/no labels (check
                   cls.output.weight and a known relevant/irrelevant pair, or
                   scores come back near zero); set models.rerank.path; no
                   re-embed needed.
  lora_gguf        sidecar_9b: LoRA GGUF adapter that llama-server --lora loads
                   (about 50 to 100 MB), or the sharded merge fallback. NEVER a
                   normal bf16 merge on this PC (about 38.6 GB RAM needed).
  mtp_gguf / mmproj_gguf: placeholder entries (trainer not built yet).

`--plan-only` builds and writes the plan and exits: it imports no torch and
loads no model. A real export only runs when the owner presses Export (or runs
this script). The conversion tools (llama.cpp converter scripts in
training/llama.cpp, and the --lora option in the config generator) are checked
for presence only; this script never installs, builds or downloads them.
Design: GamePlan/49-trainer-sidecars-design.md, GamePlan/52-trainer-sidecars-build.md.
"""
import argparse
import json
import os
import shutil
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
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def unique_target(folder, name):
    folder = Path(folder)
    target = folder / name
    stem, ext = target.stem, target.suffix
    n = 2
    while target.exists():
        target = folder / f"{stem}-{n}{ext}"
        n += 1
    return target


def name_prefix(target_id):
    return {
        "main_4b": "Bubba-4B-FT",
        "drafter_08b": "Qwen3.5-0.8B-FT",
        "drafter_2b": "Qwen3.5-2B-FT",
        "sidecar_9b": "Ornith-1.5-9B-FT",
        "embedder_06b": "embed",
        "reranker_06b": "rerank",
    }.get(target_id, target_id + "-FT")


def tool_paths(root):
    root = Path(root)
    conv = root / "training" / "llama.cpp"
    return {
        "converter": {"name": "convert_hf_to_gguf.py", "path": str(conv / "convert_hf_to_gguf.py"),
                      "present": (conv / "convert_hf_to_gguf.py").is_file()},
        "lora_converter": {"name": "convert_lora_to_gguf.py", "path": str(conv / "convert_lora_to_gguf.py"),
                           "present": (conv / "convert_lora_to_gguf.py").is_file()},
        "gguf_dump": {"name": "gguf_dump.py", "path": str(conv / "gguf_dump.py"),
                      "present": (conv / "gguf_dump.py").is_file()},
        "quantize": {"name": "llama-quantize.exe",
                     "path": str(root / "tools" / "llama.cpp" / "b13435" / "llama-quantize.exe"),
                     "present": (root / "tools" / "llama.cpp" / "b13435" / "llama-quantize.exe").is_file()},
    }


def memory_loader(root, kind):
    """What the memory service loads for this kind, from config/memory.json."""
    cfg_path = Path(root) / "config" / "memory.json"
    cfg = read_json(cfg_path, {}) or {}
    models = cfg.get("models") if isinstance(cfg.get("models"), dict) else {}
    key = "embed" if kind == "embedder" else "rerank"
    entry = models.get(key) if isinstance(models.get(key), dict) else {}
    return {
        "config": str(cfg_path),
        "key": f"models.{key}.path",
        "current_path": entry.get("path") or "",
        "service": entry.get("name") or "",
        "alias": entry.get("alias") or "",
        "port": entry.get("port"),
        "mode_flag": entry.get("mode_flag") or "",
        "restart": "restart the memory service after the config change (Start-Bubba.cmd or the memory service command)",
    }


def build_plan(run_dir, cfg, name=None, root=None):
    root = Path(root or ROOT)
    run_dir = Path(run_dir)
    tools = tool_paths(root)
    run = read_json(run_dir / "run.json", {}) or {}
    target_id = str(run.get("target") or "main_4b")
    targets = cfg.get("targets") if isinstance(cfg.get("targets"), dict) else {}
    tcfg = targets.get(target_id) or {}
    export = tcfg.get("export") if isinstance(tcfg.get("export"), dict) else run.get("export_plan") or {}
    etype = str(export.get("type") or ("chat_gguf" if target_id == "main_4b" else "unknown"))
    adapter = Path(run.get("checkpoints_dir") or "") / "adapter_final"
    stamp = time.strftime("%Y%m%d-%H%M")
    new_name = name or f"{name_prefix(target_id)}-{stamp}"
    base_hf = run.get("base_hf") or (str(root / str(tcfg.get("base_hf") or "")) if tcfg.get("base_hf") else "")
    quant = str(export.get("quant") or ("Q8_0" if etype in ("embedding_gguf", "reranking_gguf") else "Q4_K_M"))
    merged_dir = root / "training" / "merged" / new_name
    gguf_dir = root / "training" / "gguf"
    bf16_gguf = gguf_dir / f"{new_name}-BF16.gguf"
    quant_name = f"{new_name}-{quant}"
    quant_gguf = gguf_dir / f"{quant_name}.gguf"
    models_dir = root / "models"

    plan = {
        "format": "bubba-export-plan-v2",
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
        "quant": quant,
        "produces": export.get("files") or "",
        "files_planned": [],
        "install": export.get("install") or "No install plan recorded for this target.",
        "switch_back": export.get("switch_back") or "Restore the previous file and config entry.",
        "needs_reembed": bool(export.get("needs_reembed")),
        "note": export.get("note") or "",
        "command": None,
        "steps": [],
        "tools": tools,
        "tools_ready": False,
        "waiting": [],
        "made": now_iso(),
    }

    if target_id == "sidecar_9b" or etype == "lora_gguf":
        adapter_gguf = gguf_dir / f"{new_name}-lora.gguf"
        shard_dir = root / "training" / "merged" / f"{new_name}-shards"
        plan.update({
            "route": "lora_gguf_adapter",
            "title": export.get("title") or "LoRA GGUF adapter (llama-server --lora) or sharded merge",
            "implemented": False,
            "produces": (f"primary: {adapter_gguf} (LoRA GGUF adapter, about 50 to 100 MB) served by "
                         f"llama-server --lora on the Ornith base; fallback: a new Ornith GGUF after a "
                         f"sharded merge ({quant}, current Ornith file is 5.78 GB)"),
            "files_planned": [
                {"path": str(adapter_gguf), "kind": "lora_gguf_adapter",
                 "what": "LoRA GGUF adapter for llama-server --lora (f16)"},
                {"path": str(shard_dir), "kind": "sharded_merge_folder",
                 "what": "fallback only: merged base in shards on disk, never a full bf16 merge in RAM"},
            ],
            "note": ("Never a normal bf16 merge on this PC (about 38.6 GB RAM needed for base + merged copy). "
                     "Use the LoRA GGUF adapter with llama-server --lora, or the sharded merge fallback."),
            "routes": [
                {"id": "lora_gguf_adapter", "title": "LoRA GGUF adapter (primary route)",
                 "produces": str(adapter_gguf),
                 "steps": [
                     {"title": "convert the LoRA adapter to a GGUF adapter",
                      "kind": "command", "needs": "lora_converter",
                      "command": ["python", "-B", tools["lora_converter"]["path"], "--base", base_hf,
                                  "--outtype", "f16", "--outfile", str(adapter_gguf)],
                      "output": str(adapter_gguf)},
                     {"title": "serve it with llama-server --lora",
                      "kind": "config", "needs": "generator_lora_option",
                      "detail": ("Add a lora key for the Ornith entry in config/ornith.json and --lora support "
                                 "in scripts/phase3_slot_config.py (not built yet), run "
                                 "python -B scripts/phase3_slot_config.py, restart llama-swap. The site then "
                                 "loads bubba-9b (Mode B) and bubba-9b-long (Mode C) as the Ornith base GGUF "
                                 "plus this adapter.")},
                     {"title": "evaluate before keeping",
                      "kind": "verify",
                      "detail": ("Run the coding task, the Code benchmark checks and the Mode B/C memory "
                                 "budgets. Mode C is already tight (about 949 MiB free on the 12 GB card).")},
                     {"title": "switch back",
                      "kind": "switch_back",
                      "detail": "Remove the lora key (or restore the old config/ornith.json) and regenerate llama-swap.yaml."},
                 ],
                 "waiting": ["lora_converter (training/llama.cpp/convert_lora_to_gguf.py)",
                             "generator_lora_option (--lora in scripts/phase3_slot_config.py and config/ornith.json)"]},
                {"id": "sharded_merge", "title": "Sharded merge (fallback route)",
                 "produces": str(shard_dir),
                 "steps": [
                     {"title": "merge the adapter into the base in shards",
                      "kind": "script", "needs": "sharded_merge_script",
                      "detail": ("Merge one block group at a time in a script (for example "
                                 "scripts/merge_lora_sharded.py, not built) so RAM stays under the 32 GB "
                                 "limit; save the merged shards to disk."),
                      "output": str(shard_dir)},
                     {"title": "convert and quantize",
                      "kind": "command", "needs": "converter",
                      "command": ["python", "-B", tools["converter"]["path"], str(shard_dir),
                                  "--outtype", "bf16", "--outfile", str(bf16_gguf), "--no-mtp"],
                      "output": str(bf16_gguf)},
                     {"title": "quantize to " + quant,
                      "kind": "command", "needs": "quantize",
                      "command": [tools["quantize"]["path"], str(bf16_gguf), str(quant_gguf), quant],
                      "output": str(quant_gguf)},
                     {"title": "install as a new Ornith entry",
                      "kind": "config",
                      "detail": ("Copy the new GGUF into models/ under a new name, point a new or existing "
                                 "Ornith entry in config/ornith.json at it, regenerate llama-swap.yaml and "
                                 "restart. Switch back by restoring the old path.")},
                 ],
                 "waiting": ["sharded_merge_script", "converter"]},
            ],
            "install": ("Primary: copy the adapter path into config/ornith.json (lora key, after --lora support "
                        "is added to scripts/phase3_slot_config.py), run python -B scripts/phase3_slot_config.py "
                        "and restart llama-swap; the site loads bubba-9b / bubba-9b-long as base plus adapter. "
                        "Fallback: sharded merge, convert, quantize, then a new Ornith entry."),
            "switch_back": ("Remove the lora key from config/ornith.json (or restore the old entry) and "
                            "regenerate llama-swap.yaml."),
        })
        waiting = ["lora_converter", "generator_lora_option"]
        if not tools["lora_converter"]["present"]:
            plan["waiting"].append(f"convert_lora_to_gguf.py is not in training/llama.cpp ({tools['lora_converter']['path']})")
        plan["waiting"].append("--lora option in scripts/phase3_slot_config.py and config/ornith.json (not built yet)")
        plan["waiting"].append("sharded merge script (fallback, not built yet)")
        plan["tools_ready"] = False
        plan["steps"] = plan["routes"][0]["steps"]
        return run, plan

    if etype in ("embedding_gguf", "reranking_gguf"):
        kind = "embedder" if etype == "embedding_gguf" else "reranker"
        loader = memory_loader(root, kind)
        new_models_file = models_dir / f"{quant_name}.gguf"
        tools_ok = bool(tools["converter"]["present"] and tools["quantize"]["present"])
        merge_fn = "merge_auto"
        convert_step = {
            "title": "convert the merged folder to GGUF",
            "kind": "command", "needs": "converter",
            "command": ["python", "-B", tools["converter"]["path"], str(merged_dir),
                        "--outtype", "f16", "--outfile", str(bf16_gguf)],
            "output": str(bf16_gguf),
        }
        verify = {
            "title": "verify the GGUF before use",
            "kind": "verify",
            "detail": ("Dump the GGUF metadata (gguf_dump.py or the model info view) and confirm the "
                       + ("pooling type and the 1024 embedding size; then one memory search must return "
                          "1024 numbers" if kind == "embedder" else
                          "reranker classifier tensors and the yes/no labels; then test /v1/rerank with one "
                          "known relevant and one irrelevant pair (near-zero scores mean the head is missing)")),
        }
        if tools["gguf_dump"]["present"]:
            verify["command"] = ["python", "-B", tools["gguf_dump"]["path"], str(quant_gguf)]
        config_step = {
            "title": f"point the memory service at the new file",
            "kind": "config",
            "detail": (f"Set {loader['key']} in {loader['config']} from '{loader['current_path']}' to "
                       f"'models/{new_models_file.name}' (the memory service starts its "
                       f"{'embed' if kind == 'embedder' else 'rerank'} child on port {loader['port']} "
                       f"with {loader['mode_flag']} and alias {loader['alias']}); then {loader['restart']}."),
        }
        steps = [
            {"title": "merge the LoRA adapter into the bf16 base on the CPU",
             "kind": "merge", "needs": "torch", "function": merge_fn,
             "base": base_hf, "adapter": str(adapter), "output": str(merged_dir),
             "detail": "Loads the 1.2 GB base in bf16 on the CPU, merges the adapter, saves safe tensors."},
            convert_step,
            {"title": "quantize to " + quant,
             "kind": "command", "needs": "quantize",
             "command": [tools["quantize"]["path"], str(bf16_gguf), str(quant_gguf), quant],
             "output": str(quant_gguf)},
            verify,
            {"title": "copy the new file into models/ under a new name",
             "kind": "copy", "source": str(quant_gguf), "target": str(new_models_file),
             "detail": "Never overwrites an existing model file; a name clash adds -2, -3, ..."},
            config_step,
        ]
        if kind == "embedder":
            steps.append({
                "title": "back up and re-embed the memory database",
                "kind": "reembed", "needs": "owner_action",
                "detail": ("Back up memory/memory.db and record its SHA-256, then re-embed every chunk in one "
                           "transaction with the new embedder, check the row count and 1024 numbers per vector, "
                           "and run the recall check (18/18 baseline). The 1024 output size must not change."),
            })
        plan.update({
            "route": "embed_rerank_gguf",
            "title": export.get("title") or ("Embedder GGUF (Q8_0) plus re-embed" if kind == "embedder"
                                             else "Reranker GGUF (Q8_0)"),
            "implemented": True,
            "tools_ready": tools_ok,
            "steps": steps,
            "files_planned": [
                {"path": str(merged_dir), "kind": "merged_bf16_folder",
                 "what": "merged bf16 safetensors folder on the project drive"},
                {"path": str(bf16_gguf), "kind": "bf16_gguf",
                 "what": "intermediate GGUF before quantization"},
                {"path": str(quant_gguf), "kind": "quantized_gguf", "what": f"{quant} GGUF in training/gguf"},
                {"path": str(new_models_file), "kind": "model_file",
                 "what": f"the file the memory service will load after the config change ({quant})"},
            ],
            "produces": (f"models/{new_models_file.name} ({quant} GGUF, new name; the current file is "
                         f"never overwritten)"),
            "memory": loader,
            "install": (f"After the export: set {loader['key']} in {loader['config']} from "
                        f"'{loader['current_path']}' to 'models/{new_models_file.name}' and restart the memory "
                        f"service; the memory service starts its child on port {loader['port']} with "
                        f"{loader['mode_flag']} and alias {loader['alias']}."
                        + (" Then back up memory/memory.db and re-embed every chunk (1024 numbers must stay 1024)."
                           if kind == "embedder" else " No re-embed is needed.")),
            "switch_back": (f"Set {loader['key']} back to '{loader['current_path']}' and restart the memory "
                            f"service" + ("; for the embedder also restore the memory database backup." if kind == "embedder"
                                         else ".")),
            "needs_reembed": kind == "embedder",
            "note": ("Needs the llama.cpp converter scripts in training/llama.cpp and the merge step in the "
                     "training Python (torch). " + ("The Qwen3 embedding converter support must be in the "
                     "converter build you copy there." if kind == "embedder" else
                     "The Qwen3 reranker converter support must be in the converter build you copy there.")),
        })
        if not tools["converter"]["present"]:
            plan["waiting"].append(f"converter: {tools['converter']['name']} is not in training/llama.cpp "
                                   f"({tools['converter']['path']})")
        if not tools["quantize"]["present"]:
            plan["waiting"].append(f"quantize: {tools['quantize']['path']} is missing")
        if not tools["gguf_dump"]["present"]:
            plan["waiting"].append("gguf_dump.py (optional metadata check tool) is not in training/llama.cpp; "
                                   "verify the GGUF with the model info view instead")
        return run, plan

    if etype == "chat_gguf":
        plan["route"] = "export_finetune_model"
        plan["implemented"] = bool(export.get("implemented"))
        script = root / "scripts" / "export_finetune_model.py"
        plan["command"] = [str(script), "--base", base_hf, "--adapter", str(adapter),
                           "--name", new_name, "--quant", quant]
        plan["produces"] = (f"models/{new_name}-{quant}.gguf (new name; the base file is never overwritten)")
        plan["files_planned"] = [
            {"path": str(merged_dir), "kind": "merged_bf16_folder", "what": "merged bf16 safetensors folder"},
            {"path": str(bf16_gguf), "kind": "bf16_gguf", "what": "intermediate GGUF"},
            {"path": str(quant_gguf), "kind": "quantized_gguf", "what": f"{quant} GGUF in training/gguf"},
            {"path": str(models_dir / f"{new_name}-{quant}.gguf"), "kind": "model_file",
             "what": "the new model file the site loads after it is added to the model list"},
        ]
        plan["tools_ready"] = bool(tools["converter"]["present"] and tools["quantize"]["present"])
        if not tools["converter"]["present"]:
            plan["waiting"].append(f"converter: {tools['converter']['name']} is not in training/llama.cpp "
                                   f"({tools['converter']['path']})")
        if not tools["quantize"]["present"]:
            plan["waiting"].append(f"quantize: {tools['quantize']['path']} is missing")
        return run, plan

    plan["route"] = "placeholder"
    plan["implemented"] = False
    plan["note"] = plan["note"] or "Placeholder entry: this target's trainer and export are not built yet."
    plan["waiting"].append("trainer and export not built yet")
    plan["steps"] = [{"title": "placeholder", "kind": "waiting", "detail": plan["note"]}]
    return run, plan


def merge_auto(base, adapter, merged_dir, kind):
    """Merge a LoRA adapter into the bf16 base on the CPU (needs torch; owner's run only)."""
    import torch
    from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel
    merged_dir = Path(merged_dir)
    merged_dir.mkdir(parents=True, exist_ok=True)
    cls = AutoModelForCausalLM if kind == "reranker" else AutoModel
    print(f"merge: loading base in bf16 on CPU: {base}", flush=True)
    model = cls.from_pretrained(str(base), dtype=torch.bfloat16, device_map="cpu",
                                local_files_only=True)
    model = PeftModel.from_pretrained(model, str(adapter), is_trainable=False)
    if hasattr(model.base_model, "merge_and_unload"):
        merged = model.base_model.merge_and_unload()
    else:
        merged = model.merge_and_unload()
    merged.save_pretrained(str(merged_dir), safe_serialization=True)
    try:
        AutoTokenizer.from_pretrained(str(adapter), local_files_only=True).save_pretrained(str(merged_dir))
    except Exception:
        AutoTokenizer.from_pretrained(str(base), local_files_only=True).save_pretrained(str(merged_dir))
    print(f"merge: saved merged model to {merged_dir}", flush=True)


def run_step(title, cmd, log_path):
    print(f"{title}: {' '.join(str(c) for c in cmd)}", flush=True)
    t0 = time.perf_counter()
    with open(log_path, "ab") as logf:
        logf.write((f"\n[{now_iso()}] {title}: {cmd}\n").encode("utf-8"))
        logf.flush()
        proc = subprocess.run(cmd, stdout=logf, stderr=subprocess.STDOUT)
    print(f"{title}: exit {proc.returncode} in {time.perf_counter() - t0:.1f} s (log {log_path})", flush=True)
    if proc.returncode != 0:
        raise RuntimeError(f"{title} failed with exit code {proc.returncode}; see {log_path}")


def run_embed_rerank_export(run_dir, plan, python):
    """Real embed/rerank export: merge, convert, quantize, verify note, copy. Owner's run only."""
    kind = "embedder" if plan["export_type"] == "embedding_gguf" else "reranker"
    steps = plan["steps"]
    if not plan["adapter_present"]:
        return {"ok": False, "status": "no_adapter", "time": now_iso(), "plan": plan,
                "message": f"No finished adapter folder at {plan['adapter_dir']}. Finish the run first."}, 2
    missing = [w for w in plan.get("waiting", []) if not w.startswith("gguf_dump.py")]
    if missing or not plan.get("tools_ready"):
        return {"ok": False, "status": "waiting", "time": now_iso(), "plan": plan,
                "message": "Export waits for: " + ("; ".join(missing) or "the converter and quantize tools")}, 3
    merged_dir = Path(steps[0]["output"])
    bf16_gguf = Path(steps[1]["output"])
    quant_gguf = Path(steps[2]["output"])
    log_path = quant_gguf.parent / f"export-{plan['run_id']}-{plan['target']}.log"
    quant_gguf.parent.mkdir(parents=True, exist_ok=True)
    try:
        merge_auto(plan["base"], plan["adapter_dir"], merged_dir, kind)
    except Exception as e:
        return {"ok": False, "status": "merge_failed", "time": now_iso(), "plan": plan,
                "message": f"merge failed: {type(e).__name__}: {e}"}, 1
    try:
        run_step("convert", [python, "-B"] + steps[1]["command"][1:], log_path)
        run_step("quantize", steps[2]["command"], log_path)
    except Exception as e:
        return {"ok": False, "status": "convert_failed", "time": now_iso(), "plan": plan,
                "message": str(e)}, 1
    if steps[3].get("command"):
        try:
            dump = subprocess.run(steps[3]["command"], capture_output=True, text=True, timeout=120)
            (quant_gguf.parent / f"gguf-dump-{quant_gguf.stem}.txt").write_text(
                (dump.stdout or "") + "\n" + (dump.stderr or ""), encoding="utf-8")
            if kind == "reranker" and "cls.output" not in (dump.stdout or "") and "score" not in (dump.stdout or ""):
                print("verify: no classifier tensor name found in the dump; check the reranker head by hand.", flush=True)
        except Exception as e:
            print(f"verify: gguf_dump could not run: {type(e).__name__}: {e}", flush=True)
    copied = None
    model_entry = next((f for f in plan.get("files_planned", []) if f.get("kind") == "model_file"), None)
    if quant_gguf.is_file() and model_entry:
        models_dir = Path(model_entry["path"]).parent
        target = unique_target(models_dir, Path(model_entry["path"]).name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(quant_gguf, target)
        copied = str(target)
    record = {"ok": bool(copied), "status": "ran" if copied else "failed", "time": now_iso(),
              "plan": plan, "copied_to": copied, "log": str(log_path),
              "message": None if copied else "quantized GGUF was not produced; see the log."}
    record["next"] = plan["install"]
    return record, (0 if copied else 1)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Export plan and export for one fine-tune run target")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--config", default=str(ROOT / "config" / "finetune.json"))
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--name", default="", help="new model name (default: <prefix>-<timestamp>)")
    ap.add_argument("--plan-only", action="store_true", help="write export_plan.json and stop; no torch, no model")
    ap.add_argument("--python", default="", help="Python for the converter (default: training venv)")
    args = ap.parse_args(argv)
    run_dir = Path(args.run_dir).resolve()
    if not run_dir.is_dir():
        raise SystemExit(f"run folder not found: {run_dir}")
    root = Path(args.root).resolve()
    cfg = read_json(args.config, {}) or {}
    run, plan = build_plan(run_dir, cfg, name=args.name or None, root=root)
    atomic_json(run_dir / "export_plan.json", plan)
    if args.plan_only:
        print(json.dumps({"ok": True, "plan_only": True, "plan": plan}, indent=2, ensure_ascii=False))
        return 0

    python = args.python
    if not python:
        cmd0 = cfg.get("local_trainer_command")
        if isinstance(cmd0, list) and cmd0:
            python = str(cmd0[0])
        elif isinstance(cmd0, str) and cmd0.strip():
            python = cmd0.strip().split()[0].strip('"')
        else:
            python = sys.executable

    if plan["export_type"] in ("embedding_gguf", "reranking_gguf"):
        record, code = run_embed_rerank_export(run_dir, plan, python)
        record["time"] = now_iso()
        atomic_json(run_dir / "export_record.json", record)
        print(json.dumps(record, indent=2, ensure_ascii=False))
        if record.get("ok"):
            print(f"Next: {plan['install']}")
        return code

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
    if plan["export_type"] == "chat_gguf":
        cmd = [python, "-B"] + list(plan["command"])
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, capture_output=True, text=True)
        tail = (proc.stdout or "")[-4000:] + (("\n" + proc.stderr[-2000:]) if proc.stderr else "")
        record = {"ok": proc.returncode == 0, "time": now_iso(),
                  "status": "ran" if proc.returncode == 0 else "failed",
                  "command": cmd, "returncode": proc.returncode,
                  "elapsed_s": round(time.perf_counter() - t0, 1),
                  "output_tail": tail, "plan": plan}
        atomic_json(run_dir / "export_record.json", record)
        print(json.dumps(record, indent=2, ensure_ascii=False))
        print(f"Next: {plan['install']}")
        return 0 if proc.returncode == 0 else 1

    record = {"ok": False, "time": now_iso(), "status": "placeholder", "plan": plan,
              "message": plan["note"] or "Export for this target is not built yet."}
    atomic_json(run_dir / "export_record.json", record)
    print(json.dumps(record, indent=2, ensure_ascii=False))
    return 2


if __name__ == "__main__":
    sys.exit(main())
