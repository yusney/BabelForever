-- Quick phrases (phase 4 S10): a bar button opens a panel of common phrases shown in Spanish.
-- A built-in phrase sends its English text at once (no program, no API). The player's own phrases
-- (written in Spanish on the options page) are translated once by the program and saved; a click
-- sends the saved English at once, so the send always happens inside the click.
-- Either goes to the chat the player is on; the options page hides the phrases the player does not want.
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
ns.PHRASE_GROUPS = GROUPS
local MINE = "Mis frases"
local ROW_HEIGHT, COLUMN_WIDTH, PADDING = 16, 180, 8
-- Chat types a phrase can go to; WHISPER and CHANNEL also need the chat box's target.
local CHAT_TYPES = { SAY = true, YELL = true, PARTY = true, RAID = true, GUILD = true, OFFICER = true,
  INSTANCE_CHAT = true, WHISPER = "tellTarget", CHANNEL = "channelTarget" }

-- Raid first, then an instance-only group (dungeon finder), then the party.
local function GroupChannel()
  if IsInRaid() then return "RAID" end
  local home = LE_PARTY_CATEGORY_HOME and IsInGroup(LE_PARTY_CATEGORY_HOME)
  local instance = LE_PARTY_CATEGORY_INSTANCE and IsInGroup(LE_PARTY_CATEGORY_INSTANCE)
  if instance and not home then return "INSTANCE_CHAT" end
  if IsInGroup() then return "PARTY" end
  return nil
end

local function ChatBox()
  local util = ChatFrameUtil or {}
  local getters = { util.GetActiveWindow, ChatEdit_GetActiveWindow, util.GetLastActiveWindow,
    ChatEdit_GetLastActiveWindow }
  for _, get in ipairs(getters) do
    local box = type(get) == "function" and get()
    if box then return box end
  end
  return DEFAULT_CHAT_FRAME and DEFAULT_CHAT_FRAME.editBox
end

-- The chat the player is on (chat box channel), or nil when the chat box says nothing usable.
local function CurrentChat()
  local box = ChatBox()
  local chatType = box and box.GetAttribute and box:GetAttribute("chatType")
  local needs = chatType and CHAT_TYPES[chatType]
  if not needs then return nil end
  if needs == true then return chatType end
  local target = box:GetAttribute(needs)
  if target == nil or target == "" then return nil end
  return chatType, target
end

local function Destination()
  local chatType, target = CurrentChat()
  if chatType then return chatType, target end
  return GroupChannel()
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
  local chatType, target = Destination()
  if not chatType then
    ns.Print("No sé a qué chat enviarla: abre el chat en el canal que quieras o únete a un grupo.")
    return
  end
  local text = row.phrase
  if row.own then
    text = row.own.en
    if not text then
      ns.Reply.TranslatePhrase(row.own)
      ns.Print("Tu frase todavía no está traducida. Con el programa abierto, vuelve a hacer clic en un momento.")
      return
    end
  end
  SendChatMessage(text, chatType, nil, target)
end

local titles, rows = {}, {}

local function Title(index)
  local title = titles[index]
  if not title then
    title = CreateFrame("Frame", nil, panel)
    title:SetSize(COLUMN_WIDTH, ROW_HEIGHT)
    title.label = title:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    title.label:SetAllPoints()
    title.label:SetJustifyH("LEFT")
    titles[index] = title
  end
  return title
end

local function Row(index)
  local row = rows[index]
  if not row then
    row = CreateFrame("Button", nil, panel)
    row:SetSize(COLUMN_WIDTH - 8, ROW_HEIGHT)
    row:SetNormalFontObject("GameFontHighlightSmall")
    row:SetText(" ")
    local fontString = row:GetFontString()
    if fontString then fontString:SetJustifyH("LEFT"); fontString:SetPoint("LEFT") end
    local highlight = row:CreateTexture(nil, "HIGHLIGHT")
    highlight:SetAllPoints()
    highlight:SetColorTexture(1, 1, 1, 0.15)
    row:SetScript("OnClick", Send)
    row:SetScript("OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
      local sent = self.own and self.own.en or self.phrase
      GameTooltip:SetText(sent and ("Se envía: " .. sent) or "Todavía sin traducir.")
      GameTooltip:Show()
    end)
    row:SetScript("OnLeave", function() GameTooltip:Hide() end)
    rows[index] = row
  end
  return row
end

-- Groups to show: built-in phrases the player did not hide, then the player's own.
local function VisibleGroups()
  local settings = ns.Settings()
  local groups = {}
  for _, group in ipairs(GROUPS) do
    local shown = {}
    for _, phrase in ipairs(group.phrases) do
      if not settings.hidden[phrase[2]] then shown[#shown + 1] = { label = phrase[1], phrase = phrase[2] } end
    end
    if #shown > 0 then groups[#groups + 1] = { title = group.title, phrases = shown } end
  end
  local mine = {}
  for _, entry in ipairs(settings.myPhrases) do mine[#mine + 1] = { label = entry.text, own = entry } end
  if #mine > 0 then groups[#groups + 1] = { title = MINE, phrases = mine } end
  return groups
end

local Phrases = {}
ns.Phrases = Phrases

-- Lays the panel out again from the saved settings (called after any change on the options page).
function Phrases.Rebuild()
  for _, frame in ipairs(titles) do frame:Hide() end
  for _, frame in ipairs(rows) do frame:Hide() end
  local groups = VisibleGroups()
  local half = math.ceil(#groups / 2)
  local nextTitle, nextRow, tallest = 1, 1, 0
  local y = { -PADDING, -PADDING }
  for index, group in ipairs(groups) do
    local column = index <= half and 1 or 2
    local title = Title(nextTitle)
    nextTitle = nextTitle + 1
    title.label:SetText(group.title)
    title:SetPoint("TOPLEFT", panel, "TOPLEFT", PADDING + (column - 1) * COLUMN_WIDTH, y[column])
    title:Show()
    y[column] = y[column] - ROW_HEIGHT
    for _, phrase in ipairs(group.phrases) do
      local row = Row(nextRow)
      nextRow = nextRow + 1
      row.phrase, row.own = phrase.phrase or false, phrase.own or false
      row:SetText(phrase.label)
      row:SetPoint("TOPLEFT", panel, "TOPLEFT", PADDING + 8 + (column - 1) * COLUMN_WIDTH, y[column])
      row:Show()
      y[column] = y[column] - ROW_HEIGHT
    end
    y[column] = y[column] - 4
    tallest = math.max(tallest, -y[column])
  end
  panel:SetSize(2 * COLUMN_WIDTH + 2 * PADDING, math.max(tallest, ROW_HEIGHT) + PADDING)
end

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
  if panel:IsShown() then
    panel:Hide()
  else
    Phrases.Rebuild()
    panel:Show()
  end
end)
button:SetScript("OnEnter", function(self)
  GameTooltip:SetOwner(self, "ANCHOR_TOP")
  GameTooltip:SetText("BabelForever: frases rápidas. Se envían al chat en el que estás.")
  GameTooltip:Show()
end)
button:SetScript("OnLeave", function() GameTooltip:Hide() end)
