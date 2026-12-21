#!/usr/bin/env python3
"""Phase 9 Part 3 optional items left out of Part 2B.

  jspace_cap - near-capacity J-Space counts on a temporary data dir (no GPU):
               fills to max_workspaces (200) and max_steps_per_workspace (200),
               checks the next call is refused, checks the 8000-char text cap,
               then shuts down and removes the temp dir/config.
  long261k   - full 261k long-read prompt on Mode D with the memory service and
               J-Space live (memory and J-Space use temporary copies/data dirs;
               live memory.db and graph.db are not written).

Run: python -B scripts/phase9_part3_opt.py jspace_cap|long261k
Evidence: logs/phase9-part3-opt-jspace-cap.txt/.json and
          logs/phase9-part3-opt-long261k.txt/.json.
"""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase7_common as p  # noqa: E402
import phase3_common as c  # noqa: E402
import phase9_memory as m  # noqa: E402

ROOT = p.ROOT
LOGS = p.LOGS
LIVE_MEM = ROOT / "memory/memory.db"
LIVE_GRAPH = ROOT / "graph/graph.db"


def temp_jspace(tag):
    tmpdir = ROOT / f"jspace/_phase9_part3_{tag}"
    if tmpdir.exists():
        shutil.rmtree(tmpdir)
    tmpdir.mkdir(parents=True, exist_ok=True)
    cfg_path = LOGS / f"phase9-part3-opt-{tag}-jspace-config.json"
    cfg = json.loads((ROOT / "config/jspace.json").read_text(encoding="utf-8"))
    cfg["service"]["data_dir"] = str(tmpdir).replace("/", "\\")
    cfg["service"]["port"] = 8087
    cfg["service"]["log_file"] = str(LOGS / f"phase9-part3-opt-{tag}-jspace-service.log").replace("/", "\\")
    cfg["service"]["request_log"] = str(LOGS / f"phase9-part3-opt-{tag}-jspace-requests.jsonl").replace("/", "\\")
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return {"dir": tmpdir, "cfg": cfg_path}


def remove_temp(tmp):
    if tmp.get("dir") and Path(tmp["dir"]).exists():
        shutil.rmtree(tmp["dir"], ignore_errors=True)
    if tmp.get("cfg") and Path(tmp["cfg"]).exists():
        try:
            Path(tmp["cfg"]).unlink()
        except Exception:
            pass
    return not (Path(tmp.get("dir", "")).exists() or Path(tmp.get("cfg", "")).exists())


def jpost(path, body, timeout=30):
    st, resp, el = p.http_request("POST", p.JSPACE_URL + path, body, timeout=timeout)
    return {"status": st, "elapsed_s": el, "body": resp}


