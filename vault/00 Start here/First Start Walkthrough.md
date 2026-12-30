# First Start Walkthrough

Status: written 2026-12-29 for vault batch 2. Level: Beginner. Path: P1.
Folder: `00 Start here\`.

This note shows what happens on the very first run of BubbaAI. **First start** is the short setup
wizard that runs before the services start. It asks a few plain questions and saves every answer
at once. A **setup marker** is the small file `config/setup.json` that records the answers and says
whether first start is done.

## What starts the wizard

`Start-BubbaAI.cmd` (or `Start-BubbaAI.sh` from Git Bash on Windows) runs
`scripts/start_bubba.py`. The start script calls `scripts/first_start.py` before it starts any
service. When `config/setup.json` says `first_start_done` is `true`, the wizard is skipped and the
stack starts right away. To ask the questions again, pass `--first-start`. To pick a new models
and data folder, pass `--models-dir PATH`.

## The questions, in order

| Step | What the wizard does | Why |
| --- | --- | --- |
| 1. Folder | Asks where to keep models and data. The default is `model` beside the script. | Keeps large files out of the program folder when you want. The answer becomes `data_root` in `config/paths.json`. |
| 2. Requirements | Checks Python 3.12 or newer, free disk space (it notes about 16 GiB for the 8 model files), and the tools folder. | Tells you plainly what is missing before anything starts. |
| 3. Packages | Offers to install the optional Python packages from `requirements.txt`. | Only the trainer, export and public benchmark helpers need them. The site and services use the Python standard library. |
| 4. Models | Offers to run the download script for the 8 model files (about 12.71 GB). | Loads no model. It only calls `download-bubba.cmd` or `download-bubba.sh` with your chosen folder. |
| 5. Extra folders | Checks busy ports and asks about Fine-tuner folders. | Stops a clash before the stack starts on a port that is already in use. |
| 6. Apply | Asks before it writes any config file. | An existing config file is backed up first, and nothing changes until you say yes. |

Every answer is written to `config/setup.json` after its step. A stopped run continues from the
saved step instead of asking again. Nothing is deleted.

## Decision flow

```
Start-BubbaAI.cmd
        |
        v
scripts/start_bubba.py
        |
        v
setup.json says first_start_done = true? ---- yes ----> start the stack
        |
       no
        v
[1] choose models/data folder  -> data_root
        |
        v
[2] check requirements, disk, tools ---- missing? ----> plain message, stop or skip
        |
        v
[3] install packages? ---- yes ----> pip install requirements.txt
        |
        v
[4] download the 8 model files? ---- yes ----> download-bubba with your folder
        |
        v
[5] busy ports and Fine-tuner folders
        |
        v
[6] write configs? ---- yes ----> back up old configs, write paths and setup.json
        |
        v
start the stack (see [[Launchers and Start Stop Flow]])
```

## Example first-run transcript

This is an example of the shape of the conversation, not a real run log:

```
BubbaAI first start
Where should BubbaAI keep models and data? [model]:
Python 3.12 or newer: OK
Free disk: 84.2 GiB free, about 16 GiB needed for the 8 model files
Optional packages missing (trainer, export, benchmark helpers). Install now? [y/N]: n
Download the 8 model files (about 12.71 GB) now? [y/N]: y
  running download-bubba.cmd "<project folder>\model\models"
  RESULT: PASS, 8 files, 12707151680 bytes
Ports 8080 to 8090: free
Fine-tuner checkpoint folder [keep default]:
Write these settings to config? [Y/n]: y
setup saved: config/setup.json
starting memory 8084, J-Space 8087, graph 8088, website 8089, FreeDive 8090, llama-swap 8080
[ok] opened http://127.0.0.1:8089 in your default browser
```

On the second run the wizard asks nothing. The messages show only the checks and the start
sequence. The `--first-start` flag is the normal way to change the folder later.

## Python versions

The launchers accept Python 3.12 or newer. The project is tested on Python 3.15.2 and the pinned
trainer packages in `requirements.txt` target Python 3.12. See [[Python Requirements]] for the
CUDA and CPU-only install ways.

## Links

- [[Fresh Project - Stack]]
- [[Python Requirements]]
- [[Launchers and Start Stop Flow]]
- [[Paths and Portability]]
- [[Server and Ports]]
- [[Start Here]]
- [[Daily Use Guide]]
- [[Troubleshooting Basics]]
- [[Index]]
