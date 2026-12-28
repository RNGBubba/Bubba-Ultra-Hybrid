#!/usr/bin/env python3
r"""Small GGUF header reader and folder scan for user models (pass 131a).

Standard library only. No model is loaded and no tensor data is read: only the
GGUF header (magic, version, metadata key/value pairs and tensor shapes) is read
from disk. Paths with spaces and long Windows paths work (a \\?\ prefix is added
when a path is too long for the normal Windows limit).

Public functions:
  read_header(path) -> dict with architecture, context_length, block_count,
      head_count, head_count_kv, embedding_length, file_type, quant, params,
      vision, is_mmproj, split info and metadata keys.
  is_vision_path(path) -> True when the file name or architecture says vision.
  resolve_first_shard(path) -> the first shard of a split GGUF set.
  scan_folder(folder) -> preview rows for every chat model found recursively,
      first shard only, mmproj paired with its model, de-duped by resolved path.
"""
import hashlib
import os
import re
import struct
from pathlib import Path

MAGIC = b"GGUF"
SPLIT_RE = re.compile(r"^(.*)-(\d{5})-of-(\d{5})$")
MMPROJ_RE = re.compile(r"mmproj", re.IGNORECASE)

# GGUF metadata value types
T_UINT8, T_INT8, T_UINT16, T_INT16, T_UINT32, T_INT32 = 0, 1, 2, 3, 4, 5
T_FLOAT32, T_BOOL, T_STRING, T_ARRAY = 6, 7, 8, 9
T_UINT64, T_INT64, T_FLOAT64 = 10, 11, 12
FIXED_SIZE = {
    T_UINT8: 1, T_INT8: 1, T_UINT16: 2, T_INT16: 2, T_UINT32: 4, T_INT32: 4,
    T_FLOAT32: 4, T_BOOL: 1, T_UINT64: 8, T_INT64: 8, T_FLOAT64: 8,
}
FIXED_FMT = {
    T_UINT8: "<B", T_INT8: "<b", T_UINT16: "<H", T_INT16: "<h",
    T_UINT32: "<I", T_INT32: "<i", T_FLOAT32: "<f", T_BOOL: "<B",
    T_UINT64: "<Q", T_INT64: "<q", T_FLOAT64: "<d",
}
VALUE_TYPE_NAMES = {
    0: "uint8", 1: "int8", 2: "uint16", 3: "int16", 4: "uint32", 5: "int32",
    6: "float32", 7: "bool", 8: "string", 9: "array", 10: "uint64",
    11: "int64", 12: "float64",
}

# llama.cpp LLAMA_FTYPE values to short quant names
FILE_TYPES = {
    0: "F32", 1: "F16", 2: "Q4_0", 3: "Q4_1", 7: "Q8_0", 8: "Q5_0", 9: "Q5_1",
    10: "Q2_K", 11: "Q3_K_S", 12: "Q3_K_M", 13: "Q3_K_L", 14: "Q4_K_S",
    15: "Q4_K_M", 16: "Q5_K_S", 17: "Q5_K_M", 18: "Q6_K", 19: "IQ2_XXS",
    20: "IQ2_XS", 21: "Q2_K_S", 22: "IQ3_XS", 23: "IQ3_XXS", 24: "IQ1_S",
    25: "IQ4_NL", 26: "IQ3_S", 27: "IQ3_M", 28: "IQ2_S", 29: "IQ2_M",
    30: "IQ4_XS", 31: "IQ1_M", 32: "BF16", 33: "Q4_0_4_4", 34: "Q4_0_4_8",
    35: "Q4_0_8_8", 36: "Q4_1_4_4", 37: "Q4_1_4_8", 38: "Q4_1_8_8",
    39: "TQ1_0", 40: "TQ2_0", 41: "IQ4_NL_4_4", 42: "IQ4_NL_4_8",
    43: "IQ4_NL_8_8", 44: "MXFP4_MOE",
}
VISION_ARCHS = ("clip", "mtmd")
MAX_KEY_CHARS = 256


def long_path(path):
    """Return an OS path string that opens long Windows paths too."""
    s = str(path)
    if os.name != "nt":
        return s
    if s.startswith("\\\\?\\"):
        return s
    p = os.path.abspath(s)
    if len(p) >= 240 and len(p) >= 3 and p[1] == ":":
        return "\\\\?\\" + p.replace("/", "\\")
    return s


def short_display(path):
    s = str(path)
    if s.startswith("\\\\?\\"):
        s = s[4:]
    return s


def split_info(path):
    """Parse a split shard name like model-00001-of-00004.gguf."""
    p = Path(str(path))
    stem = p.stem
    m = SPLIT_RE.match(stem)
    if not m:
        return {"is_split": False, "base": stem, "index": None, "total": None}
    return {"is_split": True, "base": m.group(1), "index": int(m.group(2)),
            "total": int(m.group(3))}


