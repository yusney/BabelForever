# Windows version

Objective: the program, packaging and installer for Windows (PRD phases 0, 2–5 Windows items). Branch `feat/windows` from `main`.
Delivery: ask-on-risk. Runners: `python3 -m unittest discover -s tests/python`, `nvim -l tests/lua/*.lua`, `bash tests/sh/test_instalar.sh`, CI windows-latest for Windows-only code; Windows acceptance needs a Windows PC (the user only has Linux: "solo trengo linux a hora").

## Specs

- S1 Platform layer (PRD): "Windows: API `SendInput`. [...] Solo se envían `Ctrl+V` y `Enter`, nunca texto tecla a tecla". Active window "`GetForegroundWindow` + título"; clipboard "API de Windows". Same contract as `platform/linux.py` (is_game_active, clipboard_get, clipboard_set, paste_if_game_active; paste only, never Enter, as on Linux).
- S2 Capture on Windows: game window origin must match Pillow's screenshot coordinates under display scaling (DPI awareness).
- S3 Diagnostics on Windows: no xdotool/xclip or X11 checks; Windows hints instead of `sudo apt`; config path `%APPDATA%\babelforever\config.toml` (PRD).
- S4 Packaging (PRD): "un ejecutable empaquetado con PyInstaller", "compilar en CI".
- S5 Installer (PRD): "un `instalar.ps1` o instalador que copia el addon y crea el acceso directo de inicio".
- S6 Docs (PRD): README Windows section; "explicar en el README cómo permitirlo" (Defender/SmartScreen); "opción de ejecutar desde Python".
- S7 Acceptance (PRD phase 5): "instalación desde cero en menos de 10 minutos en cada sistema siguiendo solo el README", plus whisper and `/en` working. Needs a Windows PC.

## Tasks

| ID | Specs | Route | Status | Evidence |
| --- | --- | --- | --- | --- |
| T1 | S1, S2 | inline | done (CI windows-latest: 4 Win32 tests pass) | 8200c22 (+ UTF-8 piped output in d77aa29); RED import error → GREEN, 4 Win32 tests skip on Linux |
| T2 | S3 | inline | done | 7e4be44; RED 5 errors → GREEN; real Linux diagnostico unchanged |
| T3 | S4 | inline | done (CI builds the zip, 36 MB artifact; console exe runs) | d77aa29 |
| T4 | S5, S6 | inline | done (CI 22/22 installer checks against the built exes) | d77aa29 |
| T5 | S7 | user (Windows PC) | pending | |

Risk: item 5 (installer, packaging, CI) and item 6 for Windows-only code that cannot run on the Linux dev machine (covered by CI on windows-latest with faked Win32 calls where possible).

## Log

- L1 (2026-12-15, user, verbatim): "arranquemos con la versión de windows"
- L2 (2026-12-15): No PowerShell or Windows locally, so Win32 ctypes, PyInstaller and instalar.ps1 are only checked by CI on windows-latest. Decisions: two exes (BabelForever.exe windowed, babelforever-consola.exe for diagnostico/crear-config); installer is release-zip only (from source, README documents `py -m babelforever`); .ps1 files UTF-8 with BOM + CRLF for Windows PowerShell 5.1; piped output on Windows forced to UTF-8 (✓/✗ crash cp1252). Pushing feat/windows to run CI needs the user's OK.
- L3 (2026-12-15): User approved pushing feat/windows ("si, súbela"). CI run 1 failed only test_unknown_game_folder_points_to_installer (platform-dependent hint; pinned to linux in e8e8041). Run 49647414152: ubuntu + windows tests green, windows-package green (build, console exe --help, 22/22 instalar.ps1 checks incl. diagnostico finding the addon). Pending: independent verifier (risk item 5), T5 on a real Windows PC, publishing a Release with the zip (user decision).
- L4 (2026-12-15): Independent verifier (risk item 5): no blocker; S1–S6 pass with caveats. Fixed in 71277c2 with regression tests: F1 Explorer window titled "World of Warcraft" (class check, also in capture via find_game_window), F2 installer try/catch with readable error, F3 typed ctypes in capture, F4 real clipboard round trip probe (passes on CI), F5 windowed exe logs to %APPDATA%\babelforever\babelforever.log with traceback, F6 SendInput result checked, F7 DPI functions missing on old Windows, F8 BOM in config/record, F10 junction addon folder removes only the link, F12 registry path guard, F13 README notes. Not done: F9 (windowed exe not run in CI: it would block on the error dialog), F11 (search speed on big drives). Recheck CI run 49648562371: all green, instalar.ps1 26/26. Pending: T5 on a real Windows PC; GitHub Release with the zip (user decision); merge to main (user decision).
