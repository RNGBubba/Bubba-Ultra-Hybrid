# Launchers and Start Stop Flow

Status: written 2026-12-29 for vault batch 2. Level: Beginner and Builder. Path: P1 and P3.
Folder: `20 Server and engine\`.

A **launcher** is the small file you double-click to run the project. Here the launchers are
`Start-Bubba.cmd` and `Start-Bubba.sh` (the start, with the first-start check), and
`Stop-Bubba.cmd` and `Stop-Bubba.sh`.
The `.cmd` files run on Windows. The `.sh` wrappers run in Git Bash on Windows and stop with a
plain message on Linux and macOS. A **wrapper** only checks Python and then calls a script in
`scripts\`.

## What the start wrappers do

`Start-Bubba.cmd` checks that `python` is on the path and that it is version 3.12 or newer.
Then it runs `python -B scripts\start_bubba.py %*`, so every extra flag reaches the start script.
`Start-Bubba.sh` does the same check from Git Bash and runs `python -B scripts/start_bubba.py "$@"`.
The start script runs the first-start check and reads all folders from
`config\paths.json` via `scripts\bubba_paths.py`. See [[Paths and Portability]].

`scripts\start_bubba.py` starts the stack in this order:

| Order | Service | Port | Script | Notes |
| ---: | --- | ---: | --- | --- |
| 1 | Memory | 8084 | `scripts\memory_service.py` | Starts its two child model servers only when a tool call needs them (ports 8085 and 8086). |
| 2 | J-Space | 8087 | `scripts\jspace_service.py` | No model weights. |
| 3 | Graph | 8088 | `scripts\graph_service.py` | No model weights. |
| 4 | Website | 8089 | `scripts\website_service.py` | Serves the page and the JSON API. |
| 5 | FreeDive helper | 8090 | `scripts\freedive_service.py` | Optional computer-use helper. It starts only when its switch is enabled. |
| 6 | llama-swap | 8080 | `tools\llama-swap\v284\llama-swap.exe` | Last, with `config\llama-swap.yaml`. Loads models on demand. |

The **port map** lives in one place, `scripts\service_guard.py` (`PORTS`). The start script uses it
for every service. **Health check** means asking each service `GET /health` until it answers with
its own service name and port. A service that already answers on its port is skipped, not started
twice. A port held by a different program makes the start fail loudly with exit code 1.

**PID** means process ID, the number Windows gives a running program. After each start the script
writes the recorded PIDs to `logs\bubba-pids.json`, together with the image path and the script or
llama-swap config. That record is what the stop script trusts.

## Browser open and skip

After the website health check passes, `announce_website` opens `http://127.0.0.1:8089` in the
default browser and prints that it did. Use `--no-browser` or set `BUBBA_NO_BROWSER=1` to skip the
browser. The address is always printed.

## Stop flow

`Stop-Bubba.cmd` calls `scripts\stop_bubba.py`. The stop script never kills by program name. For
every recorded PID it checks that the PID is alive, that the running image path matches the
recorded image path, and that the recorded script or llama-swap config appears in the command
line. For a Python service it sends `POST /admin/shutdown` only after the recorded PID, image and
script match and the **port owner** (the PID listening on that port) is the recorded PID. If a
check fails, it refuses that process and says why.

The stop script then stops recorded processes that are still alive, stops the recorded memory child
PIDs on 8085 and 8086, and stops the saved llama-swap process with its child tree. It waits up to
15 s for the website and 12 s for children. It also cancels running benchmark and fine-tune
workers through their service hooks. The command exits 1 if any stack port stays open.

## Example start log

This is an example of the lines the start script prints, not a real log:

```
[start] memory      port 8084  scripts\memory_service.py
[ok]    memory      healthy (bubba-memory)
[start] jspace      port 8087  scripts\jspace_service.py
[ok]    jspace      healthy (bubba-jspace)
[start] graph       port 8088  scripts\graph_service.py
[ok]    graph       healthy (bubba-graph)
[start] website     port 8089  scripts\website_service.py
[ok]    website     healthy (bubba-website)
[ok]    opened the website in your default browser
[start] llama-swap  port 8080  config\llama-swap.yaml
[ok]    llama-swap  healthy
stack is up
```

## Sequence diagram

```
launcher (.cmd / .sh)
   |
   v
start_bubba.py -- read config\paths.json, check tools and model files
   |
   +--> health probe 8084, 8087, 8088, 8089, (8090 if enabled)
   |        already healthy? skip and record
   |        busy port with foreign owner? fail with exit 1
   |
   +--> start missing services in order, write logs\bubba-pids.json
   |
   +--> wait for /health on llama-swap 8080 with config\llama-swap.yaml
   |
   +--> open http://127.0.0.1:8089 (unless --no-browser)

Stop-Bubba.cmd --> stop_bubba.py
   +--> verify recorded PID, image, script and port owner
   +--> POST /admin/shutdown to Python services, stop memory children, stop llama-swap tree
   +--> confirm ports 8080 to 8090 are closed
```

## Links

- [[Server and Ports]]
- [[First Start Walkthrough]]
- [[Paths and Portability]]
- [[Engine]]
- [[Memory Service API and Tools]]
- [[Index]]
- [[Start Here]]