def first_shard_path(path):
    """Given any shard, return the path of shard 1 in the same folder."""
    info = split_info(path)
    if not info["is_split"] or info["index"] == 1:
        return Path(str(path))
    p = Path(str(path))
    cand = p.with_name(f"{info['base']}-00001-of-{info['total']:05d}{p.suffix}")
    return cand if cand.is_file() else p


def is_mmproj_name(path):
    return bool(MMPROJ_RE.search(Path(str(path)).name))


def is_vision_path(path):
    """Vision projector by file name first, then GGUF architecture clip/mtmd."""
    if is_mmproj_name(path):
        return True
    h = read_header(path)
    arch = str(h.get("architecture") or "").lower()
    return arch in VISION_ARCHS


class _Stream:
    def __init__(self, f):
        self.f = f

    def read(self, n):
        b = self.f.read(n)
        if len(b) != n:
            raise ValueError("unexpected end of file in GGUF header")
        return b

    def skip(self, n):
        if n < 0:
            raise ValueError("negative skip in GGUF header")
        try:
            self.f.seek(n, os.SEEK_CUR)
        except Exception:
            self.f.read(n)

    def u32(self):
        return struct.unpack("<I", self.read(4))[0]

    def u64(self):
        return struct.unpack("<Q", self.read(8))[0]

    def string(self):
        n = self.u64()
        if n > 64 * 1024 * 1024:
            raise ValueError("GGUF string too long")
        return self.read(n).decode("utf-8", errors="replace")


def _read_value(st, vtype, keep=True):
    """Read one metadata value. Large arrays are skipped and returned as None."""
    if vtype in FIXED_SIZE:
        raw = st.read(FIXED_SIZE[vtype])
        if not keep:
            return None
        v = struct.unpack(FIXED_FMT[vtype], raw)[0]
        if vtype == T_BOOL:
            return bool(v)
        return v
    if vtype == T_STRING:
        s = st.string()
        return s if keep else None
    if vtype == T_ARRAY:
        etype = st.u32()
        count = st.u64()
        if etype in FIXED_SIZE:
            total = count * FIXED_SIZE[etype]
            if keep and total <= 64 * 1024:
                vals = []
                for _ in range(int(count)):
                    vals.append(_read_value(st, etype, True))
                return vals
            st.skip(total)
            return None
        if etype == T_STRING:
            # Walk string lengths and seek, so big tokenizer lists stay cheap.
            vals = [] if (keep and count <= 32) else None
            for i in range(int(count)):
                n = st.u64()
                if vals is not None:
                    if n > 1024 * 1024:
                        vals = None
                    else:
                        vals.append(st.read(n).decode("utf-8", errors="replace"))
                        continue
                st.skip(n)
            return vals
        if etype == T_ARRAY:
            vals = []
            for _ in range(int(count)):
                vals.append(_read_value(st, T_ARRAY, keep and len(vals) < 32))
            return vals if keep else None
        raise ValueError(f"unknown GGUF array element type {etype}")
    raise ValueError(f"unknown GGUF value type {vtype}")


def _wanted_key(key):
    if key in ("general.architecture", "general.name", "general.file_type",
               "general.parameter_count", "general.quantization_version"):
        return True
    tail = key.rsplit(".", 1)[-1]
    return tail in ("context_length", "block_count", "head_count", "head_count_kv",
                    "embedding_length", "vocab_size", "feed_forward_length",
                    "attention.head_count", "attention.head_count_kv",
                    "expert_count", "expert_used_count")


