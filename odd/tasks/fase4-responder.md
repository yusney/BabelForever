# Fase 4 · Responder

Objective: PRD.md Fase 4 — the player types `/en vale, voy`, the program translates it to English and the addon sends it with `SendChatMessage`. Linux X11 only for now.
Branch: `feat/fase4-responder` (from `feat/fase3-devolucion`) · Delivery: ask-on-risk (forecast ~500 authored lines) · Runners: `python3 -m unittest discover -s tests/python`, `nvim -l tests/lua/test_protocol.lua`, `nvim -l tests/lua/test_receiver.lua`.

## Specs

- **S1 Protocol.** Pixel payload `BF1|REPLY|<id>|<chatType>|<target>|<text>` (target `-` when the channel has none). Paste payload `BF1|SEND|<id>|<text>`: the English text to send for reply id; `BF1|DONE|<id>` for a reply id means the translation failed. Ids share the message sequence. Both languages share vectors.
- **S2 Command (PRD, verbatim):** "`/en <texto>` responde al último susurro; `/en <canal> <texto>` (por ejemplo `g`, `p`) responde en otro canal." Channels: `g` hermandad (GUILD), `p` grupo (PARTY), `b` banda (RAID) (L5). Without a previous whisper, `/en <texto>` explains how to use it in Spanish. The whisper target is the full sender name of the last received whisper.
- **S3 Sending (PRD, verbatim):** "cuando vuelve traducido, lo envía con `SendChatMessage` desde el `Enter` del receptor, dividido en fragmentos de 255 caracteres como máximo." Since phase 3 the program never presses Enter: the addon sends when the SEND paste lands. Only a pending reply id created by `/en` can send, to the channel and target the player chose; the paste carries text only. Fragments split at spaces, never inside a UTF-8 character.
- **S4 Failures.** A DONE for a reply, or a reply not translated within 15 s, tells the player in Spanish that nothing was sent and shows the original text. A reply already in English, or with nothing to translate, is sent as typed.
- **S5 Confirmation (PRD "confirmación opcional").** `/babel confirmar` toggles it (saved in SavedVariables). When on, the translation is shown with "escribe /si para enviarlo" and `/si` sends the latest one. Default: off (assumption: PRD priority is fast conversation; PRD open question).
- **S6 Program.** REPLY frames are translated into `their_lang` (config), pasted as SEND/DONE through the phase 3 injector, and shown in the window as `[Tú → <destino>]`.
- **S7 Group and raid (L6).** Messages received in the group (`PARTY`, `PARTY_LEADER`) and the raid (`RAID`, `RAID_LEADER`) are translated like whispers and shown as `[ES] [Grupo]` / `[ES] [Banda]`. The player's own messages are never sent to translate.
- **S8 Toggle bar (L6, verbatim: "quiero una bara en sima del cha para activar o desactivar").** A bar above the chat window with one button per channel: Susurros, Grupo, Banda. Click toggles that channel's translation on or off; the state shows on the button and is saved in SavedVariables. Default: all on.
- **S9 Spanish skip (L6, verbatim: "antes de enviar al al api determinar si es españo no es nesasrio mandarlo atraducir").** The addon detects Spanish locally (ñ ¿ ¡, accented vowels, common Spanish words vs common English words; item links ignored) and does not send those messages to the program at all: no pixels, no keyboard focus, no API call. Assumption: when unsure it sends to translate (a wasted call is better than an untranslated English message).
- **Acceptance (PRD, verbatim):** el usuario escribe `/en vale, voy` y el otro jugador recibe el mensaje en inglés en menos de 3 s.

## Tasks

| ID | Specs | Route | Status | Evidence |
| --- | --- | --- | --- | --- |
| T1 | S1 | inline | done | 136bb07 · RED/GREEN: 49 Lua protocol checks, 71 py tests |
| T2 | S2–S5 | inline | done | fb30eaa · RED/GREEN: tests/lua/test_receiver.lua 42 checks |
| T3 | S6 | inline | done | b055a85 · RED/GREEN: 78 py tests; live Groq: "vale, voy" → "okay, I'm going", "ok" sent as typed |
| T4 | acceptance in game | inline (user in game) | pending | |
| T5 | S7–S9 | inline | done | RED/GREEN: 61 protocol (12 Spanish vectors), 61 receiver checks |

Risk: item 1 (irreversible effect: messages are sent to other players; a wrong target or text cannot be undone). Independent verifier after checks.

## Log

- L1 (2026-12-15, user, verbatim): "si, sigamos con la fase 4"
- L2: Unverified premise: `SendChatMessage` from `OnTextChanged` triggered by a Ctrl+V keypress (phase 0 proved it from `OnEnterPressed`). Checked in T4; plan B (PRD): leave the text in the chat box for the player to press Enter.
- L3: T1–T3 done inline; independent verifier launched (Risk item 1).
- L4: Verifier: no wrong-target, double-send or unrequested send. B1 (pre-existing, now on the outbound path): cache hit returned the first message's item links. Minors fixed: bare `/en g` whispered "g"; confirmation kept a stale reply after turning it off and never expired (now 60 s, a newer reply cancels the older one with a notice); empty translation now DONE; late SEND after 15 s rejected before the tick; SplitMessage could loop on invalid UTF-8; slang expansion no longer applied to Spanish replies. Regression tests: 82 py, 48 receiver, 49 protocol. Open: PARTY in a raid / GUILD without guild fail silently (game side); long replies split in several messages could hit the chat throttle.
- L5 (2026-12-15, user, verbatim): "y banda" → added `/en b <texto>` (RAID).
- L6 (2026-12-15, user, verbatim): "si, agrega grupo y banda pero quiero una bara en sima del cha para activar o desactivar y si es posibles antes de enviar al al api determinar si es españo no es nesasrio mandarlo atraducir"
