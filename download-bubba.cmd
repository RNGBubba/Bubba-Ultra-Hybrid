@echo off
setlocal EnableExtensions EnableDelayedExpansion
set "SCRIPT_DIR=%~dp0"
rem BubbaAI model downloader for Windows (cmd.exe; uses built-in curl.exe,
rem certutil and PowerShell, so no extra installs are needed).
rem
rem Downloads the 8 model files (12,707,151,680 bytes) into one folder.
rem   - Default folder: models\ next to this script. Give a folder as the first argument.
rem   - Checks free disk space first and stops with a clear message if it is too low.
rem   - Resumes a partial download in <name>.part with curl.exe -C -.
rem   - Skips a file that is already complete and matches its SHA-256.
rem   - Verifies size and SHA-256 after each download.
rem   - Prints a final table (OK / FAILED / SKIPPED), exits nonzero if anything failed.
rem
rem Usage:
rem   download-bubba.cmd [TARGET_FOLDER] [--dry-run]
rem
rem   --dry-run  Check free space and existing files only. No network, no changes.
rem              Existing complete files show SKIPPED; files to fetch show PENDING.
rem
rem Terms (see vault\90 Reference\Words List.md): SHA-256 is a fingerprint of a
rem file; a partial file is a file that stopped before the end; free space is
rem disk space not used yet.

rem ============================================================================
rem FILE SOURCES - the only place to edit if the host changes.
rem Each URL is one model file on Hugging Face (resolve/main path).
rem Change a URL here if a file moves; keep the name, size and SHA-256 below.
rem All 8 files have a public home in the four Bubba Family repos on Hugging Face
rem (checked 2026-12-30). Upstream repos: see MODEL-LICENCES.md.
rem ============================================================================
set "URL_QWEN35_4B=https://huggingface.co/MrBubbaJ/Bubba-4B/resolve/main/Qwen3.5-4B-Q4_K_M.gguf"
set "URL_MTP_QWEN35_4B=https://huggingface.co/MrBubbaJ/Bubba-4B/resolve/main/mtp-Qwen3.5-4B-Q4_0.gguf"
set "URL_QWEN35_08B=https://huggingface.co/MrBubbaJ/Bubba-Drafters/resolve/main/Qwen3.5-0.8B-Q4_K_M.gguf"
set "URL_QWEN35_2B=https://huggingface.co/MrBubbaJ/Bubba-Drafters/resolve/main/Qwen3.5-2B-Q4_K_M.gguf"
set "URL_ORNITH_9B=https://huggingface.co/MrBubbaJ/Bubba-9B/resolve/main/Ornith-1.5-9B-Q4_K_M.gguf"
set "URL_EMBED_06B=https://huggingface.co/MrBubbaJ/Bubba-Memory/resolve/main/Qwen3-Embedding-0.6B-Q8_0.gguf"
set "URL_RERANK_06B=https://huggingface.co/MrBubbaJ/Bubba-Memory/resolve/main/qwen3-reranker-0.6b-q8_0.gguf"
set "URL_MMPROJ_4B=https://huggingface.co/MrBubbaJ/Bubba-4B/resolve/main/mmproj-Qwen3.5-4B-Q8_0.gguf"

rem ============================================================================
rem MODEL LIST - one entry per file: name, bytes, sha256, url
rem Sizes and SHA-256 values match START.md section 4 and the files in models\.
rem ============================================================================
set "COUNT=0"
call :add "Qwen3.5-4B-Q4_K_M.gguf" "3032091584" "217002fa8008ef4fc6d548353a3aebef055a96e6ff8e0e2c0953ef8254a89c14" "%URL_QWEN35_4B%"
call :add "mtp-Qwen3.5-4B-Q4_0.gguf" "436417984" "ed8be990c89a87df4bfa09201707802fb0a59308ce10cda664a820ee352e71df" "%URL_MTP_QWEN35_4B%"
call :add "Qwen3.5-0.8B-Q4_K_M.gguf" "532517120" "bd258782e35f7f458f8aced1adc053e6e92e89bc735ba3be89d38a06121dc517" "%URL_QWEN35_08B%"
call :add "Qwen3.5-2B-Q4_K_M.gguf" "1280835840" "aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223" "%URL_QWEN35_2B%"
call :add "Ornith-1.5-9B-Q4_K_M.gguf" "5780090816" "70c112196e0b7023803c9762752e46d29e612a92c83f995bc3ba1ceb07e8fab6" "%URL_ORNITH_9B%"
call :add "Qwen3-Embedding-0.6B-Q8_0.gguf" "639150592" "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439" "%URL_EMBED_06B%"
call :add "qwen3-reranker-0.6b-q8_0.gguf" "639153184" "22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48" "%URL_RERANK_06B%"
call :add "mmproj-Qwen3.5-4B-Q8_0.gguf" "366894560" "5a5ba634d46f9888599963bfc52194eadf099e1efdbee46d71957d911cf62654" "%URL_MMPROJ_4B%"