def read_header(path):
    """Read one GGUF header. Returns a dict; ok is False with error on trouble."""
    p = Path(str(path))
    out = {
        "ok": False, "path": short_display(p), "size_bytes": None, "size_gb": None,
        "version": None, "architecture": None, "name": None, "context_length": None,
        "block_count": None, "head_count": None, "head_count_kv": None,
        "embedding_length": None, "vocab_size": None, "file_type": None,
        "file_type_name": None, "quant": None, "params": None, "tensor_count": None,
        "is_split": False, "split_base": None, "split_index": None, "split_total": None,
        "shards": None, "is_mmproj": is_mmproj_name(p), "vision": False,
        "metadata_keys": [], "error": None,
    }
    si = split_info(p)
    try:
        st_info = os.stat(long_path(p))
        total_bytes = int(st_info.st_size)
        if si["is_split"]:
            shard_sum = 0
            shard_count = 0
            for idx in range(1, int(si["total"]) + 1):
                shard = p.with_name(f"{si['base']}-{idx:05d}-of-{int(si['total']):05d}{p.suffix}")
                try:
                    shard_sum += int(os.stat(long_path(shard)).st_size)
                    shard_count += 1
                except Exception:
                    shard_sum = 0
                    shard_count = 0
                    break
            if shard_count:
                total_bytes = shard_sum
                out["shards"] = shard_count
        out["size_bytes"] = total_bytes
        out["size_gb"] = round(total_bytes / (1024 ** 3), 3)
    except Exception:
        pass
    lines = None
    try:
        with open(long_path(p), "rb") as f:
            st = _Stream(f)
            magic = st.read(4)
            if magic != MAGIC:
                raise ValueError("not a GGUF file (magic is not GGUF)")
            version = st.u32()
            out["version"] = version
            if version not in (1, 2, 3):
                raise ValueError(f"unsupported GGUF version {version}")
            if version == 1:
                tensor_count = struct.unpack("<I", st.read(4))[0]
                kv_count = struct.unpack("<I", st.read(4))[0]
            else:
                tensor_count = st.u64()
                kv_count = st.u64()
            out["tensor_count"] = int(tensor_count)
            meta = {}
            keys = []
            for _ in range(int(kv_count)):
                key = st.string()
                vtype = st.u32()
                keep = _wanted_key(key)
                val = _read_value(st, vtype, keep)
                if len(keys) < 400:
                    keys.append(key)
                if keep and val is not None:
                    meta[key] = val
            out["metadata_keys"] = keys
            arch = meta.get("general.architecture")
            out["architecture"] = str(arch) if arch is not None else None
            out["name"] = meta.get("general.name")
            prefix = f"{arch}." if arch else ""
            def pick(tail):
                if prefix + tail in meta:
                    return meta[prefix + tail]
                for k, v in meta.items():
                    if k.endswith("." + tail):
                        return v
                return None
            for field, tail in (("context_length", "context_length"),
                                ("block_count", "block_count"),
                                ("head_count", "head_count"),
                                ("head_count_kv", "head_count_kv"),
                                ("embedding_length", "embedding_length"),
                                ("vocab_size", "vocab_size")):
                v = pick(tail)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    out[field] = int(v)
            ft = pick("file_type")
            if ft is None:
                ft = meta.get("general.file_type")
            if isinstance(ft, (int, float)) and not isinstance(ft, bool):
                out["file_type"] = int(ft)
                out["file_type_name"] = FILE_TYPES.get(int(ft), f"type {int(ft)}")
                out["quant"] = out["file_type_name"]
            # Read tensor infos to count parameters from shapes where available.
            params = 0
            shapes_ok = True
            try:
                for _ in range(int(tensor_count)):
                    tname = st.string()
                    n_dims = st.u32()
                    if n_dims > 8:
                        shapes_ok = False
                        break
                    dims = [st.u64() for _ in range(n_dims)]
                    st.u32()  # ggml type
                    st.u64()  # offset
                    n = 1
                    for d in dims:
                        n *= int(d)
                    params += n
            except Exception:
                shapes_ok = False
            if not shapes_ok and out["tensor_count"]:
                params = 0
            meta_params = meta.get("general.parameter_count")
            if isinstance(meta_params, (int, float)) and not isinstance(meta_params, bool):
                out["params"] = int(meta_params)
            elif params > 0:
                out["params"] = int(params)
            if out["architecture"] and str(out["architecture"]).lower() in VISION_ARCHS:
                out["vision"] = True
            if out["is_mmproj"]:
                out["vision"] = True
            out["is_split"] = si["is_split"]
            if si["is_split"]:
                out["split_base"] = si["base"]
                out["split_index"] = si["index"]
                out["split_total"] = si["total"]
            out["ok"] = True
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def read_first_shard_header(path):
    return read_header(first_shard_path(path))


def _rough_quant_from_name(name):
    low = name.lower()
    for q in ("q4_k_m", "q4_k_s", "q5_k_m", "q5_k_s", "q6_k", "q8_0", "q4_0",
              "q4_1", "q5_0", "q5_1", "q3_k_m", "q3_k_s", "q3_k_l", "q2_k",
              "iq4_xs", "iq3_m", "iq2_m", "f16", "bf16"):
        if q in low:
            return q.upper()
    return None


