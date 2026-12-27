# FreeDive vendored runtime and wheels

This folder ships the Python runtime and the pinned libraries that FreeDive's
brain uses. Nothing is downloaded at install time and nothing is written to the
system drive. A clean Hugging Face download of this project must run with no
internet connection.

Layout expected by the launcher (`config/freedive.json`):

| Path | What it is |
| --- | --- |
| `vendor/python/python.exe` | FreeDive's own Python 3.12 runtime (`pythonExe` in the config). |
| `vendor/wheels/` | The pinned wheel files listed in `requirements-freedive.txt`. |
| `vendor/requirements-freedive.txt` | Exact pins copied from FreeDive v0.6.2 `pyproject.toml`. |
| `vendor/runtime-ready.json` | Written only when the runtime and every wheel are present and verified. |

The helper (`scripts/freedive_helper.py`) runs under this runtime with
`PYTHONPATH` pointing at our vendored copy of the source (`tools/freedive/src`).
It refuses to start when the runtime is absent and answers with the plain error
"FreeDive is off: the vendored runtime is not installed at ...".

This folder holds no runtime or wheels in the owner's working copy yet: the
source archive on this PC had no Python runtime, no wheels, and the build rule
forbids internet installs. Put the offline runtime bundle here (or point
`pythonExe` at a runtime that is already inside the project) to switch the real
helper on. `tools/freedive/src` is our vendored source of truth (v0.6.2); no
install-time download or network call is made by the launcher or the helper.
