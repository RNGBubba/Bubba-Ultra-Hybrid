# Pass 134c loop cleanup

Date: 2026-12-28. Start HEAD: `e48b14e` (main, not pushed).
Backup before work: `python -B scripts/backup.py --label "pre-134c"` — PASS, 536 files / 24,516,504 bytes, backups total 248,391,545 bytes (cap 429,496,729,600), slot `backups/slot1/2026-12-28`.
Scope: close the 2 minors, 2 suggestions and the audit-note allowlist cleanup left by `GamePlan/Audit-LOOP2-recheck3.md` (read only; no `GamePlan/Audit-*.md` was edited except the two allowed wording lines in `Audit-freedive-code.md`; the untracked `Audit-LOOP2-*.md` reports were left alone). No new feature. Commit local only, not pushed.

## Item 1 — minor: external names in one module (`_neutral.py`): FIXED

**What was wrong.** `134b-recheck-fixes.md` said all external names live in `tools/freedive/src/freedive/_neutral.py`, but the vendored `mcp/cli/planb.py` still built the desktop app and config file names itself, and the desktop config file name was not in `_neutral.py`. Two negative tests also built banned words from their own split string pieces (`scripts/website_mcp_test.py:420`, `scripts/website_settings_v2_test.py:59-61`).

**What changed.**
- `_neutral.py` now exports `PLAN_B_APP_DIR` and `PLAN_B_DESKTOP_CONFIG` (joined at run time from the same pieces as the other names).
- Vendored `mcp/cli/planb.py` reads both names from `_neutral.py` through a small `_neutral()` helper: normal `freedive._neutral` import first, then a file-load fallback relative to the vendor tree, so the vendored CLI still works without the package on `sys.path`. Its `RECORD` hash and size were updated.
- `website_mcp_test.py:420` now checks `banned_names_scan_test.BRAND_WORDS` for the page and app script. `website_settings_v2_test.py` now builds its banned list from the same shared `BRAND_WORDS` list.
- `134b-recheck-fixes.md` Blocker 2 wording corrected with an inline pass-134c note; the allowlist note there now points here.

**Test that proves it.** `py_compile` passes for `_neutral.py` and `planb.py`. The vendored `planb._neutral()` fallback was checked by loading the file with the vendor `mcp` package on the path and no FreeDive source folder on the path: it returns the same pair from `_neutral.py`. `website_mcp_test.py` 27/27 and `website_settings_v2_test.py` 44/44 PASS.

## Item 2 — minor: old FreeDive names still work (compatibility read): FIXED

**What was wrong.** Pass 134b renamed FreeDive provider ids, key env names, credential targets and vendor names to neutral words. An existing saved key in Credential Manager, an old environment variable name, an old config value or an old saved settings provider id no longer matched.

**What changed.** Old names are built at run time from short pieces; no old product word is a plain literal in tracked text.
- `tools/freedive/freedive/app/freedive_core.py`: old provider ids (`_OLD_PROVIDER_IDS`), old live provider spec and old voice engine name map to the new names in `load_settings`; `key_env_fallbacks()` lists the new key env name first and the old name second; old effort env names are cleared in `brain_env` so they never leak in.
- `tools/freedive/freedive/app/app_brain.py`: `read_keys()` reads the new credential target first, then the old target, and stores the key under the new env name.
- `tools/freedive/freedive/app/freedive_app.pyw`: clearing a key removes both the new and old credential targets.
- `tools/freedive/src/freedive/_neutral.py`: `OLD_VENDOR_ALIASES`, `OLD_KEY_ENVS`, `normalize_vendor()` and `normalize_spec()`.
- `tools/freedive/src/freedive/config.py`: `DEFAULT_KEY_ENVS` lists the new env name first, then the old names as fallback; `api_key`, `api_key_source`, `base_url_unchecked`, `set_key_env`, `keys`/`base_urls` tables and `split_spec` map old vendor names to the new ones; `provider`, `decider`, `stt`, `live_provider` and `grounder` specs are normalized on load.
- `tools/freedive/src/freedive/providers/__init__.py`: old vendor aliases resolve to the same provider modules.
- Vault note `vault/60 Website/FreeDive Computer Use.md` now says old names keep working through this fallback.

**Test that proves it.** New `test_old_names_still_resolve` in `tools/freedive/freedive/tests/test_core.py` checks: (1) an old saved provider id, old live provider name and old voice engine name load as the new names; (2) an old key env var resolves through the new vendor name and the new name wins when both are set; (3) an old saved TOML provider/decider/base_urls value loads as the new names. `pytest` is not installed on this PC and the upstream test file imports it, so the new test (plus the existing settings and brain-env tests) was run through a tiny `pytest.raises` shim: PASS (`OLD_NAME_TESTS_PASS`). The full `scripts/freedive_test.py` suite still passes 14/14.

