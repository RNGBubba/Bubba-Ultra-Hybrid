#!/usr/bin/env python3
"""Pass 141g test: SkillsLLM live source inside the Skills Marketplace.

Light only: no model load, no GPU run, no real network needed. A fake local
HTTP server stands in for the SkillsLLM search API, so the suite never depends
on their live service. Real website/data is never touched.

Covers:
  - good result mapping (name, owner, description, stars, category, security
    line with lastSecurityCheck date, credit, skillsllm link and repo link);
  - hostile text: control/bidi characters removed, description capped, unsafe
    links dropped, page renders text through textContent (escaped for HTML)
    with no markup or links built from API text;
  - plain empty query never calls the service;
  - limit clamp to 20;
  - HTTP 400, 429 (wait once, retry once, then plain notice; retry once then
    good result), service down, slow and bad JSON notices;
  - 60 second cache hit per query and expiry;
  - curated list still working beside SkillsLLM;
  - no install path for remote skills (read-only module, no local writes, only
    two external-page buttons per card);
  - route GET /api/skills-market/llm-search and its place in the /api list;
  - one slow SkillsLLM call does not block the curated list;
  - front-end card and search behaviour in a Node harness.

Writes logs/pass141g-test.txt and logs/pass141g-test.json.
"""
import http.client
import http.server
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
LOGS = ROOT / "logs"
LOGS.mkdir(exist_ok=True)
TMP = ROOT / "tmp" / f"_pass141g_{os.getpid()}"

import bubba_paths as bp  # noqa: E402
import service_guard as sg  # noqa: E402
import skills_llm_market as sllm  # noqa: E402
import skills_market as skm  # noqa: E402
import website_data_check as wdc  # noqa: E402
import website_service as web  # noqa: E402

OUT_TXT = LOGS / "pass141g-test.txt"
OUT_JSON = LOGS / "pass141g-test.json"
REAL_DATA = ROOT / "website" / "data"
RATE_PHRASE = "SkillsLLM is rate limiting us, try again in a moment"

ROWS = [
    {
        "slug": "scansci-pdf",
        "name": "scansci-pdf",
        "description": "Academic paper search and batch PDF download with citations.",
        "owner": "Rimagination",
        "repoUrl": "https://github.com/Rimagination/scansci-pdf",
        "skillsllmUrl": "https://skillsllm.com/skill/scansci-pdf",
        "stars": 1352,
        "category": "ai-agents",
        "topics": ["pdf", "academic-papers"],
        "securityStatus": "PASSED",
        "lastSecurityCheck": "2026-12-21T11:31:36.641Z",
        "catalogSyncedAt": "2026-12-27T09:54:07.187Z",
    },
    {
        "slug": "pdf-reader-mcp",
        "name": "pdf-reader-mcp",
        "description": "Read PDFs with OCR and page-level citations.",
        "owner": "SylphxAI",
        "repoUrl": "https://github.com/SylphxAI/pdf-reader-mcp",
        "skillsllmUrl": "https://skillsllm.com/skill/pdf-reader-mcp",
        "stars": 935,
        "category": "ai-agents",
        "topics": ["pdf", "ocr"],
        "securityStatus": "PASSED",
        "lastSecurityCheck": "",
        "catalogSyncedAt": "2026-09-21T08:33:11.044Z",
    },
]

HOSTILE_ROWS = [
    {
        "slug": "evil-skill",
        "name": "<img src=x onerror=window.__pwn=1>",
        "description": "<script>window.__pwn=1</script> " + "A" * 400,
        "owner": "<b>bad owner</b>",
        "repoUrl": "javascript:alert(1)",
        "skillsllmUrl": "https://skillsllm.com.evil.example/skill/x",
        "stars": 99999999999,
        "category": "<i>cat</i>",
        "topics": ["<b>t</b>"],
        "securityStatus": "x",
        "lastSecurityCheck": "not-a-date",
        "catalogSyncedAt": "2026-12-27T09:54:07.187Z",
    },
    {
        "slug": "evil-safe",
        "name": "evil-safe",
        "description": "Hostile text \u202e bidi and \x00 control chars " + "B" * 40,
        "owner": "Safe Owner",
        "repoUrl": "http://github.com/Safe/repo",
        "skillsllmUrl": "https://skillsllm.com/skill/evil-safe",
        "stars": 7,
        "category": "tools",
        "topics": ["safe"],
        "securityStatus": "PASSED",
        "lastSecurityCheck": "2026-12-01T00:00:00Z",
        "catalogSyncedAt": "",
    },
    {
        "slug": "evil-safe-2",
        "name": "evil-safe-2",
        "description": "Hostile text two with quoted \"markup\" and 'apostrophe'.",
        "owner": "Safe Owner",
        "repoUrl": "https://github.com/Safe/repo",
        "skillsllmUrl": "https://skillsllm.com/skill/evil-safe-2",
        "stars": 8,
        "category": "tools",
        "topics": ["safe"],
        "securityStatus": "PASSED",
        "lastSecurityCheck": "",
        "catalogSyncedAt": "",
    },
]

