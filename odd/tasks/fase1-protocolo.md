# Fase 1 · Protocolo y addon mínimo

Objective: PRD.md Fase 1 — shared pixel/paste protocol (Lua + Python, same vectors), minimal addon that paints received whispers and a receiver that shows pasted messages, and a program that prints decoded whispers in the terminal.
Branch: `feat/fase1-protocolo` · Delivery: ask-on-risk (forecast ~750 authored lines) · Runners: `python3 -m unittest discover -s tests/python -t .` and `nvim -l tests/lua/test_protocol.lua` (LuaJIT, Lua 5.1 + `bit`, same as WoW).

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
| T1 | S1, S2, S3 (parsing), S7 | inline (shared contract, written first) | pending | |
| T2 | S3 (display), S4, S5 | delegated writer (parallel with T3: disjoint `addon/` surface, ~200 lines) | pending | |
| T3 | S6 | delegated writer (parallel with T2: disjoint `app/` surface, ~200 lines) | pending | |
| T4 | S3, S4, S6 acceptance in game | inline (user runs in game) | pending | |

## Log

- L1 (2026-12-15, user, verbatim): "si, arranquemos la fase 1"
- L2: Context: PRD v2 (pixels + clipboard) approved after Phase 0 on Linux passed (fase0/INFORME.md). TranslateForever will be removed, so the top-left corner is ours.
- L3: Lua test runner: `nvim -l` (NVIM 0.12.6 → LuaJIT 2.1, `_VERSION` Lua 5.1, `bit` available); no new dependency.
