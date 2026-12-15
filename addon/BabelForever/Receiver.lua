-- Receiver: invisible EditBox where the program pastes translated messages (S3, S5).
local _, ns = ...

local Receiver = {}
ns.Receiver = Receiver

local box = CreateFrame("EditBox", "BabelForeverReceiver", UIParent)
box:SetSize(200, 20)
box:SetPoint("BOTTOMLEFT", UIParent, "BOTTOMLEFT", 0, 0)
box:SetAlpha(0)
box:SetAutoFocus(false)
box:SetFontObject(ChatFontNormal)
box:SetMaxLetters(4000)
box:Hide()

local openToken = 0

local function Close()
  box:SetText("")
  box:ClearFocus()
  box:Hide()
end

local function Show(msg)
  local line = ns.Protocol.FormatLine(msg)
  local info = ChatTypeInfo and ChatTypeInfo[msg.chatType]
  if info then
    DEFAULT_CHAT_FRAME:AddMessage(line, info.r, info.g, info.b)
  else
    DEFAULT_CHAT_FRAME:AddMessage(line)
  end
end

box:SetScript("OnEscapePressed", Close)
box:SetScript("OnEnterPressed", function(self)
  local raw = self:GetText()
  Close()
  local msg = ns.Protocol.ParsePaste(raw)
  if msg then
    Show(msg)
  else
    ns.Debug("Texto pegado no reconocido, ignorado.")
  end
end)

function Receiver.Open(seconds)
  box:Show()
  box:SetText("")
  box:SetFocus()
  openToken = openToken + 1
  local token = openToken
  ns.Debug("Receptor abierto " .. seconds .. " s.")
  C_Timer.After(seconds, function()
    if token == openToken and box:IsShown() then Close() end
  end)
end
