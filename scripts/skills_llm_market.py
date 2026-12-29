#!/usr/bin/env python3
"""Pass 141g: SkillsLLM live search source for the Skills Marketplace.

SkillsLLM (https://skillsllm.com) has a free, key-less, read-only search API:
  GET https://discover.skillsllm.com/api/v1/search?q=<words>&limit=<1-20>
It returns {"snapshotUpdatedAt": "...", "skills": [...]} where each skill has
slug, name, description, owner, repoUrl, skillsllmUrl, stars, category, topics,
securityStatus, lastSecurityCheck and catalogSyncedAt. `q` is required. `limit`
is 1 to 20; 30, 50 and 100 answer HTTP 400. The rate limit is 30 requests per
minute per IP and answers HTTP 429 with a backoff hint.

Rules kept here, in one place:
  * The website backend makes the call. The browser only calls our own route
    GET /api/skills-market/llm-search?q=...&limit=... so no key is needed and
    the rate limit and cache stay in one place.
  * A plain empty query never calls the service.
  * Results are cached per query for 60 seconds (CACHE_TTL_S) so repeat typing
    does not spend the 30 requests/minute rate limit.
  * On HTTP 429 the call waits once (short backoff, capped) and retries once.
    If it is still 429, the answer carries the plain notice
    "SkillsLLM is rate limiting us, try again in a moment." and the curated
    list in the page keeps working.
  * A down, slow or unreadable service gives a plain notice, never an error.
  * Every API string is untrusted text: control, zero-width and bidi characters
    are removed, lengths are capped, and links are kept only when they are
    https URLs on skillsllm.com (listing) or github.com (repo). No URL is built
    from API text. The page renders every field with textContent, so the
    browser escapes it for HTML; no markup or link is built from API text.
  * Read-only: nothing is downloaded, installed or run, and nothing is written
    into the local skills folder from this source. The user finishes the
    install on the SkillsLLM page or the GitHub repo in their own browser.
"""
import json
import re
import socket
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

SKILLSLLM_API_BASE = "https://discover.skillsllm.com"
SKILLSLLM_SITE = "https://skillsllm.com"
SEARCH_PATH = "/api/v1/search"
CREDIT = "Skill data from SkillsLLM"
CACHE_TTL_S = 60.0
DEFAULT_LIMIT = 20
MAX_LIMIT = 20
TIMEOUT_S = 8.0
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_DESCRIPTION_CHARS = 240
MAX_NAME_CHARS = 120
MAX_OWNER_CHARS = 80
MAX_CATEGORY_CHARS = 60
MAX_SLUG_CHARS = 100
MAX_URL_CHARS = 500
RETRY_429_S = 1.0
RETRY_429_MAX_S = 3.0
CACHE_MAX_ENTRIES = 64
SKILLSLLM_HOST = "skillsllm.com"
GITHUB_HOST = "github.com"
RATE_LIMIT_NOTICE = "SkillsLLM is rate limiting us, try again in a moment. The curated list still works."
DOWN_NOTICE = "SkillsLLM is not reachable right now. The curated list still works."
SLOW_NOTICE = "SkillsLLM is taking too long to answer. The curated list still works."
BAD_QUERY_NOTICE = "SkillsLLM could not run that search. The curated list still works."
BAD_ANSWER_NOTICE = "SkillsLLM sent an answer this app cannot read. The curated list still works."
INSTALL_NOTE = ("You finish the install on the SkillsLLM page or the GitHub repo. "
                "Nothing is downloaded, installed or run here.")
BAD_TEXT_CHARS = frozenset(
    [chr(c) for c in range(0, 32)] + [chr(127)] + [chr(c) for c in range(128, 160)] +
    list("\u200b\u200c\u200d\u2060\ufeff\u200e\u200f\u202a\u202b\u202c\u202d\u202e"
         "\u2066\u2067\u2068\u2069")
)
DAY_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
SLUG_KEEP_RE = re.compile(r"[^a-z0-9._-]+")


