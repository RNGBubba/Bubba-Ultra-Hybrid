#!/usr/bin/env python3
"""Apply the auditor's Phase 4 fixes to the vault notes (text only)."""
from pathlib import Path

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
VAULT = bp.VAULT
BENCH = VAULT / "70 Tests and benchmarks/Benchmarks.md"
ORNITH = VAULT / "10 Model/Sidecars/Ornith - Bubba 9B.md"
PAGE = VAULT / "80 Work on the project/Phases/Phase 4 - Ornith Swap.md"
DR = VAULT / "10 Model/Drafter Slot.md"
PLOG = VAULT / "80 Work on the project/Logs/Phase 4 - Log.md"

PLAIN_128_SPEED = ("| Plain | 128k | q8_0 | 130015 | 128 | 26.86 | 26.96 | 26.39 | **26.74** | 26.39–26.96 | 1168.6 | 116.17 | 8611 | 13.30 | — | — | — | "
                   "Below 50 (floor not set here; open in plan §10) |\n")
PLAIN_128_BUF = "| Plain 128k | 4812.25 | 2176.00 | — | 201.00 | 706.02 | — | 8611 |\n"


def patch(path, pairs):
    t = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in t:
            print(f"WARN not found in {path.name}: {old[:70]!r}")
            continue
        t = t.replace(old, new)
    path.write_text(t, encoding="utf-8")


# --- Benchmarks ---
patch(BENCH, [
    ("20:40–21:xx for Phase 4 rows", "20:40–21:21 for Phase 4 rows"),
    ("machine log times 2026-12-17 20:40–21:xx. Build", "machine log times 2026-12-17 20:40–21:21. Build"),
    ("**Phase 4** added the Ornith (Bubba 9B) rows at 4k, 32k, 128k and 256k with MTP on and off (3 runs each, all kept),",
     "**Phase 4** added the Ornith (Bubba 9B) rows at 4k, 32k, 128k and 256k (MTP on and off at 4k/32k/128k, plain at 256k; 3 runs each, all kept; 256k MTP not run),"),
    ("| MTP (draft-mtp) | 128k | q8_0 |", PLAIN_128_SPEED + "| MTP (draft-mtp) | 128k | q8_0 |"),
    ("| MTP 128k | 4956.24 | 2176.00 |", PLAIN_128_BUF + "| MTP 128k | 4956.24 | 2176.00 |"),
])

# --- Ornith note ---
patch(ORNITH, [
    ("20:40–21:xx", "20:40–21:21"),
    ("Rows in section 5; result in section 6.", "Rows in section 4; result in section 5."),
    ("| MTP (draft-mtp) | 128k | q8_0 |", PLAIN_128_SPEED + "| MTP (draft-mtp) | 128k | q8_0 |"),
    ("| MTP 128k | 4956.24 | 2176.00 |", PLAIN_128_BUF + "| MTP 128k | 4956.24 | 2176.00 |"),
    ("- **Mode B is tight:** RAM 16.42 GB of the 19.2 GB limit; VRAM 1555 MiB free of 12288 MiB whole GPU, RAM 17.6 GB.",
     "- **Mode B is tight:** RAM 16.42 GB (system test, Ornith MTP off) / 17.60 GB (final config, MTP on) of the 19.2 GB limit; VRAM 1555 MiB free of 12288 MiB whole GPU in the final config."),
])

# --- Phase 4 page ---
patch(PAGE, [
    ("20:33–21:xx", "20:33–21:21"),
    ("| Clean stop | Done: 0 `llama-swap.exe`, 0 `llama-server.exe`, GPU 506 MiB (`logs\\phase4-clean-stop.txt`). |",
     "| Clean stop | Done: 0 `llama-swap.exe`, 0 `llama-server.exe`, 0 ports 8080–8085 listening; GPU 544 MiB after the final check, 586 MiB in the clean-stop check (desktop drift), RAM 8.45 GB (`logs\\phase4-clean-stop.txt`). |"),
    ("- Mode B RAM 16.42 GB is 86% of the 19.2 GB limit.",
     "- Mode B RAM is 17.60 GB in the final config (Ornith MTP on; 16.42 GB with MTP off), 91.7% of the 19.2 GB limit."),
    ("Mode B leaves 1917 MiB (less with Ornith MTP on) and Mode C leaves 949 MiB:",
     "Mode B leaves 1555 MiB in the final config (1917 MiB with Ornith MTP off) and Mode C leaves 949 MiB:"),
    ("- **RAM:** Mode B is already at 16.42 GB of the 19.2 GB limit; the pair's CPU/RAM mode at 256k must stay inside the limit.",
     "- **RAM:** Mode B is already at 17.60 GB in the final config (16.42 GB with MTP off) of the 19.2 GB limit; the pair's CPU/RAM mode at 256k must stay inside the limit."),
])

# --- Drafter Slot ---
patch(DR, [
    ("Targets marked not installed/Phase 4: Mode B, Mode C, translator, audio sidecar. The router still returns the rule's decision; execution of B/C waits for Phase 4 (Ornith entries in llama-swap).",
     "Targets marked not installed: translator (rule 8), optional audio sidecar (rule 7), optional Reasoner (rule 6). Mode B and Mode C are installed since Phase 4 (`available: true`); the translator and audio sidecar still return `available: false`."),
])

# --- Phase 4 Log ---
patch(PLOG, [
    ("20:33–21:xx", "20:33–21:21"),
    ("`config is valid: 7 model(s), 0 peer(s)` (7 models, 0 peers); `drafter.json`", "`config is valid: 7 model(s), 0 peer(s)`; `drafter.json`"),
    ("**Mode B final: 10733 MiB whole GPU (1555 MiB free), RAM 17.6 GB (final check with `bubba-9b` MTP on: load 5.721 s for `bubba-9b`, 4.307 s for `bubba-4b-coding`)**.",
     "**Mode B final: 10733 MiB whole GPU (1555 MiB free), RAM 17.60 GB.**"),
])

# final global check for 21:xx
for p in VAULT.rglob("*.md"):
    t = p.read_text(encoding="utf-8")
    if "21:xx" in t:
        p.write_text(t.replace("21:xx", "21:21"), encoding="utf-8")
        print("global 21:xx fixed in", p.name)
print("audit fixes done")
