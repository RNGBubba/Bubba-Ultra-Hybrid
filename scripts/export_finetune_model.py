#!/usr/bin/env python3
"""Turn a finished Bubba fine-tune adapter into a GGUF model for the website.

Steps (each can be skipped with a flag):
  1. merge    add the LoRA adapter into the bf16 base on CPU (PEFT merge_and_unload)
  2. convert  merged folder -> bf16 GGUF (llama.cpp convert_hf_to_gguf.py --no-mtp)
  3. quantize bf16 GGUF -> Q4_K_M GGUF (tools/llama.cpp/b13435/llama-quantize.exe)
  4. copy     copy the quantized GGUF into models/ under a new name (never overwrite)

Run this script with the training Python (config/finetune.json trainingPython),
which has torch, transformers and peft. The merge step loads the 9.3 GB bf16
base on the CPU; close other apps first (about 20 GB RAM at peak).

The converter scripts for llama.cpp b13435 are in training/llama.cpp/ (pass 56:
convert_hf_to_gguf.py plus the conversion package, manifest in
logs/pass56-llamacpp-scripts.json). The quantizer is the llama.cpp b13435
binary in tools/. Only the text model is converted (llama.cpp --no-mtp); the
vision tower and MTP head of the base model are not part of the fine-tune, so
the existing mmproj and MTP files of the base model stay valid for chat.

`--plan-only` prints the exact commands and exits without importing torch or
reading any model; `--dry-run` checks the real inputs and exits the same way.

After this script: add a model entry in scripts/phase3_slot_config.py, add the
model ID to chat_models in config/website.json, run
`python -B scripts/phase3_slot_config.py`, then start llama-swap.
Design: GamePlan/48-own-trainer-design.md.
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


def configured_models_dir(root=None):
    """models_dir from config/finetune.json, resolved against root (default root/models)."""
    root = Path(root or ROOT)
    try:
        cfg = json.loads((root / "config" / "finetune.json").read_text(encoding="utf-8"))
        val = str(cfg.get("models_dir") or "").strip() if isinstance(cfg, dict) else ""
    except Exception:
        val = ""
    if not val:
        return root / "models"
    p = Path(val)
    return p if p.is_absolute() else root / p


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Merge, convert and quantize a Bubba fine-tune adapter")
    ap.add_argument("--base", required=True, help="Hugging Face safetensors base folder (bf16 source)")
    ap.add_argument("--adapter", required=True, help="PEFT adapter folder (checkpoints/adapter_final)")
    ap.add_argument("--name", required=True, help="new model name, for example Bubba-4B-Vibe-Q4_K_M")
    ap.add_argument("--merged-dir", default=str(ROOT / "training" / "merged"),
                    help="folder for the merged bf16 model")
    ap.add_argument("--gguf-dir", default=str(ROOT / "training" / "gguf"), help="folder for GGUF outputs")
    ap.add_argument("--models-dir", default=str(configured_models_dir()), help="models folder the website scans")
    ap.add_argument("--converter-dir", default=str(ROOT / "training" / "llama.cpp"),
                    help="folder that holds convert_hf_to_gguf.py for the llama.cpp build")
    ap.add_argument("--quantize-exe", default=str(ROOT / "tools" / "llama.cpp" / "b13435" / "llama-quantize.exe"),
                    help="llama-quantize.exe to use")
    ap.add_argument("--quant", default="Q4_K_M", help="quant type passed to llama-quantize (default Q4_K_M)")
    ap.add_argument("--python", default=sys.executable, help="Python used for the converter (needs torch)")
    ap.add_argument("--skip-merge", action="store_true", help="reuse an existing merged folder")
    ap.add_argument("--skip-convert", action="store_true", help="reuse an existing bf16 GGUF")
    ap.add_argument("--skip-quantize", action="store_true", help="skip llama-quantize (copy the bf16 GGUF)")
    ap.add_argument("--skip-copy", action="store_true", help="do not copy the result into models/")
    ap.add_argument("--dry-run", action="store_true", help="check inputs and paths only; do no work")
    ap.add_argument("--plan-only", action="store_true",
                    help="print the exact commands (merge, convert, quantize, copy) and exit; no torch, no model")
    return ap.parse_args(argv)


def merge_adapter(base, adapter, merged_dir):
    import torch
    from transformers import AutoTokenizer, Qwen3_5ForCausalLM
    from peft import PeftModel
    merged_dir.mkdir(parents=True, exist_ok=True)
    print(f"merge: loading base in bf16 on CPU: {base}", flush=True)
    model = Qwen3_5ForCausalLM.from_pretrained(str(base), dtype=torch.bfloat16, device_map="cpu",
                                               local_files_only=True)
    model = PeftModel.from_pretrained(model, str(adapter), is_trainable=False)
    # peft 0.22: merge_and_unload lives on the tuner (LoraModel), not on PeftModel.
    merged = model.base_model.merge_and_unload(safe_merge=True)
    merged.save_pretrained(str(merged_dir), safe_serialization=True)
    try:
        AutoTokenizer.from_pretrained(str(adapter), local_files_only=True).save_pretrained(str(merged_dir))
    except Exception:
        AutoTokenizer.from_pretrained(str(base), local_files_only=True).save_pretrained(str(merged_dir))
    print(f"merge: saved merged model to {merged_dir}", flush=True)


def run_step(title, cmd, log_path):
    print(f"{title}: {' '.join(cmd)}", flush=True)
    t0 = time.perf_counter()
    with open(log_path, "ab") as logf:
        logf.write((f"\n[{now_iso()}] {title}: {cmd}\n").encode("utf-8"))
        logf.flush()
        proc = subprocess.run(cmd, stdout=logf, stderr=subprocess.STDOUT)
    print(f"{title}: exit {proc.returncode} in {time.perf_counter() - t0:.1f} s (log {log_path})", flush=True)
    if proc.returncode != 0:
        raise SystemExit(f"{title} failed with exit code {proc.returncode}; see {log_path}")


def unique_target(folder, name):
    target = folder / name
    stem, ext = target.stem, target.suffix
    n = 2
    while target.exists():
        target = folder / f"{stem}-{n}{ext}"
        n += 1
    return target


def main(argv=None):
    args = parse_args(argv)
    base = Path(args.base)
    adapter = Path(args.adapter)
    merged_dir = Path(args.merged_dir) / args.name
    gguf_dir = Path(args.gguf_dir)
    models_dir = Path(args.models_dir)
    converter = Path(args.converter_dir) / "convert_hf_to_gguf.py"
    quantize_exe = Path(args.quantize_exe)
    bf16_gguf = gguf_dir / f"{args.name}-BF16.gguf"
    quant_name = args.name if args.name.endswith(f"-{args.quant}") else f"{args.name}-{args.quant}"
    quant_gguf = gguf_dir / f"{quant_name}.gguf"
    log_path = gguf_dir / f"export-{args.name}.log"

    convert_cmd = [str(args.python), "-B", str(converter), str(merged_dir), "--outtype", "bf16",
                   "--outfile", str(bf16_gguf), "--no-mtp"]
    quantize_cmd = [str(quantize_exe), str(bf16_gguf), str(quant_gguf), args.quant]
    copy_target = unique_target(models_dir, quant_gguf.name) if args.skip_quantize is False else unique_target(models_dir, bf16_gguf.name)
    if args.plan_only:
        plan = {"plan_only": True, "name": args.name, "base": str(base), "adapter": str(adapter),
                "merged_dir": str(merged_dir), "converter": str(converter),
                "converter_present": converter.is_file(), "quantize_exe": str(quantize_exe),
                "quantize_present": quantize_exe.is_file(), "quant": args.quant,
                "bf16_gguf": str(bf16_gguf), "quant_gguf": str(quant_gguf),
                "copy_target": str(copy_target), "python": str(args.python),
                "steps": ["merge", "convert", "quantize", "copy"],
                "commands": [convert_cmd, quantize_cmd],
                "note": "Plan only: no torch import, no model read."}
        print(json.dumps(plan, indent=2))
        return 0

    checks = []
    def need(cond, msg):
        checks.append({"check": msg, "ok": bool(cond)})
        if not cond:
            raise SystemExit("missing: " + msg)

    need(base.is_dir() and (base / "config.json").is_file(), f"base safetensors folder with config.json: {base}")
    need(adapter.is_dir() and (adapter / "adapter_config.json").is_file()
         and (adapter / "adapter_model.safetensors").is_file(), f"adapter folder (adapter_config.json + adapter_model.safetensors): {adapter}")
    if not args.skip_convert:
        need(converter.is_file(), f"converter script: {converter} (training/llama.cpp for llama.cpp b13435)")
    if not args.skip_quantize:
        need(quantize_exe.is_file(), f"quantize binary: {quantize_exe}")
    summary = {"name": args.name, "base": str(base), "adapter": str(adapter), "merged_dir": str(merged_dir),
               "converter": str(converter), "quantize_exe": str(quantize_exe),
               "bf16_gguf": str(bf16_gguf), "quant_gguf": str(quant_gguf), "quant": args.quant,
               "commands": [convert_cmd, quantize_cmd],
               "checked": now_iso(), "dry_run": bool(args.dry_run), "steps": []}
    if args.dry_run:
        summary["checks"] = checks
        print(json.dumps(summary, indent=2))
        return 0
    if not args.skip_merge:
        try:
            import torch, transformers, peft  # noqa: F401
        except Exception as e:
            raise SystemExit(f"merge needs torch, transformers and peft in this Python ({args.python}): {e}")
    gguf_dir.mkdir(parents=True, exist_ok=True)

    if not args.skip_merge:
        merge_adapter(base, adapter, merged_dir)
        summary["steps"].append("merge")
    else:
        need(merged_dir.is_dir() and (merged_dir / "config.json").is_file(), f"merged folder: {merged_dir}")

    if not args.skip_convert:
        run_step("convert", convert_cmd, log_path)
        summary["steps"].append("convert")
    else:
        need(bf16_gguf.is_file(), f"bf16 GGUF: {bf16_gguf}")

    if not args.skip_quantize:
        run_step("quantize", quantize_cmd, log_path)
        summary["steps"].append("quantize")
        result = quant_gguf
    else:
        result = bf16_gguf

    if not args.skip_copy:
        need(result.is_file(), f"result GGUF: {result}")
        models_dir.mkdir(parents=True, exist_ok=True)
        target = unique_target(models_dir, result.name)
        shutil.copy2(result, target)
        summary["copied_to"] = str(target)
        summary["copied_bytes"] = target.stat().st_size
        summary["steps"].append("copy")

    summary["result_gguf"] = str(result)
    summary["result_bytes"] = result.stat().st_size if result.is_file() else None
    summary["checks"] = checks
    summary["finished"] = now_iso()
    (gguf_dir / f"export-{args.name}.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("Next: add a model entry in scripts/phase3_slot_config.py and its ID to chat_models in "
          "config/website.json, then run: python -B scripts/phase3_slot_config.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
