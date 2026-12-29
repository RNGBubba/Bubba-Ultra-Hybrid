#!/usr/bin/env python3
"""No-model test: config generator validation and paths checks.

Checks:
- A failed llama-swap validation leaves the output file untouched and removes the temp file.
- A valid generation with the real llama-swap -validate writes a temp file, validates, then replaces.
- The generator rejects a non-loopback host and a path outside the root.
- The XML-leak detector flags a <function_calls> block.
No model is loaded. Live config/llama-swap.yaml is not changed by this test.
"""
import atexit
import copy
import json
import os
import shutil
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import phase3_slot_config as sc  # noqa: E402
import phase9_preflight as pf  # noqa: E402
import router as rt  # noqa: E402
import website_service as ws  # noqa: E402

OUT_JSON = bp.LOGS / "phase9-config-validate-test.json"
# Fix pass 6: per-run temp folder and log write (no collision between two suite runs)
TEST_DIR = bp.TEMP / f"_phase9_config_validate_test_{os.getpid()}"
TEST_REL = TEST_DIR.relative_to(bp.ROOT).as_posix()


def write_out(path, text, failed=False):
    """Write through a per-run temp name, then replace; a failed run keeps its own copy."""
    return sg.write_log(path, text, failed=failed)


def run_main(argv):
    old_argv = sys.argv
    sys.argv = ["phase3_slot_config.py"] + argv
    code = 0
    try:
        sc.main()
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1
    finally:
        sys.argv = old_argv
    return code


def main():
    res = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": {}}
    checks = res["checks"]
    no_models = not any(bp.MODELS.glob("*.gguf"))
    if no_models or os.environ.get("PHASE9_SKIP_NO_MODELS") == "1":
        res["skipped"] = True
        res["reason"] = "Model files are not downloaded, so the config checks that need them were skipped. Download the models and run this test again."
        checks["skipped_no_model_files"] = True
        res["pass"] = True
        res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        write_out(OUT_JSON, json.dumps(res, indent=2))
        print("SKIP:", res["reason"])
        print("RESULT: PASS")
        return 0
    try:
        _run_checks(res, checks)
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["traceback"] = traceback.format_exc()
        checks["error"] = False
    res["pass"] = bool(checks) and all(v is True for v in checks.values()) and not res.get("error")
    res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    if not res["pass"] and not res.get("traceback"):
        res["failure_summary"] = sg.check_failure_summary(res)
    res["exit_code"] = 0 if res["pass"] else 1
    failed_copy = write_out(OUT_JSON, json.dumps(res, indent=2), failed=not res["pass"])
    for k, v in checks.items():
        print(f"{k}: {v}")
    if res.get("error"):
        print("ERROR:", res["error"])
    if res.get("traceback"):
        print(res["traceback"])
    if res.get("failure_summary"):
        print(res["failure_summary"])
    if failed_copy:
        print("FAILED_RUN_LOG:", failed_copy)
    print("RESULT:", "PASS" if res["pass"] else "FAIL")
    return 0 if res["pass"] else 1


