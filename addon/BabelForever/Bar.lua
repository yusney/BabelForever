-- Bar above the chat window: one button per channel to turn its translation on or off (phase 4 S8).
local _, ns = ...

local BUTTONS = {
  { channel = "WHISPER", label = "Susurros" },
  { channel = "PARTY", label = "Grupo" },
  { channel = "RAID", label = "Banda" },
  { channel = "GUILD", label = "Hermandad" },
}
local ON, OFF = "|cff40ff40", "|cff808080"

local bar = CreateFrame("Frame", "BabelForeverBar", UIParent)
ns.Bar = bar
ns.BAR_SLOT = 74            -- width of one bar button slot
ns.BAR_NEXT_SLOT = #BUTTONS -- first free slot index (0-based), used by Phrases.lua
bar:SetSize((#BUTTONS + 1) * ns.BAR_SLOT + 20, 18) -- the Frases button and the options gear (Phrases.lua, Options.lua)
bar:SetPoint("BOTTOMLEFT", ChatFrame1 or UIParent, "TOPLEFT", 0, 28)

local function Refresh(button)
  local on = ns.Settings().channels[button.channel]
  button:SetText((on and ON or OFF) .. button.label .. "|r")
end

for index, spec in ipairs(BUTTONS) do
  local button = CreateFrame("Button", nil, bar)
  button.channel, button.label = spec.channel, spec.label
  button:SetSize(72, 18)
  button:SetPoint("LEFT", bar, "LEFT", (index - 1) * 74, 0)
  button:SetNormalFontObject("GameFontNormalSmall")
  local background = button:CreateTexture(nil, "BACKGROUND")
  background:SetAllPoints()
  background:SetColorTexture(0, 0, 0, 0.5)
  button:SetScript("OnClick", function(self)
    local channels = ns.Settings().channels
    channels[self.channel] = not channels[self.channel]
    Refresh(self)
    ns.Print("Traducción de " .. self.label:lower() .. (channels[self.channel] and " activada." or " desactivada."))
  end)
  button:SetScript("OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_TOP")
    GameTooltip:SetText("BabelForever: clic para activar o desactivar la traducción de " .. self.label:lower() .. ".")
    GameTooltip:Show()
  end)
  button:SetScript("OnLeave", function() GameTooltip:Hide() end)
  Refresh(button)
end

-- SavedVariables load after the files run: show the saved state.
bar:RegisterEvent("PLAYER_LOGIN")
bar:SetScript("OnEvent", function()
  for _, child in ipairs({ bar:GetChildren() }) do
    if child.channel then Refresh(child) end
  end
end)
