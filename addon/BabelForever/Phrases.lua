-- Quick phrases (phase 4 S10): a bar button opens a panel of common group phrases shown in Spanish;
-- a click sends the English text at once. No pixels, program or API involved.
local _, ns = ...

local GROUPS = {
  { title = "Estado", phrases = {
    { "Listo", "ready" },
    { "Espera, tengo que beber", "wait, need to drink" },
    { "Sin maná", "oom" },
    { "Un momento, ya vuelvo", "brb" },
    { "Ya estoy", "back" },
    { "Voy en camino", "omw" },
  } },
  { title = "Combate", phrases = {
    { "Vienen enemigos", "inc" },
    { "Cuidado, patrulla", "careful, patrol" },
    { "Más despacio, por favor", "slow down please" },
    { "Yo controlo a uno", "I'll cc one" },
    { "Necesito resurrección", "need rez" },
  } },
  { title = "Social", phrases = {
    { "Hola a todos", "hi all" },
    { "Gracias", "ty" },
    { "Gracias por el grupo", "thanks for the group" },
    { "Buen trabajo", "gj" },
    { "Perdón, fue culpa mía", "sorry, my bad" },
    { "Me tengo que ir", "sorry, have to go" },
  } },
  { title = "Botín", phrases = {
    { "¿Alguien lo necesita?", "does anyone need it?" },
    { "¿Os importa si lo pido?", "mind if I need?" },
  } },
}
local COLUMNS = { { 1, 2 }, { 3, 4 } } -- groups shown in each column
local ROW_HEIGHT, COLUMN_WIDTH, PADDING = 16, 180, 8

-- Raid first, then an instance-only group (dungeon finder), then the party.
local function GroupChannel()
  if IsInRaid() then return "RAID" end
  local home = LE_PARTY_CATEGORY_HOME and IsInGroup(LE_PARTY_CATEGORY_HOME)
  local instance = LE_PARTY_CATEGORY_INSTANCE and IsInGroup(LE_PARTY_CATEGORY_INSTANCE)
  if instance and not home then return "INSTANCE_CHAT" end
  if IsInGroup() then return "PARTY" end
  return nil
end

local panel = CreateFrame("Frame", "BabelForeverPhrases", UIParent)
panel:SetFrameStrata("DIALOG")
panel:Hide()
local background = panel:CreateTexture(nil, "BACKGROUND")
background:SetAllPoints()
background:SetColorTexture(0, 0, 0, 0.85)
table.insert(UISpecialFrames, "BabelForeverPhrases") -- Esc closes it

local function Send(row)
  panel:Hide()
  local channel = GroupChannel()
  if not channel then
    ns.Print("Para usar las frases tienes que estar en un grupo o en una banda.")
    return
  end
  SendChatMessage(row.phrase, channel)
end

local tallest = 0
for column, groupIndexes in ipairs(COLUMNS) do
  local y = -PADDING
  for _, groupIndex in ipairs(groupIndexes) do
    local group = GROUPS[groupIndex]
    local title = CreateFrame("Frame", nil, panel)
    title:SetSize(COLUMN_WIDTH, ROW_HEIGHT)
    title:SetPoint("TOPLEFT", panel, "TOPLEFT", PADDING + (column - 1) * COLUMN_WIDTH, y)
    local label = title:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    if label then
      label:SetAllPoints()
      label:SetJustifyH("LEFT")
      label:SetText(group.title)
    end
    y = y - ROW_HEIGHT
    for _, phrase in ipairs(group.phrases) do
      local row = CreateFrame("Button", nil, panel)
      row.phrase = phrase[2]
      row:SetSize(COLUMN_WIDTH - 8, ROW_HEIGHT)
      row:SetPoint("TOPLEFT", panel, "TOPLEFT", PADDING + 8 + (column - 1) * COLUMN_WIDTH, y)
      row:SetNormalFontObject("GameFontHighlightSmall")
      row:SetText(phrase[1])
      local fontString = row:GetFontString()
      if fontString then fontString:SetJustifyH("LEFT"); fontString:SetPoint("LEFT") end
      local highlight = row:CreateTexture(nil, "HIGHLIGHT")
      highlight:SetAllPoints()
      highlight:SetColorTexture(1, 1, 1, 0.15)
      row:SetScript("OnClick", Send)
      row:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetText("Se envía: " .. self.phrase)
        GameTooltip:Show()
      end)
      row:SetScript("OnLeave", function() GameTooltip:Hide() end)
      y = y - ROW_HEIGHT
    end
    y = y - 4
  end
  tallest = math.max(tallest, -y)
end
panel:SetSize(#COLUMNS * COLUMN_WIDTH + 2 * PADDING, tallest + PADDING)

local button = CreateFrame("Button", nil, ns.Bar)
button:SetSize(ns.BAR_SLOT - 2, 18)
button:SetPoint("LEFT", ns.Bar, "LEFT", ns.BAR_NEXT_SLOT * ns.BAR_SLOT, 0)
button:SetNormalFontObject("GameFontNormalSmall")
button:SetText("|cffffd100Frases|r")
local buttonBackground = button:CreateTexture(nil, "BACKGROUND")
buttonBackground:SetAllPoints()
buttonBackground:SetColorTexture(0, 0, 0, 0.5)
panel:SetPoint("BOTTOMLEFT", button, "TOPLEFT", 0, 4)
button:SetScript("OnClick", function()
  if panel:IsShown() then panel:Hide() else panel:Show() end
end)
button:SetScript("OnEnter", function(self)
  GameTooltip:SetOwner(self, "ANCHOR_TOP")
  GameTooltip:SetText("BabelForever: frases rápidas en inglés para el grupo o la banda.")
  GameTooltip:Show()
end)
button:SetScript("OnLeave", function() GameTooltip:Hide() end)
