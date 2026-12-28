#!/usr/bin/env python3
"""Front-door swap config builder for llama-swap v284 (pass 138).

The tracked config/llama-swap.yaml is never edited. When an app model id is
mapped to a local GGUF or a chat-completions compatible endpoint, this module builds the
launch config for llama-swap from the tracked config plus those mapping rows and
writes it to the gitignored config/llama-swap.runtime.yaml file. While the
serving API key switch is on, the same runtime file also carries the API key
list (pass 73 behavior). When nothing is mapped and the key is off, llama-swap
starts from the tracked config unchanged.

Generated entries:
  local target   - the app model id gets a model entry that runs llama-server
                   with the user's GGUF file (same command template as the user
                   model fragment), with `--alias <app id>`.
  endpoint target - the app model id gets a model entry whose `cmd` starts
                   scripts/endpoint_bridge.py on 127.0.0.1:${PORT}. llama-swap
                   proxies to it, and it forwards to the endpoint base URL with
                   the API key read from an environment variable.

The endpoint key never lands in YAML. The entry names an environment variable
(BUBBA_SWAP_EP_<hash>) and llama-swap expands ${env.NAME} from its own process
environment into the bridge child. The launchers fill those variables from the
owner-only endpoint key store (website/data/endpoints/endpoint-keys.json).
"""
import hashlib
import os
import re
import sys
from pathlib import Path

import model_limits as mlim
import model_sources as msrc
import modes as bmodes
import serving_auth as sa

ENV_PREFIX = "BUBBA_SWAP_EP_"
RUNTIME_COMMENT = ("# RUNTIME FILE from config/llama-swap.yaml: adds front-door model swaps "
                   "and Bubba Mode model ids. Not tracked in git; do not commit.\n")
_MODEL_KEY_RE = re.compile(r"""^  (?:"([^"]+)"|'([^']+)'|([A-Za-z0-9_.\-]+)):\s*(?:#.*)?$""")
_MODELS_LINE_RE = re.compile(r"^models:\s*(?:#.*)?$")
_ID_STRIP_RE = re.compile(r"[^a-z0-9._-]+")
_ID_SPACE_RE = re.compile(r"\s+")


def target_model_id(name):
    """Public model id from a scanned target name: lowercase, simple characters only.

    Spaces become dashes; only letters, digits, dot, dash and underscore stay.
    Returns None when the name is empty or has no clear characters left, so the
    caller can keep the slot name instead of inventing one (pass 140).
    """
    raw = str(name or "").strip().lower()
    if not raw:
        return None
    s = _ID_SPACE_RE.sub("-", raw)
    s = _ID_STRIP_RE.sub("", s)
    s = re.sub(r"-{2,}", "-", s).strip("-._")
    if not s or not re.match(r"^[a-z0-9][a-z0-9._-]*$", s):
        return None
    return s[:80].rstrip("-._") or None


def endpoint_env_name(endpoint_id):
    """Stable environment variable name for one saved endpoint's key."""
    h = hashlib.sha256(str(endpoint_id or "").encode("utf-8")).hexdigest()[:10].upper()
    return ENV_PREFIX + h


def _registry_models(data_dir):
    data = msrc.read_json_file(Path(data_dir) / "model-sources" / "registry.json", {})
    models = data.get("models") if isinstance(data, dict) else None
    return models if isinstance(models, dict) else {}


def _map_rows(data_dir):
    data = msrc.read_json_file(Path(data_dir) / "model-sources" / "model-map.json", {})
    m = data.get("map") if isinstance(data, dict) else None
    return {str(k): v for k, v in (m or {}).items() if isinstance(v, dict)} if isinstance(m, dict) else {}


def _front_contexts(data_dir):
    """Saved per-model context limits: front door and per local model (pass 138b)."""
    limits = mlim.load_limits(data_dir)
    out = {}
    for key, rec in limits.items():
        ctx = rec.get("context")
        if isinstance(ctx, int) and ctx > 0:
            out[key] = ctx
    return out


