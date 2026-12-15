"""Pastes results into the addon receiver (phase 3 S4)."""
from __future__ import annotations

import collections
import threading
import time

from . import protocol

MIN_INTERVAL = 0.4     # seconds between pastes
MAX_AGE = 15.0         # results older than this are dropped (the addon forgets them too)
RESTORE_DELAY = 0.3    # let the game read the clipboard before restoring it


def payload_for(entry) -> str:
    """MSG with the translation, or DONE when there is nothing to show."""
    tr, msg = entry.translation, entry.message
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
        with self._lock:
            self._queue.append((payload_for(entry), now))

    def step(self, ready: bool, now: float) -> bool:
        """Pastes the next result if the receiver is ready and the game is active. Returns True if pasted."""
        with self._lock:
            while self._queue and now - self._queue[0][1] > MAX_AGE:
                self._queue.popleft()
            if not self._queue or not ready or now - self._last_paste < MIN_INTERVAL:
                return False
            if not self.platform.is_game_active():
                return False
            payload, _ = self._queue.popleft()
            self._last_paste = now
        previous = self.platform.clipboard_get()
        self.platform.clipboard_set(payload)
        self.platform.paste_and_enter()
        self.sleep(RESTORE_DELAY)
        self.platform.clipboard_set(previous if previous is not None else "")
        return True
