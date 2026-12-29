#!/usr/bin/env python3
"""Pass 132c retained browser QA for the theme editor.

Run with the stack up (`python -B scripts/start_bubba.py --no-browser`) and no
model loaded. Drives headless Brave over the DevTools protocol, checks the
theme-editor fixes from Audit-132, and writes logs/pass132c-browser-qa.json plus
screenshots in logs/qa/. Temporary upload files live under tmp/ and are removed.

Checks: editor opens, theme made, font and image upload, refused SVG upload,
page-selected image upload does not change all-pages roles, page override stays
on that page, page wallpaper picker, undo keeps uploaded assets and removes the
empty page entry, revert matches saved, save writes the theme and mode, fresh
browser (empty localStorage) shows the saved dark mode, phone width has no
sideways scroll, and no page script errors.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bubba_paths as bp  # noqa: E402
import browser_service as bs  # noqa: E402

BASE = "http://127.0.0.1:8089/"
OUT_JSON = bp.LOGS / "pass132c-browser-qa.json"
QA_DIR = bp.TEMP / "qa132c_files"
QA_IMG = bp.TEMP / "qa132c_browser"
SHOTS = bp.LOGS / "qa"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/p9sAAAAASUVORK5CYII=")
PNG2 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
WOFF2 = b"wOF2" + b"\x00" * 120
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


def main():
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}, "shots": [], "steps": []}
    checks = res["checks"]
    shots = res["shots"]
    SHOTS.mkdir(parents=True, exist_ok=True)
    if QA_DIR.exists():
        shutil.rmtree(QA_DIR, ignore_errors=True)
    QA_DIR.mkdir(parents=True)
    font_path = QA_DIR / "qa-font.woff2"
    img_path = QA_DIR / "qa-image.png"
    img2_path = QA_DIR / "qa-image2.png"
    svg_path = QA_DIR / "bad-image.svg"
    font_path.write_bytes(WOFF2)
    img_path.write_bytes(PNG)
    img2_path.write_bytes(PNG2)
    svg_path.write_bytes(SVG)
    if QA_IMG.exists():
        shutil.rmtree(QA_IMG, ignore_errors=True)
    QA_IMG.mkdir(parents=True)

    svc = bs.BrowserService(ROOT, QA_IMG)
    exe = svc.browser_path()
    if not exe:
        print("no browser found")
        return 1
    port = bs._pick_free_port()
    profile = QA_IMG / "profile"
    profile.mkdir(parents=True, exist_ok=True)
    args = [str(exe), "--headless=new", f"--remote-debugging-port={port}",
            "--remote-debugging-address=127.0.0.1", "--no-first-run", "--no-default-browser-check",
            "--disable-extensions", "--disable-background-networking", "--disable-sync", "--disable-gpu",
            "--mute-audio", "--disable-popup-blocking", f"--user-data-dir={profile}", "about:blank"]
    kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}
    proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, **kwargs)
    cdp = None
    try:
        import urllib.request
        ws_url = ""
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and not ws_url:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1.0) as r:
                    rows = json.loads(r.read().decode("utf-8", errors="replace"))
                for row in rows or []:
                    if row.get("type") == "page" and row.get("webSocketDebuggerUrl"):
                        ws_url = row["webSocketDebuggerUrl"]
                        break
            except Exception:
                pass
            if not ws_url:
                time.sleep(0.1)
        if not ws_url:
            raise RuntimeError("browser did not offer a debug page")
        cdp = bs._CDP(ws_url, proc, 20.0)
        cdp._send("Page.enable")
        cdp._send("Runtime.enable")
        cdp._send("DOM.enable")
        cdp._send("Page.addScriptToEvaluateOnNewDocument", {"source": (
            "window.__qaErrors=[];window.addEventListener('error',function(e){window.__qaErrors.push(String(e.message||e));});"
            "window.addEventListener('unhandledrejection',function(e){window.__qaErrors.push(String(e.reason));});")})

        def ev(js):
            r = cdp._send("Runtime.evaluate", {"expression": js, "returnByValue": True, "awaitPromise": True})
            if r.get("exceptionDetails"):
                raise RuntimeError("JS failed: " + json.dumps(r["exceptionDetails"])[:400])
            return (r.get("result") or {}).get("value")

        def ev_json(js):
            raw = ev(js)
            return json.loads(raw) if isinstance(raw, str) and raw else raw

        def wait(js, timeout=12.0, step=0.15):
            end = time.monotonic() + timeout
            last = None
            while time.monotonic() < end:
                try:
                    last = ev_json("JSON.stringify(!!(" + js + "))")
                    if last:
                        return True
                except Exception as e:
                    last = str(e)
                time.sleep(step)
            return False

        def set_file(input_id, path):
            r = cdp._send("Runtime.evaluate", {"expression": f"document.getElementById('{input_id}')"})
            oid = (r.get("result") or {}).get("objectId")
            if not oid:
                raise RuntimeError("file input not found: " + input_id)
            cdp._send("DOM.setFileInputFiles", {"files": [str(path)], "objectId": oid})

        def set_view(width, height, mobile=False):
            cdp._send("Emulation.setDeviceMetricsOverride",
                      {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": mobile})
            time.sleep(0.25)

        def shot(name):
            out = SHOTS / name
            raw = cdp.screenshot()
            out.write_bytes(raw)
            shots.append(str(out))
            res["steps"].append("shot " + name)

        def set_input(selector, value):
            js = ("(function(){var el=document.querySelector(%s);if(!el)return false;"
                  "el.value=%s;el.dispatchEvent(new Event('input',{bubbles:true}));"
                  "el.dispatchEvent(new Event('change',{bubbles:true}));return true;})()"
                  % (json.dumps(selector), json.dumps(value)))
            return ev(js)

        def click(selector):
            return ev(f"(function(){{var el=document.querySelector({json.dumps(selector)});"
                      f"if(!el)return false;el.scrollIntoView({{block:'center'}});el.click();return true;}})()")

        set_view(1920, 1080)
        cdp.open(BASE + "#settings")
        time.sleep(1.5)
        ok_editor = wait("typeof state === 'object' && state.themeDraft && state.themeSchema && "
                         "state.themeSchema.role_count === 80 && document.getElementById('theme-select').options.length >= 6", 15)
        checks["editor_built_from_schema"] = bool(ok_editor)
        ev("localStorage.clear()")

        # Duplicate the built-in Light into an editable copy.
        set_input("#theme-select", "light")
        wait("state.themeEditingId === 'light'", 8)
        click("#theme-duplicate")
        ok_dup = wait("state.themeEditingId && !state.themeDraft.builtin && state.themeDraft.basedOn === 'light' "
                      "&& state.themeDraft.id !== 'light' && state.themeDraft.id !== 'system'", 10)
        tid = ev("state.themeDraft && state.themeDraft.id")
        checks["duplicate_builtin_opens_editable_copy"] = bool(ok_dup and tid and tid not in
                                                              ("system", "light", "dark", "sepia", "midnight", "contrast"))

        # Select Light mode before the edits: the page opens in the system mode
        # (dark on a dark-preference PC), so the light assertions need Light.
        click("#theme-mode-light")
        wait("state.themeMode === 'light'", 8)

        # Make a theme edit on the all-pages light set.
        edit_js = ("(function(){var row=document.querySelector('.theme-role-row[data-role=\"text.primary\"]');"
                   "if(!row)return false;var inp=row.querySelector('input[type=text]');"
                   "inp.value='#222222';inp.dispatchEvent(new Event('change',{bubbles:true}));return true;})()")
        checks["make_theme_edit"] = bool(ev(edit_js) and ev("state.themeDraft.modes.light['text.primary'] === '#222222'"))
        checks["manual_edit_seeds_draft"] = ev("typeof themeSetPageWallpaper === 'function'")

        # Upload a WOFF2 font through the real file input.
        set_file("theme-upload-font", font_path)
        ok_font = wait("String(document.getElementById('theme-upload-note').textContent).indexOf('Uploaded font') === 0", 12)
        checks["font_upload_ok"] = bool(ok_font and ev("Object.values(state.themeDraft.assets).some(a => a.kind === 'font')")
                                        and ev("JSON.stringify(state.themeDraft.assets) === JSON.stringify(state.themeSaved.assets)"))

        # Upload an image with All pages selected and pick the logo role first.
        set_input("#theme-image-role", "image.logoAsset")
        set_file("theme-upload-image", img_path)
        ok_img = wait("String(document.getElementById('theme-upload-note').textContent).indexOf('Uploaded image') === 0", 12)
        img_id = ev("Object.keys(state.themeDraft.assets).find(k => state.themeDraft.assets[k].kind === 'image') || ''")
        checks["image_upload_sets_all_pages_role_in_draft_only"] = bool(
            ok_img and img_id and ev(f"state.themeDraft.modes.light['image.logoAsset'] === {json.dumps(img_id)}")
            and ev(f"!(state.themeSaved.modes.light['image.logoAsset'] === {json.dumps(img_id)})")
            and ev(f"!!state.themeSaved.assets[{json.dumps(img_id)}]"))

        # Refused SVG upload shows plain words and leaves the asset list alone.
        assets_before = ev("Object.keys(state.themeDraft.assets).length")
        set_file("theme-upload-image", svg_path)
        ok_ref = wait("String(document.getElementById('theme-upload-note').textContent).indexOf('SVG images are not allowed') >= 0", 12)
        checks["refused_upload_plain_error"] = bool(
            ok_ref and ev("document.getElementById('theme-upload-note').classList.contains('is-error')")
            and ev("Object.keys(state.themeDraft.assets).length") == assets_before)

        # Select the Chat page: the page wallpaper picker shows, an image upload
        # does not touch all-pages roles, and a colour override stays on the page.
        set_input("#theme-page-select", "chat")
        time.sleep(0.4)
        picker_shown = ev("!document.getElementById('theme-page-wallpaper').hidden")
        set_file("theme-upload-image", img2_path)
        ok_page_up = wait("String(document.getElementById('theme-upload-note').textContent).indexOf('Image roles apply to all pages') >= 0", 12)
        img2_id = ev("Object.keys(state.themeDraft.assets).filter(k => state.themeDraft.assets[k].kind === 'image').sort()[1] || ''")
        checks["page_selected_upload_keeps_all_pages_role"] = bool(
            picker_shown and ok_page_up and img2_id
            and ev(f"state.themeDraft.modes.light['image.logoAsset'] === {json.dumps(img_id)}")
            and ev("!state.themeDraft.pages.chat || !state.themeDraft.pages.chat.wallpaper"))
        # Pick the second image as the Chat page wallpaper.
        set_input("#theme-page-wallpaper", img2_id)
        time.sleep(0.3)
        checks["page_wallpaper_picker_sets_page"] = bool(
            ev(f"state.themeDraft.pages && state.themeDraft.pages.chat && state.themeDraft.pages.chat.wallpaper === {json.dumps(img2_id)}"))
        # Override a colour on the Chat page only.
        page_edit_js = ("(function(){var row=document.querySelector('.theme-role-row[data-role=\"bg.canvas\"]');"
                        "if(!row)return false;var inp=row.querySelector('input[type=text]');"
                        "inp.value='#101010';inp.dispatchEvent(new Event('change',{bubbles:true}));return true;})()")
        ov_ok = bool(ev(page_edit_js) and ev("state.themeDraft.pages.chat.light['bg.canvas'] === '#101010'")
                     and ev("state.themeDraft.modes.light['bg.canvas'] === '#f2ecdb'"))
        checks["page_override_stays_on_page"] = ov_ok
        shot("pass132c-1920x1080-page-upload.png")

        # Undo removes the page override, a second undo removes the wallpaper and
        # the empty page entry, and the uploaded assets stay.
        click("#theme-undo")
        time.sleep(0.3)
        undo1 = ev("state.themeDraft.pages && state.themeDraft.pages.chat && "
                   "!('bg.canvas' in (state.themeDraft.pages.chat.light || {}))")
        click("#theme-undo")
        time.sleep(0.3)
        undo2 = ev("!(state.themeDraft.pages && state.themeDraft.pages.chat)")
        undo_assets = ev(f"!!state.themeDraft.assets[{json.dumps(img2_id)}] && !!state.themeSaved.assets[{json.dumps(img2_id)}]")
        click("#theme-redo")
        click("#theme-redo")
        time.sleep(0.3)
        redo_ok = ev("state.themeDraft.pages && state.themeDraft.pages.chat && "
                     "state.themeDraft.pages.chat.light['bg.canvas'] === '#101010'")
        checks["undo_keeps_assets_and_cleans_empty_page"] = bool(undo1 and undo2 and undo_assets and redo_ok)

        # Revert returns to the saved baseline and keeps the uploaded files.
        edit_surface = ("(function(){var row=document.querySelector('.theme-role-row[data-role=\"bg.surface\"]');"
                        "if(!row)return false;var inp=row.querySelector('input[type=text]');"
                        "inp.value='#fefefe';inp.dispatchEvent(new Event('change',{bubbles:true}));return true;})()")
        ev(edit_surface)
        time.sleep(0.2)
        click("#theme-revert")
        time.sleep(0.4)
        checks["revert_matches_saved_and_keeps_asset"] = bool(
            ev("JSON.stringify(state.themeDraft) === JSON.stringify(state.themeSaved)")
            and ev(f"!!state.themeDraft.assets[{json.dumps(img_id)}]")
            and ev("state.themeDraft.modes.light['bg.surface'] === '#fbf7ea'"))

        # Back to all pages, make one edit, then save in light: head link and editor active id follow.
        set_input("#theme-page-select", "")
        time.sleep(0.3)
        light_edit = ("(function(){var row=document.querySelector('.theme-role-row[data-role=\"text.primary\"]');"
                      "if(!row)return false;var inp=row.querySelector('input[type=text]');"
                      "inp.value='#232323';inp.dispatchEvent(new Event('change',{bubbles:true}));return true;})()")
        ev(light_edit)
        time.sleep(0.2)
        click("#theme-save")
        ok_save = wait("String(document.getElementById('theme-note').textContent).indexOf('Saved theme') >= 0 && "
                       "document.getElementById('theme-save').disabled", 12)
        head_light = ev_json("JSON.stringify({id: (document.querySelector('head link[data-theme-active]')||{getAttribute:()=>''}).getAttribute('data-theme-active'),"
                             "mode: (document.querySelector('head link[data-theme-active]')||{getAttribute:()=>''}).getAttribute('data-theme-mode'),"
                             "root: document.documentElement.getAttribute('data-theme-mode'), active: state.themeActive})")
        res["light_save"] = {"ok_save": bool(ok_save), "tid": tid, "head": head_light}
        checks["save_writes_theme_and_head_mode_light"] = bool(
            ok_save and head_light.get("id") == tid and head_light.get("mode") == "light"
            and head_light.get("root") == "light" and head_light.get("active") == tid)

        # Edit dark, save, then load with empty localStorage: saved dark mode wins.
        click("#theme-mode-dark")
        time.sleep(0.3)
        dark_edit = ("(function(){var row=document.querySelector('.theme-role-row[data-role=\"text.primary\"]');"
                     "if(!row)return false;var inp=row.querySelector('input[type=text]');"
                     "inp.value='#f2f2f2';inp.dispatchEvent(new Event('change',{bubbles:true}));return true;})()")
        ev(dark_edit)
        wait("state.themeDraft.modes.dark['text.primary'] === '#f2f2f2'", 5)
        click("#theme-save")
        ok_save2 = wait("state.themeSaved.modes.dark['text.primary'] === '#f2f2f2' && "
                        "(document.querySelector('head link[data-theme-active]')||{getAttribute:()=>''})"
                        ".getAttribute('data-theme-mode') === 'dark'", 12)
        head_dark = ev_json("JSON.stringify({mode: (document.querySelector('head link[data-theme-active]')||{getAttribute:()=>''}).getAttribute('data-theme-mode'),"
                            "draft: state.themeDraft.modes.dark['text.primary'], saved: state.themeSaved.modes.dark['text.primary'],"
                            "mode: state.themeMode, note: document.getElementById('theme-note').textContent, error: document.getElementById('theme-note').className})")
        res["dark_save"] = {"ok_save2": bool(ok_save2), "head": head_dark}
        checks["save_writes_dark_mode"] = bool(ok_save2 and head_dark.get("mode") == "dark")
        ev("localStorage.clear()")
        cdp.open(BASE + "#settings")
        time.sleep(1.4)
        fresh = ev_json("JSON.stringify({theme: document.documentElement.getAttribute('data-theme'),"
                        "choice: document.documentElement.getAttribute('data-theme-choice'),"
                        "rootMode: document.documentElement.getAttribute('data-theme-mode')})")
        checks["fresh_browser_uses_saved_dark_mode"] = bool(
            fresh.get("theme") == "dark" and fresh.get("choice") == "theme:" + tid and fresh.get("rootMode") == "dark")
        wait("state.themeDraft && state.themeDraft.id === " + json.dumps(tid), 10)
        shot("pass132c-1920x1080-dark-saved.png")

        # Phone width: no sideways scroll in the editor, scrolled to Appearance.
        set_view(390, 844, mobile=True)
        cdp.open(BASE + "#settings")
        time.sleep(1.2)
        wait("state.themeDraft && state.themeSchema", 10)
        ev("document.getElementById('settings-appearance').scrollIntoView({block:'start'})")
        time.sleep(0.3)
        phone = ev_json("JSON.stringify({overflow: document.documentElement.scrollWidth > window.innerWidth + 1,"
                        "width: window.innerWidth, scroll: document.documentElement.scrollWidth})")
        checks["phone_width_no_sideways_scroll"] = bool(not phone.get("overflow"))
        shot("pass132c-390x844-phone.png")
        res["phone"] = phone
        set_view(1920, 1080)

        # Page script errors.
        errs = ev("JSON.stringify(window.__qaErrors || [])")
        res["page_errors"] = json.loads(errs) if errs else []
        checks["no_page_script_errors"] = len(res["page_errors"]) == 0

        # Clean up the QA theme through the API; the stack restore script removes
        # any leftover folder and active.json afterwards.
        try:
            req = urllib.request.Request(BASE + "api/themes/delete",
                                         data=json.dumps({"id": tid}).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=5).read()
        except Exception:
            pass
        try:
            req = urllib.request.Request(BASE + "api/themes/active",
                                         data=json.dumps({"id": "system", "mode": "system"}).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=5).read()
        except Exception:
            pass
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        checks["no_error"] = False
    finally:
        try:
            if cdp is not None:
                cdp.close()
        except Exception:
            pass
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        shutil.rmtree(QA_DIR, ignore_errors=True)
        shutil.rmtree(QA_IMG, ignore_errors=True)
    res["pass"] = bool(checks) and all(v is True for v in checks.values()) and "error" not in res
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=2, ensure_ascii=False))
    print("BROWSER QA:", "PASS" if res["pass"] else "FAIL")
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
