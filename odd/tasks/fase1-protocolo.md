# Fase 1 · Protocolo y addon mínimo

Objective: PRD.md Fase 1 — shared pixel/paste protocol (Lua + Python, same vectors), minimal addon that paints received whispers and a receiver that shows pasted messages, and a program that prints decoded whispers in the terminal.
Branch: `feat/fase1-protocolo` · Delivery: ask-on-risk (forecast ~750 authored lines) · Runners: `python3 -m unittest discover -s tests/python` and `nvim -l tests/lua/test_protocol.lua` (LuaJIT, Lua 5.1 + `bit`, same as WoW).

## Specs

- **S1 Frame (pixel channel, addon → program).** Bytes = `u16be(len(payload)) + payload + u16be(crc16(payload))`, CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF; check value of `123456789` is `0x29B1`). Bytes → bits MSB first → 3-bit cell values, last cell zero padded. Grid of 64 columns; row 0 is calibration (cell i = i % 8); data starts at row 1. Cell value v is painted R = v&4, G = v&2, B = v&1 (each channel 0 or 1). Cell = 4 physical pixels; block anchored TOPLEFT of UIParent at physical-pixel scale, strata TOOLTIP. These are the parameters verified in Phase 0 (fase0/INFORME.md prueba 7).
- **S2 Pixel payload.** UTF-8 text `BF1|MSG|<seq>|<chatType>|<sender>|<text>`. `seq` is an integer 1..65535 that wraps to 1, incremented per message. `chatType` is the WoW event suffix (e.g. `WHISPER`). `text` is the last field and may contain `|`.
- **S3 Paste payload (program → addon receiver).** Same shape: `BF1|MSG|<id>|<chatType or label>|<sender>|<text>`. The EditBox turns every pasted `|` into `||` (verified in Phase 0); the addon replaces `||` with `|` before parsing. Display: `[ES] [<label>] <sender>: <text>`, where label = Spanish name for known chat types (`WHISPER` → `Susurro`) or the field as given. Malformed input is ignored with no on-screen error (debug mode may print a short notice). PRD acceptance (verbatim): pegar a mano `BF1|MSG|1|Susurro|Kara|Hola qué tal` en el receptor muestra `[ES] [Susurro] Kara: Hola qué tal`.
- **S4 Addon reads whispers.** Registers `CHAT_MSG_WHISPER` only in this phase. Skips empty text. If text or sender is a secret value (`issecretvalue`), it does not touch it and warns once per session. Each message is queued as an S2 frame; frames are shown in order, each for at least 150 ms; the block hides when the queue is empty.
- **S5 Receiver.** Invisible addon EditBox. `/babel recv` opens it for 10 s with focus (manual/debug path for this phase); Enter parses per S3 and closes it; Escape or timeout closes it. `.toc` declares `## Interface: 16001`.
- **S6 Program listens.** `python3 -m babelforever escuchar` (run from `app/`) finds the game window (Linux: xdotool; Windows: ctypes), locates the grid with the calibration row, captures repeatedly, and prints each new valid MSG once as `[<label>] <sender>: <text>`, deduplicated by seq. Visible text in Spanish. Only dependency: Pillow. PRD acceptance (verbatim): un susurro real aparece decodificado en la terminal del programa.
- **S7 Shared vectors.** `tests/vectors/protocol.json` holds payloads with their expected frame bytes (hex), CRC and cell values. Python tests and Lua tests both check their implementation against it.

## Tasks

| ID | Specs | Route | Status | Evidence |
| --- | --- | --- | --- | --- |
| T1 | S1, S2, S3 (parsing), S7 | inline (shared contract, written first) | done | 3acc02f · RED: module missing in both runners · GREEN: 11 Python tests, 28 Lua checks |
| T2 | S3 (display), S4, S5 | inline (see L4) | done | be40c0c · Lua syntax check OK (nvim loadfile); runtime only testable in game |
| T3 | S6 | inline (see L4) | done | bad0fa7 · RED: module missing · GREEN: 18 Python tests; grid search 1.2 ms, decode 1.0 ms |
| T4 | S3, S4, S6 acceptance in game | inline (user runs in game) | done (Linux) | see L7 |

## Log

- L1 (2026-12-15, user, verbatim): "si, arranquemos la fase 1"
- L2: Context: PRD v2 (pixels + clipboard) approved after Phase 0 on Linux passed (fase0/INFORME.md). TranslateForever will be removed, so the top-left corner is ours.
- L3: Lua test runner: `nvim -l` (NVIM 0.12.6 → LuaJIT 2.1, `_VERSION` Lua 5.1, `bit` available); no new dependency.
- L4: Route change T2/T3 → inline: each is ~150 lines adapted from Phase 0 probe code already verified in game and held in parent context; a writer would re-read all of it. Writer trigger is borderline, so inline per "when in doubt work inline".
- L5: Dedupe trap: the addon restarts seq at 1 after /reload, so the program dedupes by seq only within a short time window (same frame captured several times, or A-B-A flicker seen in Phase 0), never forever.
- L6: Addon installed to `_forever_/Interface/AddOns/BabelForever`; listener running; acceptance paste text preloaded in clipboard.
- L7 (2026-12-15): Acceptance on Linux. `/babel` answers (addon loaded). Pasting `BF1|MSG|1|Susurro|Kara|Hola qué tal` into the receiver showed `[ES] [Susurro] Kara: Hola qué tal` (user screenshot). A whisper to self was printed by `escuchar` as `[Susurro] Don Duque: hola desde la fase 1`. Windows acceptance pending (PRD says both systems).
- L8: Test-automation incident: typing `/w Don Duque hola desde la fase 1` with xdotool also produced a public SAY `Don Duque hola desde la fase 1`. Probable cause: the space in the display name breaks the chat box's whisper switch (unconfirmed; line order in the screenshot does not fully fit). Product path is unaffected (it sends with SendChatMessage). Rule: never type /w with xdotool in tests; use the receiver's SEND path instead.
