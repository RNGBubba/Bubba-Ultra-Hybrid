#!/usr/bin/env python3
"""Pass 142q test: model picker search lives inside the dropdown.

Light only: reads the website files and runs the pure filter functions in Node
with a small harness. No model load, no GPU work, no live stack call.

Checks:
  1. the five separate Search models inputs are gone from index.html and every
     model select is still present;
  2. the new dropdown widget builds a search input and list inside the panel,
     keeps the real select options intact while filtering, and runs the filter
     on input as the user types;
  3. the filter matches model name or value, case-insensitive, shows all rows
     on an empty query and returns no groups for a query with no match;
  4. keyboard support: ArrowUp, ArrowDown, Enter and Escape, plus the plain
     "No models match" line;
  5. styles keep the hand-made look and the panel does not change layout
     (position: fixed, hidden native select), and the context suffix for
     models is still added by the existing pickers.

Writes logs/pass142q-test.txt and logs/pass142q-test.json.
"""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT_TXT = LOGS / "pass142q-test.txt"
OUT_JSON = LOGS / "pass142q-test.json"
SEL_IDS = ["chat-model", "cw-chat-model", "agents-model", "agents-new-model", "swap-target"]
OLD_IDS = [sid + "-search" for sid in SEL_IDS]


def extract_function(js, name):
    start = js.index("function " + name + "(")
    brace = js.index("{", start)
    depth = 0
    i = brace
    while i < len(js):
        if js[i] == "{":
            depth += 1
        elif js[i] == "}":
            depth -= 1
            if depth == 0:
                return js[start:i + 1]
        i += 1
    raise RuntimeError("function not closed: " + name)


