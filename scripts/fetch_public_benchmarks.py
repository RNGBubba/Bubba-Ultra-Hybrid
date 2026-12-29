#!/usr/bin/env python3
"""Fetch official public benchmark data into <root>/benchmarks/data/<benchmark>/.

Stdlib plus pyarrow (installed in <root>/benchmarks/vendor). Every file is
pinned to an exact Hugging Face dataset revision or GitHub commit and recorded
in manifest.json (source URL, revision, licence, item count, sha256 of each
file, download date). Offline after the first run. No model, no GPU, no torch.

Run: python -B scripts/fetch_public_benchmarks.py [--only id,id] [--force]
"""
import argparse
import csv
import hashlib
import io
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import public_suites as ps  # noqa: E402
import bubba_paths as bp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "benchmarks" / "data"
VENDOR_DIR = ROOT / "benchmarks" / "vendor"
TODAY = "2026-12-25"
UA = {"User-Agent": "bubba-public-benchmarks-fetch"}

PIN = {
    "mmlu_pro": {"repo": "TIGER-Lab/MMLU-Pro", "sha": "b189ec765aa7ed75c8acfea42df31fdae71f97be",
                 "licence": "MIT", "file": "data/test-00000-of-00001.parquet"},
    "mmlu_redux": {"repo": "edinburgh-dawg/mmlu-redux-2.0", "sha": "372ea425445d51e1ba1188c56e5e893f8138621f",
                   "licence": "CC BY 4.0"},
    "supergpqa": {"repo": "m-a-p/SuperGPQA", "sha": "4430d4458112c7d4497fdcf94d7cc223313d6acf",
                  "licence": "ODC-BY", "file": "SuperGPQA-all.jsonl"},
    "ifeval": {"repo": "google/IFEval", "sha": "966cd89545d6b6acfd7638bc708b98261ca58e84",
               "licence": "Apache-2.0", "file": "ifeval_input_data.jsonl"},
    "hmmt_feb_2025": {"repo": "MathArena/hmmt_feb_2025", "sha": "6fdc4277120810ff75aa22d2d5489b91f7a262a1",
                      "licence": "CC BY-NC-SA 4.0", "file": "data/train-00000-of-00001.parquet"},
    "hmmt_nov_2025": {"repo": "MathArena/hmmt_nov_2025", "sha": "118dbfb45c4c9467c672268ed55166642897aa46",
                      "licence": "CC BY-NC-SA 4.0", "file": "data/train-00000-of-00001.parquet"},
    "gpqa_diamond": {"repo": "idavidrein/gpqa", "sha": "56686c06f5e19865c153de0fdb11be3890014df7",
                     "licence": "CC BY 4.0", "file": "dataset.zip"},
    "ifeval_scorer": {"repo": "google-research/google-research",
                      "sha": "e6890f85757dd84e27ca6df2dd30651dafad28e0"},
    "livecodebench_style": {"repo": "livecodebench/code_generation_lite",
                             "sha": "0fe84c3912ea0c4d4a78037083943e8f0c4dd505",
                             "licence": "MIT (LiveCodeBench harness); problem data download-only"},
}


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def fetch(url, timeout=240, tries=5):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503, 504) and i + 1 < tries:
                wait = 5.0 * (i + 1)
                try:
                    wait = max(wait, float(e.headers.get("Retry-After") or 0))
                except Exception:
                    pass
                time.sleep(min(wait, 45.0))
                continue
            raise
        except Exception as e:
            last = e
            if i + 1 < tries:
                time.sleep(1.5 * (i + 1))
                continue
            raise
    raise last


def fetch_json(url):
    return json.loads(fetch(url, timeout=60))


