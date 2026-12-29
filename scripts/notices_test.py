#!/usr/bin/env python3
"""Pass 117 notices test: licence texts stay present for shipped components.

Checks:
  1. THIRD-PARTY-NOTICES.md exists and every markdown table entry has a
     licence path in its "Where to read the licence text" column that exists
     on disk; every backticked path under LICENSES/, tools/ or website/ exists.
  2. The NVIDIA CUDA Toolkit EULA PDF is present, has the recorded SHA-256,
     and the note carries the deciding Attachment A quote and notice line.
  3. The OpenSSL 3.0.16 Apache-2.0 text and notice are present, and the
     embedded CPython runtime's other third-party notices are present.
  4. Every shipped binary folder under tools/ has a licence file: direct
     licence/notice files for tool folders, and wheel dist-info licence files
     for binaries inside the vendored Python environment.

Light only: reads files; no GPU, model, network or service launch.
Writes logs/pass117-notices-test.txt and logs/pass117-notices-test.json.
"""
import hashlib
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT_TXT = LOGS / "pass117-notices-test.txt"
OUT_JSON = LOGS / "pass117-notices-test.json"
NOTICES = ROOT / "THIRD-PARTY-NOTICES.md"
PATH_RE = re.compile(r"`([^`\n]+)`")
PATH_ROOTS = ("LICENSES/", "tools/", "website/")
LICENCE_NAME_START = ("license", "licence", "copying", "notice", "eula")
LICENSE_REQUIRED = {
    "tools/llama.cpp/b13435": ["LICENSE", "LICENSE-LLVM-OpenMP", "NVIDIA-CUDA-13.5-EULA.pdf"],
    "tools/llama-swap/v284": ["LICENSE.md"],
    "tools/freedive/vendor/python": ["LICENSE.txt"],
    "tools/freedive/vendor/venv": ["LICENSE.txt"],
}
EULA_PDF_SHA = "00f89cfc7f5c9732fadaaca18a4e8be80c43c4d009ae83806a061103ee12b547"
OPENSSL_LICENSE_SHA = "7d5450cb2d142651b8afa315b5f238efc805dad827d91ba367d8516bc9d49e7a"
LLAMA_LICENSE_SHA = "94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d"


class Results:
    def __init__(self):
        self.rows = []
        self.t0 = time.perf_counter()

    def check(self, name, ok, detail=""):
        self.rows.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})
        return bool(ok)

    def passed(self):
        return sum(1 for r in self.rows if r["ok"])

    def total(self):
        return len(self.rows)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def table_rows(text):
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if not (s.startswith("|") and s.endswith("|")):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(set(c) <= set("-: ") and "-" in c for c in cells):
            continue
        if cells and (cells[0] in ("Component", "File here", "Benchmark") or "Where to read" in s):
            continue
        rows.append(cells)
    return rows


def path_tokens(cell):
    out = []
    for tok in PATH_RE.findall(cell):
        t = tok.strip().rstrip(".,;)")
        if t.startswith(PATH_ROOTS) or t in ("LICENSE", "NOTICE"):
            out.append(t)
    return out


def licence_in_folder(folder):
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    return [n for n in names if n.lower().startswith(LICENCE_NAME_START)
            and (folder / n).is_file()]


def dist_has_licence(d):
    if (d / "licenses").is_dir() and any(p.is_file() for p in (d / "licenses").rglob("*")):
        return True
    return any(p.is_file() and p.name.lower().startswith(LICENCE_NAME_START) for p in d.iterdir())


def wheel_covered(folder, site_packages):
    rel = folder.relative_to(site_packages)
    top = rel.parts[0] if rel.parts else ""
    if top == "bin":
        dist_infos = [d for d in site_packages.glob("*.dist-info") if dist_has_licence(d)]
        return len(dist_infos) >= 35, f"console-script shim folder; {len(dist_infos)} dist-info licences"
    package_map = {
        "PIL": "pillow",
        "cryptography": "cryptography",
        "isapi": "pywin32",
        "pythonwin": "pywin32",
        "win32": "pywin32",
        "win32comext": "pywin32",
        "pywin32_system32": "pywin32",
        "msgpack": "msgpack",
        "pydantic_core": "pydantic-core",
        "rpds": "rpds-py",
        "websockets": "websockets",
    }
    want = package_map.get(top, top.lower().replace("_", "-"))
    for d in site_packages.glob("*.dist-info"):
        dn = d.name.split("-")[0].lower().replace("_", "-")
        if dn == want and dist_has_licence(d):
            return True, d.name
    return False, f"no dist-info licence for {want}"


