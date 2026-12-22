"""Tkinter status window (S6). Everything visible is in Spanish."""
from __future__ import annotations

import queue
import time
import tkinter as tk

from . import config, overlay, pipeline, protocol

BG, FG, DIM, ERR = "#1e1e24", "#ececec", "#8a8a96", "#ff7b72"
MAX_LINES = 2000


def run(translator, engine_names: list[str], notice: str | None = None, injector=None,
        subtitles: bool = True) -> None:
    root = tk.Tk()
    root.title("BabelForever")
    root.geometry("560x420")
    root.configure(bg=BG)

    # Pack the bottom bars first: otherwise the Text's requested height pushes them out of the window.
    usage = tk.Label(root, anchor="w", justify="left", bg="#15151a", fg=DIM, padx=10, pady=4,
                     font=("TkDefaultFont", 9))
    usage.bind("<Configure>", lambda e: usage.configure(wraplength=max(1, e.width - 20)))
    usage.pack(fill="x", side="bottom")
    status = tk.Label(root, anchor="w", bg="#15151a", fg=DIM, padx=10, pady=4,
                      text="Motores: " + (", ".join(engine_names) or "ninguno"))
    status.pack(fill="x", side="bottom")

    log = tk.Text(root, wrap="word", bg=BG, fg=FG, insertbackground=FG, relief="flat", padx=10, pady=8,
                  font=("TkDefaultFont", 11), state="disabled", height=1)
    log.tag_configure("head", foreground=DIM, font=("TkDefaultFont", 9))
    log.tag_configure("main", foreground=FG, font=("TkDefaultFont", 12, "bold"))
    log.tag_configure("orig", foreground=DIM, font=("TkDefaultFont", 10, "italic"))
    log.tag_configure("err", foreground=ERR, font=("TkDefaultFont", 10))
    log.pack(fill="both", expand=True)

    def append(parts: list[tuple[str, str]]) -> None:
        log.configure(state="normal")
        for text, tag in parts:
            log.insert("end", text, tag)
        if int(log.index("end-1c").split(".")[0]) > MAX_LINES:
            log.delete("1.0", "200.0")
        log.configure(state="disabled")
        log.see("end")

    def show_entry(entry: pipeline.Entry) -> None:
        msg, tr = entry.message, entry.translation
        head = f"{time.strftime('%H:%M:%S')}  {pipeline.heading(msg)}\n"
        if tr is not None and not tr.already_own:
            origin = "caché" if tr.cached else tr.engine
            append([(head, "head"), (tr.text + "\n", "main"), (f"{msg.text}\n\n", "orig")])
            status.configure(text=f"Motor: {origin} · {entry.latency_ms} ms", fg=DIM)
        else:
            parts = [(head, "head"), (msg.text + "\n", "main")]
            if entry.error:
                parts.append((f"Sin traducir: {entry.error}\n", "err"))
                status.configure(text=f"Último error: {entry.error}", fg=ERR)
            append(parts + [("\n", "head")])

    subs = overlay.Subtitles()
    strip = overlay.Strip(root, config.default_path().parent / "subtitulos-juego",
                          on_close=subs.dismiss, on_history=subs.toggle_history,
                          on_clear=subs.clear_history) if subtitles else None

    events: queue.Queue = queue.Queue()
    pipe = pipeline.Pipeline(translator, on_entry=lambda e: events.put(("entry", e)),
                             on_status=lambda s: events.put(("status", s)), injector=injector)

    def poll() -> None:
        while True:
            try:
                kind, value = events.get_nowait()
            except queue.Empty:
                break
            if kind == "entry":
                show_entry(value)
                subs.add(value)
            else:
                append([(value + "\n\n", "head")])
        usage.configure(text=overlay.usage_text(translator.usage_by_model()))
        if strip is not None:
            strip.show(subs.visible(), pipe.game_origin, footer=overlay.remaining_text(translator.remaining_today()),
                       history=subs.history_on, tab=subs.has_history())
        root.after(100, poll)

    if notice:
        append([(notice + "\n\n", "err")])
    pipe.start()
    poll()
    root.mainloop()
