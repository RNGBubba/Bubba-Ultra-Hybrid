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


def training_dir(root):
    """Local-only training folder; tests may point BUBBA_TRAINING_DIR at a temp fixture for ROOT."""
    raw = os.environ.get("BUBBA_TRAINING_DIR", "").strip()
    if raw and Path(root).resolve() == ROOT.resolve():
        return Path(raw)
    return Path(root) / "training"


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
        "mtp_4b": "Qwen3.5-4B",
        "vision_4b": "Qwen3.5-4B",
        "drafter_08b": "Qwen3.5-0.8B-FT",
        "drafter_2b": "Qwen3.5-2B-FT",
        "sidecar_9b": "Ornith-1.5-9B-FT",
        "embedder_06b": "embed",
        "reranker_06b": "rerank",
    }.get(target_id, target_id + "-FT")


def default_python(cfg, root=None):
    """Training Python from config (holds torch, gguf, transformers, peft)."""
    import command_paths as cp
    return cp.resolve_training_python(root or Path(__file__).resolve().parent.parent, cfg if isinstance(cfg, dict) else None)


def tool_version(exe, timeout=6):
    """Version line of a llama.cpp binary (--version only, no model)."""
    try:
        proc = subprocess.run([str(exe), "--version"], capture_output=True, text=True, timeout=timeout)
        out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip().splitlines()
        return out[0].strip() if out else ""
    except Exception:
        return ""


