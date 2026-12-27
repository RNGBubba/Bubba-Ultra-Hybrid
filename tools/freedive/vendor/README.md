# FreeDive vendored runtime and wheels

This folder ships the Python runtime and the pinned libraries that FreeDive's
brain uses. Nothing is downloaded at install time and nothing is written to the
system drive. A clean Hugging Face download of this project must run with no
internet connection.

Layout expected by the launcher (`config/freedive.json`):

| Path | What it is |
| --- | --- |
| `vendor/python/` | Embeddable Python 3.12.10 for Windows x86_64 (downloaded from python.org; `python-3.12.10-embed-amd64.zip`, SHA-256 `4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3`). |
| `vendor/wheels/` | The pinned wheel files for cp312 / win_amd64 listed in `requirements-freedive.txt` (no source archives). |
| `vendor/venv/` | The working environment: embeddable Python 3.12 plus the pinned wheels in `venv/Lib/site-packages`. `pythonExe` in the config points at `vendor/venv/python.exe`. |
| `vendor/requirements-freedive.txt` | Exact pins copied from FreeDive v0.6.2 `pyproject.toml`. |
| `vendor/runtime-ready.json` | Written only when the runtime and every wheel are present and verified by the offline install step. |
| `vendor/install-offline.cmd`, `vendor/install-offline.sh` | Rebuild `vendor/venv` (or a target folder given as the first argument) from the vendored Python and wheels, with `--no-index`. |

The helper (`scripts/freedive_helper.py`) runs under this runtime with the
vendored source (`tools/freedive/src`) on the import path. It refuses to start
when the runtime is absent and answers with the plain error "FreeDive is off:
the vendored runtime is not installed at ...".

Notes:

- `pyjwt` in `requirements-freedive.txt` is pinned `2.15.1` (same as FreeDive's
  `pyproject.toml`). The first vendored copy had `15.1.1`, which does not exist
  on PyPI; it was corrected to the upstream pin.
- `pywin32-312` has no line in the requirement file; pip pulls it as a
  dependency of `mcp==1.30.0` on Windows. It is vendored in `wheels/` too.
- Optional FreeDive extras are not vendored: `shield` (winrt-* OCR packages),
  `local-stt` (onnxruntime/onnx-asr and voice models) and `voice`
  (sounddevice). The helper does not need them for capture and input; the
  privacy shield reports itself unavailable when winrt is missing.
- Install/tests set `TMP`, `TEMP` and `PIP_CACHE_DIR` inside this folder, and
  the service points FreeDive's home, cache and temp under `data/freedive`.
