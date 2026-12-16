-- BabelForever page in the game's Options > AddOns: the language other players' messages are
-- shown in, which built-in phrases the Frases panel shows, and the player's own phrases.
-- The settings canvas does not scroll, so everything is laid out to fit one page.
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
local MAX_OWN = 10
local MAX_OWN_LETTERS = 200
local LEFT, ROW, COLUMN = 16, 22, 300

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

local Options = {}
ns.Options = Options

local panel = CreateFrame("Frame", "BabelForeverOptions")
panel:Hide()

local function Text(template, x, y, text)
  local label = panel:CreateFontString(nil, "OVERLAY", template)
  label:SetPoint("TOPLEFT", panel, "TOPLEFT", x, y)
  label:SetText(text)
  return label
end

-- A checkbox with its label; the label is a separate font string so it works with any template version.
local function Check(x, y, text, onClick)
  local check = CreateFrame("CheckButton", nil, panel, "UICheckButtonTemplate")
  check:SetSize(22, 22)
  check:SetPoint("TOPLEFT", panel, "TOPLEFT", x, y)
  check:SetScript("OnClick", onClick)
  local label = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  label:SetPoint("LEFT", check, "RIGHT", 2, 0)
  label:SetText(text)
  check.label = label
  return check
end

local function Changed()
  if ns.Phrases then ns.Phrases.Rebuild() end
end

Text("GameFontNormalLarge", LEFT, -16, "BabelForever")

-- Language section
Text("GameFontNormal", LEFT, -46, "Mostrar los mensajes de los demás en:")
local languageChecks = {}
local function RefreshLanguages()
  local current = Language.Current()
  for _, check in ipairs(languageChecks) do check:SetChecked(check.langCode == current) end