def scan_folder(folder, max_models=200):
    """Scan a folder recursively for GGUF chat models and vision projectors.

    Returns {ok, folder, models: [...], mmproj: [...], skipped_mmproj: [...],
    duplicates: [...], errors: [...]}. Each model row is a preview with path,
    size, context, quant, params, vision, mmproj path, is_split and keys.
    """
    root = Path(str(folder))
    res = {"ok": False, "folder": short_display(root), "models": [], "mmproj": [],
           "skipped_mmproj": [], "duplicates": [], "errors": []}
    if not root.is_dir():
        res["error"] = f"folder does not exist: {short_display(root)}"
        return res
    seen = {}
    chat_files = []
    mmproj_files = []
    walk_root = long_path(root)
    for dirpath, dirnames, filenames in os.walk(walk_root):
        dirnames.sort()
        for fn in sorted(filenames):
            if not fn.lower().endswith(".gguf"):
                continue
            full = os.path.join(dirpath, fn)
            try:
                real = os.path.realpath(full)
                key = os.path.normcase(real)
            except Exception:
                real = full
                key = os.path.normcase(full)
            if key in seen:
                res["duplicates"].append(short_display(full))
                continue
            seen[key] = True
            if is_mmproj_name(full):
                mmproj_files.append(Path(short_display(full)))
            else:
                chat_files.append(Path(short_display(full)))
    # Group split shards and take the first shard only.
    grouped = {}
    for p in chat_files:
        si = split_info(p)
        if si["is_split"]:
            gkey = (os.path.normcase(str(p.parent)), si["base"])
            cur = grouped.get(gkey)
            if cur is None or si["index"] < cur[0]:
                grouped[gkey] = (si["index"], p)
        else:
            gkey = (os.path.normcase(str(p)), "")
            grouped[gkey] = (1, p)
    firsts = [v[1] for _k, v in sorted(grouped.items(), key=lambda kv: str(kv[1][1]).lower())]
    mm_headers = {}
    for mp in mmproj_files:
        h = read_header(mp)
        mm_headers[mp] = h
        row = {"path": short_display(mp), "name": Path(str(mp)).name,
               "size_bytes": h.get("size_bytes"), "size_gb": h.get("size_gb"),
               "architecture": h.get("architecture"), "vision": True}
        res["mmproj"].append(row)
        res["skipped_mmproj"].append(short_display(mp))
    # Pair each mmproj with a model in the same folder only (never across folders).
    def pick_mmproj(model_path):
        cands = [mp for mp in mmproj_files if os.path.normcase(str(mp.parent)) == os.path.normcase(str(model_path.parent))]
        if not cands:
            return None
        # Prefer a name with a shared word with the model (e.g. Qwen3.5-4B).
        mstem = Path(str(model_path)).name.lower()
        best = None
        best_score = -1
        for mp in cands:
            nstem = Path(str(mp)).name.lower()
            score = 0
            for tok in re.findall(r"[a-z0-9]+", nstem):
                if tok in ("mmproj", "gguf", "q8", "q4", "q5", "q6", "f16", "bf16"):
                    continue
                if tok in mstem:
                    score += 1
            if score > best_score:
                best = mp
                best_score = score
        return best if best_score > 0 else cands[0]
    for p in firsts:
        if len(res["models"]) >= max_models:
            break
        h = read_header(p)
        if not h.get("ok") and h.get("error"):
            res["errors"].append({"path": short_display(p), "error": h["error"]})
        is_projector = bool(h.get("is_mmproj")) or str(h.get("architecture") or "").lower() in VISION_ARCHS
        if h.get("vision") and is_projector:
            if short_display(p) not in res["skipped_mmproj"]:
                res["skipped_mmproj"].append(short_display(p))
            continue
        mm = pick_mmproj(p)
        row = {
            "path": short_display(p), "name": Path(str(p)).name,
            "size_bytes": h.get("size_bytes"), "size_gb": h.get("size_gb"),
            "context_length": h.get("context_length"), "quant": h.get("quant"),
            "file_type_name": h.get("file_type_name"), "architecture": h.get("architecture"),
            "block_count": h.get("block_count"), "head_count": h.get("head_count"),
            "head_count_kv": h.get("head_count_kv"),
            "embedding_length": h.get("embedding_length"), "params": h.get("params"),
            "is_split": bool(h.get("is_split")), "split_total": h.get("split_total"),
            "vision": bool(mm is not None or h.get("vision")),
            "mmproj": short_display(mm) if mm else None,
            "header_ok": bool(h.get("ok")), "header_error": h.get("error"),
            "size_text": _size_text(h.get("size_bytes")),
        }
        res["models"].append(row)
    res["ok"] = True
    return res


def _size_text(n):
    if not isinstance(n, (int, float)):
        return "?"
    gb = n / (1024 ** 3)
    if gb >= 1:
        return f"{gb:.2f} GB"
    return f"{n / (1024 ** 2):.1f} MB"


def file_sha8(path):
    """Short stable hash of a resolved path string (used in user model ids)."""
    s = os.path.normcase(os.path.realpath(str(path)))
    return hashlib.sha256(s.encode("utf-8", errors="replace")).hexdigest()[:8]
