# Service Guard and Request Safety

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P3 and P4.
Folder: `20 Server and engine\`.

The **service guard** is one shared set of request checks in `scripts/service_guard.py`.
Every local HTTP service imports it: memory (8084), J-Space (8087), graph (8088), the website
(8089) and FreeDive (8090). A **header** is a line a browser sends before the body, such as
`Host`. The **Origin** header names the page that made a request. `Content-Type` names the
body format. The guard keeps every service on this PC and refuses a request that does not
look local. Plain meanings are in [[Words - Website, Chat and Coding]].

## The checks in one table

| Check | Rule | On failure |
| --- | --- | --- |
| Loopback bind | Every service binds `127.0.0.1` only. | The socket accepts this PC only. |
| Host header | Must be `127.0.0.1:<port>` or `localhost:<port>` for the service's own port. | HTTP 403 |
| Origin header | Absent is allowed for local scripts. If present, it must be `http://127.0.0.1:<port>` or `http://localhost:<port>` for an allowed port. For the tool services the only allowed caller is the website on 8089. | HTTP 403 |
| Other methods | GET and POST have the same Host and Origin check. | HTTP 403 |
| JSON type | Every POST must use `Content-Type: application/json`. | HTTP 415 |
| Body cap | A POST body is capped at 2,000,000 bytes. A `Content-Length` body or a `Transfer-Encoding: chunked` body (sent in size-labelled pieces) is decoded on an accepted POST. | HTTP 413 |
| JSON object | The decoded body must be one JSON object. | HTTP 400 |
| Malformed chunked body | A bad chunk size, a missing final chunk or a cut body fails cleanly. | HTTP 400 with `Connection: close` |
| Request deadline | One deadline covers header reads and body reads for the whole request. | Connection closed |

Error replies are small JSON objects with `ok: false` and an `error` sentence. J-Space, for
example, returns:
`{"ok": false, "error": "local host only (127.0.0.1)"}` with status 403.

## Why the drain step exists

A server that refuses a POST before reading the body leaves unread bytes in the socket.
Windows can then abort the connection, and the client sees a reset instead of the 403, 413 or
415 reply. The guard avoids that:

1. On a rejected POST, `drain_body` reads and throws away up to 1,048,576 bytes (1 MB). The
   wait is capped at 1 s and by the whole-request deadline.
2. The reply sends `Connection: close`.
3. `close_after_reply` flushes the reply, shuts down the write side, then discards any body
   bytes still arriving, for at most 5 s and at most 16 MB.

An over-cap body is refused before any body bytes are read. This keeps a slow or endless
sender from hanging a worker. The guard suite checks 70 KB and 1 MB rejected bodies, a
chunked body, and a 2.1 MB body that gets 413.

## Website-only rules

The website adds its own protections on top of the shared guard:

- The static file server refuses path traversal and blocks the whole `data/` folder. Saved
  chats, keys and runs are never served as page files.
- Every page reply carries a **CSP** (Content Security Policy) header. It blocks inline
  scripts and external links, so the page loads only its own local files.
- API JSON replies use `no-store`; static files use `no-cache`.
- The coding write routes (`/api/coding/write` and `/api/coding/memory`) stream a large
  body to disk instead of holding it in memory. Their limits live in `config/coding.json`:
  `maxBodyBytes` is 2147483648 bytes (2 GiB) and `writeRouteTimeoutS` is 3600 s. A value of
  0 in the other coding keys means no limit.
- `minFreeBytesReserve` in `config/coding.json` keeps 16 MiB free on the target disk before a
  write is refused.

See [[Website Request Guards and API Surface]] and [[Coding Tools, Paged Reads and API]].

## Example: allowed and refused calls

Allowed: a tool call from the website server, or from a local script with no Origin header:

```
POST http://127.0.0.1:8087/tools/jspace_open
Host: 127.0.0.1:8087
Origin: http://127.0.0.1:8089
Content-Type: application/json

{"task": "plan the next step"}
```

Refused, wrong content type (415):

```
POST http://127.0.0.1:8087/tools/jspace_open
Host: 127.0.0.1:8087
Content-Type: text/plain

hello
```

Refused, foreign Origin (403):

```
POST http://127.0.0.1:8087/tools/jspace_open
Host: 127.0.0.1:8087
Origin: http://127.0.0.1:8084
Content-Type: application/json

{}
```

The second example fails because the tool services accept only the website on 8089 as a
caller. A page on another origin cannot make your browser call a local tool service.

## Flow

```
client request
      |
      v
accept on 127.0.0.1:<port>
      |
      v
Host on this port? -- no --> 403 + drain + Connection: close
      |
      v
Origin absent or allowed local page? -- no --> 403 + drain + close
      |
      v
POST needs Content-Type application/json? -- no --> 415 + drain + close
      |
      v
body under 2,000,000 bytes and one JSON object? -- no --> 413/400
      |
      v
route handler (memory / J-Space / graph / website)
```

## Links

- Hub: [[Server and Ports]]
- Siblings: [[Router and Mode Selection]], [[Backups and Restore]], [[Config Generator and Validation]], [[Front Door, Runtime Config and Endpoint Bridge]]
- Related: [[Website Request Guards and API Surface]], [[Security Model and Threat Model]], [[Coding Tools, Paged Reads and API]], [[Memory Service API and Tools]], [[J-Space Tools and Workspace Format]], [[Graph Data Model and Tools]], [[Words - Website, Chat and Coding]]
- [[Index]]
