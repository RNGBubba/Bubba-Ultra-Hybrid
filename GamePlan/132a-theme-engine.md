# Pass 132a: theme engine v2 (data, storage, server CSS, validation, contrast)

Date: 2026-12-28. Base HEAD: `9794fa2d3213b1a0bf452616270abd0c9e45fc33` (pass 131b).
Backup: `python -B scripts/backup.py --label "pass 132a theme engine pre-edit"` -> PASS, slot1/2026-12-28, 522 files, 23,639,529 bytes (backups total 247,513,523 bytes, under 400 GB, no other drive).
Scope: pass 132a engine only. The editor screen, uploads, live preview and screenshots are pass 132b.

Built-in count note: the repo at HEAD had three built-in theme ids (`system`, `light`, `dark`), each with a light and dark set (six built-in mode sets). This pass stores six built-in theme ids in schema v2: the original three plus `sepia`, `midnight` and `contrast` (all stored as `theme.json`). The original three emit exactly the old `website/styles.css` values for every mapped variable in both modes, so a user who touches nothing sees the same look as before; the new three are extra choices and do not change the default (`system`).

## 1. Schema version 2 and roles

| Item | File and line | Proof |
| --- | --- | --- |
| Schema version 2, 80 named roles with plain label, group, type, options and CSS variable; groups and page allowlist exposed for the editor. | `scripts/theme_store.py:71` (`ROLE_DEFS`), `scripts/theme_store.py:203` (`schema_public`) | `schema_version_2_and_80_roles`, `every_role_has_plain_label_and_group`, `research_roles_present` |
| Six built-ins converted and stored as `website/data/themes/<id>/theme.json` (no `themes.json`, no second format); seeding is atomic and owner-only. | `scripts/theme_store.py:28` (`BUILTIN_IDS`), `scripts/theme_store.py:805` (`builtin_theme`), `scripts/theme_store.py:966` (`_seed_builtins`) | `six_builtins_present`, `schema_round_trip_all_six_builtins`; real `website/data/themes` now holds `cache/ contrast/ dark/ light/ midnight/ sepia/ system/` and the old `themes.json` was removed |
| Built-in values equal the existing `website/styles.css` variables in both modes. | `scripts/theme_store.py:672` (`LIGHT`), `scripts/theme_store.py:694` (`DARK`), `scripts/theme_store.py:849` (`build_css`) | `builtin_render_same_values_both_modes` (zero mismatches on 37 mapped variables); unmodified `scripts/website_theme_test.py` 38/38 PASS |

## 2. Storage, packs and routes

| Item | File and line | Proof |
| --- | --- | --- |
| One folder per theme with `theme.json` and `assets/`; safe lowercase ids only; owner-only files and folders; atomic temp-then-rename writes; total themes-folder quota 96 MB. | `scripts/theme_store.py:923` (`ThemeStore`), `scripts/theme_store.py:950` (`_atomic_write`), `scripts/theme_store.py:940` (`theme_dir`), `scripts/theme_store.py:1993` (`_quota_used`) | `list_route_lists_builtins_and_schema`, `schema_round_trip_all_six_builtins`, `hostile_inputs_typed_4xx` |
| Hard delete removes the theme folder including assets; built-ins cannot be deleted or overwritten. | `scripts/theme_store.py:1251` (`delete`), `scripts/theme_store.py:1086` (`save`) | `delete_removes_assets_and_folder`, `builtin_cannot_be_deleted`, `builtin_cannot_be_overwritten` |
| Import from zip (base64) or folder with the same validation both ways and on export; zip refuses two themes, path climb, symlinks, encrypted entries, duplicate names, unknown files, SVG, oversized files; font must be WOFF2 (`wOF2`, 2 MB), image PNG/JPEG/WebP (5 MB, no animated WebP). | `scripts/theme_store.py:1402` (`export_pack`), `scripts/theme_store.py:1447` (`import_pack`), `scripts/theme_store.py:1541` (`_unpack_zip`), `scripts/theme_store.py:1766` (`_read_pack_folder`), `scripts/theme_store.py:622` (`validate_pack_assets`) | `hostile_inputs_typed_4xx` (11 hostile cases), `export_then_import_zip_identical`, `import_from_folder_validates_same` |
| Routes under the existing website service: list, read, save, duplicate, delete, set active, import, export, validate-only, reset-role, plus the pass 111 `rename` and `preview` aliases (new schema only) so old callers get a typed answer. All return typed 4xx for bad input, never 500. | `scripts/website_service.py:7932` (`validate`), `scripts/website_service.py:7936` (`save`), `scripts/website_service.py:7941` (`duplicate`), `scripts/website_service.py:7946` (`rename`), `scripts/website_service.py:7951` (`delete`), `scripts/website_service.py:7956` (`active`), `scripts/website_service.py:7961` (`import`), `scripts/website_service.py:7966` (`export`), `scripts/website_service.py:7977` (`reset-role`), `scripts/website_service.py:7458` (`read`), `scripts/website_service.py:7474` (`theme-css`), `scripts/website_service.py:7484` (`theme-assets`) | `bad_routes_typed_4xx_never_500`, `bad_asset_route_is_4xx`, `save_missing_asset_is_typed_4xx` |

