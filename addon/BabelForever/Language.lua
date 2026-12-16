-- Language window: choose the language other players' messages are shown in.
-- Spanish keeps the plain MSG frame; any other choice goes as "BF1|MSG-<code>|..." for the program.
local _, ns = ...

local LANGUAGES = {
  { code = "es", name = "Español" },
  { code = "en", name = "Inglés" },
  { code = "pt", name = "Portugués" },
  { code = "fr", name = "Francés" },
  { code = "de", name = "Alemán" },
  { code = "ru", name = "Ruso" },
  { code = "it", name = "Italiano" },
}
local ON, OFF = "|cff40ff40", "|cff808080"
local ROW_HEIGHT, WIDTH = 20, 180

local Language = {}
ns.Language = Language

-- Code of the chosen language; "es" when nothing was chosen yet.
function Language.Current()
  return ns.Settings().lang or "es"
end

-- Code to put in the MSG frame: nil for Spanish (plain MSG).
function Language.FrameCode()
  local code = Language.Current()
  if code == "es" then return nil end
  return code
end

local window = CreateFrame("Frame", "BabelForeverLanguage", UIParent, "BackdropTemplate")
window.languageWindow = true
window:SetSize(WIDTH, 44 + #LANGUAGES * ROW_HEIGHT)
window:SetPoint("CENTER")
window:SetFrameStrata("DIALOG")
window:EnableMouse(true)
window:SetMovable(true)
window:RegisterForDrag("LeftButton")
window:SetScript("OnDragStart", window.StartMoving)
window:SetScript("OnDragStop", window.StopMovingOrSizing)
if window.SetBackdrop then
  window:SetBackdrop({
    bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
    edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
    edgeSize = 12, insets = { left = 3, right = 3, top = 3, bottom = 3 },
  })
  window:SetBackdropColor(0, 0, 0, 0.9)
end
window:Hide()
table.insert(UISpecialFrames, "BabelForeverLanguage") -- Escape closes it

local title = window:CreateFontString(nil, "OVERLAY", "GameFontNormal")
title:SetPoint("TOP", window, "TOP", 0, -10)
title:SetText("Mostrar los mensajes en:")

local options = {}

local function Refresh()
  local current = Language.Current()
  for _, option in ipairs(options) do
    option:SetText((option.code == current and ON or OFF) .. option.name .. "|r")
  end
end

for index, spec in ipairs(LANGUAGES) do
  local option = CreateFrame("Button", nil, window)
  option.code, option.name = spec.code, spec.name
  option:SetSize(WIDTH - 20, ROW_HEIGHT)
  option:SetPoint("TOPLEFT", window, "TOPLEFT", 14, -10 - index * ROW_HEIGHT)
  option:SetNormalFontObject("GameFontHighlightSmall")
  option:SetScript("OnClick", function(self)
    ns.Settings().lang = self.code
    Refresh()
    ns.Print("Los mensajes se mostrarán en " .. self.name:lower() .. ".")
  end)
  options[#options + 1] = option
end

local close = CreateFrame("Button", nil, window)
close:SetSize(60, 18)
close:SetPoint("BOTTOM", window, "BOTTOM", 0, 8)
close:SetNormalFontObject("GameFontNormalSmall")
close:SetText("Cerrar")
close:SetScript("OnClick", function() window:Hide() end)

function Language.Toggle()
  if window:IsShown() then
    window:Hide()
  else
    Refresh()
    window:Show()
  end
end

-- Bar button after Frases.
local button = CreateFrame("Button", nil, ns.Bar)
button:SetSize(ns.BAR_SLOT - 2, 18)
button:SetPoint("LEFT", ns.Bar, "LEFT", (ns.BAR_NEXT_SLOT + 1) * ns.BAR_SLOT, 0)
button:SetNormalFontObject("GameFontNormalSmall")
button:SetText("|cffffd100Idioma|r")
local background = button:CreateTexture(nil, "BACKGROUND")
background:SetAllPoints()
background:SetColorTexture(0, 0, 0, 0.5)
button:SetScript("OnClick", Language.Toggle)
button:SetScript("OnEnter", function(self)
  GameTooltip:SetOwner(self, "ANCHOR_TOP")
  GameTooltip:SetText("BabelForever: elige en qué idioma ves los mensajes de los demás.")
  GameTooltip:Show()
end)
button:SetScript("OnLeave", function() GameTooltip:Hide() end)