def write_json(path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def file_entry(data):
    return {"sha256": sha256_bytes(data), "bytes": len(data)}


def manifest_ok(out_dir, manifest):
    if not isinstance(manifest, dict):
        return False
    files = manifest.get("files") or {}
    if not files:
        return False
    for name, ent in files.items():
        p = out_dir / name
        if not p.is_file():
            return False
        b = p.read_bytes()
        if sha256_bytes(b) != ent.get("sha256") or len(b) != ent.get("bytes"):
            return False
    return True


def vendor_path():
    """Add the vendor folder and the first-start package folder to sys.path."""
    candidates = [VENDOR_DIR]
    try:
        if bp.DATA_ROOT:
            candidates.append(Path(bp.DATA_ROOT) / "python-packages")
    except Exception:
        pass
    for d in reversed(candidates):
        if d.is_dir() and str(d) not in sys.path:
            sys.path.insert(0, str(d))


def require_pyarrow():
    """Check pyarrow before any download so a clean clone gets one plain message."""
    vendor_path()
    try:
        import pyarrow  # noqa: F401
        return
    except Exception:
        pass
    where = (Path(bp.DATA_ROOT) / "python-packages") if getattr(bp, "DATA_ROOT", None) else None
    raise SystemExit(
        "pyarrow is not installed, so the public benchmark files cannot be read. "
        "Install it in Python 3.12 to 3.14 with: python -m pip install -r requirements.txt "
        f"(first start installs it into {where or '<chosen folder>/python-packages'}), then run this script again.")


def hf_sha(repo, expected):
    info = fetch_json("https://huggingface.co/api/datasets/" + repo)
    sha = info.get("sha")
    if sha != expected:
        raise SystemExit(f"revision moved for {repo}: pinned {expected} but remote is {sha}; refusing to download")
    return sha


def hf_file(repo, sha, filename):
    url = f"https://huggingface.co/datasets/{repo}/resolve/{sha}/{filename}"
    return fetch(url), url


def read_parquet_bytes(raw):
    vendor_path()
    import pyarrow.parquet as pq
    return pq.read_table(io.BytesIO(raw)).to_pylist()


def read_arrow_bytes(raw):
    vendor_path()
    import pyarrow as pa
    buf = pa.py_buffer(raw)
    try:
        return pa.ipc.open_stream(buf).read_all().to_pylist()
    except Exception:
        return pa.ipc.open_file(buf).read_all().to_pylist()


def build_mmlu_pro(force):
    out = DATA_DIR / "mmlu_pro"
    pin = PIN["mmlu_pro"]
    out.mkdir(parents=True, exist_ok=True)
    man_path = out / "manifest.json"
    if man_path.is_file() and not force and manifest_ok(out, json.loads(man_path.read_text(encoding="utf-8"))):
        print("SKIP mmlu_pro (manifest ok)")
        return
    hf_sha(pin["repo"], pin["sha"])
    raw, url = hf_file(pin["repo"], pin["sha"], pin["file"])
    rows = read_parquet_bytes(raw)
    lines = []
    for r in rows:
        lines.append(json.dumps({
            "question_id": r.get("question_id"), "question": r.get("question"),
            "options": r.get("options"), "answer": r.get("answer"),
            "answer_index": r.get("answer_index"), "category": r.get("category"),
            "src": r.get("src"),
        }, ensure_ascii=False))
    data = ("\n".join(lines) + "\n").encode("utf-8")
    (out / "test.parquet").write_bytes(raw)
    (out / "test.jsonl").write_bytes(data)
    man = {
        "benchmark": "mmlu_pro", "title": "MMLU-Pro",
        "source_url": f"https://huggingface.co/datasets/{pin['repo']}", "file_url": url,
        "retrieval": "official test parquet file from the pinned Hugging Face revision; test.jsonl is a column-for-column copy of the rows",
        "revision": pin["sha"], "licence": pin["licence"], "item_count": len(rows),
        "downloaded": TODAY,
        "files": {"test.parquet": file_entry(raw), "test.jsonl": file_entry(data)},
    }
    write_json(man_path, man)
    print("OK mmlu_pro", len(rows), file_entry(raw))


def build_mmlu_redux(force):
    out = DATA_DIR / "mmlu_redux"
    pin = PIN["mmlu_redux"]
    out.mkdir(parents=True, exist_ok=True)
    man_path = out / "manifest.json"
    if man_path.is_file() and not force and manifest_ok(out, json.loads(man_path.read_text(encoding="utf-8"))):
        print("SKIP mmlu_redux (manifest ok)")
        return
    hf_sha(pin["repo"], pin["sha"])
    tree = fetch_json(f"https://huggingface.co/api/datasets/{pin['repo']}/tree/{pin['sha']}")
    subjects = sorted(e.get("path") for e in tree if e.get("type") == "directory")
    print("   mmlu-redux-2.0 subjects:", len(subjects))
    files = {}
    lines = []
    per_subject = {}
    for sub in subjects:
        fname = f"{sub}/data-00000-of-00001.arrow"
        url = f"https://huggingface.co/datasets/{pin['repo']}/resolve/{pin['sha']}/{fname}"
        raw = fetch(url, timeout=120)
        rows = read_arrow_bytes(raw)
        per_subject[sub] = len(rows)
        files[fname] = file_entry(raw)
        for i, r in enumerate(rows):
            lines.append(json.dumps({
                "subject": sub, "no": i + 1, "question": r.get("question"),
                "choices": r.get("choices"), "answer": r.get("answer"),
                "error_type": r.get("error_type"),
            }, ensure_ascii=False))
        if len(per_subject) % 15 == 0:
            print("   ...", len(per_subject), "subjects", sum(per_subject.values()), "rows")
    data = ("\n".join(lines) + "\n").encode("utf-8")
    (out / "test.jsonl").write_bytes(data)
    # Keep a small summary of per-subject counts inside the manifest; raw arrow files are not kept.
    man = {
        "benchmark": "mmlu_redux", "title": "MMLU-Redux 2.0",
        "source_url": f"https://huggingface.co/datasets/{pin['repo']}",
        "retrieval": "one official .arrow file per subject (57) from the pinned Hugging Face revision, merged into test.jsonl",
        "revision": pin["sha"], "licence": pin["licence"], "item_count": len(lines),
        "subjects": len(per_subject), "per_subject": per_subject,
        "downloaded": TODAY, "files": {"test.jsonl": file_entry(data)},
        "source_files": files,
    }
    write_json(man_path, man)
    print("OK mmlu_redux", len(lines), "items in", len(per_subject), "subjects", file_entry(data))


def build_supergpqa(force):
    out = DATA_DIR / "supergpqa"
    pin = PIN["supergpqa"]
    out.mkdir(parents=True, exist_ok=True)
    man_path = out / "manifest.json"
    if man_path.is_file() and not force and manifest_ok(out, json.loads(man_path.read_text(encoding="utf-8"))):
        print("SKIP supergpqa (manifest ok)")
        return
    hf_sha(pin["repo"], pin["sha"])
    data, url = hf_file(pin["repo"], pin["sha"], pin["file"])
    (out / pin["file"]).write_bytes(data)
    count = sum(1 for line in data.decode("utf-8").splitlines() if line.strip())
    man = {
        "benchmark": "supergpqa", "title": "SuperGPQA",
        "source_url": f"https://huggingface.co/datasets/{pin['repo']}", "file_url": url,
        "retrieval": "official dataset file from the pinned Hugging Face revision",
        "revision": pin["sha"], "licence": pin["licence"], "item_count": count,
        "downloaded": TODAY, "files": {pin["file"]: file_entry(data)},
    }
    write_json(man_path, man)
    print("OK supergpqa", count, file_entry(data))


def build_ifeval(force):
    out = DATA_DIR / "ifeval"
    pin = PIN["ifeval"]
    out.mkdir(parents=True, exist_ok=True)
    man_path = out / "manifest.json"
    if man_path.is_file() and not force and manifest_ok(out, json.loads(man_path.read_text(encoding="utf-8"))):
        print("SKIP ifeval data (manifest ok)")
    else:
        hf_sha(pin["repo"], pin["sha"])
        data, url = hf_file(pin["repo"], pin["sha"], pin["file"])
        (out / pin["file"]).write_bytes(data)
        count = sum(1 for line in data.decode("utf-8").splitlines() if line.strip())
        man = {
            "benchmark": "ifeval", "title": "IFEval",
            "source_url": f"https://huggingface.co/datasets/{pin['repo']}", "file_url": url,
            "retrieval": "official dataset file from the pinned Hugging Face revision",
            "revision": pin["sha"], "licence": pin["licence"], "item_count": count,
            "downloaded": TODAY, "files": {pin["file"]: file_entry(data)},
        }
        write_json(man_path, man)
        print("OK ifeval data", count, file_entry(data))
    install_ifeval_scorer(force)


def install_ifeval_scorer(force):
    """Vendor the official google-research IFEval scorer files at a pinned commit into benchmarks/vendor."""
    pin = PIN["ifeval_scorer"]
    dest = VENDOR_DIR / "instruction_following_eval"
    vpath = VENDOR_DIR / "VENDOR.json"
    vendor = json.loads(vpath.read_text(encoding="utf-8")) if vpath.is_file() else {}
    scorer = vendor.get("ifeval_scorer") or {}
    names = ["evaluation_lib.py", "instructions.py", "instructions_registry.py", "instructions_util.py"]
    if scorer.get("commit") == pin["sha"] and not force and all((dest / n).is_file() for n in names):
        print("SKIP ifeval scorer files (present)")
    else:
        dest.mkdir(parents=True, exist_ok=True)
        files = {}
        for n in names:
            url = f"https://raw.githubusercontent.com/{pin['repo']}/{pin['sha']}/instruction_following_eval/{n}"
            data = fetch(url)
            (dest / n).write_bytes(data)
            files[n] = file_entry(data)
        (dest / "__init__.py").write_text("", encoding="utf-8")
        vendor["ifeval_scorer"] = {
            "name": "instruction_following_eval (official IFEval scorer, google-research)",
            "source_url": f"https://github.com/{pin['repo']}/tree/{pin['sha']}/instruction_following_eval",
            "commit": pin["sha"], "downloaded": TODAY, "files": files,
        }
        write_json(vpath, vendor)
        print("OK ifeval scorer files", len(files))
    # NLTK tokenizer data used by the official scorer (sentence and word counts).
    ndir = VENDOR_DIR / "nltk_data" / "tokenizers"
    ndir.mkdir(parents=True, exist_ok=True)
    for pkg in ("punkt_tab", "punkt"):
        target = ndir / pkg
        if target.is_dir() and any(target.rglob("*")) and not force:
            continue
        zurl = f"https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/tokenizers/{pkg}.zip"
        zdata = fetch(zurl)
        with zipfile.ZipFile(io.BytesIO(zdata)) as zf:
            zf.extractall(ndir)
        vendor = json.loads(vpath.read_text(encoding="utf-8")) if vpath.is_file() else {}
        vendor.setdefault("nltk_data", {})[pkg] = {"source_url": zurl, **file_entry(zdata)}
        write_json(vpath, vendor)
        print("OK nltk_data", pkg, file_entry(zdata))
    # Record installed vendor package versions already placed in the project vendor folder by pip --target.
    vendor = json.loads(vpath.read_text(encoding="utf-8")) if vpath.is_file() else {}
    pkgs = {}
    for entry in sorted(VENDOR_DIR.glob("*.dist-info")):
        meta = entry / "METADATA"
        if meta.is_file():
            name = ver = ""
            for line in meta.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("Name: "):
                    name = line[6:].strip()
                elif line.startswith("Version: "):
                    ver = line[9:].strip()
            if name:
                pkgs[name] = ver
    vendor["packages_dir"] = "benchmarks/vendor (installed with pip --target in the project folder)"
    vendor["packages"] = pkgs
    write_json(vpath, vendor)


def build_hmmt(force):
    for bid, title in (("hmmt_feb_2025", "HMMT February 2025"), ("hmmt_nov_2025", "HMMT November 2025")):
        out = DATA_DIR / bid
        pin = PIN[bid]
        out.mkdir(parents=True, exist_ok=True)
        man_path = out / "manifest.json"
        if man_path.is_file() and not force and manifest_ok(out, json.loads(man_path.read_text(encoding="utf-8"))):
            print("SKIP", bid, "(manifest ok)")
            continue
        hf_sha(pin["repo"], pin["sha"])
        raw, url = hf_file(pin["repo"], pin["sha"], pin["file"])
        rows = read_parquet_bytes(raw)
        items = [{"problem_idx": r.get("problem_idx"), "problem": r.get("problem"), "answer": r.get("answer"),
                  "problem_type": r.get("problem_type")} for r in rows]
        data = (json.dumps(items, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
        (out / "train.parquet").write_bytes(raw)
        (out / "problems.json").write_bytes(data)
        man = {
            "benchmark": bid, "title": title,
            "source_url": f"https://huggingface.co/datasets/{pin['repo']}", "file_url": url,
            "retrieval": "official parquet file from the pinned Hugging Face revision; problems.json is a copy of its rows",
            "revision": pin["sha"], "licence": pin["licence"], "item_count": len(items),
            "downloaded": TODAY,
            "files": {"train.parquet": file_entry(raw), "problems.json": file_entry(data)},
        }
        write_json(man_path, man)
        print("OK", bid, len(items), file_entry(raw))


def build_gpqa(force):
    out = DATA_DIR / "gpqa_diamond"
    pin = PIN["gpqa_diamond"]
    out.mkdir(parents=True, exist_ok=True)
    man_path = out / "manifest.json"
    if man_path.is_file() and not force and manifest_ok(out, json.loads(man_path.read_text(encoding="utf-8"))):
        print("SKIP gpqa_diamond (manifest ok)")
        return
    url = f"https://raw.githubusercontent.com/{pin['repo']}/{pin['sha']}/{pin['file']}"
    zdata = fetch(url)
    # The official README publishes this zip password so the files stay out of easy training scrapes.
    with zipfile.ZipFile(io.BytesIO(zdata)) as zf:
        names = zf.namelist()
        print("   gpqa dataset.zip:", names)
        csv_name = next((n for n in names if n.endswith("gpqa_diamond.csv")), None)
        if not csv_name:
            raise SystemExit("gpqa_diamond.csv not found in dataset.zip")
        csv_bytes = zf.read(csv_name, pwd=b"deserted-untie-orchid")
    (out / "dataset.zip").write_bytes(zdata)
    (out / "gpqa_diamond.csv").write_bytes(csv_bytes)
    reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8")))
    rows = list(reader)
    print("   gpqa diamond rows:", len(rows), "columns:", list(rows[0].keys()) if rows else [])
    man = {
        "benchmark": "gpqa_diamond", "title": "GPQA Diamond",
        "source_url": f"https://github.com/{pin['repo']}", "file_url": url,
        "retrieval": "official dataset.zip from the pinned GitHub commit; gpqa_diamond.csv extracted with the password published in the official README",
        "revision": pin["sha"], "licence": pin["licence"], "item_count": len(rows),
        "downloaded": TODAY, "files": {"dataset.zip": file_entry(zdata), "gpqa_diamond.csv": file_entry(csv_bytes)},
    }
    write_json(man_path, man)
    print("OK gpqa_diamond", len(rows), file_entry(zdata))


def build_livecodebench_style(force):
    """Download official LiveCodeBench code_generation_lite release_v6 files at a pinned revision.

    The problem data is download-only (fair-use contest statements), so nothing official ships here.
    The shipped hand-made sample stays in sample.json; official.jsonl is the downloaded set and the
    loader prefers it. Run: python -B scripts/fetch_public_benchmarks.py --only livecodebench_style
    """
    out = DATA_DIR / "livecodebench_style"
    pin = PIN["livecodebench_style"]
    out.mkdir(parents=True, exist_ok=True)
    man_path = out / "manifest.json"
    old = json.loads(man_path.read_text(encoding="utf-8")) if man_path.is_file() else {}
    official = out / "official.jsonl"
    if official.is_file() and not force and old.get("official_downloaded") is True:
        print("SKIP livecodebench_style official (already downloaded)")
        return
    hf_sha(pin["repo"], pin["sha"])
    names = ["test.jsonl", "test2.jsonl", "test3.jsonl", "test4.jsonl", "test5.jsonl", "test6.jsonl"]
    rows = []
    files = {}
    for n in names:
        raw, url = hf_file(pin["repo"], pin["sha"], n)
        files[n] = file_entry(raw)
        for line in raw.decode("utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if isinstance(row, dict):
                rows.append(ps.official_livecodebench_to_item(row, len(rows) + 1))
    data = ("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n").encode("utf-8")
    official.write_bytes(data)
    files["official.jsonl"] = file_entry(data)
    sample_path = out / "sample.json"
    if sample_path.is_file():
        files["sample.json"] = file_entry(sample_path.read_bytes())
    man = {
        "benchmark": "livecodebench_style", "title": "LiveCodeBench-style coding",
        "source_url": "https://github.com/LiveCodeBench/LiveCodeBench",
        "source_urls": ps.source_urls("livecodebench_style"),
        "retrieval": "official code_generation_lite release_v6 files from the pinned Hugging Face revision, decoded into official.jsonl; sample.json stays as the offline fallback",
        "revision": pin["sha"], "licence": pin["licence"],
        "item_count": len(rows), "official_downloaded": True, "offline_sample": True,
        "downloaded": TODAY, "files": files,
    }
    write_json(man_path, man)
    print("OK livecodebench_style official", len(rows), file_entry(data))


BUILDERS = {
    "livecodebench_style": build_livecodebench_style,
    "mmlu_pro": build_mmlu_pro,
    "mmlu_redux": build_mmlu_redux,
    "supergpqa": build_supergpqa,
    "ifeval": build_ifeval,
    "hmmt": build_hmmt,
    "gpqa_diamond": build_gpqa,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    require_pyarrow()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    VENDOR_DIR.mkdir(parents=True, exist_ok=True)
    wanted = [x.strip() for x in args.only.split(",") if x.strip()] or list(BUILDERS)
    for name in wanted:
        if name not in BUILDERS:
            raise SystemExit(f"unknown dataset {name!r}; choices: {', '.join(BUILDERS)}")
        BUILDERS[name](args.force)
    print("DONE", TODAY)


if __name__ == "__main__":
    sys.exit(main())
