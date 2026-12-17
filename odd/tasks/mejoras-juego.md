# Feature: five in-game improvements (guild channel, daily count, reply link, %t, history)
Branch: feat/mejoras-juego (local). Delivery: ask-on-risk. Runners: `nvim -l tests/lua/test_receiver.lua`, `nvim -l tests/lua/test_protocol.lua`, `nvim -l tests/lua/test_abbrev.lua`, `python3 -m unittest discover -s tests/python`, `bash tests/sh/test_instalar.sh`.

## Specs
- S1 (idea 1, corrected L2): incoming translation per channel already exists (bar buttons Susurros/Grupo/Banda; General/Comercio never translated). Add a "Hermandad" bar toggle for guild and officer chat, off by default so it spends nothing until turned on. Dungeon finder group chat (INSTANCE_CHAT) is translated under the "Grupo" toggle.
- S2 (idea 2): "Ver cuántas traducciones te quedan hoy. Un número chico en el cuadro de subtítulos". From Groq's daily request headers (x-ratelimit-remaining-requests), summed over the models that reported one; also in the program window's status bar.
- S3 (idea 3, adapted L2): "Responder desde el subtítulo". The program cannot open the game chat without typing into the game (once sent a public message), so the reply starts in the game: a "[responder]" link after each foreign message in the WoW chat (whisper, group, raid, guild). Clicking it opens the chat box with `/en ` (whisper: to that person), `/en p `, `/en b ` or `/en g `.
- S4 (idea 4): "Frases con el nombre del otro. «Gracias, %t» ... se reemplaza %t por el nombre de quien tienes seleccionado". With no target, nothing is sent and the player is told. The translation keeps %t.
- S5 (idea 5): "Historial. Un botón en el cuadro de subtítulos para volver a ver las últimas 30 traducciones".

## Tasks
- [x] T1 S1 inline — guild + instance chat; receiver 168/168
- [x] T2 S4 inline — %t protected in translate.py, replaced in Phrases.lua; receiver 173/173, Python OK
- [x] T3 S3 inline — ReplyLink.lua, Core Wanted/TranslatedChat, ns.GroupChannel shared, /en p → INSTANCE_CHAT in finder groups; receiver 193/193
- [x] T4 S2 inline — translate.Body headers, ApiEngine.remaining, Translator.remaining_today, strip footer + status bar; live: gpt-oss-20b reported 61 left
- [x] T5 S5 inline — Subtitles history (30), footer Historial/Volver, tab while hidden; Python 165 OK

## Log
- L1 2026-12-17 "todas tras el plan y implemnatalo termina conlo qu estamos y arancamos con esto" (ideas 1-5 from the previous answer).
- L2 Exploration: Core.lua EVENTS only WHISPER/PARTY/RAID (+leaders); bar toggles exist, so idea 1 was mostly there; guild and INSTANCE_CHAT missing. The program -> addon path is a paste that needs the receiver focused, which only happens while the addon awaits a reply, so an overlay click cannot open the game chat; S3 moves the click into the WoW chat.
- L3 2026-12-17 All five done. Suites: receiver 193/193, protocol 67/67, abbrev 29/29, Python 165 OK (skipped=5), installer 29/29. Pending: in-game check of S1-S5 after ./instalar.sh; nothing pushed.
- L4 2026-12-17 Follow-up, user: "si estamos en combate no era qui iva lento por eso se puso el subtitulo" -> proposal: fast reply window after /en; "si, hazlo con esos dos cuidados" (2 s max; any key releases). Branch feat/respuesta-rapida. Receiver: FAST_SECONDS=2 window opened by Expect for /en replies (not PHRASE), focus allowed in combat/moving if no other box has focus; released at window end if not calm; OnKeyDown releases on any key except Ctrl, Ctrl+V, Enter, Escape. receiver 208/208. To check in game: holding a movement key when focus is taken.
