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
  _G.IsPlayerMoving = function() return g.moving end
  _G.DEFAULT_CHAT_FRAME = { AddMessage = function(_, line) g.lines[#g.lines + 1] = line end }
  _G.ChatFontNormal, _G.ChatTypeInfo, _G.SlashCmdList = {}, {}, {}
  _G.UIParent = { GetEffectiveScale = function() return 1 end }
  _G.GetPhysicalScreenSize = function() return 1920, 1080 end
  _G.ChatFrameUtil = nil
  _G.ChatFrame_OpenChat = function() g.chatOpened = g.chatOpened + 1; g.kb = "chat" end
  _G.Ambiguate = nil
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
      CreateTexture = function() return setmetatable({}, { __index = function() return noop end }) end,
    }
    setmetatable(f, { __index = function(_, k) return methods[k] or noop end })
    g.frames[#g.frames + 1] = f
    return f
  end
  g.ns = {}
  for _, name in ipairs({ "Protocol", "Core", "Pixels", "Receiver" }) do
    assert(loadfile("addon/BabelForever/" .. name .. ".lua"))("BabelForever", g.ns)
  end
  for _, f in ipairs(g.frames) do
    if f.scripts.OnEnterPressed then g.box = f end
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
  function g.whisper(text) g.events.scripts.OnEvent(g.events, "CHAT_MSG_WHISPER", text, "Bob") end
  function g.paste(text)
    g.box.text = text
    g.box.scripts.OnTextChanged(g.box, true)
  end
  return g
end

do -- idle player: focus taken, RDY shown, paste shown without Enter, focus released
  local g = NewGame()
  g.now = 1
  g.whisper("are you coming?")
  g.advance(0.5)
  check("idle: receiver focused", g.kb, g.box)
  check("idle: block shows RDY", g.block.shown, true)
  g.paste("BF1||MSG||1||WHISPER||Bob||¿vienes?")
  check("paste: line shown", g.lines[#g.lines], "[ES] [Susurro] Bob: ¿vienes?")
  g.advance(0.2)
  check("paste: focus released (nothing pending)", g.kb, nil)
  check("paste: block hidden", g.block.shown, false)
  local count = #g.lines
  g.paste("BF1||MSG||1||WHISPER||Bob||¿vienes?")
  check("duplicate paste ignored", #g.lines, count)
end

do -- Enter while waiting: chat opens and RDY disappears at once (no stale ready signal)
  local g = NewGame()
  g.now = 1
  g.whisper("hi")
  g.advance(0.5)
  g.box.text = ""
  g.box.scripts.OnEnterPressed(g.box)
  check("enter: chat opened", g.chatOpened, 1)
  check("enter: RDY gone immediately", g.block.shown, false)
end

do -- the player types: release at once, no line, retried later
  local g = NewGame()
  g.now = 1
  g.whisper("hi")
  g.advance(0.5)
  g.paste("B")
  check("typing: focus released", g.kb, nil)
  check("typing: RDY gone immediately", g.block.shown, false)
  check("typing: nothing shown", #g.lines, 0)
  g.advance(2.5)
  check("typing: retried after delay", g.kb, g.box)
end

do -- never in combat or while moving or typing elsewhere
  local g = NewGame()
  g.now = 1
  g.combat = true
  g.whisper("hi")
  g.advance(1)
  check("combat: no focus", g.kb, nil)
  g.combat, g.moving = false, true
  g.advance(1)
  check("moving: no focus", g.kb, nil)
  g.moving, g.kb = false, "chat"
  g.advance(1)
  check("typing elsewhere: chat keeps focus", g.kb, "chat")
end

do -- combat starts while waiting: released
  local g = NewGame()
  g.now = 1
  g.whisper("hi")
  g.advance(0.5)
  for _, f in ipairs(g.frames) do
    if f ~= g.events and f.scripts.OnEvent then f.scripts.OnEvent(f, "PLAYER_REGEN_DISABLED") end
  end
  check("combat start: released", g.kb, nil)
  check("combat start: RDY gone", g.block.shown, false)
end

print(string.format("%d/%d receiver checks passed", total - failures, total))
if failures > 0 then os.exit(1) end