NODE_HARNESS_JS = r"""
const fs = require('fs');
const vm = require('vm');
const marketPath = process.argv[2];

class FakeNode {
  constructor(tag) {
    this.tag = tag;
    this.id = '';
    this.className = '';
    this.value = '';
    this.hidden = false;
    this.disabled = false;
    this.children = [];
    this.handlers = {};
    this.props = {};
    this.attrs = {};
    this.classList = { toggle() {}, add() {}, remove() {} };
  }
  appendChild(child) { this.children.push(child); return child; }
  append(...items) { for (const it of items) this.children.push(it); }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] || null; }
  addEventListener(type, fn) { (this.handlers[type] = this.handlers[type] || []).push(fn); }
  focus() {}
  dispatch(type, ev) {
    ev = ev || { preventDefault() {} };
    if (!ev.preventDefault) ev.preventDefault = function () {};
    for (const fn of (this.handlers[type] || [])) fn(ev);
  }
  set textContent(v) {
    this.children = [];
    const s = String(v == null ? '' : v);
    if (s !== '') this.children.push({ tag: '#text', text: s });
  }
  get textContent() {
    return this.children.map((c) => (c.tag === '#text' ? c.text : c.textContent)).join('');
  }
}

function escHtml(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function toHtml(node) {
  if (node.tag === '#text') return escHtml(node.text);
  const attrs = [];
  if (node.id) attrs.push('id="' + escHtml(node.id) + '"');
  if (node.className) attrs.push('class="' + escHtml(node.className) + '"');
  if (node.href) attrs.push('href="' + escHtml(node.href) + '"');
  return '<' + node.tag + (attrs.length ? ' ' + attrs.join(' ') : '') + '>' +
    node.children.map(toHtml).join('') + '</' + node.tag + '>';
}

function walk(node, out) {
  out.push(node);
  for (const c of (node.children || [])) walk(c, out);
  return out;
}

function makeEl(tag, props = {}, ...kids) {
  if (props && Object.prototype.hasOwnProperty.call(props, 'html')) {
    throw new Error('html prop used');
  }
  const node = new FakeNode(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'text') node.textContent = v;
    else if (k.startsWith('on') && typeof v === 'function') {
      node.handlers[k.slice(2)] = node.handlers[k.slice(2)] || [];
      node.handlers[k.slice(2)].push(v);
    } else if (k === 'href' || k === 'id' || k === 'type' || k === 'disabled') {
      node[k] = v;
    } else node.attrs[k] = String(v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    if (kid instanceof FakeNode) node.children.push(kid);
    else node.children.push({ tag: '#text', text: String(kid) });
  }
  return node;
}

function makeElById(id) {
  const node = new FakeNode('div');
  node.id = id;
  if (id.endsWith('-panel-market') || id.endsWith('-panel-computer')) node.hidden = false;
  return node;
}

const elements = {};
for (const id of [
  'mcp-tab-computer', 'mcp-tab-market', 'mcp-panel-computer', 'mcp-panel-market',
  'mcp-market-search', 'mcp-market-clear', 'mcp-market-search-btn', 'mcp-market-refresh',
  'mcp-market-more', 'mcp-market-status', 'mcp-market-results',
  'skills-tab-computer', 'skills-tab-market', 'skills-panel-computer', 'skills-panel-market',
  'skills-market-search', 'skills-market-clear', 'skills-market-search-btn', 'skills-market-web',
  'skills-market-status', 'skills-market-results', 'skills-market-credit',
  'skills-llm-status', 'skills-llm-results'
]) elements[id] = makeElById(id);

const opened = [];
let fetchCalls = [];
let fetchMode = 'ok';
const fetchResponses = [];
const ctx = {
  state: {},
  window: { open(u) { opened.push(String(u || '')); return null; }, addEventListener() {}, location: {} },
  navigator: {},
  Node: FakeNode,
  URLSearchParams: URLSearchParams,
  setTimeout: (fn) => { return 1; },
  clearTimeout() {},
  document: {
    getElementById(id) { return elements[id] || null; },
    addEventListener() {},
    createElement(tag) { return new FakeNode(tag); },
    createTextNode(t) { return { tag: '#text', text: String(t) }; }
  },
  el: makeEl,
  fetchJson: async function (url) {
    fetchCalls.push(String(url));
    if (fetchMode === 'throw') throw new Error('network down');
    return fetchResponses.length ? fetchResponses.shift() : {};
  },
  showToast() {}, fmtBytes() { return ''; }, cwOpenConfirm() {}
};
vm.runInNewContext(fs.readFileSync(marketPath, 'utf8'), ctx, { filename: 'market.js' });
ctx.initMcpMarket();
ctx.initSkillsMarket();
ctx.state.skillsMarket = {
  query: '', skills: [
    { id: 'osw', name: 'osw', title: 'One-line simple answer (osw)', description: 'Plain answer', tags: ['writing'], license: 'MIT', author: 'A', credit: 'C', requires: 'Plain', source_page: 'https://example.org/a', files: [], has_code: false },
    { id: 'improve', name: 'improve', title: 'Improve', description: 'Code review', tags: ['security'], license: 'MIT', author: 'B', credit: 'C', requires: 'Plain', source_page: 'https://example.org/b', files: [], has_code: false },
    { id: 'x', name: 'x', title: 'X', description: 'Other', tags: ['misc'], license: 'MIT', author: 'C', credit: 'C', requires: 'Plain', source_page: 'https://example.org/c', files: [], has_code: false }
  ],
  webSearch: { label: 'Open a public skills directory', url_template: '/search?q={query}' },
  downloaded: [], local: [], builtins: [], loaded: true, confirm: null
};
ctx.renderSkillsMarket();
const out = {};
out.initial = {
  curatedStatus: elements['skills-market-status'].textContent,
  curatedCards: elements['skills-market-results'].children.length,
  llmStatus: elements['skills-llm-status'].textContent,
  fetchCalls: fetchCalls.length
};

/* hostile card from API text: must be plain text, escaped, only two buttons */
const hostile = {
  name: '<img src=x onerror=window.__pwn=1>',
  owner: '<b>bad</b>',
  description: '<script>window.__pwn=1</script>',
  stars: 1234,
  category: '<i>cat</i>',
  security_line: 'SkillsLLM catalog scan: 2026-12-21',
  skillsllm_link: 'https://skillsllm.com/skill/x',
  repo_link: 'https://github.com/o/r'
};
const card = ctx.skillsLlmCard(hostile);
const nodes = walk(card, []);
const html = toHtml(card);
const buttons = nodes.filter((n) => n.tag === 'button');
const anchors = nodes.filter((n) => n.tag === 'a');
const dangerous = nodes.filter((n) => ['img', 'script', 'iframe', 'b', 'i'].indexOf(n.tag) >= 0);
const badProps = nodes.filter((n) => n.props && Object.keys(n.props).indexOf('html') >= 0);
opened.length = 0;
for (const b of buttons) b.dispatch('click');
out.hostileCard = {
  html,
  hasEscapedImg: html.indexOf('&lt;img src=x onerror=window.__pwn=1&gt;') >= 0,
  rawMarkup: html.indexOf('<img') >= 0 || html.indexOf('<script') >= 0,
  buttons: buttons.map((b) => b.textContent),
  anchors: anchors.length,
  dangerous: dangerous.map((n) => n.tag),
  badProps: badProps.length,
  opened: opened.slice(),
  showsName: card.textContent.indexOf('<img src=x onerror=window.__pwn=1>') >= 0,
  showsOwner: card.textContent.indexOf('<b>bad</b>') >= 0,
  showsDesc: card.textContent.indexOf('<script>window.__pwn=1</script>') >= 0,
  showsStars: card.textContent.indexOf('1,234') >= 0,
  showsCat: card.textContent.indexOf('<i>cat</i>') >= 0,
  showsSecurity: card.textContent.indexOf('SkillsLLM catalog scan: 2026-12-21') >= 0
};

/* hostile links make the buttons disabled, never opened */
const hostileLinks = Object.assign({}, hostile, {
  skillsllm_link: 'javascript:alert(1)',
  repo_link: 'https://evil.example/x'
});
const badCard = ctx.skillsLlmCard(hostileLinks);
const badNodes = walk(badCard, []);
const badButtons = badNodes.filter((n) => n.tag === 'button');
opened.length = 0;
for (const b of badButtons) b.dispatch('click');
out.hostileLinks = {
  buttons: badButtons.length,
  disabled: badButtons.map((b) => !!b.disabled),
  opened: opened.slice(),
  anchors: badNodes.filter((n) => n.tag === 'a').length
};

/* search filters curated list and renders SkillsLLM results and notices */
elements['skills-market-search'].value = 'osw';
elements['skills-market-search'].dispatch('input');
out.filteredBeforeFetch = {
  curatedStatus: elements['skills-market-status'].textContent,
  curatedCards: elements['skills-market-results'].children.length,
  llmStatus: elements['skills-llm-status'].textContent
};
fetchResponses.push({ ok: true, results: [hostile], total: 1, notice: '', cached: false });
const loadRes = ctx.skillsLlmLoad('osw');
loadRes.then(() => {
  out.afterLoad = {
    fetchCalls: fetchCalls.slice(),
    llmStatus: elements['skills-llm-status'].textContent,
    llmCards: elements['skills-llm-results'].children.length,
    curatedStatus: elements['skills-market-status'].textContent,
    curatedCards: elements['skills-market-results'].children.length
  };
  fetchResponses.push({ ok: true, results: [], total: 0,
    notice: 'SkillsLLM is rate limiting us, try again in a moment. The curated list still works.', cached: false });
  return ctx.skillsLlmLoad('osw2');
}).then(() => {
  out.afterNotice = {
    llmStatus: elements['skills-llm-status'].textContent,
    llmErrorClass: elements['skills-llm-status'].className.indexOf('is-error') >= 0,
    llmCards: elements['skills-llm-results'].children.length,
    curatedStatus: elements['skills-market-status'].textContent,
    curatedCards: elements['skills-market-results'].children.length
  };
  fetchMode = 'throw';
  return ctx.skillsLlmLoad('osw3');
}).then(() => {
  out.afterThrow = {
    llmStatus: elements['skills-llm-status'].textContent,
    curatedStatus: elements['skills-market-status'].textContent,
    curatedCards: elements['skills-market-results'].children.length
  };
  fetchMode = 'ok';
  const before = fetchCalls.length;
  elements['skills-market-search'].value = 'osw';
  elements['skills-market-search'].dispatch('input');
  elements['skills-market-clear'].dispatch('click');
  out.afterClear = {
    value: elements['skills-market-search'].value,
    curatedStatus: elements['skills-market-status'].textContent,
    curatedCards: elements['skills-market-results'].children.length,
    llmStatus: elements['skills-llm-status'].textContent,
    newFetches: fetchCalls.length - before
  };
  elements['skills-market-search'].value = 'improve';
  elements['skills-market-search'].dispatch('input');
  elements['skills-market-search'].dispatch('keydown', { key: 'Escape' });
  out.afterEscape = {
    value: elements['skills-market-search'].value,
    curatedStatus: elements['skills-market-status'].textContent,
    curatedCards: elements['skills-market-results'].children.length,
    llmStatus: elements['skills-llm-status'].textContent
  };
  elements['skills-market-search'].value = '';
  elements['skills-market-search'].dispatch('input');
  out.emptyQueryNoFetch = {
    llmStatus: elements['skills-llm-status'].textContent,
    fetchCalls: fetchCalls.length
  };
  console.log(JSON.stringify(out));
}).catch((e) => {
  out.error = String(e && e.stack || e);
  console.log(JSON.stringify(out));
  process.exitCode = 1;
});
"""


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def ck(checks, name, cond, detail=None):
    checks[name] = bool(cond)
    line = ("[PASS] " if cond else "[FAIL] ") + name
    if detail is not None and not cond:
        line += " :: " + str(detail)[:700]
    print(line, flush=True)


