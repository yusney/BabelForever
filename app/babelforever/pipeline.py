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
READY_FRESH_SECONDS = 0.1   # and that capture is this recent
INJECT_INTERVAL_SECONDS = 0.05


@dataclass(frozen=True)
class Entry:
    message: protocol.Message | protocol.Reply
    translation: translate.Translation | None
    error: str | None
    latency_ms: int


def process(msg: protocol.Message | protocol.Reply, translator, captured_at: float, clock=time.monotonic) -> Entry:
    try:
        if isinstance(msg, protocol.Reply):
            result, error = translator.translate_reply(msg.text, msg.lang), None
        else:
            target = (msg.lang,) if msg.lang else ()
            result, error = translator.translate(msg.text, *target), None
    except translate.TranslationFailed as exc:
        result, error = None, str(exc)
    except Exception:  # noqa: BLE001 - keep the translate thread alive whatever happens
        result, error = None, "error inesperado al traducir"
    return Entry(msg, result, error, round((clock() - captured_at) * 1000))


def heading(msg: protocol.Message | protocol.Reply) -> str:
    """"[Susurro] Kara" for received messages, "[Tú → Kara]" for the player's replies."""
    if isinstance(msg, protocol.Reply):
        to = msg.target or protocol.label(msg.chat_type)
        return f"[Tú → {to}/{msg.lang}]" if msg.lang else f"[Tú → {to}]"
    return f"[{protocol.label(msg.chat_type)}] {msg.sender}"


def terminal_lines(entry: Entry) -> list[str]:
    msg, tr = entry.message, entry.translation
    head = heading(msg) + (" " if isinstance(msg, protocol.Reply) else ": ")
    if tr is not None and not tr.already_own:
        origin = "caché" if tr.cached else tr.engine
        return [head + tr.text, f"    original: {msg.text}  ({origin}, {entry.latency_ms} ms)"]
    if entry.error:
        return [head + msg.text, f"    sin traducir: {entry.error}"]
    return [head + msg.text]


def is_ready(last_frame_ready: bool, ready_seen_at: float, now: float) -> bool:
    """The receiver counts as ready only if the latest capture showed RDY and it is recent."""
    return last_frame_ready and now - ready_seen_at <= READY_FRESH_SECONDS


class Pipeline:
    """Capture thread finds messages; worker thread translates them in order."""

    def __init__(self, translator, on_entry: Callable[[Entry], None], on_status: Callable[[str], None],
                 injector=None):
        self.translator, self.on_entry, self.on_status, self.injector = translator, on_entry, on_status, injector
        self._pending: queue.Queue[tuple[protocol.Message, float]] = queue.Queue()
        self._ready_seen_at = float("-inf")
        self._last_frame_ready = False
        self.game_origin: tuple[int, int] | None = None  # game window position, refreshed every 2 s

    def start(self) -> None:
        threading.Thread(target=self._capture_loop, name="capture", daemon=True).start()
        threading.Thread(target=self._translate_loop, name="translate", daemon=True).start()
        if self.injector is not None:
            threading.Thread(target=self._inject_loop, name="inject", daemon=True).start()

    def _translate_loop(self) -> None:
        while True:
            msg, captured_at = self._pending.get()
            entry = process(msg, self.translator, captured_at)
            if self.injector is not None:
                self.injector.add(entry, time.monotonic())
            self.on_entry(entry)

    def _inject_loop(self) -> None:
        # Separate thread: a paste takes ~0.4 s and must never block capture (frames last 150 ms).
        while True:
            now = time.monotonic()
            try:
                self.injector.step(ready=is_ready(self._last_frame_ready, self._ready_seen_at, now), now=now)
            except Exception:  # noqa: BLE001 - a failed paste must not stop later ones
                self.on_status("No pude pegar una traducción en el juego; lo intento con la siguiente.")
            time.sleep(INJECT_INTERVAL_SECONDS)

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
                self.game_origin = origin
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
            frame = capture.read_frame(img, grid) if grid is not None else None
            # Readiness follows the latest capture only: a stale RDY must never allow a paste.
            self._last_frame_ready = isinstance(frame, protocol.Ready)
            if self._last_frame_ready:
                self._ready_seen_at = now
            elif frame is not None and deduper.is_new(frame.seq, now):
                self._pending.put((frame, now))
            time.sleep(CAPTURE_INTERVAL_SECONDS)
