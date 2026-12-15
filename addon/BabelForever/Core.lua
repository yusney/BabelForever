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

-- Saved settings (SavedVariables BabelForeverDB).
function ns.Settings()
  BabelForeverDB = BabelForeverDB or {}
  return BabelForeverDB
end

local function OnWhisper(text, sender)
  if IsSecret(text) or IsSecret(sender) then
    if not warnedSecret then
      warnedSecret = true
      ns.Print("El juego oculta ahora el chat a los addons (jefe o campo de batalla). Esos mensajes no se traducen.")
    end
    return
  end
  if type(text) ~= "string" or not text:find("%S") or type(sender) ~= "string" or sender == "" then return end
  lastWhisperTarget = sender
  if Ambiguate then sender = Ambiguate(sender, "short") end
  local id = ns.NextId()
  ns.Pixels.Enqueue(ns.Protocol.BuildMsgPayload(id, "WHISPER", sender, text))
  ns.Receiver.Expect(id)
end

local events = CreateFrame("Frame")
events:RegisterEvent("CHAT_MSG_WHISPER")
events:SetScript("OnEvent", function(_, event, text, sender)
  if event == "CHAT_MSG_WHISPER" then OnWhisper(text, sender) end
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
    ns.Print("Comandos: /en <texto> (responde en inglés), /babel confirmar (confirmar antes de enviar), "
      .. "/babel recv (abre el receptor 10 s), /babel debug (activa o desactiva la depuración).")
  end
end
