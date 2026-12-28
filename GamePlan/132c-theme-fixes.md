# Pass 132c: theme audit fixes

Date: 2026-12-28. Branch `main`, base HEAD `044878d50f21a9b691d52e6be9b4a3f12c697b98` (pass 133 QA fixes). No push, no remotes.
Backup: `python -B scripts/backup.py --label "pass 132c theme audit fixes pre-edit"` -> PASS, slot `backups/slot1/2026-12-28`, 532 files, 24,322,832 bytes; backups total 248,197,441 bytes (under 400 GB, E: only). One main backup plus five rotating slots stay in place. No file on the system drive was touched.
Scope: every blocker, major, minor and suggestion in `GamePlan/Audit-132-themes.md` (read-only audit, left uncommitted). Tests extended in `scripts/website_theme_v2_test.py` and `scripts/website_settings_v2_test.py`; new retained browser QA script `scripts/qa_132c_theme_browser.py`; docs and vault updated; local commit as MrBubba.

## Blocker 1: folder import path traversal

- **What was wrong:** `POST /api/themes/import` with `{"folder": "<any path>"}` resolved and walked any folder on the PC through `_read_pack_folder`, reading `theme.json` and `assets/...` from outside the themes folder.
- **What changed:** `import_pack` passes the raw string to `_read_pack_folder` (`scripts/theme_store.py:1762`, `_read_pack_folder`). The folder path must now be relative, must not hold `..`, a drive letter, a leading slash or a backslash, must not follow a symbolic link or junction on any part, must resolve inside the themes folder, must not be the themes folder itself, and every file must resolve inside that same folder. Browser folder import still sends the picked-file map (`scripts/theme_store.py:1601`, `_read_pack_files_map`).
- **Proof:** `folder_import_refuses_escape_and_symlinks` (`scripts/website_theme_v2_test.py:534`) covers absolute paths inside and outside the root, `..`, nested `..`, a junction that points outside the root, a junction inside a pack folder, and no folder created. The old folder test now uses a relative folder inside the themes folder. Server test also in `folder_import_escape_refused_and_mode_head` (`scripts/website_settings_v2_test.py:441`). **FIXED**

## Major 1: duplicate quota bypass

- **What was wrong:** `duplicate()` copied every asset and wrote the manifest with no quota check, so repeated duplication could pass the 96 MB cap; a failure could leave a partial folder.
- **What changed:** `duplicate` (`scripts/theme_store.py:1182`, `duplicate`) now sums the source asset bytes and the manifest size before creating the folder, refuses with HTTP 413 and a plain quota sentence when it would pass `QUOTA_MAX`, checks the theme before writing, and deletes any partial folder on failure. The dead empty `if ...: pass` was removed.
- **Proof:** `quota_refuses_duplicate_save_upload_import` (`scripts/website_theme_v2_test.py:779`) lowers the cap in-process, checks 413 with code `quota` for duplicate, save, upload and import, checks no new folder and the source assets unchanged. **FIXED**

## Major 2: editor image upload leaked from a selected page

- **What was wrong:** after an image upload, the chosen role was written into `state.themeDraft.modes[state.themeMode][role]` even when a page was selected, so a page edit silently changed all pages and ignored the page-role allowlist.
- **What changed:** `themeUploadAsset` (`website/theme-editor.js:928`, `themeUploadAsset`) checks `state.themePage` for image uploads: with a page selected it changes no all-pages role and shows the plain note that image roles apply to all pages and that the image can be picked under Page wallpaper or on All pages. A per-page wallpaper picker is added (`website/index.html:1018`, `theme-page-wallpaper`; `website/theme-editor.js:429` `renderPageWallpaperOptions`; `website/theme-editor.js:453` `themeSetPageWallpaper`). Minor 6 uses the same picker.
- **Proof:** static check `appearance_editor_page_image_upload_and_undo_safe` (`scripts/website_settings_v2_test.py:230`); browser check `page_selected_upload_keeps_all_pages_role` and `page_override_stays_on_page` in `scripts/qa_132c_theme_browser.py` (17/17 PASS). **FIXED**

## Major 3: upload changed the saved baseline and Undo/Revert state