def _shipped_block_ranges(lines):
    """Return (region_start, [(model_id, start, end)], region_end) for the models block."""
    mstart, rstart, rend = _split_model_region(lines)
    if mstart is None:
        return None, [], None
    region = lines[rstart:rend]
    key_idx = [i for i, ln in enumerate(region) if _MODEL_KEY_RE.match(ln)]
    bounds = key_idx + [len(region)]
    out = []
    for k in range(len(bounds) - 1):
        s, e = bounds[k], bounds[k + 1]
        while e > s and region[e - 1].strip() == "":
            e -= 1
        m = _MODEL_KEY_RE.match(region[s])
        mid = m.group(1) or m.group(2) or m.group(3)
        out.append((mid, rstart + s, rstart + e))
    return rstart, out, rend


def _patched_shipped_block(lines, mid, ctx):
    """Copy one shipped model block with its --ctx-size line set to ctx."""
    _rstart, ranges, _rend = _shipped_block_ranges(lines)
    for name, s, e in ranges:
        if name != mid:
            continue
        block = list(lines[s:e])
        for i, ln in enumerate(block):
            if re.match(r"^\s*--ctx-size\s+\d+\s*$", ln):
                indent = ln[:len(ln) - len(ln.lstrip())]
                block[i] = f"{indent}--ctx-size {int(ctx)}"
                return block
        return None
    return None


def endpoint_env_from_rows(rows):
    """Environment variables for every saved endpoint that has a key."""
    out = {}
    for r in rows or []:
        if not isinstance(r, dict) or not r.get("id"):
            continue
        key = str(r.get("key") or "")
        if key:
            out[endpoint_env_name(r["id"])] = key
    return out


def endpoint_env(root, data_dir):
    """Environment variables for all saved endpoint keys (never written to logs or files)."""
    return endpoint_env_from_rows(msrc.load_endpoints(Path(data_dir) / "endpoints"))


def merged_env(root, data_dir, extra=None):
    """Copy of the current environment plus the endpoint key variables."""
    env = dict(os.environ)
    env.update(endpoint_env(root, data_dir))
    if extra:
        env.update(extra)
    return env


def endpoint_tools(rec):
    """True/False when the endpoint's tool support is known, else None."""
    if not isinstance(rec, dict):
        return None
    if rec.get("tools_manual") and str(rec.get("tools")) in ("yes", "no"):
        return rec["tools"] == "yes"
    probe = rec.get("tools_probe")
    if probe in ("yes", "no"):
        return probe == "yes"
    tools = str(rec.get("tools") or "")
    if tools in ("yes", "no"):
        return tools == "yes"
    return None


def local_block(app_id, rec, llama_server, alias_id=None, display_name=None):
    """Model entry lines for a local GGUF under its own id, with the slot name as an alias."""
    tools = bool(rec.get("tools", True))
    shown = display_name or rec.get("name") or rec.get("id") or app_id
    lines = [
        f"  {msrc.yaml_quote(app_id)}:",
        f"    name: {msrc.yaml_quote(msrc.yaml_name(shown))}",
    ]
    if alias_id and alias_id != app_id:
        lines.extend(["    aliases:", f"      - {msrc.yaml_quote(alias_id)}"])
    lines += [
        "    cmd: |",
        f"      {msrc.cmd_arg(msrc.yaml_path(llama_server))}",
        "      --host 127.0.0.1",
        "      --port ${PORT}",
        f"      --model {msrc.cmd_arg(msrc.yaml_path(rec['path']))}",
        f"      --alias {msrc.cmd_arg(app_id)}",
        f"      --ctx-size {int(rec.get('context') or 8192)}",
        "      --n-gpu-layers 99",
        "      -fa on",
        "      -ctk q8_0",
        "      -ctv q8_0",
    ]
    if tools:
        lines.append("      --jinja")
    if rec.get("mmproj"):
        lines.append(f"      --mmproj {msrc.cmd_arg(msrc.yaml_path(rec['mmproj']))}")
    lines.append("    proxy: http://127.0.0.1:${PORT}")
    lines.extend([
        "    capabilities:",
        "      disableAuto: true",
        f"      tools: {'true' if tools else 'false'}",
    ])
    return lines


