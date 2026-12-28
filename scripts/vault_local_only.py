"""Declared local-only artifact helper for phase2_vault_check.py (pass 129 G11).

README.md ("Not included") and START.md ("What is not included" and the
training section) list the artifacts that are not shipped: model files in
models/, BaseResearch/, backups/, logs/, tmp/, private/, the local-only
training/ folder and the official public benchmark data fetched into
benchmarks/data/<official benchmark>/ (the 6 public-style sample files under
benchmarks/data/ do ship and still fail if missing). A reference to one of the
local-only artifacts is expected to miss in a clean clone; it is reported with
a printed note and does not fail the vault check. A reference to any shipped
file still fails as before.
"""
import re

LOCAL_ONLY_PREFIXES = ("logs/", "backups/", "tmp/", "private/", "baseresearch/",
                       "models/", "training/",
                       "benchmarks/data/gpqa_diamond/", "benchmarks/data/mmlu_pro/",
                       "benchmarks/data/mmlu_redux/", "benchmarks/data/supergpqa/",
                       "benchmarks/data/ifeval/", "benchmarks/data/hmmt_feb_2025/",
                       "benchmarks/data/hmmt_nov_2025/", "benchmarks/vendor/")

_count = 0


def is_local_only_ref(path):
    """True when path points inside a declared local-only folder."""
    p = str(path or "").replace("\\", "/").strip().strip("`")
    p = re.sub(r":\d+(?:-\d+)?(?:,(?::)?\d+(?:-\d+)?)*$", "", p)
    while p.startswith("./"):
        p = p[2:]
    if len(p) >= 2 and p[1] == ":":
        p = p[2:]
    p = p.lstrip("/").lower()
    return any(p == pref[:-1] or p.startswith(pref) for pref in LOCAL_ONLY_PREFIXES)


def reset_local_only():
    global _count
    _count = 0


def local_only_count():
    return _count


def note_local_only_miss(ref, kw, file_missing_only=True):
    """Count an expected missing local-only ref and return True to skip the miss."""
    global _count
    if kw.get("reason") == "file not found" and is_local_only_ref(ref):
        _count += 1
        return True
    if not file_missing_only and is_local_only_ref(ref):
        _count += 1
        return True
    return False
