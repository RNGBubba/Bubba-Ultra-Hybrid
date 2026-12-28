#!/usr/bin/env python3
"""Pass 131b: Bubba Modes A-D (Quick, Standard, Deep, Max).

Rules first, no model call. The score uses plain keyword and shape signals:
  code 0.30, reasoning 0.25, technical 0.25, length 0.10,
  simple -0.05, multi-step 0.03, question mark 0.02.
Below 0.15 is A Quick, 0.15 to 0.35 is B Standard, above 0.35 is C Deep.
Mode D Max is picked by hand (or when a mode's model is missing, the fallback
chain tries D, then C, then B, then A).
"""
import re

WEIGHTS = {
    "code": 30,
    "reasoning": 25,
    "technical": 25,
    "length": 10,
    "simple": -5,
    "multi_step": 3,
    "question": 2,
}

MODE_ORDER = ("A", "B", "C", "D")
DEFAULT_MODE = "B"
FALLBACK_ORDER = ("D", "C", "B", "A")

MODES = {
    "A": {
        "id": "A", "name": "Quick", "default": False,
        "title": "Bubba Mode A - Quick",
        "desc": "Short, simple answers.",
        "model": "bubba-4b",
        "models": ["bubba-4b"],
        "reasoning": "low",
        "rounds": 1,
        "self_check": 0,
        "retry": False,
        "subagent": 0,
        "context": "8k",
        "context_limit": 8192,
        "wait": "2-8 s",
    },
    "B": {
        "id": "B", "name": "Standard", "default": True,
        "title": "Bubba Mode B - Standard",
        "desc": "Every-day chat. Good default.",
        "model": "bubba-9b",
        "models": ["bubba-9b", "bubba-4b"],
        "reasoning": "low",
        "rounds": 2,
        "self_check": 0,
        "retry": False,
        "subagent": 0,
        "context": "32k",
        "context_limit": 32768,
        "wait": "5-20 s",
    },
    "C": {
        "id": "C", "name": "Deep", "default": False,
        "title": "Bubba Mode C - Deep",
        "desc": "Coding, analysis, multi-step work.",
        "model": "bubba-9b-long",
        "models": ["bubba-9b-long", "bubba-9b"],
        "reasoning": "medium",
        "rounds": 5,
        "self_check": 1,
        "retry": False,
        "subagent": 0,
        "context": "256k",
        "context_limit": 262144,
        "wait": "20-90 s",
    },
    "D": {
        "id": "D", "name": "Max", "default": False,
        "title": "Bubba Mode D - Max",
        "desc": "Hardest jobs. Slowest.",
        "model": "bubba-9b-long",
        "models": ["bubba-9b-long", "bubba-9b", "bubba-4b-256k", "bubba-4b-coding", "bubba-4b"],
        "reasoning": "high",
        "rounds": 6,
        "self_check": 1,
        "retry": True,
        "subagent": 1,
        "context": "256k",
        "context_limit": 262144,
        "wait": "1-5 min",
    },
}

CODE_WORDS = (
    "code", "coding", "python", "javascript", "typescript", "function", "bug", "debug",
    "refactor", "compile", "error", "traceback", "stack trace", "unit test", "api call",
    "regex", "sql", "git", "commit", "class ", "def ", "import ", "```",
)
REASONING_WORDS = (
    "think harder", "think carefully", "be thorough", "take your time", "reason",
    "reasoning", "prove", "proof", "analyze", "analyse", "compare", "evaluate",
    "step by step", "trade-off", "tradeoff", "why does", "why is", "explain why",
    "plan", "design", "strategy", "derive", "logic",
)
TECHNICAL_WORDS = (
    "algorithm", "database", "protocol", "security", "encryption", "network",
    "architecture", "configuration", "config", "server", "latency", "throughput",
    "api", "sql", "gpu", "memory", "cache", "concurrency", "deployment",
)
SIMPLE_WORDS = (
    "hi", "hello", "hey", "thanks", "thank you", "quick", "short answer", "rewrite",
    "what is", "who is", "when is", "where is", "define",
)
MULTI_STEP_RE = re.compile(
    r"(^|\n)\s*(1[.)]\s*.*\n\s*2[.)]|first\b.*\bthen\b|step 1\b|\bthen\b.*\bnext\b|"
    r"\bafter that\b|\bfinally\b)", re.IGNORECASE)