def endpoint_block(app_id, rec, target_model, root, alias_id=None, display_name=None):
    """Model entry lines for an endpoint under its own id, with the slot name as an alias."""
    base = msrc.normalize_base_url(rec.get("base_url") or "")
    name = display_name or f"{rec.get('name') or rec.get('id') or 'Endpoint'} / {target_model}"
    py = msrc.yaml_path(sys.executable)
    script = msrc.yaml_path(Path(root) / "scripts" / "endpoint_bridge.py")
    lines = [
        f"  {msrc.yaml_quote(app_id)}:",
        f"    name: {msrc.yaml_quote(msrc.yaml_name(name))}",
    ]
    if alias_id and alias_id != app_id:
        lines.extend(["    aliases:", f"      - {msrc.yaml_quote(alias_id)}"])
    lines += [
        "    cmd: |",
        f"      {msrc.cmd_arg(py)} -B {msrc.cmd_arg(script)} --port ${{PORT}} --base {msrc.cmd_arg(base)}",
        "    proxy: http://127.0.0.1:${PORT}",
        f"    useModelName: {msrc.yaml_quote(msrc.yaml_name(target_model))}",
        "    checkEndpoint: /health",
    ]
    if str(rec.get("key") or ""):
        env_name = endpoint_env_name(rec["id"])
        lines.append("    env:")
        lines.append(f'      - "BUBBA_ENDPOINT_KEY=${{env.{env_name}}}"')
    tools = endpoint_tools(rec)
    if tools in (True, False):
        lines.extend([
            "    capabilities:",
            "      disableAuto: true",
            f"      tools: {'true' if tools else 'false'}",
        ])
    return lines


def _mode_shipped_block(base_lines, mode_key, model_id, mode_ctx, label):
    """Copy one shipped block for a Mode id: own key, --alias, --ctx-size and dynamic port."""
    block = _patched_shipped_block(base_lines, model_id, mode_ctx)
    if block is None:
        return None
    out = []
    for i, ln in enumerate(block):
        if i == 0 and _MODEL_KEY_RE.match(ln):
            out.append(f"  {msrc.yaml_quote(mode_key)}:")
        elif re.match(r"^\s{4}name:", ln):
            out.append(f"    name: {msrc.yaml_quote(msrc.yaml_name(label))}")
        elif re.match(r"^\s*--alias\s+", ln):
            indent = ln[:len(ln) - len(ln.lstrip())]
            out.append(f"{indent}--alias {msrc.cmd_arg(mode_key)}")
        elif re.match(r"^\s*--port\s+\d+\s*$", ln):
            indent = ln[:len(ln) - len(ln.lstrip())]
            out.append(f"{indent}--port ${{PORT}}")
        elif re.match(r"^\s*proxy:\s*http://127\.0\.0\.1:\d+\s*$", ln):
            out.append("    proxy: http://127.0.0.1:${PORT}")
        else:
            out.append(ln)
    return out


def _remap_routing_members(text, remap):
    """Replace an old slot name in routing group members with its new exposed model id."""
    if not remap:
        return text
    lines = text.split("\n")
    in_routing = False
    out = []
    for ln in lines:
        if re.match(r"^routing:\s*(?:#.*)?$", ln):
            in_routing = True
            out.append(ln)
            continue
        if in_routing and ln.strip() and not ln[0].isspace():
            in_routing = False
        if in_routing:
            m = re.match(r"^(\s*-\s*)(?:\"([^\"]+)\"|'([^']+)'|([A-Za-z0-9_.\-]+))(\s*(?:#.*)?)$", ln)
            if m:
                mid = m.group(2) or m.group(3) or m.group(4)
                if mid in remap:
                    q = '"' if m.group(2) else ("'" if m.group(3) else "")
                    out.append(f"{m.group(1)}{q}{remap[mid]}{q}{m.group(5)}")
                    continue
        out.append(ln)
    return "\n".join(out)


def _ensure_include_aliases(text):
    """Turn on llama-swap's includeAliasesInList so alias ids show in /v1/models too."""
    if re.search(r"^includeAliasesInList\s*:", text, re.M):
        return text
    lines = text.split("\n")
    idx = 0
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s == "" or s.startswith("#"):
            continue
        idx = i
        break
    lines.insert(idx, "includeAliasesInList: true")
    return "\n".join(lines)


