# Feature: translation subtitles over the game (no wait for an idle player)
Branch: feat/subtitulos (from main 91d6561). Delivery: ask-on-risk. Runner: `python3 -m unittest discover -s tests/python`.

## Specs
- S1 Problem (user): "estaba en un grupo en una masmorra y la traducione ivan lenta demoraba en llega es tema de api". Measured: API 0.2-0.5 s; the delay is the receiver waiting for an idle player (Receiver.lua: no combat, no movement) and dropping after 15 s.
- S2 The program shows each incoming translation at once in a strip over the game ("subtítulos"), without keyboard focus and without waiting; the chat paste stays as it is.
- S3 A line reads "[Grupo] Kara: <translation>"; at most 3 lines; each disappears after a few seconds; the strip hides itself when empty so it never blocks clicks.
- S4 Showing the strip must never take focus from the game (a focused overlay would stop the paste, which needs the game window active).
- S6 "si lo sacamoasi no hace flata que se mustre en el chat": incoming translations are no longer pasted into the chat; the addon no longer takes the keyboard for them (only for replies and own phrases). The /babel recv manual MSG path stays.
- S5 The strip can be moved with the mouse and remembers its place; `subtitles = false` in config.toml turns it off.

- S7 "si muevo la venta el suntitulo se queda donde estba ... que se vea una ventanita parecida el che dond se va a meter toda las traduciones" + "que se esconda sola cuando no hay mensajes": a chat-like box (last 8 lines) placed relative to the game window and following it; hidden after 30 s without a new translation.
- S8 "al sintitulo pone un boto para cerraro en la esquina si ya lo lei y quero que salga no tener que esperar": a close mark in the top right corner hides the box at once and forgets the read lines.

## Tasks
- T1 S2-S5 overlay module (pure line queue + Tk strip), config key, window wiring, tests, README — inline — done (see commit)
- T2 S2-S4 acceptance on Linux — user — done (screenshot 2026-12-17: strip over WoW, chat paste still arrives)

- T3 S6 stop pasting incoming messages (injector + Core.lua), tests, README — inline — done
- T4 S7 chat-like box following the game window — inline — done 791de9a, accepted in game
- T5 S8 close mark — inline — done 3f3ce2a, accepted in game

## Log
- L1 2026-12-17 "estaba en un grupo en una masmorra y la traducione ivan lenta demoraba en llega es tema de api"
- L2 Proposal accepted: "vale me parese bien hacemos esto pero primero metemos los cambios a main y creamos una rama nueva con este diseño". main fast-forwarded to 91d6561 locally (not pushed).
- L3 Strip rendered on the real X11 desktop (screenshot): three lines, dark background. Default place moved over the game window (first screenshot put it at x=1560, between monitors). Suite OK incl. Tk strip test.
- L4 2026-12-17 user screenshot: "[Susurro] Don Duque: ¿Vienes al dungeon?" shown in the strip over the game at its default place; chat also got "[ES] [Susurro] ...". Dungeon test under combat still to be seen in normal play.
- L5 2026-12-17 "si lo sacamoasi no hace flata que se mustre en el chat" (also: yes to push and merge).
- L6 2026-12-17 "tenemos un tema por ejemplo si muevo la venta el suntitulo se queda donde estba esto no podemos meterlo deltrpo del wow que se vea una ventanita parecida el che dond se va a meter toda las traduciones". Inside WoW would need the paste channel (the delay). User: "que se esconda sola cuando no hay mensajes". Found and fixed: X11 maps an override-redirect window at 0,0 if the geometry is set before mapping only.
- L7 2026-12-17 user: "si, se movió con el juego y se escondió solo".
- L8 2026-12-17 "al sintitulo pone un boto para cerraro en la esquina si ya lo lei y quero que salga no tener que esperar".
- L9 2026-12-17 user: "todo bin ya sale y se ciera".
