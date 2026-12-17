"""Pastes results into the addon receiver (phase 3 S4)."""
from __future__ import annotations

import collections
import threading
import time

from . import protocol

MIN_INTERVAL = 0.4     # seconds between pastes
MAX_AGE = 12.0         # seconds since capture; the addon forgets ids after 15 s
RESTORE_DELAY = 0.3    # let the game read the clipboard before restoring it


def payload_for(entry) -> str:
    """MSG with the translation, SEND for a reply, or DONE when there is nothing to show or send."""
    tr, msg = entry.translation, entry.message
    if isinstance(msg, protocol.Reply):
        if entry.error:
            return protocol.build_done_payload(msg.seq)
        text = " ".join((msg.text if tr is None or tr.already_own else tr.text).split())
        if not text:
            return protocol.build_done_payload(msg.seq)
        return protocol.build_send_payload(msg.seq, text)
    if tr is None or tr.already_own:
        return protocol.build_done_payload(msg.seq)
    # One line only: an Enter inside the text would submit the receiver early.
    text = " ".join(tr.text.split())
    return protocol.build_msg_payload(msg.seq, msg.chat_type, msg.sender, text)


class Injector:
    def __init__(self, platform, sleep=time.sleep):
        self.platform, self.sleep = platform, sleep
        self._queue: collections.deque[tuple[str, float]] = collections.deque()
        self._lock = threading.Lock()
        self._last_paste = float("-inf")

    def add(self, entry, now: float) -> None:
        """`now` is when the result is ready; its age counts from the capture of the message."""
        if not isinstance(entry.message, protocol.Reply):
            return  # incoming messages are shown as subtitles; only replies go back to the game
        captured_at = now - entry.latency_ms / 1000
        with self._lock:
            self._queue.append((payload_for(entry), captured_at))

    def _next(self, ready: bool, now: float) -> str | None:
        with self._lock:
            while self._queue and now - self._queue[0][1] > MAX_AGE:
                self._queue.popleft()
            if not self._queue or not ready or now - self._last_paste < MIN_INTERVAL:
                return None
            return self._queue[0][0]

    def step(self, ready: bool, now: float) -> bool:
        """Pastes the next result if the receiver is ready and the game is active. Returns True if pasted.

        Only Ctrl+V is sent, never Enter: the addon reads the paste as it lands, so a paste that misses
        the receiver can never be submitted to a chat channel.
        """
        payload = self._next(ready, now)
        if payload is None or not self.platform.is_game_active():  # subprocess calls stay outside the lock
            return False
        with self._lock:
            if not self._queue or self._queue[0][0] != payload:
                return False
            self._queue.popleft()
            self._last_paste = now
        previous = self.platform.clipboard_get()
        self.platform.clipboard_set(payload)
        pasted = self.platform.paste_if_game_active()
        self.sleep(RESTORE_DELAY)
        self.platform.clipboard_set(previous if previous is not None else "")
        if not pasted:
            with self._lock:
                self._queue.appendleft((payload, now))
        return pasted
