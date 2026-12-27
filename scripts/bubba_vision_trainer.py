#!/usr/bin/env python3
"""Bubba vision projector trainer: train only the projector (model.visual.merger) of Qwen3.5-4B.

The vision tower and the projector weights live inside the 4B base
(`model.visual.blocks.*` and the 6 `model.visual.merger.*` tensors), so the
projector is separable from the base on this PC. The base is the
Qwen3_5ForConditionalGeneration 4-bit NF4 model on the GPU with the language
model and the vision tower frozen; only the 6 merger tensors (the projector
that maps image patches to the language-model space) are trained in fp32 with
AdamW. This is multimodal SFT on image + prompt + answer rows.

Dataset (from scripts/trainer_data.py --kind images or the website):
  JSONL rows {"image": local PNG/JPEG/WEBP/BMP path, "prompt": text, "answer": text}
  Image file names must stay under 512 px on the long side to fit 12 GB VRAM.

Memory: about 3 GB for the 4-bit frozen base + about 0.7 GB for the frozen bf16
vision tower + the tiny trainable projector + gradient-checkpointed language
model activations. The first real step needs 6.5 GB free VRAM; run a 2-step
smoke test before a full run. Needs Pillow in the training Python (installed
as 13.0.0 in pass 55) and an image dataset: the trainer stops with a plain
message when Pillow is missing.

Started by scripts/finetune_worker.py through `target_trainer_commands.vision_4b`
in config/finetune.json (the owner starts every run from the website). Same
contract as scripts/bubba_trainer.py: progress.json each step, control.json
pause/stop between micro-batches (saves and exits 0), resumable .pt
checkpoints, output folder `adapter_final` with `projector.safetensors` and
`projector.json` at completion. `--check` validates the base and the dataset
and exits without importing torch or Pillow (light, no GPU, no model load).
This script never writes run.json and never starts a run by itself.
Design: GamePlan/49-trainer-sidecars-design.md, GamePlan/54-mtp-vision-lora-and-sharded-merge.md.
"""
import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trainer_common as tc  # noqa: E402

