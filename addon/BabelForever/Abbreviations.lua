-- Common chat abbreviations (brb, oom, wts, lf2m, dungeon names...) are shown as links in the
-- players' chat; hovering one explains it in Spanish. No program, no API.
-- How it works on Forever: a chat filter rewrites the line with "addon:" links (the client's
-- SetItemRef ignores that link type, so a click does nothing), and a hook on the chat windows'
-- OnHyperlinkEnter shows the tooltip.
local _, ns = ...

local Abbreviations = {}
ns.Abbreviations = Abbreviations

local LINK_PREFIX = "addon:BabelForever:abbr:"
local LINK_COLOR = "|cff9fd5ff"

local MEANINGS = {
  -- Chat
  brb = "Ya vuelvo (be right back).",
  afk = "Ausente del teclado (away from keyboard).",
  bbl = "Vuelvo más tarde (be back later).",
  omw = "Voy en camino (on my way).",
  oom = "Sin maná (out of mana).",
  inc = "Vienen enemigos (incoming).",
  ty = "Gracias (thank you).",
  thx = "Gracias (thanks).",
  tyvm = "Muchas gracias (thank you very much).",
  np = "No hay problema (no problem).",
  yw = "De nada (you're welcome).",
  gg = "Buena partida (good game).",
  gj = "Buen trabajo (good job).",
  wp = "Bien jugado (well played).",
  gl = "Buena suerte (good luck).",
  hf = "Que te diviertas (have fun).",
  glhf = "Buena suerte y que te diviertas (good luck, have fun).",
  lol = "Risa (laughing out loud).",
  lmao = "Risa fuerte.",
  rofl = "Risa fuerte (rolling on the floor laughing).",
  idk = "No sé (I don't know).",
  imo = "En mi opinión (in my opinion).",
  btw = "Por cierto (by the way).",
  nvm = "No importa, olvídalo (never mind).",
  pls = "Por favor (please).",
  plz = "Por favor (please).",
  sry = "Perdón (sorry).",
  omg = "¡Dios mío! (oh my god).",
  wtf = "¿Qué demonios? (sorpresa o enfado).",
  rdy = "Listo (ready).",
  kk = "Vale, de acuerdo (okay).",
  pst = "Envíame un susurro (please send tell).",
  ofc = "Por supuesto (of course).",
  irl = "En la vida real (in real life).",
  -- Groups and trading
  lfg = "Busco grupo (looking for group).",
  lfm = "Buscan más jugadores para el grupo (looking for more).",
  lf = "Busco o buscan (looking for).",
  wts = "Vendo (want to sell).",
  wtb = "Compro (want to buy).",
  wtt = "Cambio (want to trade).",
  cod = "Pago contra reembolso por correo (cash on delivery).",
  -- Play
  dps = "Daño por segundo; también el jugador que hace daño.",
  aggro = "Amenaza: el enemigo te ataca a ti.",
  aoe = "Daño en área (area of effect).",
  cc = "Control de masas: dormir, oveja, aturdir… (crowd control).",
  mt = "Tanque principal (main tank).",
  ot = "Segundo tanque (off tank).",
  rez = "Resucitar.",
  res = "Resucitar.",
  buff = "Mejora que dura un tiempo.",
  debuff = "Efecto negativo que dura un tiempo.",
  mob = "Enemigo controlado por el juego.",
  pat = "Patrulla: enemigos que caminan.",
  wipe = "Todo el grupo murió.",
  ninja = "Quien se lleva el botín sin derecho.",
  sr = "Reserva de botín: cada uno reserva un objeto (soft reserve).",
  ms = "Especialización principal (main spec): tiene prioridad en el botín.",
  bop = "Se liga al recogerlo (bind on pickup).",
  boe = "Se liga al equiparlo (bind on equip).",
  hc = "Modo heroico.",
  xp = "Experiencia.",
  -- Dungeons and raids
  rfc = "Sima Ígnea (Ragefire Chasm).",
  wc = "Cuevas de los Lamentos (Wailing Caverns).",
  dm = "Minas de la Muerte (Deadmines) o La Masacre (Dire Maul), según el nivel.",
  vc = "Minas de la Muerte (Deadmines).",
  sfk = "Castillo de Colmillo Oscuro (Shadowfang Keep).",
  bfd = "Cavernas de Brazanegra (Blackfathom Deeps).",
  stocks = "Las Mazmorras de Ventormenta (The Stockade).",
  gnomer = "Gnomeregan.",
  rfk = "Horado Rajacieno (Razorfen Kraul).",
  sm = "Monasterio Escarlata (Scarlet Monastery).",
  gy = "Cementerio (Graveyard), del Monasterio Escarlata.",
  lib = "Biblioteca (Library), del Monasterio Escarlata.",
  arms = "Armería (Armory), del Monasterio Escarlata.",
  cath = "Catedral (Cathedral), del Monasterio Escarlata.",
  rfd = "Zahúrda Rajacieno (Razorfen Downs).",
  ulda = "Uldaman.",
  zf = "Zul'Farrak.",
  mara = "Maraudon.",
  st = "El Templo de Atal'Hakkar (Sunken Temple).",
  brd = "Profundidades de Roca Negra (Blackrock Depths).",
  lbrs = "Cumbre de Roca Negra inferior (Lower Blackrock Spire).",
  ubrs = "Cumbre de Roca Negra superior (Upper Blackrock Spire).",
  strat = "Stratholme.",
  scholo = "Scholomance.",
  mc = "Núcleo de Magma (Molten Core).",
  ony = "Guarida de Onyxia (Onyxia's Lair).",
  bwl = "Guarida Alanegra (Blackwing Lair).",
  zg = "Zul'Gurub.",
  aq = "Ahn'Qiraj.",
  naxx = "Naxxramas.",
}

