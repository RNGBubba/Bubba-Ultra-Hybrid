#!/usr/bin/env python3
"""Pass 139 test: QOL fixes. No model load, no GPU run; fakes and temp stores only.

Covers:
  1. Orchestrate enabled with FreeDive off (hover text, note, JS state) and the
     backend agents-only mode; tool steps marked needs_freedive.
  2. 03 Models context controls shared with Settings > Models (one builder, one store).
  3. Add a model from the Swap dialog and from the Agents model pick.
  4. Compact coding row at 430, 390, 1366 and 1920 wide (real browser QA results).
  5. Per-model usage totals with delete keeping every other model.
  6. QOL sweep markers (stale labels, stale footnote).

Writes logs/pass139-test.txt and logs/pass139-test.json.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
LOGS = ROOT / "logs"
LOGS.mkdir(exist_ok=True)
TMP = ROOT / "tmp" / f"_pass139_{os.getpid()}"

import freedive_orchestrator as fo
import token_counter as tc

OUT_TXT = LOGS / "pass139-test.txt"
OUT_JSON = LOGS / "pass139-test.json"
QA_AFTER = LOGS / "pass139-coding-browser-after.json"


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    line = ("[PASS] " if cond else "[FAIL] ") + name
    if detail is not None and not cond:
        line += " :: " + str(detail)[:600]
    print(line, flush=True)


class FakeBridge:
    def __init__(self, consent=False, enabled=True):
        self.enabled = enabled
        self.state = {"on": bool(consent), "consent": bool(consent)}
        self.config = {"maxTurns": 0}

    def stop(self):
        self.state["on"] = False
        return {"ok": True, "stopped": True}


def main():
    lines = []
    checks = {}
    res = {"started": now(), "checks": checks}
    log = lambda s: (lines.append(str(s)), print(s, flush=True))
    log(f"=== Pass 139 test started {res['started']} ===")
    try:
        html = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        app_js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        css = (ROOT / "website" / "styles.css").read_text(encoding="utf-8")
        svc_src = (ROOT / "scripts" / "website_service.py").read_text(encoding="utf-8")

        # ---------- 1. Orchestrate works with or without FreeDive ----------
        pm = "the project manager that directs the other agents"
        states = ("Without FreeDive: coding and agent work. With FreeDive: full control of the PC "
                  "(screen, mouse, keyboard, apps).")
        ck(checks, "orchestrate_buttons_enabled_both_tabs",
           html.count(pm) >= 2 and html.count(states) >= 2
           and 'id="chat-orchestrate" class="fd-toggle is-on" type="button"' in html
           and 'id="cw-orchestrate" class="fd-toggle is-on" type="button"' in html
           and 'id="chat-orchestrate" class="fd-toggle is-off"' not in html
           and 'id="cw-orchestrate" class="fd-toggle is-off"' not in html,
           {"pm": html.count(pm), "states": html.count(states)})
        for bid in ("chat-orchestrate", "cw-orchestrate"):
            at = html.find(f'id="{bid}"')
            tag = html[at:html.find(">Orchestrate</button>", at)] if at >= 0 else ""
            ck(checks, f"{bid}_no_disabled_attribute", at >= 0 and "disabled" not in tag, tag[:200])
        ck(checks, "orchestrate_off_block_removed_note_kept",
           "FreeDive is off, and FreeDive turns off on every server restart." not in html
           and html.count("With FreeDive on, Orchestrate also gets full control of the PC (screen, mouse, keyboard, apps).") >= 2
           and all(x in html for x in ('id="chat-orchestrate-why"', 'id="cw-orchestrate-why"',
                                       'id="chat-freedive-on"', 'id="cw-freedive-on"')))
        ck(checks, "orchestrate_js_never_disables_and_shows_mode_toast",
           "orch.disabled = false;" in app_js
           and "orch.classList.add('is-on');" in app_js
           and "orch.classList.remove('is-off');" in app_js
           and "why.hidden = on;" in app_js
           and "Orchestrate (without FreeDive) ran " in app_js
           and "Orchestrate with FreeDive ran " in app_js
           and "body: JSON.stringify({ on: true, consent: true, whole_screen_consent: !!wholeScreen, model })" in app_js
           and "fdOpenConsent()" in app_js)

        # Backend: agents-only mode with FreeDive off.
        bridge = FakeBridge(consent=False)
        calls = {"agent": [], "tool": []}

        def agent_runner(step):
            calls["agent"].append((step.get("agent"), step.get("kind")))
            return {"model": "fake-small-model", "did": "did " + step.get("text", "")[:24], "tokens": 9}

        def tool_runner(step):
            calls["tool"].append(step.get("tool"))
            return {"model": "fake-tool", "did": "ran " + str(step.get("tool"))}

        orch = fo.FreediveOrchestrator(bridge, agent_runner=agent_runner, tool_runner=tool_runner)
        orch.planner = lambda goal: [
            {"text": "Plan the work", "agent": "brain"},
            {"text": "Fix the code", "agent": "code"},
            {"text": "Check the screen", "kind": "tool", "tool": "screenshot"}]
        st_off = orch.state_public()
        out_off = orch.orchestrate({"goal": "Plan the work. Fix the code. Check the screen."})
        rows = out_off.get("rows") or []
        ck(checks, "orchestrator_state_public_agents_only_when_off",
           st_off.get("available") is False and st_off.get("freedive") is False
           and st_off.get("agents_only") is True
           and "coding and agent work" in (st_off.get("message") or ""),
           st_off)
        ck(checks, "orchestrator_runs_agents_without_freedive",
           out_off.get("ok") is True and out_off.get("mode") == "agents_only"
           and out_off.get("freedive") is False and out_off.get("step_count") == 3
           and [c[0] for c in calls["agent"]] == ["brain", "code"]
           and calls["tool"] == []
           and [r.get("status") for r in rows] == ["done", "done", "needs_freedive"]
           and rows[0].get("model") == "fake-small-model"
           and rows[0].get("did", "").startswith("did ")
           and rows[2].get("agent") == "FreeDive tool"
           and rows[2].get("did") == fo.NEEDS_FREEDIVE_TEXT
           and "coding and agent work" in (out_off.get("note") or ""),
           {"rows": rows, "calls": calls, "mode": out_off.get("mode")})

        # Backend: with FreeDive on, the tool step runs too.
        bridge_on = FakeBridge(consent=True)
        calls2 = {"agent": [], "tool": []}
        orch_on = fo.FreediveOrchestrator(
            bridge_on,
            agent_runner=lambda step: (calls2["agent"].append(step.get("agent")) or
                                       {"model": "fake-small-model", "did": "done"}),
            tool_runner=lambda step: (calls2["tool"].append(step.get("tool")) or
                                      {"model": "fake-tool", "did": "ran " + str(step.get("tool"))}))
        orch_on.planner = lambda goal: [
            {"text": "Fix the code", "agent": "code"},
            {"text": "Tap the button", "kind": "tool", "tool": "click"}]
        out_on = orch_on.orchestrate({"goal": "Fix the code. Tap the button."})
        ck(checks, "orchestrator_with_freedive_can_control_pc",
           out_on.get("mode") == "freedive" and out_on.get("freedive") is True
           and calls2["tool"] == ["click"] and calls2["agent"] == ["code"]
           and all(r.get("status") == "done" for r in (out_on.get("rows") or []))
           and "control the PC" in (out_on.get("note") or ""),
           {"calls": calls2, "rows": out_on.get("rows")})

        # Service passes project_id and records agents-only text.
        ck(checks, "service_orchestrate_agents_only_record_and_route",
           "self._orchestrator_project = str((body or {}).get(\"project_id\") or \"\")" in svc_src
           and "return {\"ok\": True, \"model\": res.get(\"model\"), \"agent\": aid," in svc_src
           and "f\" split the goal into {res.get('step_count', 0)} step(s).\"" in svc_src
           and "Orchestrator (agents only)" in svc_src
           and '"tool": "auto", "acceptance": "ask", "orchestrated": True}' in svc_src)

        # ---------- 2. Context controls on 03 Models (shared store) ----------
        ck(checks, "models_context_controls_html_and_js",
           'id="fd-context-list"' in html
           and "function buildContextControl(t, opts)" in app_js
           and "function modelContextBlock(t)" in app_js
           and "function fillModelContextControls()" in app_js
           and "fillModelContextControls();" in app_js
           and "'data-ctx-slot': 'front:' + id" in app_js
           and "el('div', { class: 'fd-context-row' }," in app_js
           and "class: 'model-ctx-slot', 'data-ctx-slot': 'front:' + id" in app_js)
        ck(checks, "models_context_controls_one_builder_one_store",
           app_js.count('fetchJson(\'/api/context-limits/scan\'') == 1
           and app_js.count('fetchJson(\'/api/context-limits/save\'') == 2
           and app_js.count("is above the scanned maximum of") == 1
           and "buildContextControl(t, { idx })" in app_js
           and "buildContextControl(t, { compact: true })" in app_js
           and "loadContextLimits();" in app_js[app_js.find("async function loadEndpoints"):app_js.find("function renderEndpoints")])
        ck(checks, "models_context_block_shows_max_saved_scan_picker",
           all(x in app_js for x in ("'scanned max '", "'not scanned yet'", "' · ' + savedTxt",
                                     "saved limit ", "t.max ? 'Scan again' : 'Scan'",
                                     "'Save limit'", "'Use default'", "class: 'ctx-warn'")))
        ck(checks, "models_context_css",
           ".model-ctx {" in css and ".fd-context-row {" in css
           and "#fd-context-list {" in css and ".model-ctx .ctx-warn {" in css)

        # ---------- 3. Add a model from Swap and from Agents ----------
        ck(checks, "swap_dialog_add_model_html",
           'id="swap-add"' in html
           and 'id="swap-add" class="btn btn-ghost btn-sm" type="button">Add a model…' in html
           and "It is saved to your models and picked here for this swap." in html)
        sw = app_js[app_js.find("function openSwapDialog"):app_js.find("function bindSwapDialog")]
        ck(checks, "swap_dialog_add_uses_shared_popup_and_preselects",
           "function openSwapDialog(appId, preselect)" in app_js
           and "const pickedNew = !!(preselect && vals.includes(preselect));" in app_js
           and "if (pickedNew) want = preselect;" in app_js
           and "openModelAddPopup('swap', { returnSwap: appId })" in app_js
           and "state.modelAdd.returnSwap = (tab === 'swap' && opts && opts.returnSwap) ? opts.returnSwap : null;" in app_js
           and "Picked the model you just added. Press Save swap to use it." in sw)
        ck(checks, "add_model_popup_supports_swap_and_agents_tabs",
           "function openModelAddPopup(tab, opts)" in app_js
           and "(tab === 'coding' || tab === 'swap' || tab === 'agents') ? tab : 'chat'" in app_js
           and "state.modelAdd.returnSwap = (tab === 'swap' && opts && opts.returnSwap) ? opts.returnSwap : null;" in app_js
           and "if (swapApp) { openSwapDialog(swapApp, id ? 'local:' + id : ''); return; }" in app_js
           and "if (swapApp) { openSwapDialog(swapApp, value); return; }" in app_js
           and "if (tab === 'agents') { await modelAddPickForAgents(" in app_js)
        ck(checks, "agents_model_pick_add_model_control",
           'id="agents-add-model"' in html
           and 'id="agents-model"' in html
           and "Add a model…</button>" in html
           and "async function modelAddPickForAgents(label, value)" in app_js
           and "fillAgentModelSelect(sel, value || 'auto');" in app_js
           and "openModelAddPopup('agents');" in app_js
           and "if (agentModelSel.value === ADD_MODEL_VALUE)" in app_js
           and "sel.append(el('option', { value: ADD_MODEL_VALUE }, 'Add Model...'));\n  const vals" in app_js)
        ck(checks, "service_agent_model_options_include_local_registry",
           "for rec in self.model_sources.list_local():" in svc_src
           and "if mid and mid not in local:" in svc_src)

        # ---------- 4. Compact coding chat at four widths (real browser QA) ----------
        form_at = html.find('id="cw-chat-form"')
        form_html = html[form_at:html.find("</form>", form_at)]
        main_at = form_html.find('id="cw-main-row"')
        main_html = form_html[main_at:form_html.find('id="cw-chat-send"', main_at) + 30]
        more_at = form_html.find('id="cw-more"')
        more_html = form_html[more_at:form_html.find("</details>", more_at)]
        ck(checks, "coding_main_row_only_four_controls",
           all(x in main_html for x in ('id="cw-chat-mode"', 'id="cw-chat-model"',
                                        'id="cw-chat-thinking"', 'id="cw-chat-send"'))
           and not any(x in main_html for x in ('id="cw-chat-project"', 'id="cw-chat-token-limit"',
                                                'id="cw-chat-agent"', 'id="cw-chat-tool"',
                                                'id="cw-freedive-toggle"', 'id="cw-orchestrate"',
                                                'id="cw-chat-acceptance"', 'id="cw-browser-btn"',
                                                'id="cw-computer-btn"', 'id="cw-cmd-edit-toggle"')),
           main_html[:400])
        ck(checks, "coding_more_fold_closed_by_default_with_controls",
           '<details id="cw-more" class="cw-more">' in form_html
           and all(x in more_html for x in ('id="cw-chat-token-limit"', 'id="cw-chat-project"',
                                            'id="cw-chat-agent"', 'id="cw-chat-tool"',
                                            'id="cw-chat-acceptance"', 'id="cw-freedive-toggle"',
                                            'id="cw-orchestrate"', 'id="cw-cmd-edit-toggle"',
                                            'id="cw-chat-stop"', 'id="cw-browser-btn"',
                                            'id="cw-computer-btn"', 'id="cw-chat-mode-hint"')))
        ck(checks, "coding_no_duplicate_hint_or_default_text",
           'id="cw-chat-reasoning-hint"' not in form_html
           and "uses the model's default" not in form_html
           and html.count('id="cw-chat-mode-hint"') == 1)
        ck(checks, "coding_css_four_widths",
           ".cw-chat-form .cw-main-row { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 0.95fr) minmax(0, 0.95fr) auto;" in css
           and ".cw-chat-form .cw-main-row .cw-send { min-width: 54px;" in css
           and ".cw-side-panel .cw-chat-messages { min-height: 140px; }" in css
           and "grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.9fr) minmax(0, 0.9fr) auto; gap: 3px;" in css)
        qa = json.loads(QA_AFTER.read_text(encoding="utf-8")) if QA_AFTER.is_file() else {}
        details = qa.get("details") or {}
        shots = qa.get("shots") or []
        for name, w, h in (("430x900", 430, 900), ("390x844", 390, 844),
                           ("1366x768", 1366, 768), ("1920x1080", 1920, 1080)):
            d = details.get(name) or {}
            shot_ok = any(Path(s.get("file", "")).name == f"coding-after-{name}.png"
                          and s.get("width") == w and s.get("height") == h for s in shots)
            msgs = d.get("messages") or {}
            form = d.get("form") or {}
            ck(checks, f"coding_after_{name}_compact_and_send_visible",
               bool(d) and shot_ok
               and d.get("moreExists") is True and d.get("moreOpen") is False
               and d.get("moreBodyVisible") is False
               and d.get("mainRowLabels") == ["Mode", "Model", "Reasoning", "Send"]
               and d.get("sendInView") is True and d.get("sendNotClipped") is True
               and d.get("sideways") is False
               and msgs.get("h", 0) >= 140
               and form.get("h", 9999) < 220,
               {"labels": d.get("mainRowLabels"), "sendInView": d.get("sendInView"),
                "sendNotClipped": d.get("sendNotClipped"), "sideways": d.get("sideways"),
                "messages": msgs, "form": form, "shot_ok": shot_ok})
            mo = d.get("moreState") or {}
            ids = " ".join(mo.get("visibleControlIds") or [])
            ck(checks, f"coding_after_{name}_more_opens_with_same_controls",
               bool(mo) and mo.get("moreOpen") is True and mo.get("moreBodyVisible") is True
               and (mo.get("moreReach") or {}).get("reach") is True
               and all(x in ids for x in ("cw-chat-token-limit", "cw-chat-agent", "cw-chat-tool",
                                          "cw-chat-project", "cw-chat-acceptance",
                                          "cw-freedive-toggle", "cw-orchestrate",
                                          "cw-cmd-edit-toggle", "cw-browser-btn", "cw-computer-btn")),
               ids[:400])
            ck(checks, f"coding_after_{name}_more_shot_exists",
               (ROOT / "logs" / "qa" / "pass139" / f"coding-after-{name}-more.png").is_file())

        # ---------- 5. Usage per-model totals + delete keeps other models ----------
        fix = TMP / "usage"
        fix.mkdir(parents=True, exist_ok=True)
        usage_file = fix / "usage.jsonl"
        rows = [
            {"ts": "2026-12-28T10:00:00", "source": "Chat", "group": "WORK", "model": "bubba-4b",
             "agent": "", "prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150,
             "elapsed_s": 1.0, "reported": True, "note": ""},
            {"ts": "2026-12-28T10:01:00", "source": "Coding", "group": "WORK", "model": "bubba-4b",
             "agent": "code", "prompt_tokens": 60, "completion_tokens": 40, "total_tokens": 100,
             "elapsed_s": 1.0, "reported": True, "note": ""},
            {"ts": "2026-12-28T10:02:00", "source": "Chat", "group": "WORK", "model": "Bubba Embed 0.6B",
             "agent": "", "prompt_tokens": 20, "completion_tokens": 0, "total_tokens": 20,
             "elapsed_s": 0.0, "reported": True, "note": ""},
            {"ts": "2026-12-28T10:03:00", "source": "Chat", "group": "WORK", "model": "",
             "agent": "", "prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10,
             "elapsed_s": 0.0, "reported": True, "note": ""},
            {"ts": "2026-12-28T10:04:00", "source": "Benchmarks", "group": "SEPARATE", "model": "Bubba Rerank 0.6B",
             "agent": "", "prompt_tokens": 200, "completion_tokens": 0, "total_tokens": 200,
             "elapsed_s": 0.0, "reported": False, "note": "estimated"},
        ]
        usage_file.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        before_lines = usage_file.read_text(encoding="utf-8").splitlines()
        counter = tc.TokenCounter(fix)
        summ = counter.summary("1d")
        totals = summ.get("model_totals") or []
        by = {t["model"]: t for t in totals}
        ck(checks, "usage_summary_model_totals_reads_saved_rows",
           [t["model"] for t in totals] == ["bubba-4b", "Bubba Rerank 0.6B", "Bubba Embed 0.6B", "(none)"]
           and by["bubba-4b"]["total_tokens"] == 250 and by["bubba-4b"]["rows"] == 2
           and by["Bubba Embed 0.6B"]["total_tokens"] == 20
           and by["(none)"]["total_tokens"] == 10
           and by["Bubba Rerank 0.6B"]["total_tokens"] == 200
           and by["Bubba Rerank 0.6B"]["estimated_rows"] == 1,
           totals)
        keep_others = [ln for ln in before_lines if '"model": "bubba-4b"' not in ln]
        got = counter.delete_model("bubba-4b")
        after_lines = usage_file.read_text(encoding="utf-8").splitlines()
        summ2 = counter.summary("1d")
        by2 = {t["model"]: t for t in (summ2.get("model_totals") or [])}
        ck(checks, "usage_delete_one_model_keeps_every_other_model",
           got.get("ok") is True and got.get("model") == "bubba-4b"
           and got.get("deleted_rows") == 2 and got.get("kept_rows") == 3
           and after_lines == keep_others
           and "bubba-4b" not in by2
           and by2.get("Bubba Embed 0.6B", {}).get("total_tokens") == 20
           and by2.get("(none)", {}).get("total_tokens") == 10
           and by2.get("Bubba Rerank 0.6B", {}).get("total_tokens") == 200,
           {"got": got, "after": after_lines, "totals": summ2.get("model_totals")})
        before_bytes = usage_file.read_bytes()
        miss = counter.delete_model("model-not-there")
        ck(checks, "usage_delete_missing_model_changes_nothing",
           miss.get("deleted_rows") == 0 and miss.get("kept_rows") == 3
           and usage_file.read_bytes() == before_bytes)
        ck(checks, "usage_delete_route_and_ui_markers",
           'elif path == "/api/usage/model/delete":' in svc_src
           and '"/api/usage/model/delete"' in svc_src
           and "def delete_usage_model(self, body):" in svc_src
           and "res = self.usage_counter.delete_model(model.strip())" in svc_src
           and "action = \"usage_model_delete\"" in svc_src
           and 'id="usage-model-totals"' in html
           and html.index('id="usage-model-totals"') < html.index('class="usage-controls"')
           and html.index('id="usage-storage"') < html.index('id="usage-model-totals"')
           and all(x in app_js for x in ("res.model_totals", "usage-model-totals", "usage-model-row",
                                         "usage-model-num", "usage-model-del",
                                         "window.confirm('Delete all token records for",
                                         "'/api/usage/model/delete'", "Every other model stays.")))

        # ---------- 6. QOL sweep markers ----------
        ck(checks, "qol_stale_labels_fixed",
           "model card below" not in html and "model card above" in html
           and '<option value="auto" selected>Auto</option>' in html
           and html.count('Approval: every time · Reasoning: Auto') >= 1
           and "Thinking: Medium" not in html
           and "const label = c.id === 'auto' ? 'Auto' :" in app_js)

        # ---------- 7. Real browser extras (from the after QA run) ----------
        ex = qa.get("extras") or {}
        models = ex.get("models") or {}
        cards = models.get("cards") or []
        front = models.get("front") or []
        ck(checks, "browser_after_models_context_controls",
           len(cards) >= 4 and len(front) >= 1
           and all(c.get("hasScan") and c.get("hasSave") and c.get("hasInput") and c.get("hasWarn")
                   and ("scanned max " in c.get("text", "") or "not scanned yet" in c.get("text", ""))
                   and "saved " in c.get("text", "")
                   for c in (cards + front))
           and any("scanned max " in c.get("text", "") for c in (cards + front))
           and models.get("scanClicked") is True
           and "is above the scanned maximum of" in (models.get("warnAboveMax") or "")
           and bool(models.get("screenshot")),
           {"cards": cards[:2], "front": front[:2], "warn": models.get("warnAboveMax")})
        swap = ex.get("swapAdd") or {}
        ck(checks, "browser_after_swap_add_model_flow",
           swap.get("open") is True and swap.get("addVisible") is True
           and swap.get("popupOpen") is True and swap.get("swapClosed") is True
           and swap.get("popupClosedByButton") is True
           and "file" in (swap.get("sources") or []) and "remote" in (swap.get("sources") or []),
           swap)
        agents = ex.get("agentsAdd") or {}
        ck(checks, "browser_after_agents_add_model_flow",
           agents.get("hasAddOption") is True and agents.get("hasAddButton") is True
           and agents.get("popupOpenFromButton") is True and agents.get("popupOpenFromOption") is True
           and bool(agents.get("screenshot")),
           agents)
        usage = ex.get("usage") or {}
        urows = usage.get("rows") or []
        ck(checks, "browser_after_usage_totals_rows",
           usage.get("count", 0) >= 1 and usage.get("aboveTimeWindow") is True
           and all(r.get("hasBar") and r.get("hasFill") and r.get("hasDelete")
                   and r.get("num", "").endswith(" tokens") and r.get("model") for r in urows)
           and bool(usage.get("screenshot")),
           usage)
        # The one page error is pre-existing (market.js loadMcpMarket, also in the before JSON).
        ck(checks, "qa_after_no_new_page_errors",
           [e for e in (qa.get("page_errors") or []) if "loadMcpMarket" not in str(e)] == [],
           qa.get("page_errors"))
    except Exception as e:
        import traceback
        traceback.print_exc()
        res["error"] = f"{type(e).__name__}: {e}"
        checks["no_unexpected_error"] = False
    finally:
        try:
            shutil.rmtree(TMP, ignore_errors=True)
        except Exception:
            pass
    passed = sum(1 for v in checks.values() if v)
    total = len(checks)
    res.update({"ended": now(), "passed": passed, "total": total})
    summary = f"pass139_test: {passed}/{total} checks passed"
    log(summary)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