def main():
    lines = []
    checks = {}
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": checks}

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    def ck(name, cond, detail=None):
        checks[name] = bool(cond)
        line = ("[PASS] " if cond else "[FAIL] ") + name
        if not cond and detail is not None:
            line += " :: " + json.dumps(detail, ensure_ascii=False)[:700]
        log(line)

    log("=== Pass 142q test started %s ===" % res["started"])
    try:
        html = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        app_js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        css = (ROOT / "website" / "styles.css").read_text(encoding="utf-8")

        ck("separate_search_inputs_removed",
           all(('id="%s"' % old) not in html for old in OLD_IDS)
           and 'class="model-search"' not in html
           and all(('id="%s"' % sid) in html for sid in SEL_IDS),
           {"old": [o for o in OLD_IDS if ('id="%s"' % o) in html]})
        ck("dropdown_widget_builds_filter_inside_panel",
           "function modelPickEnsure(sel)" in app_js
           and "class: 'model-pick-panel'" in app_js
           and "class: 'model-pick-search'" in app_js
           and "class: 'model-pick-list'" in app_js
           and "role: 'listbox'" in app_js
           and "sel.insertAdjacentElement('afterend', wrap)" in app_js
           and "input.addEventListener('input', () => modelSearchApply(selId))" in app_js
           and "input.focus({ preventScroll: true })" in app_js)
        ck("filter_keeps_real_select_options_intact",
           "function modelSearchSnapshot(sel)" in app_js
           and "sel._modelSearchBase = groups" in app_js
           and "const groups = modelPickFilterGroups(sel._modelSearchBase, q)" in app_js
           and "sel.textContent = ''" not in app_js[app_js.index("function modelSearchApply("):app_js.index("function modelSearchSync(")]
           and "sel.dispatchEvent(new Event('change', { bubbles: true }))" in app_js,
           "filter must not rewrite the real select options")
        ck("keyboard_and_no_match_line_present",
           "ev.key === 'ArrowDown'" in app_js
           and "ev.key === 'ArrowUp'" in app_js
           and "ev.key === 'Enter'" in app_js
           and "ev.key === 'Escape'" in app_js
           and "'No models match'" in app_js
           and "aria-activedescendant" in app_js
           and "aria-expanded" in app_js)
        ck("styles_keep_look_and_no_layout_jump",
           "select.model-pick-native { display: none !important; }" in css
           and ".model-pick-panel { position: fixed;" in css
           and ".model-pick-panel[hidden] { display: none; }" in css
           and ".model-pick-option.is-active" in css
           and ".model-pick-empty" in css
           and ".model-pick-btn:focus-visible" in css)
        ck("pickers_keep_context_suffix_and_groups",
           "function populateModelSelects()" in app_js
           and "function fillAgentModelSelect(sel, current)" in app_js
           and "ctxSuffixForSelect(id)" in app_js
           and "ctxSuffixForSelect(m)" in app_js
           and "ctxSuffixForSelect('endpoint:' + p.endpoint_id + ':' + p.model)" in app_js
           and "modelSearchSync(selId);" in app_js
           and "modelSearchSync('swap-target');" in app_js
           and "if (sel.id) modelSearchSync(sel.id);" in app_js)

        # Pure filter functions in Node with a small harness.
        source = extract_function(app_js, "modelPickMatch") + "\n" + extract_function(app_js, "modelPickFilterGroups")
        harness = r"""
const groups = [
  {label: '', options: [{value:'auto', text:'Auto'}, {value:'__add_model__', text:'Add Model...'}]},
  {label: 'Local models', options: [
    {value:'bubba-4b', text:'Bubba 4B · ctx max 149,897 tokens'},
    {value:'bubba-9b', text:'Bubba 9B · ctx max 149,897 tokens'},
    {value:'bubba-9b-long', text:'Bubba 9B long · ctx max 149,897 tokens'}]},
  {label: 'Endpoint · QA', options: [{value:'endpoint:e1:qa-md-model', text:'qa-md-model'}]}
];
function assert(c, m) { if (!c) throw new Error(m); }
assert(modelPickMatch('Bubba 9B', 'bubba-9b', 'BUBBA-9B') === true, 'case-insensitive value match');
assert(modelPickMatch('qa-md-model', 'endpoint:e1:qa-md-model', 'md') === true, 'name match');
assert(modelPickMatch('Auto', 'auto', 'zzzz') === false, 'no match');
assert(modelPickFilterGroups(groups, '').reduce((n, g) => n + g.options.length, 0) === 6, 'empty query shows all');
let f = modelPickFilterGroups(groups, 'bubba-9b');
assert(f.length === 1 && f[0].options.length === 2, 'filters by value and drops empty groups');
assert(f[0].options.every(o => o.value.indexOf('bubba-9b') === 0), 'kept matching rows');
f = modelPickFilterGroups(groups, '9b-long');
assert(f.length === 1 && f[0].options.length === 1 && f[0].options[0].value === 'bubba-9b-long', 'matches later row');
f = modelPickFilterGroups(groups, 'long');
assert(f.length === 1 && f[0].options.length === 1 && f[0].options[0].value === 'bubba-9b-long', 'matches display name');
f = modelPickFilterGroups(groups, 'auto');
assert(f.length === 1 && f[0].options.length === 1 && f[0].options[0].value === 'auto', 'flat option');
f = modelPickFilterGroups(groups, 'endpoint:e1');
assert(f.length === 1 && f[0].options.length === 1 && f[0].options[0].value.startsWith('endpoint:'), 'endpoint value');
assert(modelPickFilterGroups(groups, 'zzzz-no-model').length === 0, 'no match returns no groups');
console.log('NODE_FILTER_OK');
"""
        tmp = Path(tempfile.gettempdir()) / "bubba_142q_filter_test.js"
        tmp.write_text(source + "\n" + harness, encoding="utf-8")
        try:
            proc = subprocess.run(["node", str(tmp)], capture_output=True, text=True, timeout=30)
        finally:
            try:
                tmp.unlink()
            except Exception:
                pass
        ck("filter_logic_in_node",
           proc.returncode == 0 and "NODE_FILTER_OK" in (proc.stdout or ""),
           {"rc": proc.returncode, "out": (proc.stdout or "")[-300:], "err": (proc.stderr or "")[-500:]})

        res["passed"] = sum(1 for v in checks.values() if v)
        res["total"] = len(checks)
        res["result"] = "PASS" if res["passed"] == res["total"] else "FAIL"
        res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    except Exception as e:
        res["result"] = "FAIL"
        res["error"] = f"{type(e).__name__}: {e}"
    log("pass142q_test: %s/%s checks, result %s" % (res.get("passed", 0), len(checks), res.get("result")))
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
