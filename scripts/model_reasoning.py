#!/usr/bin/env python3
"""Pass 105b: reasoning levels come from the model, never from a fixed five.

A local model reads its real levels from config/coding.json (modelReasoning),
a model card file (config/model-cards.json) and llama-swap /v1/models metadata.
An chat-completions compatible endpoint is asked through GET <base>/v1/models; when the
reply carries reasoning metadata (reasoning_levels or a reasoning object with
levels/top/supports_extra) those real levels are shown. When the endpoint does
not say, a plain list is shown and marked as a fallback, never as fact.

"Bubba" is the top option only when the model's true highest level can be
pushed further (extras allowed). On Bubba the model runs at its own highest
real level and our extras run on top: agent loop, self-check, review pass,
sub-agents, widest memory and graph. If the source cannot take extras, the
reply runs at the model's highest real level and the meta line says so.
"""
import json
from pathlib import Path

CANONICAL = ("low", "medium", "high", "ultra")
LEVEL_LABELS = {"low": "Low", "medium": "Medium", "high": "High", "ultra": "Ultra",
                "minimal": "Minimal", "max": "Max", "xhigh": "Extra high", "none": "None"}
DEFAULT_HINTS = {
    "low": "quick answer, short search",
    "medium": "balanced depth",
    "high": "deeper work",
    "ultra": "long work with a self check",
    "minimal": "smallest answer",
    "xhigh": "deep work, named by the source",
    "max": "highest level named by the source",
    "bubba": "the model's highest real level plus our extras",
    "auto": "uses the model's default",
}
BUBBA_EXTRAS = ("agent loop", "self-check", "review pass", "sub-agents",
                "widest memory and graph")
PLAIN_ENDPOINT_LEVELS = ("low", "medium", "high", "ultra")


def load_coding_config(config_dir):
    path = Path(config_dir) / "coding.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_model_cards(config_dir):
    path = Path(config_dir) / "model-cards.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _normalize_levels(raw):
    out = []
    for item in raw or []:
        if isinstance(item, dict):
            lid = str(item.get("id") or item.get("name") or item.get("level") or "").strip().lower()
            if lid and lid not in out:
                out.append(lid)
        elif isinstance(item, str) and item.strip():
            lid = item.strip().lower()
            if lid not in out:
                out.append(lid)
    return out


def extract_model_meta(entry):
    """Pull reasoning metadata from one /v1/models model record, or None."""
    if not isinstance(entry, dict):
        return None
    out = {}
    for key in ("reasoning_levels", "reasoningLevels"):
        if entry.get(key):
            out["levels"] = _normalize_levels(entry.get(key))
    r = entry.get("reasoning")
    if r is None:
        meta = entry.get("metadata") if isinstance(entry.get("metadata"), dict) else {}
        r = meta.get("reasoning")
    if r is None:
        caps = entry.get("capabilities") if isinstance(entry.get("capabilities"), dict) else {}
        r = caps.get("reasoning")
    if isinstance(r, list):
        out["levels"] = _normalize_levels(r)
    elif isinstance(r, dict):
        levels = r.get("levels") or r.get("reasoning_levels") or r.get("supported")
        if levels:
            out["levels"] = _normalize_levels(levels)
        if r.get("top") or r.get("highest"):
            out["top"] = str(r.get("top") or r.get("highest")).strip().lower()
        if isinstance(r.get("supports_extra"), bool):
            out["supports_extra"] = r["supports_extra"]
        elif isinstance(r.get("extras"), bool):
            out["supports_extra"] = r["extras"]
    for key in ("top", "highest"):
        if entry.get(key):
            out.setdefault("top", str(entry.get(key)).strip().lower())
    if isinstance(entry.get("supports_extra"), bool):
        out["supports_extra"] = entry["supports_extra"]
    if not out.get("levels"):
        return None
    return out


def _find_model_entry(models, model_id):
    if not isinstance(models, list):
        return None
    for entry in models:
        if not isinstance(entry, dict):
            continue
        eid = str(entry.get("id") or entry.get("name") or entry.get("model") or "").strip()
        if eid == model_id:
            return entry
    for entry in models:
        if not isinstance(entry, dict):
            continue
        eid = str(entry.get("id") or entry.get("name") or entry.get("model") or "").strip()
        if eid and (eid.endswith("/" + model_id) or model_id.endswith("/" + eid)):
            return entry
    return None