def _split_model_region(lines):
    """Return (models_line_index, region_start, region_end) for the top-level models block."""
    mstart = None
    for i, line in enumerate(lines):
        if _MODELS_LINE_RE.match(line):
            mstart = i
            break
    if mstart is None:
        return None, None, None
    mend = len(lines)
    for j in range(mstart + 1, len(lines)):
        s = lines[j]
        if s.strip() == "" or s.lstrip().startswith("#"):
            continue
        if not s[0].isspace():
            mend = j
            break
    return mstart, mstart + 1, mend


def apply_model_blocks(base_text, blocks_by_id, order, remove_ids=()):
    """Replace, add or drop model entries in the top-level models block of a config text."""
    text = base_text.replace("\r\n", "\n")
    lines = text.split("\n")
    mstart, rstart, rend = _split_model_region(lines)
    if mstart is None:
        if not blocks_by_id:
            return text
        raise ValueError("the base llama-swap config has no top-level models: block")
    drop = {str(x) for x in (remove_ids or ())}
    region = lines[rstart:rend]
    region_tail = []
    while region and region[-1].strip() == "":
        region_tail.insert(0, region.pop())
    key_idx = [i for i, ln in enumerate(region) if _MODEL_KEY_RE.match(ln)]
    key_idx.append(len(region))
    out_region = []
    seen = set()
    for k in range(len(key_idx) - 1):
        s, e = key_idx[k], key_idx[k + 1]
        block = region[s:e]
        while block and block[-1].strip() == "":
            block.pop()
        m = _MODEL_KEY_RE.match(block[0])
        mid = m.group(1) or m.group(2) or m.group(3)
        if mid in blocks_by_id:
            out_region.extend(blocks_by_id[mid])
            seen.add(mid)
        elif mid in drop:
            continue
        else:
            out_region.extend(block)
    for mid in order:
        if mid in blocks_by_id and mid not in seen and mid not in {(_MODEL_KEY_RE.match(region[i]).group(1) or _MODEL_KEY_RE.match(region[i]).group(2) or _MODEL_KEY_RE.match(region[i]).group(3)) for i in key_idx[:-1]}:
            out_region.extend(blocks_by_id[mid])
    out = lines[:rstart] + out_region + region_tail + lines[rend:]
    joined = "\n".join(out)
    if text.endswith("\n") and not joined.endswith("\n"):
        joined += "\n"
    return joined


