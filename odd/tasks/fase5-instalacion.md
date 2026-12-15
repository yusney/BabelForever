# Fase 5 · Instalación y documentación

Objective: PRD.md Fase 5 — install from scratch following only a Spanish README, plus a diagnostics command and CI. Linux only for now (no Windows machine).
Branch: `feat/fase5-instalacion` (from `feat/fase4-responder`) · Delivery: ask-on-risk (forecast ~600 authored lines) · Runners: `python3 -m unittest discover -s tests/python`, `nvim -l tests/lua/test_protocol.lua`, `nvim -l tests/lua/test_receiver.lua`, `sh tests/sh/test_instalar.sh`.

## Specs

- **S1 Phase (PRD, verbatim):** "`instalar.sh`, ejecutable e instalador de Windows, `--diagnostico`, README en español y CI en los dos sistemas. *Aceptación:* instalación desde cero en menos de 10 minutos en cada sistema siguiendo solo el README."
- **S2 instalar.sh (PRD, verbatim):** "`instalar.sh` copia el addon a `Interface/AddOns`, instala el programa y opcionalmente crea el servicio de systemd." Details: checks Python 3.11+, Pillow, Tkinter, xdotool, xclip and X11, printing the `sudo apt install ...` line for what is missing (never runs sudo itself); finds the game folder (`_forever_`) automatically or takes `--juego <carpeta>`; copies the addon; installs the program under `~/.local/share/babelforever` with a `babelforever` command in `~/.local/bin` and a menu entry; creates the config file if missing (never touches an existing one); `--servicio` creates and enables a systemd user service. Running it again updates. All messages in Spanish.
- **S3 Diagnostics.** `babelforever diagnostico` (also `--diagnostico`) checks and explains in Spanish: Python, Pillow, Tkinter, X11 session, xdotool/xclip, config file (exists, private, has a key — never shown), Groq reachable and the model available, game window open, addon installed in the game (version), screen capture. Exit code 0 when everything needed works.
- **S4 README.md** in Spanish at the repository root: what it does, requirements, getting the Groq key, installing, first use (`/en`, the bar, Frases), troubleshooting with `diagnostico`, limits (Wayland, Windows pending).
- **S5 CI:** GitHub Actions running the Python and Lua tests on Linux and Windows.
- **Deferred (assumption):** Windows executable and installer — the Windows platform layer is not implemented and there is no Windows machine (L1 of phase 2). Windows CI runs the platform-independent tests only.
- **Acceptance (PRD, verbatim):** instalación desde cero en menos de 10 minutos en cada sistema siguiendo solo el README. Linux now; Windows pending.

## Tasks

| ID | Specs | Route | Status | Evidence |
| --- | --- | --- | --- | --- |
| T1 | S3 | inline | done | RED/GREEN: 96 py tests; real run: all ✓ except addon record (needs instalar.sh) |
| T2 | S2 | inline | done | RED/GREEN: tests/sh/test_instalar.sh 23 checks (isolated HOME, fake game, recorded systemctl) |
| T3 | S4 | inline | done | README.md (structural readback) |
| T4 | S5 | inline | done (CI green on Linux and Windows, run for 248ec96) | .github/workflows/tests.yml; POSIX-only tests skipped on Windows; diagnose skips the permission check off POSIX |
| T5 | acceptance | inline (user) | done (Linux) | L3 |

Risk: item 5 (installer, CI, systemd service). CI cannot run until the repository is pushed (user decision). Independent verifier after checks.

## Log

- L1 (2026-12-15, user, verbatim): "si, sigamos con la fase 5"
- L2: Verifier (Risk item 5): rm -rf paths safe (rejects /, empty, AddOns, non-game folders; symlinked addon folder removes only the link); key never shown or overwritten. Fixed: Linux CI lacked xdotool/xclip (apt step added); XDG_CONFIG_HOME mismatch between installer and program; Steam roots reported one install twice (dedupe by real path); `--servicio` failing systemctl aborted after a partial install (now a Spanish warning, README note); unquoted Exec/ExecStart. Regression checks: tests/sh/test_instalar.sh 29/29; 96 py, 61 protocol, 70 receiver.
- L3 (2026-12-15, acceptance, Linux X11): user ran `./instalar.sh` following the README; it finished within the same minute (17:54 start and end, per the user's screenshot). Installed `babelforever diagnostico`: all ✓ (addon 0.2.0 found in the game) except the optional game-window check (game closed). First launch from the GNOME app menu showed no window; `gtk-launch babelforever` from the same .desktop entry then opened it (cause unconfirmed, likely the menu not yet indexing the fresh entry). User (verbatim): "listo, salieron las dos" — whisper translated and `/en` reply sent with the installed program. Windows exe/installer and CI run remain pending (CI needs a push).
- L4 (2026-12-15): Published to the public repo yusney/BabelForever (main only; history rewritten to the GitHub noreply email and without AI tooling folders, so earlier commit ids in these docs are stale). First CI run failed on Linux: the runner sets XDG_CONFIG_HOME and the installer test did not isolate it; fixed in 248ec96 (test unsets it). CI now green on ubuntu-latest and windows-latest.
