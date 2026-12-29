#!/usr/bin/env python3
"""Pass 142r test: skill file upload and two-click trashcan delete.

Light only: starts the real website handler in-process on a free temp port
outside 8080-8089 with a temp copy of config/ and a temp data folder. No model
load, no GPU work, no live stack call, real website/data is never written.

Checks:
  - page markers: Upload skill button beside the Current skills list, hidden
    .md file input, upload note, MCP trash note, trashcan rules in CSS;
  - upload validation: allowed type (.md), size limit, non-empty UTF-8 text,
    a sane name from front matter or file name, no path tricks in the file name
    or skill name, required description and instructions, limits kept;
  - a new skill appears in GET /api/skills at once and its file lands in the
    skills folder the app reads; a builtin: true line in the file is ignored;
  - an own skill is not replaced without overwrite: 409 with exists, then the
    overwrite request replaces only that skill; built-ins are refused;
  - a bad file gets a plain-English 400 error and changes nothing;
  - two-click trashcan state machine in Node: first click arms, second click
    deletes, click elsewhere, Escape and moving to another box reset;
  - delete backs up the owner data first under data/backups/pre-delete, removes
    only that one skill or tool server, and leaves other skills, other servers
    and other data unchanged; built-in and missing deletes are refused.

Writes logs/pass142r-test.txt and logs/pass142r-test.json.
"""
import base64
import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import website_data_check as wdc  # noqa: E402
import website_service as web  # noqa: E402

ROOT = bp.ROOT
LOGS = bp.LOGS
OUT_TXT = LOGS / "pass142r-test.txt"
OUT_JSON = LOGS / "pass142r-test.json"
TEST_DIR = bp.TEMP / f"_pass142r_test_{os.getpid()}"
TEST_DATA = TEST_DIR / "data"
TEST_CONFIG = TEST_DIR / "config"
REAL_DATA = ROOT / "website" / "data"
BUILTINS = ["memory-use", "coding", "agentic-workflow", "sub-agents", "reasoning", "tool-use"]


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def pick_port():
    for _ in range(40):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if not (8080 <= port <= 8089):
            return port
    raise RuntimeError("could not pick a free test port")


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=60):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        hdrs, raw = {}, None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        try:
            parsed = json.loads(data.decode("utf-8"))
        except Exception:
            parsed = data.decode("utf-8", errors="replace")
        return resp.status, parsed

    def get(self, path):
        return self.req("GET", path)

    def post(self, path, body=None):
        return self.req("POST", path, body if body is not None else {})


def b64(raw):
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    return base64.b64encode(raw).decode("ascii")


def skill_text(name="Shared Skill", desc="First description.", keywords="shared, helper",
               instructions="Follow the shared rules.", enabled="true", builtin=""):
    lines = ["---"]
    if name is not None:
        lines.append("name: " + name)
    if desc is not None:
        lines.append("description: " + desc)
    if keywords is not None:
        lines.append("keywords: " + keywords)
    if enabled is not None:
        lines.append("enabled: " + enabled)
    if builtin:
        lines.append("builtin: " + builtin)
    lines.append("---")
    if instructions is not None:
        lines.append(instructions)
    return "\n".join(lines) + "\n"


