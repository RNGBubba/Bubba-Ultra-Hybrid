#!/usr/bin/env python3
"""Pass 138 part C: MCP Marketplace (read-only registry + mcpHQ + private local list).

Sources
  * Official MCP Registry at https://registry.modelcontextprotocol.io. Free
    read-only REST, no key needed, metadata is CC0 1.0. Read endpoints:
    GET /v0.1/servers (search, limit, cursor, updated_since, version=latest),
    GET /v0.1/servers/{name}/versions and .../{version} (latest). The official
    aggregator guide asks readers to keep a local cache, read about once an
    hour, sync with updated_since and retry with backoff. Records can carry
    status "deleted"; those are always dropped.
  * mcpHQ awesome-mcp-servers static JSON at https://mcphq.org/api/servers.json
    (MIT; asks for a link back to https://github.com/mcpHQ/awesome-mcp-servers).
    It is merged in and marked as its own source.

Get/Setup never installs, runs or connects anything. It opens the server's own
page (repository or package page) in the user's browser and shows a plain setup
guide the user can copy into Settings > MCP.

mcpmarket.com has no public catalogue search API (its docs describe a signed-in
UI search; its tokens are account-scoped) and its terms forbid reselling or
redistributing access without written consent and forbid bypassing access
controls. This module never calls or scrapes it. The UI only opens a server's
own mcpmarket.com page in the browser when the user asks for it.

Glama needs a free API key, a visible credit on every screen and a Glama link on
every card. It is NOT added now. The clean place for it later is the
`glama_enabled` setting read here and the `sources` list returned with every
search (set GLAMA_ENABLED and add a source builder, kept off by default).

Private local MCP servers live in one local file only:
  <data>/marketplace/private-mcps.json  (owner-only, not in git)
They never merge into the public list and never appear in any public list, log
or export. Keys are shown masked only and never logged.
"""
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

REGISTRY_BASE = "https://registry.modelcontextprotocol.io"
MCPHQ_URL = "https://mcphq.org/api/servers.json"
MCPHQ_REPO = "https://github.com/mcpHQ/awesome-mcp-servers"
REGISTRY_CREDIT = "Official MCP Registry (CC0 1.0)"
MCPHQ_CREDIT = "mcpHQ awesome-mcp-servers (MIT) - link back to " + MCPHQ_REPO
# Glama stays off now (see module docstring). Kept as a clean hook for later.
GLAMA_ENABLED = False
CACHE_TTL_S = 3600.0
DEFAULT_LIMIT = 20
MAX_PAGE_LIMIT = 100
SYNC_MAX_PAGES = 20
RETRY_BASE_S = 0.5
RETRIES = 3
TIMEOUT_S = 12.0
MAX_RESPONSE_BYTES = 16 * 1024 * 1024
PRIVATE_ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,23}$")
PRIVATE_SLUG_RE = re.compile(r"[^a-z0-9]+")
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
SECRET_NAME_WORDS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "AUTH")


class RegistryUnavailable(RuntimeError):
    """The public source did not answer or sent data this app cannot read."""


def _iso_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _url_ok(url):
    try:
        parts = urlsplit(str(url or ""))
    except ValueError:
        return False
    if parts.scheme == "https" and parts.hostname:
        return True
    if parts.scheme == "http" and parts.hostname in LOOPBACK_HOSTS:
        return True
    return False


def _slug(name, limit=24):
    s = PRIVATE_SLUG_RE.sub("-", str(name or "").strip().lower()).strip("-")
    s = re.sub(r"-{2,}", "-", s)[:limit].strip("-")
    if s and not s[0].isalpha():
        s = ("s-" + s[:limit - 2]).rstrip("-")
    return s


def _merge_key(rec):
    for field in ("page_url", "repo_url"):
        raw = str(rec.get(field) or "").strip().lower()
        if raw:
            return raw.rstrip("/")
    return "name:" + str(rec.get("name") or "").strip().lower()


