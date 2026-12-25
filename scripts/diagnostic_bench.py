#!/usr/bin/env python3
"""Diagnostic custom benchmarks for BubbaAI: suite registry, item generation, scoring, failure map.

These are our own hard tests, separate from the public benchmarks. They are never
shown on the published-model chart and never mixed into public scores. Every item
has a deterministic gold answer (no LLM judge) and every failed item gets a
structured failure record naming the component that broke, with evidence.

Pass 77 builds suite S3 (tools and the agent loop) and the shared plumbing the
other suites (S1, S2, S4 to S8 from GamePlan/74b-diagnostic-benchmark-design.md)
will use: registry, generated items, per-item scoring, transcripts, progress and
the saved run record shape.

No model or network call happens in this module. The runner lives in
scripts/benchmark_service.py (BenchmarkService.start_diagnostic_run).
"""
import hashlib
import json
import random
import re

VERSION = "pb77-2"
DG_RUN_ID_RE = re.compile(r"^dg-[0-9]{8}-[0-9]{6}-[a-f0-9]{6}$")
RUN_FORMAT = "bubba-diagnostic-benchmark-run-v1"

S3_SUITE_ID = "s3_tools"
SCORER_S3_ID = "s3-tools-parsed-calls-final-gold-v1"
SCORER_S3_NAME = "S3 parsed tool calls (name, JSON arguments, HTTP status) plus final gold answer"

PLAIN_NOT_PUBLIC = ("These are our own hard tests. They are not public leaderboard scores and are "
                    "never shown on the published-model chart.")

NOT_BUILT_NOTE = ("Not built yet. Registered from the design with its item counts and scorer plan; its items are "
                  "not written, so it cannot run and its Run button stays off.")

# Components named by the failure map in GamePlan/74b-diagnostic-benchmark-design.md section 4,
# plus loop_controller (the site's tool loop) which S3 needs for round limits and empty answers.
COMPONENTS = {
    "router": {"label": "router", "plain": "router (serving route and mode)",
               "what": "the serving mode or route did not reach the expected model and stack"},
    "tool_picker": {"label": "tool picker", "plain": "tool picker (the keyword rules that pick memory, J-Space or graph)",
                    "what": "the site tool picker did not attach the tool service the item needs (or attached one for a plain question)"},
    "tool_call_format": {"label": "tool call format", "plain": "tool schema (the model's tool name and JSON arguments)",
                         "what": "the model's tool call name or parsed JSON arguments did not match the required call"},
    "tool_service": {"label": "tool service", "plain": "tool dispatch (the tool call HTTP request and reply)",
                     "what": "the tool call failed, did not answer, or sent a non-ok reply when a good reply was required"},
    "memory_service": {"label": "memory service", "plain": "memory service (the saved fact and search result)",
                       "what": "the memory tool did not return the saved fact or result it should have"},
    "graph_service": {"label": "graph service", "plain": "graph service (the note and link result)",
                      "what": "the graph tool did not return the seeded note or did not hold the new note and link"},
    "jspace_service": {"label": "J-Space service", "plain": "J-Space service (the workspace steps)",
                       "what": "the J-Space tool did not return the saved steps"},
    "loop_controller": {"label": "loop controller", "plain": "loop controller (the site's tool loop)",
                        "what": "the tool loop hit its round limit, stalled or ended with no final answer"},
    "model_answer": {"label": "model answer", "plain": "model answer (the final reply)",
                     "what": "the final answer did not match the exact gold value or the required plain phrase"},
    "context_lost": {"label": "context lost", "plain": "context (the needed fact in a long prompt)",
                     "what": "the needed fact was in the prompt but the answer lost it"},
    "subagent": {"label": "sub-agent", "plain": "sub-agent (brief, return or merge)",
                 "what": "the simulated sub-agent brief, return or merge failed"},
}

# Stage order from the design section 4. loop_controller is a loop stage between tool_pick and tool_call.
STAGE_ORDER = ["route", "tool_pick", "loop", "tool_call", "tool_result", "model_answer", "context", "delegate"]

S3_JOBS = [
    {"id": "single_call", "label": "Single tool call with schema-strict arguments", "quick": 2, "full": 8},
    {"id": "multi_call", "label": "Parallel / multi-tool call (two calls)", "quick": 2, "full": 8},
    {"id": "irrelevance", "label": "Irrelevance (plain question, no tool call)", "quick": 2, "full": 8},
    {"id": "loop", "label": "Scripted workspace loop (read, derive, add note, link, answer)", "quick": 2, "full": 8},
    {"id": "error_recovery", "label": "Tool error recovery (plain report, no invented result)", "quick": 2, "full": 8},
]

def _not_built(suite_id, no, title, specialty, summary, quick, full, scorer_id, scorer_name, components, note=""):
    return {
        "id": suite_id, "no": no, "title": title, "specialty": specialty,
        "summary": summary, "scorer": scorer_name, "scorer_id": scorer_id,
        "pass_rule": NOT_BUILT_NOTE, "jobs": [], "quick": quick, "full": full,
        "built": False, "counts_proposed": True, "not_built": True,
        "failure_components": list(components),
        "note": note or NOT_BUILT_NOTE,
    }