set "TARGET="
set "DRYRUN=0"
:parse_args
if "%~1"=="" goto :args_done
set "ARG=%~1"
if /i "%ARG%"=="--dry-run" (
  set "DRYRUN=1"
  shift
  goto :parse_args
)
if /i "%ARG%"=="--help" goto :usage
if /i "%ARG%"=="-h" goto :usage
if "%ARG:~0,1%"=="-" (
  echo ERROR: unknown option "%ARG%". Use --help for usage.
  call :maybe_pause
  exit /b 2
)
if defined TARGET (
  echo ERROR: too many folders given. Give one target folder only.
  call :maybe_pause
  exit /b 2
)
set "TARGET=%ARG%"
shift
goto :parse_args
:args_done

if not defined TARGET set "TARGET=%SCRIPT_DIR%models"
for %%I in ("%TARGET%") do set "TARGET=%%~fI"
if "!TARGET:~0,2!"=="\\" (
  echo ERROR: network UNC target folders are not supported: !TARGET!
  call :maybe_pause
  exit /b 1
)

where curl.exe >nul 2>nul
if errorlevel 1 (
  echo ERROR: curl.exe was not found. It comes with Windows 10 version 1803 or later and Windows 11.
  call :maybe_pause
  exit /b 1
)
where certutil >nul 2>nul
if errorlevel 1 (
  echo ERROR: certutil was not found. It comes with Windows.
  call :maybe_pause
  exit /b 1
)

if not exist "!TARGET!\." mkdir "!TARGET!" >nul 2>nul
if not exist "!TARGET!\." (
  echo ERROR: target folder does not exist and could not be created: !TARGET!
  call :maybe_pause
  exit /b 1
)

rem ----- Step 1: free disk space check before any download --------------------
set "NEED_BYTES=0"
for /l %%N in (1,1,%COUNT%) do call :need_one %%N
call :get_free "!TARGET!"
if errorlevel 1 exit /b 1
echo Target folder: !TARGET!
echo Free space: !FREE_BYTES! bytes
echo Space needed: !NEED_BYTES! bytes
call :big_ge "!FREE_BYTES!" "!NEED_BYTES!"
if /i not "!GE_RESULT!"=="True" (
  echo ERROR: not enough free disk space in !TARGET!: need !NEED_BYTES! bytes, free !FREE_BYTES! bytes.
  echo Free some space or choose another target folder, then run this script again.
  call :maybe_pause
  exit /b 1
)
if "!DRYRUN!"=="1" echo Dry run: no files will be downloaded.

rem ----- Step 2: check, download or skip each file ----------------------------
set "VERIFIED_BYTES=0"
set "FAIL_FLAG=0"
for /l %%N in (1,1,%COUNT%) do call :run_one %%N

rem ----- Step 3: final table and exit code -----------------------------------
set "TOTAL_BYTES=0"
for /l %%N in (1,1,%COUNT%) do call :add_total %%N

