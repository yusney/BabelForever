-- Protocol tests: Lua implementation against the shared vectors (S1, S2, S3, S7).
-- Run from the repository root: nvim -l tests/lua/test_protocol.lua  (LuaJIT = Lua 5.1 + bit, like WoW)
local ns = {}
assert(loadfile("addon/BabelForever/Protocol.lua"))("BabelForever", ns)
local P = ns.Protocol

local file = assert(io.open("tests/vectors/protocol.json", "rb"))
local V = vim.json.decode(file:read("*a"))
file:close()

local failures, total = 0, 0
local function check(name, got, want)
  total = total + 1
  if vim.deep_equal(got, want) then return end
  failures = failures + 1
  print("FAIL " .. name .. "\n  got:  " .. vim.inspect(got) .. "\n  want: " .. vim.inspect(want))
end

local function hex(bytes)
  local out = {}
  for i, b in ipairs(bytes) do out[i] = string.format("%02x", b) end
  return table.concat(out)
end

for _, case in ipairs(V.crc) do
  check("crc " .. case.input, P.Crc16(case.input), tonumber(case.crc, 16))
end

for _, case in ipairs(V.frames) do
  local frame = P.EncodeFrame(case.payload)
  check("frame " .. case.name, hex(frame), case.frame_hex)
  check("cells " .. case.name, P.FrameToCells(frame), case.cells)
end

local cells = P.BuildCells("A")
local calibration = {}
for i = 0, P.COLS - 1 do calibration[#calibration + 1] = i % 8 end
check("calibration row", { unpack(cells, 1, P.COLS) }, calibration)
check("data after calibration", { unpack(cells, P.COLS + 1) }, V.frames[1].cells)

for _, case in ipairs(V.messages) do
  local f = case.fields
  check("build " .. case.payload, P.BuildMsgPayload(f.seq, f.chatType, f.sender, f.text, f.lang), case.payload)
end

for _, case in ipairs(V.paste) do
  local msg = P.ParsePaste(case.input)
  check("paste " .. case.input, msg and P.FormatLine(msg) or vim.NIL, case.line)
end

for _, case in ipairs(V.ready) do
  check("ready " .. case.n, P.BuildReadyPayload(case.n), case.payload)
end

for _, case in ipairs(V.done) do
  local msg = P.ParsePaste(case.input)
  check("done " .. case.input, msg and { kind = msg.kind, id = msg.id } or vim.NIL, { kind = "DONE", id = case.id })
end

for _, case in ipairs(V.paste) do
  local msg = P.ParsePaste(case.input)
  check("paste kind " .. case.input, msg and msg.kind or vim.NIL, "MSG")
end

for _, case in ipairs(V.reply) do
  check("reply " .. case.id, P.BuildReplyPayload(case.id, case.chatType, case.target ~= "-" and case.target or nil, case.text, case.lang), case.payload)
end

for _, case in ipairs(V.send) do
  local msg = P.ParsePaste(case.input)
  check("send " .. case.input, msg and { kind = msg.kind, id = msg.id, text = msg.text } or vim.NIL,
    { kind = "SEND", id = case.id, text = case.text })
end

for _, case in ipairs(V.split) do
  check("split " .. case.text .. " " .. case.max, P.SplitMessage(case.text, case.max), case.parts)
end

for _, case in ipairs(V.spanish) do
  check("spanish " .. case.text, P.LooksSpanish(case.text), case.spanish)
end

for _, text in ipairs(V.malformed) do
  check("malformed " .. text, P.ParsePaste(text), nil)
end

for _, case in ipairs(V.seq) do
  check("seq " .. case.current, P.NextSeq(case.current), case.next)
end

print(string.format("%d/%d checks passed", total - failures, total))
if failures > 0 then os.exit(1) end