def tool_paths(root, cfg=None):
    root = Path(root)
    conv = training_dir(root) / "llama.cpp"
    bdir = root / "tools" / "llama.cpp" / "b13435"
    q = bdir / "llama-quantize.exe"
    srv = bdir / "llama-server.exe"
    mtmd = bdir / "llama-mtmd-cli.exe"
    py = default_python(cfg)
    dump_exe = Path(py).parent / "gguf-dump.exe" if py != "python" else None
    if dump_exe is not None and dump_exe.is_file():
        dump = {"name": "gguf-dump.exe", "path": str(dump_exe), "present": True, "via": "pip gguf"}
    else:
        dump = {"name": "gguf_dump.py", "path": str(conv / "gguf_dump.py"),
                "present": (conv / "gguf_dump.py").is_file(), "via": "training/llama.cpp"}
    return {
        "converter": {"name": "convert_hf_to_gguf.py", "path": str(conv / "convert_hf_to_gguf.py"),
                      "present": (conv / "convert_hf_to_gguf.py").is_file(), "llama_cpp_tag": "b13435"},
        "conversion_package": {"name": "conversion/", "path": str(conv / "conversion"),
                               "present": (conv / "conversion" / "__init__.py").is_file()},
        "lora_converter": {"name": "convert_lora_to_gguf.py", "path": str(conv / "convert_lora_to_gguf.py"),
                           "present": (conv / "convert_lora_to_gguf.py").is_file(), "llama_cpp_tag": "b13435"},
        "gguf_dump": dump,
        "quantize": {"name": "llama-quantize.exe", "path": str(q), "present": q.is_file()},
        "llama_server": {"name": "llama-server.exe", "path": str(srv), "present": srv.is_file(),
                         "version": tool_version(srv) if srv.is_file() else ""},
        "llama_mtmd_cli": {"name": "llama-mtmd-cli.exe", "path": str(mtmd), "present": mtmd.is_file(),
                           "version": tool_version(mtmd) if mtmd.is_file() else ""},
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


def configured_models_dir(root, cfg=None):
    """models_dir from config/finetune.json, resolved against root (default root/models)."""
    root = Path(root)
    cfg = cfg if isinstance(cfg, dict) else (read_json(root / "config" / "finetune.json", {}) or {})
    val = str(cfg.get("models_dir") or "").strip()
    if not val:
        return root / "models"
    p = Path(val)
    if not p.is_absolute():
        p = root / p
    return p


def build_plan(run_dir, cfg, name=None, root=None):
    root = Path(root or ROOT)
    run_dir = Path(run_dir)
    python = default_python(cfg)
    tools = tool_paths(root, cfg)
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
    merged_dir = training_dir(root) / "merged" / new_name
    if target_id == "reranker_06b" or etype == "reranking_gguf":
        # The llama.cpp converter detects the Qwen3 reranker from the folder name or README.
        merged_dir = training_dir(root) / "merged" / f"Qwen3-Reranker-{new_name}"
    gguf_dir = training_dir(root) / "gguf"
    bf16_gguf = gguf_dir / f"{new_name}-BF16.gguf"
    quant_name = f"{new_name}-{quant}"
    quant_gguf = gguf_dir / f"{quant_name}.gguf"
    models_dir = configured_models_dir(root, cfg)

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
        "commands": [],
        "steps": [],
        "tools": tools,
        "python": python,
        "tools_ready": False,
        "waiting": [],
        "made": now_iso(),
    }

    if target_id == "sidecar_9b" or etype == "lora_gguf":
        adapter_gguf = gguf_dir / f"{new_name}-lora.gguf"
        models_lora = models_dir / f"{new_name}-lora.gguf"
        shard_dir = training_dir(root) / "merged" / f"{new_name}-shards"
        quant_fb = quant if " " not in quant else "Q4_K_M"
        fb_quant_gguf = gguf_dir / f"{new_name}-sharded-{quant_fb}.gguf"
        fb_models_file = models_dir / f"{new_name}-sharded-{quant_fb}.gguf"
        lora_convert_cmd = [python, "-B", tools["lora_converter"]["path"], str(adapter),
                            "--base", base_hf, "--outtype", "f16", "--outfile", str(adapter_gguf)]
        lora_serve_cmd = [python, "-B", str(root / "scripts" / "phase3_slot_config.py"),
                          "--ornith-lora", f"models/{models_lora.name}"]
        shard_merge_cmd = [python, "-B", str(root / "scripts" / "merge_lora_sharded.py"),
                           "--base", base_hf, "--adapter", str(adapter), "--out", str(shard_dir)]
        shard_convert_cmd = [python, "-B", tools["converter"]["path"], str(shard_dir),
                             "--outtype", "bf16", "--outfile", str(bf16_gguf), "--no-mtp"]
        shard_quant_cmd = [tools["quantize"]["path"], str(bf16_gguf), str(fb_quant_gguf), quant_fb]
        lora_ok = bool(tools["lora_converter"]["present"])
        shard_ok = bool(tools["converter"]["present"] and tools["quantize"]["present"]
                        and (root / "scripts" / "merge_lora_sharded.py").is_file())
        primary_steps = [
            {"title": "convert the LoRA adapter to a GGUF adapter",
             "kind": "command", "needs": "lora_converter", "command": lora_convert_cmd,
             "output": str(adapter_gguf)},
            {"title": "copy the adapter into models/ under a new name",
             "kind": "copy", "source": str(adapter_gguf), "target": str(models_lora)},
            {"title": "serve it with llama-server --lora",
             "kind": "command", "needs": "generator", "command": lora_serve_cmd,
             "detail": ("Sets the Ornith lora key through scripts/phase3_slot_config.py --ornith-lora "
                        "(saved into config/ornith.json and llama-swap.yaml); restart llama-swap. The site "
                        "then loads bubba-9b (Mode B) and bubba-9b-long (Mode C) as the Ornith base GGUF "
                        "plus this adapter.")},
            {"title": "evaluate before keeping",
             "kind": "verify",
             "detail": ("Run the coding task, the Code benchmark checks and the Mode B/C memory "
                        "budgets. Mode C is already tight (about 949 MiB free on the 12 GB card).")},
            {"title": "switch back",
             "kind": "switch_back",
             "detail": ("Run python -B scripts/phase3_slot_config.py --ornith-lora off (or restore the old "
                        "config/ornith.json) and restart llama-swap.")},
        ]
        shard_steps = [
            {"title": "merge the adapter into the base in shards",
             "kind": "command", "needs": "sharded_merge_script", "command": shard_merge_cmd,
             "output": str(shard_dir),
             "detail": ("scripts/merge_lora_sharded.py merges one block group at a time in a temp copy so "
                        "RAM stays under the 32 GB limit; the merged shards are saved to disk.")},
            {"title": "convert and quantize",
             "kind": "command", "needs": "converter", "command": shard_convert_cmd,
             "output": str(bf16_gguf)},
            {"title": "quantize to " + quant_fb,
             "kind": "command", "needs": "quantize", "command": shard_quant_cmd,
             "output": str(fb_quant_gguf)},
            {"title": "copy the new Ornith GGUF into models/",
             "kind": "copy", "source": str(fb_quant_gguf), "target": str(fb_models_file)},
            {"title": "install as a new Ornith entry",
             "kind": "config",
             "detail": ("Point a new or existing Ornith entry in config/ornith.json at the new GGUF, run "
                        "python -B scripts/phase3_slot_config.py and restart llama-swap. Switch back by "
                        "restoring the old path and config/ornith.json.")},
        ]
        plan.update({
            "route": "lora_gguf_adapter",
            "title": export.get("title") or "LoRA GGUF adapter (llama-server --lora) or sharded merge",
            "implemented": True,
            "produces": (f"models/{models_lora.name} (LoRA GGUF adapter, about 50 to 100 MB) served by "
                         f"llama-server --lora on the Ornith base; fallback: models/{fb_models_file.name} "
                         f"after a sharded merge"),
            "files_planned": [
                {"path": str(adapter_gguf), "kind": "lora_gguf_adapter",
                 "what": "LoRA GGUF adapter for llama-server --lora (f16) in training/gguf"},
                {"path": str(models_lora), "kind": "model_file",
                 "what": "the adapter file llama-server --lora loads after the config step"},
                {"path": str(shard_dir), "kind": "sharded_merge_folder",
                 "what": "fallback only: merged base in shards on disk, never a full bf16 merge in RAM"},
                {"path": str(fb_models_file), "kind": "model_file_fallback",
                 "what": f"fallback only: a new Ornith {quant_fb} GGUF after a sharded merge"},
            ],
            "note": ("Never a normal bf16 merge on this PC (about 38.6 GB RAM needed for base + merged copy). "
                     "Use the LoRA GGUF adapter with llama-server --lora, or the sharded merge fallback."),
            "routes": [
                {"id": "lora_gguf_adapter", "title": "LoRA GGUF adapter (primary route)",
                 "produces": str(models_lora), "steps": primary_steps,
                 "commands": [lora_convert_cmd, lora_serve_cmd],
                 "waiting": ([] if lora_ok else
                             [f"convert_lora_to_gguf.py is not in training/llama.cpp ({tools['lora_converter']['path']})"])},
                {"id": "sharded_merge", "title": "Sharded merge (fallback route)",
                 "produces": str(fb_models_file), "steps": shard_steps,
                 "commands": [shard_merge_cmd, shard_convert_cmd, shard_quant_cmd],
                 "waiting": ([] if shard_ok else ["converter, quantize or scripts/merge_lora_sharded.py is missing"])},
            ],
            "install": ("Copy the adapter into models/, then run: python -B scripts/phase3_slot_config.py "
                        f"--ornith-lora models/{models_lora.name} and restart llama-swap; the site loads "
                        "bubba-9b / bubba-9b-long as base plus adapter. Fallback: sharded merge, convert, "
                        "quantize, then a new Ornith entry."),
            "switch_back": ("Run python -B scripts/phase3_slot_config.py --ornith-lora off (or restore the old "
                            "config/ornith.json) and regenerate llama-swap.yaml."),
        })
        plan["command"] = lora_convert_cmd
        plan["commands"] = [lora_convert_cmd, lora_serve_cmd]
        plan["waiting"] = list(plan["routes"][0]["waiting"])
        plan["tools_ready"] = lora_ok
        plan["steps"] = primary_steps
        plan["adapter_file"] = str(adapter / "adapter_model.safetensors")
        return run, plan

    if etype in ("embedding_gguf", "reranking_gguf"):
        kind = "embedder" if etype == "embedding_gguf" else "reranker"
        bf16_gguf = gguf_dir / f"{new_name}-F16.gguf"
        loader = memory_loader(root, kind)
        new_models_file = models_dir / f"{quant_name}.gguf"
        tools_ok = bool(tools["converter"]["present"] and tools["quantize"]["present"])
        merge_fn = "merge_auto"
        convert_step = {
            "title": "convert the merged folder to GGUF",
            "kind": "command", "needs": "converter",
            "command": [python, "-B", tools["converter"]["path"], str(merged_dir),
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
            verify["command"] = [tools["gguf_dump"]["path"], str(quant_gguf)]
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
             "detail": "Loads the base in bf16 on the CPU, merges the adapter, saves safe tensors and copies the base README.md (the reranker converter reads it)."},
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
            "note": ("Needs the llama.cpp converter scripts in training/llama.cpp (llama.cpp b13435, pass 56) and "
                     "the merge step in the training Python (torch). " + ("The Qwen3 embedding converter "
                     "support is in those scripts; the GGUF must keep pooling LAST and 1024 numbers." if kind == "embedder" else
                     "The Qwen3 reranker converter detects the model from the folder name "
                     "'Qwen3-Reranker-...' or its README (merge_auto copies the base README) and writes the "
                     "RANK pooling and yes/no labels.")),
        })
        plan["commands"] = [s["command"] for s in steps if s.get("command")]
        plan["command"] = steps[1]["command"]
        if not tools["converter"]["present"]:
            plan["waiting"].append(f"converter: {tools['converter']['name']} is not in training/llama.cpp "
                                   f"({tools['converter']['path']})")
        if not tools["quantize"]["present"]:
            plan["waiting"].append(f"quantize: {tools['quantize']['path']} is missing")
        if not tools["gguf_dump"]["present"]:
            plan["waiting"].append("gguf_dump.py (optional metadata check tool) is not in training/llama.cpp; "
                                   "verify the GGUF with the model info view instead")
        return run, plan

    if etype == "mtp_gguf":
        head_file = adapter / "mtp_head.safetensors"
        drafter_cfg_path = root / "config" / "drafter.json"
        dcfg = read_json(drafter_cfg_path, {}) or {}
        drafting = dcfg.get("drafting") if isinstance(dcfg.get("drafting"), dict) else {}
        old_head = drafting.get("mtp_head") or ""
        patched_base = training_dir(root) / "merged" / f"{new_name}-mtp-base"
        new_models_file = models_dir / f"mtp-{quant_name}.gguf"
        tools_ok = bool(tools["converter"]["present"] and tools["quantize"]["present"])
        drafting_info = {"config": str(drafter_cfg_path), "key": "drafting.mtp_head",
                         "current_path": old_head, "mode_key": "drafting.mode",
                         "mode_value": drafting.get("mode") or "",
                         "llama_server_flags": (f"--spec-type draft-mtp --spec-draft-model \"<abs models/{new_models_file.name}>\" "
                                                "--spec-draft-n-max 3 --spec-draft-type-k q8_0 --spec-draft-type-v q8_0")}
        plan.update({
            "route": "mtp_head_gguf",
            "title": export.get("title") or "MTP head GGUF (Q4_0)",
            "implemented": True,
            "adapter_dir": str(adapter), "adapter_file": str(head_file),
            "adapter_present": head_file.is_file(),
            "tools_ready": tools_ok,
            "produces": f"models/{new_models_file.name} ({quant} MTP head GGUF, new name)",
            "files_planned": [
                {"path": str(patched_base), "kind": "patched_base_folder",
                 "what": "copy of the 4B base safetensors with the 15 trained mtp.* tensors; about 9.4 GB free disk"},
                {"path": str(bf16_gguf), "kind": "mtp_bf16_gguf",
                 "what": "MTP head GGUF written by convert_hf_to_gguf.py --mtp (bf16)"},
                {"path": str(quant_gguf), "kind": "quantized_gguf", "what": f"{quant} MTP head GGUF in training/gguf"},
                {"path": str(new_models_file), "kind": "model_file",
                 "what": "the MTP head file llama-server loads with --spec-draft-model"},
            ],
            "drafting": drafting_info,
            "steps": [
                {"title": "patch the 15 trained mtp.* tensors into a copy of the 4B base",
                 "kind": "patch", "needs": "torch", "weights": str(head_file), "output": str(patched_base),
                 "detail": "Copies the base safetensors shards and replaces the 15 mtp.* tensors; the base and the 44-token/site model stay unchanged."},
                {"title": "convert the MTP head to GGUF",
                 "kind": "command", "needs": "converter",
                 "command": [python, "-B", tools["converter"]["path"], str(patched_base),
                             "--mtp", "--outtype", "bf16", "--outfile", str(bf16_gguf)],
                 "output": str(bf16_gguf)},
                {"title": f"quantize the head to {quant}",
                 "kind": "command", "needs": "quantize",
                 "command": [tools["quantize"]["path"], str(bf16_gguf), str(quant_gguf), quant],
                 "output": str(quant_gguf)},
                {"title": "verify draft acceptance and speed before keeping it",
                 "kind": "verify",
                 "detail": ("Run 3 fixed prompts on bubba-4b with drafting.mode draft-mtp; read the llama-server log draft acceptance rate "
                            "and tok/s and compare with the old head (mtp-Qwen3.5-4B-Q4_0.gguf). A worse rate means switch back.")},
                {"title": "copy the head into models/ under a new name",
                 "kind": "copy", "source": str(quant_gguf), "target": str(new_models_file)},
                {"title": "point config/drafter.json at the new head",
                 "kind": "config",
                 "detail": (f"Set drafting.mtp_head in {drafter_cfg_path} from '{old_head}' to 'models/{new_models_file.name}' "
                            f"and drafting.mode to draft-mtp, run python -B scripts/phase3_slot_config.py and restart. "
                            f"llama-server then loads the head on bubba-4b with: {drafting_info['llama_server_flags']}.")},
            ],
            "install": (f"Set drafting.mtp_head in config/drafter.json from '{old_head}' to 'models/{new_models_file.name}' "
                        f"(and drafting.mode to draft-mtp), run python -B scripts/phase3_slot_config.py and restart; "
                        f"llama-server loads the head on bubba-4b with {drafting_info['llama_server_flags']}. "
                        f"Check the draft acceptance rate before keeping it."),
            "switch_back": (f"Set drafting.mtp_head back to '{old_head}' (or drafting.mode to off) in config/drafter.json "
                            f"and run python -B scripts/phase3_slot_config.py again."),
            "needs_reembed": False,
            "note": ("MTP head only: the trained head becomes the GGUF that --spec-draft-model loads on bubba-4b; "
                     "the 4B model file itself does not change. Needs convert_hf_to_gguf.py with --mtp in "
                     "training/llama.cpp (llama.cpp b13435 scripts, pass 56)."),
            "waiting": [],
        })
        plan["commands"] = [s["command"] for s in plan["steps"] if s.get("command")]
        if not tools["converter"]["present"]:
            plan["waiting"].append(f"converter: convert_hf_to_gguf.py (--mtp) is not in training/llama.cpp "
                                   f"({tools['converter']['path']})")
        if not tools["quantize"]["present"]:
            plan["waiting"].append(f"quantize: {tools['quantize']['path']} is missing")
        return run, plan

    if etype == "mmproj_gguf":
        proj_file = adapter / "projector.safetensors"
        patched_base = training_dir(root) / "merged" / f"{new_name}-mmproj-base"
        f16_gguf = gguf_dir / f"{new_name}-mmproj-f16.gguf"
        quant_gguf_mm = gguf_dir / f"mmproj-{new_name}-{quant}.gguf"
        new_models_file = models_dir / f"mmproj-{new_name}-{quant}.gguf"
        tools_ok = bool(tools["converter"]["present"])
        plan.update({
            "route": "mmproj_gguf",
            "title": export.get("title") or "Vision projector GGUF (Q8_0)",
            "implemented": True,
            "adapter_dir": str(adapter), "adapter_file": str(proj_file),
            "adapter_present": proj_file.is_file(),
            "tools_ready": tools_ok,
            "produces": f"models/{new_models_file.name} ({quant} vision projector GGUF, new name)",
            "files_planned": [
                {"path": str(patched_base), "kind": "patched_base_folder",
                 "what": "copy of the 4B base safetensors with the 6 trained model.visual.merger.* tensors; about 9.4 GB free disk"},
                {"path": str(f16_gguf), "kind": "mmproj_bf16_gguf",
                 "what": "projector GGUF written by convert_hf_to_gguf.py --mmproj (f16)"},
                {"path": str(quant_gguf_mm), "kind": "quantized_gguf", "what": f"{quant} projector GGUF in training/gguf"},
                {"path": str(new_models_file), "kind": "model_file",
                 "what": "the projector file llama-server loads with --mmproj"},
            ],
            "steps": [
                {"title": "patch the 6 trained model.visual.merger.* tensors into a copy of the 4B base",
                 "kind": "patch", "needs": "torch", "weights": str(proj_file), "output": str(patched_base),
                 "detail": "Copies the base safetensors shards and replaces the 6 projector tensors; the base and vision tower stay unchanged."},
                {"title": "convert the vision projector to GGUF",
                 "kind": "command", "needs": "converter",
                 "command": [python, "-B", tools["converter"]["path"], str(patched_base),
                             "--mmproj", "--outtype", "f16", "--outfile", str(f16_gguf)],
                 "output": str(f16_gguf)},
                {"title": f"quantize the projector to {quant} (optional if llama-quantize refuses mmproj files)",
                 "kind": "command", "needs": "quantize",
                 "command": [tools["quantize"]["path"], str(f16_gguf), str(quant_gguf_mm), quant],
                 "output": str(quant_gguf_mm)},
                {"title": "verify with one image question",
                 "kind": "verify",
                 "detail": ("Load the model entry that passes --mmproj with the new file and ask one image question; an empty or "
                            "garbled answer means switch back to the old projector file (mmproj-Qwen3.5-4B-Q8_0.gguf).")},
                {"title": "copy the projector into models/ under a new name",
                 "kind": "copy", "source": str(quant_gguf_mm), "target": str(new_models_file)},
                {"title": "add --mmproj to the model entry",
                 "kind": "config",
                 "detail": (f"Add --mmproj \"models/{new_models_file.name}\" to the model entry that should accept images "
                            "(no live entry passes --mmproj now; add it to that entry's flags in the config generator or entry "
                            "config), run python -B scripts/phase3_slot_config.py and restart. The site then loads that "
                            "model with the new projector and accepts image questions.")},
            ],
            "install": (f"Copy models/{new_models_file.name} and add --mmproj \"models/{new_models_file.name}\" to the model entry "
                        "that should accept images (no live entry passes it now), regenerate llama-swap.yaml and restart; "
                        "test one image question before keeping it."),
            "switch_back": ("Remove the --mmproj flag from the model entry (or point it at the old "
                            "mmproj-Qwen3.5-4B-Q8_0.gguf), regenerate llama-swap.yaml and restart."),
            "needs_reembed": False,
            "note": ("Vision projector only: the trained projector becomes the mmproj GGUF that --mmproj loads beside the "
                     "chat model; the base and vision tower do not change. Keep the old projector file. Needs "
                     "convert_hf_to_gguf.py with --mmproj in training/llama.cpp (waiting)."),
            "waiting": [],
        })
        plan["commands"] = [s["command"] for s in plan["steps"] if s.get("command")]
        if not tools["converter"]["present"]:
            plan["waiting"].append(f"converter: convert_hf_to_gguf.py (--mmproj) is not in training/llama.cpp "
                                   f"({tools['converter']['path']})")
        if not tools["quantize"]["present"]:
            plan["waiting"].append(f"quantize: {tools['quantize']['path']} is missing")
        return run, plan

    if etype == "chat_gguf":
        plan["route"] = "export_finetune_model"
        plan["implemented"] = bool(export.get("implemented"))
        script = root / "scripts" / "export_finetune_model.py"
        new_models_file = models_dir / f"{new_name}-{quant}.gguf"
        conv_cmd = [python, "-B", tools["converter"]["path"], str(merged_dir),
                    "--outtype", "bf16", "--outfile", str(bf16_gguf), "--no-mtp"]
        quant_cmd = [tools["quantize"]["path"], str(bf16_gguf), str(quant_gguf), quant]
        plan["command"] = [python, "-B", str(script), "--base", base_hf, "--adapter", str(adapter),
                           "--name", new_name, "--quant", quant,
                           "--converter-dir", str(training_dir(root) / "llama.cpp"),
                           "--quantize-exe", tools["quantize"]["path"], "--python", python]
        plan["commands"] = [conv_cmd, quant_cmd]
        plan["produces"] = (f"models/{new_models_file.name} (new name; the base file is never overwritten)")
        plan["files_planned"] = [
            {"path": str(merged_dir), "kind": "merged_bf16_folder", "what": "merged bf16 safetensors folder"},
            {"path": str(bf16_gguf), "kind": "bf16_gguf", "what": "intermediate GGUF"},
            {"path": str(quant_gguf), "kind": "quantized_gguf", "what": f"{quant} GGUF in training/gguf"},
            {"path": str(new_models_file), "kind": "model_file",
             "what": "the new model file the site loads after it is added to the model list"},
        ]
        plan["steps"] = [
            {"title": "merge the LoRA adapter into the bf16 base on the CPU",
             "kind": "merge", "needs": "torch", "function": "merge_adapter",
             "base": base_hf, "adapter": str(adapter), "output": str(merged_dir),
             "command": ["python", "-B", str(script)] + plan["command"][3:],
             "detail": ("Loads the base in bf16 on the CPU, merges the adapter (PEFT merge_and_unload), saves "
                        "safe tensors and the tokenizer.")},
            {"title": "convert the merged folder to bf16 GGUF (text only, --no-mtp)",
             "kind": "command", "needs": "converter", "command": conv_cmd, "output": str(bf16_gguf),
             "detail": "Keeps the existing MTP head and vision projector files of the base valid for chat."},
            {"title": f"quantize to {quant}",
             "kind": "command", "needs": "quantize", "command": quant_cmd, "output": str(quant_gguf)},
            {"title": "copy the new GGUF into models/ under a new name",
             "kind": "copy", "source": str(quant_gguf), "target": str(new_models_file),
             "detail": "Never overwrites an existing model file; a name clash adds -2, -3, ..."},
            {"title": "add the model entry and regenerate llama-swap.yaml",
             "kind": "config",
             "detail": ("Add a model entry in scripts/phase3_slot_config.py and its ID in "
                        "config/website.json chat_models, then run: python -B scripts/phase3_slot_config.py "
                        "and restart llama-swap. The site loads the new model when you pick its ID in the "
                        "Chat model list.")},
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
    readme = Path(base) / "README.md"
    if readme.is_file():
        shutil.copy2(readme, merged_dir / "README.md")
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
        run_step("convert", list(steps[1]["command"]), log_path)
        run_step("quantize", list(steps[2]["command"]), log_path)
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


def patch_safetensors_copy(base_dir, weights_file, out_dir):
    """Copy a HF base folder and replace the tensors found in weights_file (needs torch; owner's run)."""
    import torch
    from safetensors import safe_open
    from safetensors.torch import load_file, save_file
    base_dir = Path(base_dir)
    out_dir = Path(out_dir)
    if out_dir.exists() and any(out_dir.iterdir()):
        raise RuntimeError(f"output folder is not empty (nothing overwritten): {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)
    weights = load_file(str(weights_file))
    print(f"patch: {len(weights)} trained tensors from {weights_file}", flush=True)
    replaced = 0
    for f in sorted(base_dir.glob("*.safetensors")):
        tensors = {}
        with safe_open(str(f), framework="pt", device="cpu") as fh:
            for k in fh.keys():
                if k.startswith("__"):
                    continue
                t = weights[k] if k in weights else fh.get_tensor(k)
                if k in weights:
                    replaced += 1
                tensors[k] = t.contiguous()
        save_file(tensors, str(out_dir / f.name))
        del tensors
        print(f"patch: wrote {out_dir / f.name}", flush=True)
    if replaced != len(weights):
        raise RuntimeError(f"only {replaced} of {len(weights)} trained tensors matched base tensors")
    for f in sorted(base_dir.iterdir()):
        if f.is_file() and f.suffix != ".safetensors":
            shutil.copy2(f, out_dir / f.name)
    return replaced


def run_patch_convert_export(run_dir, plan, python):
    """Real MTP-head or vision-projector export: patch base copy, convert, quantize, copy. Owner's run only."""
    if not plan.get("adapter_present"):
        return {"ok": False, "status": "no_adapter", "time": now_iso(), "plan": plan,
                "message": f"No finished weights file at {plan.get('adapter_file')}. Finish the run first."}, 2
    missing = [w for w in plan.get("waiting", []) if "quantize" not in w.lower()]
    if missing or not plan.get("tools_ready"):
        return {"ok": False, "status": "waiting", "time": now_iso(), "plan": plan,
                "message": "Export waits for: " + ("; ".join(missing) or "the converter tool")}, 3
    steps = plan.get("steps", [])
    patch_step = next((s for s in steps if s.get("kind") == "patch"), None)
    cmd_steps = [s for s in steps if s.get("kind") == "command"]
    copy_step = next((s for s in steps if s.get("kind") == "copy"), None)
    log_path = Path(plan["files_planned"][1]["path"]).parent / f"export-{plan['run_id']}-{plan['target']}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    produced = Path(plan["files_planned"][-1]["path"])
    try:
        if patch_step:
            patch_safetensors_copy(plan["base"], patch_step["weights"], patch_step["output"])
        for s in cmd_steps:
            out_target = Path(s["output"])
            if out_target.exists() and s.get("kind") == "command" and s is not cmd_steps[0]:
                continue
            try:
                # Each plan command already starts with its own executable (the
                # training Python for convert, llama-quantize.exe for quantize).
                run_step(s["title"], list(s["command"]), log_path)
            except Exception as e:
                if s is not cmd_steps[0]:
                    print(f"warning: {e} (optional step skipped; the previous file stays)", flush=True)
                    if out_target.name.startswith("mmproj-") and len(cmd_steps) > 1:
                        # fall back to the f16 projector when quantize refuses mmproj files
                        f16 = Path(cmd_steps[0]["output"])
                        if f16.is_file():
                            shutil.copy2(f16, out_target)
                            print(f"fallback: copied f16 projector to {out_target}", flush=True)
                    else:
                        raise
                else:
                    raise
    except Exception as e:
        return {"ok": False, "status": "failed", "time": now_iso(), "plan": plan,
                "message": str(e), "log": str(log_path)}, 1
    copied = None
    if copy_step and Path(copy_step["source"]).is_file():
        target = unique_target(produced.parent, produced.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(copy_step["source"], target)
        copied = str(target)
    record = {"ok": bool(copied), "status": "ran" if copied else "failed", "time": now_iso(),
              "plan": plan, "copied_to": copied, "log": str(log_path),
              "message": None if copied else "the exported file was not produced; see the log."}
    if copied:
        record["next"] = plan["install"]
    return record, (0 if copied else 1)


def run_lora_export(run_dir, plan, python):
    """Real sidecar 9B LoRA export: convert_lora_to_gguf.py then copy into models/. Owner's run only."""
    if not plan.get("adapter_present"):
        return {"ok": False, "status": "no_adapter", "time": now_iso(), "plan": plan,
                "message": f"No finished adapter folder at {plan['adapter_dir']}. Finish the run first."}, 2
    missing = list(plan.get("waiting", []))
    if missing or not plan.get("tools_ready"):
        return {"ok": False, "status": "waiting", "time": now_iso(), "plan": plan,
                "message": "Export waits for: " + ("; ".join(missing) or "convert_lora_to_gguf.py")}, 3
    steps = plan.get("steps", [])
    convert = next((s for s in steps if s.get("kind") == "command" and "convert" in str(s.get("title", "")).lower()),
                   steps[0])
    copy_step = next((s for s in steps if s.get("kind") == "copy"), None)
    out_file = Path(convert["output"])
    out_file.parent.mkdir(parents=True, exist_ok=True)
    log_path = out_file.parent / f"export-{plan['run_id']}-{plan['target']}.log"
    try:
        run_step(convert["title"], list(convert["command"]), log_path)
    except Exception as e:
        return {"ok": False, "status": "failed", "time": now_iso(), "plan": plan,
                "message": str(e), "log": str(log_path)}, 1
    copied = None
    if copy_step and Path(copy_step["source"]).is_file():
        want = Path(copy_step["target"])
        target = unique_target(want.parent, want.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(copy_step["source"], target)
        copied = str(target)
    record = {"ok": bool(copied), "status": "ran" if copied else "failed", "time": now_iso(),
              "plan": plan, "copied_to": copied, "log": str(log_path),
              "message": None if copied else "the LoRA GGUF adapter was not produced; see the log."}
    if copied:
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
        python = default_python(cfg, root)

    if plan["export_type"] in ("mtp_gguf", "mmproj_gguf"):
        record, code = run_patch_convert_export(run_dir, plan, python)
        record["time"] = now_iso()
        atomic_json(run_dir / "export_record.json", record)
        print(json.dumps(record, indent=2, ensure_ascii=False))
        if record.get("ok"):
            print(f"Next: {plan['install']}")
        return code

    if plan["export_type"] in ("embedding_gguf", "reranking_gguf"):
        record, code = run_embed_rerank_export(run_dir, plan, python)
        record["time"] = now_iso()
        atomic_json(run_dir / "export_record.json", record)
        print(json.dumps(record, indent=2, ensure_ascii=False))
        if record.get("ok"):
            print(f"Next: {plan['install']}")
        return code

    if plan.get("route") == "lora_gguf_adapter":
        record, code = run_lora_export(run_dir, plan, python)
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
        # plan["command"] already starts with [python, "-B", export_finetune_model.py, ...].
        cmd = list(plan["command"])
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
