-- Receiver: invisible EditBox where the program pastes translations (phase 3 S2, S3).
-- It takes keyboard focus only while translations are pending and the player is idle:
-- not typing in another box, not in combat, not moving. Any key the player presses releases it.
-- Fast reply (respuesta-rapida): for FAST_SECONDS right after an /en the player was typing anyway, so it
-- takes the keyboard even in combat or moving; without the paste by then it waits for calm as before.
local _, ns = ...

local Receiver = {}
ns.Receiver = Receiver

local WAIT_TIMEOUT = 3      -- seconds focused without a paste before giving up
local PENDING_TTL = 15      -- seconds a message waits for its translation
local RETRY_DELAY = 2       -- seconds after the player interrupts
local PAUSE_AFTER = 2       -- consecutive empty timeouts before pausing (program not running?)
local PAUSE_SECONDS = 60
local PREFIX = "BF1|"
local FAST_SECONDS = 2      -- after an /en reply: focus even in combat, for this long at most
-- Keys that never release the focus: the program's Ctrl+V, and Enter/Escape (their own scripts handle them).
local KEPT_KEYS = { LCTRL = true, RCTRL = true, CTRL = true, ENTER = true, ESCAPE = true }

local pending = {}          -- id -> { expiry, reply = nil | { chatType, target, text } }
local focused = false
local received = 0
local lastActivity = 0
local retryAt = 0
local pausedUntil = 0
local emptyTimeouts = 0
local manualUntil = 0
local fastUntil = 0
local fastFocus = false     -- focused by the fast reply rule (in combat or moving)

local box = CreateFrame("EditBox", "BabelForeverReceiver", UIParent)
box:SetSize(200, 20)
box:SetPoint("BOTTOMLEFT", UIParent, "BOTTOMLEFT", 0, 0)
box:SetAlpha(0)
box:SetAutoFocus(false)
box:SetFontObject(ChatFontNormal)
box:SetMaxLetters(4000)
box:Hide()

local function HasPending()
  return next(pending) ~= nil
end

local function Release()
  if not focused then return end
  focused = false
  box:SetText("")
  box:ClearFocus()
  box:Hide()
  ns.Pixels.SetIdlePayload(nil)
end

local function Focus(now, fast)
  focused = true
  fastFocus = fast or false
  received = 0
  lastActivity = now
  box:Show()
  box:SetText("")
  box:SetFocus()
  ns.Pixels.SetIdlePayload(ns.Protocol.BuildReadyPayload(received))
end

local function Calm()
  return not InCombatLockdown() and not IsPlayerMoving()
end

local function PlayerIsIdle()
  return GetCurrentKeyBoardFocus() == nil and Calm()
end

local function OpenChat()
  local open = (ChatFrameUtil and ChatFrameUtil.OpenChat) or ChatFrame_OpenChat
  if open then open("") end
end

local function Interrupt(openChat)
  Release()
  fastUntil = 0
  retryAt = GetTime() + RETRY_DELAY
  if openChat then OpenChat() end
end

local function ShowLine(msg)
  local line = ns.Protocol.FormatLine(msg)
  local info = ChatTypeInfo and ChatTypeInfo[msg.chatType]
  if info then
    DEFAULT_CHAT_FRAME:AddMessage(line, info.r, info.g, info.b)
  else
    DEFAULT_CHAT_FRAME:AddMessage(line)
  end
end

local function Handle(msg)
  local now = GetTime()
  local entry = pending[msg.id]
  if entry and now > entry.expiry then entry = nil end -- expired, the next tick reports it
  local reply = entry and entry.reply
  if msg.kind == "MSG" and ((entry and not reply) or now < manualUntil) then
    pending[msg.id] = nil
    ShowLine(msg)
  elseif msg.kind == "SEND" and reply then
    pending[msg.id] = nil
    ns.Reply.Deliver(reply, msg.text)
  elseif msg.kind == "DONE" and entry then
    pending[msg.id] = nil
    if reply then
      ns.Reply.Failed(reply, "no se pudo traducir")
    else
      ns.Debug("Mensaje " .. msg.id .. " sin línea que mostrar.")
    end
  else
    ns.Debug("Pegado repetido o desconocido, ignorado.")
  end
  received = received + 1
  lastActivity = now
  emptyTimeouts = 0
  box:SetText("")
  ns.Pixels.SetIdlePayload(ns.Protocol.BuildReadyPayload(received))