echo.
echo   FILE                                 STATUS   BYTES
for /l %%N in (1,1,%COUNT%) do call :print_row %%N
echo.
echo Total bytes: !TOTAL_BYTES!
echo Verified bytes (OK + SKIPPED): !VERIFIED_BYTES!
if "!FAIL_FLAG!"=="1" (
  echo RESULT: FAIL
  call :maybe_pause
  exit /b 1
)
if "!DRYRUN!"=="0" (
  if exist "%SCRIPT_DIR%NOTICE" if exist "%SCRIPT_DIR%LICENSES\models" (
    if not exist "!TARGET!\LICENSES\models" mkdir "!TARGET!\LICENSES\models" >nul 2>nul
    set "LIC_OK=1"
    copy /y "%SCRIPT_DIR%NOTICE" "!TARGET!\NOTICE" >nul 2>nul
    if errorlevel 1 set "LIC_OK=0"
    for %%F in ("%SCRIPT_DIR%LICENSES\models\*") do (
      copy /y "%%~fF" "!TARGET!\LICENSES\models\" >nul 2>nul
      if errorlevel 1 set "LIC_OK=0"
    )
    if "!LIC_OK!"=="1" (
      echo Licence bundle copied into !TARGET! - LICENSES\models and NOTICE.
    ) else (
      echo [note] could not copy the licence bundle into !TARGET!. Copy NOTICE and LICENSES\models from %SCRIPT_DIR% yourself.
    )
  ) else (
    echo [note] licence bundle not found beside the script. Copy NOTICE and LICENSES\models from the project folder yourself.
  )
)
echo RESULT: PASS
call :maybe_pause
exit /b 0

rem ============================================================================
rem Subroutines
rem ============================================================================

:maybe_pause
rem Pause only when double-clicked from Explorer so the result stays readable.
rem Explorer starts scripts as: cmd.exe /c ""path\script.cmd" "". A terminal run has no /c "".
set "CL=!cmdcmdline!"
if not "!CL:/c ""=!"=="!CL!" pause
exit /b 0

:usage
echo Usage: download-bubba.cmd [TARGET_FOLDER] [--dry-run]
echo.
echo   TARGET_FOLDER  Where to put the 8 model files. Default: models\ next to this script.
echo   --dry-run      Check free disk space and existing files only. No network, no changes.
echo   --help         Show this help.
echo.
echo The script resumes a partial file named ^<file^>.part, skips complete files whose
echo SHA-256 matches, verifies every download, prints an OK / FAILED / SKIPPED table,
echo and exits nonzero if any file failed. If the host moves, edit the URL block at the top.
exit /b 0

:add
set /a COUNT+=1
set "F_NAME_!COUNT!=%~1"
set "F_SIZE_!COUNT!=%~2"
set "F_SHA_!COUNT!=%~3"
set "F_URL_!COUNT!=%~4"
exit /b 0

:need_one
set "IDX=%~1"
set "FN=!F_NAME_%IDX%!"
set "ES=!F_SIZE_%IDX%!"
set "TOK="
if exist "!TARGET!\!FN!" (
  for %%A in ("!TARGET!\!FN!") do set "FS=%%~zA"
  if not "!FS!"=="!ES!" (
    call :big_add "!NEED_BYTES!" "!ES!"
    set "NEED_BYTES=!BIG_RESULT!"
  )
) else (
  if exist "!TARGET!\!FN!.part" (
    for %%A in ("!TARGET!\!FN!.part") do set "PS=%%~zA"
    call :big_ge "!PS!" "!ES!"
    if /i "!GE_RESULT!"=="True" (
      call :big_add "!NEED_BYTES!" "!ES!"
      set "NEED_BYTES=!BIG_RESULT!"
    ) else (
      call :big_sub "!ES!" "!PS!"
      call :big_add "!NEED_BYTES!" "!BIG_RESULT!"
      set "NEED_BYTES=!BIG_RESULT!"
    )
  ) else (
    call :big_add "!NEED_BYTES!" "!ES!"
    set "NEED_BYTES=!BIG_RESULT!"
  )
)
exit /b 0

:run_one
set "IDX=%~1"
set "NAME=!F_NAME_%IDX%!"
set "SIZE=!F_SIZE_%IDX%!"
set "SHA=!F_SHA_%IDX%!"
set "URL=!F_URL_%IDX%!"
set "DEST=!TARGET!\!NAME!"
set "PART=!DEST!.part"
set "STATUS="
set "RESUME_FROM="

