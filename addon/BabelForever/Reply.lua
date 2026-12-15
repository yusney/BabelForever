-- Replies (phase 4): /en paints the player's text, the program translates it,
-- and the SEND paste sends it to the channel and target chosen here.
local _, ns = ...

local Reply = {}
ns.Reply = Reply

local MAX_CHAT_BYTES = 255
local CHANNELS = { g = "GUILD", p = "PARTY", b = "RAID" }
local USAGE = "Escribe /en <texto> para responder en inglés al último susurro, "
  .. "o /en g <texto> (hermandad), /en p <texto> (grupo) y /en b <texto> (banda)."

local CONFIRM_SECONDS = 60
local awaiting = nil -- translated reply waiting for /si when confirmation is on

local function Send(reply, text)
  for _, part in ipairs(ns.Protocol.SplitMessage(text, MAX_CHAT_BYTES)) do
    SendChatMessage(part, reply.chatType, nil, reply.target)
  end
end

-- The translation for a pending reply arrived.
function Reply.Deliver(reply, text)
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
  ns.Print("No se envió tu respuesta (" .. reason .. "). Tu texto: " .. reply.text)
end

SLASH_BABELFOREVEREN1 = "/en"
SlashCmdList["BABELFOREVEREN"] = function(input)
  local text = (input or ""):match("^%s*(.-)%s*$")
  if text == "" then
    ns.Print(USAGE)
    return
  end
  local chatType, target
  if CHANNELS[text:lower()] then
    ns.Print(USAGE)
    return
  end
  local first, rest = text:match("^(%S+)%s+(.+)$")
  if first and CHANNELS[first:lower()] then
    chatType, text = CHANNELS[first:lower()], rest
  else
    target = ns.LastWhisperTarget()
    if not target then
      ns.Print("Nadie te ha susurrado todavía. " .. USAGE)
      return
    end
    chatType = "WHISPER"
  end
  local id = ns.NextId()
  ns.Pixels.Enqueue(ns.Protocol.BuildReplyPayload(id, chatType, target, text))
  ns.Receiver.Expect(id, { chatType = chatType, target = target, text = text })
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