def main():
    res = Results()
    try:
        # 1. Third-party notice table entries and paths.
        res.check("1 THIRD-PARTY-NOTICES.md exists", NOTICES.is_file(), str(NOTICES.name))
        text = NOTICES.read_text(encoding="utf-8") if NOTICES.is_file() else ""
        rows = table_rows(text)
        res.check("2 notice tables found", len(rows) >= 40, f"rows={len(rows)}")
        bad_rows = []
        for cells in rows:
            if len(cells) != 4:
                bad_rows.append((cells[0][:60], f"columns={len(cells)}"))
                continue
            toks = path_tokens(cells[3])
            if not toks:
                bad_rows.append((cells[0][:60], "no licence path in column 4"))
                continue
            missing = []
            for tok in toks:
                p = ROOT / tok
                if not p.exists() or (p.is_file() and p.stat().st_size == 0):
                    missing.append(tok)
            if missing:
                bad_rows.append((cells[0][:60], "missing=" + ",".join(missing)))
        res.check("3 every notice table entry has a licence path on disk",
                  len(rows) >= 40 and not bad_rows,
                  f"rows={len(rows)} bad={bad_rows[:4]}")
        all_toks = []
        for tok in PATH_RE.findall(text):
            t = tok.strip().rstrip(".,;)")
            if t.startswith(PATH_ROOTS) or t in ("LICENSE", "NOTICE"):
                all_toks.append(t)
        missing_all = sorted({t for t in all_toks if not (ROOT / t).exists()})
        res.check("4 every licence path named in THIRD-PARTY-NOTICES.md exists",
                  bool(all_toks) and not missing_all,
                  f"paths={len(set(all_toks))} missing={missing_all[:5]}")

        # 2. NVIDIA CUDA EULA and notice.
        pdf = ROOT / "tools/llama.cpp/b13435" / "NVIDIA-CUDA-13.5-EULA.pdf"
        nv_note = ROOT / "LICENSES" / "NVIDIA-CUDA-EULA-NOTE.md"
        nv_text = nv_note.read_text(encoding="utf-8") if nv_note.is_file() else ""
        res.check("5 NVIDIA EULA PDF present with recorded SHA-256",
                  pdf.is_file() and pdf.stat().st_size == 228819 and sha256_file(pdf) == EULA_PDF_SHA,
                  f"exists={pdf.is_file()} sha={sha256_file(pdf)[:16] if pdf.is_file() else 'missing'}")
        nv_ok = (nv_note.is_file()
                 and "archive/13.5.0/eula/index.html" in nv_text
                 and "Attachment A" in nv_text
                 and "cudart64_90.dll is redistributable" in nv_text
                 and "cublas.dll, cublasLt.dll" in nv_text
                 and "material additional functionality" in nv_text
                 and "This software contains NVIDIA CUDA runtime libraries" in nv_text)
        res.check("6 NVIDIA note quotes Attachment A and states notice line", nv_ok,
                  f"note={nv_note.is_file()}")
        res.check("7 THIRD-PARTY-NOTICES.md names NVIDIA notice and EULA PDF",
                  "NVIDIA-CUDA-13.5-EULA.pdf" in text and "NVIDIA-CUDA-EULA-NOTE.md" in text
                  and "This software contains NVIDIA CUDA runtime libraries" in text,
                  "row present")
        res.check("8 CUDA DLLs still shipped (keep branch)",
                  all((ROOT / "tools/llama.cpp/b13435" / n).is_file()
                      for n in ("cudart64_13.dll", "cublas64_13.dll", "cublasLt64_13.dll")),
                  "three DLLs present")

        # 3. OpenSSL and other embedded runtime notices.
        ossl_lic = ROOT / "LICENSES" / "OpenSSL-3.0.16-LICENSE.txt"
        ossl_note = ROOT / "LICENSES" / "OpenSSL-3.0.16-NOTICE.md"
        ossl_lic_text = ossl_lic.read_text(encoding="utf-8", errors="replace") if ossl_lic.is_file() else ""
        ossl_note_text = ossl_note.read_text(encoding="utf-8") if ossl_note.is_file() else ""
        res.check("9 OpenSSL Apache-2.0 licence text present and unchanged",
                  ossl_lic.is_file() and sha256_file(ossl_lic) == OPENSSL_LICENSE_SHA
                  and "Apache License" in ossl_lic_text and "Version 2.0" in ossl_lic_text,
                  f"sha={sha256_file(ossl_lic)[:16] if ossl_lic.is_file() else 'missing'}")
        res.check("10 OpenSSL attribution/notice covers Apache-2.0 duties",
                  ossl_note.is_file() and "OpenSSL 3.0.16" in ossl_note_text
                  and "Apache License, Version 2.0" in ossl_note_text
                  and "Section 4(a)" in ossl_note_text and "Section 4(d)" in ossl_note_text
                  and "no `NOTICE` file" in ossl_note_text,
                  f"note={ossl_note.is_file()}")
        emb = ROOT / "LICENSES" / "Python-3.12.10-Embedded-Third-Party-Notices.md"
        emb_text = emb.read_text(encoding="utf-8") if emb.is_file() else ""
        emb_files = ["OpenSSL-3.0.16-NOTICE.md", "OpenSSL-3.0.16-LICENSE.txt",
                     "SQLite-3.49.1-NOTICE.md", "Expat-2.7.1-COPYING.txt",
                     "mpdecimal-2.5.1-LICENSE.txt", "liblzma-5.2.5-COPYING.txt",
                     "zlib-1.3.1-LICENSE.txt"]
        emb_ok = (emb.is_file() and all((ROOT / "LICENSES" / f).is_file() for f in emb_files)
                  and all(k in emb_text for k in ("SQLite", "Expat", "mpdecimal", "liblzma",
                                                   "zlib", "libffi", "bzip2", "Tcl/Tk", "not present")))
        res.check("11 embedded CPython missing-notice components covered", emb_ok,
                  f"files={sum((ROOT / 'LICENSES' / f).is_file() for f in emb_files)}/{len(emb_files)}")
        res.check("12 THIRD-PARTY-NOTICES.md lists OpenSSL and embedded notices",
                  "OpenSSL-3.0.16-NOTICE.md" in text and "OpenSSL-3.0.16-LICENSE.txt" in text
                  and "SQLite-3.49.1-NOTICE.md" in text
                  and "Python-3.12.10-Embedded-Third-Party-Notices.md" in text,
                  "rows present")

        # 4. Every shipped binary folder has a licence file.
        bin_dirs = []
        tools = ROOT / "tools"
        for dirpath, dirnames, filenames in os.walk(tools):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            if any(f.lower().endswith((".exe", ".dll")) for f in filenames):
                bin_dirs.append(Path(dirpath))
        res.check("13 shipped binary folders found", len(bin_dirs) >= 4, f"count={len(bin_dirs)}")
        uncovered = []
        for folder in bin_dirs:
            rel = folder.relative_to(ROOT).as_posix()
            direct = licence_in_folder(folder)
            if direct:
                continue
            site = ROOT / "tools" / "freedive" / "vendor" / "venv" / "Lib" / "site-packages"
            if folder == site or site in folder.parents:
                ok, detail = wheel_covered(folder, site)
                if ok:
                    continue
                uncovered.append((rel, detail))
            else:
                uncovered.append((rel, "no licence file"))
        res.check("14 every shipped binary folder has a licence file",
                  len(bin_dirs) >= 4 and not uncovered,
                  f"dirs={len(bin_dirs)} uncovered={uncovered[:5]}")
        missing_req = []
        for rel, names in LICENSE_REQUIRED.items():
            for name in names:
                if not (ROOT / rel / name).is_file():
                    missing_req.append(rel + "/" + name)
        res.check("15 required per-folder licence files present", not missing_req,
                  f"missing={missing_req[:5]}")
        llama_copy = ROOT / "tools/llama.cpp/b13435/LICENSE"
        res.check("16 llama.cpp folder carries its MIT licence copy",
                  llama_copy.is_file() and sha256_file(llama_copy) == LLAMA_LICENSE_SHA,
                  f"sha={sha256_file(llama_copy)[:16] if llama_copy.is_file() else 'missing'}")

    except Exception:
        res.check("unhandled test error", False, traceback.format_exc()[-390:])

    lines = []
    for r in res.rows:
        lines.append(("[PASS] " if r["ok"] else "[FAIL] ") + r["name"]
                     + ((" :: " + r["detail"]) if r["detail"] else ""))
    elapsed = round(time.perf_counter() - res.t0, 2)
    summary = f"notices_test: {res.passed()}/{res.total()} checks passed in {elapsed} s"
    lines.append(summary)
    out = "\n".join(lines)
    print(out)
    try:
        OUT_TXT.write_text(out + "\n", encoding="utf-8")
        OUT_JSON.write_text(json.dumps({"ok": res.passed() == res.total(), "passed": res.passed(),
                                        "total": res.total(), "elapsed_s": elapsed, "checks": res.rows},
                                       indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print("log write failed:", e)
        res.check("result log written", False, f"{type(e).__name__}: {e}")
    return 0 if res.passed() == res.total() else 1


if __name__ == "__main__":
    sys.exit(main())
