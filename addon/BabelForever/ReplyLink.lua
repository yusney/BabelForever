-- "[responder]" link (mejoras-juego S3): after each message BabelForever translates, the chat shows a
-- link; clicking it opens the chat box with the /en command that answers there, so the reply goes
-- out in the other player's language. Whisper links make that player the /en target.
local _, ns = ...

local ReplyLink = {}
ns.ReplyLink = ReplyLink

local PREFIX = "addon:BabelForever:reply:"
-- Chat type -> command typed into the chat box. Officer chat has none: /en g would answer the whole guild.
local COMMANDS = {
  WHISPER = "/en ",
  PARTY = "/en p ", PARTY_LEADER = "/en p ", INSTANCE_CHAT = "/en p ", INSTANCE_CHAT_LEADER = "/en p ",
  RAID = "/en b ", RAID_LEADER = "/en b ",
  GUILD = "/en g ",
}

-- Chat filter: adds the link after a message that is translated (same rules as the translation).
function ReplyLink.Filter(_, event, message, sender, ...)
  local chatType = ns.TranslatedChat(event, message, sender)
  if not chatType or not COMMANDS[chatType] then return false end
  local link = "|cff4fc3f7|H" .. PREFIX .. chatType .. ":" .. sender .. "|h[responder]|h|r"
  return false, message .. " " .. link, sender, ...
end

function ReplyLink.Click(_, link)
  if type(link) ~= "string" or link:sub(1, #PREFIX) ~= PREFIX then return end
  local chatType, sender = link:sub(#PREFIX + 1):match("^([%u_]+):(.+)$")
  local command = chatType and COMMANDS[chatType]
  if not command then return end
  if chatType == "WHISPER" then ns.SetLastWhisperTarget(sender) end
  local open = (ChatFrameUtil and ChatFrameUtil.OpenChat) or ChatFrame_OpenChat
  if open then open(command) end
end

local addFilter = (ChatFrameUtil and ChatFrameUtil.AddMessageEventFilter) or ChatFrame_AddMessageEventFilter
if addFilter then
  for _, event in ipairs({ "CHAT_MSG_WHISPER", "CHAT_MSG_PARTY", "CHAT_MSG_PARTY_LEADER", "CHAT_MSG_RAID",
    "CHAT_MSG_RAID_LEADER", "CHAT_MSG_GUILD", "CHAT_MSG_INSTANCE_CHAT", "CHAT_MSG_INSTANCE_CHAT_LEADER" }) do
    addFilter(event, ReplyLink.Filter)
  end
end

for i = 1, NUM_CHAT_WINDOWS or 10 do
  local frame = _G["ChatFrame" .. i]
  if frame and frame.HookScript then frame:HookScript("OnHyperlinkClick", ReplyLink.Click) end
end
