#!/usr/bin/env python3
"""Sharded LoRA merge for a base that does not fit in RAM as one piece (Ornith 9B fallback).

The normal bf16 merge of a LoRA adapter into the 9B base needs about 38.6 GB
of RAM (base + merged copy), more than this PC's 32 GB. This script splits the
merge into shards by whole layers/tensors:

  --plan-only   reads the base safetensors headers and the adapter headers
                (stdlib only, NO torch import, nothing written) and prints a
                JSON plan: the shards, the base and adapter bytes in each
                shard, the estimated peak RAM per shard, the RAM limit and
                whether each shard fits. Use it to choose --shards.
  (default)     runs the merge with torch: for each shard, loads only that
                shard's base tensors, applies W += (alpha / r) * (B @ A) for
                every LoRA target module in the shard, saves the shard and
                frees it before the next shard. Copies config.json, the
                tokenizer and processor files and writes a model.safetensors.index.json.
                The output folder must be new or empty; nothing is overwritten.

The LoRA adapter comes from scripts/bubba_trainer.py PEFT checkpoints
(`adapter_config.json` + `adapter_model.safetensors`). Adapter key names are
matched to base tensors by their module path (for example
`base_model.model.model.language_model.layers.0.self_attn.q_proj.lora_A.weight`
-> `model.language_model.layers.0.self_attn.q_proj.weight`).

No merge was run in pass 54. The primary 9B route stays the small LoRA GGUF
adapter loaded with `llama-server --lora` (see config/ornith.json `lora` and
scripts/export_trainer_target.py); this script is the fallback only.
Design: GamePlan/49-trainer-sidecars-design.md, GamePlan/54-mtp-vision-lora-and-sharded-merge.md.
"""
import argparse
import json
import os
import re
import shutil
import struct
import sys
from datetime import datetime
from pathlib import Path

DTYPE_BYTES = {
    "F64": 8, "F32": 4, "F16": 2, "BF16": 2, "F8_E4M3": 1, "F8_E5M2": 1,
    "I64": 8, "I32": 4, "I16": 2, "I8": 1, "U64": 8, "U32": 4, "U16": 2, "U8": 1, "BOOL": 1,
}
COPY_SUFFIXES = (".json", ".txt", ".model", ".jinja", ".tiktoken")
COPY_NAMES = ("tokenizer.json", "tokenizer_config.json", "vocab.json", "merges.txt", "config.json",
              "generation_config.json", "chat_template.jinja", "preprocessor_config.json",
              "video_preprocessor_config.json")


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def read_safetensors_header(path):
    """Return {tensor_name: {"dtype": str, "shape": [..]}} from a safetensors header (stdlib only)."""
    with open(path, "rb") as fh:
        raw = fh.read(8)
        if len(raw) < 8:
            raise ValueError(f"not a safetensors file: {path}")
        n = struct.unpack("<Q", raw)[0]
        if n <= 0 or n > 100 * 1024 * 1024:
            raise ValueError(f"bad safetensors header length in {path}")
        hdr = json.loads(fh.read(n).decode("utf-8"))
    out = {}
    for k, v in hdr.items():
        if k == "__metadata__":
            continue
        out[k] = {"dtype": v.get("dtype") or "BF16", "shape": v.get("shape") or []}
    return out


def tensor_bytes(meta):
    n = 1
    for d in meta.get("shape") or []:
        n *= int(d)
    return n * DTYPE_BYTES.get(str(meta.get("dtype")).upper(), 2)


def base_tensor_map(base_dir):
    """Map every base tensor name to its safetensors shard file (stdlib only)."""
    base_dir = Path(base_dir)
    amap = {}
    idx = base_dir / "model.safetensors.index.json"
    if idx.is_file():
        try:
            wm = json.loads(idx.read_text(encoding="utf-8")).get("weight_map") or {}
        except Exception:
            wm = {}
        for name, fname in wm.items():
            amap[name] = base_dir / str(fname)
    shards = {}
    for f in sorted(base_dir.glob("*.safetensors")):
        hdr = read_safetensors_header(f)
        shards[name_of(f)] = {"file": f, "tensors": hdr}
        for name in hdr:
            amap.setdefault(name, f)
            if amap[name] == f:
                shards[name_of(f)]["tensors"][name] = hdr[name]
    return amap, shards