rem Existing final file: skip if complete and SHA-256 matches.
if exist "!DEST!" (
  for %%A in ("!DEST!") do set "FS=%%~zA"
  if "!FS!"=="!SIZE!" (
    echo [!NAME!] checking SHA-256...
    call :sha256 "!DEST!"
    if /i "!HASH!"=="!SHA!" (
      echo [!NAME!] already complete and SHA-256 matches; skip
      set "STATUS=SKIPPED"
      call :add_verified "!SIZE!"
      goto :run_done
    )
    if "!DRYRUN!"=="1" (
      echo [!NAME!] dry run: existing file has wrong SHA-256; would download again from !URL!
      set "STATUS=PENDING"
      goto :run_done
    )
    echo [!NAME!] existing file has wrong SHA-256; removing and downloading again
    del /f /q "!DEST!" >nul 2>nul
  ) else (
    if "!DRYRUN!"=="1" (
      echo [!NAME!] dry run: existing file has wrong size; would download again from !URL!
      set "STATUS=PENDING"
      goto :run_done
    )
    echo [!NAME!] existing file has wrong size; removing and downloading again
    del /f /q "!DEST!" >nul 2>nul
  )
)

rem Existing partial file.
if exist "!PART!" (
  for %%A in ("!PART!") do set "PS=%%~zA"
  if "!PS!"=="!SIZE!" (
    echo [!NAME!] checking SHA-256 of the partial file...
    call :sha256 "!PART!"
    if /i "!HASH!"=="!SHA!" (
      if "!DRYRUN!"=="1" (
        echo [!NAME!] dry run: complete .part file matches SHA-256; would move it into place
        set "STATUS=PENDING"
        goto :run_done
      )
      move /y "!PART!" "!DEST!" >nul
      if errorlevel 1 (
        echo [!NAME!] FAILED: could not move .part file into place
        set "STATUS=FAILED"
        set "FAIL_FLAG=1"
        goto :run_done
      )
      echo [!NAME!] complete .part file verified; moved into place
      set "STATUS=OK"
      call :add_verified "!SIZE!"
      goto :run_done
    )
    echo [!NAME!] .part file has full size but wrong SHA-256; starting again
    if not "!DRYRUN!"=="1" del /f /q "!PART!" >nul 2>nul
  ) else (
    call :big_ge "!PS!" "!SIZE!"
    if /i "!GE_RESULT!"=="True" (
      echo [!NAME!] .part file is larger than expected; starting again
      if not "!DRYRUN!"=="1" del /f /q "!PART!" >nul 2>nul
    ) else (
      set "RESUME_FROM=!PS!"
    )
  )
)

if "!DRYRUN!"=="1" (
  if defined RESUME_FROM (
    echo [!NAME!] dry run: would resume at !RESUME_FROM! of !SIZE! bytes from !URL!
  ) else (
    echo [!NAME!] dry run: would download !SIZE! bytes from !URL!
  )
  set "STATUS=PENDING"
  goto :run_done
)

rem Check free space again for this file (covers a removed bad final file).
set "REM_BYTES=!SIZE!"
if defined RESUME_FROM (
  call :big_sub "!SIZE!" "!RESUME_FROM!"
  set "REM_BYTES=!BIG_RESULT!"
)
call :get_free "!TARGET!"
if errorlevel 1 (
  set "STATUS=FAILED"
  set "FAIL_FLAG=1"
  goto :run_done
)
call :big_ge "!FREE_BYTES!" "!REM_BYTES!"
if /i not "!GE_RESULT!"=="True" (
  echo [!NAME!] FAILED: not enough free disk space for this file: need !REM_BYTES! bytes, free !FREE_BYTES! bytes
  set "STATUS=FAILED"
  set "FAIL_FLAG=1"
  goto :run_done
)