- **What was wrong:** `themeUploadAsset` overwrote both `state.themeDraft.assets` and `state.themeSaved.assets` before applying the role and pushed history before the update. Undo then dropped the asset from the draft while the saved copy kept it, and the docs said the upload needed Save and that Revert dropped it, while the server had already written `theme.json`.
- **What changed:** the upload rule is now explicit and the same in server, editor and docs: an accepted file is saved to the theme at once; the role choice is a draft change and needs Save. `themeUploadAsset` sets `state.themeSaved` from the server answer and copies only the asset map into the draft, then pushes history after the server accepts the file, only when a role change is applied. Revert therefore returns to the server copy with the asset kept. Docs updated in `vault/60 Website/Themes.md`.
- **Proof:** `appearance_editor_page_image_upload_and_undo_safe` (`scripts/website_settings_v2_test.py:230`); browser checks `image_upload_sets_all_pages_role_in_draft_only`, `undo_keeps_assets_and_cleans_empty_page` and `revert_matches_saved_and_keeps_asset` (`scripts/qa_132c_theme_browser.py`). **FIXED**

## Major 4: contrast pairs missed top bar and selected rows

- **What was wrong:** `TEXT_PAIRS` omitted real combinations such as `text.primary` on `bg.topbar` and `bg.selected`, and secondary or muted text on `bg.surfaceAlt`, `bg.sidebar`, `bg.hover`, `bg.topbar` and `bg.selected`, so unreadable top-bar text could pass.
- **What changed:** `TEXT_PAIRS` (`scripts/theme_store.py:168`, `TEXT_PAIRS`) now lists text primary, secondary and muted on all those surfaces at 4.5:1. All six built-ins still pass.
- **Proof:** `contrast_covers_topbar_and_selected_rows` (`scripts/website_theme_v2_test.py:754`) checks every built-in theme passes the new pairs and that dark `bg.topbar` and `bg.selected` fail naming `text.primary`. **FIXED**

## Major 5: active theme mode not applied on load

- **What was wrong:** only `localStorage` drove `data-theme`; `themeApplyActive` stored `theme:<id>` and dropped the old custom key, so a fresh browser fell back to the OS colour scheme and a theme saved in Light on an OS-dark machine turned dark after Save.
- **What changed:** `active.json` now stores `mode` (`light`, `dark` or `system`) beside the id. `set_active` (`scripts/theme_store.py:1320`, `set_active`) validates and saves the mode; `get_active_mode` (`scripts/theme_store.py:1014`, `get_active_mode`) reads it; `head_link` (`scripts/theme_store.py:2007`, `head_link`) returns it. `_send_index` (`scripts/website_service.py:8127`, `_send_index`) renders `data-theme-active` and `data-theme-mode` on `<html>` and on the head link; `GET /api/themes/active` returns the mode (`scripts/website_service.py:7452`). `themeApplyActive` (`website/app.js:154`, `themeApplyActive`) sends the mode; `themeSwapHeadCss` (`website/app.js:134`, `themeSwapHeadCss`) and `applyTheme` read it; `themeSave` passes the editor mode. `theme-boot.js` reads the saved mode (`website/theme-boot.js:27`, `activeInfo`; `website/theme-boot.js:48`, `apply`) and clears the legacy custom key.
- **Proof:** `active_theme_mode_saved_and_in_page_head` (`scripts/website_theme_v2_test.py:843`), `folder_import_escape_refused_and_mode_head` (`scripts/website_settings_v2_test.py:441`), and browser checks `save_writes_theme_and_head_mode_light`, `save_writes_dark_mode`, `fresh_browser_uses_saved_dark_mode` (empty localStorage reload shows dark). **FIXED**

## Major 6: docs claimed sliders that did not exist

- **What was wrong:** three docs said lengths, weights, radii, spacing, shadows and layers get a number box with a slider, but the editor has no range input.
- **What changed:** slider wording removed from `vault/60 Website/Themes.md`, `vault/60 Website/Trainer Website.md` and `GamePlan/132b-theme-editor.md`; the text now names the real controls (colour picker plus text, number box with unit dropdown for lengths, number box for numbers/layers, dropdown for weights and font/shadow/image enums).
- **Proof:** `appearance_docs_do_not_claim_sliders` (`scripts/website_settings_v2_test.py:240`). **FIXED**

## Minors