def name_of(path):
    return Path(path).name


def normalize_module(key):
    """Turn a PEFT LoRA key into (base module name, 'A'|'B'|None)."""
    m = re.match(r"^(.*)\.lora_([AB])(?:\.[^.]+)?\.weight$", key)
    if not m:
        return None, None
    name = m.group(1)
    for pref in ("base_model.model.", "module."):
        if name.startswith(pref):
            name = name[len(pref):]
    if name.startswith("model.model."):
        name = name[len("model."):]
    return name, m.group(2)


def adapter_info(adapter_dir):
    adapter_dir = Path(adapter_dir)
    cfg_path = adapter_dir / "adapter_config.json"
    w_path = adapter_dir / "adapter_model.safetensors"
    if not cfg_path.is_file() or not w_path.is_file():
        raise ValueError(f"adapter folder needs adapter_config.json and adapter_model.safetensors: {adapter_dir}")
    acfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    hdr = read_safetensors_header(w_path)
    modules = {}
    for k, meta in hdr.items():
        name, kind = normalize_module(k)
        if name is None:
            continue
        modules.setdefault(name, {})[kind] = meta
    r = int(acfg.get("r") or acfg.get("rank") or 16)
    alpha = float(acfg.get("lora_alpha") or (2 * r))
    return {"config": acfg, "header": hdr, "modules": modules, "r": r, "alpha": alpha,
            "scale": alpha / float(r), "path": w_path}


def layer_group(name):
    """Group a base tensor into a merge unit: one layer/block, or one standalone tensor."""
    m = re.search(r"\.layers\.(\d+)\.", name)
    if m:
        return "layers." + m.group(1)
    m = re.search(r"\.blocks\.(\d+)\.", name)
    if m:
        return "blocks." + m.group(1)
    m = re.search(r"^mtp\.layers\.(\d+)\.", name)
    if m:
        return "mtp.layers." + m.group(1)
    return name


