-- Pixel/paste protocol shared with the program (app/babelforever/protocol.py).
-- Frame: u16be(#payload) .. payload .. u16be(crc16(payload)), packed MSB first into 3-bit cells.
-- Message payload: "BF1|MSG|<seq>|<chatType>|<sender>|<text>" (UTF-8, text may contain "|").
-- Pure Lua 5.1 + bit: no WoW API, so it runs under the test runner too.
local _, ns = ...

local Protocol = {}
ns.Protocol = Protocol

Protocol.COLS = 64
Protocol.MAX_SEQ = 65535

local LABELS = {
  WHISPER = "Susurro",
  PARTY = "Grupo",
  PARTY_LEADER = "Grupo",
  RAID = "Banda",
  RAID_LEADER = "Banda",
  GUILD = "Hermandad",
  OFFICER = "Oficial",
  SAY = "Decir",
  YELL = "Gritar",
  CHANNEL = "Canal",
}

local band, bxor, lshift = bit.band, bit.bxor, bit.lshift
local floor, byte = math.floor, string.byte

-- CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF)
function Protocol.Crc16(s)
  local crc = 0xFFFF
  for i = 1, #s do
    crc = bxor(crc, lshift(byte(s, i), 8))
    for _ = 1, 8 do
      if band(crc, 0x8000) ~= 0 then
        crc = band(bxor(lshift(crc, 1), 0x1021), 0xFFFF)
      else
        crc = band(lshift(crc, 1), 0xFFFF)
      end
    end
  end
  return crc
end

-- Returns the frame as an array of byte values.
function Protocol.EncodeFrame(payload)
  local crc = Protocol.Crc16(payload)
  local bytes = { floor(#payload / 256), #payload % 256 }
  for i = 1, #payload do bytes[#bytes + 1] = byte(payload, i) end
  bytes[#bytes + 1] = floor(crc / 256)
  bytes[#bytes + 1] = crc % 256
  return bytes
end

function Protocol.FrameToCells(bytes)
  local bits = {}
  for _, b in ipairs(bytes) do
    for k = 7, 0, -1 do bits[#bits + 1] = floor(b / 2 ^ k) % 2 end
  end
  local cells = {}
  for i = 1, #bits, 3 do
    cells[#cells + 1] = (bits[i] or 0) * 4 + (bits[i + 1] or 0) * 2 + (bits[i + 2] or 0)
  end
  return cells
end

-- Calibration row followed by the frame cells.
function Protocol.BuildCells(payload)
  local cells = {}
  for i = 0, Protocol.COLS - 1 do cells[#cells + 1] = i % 8 end
  for _, v in ipairs(Protocol.FrameToCells(Protocol.EncodeFrame(payload))) do cells[#cells + 1] = v end
  return cells
end

function Protocol.BuildMsgPayload(seq, chatType, sender, text)
  return "BF1|MSG|" .. seq .. "|" .. chatType .. "|" .. sender .. "|" .. text
end

-- Parses text pasted into the receiver. The EditBox doubles every pasted "|", so undo that first.
-- Returns { kind = "MSG", id, chatType, sender, text }, { kind = "DONE", id } or nil.
function Protocol.ParsePaste(raw)
  if type(raw) ~= "string" then return nil end
  local text = raw:gsub("||", "|")
  local id, chatType, sender, body = text:match("^BF1|MSG|(%d+)|([^|]+)|([^|]+)|(.+)$")
  if id then
    return { kind = "MSG", id = tonumber(id), chatType = chatType, sender = sender, text = body }
  end
  local sendId, sendText = text:match("^BF1|SEND|(%d+)|(.+)$")
  if sendId then return { kind = "SEND", id = tonumber(sendId), text = sendText } end
  local doneId = text:match("^BF1|DONE|(%d+)$")
  if doneId then return { kind = "DONE", id = tonumber(doneId) } end
  return nil
end

-- Pixel payload for a reply typed with /en; target is nil for channels without one.
function Protocol.BuildReplyPayload(id, chatType, target, text)
  return "BF1|REPLY|" .. id .. "|" .. chatType .. "|" .. (target or "-") .. "|" .. text
end

-- Splits text into chunks of at most maxBytes, at the last space when possible,
-- never inside a UTF-8 character.
function Protocol.SplitMessage(text, maxBytes)
  local parts = {}
  while #text > maxBytes do
    local cut = maxBytes
    while cut > 0 and text:byte(cut + 1) and text:byte(cut + 1) >= 0x80 and text:byte(cut + 1) < 0xC0 do
      cut = cut - 1
    end
    local space = text:sub(1, maxBytes + 1):match("^.*() ")
    if space and space > 1 then cut = space - 1 end
    if cut == 0 then cut = maxBytes end -- not valid UTF-8: cut anyway rather than loop
    parts[#parts + 1] = text:sub(1, cut)
    text = text:sub(cut + 1):gsub("^ +", "")
  end
  if text ~= "" then parts[#parts + 1] = text end
  return parts
end

-- Pixel payload: the receiver has focus and waits; n = pastes received in this focus session.
function Protocol.BuildReadyPayload(n)
  return "BF1|RDY|" .. n
end

function Protocol.Label(chatType)
  return LABELS[chatType] or chatType
end

function Protocol.FormatLine(msg)
  return "[ES] [" .. Protocol.Label(msg.chatType) .. "] " .. msg.sender .. ": " .. msg.text
end

function Protocol.NextSeq(seq)
  if seq >= Protocol.MAX_SEQ then return 1 end
  return seq + 1
end
