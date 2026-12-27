# CPython 3.12.10 embeddable runtime: other third-party notices

Checked 2026-12-27 (pass 117). The Python runtime in `tools/freedive/vendor/python/` is `python-3.12.10-embed-amd64.zip` from https://www.python.org/ftp/python/3.12.10/. Its own `LICENSE.txt` (copy at `LICENSES/Python-3.12.10-LICENSE.txt`) covers PSF-2.0 and includes full notices for bzip2, libffi and historical Tcl/Tk/HTML Library parts. This file records the components in the runtime whose notices were missing or needed a separate file.

| Component in `tools/freedive/vendor/python/` | Version | Licence | Notice location in this repo |
| --- | --- | --- | --- |
| OpenSSL (`libcrypto-3.dll`, `libssl-3.dll`) | 3.0.16 (11 Feb 2025) | Apache License 2.0 | `LICENSES/OpenSSL-3.0.16-NOTICE.md`; full text `LICENSES/OpenSSL-3.0.16-LICENSE.txt` |
| SQLite (`sqlite3.dll`, `_sqlite3.pyd`) | 3.49.1 | Public domain | `LICENSES/SQLite-3.49.1-NOTICE.md` |
| Expat (`pyexpat.pyd`) | 2.7.1 | MIT | Full text `LICENSES/Expat-2.7.1-COPYING.txt`; runtime reports `expat_2.7.1` |
| mpdecimal (`_decimal.pyd`) | 2.5.1 | BSD-2-Clause, Copyright (c) 2008-2020 Stefan Krah | Full text `LICENSES/mpdecimal-2.5.1-LICENSE.txt`; runtime reports `__libmpdec_version__` 2.5.1 |
| XZ Utils liblzma (`_lzma.pyd`) | 5.2.5 | Public domain (liblzma) | Full text `LICENSES/liblzma-5.2.5-COPYING.txt`; CPython v3.12.10 external pin `xz-5.2.5` |
| zlib (`python312.dll`, `_hashlib.pyd`, `_ssl.pyd` and others) | 1.3.1 | zlib licence, Copyright (C) 1995-2022 Jean-loup Gailly and Mark Adler | Full text `LICENSES/zlib-1.3.1-LICENSE.txt`; runtime reports `ZLIB_VERSION` 1.3.1 |
| libffi (`libffi-8.dll`) | 3.4.4 | MIT, Copyright (c) 1996-2022 Anthony Green, Red Hat, Inc and others | Full text already in `tools/freedive/vendor/python/LICENSE.txt`; CPython v3.12.10 external pin `libffi-3.4.4` |
| bzip2 (`_bz2.pyd`) | 1.0.8 | bzip2 licence, Copyright (C) 1996-2019 Julian R Seward | Full text already in `tools/freedive/vendor/python/LICENSE.txt`; pin `bzip2-1.0.8` |
| Microsoft Visual C++ runtime (`vcruntime140.dll`, `vcruntime140_1.dll`) | 14.42.34438.0 | Microsoft Visual Studio licence terms (redistributable runtime) | Microsoft terms: https://visualstudio.microsoft.com/license-terms/ ; no Microsoft licence file is in the embed zip |

Notes:

- libffi and bzip2 are listed above because they are in the runtime, but their full notices already ship in `tools/freedive/vendor/python/LICENSE.txt`; no separate copy is needed.
- Tcl/Tk is **not present** in this embeddable runtime: there is no `tcl` or `tk` folder and no `_tkinter.pyd`. The Tcl/Tk mention in `LICENSE.txt` is historical text from CPython's source licence file.
- The embedded package is CPython's own embeddable zip. Other `.pyd` files use Windows system libraries, which are not redistributed here; or the CPython standard library, which is covered by `LICENSE.txt`.
- There is no `python312.zip` third-party code beyond the Python standard library.