PATH_RE = re.compile(r"[\w.-]+/[\\/][\w./\\-]+|\b[\w-]+\.(py|js|ts|json|md|c|cpp|h|java|go|rs)\b", re.IGNORECASE)


def _has_word(text, word):
    if word.startswith("```"):
        return "```" in text
    if word.endswith(" ") and word == "class ":
        return re.search(r"\bclass\s+\w+", text, re.IGNORECASE) is not None
    if word == "def ":
        return re.search(r"\bdef\s+\w+\s*\(", text) is not None
    if word == "import ":
        return re.search(r"(^|\n)\s*(import|from)\s+\w+", text) is not None
    if word == "step 1" or " " in word and not word.startswith("```"):
        return re.search(r"\b" + re.escape(word.strip()) + r"\b", text, re.IGNORECASE) is not None
    return re.search(r"\b" + re.escape(word.strip()) + r"\b", text, re.IGNORECASE) is not None


def signals(message):
    """Return the fired signal names for one message (set order is stable)."""
    text = str(message or "")
    low = text.lower()
    words = low.split()
    fired = []
    if "```" in text or PATH_RE.search(text) or any(_has_word(low, w.strip().lower()) for w in CODE_WORDS):
        fired.append("code")
    if any(_has_word(low, w.strip().lower()) for w in REASONING_WORDS):
        fired.append("reasoning")
    if any(_has_word(low, w.strip().lower()) for w in TECHNICAL_WORDS):
        fired.append("technical")
    if len(words) >= 40 or len(text) >= 1600:
        fired.append("length")
    if words and any(low.strip() == w or _has_word(low, w) for w in SIMPLE_WORDS):
        fired.append("simple")
    if MULTI_STEP_RE.search(text):
        fired.append("multi_step")
    if "?" in text:
        fired.append("question")
    return fired


def score_message(message):
    """Return {score, signals, mode, reason} for one message (no model call)."""
    fired = signals(message)
    total = sum(WEIGHTS[s] for s in fired)
    score = round(total / 100.0, 2)
    return {"score": score, "signals": fired, "mode": classify_score(score),
            "reason": reason_text(fired)}


def classify_score(score):
    """Below 0.15 is A, 0.15 to 0.35 is B, above 0.35 is C."""
    s = round(float(score), 2)
    if s < 0.15:
        return "A"
    if s <= 0.35:
        return "B"
    return "C"


def reason_text(fired):
    """One plain phrase for the mode badge, for example 'long code question'."""
    fs = set(fired)
    parts = []
    if "length" in fs:
        parts.append("long")
    if "multi_step" in fs:
        parts.append("multi-step")
    if "code" in fs:
        parts.append("code")
    elif "reasoning" in fs:
        parts.append("reasoning")
    elif "technical" in fs:
        parts.append("technical")
    if "simple" in fs and not parts:
        return "short simple question"
    if not parts:
        if "question" in fs:
            return "simple question"
        return "plain message"
    if "question" in fs or "simple" in fs:
        parts.append("question")
    else:
        parts.append("message")
    return " ".join(parts)


def _effective(mode_id, overrides=None):
    """One mode dict with the saved model/context override applied (pass 138b)."""
    m = MODES.get(str(mode_id or "").upper())
    if not m:
        return None
    out = {k: (list(v) if isinstance(v, list) else v) for k, v in m.items()}
    ov = (overrides or {}).get(m["id"]) if isinstance(overrides, dict) else None
    if isinstance(ov, dict):
        if isinstance(ov.get("model"), str) and ov["model"].strip():
            out["model"] = ov["model"].strip()
        ctx = ov.get("context")
        if isinstance(ctx, int) and not isinstance(ctx, bool) and ctx > 0:
            out["context_limit"] = int(ctx)
    return out


