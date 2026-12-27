# OpenSSL 3.0.16 notice and attribution

Checked 2026-12-27 (pass 117).

The CPython 3.12.10 embeddable runtime in `tools/freedive/vendor/python/` ships these OpenSSL files:

- `libcrypto-3.dll` (5,231,472 bytes; SHA-256 `ccfffddcd3defb8d899026298af9af43bc186130f8483d77e97c93233d5f27d7`)
- `libssl-3.dll` (794,992 bytes; SHA-256 `007142039f04d04e0ed607bda53ce095e5bc6a8a10d26ecedde94ea7d2d7eefe`)

The runtime reports `OpenSSL 3.0.16 11 Feb 2025` (checked with `ssl.OPENSSL_VERSION` from the shipped `python.exe`). The build pins in CPython v3.12.10 `PCbuild/get_externals.bat` are `openssl-bin-3.0.16.2` and `openssl-3.0.16`.

## Licence and attribution

OpenSSL 3.0 and later are under the Apache License, Version 2.0 (https://www.openssl.org/source/license.html).

Full licence text: `LICENSES/OpenSSL-3.0.16-LICENSE.txt` (byte-for-byte copy of `LICENSE.txt` at OpenSSL tag `openssl-3.0.16`, 10,175 bytes, 177 lines, SHA-256 `7d5450cb2d142651b8afa315b5f238efc805dad827d91ba367d8516bc9d49e7a`; source https://raw.githubusercontent.com/openssl/openssl/openssl-3.0.16/LICENSE.txt).

Attribution line for the package notices:

> "OpenSSL 3.0.16 (11 Feb 2025) — Copyright by The OpenSSL Project Authors. All Rights Reserved. Licensed under the Apache License, Version 2.0."

Source: The OpenSSL Project, https://www.openssl.org/ ; release tag https://github.com/openssl/openssl/tree/openssl-3.0.16 .

## What Apache-2.0 requires here

- Section 4(a): give recipients a copy of the licence. The full Apache-2.0 text ships as `LICENSES/OpenSSL-3.0.16-LICENSE.txt`, listed in `THIRD-PARTY-NOTICES.md` and `LICENSES/README.md`.
- Section 4(b): modified files must carry prominent notices that they were changed. The two DLLs are unmodified copies from the CPython runtime; their hashes are recorded above.
- Section 4(c): in Source form, retain copyright, patent, trademark and attribution notices. This package distributes object code only; the notices stay in the binaries and in the upstream source tag.
- Section 4(d): if the work ships a NOTICE file, include its attribution notices. The OpenSSL `openssl-3.0.16` tag has no `NOTICE` file (checked 2026-12-27; the repository path returns HTTP 404). Its `ACKNOWLEDGEMENTS.md` points to the OpenSSL thanks page (https://www.openssl.org/community/thanks.html); there is no NOTICE text to copy.
- No OpenSSL endorsement is claimed.
