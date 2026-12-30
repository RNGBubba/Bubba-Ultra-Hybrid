# Troubleshooting Basics

Status: written 2026-12-30 for vault batch 3. Level: Beginner and User. Path: P1.
Folder: `00 Start here\`.

This note lists the common problems on a first run or a normal day. Each row gives the
**symptom** (what you see), the **cause** (why it happens) and the **fix**. A **port** is a
numbered door on this PC. The **front door** is llama-swap on port 8080. The **website** is
the page on port 8089. Plain meanings of more words are in [[Words - Website, Chat and Coding]]
and [[Words - Models and Engine]].

## Symptom, cause and fix

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `[FAIL] ... port 8089 on 127.0.0.1 is already in use by pid ...; refusing to start` | Another program, or an old copy of the stack, holds a stack port. | Run `Stop-Bubba.cmd`. If the message still names a process ID, close that program by its name or reboot. Check the port map in [[Server and Ports]]. |
| Start stops with a missing tool or model file message | The clone missed Git LFS files, or the 8 model files were not downloaded. | Run `git lfs install` before the clone, or run `git lfs pull`. Then run `download-bubba.cmd` and check the table in [[Get the Models With One Script]]. |
| A tool file is very small and has no real size | A ZIP download gave a Git LFS pointer file instead of the real DLL. | Clone with git after `git lfs install`. See [[Clean Clone, Git LFS and History Hygiene]]. |
| The launcher says the model files are missing but the site still opens | The site starts without models so you can use Add Model or Settings. | Run the download script or add a model source in 03 Models. Then restart. |
| A model fails to load with a CUDA or device error | The NVIDIA driver is missing or too old for the CUDA 13.5 build. | Install a current NVIDIA driver with CUDA 13.5 support. Check that `nvidia-smi` lists the GPU. See [[Engine]]. |
| A test or trainer fails on an import such as `torch` or `peft` | The optional Python packages are not installed. The site itself needs only the Python standard library. | Run first start again with `Start-BubbaAI.cmd` or read [[Python Requirements]]. |
| `python` is not found, or the launcher says `Python 3.12 or newer was not found or does not run` | Python is missing from PATH, or the version is too old or does not run. | Install Python 3.12 or newer and tick the PATH option. Check with `python --version`. |
| `Stop-Bubba.cmd` prints `Stop FAILED. Read the messages above.` | The stop script reported a problem above this line; the wrapper does not guess the cause. | Read the lines above the failure line. They name the port, process ID or worker that did not stop. Run `Stop-Bubba.cmd` again after you close that program. |
| The site does not open in the browser | The browser open failed, or the website service is not healthy. | Open `http://127.0.0.1:8089/` yourself. Run `python -B scripts/start_bubba.py --no-browser` to see the start lines in the terminal. See [[Launchers and Start Stop Flow]]. |
| A page load gives error 403 | The Host or Origin header is not this PC on the right port. | Type `http://127.0.0.1:8089/` in the address bar. Do not open the site through a proxy or a different host name. |
| Stop reports a port is still open | A recorded process did not exit in time, or another copy holds the port. | Run `Stop-Bubba.cmd` again. Read the owner process ID it prints and close that program. See [[Launchers and Start Stop Flow]]. |
| A download says not enough free disk space | The drive that holds the data folder has less space than the 8 model files need (about 12.71 GB). | Free space, or pick another data folder with `Start-BubbaAI.cmd --models-dir PATH`. |
| The first start wizard stopped halfway | Answers are saved after every step, so the run stopped before the end. | Run `Start-BubbaAI.cmd` again. It continues from the saved step. Run `--first-start` to ask all questions again. |

## Two diagnostic walk-throughs

### Walk 1: check Python, the tools folder and the model files

Open a terminal in the project folder and run these checks one at a time:

```
python --version
python -B scripts/start_bubba.py --no-browser
```

The first line must show 3.12 or newer. The second line starts the stack without opening a
browser. Read the printed lines. `[ok]` means a service answered its health check. A
`[FAIL]` line names the port and the owner process ID. A `[note]` about missing model files
means the site starts but a chat needs a model source. Stop the stack with `Stop-Bubba.cmd`
or Ctrl+C in that terminal.

### Walk 2: check one model file hash

The download script checks every file by SHA-256, a fingerprint of the file bytes. To check
one file by hand in PowerShell:

```
Get-FileHash "<data folder>/models/Qwen3.5-4B-Q4_K_M.gguf" -Algorithm SHA256
```

Compare the result with the hash in `START.md` section 4 and in
[[GGUF, KV Cache and Quantization]]. If it differs, run `download-bubba.cmd` again. The
script resumes a `.part` file and skips a file that already matches.

## Before a repair

Take a backup before you delete data or change config: `python -B scripts/backup.py --label
"before repair"`. See [[Backups and Restore]] and the website recovery steps in
[[Website Troubleshooting and Recovery]].

## Links

- Hub: [[Fresh Project - Stack]], [[First Start Walkthrough]]
- Siblings: [[Daily Use Guide]], [[Python Requirements]]
- Related: [[Launchers and Start Stop Flow]], [[Server and Ports]], [[Paths and Portability]], [[Engine]], [[Backups and Restore]], [[Get the Models With One Script]], [[Website Troubleshooting and Recovery]]
- [[Index]]
