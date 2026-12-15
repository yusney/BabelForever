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

local function OnWhisper(text, sender)
  if IsSecret(text) or IsSecret(sender) then
    if not warnedSecret then
      warnedSecret = true
      ns.Print("El juego oculta ahora el chat a los addons (jefe o campo de batalla). Esos mensajes no se traducen.")
    end
    return
  end
  if type(text) ~= "string" or not text:find("%S") or type(sender) ~= "string" or sender == "" then return end
  if Ambiguate then sender = Ambiguate(sender, "short") end
  seq = ns.Protocol.NextSeq(seq)
  ns.Pixels.Enqueue(ns.Protocol.BuildMsgPayload(seq, "WHISPER", sender, text))
  ns.Receiver.Expect(seq)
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
  elseif command == "debug" then
    ns.debug = not ns.debug
    ns.Print("Modo de depuración " .. (ns.debug and "activado." or "desactivado."))
  else
    ns.Print("Comandos: /babel recv (abre el receptor 10 s), /babel debug (activa o desactiva la depuración).")
  end
end
