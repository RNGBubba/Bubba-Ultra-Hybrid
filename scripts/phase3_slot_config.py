#!/usr/bin/env python3
r"""Config generator: build llama-swap.yaml from config/drafter.json and config/ornith.json.

One setting picks the drafter slot model: drafter.model in config/drafter.json.
Phase 4 adds Bubba 9B (Ornith-1.5-9B) entries from config/ornith.json.
The script reads both files and writes config/llama-swap.yaml (default).
All folder keys come from config/paths.json (root may be on any drive).
  - bubba-4b: Bubba 4B for the default Mode A set (model_4b port from
    service_guard.PORTS, --ctx-size 32768 so rule 1 "reading up to 32k" fits);
    drafting flags come from drafting.mode.
  - bubba-4b-256k: Bubba 4B at 256k (same model_4b port, q8_0 KV, flash attention on), plain.
  - bubba-4b-coding: Bubba 4B plain (no drafter, no MTP) for Mode B (model_4b port, 32768).
  - bubba-slot / bubba-slot-256k: the selected slot model on the slot port (two IDs
    because llama-swap lets a model belong to only one group: Mode A vs Mode D).
  - bubba-9b / bubba-9b-long: Ornith on the ornith port (Mode B short vs Mode C long).
    Model path, flags, context and per-entry MTP on/off come from ornith.json.
  - routing groups main-4k (Mode A), main-256k (Mode D/E), coding-short (Mode B),
    ornith-long (Mode C). Each model ID is in one group only.
Phase 5 adds config/memory.json: the two memory models are checked here (files,
ports, flags) but stay OUT of the llama-swap groups; scripts/memory_service.py
starts them on demand on the memory_embed/memory_rerank ports and serves memory
tools on the memory port, all from service_guard.PORTS.
Phase 6 adds config/jspace.json: the J-Space tool service is checked here (port,
loopback host, paths from config/paths.json, tool list) and listed in the header; it adds no models
or groups because it is a Python service with no model weights on the jspace port.
Phase 7 adds config/graph.json: the graph tool service is checked here (port,
loopback host, database/log paths from config/paths.json, tool list) and listed in the header; it
adds no models or groups (Python service with no model weights on the graph port).
Phase 8 adds config/website.json: the trainer website service is checked here
(port, loopback host, static/data/log paths from config/paths.json, loopback upstreams, chat models)
and listed in the header; it adds no models or groups (Python service, no
weights, on the website port).
Then it validates the YAML with llama-swap.exe -validate.

Run: python -B scripts/phase3_slot_config.py [--draft-mode off|draft-simple|draft-mtp]
         [--ornith-mtp on|off] [--memory-config PATH] [--jspace-config PATH]
         [--graph-config PATH] [--website-config PATH] [--out PATH]
Every run validates the new file with llama-swap -validate before it can replace
an existing config; there is no option to skip validation.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import sys as _bp_sys
from pathlib import Path as _bp_Path
_bp_sys.path.insert(0, str(_bp_Path(__file__).resolve().parent))
import bubba_paths as bp
import service_guard as sg
ROOT = bp.ROOT
CFG = bp.CONFIG
LLAMA_SERVER = bp.TOOLS / "llama.cpp/b13435/llama-server.exe"
LLAMA_SWAP = bp.TOOLS / "llama-swap/v284/llama-swap.exe"
MODEL_4B = bp.MODELS / bp.MODEL_4B_FILENAME


def resolve_inside(value, label):
    """Resolve one config path against the root and require it to stay inside the root."""
    if not isinstance(value, str) or not value.strip():
        raise SystemExit(f"{label} must be a non-empty path string")
    if ".." in Path(value).parts:
        raise SystemExit(f"{label} must not contain '..': {value!r}")
    p = bp.resolve_value(value, ROOT)
    bp.validate_inside(p, ROOT, label)
    return p


def require_loopback_host(host, label):
    if str(host) != "127.0.0.1":
        raise SystemExit(f"{label} host must be 127.0.0.1, got {host!r}")
DEFAULT_DRAFTER = CFG / "drafter.json"
DEFAULT_ORNITH = CFG / "ornith.json"
DEFAULT_MEMORY = CFG / "memory.json"
DEFAULT_JSPACE = CFG / "jspace.json"
DEFAULT_GRAPH = CFG / "graph.json"
DEFAULT_WEBSITE = CFG / "website.json"
WEBSITE_UPSTREAM_PORTS = {"llama_swap": sg.PORTS["llama_swap"], "memory": sg.PORTS["memory"],
                         "jspace": sg.PORTS["jspace"], "graph": sg.PORTS["graph"]}
DEFAULT_OUT = CFG / "llama-swap.yaml"
VALID_DRAFT_MODES = ("off", "draft-simple", "draft-mtp")
PLAIN_4B_FLAGS = ["--n-gpu-layers 99", "-lv 4", "--jinja", "-ctk q8_0", "-ctv q8_0", "-fa on"]


SLOT_RESERVED_PORTS = set(sg.FIXED_PORTS) - {sg.PORTS["slot"]}
ORNITH_RESERVED_PORTS = set(sg.FIXED_PORTS) - {sg.PORTS["ornith"]}


def _use_default_ports_for_shipped(out_path):
    """Shipped config keeps default ports; start_bubba writes the shifted runtime copy."""
    global WEBSITE_UPSTREAM_PORTS, SLOT_RESERVED_PORTS, ORNITH_RESERVED_PORTS
    if not (sg.PORT_BASE_ACTIVE and Path(out_path).resolve() == DEFAULT_OUT.resolve()):
        return False
    sg.PORTS = dict(sg.DEFAULT_PORTS)
    sg.FIXED_PORTS = frozenset(sg.PORTS.values())
    sg.SERVICE_PORTS = {k: sg.PORTS[k] for k in ("memory", "jspace", "graph", "website", "freedive")}
    sg.CHILD_PORTS = {"embed": sg.PORTS["memory_embed"], "rerank": sg.PORTS["memory_rerank"]}
    sg.WEBSITE_PORT = sg.PORTS["website"]
    WEBSITE_UPSTREAM_PORTS = {"llama_swap": sg.PORTS["llama_swap"], "memory": sg.PORTS["memory"],
                              "jspace": sg.PORTS["jspace"], "graph": sg.PORTS["graph"]}
    SLOT_RESERVED_PORTS = set(sg.FIXED_PORTS) - {sg.PORTS["slot"]}
    ORNITH_RESERVED_PORTS = set(sg.FIXED_PORTS) - {sg.PORTS["ornith"]}
    return True


def check_flags(flags, label):
    """Require a list of non-empty flag strings with no newline or double quote."""
    if not isinstance(flags, list) or not flags or not all(isinstance(x, str) and x.strip() for x in flags):
        raise SystemExit(f"{label} flags must be a list of non-empty strings")
    for x in flags:
        if any(ch in x for ch in ("\r", "\n", '"')):
            raise SystemExit(f"{label} flags must not contain newlines or double quotes: {x!r}")
    return flags


def check_port(value, label, reserved):
    if isinstance(value, bool) or not isinstance(value, int):
        raise SystemExit(f"{label} must be an integer port 1-65535, got {value!r}")
    if not (1 <= value <= 65535):
        raise SystemExit(f"{label} must be an integer port 1-65535, got {value!r}")
    if value in set(reserved):
        raise SystemExit(f"{label} {value} collides with another service or model port")
    return value


def check_mapped_port(value, key, label, reserved):
    """Normalize a shipped default or already shifted port to the one map, then check it."""
    if isinstance(value, bool) or not isinstance(value, int) or not (1 <= value <= 65535):
        raise SystemExit(f"{label} must be an integer port 1-65535, got {value!r}")
    if not sg.port_ok(key, value):
        raise SystemExit(f"{label} must be {sg.PORTS[key]} from the one port map, got {value}")
    wanted = sg.PORTS[key]
    if wanted in set(reserved):
        raise SystemExit(f"{label} {wanted} collides with another service or model port")
    return wanted


def load_drafter(path, reserved_ports=None):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    key = data.get("drafter", {}).get("model")
    models = data.get("models", {})
    if key not in models:
        raise SystemExit(f"drafter.model {key!r} is not in the model table {sorted(models)}")
    slot = models[key]
    for field in ("name", "path", "port", "flags"):
        if field not in slot:
            raise SystemExit(f"slot model {key!r} is missing field {field!r}")
    slot_host = (data.get("slot") or {}).get("host", "127.0.0.1")
    require_loopback_host(slot_host, "drafter.json slot")
    slot_port = check_mapped_port(slot["port"], "slot", "drafter.json slot port",
                                  SLOT_RESERVED_PORTS | set(reserved_ports or ()))
    slot = dict(slot)
    slot["port"] = sg.PORTS["slot"]
    check_flags(slot["flags"], f"slot model {key!r}")
    model_path = resolve_inside(slot["path"], f"drafter model {key} path")
    if not model_path.exists():
        raise SystemExit(f"slot model file does not exist: {model_path}")
    slot = dict(slot)
    slot["path"] = str(model_path)
    drafting = dict(data.get("drafting", {}))
    mode = drafting.get("mode", "off")
    if mode not in VALID_DRAFT_MODES:
        raise SystemExit(f"drafting.mode {mode!r} is not one of {VALID_DRAFT_MODES}")
    if mode == "draft-mtp":
        mtp = resolve_inside(drafting.get("mtp_head", ""), "drafting.mtp_head")
        if not mtp.exists():
            raise SystemExit(f"drafting.mtp_head file does not exist: {mtp}")
        drafting["mtp_head"] = str(mtp)
    return data, key, slot, drafting


def load_ornith(path, reserved_ports=None):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    for field in ("model", "name", "port", "flags", "entries"):
        if field not in data:
            raise SystemExit(f"ornith.json is missing field {field!r}")
    if str(data.get("host", "127.0.0.1")) != "127.0.0.1":
        raise SystemExit(f"ornith.json host must be 127.0.0.1, got {data.get('host')!r}")
    o_port = check_mapped_port(data["port"], "ornith", "ornith.json port",
                               ORNITH_RESERVED_PORTS | set(reserved_ports or ()))
    data = dict(data)
    data["port"] = sg.PORTS["ornith"]
    check_flags(data["flags"], "ornith.json")
    if "mtp_flags" in data:
        mf = data["mtp_flags"]
        if not isinstance(mf, list) or not all(
                isinstance(x, str) and x.strip() and not any(ch in x for ch in ("\r", "\n", '"')) for x in mf):
            raise SystemExit("ornith.json mtp_flags must be a list of strings without newlines or double quotes")
    model_path = resolve_inside(data["model"], "ornith model path")
    if not model_path.exists():
        raise SystemExit(f"Ornith model file does not exist: {model_path}")
    data = dict(data)
    data["model"] = str(model_path)
    # Optional LoRA GGUF adapter for llama-server --lora (empty string = off).
    # Added in pass 54: scripts/export_trainer_target.py writes the adapter for the
    # 9B sidecar, the owner copies its path here (or passes --ornith-lora).
    lora = data.get("lora", "")
    if lora is None:
        lora = ""
    if not isinstance(lora, str) or any(ch in lora for ch in ("\r", "\n", '"')):
        raise SystemExit("ornith.json lora must be a path string without newlines or double quotes")
    lora = lora.strip()
    if lora:
        lp = resolve_inside(lora, "ornith.json lora")
        if not lp.is_file():
            raise SystemExit(f"Ornith LoRA adapter file does not exist: {lp}")
        lora = str(lp)
    data["lora"] = lora
    if not isinstance(data["entries"], dict) or not data["entries"]:
        raise SystemExit("ornith.json entries must be a non-empty object")
    for eid, ent in data["entries"].items():
        if not isinstance(eid, str) or not eid.strip() or any(ch in eid for ch in ("\r", "\n", '"')):
            raise SystemExit(f"Ornith entry key must be a non-empty name without newlines or quotes: {eid!r}")
        if not isinstance(ent, dict):
            raise SystemExit(f"Ornith entry {eid!r} must be an object")
        for field in ("name", "ctx"):
            if field not in ent:
                raise SystemExit(f"Ornith entry {eid!r} is missing field {field!r}")
        if not isinstance(ent["name"], str) or not ent["name"].strip() or any(ch in ent["name"] for ch in ("\r", "\n")):
            raise SystemExit(f"Ornith entry {eid!r} name must be a non-empty string without newlines")
        if isinstance(ent["ctx"], bool) or not isinstance(ent["ctx"], int) or ent["ctx"] <= 0:
            raise SystemExit(f"Ornith entry {eid!r} ctx must be a positive integer, got {ent['ctx']!r}")
        if "mtp" in ent and not isinstance(ent["mtp"], bool):
            raise SystemExit(f"Ornith entry {eid!r} mtp must be true or false")
    return data


def load_memory(path):
    """Read config/memory.json and check the memory service + model settings."""
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"memory config file does not exist: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    svc = data.get("service")
    models = data.get("models")
    if not isinstance(svc, dict) or not isinstance(models, dict):
        raise SystemExit("memory.json must hold 'service' and 'models' objects")
    for field in ("name", "host", "port", "data_dir", "database", "ram_limit_gb",
                  "gpu_min_free_mib", "cpu_pair_reserve_gb", "idle_unload_seconds"):
        if field not in svc:
            raise SystemExit(f"memory.json service is missing field {field!r}")
    require_loopback_host(svc["host"], "memory.json service")
    svc_port = check_mapped_port(svc["port"], "memory", "memory.json service port", ())
    svc["port"] = sg.SERVICE_PORTS["memory"]
    svc_port = sg.SERVICE_PORTS["memory"]
    service_paths = {"data_dir": resolve_inside(svc["data_dir"], "memory.json data_dir"),
                     "database": resolve_inside(svc["database"], "memory.json database")}
    for label, p in service_paths.items():
        if label == "database" and p.suffix.lower() != ".db":
            raise SystemExit(f"memory.json database must end in .db, got {p}")
    used_ports = {svc_port}
    for key in ("embed", "rerank"):
        m = models.get(key)
        if not isinstance(m, dict):
            raise SystemExit(f"memory.json models is missing {key!r}")
        for field in ("name", "path", "port", "alias", "mode_flag", "common_flags",
                      "gpu_flags", "cpu_flags"):
            if field not in m:
                raise SystemExit(f"memory model {key!r} is missing field {field!r}")
        mp = resolve_inside(m["path"], f"memory model {key!r} path")
        if not mp.exists():
            raise SystemExit(f"memory model file does not exist: {mp}")
        m["path"] = str(mp)
        want_port = sg.CHILD_PORTS.get(key)
        if want_port is None:
            raise SystemExit(f"memory model {key!r} port must be in the one port map")
        port = check_mapped_port(m["port"], "memory_" + key, f"memory model {key!r} port",
                                 used_ports | (set(sg.FIXED_PORTS) - {want_port}))
        m["port"] = want_port
        used_ports.add(want_port)
        alias = m.get("alias")
        if not isinstance(alias, str) or not alias.strip() or any(ch in alias for ch in ("\r", "\n", '"')):
            raise SystemExit(f"memory model {key!r} alias must be a non-empty string without newlines or double quotes")
        if not isinstance(m["mode_flag"], str):
            raise SystemExit(f"memory model {key!r} mode_flag must be a non-empty string")
        for field in ("common_flags", "gpu_flags", "cpu_flags"):
            if not isinstance(m[field], list):
                raise SystemExit(f"memory model {key!r} {field} must be a list of strings")
        check_flags([m["mode_flag"]] + list(m["common_flags"]) + list(m["gpu_flags"]) + list(m["cpu_flags"]),
                    f"memory model {key!r}")
    return data


def load_jspace(path, reserved_ports=None):
    """Read config/jspace.json and check the J-Space service settings."""
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"J-Space config file does not exist: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    svc = data.get("service")
    if not isinstance(svc, dict):
        raise SystemExit("jspace.json must hold a 'service' object")
    for field in ("name", "host", "port", "data_dir", "ram_limit_gb", "max_workspaces",
                  "max_steps_per_workspace", "max_text_chars", "request_timeout_s",
                  "log_file", "request_log"):
        if field not in svc:
            raise SystemExit(f"jspace.json service is missing field {field!r}")
    require_loopback_host(svc["host"], "jspace.json service")
    reserved = set(reserved_ports or ()) | (set(sg.FIXED_PORTS) - {sg.SERVICE_PORTS["jspace"]})
    for field in ("max_workspaces", "max_steps_per_workspace", "max_text_chars", "request_timeout_s"):
        try:
            value = int(svc[field])
        except Exception:
            raise SystemExit(f"jspace.json {field} must be a positive integer, got {svc[field]!r}")
        if value <= 0:
            raise SystemExit(f"jspace.json {field} must be a positive integer, got {value}")
    port = check_mapped_port(svc["port"], "jspace", "jspace.json service port", reserved)
    svc["port"] = sg.SERVICE_PORTS["jspace"]
    for field in ("data_dir", "log_file", "request_log"):
        resolve_inside(str(svc[field]), f"jspace.json {field}")
    tools = data.get("tools")
    if not isinstance(tools, list) or not tools or not all(isinstance(x, str) and x.strip() for x in tools):
        raise SystemExit("jspace.json tools must be a non-empty list of names")
    for tool in ("jspace_open", "jspace_write_step", "jspace_read", "jspace_list"):
        if tool not in tools:
            raise SystemExit(f"jspace.json tools is missing {tool!r}")
    return data


def load_graph(path, reserved_ports=None):
    """Read config/graph.json and check the graph service settings."""
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"graph config file does not exist: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    svc = data.get("service")
    if not isinstance(svc, dict):
        raise SystemExit("graph.json must hold a 'service' object")
    for field in ("name", "host", "port", "data_dir", "database", "ram_limit_gb", "max_notes",
                  "max_links", "max_title_chars", "max_text_chars", "default_hops", "max_hops",
                  "max_paths", "max_search_seeds", "request_timeout_s", "log_file", "request_log"):
        if field not in svc:
            raise SystemExit(f"graph.json service is missing field {field!r}")
    require_loopback_host(svc["host"], "graph.json service")
    reserved = set(reserved_ports or ()) | (set(sg.FIXED_PORTS) - {sg.SERVICE_PORTS["graph"]})
    for field in ("max_notes", "max_links", "max_title_chars", "max_text_chars",
                  "default_hops", "max_hops", "max_paths", "max_search_seeds", "request_timeout_s"):
        try:
            value = int(svc[field])
        except Exception:
            raise SystemExit(f"graph.json {field} must be a positive integer, got {svc[field]!r}")
        if value <= 0:
            raise SystemExit(f"graph.json {field} must be a positive integer, got {value}")
    if int(svc["default_hops"]) > int(svc["max_hops"]):
        raise SystemExit("graph.json default_hops must be <= max_hops")
    if int(svc["max_hops"]) > 4:
        raise SystemExit("graph.json max_hops above 4 is not allowed")
    port = check_mapped_port(svc["port"], "graph", "graph.json service port", reserved)
    svc["port"] = sg.SERVICE_PORTS["graph"]
    for field in ("data_dir", "database", "log_file", "request_log"):
        resolve_inside(str(svc[field]), f"graph.json {field}")
    tools = data.get("tools")
    if not isinstance(tools, list) or not tools or not all(isinstance(x, str) and x.strip() for x in tools):
        raise SystemExit("graph.json tools must be a non-empty list of names")
    for tool in ("graph_add_note", "graph_add_link", "graph_search", "graph_get",
                 "graph_update_note", "graph_update_link", "graph_delete_note", "graph_delete_link"):
        if tool not in tools:
            raise SystemExit(f"graph.json tools is missing {tool!r}")
    return data


def load_website(path, reserved_ports=None, valid_models=None):
    """Read config/website.json and check the website service settings."""
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"website config file does not exist: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    svc = data.get("service")
    if not isinstance(svc, dict):
        raise SystemExit("website.json must hold a 'service' object")
    for field in ("name", "host", "port", "static_dir", "data_dir", "ram_limit_gb",
                  "request_timeout_s", "chat_timeout_s", "max_tool_rounds", "max_tokens",
                  "max_history", "max_message_chars", "status_cache_s", "log_file", "request_log"):
        if field not in svc:
            raise SystemExit(f"website.json service is missing field {field!r}")
    require_loopback_host(svc["host"], "website.json service")
    reserved = set(reserved_ports or ()) | (set(sg.FIXED_PORTS) - {sg.SERVICE_PORTS["website"]})
    for field in ("request_timeout_s", "chat_timeout_s", "max_tool_rounds", "max_tokens",
                  "max_history", "max_message_chars"):
        try:
            value = int(svc[field])
        except Exception:
            raise SystemExit(f"website.json {field} must be a positive integer, got {svc[field]!r}")
        if value <= 0:
            raise SystemExit(f"website.json {field} must be a positive integer, got {value}")
    try:
        if float(svc["ram_limit_gb"]) <= 0 or float(svc["status_cache_s"]) < 0:
            raise ValueError
    except Exception:
        raise SystemExit("website.json ram_limit_gb must be positive and status_cache_s must be 0 or more")
    port = check_mapped_port(svc["port"], "website", "website.json service port", reserved)
    svc["port"] = sg.SERVICE_PORTS["website"]
    for field in ("static_dir", "data_dir", "log_file", "request_log"):
        resolve_inside(str(svc[field]), f"website.json {field}")
    static_dir = resolve_inside(str(svc["static_dir"]), "website.json static_dir")
    if not static_dir.is_dir() or not (static_dir / "index.html").is_file():
        raise SystemExit(f"website static_dir must exist and hold index.html: {static_dir}")
    upstreams = data.get("upstreams")
    if not isinstance(upstreams, dict):
        raise SystemExit("website.json must hold an 'upstreams' object")
    for key, want_port in WEBSITE_UPSTREAM_PORTS.items():
        url = str(upstreams.get(key) or "").strip().rstrip("/")
        try:
            u = urlsplit(url)
            up_port = u.port
        except Exception:
            raise SystemExit(f"website.json upstream {key!r} must be http://127.0.0.1:{want_port}, got {url!r}")
        if (u.scheme != "http" or u.hostname != "127.0.0.1" or not sg.port_ok(key, up_port)
                or u.path or u.query or u.fragment or u.username is not None or u.password is not None):
            raise SystemExit(f"website.json upstream {key!r} must be http://127.0.0.1:{want_port}, got {url!r}")
        if want_port == port:
            raise SystemExit(f"website.json upstream {key!r} port {want_port} collides with the website port")
        upstreams[key] = f"http://127.0.0.1:{want_port}"
    models = data.get("chat_models")
    if not isinstance(models, list) or not models or not all(isinstance(x, str) and x.strip() for x in models):
        raise SystemExit("website.json chat_models must be a non-empty list of model IDs")
    if valid_models is not None:
        unknown = [m for m in models if m not in valid_models]
        if unknown:
            raise SystemExit(f"website.json chat_models has unknown model ID(s): {', '.join(unknown)}; "
                             f"valid: {', '.join(sorted(valid_models))}")
    order = data.get("tool_precedence")
    if not isinstance(order, list) or sorted(order) != ["graph", "jspace", "memory"]:
        raise SystemExit("website.json tool_precedence must list memory, jspace and graph once each")
    return data


def yaml_path(value):
    """Write an absolute path from config/paths.json so llama-swap works from any start folder."""
    p = Path(str(value))
    if not p.is_absolute():
        p = ROOT / p
    return p.resolve().as_posix()


def yaml_quote(value):
    """Double-quote one command argument or path for the generated llama-swap command."""
    return '"' + str(value).replace('"', '\\"') + '"'


def yaml_name(value):
    """Escape a display name for a double-quoted YAML value."""
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def draft_flag_lines(draft_mode, drafting, slot):
    """Lines added to the bubba-4b cmd for the selected drafting mode."""
    if draft_mode == "off":
        return []
    n_max = str(drafting.get("n_max", 3))
    if draft_mode == "draft-simple":
        return [
            "--spec-type draft-simple",
            f"--spec-draft-model {yaml_quote(yaml_path(slot['path']))}",
            f"--spec-draft-n-max {n_max}",
            "--spec-draft-ngl 99",
            "--spec-draft-type-k q8_0",
            "--spec-draft-type-v q8_0",
        ]
    if draft_mode == "draft-mtp":
        return [
            "--spec-type draft-mtp",
            f"--spec-draft-model {yaml_quote(yaml_path(drafting['mtp_head']))}",
            f"--spec-draft-n-max {n_max}",
            "--spec-draft-type-k q8_0",
            "--spec-draft-type-v q8_0",
        ]
    raise SystemExit(f"unknown draft mode {draft_mode!r}")


def indent(lines, spaces=6):
    pad = " " * spaces
    return "\n".join(pad + line for line in lines)


def server_cmd(port, model, alias, flags, extra=None):
    lines = [
        yaml_quote(yaml_path(LLAMA_SERVER)),
        "--host 127.0.0.1",
        f"--port {port}",
        f"--model {yaml_quote(yaml_path(model))}",
        f"--alias {yaml_quote(alias)}",
    ]
    lines += list(flags)
    lines += list(extra or [])
    return indent(lines)


def ornith_entry_mtp(entry, mtp_override):
    if mtp_override is not None:
        return mtp_override == "on"
    return bool(entry.get("mtp", False))


def render(data, key, slot, drafting, draft_mode, ornith, mtp_override=None, memory=None, jspace=None, graph=None, website=None):
    slot_host = data.get("slot", {}).get("host", "127.0.0.1")
    slot_name = slot["name"]
    slot_flags = list(slot["flags"])
    draft_lines = draft_flag_lines(draft_mode, drafting, slot)

    o_host = ornith.get("host", "127.0.0.1")
    o_port = ornith["port"]
    o_model = ornith["model"]
    o_flags = list(ornith["flags"])
    o_mtp_flags = list(ornith.get("mtp_flags", []))
    o_lora = ornith.get("lora") or ""
    o_lora_flags = (["--lora " + yaml_quote(yaml_path(o_lora))] if o_lora else [])
    o_entries = ornith["entries"]
    o_mtp_state = {eid: ornith_entry_mtp(ent, mtp_override) for eid, ent in o_entries.items()}
    mtp_summary = ", ".join(f"{eid}={'on' if v else 'off'}" for eid, v in o_mtp_state.items())
    long_ctx = max(int(ent["ctx"]) for ent in o_entries.values())

    group_members = {
        "main-4k": ["bubba-4b", "bubba-slot"],
        "main-256k": ["bubba-4b-256k", "bubba-slot-256k"],
        "coding-short": ["bubba-4b-coding"] + [eid for eid in ("bubba-9b",) if eid in o_entries],
        "ornith-long": [eid for eid in ("bubba-9b-long",) if eid in o_entries],
    }
    if not group_members["coding-short"][1:]:
        group_members["coding-short"] = ["bubba-4b-coding", "bubba-9b"]
    if not group_members["ornith-long"]:
        group_members["ornith-long"] = ["bubba-9b-long"]
    group_labels = {
        "main-4k": "Mode A (4B + slot)",
        "main-256k": "Mode D/E (4B 256k + slot router)",
        "coding-short": "Mode B (4B plain + Ornith short)",
        "ornith-long": "Mode C (Ornith alone, long)",
    }

    y = []
    y.append("# Bubba 4B Ultra Hybrid - llama-swap config")
    y.append("# GENERATED FILE - do not edit by hand.")
    y.append("# Source: config/drafter.json, config/ornith.json, config/memory.json, config/jspace.json, config/graph.json, config/website.json (folders from config/paths.json)")
    y.append("#   (edit those files, then run: python -B scripts/phase3_slot_config.py)")
    y.append(f"# Selected drafter: {key} ({slot_name}) | drafting mode: {draft_mode}")
    y.append(f"# Ornith MTP: {mtp_summary}")
    y.append(f"# Ornith LoRA adapter (llama-server --lora): {o_lora if o_lora else 'off'}")
    y.append("# Port map (plan 01-gameplan.md §4.1, draft 4):")
    y.append(f"#   {sg.PORTS['llama_swap']} llama-swap front: one chat-completions compatible address for all clients")
    y.append(f"#   {sg.PORTS['model_4b']} Bubba 4B: bubba-4b (Mode A, 32768), bubba-4b-256k (Mode D/E), bubba-4b-coding (Mode B, plain 32768)")
    y.append(f"#   {sg.PORTS['slot']} drafter slot: bubba-slot (Mode A group) and bubba-slot-256k (Mode D group)")
    y.append(f"#   {sg.PORTS['ornith']} Bubba 9B (Ornith-1.5-9B): " + ", ".join(f"{eid} (Mode {'B' if eid == 'bubba-9b' else 'C'}, {ent['ctx']})" for eid, ent in o_entries.items()))
    if memory:
        ms = memory["service"]
        me = memory["models"]["embed"]
        mr = memory["models"]["rerank"]
        y.append(f"#   {ms['port']} memory service (scripts/memory_service.py): {ms['name']}; data {ms['database']}")
        y.append(f"#   {me['port']} {me['alias']} ({me['name']}) and {mr['port']} {mr['alias']} ({mr['name']}) are started on demand by the memory service, not by llama-swap groups")
    else:
        y.append(f"#   {sg.SERVICE_PORTS['memory']} tool services (memory, J-Space, graph, tool router): later phases")
    if jspace:
        js = jspace["service"]
        y.append(f"#   {js['port']} J-Space service (scripts/jspace_service.py): {js['name']}; data {js['data_dir']}; no model weights (hosted separately from memory on {sg.PORTS['memory']})")
    if graph:
        gs = graph["service"]
        y.append(f"#   {gs['port']} Graph service (scripts/graph_service.py): {gs['name']}; data {gs['database']}; no model weights (hosted separately from memory on {sg.PORTS['memory']} and J-Space on {sg.PORTS['jspace']})")
    if website:
        ws = website["service"]
        y.append(f"#   {ws['port']} Website (scripts/website_service.py): {ws['name']}; static {ws['static_dir']}; local UI, model/service status and tool-loop chat; no model weights")
    y.append("# Groups (each model ID is in one group only; swap: false + exclusive: true):")
    for gname in ("main-4k", "main-256k", "coding-short", "ornith-long"):
        y.append(f"#   {gname} = {group_labels[gname]}: {', '.join(group_members[gname])}")
    y.append("# All servers bind to 127.0.0.1 only. Disk: install root from config/paths.json.")
    y.append("# Log: llama-swap v284 has no log-file key. Start it through Start-Bubba.cmd,")
    y.append("#   scripts/start_bubba.py or phase3_common.Swap; stdout/stderr is redirected to logs/bubba-llama-swap.stdout.log.")
    y.append("healthCheckTimeout: 180")
    y.append("logLevel: info")
    y.append('logTimeFormat: "2006-01-02 15:04:05"')
    y.append('logToStdout: "proxy,upstream,http"')
    y.append("")
    y.append("routing:")
    y.append("  router:")
    y.append("    use: group")
    y.append("    settings:")
    y.append("      groups:")
    for gname in ("main-4k", "main-256k", "coding-short", "ornith-long"):
        y.append(f"        {gname}:")
        y.append("          swap: false")
        y.append("          exclusive: true")
        y.append("          members:")
        for m in group_members[gname]:
            y.append(f'            - "{yaml_name(m)}"')
    y.append("")
    y.append("models:")
    y.append('  "bubba-4b":')
    y.append('    name: "Bubba 4B (Mode A)"')
    y.append("    cmd: |")
    y.append(server_cmd(sg.PORTS["model_4b"], MODEL_4B, "bubba-4b",
                        ["--ctx-size 32768"] + PLAIN_4B_FLAGS, draft_lines))
    y.append(f"    proxy: http://127.0.0.1:{sg.PORTS['model_4b']}")
    y.append('  "bubba-4b-256k":')
    y.append('    name: "Bubba 4B (256k, Mode D/E)"')
    y.append("    cmd: |")
    y.append(server_cmd(sg.PORTS["model_4b"], MODEL_4B, "bubba-4b-256k",
                        ["--ctx-size 262144"] + PLAIN_4B_FLAGS))
    y.append(f"    proxy: http://127.0.0.1:{sg.PORTS['model_4b']}")
    y.append('  "bubba-4b-coding":')
    y.append('    name: "Bubba 4B (Mode B, coding, plain)"')
    y.append("    cmd: |")
    y.append(server_cmd(sg.PORTS["model_4b"], MODEL_4B, "bubba-4b-coding",
                        ["--ctx-size 32768"] + PLAIN_4B_FLAGS))
    y.append(f"    proxy: http://127.0.0.1:{sg.PORTS['model_4b']}")
    y.append('  "bubba-slot":')
    y.append(f'    name: "Slot: {yaml_name(slot_name)}"')
    y.append("    cmd: |")
    y.append(server_cmd(slot["port"], slot["path"], "bubba-slot", slot_flags))
    y.append(f"    proxy: http://{slot_host}:{slot['port']}")
    y.append('  "bubba-slot-256k":')
    y.append(f'    name: "Slot router: {yaml_name(slot_name)}"')
    y.append("    cmd: |")
    y.append(server_cmd(slot["port"], slot["path"], "bubba-slot-256k", slot_flags))
    y.append(f"    proxy: http://{slot_host}:{slot['port']}")
    for eid, ent in o_entries.items():
        extra = list(o_lora_flags) + (o_mtp_flags if o_mtp_state[eid] else [])
        y.append(f'  "{yaml_name(eid)}":')
        y.append(f'    name: "{yaml_name(ent["name"])}"')
        y.append("    cmd: |")
        y.append(server_cmd(o_port, o_model, eid, [f"--ctx-size {ent['ctx']}"] + o_flags, extra))
        y.append(f"    proxy: http://{o_host}:{o_port}")
    y.append("")
    return "\n".join(y), o_mtp_state


def validate(path):
    proc = subprocess.run(
        [str(LLAMA_SWAP), "-config", str(path), "-validate"],
        capture_output=True, text=True, timeout=60,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out.strip()


def main():
    ap = argparse.ArgumentParser(description="Generate llama-swap.yaml from drafter.json, ornith.json, memory.json, jspace.json, graph.json and website.json")
    ap.add_argument("--drafter-config", default=str(DEFAULT_DRAFTER))
    ap.add_argument("--ornith-config", default=str(DEFAULT_ORNITH))
    ap.add_argument("--memory-config", default=str(DEFAULT_MEMORY))
    ap.add_argument("--jspace-config", default=str(DEFAULT_JSPACE))
    ap.add_argument("--graph-config", default=str(DEFAULT_GRAPH))
    ap.add_argument("--website-config", default=str(DEFAULT_WEBSITE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--draft-mode", choices=VALID_DRAFT_MODES, default=None,
                    help="override drafting.mode from drafter.json (tests only)")
    ap.add_argument("--ornith-mtp", choices=("on", "off"), default=None,
                    help="override per-entry MTP on/off in ornith.json (tests only)")
    ap.add_argument("--ornith-lora", default=None,
                    help="override ornith.json lora adapter path (absolute or root-relative); 'off' disables")
    args = ap.parse_args()
    _use_default_ports_for_shipped(args.out)

    ornith = load_ornith(args.ornith_config)
    if args.ornith_lora is not None:
        raw_lora = str(args.ornith_lora).strip()
        if raw_lora.lower() in ("", "off", "none"):
            ornith["lora"] = ""
        else:
            if any(ch in raw_lora for ch in ("\r", "\n", '"')):
                raise SystemExit("--ornith-lora must be a path without newlines or double quotes")
            lp = resolve_inside(raw_lora, "--ornith-lora")
            if not lp.is_file():
                raise SystemExit(f"Ornith LoRA adapter file does not exist: {lp}")
            ornith["lora"] = str(lp)
    memory = load_memory(args.memory_config)
    reserved = {int(memory["service"]["port"])} | {int(m["port"]) for m in memory["models"].values()}
    jspace = load_jspace(args.jspace_config, reserved_ports=reserved)
    reserved = reserved | {int(jspace["service"]["port"])}
    graph = load_graph(args.graph_config, reserved_ports=reserved)
    reserved = reserved | {int(graph["service"]["port"])}
    valid_models = {"bubba-4b", "bubba-4b-256k", "bubba-4b-coding", "bubba-slot", "bubba-slot-256k"} | set(ornith["entries"].keys())
    website = load_website(args.website_config, reserved_ports=reserved, valid_models=valid_models)
    website_port = int(website["service"]["port"])
    check_port(ornith["port"], "ornith.json port", ORNITH_RESERVED_PORTS | reserved | {website_port})
    reserved = reserved | {website_port, int(ornith["port"])}
    data, key, slot, drafting = load_drafter(args.drafter_config, reserved_ports=reserved)
    draft_mode = args.draft_mode or drafting.get("mode", "off")
    text, mtp_state = render(data, key, slot, drafting, draft_mode, ornith, args.ornith_mtp, memory, jspace, graph, website)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = out.with_name(f"{out.stem}.tmp-{os.getpid()}{out.suffix}")
    validate_exit = 0
    validate_out = ""
    try:
        tmp_out.write_text(text, encoding="utf-8", newline="\n")
        validate_exit, validate_out = validate(tmp_out)
        if validate_exit == 0:
            if out.exists():
                import shutil
                import time
                hist = bp.BACKUPS / "config-history"
                hist.mkdir(parents=True, exist_ok=True)
                stamp = time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
                shutil.copy2(out, hist / f"{out.stem}-{stamp}{out.suffix}")
            os.replace(tmp_out, out)
    except SystemExit:
        raise
    except Exception as e:
        raise SystemExit(f"could not write, back up or replace the config; old file kept: {e}")
    finally:
        try:
            if tmp_out.exists():
                tmp_out.unlink()
        except Exception:
            pass
    summary = {
        "drafter_model": key,
        "drafter_name": slot["name"],
        "drafter_path": slot["path"],
        "slot_port": slot["port"],
        "draft_mode": draft_mode,
        "ornith_model": ornith["model"],
        "ornith_lora": ornith.get("lora") or "",
        "ornith_port": ornith["port"],
        "ornith_entries": {eid: {"ctx": ent["ctx"], "mtp": mtp_state[eid], "name": ent["name"]}
                           for eid, ent in ornith["entries"].items()},
        "memory": {
            "service": memory["service"]["name"],
            "host": memory["service"]["host"],
            "port": memory["service"]["port"],
            "database": memory["service"]["database"],
            "data_dir": memory["service"]["data_dir"],
            "models": {k: {"name": m["name"], "alias": m["alias"], "port": m["port"],
                           "mode_flag": m["mode_flag"]}
                       for k, m in memory["models"].items()},
        },
        "jspace": {
            "service": jspace["service"]["name"],
            "host": jspace["service"]["host"],
            "port": jspace["service"]["port"],
            "data_dir": jspace["service"]["data_dir"],
            "tools": list(jspace["tools"]),
            "models_added": 0,
        },
        "graph": {
            "service": graph["service"]["name"],
            "host": graph["service"]["host"],
            "port": graph["service"]["port"],
            "data_dir": graph["service"]["data_dir"],
            "database": graph["service"]["database"],
            "tools": list(graph["tools"]),
            "models_added": 0,
        },
        "website": {
            "service": website["service"]["name"],
            "host": website["service"]["host"],
            "port": website["service"]["port"],
            "static_dir": website["service"]["static_dir"],
            "data_dir": website["service"]["data_dir"],
            "upstreams": dict(website["upstreams"]),
            "chat_models": list(website["chat_models"]),
            "models_added": 0,
        },
        "out": str(out),
        "bytes": out.stat().st_size if out.exists() else None,
    }
    summary["validate_exit"] = validate_exit
    summary["validate_out"] = validate_out
    summary["live_config_written"] = validate_exit == 0
    print(json.dumps(summary, ensure_ascii=False))
    if validate_exit != 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