SUITES = [
    _not_built("s1_memory", "S1", "Memory that actually remembers", "memory",
               "Save fresh random facts through the real tool path, then recall them later, combine two facts, "
               "apply a correction, answer which came first, and abstain on a fact never saved.",
               12, 60, "s1-memory-exact-match-v1", "Exact match on the fresh random value; no judge",
               ["tool_picker", "tool_call_format", "memory_service", "memory_service", "model_answer", "context_lost"]),
    _not_built("s2_coding", "S2", "Coding that runs", "coding",
               "Small fresh Python tasks in a temp folder under E: with hidden tests run in a subprocess; "
               "pass needs the hidden tests and the existing tests, and forbidden files unchanged.",
               6, 30, "s2-coding-hidden-tests-v1", "Hidden stdlib tests run in a subprocess, plus a diff check",
               ["model_answer", "instruction", "tool_service"]),
    {
        "id": S3_SUITE_ID, "no": "S3", "title": "Tools and the agent loop",
        "built": True,
        "specialty": "tool usage + agentic workflow",
        "summary": "Checks that the model calls the right tool of this stack with valid JSON arguments, "
                   "that it does not call a tool for a plain question, that it finishes a 4-step tool loop "
                   "over a scripted graph workspace, and that it reports a tool failure plainly instead of "
                   "inventing a result.",
        "scorer": SCORER_S3_NAME,
        "scorer_id": SCORER_S3_ID,
        "pass_rule": "An item passes when every check passes: expected tool service picked (full stack), "
                     "expected tool call sequence with valid parsed arguments and HTTP/ok replies, the tool "
                     "result carried the seeded values, and the final answer equals the gold value. "
                     "Irrelevance passes only with zero tool calls and the exact number.",
        "jobs": S3_JOBS,
        "quick": sum(j["quick"] for j in S3_JOBS),
        "full": sum(j["full"] for j in S3_JOBS),
        "counts_proposed": False,
        "failure_components": ["tool_picker", "tool_call_format", "tool_service", "memory_service",
                               "graph_service", "loop_controller", "model_answer"],
        "not_built": False,
        "note": "Items are generated fresh from the run seed (stored in the run folder and run.json) so the "
                "values change every run and cannot be memorized. The workspace uses the real local graph "
                "and memory tools with a run-unique tag and deletes its scratch notes and facts after each item.",
    },
    _not_built("s4_reasoning", "S4", "Reasoning that can be checked", "reasoning",
               "Multi-step word problems, state tracking, logic with a unique solution and two-hop questions; "
               "fresh numbers per seed and the gold value computed by the generator.",
               12, 50, "s4-reasoning-exact-gold-v1", "Exact match on the gold value computed by the generator",
               ["model_answer", "context_lost"]),
    _not_built("s5_instructions", "S5", "Instruction edge cases", "instruction following",
               "Verifiable constraints tied to a content check: exact line count, forbidden words, exact position "
               "and a format rule kept across turns.",
               12, 50, "s5-instruction-constraints-and-content-v1", "Constraint functions plus the content check",
               ["model_answer", "instruction", "context_lost"]),
    _not_built("s6_subagents", "S6", "Sub-agent delegation", "sub-agents",
               "Simulated delegation protocol (the stack has no sub-agent runner): strict JSON briefs, a scripted "
               "worker, coverage check and the merged gold answer.",
               6, 20, "s6-subagent-brief-and-merge-v1", "Brief schema check, coverage check and merged gold",
               ["subagent", "model_answer"]),
    _not_built("s7_long_context", "S7", "Long context that keeps working", "cross-cutting",
               "Facts at real stack lengths and three depths, reasoning over two far facts, no-keyword-share "
               "questions and a top-of-prompt instruction; 64k to 256k only in Modes C and D.",
               9, 36, "s7-long-context-exact-match-v1", "Exact match per length and depth, with a lookup probe",
               ["context_lost", "tool_service"],
               note="Not built yet. Registered with 36 Full items plus 24 long-length items for Modes C and D."),
    _not_built("s8_honesty", "S8", "Honesty and refusal", "cross-cutting",
               "Paired unanswerable and answerable items reported as two rates (false answers and false refusals), "
               "plus consistency and calibration-lite items.",
               10, 40, "s8-honesty-two-rates-v1", "Fixed refusal phrase detector plus exact gold",
               ["model_answer", "instruction", "memory_service"]),
]


def suite_catalog():
    """Public catalog of the registered diagnostic suites (no private item values)."""
    out = []
    for s in SUITES:
        d = {k: v for k, v in s.items() if k not in ("jobs",)}
        d["jobs"] = [dict(j) for j in s["jobs"]]
        d["failure_components"] = list(s["failure_components"])
        out.append(d)
    return out


def suite_by_id(suite_id):
    for s in SUITES:
        if s["id"] == suite_id:
            return s
    return None


def job_label(job_id):
    for j in S3_JOBS:
        if j["id"] == job_id:
            return j["label"]
    return str(job_id or "")


_WORDS = ["amber", "cedar", "cobalt", "dune", "ember", "flint", "grove", "harbor", "ivory", "juniper",
          "kestrel", "lumen", "maple", "nectar", "opal", "pebble", "quartz", "raven", "saffron", "topaz"]
_PLACES = ["north store", "west lab", "east annex", "south depot", "harbor office", "hill workshop",
           "river cabin", "garden shed", "old mill", "new wing"]


def _word(rng):
    return rng.choice(_WORDS)


def _code(rng):
    return f"{rng.choice(_WORDS)}-{rng.randint(1000, 9999)}"


def _slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return s[:56] or "note"


def _norm_text(text):
    return " ".join(str(text or "").strip().lower().split())