end

-- The program only pastes (it never presses Enter), so a paste arrives whole in one change.
-- Anything else typed here is the player: release the keyboard at once.
box:SetScript("OnTextChanged", function(self, userInput)
  if not userInput or not focused then return end
  local text = self:GetText() or ""
  if text == "" then return end
  local msg = text:sub(1, #PREFIX) == PREFIX and ns.Protocol.ParsePaste(text)
  if msg then
    Handle(msg)
  else
    ns.Debug("Has tecleado: suelto el teclado.")
    Interrupt(false)
  end
end)

box:SetScript("OnEscapePressed", function() Interrupt(false) end)

-- Keys that type nothing (F1, arrows, Shift...) also mean the player wants the keyboard back.
box:SetScript("OnKeyDown", function(_, key)
  if not focused or GetTime() < manualUntil or KEPT_KEYS[key] then return end
  if key == "V" and IsControlKeyDown() then return end -- the program's paste
  ns.Debug("Has pulsado una tecla: suelto el teclado.")
  Interrupt(false)
end)

box:SetScript("OnEnterPressed", function(self)
  local msg = ns.Protocol.ParsePaste(self:GetText())
  if msg then
    Handle(msg) -- manual test path (/babel recv, Ctrl+V, Enter)
  else
    Interrupt(true) -- the player pressed Enter to chat
  end
end)

local function Tick()
  local now = GetTime()
  for id, entry in pairs(pending) do
    if now > entry.expiry then
      pending[id] = nil
      if entry.reply then ns.Reply.Failed(entry.reply, "la traducción tardó demasiado") end
    end
  end
  if focused then
    if now < manualUntil then return end
    if fastFocus and now >= fastUntil then
      fastFocus = false
      if not Calm() then -- the fast window is over: back to waiting for calm
        Release()
        return
      end
    end
    if not HasPending() then
      Release()
    elseif now - lastActivity > WAIT_TIMEOUT then
      Release()
      if received == 0 then
        emptyTimeouts = emptyTimeouts + 1
        if emptyTimeouts >= PAUSE_AFTER then
          emptyTimeouts = 0
          pausedUntil = now + PAUSE_SECONDS
          ns.Debug("El programa no responde: pauso el receptor " .. PAUSE_SECONDS .. " s.")
        end
      end
      retryAt = now + RETRY_DELAY
    end
  elseif HasPending() and now >= retryAt and now >= pausedUntil then
    if PlayerIsIdle() then
      Focus(now, false)
    elseif now < fastUntil and GetCurrentKeyBoardFocus() == nil then
      Focus(now, true)
    end
  end
end

C_Timer.NewTicker(0.1, Tick)

local combat = CreateFrame("Frame")
combat:RegisterEvent("PLAYER_REGEN_DISABLED")
combat:SetScript("OnEvent", function() Release() end)

-- Called for each frame painted to the program; reply is set for the player's own /en text.
-- An /en reply (not an own phrase being translated) opens the fast window.
function Receiver.Expect(id, reply)
  pending[id] = { expiry = GetTime() + PENDING_TTL, reply = reply }
  if reply and reply.chatType ~= "PHRASE" then fastUntil = GetTime() + FAST_SECONDS end
end

-- /babel recv: manual focus for tests, accepts any MSG paste.
function Receiver.OpenManual(seconds)
  local now = GetTime()
  manualUntil = now + seconds
  if not focused then Focus(now, false) end
  C_Timer.After(seconds, function()
    if GetTime() >= manualUntil then Release() end
  end)
end
