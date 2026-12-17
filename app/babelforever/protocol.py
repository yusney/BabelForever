"""Pixel/paste protocol shared with the addon (addon/BabelForever/Protocol.lua).

Frame: u16be(len(payload)) + payload + u16be(crc16(payload)), packed MSB first into 3-bit cells.
Message payload: "BF1|MSG|<seq>|<chatType>|<sender>|<text>" (UTF-8, text may contain "|").
Receiver ready: "BF1|RDY|<n>" (pixels). Nothing to show for a message: "BF1|DONE|<id>" (paste).
Player reply: "BF1|REPLY|<id>|<chatType>|<target or ->|<text>" (pixels) → "BF1|SEND|<id>|<text>" (paste).
Messages to show in a language other than my_lang: "BF1|MSG-en|..." (the addon's Idioma window).
Replies in another language name it in the kind: "BF1|REPLY-pt|..." (/pt, /fr, /de, /ru, /it, /es).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

COLS = 64
MAX_SEQ = 65535
MSG_LANGUAGES = ("en", "pt", "fr", "de", "ru", "it")
_MSG_RE = re.compile(r"^BF1\|MSG(?:-(" + "|".join(MSG_LANGUAGES) + r"))?\|(\d+)\|([^|]+)\|([^|]+)\|(.+)$", re.DOTALL)
_RDY_RE = re.compile(r"^BF1\|RDY\|(\d+)$")
REPLY_LANGUAGES = ("pt", "fr", "de", "ru", "it", "es")
_REPLY_RE = re.compile(r"^BF1\|REPLY(?:-(" + "|".join(REPLY_LANGUAGES) + r"))?\|(\d+)\|([^|]+)\|([^|]+)\|(.+)$",
                       re.DOTALL)

LABELS = {
    "WHISPER": "Susurro",
    "PARTY": "Grupo",
    "PARTY_LEADER": "Grupo",
    "RAID": "Banda",
    "RAID_LEADER": "Banda",
    "GUILD": "Hermandad",
    "INSTANCE_CHAT": "Grupo",
    "INSTANCE_CHAT_LEADER": "Grupo",
    "OFFICER": "Oficial",
    "SAY": "Decir",
    "YELL": "Gritar",
    "CHANNEL": "Canal",
    "PHRASE": "Frase",  # one of the player's own phrases, translated once and saved by the addon
}


@dataclass(frozen=True)
class Message:
    seq: int
    chat_type: str
    sender: str
    text: str
    lang: str | None = None  # language chosen in the addon's Idioma window; None = my_lang


@dataclass(frozen=True)
class Ready:
    """The addon receiver has keyboard focus and waits for pastes; n = pastes received so far."""
    n: int


@dataclass(frozen=True)
class Reply:
    """Text the player typed with /en, to translate into the other players' language."""
    seq: int
    chat_type: str
    target: str | None   # whisper target; None for channels without one
    text: str
    lang: str | None = None  # language to reply in; None = the other players' language (/en)


def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def encode_frame(payload: bytes) -> bytes:
    return len(payload).to_bytes(2, "big") + payload + crc16(payload).to_bytes(2, "big")


def frame_to_cells(frame: bytes) -> list[int]:
    bits = "".join(format(b, "08b") for b in frame)
    bits += "0" * (-len(bits) % 3)
    return [int(bits[i:i + 3], 2) for i in range(0, len(bits), 3)]


def build_cells(payload: bytes) -> list[int]:
    """Calibration row followed by the frame cells."""
    return [i % 8 for i in range(COLS)] + frame_to_cells(encode_frame(payload))


def _cells_to_bytes(cells: list[int]) -> bytes:
    bits = "".join(format(v, "03b") for v in cells)
    return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits) - 7, 8))


def decode_cells(cells: list[int]) -> tuple[bytes | None, str]:
    """Decodes data cells (after the calibration row). Returns (payload, "ok") or (None, reason)."""
    head = _cells_to_bytes(cells[:6])
    if len(head) < 2:
        return None, "incompleta"
    length = int.from_bytes(head[:2], "big")
    if length == 0:
        return None, "vacía"
    total = 2 + length + 2
    needed = (total * 8 + 2) // 3
    if len(cells) < needed:
        return None, "incompleta"
    data = _cells_to_bytes(cells[:needed])[:total]
    payload, crc = data[2:2 + length], int.from_bytes(data[2 + length:], "big")
    if crc16(payload) != crc:
        return None, "CRC"
    return payload, "ok"


def build_msg_payload(seq: int, chat_type: str, sender: str, text: str, lang: str | None = None) -> str:
    kind = f"MSG-{lang}" if lang else "MSG"
    return f"BF1|{kind}|{seq}|{chat_type}|{sender}|{text}"


def parse_message(payload: str) -> Message | None:
    match = _MSG_RE.match(payload)
    if not match:
        return None
    lang, seq, chat_type, sender, text = match.groups()
    return Message(int(seq), chat_type, sender, text, lang)


def parse_frame(payload: str) -> Message | Ready | Reply | None:
    """Parses any pixel payload the addon paints."""
    match = _RDY_RE.match(payload)
    if match:
        return Ready(int(match.group(1)))
    match = _REPLY_RE.match(payload)
    if match:
        lang, seq, chat_type, target, text = match.groups()
        return Reply(int(seq), chat_type, None if target == "-" else target, text, lang)
    return parse_message(payload)


def build_send_payload(reply_id: int, text: str) -> str:
    """Paste payload with the translated text the addon must send for reply id."""
    return f"BF1|SEND|{reply_id}|{text}"


def build_done_payload(message_id: int) -> str:
    """Paste payload telling the addon there is nothing to show for this message."""
    return f"BF1|DONE|{message_id}"


def next_seq(seq: int) -> int:
    return 1 if seq >= MAX_SEQ else seq + 1


def label(chat_type: str) -> str:
    return LABELS.get(chat_type, chat_type)
