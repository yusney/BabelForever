"""Protocol tests: Python implementation against the shared vectors (S1, S2, S3, S7)."""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))

from babelforever import protocol  # noqa: E402

VECTORS = json.loads((ROOT / "tests" / "vectors" / "protocol.json").read_text(encoding="utf-8"))


class Crc16Test(unittest.TestCase):
    def test_standard_check_values(self):
        for case in VECTORS["crc"]:
            with self.subTest(case["input"]):
                self.assertEqual(protocol.crc16(case["input"].encode("utf-8")), int(case["crc"], 16))


class FrameTest(unittest.TestCase):
    def test_encode_frame_and_cells_match_vectors(self):
        for case in VECTORS["frames"]:
            payload = case["payload"].encode("utf-8")
            with self.subTest(case["name"]):
                frame = protocol.encode_frame(payload)
                self.assertEqual(frame.hex(), case["frame_hex"])
                self.assertEqual(protocol.frame_to_cells(frame), case["cells"])

    def test_build_cells_starts_with_calibration_row(self):
        cells = protocol.build_cells(b"A")
        self.assertEqual(cells[: protocol.COLS], [i % 8 for i in range(protocol.COLS)])
        self.assertEqual(cells[protocol.COLS:], VECTORS["frames"][0]["cells"])

    def test_decode_cells_round_trip(self):
        for case in VECTORS["frames"]:
            with self.subTest(case["name"]):
                payload, reason = protocol.decode_cells(case["cells"] + [0] * 10)
                self.assertEqual(reason, "ok")
                self.assertEqual(payload.decode("utf-8"), case["payload"])

    def test_decode_cells_rejects_corruption(self):
        cells = list(VECTORS["frames"][1]["cells"])
        cells[8] ^= 0b100
        self.assertEqual(protocol.decode_cells(cells)[1], "CRC")

    def test_decode_cells_rejects_truncated_frame(self):
        cells = VECTORS["frames"][1]["cells"][:-5]
        self.assertIsNone(protocol.decode_cells(cells)[0])


class MessageTest(unittest.TestCase):
    def test_build_msg_payload(self):
        for case in VECTORS["messages"]:
            with self.subTest(case["payload"]):
                m = case["fields"]
                self.assertEqual(protocol.build_msg_payload(m["seq"], m["chatType"], m["sender"], m["text"],
                                                            m.get("lang")),
                                 case["payload"])

    def test_parse_message(self):
        for case in VECTORS["messages"]:
            with self.subTest(case["payload"]):
                msg = protocol.parse_message(case["payload"])
                m = case["fields"]
                self.assertEqual((msg.seq, msg.chat_type, msg.sender, msg.text, msg.lang),
                                 (m["seq"], m["chatType"], m["sender"], m["text"], m.get("lang")))

    def test_parse_message_rejects_malformed(self):
        for text in VECTORS["malformed"]:
            with self.subTest(text):
                self.assertIsNone(protocol.parse_message(text))

    def test_parse_frame_ready(self):
        for case in VECTORS["ready"]:
            with self.subTest(case["payload"]):
                self.assertEqual(protocol.parse_frame(case["payload"]), protocol.Ready(case["n"]))

    def test_parse_frame_message(self):
        case = VECTORS["messages"][0]
        self.assertEqual(protocol.parse_frame(case["payload"]), protocol.parse_message(case["payload"]))

    def test_parse_frame_rejects_malformed(self):
        for text in VECTORS["malformed"]:
            with self.subTest(text):
                self.assertIsNone(protocol.parse_frame(text))

    def test_parse_frame_reply(self):
        for case in VECTORS["reply"]:
            target = None if case["target"] == "-" else case["target"]
            self.assertEqual(protocol.parse_frame(case["payload"]),
                             protocol.Reply(case["id"], case["chatType"], target, case["text"], case.get("lang")))

    def test_own_phrase_reply_to_the_current_chat(self):
        # Own phrases go to the chat the player is on: say, or a numbered channel.
        self.assertEqual(protocol.parse_frame("BF1|REPLY|9|SAY|-|hola a todos"),
                         protocol.Reply(9, "SAY", None, "hola a todos"))
        self.assertEqual(protocol.parse_frame("BF1|REPLY|10|CHANNEL|2|hola"),
                         protocol.Reply(10, "CHANNEL", "2", "hola"))

    def test_reply_with_unknown_language_is_rejected(self):
        for payload in ("BF1|REPLY-xx|1|WHISPER|Kara|hola", "BF1|REPLY-PT|1|WHISPER|Kara|hola",
                        "BF1|REPLY-|1|WHISPER|Kara|hola"):
            with self.subTest(payload):
                self.assertIsNone(protocol.parse_frame(payload))

    def test_build_send_payload(self):
        for case in VECTORS["send"]:
            if "||" not in case["input"]:
                self.assertEqual(protocol.build_send_payload(case["id"], case["text"]), case["input"])

    def test_build_done_payload(self):
        self.assertEqual(protocol.build_done_payload(12), "BF1|DONE|12")

    def test_next_seq_wraps(self):
        for case in VECTORS["seq"]:
            self.assertEqual(protocol.next_seq(case["current"]), case["next"])

    def test_label(self):
        self.assertEqual(protocol.label("WHISPER"), "Susurro")
        self.assertEqual(protocol.label("Susurro"), "Susurro")
        self.assertEqual(protocol.label("INSTANCE_CHAT"), "Grupo")
        self.assertEqual(protocol.label("INSTANCE_CHAT_LEADER"), "Grupo")


if __name__ == "__main__":
    unittest.main()