def _atomic_write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}-{threading.get_ident()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _looks_secret_env(ev):
    if not isinstance(ev, dict):
        return False
    if ev.get("isSecret") is True:
        return True
    name = str(ev.get("name") or "").upper()
    if any(w in name for w in SECRET_NAME_WORDS):
        return True
    desc = str(ev.get("description") or "").lower()
    if ev.get("isRequired") and any(w in desc for w in ("api key", "token", "secret", "password", "credential")):
        return True
    return False


def _package_install(pkg):
    pkg = pkg if isinstance(pkg, dict) else {}
    rt = str(pkg.get("registryType") or "").strip().lower()
    pkg_id = str(pkg.get("identifier") or "").strip()
    hint = str(pkg.get("runtimeHint") or "").strip()
    cmd = hint or {"npm": "npx", "pypi": "uvx", "oci": "docker"}.get(rt, "")
    args = []
    if cmd and pkg_id:
        if cmd in ("npx", "bunx"):
            args = ["-y", pkg_id]
        elif cmd == "docker" and rt == "oci":
            args = ["run", "-i", "--rm", pkg_id]
        else:
            args = [pkg_id]
    elif pkg_id:
        args = [pkg_id]
    env = []
    for ev in pkg.get("environmentVariables") or []:
        if isinstance(ev, dict) and str(ev.get("name") or "").strip():
            env.append(str(ev["name"]).strip())
    return {"command": cmd, "args": args, "package": pkg_id, "registry": rt,
            "version": str(pkg.get("version") or "").strip(), "env": env}


def _package_page(pkg):
    pkg = pkg if isinstance(pkg, dict) else {}
    rt = str(pkg.get("registryType") or "").strip().lower()
    pkg_id = str(pkg.get("identifier") or "").strip()
    if not pkg_id:
        return ""
    if rt == "npm":
        return "https://www.npmjs.com/package/" + pkg_id
    if rt == "pypi":
        return "https://pypi.org/project/" + pkg_id.rstrip("/") + "/"
    if rt == "oci":
        return "https://hub.docker.com/r/" + pkg_id.replace(":", "/")
    return ""


def normalize_registry_row(row):
    """Turn one /v0.1/servers row into a plain marketplace card record."""
    if not isinstance(row, dict):
        return None
    server = row.get("server")
    if not isinstance(server, dict):
        return None
    name = str(server.get("name") or "").strip()
    if not name:
        return None
    meta = row.get("_meta") if isinstance(row.get("_meta"), dict) else {}
    official = meta.get("io.modelcontextprotocol/registry/official")
    official = official if isinstance(official, dict) else {}
    status = str(official.get("status") or server.get("status") or "active").strip().lower()
    packages = server.get("packages") if isinstance(server.get("packages"), list) else []
    remotes = server.get("remotes") if isinstance(server.get("remotes"), list) else []
    install = _package_install(packages[0]) if packages else {"command": "", "args": [], "package": "",
                                                               "registry": "", "version": "", "env": []}
    needs_key = False
    for pkg in packages:
        if not isinstance(pkg, dict):
            continue
        for ev in pkg.get("environmentVariables") or []:
            if _looks_secret_env(ev):
                needs_key = True
    remote_url = ""
    remote_type = ""
    for remote in remotes:
        if not isinstance(remote, dict):
            continue
        for hdr in remote.get("headers") or []:
            if isinstance(hdr, dict) and hdr.get("isSecret") is True:
                needs_key = True
        if not remote_url and _url_ok(remote.get("url")):
            remote_url = str(remote.get("url")).strip()
            remote_type = str(remote.get("type") or "").strip()
    repo = server.get("repository") if isinstance(server.get("repository"), dict) else {}
    repo_url = str(repo.get("url") or "").strip() if _url_ok(repo.get("url")) else ""
    website = str(server.get("websiteUrl") or "").strip() if _url_ok(server.get("websiteUrl")) else ""
    pkg_url = _package_page(packages[0]) if packages else ""
    page_url = repo_url or pkg_url or website
    author = name.split("/")[0] if "/" in name else name
    rec = {
        "id": "registry:" + name,
        "source": "registry",
        "sources": ["registry"],
        "source_labels": ["Official MCP Registry"],
        "name": name,
        "title": str(server.get("title") or name).strip(),
        "description": str(server.get("description") or "").strip(),
        "author": author,
        "version": str(server.get("version") or "").strip(),
        "status": status,
        "updated_at": str(official.get("updatedAt") or "").strip(),
        "repo_url": repo_url,
        "website_url": website,
        "page_url": page_url,
        "needs_key": needs_key,
        "needs_command": bool(packages),
        "install": install,
        "remote_url": remote_url,
        "remote_type": remote_type,
        "license": "",
        "verified": "",
        "tags": [],
    }
    rec["needs_key_label"] = "Needs a key or sign-in" if needs_key else "No key needed"
    rec["needs_command_label"] = "Needs a command to run" if rec["needs_command"] else "No command to run"
    rec["setup_guide"] = setup_guide(rec)
    return rec


def normalize_mcphq_row(row):
    """Turn one mcphq.org servers.json entry into a marketplace card record."""
    if not isinstance(row, dict):
        return None
    name = str(row.get("name") or "").strip()
    if not name:
        return None
    repo = str(row.get("repository") or "").strip()
    repo_url = repo if _url_ok(repo) else ""
    site = str(row.get("url") or "").strip()
    site_url = site if _url_ok(site) else ""
    install_in = row.get("install") if isinstance(row.get("install"), dict) else {}
    install = _package_install({"registryType": "", "identifier": install_in.get("package") or "",
                                "runtimeHint": install_in.get("command") or "",
                                "environmentVariables": [{"name": k}
                                                         for k in (install_in.get("env") or {}).keys()]
                                if isinstance(install_in.get("env"), dict) else []})
    if install["command"] and install["args"] and install["command"] in ("npx", "bunx") \
            and install["args"][0] != "-y":
        install["args"] = ["-y"] + install["args"]
    auth = row.get("auth") if isinstance(row.get("auth"), list) else []
    auth_low = [str(a).strip().lower() for a in auth]
    needs_key = any(a in ("api-key", "oauth") for a in auth_low)
    transport = row.get("transport") if isinstance(row.get("transport"), list) else []
    remote_url = ""
    endpoints = row.get("endpoints") if isinstance(row.get("endpoints"), dict) else {}
    for key in ("streamableHttp", "sse", "streamable-http", "http"):
        val = endpoints.get(key)
        if isinstance(val, str) and _url_ok(val):
            remote_url = val.strip()
            break
    page_url = repo_url or (remote_url if _url_ok(remote_url) else "") or site_url
    tags = [str(t).strip() for t in (row.get("tags") or []) if str(t).strip()] if isinstance(row.get("tags"), list) else []
    rec = {
        "id": "mcphq:" + (_slug(name, 48) or "server"),
        "source": "mcphq",
        "sources": ["mcphq"],
        "source_labels": ["mcpHQ"],
        "name": name,
        "title": name,
        "description": str(row.get("description") or "").strip(),
        "author": str(row.get("provider") or "").strip() or "Unknown publisher",
        "version": "",
        "status": "active",
        "updated_at": str(row.get("verified") or "").strip(),
        "repo_url": repo_url,
        "website_url": site_url,
        "page_url": page_url,
        "needs_key": needs_key,
        "needs_command": bool(install.get("command") or install.get("package")),
        "install": install,
        "remote_url": remote_url,
        "remote_type": str(transport[0]) if transport else ("streamable-http" if remote_url else ""),
        "license": str(row.get("license") or "").strip(),
        "verified": str(row.get("verified") or "").strip(),
        "tags": tags,
        "pricing": str(row.get("pricing") or "").strip(),
        "auth": auth_low,
    }
    rec["needs_key_label"] = "Needs a key or sign-in" if needs_key else "No key needed"
    rec["needs_command_label"] = "Needs a command to run" if rec["needs_command"] else "No command to run"
    rec["setup_guide"] = setup_guide(rec)
    return rec


def setup_guide(rec):
    """Plain copyable setup text. Never a script; the user pastes it by hand."""
    lines = [f"Setup guide for {rec.get('name') or 'this server'}"
             f" (source: {', '.join(rec.get('source_labels') or [rec.get('source') or ''])}).",
             "You finish the install yourself on the server's own page.",
             f"Page: {rec.get('page_url') or 'no page listed'}",
             "BubbaAI does not install, run or connect anything for you."]
    install = rec.get("install") if isinstance(rec.get("install"), dict) else {}
    remote_url = str(rec.get("remote_url") or "").strip()
    if rec.get("needs_command") or install.get("command") or install.get("package"):
        lines.append("")
        lines.append("In BubbaAI: Settings > MCP > New server, transport stdio.")
        lines.append(f"Command: {install.get('command') or install.get('package') or ''}")
        args = install.get("args") or []
        if args:
            lines.append("Arguments (one per line):")
            for a in args:
                lines.append("  " + str(a))
        env_names = install.get("env") or []
        if env_names:
            lines.append("Environment values (blank keeps a saved value):")
            for k in env_names:
                lines.append(f"  {k}=")
        if rec.get("needs_key"):
            lines.append("This server needs a key or token. Keep it in Environment values or a private env file "
                         "(for example private/mcp.env). Never paste keys in chat.")
        else:
            lines.append("No key is listed as required.")
    elif remote_url:
        lines.append("")
        lines.append("In BubbaAI: Settings > MCP > New server, transport http.")
        lines.append(f"URL: {remote_url}")
        if rec.get("needs_key"):
            lines.append("This server needs a key or sign-in. Keep any token in Environment values or a private env file.")
        else:
            lines.append("No key is listed as required.")
    else:
        lines.append("")
        lines.append("Open the page above for the install steps. This entry lists no command or URL.")
    return "\n".join(lines)


def _matches(rec, query):
    q = " ".join(str(query or "").split()).lower()
    if not q:
        return True
    hay = " ".join([
        str(rec.get("name") or ""), str(rec.get("title") or ""), str(rec.get("description") or ""),
        str(rec.get("author") or ""), " ".join(str(t) for t in (rec.get("tags") or [])),
    ]).lower()
    return q in hay


def _empty_cache():
    return {
        "format": "bubba-mcp-market-cache-v1",
        "registry": {"records": {}, "updated_since": "", "synced_at": 0.0, "complete": False},
        "mcphq": {"records": [], "fetched_at": 0.0, "loaded": False},
    }


def _mask_key(value):
    v = str(value or "")
    if not v:
        return ""
    if len(v) <= 4:
        return "••••"
    return "••••" + v[-4:]


class McpMarket:
    def __init__(self, root, data_dir, settings=None, log=None, mcp_store=None,
                 opener=None, sleep=None, clock=None):
        self.root = Path(root)
        self.data_dir = Path(data_dir)
        self.base = self.data_dir / "marketplace"
        self.cache_file = self.base / "cache.json"
        self.private_file = self.base / "private-mcps.json"
        s = settings if isinstance(settings, dict) else {}
        self.registry_base = str(s.get("registry_url") or REGISTRY_BASE).rstrip("/")
        self.mcphq_url = str(s.get("mcphq_url") or MCPHQ_URL)
        self.cache_ttl_s = float(s.get("cache_ttl_s", CACHE_TTL_S))
        self.sync_max_pages = int(s.get("sync_max_pages", SYNC_MAX_PAGES))
        self.retry_base_s = float(s.get("retry_base_s", RETRY_BASE_S))
        self.retries = max(0, int(s.get("retries", RETRIES)))
        self.timeout_s = float(s.get("timeout_s", TIMEOUT_S))
        self.glama_enabled = bool(GLAMA_ENABLED and s.get("glama_enabled"))
        self.log = log or (lambda msg: None)
        self.mcp_store = mcp_store
        self._opener = opener or self._default_open
        self._sleep = sleep or time.sleep
        self._clock = clock or time.time
        self._lock = threading.Lock()

    # ---------- HTTP with backoff ----------

    def _default_open(self, url):
        req = Request(url, headers={"User-Agent": "BubbaAI-local/1.0 (read-only MCP marketplace)",
                                    "Accept": "application/json"})
        with urlopen(req, timeout=self.timeout_s) as resp:
            raw = resp.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise RegistryUnavailable("the answer was too large")
        return raw

    def _get_json(self, url):
        tries = self.retries + 1
        last = None
        for attempt in range(tries):
            try:
                raw = self._opener(url)
                if isinstance(raw, (bytes, bytearray)):
                    data = json.loads(bytes(raw).decode("utf-8"))
                elif isinstance(raw, str):
                    data = json.loads(raw)
                else:
                    data = raw
                if not isinstance(data, (dict, list)):
                    raise ValueError("not a JSON object or list")
                return data
            except HTTPError as e:
                last = f"HTTP {e.code}"
                if e.code in (400, 401, 403, 404, 405):
                    raise RegistryUnavailable(last) from e
                if attempt < tries - 1:
                    self._sleep(self.retry_base_s * (2 ** attempt))
            except (URLError, TimeoutError, OSError, ValueError) as e:
                last = str(getattr(e, "reason", None) or e) or type(e).__name__
                if attempt < tries - 1:
                    self._sleep(self.retry_base_s * (2 ** attempt))
        raise RegistryUnavailable(last or "no answer")

    def _registry_url(self, params):
        return self.registry_base + "/v0.1/servers?" + urlencode(params)

    # ---------- cache ----------

    def _load_cache(self):
        if not self.cache_file.is_file():
            return _empty_cache()
        try:
            data = json.loads(self.cache_file.read_text(encoding="utf-8"))
        except Exception:
            return _empty_cache()
        if not isinstance(data, dict) or data.get("format") != "bubba-mcp-market-cache-v1":
            return _empty_cache()
        base = _empty_cache()
        reg = data.get("registry") if isinstance(data.get("registry"), dict) else {}
        base["registry"]["records"] = {str(k): v for k, v in (reg.get("records") or {}).items()
                                       if isinstance(v, dict)} if isinstance(reg.get("records"), dict) else {}
        base["registry"]["updated_since"] = str(reg.get("updated_since") or "")
        try:
            base["registry"]["synced_at"] = float(reg.get("synced_at") or 0.0)
        except (TypeError, ValueError):
            base["registry"]["synced_at"] = 0.0
        base["registry"]["complete"] = bool(reg.get("complete"))
        mh = data.get("mcphq") if isinstance(data.get("mcphq"), dict) else {}
        base["mcphq"]["records"] = [r for r in (mh.get("records") or []) if isinstance(r, dict)] \
            if isinstance(mh.get("records"), list) else []
        try:
            base["mcphq"]["fetched_at"] = float(mh.get("fetched_at") or 0.0)
        except (TypeError, ValueError):
            base["mcphq"]["fetched_at"] = 0.0
        base["mcphq"]["loaded"] = bool(mh.get("loaded"))
        return base

    def _save_cache(self, cache):
        try:
            _atomic_write(self.cache_file, cache)
        except OSError as e:
            self.log(f"mcp market cache write failed: {type(e).__name__}")

    # ---------- sync ----------

    def _registry_sync_due(self, cache, now, refresh):
        reg = cache.get("registry") or {}
        if refresh:
            return True
        # No cache sync yet: search pages still fill the cache, but a full crawl
        # only runs on an explicit refresh or once a sync watermark exists.
        if not reg.get("updated_since"):
            return False
        return (now - float(reg.get("synced_at") or 0.0)) >= self.cache_ttl_s

    def _sync_registry(self, cache, now, refresh=False):
        """Hourly sync: full crawl first, then updated_since pages. Drops deleted."""
        reg = cache["registry"]
        records = dict(reg.get("records") or {})
        updated_since = str(reg.get("updated_since") or "")
        incremental = bool(updated_since)
        params_base = {"limit": MAX_PAGE_LIMIT, "version": "latest"}
        if incremental:
            params_base["updated_since"] = updated_since
        cursor = ""
        pages = 0
        complete = False
        crawled = {}
        latest_updated = ""
        while pages < self.sync_max_pages:
            params = dict(params_base)
            if cursor:
                params["cursor"] = cursor
            data = self._get_json(self._registry_url(params))
            if not isinstance(data, dict) or not isinstance(data.get("servers"), list):
                raise RegistryUnavailable("the registry answer changed and could not be read")
            for row in data["servers"]:
                rec = normalize_registry_row(row)
                if rec is None:
                    continue
                upd = rec.get("updated_at") or ""
                if upd and upd > latest_updated:
                    latest_updated = upd
                if rec.get("status") == "deleted":
                    records.pop(rec["name"], None)
                    crawled.pop(rec["name"], None)
                else:
                    records[rec["name"]] = rec
                    crawled[rec["name"]] = rec
            pages += 1
            meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
            cursor = str(meta.get("nextCursor") or "")
            if not cursor:
                complete = True
                break
        if not incremental and complete:
            records = crawled
        reg["records"] = records
        reg["synced_at"] = now
        if incremental:
            if latest_updated and latest_updated > updated_since:
                reg["updated_since"] = latest_updated
        else:
            reg["complete"] = bool(complete)
            if complete:
                reg["updated_since"] = _iso_now()
        self.log(f"mcp market registry sync records={len(records)} incremental={incremental} complete={complete}")

    def _mcphq_sync_due(self, cache, now, refresh):
        mh = cache.get("mcphq") or {}
        if refresh or not mh.get("loaded"):
            return True
        return (now - float(mh.get("fetched_at") or 0.0)) >= self.cache_ttl_s

    def _sync_mcphq(self, cache, now):
        data = self._get_json(self.mcphq_url)
        rows = data if isinstance(data, list) else (data.get("servers") if isinstance(data, dict) else None)
        if not isinstance(rows, list):
            raise RegistryUnavailable("the mcpHQ answer changed and could not be read")
        records = []
        seen = set()
        for row in rows:
            rec = normalize_mcphq_row(row)
            if rec is None:
                continue
            key = _merge_key(rec)
            if key in seen:
                continue
            seen.add(key)
            records.append(rec)
        cache["mcphq"] = {"records": records, "fetched_at": now, "loaded": True}
        self.log(f"mcp market mcphq sync records={len(records)}")

    # ---------- public search ----------

    def _source_list(self):
        return [
            {"id": "registry", "name": "Official MCP Registry", "license": "CC0 1.0",
             "url": REGISTRY_BASE, "credit": REGISTRY_CREDIT},
            {"id": "mcphq", "name": "mcpHQ awesome-mcp-servers", "license": "MIT",
             "url": "https://mcphq.org", "repo": MCPHQ_REPO, "credit": MCPHQ_CREDIT},
        ]

    def search(self, query="", cursor="", limit=DEFAULT_LIMIT, refresh=False):
        query = " ".join(str(query or "").split())
        try:
            lim = int(limit)
        except (TypeError, ValueError):
            lim = DEFAULT_LIMIT
        lim = max(1, min(MAX_PAGE_LIMIT, lim))
        cursor = str(cursor or "").strip()
        now = self._clock()
        with self._lock:
            cache = self._load_cache()
            notices = []
            registry_ok = True
            mcphq_ok = True
            registry_error = ""
            mcphq_error = ""

            if self._registry_sync_due(cache, now, refresh):
                try:
                    self._sync_registry(cache, now, refresh)
                    self._save_cache(cache)
                except RegistryUnavailable as e:
                    registry_ok = False
                    registry_error = str(e)
            if self._mcphq_sync_due(cache, now, refresh):
                try:
                    self._sync_mcphq(cache, now)
                    self._save_cache(cache)
                except RegistryUnavailable as e:
                    mcphq_ok = False
                    mcphq_error = str(e)

            live_results = []
            next_cursor = ""
            fallback = False
            # The registry search parameter needs at least 3 characters and is a
            # case-insensitive substring on the server name. With fewer characters
            # we keep to the local cache and never call the registry.
            can_live = (len(query) == 0 or len(query) >= 3)
            if can_live:
                params = {"limit": lim, "version": "latest"}
                if query:
                    params["search"] = query
                if cursor:
                    params["cursor"] = cursor
                try:
                    data = self._get_json(self._registry_url(params))
                    if not isinstance(data, dict) or not isinstance(data.get("servers"), list):
                        raise RegistryUnavailable("the registry answer changed and could not be read")
                    next_cursor = str((data.get("metadata") or {}).get("nextCursor") or "")
                    for row in data["servers"]:
                        rec = normalize_registry_row(row)
                        if rec is None:
                            continue
                        if rec.get("status") == "deleted":
                            cache["registry"]["records"].pop(rec["name"], None)
                            continue
                        live_results.append(rec)
                        cache["registry"]["records"][rec["name"]] = rec
                    self._save_cache(cache)
                except RegistryUnavailable as e:
                    registry_ok = False
                    registry_error = str(e)
                    fallback = True
            else:
                fallback = True

            combined = list(live_results)
            by_key = {}
            for rec in combined:
                by_key[_merge_key(rec)] = rec
            cached = cache.get("registry", {}).get("records") or {}
            if fallback:
                for rec in sorted(cached.values(), key=lambda r: str(r.get("name") or "").lower()):
                    if rec.get("status") == "deleted" or not _matches(rec, query):
                        continue
                    key = _merge_key(rec)
                    if key in by_key:
                        continue
                    by_key[key] = rec
                    combined.append(rec)
            mh_records = cache.get("mcphq", {}).get("records") or []
            for rec in sorted(mh_records, key=lambda r: str(r.get("name") or "").lower()):
                if not _matches(rec, query):
                    continue
                key = _merge_key(rec)
                if key in by_key:
                    target = by_key[key]
                    if "mcphq" not in target.get("sources", []):
                        target.setdefault("sources", []).append("mcphq")
                        target.setdefault("source_labels", []).append("mcpHQ")
                        target.setdefault("extra_sources", []).append("mcpHQ")
                    continue
                by_key[key] = rec
                combined.append(rec)

            if not registry_ok:
                if combined:
                    notices.append("The MCP Registry is not reachable right now. Showing saved results. "
                                   "This computer's servers still work.")
                else:
                    notices.append("The MCP Registry is not reachable right now. "
                                   "This computer's servers still work. Try again later.")
            if not mcphq_ok:
                notices.append("The mcpHQ list is not reachable right now. "
                               "Showing the other results only.")
            cache_age = None
            synced_at = float(cache.get("registry", {}).get("synced_at") or 0.0)
            if synced_at:
                cache_age = max(0, int(now - synced_at))
            return {
                "ok": True,
                "query": query,
                "limit": lim,
                "cursor": cursor,
                "next_cursor": next_cursor if registry_ok else "",
                "results": combined,
                "registry_ok": registry_ok,
                "mcphq_ok": mcphq_ok,
                "registry_error": registry_error,
                "mcphq_error": mcphq_error,
                "notice": " ".join(notices),
                "cached": fallback or (not live_results and bool(combined)),
                "cache_age_s": cache_age,
                "sources": self._source_list(),
                "glama": {"enabled": self.glama_enabled,
                          "note": "Off. A later version can add Glama behind a setting with its own key and credit."},
                "never_installs": True,
                "never_runs": True,
                "private_note": "Private servers stay on this PC and never appear in this list.",
            }

    def list_all(self, refresh=False):
        """Whole public list from the local cache (same sources, same cache format).

        Pass 141e: the Marketplace tab loads this once and filters it in the browser
        as the user types. Only the normal cache sync can touch the network.
        """
        now = self._clock()
        with self._lock:
            cache = self._load_cache()
            notices = []
            registry_ok = True
            mcphq_ok = True
            if self._registry_sync_due(cache, now, refresh):
                try:
                    self._sync_registry(cache, now, refresh)
                    self._save_cache(cache)
                except RegistryUnavailable:
                    registry_ok = False
            if self._mcphq_sync_due(cache, now, refresh):
                try:
                    self._sync_mcphq(cache, now)
                    self._save_cache(cache)
                except RegistryUnavailable:
                    mcphq_ok = False
            if not registry_ok:
                notices.append("The MCP Registry is not reachable right now. Showing saved results. "
                               "This computer's servers still work.")
            if not mcphq_ok:
                notices.append("The mcpHQ list is not reachable right now. "
                               "Showing the other results only.")
            combined = []
            by_key = {}
            cached = cache.get("registry", {}).get("records") or {}
            for rec in sorted(cached.values(), key=lambda r: str(r.get("name") or "").lower()):
                if rec.get("status") == "deleted":
                    continue
                key = _merge_key(rec)
                if key in by_key:
                    continue
                by_key[key] = rec
                combined.append(rec)
            for rec in sorted(cache.get("mcphq", {}).get("records") or [],
                             key=lambda r: str(r.get("name") or "").lower()):
                key = _merge_key(rec)
                if key in by_key:
                    target = by_key[key]
                    if "mcphq" not in target.get("sources", []):
                        target.setdefault("sources", []).append("mcphq")
                        target.setdefault("source_labels", []).append("mcpHQ")
                        target.setdefault("extra_sources", []).append("mcpHQ")
                    continue
                by_key[key] = rec
                combined.append(rec)
            synced_at = float(cache.get("registry", {}).get("synced_at") or 0.0)
            cache_age = max(0, int(now - synced_at)) if synced_at else None
            return {
                "ok": True,
                "query": "",
                "limit": len(combined),
                "cursor": "",
                "next_cursor": "",
                "results": combined,
                "total": len(combined),
                "registry_ok": registry_ok,
                "mcphq_ok": mcphq_ok,
                "notice": " ".join(notices),
                "cached": True,
                "cache_age_s": cache_age,
                "sources": self._source_list(),
                "never_installs": True,
                "never_runs": True,
                "private_note": "Private servers stay on this PC and never appear in this list.",
            }

    # ---------- private local servers ----------

    def _read_private(self):
        if not self.private_file.is_file():
            return []
        try:
            data = json.loads(self.private_file.read_text(encoding="utf-8"))
        except Exception:
            return []
        rows = data.get("private") if isinstance(data, dict) else data
        return [r for r in (rows or []) if isinstance(r, dict)]

    def _write_private(self, rows):
        _atomic_write(self.private_file, {"format": "bubba-private-mcps-v1", "private": rows})

    @staticmethod
    def _public_private(rec):
        key = rec.get("key") or ""
        return {
            "id": rec.get("id") or "",
            "name": rec.get("name") or "",
            "kind": rec.get("kind") or "",
            "command": rec.get("command") or "",
            "args": list(rec.get("args") or []),
            "folder": rec.get("folder") or "",
            "url": rec.get("url") or "",
            "key_set": bool(key),
            "key_masked": _mask_key(key) if key else "",
            "created": rec.get("created") or "",
            "never_uploaded": True,
            "private": True,
        }

    def list_private(self):
        return [self._public_private(r) for r in self._read_private()]

    def save_private(self, body):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        name = " ".join(str(body.get("name") or "").split())
        if not name:
            raise ValueError("Private server name is required")
        if len(name) > 80:
            raise ValueError("Private server name must be at most 80 characters")
        command = str(body.get("command") or "").strip()
        folder = str(body.get("folder") or "").strip()
        url = str(body.get("url") or "").strip()
        for label, val in (("Command", command), ("Folder", folder), ("URL", url)):
            if "\n" in val or "\r" in val:
                raise ValueError(f"{label} must be one line")
        if url:
            parts = urlsplit(url)
            if parts.scheme not in ("http", "https") or not parts.hostname:
                raise ValueError("URL must start with http:// or https:// and name a host")
        if not (command or folder or url):
            raise ValueError("Add a command, a folder or a URL for this private server")
        args_in = body.get("args")
        if isinstance(args_in, str):
            args = [a.strip() for a in args_in.splitlines() if a.strip()] if "\n" in args_in else args_in.split()
        elif isinstance(args_in, list):
            args = [str(a) for a in args_in if str(a).strip()]
        else:
            args = []
        if any("\n" in a or "\r" in a for a in args):
            raise ValueError("Arguments must be one line each")
        kind = "command" if command else ("url" if url else "folder")
        key_in = body.get("key")
        key = "" if key_in is None else str(key_in).strip()
        if "\n" in key or "\r" in key:
            raise ValueError("Key or token must be one line")
        if len(key) > 2000:
            raise ValueError("Key or token is too long")
        sid_in = str(body.get("id") or "").strip().lower()
        rows = self._read_private()
        existing = None
        if sid_in:
            if not PRIVATE_ID_RE.fullmatch(sid_in):
                raise ValueError("Private server ID is not valid")
            existing = next((r for r in rows if r.get("id") == sid_in), None)
        if existing is not None:
            sid = existing["id"]
            if key == "" and not body.get("clear_key"):
                key = str(existing.get("key") or "")
        else:
            sid = _slug(name)
            if not PRIVATE_ID_RE.fullmatch(sid):
                raise ValueError("Private server name must start with a letter and use letters, digits or dash")
            n = 2
            base_sid = sid
            while any(r.get("id") == sid for r in rows):
                suffix = f"-{n}"
                sid = (base_sid[:24 - len(suffix)].rstrip("-") + suffix)
                n += 1
        rec = {"id": sid, "name": name, "kind": kind, "command": command, "args": args,
               "folder": folder, "url": url, "key": key,
               "created": (existing or {}).get("created") or _iso_now()}
        with self._lock:
            rows = [r for r in self._read_private() if r.get("id") != sid]
            rows.append(rec)
            self._write_private(rows)
        self.log(f"mcp private saved id={sid} kind={kind} key_set={bool(key)}")
        out = self.this_computer()
        out["saved"] = self._public_private(rec)
        out["note"] = f"Saved private server {name}. It stays on this PC and is never uploaded."
        return out

    def delete_private(self, body):
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object")
        sid = str(body.get("id") or "").strip().lower()
        if not PRIVATE_ID_RE.fullmatch(sid):
            raise ValueError("Private server ID is not valid")
        with self._lock:
            rows = self._read_private()
            keep = [r for r in rows if r.get("id") != sid]
            if len(keep) == len(rows):
                raise ValueError(f"Private server not found: {sid}")
            self._write_private(keep)
        self.log(f"mcp private deleted id={sid}")
        out = self.this_computer()
        out["note"] = "Deleted private server. Other servers on this PC are unchanged."
        return out

    def this_computer(self):
        configured = []
        if self.mcp_store is not None:
            try:
                listed = self.mcp_store.list_servers()
                configured = listed.get("servers") if isinstance(listed, dict) else []
            except Exception:
                configured = []
        return {
            "ok": True,
            "configured": configured or [],
            "private": self.list_private(),
            "private_file": self._rel(self.private_file),
            "note": "Servers already set up in BubbaAI, plus private entries. "
                    "Private entries stay on this PC and are never uploaded.",
            "never_uploaded": True,
        }

    def _rel(self, path):
        try:
            return Path(path).resolve().relative_to(self.root.resolve()).as_posix()
        except Exception:
            return str(path)