def jspace_cap():
    log = p.Tee(LOGS / "phase9-part3-opt-jspace-cap.txt")
    res = {"started": p.now()}
    tmp = temp_jspace("cap")
    svc = None
    try:
        p.c.kill_all()
        time.sleep(0.5)
        svc = p.LocalService("scripts/jspace_service.py", p.JSPACE_URL,
                             "phase9-part3-opt-cap-jspace.stdout.log", config=tmp["cfg"])
        res["start"] = svc.start()
        log.log(f"=== Phase 9 Part 3 optional J-Space near-capacity check started {p.now()} ===")
        log.log(f"temp data dir {tmp['dir']}; start {res['start']['start_s']}s; gpu={res['start'].get('gpu')}")
        _hst, _hbody, _hel = m.get_json(p.JSPACE_URL, "/stats", timeout=10)
        stats = _hbody if isinstance(_hbody, dict) else {}
        res["limits"] = {k: stats.get(k) for k in
                         ("max_workspaces", "max_steps_per_workspace", "max_text_chars", "workspaces", "total_steps")}
        log.log("stats limits raw: " + json.dumps({k: v for k, v in stats.items() if k != "workspaces"})[:800])

        # 1) fill to max_workspaces (default 200)
        opened = 0
        first_ws_ids = []
        refused = None
        t0 = time.perf_counter()
        for i in range(1, 205):
            r = jpost("/tools/jspace_open", {"task": f"cap check workspace {i}"})
            b = r["body"] if isinstance(r["body"], dict) else {}
            if r["status"] == 200 and b.get("ok"):
                opened += 1
                if len(first_ws_ids) < 2:
                    first_ws_ids.append(b.get("workspace"))
            else:
                refused = {"open_number": i, "status": r["status"], "body": str(b)[:200]}
                break
        res["workspaces"] = {"opened": opened, "first_opened": refused, "seconds": round(time.perf_counter() - t0, 2)}
        log.log("workspaces: " + json.dumps(res["workspaces"]))
        _lst, _lbody, _lel = m.get_json(p.JSPACE_URL, "/stats", timeout=10)
        lb = _lbody if isinstance(_lbody, dict) else {}
        res["workspaces"]["stats_workspaces"] = lb.get("workspaces")

        # 2) fill one workspace to max_steps_per_workspace (default 200)
        ws = first_ws_ids[0]
        steps_ok = 0
        step_refused = None
        t0 = time.perf_counter()
        for i in range(1, 205):
            r = jpost("/tools/jspace_write_step", {"workspace": ws, "text": f"Step {i}: result {i}"})
            b = r["body"] if isinstance(r["body"], dict) else {}
            if r["status"] == 200 and b.get("ok"):
                steps_ok += 1
            else:
                step_refused = {"step_number": i, "status": r["status"], "body": str(b)[:200]}
                break
        rd = jpost("/tools/jspace_read", {"workspace": ws})
        rb = rd["body"] if isinstance(rd["body"], dict) else {}
        step_count = rb.get("step_count") if rb.get("step_count") is not None else len(rb.get("steps") or [])
        res["steps"] = {"written": steps_ok, "next_refused": step_refused,
                        "read_status": rd["status"], "read_step_count": step_count,
                        "seconds": round(time.perf_counter() - t0, 2)}
        log.log("steps: " + json.dumps(res["steps"]))

        # 3) long text cap (8000 chars)
        ws2 = first_ws_ids[1]
        big = "x" * 9000
        r = jpost("/tools/jspace_write_step", {"workspace": ws2, "text": big})
        b = r["body"] if isinstance(r["body"], dict) else {}
        step_obj = b.get("step") if isinstance(b.get("step"), dict) else {}
        saved = step_obj.get("text") or (b.get("text") if isinstance(b.get("text"), str) else "")
        res["long_text"] = {"status": r["status"], "sent_chars": 9000, "saved_chars": len(saved),
                            "truncated_to_8000": len(saved) == 8000}
        log.log("long text: " + json.dumps(res["long_text"]))

        # 4) workspace list
        lst = jpost("/tools/jspace_list", {})
        lb2 = lst["body"] if isinstance(lst["body"], dict) else {}
        res["list"] = {"status": lst["status"], "count": lb2.get("count"),
                       "returned": len(lb2.get("workspaces") or [])}
        log.log("list: " + json.dumps(res["list"]))

        checks = {
            "workspaces_filled_200": opened == 200,
            "next_workspace_refused": refused is not None and refused["open_number"] == 201,
            "steps_filled_200": steps_ok == 200 and (step_count == 200),
            "next_step_refused": step_refused is not None and step_refused["step_number"] == 201,
            "long_text_capped_8000": res["long_text"]["truncated_to_8000"],
            "list_ok": lst["status"] == 200 and res["list"]["count"] == 200,
        }
        res["checks"] = checks
        res["pass"] = all(checks.values())
        res["summary"] = {"pass": res["pass"], "all_pass": res["pass"],
                          "checks_pass": sum(1 for v in checks.values() if v), "checks_total": len(checks)}
        log.log("checks: " + json.dumps(checks))
        log.log(f"JSPACE CAP RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["pass"] = False
        res["summary"] = {"all_pass": False}
        log.log("JSPACE CAP ERROR: " + res["error"])
    finally:
        if svc is not None:
            try:
                res["stop"] = svc.stop()
            except Exception as e:
                res["stop_error"] = str(e)
        res["temp_removed"] = remove_temp(tmp)
        res["live_mem_sha"] = m.sha256(LIVE_MEM)
        res["live_graph_sha"] = m.sha256(LIVE_GRAPH)
        res["finished"] = p.now()
        p.write_json(LOGS / "phase9-part3-opt-jspace-cap.json", res)
        log.log(f"temp removed: {res['temp_removed']}; done {res['finished']}")
        log.close()


def long261k():
    log = p.Tee(LOGS / "phase9-part3-opt-long261k.txt")
    res = {"started": p.now()}
    swap = memory = jspace = None
    tmp = tmpj = None
    try:
        res["live_memory_before"] = {"bytes": LIVE_MEM.stat().st_size, "sha256": m.sha256(LIVE_MEM)}
        res["live_graph_before"] = {"bytes": LIVE_GRAPH.stat().st_size, "sha256": m.sha256(LIVE_GRAPH)}
        p.c.kill_all()
        time.sleep(1.0)
        tmp = m.temp_memory("part3_opt")
        tmpj = temp_jspace("long261k")
        log.log(f"=== Phase 9 Part 3 optional 261k prompt with J-Space live started {p.now()} ===")
        swap = c.Swap(LOGS / "phase9-part3-opt-long261k-swap.log")
        swap.start()
        res["swap_start_s"] = swap.start_s
        res["warm_256k"] = c.timed_load("bubba-4b-256k", 8081, max_tokens=8, prompt="Reply with OK.", timeout=420)
        res["warm_slot_256k"] = c.timed_load("bubba-slot-256k", 8082, max_tokens=8, prompt="Say OK.", timeout=300)
        res["mode_d_baseline"] = p.snapshot()
        log.log(f"Mode D baseline: gpu={res['mode_d_baseline']['gpu']} ram={res['mode_d_baseline']['ram']} "
                f"running={res['mode_d_baseline']['running']}")
        memory = p.memory_service(tmp["cfg"], "phase9-part3-opt-long261k-memory.stdout.log")
        res["memory_start"] = memory.start()
        jspace = p.LocalService("scripts/jspace_service.py", p.JSPACE_URL,
                                "phase9-part3-opt-long261k-jspace.stdout.log", config=tmpj["cfg"])
        res["jspace_start"] = jspace.start()
        log.log(f"memory start {res['memory_start']['start_s']}s; J-Space start {res['jspace_start']['start_s']}s "
                f"(temp data dir, real service)")

        # J-Space live check before the prompt
        o = jpost("/tools/jspace_open", {"task": "phase9 part3 long261k live check"})
        ob = o["body"] if isinstance(o["body"], dict) else {}
        ws = ob.get("workspace")
        wr = jpost("/tools/jspace_write_step", {"workspace": ws, "text": "6 x 7 = 42"})
        jr = jpost("/tools/jspace_read", {"workspace": ws})
        jb = jr["body"] if isinstance(jr["body"], dict) else {}
        res["jspace_before"] = {"open": o["status"], "workspace": ws, "write": wr["status"], "read": jr["status"],
                                "step_count": jb.get("step_count")}
        log.log("J-Space before prompt: " + json.dumps(res["jspace_before"]))

        pre = m.search("What is the launch code?", session="phase9-part3-long-pre", timeout=300, sample=True)
        res["pre_search"] = m.summarize_search(pre, "cedar-42")
        res["pair_state_before_prompt"] = p.snapshot()
        log.log(f"pre-search: status={res['pre_search']['status']} top1={res['pre_search']['top1_hit']} "
                f"device={res['pre_search']['device']} ephemeral={res['pre_search']['ephemeral']} "
                f"timings={res['pre_search']['timings_ms']} elapsed={res['pre_search']['elapsed_s']}s")

        prompt = c.build_prompt_for_ctx(262144, log=log, base=f"http://{p.HOST}:8081", max_tokens=128, margin=1024)
        res["prompt"] = {k: prompt[k] for k in ("n_paras", "template_tokens", "prompt_chars", "target_tokens")}
        log.log(f"prompt built: template_tokens={prompt['template_tokens']} chars={prompt['prompt_chars']}")

        body = {"model": "bubba-4b-256k", "messages": prompt["messages"], "temperature": 0, "seed": 42,
                "max_tokens": 128, "ignore_eos": True, "cache_prompt": False,
                "chat_template_kwargs": {"enable_thinking": False}}
        smp = p.Sampler(interval=0.3)
        smp.start()
        st, resp, el = p.http_request("POST", c.FRONT + "/v1/chat/completions", body, timeout=900)
        smp.stop()
        run = {"http_status": st, "elapsed_s": el, "peak": smp.summary()}
        if st == 200 and isinstance(resp, dict):
            ch = (resp.get("choices") or [{}])[0]
            msg = ch.get("message") or {}
            run.update({"finish_reason": ch.get("finish_reason"), "content": (msg.get("content") or "")[:400],
                        "usage": resp.get("usage"), "timings": resp.get("timings")})
        else:
            run["error"] = str(resp)[:600]
        res["run"] = run
        t = run.get("timings") or {}
        log.log(f"261k run: status={st} wall={el}s peak={run['peak']} usage={json.dumps(run.get('usage'))} "
                f"tok/s={t.get('predicted_per_second')} prompt_tok/s={t.get('prompt_per_second')} "
                f"finish={run.get('finish_reason')}")

        # J-Space live check after the prompt
        o2 = jpost("/tools/jspace_open", {"task": "phase9 part3 long261k live check after prompt"})
        o2b = o2["body"] if isinstance(o2["body"], dict) else {}
        ws2 = o2b.get("workspace")
        wr2 = jpost("/tools/jspace_write_step", {"workspace": ws2, "text": "8 x 8 = 64"})
        jr2 = jpost("/tools/jspace_read", {"workspace": ws2})
        j2b = jr2["body"] if isinstance(jr2["body"], dict) else {}
        res["jspace_after"] = {"open": o2["status"], "workspace": ws2, "write": wr2["status"], "read": jr2["status"],
                               "step_count": j2b.get("step_count")}
        log.log("J-Space after prompt: " + json.dumps(res["jspace_after"]))

        post = m.search("What is the launch code?", session="phase9-part3-long-post", timeout=300, sample=True)
        res["post_search"] = m.summarize_search(post, "cedar-42")
        log.log(f"post-search: status={res['post_search']['status']} top1={res['post_search']['top1_hit']} "
                f"timings={res['post_search']['timings_ms']} elapsed={res['post_search']['elapsed_s']}s")
        res["after_prompt"] = p.snapshot()

        svc_log = LOGS / "phase9-part3-opt-long261k-memory.stdout.log"
        svc_text = svc_log.read_text(encoding="utf-8", errors="replace") if svc_log.exists() else ""
        res["idle_unload_seen"] = "idle for more than" in svc_text

        checks = {
            "prompt_http_200": st == 200,
            "prompt_tokens_near_261k": (run.get("usage") or {}).get("prompt_tokens", 0) >= 260000,
            "jspace_before_ok": res["jspace_before"]["open"] == 200 and res["jspace_before"]["write"] == 200
            and res["jspace_before"]["read"] == 200 and res["jspace_before"]["step_count"] == 1,
            "jspace_after_ok": res["jspace_after"]["open"] == 200 and res["jspace_after"]["write"] == 200
            and res["jspace_after"]["read"] == 200 and res["jspace_after"]["step_count"] == 1,
            "pre_search_top1": res["pre_search"]["top1_hit"],
            "post_search_top1": res["post_search"]["top1_hit"],
        }
        res["checks"] = checks
        res["pass"] = all(checks.values())
        res["summary"] = {"pass": res["pass"], "all_pass": res["pass"],
                          "checks_pass": sum(1 for v in checks.values() if v), "checks_total": len(checks)}
        log.log("checks: " + json.dumps(checks))
        log.log(f"LONG261K RESULT: {'PASS' if res['pass'] else 'FAIL'}")
    except Exception as e:
        res["error"] = f"{type(e).__name__}: {e}"
        res["pass"] = False
        res["summary"] = {"all_pass": False}
        log.log("LONG261K ERROR: " + res["error"])
    finally:
        for name, svc in (("jspace_stop", jspace), ("memory_stop", memory)):
            if svc is not None:
                try:
                    res[name] = svc.stop()
                except Exception as e:
                    res[name + "_error"] = str(e)
        try:
            res["swap_unload"] = c.unload_all() if c.health_ok(8080, 0.5) else None
        except Exception as e:
            res["swap_unload_error"] = str(e)
        try:
            if swap is not None:
                res["swap_stop"] = swap.stop()
        except Exception as e:
            res["swap_stop_error"] = str(e)
        p.c.kill_all()
        time.sleep(1.0)
        if tmp is not None:
            res["temp_memory_removed"] = m.remove_temp(tmp)
        else:
            res["temp_memory_removed"] = False
        if tmpj is not None:
            res["temp_jspace_removed"] = remove_temp(tmpj)
        else:
            res["temp_jspace_removed"] = False
        res["live_memory_after"] = {"bytes": LIVE_MEM.stat().st_size, "sha256": m.sha256(LIVE_MEM)}
        res["live_graph_after"] = {"bytes": LIVE_GRAPH.stat().st_size, "sha256": m.sha256(LIVE_GRAPH)}
        res["live_memory_unchanged"] = res["live_memory_after"]["sha256"] == res["live_memory_before"]["sha256"]
        res["live_graph_unchanged"] = res["live_graph_after"]["sha256"] == res["live_graph_before"]["sha256"]
        res["final"] = {"gpu": c.gpu_mem(), "ram": c.ram_status(),
                        "llama_server": c.llama_server_count(), "llama_swap": c.swap_count()}
        res["finished"] = p.now()
        p.write_json(LOGS / "phase9-part3-opt-long261k.json", res)
        log.log(f"live memory DB unchanged: {res['live_memory_unchanged']}; live graph DB unchanged: {res['live_graph_unchanged']}; "
                f"temp removed: memory={res['temp_memory_removed']} jspace={res['temp_jspace_removed']}; final={res['final']}")
        log.log(f"=== done {res['finished']} ===")
        log.close()


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else ""
    if which == "jspace_cap":
        jspace_cap()
    elif which == "long261k":
        long261k()
    else:
        raise SystemExit("usage: phase9_part3_opt.py jspace_cap|long261k")
