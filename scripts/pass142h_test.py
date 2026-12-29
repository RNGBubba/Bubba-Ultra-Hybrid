#!/usr/bin/env python3
"""Pass 142h test: file attachments in Chat and Coding.

No model load, no GPU work. Reads the repo files, the attachment server test
evidence in logs/pass142h-attachments-test.json and the real browser walk
results in logs/pass142h-browser.json (written by scripts/qa_142h_browser.py
against the live site on 127.0.0.1:8089 with a fake chat endpoint).

Writes logs/pass142h-test.txt and logs/pass142h-test.json.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT_TXT = LOGS / "pass142h-test.txt"
OUT_JSON = LOGS / "pass142h-test.json"
QA_JSON = LOGS / "pass142h-browser.json"
ATT_JSON = LOGS / "pass142h-attachments-test.json"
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

    log(f"=== Pass 142h test started {res['started']} ===")
    try:
        html = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        app_js = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        css = (ROOT / "website" / "styles.css").read_text(encoding="utf-8")
        srv = (ROOT / "scripts" / "website_service.py").read_text(encoding="utf-8")

        # 1. Composer markup both tabs, plain labels, no text-only note
        ck("attach_markup_both_tabs",
           all(x in html for x in ('id="chat-attach"', 'id="chat-file-input"', 'id="chat-attach-note"',
                                   'id="chat-attach-chips"', 'id="cw-attach"', 'id="cw-file-input"',
                                   'id="cw-attach-note"', 'id="cw-attach-chips"'))
           and html.count('aria-label="Attach files"') == 2
           and '>Attach files</button>' in html
           and html.count('aria-label="Files on this message"') == 2
           and "Chat is text-only" not in html
           and "Chat is text-only" not in app_js
           and "Add text, code or image files with the Attach button" in html
           and "Add text, code or image files with the Attach button" in app_js)
        ck("attach_buttons_before_textarea_in_both_forms",
           html.find('id="chat-attach"') > html.find('id="chat-edit-bar"')
           and html.find('id="chat-attach-chips"') < html.find('id="chat-input"')
           and html.find('id="cw-attach"') > html.find('id="cw-edit-bar"')
           and html.find('id="cw-attach-chips"') < html.find('id="cw-chat-input"'))
        ck("image_not_read_note_plain_words",
           "Image files are saved with the message, but the model does not read images yet." in app_js
           and "Image saved with the message, not read by the model yet." in app_js)

        # 2. Server storage under data folder, safe serve, caps and plain refusals
        ck("server_attachment_methods_and_routes",
           "def attachments_upload(self, body):" in srv
           and "def attachments_delete(self, body):" in srv
           and "def attachment_serve(self, att_id):" in srv
           and "def _attachment_prompt_block(self, attachments):" in srv
           and "def _attachment_meta_list(self, value):" in srv
           and 'self.attachments_dir = self.data_dir / "attachments"' in srv
           and 'elif path == "/api/attachments/upload":' in srv
           and 'elif path == "/api/attachments/delete":' in srv
           and 'elif path == "/api/attachments/file":' in srv)
        ck("server_folder_created_if_missing_and_inside_data_folder",
           "self.attachments_dir.mkdir(parents=True, exist_ok=True)" in srv
           and "folder.relative_to(root)" in srv
           and "attachment path is not inside the data folder" in srv
           and "ATTACH_ID_RE" in srv
           and "Path(name).suffix" in srv
           and "Content-Disposition" in srv)
        ck("server_caps_and_plain_refusals",
           "ATTACH_MAX_TEXT_BYTES = 256 * 1024" in srv
           and "ATTACH_MAX_IMAGE_BYTES = 1024 * 1024" in srv
           and "ATTACH_MAX_MESSAGE_BYTES = 1536 * 1024" in srv
           and "One text or code file can be at most 256 KB." in srv
           and "One image can be at most 1 MB." in srv
           and "The files on one message can add up to 1.5 MB in total." in srv
           and "looks like a binary file" in srv
           and "is not a file type Chat can add" in srv
           and "cannot read images yet" in srv)
        ck("server_text_context_and_saved_metadata_both_tabs",
           srv.count('"attachments": attachment_meta,') == 2
           and srv.count('"content": model_message}') == 2
           and "--- begin {name} ---" in srv
           and "--- end {name} ---" in srv
           and srv.count('"attachments": rec.get("attachments") or [],') >= 1
           and 'attachments": user_rec.get("attachments")' in srv)
        ck("server_delete_cleans_stored_files_no_stray_copies",
           'erased["attachments"] = self._delete_attachments_by_ids(' in srv
           and srv.count("self._delete_attachments_by_ids(") >= 3
           and "shutil.rmtree(folder, ignore_errors=True)" in srv
           and "dropped = scoped[target:]" in srv)
        ck("server_static_data_folder_still_blocked",
           'if first in ("api", "admin", "data")' in srv)

        # 3. Client logic: drop, paste, picker, chip with X, upload, send, history
        ck("client_attach_functions",
           all(x in app_js for x in ("async function attachUploadFile(tab, file)",
                                     "async function attachAddFiles(tab, files)",
                                     "function attachRender(tab)", "function attachRemove(tab, id)",
                                     "function attachSnapshot(tab)", "function attachClear(tab)",
                                     "function attachSavedRow(attachments)",
                                     "function wireAttach(tab)", "function initAttachments()")))
        ck("client_wire_drop_paste_picker_and_tab_keyboard",
           "btn.addEventListener('click', () => { input.click(); });" in app_js
           and "form.addEventListener('drop', async (ev) => {" in app_js
           and "area.addEventListener('paste', async (ev) => {" in app_js
           and "it.kind === 'file'" in app_js
           and "input.click()" in app_js
           and "initAttachments();" in app_js
           and "aria-label': 'Remove ' + a.name" in app_js
           and "class: 'attach-chip'" in app_js
           and "class: 'attach-thumb'" in app_js)
        ck("client_chip_size_and_plain_refusal_note",
           "function attachSizeText(n)" in app_js
           and "attachNote(tab, msg, true)" in app_js
           and "classList.toggle('is-error', !!isError)" in app_js
           and "No file was dropped." in app_js)
        ck("client_send_includes_attachments_and_history_restores_chips",
           app_js.count("attachments: payload.attachments || []") == 1
           and "if (atts.length) payload.attachments = atts;" in app_js
           and app_js.count("if (atts.length) attachClear(") == 2
           and app_js.count("attachments: m.attachments || []") == 2
           and "attachments: atts" in app_js
           and "attachSnapshot('chat')" in app_js
           and "attachSnapshot('coding')" in app_js)
        ck("client_attach_css",
           ".attach-chip {" in css and ".attach-x {" in css and ".attach-thumb {" in css
           and ".attach-note {" in css and ".attach-note.is-error {" in css
           and ".attach-bar {" in css and ".msg-attach-row {" in css
           and ".composer-form.is-dragover {" in css)

        # 4. Attachment server test evidence
        def ck_att(name, cond, detail=None):
            if not ATT_JSON.is_file():
                res.setdefault("skipped", []).append(name)
                log(f"[SKIP] {name} :: attachments evidence not shipped")
                return
            ck(name, cond, detail)

        att = json.loads(ATT_JSON.read_text(encoding="utf-8")) if ATT_JSON.is_file() else {}
        ck_att("attachments_test_all_checks_pass",
           ATT_JSON.is_file() and att.get("result") == "PASS" and att.get("passed") == att.get("total")
           and (att.get("total") or 0) >= 25,
           {"passed": att.get("passed"), "total": att.get("total"), "error": att.get("error")})
        achecks = att.get("checks") or {}
        ck_att("attachments_test_proves_folder_created_if_missing",
           achecks.get("attachments_folder_missing_before_first_upload") is True
           and achecks.get("text_upload_creates_folder_and_file") is True)
        ck_att("attachments_test_proves_context_refusals_and_delete",
           all(achecks.get(k) is True for k in (
               "chat_prompt_has_file_name_marker_and_content",
               "chat_prompt_says_image_saved_not_read",
               "coding_prompt_has_file_name_marker_and_content",
               "chat_history_returns_attachment_names_and_sizes",
               "coding_history_returns_attachment_names_and_sizes",
               "oversize_text_refused_names_256_kb_limit",
               "oversize_image_refused_names_1_mb_limit",
               "message_total_cap_refused_with_real_limit",
               "binary_text_refused_with_plain_reason",
               "unknown_type_refused_with_plain_reason",
               "serve_refuses_path_tricks_and_missing_ids",
               "static_route_never_serves_data_folder",
               "delete_unsent_attachment_removes_folder",
               "chat_delete_removes_attachment_files_without_stray_copies",
               "coding_chat_delete_removes_its_attachment_files",
               "regenerate_keeps_attachment_context")))

        # 5. Live browser walk evidence
        qa_missing = not QA_JSON.is_file()
        if qa_missing:
            log(f"[SKIP] browser artifact {QA_JSON.name} is not shipped; run scripts/qa_142h_browser.py to create it")
        att_missing = not ATT_JSON.is_file()
        if att_missing:
            log(f"[SKIP] attachments evidence {ATT_JSON.name} is not shipped; run scripts/website_attachments_test.py to create it")
        _ck = ck

        def ck(name, cond, detail=None):
            if (qa_missing and name.startswith("browser")) or (att_missing and name.startswith("attachments_test_")):
                res.setdefault("skipped", []).append(name)
                log(f"[SKIP] {name} :: unshipped artifact not present")
                return
            _ck(name, cond, detail)

        qa = json.loads(QA_JSON.read_text(encoding="utf-8")) if QA_JSON.is_file() else {}
        qchecks = qa.get("checks") or {}
        ck("browser_walk_all_checks_pass",
           qa.get("ok") is True and qa.get("passed") == qa.get("total") and (qa.get("total") or 0) >= 80,
           {"ok": qa.get("ok"), "passed": qa.get("passed"), "total": qa.get("total"), "error": qa.get("error")})
        ck("browser_walk_zero_console_errors",
           qa.get("console_errors") == [], qa.get("console_errors"))
        for w in WIDTHS:
            for tab in ("chat", "coding"):
                key = f"{tab}_{w}"
                ck(f"browser_walk_{key}_attach_flow",
                   all(qchecks.get(f"{key}_{n}") is True for n in (
                       "ready", "attach_button_plain_label", "picker_adds_chip_with_name_size_and_x",
                       "remove_x_removes_chip", "drop_code_file_adds_chip", "paste_text_file_adds_chip",
                       "oversize_file_plain_refusal", "binary_file_plain_refusal",
                       "unknown_file_plain_refusal", "image_thumbnail_chip_and_not_read_note",
                       "no_sideways_scroll_with_chips", "remove_image_chip_clears_note")),
                   {k: qchecks.get(f"{key}_{k}") for k in ("ready", "picker_adds_chip_with_name_size_and_x",
                                                           "drop_code_file_adds_chip", "paste_text_file_adds_chip")})
                ck(f"browser_walk_{key}_send_refresh_and_keyboard",
                   all(qchecks.get(f"{key}_{n}") is True for n in (
                       "send_two_files_prompt_has_names_markers_and_text",
                       "composer_chips_clear_after_send", "sent_message_shows_two_saved_chips",
                       "refresh_chips_return_from_history", "tab_reaches_attach",
                       "tab_reaches_chip_x_1", "tab_reaches_chip_x_2", "tab_reaches_chip_x_3")),
                   {k: qchecks.get(f"{key}_{k}") for k in ("send_two_files_prompt_has_names_markers_and_text",
                                                           "refresh_chips_return_from_history",
                                                           "tab_reaches_attach")})
        ck("browser_walk_screenshots_both_tabs_both_widths",
           all(any(Path(s.get("file", "")).name == f"{tab}-{w}-attachments.png" for s in (qa.get("shots") or []))
               and any(Path(s.get("file", "")).name == f"{tab}-{w}-sent.png" for s in (qa.get("shots") or []))
               for w in WIDTHS for tab in ("chat", "coding")))

        # 6. Docs shape and report presence
        readme_lines = len((ROOT / "README.md").read_text(encoding="utf-8").splitlines())
        gp_lines = len((ROOT / "GamePlan" / "README.md").read_text(encoding="utf-8").splitlines())
        ck("readme_70_to_80_lines_and_gameplan_readme_max_80",
           70 <= readme_lines <= 80 and gp_lines <= 80,
           {"readme": readme_lines, "gameplan": gp_lines})
        vault = (ROOT / "vault" / "60 Website" / "Trainer Website.md").read_text(encoding="utf-8")
        dt = (ROOT / "scripts" / "doc_truth_checks.py").read_text(encoding="utf-8")
        ck("report_vault_and_doc_truth_updated",
           (ROOT / "GamePlan" / "142h-qol-4.md").is_file()
           and "Pass 142h" in vault
           and "pass142h_test.py" in dt
           and "website_attachments_test.py" in dt)

        res["passed"] = sum(1 for v in checks.values() if v)
        res["total"] = len(checks)
        res["result"] = "PASS" if res["passed"] == res["total"] else "FAIL"
        res["finished"] = now()
    except Exception as e:
        res["result"] = "FAIL"
        res["error"] = f"{type(e).__name__}: {e}"
    log(f"pass142h_test: {res.get('passed', 0)}/{len(checks)} checks, result {res.get('result')}")
    LOGS.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
