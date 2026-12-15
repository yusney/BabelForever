"""Capture → translate pipeline running off the UI thread (S6)."""
from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass
from typing import Callable

from . import capture, protocol, translate

WINDOW_REFRESH_SECONDS = 2.0
CAPTURE_INTERVAL_SECONDS = 0.04


@dataclass(frozen=True)
class Entry:
    message: protocol.Message
    translation: translate.Translation | None
    error: str | None
    latency_ms: int


def process(msg: protocol.Message, translator, captured_at: float, clock=time.monotonic) -> Entry:
    try:
        result, error = translator.translate(msg.text), None
    except translate.TranslationFailed as exc:
        result, error = None, str(exc)
    except Exception:  # noqa: BLE001 - keep the translate thread alive whatever happens
        result, error = None, "error inesperado al traducir"
    return Entry(msg, result, error, round((clock() - captured_at) * 1000))


def terminal_lines(entry: Entry) -> list[str]:
    msg, tr = entry.message, entry.translation
    head = f"[{protocol.label(msg.chat_type)}] {msg.sender}: "
    if tr is not None and not tr.already_own:
        origin = "caché" if tr.cached else tr.engine
        return [head + tr.text, f"    original: {msg.text}  ({origin}, {entry.latency_ms} ms)"]
    if entry.error:
        return [head + msg.text, f"    sin traducir: {entry.error}"]
    return [head + msg.text]


class Pipeline:
    """Capture thread finds messages; worker thread translates them in order."""

    def __init__(self, translator, on_entry: Callable[[Entry], None], on_status: Callable[[str], None]):
        self.translator, self.on_entry, self.on_status = translator, on_entry, on_status
        self._pending: queue.Queue[tuple[protocol.Message, float]] = queue.Queue()

    def start(self) -> None:
        threading.Thread(target=self._capture_loop, name="capture", daemon=True).start()
        threading.Thread(target=self._translate_loop, name="translate", daemon=True).start()

    def _translate_loop(self) -> None:
        while True:
            msg, captured_at = self._pending.get()
            self.on_entry(process(msg, self.translator, captured_at))

    def _capture_loop(self) -> None:
        deduper = capture.Deduper()
        grid = origin = None
        next_window_check = 0.0
        connected = None
        while True:
            now = time.monotonic()
            if now >= next_window_check:
                try:
                    origin = capture.game_window_origin()
                except capture.GameWindowNotFound:
                    origin = None
                if connected is not (origin is not None):
                    connected = origin is not None
                    self.on_status("Conectado al juego." if connected
                                   else "No encuentro la ventana del juego. Esperando a que se abra...")
                next_window_check = now + WINDOW_REFRESH_SECONDS
            if origin is None:
                time.sleep(WINDOW_REFRESH_SECONDS)
                continue
            img = capture.grab(origin)
            if grid is None or not capture.calibration_ok(img, grid):
                grid = capture.find_grid(img)
            if grid is not None:
                msg = capture.read_message(img, grid)
                if msg is not None and deduper.is_new(msg.seq, now):
                    self._pending.put((msg, now))
            time.sleep(CAPTURE_INTERVAL_SECONDS)