def build_preview(root, base_config_path, data_dir, auth_dir=None, llama_server=None):
    """Read the base config and the current mapping; plan the launch config without writing."""
    base = Path(base_config_path)
    try:
        base_text = base.read_text(encoding="utf-8")
    except Exception as e:
        raise RuntimeError(f"the llama-swap config could not be read: {base} ({type(e).__name__}: {e})")
    registry = _registry_models(data_dir)
    mapping = _map_rows(data_dir)
    endpoint_rows = msrc.load_endpoints(Path(data_dir) / "endpoints")
    endpoints = {r["id"]: r for r in endpoint_rows}
    llama = Path(llama_server) if llama_server else (
        Path(root) / "tools" / "llama.cpp" / "b13435" / "llama-server.exe")
    blocks = {}
    order = []
    overrides = []
    problems = []
    contexts = _front_contexts(data_dir)
    base_lines = base_text.replace("\r\n", "\n").split("\n")
    mapped_ids = set(mapping)
    _rs, shipped_ranges, _re = _shipped_block_ranges(base_lines)
    shipped_ids = [name for name, _s, _e in (shipped_ranges or [])]
    reserved_ids = set(shipped_ids)
    swap_targets = {}
    for app_id in sorted(mapping):
        row = mapping[app_id]
        kind = str(row.get("kind") or "").strip().lower()
        if kind == msrc.MAP_KIND_LOCAL:
            mid = str(row.get("model") or "").strip()
            rec = registry.get(mid)
            if rec is None:
                err = f"The local model {mid or '(none)'} mapped to {app_id} is no longer added."
                problems.append({"app_id": app_id, "kind": "local", "error": err})
                continue
            path = str(rec.get("path") or "")
            if not path or not Path(path).is_file():
                err = f"The file for local model {mid} mapped to {app_id} was not found: {path or '(no path)'}"
                problems.append({"app_id": app_id, "kind": "local", "error": err})
                continue
            mm = str(rec.get("mmproj") or "")
            if mm and not Path(mm).is_file():
                err = f"The vision file for local model {mid} mapped to {app_id} was not found: {mm}"
                problems.append({"app_id": app_id, "kind": "local", "error": err})
                continue
            ctx = contexts.get(mlim.front_key(app_id)) or contexts.get(mlim.local_key(mid))
            rec_use = dict(rec)
            if ctx:
                rec_use["context"] = int(ctx)
            raw_name = rec.get("name") or rec.get("id") or ""
            new_id = target_model_id(raw_name)
            id_note = ""
            if not new_id:
                new_id = app_id
                id_note = f"The target has no clear name, so the slot name {app_id} is kept."
            elif new_id != app_id and (new_id in reserved_ids or new_id in blocks):
                clash = new_id
                new_id = app_id
                id_note = f"The target name {clash} matches another model ID, so the slot name {app_id} is kept."
            alias = app_id if new_id != app_id else None
            blocks[new_id] = local_block(new_id, rec_use, llama, alias_id=alias)
            order.append(new_id)
            swap_targets[app_id] = {"kind": "local", "rec": rec, "new_id": new_id}
            overrides.append({"app_id": app_id, "kind": "local", "model": mid,
                              "id": new_id, "exposed_id": new_id, "alias": alias, "id_note": id_note,
                              "name": rec.get("name") or mid,
                              "label": f"{rec.get('name') or mid} (local GGUF)",
                              "context": int(rec_use.get("context") or 8192),
                              "context_source": "user" if ctx else "model"})
        elif kind == msrc.MAP_KIND_ENDPOINT:
            eid = str(row.get("endpoint_id") or "").strip()
            rec = endpoints.get(eid)
            if rec is None:
                err = f"The endpoint {eid or '(none)'} mapped to {app_id} is no longer saved."
                problems.append({"app_id": app_id, "kind": "endpoint", "error": err})
                continue
            target = str(row.get("model") or "").strip()
            if not target:
                target = str(rec.get("model_id") or (rec.get("models") or [""])[0] or "").strip()
            if not target:
                err = f"The endpoint {eid} mapped to {app_id} has no model id."
                problems.append({"app_id": app_id, "kind": "endpoint", "error": err})
                continue
            new_id = target_model_id(target)
            id_note = ""
            if not new_id:
                new_id = app_id
                id_note = f"The target has no clear name, so the slot name {app_id} is kept."
            elif new_id != app_id and (new_id in reserved_ids or new_id in blocks):
                clash = new_id
                new_id = app_id
                id_note = f"The target name {clash} matches another model ID, so the slot name {app_id} is kept."
            alias = app_id if new_id != app_id else None
            try:
                blocks[new_id] = endpoint_block(new_id, rec, target, root, alias_id=alias)
            except Exception as e:
                problems.append({"app_id": app_id, "kind": "endpoint",
                                 "error": f"The endpoint {eid} mapped to {app_id} could not be used: {e}"})
                continue
            order.append(new_id)
            swap_targets[app_id] = {"kind": "endpoint", "rec": rec, "target": target, "new_id": new_id}
            ectx = contexts.get(mlim.front_key(app_id)) or contexts.get(
                mlim.endpoint_key(rec.get("base_url") or "", target))
            overrides.append({"app_id": app_id, "kind": "endpoint", "model": target,
                              "endpoint_id": eid,
                              "id": new_id, "exposed_id": new_id, "alias": alias, "id_note": id_note,
                              "name": f"{rec.get('name') or eid} / {target}",
                              "label": f"{rec.get('name') or eid} / {target}",
                              "context": int(ectx) if ectx else None,
                              "context_source": "user" if ectx else "model"})
    # Shipped front-door models with a user context limit: copy the tracked block
    # and set its --ctx-size. The tracked config itself is never edited.
    for app_id in sorted(contexts):
        if not app_id.startswith("front:"):
            continue
        name = app_id[len("front:"):]
        if not name or name in mapped_ids or name in blocks:
            continue
        block = _patched_shipped_block(base_lines, name, contexts[app_id])
        if block is None:
            continue
        blocks[name] = block
        order.append(name)
        overrides.append({"app_id": name, "kind": "shipped", "model": name,
                          "id": name, "exposed_id": name, "alias": None, "id_note": "",
                          "name": name, "label": name + " (shipped model)",
                          "context": int(contexts[app_id]), "context_source": "user"})
    # Pass 140: Bubba Modes A-D as pointable model ids (bubba-a .. bubba-d).
    modes_info = []
    mode_skipped = []
    mode_ov = mlim.load_mode_overrides(data_dir)
    current_keys = {nm for nm in reserved_ids if nm not in mapped_ids}
    current_keys.update(blocks.keys())
    alias_names = {o.get("alias") for o in overrides if o.get("alias")}
    for mid in bmodes.MODE_ORDER:
        mdef = bmodes.MODES.get(mid) or {}
        mode_key = "bubba-" + str(mid).lower()
        ov = mode_ov.get(mid) if isinstance(mode_ov, dict) else None
        ov = ov if isinstance(ov, dict) else {}
        mname = mdef.get("name") or mid
        model = ov.get("model") if isinstance(ov.get("model"), str) and ov["model"].strip() else mdef.get("model")
        model = str(model or "").strip()
        mctx = ov.get("context") if (isinstance(ov.get("context"), int)
                                      and not isinstance(ov.get("context"), bool)
                                      and ov.get("context") > 0) else mdef.get("context_limit")
        info = {"id": mode_key, "mode": mid, "name": mname, "model": model,
                "context": int(mctx) if isinstance(mctx, int) else None,
                "listed": False, "reason": ""}
        if model.lower() in ("", "off", "none"):
            info["reason"] = f"Mode {mid} ({mname}) is off, so {mode_key} is not listed."
            modes_info.append(info)
            mode_skipped.append(info)
            continue
        block = None
        reason = ""
        shown_name = model
        shown_label = model
        if model in swap_targets and model in mapping:
            st = swap_targets[model]
            label = f"Bubba Mode {mid} ({mname}) - {model}"
            if st["kind"] == "local":
                rec_use = dict(st["rec"])
                rec_use["context"] = int(mctx or 8192)
                block = local_block(mode_key, rec_use, llama, display_name=label)
                shown_name = st["rec"].get("name") or st["rec"].get("id") or model
            else:
                block = endpoint_block(mode_key, st["rec"], st["target"], root, display_name=label)
                shown_name = f"{st['rec'].get('name') or st['rec'].get('id') or 'Endpoint'} / {st['target']}"
            shown_label = label
        elif model in reserved_ids:
            label = f"Bubba Mode {mid} ({mname}) - {model}"
            block = _mode_shipped_block(base_lines, mode_key, model, int(mctx or 8192), label)
            shown_label = label
            if block is None:
                reason = f"Mode {mid} ({mname}) model {model} is not in the front-door config, so {mode_key} is not listed."
        else:
            reg = registry.get(model)
            if isinstance(reg, dict) and reg.get("path") and Path(str(reg.get("path"))).is_file():
                rec_use = dict(reg)
                rec_use["context"] = int(mctx or 8192)
                label = f"Bubba Mode {mid} ({mname}) - {reg.get('name') or model}"
                block = local_block(mode_key, rec_use, llama, display_name=label)
                shown_name = reg.get("name") or model
                shown_label = label
            else:
                reason = f"Mode {mid} ({mname}) has no available model, so {mode_key} is not listed."
        if block and (mode_key in current_keys or mode_key in alias_names):
            block = None
            reason = f"The mode id {mode_key} matches another model ID, so it is not listed."
        if block:
            blocks[mode_key] = block
            order.append(mode_key)
            current_keys.add(mode_key)
            info["listed"] = True
            info["model_id"] = mode_key
            overrides.append({"app_id": mode_key, "kind": "mode", "mode": mid,
                              "id": mode_key, "exposed_id": mode_key, "alias": None, "id_note": "",
                              "model": model, "name": shown_name, "label": shown_label,
                              "context": int(mctx) if isinstance(mctx, int) else None,
                              "context_source": "user" if isinstance(ov.get("context"), int) else "mode"})
        else:
            info["reason"] = reason or f"Mode {mid} ({mname}) has no model, so {mode_key} is not listed."
        modes_info.append(info)
        if not info["listed"]:
            mode_skipped.append(info)
    mode_note = " ".join(i["reason"] for i in mode_skipped if i.get("reason"))
    remove_ids = {app_id for app_id, st in swap_targets.items() if st.get("new_id") != app_id}
    text = apply_model_blocks(base_text, blocks, order, remove_ids=remove_ids) if blocks else base_text
    text = _remap_routing_members(
        text, {app_id: st["new_id"] for app_id, st in swap_targets.items() if st.get("new_id") != app_id})
    include_aliases = any(o.get("alias") for o in overrides)
    if include_aliases:
        text = _ensure_include_aliases(text)
    adir = Path(auth_dir) if auth_dir else Path(base).parent
    a = sa.read_auth(adir)
    auth_on = bool(a["enabled"] and sa.valid_key(a["key"]))
    uses_runtime = bool(blocks) or auth_on
    rt = sa.runtime_path(adir)
    return {
        "base_path": base, "runtime_path": rt, "auth_dir": adir,
        "uses_runtime": uses_runtime,
        "launch_path": rt if uses_runtime else base,
        "generated": bool(blocks),
        "auth_on": auth_on,
        "text": text,
        "overrides": overrides,
        "problems": problems,
        "contexts": {o["app_id"]: o.get("context") for o in overrides if o.get("context")},
        "env": endpoint_env_from_rows(endpoint_rows),
        "endpoint_count": len(endpoint_rows),
        "modes": modes_info,
        "skipped_modes": mode_skipped,
        "mode_note": mode_note,
        "include_aliases": include_aliases,
        "base_model_ids": shipped_ids,
    }


