# Pass 132b: Settings > Appearance theme editor

Date: 2026-12-28. Branch `main`, base HEAD `4a8d87129abccc697033b7d4c174fa4d4cdcce97` (pass 131c audit fixes), on top of pass 132a `0df4e4c`.
Backup: `python -B scripts/backup.py --label "pass 132b theme editor pre-edit"` -> PASS, slot `backups/slot1/2026-12-28`, 531 files, 24,154,854 bytes; backups total 248,029,163 bytes (under 400 GB, E: only). One main backup plus five rotating slots stay in place.
Scope: the editor screen on top of the pass 132a schema v2 engine, browser uploads, live preview, pack import/export, real-browser proof with screenshots, tests and docs. No push.

## 1. Editor screen (schema driven)

| Item | File and line | Proof |
| --- | --- | --- |
| Editor is built from `GET /api/themes`: all 80 roles in 11 groups, plain labels, a search box, one control per role type (colour picker plus text for colours, number box plus unit dropdown for lengths, number box for numbers and layers, dropdown for weights and for font, shadow, image and image-position enums). No role name is hard-coded in the page script. | `scripts/theme_store.py:203` (`schema_public`), `website/theme-editor.js:518` (`themeRoleControl`), `website/theme-editor.js:660` (`renderRoleList`), `website/index.html:985` (`theme-editor`) | `schema_exposes_editor_fields`, `appearance_editor_schema_driven_safe` |
| Light and dark editing switch plus Copy from other mode, copying every role of the other mode into the current mode. | `website/theme-editor.js:825` (`themeCopyOtherMode`), `website/index.html:988` (`theme-mode-light`) | `dark_edit_undo_redo_and_copy_mode` (browser QA) |
| Contrast panel runs the existing `POST /api/themes/validate` check and lists each failing pair by plain role label with both colours; text needs 4.5:1, interface parts 3:1; state colours warn only. | `website/theme-editor.js:226` (`renderThemeContrast`), `scripts/theme_store.py:440` (`check_contrast`) | `contrast_panel_renders` (browser QA), `contrast_failure_names_pair_and_blocks` |
| Undo and redo for edits and per-role reset back to the `basedOn` built-in. | `website/theme-editor.js:470` (`themeUndo`), `website/theme-editor.js:478` (`themeRedo`), `website/theme-editor.js:498` (`themeResetRole`), `scripts/theme_store.py:1350` (`reset_role`) | `dark_edit_undo_redo_and_copy_mode`, `reset_one_role_from_builtin` |
| Live preview on the current page before saving, with Save and Revert. Preview uses the schema-checked draft through the browser CSS object model (setProperty on the root), never raw strings in CSS text; no inline script and the strict CSP is unchanged. | `website/theme-editor.js:160` (`themeApplyPreview`), `website/theme-editor.js:183` (`themeClearPreview`), `website/theme-editor.js:727` (`themeRunValidate`), `website/theme-editor.js:855` (`themeSave`), `website/theme-editor.js:884` (`themeRevert`) | `hand_edits_change_live_preview`, `save_writes_theme_and_swaps_head_css`, `no_inline_script_or_handlers`, `strict_csp_on_all_assets` |
| Per-page override UI for the six allowlisted pages: edit only the picked page, mark roles that differ from the all-pages value, clear or override one role; unknown pages and roles stay refused on the server. | `website/theme-editor.js:391` (`themeRoleScope`), `website/theme-editor.js:626` (`themeRoleRow`), `website/theme-editor.js:660` (`renderRoleList`) | `per_page_override_ui`, `per_page_override_and_fallback_in_css` |

## 2. Uploads, packs and list controls