def tree_hash(base):
    base = Path(base)
    out = {}
    if not base.exists():
        return out
    for p in sorted(base.rglob("*")):
        if p.is_file():
            out[p.relative_to(base).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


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
    lines, res = [], {"started": now(), "checks": {}}
    checks = res["checks"]

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    def ck(name, cond, detail=None):
        checks[name] = bool(cond)
        line = ("[PASS] " if cond else "[FAIL] ") + name
        if not cond and detail is not None:
            line += " :: " + json.dumps(detail, ensure_ascii=False)[:700]
        log(line)

    log("=== Pass 142r test started %s ===" % res["started"])
    server = None
    svc = None
    before_real = wdc.snapshot_hash(wdc.snapshot(REAL_DATA))
    try:
        if TEST_DIR.exists():
            shutil.rmtree(TEST_DIR, ignore_errors=True)
        TEST_DIR.mkdir(parents=True, exist_ok=True)
        TEST_DATA.mkdir(parents=True, exist_ok=True)
        TEST_CONFIG.mkdir(parents=True, exist_ok=True)
        for p in sorted(bp.CONFIG.glob("*.json")):
            if p.name != "serving-auth.json":
                shutil.copy2(p, TEST_CONFIG / p.name)
        port = pick_port()
        cfg_path = TEST_CONFIG / "website.json"
        web_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        web_cfg["service"]["port"] = port
        cfg_path.write_text(json.dumps(web_cfg, indent=2), encoding="utf-8")
        svc = web.WebsiteService(cfg_path, port=port, data_dir=TEST_DATA,
                                 log_file=TEST_DIR / "website.log",
                                 request_log=TEST_DIR / "requests.jsonl",
                                 pid_file=TEST_DIR / "pids.json",
                                 children_file=TEST_DIR / "children.json",
                                 site_kill_log=TEST_DIR / "kill.log")
        server = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
        time.sleep(0.1)
        c = Client(port)
        log(f"temp site {port}, data {TEST_DATA}")

        # ---------- page and script markers ----------
        st_h, html = c.get("/")
        st_j, app_js = c.get("/app.js")
        st_c, css = c.get("/styles.css")
        st_s, svc_src = 200, (ROOT / "scripts" / "website_service.py").read_text(encoding="utf-8")
        ck("page_upload_button_beside_current_skills",
           st_h == 200 and all(x in html for x in (
               'id="skills-upload"', 'id="skills-upload-input"', 'accept=".md,text/markdown"',
               'id="skills-upload-note"', 'id="skills-list"', 'Current skills',
               'id="mcp-trash-note"', 'Upload skill'))
           and html.index('id="skills-upload"') < html.index('id="skills-list"'),
           {"has": [x for x in ('id="skills-upload"', 'id="skills-upload-input"', 'Current skills') if x not in html]})
        ck("script_upload_and_trash_contract",
           st_j == 200 and all(x in app_js for x in (
               "/api/skills/upload", "/api/skills/delete", "/api/mcp/delete",
               "function trashNextState(", "function trashButton(", "class: 'trash-btn'",
               "trashArmed", "is-armed", "Click the red trashcan again",
               "closest('.trash-btn')", "ev.key === 'Escape'",
               "function skillsUploadSend(", "Overwrite skill", "skillsUploadNote(",
               "confirm: overwrite ? 'OVERWRITE' : ''",
               "Number(file && file.size) > 64 * 1024", "function fileToBase64(",
               "trashApply({ type: 'leave'", "trashApply({ type: 'escape' })",
               "addEventListener('pointerdown'")),
           None)
        ck("css_armed_trash_is_red",
           st_c == 200 and ".trash-btn.is-armed" in css
           and "background: var(--danger)" in css
           and ".trash-btn:disabled" in css
           and ".skills-list-head" in css,
           None)
        ck("upload_route_in_endpoint_list",
           '"/api/skills/upload"' in svc_src
           and 'elif path == "/api/skills/upload":' in svc_src,
           None)

        # ---------- upload validation ----------
        st_bad, bad = c.post("/api/skills/upload", {"name": "note.txt", "data": b64("hello")})
        ck("upload_rejects_other_type",
           st_bad == 400 and "Only Markdown skill files (.md)" in (bad.get("error") or ""),
           {"status": st_bad, "error": bad.get("error")})

        st_bad, bad = c.post("/api/skills/upload", {"name": "SKILL.md", "data": ""})
        ck("upload_rejects_empty",
           st_bad == 400 and "empty" in (bad.get("error") or "").lower(),
           {"status": st_bad, "error": bad.get("error")})
        st_bad2, bad2 = c.post("/api/skills/upload", {"name": "blank.md", "data": b64("   \n\t\n")})
        ck("upload_rejects_whitespace_only",
           st_bad2 == 400 and "empty" in (bad2.get("error") or "").lower(),
           {"status": st_bad2, "error": bad2.get("error")})

        big = "---\nname: Big One\ndescription: Too big.\n---\n" + ("x" * (65 * 1024)) + "\n"
        st_bad, bad = c.post("/api/skills/upload", {"name": "big.md", "data": b64(big)})
        ck("upload_rejects_too_big",
           st_bad == 400 and "too big" in (bad.get("error") or "").lower(),
           {"status": st_bad, "error": bad.get("error"), "bytes": len(big)})

        st_bad, bad = c.post("/api/skills/upload", {"name": "bin.md", "data": b64(b"---\nname: Bin\n---\nabc\x00def")})
        st_bad2, bad2 = c.post("/api/skills/upload", {"name": "notutf.md", "data": b64(b"\xff\xfe bad text")})
        ck("upload_rejects_binary_and_non_utf8",
           st_bad == 400 and "binary" in (bad.get("error") or "").lower()
           and st_bad2 == 400 and "utf-8" in (bad2.get("error") or "").lower(),
           {"bin": bad.get("error"), "utf": bad2.get("error")})

        st_bad, bad = c.post("/api/skills/upload", {"name": "ok.md", "data": "not-base64!!!"})
        ck("upload_rejects_bad_base64",
           st_bad == 400 and "could not be read" in (bad.get("error") or "").lower(),
           {"status": st_bad, "error": bad.get("error")})

        path_cases = ["../evil.md", "folder/evil.md", "..\\evil.md", "sub/skill.md", "C:evil.md"]
        path_results = []
        for nm in path_cases:
            st_p, p = c.post("/api/skills/upload", {"name": nm, "data": b64(skill_text(name="Evil One"))})
            path_results.append((nm, st_p, (p.get("error") or "")))
        name_bad = c.post("/api/skills/upload", {"name": "good.md", "data": b64(skill_text(name="../Evil"))})
        name_bad2 = c.post("/api/skills/upload", {"name": "good.md", "data": b64(skill_text(name="a/b"))})
        evil_outside = (TEST_DIR / "evil.md").exists() or (TEST_DATA / "evil.md").exists()
        ck("upload_rejects_path_tricks",
           all(st_p == 400 and "folder path" in (err or "").lower() for _nm, st_p, err in path_results)
           and name_bad[0] == 400 and "folder path" in (name_bad[1].get("error") or "").lower()
           and name_bad2[0] == 400 and "folder path" in (name_bad2[1].get("error") or "").lower()
           and not evil_outside,
           {"paths": path_results, "name": name_bad[1].get("error"), "name2": name_bad2[1].get("error")})

        field_cases = [
            ("no_description", skill_text(desc=None), "description"),
            ("no_instructions", skill_text(instructions=None), "no instructions"),
            ("digit_name", skill_text(name="123 Skill"), "start with a letter"),
            ("long_name", skill_text(name="A" * 81), "at most 80"),
            ("many_keywords", skill_text(keywords=", ".join(f"k{i}" for i in range(31))), "too many keywords"),
            ("long_instructions", skill_text(instructions="y" * 12001), "too long"),
        ]
        field_results = []
        for label, text, want in field_cases:
            st_f, f = c.post("/api/skills/upload", {"name": label + ".md", "data": b64(text)})
            field_results.append((label, st_f, (f.get("error") or "")))
            checks["upload_rejects_" + label] = (
                st_f == 400 and want in ((f.get("error") or "").lower()))
            log(("[PASS] " if checks["upload_rejects_" + label] else "[FAIL] ")
                + "upload_rejects_" + label
                + ("" if checks["upload_rejects_" + label]
                   else " :: " + json.dumps({"status": st_f, "error": f.get("error")})[:400]))

        st_md, md = c.post("/api/skills/upload", {"name": "SKILL.md", "data": b64(skill_text(name=None))})
        ck("upload_skill_md_needs_frontmatter_name",
           st_md == 400 and "name" in (md.get("error") or "").lower(),
           {"status": st_md, "error": md.get("error")})

        skills_dir = TEST_DATA / "skills"
        before_res = tree_hash(skills_dir)
        res_cases = [("CON.md", skill_text(name="CON")), ("nul.md", skill_text(name="NUL")),
                     ("COM1.md", skill_text(name="COM1")), ("plain-aux.md", skill_text(name="aux"))]
        res_results = []
        for fnm, txt in res_cases:
            st_r, r = c.post("/api/skills/upload", {"name": fnm, "data": b64(txt)})
            res_results.append((fnm, st_r, r.get("error") or ""))
        after_res = tree_hash(skills_dir)
        ck("upload_rejects_reserved_device_names",
           all(st_r == 400 and "reserved device name" in err.lower() for _n, st_r, err in res_results)
           and before_res == after_res,
           {"cases": res_results, "unchanged": before_res == after_res})
        before_bad = tree_hash(skills_dir)

        # ---------- good uploads ----------
        st_up, up = c.post("/api/skills/upload", {
            "name": "SKILL.md",
            "data": b64(skill_text(name="Upload Test", desc="Helps with uploads.",
                                   keywords="upload, file", instructions="Use the upload rules.",
                                   enabled="true", builtin="true"))
        })
        skill = up.get("skill") or {}
        fpath = skills_dir / "upload-test" / "SKILL.md"
        body_text = fpath.read_text(encoding="utf-8") if fpath.is_file() else ""
        ck("upload_valid_frontmatter_skill",
           st_up == 200 and up.get("uploaded") is True and up.get("overwritten") is False
           and skill.get("id") == "upload-test" and skill.get("name") == "Upload Test"
           and skill.get("description") == "Helps with uploads."
           and skill.get("keywords") == ["upload", "file"] and skill.get("enabled") is True
           and skill.get("builtin") is False
           and fpath.is_file() and "Use the upload rules." in body_text
           and "builtin: false" in body_text
           and (up.get("note") or "").startswith("Uploaded skill")
           and (up.get("dir") or "").endswith("data/skills"),
           {"status": st_up, "skill": skill, "error": up.get("error"), "note": up.get("note")})
        st_list, listed = c.get("/api/skills")
        ids = [s["id"] for s in (listed.get("skills") or [])]
        ck("uploaded_skill_listed_at_once",
           st_list == 200 and "upload-test" in ids and len(ids) == 7,
           {"ids": ids, "status": st_list})

        st_fn, fn = c.post("/api/skills/upload", {
            "name": "bedtime-story.md",
            "data": b64("# Bedtime Story\nDescription: A calm story helper.\nTell a short calm story.\n")
        })
        ck("upload_name_from_filename_plain_markdown",
           st_fn == 200 and (fn.get("skill") or {}).get("id") == "bedtime-story"
           and (fn.get("skill") or {}).get("name") == "Bedtime Story"
           and (skills_dir / "bedtime-story" / "SKILL.md").is_file(),
           {"status": st_fn, "skill": fn.get("skill"), "error": fn.get("error")})

        st_fm, fm = c.post("/api/skills/upload", {
            "name": "plain-notes.md",
            "data": b64("---\ndescription: Notes helper.\nkeywords: notes\nenabled: false\n---\nKeep notes short.\n")
        })
        ck("upload_name_from_filename_frontmatter_without_name",
           st_fm == 200 and (fm.get("skill") or {}).get("id") == "plain-notes"
           and (fm.get("skill") or {}).get("name") == "plain notes"
           and (fm.get("skill") or {}).get("enabled") is False,
           {"status": st_fm, "skill": fm.get("skill"), "error": fm.get("error")})

        st_dir2, listed2 = c.get("/api/skills")
        ids2 = [s["id"] for s in (listed2.get("skills") or [])]
        ck("filename_and_frontmatter_names_listed",
           "bedtime-story" in ids2 and "plain-notes" in ids2 and "upload-test" in ids2,
           {"ids": ids2})

        # ---------- overwrite ask and built-in refusal ----------
        other_hash = hashlib.sha256((skills_dir / "bedtime-story" / "SKILL.md").read_bytes()).hexdigest()
        st_v1, v1 = c.post("/api/skills/upload", {
            "name": "shared-skill.md",
            "data": b64(skill_text(name="Shared Skill", desc="Version one.", instructions="Rules v1."))
        })
        f_shared = skills_dir / "shared-skill" / "SKILL.md"
        hash_v1 = hashlib.sha256(f_shared.read_bytes()).hexdigest() if f_shared.is_file() else ""
        st_no, no = c.post("/api/skills/upload", {
            "name": "shared-skill.md",
            "data": b64(skill_text(name="Shared Skill", desc="Version two.", instructions="Rules v2."))
        })
        hash_still = hashlib.sha256(f_shared.read_bytes()).hexdigest() if f_shared.is_file() else ""
        other_hash2 = hashlib.sha256((skills_dir / "bedtime-story" / "SKILL.md").read_bytes()).hexdigest()
        ck("upload_existing_custom_needs_overwrite",
           st_v1 == 200 and st_no == 409 and no.get("exists") is True
           and no.get("skill_id") == "shared-skill"
           and (no.get("existing_name") or "") == "Shared Skill"
           and "already exists" in (no.get("error") or "").lower()
           and hash_v1 == hash_still and "Rules v1." in f_shared.read_text(encoding="utf-8")
           and other_hash == other_hash2,
           {"status": st_no, "error": no.get("error"), "same_hash": hash_v1 == hash_still})

        # Pass 142s: a plain overwrite true is refused on the server; the
        # confirm value is needed for an existing own skill.
        st_plain, plain = c.post("/api/skills/upload", {
            "name": "shared-skill.md", "overwrite": True,
            "data": b64(skill_text(name="Shared Skill", desc="Version plain.", instructions="Rules plain."))
        })
        st_wrong, wrong = c.post("/api/skills/upload", {
            "name": "shared-skill.md", "overwrite": True, "confirm": "yes",
            "data": b64(skill_text(name="Shared Skill", desc="Version wrong.", instructions="Rules wrong."))
        })
        hash_after_guard = hashlib.sha256(f_shared.read_bytes()).hexdigest() if f_shared.is_file() else ""
        ck("upload_overwrite_needs_explicit_confirm",
           st_plain == 400 and "confirm" in (plain.get("error") or "").lower()
           and st_wrong == 400 and "confirm" in (wrong.get("error") or "").lower()
           and hash_after_guard == hash_v1 and "Rules v1." in f_shared.read_text(encoding="utf-8"),
           {"plain": {"status": st_plain, "error": plain.get("error")},
            "wrong": {"status": st_wrong, "error": wrong.get("error")},
            "same_hash": hash_after_guard == hash_v1})

        st_ow, ow = c.post("/api/skills/upload", {
            "name": "shared-skill.md", "overwrite": True, "confirm": "OVERWRITE",
            "data": b64(skill_text(name="Shared Skill", desc="Version two.", instructions="Rules v2."))
        })
        other_hash3 = hashlib.sha256((skills_dir / "bedtime-story" / "SKILL.md").read_bytes()).hexdigest()
        ow_ids = [s["id"] for s in (ow.get("skills") or [])]
        ck("upload_overwrite_replaces_only_that_skill",
           st_ow == 200 and ow.get("overwritten") is True
           and (ow.get("skill") or {}).get("description") == "Version two."
           and "Rules v2." in f_shared.read_text(encoding="utf-8")
           and other_hash == other_hash3 and ow_ids.count("shared-skill") == 1
           and (ow.get("note") or "").startswith("Replaced skill"),
           {"status": st_ow, "error": ow.get("error"), "note": ow.get("note")})

        coding_hash = hashlib.sha256((skills_dir / "coding" / "SKILL.md").read_bytes()).hexdigest()
        st_bi, bi = c.post("/api/skills/upload", {
            "name": "coding-upload.md", "overwrite": True,
            "data": b64(skill_text(name="Coding", desc="Replaces built in.", instructions="Bad text."))
        })
        coding_hash2 = hashlib.sha256((skills_dir / "coding" / "SKILL.md").read_bytes()).hexdigest()
        ck("upload_builtin_refused",
           st_bi == 400 and "built-in" in (bi.get("error") or "").lower()
           and coding_hash == coding_hash2,
           {"status": st_bi, "error": bi.get("error"), "same_hash": coding_hash == coding_hash2})

        # ---------- bad uploads left the folder unchanged ----------
        before_bad2 = tree_hash(skills_dir)
        c.post("/api/skills/upload", {"name": "really-bad.txt", "data": b64("nope")})
        c.post("/api/skills/upload", {"name": "../bad.md", "data": b64(skill_text(name="Nope"))})
        c.post("/api/skills/upload", {"name": "empty.md", "data": ""})
        after_bad = tree_hash(skills_dir)
        ck("bad_upload_changes_nothing",
           before_bad2 == after_bad and bool(before_bad),
           {"before": len(before_bad2), "after": len(after_bad)})

        # ---------- delete skill: backup first, one entry only ----------
        for nm, desc in (("Delete One", "First delete target."), ("Delete Two", "Kept skill.")):
            st_d, _d = c.post("/api/skills/upload", {
                "name": "s.md", "data": b64(skill_text(name=nm, desc=desc, instructions="Rules for " + nm + "."))
            })
            assert st_d == 200, "seed upload failed"
        sentinel = TEST_DATA / "usage" / "sentinel.txt"
        sentinel.parent.mkdir(parents=True, exist_ok=True)
        sentinel.write_text("owner usage data stays\n", encoding="utf-8")
        skills_before_del = tree_hash(skills_dir)
        delete_two_hash = skills_before_del["delete-two/SKILL.md"]
        builtin_hashes = {b: skills_before_del[b + "/SKILL.md"] for b in BUILTINS}
        backups_dir = TEST_DATA / "backups" / "pre-delete"
        before_backups = sorted(p.name for p in backups_dir.iterdir()) if backups_dir.is_dir() else []
        st_del, dres = c.post("/api/skills/delete", {"id": "delete-one"})
        after_backups = sorted(p.name for p in backups_dir.iterdir()) if backups_dir.is_dir() else []
        new_backups = [n for n in after_backups if n not in before_backups]
        backup_path = Path(dres.get("backup") or "")
        if not backup_path.is_absolute():
            backup_path = ROOT / backup_path
        manifest = {}
        if backup_path.is_dir() and (backup_path / "manifest.json").is_file():
            manifest = json.loads((backup_path / "manifest.json").read_text(encoding="utf-8"))
        skills_after_del = tree_hash(skills_dir)
        ck("delete_skill_backup_and_one_entry_only",
           st_del == 200 and "delete-one" not in " ".join(skills_after_del.keys())
           and not (skills_dir / "delete-one").exists()
           and "delete-two/SKILL.md" in skills_after_del
           and skills_after_del["delete-two/SKILL.md"] == delete_two_hash
           and all(skills_after_del.get(b + "/SKILL.md") == h for b, h in builtin_hashes.items())
           and "upload-test/SKILL.md" in skills_after_del
           and sentinel.read_text(encoding="utf-8") == "owner usage data stays\n"
           and len(new_backups) == 1
           and backup_path.is_dir() and backup_path.name == new_backups[0]
           and (backup_path / "skills" / "delete-one" / "SKILL.md").is_file()
           and (backup_path / "skills" / "delete-two" / "SKILL.md").is_file()
           and manifest.get("kind") == "skill" and manifest.get("id") == "delete-one"
           and "delete-one" not in [s["id"] for s in (dres.get("skills") or [])]
           and "delete-two" in [s["id"] for s in (dres.get("skills") or [])]
           and "backup" in dres,
           {"status": st_del, "error": dres.get("error"), "backup": dres.get("backup"),
            "new_backups": new_backups, "manifest": manifest})

        before_n = len(list(backups_dir.iterdir())) if backups_dir.is_dir() else 0
        st_bd, bd = c.post("/api/skills/delete", {"id": "coding"})
        st_nd, nd = c.post("/api/skills/delete", {"id": "delete-one"})
        after_n = len(list(backups_dir.iterdir())) if backups_dir.is_dir() else 0
        ck("delete_skill_refusals_make_no_backup",
           st_bd == 400 and "built-in" in (bd.get("error") or "").lower()
           and st_nd == 400 and "not found" in (nd.get("error") or "").lower()
           and before_n == after_n,
           {"builtin": bd.get("error"), "missing": nd.get("error"),
            "backups_before": before_n, "backups_after": after_n})

        # ---------- delete MCP server: backup first, one entry only ----------
        st_m1, m1 = c.post("/api/mcp", {"name": "Server One", "transport": "stdio",
                                         "command": "python", "args": ["one.py"]})
        st_m2, m2 = c.post("/api/mcp", {"name": "Server Two", "transport": "stdio",
                                         "command": "python", "args": ["two.py"]})
        servers_file = TEST_DATA / "mcp" / "servers.json"
        skills_before_mcp = tree_hash(skills_dir)
        before_backups = sorted(p.name for p in backups_dir.iterdir()) if backups_dir.is_dir() else []
        st_md, mdres = c.post("/api/mcp/delete", {"id": "server-one"})
        after_backups = sorted(p.name for p in backups_dir.iterdir()) if backups_dir.is_dir() else []
        new_mcp = [n for n in after_backups if n not in before_backups]
        mcp_backup = Path(mdres.get("backup") or "")
        if not mcp_backup.is_absolute():
            mcp_backup = ROOT / mcp_backup
        b_manifest = {}
        if mcp_backup.is_dir() and (mcp_backup / "manifest.json").is_file():
            b_manifest = json.loads((mcp_backup / "manifest.json").read_text(encoding="utf-8"))
        copied_servers = {}
        if (mcp_backup / "mcp" / "servers.json").is_file():
            copied_servers = json.loads((mcp_backup / "mcp" / "servers.json").read_text(encoding="utf-8"))
        live_servers = json.loads(servers_file.read_text(encoding="utf-8")) if servers_file.is_file() else {}
        live_ids = [s.get("id") for s in (live_servers.get("servers") or [])]
        copied_ids = [s.get("id") for s in (copied_servers.get("servers") or [])]
        ck("delete_mcp_backup_and_one_entry_only",
           st_m1 == 200 and st_m2 == 200 and st_md == 200
           and live_ids == ["server-two"]
           and sorted(copied_ids) == ["server-one", "server-two"]
           and (mcp_backup / "mcp" / "pending.json").exists() is False
           and (mcp_backup / "mcp" / "servers.json").is_file()
           and b_manifest.get("kind") == "mcp" and b_manifest.get("id") == "server-one"
           and len(new_mcp) == 1 and mcp_backup.name == new_mcp[0]
           and tree_hash(skills_dir) == skills_before_mcp
           and sentinel.read_text(encoding="utf-8") == "owner usage data stays\n"
           and [s["id"] for s in (mdres.get("servers") or [])] == ["server-two"]
           and "backup" in mdres,
           {"status": st_md, "error": mdres.get("error"), "live_ids": live_ids,
            "copied_ids": copied_ids, "backup": mdres.get("backup"), "new": new_mcp})

        before_n = len(list(backups_dir.iterdir())) if backups_dir.is_dir() else 0
        st_mn, mn = c.post("/api/mcp/delete", {"id": "server-one"})
        st_md2, mdres2 = c.post("/api/mcp/delete", {"id": "server-two"})
        after_n = len(list(backups_dir.iterdir())) if backups_dir.is_dir() else 0
        live2 = json.loads(servers_file.read_text(encoding="utf-8")).get("servers") if servers_file.is_file() else []
        ck("delete_mcp_missing_refused_and_last_delete_clean",
           st_mn == 400 and "not found" in (mn.get("error") or "").lower()
           and st_md2 == 200 and live2 == []
           and after_n == before_n + 1,
           {"missing": mn.get("error"), "last": mdres2.get("error"),
            "backups_before": before_n, "backups_after": after_n})

        # ---------- two-click delete state machine in Node ----------
        app_text = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
        source = extract_function(app_text, "trashNextState")
        harness = r"""
function assert(c, m) { if (!c) throw new Error(m); }
let s = null, r;
r = trashNextState(s, {type: 'click', kind: 'skill', id: 'alpha'});
s = r.state;
assert(r.delete === null && s && s.kind === 'skill' && s.id === 'alpha', 'first click arms only');
r = trashNextState(s, {type: 'click', kind: 'skill', id: 'alpha'});
assert(r.delete && r.delete.kind === 'skill' && r.delete.id === 'alpha' && r.state === null, 'second click deletes');
r = trashNextState(null, {type: 'click', kind: 'skill', id: 'gamma', label: 'Gamma Skill'});
s = r.state;
assert(s.label === 'Gamma Skill', 'label kept when armed');
r = trashNextState(s, {type: 'click', kind: 'skill', id: 'gamma', label: 'Gamma Skill'});
assert(r.delete && r.delete.label === 'Gamma Skill', 'delete carries the label');
s = null;
r = trashNextState(s, {type: 'click', kind: 'skill', id: 'alpha'});
s = r.state;
r = trashNextState(s, {type: 'other'});
assert(r.state === null && r.delete === null, 'click elsewhere resets');
s = null;
r = trashNextState(s, {type: 'click', kind: 'mcp', id: 'srv'});
s = r.state;
r = trashNextState(s, {type: 'escape'});
assert(r.state === null && r.delete === null, 'escape resets');
s = null;
r = trashNextState(s, {type: 'click', kind: 'mcp', id: 'srv1'});
s = r.state;
r = trashNextState(s, {type: 'leave', kind: 'mcp', id: 'srv2'});
assert(r.state === null && r.delete === null, 'moving to another box resets');
s = null;
r = trashNextState(s, {type: 'click', kind: 'mcp', id: 'srv1'});
s = r.state;
r = trashNextState(s, {type: 'leave', kind: 'mcp', id: 'srv1'});
assert(r.state && r.state.id === 'srv1' && r.delete === null, 'staying on same box keeps armed');
r = trashNextState(s, {type: 'click', kind: 'mcp', id: 'srv2'});
assert(r.delete === null && r.state && r.state.id === 'srv2', 'first click on another box arms it only');
s = null;
r = trashNextState(s, {type: 'click', kind: 'skill', id: 'alpha'});
s = r.state;
r = trashNextState(s, {type: 'click', kind: 'skill', id: 'beta'});
assert(r.delete === null && r.state.id === 'beta', 'other skill click arms other');
r = trashNextState(s, {type: 'other'});
s = r.state;
r = trashNextState(s, {type: 'click', kind: 'skill', id: 'alpha'});
assert(r.delete === null && r.state.id === 'alpha', 'after reset a click only arms again');
console.log('NODE_TRASH_OK');
"""
        tmp = Path(tempfile.gettempdir()) / "bubba_142r_trash_test.js"
        tmp.write_text(source + "\n" + harness, encoding="utf-8")
        try:
            proc = subprocess.run(["node", str(tmp)], capture_output=True, text=True, timeout=30)
        finally:
            try:
                tmp.unlink()
            except Exception:
                pass
        ck("trash_state_machine_in_node",
           proc.returncode == 0 and "NODE_TRASH_OK" in (proc.stdout or ""),
           {"rc": proc.returncode, "out": (proc.stdout or "")[-300:], "err": (proc.stderr or "")[-500:]})

        # ---------- fresh store reads the uploaded skill ----------
        import skills_store as skl
        fresh = skl.SkillsStore(ROOT, TEST_DATA, skills_dir=skills_dir)
        fresh_rows = {s["id"]: s for s in fresh.list_skills()["skills"]}
        ck("uploaded_skill_persists_fresh_store",
           "upload-test" in fresh_rows and "shared-skill" in fresh_rows
           and fresh_rows["shared-skill"]["instructions"] == "Rules v2."
           and "delete-one" not in fresh_rows,
           {"ids": list(fresh_rows)})

        # ---------- real website/data untouched ----------
        ck("real_website_data_untouched",
           wdc.snapshot_hash(wdc.snapshot(REAL_DATA)) == before_real
           and not wdc.scan_test_sources(ROOT),
           {"scan": wdc.scan_test_sources(ROOT)})

        res["passed"] = sum(1 for v in checks.values() if v)
        res["total"] = len(checks)
        res["result"] = "PASS" if res["passed"] == res["total"] else "FAIL"
        res["finished"] = now()
    except Exception as e:
        res["result"] = "FAIL"
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        log("ERROR: " + res["error"])
        log(res["traceback"])
    finally:
        try:
            if server is not None:
                server.shutdown()
                server.server_close()
        except Exception:
            pass
        try:
            if svc is not None:
                svc.freedive.shutdown()
        except Exception:
            pass
        shutil.rmtree(TEST_DIR, ignore_errors=True)

    log("pass142r_test: %s/%s checks, result %s" % (res.get("passed", 0), len(checks), res.get("result")))
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, [OUT_TXT, OUT_JSON]))