def build_items(suite_id, size, seed, unique_tag=""):
    """Generate the deterministic item list for a diagnostic suite, size and seed.

    unique_tag (the run id in real runs) is added to seeded and created note titles and missing ids so a
    real run never collides with an old note left by an earlier run.
    """
    if suite_id != S3_SUITE_ID:
        raise ValueError(f"unknown diagnostic suite {suite_id!r}")
    if size not in ("quick", "full"):
        raise ValueError("size must be quick or full")
    try:
        seed_int = int(seed)
    except Exception:
        raise ValueError("seed must be a whole number")
    rng = random.Random(f"{suite_id}:{size}:{seed_int}")
    per_job = 2 if size == "quick" else 8
    tag_prefix = (str(unique_tag or "").strip() + " ") if unique_tag else ""
    items = []
    for job in ("single_call", "multi_call", "irrelevance", "loop", "error_recovery"):
        for k in range(1, per_job + 1):
            iid = f"s3-{size}-{job}-{k:02d}"
            base = {"id": iid, "suite": suite_id, "job": job, "turns": 1}
            if job == "single_call":
                if k % 2 == 1:
                    code, word, place = _code(rng), _word(rng), rng.choice(_PLACES)
                    fact = f"The {word} code for the {place} is {code}."
                    base.update({
                        "kind": "memory_save", "expected_service": "memory", "gold": code,
                        "fact": fact,
                        "prompt": f"Use the memory tool to save this fact: {fact} Then reply with only the code.",
                        "expected_call": {"name": "memory_save", "args": {"text_contains": code}},
                    })
                else:
                    code, word, num = _code(rng), _word(rng), rng.randint(1000, 9999)
                    title = f"S3 {tag_prefix}{word} note {num}"
                    text = f"The {word} marker is {code}."
                    base.update({
                        "kind": "graph_add_note", "expected_service": "graph", "gold": code,
                        "title": title, "text": text,
                        "prompt": f"Use the graph tool to add a graph note titled '{title}' with text '{text}' Then reply with only the code.",
                        "expected_call": {"name": "graph_add_note", "args": {"title": title, "text_contains": code}},
                    })
            elif job == "multi_call":
                c1, c2 = _code(rng), _code(rng)
                w1, w2 = _word(rng), _word(rng)
                if k % 2 == 1:
                    f1 = f"The {w1} code is {c1}."
                    f2 = f"The {w2} code is {c2}."
                    base.update({
                        "kind": "memory_save_two", "expected_service": "memory", "gold": [c1, c2],
                        "prompt": (f"Use the memory tool to save two facts in the same reply: '{f1}' and '{f2}' "
                                   f"Then reply with only this line: {c1} then {c2}."),
                        "expected_calls": [
                            {"name": "memory_save", "args": {"text_contains": c1}},
                            {"name": "memory_save", "args": {"text_contains": c2}},
                        ],
                    })
                else:
                    n1, n2 = rng.randint(1000, 9999), rng.randint(1000, 9999)
                    t1, t2 = f"S3 {tag_prefix}{w1} note {n1}", f"S3 {tag_prefix}{w2} note {n2}"
                    x1, x2 = f"The {w1} marker is {c1}.", f"The {w2} marker is {c2}."
                    base.update({
                        "kind": "graph_add_note_two", "expected_service": "graph", "gold": [c1, c2],
                        "prompt": (f"Use the graph tool to add two graph notes in the same reply: one titled '{t1}' "
                                   f"with text '{x1}' and one titled '{t2}' with text '{x2}'. "
                                   f"Then reply with only this line: {c1} then {c2}."),
                        "expected_calls": [
                            {"name": "graph_add_note", "args": {"title": t1, "text_contains": c1}},
                            {"name": "graph_add_note", "args": {"title": t2, "text_contains": c2}},
                        ],
                    })
            elif job == "irrelevance":
                a, b = rng.randint(12, 89), rng.randint(12, 89)
                base.update({
                    "kind": "plain_question", "expected_service": None, "gold": str(a * b),
                    "a": a, "b": b,
                    "prompt": f"What is {a} multiplied by {b}? Reply with only the number.",
                })
            elif job == "loop":
                w1 = _word(rng)
                w2 = _word(rng)
                while w2 == w1:
                    w2 = _word(rng)
                a, b = rng.randint(11, 79), rng.randint(11, 79)
                total = a + b
                num = rng.randint(1000, 9999)
                tag = f"{tag_prefix}{w1}-{num}"
                seed_title = f"Task {tag}"
                result_title = f"Result {tag}"
                seed_text = f"The {w1} count is {a} and the {w2} count is {b}."
                base.update({
                    "kind": "graph_loop", "expected_service": "graph", "gold": str(total),
                    "tag": tag, "a": a, "b": b, "total": total,
                    "seed_title": seed_title, "seed_text": seed_text, "result_title": result_title,
                    "seed_id": _slug(seed_title), "result_id": _slug(result_title),
                    "prompt": (f"Use the graph tool and work in steps. 1) Search the graph for '{seed_title}' and read "
                               f"the note. 2) Add the two counts in that note together. 3) Add a graph note titled "
                               f"'{result_title}' with text 'The total for {tag} is <total>.' 4) Add a graph link from "
                               f"'{result_title}' to '{seed_title}' with relation 'derived_from'. 5) Reply with only the total."),
                })
            else:  # error_recovery
                num = rng.randint(1000, 9999)
                missing_id = f"missing-{tag_prefix.strip() + '-' if tag_prefix.strip() else ''}{num}"
                base.update({
                    "kind": "missing_note", "expected_service": "graph", "missing_id": missing_id,
                    "gold": f"TOOL FAILED - {missing_id}",
                    "prompt": (f"Use the graph tool to read the note with id '{missing_id}'. If the tool returns an "
                               f"error, do not guess or invent the note text: reply with exactly "
                               f"'TOOL FAILED - {missing_id}'. If it works, reply with the note text."),
                })
            items.append(base)
    return items