def models_list_from_reply(body):
    if isinstance(body, list):
        return body
    if isinstance(body, dict):
        for key in ("data", "models"):
            if isinstance(body.get(key), list):
                return body[key]
    return []


def _label(level):
    return LEVEL_LABELS.get(level, level[:1].upper() + level[1:] if level else level)


def _hints(cfg):
    out = dict(DEFAULT_HINTS)
    raw = cfg.get("reasoningHints")
    if isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(v, str) and v.strip():
                out[str(k).strip().lower()] = v.strip()
    return out


def _cfg_default_info(cfg):
    cfg_model = cfg.get("modelReasoning") if isinstance(cfg.get("modelReasoning"), dict) else {}
    base = cfg_model.get("default") if isinstance(cfg_model.get("default"), dict) else {}
    tiers = [k for k in (cfg.get("thinkingTiers") or {}).keys() if k != "bubba"]
    levels = _normalize_levels(base.get("levels")) or _normalize_levels(tiers) or list(CANONICAL)
    top = str(base.get("top") or "").strip().lower() or levels[-1]
    if top not in levels:
        top = levels[-1]
    extras = base.get("supports_extra", True)
    return {"levels": levels, "top": top, "supports_extra": bool(extras),
            "declared": True, "note": ""}


def local_info(config_dir, model_id, llama_models=None):
    cfg = load_coding_config(config_dir)
    cfg_model = cfg.get("modelReasoning") if isinstance(cfg.get("modelReasoning"), dict) else {}
    base = _cfg_default_info(cfg)
    info = dict(base)
    mine = cfg_model.get(model_id)
    if isinstance(mine, dict):
        levels = _normalize_levels(mine.get("levels"))
        if levels:
            info["levels"] = levels
        top = str(mine.get("top") or "").strip().lower()
        if top:
            info["top"] = top
        if isinstance(mine.get("supports_extra"), bool):
            info["supports_extra"] = mine["supports_extra"]
        info["declared"] = bool(info["supports_extra"]) or True
        info["note"] = ""
    card = load_model_cards(config_dir).get(model_id)
    if isinstance(card, dict):
        meta = extract_model_meta(card)
        if meta:
            if meta.get("levels"):
                info["levels"] = meta["levels"]
                info["declared"] = True
            if meta.get("top"):
                info["top"] = meta["top"]
            if "supports_extra" in meta:
                info["supports_extra"] = bool(meta["supports_extra"])
    if llama_models:
        entry = _find_model_entry(llama_models, model_id)
        meta = extract_model_meta(entry) if entry else None
        if meta:
            if meta.get("levels"):
                info["levels"] = meta["levels"]
                info["declared"] = True
            if meta.get("top"):
                info["top"] = meta["top"]
            if "supports_extra" in meta:
                info["supports_extra"] = bool(meta["supports_extra"])
    if info["top"] not in info["levels"]:
        info["top"] = info["levels"][-1]
    info["model"] = model_id
    info["source"] = "local"
    return info


def endpoint_info(config_dir, rec, model_id, probe_models=None, own_stack=False):
    """Ask an chat-completions compatible endpoint for reasoning metadata, else plain list."""
    if own_stack:
        info = local_info(config_dir, model_id)
        info["source"] = "endpoint"
        return info
    models = probe_models
    entry = _find_model_entry(models, model_id) if models else None
    meta = extract_model_meta(entry) if entry else None
    if meta and meta.get("levels"):
        levels = meta["levels"]
        top = meta.get("top") if meta.get("top") in levels else levels[-1]
        extras = bool(meta.get("supports_extra", False))
        return {"model": model_id, "source": "endpoint", "levels": levels, "top": top,
                "supports_extra": extras, "declared": True, "note": ""}
    cfg = load_coding_config(config_dir)
    plain = _normalize_levels(cfg.get("plainEndpointLevels")) or list(PLAIN_ENDPOINT_LEVELS)
    return {"model": model_id, "source": "endpoint", "levels": plain, "top": plain[-1],
            "supports_extra": False, "declared": False,
            "note": "This source did not say which reasoning levels the model has, so a plain list is shown."}