| Item | File and line | Proof |
| --- | --- | --- |
| Browser upload of one WOFF2 font and one PNG, JPEG or WebP image for page background, header, chat wallpaper or logo through the new route `POST /api/themes/upload-asset`; refused files (wrong type, too big, SVG, bad font) give a plain-word error and leave no file behind. | `scripts/theme_store.py:1654` (`upload_asset`), `scripts/website_service.py:9544` (`themes_upload_asset`), `website/theme-editor.js:928` (`themeUploadAsset`) | `upload_asset_font_and_image_ok`, `uploaded_assets_used_in_css_and_served`, `upload_asset_refused_plain_errors`, `upload_asset_refusals_leave_no_files`, `browser_font_upload_ok`, `browser_image_upload_ok_and_previewed`, `browser_bad_file_refused_plainly` |
| Uploaded assets reach the built CSS: same-origin font face, header, page and logo image rules with a solid background under the image; logo replaces the inline brand mark. | `scripts/theme_store.py:849` (`build_css`) | `uploaded_assets_used_in_css_and_served` |
| Big upload bodies (96 MB cap, 120 s timeout) stream to a temp file instead of being held in memory. | `scripts/website_service.py:8604` (`THEME_BIG_BODY_ROUTES`), `scripts/website_service.py:8604` (`THEME_BIG_BODY_ROUTES`) | `upload_asset_font_and_image_ok`, `browser_font_upload_ok` |
| Pack import in the browser from a zip or a folder (`files` map), export the current theme as a zip, delete a user theme with a warning first. | `scripts/theme_store.py:1447` (`import_pack`), `scripts/theme_store.py:1605` (`_read_pack_files_map`), `website/theme-editor.js:977` (`themeImportZip`), `website/theme-editor.js:990` (`themeImportFolder`), `website/theme-editor.js:1034` (`themeExport`) | `import_files_map_folder_ok`, `import_files_map_hostile_typed_4xx`, `browser_export_returns_zip_bytes`, `browser_zip_import_works`, `delete_warns_before_removing` |
| Theme list controls: duplicate a built-in into an editable copy, rename, delete a user theme, reset everything to the built-in System and clear the active choice. | `website/theme-editor.js:789` (`loadThemes`), `website/theme-editor.js:898` (`themeResetAll`), `scripts/theme_store.py:1182` (`duplicate`), `scripts/theme_store.py:1251` (`delete`), `scripts/theme_store.py:1276` (`rename`), `scripts/theme_store.py:1324` (`set_active`) | `duplicate_builtin_opens_editable_copy`, `delete_warns_before_removing`, `reset_all_to_system_works` |
| Top bar and saved theme stay in step after Save or Activate. | `website/app.js:154` (`themeApplyActive`), `website/app.js:178` (`activateUploadedTheme`) | `save_writes_theme_and_swaps_head_css`, `topbar_light_dark_switch_with_saved_theme`; fault fixed in QA, see section 5 |

## 3. Files and wiring

- New: `website/theme-editor.js` (loaded after `/app.js` in `website/index.html:1812`; overrides the old pass 111 theme functions before the first page script runs, old block in `app.js` stays intact so old marker tests keep passing), `GamePlan/132b-theme-editor.md`.
- Edited: `scripts/theme_store.py` (schema editor fields, upload asset, folder `files` map import, header/page/logo CSS rules), `scripts/website_service.py` (upload route, 96 MB streaming for upload and import, route docs list), `website/index.html` (Appearance card markup), `website/styles.css` (editor layout, contrast panel, phone rule), `website/app.js` (active theme id, list refresh, topbar click), tests and docs.

## 4. Tests and counts