def _compose_text(preview, key):
    text = preview["text"]
    if preview["auth_on"] and key:
        text = sa.runtime_config_text(text, key)
        if preview["generated"]:
            old = "# RUNTIME FILE from config/llama-swap.yaml: adds the serving API key. Not tracked in git; do not commit.\n"
            new = ("# RUNTIME FILE from config/llama-swap.yaml: adds front-door model swaps and the serving API key. "
                   "Not tracked in git; do not commit.\n")
            text = text.replace(old, new, 1)
        return text
    if preview["generated"]:
        return RUNTIME_COMMENT + text
    return text


def prepare_runtime_config_full(root, auth_dir, base_config_path, data_dir, llama_server=None):
    """Write (or remove) the gitignored launch config and return the full launch plan.

    Writes only when the launch text actually changes, so llama-swap's
    -watch-config reload happens only after a real mapping change.
    Returns a dict with path, text, key, auth_on, generated, overrides, problems, env.
    Raises RuntimeError with plain words when the base config cannot be used.
    """
    adir = Path(auth_dir)
    a = sa.ensure_auth(adir)
    preview = build_preview(root, base_config_path, data_dir, auth_dir=adir, llama_server=llama_server)
    key = a["key"] if (a["enabled"] and sa.valid_key(a["key"])) else None
    # Re-read auth state so the preview matches the key store just ensured.
    preview["auth_on"] = bool(key)
    preview["uses_runtime"] = bool(preview["generated"] or preview["auth_on"])
    rt = sa.runtime_path(adir)
    preview["launch_path"] = rt if preview["uses_runtime"] else preview["base_path"]
    try:
        if preview["uses_runtime"]:
            try:
                text = _compose_text(preview, key)
            except ValueError as e:
                raise RuntimeError(str(e))
            old = None
            try:
                if rt.is_file():
                    old = rt.read_text(encoding="utf-8")
            except Exception:
                old = None
            if old != text:
                sa._atomic_write(rt, text)
            preview["text"] = text
        else:
            try:
                if rt.exists():
                    rt.unlink()
            except Exception:
                pass
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"the runtime llama-swap config could not be written: {type(e).__name__}: {e}")
    preview["key"] = key
    preview["path"] = preview["launch_path"]
    try:
        preview["signature"] = hashlib.sha256(preview["text"].encode("utf-8")).hexdigest()[:16]
    except Exception:
        preview["signature"] = ""
    return preview