def build_plan(base_dir, adapter_dir, out_dir, n_shards, ram_gb, ram_pct):
    base_dir = Path(base_dir)
    if not base_dir.is_dir() or not (base_dir / "config.json").is_file():
        raise ValueError(f"base folder not found or incomplete: {base_dir}")
    amap, _shards = base_tensor_map(base_dir)
    if not amap:
        raise ValueError(f"base folder has no safetensors files: {base_dir}")
    # sizes from headers (read once per file)
    sizes = {}
    for f in sorted(base_dir.glob("*.safetensors")):
        for name, meta in read_safetensors_header(f).items():
            sizes[name] = tensor_bytes(meta)
    adapter = adapter_info(adapter_dir)
    # match adapter modules to base weight tensors
    matched, unmatched = {}, []
    for mod, parts in adapter["modules"].items():
        target = mod + ".weight"
        if target not in amap:
            target = mod
        if target in amap:
            matched[target] = {"module": mod, "adapter_bytes": sum(tensor_bytes(m) for m in parts.values()),
                               "lora": parts}
        else:
            unmatched.append(mod)
    groups = {}
    for name, sz in sizes.items():
        g = layer_group(name)
        e = groups.setdefault(g, {"bytes": 0, "tensors": 0, "adapter_bytes": 0, "modules": []})
        e["bytes"] += sz
        e["tensors"] += 1
        if name in matched:
            e["adapter_bytes"] += matched[name]["adapter_bytes"]
            e["modules"].append(matched[name]["module"])
    units = sorted(groups.items(), key=lambda kv: (-kv[1]["bytes"], kv[0]))
    n = max(1, min(int(n_shards or 8), len(units)))
    bins = [{"units": [], "base_bytes": 0, "adapter_bytes": 0, "merge_target_bytes": 0, "modules": []}
            for _ in range(n)]
    for gname, info in units:
        i = min(range(n), key=lambda j: bins[j]["base_bytes"])
        b = bins[i]
        b["units"].append(gname)
        b["base_bytes"] += info["bytes"]
        b["adapter_bytes"] += info["adapter_bytes"]
        b["merge_target_bytes"] += info["bytes"] if info["modules"] else 0
        b["modules"].extend(info["modules"])
    ram_limit = int(float(ram_gb) * float(ram_pct) / 100.0 * (1024 ** 3))
    overhead = int(1.0 * 1024 ** 3)  # torch + Python working set per shard
    base_total = sum(sizes.values())
    adapter_total = sum(tensor_bytes(m) for m in adapter["header"].values())
    shard_plans = []
    for i, b in enumerate(bins, 1):
        # peak estimate: base shard read (bf16) + merged output copy + fp32 work on the LoRA target tensors
        peak = b["base_bytes"] * 2 + b["merge_target_bytes"] * 2 + b["adapter_bytes"] * 2 + overhead
        shard_plans.append({
            "shard": i, "units": b["units"], "units_count": len(b["units"]),
            "base_bytes": b["base_bytes"], "base_gb": round(b["base_bytes"] / (1024 ** 3), 3),
            "adapter_bytes": b["adapter_bytes"], "merge_modules": b["modules"],
            "estimated_peak_ram_bytes": peak, "estimated_peak_ram_gb": round(peak / (1024 ** 3), 2),
            "fits_ram_limit": peak <= ram_limit,
        })
    fits = all(s["fits_ram_limit"] for s in shard_plans)
    min_shards = n
    if not fits:
        # try more shards: per-unit peak is the floor
        largest_unit = max((max(v["bytes"]) for v in groups.values()), default=1)
        floor = largest_unit * 2 + overhead
        min_shards = n
        for cand in range(n, min(len(units), 256) + 1):
            p = build_plan(base_dir, adapter_dir, out_dir, cand, ram_gb, ram_pct)
            if p["fits_ram_limit"]:
                min_shards = cand
                break
        else:
            min_shards = len(units)
            if floor > ram_limit:
                fits = False
    plan = {
        "format": "bubba-sharded-merge-plan-v1",
        "made": now_iso(),
        "base": str(base_dir), "adapter": str(adapter_dir), "out": str(out_dir),
        "shards": n,
        "ram_gb": float(ram_gb), "ram_pct": float(ram_pct),
        "ram_limit_bytes": ram_limit, "ram_limit_gb": round(ram_limit / (1024 ** 3), 2),
        "base_total_bytes": base_total, "base_total_gb": round(base_total / (1024 ** 3), 2),
        "adapter_total_bytes": adapter_total,
        "lora": {"r": adapter["r"], "alpha": adapter["alpha"], "scale": round(adapter["scale"], 4),
                 "target_modules": sorted(set(str(t) for t in (adapter["config"].get("target_modules") or []))),
                 "matched_module_count": len(matched)},
        "unmatched_adapter_modules": unmatched[:20],
        "estimated_full_merge_ram_gb": round((base_total * 2 + adapter_total * 2 + overhead) / (1024 ** 3), 2),
        "fits_ram_limit": fits,
        "min_shards_for_limit": min_shards if not fits or min_shards != n else n,
        "ram_gb_default_32gb_pc": 32.0,
        "shard_plans": shard_plans,
        "note": ("Plan only (no torch, nothing written). Each shard loads only its own base tensors, applies the "
                 "LoRA delta in fp32 and saves the shard, then frees it. A normal bf16 merge of the 9B base "
                 "needs about 38.6 GB RAM and does not fit on this PC."),
    }
    return plan