def pick_port():
    for _ in range(40):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        if not (8080 <= port <= 8089):
            return port
    raise RuntimeError("could not pick a free test port outside 8080-8089")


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


class FakeSkillsLlm(http.server.BaseHTTPRequestHandler):
    rows = []
    calls = []
    mode = "ok"
    fail_left = 0
    slow_sleep = 1.0
    lock = threading.Lock()

    def log_message(self, *args):
        return

    @classmethod
    def reset(cls, rows=None, mode="ok", fail_left=0):
        with cls.lock:
            cls.rows = list(rows or [])
            cls.calls = []
            cls.mode = mode
            cls.fail_left = fail_left

    def _send(self, code, obj, extra_headers=None):
        raw = obj.encode("utf-8") if isinstance(obj, str) else json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(raw)
        except Exception:
            pass

    def do_GET(self):
        parsed = urlsplit(self.path)
        qs = {k: v[-1] for k, v in parse_qs(parsed.query, keep_blank_values=True).items()}
        with type(self).lock:
            type(self).calls.append({"path": parsed.path, "q": qs.get("q", ""),
                                     "limit": qs.get("limit", ""), "raw": self.path})
            mode = type(self).mode
            rows = list(type(self).rows)
            first_429 = False
            if mode == "429_once" and type(self).fail_left > 0:
                type(self).fail_left -= 1
                first_429 = True
        if parsed.path != "/api/v1/search":
            self._send(404, {"error": "not found"})
            return
        q = str(qs.get("q") or "").strip()
        raw_limit = str(qs.get("limit") or "")
        try:
            limit = int(raw_limit)
        except ValueError:
            limit = -1
        if not q or limit < 1 or limit > 20:
            self._send(400, {"error": "Invalid query, category or limit"})
            return
        if mode == "400":
            self._send(400, {"error": "Invalid query, category or limit"})
            return
        if mode == "down":
            self._send(503, {"error": "down"})
            return
        if mode == "badjson":
            self._send(200, "{not json at all")
            return
        if mode == "429" or first_429:
            self._send(429, {"error": "Too many requests", "retry_after": 0},
                       {"Retry-After": "0"})
            return
        if mode == "slow":
            time.sleep(type(self).slow_sleep)
        needle = q.lower()
        page = []
        for r in rows:
            hay = " ".join([str(r.get("slug") or ""), str(r.get("name") or ""),
                            str(r.get("description") or ""),
                            " ".join(str(t) for t in (r.get("topics") or []))]).lower()
            if needle in hay:
                page.append(r)
        page = page[:limit]
        self._send(200, {"snapshotUpdatedAt": "2026-12-28T06:25:02.375Z", "skills": page})


