# Feature: BabelForever page in the game's AddOns options (language + phrases)
Branch: feat/responder-es (local). Delivery: ask-on-risk. Runners: `nvim -l tests/lua/test_receiver.lua`, `nvim -l tests/lua/test_protocol.lua`, `python3 -m unittest discover -s tests/python`.

## Specs
- S1 "eso podemos ponerlo el el menu addon cuando marce el ado poder hacer todo eso": a BabelForever page under the game's Options > AddOns (Settings canvas category, verified in installed Forever addons Spoken/NeedRoll/QuestieTrace).
- S2 The page holds the incoming-message language choice (replaces the separate Idioma window built earlier).
- S3 "tener una seccion donde pueda personalizar los mensajes quiera que se muestren": each built-in phrase of the Frases panel can be shown or hidden.
- S4 Own phrases: written in Spanish, added and deleted on the page; shown in the Frases panel; sent translated to English through the program (like /en). Assumption from the accepted proposal; cap of 10 own phrases (layout assumption).
- S5 "que se envie en el cha donde este parado": a phrase click sends to the chat the player is on (chat box chatType: SAY, YELL, PARTY, RAID, GUILD, OFFICER, WHISPER with its target, CHANNEL with its number, INSTANCE_CHAT); without chat info, the old group/raid rule.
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