def mode_public(mode_id, overrides=None):
    m = _effective(mode_id, overrides)
    if not m:
        return None
    return {k: (list(v) if isinstance(v, list) else v) for k, v in m.items()}


def mode_list(overrides=None):
    return [mode_public(mid, overrides) for mid in MODE_ORDER]


def off_info(reason="manual model and reasoning picks are used as they are"):
    """Mode Off: no mode rule picks anything; manual picks are used as they are."""
    return {
        "mode": "off", "mode_id": "off", "off": True, "name": "Off",
        "title": "Mode Off", "desc": "No mode rules. Your model and reasoning picks are used as they are.",
        "model": None, "reason": reason, "requested_mode": "off", "fallback": False,
        "fallback_line": "", "manual": False, "manual_pick": False, "score": None,
        "signals": [], "rounds": 0, "reasoning": None, "self_check": 0, "retry": False,
        "subagent": 0, "context_limit": None, "applied": False,
    }


def mode_title(mode_id):
    m = MODES.get(str(mode_id or "").upper())
    return m["title"] if m else ""


def pick_model(mode_id, available, overrides=None):
    """First model preference of one mode that is in the available list, or None."""
    m = _effective(mode_id, overrides)
    if not m:
        return None
    avail = set(str(x) for x in (available or []))
    return m["model"] if m["model"] in avail else None


def resolve_mode(requested_mode, available, message=None, route_reason=None, sticky=None, overrides=None):
    """Resolve one mode and model, with the D > C > B > A fallback chain.

    requested_mode: 'A'..'D' (by hand), or None/'auto' for a rule pick.
    sticky: a kept mode pin dict {mode, manual, model, reason}. A hand-picked
            pin stays until the user changes the picker: choosing Auto clears it,
            while an auto-chosen pin is kept for the chat.
    Returns {mode, model, reason, requested_mode, fallback, fallback_line,
             manual, score, signals}.
    """
    avail = [str(x) for x in (available or [])]
    req = str(requested_mode or "auto").strip()
    manual_pick = req.upper() in MODES
    sticky_used = (not manual_pick and isinstance(sticky, dict) and sticky.get("mode") in MODES
                   and not sticky.get("manual"))
    if manual_pick:
        wanted = req.upper()
        why = "you picked this mode"
        sinfo = {"score": None, "signals": [], "reason": ""}
    elif sticky_used:
        wanted = sticky["mode"]
        why = sticky.get("reason") or "kept for this chat"
        sinfo = {"score": sticky.get("score"), "signals": sticky.get("signals") or [],
                 "reason": why}
    else:
        sinfo = score_message(message or "")
        wanted = sinfo["mode"]
        why = sinfo["reason"]
    chosen = None
    model = pick_model(wanted, avail, overrides)
    if model:
        chosen = wanted
    else:
        # Drop to a lower mode first (D > C > B > A). Only when no lower mode has a
        # model, try the higher modes in order so chat still answers.
        wanted_idx = MODE_ORDER.index(wanted)
        candidates = list(reversed(MODE_ORDER[:wanted_idx])) + list(MODE_ORDER[wanted_idx + 1:])
        for cand in candidates:
            model = pick_model(cand, avail, overrides)
            if model:
                chosen = cand
                break
    if chosen is None:
        # No listed mode model is available: use the first offered model under A.
        model = avail[0] if avail else _effective(wanted, overrides)["model"]
        chosen = "A"
    fallback = chosen != wanted
    fallback_line = ""
    if fallback:
        fallback_line = (f"Mode {wanted} needs a model that is not installed here, "
                         f"so Mode {chosen} ({MODES[chosen]['name']}) ran this reply.")
    eff = _effective(chosen, overrides)
    info = {
        "mode": chosen,
        "mode_id": chosen,
        "name": MODES[chosen]["name"],
        "title": MODES[chosen]["title"],
        "desc": MODES[chosen]["desc"],
        "model": model,
        "reason": why if not fallback else f"{MODES[chosen]['name']} fallback: {why}",
        "requested_mode": wanted,
        "fallback": fallback,
        "fallback_line": fallback_line,
        "manual": bool(manual_pick),
        "manual_pick": manual_pick,
        "score": sinfo.get("score"),
        "signals": sinfo.get("signals") or [],
        "rounds": MODES[chosen]["rounds"],
        "reasoning": MODES[chosen]["reasoning"],
        "self_check": MODES[chosen]["self_check"],
        "retry": MODES[chosen]["retry"],
        "subagent": MODES[chosen]["subagent"],
        "context_limit": eff.get("context_limit"),
    }
    return info