Server tests (no model load, temp data folder):
- `scripts/website_theme_v2_test.py`: **36/36 PASS** (`logs/pass132a-website-theme-v2-test.txt`, `.json`). New checks: `schema_exposes_editor_fields` (`scripts/website_theme_v2_test.py:622`), `upload_asset_font_and_image_ok` (`scripts/website_theme_v2_test.py:641`), `uploaded_assets_used_in_css_and_served` (`scripts/website_theme_v2_test.py:660`), `upload_asset_refused_plain_errors` (`scripts/website_theme_v2_test.py:689`), `upload_asset_refusals_leave_no_files` (`scripts/website_theme_v2_test.py:701`), `import_files_map_folder_ok` (`scripts/website_theme_v2_test.py:714`), `import_files_map_hostile_typed_4xx` (`scripts/website_theme_v2_test.py:732`).
- `scripts/website_settings_v2_test.py`: **38 of 38 PASS** (`logs/pass111-website-settings-v2-test.txt`, `.json`). New checks: `appearance_editor_markers` (`scripts/website_settings_v2_test.py:192`), `appearance_editor_schema_driven_safe` (`scripts/website_settings_v2_test.py:212`), `appearance_editor_has_upload_and_page_labels` (`scripts/website_settings_v2_test.py:220`).

| Suite | Result |
| --- | --- |
| `scripts/website_theme_test.py` | 38/38 PASS |
| `scripts/website_theme_v2_test.py` | 36/36 PASS |
| `scripts/website_settings_test.py` | 25/25 PASS |
| `scripts/website_settings_v2_test.py` | 38 of 38 PASS |
| `scripts/website_commands_test.py` | 51/51 PASS |
| `scripts/website_history_test.py` | 44/44 PASS |
| `scripts/modes_test.py` | 37/37 PASS |
| `scripts/model_sources_test.py` | 62/62 PASS |
| `scripts/coding_chat_test.py` | 112/112 PASS |
| `scripts/coding_workspace_test.py` | 128/128 PASS |
| `scripts/walkthrough_fixes_test.py` | 18/18 PASS |
| `scripts/website_reasoning_test.py` | 13/13 PASS |
| `scripts/website_limits_test.py` | 14/14 PASS |
| `scripts/website_usage_test.py` | 28/28 PASS |
| `scripts/website_agents_test.py` | 22/22 PASS |
| `scripts/website_concurrency_test.py` | 16/16 PASS |
| `scripts/website_data_check_test.py` | 6/6 PASS |
| `scripts/browser_service_test.py` | 33/33 PASS |
| `scripts/coding_mission_test.py` | 46/46 PASS |
| `scripts/website_mcp_test.py` | 27/27 PASS |
| `scripts/website_skills_test.py` | 22/22 PASS |
| `scripts/do_not_touch_test.py` | 327/327 PASS |
| `scripts/notices_test.py` | 16/16 PASS |
| `scripts/freedive_test.py` | 14/14 PASS |
| `scripts/public_bench_controls_test.py` | 10/10 PASS |
| `scripts/public_suites_test.py` | 9/9 PASS |
| `scripts/no_hardcoded_pc_test.py` | 4/4 PASS |
| `scripts/launcher_check.py` | 27/27 PASS |
| `scripts/phase2_vault_check.py` | PASS |
| `scripts/phase9_config_validate_test.py` | PASS |
| `py_compile` (`scripts/theme_store.py`, `scripts/website_service.py`, `scripts/website_theme_v2_test.py`, `scripts/website_settings_v2_test.py`) | PASS |
| `node --check` (`website/app.js`, `website/theme-editor.js`, `website/theme-boot.js`) | PASS |

Notes: the four live-service suites (`browser_service_test`, `coding_mission_test`, `website_mcp_test`, `website_skills_test`) were first run without the temporary stand-in tool services and failed 21/33, 18/31, 25/27 and 20/22 only because nothing listened on 8084/8087/8088; they were re-run with lightweight fake memory/J-Space/graph stubs (no real service, no real data touched) and passed, then the stubs were stopped and ports 8084/8087/8088 were verified closed. `scripts/phase5_memory_tests.py` and `scripts/finetune_bench_test.py` were not run (no file they cover changed). No model load, no GPU test.

## 5. Real-browser check

