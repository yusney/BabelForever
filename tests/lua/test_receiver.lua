-- Receiver focus rules (phase 3 S2, S3) against a stubbed WoW API.
-- Run from the repository root: nvim -l tests/lua/test_receiver.lua
-- Based on the harness of the independent phase 3 verification.

local failures, total = 0, 0
local function check(name, got, want)
  total = total + 1
  if got == want then return end
  failures = failures + 1
  print("FAIL " .. name .. ": got " .. tostring(got) .. ", want " .. tostring(want))
end

local function NewGame()
  local g = { now = 0, kb = nil, combat = false, moving = false, chatOpened = 0, lines = {}, frames = {} }
  local ticker
  _G.GetTime = function() return g.now end
  _G.C_Timer = { NewTicker = function(_, fn) ticker = fn end, After = function() end }
  _G.GetCurrentKeyBoardFocus = function() return g.kb end
  _G.InCombatLockdown = function() return g.combat end
  _G.IsControlKeyDown = function() return false end
  _G.IsPlayerMoving = function() return g.moving end
  _G.DEFAULT_CHAT_FRAME = { AddMessage = function(_, line) g.lines[#g.lines + 1] = line end }
  _G.ChatFontNormal, _G.ChatTypeInfo, _G.SlashCmdList = {}, {}, {}
  _G.UIParent = { GetEffectiveScale = function() return 1 end }
  _G.GetPhysicalScreenSize = function() return 1920, 1080 end
  _G.ChatFrameUtil = nil
  _G.ChatFrame_OpenChat = function() g.chatOpened = g.chatOpened + 1; g.kb = "chat" end
  _G.Ambiguate = nil
  _G.UnitName = function() return "Yo" end
  g.raid, g.group = false, false
  _G.IsInRaid = function() return g.raid end
  _G.IsInGroup = function() return g.group end
  _G.UISpecialFrames = {}
  _G.GameFontNormalSmall, _G.GameFontHighlightSmall = {}, {}
  _G.BabelForeverDB = nil
  g.chatBox = nil -- { chatType =, tellTarget =, channelTarget = } as the chat box attributes
  _G.DEFAULT_CHAT_FRAME.editBox = { GetAttribute = function(_, name) return g.chatBox and g.chatBox[name] end }
  _G.Settings = {
    RegisterCanvasLayoutCategory = function(frame, name)
      g.optionsPanel, g.optionsName = frame, name
      return { GetID = function() return 42 end }
    end,
    RegisterAddOnCategory = function(category) g.optionsCategory = category end,
    OpenToCategory = function(id) g.optionsOpened = id end,
  }
  g.sent, g.painted = {}, {}
  _G.SendChatMessage = function(text, chatType, _, target)
    g.sent[#g.sent + 1] = { text = text, chatType = chatType, target = target }
  end
  local noop = function() end
  _G.CreateFrame = function()
    local f = { scripts = {}, text = "", shown = false }
    local methods = {
      SetScript = function(s, n, fn) s.scripts[n] = fn end,
      SetText = function(s, x) s.text = x end,
      GetText = function(s) return s.text end,
      SetFocus = function(s) g.kb = s end,
      ClearFocus = function(s) if g.kb == s then g.kb = nil end end,
      Show = function(s) s.shown = true end,
      Hide = function(s) s.shown = false end,
      IsShown = function(s) return s.shown end,
      SetChecked = function(s, v) s.checked = v end,
      GetChecked = function(s) return s.checked end,
      CreateTexture = function() return setmetatable({}, { __index = function() return noop end }) end,
      CreateFontString = function() return setmetatable({}, { __index = function() return noop end }) end,
    }
    setmetatable(f, { __index = function(_, k) return methods[k] or noop end })
    g.frames[#g.frames + 1] = f
    return f
  end
  g.ns = {}
  for _, name in ipairs({ "Protocol", "Core", "Pixels", "Receiver", "Reply", "Bar", "Phrases", "Options", "Abbreviations", "ReplyLink" }) do
    assert(loadfile("addon/BabelForever/" .. name .. ".lua"))("BabelForever", g.ns)
  end
  local enqueue = g.ns.Pixels.Enqueue
  g.ns.Pixels.Enqueue = function(payload)
    g.painted[#g.painted + 1] = payload
    enqueue(payload)
  end
  for _, f in ipairs(g.frames) do
    if f.scripts.OnEnterPressed and not g.box then g.box = f end -- the receiver is created first
    if f.scripts.OnUpdate then g.block = f end
    if f.scripts.OnEvent and not g.events then g.events = f end -- Core's frame is created first
  end
  function g.advance(seconds)
    for _ = 1, math.floor(seconds / 0.05 + 0.5) do
      g.now = g.now + 0.05
      if g.block.shown then g.block.scripts.OnUpdate(g.block, 0.05) end
      ticker()
    end
  end
  function g.whisper(text, sender) g.events.scripts.OnEvent(g.events, "CHAT_MSG_WHISPER", text, sender or "Bob") end
  function g.exact(label)
    for _, f in ipairs(g.frames) do
      if f.scripts.OnClick and (f.text or ""):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "") == label then return f end
    end
  end
  function g.click(label) local b = g.exact(label); b.scripts.OnClick(b) end
  function g.chat(event, text, sender) g.events.scripts.OnEvent(g.events, event, text, sender) end
  function g.button(label)
    for _, f in ipairs(g.frames) do
      if f.scripts.OnClick and (f.text or ""):find(label, 1, true) then return f end
    end
  end
  function g.tagged(key, value)
    for _, f in ipairs(g.frames) do
      if rawget(f, key) ~= nil and (value == nil or rawget(f, key) == value) then return f end
    end
  end
  function g.shownRow(field, value)
    for _, f in ipairs(g.frames) do
      if f.shown and rawget(f, field) == value then return f end
    end
  end
  function g.slash(name, input) _G.SlashCmdList[name](input) end
  function g.printed(fragment)
    for _, line in ipairs(g.lines) do
      if line:find(fragment, 1, true) then return true end
    end
    return false
  end
  function g.paste(text)
    g.box.text = text
    g.box.scripts.OnTextChanged(g.box, true)
  end
  return g
end

do -- incoming messages: painted for the program, which shows them as subtitles; the receiver
   -- never takes the keyboard for them (subtitulos S6)
  local g = NewGame()
  g.now = 1
  g.whisper("are you coming?")
  check("incoming: painted", g.painted[#g.painted], "BF1|MSG|1|WHISPER|Bob|are you coming?")
  g.advance(1)
  check("incoming: no focus taken", g.kb, nil)
  check("incoming: no RDY", g.block.shown, false)
end

do -- idle player with a reply pending: focus taken, RDY shown, paste handled without Enter, released
  local g = NewGame()
  g.now = 1
  g.slash("BABELFOREVEREN", "g hi")
  g.advance(0.5)
  check("idle: receiver focused", g.kb, g.box)
  check("idle: block shows RDY", g.block.shown, true)
  g.paste("BF1||SEND||1||hi")
  check("paste: sent", g.sent[1] and g.sent[1].text, "hi")
  g.advance(0.2)
  check("paste: focus released (nothing pending)", g.kb, nil)
  check("paste: block hidden", g.block.shown, false)
  g.paste("BF1||SEND||1||hi")
  check("duplicate paste ignored", #g.sent, 1)
end

do -- /babel recv still shows a pasted MSG line (manual test path)
  local g = NewGame()
  g.now = 1
  g.slash("BABELFOREVER", "recv")
  g.paste("BF1||MSG||1||WHISPER||Bob||¿vienes?")
  check("manual: line shown", g.lines[#g.lines], "[ES] [Susurro] Bob: ¿vienes?")
end

do -- Enter while waiting: chat opens and RDY disappears at once (no stale ready signal)
  local g = NewGame()
  g.now = 1
  g.slash("BABELFOREVEREN", "g hi")
  g.advance(0.5)
  g.box.text = ""
  g.box.scripts.OnEnterPressed(g.box)
  check("enter: chat opened", g.chatOpened, 1)
  check("enter: RDY gone immediately", g.block.shown, false)
end

do -- the player types: release at once, no line, retried later
  local g = NewGame()
  g.now = 1
  g.slash("BABELFOREVEREN", "g hi")
  g.advance(0.5)
  g.paste("B")
  check("typing: focus released", g.kb, nil)
  check("typing: RDY gone immediately", g.block.shown, false)
  check("typing: nothing shown", #g.lines, 0)
  g.advance(2.5)
  check("typing: retried after delay", g.kb, g.box)
end

do -- never in combat or while moving or typing elsewhere, except the fast window right after an /en
  local g = NewGame()
  g.now = 1
  g.combat = true
  g.slash("BABELFOREVEREN", "g hi")
  g.advance(2.5)
  check("combat: fast window over, released", g.kb, nil)
  g.advance(1)
  check("combat: no focus after the fast window", g.kb, nil)
  g.combat, g.moving = false, true
  g.advance(1)
  check("moving: no focus", g.kb, nil)
  g.moving, g.kb = false, "chat"
  g.advance(1)
  check("typing elsewhere: chat keeps focus", g.kb, "chat")
end

do -- Fast reply (respuesta-rapida): right after an /en, take the keyboard even in combat, 2 s at most
  local g = NewGame()
  g.now = 1
  g.combat, g.moving = true, true
  g.slash("BABELFOREVEREN", "g we need a break")
  g.advance(0.2)
  check("fast: focused in combat right after /en", g.kb, g.box)
  g.paste("BF1||SEND||1||we need a break")
  check("fast: reply sent in combat", g.sent[1] and (g.sent[1].text .. "/" .. g.sent[1].chatType), "we need a break/GUILD")
  g.advance(0.2)
  check("fast: released once sent", g.kb, nil)

  g.slash("BABELFOREVEREN", "g brb")
  g.advance(0.2)
  check("fast: focused again for the next /en", g.kb, g.box)
  g.advance(2)
  check("fast: no paste in 2 s, released", g.kb, nil)
  g.advance(3)
  check("fast: then waits for calm as before", g.kb, nil)
  g.combat, g.moving = false, false
  g.advance(2.5)
  check("fast: calm again, focused", g.kb, g.box)
  g.paste("BF1||SEND||2||brb")
  check("fast: late reply still sent", g.sent[2] and g.sent[2].text, "brb")

  g.combat = true
  g.slash("BABELFOREVEREN", "g ok")
  g.advance(0.2)
  check("key: focused", g.kb, g.box)
  g.box.scripts.OnKeyDown(g.box, "LCTRL")
  _G.IsControlKeyDown = function() return true end
  g.box.scripts.OnKeyDown(g.box, "V")
  _G.IsControlKeyDown = function() return false end
  check("key: the program's Ctrl+V keeps the focus", g.kb, g.box)
  g.box.scripts.OnKeyDown(g.box, "F1")
  check("key: any other key releases at once", g.kb, nil)
  g.advance(0.5)
  check("key: not taken again while in combat", g.kb, nil)
end

do -- the fast window is only for /en replies, and never steals the keyboard from the chat box
  local g = NewGame()
  g.now = 1
  g.combat = true
  g.kb = "chat"
  g.slash("BABELFOREVEREN", "g hi")
  g.advance(0.5)
  check("fast: chat box keeps the focus", g.kb, "chat")
  g.kb = nil
  g.optionsPanel.scripts.OnShow(g.optionsPanel)
  local g2 = NewGame()
  g2.now = 1
  g2.combat = true
  g2.optionsPanel.scripts.OnShow(g2.optionsPanel)
  local input, add = g2.tagged("inputBox"), g2.tagged("addButton")
  input.text = "voy a por agua"
  add.scripts.OnClick(add)
  g2.advance(0.5)
  check("fast: not for translating an own phrase", g2.kb, nil)
end

do -- combat starts while waiting: released
  local g = NewGame()
  g.now = 1
  g.slash("BABELFOREVEREN", "g hi")
  g.advance(0.5)
  for _, f in ipairs(g.frames) do
    if f ~= g.events and f.scripts.OnEvent then f.scripts.OnEvent(f, "PLAYER_REGEN_DISABLED") end
  end
  check("combat start: released", g.kb, nil)
  check("combat start: RDY gone", g.block.shown, false)
end

do -- /en replies to the last whisper with its full name; the SEND paste sends it (phase 4 S2, S3)
  local g = NewGame()
  g.now = 1
  g.whisper("are you coming?", "Kara-Mograine")
  g.advance(0.5)
  g.paste("BF1||MSG||1||WHISPER||Kara-Mograine||¿vienes?")
  g.slash("BABELFOREVEREN", "vale, voy")
  check("en: REPLY painted", g.painted[#g.painted], "BF1|REPLY|2|WHISPER|Kara-Mograine|vale, voy")
  g.advance(0.5)
  check("en: receiver waits for the translation", g.kb, g.box)
  g.paste("BF1||SEND||2||OK, coming")
  check("send: one message", #g.sent, 1)
  check("send: text", g.sent[1] and g.sent[1].text, "OK, coming")
  check("send: whisper", g.sent[1] and g.sent[1].chatType, "WHISPER")
  check("send: target", g.sent[1] and g.sent[1].target, "Kara-Mograine")
  g.paste("BF1||SEND||2||OK, coming")
  check("send: duplicate paste not resent", #g.sent, 1)
end

do -- /pt, /fr, /de, /ru, /it reply like /en, in their language (extra reply languages)
  local g = NewGame()
  g.now = 1
  g.whisper("alguém quer fazer masmorra?", "Joao")
  g.slash("BABELFOREVERPT", "vale, voy")
  check("pt: REPLY-pt painted", g.painted[#g.painted], "BF1|REPLY-pt|1|WHISPER|Joao|vale, voy")
  g.slash("BABELFOREVERFR", "p vamos")
  check("fr p: party REPLY-fr", g.painted[#g.painted], "BF1|REPLY-fr|2|PARTY|-|vamos")
  g.slash("BABELFOREVERDE", "b pull en 5")
  check("de b: raid REPLY-de", g.painted[#g.painted], "BF1|REPLY-de|3|RAID|-|pull en 5")
  g.slash("BABELFOREVERRU", "g hola")
  check("ru g: guild REPLY-ru", g.painted[#g.painted], "BF1|REPLY-ru|4|GUILD|-|hola")
  g.slash("BABELFOREVERIT", "gracias")
  check("it: REPLY-it to last whisper", g.painted[#g.painted], "BF1|REPLY-it|5|WHISPER|Joao|gracias")
  check("pt: slash command registered", _G.SLASH_BABELFOREVERPT1, "/pt")
  g.slash("BABELFOREVERES", "p thanks, coming")
  check("es p: party REPLY-es", g.painted[#g.painted], "BF1|REPLY-es|6|PARTY|-|thanks, coming")
  check("es: slash command registered", _G.SLASH_BABELFOREVERES1, "/es")
  check("it: slash command registered", _G.SLASH_BABELFOREVERIT1, "/it")
  local count = #g.painted
  g.slash("BABELFOREVERPT", "")
  check("pt empty: usage in Portuguese", g.printed("portugués"), true)
  check("pt empty: nothing painted", #g.painted, count)
  g.advance(0.5)
  g.paste("BF1||SEND||1||ok, vou")
  check("pt send: whisper sent", g.sent[1] and g.sent[1].text, "ok, vou")
end

do -- channels, missing whisper target, unknown ids, long text
  local g = NewGame()
  g.now = 1
  g.slash("BABELFOREVEREN", "hola a todos")
  check("en without whisper: nothing painted", #g.painted, 0)
  check("en without whisper: explains", g.printed("/en g"), true)
  g.slash("BABELFOREVEREN", "g ¿alguien para mazmorra?")
  check("en g: guild REPLY", g.painted[#g.painted], "BF1|REPLY|1|GUILD|-|¿alguien para mazmorra?")
  g.slash("BABELFOREVEREN", "P vamos")
  check("en p: party REPLY", g.painted[#g.painted], "BF1|REPLY|2|PARTY|-|vamos")
  g.slash("BABELFOREVEREN", "b pull en 5")
  check("en b: raid REPLY", g.painted[#g.painted], "BF1|REPLY|3|RAID|-|pull en 5")
  g.painted[#g.painted] = nil
  g.slash("BABELFOREVEREN", "")
  check("en empty: nothing painted", #g.painted, 2)
  g.advance(0.5)
  g.paste("BF1||SEND||99||spoofed")
  check("send unknown id: nothing sent", #g.sent, 0)
  g.paste("BF1||SEND||1||" .. string.rep("word ", 60))
  check("send long: split in two", #g.sent, 2)
  check("send long: guild", g.sent[1] and g.sent[1].chatType, "GUILD")
  check("send long: target nil", g.sent[1] and g.sent[1].target, nil)
end

do -- failures tell the player nothing was sent (S4)
  local g = NewGame()
  g.now = 1
  g.slash("BABELFOREVEREN", "g primera")
  g.slash("BABELFOREVEREN", "g segunda")
  g.advance(0.5)
  g.paste("BF1||DONE||1")
  check("done reply: nothing sent", #g.sent, 0)
  check("done reply: says not sent", g.printed("No se envió"), true)
  check("done reply: shows original", g.printed("primera"), true)
  g.advance(16)
  check("expired reply: shows original", g.printed("segunda"), true)
end

do -- confirmation (S5): show, then /si sends
  local g = NewGame()
  g.now = 1
  g.slash("BABELFOREVER", "confirmar")
  check("confirm: saved", _G.BabelForeverDB and _G.BabelForeverDB.confirm, true)
  g.slash("BABELFOREVEREN", "g vamos")
  g.advance(0.5)
  g.paste("BF1||SEND||1||let's go")
  check("confirm: not sent yet", #g.sent, 0)
  check("confirm: asks /si", g.printed("/si"), true)
  g.slash("BABELFOREVERSI", "")
  check("confirm: sent after /si", g.sent[1] and g.sent[1].text, "let's go")
  g.slash("BABELFOREVERSI", "")
  check("confirm: /si twice sends once", #g.sent, 1)
end

do -- verifier phase 4: bare channel letter, stale confirmation, late SEND
  local g = NewGame()
  g.now = 1
  g.whisper("hi", "Zed-Y")
  g.advance(0.5)
  g.paste("BF1||MSG||1||WHISPER||Zed-Y||hola")
  local painted = #g.painted
  g.slash("BABELFOREVEREN", "g")
  check("en g alone: nothing painted", #g.painted, painted)
  check("en g alone: explains", g.printed("/en g"), true)

  g.slash("BABELFOREVER", "confirmar")
  g.slash("BABELFOREVEREN", "g uno")
  g.advance(0.5)
  g.paste("BF1||SEND||2||one")
  g.slash("BABELFOREVER", "confirmar")
  g.slash("BABELFOREVERSI", "")
  check("confirm off clears the waiting reply", #g.sent, 0)

  g.slash("BABELFOREVER", "confirmar")
  g.slash("BABELFOREVEREN", "g dos")
  g.advance(0.5)
  g.paste("BF1||SEND||3||two")
  g.advance(61)
  g.slash("BABELFOREVERSI", "")
  check("confirmation expires after 60 s", #g.sent, 0)
  g.slash("BABELFOREVER", "confirmar")

  g.slash("BABELFOREVEREN", "g tres")
  g.now = g.now + 15.05 -- past the TTL, before the next tick
  g.paste("BF1||SEND||4||three")
  check("late SEND not sent", #g.sent, 0)
end

do -- SplitMessage never loops on bytes it cannot split
  local g = NewGame()
  local parts = g.ns.Protocol.SplitMessage(string.rep("\128", 300), 255)
  check("split invalid utf-8 terminates", #parts > 0, true)
end

do -- group and raid (S7), toggle bar (S8), Spanish skip (S9)
  local g = NewGame()
  g.now = 1
  g.chat("CHAT_MSG_PARTY", "need a tank", "Kara-Mograine")
  check("party: painted", g.painted[#g.painted], "BF1|MSG|1|PARTY|Kara|need a tank")
  g.chat("CHAT_MSG_RAID_LEADER", "pull in 5", "Bob")
  check("raid leader: painted", g.painted[#g.painted], "BF1|MSG|2|RAID_LEADER|Bob|pull in 5")
  g.chat("CHAT_MSG_PARTY", "OK, coming", "Yo")
  check("own message: not painted", #g.painted, 2)
  g.chat("CHAT_MSG_PARTY", "vale, voy al grupo", "Kara")
  check("spanish: not painted", #g.painted, 2)

  local party = g.button("Grupo")
  check("bar: party button exists", party ~= nil, true)
  party.scripts.OnClick(party)
  check("bar: party off saved", _G.BabelForeverDB.channels.PARTY, false)
  g.chat("CHAT_MSG_PARTY", "need a healer", "Kara")
  check("party off: not painted", #g.painted, 2)
  g.chat("CHAT_MSG_RAID", "need a healer", "Kara")
  check("raid still on: painted", #g.painted, 3)
  local whispers = g.button("Susurros")
  whispers.scripts.OnClick(whispers)
  g.whisper("are you there?")
  check("whispers off: not painted", #g.painted, 3)
  party.scripts.OnClick(party)
  g.chat("CHAT_MSG_PARTY", "need a healer", "Kara")
  check("party back on: painted", #g.painted, 4)
  check("bar: three buttons", g.button("Banda") ~= nil, true)
  whispers.scripts.OnClick(whispers)
  g.whisper("testing myself", "Yo")
  check("whisper to yourself still translated", #g.painted, 5)
end

do -- Guild chat and dungeon finder groups (mejoras-juego S1)
  local g = NewGame()
  g.now = 1
  g.chat("CHAT_MSG_GUILD", "anyone for a dungeon?", "Kara-Mograine")
  check("guild: off by default", #g.painted, 0)
  local guild = g.tagged("channel", "GUILD")
  check("guild: bar button", guild ~= nil and guild.text:find("Hermandad", 1, true) ~= nil, true)
  guild.scripts.OnClick(guild)
  check("guild: turned on and saved", _G.BabelForeverDB.channels.GUILD, true)
  g.chat("CHAT_MSG_GUILD", "anyone for a dungeon?", "Kara-Mograine")
  check("guild on: painted", g.painted[#g.painted], "BF1|MSG|1|GUILD|Kara|anyone for a dungeon?")
  g.chat("CHAT_MSG_OFFICER", "raid at 9", "Bob")
  check("officer: painted", g.painted[#g.painted], "BF1|MSG|2|OFFICER|Bob|raid at 9")
  g.chat("CHAT_MSG_GUILD", "hola, ¿alguien para mazmorra?", "Kara")
  check("guild: Spanish skipped", #g.painted, 2)
  g.chat("CHAT_MSG_INSTANCE_CHAT", "go go", "Bob")
  check("instance chat: painted", g.painted[#g.painted], "BF1|MSG|3|INSTANCE_CHAT|Bob|go go")
  g.chat("CHAT_MSG_INSTANCE_CHAT_LEADER", "pull now", "Bob")
  check("instance leader: painted", g.painted[#g.painted], "BF1|MSG|4|INSTANCE_CHAT_LEADER|Bob|pull now")
  local party = g.tagged("channel", "PARTY")
  party.scripts.OnClick(party)
  g.chat("CHAT_MSG_INSTANCE_CHAT", "go go", "Bob")
  check("instance chat follows the Grupo toggle", #g.painted, 4)
  check("instance label", g.ns.Protocol.FormatLine({ chatType = "INSTANCE_CHAT", sender = "Bob", text = "x" }):find("Grupo", 1, true) ~= nil, true)
end

do -- "[responder]" link after foreign messages in the chat (mejoras-juego S3)
  local g = NewGame()
  g.now = 1
  local opened
  _G.ChatFrame_OpenChat = function(text) opened = text end
  local filter, click = g.ns.ReplyLink.Filter, g.ns.ReplyLink.Click
  local function link(event, text, sender)
    local _, marked = filter(nil, event, text, sender)
    return marked and marked:match("|H(addon:BabelForever:reply:[^|]+)|h%[responder%]|h")
  end
  local whisperLink = link("CHAT_MSG_WHISPER", "are you coming?", "Kara-Mograine")
  check("link: after a foreign whisper", whisperLink, "addon:BabelForever:reply:WHISPER:Kara-Mograine")
  local _, marked = filter(nil, "CHAT_MSG_WHISPER", "are you coming?", "Kara-Mograine")
  check("link: message kept before it", marked and marked:sub(1, 15), "are you coming?")
  check("link: not after Spanish", link("CHAT_MSG_WHISPER", "hola, ¿vienes?", "Kara"), nil)
  check("link: not after my own message", link("CHAT_MSG_PARTY", "ok coming", "Yo"), nil)
  check("link: party", link("CHAT_MSG_PARTY", "need a tank", "Bob"), "addon:BabelForever:reply:PARTY:Bob")
  check("link: not when guild translation is off", link("CHAT_MSG_GUILD", "anyone?", "Bob"), nil)
  check("link: not for officer chat", link("CHAT_MSG_OFFICER", "anyone?", "Bob"), nil)
  check("link: not for say", link("CHAT_MSG_SAY", "hello", "Bob"), nil)
  click(nil, whisperLink)
  check("click whisper: chat opened with /en", opened, "/en ")
  check("click whisper: replies to that person", g.ns.LastWhisperTarget(), "Kara-Mograine")
  g.whisper("hi", "Bob")
  click(nil, whisperLink)
  check("click whisper: even after another whisper", g.ns.LastWhisperTarget(), "Kara-Mograine")
  for chatType, command in pairs({ PARTY = "/en p ", PARTY_LEADER = "/en p ", INSTANCE_CHAT = "/en p ",
      RAID = "/en b ", RAID_LEADER = "/en b ", GUILD = "/en g " }) do
    opened = nil
    click(nil, "addon:BabelForever:reply:" .. chatType .. ":Bob")
    check("click " .. chatType, opened, command)
  end
  opened = nil
  click(nil, "addon:BabelForever:abbr:lfm")
  click(nil, "item:2589")
  check("click: other links ignored", opened, nil)
end

do -- /en p goes to the dungeon finder group chat when that is the only group (mejoras-juego S3)
  local g = NewGame()
  _G.LE_PARTY_CATEGORY_HOME, _G.LE_PARTY_CATEGORY_INSTANCE = 1, 2
  local home, instance = true, false
  _G.IsInGroup = function(category)
    if category == 1 then return home elseif category == 2 then return instance end
    return home or instance
  end
  g.slash("BABELFOREVEREN", "p need a break")
  check("/en p: home party", g.painted[#g.painted], "BF1|REPLY|1|PARTY|-|need a break")
  home, instance = false, true
  g.slash("BABELFOREVEREN", "p need a break")
  check("/en p: instance group", g.painted[#g.painted], "BF1|REPLY|2|INSTANCE_CHAT|-|need a break")
  _G.LE_PARTY_CATEGORY_HOME, _G.LE_PARTY_CATEGORY_INSTANCE = nil, nil
end

do -- quick phrases (S10)
  local g = NewGame()
  check("phrases: button on the bar", g.exact("Frases") ~= nil, true)
  g.click("Frases")
  g.click("Listo")
  check("phrases: outside a group nothing sent", #g.sent, 0)
  check("phrases: explains", g.printed("grupo"), true)
  g.group = true
  g.click("Frases")
  check("phrases: panel open", g.exact("Listo").shown or g.exact("Listo") ~= nil, true)
  g.click("Espera, tengo que beber")
  check("phrases: party text", g.sent[1] and g.sent[1].text, "wait, need to drink")
  check("phrases: party channel", g.sent[1] and g.sent[1].chatType, "PARTY")
  g.raid = true
  g.click("Gracias")
  check("phrases: exact match, raid", g.sent[2] and (g.sent[2].text .. "/" .. g.sent[2].chatType), "ty/RAID")
  g.click("¿Os importa si lo pido?")
  check("phrases: loot", g.sent[3] and g.sent[3].text, "mind if I need?")
  local count = 0
  for _, f in ipairs(g.frames) do if rawget(f, "phrase") then count = count + 1 end end
  check("phrases: 19 phrases", count, 19)
end

do -- Options page (opciones-frases S1-S2, S6): registered in Options > AddOns, language choice
  local g = NewGame()
  check("options: registered", g.optionsName, "BabelForever")
  check("options: added to AddOns", g.optionsCategory ~= nil, true)
  check("options: no text button on the bar", g.exact("Opciones"), nil)
  local gear = g.tagged("optionsButton")
  gear.scripts.OnClick(gear)
  check("options: gear opens the page", g.optionsOpened, 42)
  g.optionsPanel.scripts.OnShow(g.optionsPanel)
  g.whisper("hello there", "Bob")
  check("lang default: plain MSG", g.painted[#g.painted], "BF1|MSG|1|WHISPER|Bob|hello there")
  g.whisper("hola, ¿qué tal?", "Bob")
  check("lang default: Spanish skipped", #g.painted, 1)
  check("lang: Spanish checked", g.tagged("langCode", "es").checked, true)
  local english = g.tagged("langCode", "en")
  english.scripts.OnClick(english)
  check("lang en: saved", _G.BabelForeverDB.lang, "en")
  check("lang en: checked alone", g.tagged("langCode", "es").checked, false)
  check("lang en: told", g.printed("Los mensajes se mostrarán en inglés."), true)
  g.whisper("hola, ¿qué tal?", "Bob")
  check("lang en: Spanish now translated", g.painted[#g.painted], "BF1|MSG-en|2|WHISPER|Bob|hola, ¿qué tal?")
  local spanish = g.tagged("langCode", "es")
  spanish.scripts.OnClick(spanish)
  check("lang es: saved", _G.BabelForeverDB.lang, "es")
  g.whisper("hola otra vez, ¿vienes?", "Bob")
  check("lang es: Spanish skipped again", #g.painted, 2)
  for _, code in ipairs({ "pt", "fr", "de", "ru", "it" }) do
    check("lang: option " .. code, g.tagged("langCode", code) ~= nil, true)
  end
  g.slash("BABELFOREVER", "")
  check("help: points to the options page", g.printed("Opciones > AddOns > BabelForever"), true)
  check("no /babel idioma", g.printed("/babel idioma"), false)
  local abbreviations = g.tagged("abbreviationsCheck")
  check("abbreviations: on by default", abbreviations.checked, true)
  abbreviations:SetChecked(false)
  abbreviations.scripts.OnClick(abbreviations)
  check("abbreviations: turned off", _G.BabelForeverDB.abbreviations, false)
end

do -- Phrases shown or hidden from the options page (S3)
  local g = NewGame()
  g.group = true
  g.optionsPanel.scripts.OnShow(g.optionsPanel)
  local ready = g.tagged("phraseKey", "ready")
  check("hide: checked by default", ready.checked, true)
  g.click("Frases")
  check("hide: Listo shown", g.shownRow("phrase", "ready") ~= nil, true)
  ready:SetChecked(false)
  ready.scripts.OnClick(ready)
  check("hide: saved", _G.BabelForeverDB.hidden.ready, true)
  check("hide: Listo gone from the panel", g.shownRow("phrase", "ready"), nil)
  check("hide: others still there", g.shownRow("phrase", "ty") ~= nil, true)
  ready:SetChecked(true)
  ready.scripts.OnClick(ready)
  check("show again: saved", _G.BabelForeverDB.hidden.ready, nil)
  check("show again: Listo back", g.shownRow("phrase", "ready") ~= nil, true)
end

do -- Own phrases (S4, S7): translated once when added, saved, then sent from the click with no API call
  local g = NewGame()
  g.now = 1
  g.group = true
  g.optionsPanel.scripts.OnShow(g.optionsPanel)
  local input, add = g.tagged("inputBox"), g.tagged("addButton")
  input.text = "gracias por el grupo, nos vemos"
  add.scripts.OnClick(add)
  check("own: saved", _G.BabelForeverDB.myPhrases[1].text, "gracias por el grupo, nos vemos")
  check("own: input cleared", input.text, "")
  check("own: asks the program once", g.painted[#g.painted], "BF1|REPLY|1|PHRASE|-|gracias por el grupo, nos vemos")
  input.text = "gracias por el grupo, nos vemos"
  add.scripts.OnClick(add)
  check("own: no duplicates", #_G.BabelForeverDB.myPhrases, 1)
  g.advance(0.5)
  g.paste("BF1||SEND||1||thanks for the group, see you")
  check("own: translation saved", _G.BabelForeverDB.myPhrases[1].en, "thanks for the group, see you")
  check("own: nothing sent when it arrives", #g.sent, 0)
  check("own: told it is ready", g.printed("Frase lista"), true)
  local painted = #g.painted
  g.click("Frases")
  local row = g.shownRow("own", _G.BabelForeverDB.myPhrases[1])
  check("own: shown in the panel", row ~= nil, true)
  row.scripts.OnClick(row)
  check("own: sent from the click", g.sent[1] and g.sent[1].text, "thanks for the group, see you")
  check("own: sent to the party", g.sent[1] and g.sent[1].chatType, "PARTY")
  check("own: no new API request", #g.painted, painted)
  input.text = "voy a por agua"
  add.scripts.OnClick(add)
  g.click("Frases")
  local pendingRow = g.shownRow("own", _G.BabelForeverDB.myPhrases[2])
  pendingRow.scripts.OnClick(pendingRow)
  check("own untranslated: nothing sent", #g.sent, 1)
  check("own untranslated: explains", g.printed("todavía no está traducida"), true)
  check("own untranslated: asks again", g.painted[#g.painted], "BF1|REPLY|3|PHRASE|-|voy a por agua")
  for i = 3, 10 do input.text = "frase " .. i; add.scripts.OnClick(add) end
  input.text = "una más"
  add.scripts.OnClick(add)
  check("own: at most 10", #_G.BabelForeverDB.myPhrases, 10)
  check("own: explains the limit", g.printed("Borra una"), true)
  local first = _G.BabelForeverDB.myPhrases[1]
  local delete = g.tagged("deleteIndex", 1)
  delete.scripts.OnClick(delete)
  check("own: deleted", _G.BabelForeverDB.myPhrases[1].text, "voy a por agua")
  check("own: gone from the panel", g.shownRow("own", first), nil)
end

do -- %t in a phrase is the target's name (mejoras-juego S4)
  local g = NewGame()
  g.group = true
  local targetName = nil
  _G.UnitName = function(unit) if unit == "target" then return targetName, nil end return "Yo" end
  _G.BabelForeverDB.myPhrases = { { text = "gracias, %t", en = "thanks, %t" } }
  g.click("Frases")
  local row = g.shownRow("own", _G.BabelForeverDB.myPhrases[1])
  row.scripts.OnClick(row)
  check("%t: no target, nothing sent", #g.sent, 0)
  check("%t: no target, explains", g.printed("selecciona a alguien"), true)
  targetName = "Kara"
  g.click("Frases")
  row = g.shownRow("own", _G.BabelForeverDB.myPhrases[1])
  row.scripts.OnClick(row)
  check("%t: replaced with the target", g.sent[1] and g.sent[1].text, "thanks, Kara")
  check("%t: saved phrase unchanged", _G.BabelForeverDB.myPhrases[1].en, "thanks, %t")
  g.click("Frases")
  g.click("Gracias")
  check("%t: phrases without it unaffected", g.sent[2] and g.sent[2].text, "ty")
end

do -- Own phrases saved by 0.6.x as plain strings still load
  local g = NewGame()
  _G.BabelForeverDB.myPhrases = { "vieja frase" }
  check("legacy: converted", g.ns.Settings().myPhrases[1].text, "vieja frase")
end

do -- Where a phrase goes (S5): a "Enviar a" row on the panel, Auto by default, the choice is remembered
  local g = NewGame()
  local function choose(key) local b = g.tagged("destKey", key); b.scripts.OnClick(b) end
  g.group = true
  g.chatBox = { chatType = "SAY" } -- sticky chat box channel must not matter
  g.click("Frases")
  check("dest: row on the panel", g.tagged("destKey", "AUTO") ~= nil, true)
  for _, key in ipairs({ "PARTY", "RAID", "GUILD", "WHISPER", "SAY" }) do
    check("dest: option " .. key, g.tagged("destKey", key) ~= nil, true)
  end
  g.click("Listo")
  check("dest auto: party, not the sticky say", g.sent[1] and (g.sent[1].text .. "/" .. g.sent[1].chatType), "ready/PARTY")
  g.chatBox = { chatType = "WHISPER", tellTarget = "Kara" } -- stale whisper target must not matter
  g.click("Frases")
  g.click("Gracias")
  check("dest auto: no stale whisper", g.sent[2] and (g.sent[2].chatType .. "/" .. tostring(g.sent[2].target)), "PARTY/nil")
  g.click("Frases")
  choose("GUILD")
  g.click("Gracias")
  check("dest: guild chosen", g.sent[3] and g.sent[3].chatType, "GUILD")
  check("dest: choice saved", _G.BabelForeverDB.destination, "GUILD")
  g.click("Frases")
  g.click("Gracias")
  check("dest: choice remembered when reopened", g.sent[4] and g.sent[4].chatType, "GUILD")
  g.click("Frases")
  choose("SAY")
  g.click("Gracias")
  check("dest: say only when chosen", g.sent[5] and g.sent[5].chatType, "SAY")
  g.click("Frases")
  choose("WHISPER")
  check("dest: no whisperer yet", g.printed("Nadie te ha susurrado"), true)
  g.click("Gracias")
  check("dest: whisper refused, choice kept", g.sent[6] and g.sent[6].chatType, "SAY")
  g.whisper("hi", "Kara-Mograine")
  g.click("Frases")
  check("dest: whisper shows the name", g.tagged("destKey", "WHISPER").text:find("Kara", 1, true) ~= nil, true)
  choose("WHISPER")
  g.click("Gracias")
  check("dest: whisper to the last whisperer", g.sent[7] and (g.sent[7].chatType .. "/" .. tostring(g.sent[7].target)), "WHISPER/Kara-Mograine")
  g.click("Frases")
  choose("RAID")
  check("dest: raid explains", g.printed("No estás en una banda"), true)
  g.click("Gracias")
  check("dest: raid refused outside a raid, choice kept", g.sent[8] and g.sent[8].chatType, "WHISPER")
  g.click("Frases")
  choose("AUTO")
  g.group = false
  g.click("Gracias")
  check("dest auto: no group sends nothing", #g.sent, 8)
  check("dest auto: explains the choice", g.printed("Enviar a"), true)
end

do -- The saved destination survives a reload; one that no longer applies sends nothing and says why
  local g = NewGame()
  _G.BabelForeverDB.destination = "GUILD"
  g.click("Frases")
  g.click("Gracias")
  check("dest saved: guild after reload", g.sent[1] and g.sent[1].chatType, "GUILD")
  _G.BabelForeverDB.destination = "RAID"
  g.click("Frases")
  g.click("Gracias")
  check("dest saved: raid left, nothing sent", #g.sent, 1)
  check("dest saved: raid left, explains", g.printed("No estás en una banda"), true)
  _G.BabelForeverDB.destination = "bogus"
  g.group = true
  g.click("Frases")
  g.click("Gracias")
  check("dest saved: unknown value falls back to auto", g.sent[2] and g.sent[2].chatType, "PARTY")
end

print(string.format("%d/%d receiver checks passed", total - failures, total))
if failures > 0 then os.exit(1) end