## 3. CSS builder and active theme

| Item | File and line | Proof |
| --- | --- | --- |
| Roles map to CSS variables plus fixed rules: `color-scheme` on root, dark block, `@font-face` WOFF2 same-origin with `font-display: swap`, server-built asset URLs with solid background colour under image layers and `background-attachment: scroll`, focus ring colour. No theme text is concatenated into CSS. | `scripts/theme_store.py:817` (`_resolve_value`), `scripts/theme_store.py:849` (`build_css`) | `css_builder_emits_light_dark_and_root_scheme`, `theme_css_same_origin_hash_cache_and_csp`, `theme_asset_served_with_fixed_type` |
| One CSS file per theme cached by SHA-256 content hash and served same-origin as `text/css` with `nosniff` and the unchanged strict CSP; assets served with fixed types. | `scripts/theme_store.py:1900` (`_css_for_theme`), `scripts/theme_store.py:1914` (`css_for`), `scripts/theme_store.py:1976` (`asset_file`), `scripts/website_service.py:8356` (`read_css_cache`) | `theme_css_same_origin_hash_cache_and_csp`, `strict_csp_on_all_assets` (pass 101 test) |
| Active theme stored in `website/data/themes/active.json`; every page response gets a content-hash stylesheet link in `<head>` after `styles.css` and before body paint. | `scripts/theme_store.py:1324` (`set_active`), `scripts/theme_store.py:2016` (`head_link`), `scripts/website_service.py:8134` (`_send_index`), `scripts/website_service.py:8611` (`target.name`) | `active_theme_linked_in_head_every_page`, `theme_applies_before_paint` (`website_settings_v2_test.py`) |
| Per-page overrides by page name with all-pages fallback: base `:root` is the fallback, then `:root[data-page="<name>"]` and dark page block; `data-page` set from the tab hash in boot and app. | `scripts/theme_store.py:861` (`data-page` block in `build_css`), `website/theme-boot.js:76` (`data-page`), `website/app.js:121` (`themePageName`), `website/app.js:130` (`applyThemePage`), `website/app.js:190` (`hashchange`) | `per_page_override_and_fallback_in_css`, `read_page_returns_override_with_base_fallback`, `unknown_page_and_role_rejected` |

## 4. Validation and contrast

| Item | File and line | Proof |
| --- | --- | --- |
| Strict JSON (duplicate keys, depth cap, 256 KB manifest cap), unknown keys and roles refused, bad colours/lengths/enums refused, forbidden text refused, missing roles refused; hostile input gets typed errors with code, role, mode and plain words. | `scripts/theme_store.py:290` (`_strict_loads`), `scripts/theme_store.py:332` (`_validate_value`), `scripts/theme_store.py:472` (`validate_theme`) | `hostile_inputs_typed_4xx`, `unknown_page_and_role_rejected`, `theme_bad_files_rejected_with_reason` |
| Contrast checked in both modes on save and validate-only: 4.5:1 text, 3:1 interface parts; failure names the pair in plain words with both colours, ratio and needed ratio; state colours warn only and save succeeds. | `scripts/theme_store.py:440` (`check_contrast`), `scripts/theme_store.py:168` (`TEXT_PAIRS`), `scripts/theme_store.py:193` (`CHART_PAIRS`), `scripts/theme_store.py:194` (`STATE_PAIRS`) | `contrast_failure_names_pair_and_blocks` (message has `Main text`, `Page background`, both hex colours, `needs 4.5:1`), `state_contrast_warns_only` |
| Reset one role from the built-in named in `basedOn`; duplicate a built-in into a user theme. | `scripts/theme_store.py:1350` (`reset_role`), `scripts/theme_store.py:1182` (`duplicate`) | `reset_one_role_from_builtin`, `duplicate_builtin_creates_user_theme` |
| Corrupt `theme.json` does not crash the server: list reports it in `broken`, read returns typed 400, active page falls back to `system`. | `scripts/theme_store.py:987` (`_load`), `scripts/theme_store.py:1036` (`list_themes`), `scripts/theme_store.py:1005` (`get_active`), `scripts/theme_store.py:1914` (`css_for`) | `corrupt_theme_json_does_not_crash_server` |