1. **Save quota excluded the whole theme folder.** Fixed: `save` (`scripts/theme_store.py:1086`, `save`) subtracts only the old `theme.json` size and counts the real indented manifest size. Proof: `quota_refuses_duplicate_save_upload_import` (`scripts/website_theme_v2_test.py:779`). **FIXED**
2. **Deleted themes left cached CSS and cache grew forever.** Fixed: `_prune_cache` (`scripts/theme_store.py:1868`, `_prune_cache`) removes unreferenced cache files and runs on save, duplicate, rename, reset, upload, import and delete. Proof: `css_cache_pruned_on_save_and_delete` (`scripts/website_theme_v2_test.py:816`). **FIXED**
3. **CSP lacked `font-src` and allowed `data:` images.** Fixed: `CSP` (`scripts/website_service.py:8017`, `CSP`) is now `img-src 'self'` and `font-src 'self'`; all CSP expectations in the test files were updated. Proof: `strict_csp_on_all_assets` (`scripts/website_theme_test.py`) and `theme_css_same_origin_hash_cache_and_csp` (`scripts/website_theme_v2_test.py`). **FIXED**
4. **Two-theme detection counted `bubba.theme` text.** Fixed: raw substring counts removed from `_unpack_zip` (`scripts/theme_store.py:1537`, `_unpack_zip`), `_read_pack_files_map` (`scripts/theme_store.py:1601`, `_read_pack_files_map`) and `_read_pack_folder`; one top-level `theme.json` is still required. Proof: `two_theme_check_ignores_description_text` (`scripts/website_theme_v2_test.py:797`). **FIXED**
5. **Clearing every override left an empty page entry.** Fixed: `themeCleanPage` (`website/theme-editor.js:419`, `themeCleanPage`) deletes a page entry when both mode objects are empty and no wallpaper is set; called from `themeResetRole` (`website/theme-editor.js:498`, `themeResetRole`) and `themeSetPageWallpaper`. Proof: browser check `undo_keeps_assets_and_cleans_empty_page`. **FIXED**
6. **Per-page wallpaper had no editor control.** Fixed: Page wallpaper dropdown (`website/index.html:1018`) with `renderPageWallpaperOptions` and `themeSetPageWallpaper`; shown only when a page is selected. Proof: browser checks `page_wallpaper_picker_sets_page` and `page_override_stays_on_page`. **FIXED**
7. **Test gaps.** Fixed: new server checks for quota, folder escape, contrast, cache, seed and active mode in `scripts/website_theme_v2_test.py`; editor/boot/doc checks in `scripts/website_settings_v2_test.py`; retained browser QA script `scripts/qa_132c_theme_browser.py` replaces the deleted temporary script. Proof: suites below. **FIXED**
8. **Legacy custom-variable boot path.** Fixed: `theme-boot.js` has no `theme.colors`/`theme.styles` inline variable path, reads the saved mode and clears `bubba-theme-custom`; `app.js applyTheme` no longer reads the old custom cache. Proof: `theme_boot_handles_uploaded_theme` (`scripts/website_settings_v2_test.py:225`) and `saved_choice_is_respected` (`scripts/website_theme_test.py`). **FIXED**

## Suggestions

1. **Dead code:** removed `COLOR_CHOICES = None`, the empty `if ...: pass` in `duplicate`, and the unused `include_errors` parameter in `_load` (`scripts/theme_store.py`). **FIXED**
2. **Bounded cache:** cache pruning by theme reference (`scripts/theme_store.py:1868`, `_prune_cache`). **FIXED**
3. **One upload rule:** uploads persist at once; the role choice needs Save; docs, editor note and server match. **FIXED**

## Left open

Nothing from `Audit-132-themes.md` was left open. The audit file itself stays uncommitted by instruction; the changed vault files from other chats (`Agent Hub.md`, `Coding Workspace.md`) were not touched.

## Tests

New checks: `folder_import_refuses_escape_and_symlinks`, `contrast_covers_topbar_and_selected_rows`, `quota_refuses_duplicate_save_upload_import`, `two_theme_check_ignores_description_text`, `css_cache_pruned_on_save_and_delete`, `startup_seed_preserves_existing_user_theme`, `active_theme_mode_saved_and_in_page_head` in `scripts/website_theme_v2_test.py`; `appearance_editor_page_image_upload_and_undo_safe`, `appearance_docs_do_not_claim_sliders`, `folder_import_escape_refused_and_mode_head` in `scripts/website_settings_v2_test.py`; updated `theme_boot_handles_uploaded_theme`; new `scripts/qa_132c_theme_browser.py`.