## Item 3 — suggestion: full-line allowlist hash: FIXED

**What was wrong.** The scanner allowlist matched only path, line number and one invariant word, so an edit that kept that word and added a banned word would still pass.

**What changed.** `scripts/banned_names_scan_test.py` `ALLOWED_LINES` now stores the SHA-256 hash of the whole trimmed line plus the reason. A line passes only when its full trimmed text hashes to the stored value. Docstring and comments updated.

**Test that proves it.** With the tracked tree clean, `THIRD-PARTY-NOTICES.md:51` was edited temporarily (same line number, same product word kept, extra text added): the scan failed with 1 hit and `checks: 0/1`. The file was restored with `git checkout -- THIRD-PARTY-NOTICES.md` and the scan passed again. A tracked probe file holding a run-time-built banned word also failed the scan; probe removed. Proof details are in the final checklist below.

## Item 4 — suggestion: inline correction pointer in `134-loop2-fixes.md`: FIXED

**What was wrong.** `GamePlan/134-loop2-fixes.md:33` still said "Covered by the folder-import checks" with no inline correction.

**What changed.** Line 33 now has an inline **Correction (pass 134b)** note: the pass-134 test used a one-mention files map; pass 134b adds a real folder import with two `bubba.theme` mentions (44/44 in `134b-recheck-fixes.md`).

## Item 5 — allowlist cleanup: audit-note lines reworded: FIXED

**What was wrong.** `GamePlan/Audit-freedive-code.md:78` and `:171` named the old provider module path, so those two lines sat on the scanner allowlist.

**What changed.** Only those two lines were reworded to say "the old provider module path (`providers/`)" without the product word; meaning is kept. Both entries were removed from `ALLOWED_LINES`, so only the 3 licence-notice lines remain.

**New allowlist (3 lines in 2 files, each kept because a real licence notice must name the copyright party):**
- `THIRD-PARTY-NOTICES.md:51` — `mcp` wheel licence row; SHA-256 `f2bfb4a4da4585fcb3f3db80379b5f349c653061beb97fa74a7ffd393bb63075`.
- `THIRD-PARTY-NOTICES.md:252` — `mcp` version licence line; SHA-256 `d8b423a91a4777657119dee922a1703abd6e9c3554e9d27441a865b19f934c43`.
- `tools/freedive/vendor/venv/Lib/site-packages/mcp-1.30.0.dist-info/licenses/LICENSE:3` — shipped `mcp` MIT copyright line; SHA-256 `0d242cb4fdafcf610e2545ebac1d2d96eb6841f5ac697207040b413773401c3f`.

## Item 6 — report and vault: DONE

- This report is added to `GamePlan/README.md` (README stays 80 lines, inside 70 to 80).
- Vault updated: `vault/Start Here.md` current-state entry and `vault/60 Website/FreeDive Computer Use.md` (plain words, WikiLinks).
- Untracked `Audit-LOOP2-*.md` reports were left untracked and uncommitted.

## Checks run

- Backup: PASS (numbers above).
- `scripts/banned_names_scan_test.py`: PASS; tracked files 2832 / scanned text files 2575 / path names 2832; 3 allowlisted exact lines in 2 files; self-test PASS; checks 1/1. Edited-allowlist proof FAIL 1 hit / 0/1; probe proof FAIL / 0/1; both reverted.
- Suites: `freedive_test.py` 14/14; `freedive_runtime_test.py` 8/8; `website_mcp_test.py` 27/27; `website_skills_test.py` 22/22; `website_settings_v2_test.py` 44/44; `website_theme_v2_test.py` 44/44; `stop_tool_cancel_test.py` 6/6; `launcher_check.py` 35/35; `do_not_touch_test.py` 327/327; `notices_test.py` 16/16; `public_suites_test.py` 10/10 (includes banned-name scan); `phase2_vault_check.py` PASS (doc truth checks included); `py_compile` PASS; `node --check website/app.js website/theme-boot.js website/theme-editor.js` PASS.
- Live-service suites (`website_mcp_test.py`, `website_skills_test.py`) were run one at a time with temporary stubs on ports 8084, 8087 and 8088; stubs were stopped and ports 8080 and 8084-8090 were verified closed (`OPEN_PORTS=[]`) after each.
- `test_old_names_still_resolve` PASS through a small `pytest.raises` shim (pytest is not installed here).
- No browser run: no website HTML, CSS or JS was changed.
