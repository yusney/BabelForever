-- Pixels: paints queued frames as a block of 8-colour cells at the top-left corner (S1, S4).
local _, ns = ...

local CELL = 4          -- physical pixels per cell (verified in Phase 0)
local MIN_SHOW = 0.15   -- seconds each frame stays on screen

local Pixels = {}
ns.Pixels = Pixels

local queue = {}
local textures = {}
local shownFor = 0
local idlePayload = nil   -- painted while the queue is empty (receiver-ready state)
local paintedPayload = nil

local block = CreateFrame("Frame", nil, UIParent)
block:SetFrameStrata("TOOLTIP")
block:SetFrameLevel(10000)
block:Hide()

-- One UI unit of the block = one physical pixel.
local function Layout()
  local _, physicalHeight = GetPhysicalScreenSize()
  if not physicalHeight or physicalHeight <= 0 then return end
  block:SetScale((768 / physicalHeight) / UIParent:GetEffectiveScale())
  block:ClearAllPoints()
  block:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 0, 0)
end

local function Paint(cells)
  local cols = ns.Protocol.COLS
  local rows = math.ceil(#cells / cols)
  block:SetSize(cols * CELL, rows * CELL)
  for i = 1, rows * cols do
    local tex = textures[i]
    if not tex then
      tex = block:CreateTexture(nil, "OVERLAY")
      if tex.SetSnapToPixelGrid then tex:SetSnapToPixelGrid(false) end
      if tex.SetTexelSnappingBias then tex:SetTexelSnappingBias(0) end
      tex:SetSize(CELL, CELL)
      tex:SetPoint("TOPLEFT", block, "TOPLEFT", ((i - 1) % cols) * CELL, -math.floor((i - 1) / cols) * CELL)
      textures[i] = tex
    end
    local v = cells[i] or 0
    tex:SetColorTexture(v >= 4 and 1 or 0, v % 4 >= 2 and 1 or 0, v % 2, 1)
    tex:Show()
  end
  for i = rows * cols + 1, #textures do textures[i]:Hide() end
end

local function ShowNext()
  local payload = table.remove(queue, 1) or idlePayload
  if not payload then
    paintedPayload = nil
    block:Hide()
    return
  end
  if payload ~= paintedPayload then
    Paint(ns.Protocol.BuildCells(payload))
    paintedPayload = payload
  end
  shownFor = 0
  block:Show()
end

block:SetScript("OnUpdate", function(_, elapsed)
  shownFor = shownFor + elapsed
  if shownFor >= MIN_SHOW then ShowNext() end
end)

function Pixels.Enqueue(payload)
  queue[#queue + 1] = payload
  ns.Debug("Trama en cola (" .. #queue .. "): " .. #payload .. " bytes")
  if not block:IsShown() then
    Layout()
    ShowNext()
  end
end

-- Shows `payload` whenever no message frame is queued; nil stops it.
function Pixels.SetIdlePayload(payload)
  idlePayload = payload
  if payload and not block:IsShown() then
    Layout()
    ShowNext()
  elseif not payload and #queue == 0 and paintedPayload and paintedPayload:find("^BF1|RDY|") then
    -- Stop announcing "ready" at once: the program must never paste after the receiver let go.
    paintedPayload = nil
    block:Hide()
  end
end

local layoutEvents = CreateFrame("Frame")
layoutEvents:RegisterEvent("DISPLAY_SIZE_CHANGED")
layoutEvents:RegisterEvent("UI_SCALE_CHANGED")
layoutEvents:SetScript("OnEvent", Layout)