class SeqOpener:
    def __init__(self, items):
        self.items = list(items)
        self.urls = []
        self.calls = 0

    def __call__(self, url):
        self.urls.append(url)
        self.calls += 1
        item = self.items.pop(0) if len(self.items) > 1 else self.items[0]
        if isinstance(item, BaseException):
            raise item
        return item


def http_error(url, code, body=b"", headers=None):
    return HTTPError(url, code, f"HTTP {code}", headers or {}, io.BytesIO(body))


def make_market(data_dir, base, **settings):
    cfg = {"skillsllm_url": base, "skillsllm_timeout_s": 5, "skillsllm_retry_429_s": 0.0,
           "skillsllm_cache_ttl_s": 60}
    cfg.update(settings)
    return sllm.SkillsLlmMarket(ROOT, TMP / data_dir, settings=cfg, log=lambda m: None)


def parse_url(url):
    p = urlsplit(url)
    return p, {k: v[-1] for k, v in parse_qs(p.query, keep_blank_values=True).items()}


def main():
    lines = []
    checks = {}

    def log(s):
        lines.append(str(s))
        print(s, flush=True)

    res = {"passed": 0, "total": 0, "started": now(), "checks": checks}
    log(f"=== Pass 141g test started {res['started']} ===")
    servers = []
    svc = None
    try:
        if TMP.exists():
            shutil.rmtree(TMP, ignore_errors=True)
        TMP.mkdir(parents=True, exist_ok=True)
        before_real = wdc.snapshot_hash(wdc.snapshot(REAL_DATA))

        llm_port = pick_port()
        FakeSkillsLlm.reset(ROWS, "ok")
        llm_srv = sg.LocalHTTPServer(("127.0.0.1", llm_port), FakeSkillsLlm)
        llm_srv.daemon_threads = True
        threading.Thread(target=llm_srv.serve_forever, kwargs={"poll_interval": 0.05},
                         daemon=True).start()
        servers.append(llm_srv)
        LLM_BASE = f"http://127.0.0.1:{llm_port}"

        # ---------- A. module: mapping, empty query, limit clamp ----------
        FakeSkillsLlm.reset(ROWS, "ok")
        m1 = make_market("u1", LLM_BASE)
        r1 = m1.search("pdf", 20)
        rec0 = (r1.get("results") or [{}])[0]
        rec1 = (r1.get("results") or [{}, {}])[1] if len(r1.get("results") or []) > 1 else {}
        ck(checks, "mapping_good_result",
           r1.get("ok") is True and r1.get("upstream_ok") is True and r1.get("cached") is False
           and r1.get("snapshot") == "2026-12-28T06:25:02.375Z"
           and r1.get("total") == 2 and len(r1.get("results") or []) == 2
           and rec0.get("id") == "skillsllm:scansci-pdf"
           and rec0.get("source") == "skillsllm"
           and rec0.get("name") == "scansci-pdf" and rec0.get("owner") == "Rimagination"
           and "PDF" in rec0.get("description", "")
           and rec0.get("stars") == 1352 and rec0.get("category") == "ai-agents"
           and rec0.get("security_line") == "SkillsLLM catalog scan: 2026-12-21"
           and rec0.get("last_security_check") == "2026-12-21"
           and rec0.get("skillsllm_link") == "https://skillsllm.com/skill/scansci-pdf"
           and rec0.get("repo_link") == "https://github.com/Rimagination/scansci-pdf"
           and rec0.get("never_installs") is True and rec0.get("never_runs") is True
           and rec1.get("security_line") == "SkillsLLM catalog scan"
           and r1.get("credit") == "Skill data from SkillsLLM"
           and r1.get("site_url") == "https://skillsllm.com"
           and "Nothing is downloaded, installed or run here" in r1.get("install_note", "")
           and r1.get("empty") is False,
           {"status": r1.get("error"), "rec0": rec0, "rec1": rec1})

        FakeSkillsLlm.reset(ROWS, "ok")
        m_empty = make_market("u_empty", LLM_BASE)
        e1 = m_empty.search("")
        e2 = m_empty.search("   ")
        e3 = m_empty.search("\t\n ")
        ck(checks, "empty_query_no_service_call",
           e1.get("ok") is True and e1.get("empty") is True and e1.get("results") == []
           and e2.get("empty") is True and e2.get("results") == []
           and e3.get("empty") is True and e3.get("results") == []
           and e1.get("notice") == "" and e2.get("notice") == ""
           and len(FakeSkillsLlm.calls) == 0,
           {"calls": len(FakeSkillsLlm.calls), "e1": e1})

        FakeSkillsLlm.reset(ROWS, "ok")
        lim_cases = [(50, 20), (100, 20), (20, 20), (7, 7), (0, 1), (-5, 1), ("abc", 20)]
        lim_ok = True
        lim_detail = []
        for ask, want in lim_cases:
            m_lim = make_market("u_lim", LLM_BASE)
            got = m_lim.search("pdf", ask)
            call = FakeSkillsLlm.calls[-1] if FakeSkillsLlm.calls else {}
            p, params = parse_url(call.get("raw", ""))
            ok = (got.get("limit") == want and params.get("limit") == str(want)
                  and got.get("ok") is True)
            lim_detail.append({"ask": ask, "want": want, "got": got.get("limit"),
                               "upstream": params.get("limit"), "ok": ok})
            lim_ok = lim_ok and ok
        ck(checks, "limit_clamp_to_20", lim_ok, lim_detail)

        # ---------- B. HTTP errors, 429 policy, cache ----------
        FakeSkillsLlm.reset(ROWS, "400")
        m400 = make_market("u400", LLM_BASE)
        r400 = m400.search("pdf", 20)
        ck(checks, "upstream_400_handled_plainly",
           r400.get("ok") is True and r400.get("upstream_ok") is False
           and r400.get("results") == [] and r400.get("error") == "HTTP 400"
           and r400.get("notice") == sllm.BAD_QUERY_NOTICE
           and "curated list still works" in r400.get("notice", "")
           and len(FakeSkillsLlm.calls) == 1,
           {"r": r400, "calls": len(FakeSkillsLlm.calls)})

        FakeSkillsLlm.reset(ROWS, "429")
        m429 = make_market("u429", LLM_BASE, skillsllm_retry_429_s=0.25)
        t0 = time.monotonic()
        r429 = m429.search("pdf", 20)
        elapsed = time.monotonic() - t0
        ck(checks, "rate_limit_waits_once_retries_once_then_notice",
           r429.get("ok") is True and r429.get("rate_limited") is True
           and r429.get("upstream_ok") is False and r429.get("results") == []
           and r429.get("error") == "HTTP 429"
           and RATE_PHRASE in r429.get("notice", "")
           and len(FakeSkillsLlm.calls) == 2,
           {"r": r429, "calls": len(FakeSkillsLlm.calls), "elapsed": elapsed})

        FakeSkillsLlm.reset(ROWS, "429_once", fail_left=1)
        m429ok = make_market("u429ok", LLM_BASE)
        r429ok = m429ok.search("pdf", 20)
        ck(checks, "rate_limit_retry_once_then_good_result",
           r429ok.get("ok") is True and r429ok.get("rate_limited") is False
           and r429ok.get("upstream_ok") is True and r429ok.get("retried_after_429") is True
           and len(r429ok.get("results") or []) == 2
           and len(FakeSkillsLlm.calls) == 2,
           {"r": r429ok, "calls": len(FakeSkillsLlm.calls)})

        sleeps = []
        u = "https://discover.skillsllm.com/api/v1/search?q=pdf&limit=20"
        opener = SeqOpener([http_error(u, 429), http_error(u, 429)])
        m_sleep = sllm.SkillsLlmMarket(ROOT, TMP / "u_sleep",
                                       settings={"skillsllm_retry_429_s": 0.5, "skillsllm_timeout_s": 5},
                                       log=lambda m: None, opener=opener, sleep=sleeps.append)
        r_sleep = m_sleep.search("pdf", 20)
        ck(checks, "rate_limit_wait_once_and_retry_once_exact",
           sleeps == [0.5] and len(opener.urls) == 2
           and RATE_PHRASE in r_sleep.get("notice", "")
           and r_sleep.get("rate_limited") is True,
           {"sleeps": sleeps, "urls": len(opener.urls), "notice": r_sleep.get("notice")})

        FakeSkillsLlm.reset(ROWS, "ok")
        clock = [1000.0]
        m_cache = sllm.SkillsLlmMarket(ROOT, TMP / "u_cache",
                                       settings={"skillsllm_url": LLM_BASE, "skillsllm_cache_ttl_s": 60},
                                       log=lambda m: None, clock=lambda: clock[0])
        c_first = m_cache.search("pdf", 20)
        c_second = m_cache.search("pdf", 20)
        calls_after_two = len(FakeSkillsLlm.calls)
        clock[0] += 30.0
        c_third = m_cache.search("pdf", 20)
        calls_after_three = len(FakeSkillsLlm.calls)
        c_other = m_cache.search("ocr", 20)
        calls_other = len(FakeSkillsLlm.calls)
        clock[0] += 61.0
        c_expired = m_cache.search("pdf", 20)
        calls_after_expire = len(FakeSkillsLlm.calls)
        ck(checks, "cache_hit_per_query_for_60_seconds",
           c_first.get("cached") is False and c_second.get("cached") is True
           and c_second.get("cache_age_s") == 0
           and c_third.get("cached") is True and c_third.get("cache_age_s") == 30
           and calls_after_two == 1 and calls_after_three == 1
           and len(c_third.get("results") or []) == 2
           and c_other.get("cached") is False and calls_other == 2
           and c_expired.get("cached") is False and calls_after_expire == 3,
           {"first": c_first.get("cached"), "second": c_second.get("cached"),
            "third": c_third.get("cache_age_s"), "calls2": calls_after_two,
            "calls3": calls_after_three, "other": c_other.get("cached"),
            "expired": c_expired.get("cached"), "calls_exp": calls_after_expire})

        FakeSkillsLlm.reset(ROWS, "down")
        m_down = make_market("u_down", LLM_BASE)
        r_down = m_down.search("pdf", 20)
        FakeSkillsLlm.reset(ROWS, "badjson")
        m_bad = make_market("u_bad", LLM_BASE)
        r_bad = m_bad.search("pdf", 20)
        opener_slow = SeqOpener([TimeoutError("timed out")])
        m_slow = sllm.SkillsLlmMarket(ROOT, TMP / "u_slow",
                                      settings={"skillsllm_timeout_s": 0.1, "skillsllm_retry_429_s": 0.0},
                                      log=lambda m: None, opener=opener_slow, clock=lambda: 1.0)
        r_slow = m_slow.search("pdf", 20)
        ck(checks, "service_down_slow_bad_answer_notices",
           r_down.get("ok") is True and r_down.get("upstream_ok") is False
           and r_down.get("results") == [] and r_down.get("notice") == sllm.DOWN_NOTICE
           and "not reachable" in r_down.get("notice", "")
           and r_down.get("error") == "HTTP 503"
           and r_bad.get("ok") is True and r_bad.get("results") == []
           and r_bad.get("notice") == sllm.BAD_ANSWER_NOTICE
           and r_slow.get("ok") is True and r_slow.get("results") == []
           and r_slow.get("notice") == sllm.SLOW_NOTICE
           and "too long" in r_slow.get("notice", "")
           and all("curated list still works" in x.get("notice", "")
                   for x in (r_down, r_bad, r_slow)),
           {"down": r_down.get("notice"), "bad": r_bad.get("notice"),
            "slow": r_slow.get("notice")})

        # ---------- C. hostile text and unsafe links ----------
        FakeSkillsLlm.reset(HOSTILE_ROWS, "hostile")
        m_host = make_market("u_host", LLM_BASE)
        r_host = m_host.search("evil", 20)
        hrows = r_host.get("results") or []
        h0 = hrows[0] if hrows else {}
        h1 = hrows[1] if len(hrows) > 1 else {}
        h2 = hrows[2] if len(hrows) > 2 else {}
        blob = json.dumps(r_host, ensure_ascii=False)
        ck(checks, "hostile_text_cleaned_capped_and_unsafe_links_dropped",
           len(hrows) == 3
           and h0.get("name") == "<img src=x onerror=window.__pwn=1>"
           and h0.get("owner") == "<b>bad owner</b>"
           and len(h0.get("description", "")) <= sllm.MAX_DESCRIPTION_CHARS
           and h0.get("description", "").endswith("...")
           and h0.get("stars") == 10_000_000
           and h0.get("skillsllm_link") == "" and h0.get("repo_link") == ""
           and h0.get("security_line") == "SkillsLLM catalog scan"
           and h1.get("skillsllm_link") == "https://skillsllm.com/skill/evil-safe"
           and h1.get("repo_link") == ""
           and "\u202e" not in h1.get("description", "")
           and "\x00" not in h1.get("description", "")
           and h2.get("repo_link") == "https://github.com/Safe/repo"
           and "javascript:" not in blob and "evil.example" not in blob
           and all(k not in h0 for k in ("files", "download_url", "install", "raw_files")),
           {"h0": h0, "h1": h1, "h2": h2})

        # ---------- D. no install path / source rules ----------
        llm_src = (SCRIPTS / "skills_llm_market.py").read_text(encoding="utf-8")
        open_wo_urlopen = llm_src.replace("urlopen(", "")
        ck(checks, "module_read_only_no_install_or_file_writes",
           "subprocess" not in llm_src and "os.system" not in llm_src
           and "Popen" not in llm_src and "eval(" not in llm_src
           and "exec(" not in llm_src and "shutil" not in llm_src
           and "skills-downloaded" not in llm_src and "downloaded.json" not in llm_src
           and "staging" not in llm_src and "urlretrieve" not in llm_src
           and not re.search(r"(?<![A-Za-z_])open\s*\(", open_wo_urlopen)
           and "import os" not in llm_src and "write_text" not in llm_src
           and "write_bytes" not in llm_src,
           {"file_open": re.findall(r".{0,20}(?<![A-Za-z_])open\s*\(.{0,20}", open_wo_urlopen)})

        # ---------- E. UI markers ----------
        html = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
        market_js = (ROOT / "website" / "market.js").read_text(encoding="utf-8")
        css = (ROOT / "website" / "styles.css").read_text(encoding="utf-8")
        svc_src = (SCRIPTS / "website_service.py").read_text(encoding="utf-8")
        ck(checks, "ui_two_subsections_counts_credit_buttons_css",
           all(x in html for x in (
               'id="skills-curated-section"', 'id="skills-llm-section"',
               'id="skills-market-results"', 'id="skills-market-status"',
               'id="skills-llm-results"', 'id="skills-llm-status"',
               'id="skills-llm-credit"', 'id="skills-market-clear"',
               'id="skills-market-search"', 'id="skills-market-search-btn"',
               '>Curated list:</span>', '>SkillsLLM:</span>',
               'Skill data from <a href="https://skillsllm.com"'))
           and all(x in market_js for x in (
               "function skillsLlmCard(", "function renderSkillsLlm(",
               "function skillsLlmLoad(", "function skillsLlmScheduleSearch(",
               "function skillsMarketSearchNow(", "/api/skills-market/llm-search",
               "Open SkillsLLM listing", "Open GitHub repo",
               "SkillsLLM catalog scan", "You finish the install on the site",
               "marketFilterList(st.skills, st.query)"))
           and "innerHTML" not in market_js and "html:" not in market_js
           and "marketFilterList(st.skills, st.query)" in market_js
           and ".market-count-for {" in css
           and "#skills-llm-results { max-height: 520px; max-height: min(60vh, 520px); overflow-y: auto; overflow-x: hidden;" in css
           and "#skills-market-results, #mcp-market-results { max-height: 520px; max-height: min(60vh, 520px); overflow-y: auto;" in css
           and 'path == "/api/skills-market/llm-search"' in svc_src
           and '"/api/skills-market/llm-search"' in svc_src
           and "def skills_market_llm_search(" in svc_src,
           None)

        # ---------- F. Node harness: card, escaping, search, clear, escape ----------
        node_exe = shutil.which("node")
        harness = TMP / "llm_harness.js"
        harness.write_text(NODE_HARNESS_JS, encoding="utf-8")
        node_got, node_err = {}, ""
        if node_exe:
            try:
                proc = subprocess.run([node_exe, str(harness), str(ROOT / "website" / "market.js")],
                                      capture_output=True, text=True, timeout=30)
                node_err = (proc.stderr or "")[:500]
                if proc.stdout.strip():
                    node_got = json.loads(proc.stdout.strip().splitlines()[-1])
            except Exception as e:
                node_err = f"{type(e).__name__}: {e}"
        hc = node_got.get("hostileCard") or {}
        hl = node_got.get("hostileLinks") or {}
        ck(checks, "frontend_hostile_card_escaped_text_only_two_buttons",
           hc.get("hasEscapedImg") is True and hc.get("rawMarkup") is False
           and hc.get("buttons") == ["Open SkillsLLM listing", "Open GitHub repo"]
           and hc.get("anchors") == 0 and hc.get("dangerous") == []
           and hc.get("badProps") == 0
           and hc.get("opened") == ["https://skillsllm.com/skill/x", "https://github.com/o/r"]
           and hc.get("showsName") is True and hc.get("showsOwner") is True
           and hc.get("showsDesc") is True and hc.get("showsStars") is True
           and hc.get("showsCat") is True and hc.get("showsSecurity") is True
           and hl.get("buttons") == 2 and hl.get("disabled") == [True, True]
           and hl.get("opened") == [] and hl.get("anchors") == 0,
           {"node_err": node_err, "got": node_got})

        ini = node_got.get("initial") or {}
        filt = node_got.get("filteredBeforeFetch") or {}
        after = node_got.get("afterLoad") or {}
        notice = node_got.get("afterNotice") or {}
        thrown = node_got.get("afterThrow") or {}
        cleared = node_got.get("afterClear") or {}
        escaped = node_got.get("afterEscape") or {}
        empty = node_got.get("emptyQueryNoFetch") or {}
        ck(checks, "frontend_search_filters_both_lists_and_counts_per_list",
           ini.get("curatedStatus") == "3 of 3 result(s)." and ini.get("curatedCards") == 3
           and ini.get("llmStatus") == "Type a keyword to search SkillsLLM."
           and ini.get("fetchCalls") == 0
           and filt.get("curatedStatus") == "1 of 3 result(s)." and filt.get("curatedCards") == 1
           and filt.get("llmStatus") == "Searching SkillsLLM..."
           and after.get("fetchCalls") == ["/api/skills-market/llm-search?q=osw&limit=20"]
           and after.get("llmStatus") == "1 result(s)." and after.get("llmCards") == 1
           and after.get("curatedStatus") == "1 of 3 result(s)."
           and after.get("curatedCards") == 1
           and notice.get("llmStatus", "").startswith(RATE_PHRASE)
           and notice.get("llmErrorClass") is True and notice.get("llmCards") == 1
           and notice.get("curatedStatus") == "1 of 3 result(s)."
           and notice.get("curatedCards") == 1
           and "network down" in thrown.get("llmStatus", "")
           and thrown.get("curatedCards") == 1
           and cleared.get("value") == "" and cleared.get("curatedStatus") == "3 of 3 result(s)."
           and cleared.get("curatedCards") == 3
           and cleared.get("llmStatus") == "Type a keyword to search SkillsLLM."
           and cleared.get("newFetches") == 0
           and escaped.get("value") == "" and escaped.get("curatedStatus") == "3 of 3 result(s)."
           and escaped.get("curatedCards") == 3
           and escaped.get("llmStatus") == "Type a keyword to search SkillsLLM."
           and empty.get("llmStatus") == "Type a keyword to search SkillsLLM."
           and empty.get("fetchCalls") == 3,
           {"node_err": node_err, "got": node_got})

        # ---------- G. website routes against the fake local SkillsLLM ----------
        TEST_CFG = TMP / "config"
        TEST_CFG.mkdir(parents=True, exist_ok=True)
        for p in sorted(bp.CONFIG.glob("*.json")):
            if p.name != "serving-auth.json":
                shutil.copy2(p, TEST_CFG / p.name)
        FakeSkillsLlm.reset(ROWS, "ok")
        port = pick_port()
        cfg_src = json.loads((TEST_CFG / "website.json").read_text(encoding="utf-8"))
        cfg_src["service"]["port"] = port
        cfg_src["service"]["data_dir"] = str(TMP / "web_data")
        cfg_src["service"]["log_file"] = str(TMP / "website.log")
        cfg_src["service"]["request_log"] = str(TMP / "requests.jsonl")
        cfg_src["marketplace"] = {
            "registry_url": "http://127.0.0.1:1", "mcphq_url": "http://127.0.0.1:1/never",
            "retries": 0, "cache_ttl_s": 3600,
            "skillsllm_url": LLM_BASE, "skillsllm_timeout_s": 5,
            "skillsllm_retry_429_s": 0.0, "skillsllm_cache_ttl_s": 60,
        }
        cfg_path = TEST_CFG / "website.json"
        cfg_path.write_text(json.dumps(cfg_src, indent=2), encoding="utf-8")
        (TMP / "web_data").mkdir(parents=True, exist_ok=True)
        svc = web.WebsiteService(cfg_path, port=port, data_dir=str(TMP / "web_data"),
                                 log_file=str(TMP / "website.log"),
                                 request_log=str(TMP / "requests.jsonl"),
                                 pid_file=str(TMP / "pids.json"),
                                 children_file=str(TMP / "children.json"),
                                 site_kill_log=str(TMP / "kill.log"))
        srv_web = sg.LocalHTTPServer(("127.0.0.1", port), web.make_handler(svc))
        srv_web.daemon_threads = True
        threading.Thread(target=srv_web.serve_forever, kwargs={"poll_interval": 0.05},
                         daemon=True).start()
        servers.append(srv_web)
        time.sleep(0.1)
        c = Client(port)

        st, resp = c.req("GET", "/api/skills-market/llm-search?q=pdf&limit=50")
        first = resp.get("results", [{}])[0] if isinstance(resp, dict) else {}
        last_call = FakeSkillsLlm.calls[-1] if FakeSkillsLlm.calls else {}
        ck(checks, "route_llm_search_maps_fake_result_and_clamps_limit",
           st == 200 and resp.get("ok") is True and resp.get("limit") == 20
           and last_call.get("limit") == "20" and last_call.get("q") == "pdf"
           and len(resp.get("results") or []) == 2
           and resp.get("cached") is False
           and resp.get("notice") == ""
           and first.get("name") == "scansci-pdf" and first.get("owner") == "Rimagination"
           and first.get("stars") == 1352 and first.get("category") == "ai-agents"
           and first.get("security_line") == "SkillsLLM catalog scan: 2026-12-21"
           and first.get("skillsllm_link") == "https://skillsllm.com/skill/scansci-pdf"
           and first.get("repo_link") == "https://github.com/Rimagination/scansci-pdf"
           and resp.get("credit") == "Skill data from SkillsLLM"
           and resp.get("never_installs") is True and resp.get("never_runs") is True,
           {"status": st, "resp": resp, "call": last_call})
        calls_after_first = len(FakeSkillsLlm.calls)

        st2, resp2 = c.req("GET", "/api/skills-market/llm-search?q=pdf&limit=20")
        ck(checks, "route_llm_search_cache_hit",
           st2 == 200 and resp2.get("ok") is True and resp2.get("cached") is True
           and len(resp2.get("results") or []) == 2
           and len(FakeSkillsLlm.calls) == calls_after_first,
           {"status": st2, "cached": resp2.get("cached"),
            "calls": len(FakeSkillsLlm.calls), "before": calls_after_first})

        st_e1, resp_e1 = c.req("GET", "/api/skills-market/llm-search?q=")
        st_e2, resp_e2 = c.req("GET", "/api/skills-market/llm-search?q=%20%20")
        st_e3, resp_e3 = c.req("GET", "/api/skills-market/llm-search")
        ck(checks, "route_llm_search_empty_query_no_service_call",
           st_e1 == 200 and resp_e1.get("ok") is True and resp_e1.get("empty") is True
           and resp_e1.get("results") == []
           and st_e2 == 200 and resp_e2.get("empty") is True and resp_e2.get("results") == []
           and st_e3 == 200 and resp_e3.get("empty") is True and resp_e3.get("results") == []
           and len(FakeSkillsLlm.calls) == calls_after_first,
           {"statuses": [st_e1, st_e2, st_e3], "calls": len(FakeSkillsLlm.calls)})

        st_doc, docs = c.req("GET", "/api")
        ck(checks, "route_listed_in_api_endpoints",
           st_doc == 200 and "/api/skills-market/llm-search" in (docs.get("endpoints") or []),
           {"status": st_doc})

        FakeSkillsLlm.reset(HOSTILE_ROWS, "hostile")
        st_h, resp_h = c.req("GET", "/api/skills-market/llm-search?q=evil&limit=20")
        hh = resp_h.get("results") or []
        hb = json.dumps(resp_h, ensure_ascii=False)
        ck(checks, "route_llm_search_hostile_text_and_links",
           st_h == 200 and resp_h.get("ok") is True and len(hh) == 3
           and hh[0].get("name") == "<img src=x onerror=window.__pwn=1>"
           and len(hh[0].get("description", "")) <= sllm.MAX_DESCRIPTION_CHARS
           and hh[0].get("skillsllm_link") == "" and hh[0].get("repo_link") == ""
           and hh[1].get("repo_link") == "" and hh[1].get("skillsllm_link") == "https://skillsllm.com/skill/evil-safe"
           and hh[2].get("repo_link") == "https://github.com/Safe/repo"
           and "javascript:" not in hb and "evil.example" not in hb,
           {"status": st_h, "hh": hh[:2]})

        FakeSkillsLlm.reset(ROWS, "400")
        st_400, r_400 = c.req("GET", "/api/skills-market/llm-search?q=pdf400")
        calls_400 = len(FakeSkillsLlm.calls)
        FakeSkillsLlm.reset(ROWS, "429")
        st_429, r_429 = c.req("GET", "/api/skills-market/llm-search?q=pdf429")
        calls_429 = len(FakeSkillsLlm.calls)
        FakeSkillsLlm.reset(ROWS, "429_once", fail_left=1)
        st_429ok, r_429ok = c.req("GET", "/api/skills-market/llm-search?q=pd")
        calls_429ok = len(FakeSkillsLlm.calls)
        FakeSkillsLlm.reset(ROWS, "down")
        st_down, r_down = c.req("GET", "/api/skills-market/llm-search?q=pdfdown")
        FakeSkillsLlm.reset(ROWS, "badjson")
        st_bad, r_bad = c.req("GET", "/api/skills-market/llm-search?q=pdfbad")
        ck(checks, "route_llm_search_400_429_down_notices",
           st_400 == 200 and r_400.get("upstream_ok") is False
           and r_400.get("error") == "HTTP 400" and r_400.get("notice") == sllm.BAD_QUERY_NOTICE
           and calls_400 == 1
           and st_429 == 200 and r_429.get("rate_limited") is True
           and RATE_PHRASE in r_429.get("notice", "") and r_429.get("results") == []
           and calls_429 == 2
           and st_429ok == 200 and len(r_429ok.get("results") or []) == 2
           and calls_429ok == 2 and r_429ok.get("retried_after_429") is True
           and st_down == 200 and r_down.get("notice") == sllm.DOWN_NOTICE
           and r_down.get("upstream_ok") is False
           and st_bad == 200 and r_bad.get("notice") == sllm.BAD_ANSWER_NOTICE,
           {"s400": (st_400, r_400), "s429": (st_429, r_429),
            "calls": [calls_400, calls_429, calls_429ok],
            "sdown": (st_down, r_down), "sbad": (st_bad, r_bad)})

        # Curated list still works beside SkillsLLM, before and after the warnings.
        st_cat, cat_r = c.req("GET", "/api/skills-market/catalogue?q=")
        st_cat2, cat_r2 = c.req("GET", "/api/skills-market/catalogue?q=diagram")
        ck(checks, "curated_list_still_works_after_llm_calls",
           st_cat == 200 and cat_r.get("ok") is True and cat_r.get("offline") is True
           and len(cat_r.get("skills") or []) == 5 and cat_r.get("total") == 5
           and cat_r.get("web_search", {}).get("label") == "Open a public skills directory"
           and st_cat2 == 200 and [s.get("id") for s in cat_r2.get("skills") or []] == ["sdo"]
           and cat_r.get("never_uploaded") is True,
           {"cat": st_cat, "n": len(cat_r.get("skills") or []),
            "diagram": [s.get("id") for s in cat_r2.get("skills") or []]})

        # No install path: route calls wrote nothing into the temp skills folders.
        web_data = TMP / "web_data"
        ck(checks, "route_llm_search_no_install_path_or_local_writes",
           not (web_data / "skills-downloaded").exists()
           and not (web_data / "marketplace" / "downloaded.json").exists()
           and not (web_data / "marketplace" / "staging").exists()
           and "install" not in (resp.get("results") or [{}])[0]
           and "files" not in (resp.get("results") or [{}])[0]
           and all(r.get("never_installs") is True and r.get("never_runs") is True
                   for r in (resp.get("results") or [])),
           {"skills_downloaded": (web_data / "skills-downloaded").exists(),
            "downloaded": (web_data / "marketplace" / "downloaded.json").exists()})

        # One slow SkillsLLM call must not block the curated list.
        FakeSkillsLlm.reset(ROWS, "slow")
        slow_out = {}

        def slow_call():
            t0 = time.monotonic()
            slow_out["status"], slow_out["resp"] = c.req(
                "GET", "/api/skills-market/llm-search?q=scansci", timeout=20)
            slow_out["elapsed"] = time.monotonic() - t0

        th = threading.Thread(target=slow_call, daemon=True)
        th.start()
        time.sleep(0.15)
        t_cat = time.monotonic()
        st_cat3, cat_r3 = c.req("GET", "/api/skills-market/catalogue?q=osw")
        cat_elapsed = time.monotonic() - t_cat
        th.join(timeout=10)
        ck(checks, "slow_llm_does_not_block_curated_list",
           st_cat3 == 200 and cat_r3.get("ok") is True
           and [s.get("id") for s in cat_r3.get("skills") or []] == ["osw"]
           and cat_elapsed < 0.6
           and slow_out.get("status") == 200
           and len((slow_out.get("resp") or {}).get("results") or []) == 1
           and slow_out.get("elapsed", 0) >= FakeSkillsLlm.slow_sleep - 0.1,
           {"cat_elapsed": cat_elapsed, "slow_out": {k: slow_out.get(k) for k in ("status", "elapsed")}})

        ck(checks, "real_website_data_untouched",
           wdc.snapshot_hash(wdc.snapshot(REAL_DATA)) == before_real
           and not wdc.scan_test_sources(ROOT),
           {"scan": wdc.scan_test_sources(ROOT)})

        passed = sum(1 for v in checks.values() if v)
        res.update({"passed": passed, "total": len(checks),
                    "result": "PASS" if passed == len(checks) else "FAIL", "finished": now()})
        lines.append(f"checks passed {passed}/{len(checks)}")
    except Exception as e:
        res.update({"result": "FAIL", "error": f"{type(e).__name__}: {e}",
                    "traceback": traceback.format_exc()})
        log("ERROR: " + res["error"])
        log(res["traceback"])
        passed = sum(1 for v in checks.values() if v)
        res.update({"passed": passed, "total": len(checks)})
    finally:
        try:
            if svc is not None:
                svc.missions.shutdown()
        except Exception:
            pass
        for srv in servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        time.sleep(0.1)
        shutil.rmtree(TMP, ignore_errors=True)
    lines.append("checks: " + json.dumps(checks, ensure_ascii=False))
    lines.append("PASS141G RESULT: " + str(res.get("result")))
    OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    OUT_JSON.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"checks passed {res.get('passed', 0)}/{res.get('total', 0)}")
    return 0 if res.get("result") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
