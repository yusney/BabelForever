-- Replies (phase 4): /en paints the player's text, the program translates it,
-- and the SEND paste sends it to the channel and target chosen here.
local _, ns = ...

local Reply = {}
ns.Reply = Reply

local MAX_CHAT_BYTES = 255
local CHANNELS = { g = "GUILD", p = "PARTY", b = "RAID" }
-- Reply commands: /en keeps the original frame (lang nil); the others add their code to it.
local LANGUAGES = {
  { command = "en", name = "inglés" },
  { command = "pt", name = "portugués", lang = "pt" },
  { command = "fr", name = "francés", lang = "fr" },
  { command = "de", name = "alemán", lang = "de" },
  { command = "ru", name = "ruso", lang = "ru" },
  { command = "it", name = "italiano", lang = "it" },
  { command = "es", name = "español", lang = "es" },
}

local function Usage(language)
  local c = "/" .. language.command
  return "Escribe " .. c .. " <texto> para responder en " .. language.name .. " al último susurro, o "
    .. c .. " g <texto> (hermandad), " .. c .. " p <texto> (grupo) y " .. c .. " b <texto> (banda)."
end

local CONFIRM_SECONDS = 60
local awaiting = nil -- translated reply waiting for /si when confirmation is on

local function Send(reply, text)
  for _, part in ipairs(ns.Protocol.SplitMessage(text, MAX_CHAT_BYTES)) do
    SendChatMessage(part, reply.chatType, nil, reply.target)
  end
end

-- The translation for a pending reply arrived.
function Reply.Deliver(reply, text)
  if reply.phrase then
    reply.phrase.en = text
    ns.Print("Frase lista: " .. reply.phrase.text .. " → " .. text)
    if ns.Options then ns.Options.Refresh() end
    return
  end
  if ns.Settings().confirm then
    if awaiting then Reply.Failed(awaiting.reply, "llegó otra respuesta antes de tu /si") end
    awaiting = { reply = reply, text = text, expiry = GetTime() + CONFIRM_SECONDS }
    ns.Print("Traducción: " .. text .. " |cffffd100(escribe /si para enviarlo)|r")
  else
    Send(reply, text)
  end
end

-- Confirmation turned off: a reply still waiting for /si is dropped, never sent later.
function Reply.ClearAwaiting()
  awaiting = nil
end

function Reply.Failed(reply, reason)
  if reply.phrase then
    ns.Print("No se pudo traducir tu frase «" .. reply.text .. "» (" .. reason
      .. "). Con el programa abierto, haz clic en ella para intentarlo otra vez.")
    return
  end
  ns.Print("No se envió tu respuesta (" .. reason .. "). Tu texto: " .. reply.text)
end

-- Sends text through the program: it comes back translated (into lang, or English when nil)
-- and goes to chatType/target. Used by /en, /pt...
function Reply.Start(chatType, target, text, lang)
  local id = ns.NextId()
  ns.Pixels.Enqueue(ns.Protocol.BuildReplyPayload(id, chatType, target, text, lang))
  ns.Receiver.Expect(id, { chatType = chatType, target = target, text = text })
end

-- Asks the program once for the English of one of the player's own phrases; the answer is saved
-- in entry.en and nothing is sent. Later clicks send the saved text with no API call.
function Reply.TranslatePhrase(entry)
  local id = ns.NextId()
  ns.Pixels.Enqueue(ns.Protocol.BuildReplyPayload(id, "PHRASE", nil, entry.text))
  ns.Receiver.Expect(id, { chatType = "PHRASE", text = entry.text, phrase = entry })
end

local function StartReply(language, input)
  local usage = Usage(language)
  local text = (input or ""):match("^%s*(.-)%s*$")
  if text == "" then
    ns.Print(usage)
    return
  end
  local chatType, target
  if CHANNELS[text:lower()] then
    ns.Print(usage)
    return
  end
  local first, rest = text:match("^(%S+)%s+(.+)$")
  if first and CHANNELS[first:lower()] then
    chatType, text = CHANNELS[first:lower()], rest
    -- In a dungeon finder group the party chat is the instance chat.
    if chatType == "PARTY" and ns.GroupChannel() == "INSTANCE_CHAT" then chatType = "INSTANCE_CHAT" end
  else
    target = ns.LastWhisperTarget()
    if not target then
      ns.Print("Nadie te ha susurrado todavía. " .. usage)
      return
    end
    chatType = "WHISPER"
  end
  Reply.Start(chatType, target, text, language.lang)
end

for _, language in ipairs(LANGUAGES) do
  local key = "BABELFOREVER" .. language.command:upper()
  _G["SLASH_" .. key .. "1"] = "/" .. language.command
  SlashCmdList[key] = function(input) StartReply(language, input) end
end

SLASH_BABELFOREVERSI1 = "/si"
SlashCmdList["BABELFOREVERSI"] = function()
  if awaiting and GetTime() > awaiting.expiry then
    Reply.Failed(awaiting.reply, "pasó más de un minuto sin /si")
    awaiting = nil
  end
  if not awaiting then
    ns.Print("No hay ninguna respuesta esperando confirmación.")
    return
  end
  local pendingReply = awaiting
  awaiting = nil
  Send(pendingReply.reply, pendingReply.text)
end