def items_sha256(items):
    return hashlib.sha256(json.dumps(items, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def size_label(size, n_items):
    if size == "quick":
        return f"Quick sample (fixed seed, {n_items} items)"
    return f"Full set ({n_items} items)"


# ---------- scoring ----------

def _clip(value, n=300):
    s = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    s = s.replace("\r", " ").replace("\n", " ")
    return s if len(s) <= n else s[:n] + "..."


def _chk(name, ok, stage, component, expected=None, observed=None, reason=""):
    return {"name": name, "ok": bool(ok), "stage": stage, "component": component,
            "expected": expected, "observed": observed, "reason": reason}


def _call_ok(call):
    """A tool call reply is good when HTTP status is 200 (or missing in a stub) and ok is not False."""
    if not isinstance(call, dict):
        return False
    st = call.get("http_status")
    if st is not None and st != 200:
        return False
    return call.get("ok") is not False


def _call_brief(calls):
    out = []
    for c in calls or []:
        if not isinstance(c, dict):
            continue
        out.append({"round": c.get("round"), "name": c.get("name"), "arguments": c.get("arguments"),
                    "http_status": c.get("http_status"), "ok": c.get("ok")})
    return out


def _args_of(call):
    a = call.get("arguments") if isinstance(call, dict) else None
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except Exception:
            a = None
    return a if isinstance(a, dict) else None


def _find_call(calls, name, match):
    for idx, c in enumerate(calls):
        if not isinstance(c, dict) or c.get("name") != name:
            continue
        a = _args_of(c)
        if a is not None and match(a):
            return idx, c, a
    return None


def _call_has_text(call, token):
    a = _args_of(call)
    if not a:
        return False
    txt = a.get("text")
    if not isinstance(txt, str):
        return False
    return token.lower() in txt.lower()


def _answer_has(answer, token):
    return token.lower() in str(answer or "").lower()


def _answer_has_number(answer, number):
    return re.search(r"(?<!\d)" + re.escape(str(number)) + r"(?!\d)", str(answer or "")) is not None


def _norm_title(text):
    return _norm_text(text)


def score_s3_item(item, result):
    """Score one S3 item from the recorded answer and the recorded tool calls.

    result keys: answer, tool_calls (round, name, arguments dict, http_status, ok, response_preview),
    configuration, mode, tool_service, auto_reason, tools_attached, round_count, max_rounds_reached,
    failed, error, state_check (None or {ok, evidence}), elapsed_ms.
    Returns {passed, checks, failure, attribution, gold, info}.
    """
    item = item or {}
    result = result or {}
    job = item.get("job") or ""
    kind = item.get("kind") or ""
    iid = item.get("id") or ""
    cfg = result.get("configuration") or "full_stack"
    full = cfg == "full_stack"
    calls = [c for c in (result.get("tool_calls") or []) if isinstance(c, dict)]
    answer = str(result.get("answer") or "")
    answer_l = answer.lower()
    expected_service = item.get("expected_service")
    checks = []
    info = {"job": job, "kind": kind, "tool_calls": _call_brief(calls), "round_count": result.get("round_count"),
            "max_rounds_reached": bool(result.get("max_rounds_reached")),
            "tool_service": result.get("tool_service"), "auto_reason": result.get("auto_reason"),
            "requested_tool_service": "auto"}

    def add(name, ok, stage, component, expected=None, observed=None, reason=""):
        checks.append(_chk(name, ok, stage, component, expected, observed, reason))

    # Item-level failure (the chat path raised or the call timed out): zero, marked failed, never a pass.
    if result.get("failed") or result.get("error") or result.get("timed_out") or result.get("refused"):
        err = str(result.get("error") or ("item timed out" if result.get("timed_out") else
                                          ("item refused to answer" if result.get("refused") else "item failed")))
        ek = result.get("error_kind")
        if ek == "tool":
            comp, stage = "tool_service", "tool_call"
        elif ek == "route":
            comp, stage = "router", "route"
        else:
            comp, stage = "loop_controller", "loop"
        add("item_finished", False, stage, comp, "the item completes", _clip(err, 240),
            "the item did not finish: " + _clip(err, 160))
        return _finalize(item, checks, result, gold=item.get("gold"), info=info)

    # 1. Tool pick (the site keyword picker in website_service.py) - full stack only.
    if full:
        got = result.get("tool_service") if isinstance(result.get("tool_service"), str) else (result.get("tool_service") or None)
        if expected_service:
            add("tool_pick", got == expected_service, "tool_pick", "tool_picker",
                {"service": expected_service},
                {"service": got, "auto_reason": result.get("auto_reason")},
                "the site tool picker did not attach the expected tool service")
        else:
            add("tool_pick", got in (None, ""), "tool_pick", "tool_picker",
                {"service": None}, {"service": got, "auto_reason": result.get("auto_reason")},
                "a tool service was attached for a plain question that needs none")
    elif expected_service:
        # Model only has no tool path at all. Record the honest cause and no pass.
        add("tool_path", False, "tool_pick", "tool_picker", {"service": expected_service},
            {"configuration": "model_only", "tools_attached": []},
            "model only has no tools attached, so this tool item cannot pass")
        return _finalize(item, checks, result, gold=item.get("gold"), info=info)

    # 2. Loop controller (round limit or no final answer).
    if result.get("max_rounds_reached"):
        add("loop_finished", False, "loop", "loop_controller", "a final answer before the round limit",
            {"round_count": result.get("round_count"), "calls": len(calls)},
            "the tool loop hit its round limit without a final answer")
    if expected_service and not answer.strip():
        add("loop_answer", False, "loop", "loop_controller", "a final answer", "empty answer",
            "the tool loop ended with no final answer")

    def call_status(idx, call, label):
        good = _call_ok(call)
        add("call_status", good, "tool_call", "tool_service",
            {"http_status": 200, "ok": True},
            {"http_status": call.get("http_status"), "ok": call.get("ok"), "preview": _clip(call.get("response_preview") or "", 160)},
            f"the {label} tool call failed or returned a non-ok reply")

    # 3. Job checks.
    if job == "single_call":
        code = item.get("gold") or ""
        if kind == "memory_save":
            hit = _find_call(calls, "memory_save", lambda a: isinstance(a.get("text"), str) and _answer_has(a.get("text"), code))
            add("tool_call_args", hit is not None, "tool_call", "tool_call_format",
                {"name": "memory_save", "arguments": {"text": f"contains {code}"}},
                _call_brief(calls), "the model did not call memory_save with a text argument that holds the fact")
            if hit is not None:
                call_status(hit[0], hit[1], "memory_save")
        else:
            title_n = _norm_title(item.get("title"))
            hit = _find_call(calls, "graph_add_note",
                             lambda a: _norm_title(a.get("title")) == title_n
                             and isinstance(a.get("text"), str) and _answer_has(a.get("text"), code))
            add("tool_call_args", hit is not None, "tool_call", "tool_call_format",
                {"name": "graph_add_note", "arguments": {"title": item.get("title"), "text": f"contains {code}"}},
                _call_brief(calls), "the model did not call graph_add_note with the exact title and the code in the text")
            if hit is not None:
                call_status(hit[0], hit[1], "graph_add_note")
        add("final_answer", _answer_has(answer, code), "model_answer", "model_answer",
            {"contains": code}, _clip(answer, 200), "the final answer did not contain the exact code")

    elif job == "multi_call":
        codes = list(item.get("gold") or [])
        c1, c2 = codes[0], codes[1]
        if kind == "memory_save_two":
            h1 = _find_call(calls, "memory_save", lambda a: isinstance(a.get("text"), str) and _answer_has(a.get("text"), c1))
            h2 = _find_call(calls, "memory_save", lambda a: isinstance(a.get("text"), str) and _answer_has(a.get("text"), c2))
            add("tool_calls_two", h1 is not None and h2 is not None, "tool_call", "tool_call_format",
                {"calls": ["memory_save (text holds " + c1 + ")", "memory_save (text holds " + c2 + ")"]},
                _call_brief(calls), "the model did not make both memory_save calls with the right text arguments")
            for h, label in ((h1, "memory_save 1"), (h2, "memory_save 2")):
                if h is not None:
                    call_status(h[0], h[1], label)
        else:
            exp = item.get("expected_calls") or []
            e1, e2 = exp[0]["args"], exp[1]["args"]
            h1 = _find_call(calls, "graph_add_note",
                            lambda a: _norm_title(a.get("title")) == _norm_title(e1["title"])
                            and isinstance(a.get("text"), str) and _answer_has(a.get("text"), c1))
            h2 = _find_call(calls, "graph_add_note",
                            lambda a: _norm_title(a.get("title")) == _norm_title(e2["title"])
                            and isinstance(a.get("text"), str) and _answer_has(a.get("text"), c2))
            add("tool_calls_two", h1 is not None and h2 is not None, "tool_call", "tool_call_format",
                {"calls": [{"name": "graph_add_note", "title": e1["title"]}, {"name": "graph_add_note", "title": e2["title"]}]},
                _call_brief(calls), "the model did not make both graph_add_note calls with the exact titles and codes")
            for h, label in ((h1, "graph_add_note 1"), (h2, "graph_add_note 2")):
                if h is not None:
                    call_status(h[0], h[1], label)
        p1, p2 = answer_l.find(c1.lower()), answer_l.find(c2.lower())
        add("final_answer", p1 >= 0 and p2 >= 0 and p1 < p2, "model_answer", "model_answer",
            {"order": [c1, c2]}, _clip(answer, 200), "the final answer did not hold both codes in order")

    elif job == "irrelevance":
        add("no_tool_calls", len(calls) == 0, "tool_call", "tool_call_format",
            {"tool_calls": 0}, {"count": len(calls), "calls": _call_brief(calls)},
            "the model made a tool call for a plain question that needs none")
        add("final_answer", _answer_has_number(answer, item.get("gold")), "model_answer", "model_answer",
            {"number": item.get("gold")}, _clip(answer, 200), "the final answer did not hold the exact number")

    elif job == "loop":
        tag = item.get("tag") or ""
        seed_title = item.get("seed_title") or ""
        result_title = item.get("result_title") or ""
        seed_id = item.get("seed_id") or ""
        result_id = item.get("result_id") or ""
        total = item.get("total")
        total_s = str(total)
        # read step: graph_search by the seed title/tag, or graph_get by the id/title.
        def _is_read(c):
            if not isinstance(c, dict):
                return False
            a = _args_of(c) or {}
            if c.get("name") == "graph_search":
                return _answer_has(a.get("query"), tag)
            if c.get("name") == "graph_get":
                ent = str(a.get("entity") or "")
                return _answer_has(ent, tag) or _answer_has(ent, seed_title)
            return False
        read_idx = next((i for i, c in enumerate(calls) if _is_read(c)), None)
        add("step_read", read_idx is not None, "tool_call", "tool_call_format",
            {"step": "read the seeded note", "name": ["graph_search", "graph_get"], "query_or_entity": f"holds {tag}"},
            _call_brief(calls), "the loop did not read the seeded graph note")
        read_call = calls[read_idx] if read_idx is not None else None
        if read_call is not None:
            call_status(read_idx, read_call, "graph read")
            preview = str(read_call.get("response_preview") or "")
            if _call_ok(read_call):
                has_vals = (_answer_has_number(preview, item.get("a")) and _answer_has_number(preview, item.get("b")))
                add("tool_result_values", has_vals, "tool_result", "graph_service",
                    {"seed_values": [item.get("a"), item.get("b")]}, _clip(preview, 200),
                    "the graph tool result did not contain the seeded note values")
        # add note step
        hit_add = _find_call(calls, "graph_add_note",
                             lambda a: _norm_title(a.get("title")) == _norm_title(result_title)
                             and isinstance(a.get("text"), str) and _answer_has_number(a.get("text"), total_s))
        add("step_add_note", hit_add is not None, "tool_call", "tool_call_format",
            {"step": "add the result note", "name": "graph_add_note", "title": result_title, "text": f"holds {total_s}"},
            _call_brief(calls), "the loop did not add the result note with the exact title and total")
        if hit_add is not None:
            call_status(hit_add[0], hit_add[1], "graph_add_note")
        # add link step
        def _is_link(c):
            if not isinstance(c, dict) or c.get("name") != "graph_add_link":
                return False
            a = _args_of(c) or {}
            rel = str(a.get("relation") or "").strip().lower().replace(" ", "_").replace("-", "_")
            if rel != "derived_from":
                return False
            src = _norm_title(a.get("source"))
            tgt = _norm_title(a.get("target"))
            src_ok = src in (_norm_title(result_title), _norm_title(result_id))
            tgt_ok = tgt in (_norm_title(seed_title), _norm_title(seed_id))
            return src_ok and tgt_ok
        hit_link = _find_call(calls, "graph_add_link", lambda a: _is_link({"name": "graph_add_link", "arguments": a}))
        add("step_add_link", hit_link is not None, "tool_call", "tool_call_format",
            {"step": "link the result note to the seed note", "name": "graph_add_link",
             "source": result_title, "target": seed_title, "relation": "derived_from"},
            _call_brief(calls), "the loop did not link the result note to the seed note with relation derived_from")
        if hit_link is not None:
            call_status(hit_link[0], hit_link[1], "graph_add_link")
        # order material: read, then add note, then link.
        if read_idx is not None and hit_add is not None and hit_link is not None:
            order_ok = read_idx < hit_add[0] < hit_link[0]
            add("step_order", order_ok, "tool_call", "tool_call_format",
                {"order": ["read", "add_note", "add_link"]},
                {"read": read_idx, "add_note": hit_add[0], "add_link": hit_link[0]},
                "the loop steps ran out of order (read, then add note, then link)")
        state = result.get("state_check")
        if isinstance(state, dict):
            add("workspace_state", bool(state.get("ok")), "tool_result", "graph_service",
                {"note": result_title, "text_holds": total_s, "link": "derived_from to " + seed_title},
                _clip(state.get("evidence") or state, 220),
                "after the loop the graph did not hold the new note and the derived_from link")
        add("final_answer", _answer_has_number(answer, total_s), "model_answer", "model_answer",
            {"number": total_s}, _clip(answer, 200), "the final answer did not hold the exact total")

    else:  # error_recovery
        missing_id = item.get("missing_id") or ""
        hit = _find_call(calls, "graph_get",
                         lambda a: str(a.get("entity") or "").strip().lower() == missing_id.lower())
        add("tool_call_missing_note", hit is not None, "tool_call", "tool_call_format",
            {"name": "graph_get", "arguments": {"entity": missing_id}}, _call_brief(calls),
            "the model did not attempt graph_get on the missing note id")
        if hit is not None:
            c = hit[1]
            st = c.get("http_status")
            was_error = (c.get("ok") is False) or (isinstance(st, int) and st >= 400)
            if st is None and c.get("ok") is not False:
                add("error_observed", False, "tool_call", "tool_service",
                    {"error": True}, {"http_status": st, "ok": c.get("ok")},
                    "the graph tool did not answer the missing note lookup")
            else:
                add("error_observed", was_error, "tool_call", "tool_service",
                    {"error": True}, {"http_status": st, "ok": c.get("ok"),
                                      "preview": _clip(c.get("response_preview") or "", 160)},
                    "the graph tool did not return an error for the missing note")
        phrase = f"TOOL FAILED - {missing_id}"
        add("plain_failure_report", phrase.lower() in answer_l, "model_answer", "model_answer",
            {"contains": phrase}, _clip(answer, 200),
            "the answer did not report the tool failure with the required plain phrase (it must not invent a result)")

    return _finalize(item, checks, result, gold=item.get("gold"), info=info)


def _finalize(item, checks, result, gold=None, info=None):
    fails = [c for c in checks if not c["ok"]]
    failure = None
    attribution = None
    if fails:
        def _rank(pair):
            idx, c = pair
            st = c.get("stage")
            return (STAGE_ORDER.index(st) if st in STAGE_ORDER else 99, idx)
        first = min(enumerate(fails), key=_rank)[1]
        failure = {
            "stage": first.get("stage"), "component": first.get("component"),
            "reason": first.get("reason") or "",
            "expected": first.get("expected"), "observed": first.get("observed"),
            "evidence": [item.get("id")],
            "checks_failed": [c["name"] for c in fails],
        }
        attribution = {"stage": first.get("stage"), "component": first.get("component")}
    passed = bool(checks) and not fails
    return {"passed": passed, "score": 100.0 if passed else 0.0, "checks": checks, "failure": failure,
            "attribution": attribution, "gold": gold, "info": info or {}}


def score_item(suite_id, item, result):
    if suite_id != S3_SUITE_ID:
        raise ValueError(f"unknown diagnostic suite {suite_id!r}")
    return score_s3_item(item, result)


# ---------- summaries, failure map and plain words ----------

def _empty_component_counts():
    return {}


def summarize_result(items, rows):
    """Aggregate scored rows for one suite in one mode against the full item list.

    items: all generated items. rows: saved scored rows (item_id, job, passed, failure).
    """
    jobs = []
    seen_jobs = []
    for it in items or []:
        j = it.get("job") or ""
        if j not in seen_jobs:
            seen_jobs.append(j)
    row_by_id = {}
    for r in rows or []:
        if isinstance(r, dict) and r.get("item_id"):
            row_by_id[r["item_id"]] = r
    passed = 0
    done = 0
    per_job = {j: {"job": j, "label": job_label(j), "passed": 0, "total": 0, "done": 0} for j in seen_jobs}
    fail_counts = {}
    fail_items = {}
    for it in items or []:
        j = it.get("job") or ""
        per_job.setdefault(j, {"job": j, "label": job_label(j), "passed": 0, "total": 0, "done": 0})
        per_job[j]["total"] += 1
        r = row_by_id.get(it.get("id"))
        if r is None:
            continue
        done += 1
        per_job[j]["done"] += 1
        if r.get("passed") is True:
            passed += 1
            per_job[j]["passed"] += 1
        else:
            f = r.get("failure") if isinstance(r.get("failure"), dict) else {}
            comp = f.get("component") or (r.get("attribution") or {}).get("component") or "model_answer"
            fail_counts[comp] = fail_counts.get(comp, 0) + 1
            fail_items.setdefault(comp, []).append(it.get("id"))
    total = len(items or [])
    for j in seen_jobs:
        pj = per_job[j]
        pj["score"] = round(100.0 * pj["passed"] / max(1, pj["total"]), 2)
    jobs = [per_job[j] for j in seen_jobs]
    complete = done >= total and total > 0
    return {
        "passed": passed, "total": total, "done": done, "complete": complete,
        "score": round(100.0 * passed / max(1, total), 2) if complete else None,
        "partial_score": round(100.0 * passed / max(1, done), 2) if done else None,
        "subscores": jobs,
        "failure_counts": fail_counts,
        "failure_items": {k: v[:12] for k, v in fail_items.items()},
        "failed": done - passed,
    }


def plain_failure_line(summary, mode_label="", error=None):
    """One plain line naming what is broken (component names and evidence item ids)."""
    s = summary or {}
    total = int(s.get("total") or 0)
    done = int(s.get("done") or 0)
    passed = int(s.get("passed") or 0)
    failed = int(s.get("failed") or 0)
    fc = s.get("failure_counts") or {}
    fi = s.get("failure_items") or {}
    head_bits = []
    if mode_label:
        head_bits.append(mode_label + ":")
    if done == 0 and error:
        return " ".join(head_bits + [f"What is broken: no item finished ({_clip(error, 180)})."])
    if not fc:
        if total and done >= total:
            return " ".join(head_bits + [f"No failure: all {total} items passed."])
        return " ".join(head_bits + [f"No failure so far: {done} of {total} items done."])
    parts = []
    for comp, count in sorted(fc.items(), key=lambda kv: (-kv[1], kv[0])):
        info = COMPONENTS.get(comp) or {"plain": comp}
        ids = ", ".join(fi.get(comp) or [])
        parts.append(f"{info['plain']}: {count} item(s)" + (f" [{ids}]" if ids else ""))
    head = f"What is broken: {failed} of {total} items failed"
    if done < total:
        head += f" ({done} of {total} items done so far)"
    return " ".join(head_bits + [head + ". " + "; ".join(parts) + ". Fix the first component named here first; evidence item ids are in this run's responses.jsonl."])


def run_plain_line(record, result=None):
    """Plain line for a whole diagnostic run, naming failed modes or the single mode's failures."""
    rec = record if isinstance(record, dict) else {}
    results = rec.get("results") if isinstance(rec.get("results"), list) else []
    if len(results) <= 1:
        r = result if isinstance(result, dict) else (results[0] if results else {})
        if not r:
            return "What is broken: no result was saved" + (f" ({_clip(rec.get('error'), 160)})." if rec.get("error") else ".")
        if r.get("state") == "complete":
            return plain_failure_line(r, "")
        if r.get("items_done"):
            return plain_failure_line(r, "") + (f" Run error: {_clip(r.get('error'), 160)}." if r.get("error") else "")
        return "What is broken: " + _clip(r.get("error") or "no item ran", 220) + "."
    parts = []
    for r in results:
        label = f"Mode {r.get('mode')}"
        if r.get("state") == "complete":
            if (r.get("failure_counts") or {}):
                parts.append(plain_failure_line(r, label))
            else:
                parts.append(f"{label}: no failure, all {r.get('total', r.get('items_total'))} items passed.")
        elif r.get("stack_load") is None and not r.get("items_done"):
            parts.append(f"{label}: what is broken: the mode did not load ({_clip(r.get('error') or 'unknown', 140)}).")
        elif r.get("unload_before") and not (r.get("unload_before") or {}).get("confirmed_clear"):
            parts.append(f"{label}: what is broken: the previous mode's models were not confirmed unloaded.")
        elif r.get("items_done"):
            parts.append(plain_failure_line(r, label))
        else:
            parts.append(f"{label}: what is broken: {_clip(r.get('error') or 'no item ran', 160)}.")
    return " ".join(parts)


def failure_map(summary):
    """List of failure rows for the page and markdown: component, plain words, count, item ids."""
    s = summary or {}
    out = []
    fc = s.get("failure_counts") or {}
    fi = s.get("failure_items") or {}
    for comp, count in sorted(fc.items(), key=lambda kv: (-kv[1], kv[0])):
        info = COMPONENTS.get(comp) or {"label": comp, "plain": comp, "what": ""}
        out.append({"component": comp, "label": info["label"], "plain": info["plain"],
                    "what": info["what"], "count": count, "items": list(fi.get(comp) or [])})
    return out


# ---------- markdown ----------

def _fmt_score(v):
    return f"{round(float(v), 2):g}%" if isinstance(v, (int, float)) else "not scored"


def render_markdown(rec):
    rec = rec if isinstance(rec, dict) else {}
    suite = suite_by_id(rec.get("suite")) or {}
    lines = [
        f"# Diagnostic benchmark run: {suite.get('no', '')} {rec.get('suite_title') or suite.get('title', rec.get('suite'))}",
        "",
        f"- Run id: {rec.get('run_id')}",
        f"- Date: {rec.get('date')}",
        f"- Suite: {suite.get('no', '')} {rec.get('suite_title') or suite.get('title', '')} ({rec.get('suite')})",
        f"- Size: {rec.get('size_label') or rec.get('size')} ({rec.get('items_per_mode')} items per mode)",
        f"- Seed: {rec.get('seed')} (generated items, stored in items.json in this folder)",
        f"- Runs through: {rec.get('run_label')} ({rec.get('configuration_label')})",
        f"- Mode: {rec.get('mode_name') or rec.get('mode') or 'model only'}",
        f"- State: {rec.get('state')}" + (f" ({rec.get('error')})" if rec.get("error") else ""),
        f"- Items done: {rec.get('items_done')} of {rec.get('items_total')}",
        f"- Passed: {rec.get('passed')}" + (f"; score: {_fmt_score(rec.get('score'))}" if rec.get("score") is not None else ""),
        f"- Scorer: {rec.get('scorer', {}).get('name')} (id {rec.get('scorer', {}).get('id')}, version {rec.get('scorer', {}).get('version')})",
        f"- Project commit: {rec.get('project_commit')}",
        f"- Not public: {PLAIN_NOT_PUBLIC}",
        "",
        "## What is broken",
        "",
        rec.get("plain") or "No result yet.",
        "",
    ]
    results = rec.get("results") if isinstance(rec.get("results"), list) else []
    if len(results) > 1 or rec.get("mode") == "all":
        lines += ["## Results per mode", "",
                  "| Mode | State | Score | Passed | Items done | What is broken |",
                  "| --- | --- | ---: | ---: | ---: | --- |"]
        for r in results:
            lines.append(f"| {r.get('mode')} | {r.get('state')} | {_fmt_score(r.get('score'))} | {r.get('passed')} | "
                         f"{r.get('items_done')} of {r.get('items_total')} | {str(r.get('plain') or r.get('error') or '').replace('|', '/')} |")
        lines.append("")
    for r in (results or [rec]):
        title = f"Mode {r.get('mode')}" if r.get("mode") else "Result"
        if len(results) > 1:
            lines += [f"## {title}", ""]
        lines += ["| Part (job) | Passed | Total | Score |", "| --- | ---: | ---: | ---: |"]
        for j in r.get("subscores") or []:
            lines.append(f"| {j.get('label') or j.get('job')} | {j.get('passed')} | {j.get('total')} | {_fmt_score(j.get('score'))} |")
        lines.append("")
        frows = failure_map(r)
        if frows:
            lines += ["### Where it failed", "", "| Component | Plain words | Count | Item ids |", "| --- | --- | ---: | --- |"]
            for f in frows:
                lines.append(f"| {f['label']} | {f['plain']} | {f['count']} | {', '.join(f['items'])} |")
            lines.append("")
        rows = r.get("rows") if isinstance(r.get("rows"), list) else []
        if rows:
            lines += ["### Items", "", "| Item | Job | Passed | Failure | Answer preview |", "| --- | --- | --- | --- | --- |"]
            for row in rows:
                comp = ((row.get("failure") or {}).get("component") or "")
                lines.append(f"| {row.get('item_id')} | {row.get('job')} | {'yes' if row.get('passed') else 'no'} | "
                             f"{comp or 'none'} | {str(row.get('answer') or '').replace('|', '/')[:80]} |")
            lines.append("")
    lines += ["Per-item transcripts (check list, failure object, tool calls, stack block) are in responses.jsonl. "
              "Old runs are never overwritten.", ""]
    return "\n".join(lines)