end
for index, spec in ipairs(LANGUAGES) do
  local column, line = (index - 1) % 4, math.floor((index - 1) / 4)
  local check = Check(LEFT + column * 130, -66 - line * ROW, spec.name, function(self)
    ns.Settings().lang = self.langCode
    RefreshLanguages()
    ns.Print("Los mensajes se mostrarán en " .. self.langName:lower() .. ".")
  end)
  check.langCode, check.langName = spec.code, spec.name
  languageChecks[#languageChecks + 1] = check
end

-- Abbreviations explained on mouse-over (Abbreviations.lua)
local abbreviations = Check(LEFT, -116, "Explicar abreviaturas del chat al pasar el mouse (brb, oom, wts, sfk…)",
  function(self)
    ns.Settings().abbreviations = self:GetChecked() and true or false
  end)
abbreviations.abbreviationsCheck = true

-- Built-in phrases section
Text("GameFontNormal", LEFT, -148, "Frases del panel Frases (marca las que quieres ver):")
local phraseChecks = {}
local builtIn = {}
for _, group in ipairs(ns.PHRASE_GROUPS) do
  for _, phrase in ipairs(group.phrases) do builtIn[#builtIn + 1] = phrase end
end
local half = math.ceil(#builtIn / 2)
for index, phrase in ipairs(builtIn) do
  local column = index <= half and 0 or 1
  local line = column == 0 and index - 1 or index - 1 - half
  local check = Check(LEFT + column * COLUMN, -168 - line * ROW, phrase[1], function(self)
    ns.Settings().hidden[self.phraseKey] = not self:GetChecked() or nil
    Changed()
  end)
  check.phraseKey = phrase[2]
  phraseChecks[#phraseChecks + 1] = check
end

-- Own phrases section
local ownTop = -168 - half * ROW - 12
Text("GameFontNormal", LEFT, ownTop,
  "Mis frases: escríbelas en español; se traducen al inglés una vez (con el programa abierto) y quedan guardadas.")
local input = CreateFrame("EditBox", nil, panel, "InputBoxTemplate")
input.inputBox = true
input:SetSize(420, 20)
input:SetPoint("TOPLEFT", panel, "TOPLEFT", LEFT + 6, ownTop - 20)
input:SetAutoFocus(false)
input:SetMaxLetters(MAX_OWN_LETTERS)

local add = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
add.addButton = true
add:SetSize(90, 22)
add:SetPoint("LEFT", input, "RIGHT", 8, 0)
add:SetText("Agregar")

local ownRows = {}
local function RefreshOwn()
  local mine = ns.Settings().myPhrases
  for index = 1, MAX_OWN do
    local row = ownRows[index]
    local entry = mine[index]
    if entry then
      row.label:SetText(entry.text .. "  |cff999999→ " .. (entry.en or "traduciendo…") .. "|r")
      row.label:Show()
      row:Show()
    else
      row.label:Hide()
      row:Hide()
    end
  end
end

for index = 1, MAX_OWN do
  local column = (index - 1) % 2
  local line = math.floor((index - 1) / 2)
  local delete = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  delete.deleteIndex = index
  delete:SetSize(60, 20)
  delete:SetPoint("TOPLEFT", panel, "TOPLEFT", LEFT + column * COLUMN, ownTop - 46 - line * ROW)
  delete:SetText("Borrar")
  local label = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  label:SetPoint("LEFT", delete, "RIGHT", 6, 0)
  label:SetWidth(COLUMN - 70)
  label:SetJustifyH("LEFT")
  delete.label = label
  delete:SetScript("OnClick", function(self)
    table.remove(ns.Settings().myPhrases, self.deleteIndex)
    RefreshOwn()
    Changed()
  end)
  ownRows[index] = delete
end

local function AddOwn()
  local text = (input:GetText() or ""):match("^%s*(.-)%s*$")
  if text == "" then return end
  local mine = ns.Settings().myPhrases
  if #mine >= MAX_OWN then
    ns.Print("Ya tienes " .. MAX_OWN .. " frases propias. Borra una para agregar otra.")
    return
  end
  for _, existing in ipairs(mine) do
    if existing.text == text then
      input:SetText("")
      return
    end
  end
  local entry = { text = text }
  mine[#mine + 1] = entry
  ns.Reply.TranslatePhrase(entry)
  input:SetText("")
  input:ClearFocus()
  RefreshOwn()
  Changed()
end
add:SetScript("OnClick", AddOwn)
input:SetScript("OnEnterPressed", AddOwn)
input:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)

local function Refresh()
  RefreshLanguages()
  abbreviations:SetChecked(ns.Settings().abbreviations ~= false)
  local hidden = ns.Settings().hidden
  for _, check in ipairs(phraseChecks) do check:SetChecked(not hidden[check.phraseKey]) end
  RefreshOwn()
end
panel:SetScript("OnShow", Refresh)
Options.Refresh = function()
  if panel:IsShown() then Refresh() end
end

local category
if Settings and Settings.RegisterCanvasLayoutCategory and Settings.RegisterAddOnCategory then
  category = Settings.RegisterCanvasLayoutCategory(panel, "BabelForever")
  Settings.RegisterAddOnCategory(category)
end

-- Opens the game's options on this page.
function Options.Open()
  if not (category and Settings.OpenToCategory) then
    ns.Print("Este cliente no tiene página de opciones para addons.")
    return
  end
  local id = category.GetID and category:GetID()
  if not (id and pcall(Settings.OpenToCategory, id)) then pcall(Settings.OpenToCategory, category) end
end

-- Gear icon on the bar, after Frases.
local button = CreateFrame("Button", nil, ns.Bar)
button.optionsButton = true
button:SetSize(18, 18)
button:SetPoint("LEFT", ns.Bar, "LEFT", (ns.BAR_NEXT_SLOT + 1) * ns.BAR_SLOT, 0)
local background = button:CreateTexture(nil, "BACKGROUND")
background:SetAllPoints()
background:SetColorTexture(0, 0, 0, 0.5)
local gear = button:CreateTexture(nil, "ARTWORK")
gear:SetPoint("CENTER")
gear:SetSize(16, 16)
gear:SetTexture("Interface\\Buttons\\UI-OptionsButton")
local highlight = button:CreateTexture(nil, "HIGHLIGHT")
highlight:SetAllPoints()
highlight:SetColorTexture(1, 1, 1, 0.15)
button:SetScript("OnClick", Options.Open)
button:SetScript("OnEnter", function(self)
  GameTooltip:SetOwner(self, "ANCHOR_TOP")
  GameTooltip:SetText("BabelForever: idioma de los mensajes y tus frases.")
  GameTooltip:Show()
end)
button:SetScript("OnLeave", function() GameTooltip:Hide() end)
