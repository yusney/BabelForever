# Fase 3 · Devolución al juego

Objective: PRD.md Fase 3 — translated whispers appear in the game chat as `[ES] [Susurro] ...`, pasted into the addon receiver through the clipboard, without interrupting the player. Linux X11 only for now.
Branch: `feat/fase3-devolucion` (from `feat/fase2-traduccion`) · Delivery: ask-on-risk (forecast ~600 authored lines) · Runners: `python3 -m unittest discover -s tests/python`, `nvim -l tests/lua/test_protocol.lua`.

## Specs

- **S1 Protocol.** New pixel payload `BF1|RDY|<n>`: the addon receiver has focus and is waiting (n = pastes received in this focus session). New paste payload `BF1|DONE|<id>`: no line to show for message id (already Spanish, nothing to translate, or failed). `BF1|MSG|<id>|...` pastes carry the translation for message id. Both languages share vectors.
- **S2 Addon focus rules.** The receiver takes focus automatically only while there are pending message ids and: no other EditBox has keyboard focus, the player is not in combat (`InCombatLockdown`), and not moving (`IsPlayerMoving`). While focused and the frame queue is empty, the block shows the RDY frame. Any character typed by the player releases focus at once and retries later; Enter with non-protocol text releases focus and opens the chat box. Focus is released when no ids are pending, or after 3 s without a paste. After 2 consecutive timeouts with nothing received, auto-focus pauses for 60 s. Pending ids expire after 15 s.
- **S3 Addon display.** A pasted MSG for a pending id shows `[ES] [<label>] <sender>: <text>` (S3 of phase 1) once; duplicates and unknown ids are ignored. DONE clears the id silently (debug notice only).
- **S4 Program injection.** Results wait in an ordered queue. The program pastes the next result only when the latest capture shows RDY (and is under 0.1 s old) and the game is the active window, re-checked right before the key: save the user's clipboard, put the payload, send Ctrl+V only — never Enter (the addon reads the paste as it lands) — restore the clipboard. At most one paste every 400 ms. Results more than 12 s after capture are dropped. Every message produces either an MSG (translated) or a DONE paste.
- **S5 Platform layer.** One interface (active window is the game, clipboard get/set, send paste-and-enter); Linux X11 implementation with xdotool and xclip (xclip output redirected so callers never hang). Windows: not implemented, raises a clear Spanish error (no machine to test).
- **Acceptance (PRD, verbatim):** el susurro traducido aparece en el chat del juego sin interrumpir al jugador cuando escribe, en Windows y en Linux X11. Windows pending.

## Tasks

| ID | Specs | Route | Status | Evidence |
| --- | --- | --- | --- | --- |
| T1 | S1 | inline | done | 54b5ff2 · RED/GREEN: 56 py tests, 38 Lua checks |
| T2 | S2, S3 | inline | done | 43edb72 + fix (L4) · tests/lua/test_receiver.lua 17 checks |
| T3 | S4, S5 | inline | done | 9077ad0 + fix (L4) · 69 py tests |
| T4 | acceptance in game | inline (user in game) | done (Linux) | L5 |

Risk: item 4 (concurrency/async ordering between addon focus state, capture thread and injection) — keyboard focus is taken from the player. Independent verifier after checks.

## Log

- L1 (2026-12-15, user, verbatim): "si, sigamos con la fase 3"
- L2: Design follows PRD receptor rules (focus only when the player is not typing, with a timeout) plus combat and movement guards, so simulated keys never swallow ability or movement keys. TranslateForever has the same trade-off (its README: the keyboard is in the hidden receiver while waiting for the service).
- L3 (2026-12-15): Independent verifier (Risk item 4). Blockers: B1 stale RDY (block kept painted up to 0.15 s after release, plus 0.2 s freshness window) let Ctrl+V and Enter land in the real chat box after the player pressed Enter, which could send a whisper translation to a public channel; B2 no active-window re-check right before the keys. Program stopped immediately while the user was about to run the interrupt test.
- L4: One correction batch: program never sends Enter (addon parses on OnTextChanged when a whole BF1| payload lands); readiness = latest capture was RDY and < 0.1 s old; Pixels hides the RDY block at once on release; active window re-checked right before Ctrl+V, outside the lock; typed text not starting with BF1| releases focus (uppercase B no longer slipped through); age counted from capture (12 s < addon 15 s). Recheck: verifier harness shows the block hidden at t+0.05 after Enter (was still shown); turned into tests/lua/test_receiver.lua (17 checks). Open minors: focus is taken before the translation is ready (≈0.5 s, first key may be swallowed); image clipboard is not restored; literal "||" in a translation becomes "|".
- L5 (2026-12-15): In-game acceptance on Linux X11 passed. Basic: "Hey, are you coming to the dungeon?" → "[ES] [Susurro] Don Duque: ¿Vienes a la mazmorra?" with no input. Interrupt: whisper "Do you need help?", chat opened at once, "hola" typed and kept whole ("si, el hola quedó completo"); translation "¿Necesitas ayuda?" appeared, nothing leaked to any channel. Note: one manual "/w Don Duque ..." went out as SAY (client parsing of the spaced name, not the program, which only pastes BF1| payloads). Windows acceptance pending.