class SkillsLlmError(RuntimeError):
    """Base error for the SkillsLLM source."""


def _clean_text(value, limit, default=""):
    """Plain text only: drop control, zero-width and bidi characters, cap length."""
    if value is None:
        return default
    text = "".join(ch for ch in str(value) if ch not in BAD_TEXT_CHARS)
    text = " ".join(text.split())
    if limit and len(text) > limit:
        text = text[:max(0, limit - 3)].rstrip() + "..."
    return text or default


def _clean_slug(value):
    raw = _clean_text(value, MAX_SLUG_CHARS).lower()
    s = SLUG_KEEP_RE.sub("-", raw).strip("-")
    return s[:MAX_SLUG_CHARS]


def _clean_url(value, host):
    """Keep only a plain https URL on the named host or one of its subdomains."""
    raw = str(value or "").strip()
    if not raw or len(raw) > MAX_URL_CHARS:
        return ""
    if any(ord(ch) < 33 or ord(ch) == 127 for ch in raw):
        return ""
    try:
        parts = urlsplit(raw)
    except ValueError:
        return ""
    if parts.scheme.lower() != "https":
        return ""
    if parts.username or parts.password:
        return ""
    hostname = (parts.hostname or "").lower()
    if hostname != host and not hostname.endswith("." + host):
        return ""
    return raw


def _clean_stars(value):
    if isinstance(value, bool):
        return 0
    try:
        n = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, min(10_000_000, n))


def _clean_day(value):
    m = DAY_RE.match(str(value or "").strip())
    return m.group(1) if m else ""


def normalize_row(row):
    """Turn one SkillsLLM skill row into a plain marketplace card record."""
    if not isinstance(row, dict):
        return None
    slug = _clean_slug(row.get("slug"))
    name = _clean_text(row.get("name"), MAX_NAME_CHARS)
    if not name:
        name = slug
    if not name:
        return None
    desc = _clean_text(row.get("description"), MAX_DESCRIPTION_CHARS)
    owner = _clean_text(row.get("owner"), MAX_OWNER_CHARS, "Not named")
    category = _clean_text(row.get("category"), MAX_CATEGORY_CHARS, "not listed")
    topics = []
    raw_topics = row.get("topics")
    if isinstance(raw_topics, list):
        for topic in raw_topics[:12]:
            t = _clean_text(topic, 40)
            if t and t not in topics:
                topics.append(t)
    last_check_raw = _clean_text(row.get("lastSecurityCheck"), 40)
    last_check = _clean_day(last_check_raw)
    security_line = "SkillsLLM catalog scan" + ((": " + last_check) if last_check else "")
    skillsllm_link = _clean_url(row.get("skillsllmUrl"), SKILLSLLM_HOST)
    repo_link = _clean_url(row.get("repoUrl"), GITHUB_HOST)
    rec = {
        "id": "skillsllm:" + (slug or _clean_slug(name) or "skill"),
        "source": "skillsllm",
        "source_label": "SkillsLLM",
        "slug": slug or name,
        "name": name,
        "owner": owner,
        "description": desc or "No description.",
        "stars": _clean_stars(row.get("stars")),
        "category": category,
        "topics": topics,
        "security_status": _clean_text(row.get("securityStatus"), 40),
        "last_security_check": last_check,
        "security_line": security_line,
        "catalog_synced_at": _clean_text(row.get("catalogSyncedAt"), 40),
        "skillsllm_link": skillsllm_link,
        "repo_link": repo_link,
        "never_installs": True,
        "never_runs": True,
    }
    return rec


def _empty_result(query, limit, empty=False):
    return {
        "ok": True,
        "source": "skillsllm",
        "source_label": "SkillsLLM",
        "query": query,
        "limit": limit,
        "results": [],
        "total": 0,
        "snapshot": "",
        "cached": False,
        "cache_age_s": None,
        "empty": bool(empty),
        "upstream_ok": True,
        "rate_limited": False,
        "retried_after_429": False,
        "error": "",
        "notice": "",
        "credit": CREDIT,
        "site_url": SKILLSLLM_SITE,
        "never_installs": True,
        "never_runs": True,
        "install_note": INSTALL_NOTE,
    }