| Suite | Result |
| --- | --- |
| `scripts/website_theme_test.py` | 38/38 PASS |
| `scripts/website_theme_v2_test.py` | 43/43 PASS |
| `scripts/website_settings_test.py` | 25/25 PASS |
| `scripts/website_settings_v2_test.py` | 42/42 PASS |
| `scripts/website_commands_test.py` | 51/51 PASS |
| `scripts/website_history_test.py` | 44/44 PASS |
| `scripts/modes_test.py` | 37/37 PASS |
| `scripts/model_sources_test.py` | 62/62 PASS |
| `scripts/stop_tool_cancel_test.py` | 4/4 PASS |
| `scripts/coding_chat_test.py` | 112/112 PASS |
| `scripts/coding_workspace_test.py` | 128/128 PASS |
| `scripts/walkthrough_fixes_test.py` | 18/18 PASS |
| `scripts/website_reasoning_test.py` | 13/13 PASS |
| `scripts/website_limits_test.py` | 14/14 PASS |
| `scripts/website_usage_test.py` | 28/28 PASS |
| `scripts/website_agents_test.py` | 28/28 PASS |
| `scripts/website_concurrency_test.py` | 17/17 PASS |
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
| `scripts/launcher_check.py` | 33/33 PASS |
| `scripts/phase2_vault_check.py` | PASS |
| `scripts/phase9_config_validate_test.py` | PASS |
| `py_compile` (`scripts/theme_store.py`, `scripts/website_service.py`, `scripts/website_theme_v2_test.py`, `scripts/website_settings_v2_test.py`) | PASS |
| `node --check` (`website/app.js`, `website/theme-editor.js`, `website/theme-boot.js`) | PASS |

The four live-service suites (`browser_service_test`, `coding_mission_test`, `website_mcp_test`, `website_skills_test`) were first run without temporary stubs and failed only because ports 8084/8087/8088 were down (21/33, 18/31, 25/27, 20/22); they then passed with temporary fake memory, J-Space and graph stubs (no model, no real data touched), and the stubs were stopped and ports 8084, 8087 and 8088 verified closed. `scripts/phase5_memory_tests.py` and `scripts/finetune_bench_test.py` were not run (no covered file changed; no model load).

## Browser check

Stack started with `python -B scripts/start_bubba.py --no-browser` (no model load), driven by `scripts/qa_132c_theme_browser.py` over headless Brave. Result: 17/17 checks PASS in `logs/pass132c-browser-qa.json`, zero page script errors. What it did: opened Settings > Appearance, duplicated Light into `light-copy`, edited a role, uploaded a WOFF2 font and a PNG image, tried a bad SVG and saw `SVG images are not allowed. Use PNG, JPEG or WebP.` with no asset added, selected the Chat page, uploaded an image on that page and confirmed the all-pages logo role stayed on the first image, picked the second image as Chat page wallpaper, set a Chat colour override and confirmed it stayed on that page, undid twice (override removed, empty page entry removed, uploaded assets kept), redid, reverted (draft equals saved, assets kept), saved in light mode, edited and saved in dark mode, cleared localStorage and reloaded to see the saved dark mode and `data-theme-choice="theme:light-copy"`, and checked phone width 390 with no sideways scroll.

Screenshots viewed: `logs/qa/pass132c-1920x1080-page-upload.png` (Chat page selected, Page wallpaper picker, page note, preview), `logs/qa/pass132c-1920x1080-dark-saved.png` (saved theme in dark mode with top bar active), `logs/qa/pass132c-390x844-phone.png` (Appearance card at 390 wide, one column, stacked controls). No fault was seen on the screens in the final pass.

After the check: stack stopped with `python -B scripts/stop_bubba.py` (exit 0, log `logs/pass132c-stop.txt`); ports 8080 and 8084 to 8090 verified closed; `website/data/themes` restored to the six built-in theme folders with no `active.json` and an empty `cache` folder.
