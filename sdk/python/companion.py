"""The game's side of the Retro Companion link, for games written in Python (3.8+, standard library only).
MIT licence, see sdk/README.md.

    from companion import Companion
    rc = Companion("my_game.earned.json")      # where to remember what was earned; leave it out to remember nothing
    rc.unlock("first_light")

Started without the companion, every call does nothing but remember. Nothing here blocks the game: the
messages go out from a thread of their own. Call close() before the game ends, so that the last ones arrive.
"""
import json
import os
import queue
import threading
import urllib.error
import urllib.request


class Companion:
    def __init__(self, path=None, version=""):
        self.path, self.active, self.refused = path, False, []
        self.earned, self.steps = [], []
        try:
            with open(path, encoding="utf-8") as fh:
                d = json.load(fh)
            self.earned, self.steps = list(d.get("earned", [])), list(d.get("steps", []))
        except (OSError, TypeError, ValueError, AttributeError):
            pass
        self.link = os.environ.get("RC_LINK", "")
        self.q = queue.Queue(200)
        if self.link:
            self._send({"type": "hello", "version": version, "earned": self.earned[:], "steps": self.steps[:]})
            self.thread = threading.Thread(target=self._work, daemon=True)
            self.thread.start()

    def unlock(self, id):
        """An achievement is earned."""
        self._once(self.earned, id, "achievement")

    def progress(self, id, value):
        """How far a counted achievement is."""
        self._send({"type": "achievement", "id": id, "value": int(value)})

    def step(self, id):
        """A step of the walkthrough is done."""
        self._once(self.steps, id, "step")

    def display(self, view, summary=""):
        """What the overlay shows, and the one line in the library."""
        self._send({"type": "show", "view": view, "summary": summary})

    def note(self, text):
        self._send({"type": "log", "text": text})

    def saved(self, text=""):
        self._send({"type": "save", "text": text})

    def paused(self, on):
        self._send({"type": "pause", "on": bool(on)})

    def finished(self):
        self._send({"type": "finished"})

    def close(self, wait=2.0):
        """Send what is still waiting, for at most `wait` seconds."""
        if self.link:
            try:
                self.q.put_nowait(None)
            except queue.Full:
                return
            self.thread.join(wait)

    def _once(self, have, id, kind):
        if id in have:
            return
        have.append(id)
        if self.path:
            try:
                with open(self.path, "w", encoding="utf-8") as fh:
                    json.dump({"earned": self.earned, "steps": self.steps}, fh)
            except OSError:
                pass
        self._send({"type": kind, "id": id})

    def _send(self, message):
        if self.link:
            try:
                self.q.put_nowait(message)
            except queue.Full:
                pass

    def _work(self):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # never through a proxy
        misses = 0
        while misses < 3:
            m = self.q.get()
            if m is None:
                return
            req = urllib.request.Request(self.link + "/rc/event", json.dumps(m).encode("utf-8"),
                                         {"Content-Type": "application/json"})
            try:
                opener.open(req, timeout=5).close()
                self.active, misses = True, 0
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    misses += 1
                else:                                   # the text says what is wrong with the message
                    self.refused.append(exc.read().decode("utf-8", "replace"))
            except OSError:
                misses += 1
        self.link, self.active = "", False