def run_merge(base_dir, adapter_dir, out_dir, plan):
    """Real sharded merge. Imports torch only here (owner's run only)."""
    import gc
    import torch
    from safetensors import safe_open
    from safetensors.torch import save_file
    base_dir = Path(base_dir)
    out_dir = Path(out_dir)
    if out_dir.exists() and any(out_dir.iterdir()):
        raise SystemExit(f"output folder is not empty (nothing overwritten): {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)
    adapter = adapter_info(adapter_dir)
    scale = adapter["scale"]
    # adapter tensors for matched modules: load the adapter shard once (small, tens of MB)
    a_tensors = {}
    with safe_open(str(adapter["path"]), framework="pt", device="cpu") as fh:
        for k in fh.keys():
            name, kind = normalize_module(k)
            if name is not None:
                a_tensors[k] = fh.get_tensor(k)
    # map: base weight tensor -> (A, B) for LoRA modules
    by_module = {}
    for k, v in a_tensors.items():
        name, kind = normalize_module(k)
        by_module.setdefault(name, {})[kind] = v
    base_map, _ = base_tensor_map(base_dir)
    shard_files = sorted(set(str(p) for p in base_map.values()))
    # tensor -> shard plan index
    tensor_to_plan = {}
    for sp in plan["shard_plans"]:
        unit_set = set(sp["units"])
        for name in base_map:
            if layer_group(name) in unit_set:
                # a unit name like layers.3 must belong to this shard only once
                tensor_to_plan.setdefault(name, sp["shard"])
    # rewrite base shards grouped by target plan shard, streaming tensors one at a time
    out_files = {}
    index_map = {}
    n = len(plan["shard_plans"])
    for si, sp in enumerate(plan["shard_plans"], 1):
        units = set(sp["units"])
        out_name = f"model-{si:05d}-of-{n:05d}.safetensors"
        out_files[si] = out_name
        merged = {}
        # collect tensor names from the base shards that belong to this plan shard
        for f in sorted(base_dir.glob("*.safetensors")):
            with safe_open(str(f), framework="pt", device="cpu") as fh:
                for k in fh.keys():
                    if k.startswith("__") or layer_group(k) not in units:
                        continue
                    t = fh.get_tensor(k)
                    mod = k[:-len(".weight")] if k.endswith(".weight") else k
                    parts = by_module.get(mod)
                    if parts and "A" in parts and "B" in parts:
                        a = parts["A"].to(torch.float32)
                        b = parts["B"].to(torch.float32)
                        w = t.to(torch.float32) + scale * torch.matmul(b, a)
                        t = w.to(t.dtype).contiguous()
                        del w, a, b
                    merged[k] = t.contiguous()
                    index_map[k] = out_name
        if not merged:
            continue
        tmp = out_dir / (out_name + ".tmp")
        save_file(merged, str(tmp))
        os.replace(tmp, out_dir / out_name)
        print(f"shard {si}/{n}: saved {out_name} tensors={len(merged)} "
              f"bytes={sum(v.numel() * v.element_size() for v in merged.values())}", flush=True)
        del merged
        gc.collect()
    for f in sorted(base_dir.iterdir()):
        if f.is_file() and f.suffix != ".safetensors" and (f.name in COPY_NAMES or f.suffix.lower() in COPY_SUFFIXES):
            shutil.copy2(f, out_dir / f.name)
    idx = {"metadata": {"total_size": int(plan["base_total_bytes"])}, "weight_map": index_map}
    (out_dir / "model.safetensors.index.json").write_text(json.dumps(idx, indent=1) + "\n", encoding="utf-8")
    cfg = json.loads((base_dir / "config.json").read_text(encoding="utf-8"))
    cfg["_bubba_lora_merged"] = {"made": now_iso(), "adapter": str(adapter_dir), "scale": scale,
                                 "shards": n}
    (out_dir / "config.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(out_dir), "shards": n, "index_tensors": len(index_map)}, indent=2),
          flush=True)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Plan or run a sharded LoRA merge for a large safetensors base")
    ap.add_argument("--base", required=True, help="Hugging Face safetensors base folder (for example the 9B base)")
    ap.add_argument("--adapter", required=True, help="PEFT adapter folder (adapter_config.json + adapter_model.safetensors)")
    ap.add_argument("--out", required=True, help="output folder for the merged shards (new or empty)")
    ap.add_argument("--shards", type=int, default=10, help="number of shards (default 10)")
    ap.add_argument("--ram-gb", type=float, default=32.0, help="total RAM of this PC in GB (default 32)")
    ap.add_argument("--ram-pct", type=float, default=60.0, help="share of RAM the merge may use (default 60)")
    ap.add_argument("--plan-only", action="store_true", help="print the shard plan as JSON; no torch, nothing written")
    args = ap.parse_args(argv)
    try:
        plan = build_plan(args.base, args.adapter, args.out, args.shards, args.ram_gb, args.ram_pct)
    except ValueError as e:
        print(json.dumps({"ok": False, "error": str(e)}, indent=2))
        return 2
    if args.plan_only:
        print(json.dumps({"ok": True, "plan_only": True, "plan": plan}, indent=2, ensure_ascii=False))
        return 0
    if not plan["fits_ram_limit"]:
        print(json.dumps({"ok": False, "error": "the plan does not fit the RAM limit; raise --shards or --ram-pct",
                          "plan": plan}, indent=2, ensure_ascii=False))
        return 3
    return run_merge(args.base, args.adapter, args.out, plan)


if __name__ == "__main__":
    sys.exit(main())