if defined RESUME_FROM (
  echo [!NAME!] resuming download at !RESUME_FROM! of !SIZE! bytes from !URL!
) else (
  echo [!NAME!] downloading !SIZE! bytes from !URL!
)
curl.exe -L --fail --retry 5 --retry-delay 3 -C - -sS -o "!PART!" "!URL!"
if errorlevel 1 (
  echo [!NAME!] FAILED: curl could not download !URL!
  set "STATUS=FAILED"
  set "FAIL_FLAG=1"
  goto :run_done
)
if not exist "!PART!" (
  echo [!NAME!] FAILED: downloaded file is missing: !PART!
  set "STATUS=FAILED"
  set "FAIL_FLAG=1"
  goto :run_done
)
for %%A in ("!PART!") do set "PS=%%~zA"
if not "!PS!"=="!SIZE!" (
  echo [!NAME!] FAILED: size is !PS! bytes, want !SIZE! bytes
  call :big_ge "!PS!" "!SIZE!"
  if /i "!GE_RESULT!"=="True" del /f /q "!PART!" >nul 2>nul
  set "STATUS=FAILED"
  set "FAIL_FLAG=1"
  goto :run_done
)
echo [!NAME!] verifying SHA-256...
call :sha256 "!PART!"
if /i not "!HASH!"=="!SHA!" (
  echo [!NAME!] FAILED: SHA-256 is !HASH!, want !SHA!
  del /f /q "!PART!" >nul 2>nul
  set "STATUS=FAILED"
  set "FAIL_FLAG=1"
  goto :run_done
)
move /y "!PART!" "!DEST!" >nul
if errorlevel 1 (
  echo [!NAME!] FAILED: could not move downloaded file into place
  set "STATUS=FAILED"
  set "FAIL_FLAG=1"
  goto :run_done
)
echo [!NAME!] OK: size and SHA-256 match
set "STATUS=OK"
call :add_verified "!SIZE!"
:run_done
set "R_STATUS_%IDX%=!STATUS!"
exit /b 0

:add_verified
call :big_add "!VERIFIED_BYTES!" "%~1"
set "VERIFIED_BYTES=!BIG_RESULT!"
exit /b 0

:add_total
set "IDX=%~1"
call :big_add "!TOTAL_BYTES!" "!F_SIZE_%IDX%!"
set "TOTAL_BYTES=!BIG_RESULT!"
exit /b 0

:print_row
set "IDX=%~1"
set "PAD=                                        "
set "CELL=!F_NAME_%IDX%!%PAD%"
set "CELL=!CELL:~0,36!"
echo   !CELL! !R_STATUS_%IDX%!  !F_SIZE_%IDX%!
exit /b 0

:sha256
set "HASH="
for /f "skip=1 tokens=* delims=" %%H in ('certutil -hashfile "%~1" SHA256 2^>nul') do (
  if not defined HASH set "HASH=%%H"
)
if not defined HASH exit /b 1
set "HASH=!HASH: =!"
exit /b 0

:get_free
set "FREE_BYTES="
set "GF_DRIVE=%~d1"
set "GF_LETTER=!GF_DRIVE:~0,1!"
for /f "usebackq delims=" %%F in (`powershell -NoProfile -Command "$d=Get-PSDrive -Name !GF_LETTER!; Write-Output $d.Free" 2^>nul`) do set "FREE_BYTES=%%F"
if not defined FREE_BYTES (
  echo ERROR: could not read free disk space for !GF_DRIVE!
  exit /b 1
)
exit /b 0

:big_add
for /f "usebackq delims=" %%S in (`powershell -NoProfile -Command "$a=[int64]'%~1'; $b=[int64]'%~2'; $c=$a+$b; Write-Output $c" 2^>nul`) do set "BIG_RESULT=%%S"
exit /b 0

:big_sub
for /f "usebackq delims=" %%S in (`powershell -NoProfile -Command "$a=[int64]'%~1'; $b=[int64]'%~2'; $c=$a-$b; Write-Output $c" 2^>nul`) do set "BIG_RESULT=%%S"
exit /b 0

:big_ge
for /f "usebackq delims=" %%S in (`powershell -NoProfile -Command "$a=[int64]'%~1'; $b=[int64]'%~2'; $c=$a -ge $b; Write-Output $c" 2^>nul`) do set "GE_RESULT=%%S"
exit /b 0
