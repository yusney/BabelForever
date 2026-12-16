-- Abbreviations explained on mouse-over (Abbreviations.lua) against a stubbed WoW API.
-- Run from the repository root: nvim -l tests/lua/test_abbrev.lua

local failures, total = 0, 0
local function check(name, got, want)
  total = total + 1
  if got == want then return end
  failures = failures + 1
  print("FAIL " .. name .. ": got " .. tostring(got) .. ", want " .. tostring(want))
end

local filters, hooks, tooltip = {}, {}, { lines = {} }
_G.ChatFrameUtil = { AddMessageEventFilter = function(event, fn) filters[event] = fn end }
_G.NUM_CHAT_WINDOWS = 2
for i = 1, 2 do
  _G["ChatFrame" .. i] = { HookScript = function(self, name, fn) hooks[#hooks + 1] = { frame = self, name = name, fn = fn } end }
end
_G.GameTooltip = {
  SetOwner = function() tooltip.lines = {}; tooltip.shown = false end,
  SetText = function(_, text) tooltip.lines[#tooltip.lines + 1] = text end,
  AddLine = function(_, text) tooltip.lines[#tooltip.lines + 1] = text end,
  Show = function() tooltip.shown = true end,
  Hide = function() tooltip.shown = false end,
}
local settings = {}
local ns = { Settings = function() return settings end }
assert(loadfile("addon/BabelForever/Abbreviations.lua"))("BabelForever", ns)
local A = ns.Abbreviations

local function link(word, key)
  return "|cff9fd5ff|Haddon:BabelForever:abbr:" .. (key or word:lower()) .. "|h" .. word .. "|h|r"
end

-- Marking
check("brb marked", A.Mark("brb guys"), link("brb") .. " guys")
check("case kept", A.Mark("BRB"), link("BRB", "brb"))
check("several", A.Mark("ty, gj all"), link("ty") .. ", " .. link("gj") .. " all")
check("whole words only", A.Mark("bribe brbx"), "bribe brbx")
check("lf2m", A.Mark("LF2M sfk"), link("LF2M", "lf2m") .. " " .. link("sfk"))
check("plain text unchanged", A.Mark("hello there"), "hello there")
local item = "|cff9d9d9d|Hitem:2770::::::::1:::::::|h[Copper Ore]|h|r"
check("item link untouched", A.Mark("wts " .. item .. " pst"), link("wts") .. " " .. item .. " " .. link("pst"))
check("colour codes untouched", A.Mark("|cffff0000ty|r"), "|cffff0000" .. link("ty") .. "|r")
check("escaped bar kept", A.Mark("a || brb"), "a || " .. link("brb"))
check("texture untouched", A.Mark("|TInterface\\Icons\\afk:0|t afk"), "|TInterface\\Icons\\afk:0|t " .. link("afk"))

-- Meanings
check("meaning brb", A.Meaning("brb"), "Ya vuelvo (be right back).")
check("meaning lf3m", A.Meaning("lf3m"), "Buscan 3 jugadores más para el grupo.")
check("meaning lf1m", A.Meaning("lf1m"), "Buscan 1 jugador más para el grupo.")
check("meaning dm both", A.Meaning("dm"):find("Minas de la Muerte", 1, true) ~= nil, true)
check("unknown", A.Meaning("zzz"), nil)

-- Chat filter on the players' chat
local filter = filters.CHAT_MSG_PARTY
check("filter registered for party", filter ~= nil, true)
check("filter registered for channels", filters.CHAT_MSG_CHANNEL ~= nil, true)
local changed, message, sender = filter(nil, "CHAT_MSG_PARTY", "omw", "Kara")
check("filter changes the line", changed, false)
check("filter marks", message, link("omw"))
check("filter keeps other args", sender, "Kara")
check("filter leaves plain lines", select(2, filter(nil, "CHAT_MSG_PARTY", "hola", "Kara")), nil)
_G.canaccessvalue = function() return false end
check("secret line untouched", select(2, filter(nil, "CHAT_MSG_PARTY", "omw", "Kara")), nil)
_G.canaccessvalue = nil
settings.abbreviations = false
check("turned off: untouched", select(2, filter(nil, "CHAT_MSG_PARTY", "omw", "Kara")), nil)
settings.abbreviations = nil

-- Tooltip on mouse-over
check("hooked both chat windows", #hooks, 4)
local enter, leave
for _, h in ipairs(hooks) do
  if h.frame == _G.ChatFrame1 and h.name == "OnHyperlinkEnter" then enter = h.fn end
  if h.frame == _G.ChatFrame1 and h.name == "OnHyperlinkLeave" then leave = h.fn end
end
enter(_G.ChatFrame1, "addon:BabelForever:abbr:oom")
check("tooltip shown", tooltip.shown, true)
check("tooltip word", tooltip.lines[1], "oom")
check("tooltip meaning", tooltip.lines[2], "Sin maná (out of mana).")
leave(_G.ChatFrame1)
check("tooltip hidden", tooltip.shown, false)
enter(_G.ChatFrame1, "item:2770")
check("other links ignored", tooltip.shown, false)

print(string.format("%d/%d abbreviation checks passed", total - failures, total))
if failures > 0 then os.exit(1) end
