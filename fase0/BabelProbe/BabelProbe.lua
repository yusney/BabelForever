-- BabelProbe: Phase 0 verification probe for BabelForever.
-- /probe            -> build info
-- /probe pixel      -> start painting the test frame (calibration row + CRC-checked payload, new seq every 150 ms)
-- /probe pixel off  -> stop painting
-- /probe recv       -> focus an invisible receiver EditBox for 10 s; Enter echoes the pasted text and its bytes.
--                      If the pasted text is "SEND|<CHATTYPE>|<target>|<message>", it calls SendChatMessage.
-- /probe <text>     -> echo text and bytes (keystroke test)

local PREFIX = "|cff33ff99[BabelProbe]|r "
local COLS, CELL, INTERVAL = 64, 4, 0.15
local TEST_TEXT = "Hola ñ áéíóú ¿¡ test 123"

local function Print(msg) DEFAULT_CHAT_FRAME:AddMessage(PREFIX .. msg) end

local function ByteList(text)
  local bytes = {}
  for i = 1, #text do bytes[#bytes + 1] = string.byte(text, i) end
  return table.concat(bytes, " ")
end

-- CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF)
local function Crc16(s)
  local crc = 0xFFFF
  for i = 1, #s do
    crc = bit.bxor(crc, bit.lshift(string.byte(s, i), 8))
    for _ = 1, 8 do
      if bit.band(crc, 0x8000) ~= 0 then
        crc = bit.band(bit.bxor(bit.lshift(crc, 1), 0x1021), 0xFFFF)
      else
        crc = bit.band(bit.lshift(crc, 1), 0xFFFF)
      end
    end
  end
  return crc
end

-- bytes -> 3-bit cell values, MSB first, zero padded
local function ToCells(bytes)
  local bits = {}
  for _, b in ipairs(bytes) do
    for k = 7, 0, -1 do bits[#bits + 1] = math.floor(b / 2 ^ k) % 2 end
  end
  local cells = {}
  for i = 1, #bits, 3 do
    cells[#cells + 1] = (bits[i] or 0) * 4 + (bits[i + 1] or 0) * 2 + (bits[i + 2] or 0)
  end
  return cells
end

local function BuildCells(seq)
  local payload = "BFP|" .. seq .. "|" .. TEST_TEXT
  local crc = Crc16(payload)
  local bytes = { math.floor(#payload / 256), #payload % 256 }
  for i = 1, #payload do bytes[#bytes + 1] = string.byte(payload, i) end
  bytes[#bytes + 1] = math.floor(crc / 256)
  bytes[#bytes + 1] = crc % 256
  local cells = {}
  for i = 0, COLS - 1 do cells[#cells + 1] = i % 8 end -- calibration row
  for _, v in ipairs(ToCells(bytes)) do cells[#cells + 1] = v end
  return cells
end

local block = CreateFrame("Frame", nil, UIParent)
block:SetFrameStrata("TOOLTIP")
block:SetFrameLevel(10000)
block:Hide()
local textures = {}

local function Layout()
  local _, physH = GetPhysicalScreenSize()
  block:SetScale((768 / physH) / UIParent:GetEffectiveScale())
  block:ClearAllPoints()
  block:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 0, 0)
end

local function Paint(cells)
  local rows = math.ceil(#cells / COLS)
  block:SetSize(COLS * CELL, rows * CELL)
  for i = 1, rows * COLS do
    local tex = textures[i]
    if not tex then
      tex = block:CreateTexture(nil, "OVERLAY")
      if tex.SetSnapToPixelGrid then tex:SetSnapToPixelGrid(false) end
      if tex.SetTexelSnappingBias then tex:SetTexelSnappingBias(0) end
      tex:SetSize(CELL, CELL)
      tex:SetPoint("TOPLEFT", block, "TOPLEFT", ((i - 1) % COLS) * CELL, -math.floor((i - 1) / COLS) * CELL)
      textures[i] = tex
    end
    local v = cells[i] or 0
    tex:SetColorTexture(v >= 4 and 1 or 0, v % 4 >= 2 and 1 or 0, v % 2, 1)
    tex:Show()
  end
  for i = rows * COLS + 1, #textures do textures[i]:Hide() end
end

local seq, elapsed = 0, 0
block:SetScript("OnUpdate", function(_, dt)
  elapsed = elapsed + dt
  if elapsed < INTERVAL then return end
  elapsed = 0
  seq = (seq + 1) % 100000
  Paint(BuildCells(seq))
end)

-- Receiver: invisible EditBox that takes pasted text
local receiver = CreateFrame("EditBox", "BabelProbeReceiver", UIParent)
receiver:SetSize(200, 20)
receiver:SetPoint("BOTTOMLEFT", UIParent, "BOTTOMLEFT", 0, 0)
receiver:SetAlpha(0)
receiver:SetAutoFocus(false)
receiver:SetFontObject(ChatFontNormal)
receiver:SetMaxLetters(1000)
receiver:Hide()
local recvToken = 0

local function CloseReceiver()
  receiver:SetText("")
  receiver:ClearFocus()
  receiver:Hide()
end

receiver:SetScript("OnEscapePressed", CloseReceiver)
receiver:SetScript("OnEnterPressed", function(self)
  local text = self:GetText() or ""
  CloseReceiver()
  Print("RECIBIDO (receptor): " .. text)
  Print("BYTES (" .. #text .. "): " .. ByteList(text))
  -- The EditBox escapes every "|" as "||" on paste; undo it before parsing.
  local unescaped = text:gsub("||", "|")
  local chatType, target, msg = unescaped:match("^SEND|([^|]+)|([^|]*)|(.+)$")
  if chatType then
    local ok, err = pcall(SendChatMessage, msg, chatType, nil, target ~= "" and target or nil)
    Print("SendChatMessage " .. chatType .. ": " .. (ok and "llamado sin error" or ("ERROR " .. tostring(err))))
  end
end)

local function OpenReceiver()
  receiver:Show()
  receiver:SetText("")
  receiver:SetFocus()
  recvToken = recvToken + 1
  local token = recvToken
  Print("Receptor abierto 10 s: pega ahora (Ctrl+V) y pulsa Enter.")
  C_Timer.After(10, function()
    if token == recvToken and receiver:IsShown() then
      CloseReceiver()
      Print("Receptor cerrado: no llegó nada.")
    end
  end)
end

SLASH_BABELPROBE1 = "/probe"
SlashCmdList["BABELPROBE"] = function(text)
  text = text or ""
  if text == "" then
    local version, build, buildDate, tocVersion = GetBuildInfo()
    local physW, physH = GetPhysicalScreenSize()
    Print("version=" .. tostring(version) .. " build=" .. tostring(build) .. " fecha=" .. tostring(buildDate)
      .. " interfaz=" .. tostring(tocVersion) .. " pantalla=" .. physW .. "x" .. physH
      .. " escalaUI=" .. string.format("%.3f", UIParent:GetEffectiveScale()))
  elseif text == "pixel" then
    Layout()
    block:Show()
    Print("Pintando trama de prueba en la esquina superior izquierda. /probe pixel off para parar.")
  elseif text == "pixel off" then
    block:Hide()
    Print("Trama detenida.")
  elseif text == "recv" then
    OpenReceiver()
  else
    Print("RECIBIDO: " .. text)
    Print("BYTES (" .. #text .. "): " .. ByteList(text))
  end
end
