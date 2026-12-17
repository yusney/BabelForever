-- Core: shared helpers, whisper listener (S4) and the /babel command.
local addonName, ns = ...

local PREFIX = "|cff4fc3f7[BabelForever]|r "
ns.debug = false

function ns.Print(msg)
  DEFAULT_CHAT_FRAME:AddMessage(PREFIX .. msg)
end

function ns.Debug(msg)
  if ns.debug then ns.Print("|cff999999" .. msg .. "|r") end
end

local function IsSecret(value)
  return type(issecretvalue) == "function" and issecretvalue(value)
end

local seq = 0
local warnedSecret = false
local lastWhisperTarget = nil

-- Next frame id, shared by received messages and the player's replies.
function ns.NextId()
  seq = ns.Protocol.NextSeq(seq)
  return seq
end

-- Full name (with realm) of whoever whispered last, for /en.
function ns.LastWhisperTarget()
  return lastWhisperTarget
end

-- The "[responder]" link of a whisper makes its sender the /en target (ReplyLink.lua).
function ns.SetLastWhisperTarget(name)
  lastWhisperTarget = name
end

-- Group chat to write to: raid first, then an instance-only group (dungeon finder), then the party.
function ns.GroupChannel()
  if IsInRaid() then return "RAID" end
  local home = LE_PARTY_CATEGORY_HOME and IsInGroup(LE_PARTY_CATEGORY_HOME)
  local instance = LE_PARTY_CATEGORY_INSTANCE and IsInGroup(LE_PARTY_CATEGORY_INSTANCE)
  if instance and not home then return "INSTANCE_CHAT" end
  if IsInGroup() then return "PARTY" end
  return nil
end

-- Saved settings (SavedVariables BabelForeverDB).
function ns.Settings()
  BabelForeverDB = BabelForeverDB or {}
  local channels = BabelForeverDB.channels or {}
  BabelForeverDB.channels = channels
  for _, key in ipairs({ "WHISPER", "PARTY", "RAID" }) do
    if channels[key] == nil then channels[key] = true end
  end
  if channels.GUILD == nil then channels.GUILD = false end -- off until the player turns it on
  BabelForeverDB.hidden = BabelForeverDB.hidden or {}         -- built-in phrases hidden from the panel
  -- The player's own phrases: { text = Spanish, en = saved English translation (nil until it arrives) }.
  local mine = BabelForeverDB.myPhrases or {}
  BabelForeverDB.myPhrases = mine
  for index, entry in ipairs(mine) do
    if type(entry) == "string" then mine[index] = { text = entry } end
  end
  return BabelForeverDB
end

-- Chat events translated, with the bar channel that turns each one on or off (S7, S8).
local EVENTS = {
  CHAT_MSG_WHISPER = { chatType = "WHISPER", channel = "WHISPER" },
  CHAT_MSG_PARTY = { chatType = "PARTY", channel = "PARTY" },
  CHAT_MSG_PARTY_LEADER = { chatType = "PARTY_LEADER", channel = "PARTY" },
  CHAT_MSG_RAID = { chatType = "RAID", channel = "RAID" },
  CHAT_MSG_RAID_LEADER = { chatType = "RAID_LEADER", channel = "RAID" },
  CHAT_MSG_INSTANCE_CHAT = { chatType = "INSTANCE_CHAT", channel = "PARTY" }, -- dungeon finder groups
  CHAT_MSG_INSTANCE_CHAT_LEADER = { chatType = "INSTANCE_CHAT_LEADER", channel = "PARTY" },
  CHAT_MSG_GUILD = { chatType = "GUILD", channel = "GUILD" },
  CHAT_MSG_OFFICER = { chatType = "OFFICER", channel = "GUILD" },
}

-- Short sender name when this chat message is one to translate, else nil; no side effects.
local function Wanted(info, text, sender)
  if IsSecret(text) or IsSecret(sender) then return nil end
  if type(text) ~= "string" or not text:find("%S") or type(sender) ~= "string" or sender == "" then return nil end
  local short = Ambiguate and Ambiguate(sender, "short") or sender:match("^[^-]+")
  -- Own group/raid messages (e.g. an /en reply) come back as events. A whisper to yourself is kept for testing.
  if info.channel ~= "WHISPER" and short == UnitName("player") then return nil end
  if not ns.Settings().channels[info.channel] then return nil end
  if not ns.Language.FrameCode() and ns.Protocol.LooksSpanish(text) then return nil end
  return short
end

-- Chat type of a chat event's message when it is one BabelForever translates, else nil.
function ns.TranslatedChat(event, text, sender)
  local info = EVENTS[event]
  return info and Wanted(info, text, sender) and info.chatType or nil
end

local function OnChat(info, text, sender)
  if IsSecret(text) or IsSecret(sender) then
    if not warnedSecret then
      warnedSecret = true
      ns.Print("El juego oculta ahora el chat a los addons (jefe o campo de batalla). Esos mensajes no se traducen.")
    end
    return
  end
  if info.chatType == "WHISPER" and type(sender) == "string" and sender ~= "" then lastWhisperTarget = sender end
  local short = Wanted(info, text, sender)
  if not short then
    ns.Debug("No se traduce (canal apagado, mensaje propio o ya en español).")
    return
  end
  local lang = ns.Language.FrameCode()
  local id = ns.NextId()
  ns.Pixels.Enqueue(ns.Protocol.BuildMsgPayload(id, info.chatType, short, text, lang))
  -- The program shows it as a subtitle: the receiver does not take the keyboard for it.
end

local events = CreateFrame("Frame")
for event in pairs(EVENTS) do events:RegisterEvent(event) end
events:SetScript("OnEvent", function(_, event, text, sender)
  local info = EVENTS[event]
  if info then OnChat(info, text, sender) end
end)

SLASH_BABELFOREVER1 = "/babel"
SlashCmdList["BABELFOREVER"] = function(input)
  local command = (input or ""):match("^%s*(%S*)")
  if command == "recv" then
    ns.Receiver.OpenManual(10)
  elseif command == "confirmar" then
    local settings = ns.Settings()
    settings.confirm = not settings.confirm
    if not settings.confirm then ns.Reply.ClearAwaiting() end
    ns.Print(settings.confirm and "Confirmación activada: verás cada respuesta traducida y la envías con /si."
      or "Confirmación desactivada: las respuestas se envían en cuanto se traducen.")
  elseif command == "debug" then
    ns.debug = not ns.debug
    ns.Print("Modo de depuración " .. (ns.debug and "activado." or "desactivado."))
  else
    ns.Print("Comandos: /en <texto> (responde en inglés; también /pt, /fr, /de, /ru, /it, /es), /babel confirmar (confirmar antes de enviar), "
      .. "/babel recv (abre el receptor 10 s), /babel debug (activa o desactiva la depuración). "
      .. "El idioma y las frases se configuran en Opciones > AddOns > BabelForever (o con el engranaje de la barra).")
  end
end
