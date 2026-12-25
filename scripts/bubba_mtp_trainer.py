#!/usr/bin/env python3
"""Bubba MTP head trainer: fine-tune only the multi-token-prediction head of Qwen3.5-4B.

The 15 MTP tensors live inside the 4B base safetensors (`mtp.fc.weight`,
`mtp.pre_fc_norm_embedding.weight`, `mtp.pre_fc_norm_hidden.weight`,
`mtp.layers.0.*` and `mtp.norm.weight`). They are separable from the base on
this PC: the base runs frozen in 4-bit on the GPU (3 GB), and this trainer
builds the small `Qwen3_5MTPHead` module from those 15 tensors and trains only
it in bf16/fp32 with AdamW. The language model, the embedding table and the
shared lm_head are not trained.

MTP loss (the Qwen3.5 native wiring, confirmed against vLLM's qwen3_5_mtp.py
and lmdeploy's qwen3_5_mtp.py):
    h_t     = main model hidden state at position t (after its final norm)
    e       = pre_fc_norm_embedding(embed(x[t+1]))
    h       = pre_fc_norm_hidden(h_t)
    y       = fc(cat([e, h], dim=-1))          # embedding first, hidden second
    y       = mtp.layers.0(y, position t)      # one full-attention Qwen3.5 layer
    y       = mtp.norm(y)
    logits  = lm_head(y)                       # shared with the main model
    target  = x[t+2]
Older notes (report 49) said our loop had no MTP auxiliary loss yet; this
trainer adds it with teacher forcing over packed text chunks.

Started by scripts/finetune_worker.py through `target_trainer_commands.mtp_4b`
in config/finetune.json (the owner starts every run from the website).

Same contract as scripts/bubba_trainer.py: progress.json each step,
control.json pause/stop between micro-batches (saves and exits 0), resumable
.pt checkpoints (head weights + optimizer + RNG + data position), output folder
`adapter_final` with `mtp_head.safetensors` and `mtp_head.json` at completion.
`--check` validates the base and the dataset and exits without importing torch
(light, no GPU, no model load). This script never writes run.json and never
starts a run by itself.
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

MTP_PREFIX = "mtp."
MTP_EXPECTED = 15  # fc + 2 pre norms + 11 layer tensors + final norm (Qwen3.5-4B: 1 MTP layer)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Bubba MTP head trainer (only the mtp.* tensors, base frozen)")
    ap.add_argument("--base", required=True, help="Hugging Face safetensors folder of the Qwen3.5 base")
    ap.add_argument("--dataset", required=True, help="text/chat dataset from the website")
    ap.add_argument("--context", type=int, default=1024, help="context from the website (tokens)")
    ap.add_argument("--max-seq", type=int, default=2048, help="training sequence cap (tokens)")
    ap.add_argument("--lr", type=float, default=0.0002)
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
    ap.add_argument("--loss-chunk", type=int, default=256)
    ap.add_argument("--min-free-mb", type=int, default=0)
    ap.add_argument("--check", action="store_true", help="validate base and dataset only; no torch, no GPU")
    ap.add_argument("--eval-data", default="", help="held-out rows to measure base and after MTP loss on")
    return ap.parse_args(argv)


def index_keys(base_dir):
    """All tensor names of the base from the safetensors index or file headers (stdlib only)."""
    import struct
    base_dir = Path(base_dir)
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
    return keys


def inspect_base(base_dir):
    """Check the base folder and which projector/MTP tensors it has (no torch, no load)."""
    base_dir = Path(base_dir)
    if not base_dir.is_dir() or not (base_dir / "config.json").is_file():
        raise ValueError(f"base weights folder not found or incomplete: {base_dir}")
    if not any(base_dir.glob("*.safetensors")):
        raise ValueError(f"base folder has no safetensors files: {base_dir}")
    keys = index_keys(base_dir)
    return keys


def main(argv=None):
    args = parse_args(argv)
    run_dir = Path(args.run_dir).resolve()
    ckdir = Path(args.checkpoint_dir).resolve()
    ckdir.mkdir(parents=True, exist_ok=True)
    out_dir = Path(args.output_dir).resolve() if args.output_dir else (ckdir / "adapter_final")
    base_dir = Path(args.base)
    session = tc.session_of(run_dir)
    seq = max(128, min(int(args.context or 1024), int(args.max_seq or 2048)))
    started = time.perf_counter()
    prog = tc.Progress(run_dir, args.steps, session, started)

    def fail(message, step=0, extra=None):
        return prog.fail(message, step=step, extra=extra)

    try:
        keys = inspect_base(base_dir)
    except ValueError as e:
        return fail(str(e))
    mtp_keys = sorted(k for k in keys if k.startswith(MTP_PREFIX))
    if len(mtp_keys) != MTP_EXPECTED:
        return fail(f"base has {len(mtp_keys)} mtp.* tensors, expected {MTP_EXPECTED} for the Qwen3.5 MTP head; "
                    f"this base cannot be trained by the MTP head trainer. Base: {base_dir}")
    try:
        examples = tc.load_text_examples(args.dataset)
    except Exception as e:
        return fail(f"dataset error: {e}")
    if not 1 <= int(args.steps) <= 100000:
        return fail(f"steps out of range: {args.steps}")
    if args.check:
        print(json.dumps({"ok": True, "check": True, "target": "mtp_4b", "base": str(base_dir),
                          "dataset": str(args.dataset), "examples": len(examples), "seq": seq,
                          "max_seq": 2048, "mtp_tensors": len(mtp_keys),
                          "trainable": "mtp.* only (15 tensors); base frozen in 4-bit"}, indent=2))
        return 0

    resume_path = Path(args.resume).expanduser() if args.resume and str(args.resume).strip() else None
    if resume_path is not None and not resume_path.is_file():
        return fail(f"resume checkpoint not found: {resume_path}")

    try:
        import torch
        from safetensors import safe_open
        from transformers import AutoTokenizer, BitsAndBytesConfig, Qwen3_5ForCausalLM
        from transformers.masking_utils import create_causal_mask
        from transformers.models.qwen3_5.configuration_qwen3_5 import Qwen3_5TextConfig
        from transformers.models.qwen3_5.modeling_qwen3_5 import (Qwen3_5DecoderLayer, Qwen3_5RMSNorm)
    except Exception as e:
        return fail(f"import failed: {type(e).__name__}: {e}")

    if not torch.cuda.is_available():
        return fail("CUDA is not available in this Python environment; the local trainer needs the GPU.")
    try:
        free_bytes, _total = torch.cuda.mem_get_info(0)
    except Exception as e:
        return fail(f"could not read GPU memory: {type(e).__name__}: {e}")
    free_mb = int(free_bytes // (1024 * 1024))
    need_mb = int(args.min_free_mb) if args.min_free_mb > 0 else 4500
    if free_mb < need_mb:
        return fail(f"GPU is short on free memory: {free_mb} MiB free, about {need_mb} MiB needed for the MTP "
                    f"head run (4-bit frozen base plus the head). Unload llama-swap models (or other GPU apps) "
                    f"and start again.")

    print(f"mtp trainer start: base={base_dir} dataset={args.dataset} seq={seq} lr={args.lr} batch={args.batch} "
          f"grad_accum={args.grad_accum} steps={args.steps} step0={args.step} session={session} "
          f"free_mb={free_mb} examples={len(examples)} mtp_tensors={len(mtp_keys)}", flush=True)

    try:
        tokenizer = AutoTokenizer.from_pretrained(str(base_dir), local_files_only=True)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        chunks = tc.build_token_chunks(examples, tokenizer, seq)
        if not chunks:
            return fail("dataset has no usable text tokens for this context length")
        print(f"dataset: examples={len(examples)} chunks={len(chunks)} seq={seq}", flush=True)
        eval_examples, eval_chunks, eval_seq, eval_disjoint = [], [], min(seq, 1024), None
        eval_path = Path(args.eval_data) if args.eval_data and str(args.eval_data).strip() else None
        if eval_path is not None:
            if not eval_path.is_file():
                return fail(f"eval data file not found: {eval_path}", 0)
            eval_examples = tc.load_text_examples(eval_path)
            try:
                eval_disjoint = tc.verify_eval_disjoint(examples, eval_examples)
                split_info = tc.read_json(run_dir / "split.json", {}) or {}
                if isinstance(split_info.get("train_row_ids"), list) and isinstance(split_info.get("eval_row_ids"), list):
                    if set(split_info["train_row_ids"]) & set(split_info["eval_row_ids"]):
                        raise ValueError("held-out row id overlap")
                    eval_disjoint["row_id_check"] = {"overlap_row_ids": 0}
            except Exception as e:
                return fail(f"held-out disjoint check failed: {e}", 0)
            eval_chunks = tc.build_token_chunks([x[:eval_seq * 4] for x in eval_examples], tokenizer, eval_seq)
            if not eval_chunks:
                return fail("held-out eval rows have no usable tokens", 0)
        torch.manual_seed(args.seed)
        bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                 bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True)
        causal = Qwen3_5ForCausalLM.from_pretrained(str(base_dir), quantization_config=bnb,
                                                    device_map={"": 0}, attn_implementation="sdpa",
                                                    use_kernels=False, local_files_only=True)
        causal.config.use_cache = False
        causal.eval()
        for p in causal.parameters():
            p.requires_grad_(False)
        # Qwen3_5ForCausalLM.model is the text model itself (Qwen3_5TextModel);
        # only Qwen3_5ForConditionalGeneration nests it under .language_model.
        backbone = causal.model
        text_model = backbone
        text_cfg = text_model.config
        lm_weight = causal.lm_head.weight.detach()
        embed_tokens = text_model.embed_tokens
        full_idx = next((i for i, t in enumerate(text_cfg.layer_types) if t == "full_attention"), 0)

        class MtpHead(torch.nn.Module):
            def __init__(self, cfg):
                super().__init__()
                self.pre_fc_norm_embedding = Qwen3_5RMSNorm(cfg.hidden_size, eps=cfg.rms_norm_eps)
                self.pre_fc_norm_hidden = Qwen3_5RMSNorm(cfg.hidden_size, eps=cfg.rms_norm_eps)
                self.fc = torch.nn.Linear(cfg.hidden_size * 2, cfg.hidden_size, bias=False)
                self.layer = Qwen3_5DecoderLayer(cfg, layer_idx=full_idx)
                self.norm = Qwen3_5RMSNorm(cfg.hidden_size, eps=cfg.rms_norm_eps)

            def forward(self, h_prev, embeds_next, position_embeddings, attention_mask, text_pos_ids):
                e = self.pre_fc_norm_embedding(embeds_next)
                h = self.pre_fc_norm_hidden(h_prev)
                # Trainable weights are fp32; the frozen layer stays bf16. Cast around
                # the trainable fc so both sides match their weight dtype.
                y = self.fc(torch.cat([e, h], dim=-1).to(self.fc.weight.dtype))
                y = y.to(embeds_next.dtype)
                y = self.layer(y, position_embeddings=position_embeddings, attention_mask=attention_mask,
                               position_ids=text_pos_ids, cache=None, use_cache=False)
                return self.norm(y)

        head = MtpHead(text_cfg).to(device="cuda", dtype=torch.bfloat16)
        loaded = {}
        for f in sorted(base_dir.glob("*.safetensors")):
            with safe_open(str(f), framework="pt", device="cpu") as fh:
                for k in fh.keys():
                    if k.startswith(MTP_PREFIX):
                        loaded[k] = fh.get_tensor(k)
        target_sd = head.state_dict()
        mapping = {}
        for k, v in loaded.items():
            sub = k[len(MTP_PREFIX):]
            if sub.startswith("layers.0."):
                sub = "layer." + sub[len("layers.0."):]
            mapping[sub] = v
        missing = [k for k in target_sd if k not in mapping]
        if missing:
            return fail(f"base is missing MTP head tensors: {missing[:5]}")
        head.load_state_dict({k: mapping[k] for k in target_sd}, strict=True)
        del loaded
        trainable = [(n, p) for n, p in head.named_parameters()]
        for _n, p in trainable:
            p.data = p.data.to(torch.float32)
        trainable_count = sum(p.numel() for _n, p in trainable)
        head.train()
        print(f"model loaded: 4bit_base_vram_mb={int(torch.cuda.memory_allocated(0) // (1024 * 1024))} "
              f"trainable_params={trainable_count} tensors={len(trainable)} "
              f"full_attention_layer_idx={full_idx}", flush=True)
        if trainable_count <= 0:
            return fail("the MTP head has no trainable parameters")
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
            sd = head.state_dict()
            unknown = [k for k in saved if k not in sd]
            if unknown:
                return fail(f"resume checkpoint does not match this MTP head ({len(unknown)} unknown keys)")
            head.load_state_dict({k: (saved[k] if k in saved else sd[k]) for k in sd}, strict=True)
            for _n, p in trainable:
                p.data = p.data.to(torch.float32)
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

        g = torch.Generator().manual_seed(args.seed)
        order = torch.randperm(len(chunks), generator=g).tolist()
        pad_id = int(tokenizer.pad_token_id if tokenizer.pad_token_id is not None else 0)
        loss_chunk = max(32, int(args.loss_chunk))
        warmup = max(1, int(0.03 * args.steps))

        def current_lr(step):
            if step < warmup:
                return float(args.lr) * (step + 1) / warmup
            frac = (step - warmup) / max(1, args.steps - warmup)
            return float(args.lr) * max(0.1, 1.0 - frac)

        def sample_batch():
            nonlocal data_pos
            rows = []
            for _ in range(max(1, int(args.batch))):
                rows.append(chunks[order[data_pos % len(order)]])
                data_pos += 1
            width = max(len(r) for r in rows)
            ids = torch.full((len(rows), width), pad_id, dtype=torch.long)
            attn = torch.zeros((len(rows), width), dtype=torch.long)
            for i, r in enumerate(rows):
                ids[i, :len(r)] = torch.tensor(r, dtype=torch.long)
                attn[i, :len(r)] = 1
            return ids.to("cuda"), attn.to("cuda")

        def mtp_micro_backward(ids, attn, micro_total):
            """Teacher-forced MTP loss: hidden t + embed(x[t+1]) -> predict x[t+2]."""
            with torch.no_grad():
                hs = text_model(input_ids=ids, attention_mask=attn, use_cache=False).last_hidden_state
            bsz, width = ids.shape
            if width < 4:
                return None, 0
            with torch.no_grad():
                embeds_next = embed_tokens(ids[:, 1:])
                pos = torch.arange(width, device=ids.device).view(1, 1, -1).expand(4, bsz, -1)
                head_h = hs[:, :-1]
                # Same split as Qwen3_5TextModel: row 0 is the text position ids,
                # rows 1..3 are the 3-axis mrope ids the rotary embedding expands to 3.
                pos_emb = text_model.rotary_emb(head_h, pos[1:, :, :-1])
                text_pos_ids = pos[0, :, :-1]
                mask = create_causal_mask(config=text_cfg, inputs_embeds=head_h,
                                          attention_mask=attn[:, :-1], cache=None,
                                          position_ids=text_pos_ids)
            y = head(hs[:, :-1], embeds_next, pos_emb, mask, text_pos_ids)  # [B, S-1, D]
            y = y[:, :width - 2]  # positions t = 0 .. S-3
            tgt = ids[:, 2:]
            valid = (tgt != pad_id) & (attn[:, 2:] == 1)
            n_valid = int(valid.sum().item())
            if n_valid == 0:
                return None, 0
            tgt_masked = tgt.masked_fill(~valid, -100)
            loss_sum = 0.0
            for s in range(0, width - 2, loss_chunk):
                e = min(s + loss_chunk, width - 2)
                logits = torch.nn.functional.linear(y[:, s:e], lm_weight).float()
                ls = torch.nn.functional.cross_entropy(logits.reshape(-1, logits.size(-1)),
                                                       tgt_masked[:, s:e].reshape(-1),
                                                       ignore_index=-100, reduction="sum")
                # Every slice reads the same y graph, so keep it alive until the last slice.
                (ls / (n_valid * micro_total)).backward(retain_graph=(e < width - 2))
                loss_sum += float(ls.detach().item())
                del logits, ls
            return loss_sum / n_valid, n_valid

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
                "format": "bubba-mtp-trainer-checkpoint-v1", "run_id": run_dir.name, "session": session,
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
            save_file(tensors, str(out_dir / "mtp_head.safetensors"), metadata={"format": "bubba-mtp-head-v1"})
            meta = {"format": "bubba-mtp-head-v1", "target": "mtp_4b", "base": str(base_dir),
                    "tensors": sorted(tensors), "steps": int(step), "final_loss": loss,
                    "created": tc.now_iso(),
                    "note": "15 trained mtp.* tensors in bf16; merge them into a copy of the base safetensors "
                            "and convert with convert_hf_to_gguf.py --mtp (export plan)."}
            tc.atomic_json(out_dir / "mtp_head.json", meta)
            print(f"final MTP head saved: {out_dir / 'mtp_head.safetensors'} ({len(tensors)} tensors)", flush=True)

        def eval_loss():
            if not eval_chunks:
                return None
            total_sum, total_n = 0.0, 0
            head.eval()
            with torch.no_grad():
                for ch in eval_chunks:
                    ids = torch.tensor([ch], dtype=torch.long, device="cuda")
                    attn = torch.ones_like(ids)
                    width = ids.shape[1]
                    if width < 4:
                        continue
                    hs = text_model(input_ids=ids, attention_mask=attn, use_cache=False).last_hidden_state
                    embeds_next = embed_tokens(ids[:, 1:])
                    pos = torch.arange(width, device=ids.device).view(1, 1, -1).expand(4, 1, -1)
                    head_h = hs[:, :-1]
                    pos_emb = text_model.rotary_emb(head_h, pos[1:, :, :-1])
                    text_pos_ids = pos[0, :, :-1]
                    mask = create_causal_mask(config=text_cfg, inputs_embeds=head_h,
                                              attention_mask=attn[:, :-1], cache=None,
                                              position_ids=text_pos_ids)
                    y = head(head_h, embeds_next, pos_emb, mask, text_pos_ids)[:, :width - 2]
                    tgt = ids[:, 2:]
                    valid = (tgt != pad_id) & (attn[:, 2:] == 1)
                    nv = int(valid.sum().item())
                    if nv == 0:
                        continue
                    tgt_masked = tgt.masked_fill(~valid, -100)
                    for s in range(0, width - 2, loss_chunk):
                        e = min(s + loss_chunk, width - 2)
                        logits = torch.nn.functional.linear(y[:, s:e], lm_weight).float()
                        total_sum += float(torch.nn.functional.cross_entropy(
                            logits.reshape(-1, logits.size(-1)), tgt_masked[:, s:e].reshape(-1),
                            ignore_index=-100, reduction="sum").item())
                        del logits
                    total_n += nv
                    del ids, attn, hs, y
            head.train()
            return round(total_sum / max(1, total_n), 4)

        eval_before = eval_loss() if eval_chunks else None
        if eval_chunks:
            print(f"heldout eval: rows={len(eval_examples)} chunks={len(eval_chunks)} seq={eval_seq} "
                  f"before_loss={eval_before} overlap_row_ids=0 overlap_content_sha256=0", flush=True)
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
                    ids, attn = sample_batch()
                    mb_loss, _nv = mtp_micro_backward(ids, attn, micro_total)
                    del ids, attn
                    if mb_loss is None:
                        return fail(f"no trainable MTP target tokens in the batch at step {next_step}; "
                                    f"the dataset is too small for seq {seq}.", step)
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
                if eval_chunks:
                    eval_after = eval_loss()
                    hm = tc.heldout_labels("Base MTP head before training (held-out loss)",
                                           "After training, MTP head weights (held-out loss; merged into a copy of the base at export)",
                                           resume_path, start_step,
                                           after_resumed_label="After this session, MTP head weights (held-out loss; training started from the resumed checkpoint; merged into a copy of the base at export)")
                    tc.write_heldout_eval(run_dir, {
                        "format": "bubba-heldout-eval-v1", "target": "mtp_4b", "updated": tc.now_iso(),
                        "before_loss": eval_before, "after_loss": eval_after,
                        "train_loss": loss_val, "rows": len(eval_examples),
                        "tokens": int(sum(len(c) for c in eval_chunks)),
                        "scorer": ("mean MTP head token cross-entropy loss on held-out rows (same loss as training; "
                                   f"sequence cap {eval_seq})"),
                        "settings": {"base": str(base_dir), "lr": float(args.lr), "batch": int(args.batch),
                                     "grad_accum": int(args.grad_accum), "seq": int(seq), "eval_seq": int(eval_seq),
                                     "seed": int(args.seed), "steps": int(args.steps)},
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
        summary = {"ok": True, "state": "completed", "target": "mtp_4b", "steps": step,
                   "final_loss": loss_val, "session": session, "adapter": str(out_dir),
                   "mtp_head": str(out_dir / "mtp_head.safetensors"),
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