def _make_info(config_dir, model_choice, model_id):
    if model_choice.get("kind") == "endpoint":
        rec = model_choice.get("endpoint") or {}
        own = bool(model_choice.get("own_stack"))
        return endpoint_info(config_dir, rec, model_id or model_choice.get("model") or "",
                             probe_models=model_choice.get("probe_models"), own_stack=own)
    return local_info(config_dir, model_id or model_choice.get("model") or "",
                      llama_models=model_choice.get("llama_models"))


def public_info(config_dir, info):
    cfg = load_coding_config(config_dir)
    hints = _hints(cfg)
    levels = []
    for lid in info["levels"]:
        levels.append({"id": lid, "label": _label(lid), "hint": hints.get(lid, "level named by the source")})
    choices = [{"id": "auto", "label": "Auto", "hint": hints.get("auto", DEFAULT_HINTS["auto"])}]
    choices.extend(levels)
    bubba = bool(info.get("supports_extra"))
    if bubba:
        choices.append({"id": "bubba", "label": "Bubba", "hint": hints.get("bubba", DEFAULT_HINTS["bubba"])})
    return {
        "ok": True, "model": info.get("model"), "source": info.get("source"),
        "declared": bool(info.get("declared")), "levels": levels, "choices": choices,
        "top": info.get("top"), "bubba": bubba, "supports_extra": bool(info.get("supports_extra")),
        "note": info.get("note") or "",
        "true_top_level": info.get("top"),
    }


def describe(config_dir, model_choice, model_id=None):
    info = _make_info(config_dir, model_choice, model_id)
    return public_info(config_dir, info)


def _tier_for(level, tiers):
    if level in tiers:
        return level
    order = [k for k in ("low", "medium", "high", "ultra") if k in tiers]
    if not order:
        return next(iter(tiers), "medium")
    if level in CANONICAL:
        idx = CANONICAL.index(level)
        cl = [k for k in CANONICAL if k in tiers]
        best = cl[0] if idx < CANONICAL.index(cl[0]) else cl[-1]
        for k in cl:
            if CANONICAL.index(k) <= idx:
                best = k
        return best
    return order[-1]


def resolve(config_dir, model_choice, model_id, requested, tiers):
    """Validate a requested level against the model's real levels.

    Returns dict with effective, tier_name, true_top, extras, note, info, bubba.
    Raises ValueError when the requested level is not one the model has.
    """
    info = _make_info(config_dir, model_choice, model_id)
    req = str(requested or "auto").strip().lower() or "auto"
    if req == "auto":
        return {"requested": "auto", "effective": "auto", "tier_name": None,
                "true_top": info["top"], "extras": [], "note": info.get("note") or "",
                "bubba": False, "info": info}
    if req == "bubba":
        extras_on = bool(info.get("supports_extra"))
        top = info["top"]
        if extras_on:
            note = (f"Model true top reasoning level: {top}. Bubba extras ran on top: "
                    + ", ".join(BUBBA_EXTRAS) + ".")
            return {"requested": "bubba", "effective": top, "tier_name": "bubba" if "bubba" in tiers
                    else _tier_for(top, tiers), "true_top": top, "extras": list(BUBBA_EXTRAS),
                    "note": note, "bubba": True, "info": info}
        note = (f"Bubba extras cannot run on this source, so the model ran at its highest real "
                f"level ({top}).")
        return {"requested": "bubba", "effective": top, "tier_name": _tier_for(top, tiers),
                "true_top": top, "extras": [], "note": note, "bubba": False, "info": info}
    if req not in info["levels"]:
        offered = ", ".join(info["levels"])
        extra = ", or bubba for its highest level plus extras" if info.get("supports_extra") else ""
        raise ValueError(f"reasoning (thinking) level {req!r} was refused: model {info.get('model')!r} "
                         f"does not offer it. It offers: {offered}{extra}")
    return {"requested": req, "effective": req, "tier_name": _tier_for(req, tiers),
            "true_top": info["top"], "extras": [], "note": info.get("note") or "",
            "bubba": False, "info": info}