def badge_text(mode_info):
    """Small line under a reply: which mode ran, the model that answered, and why.

    The model comes from answered_model (the id that really served the reply)
    when the service has resolved it. When the mode rules were not applied
    (a hand-picked model), the line says so instead of naming an unused mode.
    """
    if not isinstance(mode_info, dict):
        return ""
    answered = str(mode_info.get("answered_model") or mode_info.get("model") or "")
    model_txt = answered
    if model_info_label(answered):
        model_txt = f"{model_info_label(answered)} ({answered})"
    mid = mode_info.get("mode")
    if not mid:
        return ""
    if mid == "off" or mode_info.get("off"):
        return f"Mode Off \u00b7 {model_txt or 'manual pick'} \u2014 manual model and reasoning picks are used as they are"
    if mode_info.get("applied") is False:
        return f"Model {model_txt} \u2014 you picked this model; mode rules were not used"
    name = mode_info.get("name") or MODES.get(mid, {}).get("name", "")
    reason = mode_info.get("reason") or ""
    line = f"Mode {mid} \u00b7 {name} \u00b7 {model_txt}"
    if reason:
        line += f" \u2014 {reason}"
    return line


def fallback_from(current_mode, available, exclude_models=(), overrides=None):
    """Next lower mode in D > C > B > A order whose model is still available."""
    cur = str(current_mode or "").upper()
    if cur not in MODE_ORDER:
        return None
    skip = {str(m) for m in (exclude_models or ())}
    avail = [str(x) for x in (available or []) if str(x) not in skip]
    idx = MODE_ORDER.index(cur)
    for cand in reversed(MODE_ORDER[:idx]):
        m = pick_model(cand, avail, overrides)
        if m:
            return {"mode": cand, "model": m}
    return None


def apply_mode_fallback(mode_info, new_mode, new_model, line, overrides=None):
    """Return a copy of mode_info switched to another mode after a missing/failed model."""
    m = MODES[str(new_mode).upper()]
    eff = _effective(new_mode, overrides) or m
    info = dict(mode_info or {})
    info.update({
        "mode": m["id"], "mode_id": m["id"], "name": m["name"], "title": m["title"],
        "desc": m["desc"], "model": new_model, "answered_model": new_model,
        "fallback": True, "fallback_line": line, "reason": line,
        "rounds": m["rounds"], "reasoning": m["reasoning"], "self_check": m["self_check"],
        "retry": m["retry"], "subagent": m["subagent"],
        "context_limit": eff.get("context_limit"),
    })
    info["badge"] = badge_text(info)
    info["badge_text"] = info["badge"]
    info["fallback_notice"] = line
    return info


MODEL_LABELS = {
    "bubba-4b": "Bubba 4B",
    "bubba-4b-256k": "Bubba 4B long context",
    "bubba-4b-coding": "Bubba 4B coding",
    "bubba-9b": "Bubba 9B",
    "bubba-9b-long": "Bubba 9B long context",
}


def model_info_label(model_id):
    return MODEL_LABELS.get(str(model_id or ""), "")
