#!/usr/bin/env python3
"""Bubba local trainer: LoRA / QLoRA fine-tuning of a local safetensors base.

Started by scripts/finetune_worker.py through `local_trainer_command` in
config/finetune.json. The worker fills the placeholders; this script trains a
LoRA adapter on the Hugging Face safetensors base (never the GGUF file), writes
progress.json on every step, saves resumable checkpoints, and saves on pause
or stop.

Method: QLoRA by default (4-bit NF4 base, double quantization, bf16 compute),
LoRA rank 16 with alpha 32 on 12 modules (attention, MLP and the GDN
in_proj_*/out_proj layers), gradient checkpointing, batch 1 x gradient
accumulation 8, AdamW fp32, text-only Qwen3_5ForCausalLM head (the vision
tower is not loaded). `--method lora` loads the base in bf16 instead (short
context only on a 12 GB card).

Memory: the language-model loss is computed in sequence slices of
`--loss-chunk` tokens (default 256) instead of building one full-size logits
tensor ([2048 x 248320]). A full logits tensor plus its float32 softmax took
about 5 GB on top of the 4.3 GB model and pushed the RTX 3060 12 GB to
11.98 GB; with the sliced loss a 2048-token step is expected to stay near
7-8 GB. Attention runs on PyTorch SDPA plus the reference GatedDeltaNet
fallback (no flash-linear-attention or causal-conv1d on this PC; slower, and
no Hub kernels are fetched: `use_kernels=False`, Hub offline).

Files it writes (never run.json):
  {checkpoint_dir}/checkpoint_s<session>_<step>.pt   checkpoint + optimizer
  {checkpoint_dir}/adapter_final/                    PEFT adapter at completion
  {run_dir}/progress.json                            live state, step, loss, VRAM

Exit codes: 0 completed, paused or stopped; 1 error (reason in progress.json
and on stderr).

Design: GamePlan/48-own-trainer-design.md.
"""
import argparse
import json
import os
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CACHE = ROOT / "training" / "cache"
# Cache folders stay on the project drive (or the drive chosen for training),
# never the system drive.
for _var, _sub in (("HF_HOME", "hf"), ("HF_HUB_CACHE", "hf/hub"), ("PIP_CACHE_DIR", "pip"),
                   ("TORCH_HOME", "torch"), ("TRITON_CACHE_DIR", "triton"), ("XDG_CACHE_HOME", "xdg")):
    os.environ.setdefault(_var, str(DEFAULT_CACHE / _sub))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

TARGET_MODULES = [
    "q_proj", "k_proj", "v_proj", "o_proj",
    "gate_proj", "up_proj", "down_proj",
    "in_proj_qkv", "in_proj_z", "in_proj_a", "in_proj_b", "out_proj",
]
PAUSE_GRACE_SECONDS = 30.0


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def atomic_json(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Bubba local fine-tune trainer (QLoRA/LoRA on a safetensors base)")
    ap.add_argument("--base", required=True, help="Hugging Face safetensors folder of the base model")
    ap.add_argument("--site-model", default="", help="the .gguf the website picked (logged only; never trained)")
    ap.add_argument("--dataset", required=True, help="dataset file from the website (txt, md, jsonl, json)")
    ap.add_argument("--context", type=int, default=4096, help="context from the website (tokens)")
    ap.add_argument("--max-seq", type=int, default=4096, help="training sequence cap (tokens)")
    ap.add_argument("--rank", type=int, default=16, help="LoRA rank")
    ap.add_argument("--lr", type=float, default=0.0002, help="learning rate")
    ap.add_argument("--batch", type=int, default=1, help="micro-batch size")
    ap.add_argument("--grad-accum", type=int, default=8, help="gradient accumulation steps")
    ap.add_argument("--steps", type=int, required=True, help="target total steps")
    ap.add_argument("--step", type=int, default=0, help="step already done (from the worker)")
    ap.add_argument("--checkpoint-every", type=int, default=20, help="save a checkpoint every N steps")
    ap.add_argument("--checkpoint-dir", required=True, help="folder for checkpoints and the final adapter")
    ap.add_argument("--resume", default="", help="checkpoint file to resume from (empty on a fresh run)")
    ap.add_argument("--run-dir", required=True, help="run folder (progress.json, control.json, run.json)")
    ap.add_argument("--ram-pct", type=int, default=60, help="RAM budget from the website (unused when the model fits VRAM)")
    ap.add_argument("--method", choices=("qlora", "lora"), default="qlora", help="qlora (4-bit NF4 base) or lora (bf16 base)")
    ap.add_argument("--keep-checkpoints", type=int, default=3, help="how many .pt checkpoints to keep")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--loss-chunk", type=int, default=256,
                    help="tokens per cross-entropy slice (0 = full logits; needs much more VRAM)")
    ap.add_argument("--min-free-mb", type=int, default=0, help="override the free-VRAM guard (MiB)")
    ap.add_argument("--eval-data", default="", help="held-out JSONL/rows to measure base and after loss on")
    return ap.parse_args(argv)