def _run_checks(res, checks):
    atexit.register(shutil.rmtree, TEST_DIR, ignore_errors=True)
    if TEST_DIR.exists():
        shutil.rmtree(TEST_DIR)
    TEST_DIR.mkdir(parents=True, exist_ok=True)

    # 1. validation failure must not replace the existing output file
    marker = TEST_DIR / "keep-me.yaml"
    marker.write_text("# old good config marker\n", encoding="utf-8")
    real_validate = sc.validate
    sc.validate = lambda path: (1, "simulated invalid config")
    try:
        code = run_main(["--out", str(marker)])
    finally:
        sc.validate = real_validate
    checks["invalid_exit_nonzero"] = code != 0
    checks["invalid_keeps_old_file"] = marker.read_text(encoding="utf-8") == "# old good config marker\n"
    leftovers = list(TEST_DIR.glob("keep-me.tmp-*"))
    checks["invalid_removes_temp"] = len(leftovers) == 0

    # first run with no existing output file and a failed validation must exit cleanly
    first_out = TEST_DIR / "first-run" / "llama-swap.yaml"
    sc.validate = lambda path: (1, "simulated invalid first run")
    try:
        first_code = run_main(["--out", str(first_out)])
    finally:
        sc.validate = real_validate
    checks["first_run_invalid_exit_nonzero"] = first_code != 0 and not first_out.exists()
    checks["first_run_invalid_removes_temp"] = len(list(first_out.parent.glob("llama-swap.tmp-*"))) == 0
    nv_out = TEST_DIR / "no-validate" / "llama-swap.yaml"
    nv_code = run_main(["--no-validate", "--out", str(nv_out)])
    checks["no_validate_flag_rejected"] = nv_code != 0 and not nv_out.exists()

    # 2. real validator run to a temp output path
    good = TEST_DIR / "valid" / "llama-swap.yaml"
    code = run_main(["--out", str(good)])
    checks["valid_exit_zero"] = code == 0
    checks["valid_file_written"] = good.is_file() and "bubba-4b" in good.read_text(encoding="utf-8")
    # paths are absolute from the root resolved at generate time and quoted, so any start folder works
    text = good.read_text(encoding="utf-8") if good.is_file() else ""
    srv_q = sc.yaml_quote(sc.yaml_path(sc.LLAMA_SERVER))
    model_q = sc.yaml_quote(sc.yaml_path(sc.MODEL_4B))
    path_args = []
    for line in text.splitlines():
        s = line.strip()
        for flag in ("--model ", "--spec-draft-model "):
            if s.startswith(flag):
                path_args.append((flag, s[len(flag):].strip()))
    checks["generated_config_has_swap_log_note"] = "bubba-llama-swap.stdout.log" in text
    checks["generated_quoted_absolute_server_path"] = bool(text) and srv_q in text and sc.yaml_path(sc.LLAMA_SERVER) == sc.LLAMA_SERVER.resolve().as_posix()
    checks["generated_quoted_absolute_model_path"] = bool(text) and ("--model " + model_q) in text
    checks["generated_model_args_absolute_quoted"] = bool(path_args) and all(
        arg.startswith('"') and arg.endswith('"') and Path(arg.strip('"')).is_absolute()
        for _flag, arg in path_args)
    checks["yaml_quote_spaces"] = sc.yaml_quote("C:/Program Files/x y/llama-server.exe") == '"C:/Program Files/x y/llama-server.exe"'
    checks["yaml_name_escapes_quotes"] = sc.yaml_name('a"b') == 'a\\"b'

    # 3. generator rejects non-loopback memory host and path outside root
    base_mem = json.loads((bp.CONFIG / "memory.json").read_text(encoding="utf-8"))
    def rejects(mutate):
        cfg = copy.deepcopy(base_mem)
        mutate(cfg)
        p = TEST_DIR / "memory-bad.json"
        p.write_text(json.dumps(cfg), encoding="utf-8")
        try:
            sc.load_memory(p)
            return False
        except SystemExit:
            return True
    checks["rejects_memory_host_0000"] = rejects(lambda c: c["service"].__setitem__("host", "0.0.0.0"))
    checks["rejects_memory_db_outside_root"] = rejects(lambda c: c["service"].__setitem__("database", "C:/outside_root/memory.db"))
    checks["rejects_memory_data_dir_outside_root"] = rejects(lambda c: c["service"].__setitem__("data_dir", "D:/other_root/memory"))
    checks["accepts_real_memory_config"] = sc.load_memory(bp.CONFIG / "memory.json")["service"]["host"] == "127.0.0.1"
    checks["rejects_memory_port_nonstandard"] = rejects(
        lambda c: c["service"].__setitem__("port", 9090))
    checks["rejects_memory_embed_port_nonstandard"] = rejects(
        lambda c: c["models"]["embed"].__setitem__("port", 9091))
    checks["rejects_memory_rerank_port_nonstandard"] = rejects(
        lambda c: c["models"]["rerank"].__setitem__("port", 9092))
    checks["rejects_memory_flag_newline"] = rejects(
        lambda c: c["models"]["embed"]["common_flags"].append("--alias x\n--port 1"))
    checks["rejects_memory_flag_quote"] = rejects(
        lambda c: c["models"]["rerank"]["gpu_flags"].append('--alias "x"'))
    checks["rejects_memory_alias_newline"] = rejects(
        lambda c: c["models"]["embed"].__setitem__("alias", "bubba-embed\n--port 1"))

    # 3b. generator rejects bad slot/ornith host and port values
    base_drafter = json.loads((bp.CONFIG / "drafter.json").read_text(encoding="utf-8"))

    def drafter_rejects(mutate):
        cfg = copy.deepcopy(base_drafter)
        mutate(cfg)
        p = TEST_DIR / "drafter-bad.json"
        p.write_text(json.dumps(cfg), encoding="utf-8")
        try:
            sc.load_drafter(p)
            return False
        except SystemExit:
            return True

    def set_slot(cfg, **kw):
        key = cfg["drafter"]["model"]
        cfg["models"][key].update(kw)

    checks["rejects_slot_host_0000"] = drafter_rejects(lambda c: c["slot"].__setitem__("host", "0.0.0.0"))
    checks["rejects_slot_port_8080"] = drafter_rejects(lambda c: set_slot(c, port=8080))
    checks["rejects_slot_port_8085"] = drafter_rejects(lambda c: set_slot(c, port=8085))
    checks["rejects_slot_port_8089"] = drafter_rejects(lambda c: set_slot(c, port=8089))
    checks["rejects_slot_port_zero"] = drafter_rejects(lambda c: set_slot(c, port=0))
    checks["rejects_slot_port_out_of_range"] = drafter_rejects(lambda c: set_slot(c, port=70000))
    checks["rejects_slot_port_wrong_type"] = drafter_rejects(lambda c: set_slot(c, port="8082"))
    checks["rejects_slot_port_nonstandard"] = drafter_rejects(lambda c: set_slot(c, port=18082))
    checks["accepts_real_drafter_config"] = sc.load_drafter(bp.CONFIG / "drafter.json")[1] == base_drafter["drafter"]["model"]

    base_ornith = json.loads((bp.CONFIG / "ornith.json").read_text(encoding="utf-8"))

    def ornith_rejects(mutate):
        cfg = copy.deepcopy(base_ornith)
        mutate(cfg)
        p = TEST_DIR / "ornith-bad.json"
        p.write_text(json.dumps(cfg), encoding="utf-8")
        try:
            sc.load_ornith(p)
            return False
        except SystemExit:
            return True

    checks["rejects_ornith_host_0000"] = ornith_rejects(lambda c: c.__setitem__("host", "0.0.0.0"))
    checks["rejects_ornith_port_8082"] = ornith_rejects(lambda c: c.__setitem__("port", 8082))
    checks["rejects_ornith_port_8085"] = ornith_rejects(lambda c: c.__setitem__("port", 8085))
    checks["rejects_ornith_port_zero"] = ornith_rejects(lambda c: c.__setitem__("port", 0))
    checks["rejects_ornith_port_out_of_range"] = ornith_rejects(lambda c: c.__setitem__("port", 70000))
    checks["rejects_ornith_port_wrong_type"] = ornith_rejects(lambda c: c.__setitem__("port", "8083"))
    checks["rejects_ornith_port_nonstandard"] = ornith_rejects(lambda c: c.__setitem__("port", 18083))
    checks["accepts_real_ornith_config"] = sc.load_ornith(bp.CONFIG / "ornith.json")["port"] == 8083
    # main rechecks the Ornith port against dynamic memory/J-Space/graph/website ports
    custom_port = 18084
    custom_cfg = copy.deepcopy(base_ornith)
    custom_cfg["port"] = custom_port
    custom_ornith = TEST_DIR / "ornith-custom.json"
    custom_ornith.write_text(json.dumps(custom_cfg), encoding="utf-8")
    try:
        sc.load_ornith(custom_ornith, reserved_ports={custom_port})
        checks["rejects_ornith_port_custom_reserved"] = False
    except SystemExit:
        checks["rejects_ornith_port_custom_reserved"] = True

    # 3b2. fixed service ports: J-Space 8087, graph 8088, website 8089
    base_jspace = json.loads((bp.CONFIG / "jspace.json").read_text(encoding="utf-8"))
    base_graph = json.loads((bp.CONFIG / "graph.json").read_text(encoding="utf-8"))
    base_website = json.loads((bp.CONFIG / "website.json").read_text(encoding="utf-8"))

    def service_rejects(loader, base, name, mutate):
        cfg = copy.deepcopy(base)
        mutate(cfg)
        p = TEST_DIR / (name + "-bad.json")
        p.write_text(json.dumps(cfg), encoding="utf-8")
        try:
            loader(p)
            return False
        except SystemExit:
            return True

    checks["rejects_jspace_port_nonstandard"] = service_rejects(
        sc.load_jspace, base_jspace, "jspace", lambda c: c["service"].__setitem__("port", 9090))
    checks["accepts_real_jspace_config"] = sc.load_jspace(bp.CONFIG / "jspace.json")["service"]["port"] == 8087
    checks["rejects_graph_port_nonstandard"] = service_rejects(
        sc.load_graph, base_graph, "graph", lambda c: c["service"].__setitem__("port", 9090))
    checks["accepts_real_graph_config"] = sc.load_graph(bp.CONFIG / "graph.json")["service"]["port"] == 8088
    checks["rejects_website_port_nonstandard"] = service_rejects(
        sc.load_website, base_website, "website", lambda c: c["service"].__setitem__("port", 9090))
    checks["accepts_real_website_config"] = sc.load_website(bp.CONFIG / "website.json")["service"]["port"] == 8089

    # 3b3. stack modules build every port from service_guard (no literal stack ports)
    import re as _re
    port_literal = _re.compile(r"(?<!\d)(?:808[0-9]|1808[0-9])(?!\d)")
    stack_modules = ("phase3_slot_config.py", "phase5_common.py", "phase7_common.py",
                     "phase8_common.py", "router.py", "memory_service.py",
                     "phase3_common.py", "phase2_common.py")
    literal_hits = [name for name in stack_modules
                    if port_literal.search((bp.ROOT / "scripts" / name).read_text(encoding="utf-8"))]
    checks["stack_modules_no_literal_ports"] = not literal_hits

    # 3b4. Ornith entry validation and quoted aliases
    def ornith_entry_rejects(mutate):
        cfg = copy.deepcopy(base_ornith)
        mutate(cfg)
        p = TEST_DIR / "ornith-entry-bad.json"
        p.write_text(json.dumps(cfg), encoding="utf-8")
        try:
            sc.load_ornith(p)
            return False
        except SystemExit:
            return True

    _k0 = next(iter(base_ornith["entries"]))
    checks["rejects_ornith_entry_ctx_string"] = ornith_entry_rejects(
        lambda c: c["entries"][_k0].__setitem__("ctx", "4096"))
    checks["rejects_ornith_entry_mtp_string"] = ornith_entry_rejects(
        lambda c: c["entries"][_k0].__setitem__("mtp", "yes"))
    checks["rejects_ornith_entry_name_missing"] = ornith_entry_rejects(
        lambda c: c["entries"][_k0].pop("name", None))
    checks["rejects_ornith_flag_newline"] = ornith_entry_rejects(
        lambda c: c["flags"].append("--alias x\n--port 1"))
    checks["generated_alias_is_quoted"] = bool(
        text and '--alias "bubba-4b"' in text
        and all(f'--alias "{eid}"' in text for eid in base_ornith["entries"]))

    # 3b5. website health checks require status ok, expected service name and port
    checks["website_health_accepts_expected"] = ws.health_payload_ok(
        {"status": "ok", "service": "bubba-memory", "port": 8084}, "bubba-memory", 8084) is True
    checks["website_health_rejects_bad_service"] = ws.health_payload_ok(
        {"status": "ok", "service": "foreign", "port": 8084}, "bubba-memory", 8084) is False
    checks["website_health_rejects_bad_port"] = ws.health_payload_ok(
        {"status": "ok", "service": "bubba-memory", "port": 9999}, "bubba-memory", 8084) is False
    checks["website_health_rejects_non_ok"] = ws.health_payload_ok(
        {"status": "starting", "service": "bubba-memory", "port": 8084}, "bubba-memory", 8084) is False
    checks["website_swap_health_requires_ok"] = (
        ws.swap_health_ok({"status": "ok"}) is True and ws.swap_health_ok({"ok": True}) is False)

    # 3b6. shared health helper (phase3_common): real JSON status ok only; ports from the port map
    import phase3_common as p3
    import phase2_common as p2
    hstate = {"body": b'{"status":"ok"}', "code": 200}

    class _HealthProbe(BaseHTTPRequestHandler):
        def do_GET(self):
            body = hstate["body"]
            self.send_response(hstate["code"])
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    # Fix pass 12: claimed low test port instead of port 0 (dynamic range).
    probe_port = sg.pick_free_port(os.getpid())
    probe = HTTPServer(("127.0.0.1", probe_port), _HealthProbe)
    probe_port = probe.server_address[1]
    pth = threading.Thread(target=probe.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    pth.start()
    try:
        health_true = p3.health_ok(probe_port, 0.5) is True
        hstate["body"] = b"ok"
        health_false_text = p3.health_ok(probe_port, 0.5) is False
        hstate["body"] = b'{"status":"starting"}'
        health_false_status = p3.health_ok(probe_port, 0.5) is False
    finally:
        probe.shutdown()
        probe.server_close()
        pth.join(timeout=3)
    checks["phase3_health_ok_requires_json_status"] = bool(health_true and health_false_text and health_false_status)
    checks["phase3_front_direct_from_port_map"] = bool(
        p3.FRONT == f"http://127.0.0.1:{sg.PORTS['llama_swap']}"
        and p3.DIRECT == f"http://127.0.0.1:{sg.PORTS['model_4b']}")
    checks["phase2_common_port_from_port_map"] = bool(
        p2.PORT == sg.PORTS["model_4b"] and p2.BASE_URL.endswith(f":{sg.PORTS['model_4b']}"))

    # 3c. prompts and auto keywords live in config/website-prompts.json, not in the service source
    prompts_path = bp.CONFIG / "website-prompts.json"
    prompts_data = json.loads(prompts_path.read_text(encoding="utf-8")) if prompts_path.is_file() else {}
    tools = ("memory", "jspace", "graph")
    checks["prompts_file_valid"] = bool(
        isinstance(prompts_data.get("system_prompts"), dict)
        and all(isinstance(prompts_data["system_prompts"].get(k), str) and prompts_data["system_prompts"][k].strip()
                for k in tools)
        and isinstance(prompts_data.get("plain_system"), str) and prompts_data["plain_system"].strip()
        and isinstance(prompts_data.get("auto_keywords"), dict)
        and all(isinstance(prompts_data["auto_keywords"].get(k), list) and prompts_data["auto_keywords"][k]
                for k in tools))
    sp, plain_s, kw = ws.load_prompts()
    checks["prompts_loader_ok"] = bool(sp and plain_s and kw)
    svc_src = (bp.ROOT / "scripts" / "website_service.py").read_text(encoding="utf-8")
    old_constants = ["SYSTEM_PROMPTS", "AUTO_KEYWORDS", "PLAIN_SYSTEM"]
    service_words = ["You are Bubba", "Nightingale", "cedar-42", "maple-77", "Orchid Room",
                     "seed collection", "library workshop", "oak room", "pine room", "hidden store",
                     "Cabinet 9", "launch code"]
    checks["service_has_no_prompts_or_test_words"] = (
        all(w not in svc_src for w in old_constants)
        and all(w.lower() not in svc_src.lower() for w in service_words))
    prompts_text = prompts_path.read_text(encoding="utf-8").lower() if prompts_path.is_file() else ""
    fixture_words = ["nightingale", "cedar-42", "maple-77", "orchid room", "seed collection",
                     "library workshop", "oak room", "pine room", "hidden store", "cabinet 9", "launch code"]
    checks["prompts_file_has_no_test_fixtures"] = bool(prompts_text) and all(w not in prompts_text for w in fixture_words)

    # 3d. router rule 6 and rule 3 report the real memory service state
    old_mem = rt.MEMORY_SERVICE
    orig_classify = rt.classify
    try:
        rt.classify = lambda *a, **k: {"label": "hard_reasoning", "reply": "hard_reasoning"}
        rt.MEMORY_SERVICE = {"name": "bubba-memory", "address": "http://127.0.0.1:8084",
                             "health": "http://127.0.0.1:8084/health", "available": False, "tools": []}
        dcfg = rt.load_drafter()[0]
        d6f = rt.decide({"tag": "t", "text": "hard puzzle", "context_tokens": 10, "flags": {}},
                        ask_model=True, drafter_cfg=dcfg, log=False)
        checks["router_rule6_real_state_false"] = bool(
            d6f.get("rule") == "6" and "memory service available: false" in d6f.get("reason", ""))
        d3 = rt.decide({"tag": "t", "text": "remember", "context_tokens": 10,
                        "flags": {"memory_tool": True}}, ask_model=True, drafter_cfg=dcfg, log=False)
        checks["router_rule3_real_state_false"] = bool(
            d3.get("rule") == "3" and d3.get("available") is False
            and d3.get("address") == "http://127.0.0.1:8084" and "available: false" in d3.get("reason", ""))
        rt.MEMORY_SERVICE = dict(rt.MEMORY_SERVICE, available=True)
        d6t = rt.decide({"tag": "t", "text": "hard puzzle", "context_tokens": 10, "flags": {}},
                        ask_model=True, drafter_cfg=dcfg, log=False)
        checks["router_rule6_real_state_true"] = bool(
            d6t.get("rule") == "6" and "memory service available: true" in d6t.get("reason", ""))
        checks["router_memory_unavailable_on_bad_config"] = rt.load_memory_service(
            TEST_DIR / "no_such_memory.json")["available"] is False
        checks["router_defaults_come_from_port_map"] = bool(
            rt.load_memory_service(TEST_DIR / "no_such_memory.json")["address"]
            == f"http://127.0.0.1:{rt.sg.PORTS['memory']}" and rt.JSPACE_SERVICE["address"].endswith(
            f":{rt.sg.PORTS['jspace']}") and rt.GRAPH_SERVICE["address"].endswith(f":{rt.sg.PORTS['graph']}"))
    finally:
        rt.MEMORY_SERVICE = old_mem
        rt.classify = orig_classify

    # 4. paths file checks
    root, dirs, raw = bp.load_paths()
    checks["paths_has_all_keys"] = all(k in raw for k in bp.ALL_KEYS) and root == bp.ROOT
    checks["paths_defaults_inside_root"] = all(bp.is_inside(dirs[k], root) for k in bp.DIR_KEYS)
    # save_paths validation on a temp paths file: reject missing folder and '..'
    tmp_paths = TEST_DIR / "paths.json"
    shutil.copy2(bp.PATHS_FILE, tmp_paths)
    bad_missing = False
    try:
        bp.save_paths({"models": f"{TEST_REL}/no_such_folder"}, tmp_paths)
    except ValueError:
        bad_missing = True
    checks["save_paths_rejects_missing_folder"] = bad_missing
    bad_dotdot = False
    try:
        bp.save_paths({"models": "../outside"}, tmp_paths)
    except ValueError:
        bad_dotdot = True
    checks["save_paths_rejects_dotdot"] = bad_dotdot
    bad_outside = False
    try:
        bp.save_paths({"models": "D:/other_drive/models"}, tmp_paths)
    except ValueError:
        bad_outside = True
    checks["save_paths_rejects_outside_root"] = bad_outside

    # 5. XML-leak detector unit check (saved excerpt shape from audit B C2)
    excerpt = '<function_calls>[{"function": "get_weather", "arguments": {"city": "Paris"}}]</function_calls>'
    checks["xml_detector_function_calls"] = pf.xml_tool_call_in_text(excerpt) is True
    checks["xml_detector_tool_call"] = pf.xml_tool_call_in_text("text <tool_call> x") is True
    checks["xml_detector_plain_text"] = pf.xml_tool_call_in_text("It is sunny in Paris.") is False
    shutil.rmtree(TEST_DIR, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(sg.run_guarded(main, OUT_JSON))
