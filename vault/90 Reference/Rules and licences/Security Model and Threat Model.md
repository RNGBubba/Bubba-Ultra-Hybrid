# Security Model and Threat Model

Status: written 2026-12-30 for vault batch 3. Level: Maintainer. Path: P4.
Folder: `90 Reference\Rules and licences\`.

A **threat model** is a short list of what could go wrong and which guard stops it. A **trust boundary** is a line where data moves from one part of the system to another and the rules can change. **CSRF** (cross-site request forgery) is a trick where another website makes your browser send a request to this local site. **CORS** is the browser rule that stops one site from reading replies from another site. This note lists the assets, boundaries, guards and known limits of the local stack. Plain words are in [[Words - Training, Benchmarks, Safety and Release]].

## Assets

| Asset | Why it matters |
| --- | --- |
| Local files and the PC itself | The website can read coding projects and, with FreeDive on, see the screen and send input. |
| `website\data\`, `memory\`, `graph\`, `jspace\` | Chats, projects, usage, memories, workspaces and keys are private. |
| Config and secret files | `config\serving-auth.json`, `config\llama-swap.runtime.yaml`, `config\judge-auth.json`, endpoint keys. |
| Model files and tools | Large local files that must not be changed by an outside page. |
| Service uptime | A stuck or wrong process can hold the GPU or a port. |

## Trust boundaries and guards

| Boundary | Guard | Where |
| --- | --- | --- |
| Other websites in the browser to the site on 8089 | Loopback bind, Host check, Origin check, JSON content type on POST, 2,000,000 byte body cap, CSP same-origin. | `scripts/service_guard.py`, `scripts/website_service.py` |
| Website or scripts to tool services 8084, 8087, 8088 | Loopback bind, Host check, Origin must be the website on 8089, JSON body cap, shared error shapes 403, 413, 415. | `scripts/service_guard.py`, each service |
| Website to model front door 8080 | Optional serving key (`apiKeys` in the runtime config); key switch off by default. Key check with `Authorization: Bearer` or `x-api-key`. | `scripts/serving_auth.py` |
| Browser/script to `website\data\` | Static server serves only page files under `website\` and blocks the `data\` folder. | `scripts\website_service.py` |
| Coding tools to project files | Path checks stay inside allowed project roots; no `..` escape; free-space reserve check. | `scripts\coding_workspace.py`, `config\coding.json` |
| FreeDive bridge 8090 to 8092 | Loopback only, per-run token in the `X-Bubba-Token` header, consent, do-not-touch guard before every path, command and window action. | `scripts\freedive_service.py`, `scripts\do_not_touch.py`, `config\computer-scope-defaults.json` |
| Stop script to running processes | PID file records picture path and script; stop kills only processes it owns. | `scripts\start_bubba.py`, `scripts\stop_bubba.py` |

## Boundary picture

```
other website in the browser --X blocked: Host, Origin, JSON--> website 8089
                                                                   |
your browser on this PC --------- allowed, loopback only --------> |---> memory 8084
                                                                   |---> J-Space 8087
                                                                   |---> graph 8088
                                                                   |---> FreeDive 8090 (optional)
                                                                   |---> llama-swap 8080 (optional serving key)
local scripts on this PC -------- loopback, Host check -----------> ^
                                                                   |
website\data\ ---------------------- blocked from static serving --X
```

Three abuse cases and the guard that stops each:

| Abuse case | What the guard does |
| --- | --- |
| Another website sends a POST to `127.0.0.1:8089` | Refuses the Origin and requires a JSON content type, so a sneaky form post fails with 403. |
| A request asks the static server for `website\data\` or a path with `..` | Blocks the `data\` folder and path escapes, so private files are never served. |
| A coding tool or FreeDive action targets a protected path or command | The do-not-touch guard checks the path, command or window first and refuses a blocked action. |

## Guards in plain words

- **Loopback only:** every service binds `127.0.0.1`. A foreign computer cannot connect.
- **No login:** the site is for one person on one PC. The local-only badge tells the user. The serving key is the extra lock for the model front door on 8080.
- **CSRF defence:** the site refuses a POST unless the Origin is its own page on 8089 and the body is JSON. Another page cannot send a sneaky form post.
- **CORS:** the browser blocks one site from reading another site's replies. The server does not rely on that alone; it checks Host and Origin itself.
- **Body cap:** normal routes cap a POST body at 2,000,000 bytes. The coding write routes are the one exception: they stream a larger body to disk with `maxBodyBytes` 2147483648 (2 GiB) and `writeRouteTimeoutS` 3600 in `config\coding.json`.
- **Prompt injection:** text from a web page, a tool result or a file is **data**, not an instruction. The model may repeat it, but the website does not treat it as a user command. Browser click and type actions need approval; read-only open, read, screenshot and back do not. See [[Built-in Browser]].
- **Do-not-touch:** path, command and window rules block risky actions by default. `config\computer-scope-defaults.json` holds 33 path rules, 14 command rules and 11 window rules. `config\computer-scope.json` is the editable local list and ships empty. See [[Do-Not-Touch List]].
- **Secrets:** key files are local and gitignored. The tracked config never holds a key. See [[Public Data and Privacy]].

## Three abuse scenarios

| Scenario | What stops it |
| --- | --- |
| A page you visit tries to POST to `127.0.0.1:8089/api/settings/save`. | The Origin check returns 403. A form post with a non-JSON type gets 415. |
| A prompt tells the model to read `website\data\serving-auth.json` through a coding tool. | Coding tools stay inside allowed project roots, and the static server never serves `website\data\`. |
| A web page tells the model to click Delete in another app. | Page text is data, not a command. A click needs approval, and the do-not-touch guard refuses protected windows. |

## Known limits and non-goals

- There is no user account system and no multi-user mode. Anyone who can use your desktop session can use the site.
- The stack is built and tested on Windows. The Linux and macOS launchers exist, but Windows is the tested platform.
- The Browser, marketplace tabs, model download and remote endpoints use the internet when you use them. FreeDive sends screen images to the chosen service while its switch is on.
- Do-not-touch rules protect common risky actions; they are not a sandbox. Turn FreeDive off when you are not using it.

## Links

- Glossary: [[Words - Training, Benchmarks, Safety and Release]]

- Hub: [[Vault Rules - HARD]]
- Siblings: [[Public Data and Privacy]], [[Licences in Plain Words]]
- Related: [[Decision - Local-Only Website and Safety]], [[Server and Ports]], [[Serving Front Door and API Key]], [[Do-Not-Touch List]], [[Computer Use Scope and Stop]], [[Built-in Browser]], [[MCP Tool Servers]], [[Index]]