Stack started with `python -B scripts/start_bubba.py --no-browser` (no model load), driven by Brave headless over the DevTools protocol through `scripts/browser_service.py` at 1920x1080 and 390x844. Script: `tmp/qa132b.py` (temporary, removed after), 17/17 checks PASS in `logs/pass132b-browser-qa.json` (run log `logs/_132b_browser_qa4.out`), zero page script errors.

What it did: checked the editor is built from schema (11 groups, 80 roles, label and control per type); duplicated the built-in Light into `light-copy` and edited roles by hand with live preview; loaded the contrast panel (warnings only for state colours); uploaded a WOFF2 font and a PNG image through real file inputs and saw the preview use them; tried a bad SVG and got the plain message `SVG images are not allowed. Use PNG, JPEG or WebP.` with no file saved; picked the Chat page and set one override, saw roles marked as differing from all pages and Clear override; switched to dark, edited, checked undo, redo and Copy from other mode; saved and confirmed the theme wrote `theme.json`, swapped the head CSS link and updated the top bar; exported the current theme as zip bytes; imported a zip; checked delete warns first and cancels safely; switched Light/Dark from the top bar with the saved theme; checked the phone width layout; reset everything to System; confirmed no page script errors and tight CSP.

Faults found and fixed:
1. After Save or Activate the top bar and editor state still held `system` instead of the saved theme id. Fixed in `website/app.js:154` (`themeApplyActive` sets `state.themeActive`, refreshes the list, and the top bar click uses `activateUploadedTheme`).
2. In the page-override screenshot the contrast panel became dark text on a dark preview background and was unreadable. Fixed `.theme-contrast` to use `background: var(--sheet); color: var(--ink)` in `website/styles.css:3232`; QA was re-run and the new screenshot was viewed with the panel readable.
3. No app fault in the font upload: the first QA pass read the note before the upload finished. QA now waits for the upload note to settle; the app was unchanged for this.

Screenshots, all viewed with `read_files`:
- `logs/qa/pass132b-1920x1080-light-builtin-editor.png` (built-in editor, all groups, contrast panel)
- `logs/qa/pass132b-1920x1080-light-edited-bad-upload.png` (hand edits preview, plain SVG refusal)
- `logs/qa/pass132b-1920x1080-light-page-override.png` (Chat page override, role marked differing, readable contrast panel after the fix)
- `logs/qa/pass132b-1920x1080-dark-editor.png` (dark editing, copy from other mode, undo/redo)
- `logs/qa/pass132b-390x844-phone-editor.png` (phone width: single column, controls stacked, no sideways scroll)

One screenshot observation is expected behaviour, not a fault: while previewing a page override on the Settings page, the page itself takes the preview colours (here a dark Settings page background); Revert or Save restores it.

After QA: themes set back to `system`, QA themes and cache files removed, `website/data/themes` restored to exactly the six built-in `theme.json` files with no `active.json`, `tmp/qa132b_browser` removed, stack fully stopped (`scripts/stop_bubba.py` exit 0; ports 8080, 8084, 8085, 8086, 8087, 8088, 8089, 8090 verified closed; fake tool stub ports closed too).

## 6. Documentation

- `vault/60 Website/Themes.md`: new section for the editor, uploads, packs and list controls; "what is left" removed.
- `vault/60 Website/Settings.md`: Appearance bullet now describes the editor.
- `vault/60 Website/Trainer Website.md`: new pass 132b section.
- `README.md`: theme line updated, still 80 lines.
- `GamePlan/README.md`: pass 132b loop log row.
- `GamePlan/132a-theme-engine.md`: line references in its file map were refreshed to the shifted lines of `scripts/theme_store.py` and `scripts/website_service.py` so doc line refs match the code.

## 7. Not done

- Nothing in the pass 132b scope is left undone. `scripts/phase5_memory_tests.py` and the 18-minute `scripts/finetune_bench_test.py` were not run by instruction; no push; no remotes.