class SkillsLlmMarket:
    """Read-only SkillsLLM search client with a 60 s per-query cache."""

    def __init__(self, root, data_dir, settings=None, log=None, opener=None,
                 sleep=None, clock=None):
        self.root = root
        self.data_dir = data_dir
        s = settings if isinstance(settings, dict) else {}
        self.base = str(s.get("skillsllm_url") or SKILLSLLM_API_BASE).rstrip("/")
        self.cache_ttl_s = float(s.get("skillsllm_cache_ttl_s", CACHE_TTL_S))
        self.timeout_s = float(s.get("skillsllm_timeout_s", TIMEOUT_S))
        self.retry_429_s = float(s.get("skillsllm_retry_429_s", RETRY_429_S))
        self.max_limit = MAX_LIMIT
        self.log = log or (lambda msg: None)
        self._opener = opener or self._default_open
        self._sleep = sleep or time.sleep
        self._clock = clock or time.time
        self._lock = threading.Lock()
        self._cache = {}

    # ---------- HTTP ----------

    def _default_open(self, url):
        req = Request(url, headers={
            "User-Agent": "BubbaAI-local/1.0 (read-only skills marketplace)",
            "Accept": "application/json",
        })
        with urlopen(req, timeout=self.timeout_s) as resp:
            raw = resp.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise SkillsLlmError("answer too large")
        return raw

    def _retry_wait(self, err):
        wait = self.retry_429_s
        hint = None
        try:
            headers = getattr(err, "headers", None)
            hdr = headers.get("Retry-After") if headers is not None else None
        except Exception:
            hdr = None
        if hdr:
            try:
                hint = float(str(hdr).strip())
            except (TypeError, ValueError):
                hint = None
        if hint is None:
            try:
                raw = err.read(65536)
                data = json.loads(raw.decode("utf-8", errors="replace"))
                if isinstance(data, dict):
                    for key in ("retry_after", "retryAfter", "backoff", "retry_after_s"):
                        if key in data:
                            try:
                                hint = float(data[key])
                                break
                            except (TypeError, ValueError):
                                pass
            except Exception:
                pass
        if hint is not None and hint >= 0:
            wait = hint
        return max(0.0, min(RETRY_429_MAX_S, float(wait)))

    def _search_url(self, query, limit):
        return self.base + SEARCH_PATH + "?" + urlencode({"q": query, "limit": limit})

    def _fetch(self, url):
        """One GET, with one wait-and-retry on HTTP 429. Never raises."""
        retried = False
        while True:
            try:
                raw = self._opener(url)
                break
            except HTTPError as err:
                code = int(getattr(err, "code", 0) or 0)
                if code == 429:
                    if not retried:
                        retried = True
                        wait = self._retry_wait(err)
                        self.log(f"skillsllm rate limited; waiting {wait:.2f}s and retrying once")
                        self._sleep(wait)
                        continue
                    return {"kind": "rate_limited", "http": 429, "retried": True}
                if code == 400:
                    return {"kind": "bad_query", "http": 400, "retried": retried}
                return {"kind": "down", "http": code, "retried": retried}
            except (TimeoutError, socket.timeout):
                return {"kind": "slow", "http": 0, "retried": retried}
            except URLError as err:
                reason = getattr(err, "reason", None)
                if isinstance(reason, (TimeoutError, socket.timeout)) or \
                        "timed out" in str(reason).lower():
                    return {"kind": "slow", "http": 0, "retried": retried}
                return {"kind": "down", "http": 0, "retried": retried}
            except OSError:
                return {"kind": "down", "http": 0, "retried": retried}
            except Exception as err:
                self.log(f"skillsllm open failed: {type(err).__name__}")
                return {"kind": "down", "http": 0, "retried": retried}
        if isinstance(raw, (bytes, bytearray)):
            text = bytes(raw).decode("utf-8", errors="replace")
        elif isinstance(raw, str):
            text = raw
        else:
            text = json.dumps(raw)
        try:
            data = json.loads(text)
        except (TypeError, ValueError):
            return {"kind": "bad_answer", "http": 200, "retried": retried}
        if not isinstance(data, dict) or not isinstance(data.get("skills"), list):
            return {"kind": "bad_answer", "http": 200, "retried": retried}
        return {"kind": "ok", "data": data, "retried": retried}

    # ---------- search ----------

    def _cache_get(self, key, limit, now):
        with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None
            age = now - float(entry.get("at") or 0.0)
            if age < 0 or age >= self.cache_ttl_s:
                return None
            cached_limit = int(entry.get("limit") or 0)
            if cached_limit and cached_limit < limit:
                return None
            rows = [dict(r) for r in (entry.get("results") or [])[:limit]]
            return rows, int(age), str(entry.get("snapshot") or "")

    def _cache_put(self, key, limit, now, results, snapshot):
        with self._lock:
            self._cache[key] = {"at": now, "limit": limit, "results": results, "snapshot": snapshot}
            if len(self._cache) > CACHE_MAX_ENTRIES:
                oldest = sorted(self._cache.items(), key=lambda kv: float(kv[1].get("at") or 0.0))
                for k, _v in oldest[:len(self._cache) - CACHE_MAX_ENTRIES]:
                    self._cache.pop(k, None)

    def search(self, query="", limit=DEFAULT_LIMIT):
        q = " ".join(str(query or "").split())
        try:
            lim = int(limit)
        except (TypeError, ValueError):
            lim = DEFAULT_LIMIT
        lim = max(1, min(self.max_limit, lim))
        out = _empty_result(q, lim, empty=not bool(q))
        if not q:
            # A plain empty query never calls the service and never uses the cache.
            return out
        now = self._clock()
        key = q.lower()
        hit = self._cache_get(key, lim, now)
        if hit is not None:
            rows, age, snapshot = hit
            out.update({
                "results": rows, "total": len(rows), "snapshot": snapshot,
                "cached": True, "cache_age_s": age,
            })
            return out
        url = self._search_url(q, lim)
        got = self._fetch(url)
        kind = got.get("kind")
        retried = bool(got.get("retried"))
        if kind == "ok":
            data = got.get("data") or {}
            rows = []
            for raw in data.get("skills") or []:
                rec = normalize_row(raw)
                if rec is None:
                    continue
                rows.append(rec)
            snapshot = _clean_text(data.get("snapshotUpdatedAt"), 40)
            self._cache_put(key, lim, self._clock(), rows, snapshot)
            self.log(f"skillsllm search q={q[:60]!r} limit={lim} results={len(rows)}")
            out.update({
                "results": rows, "total": len(rows), "snapshot": snapshot,
                "retried_after_429": retried,
            })
            return out
        out["upstream_ok"] = False
        out["retried_after_429"] = retried
        if kind == "rate_limited":
            out["rate_limited"] = True
            out["error"] = "HTTP 429"
            out["notice"] = RATE_LIMIT_NOTICE
        elif kind == "bad_query":
            out["error"] = "HTTP 400"
            out["notice"] = BAD_QUERY_NOTICE
        elif kind == "slow":
            out["error"] = "timeout"
            out["notice"] = SLOW_NOTICE
        elif kind == "bad_answer":
            out["error"] = "bad answer"
            out["notice"] = BAD_ANSWER_NOTICE
        else:
            code = got.get("http")
            out["error"] = f"HTTP {code}" if code else "unreachable"
            out["notice"] = DOWN_NOTICE
        self.log(f"skillsllm search failed q={q[:60]!r} error={out['error']}")
        return out