## 5. Built-in look unchanged and old tests

- The pass 101 theme test `scripts/website_theme_test.py` is unmodified and passes 38/38; its strict CSP, boot script before stylesheet, contrast minimums (4.84 light / 5.03 dark) and three-choice selector checks still hold.
- `scripts/website_settings_v2_test.py` theme checks were updated to the new schema v2 format and routes (the old `colors`/`styles` file format is gone by design; no second format is kept); the suite still has 35/35 checks and passes.
- `scripts/walkthrough_fixes_test.py` 18/18 stays green because theme error responses now also include a top-level `error` plain sentence and the `rename` route remains for old callers.
- The real `website/data/themes/themes.json` was converted to per-theme schema v2 folders; no other real data changed.

## 6. Tests and counts

New `scripts/website_theme_v2_test.py`: **29/29 PASS** (logs `logs/pass132a-website-theme-v2-test.txt`, `.json`). It checks: schema v2 with 80 roles and labels/groups; schema round trip for all six built-ins; built-in CSS values equal `styles.css`; hostile inputs (unknown keys, script in name and role, path climb, SVG, oversized asset, zip with two themes, zip that climbs, zip SVG, zip oversized file, bad base64); contrast failure naming the pair; state warning only; per-page override and fallback; active theme in head of `/` and `/index.html`; hashed CSS same-origin with CSP; asset route; duplicate built-in; reset one role; export/import zip identical; folder import; delete removes assets; built-ins protected; bad routes typed 4xx; corrupt `theme.json` no crash; CSS builder rules.

Suites that passed in pass 131b, re-run this pass (no model load; five tool-service suites run with lightweight fake memory/J-Space/graph stubs on 8084/8087/8088 only, no real service touched):

| Suite | Result |
| --- | --- |
| `scripts/website_theme_v2_test.py` (new) | 29/29 PASS |
| `scripts/website_theme_test.py` | 38/38 PASS |
| `scripts/website_settings_v2_test.py` | 35/35 PASS |
| `scripts/website_settings_test.py` | 25/25 PASS |
| `scripts/modes_test.py` | 26/26 PASS |
| `scripts/model_sources_test.py` | 50/50 PASS |
| `scripts/website_commands_test.py` | 51/51 PASS |
| `scripts/website_history_test.py` | 44/44 PASS |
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
| `scripts/finetune_bench_test.py` | 437/437 PASS (about 18 min; fake tools, no real training) |
| `scripts/phase2_vault_check.py` | PASS (`readme_shape` 76 lines, 6 sections; 0 unresolved wikilinks; 0 missing log refs; 0 report line ref misses) |
| `scripts/phase9_config_validate_test.py` | PASS |
| `scripts/phase9_service_guard_test.py` | PASS |
| `scripts/launcher_check.py` | PASS (27/27) |
| `scripts/no_hardcoded_pc_test.py` | 4/4 PASS |
| `py_compile` affected scripts, `node --check website/app.js website/theme-boot.js` | PASS |

Not run: no model load, no GPU work, no real model call, no internet call, no browser screenshots this pass.

## 7. Files changed

- New: `scripts/website_theme_v2_test.py`, `GamePlan/132a-theme-engine.md`.
- Replaced: `scripts/theme_store.py` (schema v2 engine, storage, packs, contrast, CSS builder).
- Edited: `scripts/website_service.py` (theme routes, head stylesheet link, asset routes, docs list), `scripts/website_settings_v2_test.py` (theme checks moved to v2), `website/theme-boot.js` and `website/app.js` (`data-page` for page overrides, active theme call), `vault/60 Website/Themes.md`, `vault/60 Website/Settings.md`, `vault/60 Website/Trainer Website.md`, `README.md`, `GamePlan/README.md`.
- Data: `website/data/themes/` converted to six built-in `theme.json` folders plus `cache/`; old `themes.json` removed.

## 8. What is left for pass 132b

- The editor screen: live preview, searchable role list built from `GET /api/themes` schema, colour picker and swatches, per-role reset button, contrast feedback beside each colour, undo/redo, save summary.
- Browser file uploads for zip/folder packs and font/image assets (the engine and routes already validate them).
- Live preview while editing (using the validate-only route and hashed CSS or safe CSS variables), and screenshots of the editor in light and dark.
