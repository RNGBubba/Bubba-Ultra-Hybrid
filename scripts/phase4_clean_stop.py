#!/usr/bin/env python3
"""Phase 4 clean-stop check: no llama process, ports free, GPU idle, disk and folder state."""
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase3_common as c  # noqa: E402

OUT_TXT = c.LOGS / "phase4-clean-stop.txt"
OUT_JSON = c.LOGS / "phase4-clean-stop.json"


def dir_size(p):
    total = 0
    n = 0
    for f in Path(p).rglob("*"):
        if f.is_file():
            total += f.stat().st_size
            n += 1
    return n, total


def main():
    lines = []
    res = {"time": c.now()}
    res["llama_swap_processes"] = c.swap_count()
    res["llama_server_processes"] = c.llama_server_count()
    res["gpu"] = c.gpu_mem()
    res["ram"] = c.ram_status()
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq llama-server.exe", "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, timeout=15)
        res["tasklist_llama_server"] = r.stdout.strip()
        r2 = subprocess.run(["tasklist", "/FI", "IMAGENAME eq llama-swap.exe", "/FO", "CSV", "/NH"],
                            capture_output=True, text=True, timeout=15)
        res["tasklist_llama_swap"] = r2.stdout.strip()
    except Exception as e:
        res["tasklist_error"] = str(e)
    try:
        apps = subprocess.check_output(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory",
                                        "--format=csv,noheader"], text=True, stderr=subprocess.STDOUT, timeout=15).strip()
        res["gpu_compute_apps"] = apps
    except Exception as e:
        res["gpu_compute_apps_error"] = str(e)
    try:
        net = subprocess.check_output(["netstat", "-ano"], text=True, stderr=subprocess.STDOUT, timeout=20)
        listen = {}
        for line in net.splitlines():
            m = re.match(r"\s*TCP\s+(\S+):(\d+)\s+\S+\s+LISTENING\s+(\d+)", line)
            if m and m.group(2) in ("8080", "8081", "8082", "8083", "8084", "8085"):
                listen[m.group(2)] = {"addr": m.group(1), "pid": m.group(3)}
        res["ports_listening_8080_8085"] = listen
    except Exception as e:
        res["netstat_error"] = str(e)
    res["disk"] = {}
    drives = []
    for anchor in (c.ROOT.anchor, c.MODELS.anchor):
        if anchor and anchor not in drives:
            drives.append(anchor)
    for drv in drives:
        try:
            u = shutil.disk_usage(drv)
            res["disk"][drv] = {"total_gb": round(u.total / 1024 ** 3, 1), "used_gb": round(u.used / 1024 ** 3, 1),
                                "free_gb": round(u.free / 1024 ** 3, 1)}
        except Exception as e:
            res["disk"][drv] = {"error": str(e)}
    n_models, b_models = dir_size(c.MODELS)
    res["models"] = {"files": n_models, "bytes": b_models, "gb": round(b_models / 1024 ** 3, 2)}
    n_bak, b_bak = dir_size(c.ROOT / "backups")
    res["backups"] = {"files": n_bak, "bytes": b_bak, "mb": round(b_bak / 1024 ** 2, 1)}
    try:
        res["router_decisions_lines"] = len((c.LOGS / "router-decisions.jsonl").read_text(encoding="utf-8").splitlines())
    except Exception as e:
        res["router_decisions_lines"] = f"error {e}"
    res["runner_processes"] = None
    res["config_valid"] = c.run_config_generator().get("validate_out")
    res["phase4_logs"] = sorted(p.name for p in c.LOGS.glob("phase4-*"))
    res["phase4_scripts"] = sorted(p.name for p in (c.ROOT / "scripts").glob("phase4_*.py"))
    lines.append(f"=== Phase 4 clean stop check {res['time']} ===")
    lines.append(f"llama-swap processes: {res['llama_swap_processes']} | llama-server processes: {res['llama_server_processes']}")
    lines.append(f"tasklist llama-server: {res['tasklist_llama_server']!r}")
    lines.append(f"tasklist llama-swap: {res['tasklist_llama_swap']!r}")
    lines.append(f"GPU: {res['gpu']}")
    lines.append(f"GPU compute apps: {res.get('gpu_compute_apps')!r}")
    lines.append(f"RAM: {res['ram']}")
    lines.append(f"Ports 8080-8085 listening: {res['ports_listening_8080_8085']}")
    lines.append(f"Disk: {res['disk']}")
    lines.append(f"Models: {res['models']}")
    lines.append(f"Backups folder: {res['backups']}")
    lines.append(f"router-decisions.jsonl lines: {res['router_decisions_lines']}")
    lines.append(f"Config validate: {res['config_valid']}")
    lines.append(f"Phase 4 logs ({len(res['phase4_logs'])}): {', '.join(res['phase4_logs'])}")
    lines.append(f"Phase 4 scripts: {', '.join(res['phase4_scripts'])}")
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    c.write_json(OUT_JSON, res)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