PROJECTOR_PREFIX = "model.visual.merger."
PROJECTOR_TENSORS = ["model.visual.merger.linear_fc1.weight", "model.visual.merger.linear_fc1.bias",
                     "model.visual.merger.linear_fc2.weight", "model.visual.merger.linear_fc2.bias",
                     "model.visual.merger.norm.weight", "model.visual.merger.norm.bias"]


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Bubba vision projector trainer (only model.visual.merger, base frozen)")
    ap.add_argument("--base", required=True, help="Hugging Face safetensors folder of the Qwen3.5-4B base")
    ap.add_argument("--dataset", required=True, help="image + caption JSONL dataset from the website")
    ap.add_argument("--context", type=int, default=1024, help="context from the website (tokens)")
    ap.add_argument("--max-seq", type=int, default=1024, help="training sequence cap (tokens)")
    ap.add_argument("--lr", type=float, default=0.0001)
    ap.add_argument("--batch", type=int, default=1)
    ap.add_argument("--grad-accum", type=int, default=8)
    ap.add_argument("--steps", type=int, required=True)
    ap.add_argument("--step", type=int, default=0)
    ap.add_argument("--checkpoint-every", type=int, default=10)
    ap.add_argument("--checkpoint-dir", required=True)
    ap.add_argument("--resume", default="")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--output-dir", default="", help="folder at completion (default: {checkpoint_dir}/adapter_final)")
    ap.add_argument("--ram-pct", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--keep-checkpoints", type=int, default=3)
    ap.add_argument("--min-free-mb", type=int, default=0)
    ap.add_argument("--check", action="store_true", help="validate base and dataset only; no torch, no GPU")
    ap.add_argument("--eval-data", default="", help="held-out image rows to measure base and after loss on")
    return ap.parse_args(argv)


def inspect_base(base_dir):
    """Check the base folder and that it holds the projector tensors (no torch, no load)."""
    import struct
    base_dir = Path(base_dir)
    if not base_dir.is_dir() or not (base_dir / "config.json").is_file():
        raise ValueError(f"base weights folder not found or incomplete: {base_dir}")
    idx = base_dir / "model.safetensors.index.json"
    keys = []
    if idx.is_file():
        try:
            keys = list(json.loads(idx.read_text(encoding="utf-8")).get("weight_map", {}).keys())
        except Exception:
            keys = []
    if not keys:
        for f in sorted(base_dir.glob("*.safetensors")):
            with open(f, "rb") as fh:
                n = struct.unpack("<Q", fh.read(8))[0]
                hdr = json.loads(fh.read(n))
            keys.extend(k for k in hdr if k != "__metadata__")
    missing = [k for k in PROJECTOR_TENSORS if k not in keys]
    visual_blocks = len([k for k in keys if k.startswith("model.visual.blocks.")])
    if missing or visual_blocks == 0:
        raise ValueError(f"base has no vision projector weights (missing {len(missing)} merger tensors, "
                         f"visual block tensors {visual_blocks}); this base cannot be trained by the vision "
                         f"projector trainer. Base: {base_dir}")
    return {"projector_tensors": len(PROJECTOR_TENSORS), "visual_block_tensors": visual_blocks,
            "keys": len(keys)}


def main(argv=None):
    args = parse_args(argv)
    run_dir = Path(args.run_dir).resolve()
    ckdir = Path(args.checkpoint_dir).resolve()
    ckdir.mkdir(parents=True, exist_ok=True)
    out_dir = Path(args.output_dir).resolve() if args.output_dir else (ckdir / "adapter_final")
    base_dir = Path(args.base)
    session = tc.session_of(run_dir)
    seq = max(128, min(int(args.context or 1024), int(args.max_seq or 1024)))
    started = time.perf_counter()
    prog = tc.Progress(run_dir, args.steps, session, started)

    def fail(message, step=0, extra=None):
        return prog.fail(message, step=step, extra=extra)

    try:
        base_info = inspect_base(base_dir)
    except ValueError as e:
        return fail(str(e))
    try:
        import trainer_data as td
        rows = td.load_image_rows(args.dataset)
    except Exception as e:
        return fail(f"dataset error: {e}")
    if not 1 <= int(args.steps) <= 100000:
        return fail(f"steps out of range: {args.steps}")
    if args.check:
        print(json.dumps({"ok": True, "check": True, "target": "vision_4b", "base": str(base_dir),
                          "dataset": str(args.dataset), "rows": len(rows), "seq": seq,
                          "max_seq": 1024, "projector_tensors": base_info["projector_tensors"],
                          "visual_block_tensors": base_info["visual_block_tensors"],
                          "trainable": "model.visual.merger.* only (6 tensors); base frozen in 4-bit",
                          "needs": "Pillow in the training Python at run time"}, indent=2))
        return 0

    resume_path = Path(args.resume).expanduser() if args.resume and str(args.resume).strip() else None
    if resume_path is not None and not resume_path.is_file():
        return fail(f"resume checkpoint not found: {resume_path}")

    try:
        from PIL import Image
    except Exception as e:
        return fail("Pillow is not installed in the training Python; the vision trainer needs it to open "
                    "images. Install Pillow into the training Python (config/finetune.json trainingPython) first, then start "
                    f"again. ({type(e).__name__}: {e})")
    try:
        import torch
        from transformers import AutoProcessor, BitsAndBytesConfig, Qwen3_5ForConditionalGeneration
    except Exception as e:
        return fail(f"import failed: {type(e).__name__}: {e}")

    if not torch.cuda.is_available():
        return fail("CUDA is not available in this Python environment; the local trainer needs the GPU.")
    try:
        free_bytes, _total = torch.cuda.mem_get_info(0)
    except Exception as e:
        return fail(f"could not read GPU memory: {type(e).__name__}: {e}")
    free_mb = int(free_bytes // (1024 * 1024))
    need_mb = int(args.min_free_mb) if args.min_free_mb > 0 else 6500
    if free_mb < need_mb:
        return fail(f"GPU is short on free memory: {free_mb} MiB free, about {need_mb} MiB needed for the vision "
                    f"projector run (4-bit frozen base + frozen vision tower + projector). Unload llama-swap "
                    f"models (or other GPU apps) and start again.")

    print(f"vision trainer start: base={base_dir} dataset={args.dataset} seq={seq} lr={args.lr} "
          f"batch={args.batch} grad_accum={args.grad_accum} steps={args.steps} step0={args.step} "
          f"session={session} free_mb={free_mb} rows={len(rows)}", flush=True)

    try:
        torch.manual_seed(args.seed)
        processor = AutoProcessor.from_pretrained(str(base_dir), local_files_only=True)
        tokenizer = processor.tokenizer
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        image_token_id = int(getattr(processor, "image_token_id", None) or getattr(tokenizer, "image_token_id", -1) or -1)
        bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                 bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True,
                                 llm_int8_skip_modules=["model.visual"])
        model = Qwen3_5ForConditionalGeneration.from_pretrained(
            str(base_dir), quantization_config=bnb, device_map={"": 0}, attn_implementation="sdpa",
            use_kernels=False, local_files_only=True)
        model.config.use_cache = False
        for p in model.parameters():
            p.requires_grad_(False)
        trainable = []
        for n, p in model.named_parameters():
            if PROJECTOR_PREFIX in n:
                p.requires_grad_(True)
                p.data = p.data.to(torch.float32)
                trainable.append((n, p))
        if not trainable:
            return fail("no projector parameters (model.visual.merger.*) found for training; the base did not "
                        "load its vision projector.")
        try:
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
            model.enable_input_require_grads()
        except Exception:
            pass
        trainable_count = sum(p.numel() for _n, p in trainable)
        model.train()
        print(f"model loaded: trainable_params={trainable_count} tensors={len(trainable)} "
              f"loaded_vram_mb={int(torch.cuda.memory_allocated(0) // (1024 * 1024))} "
              f"image_token_id={image_token_id}", flush=True)
        optimizer = torch.optim.AdamW([p for _n, p in trainable], lr=float(args.lr), betas=(0.9, 0.999),
                                      weight_decay=0.0, foreach=False)

        start_step = int(args.step or 0)
        data_pos = 0
        if resume_path is not None:
            try:
                ckpt = torch.load(str(resume_path), map_location="cpu", weights_only=False)
            except Exception as e:
                return fail(f"could not read resume checkpoint {resume_path.name}: {type(e).__name__}: {e}")
            saved = ckpt.get("trainable") or {}
            names = {n for n, _p in trainable}
            unknown = [k for k in saved if k not in names]
            if unknown:
                return fail(f"resume checkpoint does not match this model ({len(unknown)} unknown keys)")
            with torch.no_grad():
                for n, p in trainable:
                    if n in saved:
                        p.data.copy_(saved[n].to(device=p.device, dtype=p.dtype))
            optimizer.load_state_dict(ckpt["optimizer"])
            start_step = int(ckpt.get("step") or 0)
            data_pos = int(ckpt.get("data_pos") or 0)
            if ckpt.get("rng_cpu") is not None:
                try:
                    torch.set_rng_state(ckpt["rng_cpu"])
                except Exception:
                    pass
            print(f"resumed from {resume_path.name}: step={start_step} data_pos={data_pos}", flush=True)
        elif start_step > 0:
            return fail(f"progress says step {start_step}, but no resume checkpoint was found in {ckdir}; "
                        f"refusing to skip saved steps. Start a new run or restore the checkpoint.", start_step)
        if start_step >= args.steps:
            return fail(f"saved step {start_step} is already at or past target steps {args.steps}", start_step)

        warmup = max(1, int(0.03 * args.steps))
        eos_text = tokenizer.eos_token or ""
        keep_keys = ("input_ids", "attention_mask", "pixel_values", "pixel_values_videos",
                     "image_grid_thw", "video_grid_thw", "mm_token_type_ids", "token_type_ids")

        def current_lr(step):
            if step < warmup:
                return float(args.lr) * (step + 1) / warmup
            frac = (step - warmup) / max(1, args.steps - warmup)
            return float(args.lr) * max(0.1, 1.0 - frac)

        def encode_row(row):
            """Build one example: image + prompt text, labels only on the answer tokens."""
            with Image.open(row["image"]) as im:
                image = im.convert("RGB")
            messages = [{"role": "user", "content": [{"type": "image"},
                                                      {"type": "text", "text": row["prompt"]}]}]
            prompt_text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            p_enc = processor(text=[prompt_text], images=[image], return_tensors="pt")
            full_text = prompt_text + row["answer"].strip() + eos_text
            f_enc = processor(text=[full_text], images=[image], return_tensors="pt")
            width = min(int(f_enc["input_ids"].shape[1]), seq)
            batch = {}
            for k, v in f_enc.items():
                if k in keep_keys and hasattr(v, "shape"):
                    batch[k] = v[:, :width] if v.shape[0] == 1 and v.ndim >= 2 and k in (
                        "input_ids", "attention_mask", "token_type_ids", "mm_token_type_ids") else v
            batch["input_ids"] = f_enc["input_ids"][:, :width]
            batch["attention_mask"] = f_enc["attention_mask"][:, :width]
            labels = f_enc["input_ids"][:, :width].clone()
            p_len = int(p_enc["input_ids"].shape[1])
            labels[:, :max(0, min(p_len, width))] = -100
            pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else -1
            labels[batch["attention_mask"] == 0] = -100
            if pad_id >= 0:
                labels[batch["input_ids"] == pad_id] = -100
            if image_token_id >= 0:
                labels[batch["input_ids"] == image_token_id] = -100
            batch["labels"] = labels
            return {k: (v.to("cuda") if torch.is_tensor(v) else v) for k, v in batch.items()}

        def vision_micro_backward(rows_micro, micro_total):
            total_loss = 0.0
            for row in rows_micro:
                inputs = encode_row(row)
                if not bool((inputs["labels"] != -100).any()):
                    return None
                # Trainable projector weights are fp32; the frozen vision tower and
                # language model run in bf16. Autocast casts the matmul inputs on both
                # the forward and the gradient-checkpoint recompute in backward.
                with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                    out = model(**inputs)
                    loss = out.loss / float(micro_total * max(1, len(rows_micro)))
                    loss.backward()
                total_loss += float(loss.detach().float().item()) * max(1, len(rows_micro))
                del out, inputs
            return total_loss

        eval_rows = []
        eval_before = None
        eval_disjoint = None
        eval_path = Path(args.eval_data) if args.eval_data and str(args.eval_data).strip() else None
        if eval_path is not None:
            if not eval_path.is_file():
                return fail(f"eval data file not found: {eval_path}", 0)
            try:
                eval_rows = td.load_image_rows(eval_path)
                eval_disjoint = tc.verify_eval_disjoint(rows, eval_rows)
                split_info = tc.read_json(run_dir / "split.json", {}) or {}
                if isinstance(split_info.get("train_row_ids"), list) and isinstance(split_info.get("eval_row_ids"), list):
                    if set(split_info["train_row_ids"]) & set(split_info["eval_row_ids"]):
                        raise ValueError("held-out row id overlap")
                    eval_disjoint["row_id_check"] = {"overlap_row_ids": 0}
            except Exception as e:
                return fail(f"held-out check failed: {e}", 0)

        def eval_loss():
            if not eval_rows:
                return None
            was_training = model.training
            model.eval()
            total, n = 0.0, 0
            with torch.no_grad():
                for row in eval_rows:
                    inputs = encode_row(row)
                    if not bool((inputs["labels"] != -100).any()):
                        continue
                    with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                        out = model(**inputs)
                    total += float(out.loss.detach().float().item())
                    n += 1
                    del out, inputs
            if was_training:
                model.train()
            return round(total / max(1, n), 4)

        eval_before = eval_loss() if eval_rows else None
        if eval_rows:
            print(f"heldout eval: rows={len(eval_rows)} before_loss={eval_before} overlap=0", flush=True)

        def vram_snapshot():
            try:
                alloc = int(torch.cuda.max_memory_allocated(0) // (1024 * 1024))
                resv = int(torch.cuda.max_memory_reserved(0) // (1024 * 1024))
                free_now, total = torch.cuda.mem_get_info(0)
                used = int((total - free_now) // (1024 * 1024))
                return {"peak_alloc_mb": alloc, "peak_reserved_mb": resv, "device_used_mb": used}
            except Exception:
                return None

        def save_checkpoint(step, loss, reason):
            doc = {
                "format": "bubba-vision-trainer-checkpoint-v1", "run_id": run_dir.name, "session": session,
                "step": int(step), "target_steps": int(args.steps), "base": str(base_dir),
                "lr": float(args.lr), "batch": int(args.batch), "grad_accum": int(args.grad_accum),
                "seq": int(seq), "seed": int(args.seed), "data_pos": int(data_pos), "reason": reason,
                "loss": loss, "created": tc.now_iso(),
                "trainable": {n: p.detach().to("cpu") for n, p in trainable},
                "optimizer": optimizer.state_dict(), "rng_cpu": torch.get_rng_state(),
            }
            name = f"checkpoint_s{session:02d}_{int(step):05d}.pt"
            path = ckdir / name
            tmp = path.with_name(path.name + f".tmp{os.getpid()}")
            torch.save(doc, str(tmp))
            os.replace(tmp, path)
            prog.last_checkpoint = name
            keep = max(1, int(args.keep_checkpoints))
            cks = sorted(p for p in ckdir.glob("checkpoint_s*_*.pt") if p.is_file())
            for old in cks[:-keep]:
                try:
                    old.unlink()
                except OSError:
                    pass
            print(f"checkpoint saved: {name} reason={reason} step={step}", flush=True)
            return name

        def save_final(step, loss):
            out_dir.mkdir(parents=True, exist_ok=True)
            from safetensors.torch import save_file
            tensors = {n: p.detach().to("cpu", torch.bfloat16).contiguous() for n, p in trainable}
            save_file(tensors, str(out_dir / "projector.safetensors"),
                      metadata={"format": "bubba-vision-projector-v1"})
            meta = {"format": "bubba-vision-projector-v1", "target": "vision_4b", "base": str(base_dir),
                    "tensors": sorted(tensors), "steps": int(step), "final_loss": loss,
                    "created": tc.now_iso(),
                    "note": "6 trained model.visual.merger.* tensors in bf16; merge them into a copy of the "
                            "base safetensors and convert with convert_hf_to_gguf.py --mmproj (export plan)."}
            tc.atomic_json(out_dir / "projector.json", meta)
            print(f"final projector saved: {out_dir / 'projector.safetensors'} ({len(tensors)} tensors)", flush=True)

        torch.cuda.reset_peak_memory_stats(0)
        step = start_step
        loss_val = None
        step_times = []
        micro_total = max(1, int(args.grad_accum))
        print(f"training loop: step {step + 1}..{args.steps}", flush=True)
        while step < args.steps:
            next_step = step + 1
            step_t0 = time.perf_counter()
            cur_lr = current_lr(step)
            for group in optimizer.param_groups:
                group["lr"] = cur_lr
            optimizer.zero_grad(set_to_none=True)
            acc_loss = 0.0
            pos_before = data_pos
            control_hit = None
            try:
                for _micro in range(micro_total):
                    action = tc.control_action(run_dir)
                    if action in ("pause", "stop"):
                        control_hit = "paused" if action == "pause" else "stopped"
                        break
                    rows_micro = []
                    for _ in range(max(1, int(args.batch))):
                        rows_micro.append(rows[data_pos % len(rows)])
                        data_pos += 1
                    mb_loss = vision_micro_backward(rows_micro, micro_total)
                    if mb_loss is None:
                        return fail(f"no answer tokens in the batch at step {next_step}; check the dataset "
                                    f"prompt/answer rows.", step)
                    acc_loss += mb_loss / float(micro_total)
                if control_hit is None:
                    torch.nn.utils.clip_grad_norm_([p for _n, p in trainable], 1.0)
                    optimizer.step()
            except torch.OutOfMemoryError as e:
                torch.cuda.empty_cache()
                return fail(f"CUDA out of memory at step {next_step} (seq {seq}, batch {args.batch}): {e}", step)
            if control_hit is not None:
                optimizer.zero_grad(set_to_none=True)
                data_pos = pos_before
                vram = vram_snapshot()
                saved = prog.last_checkpoint
                if step > 0:
                    saved = save_checkpoint(step, loss_val, control_hit)
                msg = (f"Paused at step {step} (checkpoint saved)" if control_hit == "paused"
                       else f"Stopped cleanly at step {step} (checkpoint saved)")
                prog.write(control_hit, step, loss_val, msg, vram)
                print(f"TRAINER_{control_hit.upper()} step={step} checkpoint={saved}", flush=True)
                return 0
            step = next_step
            loss_val = round(acc_loss, 4)
            vram = vram_snapshot()
            step_s = round(time.perf_counter() - step_t0, 3)
            step_times.append(step_s)
            timing = {"last_step_time_s": step_s,
                      "avg_step_time_s": round(sum(step_times) / len(step_times), 3),
                      "measured_steps": len(step_times)}
            print(f"step={step} loss={loss_val} lr={cur_lr:.7f} elapsed_s={prog.elapsed():.1f} "
                  f"step_s={step_s} peak_alloc_mb={vram['peak_alloc_mb'] if vram else -1}", flush=True)
            action = tc.control_action(run_dir)
            if action in ("pause", "stop"):
                state = "paused" if action == "pause" else "stopped"
                saved = save_checkpoint(step, loss_val, state)
                msg = (f"Paused at step {step} (checkpoint saved)" if state == "paused"
                       else f"Stopped cleanly at step {step} (checkpoint saved)")
                prog.write(state, step, loss_val, msg, vram)
                print(f"TRAINER_{state.upper()} step={step} checkpoint={saved}", flush=True)
                return 0
            if step % max(1, int(args.checkpoint_every)) == 0 and step < args.steps:
                saved = save_checkpoint(step, loss_val, "step")
                prog.write("running", step, loss_val, f"Step {step} of {args.steps}", vram, extra=timing)
            elif step == args.steps:
                saved = save_checkpoint(step, loss_val, "final")
                save_final(step, loss_val)
                extra_done = dict(timing)
                if eval_rows:
                    eval_after = eval_loss()
                    hm = tc.heldout_labels("Base projector before training (held-out image loss)",
                                           "After training, merged projector weights (held-out image loss)",
                                           resume_path, start_step)
                    tc.write_heldout_eval(run_dir, {
                        "format": "bubba-heldout-eval-v1", "target": "vision_4b", "updated": tc.now_iso(),
                        "before_loss": eval_before, "after_loss": eval_after, "train_loss": loss_val,
                        "rows": len(eval_rows), "tokens": None,
                        "scorer": "mean answer-token cross-entropy loss on held-out image rows (same loss as training)",
                        "settings": {"base": str(base_dir), "lr": float(args.lr), "batch": int(args.batch),
                                     "grad_accum": int(args.grad_accum), "seq": int(seq), "seed": int(args.seed),
                                     "steps": int(args.steps)},
                        "before_kind": hm["before_kind"], "before_resumed": hm["before_resumed"],
                        "before_step": hm["before_step"], "before_session": tc.session_of(run_dir),
                        "before_label": hm["before_label"], "after_label": hm["after_label"],
                        "disjoint_check": eval_disjoint,
                        "labels": {"before_loss": hm["before_label"],
                                   "after_loss": hm["after_label"],
                                   "train_loss": "Training loss (last step, training split only; not held-out)"},
                    })
                    extra_done["heldout_status"] = "measured"
                prog.write("completed", step, loss_val, f"Completed {args.steps} steps", vram, extra=extra_done)
            else:
                prog.write("running", step, loss_val, f"Step {step} of {args.steps}", vram, extra=timing)
        vram = vram_snapshot() or {}
        summary = {"ok": True, "state": "completed", "target": "vision_4b", "steps": step,
                   "final_loss": loss_val, "session": session, "adapter": str(out_dir),
                   "projector": str(out_dir / "projector.safetensors"),
                   "peak_alloc_mb": vram.get("peak_alloc_mb"),
                   "peak_reserved_mb": vram.get("peak_reserved_mb"),
                   "device_used_mb": vram.get("device_used_mb")}
        print("TRAINER_DONE " + json.dumps(summary), flush=True)
        return 0
    except KeyboardInterrupt:
        try:
            progress = tc.read_json(prog.path, {}) or {}
            tc.atomic_json(prog.path, dict(progress, state="paused", updated=tc.now_iso(),
                                           message="Trainer process was interrupted."))
        except Exception:
            pass
        return 130
    except Exception as e:
        tb = traceback.format_exc(limit=4)
        return fail(f"trainer error: {type(e).__name__}: {e}", extra={"traceback_tail": tb[-1200:]})


if __name__ == "__main__":
    sys.exit(main())
