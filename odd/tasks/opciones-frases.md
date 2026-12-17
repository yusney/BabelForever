# Feature: BabelForever page in the game's AddOns options (language + phrases)
Branch: feat/responder-es (local). Delivery: ask-on-risk. Runners: `nvim -l tests/lua/test_receiver.lua`, `nvim -l tests/lua/test_protocol.lua`, `python3 -m unittest discover -s tests/python`.

## Specs
- S1 "eso podemos ponerlo el el menu addon cuando marce el ado poder hacer todo eso": a BabelForever page under the game's Options > AddOns (Settings canvas category, verified in installed Forever addons Spoken/NeedRoll/QuestieTrace).
- S2 The page holds the incoming-message language choice (replaces the separate Idioma window built earlier).
- S3 "tener una seccion donde pueda personalizar los mensajes quiera que se muestren": each built-in phrase of the Frases panel can be shown or hidden.
- S4 Own phrases: written in Spanish, added and deleted on the page; shown in the Frases panel; sent translated to English through the program (like /en). Assumption from the accepted proposal; cap of 10 own phrases (layout assumption).
- S5 "que se envie en el cha donde este parado" (revised L8): an "Enviar a:" row on top of the Frases panel. Auto (default) sends to raid, instance group or party; outside a group nothing is sent and the player is told. Grupo, Banda, Hermandad, Susurro (last whisperer, name shown) and Decir are picked before the phrase; an option that does not apply now is refused with a message and Auto stays. The choice is saved (BabelForeverDB.destination, survives reloads) and kept until the player picks another (revised L11); a saved choice that no longer applies sends nothing and says why; an unknown saved value means Auto. The chat box's remembered channel is not read.
- S7 "la fraces cuando se tradusca no es mejor dejarla guarda en el juego asi no se bulve a pedir a la api": an own phrase is translated once when added (REPLY with chatType PHRASE), the English is saved in BabelForeverDB, and each click sends the saved text inside the click (also fixes code-review finding: SAY/YELL/CHANNEL need a hardware event).
- S6 "no no quiero mas comandos": no new slash commands; the bar button opens the page.

## Tasks
- T1 S1-S6 addon Options.lua + Phrases.lua rebuild + Reply.Start reuse, tests, README — inline (no writer trigger) — done in feff51a; in-game acceptance pending

## Log
- L1 2026-12-16 "tenener una seciron donde pueda personalizar los mensages quieira que se muestren tambien y tener atajos y se pengen en cha donde ete pararado  que se envie en el cha donde este parado"
- L2 "no no quiero mas comandos"
- L3 "desle el meno ensima del cha que tine frase que pueda configuar las quiero que se muestre en una configuracion"
- L4 "eso podemos ponerlo el el menu addon cuando marce el ado poder hacer todo eso investiga como se hace"
- L5 Research: Interface 16001 addons call Settings.RegisterCanvasLayoutCategory + RegisterAddOnCategory + OpenToCategory; the canvas does not scroll (Spoken/UI/Layout.lua:3078), so the page must fit. InputBoxTemplate, UICheckButtonTemplate, UIPanelButtonTemplate used by many Forever addons. Active chat box via ChatFrameUtil.GetActiveWindow or ChatEdit_GetActiveWindow (OpenMap, Questie).
- L6 Done in feff51a: Options.lua (replaces Language.lua window; bar button Opciones), Phrases.Rebuild with hidden/myPhrases, Reply.Start shared with /en. Suites: receiver 124/124, protocol 67/67, Python OK, installer 29/29. Live: "gracias por el grupo, nos vemos" -> "Thanks for the group, see you later" (SAY). Unverified in game: page layout fits, SAY/YELL/CHANNEL sends from the translated (paste-triggered) path may be blocked by the client.
- L7 2026-12-16 /code-review: (1) own phrases sent from the paste path blocked on SAY/YELL/CHANNEL; (2) sticky chatType SAY sends quick phrases to /say while in a group; (3) stale WHISPER target. User: "la fraces cuando se tradusca no es mejor dejarla guarda en el juego asi no se bulve a pedir a la api" -> S7 fixes (1). (2)/(3) await the user's decision.
- L8 2026-12-17 "arreglá lo de las frases rápidas que van a decir, dame el pan y como funcionaria" -> plan with the "Enviar a" row, approved: "si, hazlo así". Fixes review (2) sticky SAY and (3) stale whisper. Branch fix/frases-destino. Suites: receiver 153/153, protocol 67/67, abbrev 29/29, Python OK, installer 29/29.
- L9 2026-12-17 In game: "listo, ya corrí el instalador y anda bien" — Enviar a row accepted.
- L10 2026-12-17 Own phrases in game: first "no funcionó en decir ni en hermandad"; cause was Auto still selected (panel resets to Auto on open, no group → message). With Hermandad picked first: built-in "Gracias" and own "Espera un momento" → "Wait a moment" both sent to guild: "si, salió en hermandad". SavedVariables show en saved.
- L11 2026-12-17 "si, que recuerde lo que elegí" — the reset to Auto confused the user (L10). Destination now saved. Suites: receiver 158/158, protocol 67/67, abbrev 29/29, Python OK, installer 29/29.