def session_of(run_dir):
    run = read_json(Path(run_dir) / "run.json", {}) or {}
    try:
        sessions = run.get("sessions") or []
        if sessions:
            return int(sessions[-1].get("session") or len(sessions))
        return int(run.get("current_session") or 1)
    except Exception:
        return 1


def build_chunks(examples, tokenizer, seq):
    """Pack tokenized examples into fixed-length chunks; every token is trained."""
    eos = tokenizer.eos_token_id
    if eos is None:
        eos = tokenizer.convert_tokens_to_ids("<|im_end|>")
    buf, chunks = [], []
    for text in examples:
        try:
            ids = tokenizer(text, add_special_tokens=False, return_attention_mask=False)["input_ids"]
        except Exception:
            ids = []
        if not ids:
            continue
        buf.extend(int(x) for x in ids)
        if eos is not None:
            buf.append(int(eos))
        while len(buf) >= seq:
            chunks.append(buf[:seq])
            buf = buf[seq:]
    if len(buf) >= 32:
        chunks.append(buf)
    return chunks


def main(argv=None):
    args = parse_args(argv)
    run_dir = Path(args.run_dir).resolve()
    ckdir = Path(args.checkpoint_dir).resolve()
    ckdir.mkdir(parents=True, exist_ok=True)
    progress_path = run_dir / "progress.json"
    control_path = run_dir / "control.json"
    base_dir = Path(args.base)
    session = session_of(run_dir)
    seq = max(128, min(int(args.context), int(args.max_seq)))
    init_progress = read_json(progress_path, {}) or {}
    elapsed0 = float(init_progress.get("elapsed_s") or 0.0)
    started = time.perf_counter()

    def fail(message, step=0, extra=None):
        prog = {"state": "failed", "step": int(step), "target_steps": int(args.steps),
                "percent": round(100.0 * step / max(1, args.steps), 1), "loss": None,
                "elapsed_s": round(elapsed0 + (time.perf_counter() - started), 2), "session": session,
                "updated": now_iso(), "message": message, "last_checkpoint": init_progress.get("last_checkpoint")}
        if extra:
            prog.update(extra)
        atomic_json(progress_path, prog)
        print("TRAINER_FAILED: " + message, file=sys.stderr, flush=True)
        return 1

    def write_progress(state, step, loss, elapsed, message, last_checkpoint, vram, percent=None, extra=None):
        prog = {"state": state, "step": int(step), "target_steps": int(args.steps),
                "percent": round(100.0 * step / max(1, args.steps), 1) if percent is None else percent,
                "loss": loss, "elapsed_s": round(elapsed, 2), "session": session,
                "updated": now_iso(), "message": message, "last_checkpoint": last_checkpoint}
        if vram:
            prog.update(vram)
        if extra:
            prog.update(extra)
        atomic_json(progress_path, prog)

    resume_path = Path(args.resume).expanduser() if args.resume and str(args.resume).strip() else None
    if resume_path is not None and not resume_path.is_file():
        return fail(f"resume checkpoint not found: {resume_path}")
    if not base_dir.is_dir():
        return fail(f"base weights folder not found: {base_dir}")
    if not Path(args.dataset).is_file():
        return fail(f"dataset file not found: {args.dataset}")
    if not 1 <= args.steps <= 100000:
        return fail(f"steps out of range: {args.steps}")

    try:
        import torch
        from transformers import AutoTokenizer, BitsAndBytesConfig, Qwen3_5ForCausalLM
        from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from finetune_service import load_dataset_text
        import trainer_common as tc
    except Exception as e:
        return fail(f"import failed: {type(e).__name__}: {e}")

    if not torch.cuda.is_available():
        return fail("CUDA is not available in this Python environment; the local trainer needs the GPU.")
    try:
        free_bytes, _total_bytes = torch.cuda.mem_get_info(0)
    except Exception as e:
        return fail(f"could not read GPU memory: {type(e).__name__}: {e}")
    free_mb = int(free_bytes // (1024 * 1024))
    if args.min_free_mb > 0:
        need_mb = int(args.min_free_mb)
    elif args.method == "lora":
        need_mb = 11000
    elif seq <= 2048:
        need_mb = 7500
    else:
        need_mb = 9500
    if free_mb < need_mb:
        return fail(f"GPU is short on free memory: {free_mb} MiB free, about {need_mb} MiB needed for "
                    f"{args.method} at {seq} tokens. Unload llama-swap models (or other GPU apps) and start again.")

    print(f"trainer start: base={base_dir} site_model={args.site_model or '-'} dataset={args.dataset} "
          f"seq={seq} method={args.method} rank={args.rank} lr={args.lr} batch={args.batch} "
          f"grad_accum={args.grad_accum} steps={args.steps} step0={args.step} session={session} "
          f"free_mb={free_mb}", flush=True)

    try:
        examples = load_dataset_text(args.dataset)
        tokenizer = AutoTokenizer.from_pretrained(str(base_dir), local_files_only=True)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        chunks = build_chunks(examples, tokenizer, seq)
        if not chunks:
            return fail("dataset has no usable text tokens for this context length")
        print(f"dataset: examples={len(examples)} chunks={len(chunks)} seq={seq} "
              f"trainable_tokens_per_epoch={sum(len(c) for c in chunks)}", flush=True)
        torch.manual_seed(args.seed)
        if args.method == "qlora":
            bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                     bnb_4bit_compute_dtype=torch.bfloat16,
                                     bnb_4bit_use_double_quant=True)
            model = Qwen3_5ForCausalLM.from_pretrained(str(base_dir), quantization_config=bnb,
                                                       device_map={"": 0}, attn_implementation="sdpa",
                                                       use_kernels=False, local_files_only=True)
        else:
            model = Qwen3_5ForCausalLM.from_pretrained(str(base_dir), dtype=torch.bfloat16,
                                                       device_map={"": 0}, attn_implementation="sdpa",
                                                       use_kernels=False, local_files_only=True)
        model.config.use_cache = False
        if args.method == "qlora":
            model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True,
                                                    activation_checkpointing_kwargs={"use_reentrant": False})
        else:
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
            model.enable_input_require_grads()
        lora = LoraConfig(task_type="CAUSAL_LM", r=int(args.rank), lora_alpha=int(args.rank) * 2,
                          lora_dropout=0.05, bias="none", target_modules=TARGET_MODULES)
        model = get_peft_model(model, lora)
        inner = getattr(getattr(model, "base_model", None), "model", None)
        backbone = getattr(inner, "model", None)
        lm_head = getattr(inner, "lm_head", None)
        chunked_ok = bool(int(args.loss_chunk) > 0 and backbone is not None and lm_head is not None
                          and hasattr(lm_head, "weight"))
        n4 = sum(1 for m in model.modules() if type(m).__name__ in ("Linear4bit", "Params4bit"))
        trainable = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
        for _n, p in trainable:
            p.data = p.data.to(torch.float32)
        trainable_count = sum(p.numel() for _n, p in trainable)
        print(f"model loaded: trainable_params={trainable_count} tensors={len(trainable)} "
              f"loaded_vram_mb={int(torch.cuda.memory_allocated(0) // (1024 * 1024))} "
              f"method={args.method} 4bit_modules={n4} loss_chunk={int(args.loss_chunk) if chunked_ok else 0}", flush=True)
        if trainable_count <= 0:
            return fail("no trainable LoRA parameters were attached; check target modules")
        if args.method == "qlora" and n4 == 0:
            return fail("the base did not load as a 4-bit model (no Linear4bit modules); bitsandbytes quantization failed.")
        optimizer = torch.optim.AdamW([p for _n, p in trainable], lr=float(args.lr), betas=(0.9, 0.999),
                                      weight_decay=0.0, foreach=False)

        # Held-out loss: same rows, tokenizer, scorer and settings before and after training.
        eval_examples, eval_chunks, eval_seq, eval_disjoint = [], [], min(seq, 1024), None
        eval_path = Path(args.eval_data) if args.eval_data and str(args.eval_data).strip() else None

        def eval_loss():
            if not eval_chunks:
                return None
            was_training = model.training
            model.eval()
            total_sum, total_n = 0.0, 0
            with torch.no_grad():
                for ch in eval_chunks:
                    ids = torch.tensor([ch], dtype=torch.long, device="cuda")
                    attn = torch.ones_like(ids)
                    out = model(input_ids=ids, attention_mask=attn, labels=ids)
                    n_tok = max(1, len(ch) - 1)
                    total_sum += float(out.loss.detach().float().item()) * n_tok
                    total_n += n_tok
                    del ids, attn, out
            if was_training:
                model.train()
            return round(total_sum / max(1, total_n), 4)

        if eval_path is not None:
            if not eval_path.is_file():
                return fail(f"eval data file not found: {eval_path}", 0)
            eval_examples = load_dataset_text(eval_path)
            try:
                eval_disjoint = tc.verify_eval_disjoint(examples, eval_examples)
                split_info = tc.read_json(run_dir / "split.json", {}) or {}
                if isinstance(split_info.get("train_row_ids"), list) and isinstance(split_info.get("eval_row_ids"), list):
                    shared_ids = set(split_info["train_row_ids"]) & set(split_info["eval_row_ids"])
                    if shared_ids:
                        raise ValueError(f"held-out row id overlap: {len(shared_ids)}")
                    eval_disjoint["row_id_check"] = {"overlap_row_ids": 0,
                                                       "train_ids": len(split_info["train_row_ids"]),
                                                       "eval_ids": len(split_info["eval_row_ids"])}
            except Exception as e:
                return fail(f"held-out disjoint check failed: {e}", 0)
            if eval_seq != seq:
                eval_chunks = build_chunks([x[:eval_seq * 4] for x in eval_examples], tokenizer, eval_seq)
            else:
                eval_chunks = build_chunks(eval_examples, tokenizer, eval_seq)
            print(f"heldout eval: rows={len(eval_examples)} chunks={len(eval_chunks)} seq={eval_seq} "
                  f"overlap_row_ids=0 overlap_content_sha256=0", flush=True)
        eval_before = eval_loss() if eval_chunks else None
        start_step = int(args.step or 0)
        data_pos = 0
        if resume_path is not None:
            try:
                ckpt = torch.load(str(resume_path), map_location="cpu", weights_only=False)
            except Exception as e:
                return fail(f"could not read resume checkpoint {resume_path.name}: {type(e).__name__}: {e}")
            saved = ckpt.get("trainable") or {}
            missing = model.load_state_dict(saved, strict=False)
            missing_keys = [k for k in saved if k not in model.state_dict()]
            if missing_keys:
                return fail(f"resume checkpoint does not match this model ({len(missing_keys)} unknown keys)")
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

        # Deterministic order per epoch: shuffle chunk indices with a seeded generator.
        g = torch.Generator().manual_seed(args.seed)
        order = torch.randperm(len(chunks), generator=g).tolist()
        warmup = max(1, int(0.03 * args.steps))
        last_checkpoint = init_progress.get("last_checkpoint")

        pad_id = int(tokenizer.pad_token_id if tokenizer.pad_token_id is not None else 0)
        loss_chunk = max(16, int(args.loss_chunk)) if chunked_ok else 0
        lm_weight = lm_head.weight if chunked_ok else None

        def batch_tokens():
            nonlocal data_pos
            rows = []
            for _ in range(max(1, int(args.batch))):
                rows.append(chunks[order[data_pos % len(order)]])
                data_pos += 1
            width = max(len(r) for r in rows)
            ids = torch.full((len(rows), width), pad_id, dtype=torch.long)
            lab = torch.full((len(rows), width), -100, dtype=torch.long)
            attn = torch.zeros((len(rows), width), dtype=torch.long)
            for i, r in enumerate(rows):
                ids[i, :len(r)] = torch.tensor(r, dtype=torch.long)
                lab[i, :len(r)] = torch.tensor(r, dtype=torch.long)
                attn[i, :len(r)] = 1
            return ids.to("cuda"), attn.to("cuda"), lab.to("cuda")

        def chunked_backward(ids, attn, lab, accum):
            """Cross-entropy in sequence slices: one backward through the backbone.

            Hidden states come from the backbone (no logits kept for the full
            sequence). For each slice the softmax is built under no_grad and the
            gradient of the summed cross-entropy is written into a small float32
            buffer; one backward on the hidden states then frees the whole graph.
            Returns the mean loss for this micro-batch.
            """
            hidden = backbone(input_ids=ids, attention_mask=attn, use_cache=False).last_hidden_state
            if not hidden.requires_grad:
                raise RuntimeError("backbone output has no gradient; gradient checkpointing hook is missing")
            width = ids.shape[1]
            d_hidden = torch.zeros(hidden.shape, dtype=torch.float32, device=hidden.device)
            n_valid, loss_sum = 0, 0.0
            with torch.no_grad():
                for s in range(0, width - 1, loss_chunk):
                    e = min(s + loss_chunk, width - 1)
                    h_s = hidden[:, s:e, :].detach()
                    logits = torch.nn.functional.linear(h_s, lm_weight).float()
                    tgt = lab[:, s + 1:e + 1]
                    valid = tgt != -100
                    nv = int(valid.sum().item())
                    if nv == 0:
                        continue
                    n_valid += nv
                    loss_sum += float(torch.nn.functional.cross_entropy(
                        logits.reshape(-1, logits.size(-1)), tgt.reshape(-1),
                        ignore_index=-100, reduction="sum").item())
                    # d(CE sum)/d(logits): softmax - onehot on valid rows, 0 on ignored rows.
                    # In-place softmax (no second full slice tensor).
                    logits.exp_()
                    logits.div_(logits.sum(dim=-1, keepdim=True))
                    logits.mul_(valid.unsqueeze(-1))
                    logits.scatter_add_(-1, tgt.clamp(min=0).unsqueeze(-1),
                                        valid.unsqueeze(-1).to(logits.dtype).neg())
                    d_hidden[:, s:e, :] += torch.matmul(logits.to(hidden.dtype), lm_weight).float()
                    del logits
            if n_valid == 0:
                return None
            torch.autograd.backward(hidden, grad_tensors=(d_hidden * (1.0 / (n_valid * accum))).to(hidden.dtype))
            return loss_sum / n_valid

        def current_lr(step):
            if step < warmup:
                return float(args.lr) * (step + 1) / warmup
            frac = (step - warmup) / max(1, args.steps - warmup)
            return float(args.lr) * max(0.1, 1.0 - frac)

        def save_checkpoint(step, loss, elapsed, reason):
            nonlocal last_checkpoint
            doc = {
                "format": "bubba-finetune-trainer-checkpoint-v1",
                "run_id": run_dir.name, "session": session, "step": int(step), "target_steps": int(args.steps),
                "method": args.method, "base": str(base_dir), "rank": int(args.rank), "alpha": int(args.rank) * 2,
                "lr": float(args.lr), "batch": int(args.batch), "grad_accum": int(args.grad_accum),
                "seq": int(seq), "seed": int(args.seed), "data_pos": int(data_pos), "reason": reason,
                "loss": loss, "created": now_iso(),
                "trainable": {n: p.detach().to("cpu") for n, p in trainable},
                "optimizer": optimizer.state_dict(),
                "rng_cpu": torch.get_rng_state(),
            }
            name = f"checkpoint_s{session:02d}_{int(step):05d}.pt"
            path = ckdir / name
            tmp = path.with_name(path.name + f".tmp{os.getpid()}")
            torch.save(doc, str(tmp))
            os.replace(tmp, path)
            last_checkpoint = name
            # Keep only the newest N checkpoints (the new one is safely on disk).
            keep = max(1, int(args.keep_checkpoints))
            cks = sorted(p for p in ckdir.glob("checkpoint_s*_*.pt") if p.is_file())
            for old in cks[:-keep]:
                try:
                    old.unlink()
                except OSError:
                    pass
            print(f"checkpoint saved: {name} reason={reason} step={step}", flush=True)
            return name

        def vram_snapshot():
            try:
                alloc = int(torch.cuda.max_memory_allocated(0) // (1024 * 1024))
                resv = int(torch.cuda.max_memory_reserved(0) // (1024 * 1024))
                free_now, total = torch.cuda.mem_get_info(0)
                used = int((total - free_now) // (1024 * 1024))
                return {"peak_alloc_mb": alloc, "peak_reserved_mb": resv, "device_used_mb": used}
            except Exception:
                return None

        torch.cuda.reset_peak_memory_stats(0)
        model.train()
        step = start_step
        loss_val = None
        step_times = []
        print(f"training loop: step {step + 1}..{args.steps}, lr warmup {warmup} steps", flush=True)
        while step < args.steps:
            next_step = step + 1
            step_t0 = time.perf_counter()
            cur_lr = current_lr(step)
            for group in optimizer.param_groups:
                group["lr"] = cur_lr
            optimizer.zero_grad(set_to_none=True)
            acc_loss = 0.0
            micro_total = max(1, int(args.grad_accum))
            pos_before_step = data_pos
            control_hit = None
            try:
                for micro in range(micro_total):
                    # Pause/stop is checked between micro-batches, so a slow step never
                    # outlasts the worker grace time and gradients of a half step are dropped.
                    ctrl = read_json(control_path, {}) or {}
                    ctrl_action = str(ctrl.get("action") or "").strip().lower()
                    if ctrl_action in ("pause", "stop"):
                        control_hit = "paused" if ctrl_action == "pause" else "stopped"
                        break
                    ids, attn, lab = batch_tokens()
                    if loss_chunk:
                        mb_loss = chunked_backward(ids, attn, lab, micro_total)
                        if mb_loss is None:
                            return fail(f"no trainable tokens in the batch at step {next_step}; the dataset is too small for seq {seq}.", step)
                        acc_loss += mb_loss / float(micro_total)
                    else:
                        out = model(input_ids=ids, attention_mask=attn, labels=lab)
                        loss = out.loss / float(micro_total)
                        loss.backward()
                        acc_loss += float(loss.detach().float().item())
                    del ids, attn, lab
                if control_hit is None:
                    torch.nn.utils.clip_grad_norm_([p for _n, p in trainable], 1.0)
                    optimizer.step()
            except torch.OutOfMemoryError as e:
                torch.cuda.empty_cache()
                return fail(f"CUDA out of memory at step {next_step} (seq {seq}, batch {args.batch}): {e}", step)
            if control_hit is not None:
                optimizer.zero_grad(set_to_none=True)
                data_pos = pos_before_step
                elapsed = elapsed0 + (time.perf_counter() - started)
                vram = vram_snapshot()
                saved = last_checkpoint
                if step > 0:
                    saved = save_checkpoint(step, loss_val, elapsed, control_hit)
                msg = (f"Paused at step {step} (checkpoint saved)" if control_hit == "paused"
                       else f"Stopped cleanly at step {step} (checkpoint saved)")
                write_progress(control_hit, step, loss_val, elapsed, msg, saved, vram)
                print(f"TRAINER_{control_hit.upper()} step={step} checkpoint={saved}", flush=True)
                return 0
            step = next_step
            loss_val = round(acc_loss, 4)
            elapsed = elapsed0 + (time.perf_counter() - started)
            vram = vram_snapshot()
            step_s = round(time.perf_counter() - step_t0, 3)
            step_times.append(step_s)
            timing = {"last_step_time_s": step_s,
                      "avg_step_time_s": round(sum(step_times) / len(step_times), 3),
                      "measured_steps": len(step_times), "first_step_started": start_step < args.steps}
            print(f"step={step} loss={loss_val} lr={cur_lr:.7f} elapsed_s={elapsed:.1f} "
                  f"step_s={step_s} peak_alloc_mb={vram['peak_alloc_mb'] if vram else -1}", flush=True)
            control = read_json(control_path, {}) or {}
            action = str(control.get("action") or "").strip().lower()
            if action in ("pause", "stop"):
                state = "paused" if action == "pause" else "stopped"
                saved = save_checkpoint(step, loss_val, elapsed, state)
                msg = (f"Paused at step {step} (checkpoint saved)" if state == "paused"
                       else f"Stopped cleanly at step {step} (checkpoint saved)")
                write_progress(state, step, loss_val, elapsed, msg, saved, vram)
                print(f"TRAINER_{state.upper()} step={step} checkpoint={saved}", flush=True)
                return 0
            if step % max(1, int(args.checkpoint_every)) == 0 and step < args.steps:
                saved = save_checkpoint(step, loss_val, elapsed, "step")
                write_progress("running", step, loss_val, elapsed, f"Step {step} of {args.steps}", saved, vram, extra=timing)
            elif step == args.steps:
                saved = save_checkpoint(step, loss_val, elapsed, "final")
                adir = ckdir / "adapter_final"
                adir.mkdir(parents=True, exist_ok=True)
                model.save_pretrained(str(adir))
                tokenizer.save_pretrained(str(adir))
                extra_done = dict(timing)
                if eval_chunks:
                    eval_after = eval_loss()
                    # eval_before is measured before the resume checkpoint is loaded, so it is always the base model.
                    hm = tc.heldout_labels("Base model before training (held-out loss)",
                                           "After training, LoRA weights merged into base weights (held-out loss; before GGUF quantization)",
                                           None, 0)
                    hdoc = {
                        "format": "bubba-heldout-eval-v1", "target": "main_4b", "updated": now_iso(),
                        "before_loss": eval_before, "after_loss": eval_after,
                        "train_loss": loss_val, "rows": len(eval_examples), "tokens": int(sum(len(c) for c in eval_chunks)),
                        "scorer": ("mean token cross-entropy loss on held-out rows (same loss as training; "
                                   f"sequence cap {eval_seq})"),
                        "settings": {"base": str(base_dir), "rank": int(args.rank), "lr": float(args.lr),
                                     "batch": int(args.batch), "grad_accum": int(args.grad_accum),
                                     "seq": int(seq), "eval_seq": int(eval_seq), "seed": int(args.seed),
                                     "steps": int(args.steps), "method": args.method},
                        "before_kind": hm["before_kind"], "before_resumed": hm["before_resumed"],
                        "before_step": hm["before_step"], "before_session": tc.session_of(run_dir),
                        "before_label": hm["before_label"], "after_label": hm["after_label"],
                        "disjoint_check": eval_disjoint,
                        "labels": {"before_loss": hm["before_label"],
                                   "after_loss": hm["after_label"],
                                   "train_loss": "Training loss (last step, training split only; not held-out)"},
                    }
                    tc.write_heldout_eval(run_dir, hdoc)
                    extra_done["heldout_status"] = "measured"
                write_progress("completed", step, loss_val, elapsed, f"Completed {args.steps} steps", saved, vram, extra=extra_done)
            else:
                write_progress("running", step, loss_val, elapsed, f"Step {step} of {args.steps}", last_checkpoint, vram, extra=timing)
        vram = vram_snapshot() or {}
        summary = {"ok": True, "state": "completed", "steps": step, "final_loss": loss_val,
                   "session": session, "adapter": str(ckdir / "adapter_final"),
                   "peak_alloc_mb": vram.get("peak_alloc_mb"), "peak_reserved_mb": vram.get("peak_reserved_mb"),
                   "device_used_mb": vram.get("device_used_mb")}
        print("TRAINER_DONE " + json.dumps(summary), flush=True)
        return 0
    except KeyboardInterrupt:
        try:
            state = "paused"
            progress = read_json(progress_path, {}) or {}
            print("TRAINER_INTERRUPTED", file=sys.stderr, flush=True)
            atomic_json(progress_path, dict(progress, state="paused", updated=now_iso(),
                                            message="Trainer process was interrupted."))
        except Exception:
            pass
        return 130
    except Exception as e:
        tb = traceback.format_exc(limit=4)
        return fail(f"trainer error: {type(e).__name__}: {e}", extra={"traceback_tail": tb[-1200:]})


if __name__ == "__main__":
    sys.exit(main())