def launch_config_path_now(root, auth_dir, base_config_path, data_dir, llama_server=None):
    """Pick the launch config path for the current map and key setting without writing."""
    try:
        a = sa.read_auth(Path(auth_dir))
        auth_on = bool(a["enabled"] and sa.valid_key(a["key"]))
        # Only a usable mapping override changes the launch path when the key is off.
        preview = build_preview(root, base_config_path, data_dir, auth_dir=auth_dir, llama_server=llama_server)
        if preview["generated"] or auth_on:
            return sa.runtime_path(Path(auth_dir))
    except Exception:
        pass
    return Path(base_config_path)


def _served_ids_from_preview(preview):
    """Every exposed model id in the launch config, with the slot alias and mode info."""
    out = []
    overrides = preview.get("overrides") or []
    mapped_ids = {o.get("app_id") for o in overrides if o.get("kind") in ("local", "endpoint")}
    for name in (preview.get("base_model_ids") or []):
        if name not in mapped_ids:
            out.append({"id": name, "alias": None, "kind": "shipped", "model": name,
                        "name": name, "context": None})
    for o in overrides:
        kind = o.get("kind")
        if kind == "mode":
            out.append({"id": o.get("id") or o.get("app_id"), "alias": None, "kind": "mode",
                        "mode": o.get("mode"), "model": o.get("model"),
                        "context": o.get("context"), "name": o.get("name") or o.get("label")})
        elif kind in ("local", "endpoint"):
            out.append({"id": o.get("exposed_id") or o.get("id") or o.get("app_id"),
                        "alias": o.get("alias"), "slot": o.get("app_id"), "kind": kind,
                        "model": o.get("model"), "context": o.get("context"),
                        "name": o.get("name") or o.get("label"),
                        "id_note": o.get("id_note") or ""})
        elif kind == "shipped":
            out.append({"id": o.get("exposed_id") or o.get("id") or o.get("app_id"),
                        "alias": None, "kind": "shipped", "model": o.get("model"),
                        "context": o.get("context"), "name": o.get("name") or o.get("label")})
    return out