-- Spanish meaning of an abbreviation (lowercase), or nil.
function Abbreviations.Meaning(word)
  local count = word:match("^lf(%d+)m$")
  if count then
    local n = tonumber(count)
    return "Buscan " .. n .. (n == 1 and " jugador más" or " jugadores más") .. " para el grupo."
  end
  return MEANINGS[word]
end

local function LinkWord(word)
  local key = word:lower()
  if not Abbreviations.Meaning(key) then return word end
  return LINK_COLOR .. "|H" .. LINK_PREFIX .. key .. "|h" .. word .. "|h|r"
end

local function MarkPlain(text)
  return (text:gsub("%f[%w][%w]+%f[%W]", LinkWord))
end

-- Escape sequences copied as they are: links, textures, atlases, colours, "||".
local function EscapeEnd(text, at)
  local code = text:sub(at + 1, at + 1)
  if code == "H" then
    local _, linkEnd = text:find("|h.-|h", at + 2)
    return linkEnd or #text
  elseif code == "T" or code == "A" or code == "K" then
    local _, close = text:find("|" .. code:lower(), at + 2, true)
    return close or #text
  elseif code == "c" then
    return math.min(at + 9, #text)
  end
  return math.min(at + 1, #text) -- "|r", "||" and anything else: two bytes
end

-- The line with each known abbreviation turned into a link; links and codes stay untouched.
function Abbreviations.Mark(text)
  local out, at = {}, 1
  while at <= #text do
    local bar = text:find("|", at, true)
    if not bar then
      out[#out + 1] = MarkPlain(text:sub(at))
      break
    end
    out[#out + 1] = MarkPlain(text:sub(at, bar - 1))
    local stop = EscapeEnd(text, bar)
    out[#out + 1] = text:sub(bar, stop)
    at = stop + 1
  end
  return table.concat(out)
end

local function Enabled()
  return ns.Settings().abbreviations ~= false
end

-- Chat filter: returning false plus the changed message shows the line with its links.
local function Filter(_, _, message, ...)
  if type(canaccessvalue) == "function" and not canaccessvalue(message) then return false end
  if type(message) ~= "string" or not Enabled() then return false end
  local marked = Abbreviations.Mark(message)
  if marked == message then return false end
  return false, marked, ...
end

local CHAT_EVENTS = {
  "CHAT_MSG_SAY", "CHAT_MSG_YELL", "CHAT_MSG_PARTY", "CHAT_MSG_PARTY_LEADER", "CHAT_MSG_RAID",
  "CHAT_MSG_RAID_LEADER", "CHAT_MSG_RAID_WARNING", "CHAT_MSG_GUILD", "CHAT_MSG_OFFICER", "CHAT_MSG_WHISPER",
  "CHAT_MSG_CHANNEL", "CHAT_MSG_INSTANCE_CHAT", "CHAT_MSG_INSTANCE_CHAT_LEADER",
}
local addFilter = (ChatFrameUtil and ChatFrameUtil.AddMessageEventFilter) or ChatFrame_AddMessageEventFilter
if addFilter then
  for _, event in ipairs(CHAT_EVENTS) do addFilter(event, Filter) end
end

local function OnEnter(frame, link)
  if type(link) ~= "string" or link:sub(1, #LINK_PREFIX) ~= LINK_PREFIX then return end
  local word = link:sub(#LINK_PREFIX + 1)
  local meaning = Abbreviations.Meaning(word)
  if not meaning then return end
  GameTooltip:SetOwner(frame, "ANCHOR_CURSOR")
  GameTooltip:SetText(word, 1, 0.82, 0)
  GameTooltip:AddLine(meaning, 1, 1, 1, true)
  GameTooltip:Show()
end

for i = 1, NUM_CHAT_WINDOWS or 10 do
  local frame = _G["ChatFrame" .. i]
  if frame and frame.HookScript then
    frame:HookScript("OnHyperlinkEnter", OnEnter)
    frame:HookScript("OnHyperlinkLeave", function() GameTooltip:Hide() end)
  end
end
