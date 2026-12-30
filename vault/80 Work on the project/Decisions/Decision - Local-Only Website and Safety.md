# Decision - Local-Only Website and Safety

Status: written 2026-12-30 for vault batch 3. Level: Builder and Maintainer. Path: P4.
Folder: `80 Work on the project\Decisions\`.

**Loopback** is the local address `127.0.0.1`. A service that binds loopback answers only programs on the same PC. **Local-only** means no other computer can reach the service. This note records why the BubbaAI services stay local, and which guards keep it that way. The fuller threat list is in [[Security Model and Threat Model]].

## The decision

| Question | Choice | Live place |
| --- | --- | --- |
| Where do the services listen? | Loopback only, on fixed ports 8080 to 8090. | `config/website.json` `service.host`, `config/memory.json` `service.host`, `config/jspace.json`, `config/graph.json`, `config/freedive.json` |
| Is there a site login? | No. The site is for one person on one PC and shows a local-only badge. | `website/index.html`, `website/app.js` |
| How are requests guarded? | One shared guard checks Host, Origin, JSON content type and body size. | `scripts/service_guard.py` |
| Can the browser read saved data? | No. `website/data/` is blocked by the static file server. | `scripts/website_service.py` |
| Can another local program use the model front door? | Only with the serving key when the key switch is on. | `scripts/serving_auth.py`, `config/serving-auth.json` (local, never committed) |
| What about computer control? | FreeDive is an optional switch, off by default. It uses its own loopback bridge and the do-not-touch guard. | `scripts/freedive_service.py`, `scripts/do_not_touch.py`, [[Do-Not-Touch List]] |

## The guards in plain words

- **Host check:** the `Host` header must name `127.0.0.1` or `localhost` on the service's own port. A wrong Host gets HTTP 403.
- **Origin check:** if a request carries an `Origin` header, it must be the site's own origin on 8089. This stops another website from making your browser call the local site. This trick is called **CSRF** (cross-site request forgery). The tool services accept only the website on 8089 as caller.
- **JSON check:** a POST must send `Content-Type: application/json`. A wrong type gets HTTP 415.
- **Body cap:** a normal POST body is capped at 2,000,000 bytes and must be a JSON object. An over-cap body gets HTTP 413.
- **Rejected-body drain:** on a 403, 413 or 415, the service reads and discards a bounded part of the body, then closes cleanly. This lets the client read the error reply.
- **Static data block:** the website serves page files from `website/` only. Any path that reaches `website/data/` is refused. `website/data/` holds chats, usage, keys, themes and runs.
- **CSP:** the page sends a Content-Security-Policy header that allows only same-origin files. There are no external scripts, styles or fonts.
- **Serving key:** the key switch adds `apiKeys` to a runtime copy of the llama-swap config. The tracked config never holds the key.

## Worked example: a refused POST

Another page sends this request:

```
POST http://127.0.0.1:8089/api/chat
Origin: http://example.invalid
Content-Type: application/json

{"message": "hello"}
```

The guard sees that the Origin is not the site on port 8089. It replies with HTTP 403 and a short JSON error that says `cross-origin POST blocked; Origin must match this local site`. Nothing reaches the chat handler.

A request from the site itself sends the same origin:

```
POST http://127.0.0.1:8089/api/chat
Origin: http://127.0.0.1:8089
Content-Type: application/json

{"message": "hello"}
```

That request passes the guard and goes to the chat route.

## Trust boundaries

```
Other websites in the browser ---X--> website 127.0.0.1:8089
                                      (Host, Origin, JSON, body cap, CSP)
Browser on this PC ------------------> website 8089 (same origin)
Website / scripts -------------------> memory 8084, J-Space 8087, graph 8088
                                      (loopback only, website Origin only)
Website -----------------------------> llama-swap 8080 (serving key if on)
Website -----------------------------> FreeDive bridge 8090 (optional, own token)
website/data/ -----------------------> never served
```

## FreeDive is the one outside exception

When the FreeDive switch is on, the helper can send screen images and requests to the service chosen in FreeDive. It is off by default, needs consent, and obeys the deny list in `config/computer-scope.json`. See [[Computer Use Scope and Stop]] and [[Public Data and Privacy]].

## Links

- Glossary: [[Words - Training, Benchmarks, Safety and Release]]

- Hub: [[Decision Register]]
- Siblings: [[Decision - New Build Only]], [[Decision - Modes, Routing and Tool Precedence]], [[Dropped and Rejected Ideas]]
- Related: [[Security Model and Threat Model]], [[Public Data and Privacy]], [[Server and Ports]], [[Serving Front Door and API Key]], [[Do-Not-Touch List]], [[Vault Rules - HARD]], [[Index]]