def front_door_summary(root, auth_dir, base_config_path, data_dir, last_action=None):
    """Plain UI view of the generated front-door state (no keys, no network)."""
    try:
        preview = build_preview(root, base_config_path, data_dir, auth_dir=auth_dir)
        overrides = list(preview["overrides"])
        problems = list(preview["problems"])
        return {
            "generated": bool(preview["generated"]),
            "mapped_count": len([o for o in overrides if o.get("kind") != "mode"]),
            "overrides": overrides,
            "problems": problems,
            "uses_runtime": bool(preview["uses_runtime"]),
            "auth_on": bool(preview["auth_on"]),
            "config_path": str(sa.runtime_path(Path(auth_dir)) if preview["uses_runtime"]
                               else Path(base_config_path)),
            "base_config": str(base_config_path),
            "last_action": last_action,
            "error": None,
            "modes": list(preview.get("modes") or []),
            "skipped_modes": list(preview.get("skipped_modes") or []),
            "mode_note": preview.get("mode_note") or "",
            "served_ids": _served_ids_from_preview(preview),
            "include_aliases": bool(preview.get("include_aliases")),
        }
    except Exception as e:
        return {
            "generated": False, "mapped_count": 0, "overrides": [], "problems": [],
            "uses_runtime": False, "auth_on": False,
            "config_path": str(base_config_path), "base_config": str(base_config_path),
            "last_action": last_action, "error": f"{type(e).__name__}: {e}",
            "modes": [], "skipped_modes": [], "mode_note": "", "served_ids": [],
            "include_aliases": False,
        }
