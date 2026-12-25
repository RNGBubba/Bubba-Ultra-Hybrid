#!/usr/bin/env python3
"""Bubba embedder trainer: LoRA contrastive fine-tune of Qwen3-Embedding-0.6B.

Started by scripts/finetune_worker.py through `target_trainer_commands.embedder_06b`
in config/finetune.json (the owner starts every run from the website).

Dataset: JSONL triples {"query", "positive", "negatives": [...]} (scripts/trainer_data.py
--kind memory builds them from memory/memory.db, read-only).
Method: LoRA rank 16 on the attention and MLP projections, bf16 base on the GPU,
last-token pooling, L2 normalize, InfoNCE loss (scale 20 = temperature 0.05) with
in-batch positives plus each query's hard negatives. Output dimension stays 1024
(memory/memory.db stores 1024-number vectors). The live database is never touched.

--check validates the base folder and the dataset and exits without importing
torch (light, no GPU, no model load). The same flags and file contract as
scripts/bubba_trainer.py: progress.json each step, control.json pause/stop,
resumable .pt checkpoints, adapter_final folder at completion.
Design: GamePlan/49-trainer-sidecars-design.md, GamePlan/52-trainer-sidecars-build.md.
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

EMBED_TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
LOSS_SCALE = 20.0  # temperature 0.05, as in Qwen3 embedding training


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Bubba embedder trainer (LoRA InfoNCE on a safetensors base)")
    ap.add_argument("--base", required=True, help="Hugging Face safetensors folder of the base model")
    ap.add_argument("--dataset", required=True, help="triples JSONL dataset from the website")
    ap.add_argument("--context", type=int, default=256, help="max tokens per text")
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--lr", type=float, default=0.0002)
    ap.add_argument("--batch", type=int, default=8, help="query groups per micro-batch")
    ap.add_argument("--grad-accum", type=int, default=4)
    ap.add_argument("--steps", type=int, required=True)
    ap.add_argument("--step", type=int, default=0)
    ap.add_argument("--checkpoint-every", type=int, default=10)
    ap.add_argument("--checkpoint-dir", required=True)
    ap.add_argument("--resume", default="")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--output-dir", default="", help="adapter folder at completion (default: {checkpoint_dir}/adapter_final)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--keep-checkpoints", type=int, default=3)
    ap.add_argument("--min-free-mb", type=int, default=0)
    ap.add_argument("--check", action="store_true", help="validate inputs and dataset only; no torch, no GPU")
    ap.add_argument("--eval-data", default="", help="held-out triples to measure base and after InfoNCE loss on")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    run_dir = Path(args.run_dir).resolve()
    ckdir = Path(args.checkpoint_dir).resolve()
    ckdir.mkdir(parents=True, exist_ok=True)
    out_dir = Path(args.output_dir).resolve() if args.output_dir else (ckdir / "adapter_final")
    base_dir = Path(args.base)
    session = tc.session_of(run_dir)
    seq = max(32, min(512, int(args.context or 256)))
    started = time.perf_counter()
    prog = tc.Progress(run_dir, args.steps, session, started)

    def fail(message, step=0, extra=None):
        return prog.fail(message, step=step, extra=extra)

    if not base_dir.is_dir() or not (base_dir / "config.json").is_file():
        return fail(f"base weights folder not found or incomplete: {base_dir}")
    try:
        rows = tc.load_triples(args.dataset)
    except Exception as e:
        return fail(f"dataset error: {e}")
    info = tc.describe_triples(rows)
    if not 1 <= int(args.steps) <= 100000:
        return fail(f"steps out of range: {args.steps}")
    if args.check:
        print(json.dumps({"ok": True, "check": True, "base": str(base_dir), "dataset": str(args.dataset),
                          "seq": seq, "max_seq": 512, "dimension_expected": 1024, **info}, indent=2))
        return 0

    resume_path = Path(args.resume).expanduser() if args.resume and str(args.resume).strip() else None
    if resume_path is not None and not resume_path.is_file():
        return fail(f"resume checkpoint not found: {resume_path}")

    try:
        import torch
        from transformers import AutoModel, AutoTokenizer
        from peft import LoraConfig, get_peft_model
    except Exception as e:
        return fail(f"import failed: {type(e).__name__}: {e}")

    if not torch.cuda.is_available():
        return fail("CUDA is not available in this Python environment; the local trainer needs the GPU.")
    try:
        free_bytes, _total = torch.cuda.mem_get_info(0)
    except Exception as e:
        return fail(f"could not read GPU memory: {type(e).__name__}: {e}")
    free_mb = int(free_bytes // (1024 * 1024))
    need_mb = int(args.min_free_mb) if args.min_free_mb > 0 else 3000
    if free_mb < need_mb:
        return fail(f"GPU is short on free memory: {free_mb} MiB free, about {need_mb} MiB needed for the "
                    f"0.6B embedder. Unload llama-swap models (or other GPU apps) and start again.")

    print(f"embed trainer start: base={base_dir} dataset={args.dataset} seq={seq} rank={args.rank} "
          f"lr={args.lr} batch={args.batch} grad_accum={args.grad_accum} steps={args.steps} "
          f"step0={args.step} session={session} free_mb={free_mb} groups={info['query_groups']} "
          f"pairs={info['positive_pairs']}", flush=True)
    try:
        tokenizer = AutoTokenizer.from_pretrained(str(base_dir), local_files_only=True)
        # Right padding: the last real token is at index mask.sum - 1, which the
        # last-token pooling below uses. With left padding that index is wrong.
        tokenizer.padding_side = "right"
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        torch.manual_seed(args.seed)
        model = AutoModel.from_pretrained(str(base_dir), dtype=torch.bfloat16,
                                          device_map={"": 0}, attn_implementation="sdpa",
                                          local_files_only=True)
        model.config.use_cache = False
        try:
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        except Exception:
            pass
        try:
            model.enable_input_require_grads()
        except Exception:
            pass
        lora = LoraConfig(task_type="FEATURE_EXTRACTION", r=int(args.rank), lora_alpha=int(args.rank) * 2,
                          lora_dropout=0.05, bias="none", target_modules=EMBED_TARGET_MODULES)
        model = get_peft_model(model, lora)
        trainable = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
        for _n, p in trainable:
            p.data = p.data.to(torch.float32)
        trainable_count = sum(p.numel() for _n, p in trainable)
        print(f"model loaded: trainable_params={trainable_count} tensors={len(trainable)} "
              f"loaded_vram_mb={int(torch.cuda.memory_allocated(0) // (1024 * 1024))}", flush=True)
        if trainable_count <= 0:
            return fail("no trainable LoRA parameters were attached; check target modules")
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
            missing_keys = [k for k in saved if k not in model.state_dict()]
            if missing_keys:
                return fail(f"resume checkpoint does not match this model ({len(missing_keys)} unknown keys)")
            model.load_state_dict(saved, strict=False)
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

        def encode(texts):
            words = [str(t) for t in texts]
            batch = tokenizer(words, padding=True, truncation=True, max_length=seq, return_tensors="pt")
            batch = {k: v.to("cuda") for k, v in batch.items()}
            out = model(**batch)
            hidden = out.last_hidden_state
            mask = batch["attention_mask"]
            last_idx = mask.sum(dim=-1).clamp(min=1) - 1
            pooled = hidden[torch.arange(hidden.size(0), device=hidden.device), last_idx]
            return torch.nn.functional.normalize(pooled.float(), p=2, dim=-1)

        def micro_loss(batch_rows):
            queries = [r["query"] for r in batch_rows]
            cands = [r["positives"][0] for r in batch_rows]
            hard_negs = []
            for r in batch_rows:
                neg = r["negatives"][data_pos % len(r["negatives"])]
                if neg in r["positives"]:
                    neg = r["negatives"][0]
                hard_negs.append(neg)
            q = encode(queries)
            cands_all = encode(cands + hard_negs)
            logits = torch.matmul(q, cands_all.t()) * LOSS_SCALE
            labels = torch.arange(len(batch_rows), device=q.device)
            loss = torch.nn.functional.cross_entropy(logits, labels)
            return loss, float(torch.nn.functional.cross_entropy(logits.detach(), labels).item())

        eval_rows = []
        eval_before = None
        eval_disjoint = None
        eval_path = Path(args.eval_data) if args.eval_data and str(args.eval_data).strip() else None
        if eval_path is not None:
            if not eval_path.is_file():
                return fail(f"eval data file not found: {eval_path}", 0)
            try:
                eval_rows = tc.load_triples(eval_path)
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
                for r in eval_rows:
                    q = encode([r["query"]])
                    cands = [r["positives"][0]] + [d for d in r["negatives"] if d != r["positives"][0]][:7]
                    c = encode(cands)
                    logits = torch.matmul(q, c.t()) * LOSS_SCALE
                    total += float(torch.nn.functional.cross_entropy(logits, torch.zeros(1, dtype=torch.long, device=q.device)).item())
                    n += 1
            if was_training:
                model.train()
            return round(total / max(1, n), 4)

        eval_before = eval_loss() if eval_rows else None
        if eval_rows:
            print(f"heldout eval: rows={len(eval_rows)} before_loss={eval_before} overlap=0", flush=True)

        def current_lr(step):
            warmup = max(1, int(0.03 * args.steps))
            if step < warmup:
                return float(args.lr) * (step + 1) / warmup
            frac = (step - warmup) / max(1, args.steps - warmup)
            return float(args.lr) * max(0.1, 1.0 - frac)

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
                "format": "bubba-embed-trainer-checkpoint-v1", "run_id": run_dir.name,
                "session": session, "step": int(step), "target_steps": int(args.steps),
                "base": str(base_dir), "rank": int(args.rank), "lr": float(args.lr),
                "batch": int(args.batch), "grad_accum": int(args.grad_accum), "seq": int(seq),
                "seed": int(args.seed), "data_pos": int(data_pos), "reason": reason, "loss": loss,
                "created": tc.now_iso(),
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

        torch.cuda.reset_peak_memory_stats(0)
        model.train()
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
                    batch_rows = []
                    for _ in range(max(1, int(args.batch))):
                        batch_rows.append(rows[data_pos % len(rows)])
                        data_pos += 1
                    loss, seen = micro_loss(batch_rows)
                    (loss / float(micro_total)).backward()
                    acc_loss += seen / float(micro_total)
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
                out_dir.mkdir(parents=True, exist_ok=True)
                model.save_pretrained(str(out_dir))
                tokenizer.save_pretrained(str(out_dir))
                extra_done = dict(timing)
                if eval_rows:
                    eval_after = eval_loss()
                    hm = tc.heldout_labels("Base embedder before training (held-out InfoNCE loss)",
                                           "After training, merged embedder weights (held-out InfoNCE loss)",
                                           resume_path, start_step)
                    tc.write_heldout_eval(run_dir, {
                        "format": "bubba-heldout-eval-v1", "target": "embedder_06b", "updated": tc.now_iso(),
                        "before_loss": eval_before, "after_loss": eval_after, "train_loss": loss_val,
                        "rows": len(eval_rows), "tokens": None,
                        "scorer": "mean InfoNCE loss (scale 20) on held-out query/positive groups",
                        "settings": {"base": str(base_dir), "rank": int(args.rank), "lr": float(args.lr),
                                     "batch": int(args.batch), "grad_accum": int(args.grad_accum),
                                     "seq": int(seq), "seed": int(args.seed), "steps": int(args.steps)},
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
        summary = {"ok": True, "state": "completed", "target": "embedder_06b", "steps": step,
                   "final_loss": loss_val, "session": session, "adapter": str(out_dir),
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
