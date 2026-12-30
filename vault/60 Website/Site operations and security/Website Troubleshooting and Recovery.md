# Website Troubleshooting and Recovery

Status: written 2026-12-30 for vault batch 3. Level: User and Maintainer. Path: P2 and P4.
Folder: `60 Website\Site operations and security\`.

This note is a diagnosis tree for the local website. A **launcher** is one of the start or stop files a user runs, such as `Start-BubbaAI.cmd` or `Stop-Bubba.cmd`. The GPU is the graphics card that runs the model. A backup **slot** is one of five rotating backup folders. Start with the symptom, check the likely cause, then apply the fix. Make a backup before any repair that changes files: `python -B scripts/backup.py --label "before repair"`. The backup tool verifies the copy before it rotates an old slot.

## Symptom to cause to fix

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Site does not open on `http://127.0.0.1:8089` | The stack is not running, or the website service failed at start | Run the launcher (`Start-BubbaAI.cmd` or the `.sh` wrapper). Read the launcher output. Run `python -B scripts/launcher_check.py` for a light check on a temporary port with a fake llama-swap. |
| Start fails with a busy port | Another program owns 8089 or a stack port | `scripts/start_bubba.py` stops loudly instead of starting a second server on a busy port. Find the owner with `stop_bubba.py` helpers or close the other program, then start again. |
| Page says 403 | Wrong `Host` or foreign `Origin` | Open the site as `127.0.0.1:8089` or `localhost:8089`. A proxy or another site name is refused on purpose. |
| Page says 415 | A `POST` was sent without `Content-Type: application/json` | Send JSON and set the header. The browser page already does this. |
| Page says 409 while starting a benchmark or model action | The GPU is busy or another run holds the lock | Wait for the other run or app to finish. The reply says `busy: true` or `waiting_for_gpu: true` with a plain reason. |
| Page shows a 413 | The request body is over the 2,000,000 byte limit | Use the coding write route for large text files, or split the data. |
| Old look or old theme stays after a change | Browser cache, or an active theme file is broken | Reload the page. Open **05 Settings > Appearance** and press **Reset everything to System**. A broken `theme.json` falls back to the System look. |
| Disk full or write refused | Free space below the reserve | A coding write keeps 16 MiB free (`minFreeBytesReserve` in `config/coding.json`). Free space, then retry. The backup tool also stops before the 400 GB backup cap. |
| Data looks wrong or lost | A bad edit, a failed test, or a crash | Stop the stack. Run `python -B scripts/website_data_check.py --json` to read counts and file hashes without changing anything. Restore the files from a dated folder under `backups`. |
| Stop does not end a service | Port owner mismatch or a worker still running | `scripts/stop_bubba.py` checks the saved process ids (the numbers the operating system gives running programs) and their ownership before it stops a process. Run the stop launcher again, or use the shutdown route `/admin/shutdown`. |
| One run says "Stopped: the website closed before this benchmark run finished" | The website closed while a benchmark run was active | Start the site again. Saved answers are kept. Open the Benchmarks page and resume the run. See [[Benchmark Run Controls and Resume]]. |

## Three incident walk-throughs

**Incident 1: the site does not open after a reboot.**
Open a terminal in the project folder and run `python -B scripts/start_bubba.py --no-browser`. The service answers `/health` with its own name. If it fails on a busy port, read the port number in the error and close the program that holds it. Then open `http://127.0.0.1:8089` in the browser.

**Incident 2: a benchmark will not start.**
The page shows a busy message. Read the reason line: it names another benchmark run, a fine-tune worker or the GPU use percent. Wait for the other job, or open **05 Settings > Benchmarks** and press Stop on the active run. When the card says the GPU is clear, press Start again.

**Incident 3: a theme file broke the look.**
The page falls back to the System look and reports the bad theme in the list. Open **05 Settings > Appearance**, pick **System**, then delete or fix the broken user theme. If the cache file is missing, the server rebuilds the active CSS on the next request. See [[Appearance, Theme Schema and Editor]].

## Diagnosis flow

```
site problem
   |
   +--> site down? ---------> launcher / start_bubba.py / launcher_check.py
   |
   +--> HTTP 403/415/413/409 -> read the error sentence -> fix host, origin, type, size or wait
   |
   +--> look wrong? ---------> Settings > Appearance -> Reset to System -> reload
   |
   +--> disk or data? -------> backup first -> website_data_check.py --json -> restore from backups
   |
   +--> stop problem? -------> stop launcher -> stop_bubba.py ownership check -> /admin/shutdown
```

## Safe repair order

1. Stop the stack with the stop launcher.
2. Make a backup with a clear label.
3. Run the read-only check (`website_data_check.py --json`) and read the counts.
4. Change one thing, then start the stack and test with a light check (`launcher_check.py`).
5. Record the fault and the fix in the vault log.

## Links

- Hub: [[Trainer Website]]
- Siblings: [[Website Service Architecture]], [[Front End, Static Files and CodeMirror]], [[Website Config, Data Folders and Privacy]], [[Website Request Guards and API Surface]], [[Website QA and Browser Testing]]
- Related: [[Server and Ports]], [[Launchers and Start Stop Flow]], [[Paths and Portability]], [[Decision - Paths and Setup]], [[Words - Website, Chat and Coding]], [[Index]]
