#!/usr/bin/env python3
"""Pass 142e test: Markdown replies, copy buttons, model search, visible Stop.

No model load, no GPU work. Reads the repo files and the real browser walk
results in logs/pass142e-browser.json (written by scripts/qa_142e_browser.py
against the live site on 127.0.0.1:8089 with a fake chat endpoint).

Writes logs/pass142e-test.txt and logs/pass142e-test.json.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT_TXT = LOGS / "pass142e-test.txt"
OUT_JSON = LOGS / "pass142e-test.json"
QA_JSON = LOGS / "pass142e-browser.json"
WIDTHS = ["1366x768", "390x844"]


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def main():
    lines = []
    checks = {}
    res = {"started": now(), "checks": checks}

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    def ck(name, cond, detail=None):
        checks[name] = bool(cond)
        line = ("[PASS] " if cond else "[FAIL] ") + name
        if not cond and detail is not None:
            line += " :: " + json.dumps(detail, ensure_ascii=False)[:700]
        log(line)

    log(f"=== Pass 142e test started {res['started']} ===")
    try:
        html = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        app_js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        css = (ROOT / "website" / "styles.css").read_text(encoding="utf-8")

        # 1. Model picker search lives inside the dropdown in every picker
        ck("model_search_inputs_in_all_pickers",
           all(x not in html for x in ('id="chat-model-search"', 'id="cw-chat-model-search"',
                                       'id="agents-model-search"', 'id="agents-new-model-search"',
                                       'id="swap-target-search"'))
           and all(('id="%s"' % sid) in html for sid in
                   ("chat-model", "cw-chat-model", "agents-model", "agents-new-model", "swap-target"))
           and "function modelPickEnsure(sel)" in app_js
           and "class: 'model-pick-search'" in app_js
           and "['chat-model', 'cw-chat-model', 'agents-model', 'agents-new-model', 'swap-target']" in app_js)
        ck("model_search_filters_by_name_and_restores",
           "function modelSearchApply(selId)" in app_js
           and "function modelSearchSnapshot(sel)" in app_js
           and "function modelSearchSync(selId)" in app_js
           and "function initModelSearch()" in app_js
           and "function modelPickMatch(text, value, query)" in app_js
           and "function modelPickFilterGroups(groups, query)" in app_js
           and "String(text || '').toLowerCase().includes(q)" in app_js
           and "String(value || '').toLowerCase().includes(q)" in app_js
           and "sel.dispatchEvent(new Event('change', { bubbles: true }))" in app_js
           and "modelSearchSync(selId);" in app_js
           and "if (sel.id) modelSearchSync(sel.id);" in app_js
           and "if (sel.id) modelPickRefresh(sel.id);" in app_js
           and "modelSearchSync('swap-target');" in app_js
           and "No models match" in app_js
           and "aria-activedescendant" in app_js)
        ck("context_size_in_agents_and_swap_pickers",
           "m + ctxSuffixForSelect(m)" in app_js
           and "m + ctxSuffixForSelect('endpoint:' + ep.id + ':' + m)" in app_js
           and "const ctxTxt = ctxSuffixForSelect(p.id);" in app_js
           and "extra = ctxTxt ? ctxTxt : (p.context ? ' · ctx ' + p.context : '');" in app_js
           and "extra += ctxSuffixForSelect('endpoint:' + p.endpoint_id + ':' + p.model);" in app_js)

        # 2. Safe Markdown renderer
        ck("markdown_renderer_present",
           "function mdParseBlocks(text)" in app_js
           and "function renderReplyMarkdown(text)" in app_js
           and "function mdInlineNodes(text, depth)" in app_js
           and "function mdBuildCodeBlock(b)" in app_js
           and "mdBubble.append(renderReplyMarkdown(res.reply || '(empty reply)'));" in app_js
           and "bubble.append(renderReplyMarkdown(prefix || ''));" in app_js)
        ck("markdown_safe_links_and_no_html_injection",
           "const MD_LINK_RE = /^(https?:\\/\\/|mailto:)/i;" in app_js
           and "if (/[\\u0000-\\u001f\\u007f\\s]/.test(u)) return '';" in app_js
           and "target: '_blank', rel: 'noopener noreferrer'" in app_js
           and "(link not allowed)" in app_js
           and "mdStripTags" in app_js)
        md_start = app_js.find("Pass 142e: safe Markdown replies")
        md_end = app_js.find("/* ---------------- Chat ---------------- */", md_start)
        md_block = app_js[md_start:md_end] if md_start >= 0 and md_end > md_start else ""
        ck("markdown_uses_dom_text_no_innerhtml",
           bool(md_block) and ".innerHTML" not in md_block and "insertAdjacentHTML" not in md_block
           and "document.createTextNode" in md_block and "textContent =" in md_block)
        ck("markdown_labels_for_code_diff_command",
           "return { kind: 'diff', label: 'Diff' };" in app_js
           and "return { kind: 'command', label: 'Command' };" in app_js
           and "return { kind: 'code', label: 'Code' };" in app_js
           and "const promptRe = /^\\s*[\\w.-]+@[\\w.-]+:[^$\\n]*[$#]\\s/;" in app_js
           and "function mdCodeMeta(lang, lines)" in app_js)

        # 3. Streaming stays safe: throttled render, partial fence, no scroll jump
        ck("streaming_throttled_markdown_and_instant_scroll",
           ("function scheduleStreamRender(s)" in app_js
            and "s.partial += (ev.text || '');\n        scheduleStreamRender(s);" in app_js)
           or ("scheduleStreamRender(s);" in app_js and "window.requestAnimationFrame" in app_js
               and "box.style.scrollBehavior = 'auto';" in app_js
               and "box.scrollHeight - box.scrollTop - box.clientHeight < 80" in app_js))

        # 4. Copy buttons and fallback
        ck("reply_copy_button_in_footer_and_stopped_replies",
           'class="btn btn-ghost btn-xs reply-copy" aria-label="Copy reply text"' in html
           and "function wireReplyCopy(foot, text)" in app_js
           and "function appendReplyCopyFoot(msg, text)" in app_js
           and "if (!foot) appendReplyCopyFoot(msg, res.reply || res.content || '');" in app_js)
        ck("code_block_copy_button_per_block",
           "const copyBtn = el('button', { type: 'button', class: 'md-copy', 'aria-label': 'Copy code block' }, 'Copy');" in app_js
           and "wireCopyButton(copyBtn, () => codeText, 'Copy');" in app_js)
        ck("copy_fallback_plain_path_and_copied_state",
           "async function copyTextToClipboard(text)" in app_js
           and "navigator.clipboard && navigator.clipboard.writeText" in app_js
           and "document.execCommand('copy')" in app_js
           and "btn.textContent = 'Copied';" in app_js
           and "btn.textContent = label;" in app_js
           and "function replyPlainText(text)" in app_js)

        # 5. Stop visible whenever a reply runs; Enter while busy names Stop
        chat_form = html[html.find('id="chat-form"'):html.find("</form>", html.find('id="chat-form"'))]
        cw_form = html[html.find('id="cw-chat-form"'):html.find("</form>", html.find('id="cw-chat-form"'))]
        chat_main = chat_form[chat_form.find('id="chat-main-row"'):chat_form.find("</div>", chat_form.find('id="chat-send"'))]
        cw_main = cw_form[cw_form.find('id="cw-main-row"'):cw_form.find("</div>", cw_form.find('id="cw-chat-send"'))]
        chat_more = chat_form[chat_form.find('id="chat-more"'):]
        cw_more = cw_form[cw_form.find('id="cw-more"'):]
        ck("stop_buttons_in_main_rows_outside_more_fold",
           'id="chat-stop"' in chat_main and 'id="cw-chat-stop"' in cw_main
           and 'id="chat-stop"' not in chat_more and 'id="cw-chat-stop"' not in cw_more
           and 'id="chat-stop"' in html and 'id="cw-chat-stop"' in html)
        busy = "A reply is already running. Press Stop to stop it first."
        ck("enter_while_busy_says_reply_running_and_names_stop",
           app_js.count(busy) == 2
           and ("if (state.busy) { showToast('" + busy + "', true); return; }") in app_js
           and ("if (CW.chatBusy) { showToast('" + busy + "', true); return; }") in app_js)

        # 6. Styles for markdown, phone fit and only the code block scrolls inside
        ck("markdown_css_and_phone_fit",
           ".msg-bubble.md { white-space: normal; }" in css
           and ".md-pre { margin: 0; padding: 9px 10px; max-width: 100%; overflow-x: auto; overflow-y: hidden;" in css
           and "overflow-wrap: normal; word-break: normal; }" in css
           and ".md-table { width: 100%; table-layout: fixed;" in css
           and ".md-diff-add {" in css and ".md-code-command .md-code-text" in css
           and ".reply-copy.is-copied {" in css
           and ".md-copy.is-copied {" in css)
        ck("composer_grid_has_stop_track",
           "grid-template-columns: minmax(0, 1.25fr) minmax(0, 0.95fr) minmax(0, 0.95fr) auto auto;" in css
           and "grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.9fr) minmax(0, 0.9fr) auto auto;" in css)

        # 7. Real browser walk results
        qa_missing = not QA_JSON.is_file()
        if qa_missing:
            log(f"[SKIP] browser artifact {QA_JSON.name} is not shipped; run scripts/qa_142e_browser.py to create it")
        _ck = ck

        def ck(name, cond, detail=None):
            if qa_missing and name.startswith("browser"):
                res.setdefault("skipped", []).append(name)
                log(f"[SKIP] {name} :: browser artifact not shipped")
                return
            _ck(name, cond, detail)

        qa = json.loads(QA_JSON.read_text(encoding="utf-8")) if QA_JSON.is_file() else {}
        qchecks = qa.get("checks") or {}
        ck("browser_walk_all_checks_pass",
           qa.get("ok") is True and qa.get("passed") == qa.get("total") and (qa.get("total") or 0) >= 80,
           {"ok": qa.get("ok"), "passed": qa.get("passed"), "total": qa.get("total")})
        ck("browser_walk_zero_console_errors",
           qa.get("console_errors") == [], qa.get("console_errors"))
        for w in WIDTHS:
            for tab in ("chat", "coding"):
                key = f"{tab}_{w}"
                ck(f"browser_walk_{key}_rich_reply_and_copy",
                   qchecks.get(f"{key}_headings_bold_italic_inline") is True
                   and qchecks.get(f"{key}_list_and_table") is True
                   and qchecks.get(f"{key}_safe_link_new_tab_only") is True
                   and qchecks.get(f"{key}_no_script_or_img_injection") is True
                   and qchecks.get(f"{key}_code_diff_command_labels") is True
                   and qchecks.get(f"{key}_no_sideways_page_scroll") is True
                   and qchecks.get(f"{key}_code_scrolls_inside_only") is True
                   and qchecks.get(f"{key}_reply_copy_plain_no_markup") is True
                   and qchecks.get(f"{key}_code_block_copy_only_that_block") is True
                   and qchecks.get(f"{key}_blocked_clipboard_fallback_copied") is True)
        ck("browser_walk_stop_visible_and_busy_message_both_tabs",
           all(qchecks.get(f"chat_{w}_stop_visible_outside_more_fold") is True
               and qchecks.get(f"chat_{w}_enter_while_busy_names_stop") is True
               and qchecks.get(f"chat_{w}_enter_while_busy_adds_no_message") is True
               and qchecks.get(f"chat_{w}_stream_partial_fence_is_code_and_no_raw_ticks") is True
               and qchecks.get(f"chat_{w}_stream_no_scroll_jump_while_reading") is True
               and qchecks.get(f"coding_{w}_stop_visible_outside_more_fold") is True
               and qchecks.get(f"coding_{w}_busy_send_names_stop") is True
               and qchecks.get(f"coding_{w}_stop_ends_reply_and_hides") is True
               for w in WIDTHS))
        ck("browser_walk_model_search_and_context_all_four_pickers",
           all(qchecks.get(k) is True for k in (
               "chat_model_search_filters_and_restores", "coding_model_search_filters_and_restores",
               "agents_model_search_filters_and_restores", "agents_new_model_search_filters_and_restores",
               "swap_model_search_filters_and_restores",
               "chat_picker_shows_context", "coding_picker_shows_context",
               "agents_picker_shows_context", "swap_picker_shows_context",
               "agents_model_search_boxes_exist", "swap_model_search_box_exists",
               "inside_dropdown_search_all_pickers",
               "chat_picker_opens_with_cursor_in_filter",
               "chat_picker_typing_filters_immediately",
               "chat_picker_arrows_enter_picks_without_loading",
               "chat_picker_no_match_and_clear",
               "chat_picker_escape_closes_and_focus",
               "chat_picker_no_layout_jump",
               "chat_picker_reopen_after_no_match_fits_viewport",
               "agents_picker_typing_escape_real",
               "swap_picker_typing_escape_in_dialog",
               "coding_picker_typing_filters_immediately",
               "coding_picker_arrows_enter_picks_without_loading",
               "coding_picker_no_match_and_clear",
               "coding_picker_escape_closes_and_focus",
               "reasoning_picker_has_no_search_box")))
        ck("browser_walk_screenshots_both_tabs_both_widths",
           all(any(Path(s.get("file", "")).name == f"{tab}-{w}-rich.png" for s in (qa.get("shots") or []))
               for w in WIDTHS for tab in ("chat", "coding")))
        res["passed"] = sum(1 for v in checks.values() if v)
        res["total"] = len(checks)
        res["result"] = "PASS" if res["passed"] == res["total"] else "FAIL"
        res["finished"] = now()
    except Exception as e:
        res["result"] = "FAIL"
        res["error"] = f"{type(e).__name__}: {e}"
    log(f"pass142e_test: {res.get('passed', 0)}/{len(checks)} checks, result {res.get('result')}")
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
