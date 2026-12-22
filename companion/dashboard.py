"""The library: every supported game in one place, with launch, progress, play time and the
walkthrough. It also owns the RetroArch polling loop and opens the overlay when a known game is
running.

This is the program's core, without any window code: the windows are HTML pages (companion/web,
shown by webui.py). The library page asks for model() and calls the methods of webui.LibraryApi;
all of them run under self.lock, as does tick(), the core's heartbeat on its own thread."""
import base64
import hashlib
import json
import os
import queue
import sys
import threading
import time
import webbrowser

from . import APP_NAME, SUPPORT_URL, VERSION, retroarch as ra
from . import avatars
from . import covers
from . import discord
from . import png
from . import sharepic
from . import sound
from . import update
from . import moby
from .account import Account, AccountError
from .achievements import Achievements
from .merge import merge_into, snapshot
from .news import NEWS
from .overlay import Overlay
from .profile import (Profile, SHOP, SHOWCASE, GRADES, KINDS, ONE_OF, badges, game_items, grade, level_floor,
                      milestone_figures)
from .plugin import Progress
from .store import Store
from . import theme as T

HOTKEYS = {0x27: "next", 0x25: "prev", 0x44: "done", 0x48: "hide", 0x41: "auto", 0x4C: "loc",
           0x4D: "map", 0x53: "self", 0x5A: "zoom", 0x43: "compact", 0x46: "atlas"}


RARITY_FROM = 5                   # how many players a game needs before "x % of players" means anything
LOG_KEEP = 300                    # log lines kept per game (this computer only, not synced)
HOTKEY_APPS = ("retroarch",)      # program names (lowercase, start of the file name) the hotkeys work in
TICK = 0.15                       # seconds between two beats of the core


def foreground_program():
    """File name (lowercase) of the program owning the active window on Windows.
    "" if there is no active window, None if the name cannot be read."""
    import ctypes
    from ctypes import wintypes
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                    ctypes.POINTER(wintypes.DWORD))
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ""
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == os.getpid():
        return os.path.basename(sys.executable).lower()
    h = kernel32.OpenProcess(0x1000, False, pid.value)       # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buf))
        if not kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return None
        return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(h)


def hotkeys_wanted(overlay_open, program):
    """The Ctrl+Shift keys are taken from the system only while they can mean something:
    an overlay is open and the emulator is the active window. Everywhere else they stay with
    the program the user is working in (Ctrl+Shift+S and friends keep working there)."""
    return bool(overlay_open and program and program.startswith(HOTKEY_APPS))


def hotkey_thread(q, overlay_open, stop):
    """Global overlay hotkeys on Windows (Ctrl+Shift+key). Does nothing elsewhere.
    overlay_open: callable, True while an overlay window exists."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        ids = {i: act for i, (vk, act) in enumerate(HOTKEYS.items(), 1)}
        vks = {i: vk for i, (vk, act) in enumerate(HOTKEYS.items(), 1)}
        held = False
        msg = wintypes.MSG()
        while not stop.is_set():
            want = hotkeys_wanted(overlay_open(), foreground_program() if overlay_open() else "")
            if want and not held:
                for i, vk in vks.items():
                    user32.RegisterHotKey(None, i, 0x0002 | 0x0004 | 0x4000, vk)   # CTRL | SHIFT | NOREPEAT
            elif held and not want:
                for i in vks:
                    user32.UnregisterHotKey(None, i)
            held = want
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):          # PM_REMOVE
                if msg.message == 0x0312 and msg.wParam in ids and held:
                    q.put(("key", ids[msg.wParam]))
            stop.wait(0.05)
    except Exception:
        pass


def fmt_time(sec):
    sec = int(sec or 0)
    if sec < 60:
        return "0 min" if sec == 0 else "under 1 min"
    h, m = sec // 3600, (sec % 3600) // 60
    return "%d h %02d min" % (h, m) if h else "%d min" % m


def fmt_when(ts):
    if not ts:
        return "never"
    lt, now = time.localtime(ts), time.localtime()
    if (lt.tm_year, lt.tm_yday) == (now.tm_year, now.tm_yday):
        return time.strftime("today %H:%M", lt)
    return time.strftime("%Y-%m-%d", lt)


def data_url(raw, kind="image/png"):
    return "data:%s;base64,%s" % (kind, base64.b64encode(raw).decode("ascii"))


def pixels_png(rows, palette):
    """A picture with one pixel per character of rows."""
    w, h = len(rows[0]), len(rows)
    rgb = {c: bytes.fromhex((v or "#000000")[1:7]) for c, v in palette.items()}
    black = b"\0\0\0"
    return png.write((w, h, b"".join(rgb.get(ch, black) for row in rows for ch in row)))


LAYOUTS = {"docked": "Game at the left in a window as wide as its picture, the overlay beside it",
           "window": "Game in a borderless window over the screen, the overlay on top of it",
           "fullscreen": "RetroArch keeps its own window or fullscreen, the overlay on top of it"}


class App:
    def __init__(self, store=None, port=None, shell=None):
        from games import load_plugins
        self.shell = shell          # webui.Shell; None when nothing is shown (tests)
        self.lock = threading.RLock()
        self.store = store or (Store(os.environ["RC_STORE"]) if os.environ.get("RC_STORE") else Store())
        self.port = port or int(os.environ.get("RETROARCH_PORT", ra.DEFAULT_PORT))
        self.host = os.environ.get("RETROARCH_HOST", "127.0.0.1")
        self.plugins, self.plugin_errors = load_plugins()
        self.by_id = {p.id: p for p in self.plugins}
        for p in self.plugins:                   # tables read earlier, or a ROM chosen before tables were read
            rom = self.store.game(p.id).get("rom")
            if p.wants_rom() and rom and os.path.isfile(rom):
                try:
                    p.prepare(rom)
                except Exception:
                    pass
        self.progress = {p.id: Progress(p, self.store.game(p.id), self.mark_dirty) for p in self.plugins}
        self.ach = {p.id: Achievements(p, self.store.game(p.id), self.mark_dirty) for p in self.plugins}
        self.profile = Profile(self.store.data["profile"], self.ach, self.store.save)
        self.profile.extra = [i for p in self.plugins for i in game_items(p)]
        T.apply(self.profile.theme())
        self.account = Account(self.store.settings)
        self._sync_busy = False
        self._unsynced = False      # something changed since the last successful sync
        self._last_sync = 0.0
        self._undo_check = 0.0
        self._moby_busy = False
        self._moby_err = ""
        self._saves = {}            # game id -> (looked up at, what RetroArch has saved for it)
        self._last_save = {}        # game id -> (newest save state, battery save time) seen last
        self._battery = {}          # game id -> (battery file, its time) looked into last
        self._ra_exe = ra.find_install()
        self._update = None         # a newer release, once the check has found one
        self._upd_busy = ""         # "check" or "install" while one of them runs
        self._upd_error = ""
        self._upd_progress = ""
        update.cleanup()            # what an earlier update left behind
        self._rarity = None         # what the server counted: {"players": {game: n}, "ach": {game: {id: n}}}
        self._share_pic = None      # the share picture last drawn
        self._cmd = None            # a RetroArch connection of the core, for commands without a reply
        self._images = {}           # image key -> data URL, for the page
        self._sent = None           # the model last handed to the page
        self._form_mode = None      # the account form waiting for an answer
        self._form_email = ""
        self.timers = []            # [(when, fn)]: things to do a little later, on the core's thread
        self.presence = discord.Presence(self.store.settings.get("discord_app") or discord.APP_ID)
        self._since = (None, 0.0)   # (game shown on Discord, since when)
        self.sel = self.plugins[0]
        self.q = queue.Queue()
        self.stop = threading.Event()
        self.forced = None          # plugin id attached by hand (Play / Overlay button)
        self.dismissed = None       # plugin id whose overlay the user closed during this run of the game
        self.overlay = None
        self.overlay_pid = None
        self.status = None          # last GET_STATUS
        self.live_pid = None        # plugin id of the running game
        self.live_conn = "offline"
        self.last_frame = 0.0
        self._prev = {}             # game id -> the state before the latest one, for the plugin's events()
        self.dirty = False
        self.last_save = time.time()
        self.message = ""
        self.tab = "walk"

    # ------------------------------------------------------------------ running
    def boot(self):
        """Called once the windows can be made: the threads start here."""
        threading.Thread(target=self.net_loop, daemon=True).start()
        threading.Thread(target=hotkey_thread, args=(self.q, lambda: self.overlay is not None, self.stop),
                         daemon=True).start()
        threading.Thread(target=self.core_loop, daemon=True).start()
        if self.store.settings.get("update_check", True):
            self.later(2.5, self.check_update)
        self.later(1.5, self.sync)
        self.later(3.0, self.load_covers)
        self.later(3.5, lambda: self.net("rarity", "GET", "/api/rarity"))

    def core_loop(self):
        while not self.stop.is_set():
            with self.lock:
                try:
                    self.tick()
                except Exception as exc:            # one bad beat must not stop the program
                    sys.stderr.write("tick: %r\n" % (exc,))
            if self.shell is not None:
                self.shell.keep_on_top()
            self.stop.wait(TICK)

    def later(self, secs, fn):
        self.timers.append((time.time() + secs, fn))

    def mark_dirty(self):
        self.dirty = True

    # ------------------------------------------------------------------ the library page
    def image(self, key):
        """The data URL of a picture the page names in the model: box/<game>, snap/<game>, title/<game>,
        banner/<game>, avatar/<n> or avatar/own. '' when there is none."""
        if key in self._images:
            return self._images[key]
        kind, _, rest = key.partition("/")
        gid = rest.split("/")[0]
        url = ""
        try:
            if kind == "box" and covers.path(gid):
                with open(covers.path(gid), "rb") as fh:
                    url = data_url(fh.read())
            elif kind in ("snap", "title") and covers.art_path(gid, kind):
                with open(covers.art_path(gid, kind), "rb") as fh:
                    url = data_url(fh.read())
            elif kind == "banner" and gid in self.by_id:
                b = self.by_id[gid].banner()
                if b:
                    url = data_url(pixels_png(b["rows"], b["palette"]))
            elif kind == "avatar":
                raw, mime = avatars.picture(self.store.settings.get("avatar") if gid == "own" else {"id": int(gid)})
                url = data_url(raw, mime) if raw else ""
            elif kind == "bg":
                pid, _, bid = rest.partition("/")
                p = self.by_id.get(pid)
                pic = p.background(bid) if p else None
                url = data_url(pixels_png(pic["rows"], pic["palette"])) if pic else ""
            elif kind == "gameav":
                pid, _, n = rest.partition("/")
                pic = avatars.game_picture(self.by_id.get(pid), n.split("/")[0])
                url = data_url(pic) if pic else ""
        except (OSError, ValueError, KeyError):
            url = ""
        if url:
            self._images[key] = url
        return url

    def img_key(self, kind, gid):
        """A key that changes when the picture behind it changes."""
        if kind == "box":
            f = covers.path(gid) if self.store.settings.get("covers", True) else ""
        elif kind in ("snap", "title"):
            f = covers.art_path(gid, kind) if self.store.settings.get("covers", True) else ""
        else:
            f = ""
        if not f:
            return ""
        try:
            return "%s/%s/%d" % (kind, gid, int(os.path.getmtime(f)))
        except OSError:
            return ""

    def avatar_key(self):
        s = self.store.settings.get("avatar")
        if avatars.setting_ok(s) and "file" in s:
            try:
                return "avatar/own/%d" % int(os.path.getmtime(s["file"]))
            except OSError:
                return "avatar/0"
        if avatars.setting_ok(s) and "game" in s:
            return "gameav/%s/%s" % (s["game"], s["pic"])
        return "avatar/%d" % (s["id"] if avatars.setting_ok(s) and "id" in s else 0)

    def conn_text(self):
        st = self.status
        if st is None:
            return "RetroArch is not running, or its Network Commands are off", "muted"
        if st["state"] == "CONTENTLESS":
            return "RetroArch is connected, no game loaded", "muted"
        if self.live_pid:
            return "%s is %s" % (self.by_id[self.live_pid].title, st["state"].lower()), "pos"
        return "RetroArch is running “%s”, which has no plugin yet" % st["name"], "muted"

    def model(self):
        """Everything the library page shows, as one JSON-able dict."""
        p, pf = self.sel, self.profile
        gs = self.store.game(p.id)
        pr, ach = self.progress[p.id], self.ach[p.id]
        saves = self.saves_of(p.id)
        games = []
        for q in self.plugins:
            n = self.progress[q.id].done_count()
            games.append({"id": q.id, "title": q.title, "system": q.system, "accent": q.accent,
                          "pct": round(100.0 * n / max(1, len(q.steps))), "finished": self.beaten(q.id) is not None,
                          "running": self.live_pid == q.id, "box": self.img_key("box", q.id)})
        conn, tone = self.conn_text()
        newest = saves["states"][0] if saves["states"] else None
        beaten = self.beaten(p.id)
        cur = pr.current()
        steps, last_ch = [], None
        for i, s in enumerate(p.steps):
            d = pr.is_done(i)
            steps.append({"i": i, "ch": s.get("ch") if s.get("ch") != last_ch else None, "title": s["title"],
                          "done": d, "cur": i == cur and not d,
                          "lines": list(s["lines"]) if (i == cur or not d) else []})
            last_ch = s.get("ch")
        shown = {a["id"] for gid, a in pf.showcase() if gid == p.id}
        achs, last = [], None
        for a in ach.items:
            when = ach.unlocked.get(a["id"])
            hidden = a.get("secret") and not when
            prog = ach.progress.get(a["id"])
            achs.append({"id": a["id"], "group": a["group"] if a["group"] != last else None, "points": a["points"],
                         "grade": grade(a["points"]), "title": "Hidden achievement" if hidden else a["title"],
                         "text": "Keep playing to find it" if hidden else a["text"], "when": when,
                         "date": time.strftime("%Y-%m-%d", time.localtime(when)) if when else "",
                         "prog": list(prog) if prog and not hidden and not when else None,
                         "rare": self.rarity_text(p.id, a["id"]).lstrip(" ·"), "shown": a["id"] in shown,
                         "got": sum(1 for x in ach.items if x["group"] == a["group"] and x["id"] in ach.unlocked)
                         if a["group"] != last else 0,
                         "of": sum(1 for x in ach.items if x["group"] == a["group"]) if a["group"] != last else 0})
            last = a["group"]
        info = gs.get("moby")
        about = None
        if info:
            about = {"facts": [[k, v] for k, v in (
                ("Released", info.get("released")), ("Genres", ", ".join(info.get("genres") or ())),
                ("Developed by", ", ".join(info.get("developers") or ())),
                ("Published by", ", ".join(info.get("publishers") or ())),
                ("Also on", ", ".join(x for x in info.get("platforms") or () if x.casefold() != p.system.casefold())),
                ("MobyScore", ("%.1f out of 10" % info["score"]) if info.get("score") else "")) if v],
                "text": info.get("description") or "", "url": info.get("url") or ""}
        moby_note = ("Asking MobyGames about %s" % p.title if self._moby_busy else self._moby_err or (
            "" if info else "Game information comes from MobyGames. Add your MobyGames API key in Settings "
                            "and this page fills in by itself" if not (self.store.settings.get("moby_key") or "").strip()
            else "Nothing loaded yet"))
        rom = gs.get("rom")
        into, span = pf.level_progress()
        acc = self.account.s
        b = p.banner()
        return {
            "version": VERSION, "theme": pf.theme(), "conn": conn, "tone": tone, "games": games, "sel": p.id,
            "update": self._update["version"] if self._update else "",
            "profile": {"level": pf.level(), "title": pf.title(), "balance": pf.balance(), "earned": pf.earned(),
                        "bar": into / float(span), "trophies": self.trophy_line(), "playtime": fmt_time(self.total_playtime()),
                        "who": ("Signed in as %s%s" % (acc.get("name", ""), " · rank %d" % acc["rank"] if acc.get("rank") else "")
                                if self.account.signed_in else "Not signed in: trophies stay on this computer"),
                        "avatar": self.avatar_key(), "frame": T.TROPHY.get(pf.choice("frame")) or ""},
            "page": {
                "id": p.id, "title": p.title, "sub": " · ".join(str(x) for x in (p.system, p.year, p.publisher) if x),
                "blurb": p.blurb, "accent": p.accent, "box": self.img_key("box", p.id),
                "snap": self.img_key("snap", p.id), "titlepic": self.img_key("title", p.id),
                "banner": ("banner/%s/%s" % (p.id, hashlib.sha1(repr(b["rows"][:3]).encode()).hexdigest()[:8])) if b else "",
                "banner_y": (b or {}).get("y0", 0),
                "running": self.live_pid == p.id, "overlay": self.overlay_pid == p.id,
                "finished": None if beaten is None else ("Finished" + (
                    " " + fmt_when(beaten["when"]) if beaten.get("when") else "") + (
                    " in %s" % fmt_time(beaten["time"]) if beaten.get("time") else "")),
                "progress": [pr.done_count(), len(p.steps)], "ach": [ach.count(), len(ach.items)],
                "points": [ach.points(), ach.total_points()],
                "playtime": fmt_time(gs.get("playtime")), "time_notes": self.time_notes(p.id),
                "last": fmt_when(gs.get("last_played")),
                "save": "None yet" if not newest else ("Auto save" if newest[0] == "auto" else "Slot %d" % newest[0]),
                "save_notes": ([fmt_when(newest[1])] if newest else ["No save state of RetroArch"])
                + (["in the game: %s" % fmt_when(saves["battery"])] if saves["battery"] else []),
                "seen": gs.get("summary") or "",
                "message": self.message.lstrip("!"), "error": self.message.startswith("!"),
                "note": p.data_status() or ("ROM: " + rom if rom else "No ROM chosen yet, Play will ask for it. "
                                                                       "A game started in RetroArch by hand is detected too"),
                "steps": steps, "cur": cur, "achs": achs, "about": about, "moby_note": moby_note,
                "share": sharepic.available(),
            },
        }

    def push(self):
        """Hand the page the model when it has changed."""
        if self.shell is None:
            return
        m = json.dumps(self.model(), default=str)
        if m != self._sent:
            self._sent = m
            self.shell.main.call_raw("RC.model(%s)" % m)

    def event(self, tag, data=None):
        if self.shell is not None:
            self.shell.main.call("RC.event", tag, data)

    def select(self, pid):
        if pid in self.by_id:
            self.sel = self.by_id[pid]
            self.message = ""
            if self.tab == "about":
                self.load_moby()

    def show_tab(self, key):
        self.tab = key
        if key == "about":
            self.load_moby()

    # -- play time and saves -------------------------------------------------------------
    def beaten(self, pid):
        """{"when", "time"} of the first time the game was finished, {} when only the fact is known (it was
        finished before this was recorded, or ticked off by hand), None when it was not. It stays when an
        older save is loaded and the walkthrough goes back with it."""
        b = self.store.game(pid).get("beaten")
        if b:
            return b
        p, pr = self.by_id[pid], self.progress[pid]
        last = p.final_step or (p.steps[-1]["id"] if p.steps else None)
        return {} if last in pr.auto or last in pr.manual else None

    def game_saved(self, pid, path, when):
        """When the player last saved inside the game, None if that is not known. The file's own time is not
        it: RetroArch writes the file again every few seconds while the game uses that memory for its own
        work. So the plugin picks out the saved games, and the time counts only when those have changed."""
        gs = self.store.game(pid)
        hit = self._battery.get(pid)
        if hit != (path, when):
            self._battery[pid] = (path, when)
            part = b""
            if path:
                with open(path, "rb") as fh:
                    part = self.by_id[pid].battery_part(fh.read(1 << 20))
            if part is None:
                gs.pop("battery", None)
                return when
            mark = hashlib.sha1(part).hexdigest() if part else ""
            was = gs.get("battery")
            if was is None or was.get("mark") != mark:          # the first look cannot tell when it was saved
                gs["battery"] = {"mark": mark, "when": when if was is not None and mark else None}
                self.dirty = True
        return gs["battery"]["when"] if gs.get("battery") else when

    def total_playtime(self):
        return sum(g.get("playtime", 0) for g in self.store.data["games"].values() if isinstance(g, dict))

    def time_notes(self, pid):
        """What else there is to say about a game's play time: the time it was beaten in, the adventure in hand."""
        gs, out = self.store.game(pid), []
        if (gs.get("beaten") or {}).get("time"):
            out.append("beaten in %s" % fmt_time(gs["beaten"]["time"]))
        try:
            run = self.by_id[pid].playthrough(gs.get("ach_memo") or {})
        except Exception:
            run = None
        if run:
            out.append("this adventure %s" % fmt_time(run))
        return out

    @staticmethod
    def save_text(states):
        if not states:
            return ""
        slot, when = states[0]
        return "%s · %s" % ("Auto save" if slot == "auto" else "Slot %d" % slot, fmt_when(when))

    def saves_of(self, pid):
        """RetroArch's save states and battery save of a game, looked up at most every two seconds."""
        now = time.time()
        hit = self._saves.get(pid)
        if hit and now - hit[0] < 2.0:
            return hit[1]
        gs = self.store.game(pid)
        rom = gs.get("rom") or ""
        st = self.status
        name = st["name"] if (st and self.live_pid == pid and st.get("name")) else os.path.splitext(os.path.basename(rom))[0]
        try:
            exe = self.store.settings.get("retroarch") or self._ra_exe
            found = ra.save_files(exe, name, rom) if exe else {"states": [], "battery": None}
            if exe and name:
                found["battery"] = self.game_saved(pid, found["battery_file"], found["battery"])
        except Exception:                       # a folder that cannot be read must not stop the library
            found = {"states": [], "battery": None}
        self._saves[pid] = (now, found)
        return found

    def watch_saves(self):
        """While a game runs: note a new save in its log and keep the overlay's lines up to date."""
        pid = self.live_pid
        if not pid:
            return
        gs, found = self.store.game(pid), self.saves_of(pid)
        newest = (found["states"][0] if found["states"] else None, found["battery"])
        was = self._last_save.get(pid)
        self._last_save[pid] = newest
        if was is not None and was != newest:
            log, now = gs.setdefault("log", []), time.time()
            if newest[0] and newest[0] != was[0]:
                slot = newest[0][0]
                log.append([now, "Saved a state: %s" % ("auto save" if slot == "auto" else "slot %d" % slot)])
            if newest[1] and newest[1] != was[1]:
                log.append([now, "Saved in the game"])
            del log[:-LOG_KEEP]
            self.dirty = True
        if self.overlay and self.overlay_pid == pid:
            lines = ["Play time %s%s · all games %s" % (
                fmt_time(gs.get("playtime")), "".join(" · " + n for n in self.time_notes(pid)), fmt_time(self.total_playtime()))]
            short = ""
            if found["states"]:
                short = "Last save state: %s" % self.save_text(found["states"][:1]).lower().replace(" · ", ", ")
                lines.append(short)
            if found["battery"]:
                lines.append("Last in-game save: %s" % fmt_when(found["battery"]))
            self.overlay.set_info(lines, short or (lines[-1] if found["battery"] else ""))

    def trophy_line(self):
        t = self.profile.trophies()
        return " · ".join("%d %s" % (t[g], g) for g in reversed(GRADES) if t[g]) or "No trophies yet"

    # ------------------------------------------------------------------ MobyGames
    def load_moby(self, force=False):
        """Fetch the selected game's MobyGames entry in the background, unless a fresh one is cached."""
        p = self.sel
        key = (self.store.settings.get("moby_key") or "").strip()
        info = self.store.game(p.id).get("moby")
        fresh = info and time.time() - info.get("fetched", 0) < moby.MAX_AGE
        if not key or self._moby_busy or (fresh and not force):
            return
        self._moby_busy, self._moby_err = True, ""

        def work():
            try:
                self.q.put(("moby", p.id, moby.fetch(key, p.title, p.system, p.moby_id), ""))
            except moby.MobyError as exc:
                self.q.put(("moby", p.id, None, str(exc)))
            except Exception as exc:                      # never leave the busy flag stuck
                self.q.put(("moby", p.id, None, "MobyGames lookup failed (%s)" % exc))

        threading.Thread(target=work, daemon=True).start()

    def on_moby(self, pid, info, err):
        self._moby_busy, self._moby_err = False, err
        if info:
            self.store.game(pid)["moby"] = info
            self.store.save()

    # ------------------------------------------------------------------ pictures from libretro
    def load_covers(self):
        """Fetch the box art, title screens and pictures of play that are missing, one after the other."""
        if not self.store.settings.get("covers", True):
            return
        exe = self.store.settings.get("retroarch") or self._ra_exe
        todo = [(p, k) for p in self.plugins if p.cover for k in ("box", "snap", "title")
                if not (covers.path(p.id) if k == "box" else covers.art_path(p.id, k))]

        def work():
            for p, k in todo:
                try:
                    covers.fetch(p, exe) if k == "box" else covers.fetch_art(p, k, exe)
                    self.q.put(("cover", p.id))
                except Exception:               # no net, no such picture: the page shows what it has
                    pass
        if todo:
            threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------ share picture
    def share_facts(self, p):
        """What the share picture says about a game, see sharepic.draw()."""
        gs, ach, pr, pf = self.store.game(p.id), self.ach[p.id], self.progress[p.id], self.profile
        b = self.beaten(p.id)
        if b is None:
            head = "Step %d of %d" % (min(len(p.steps), pr.current() + 1), len(p.steps))
        elif b.get("when"):
            lt = time.localtime(b["when"])
            head = "Finished on %d %s" % (lt.tm_mday, time.strftime("%B %Y", lt))
        else:
            head = "Finished"
        best = sorted((a for a in ach.items if a["id"] in ach.unlocked), key=lambda a: (-a["points"], -ach.unlocked[a["id"]]))
        figs = [("Play time", fmt_time((b or {}).get("time") or gs.get("playtime"))),
                ("Achievements", "%d / %d" % (ach.count(), len(ach.items))), ("Points", "{:,}".format(ach.points()))]
        pic, face = None, self.store.settings.get("avatar")
        try:
            f = covers.path(p.id) if self.store.settings.get("covers", True) else ""
            if f:
                with open(f, "rb") as fh:
                    pic = png.read(fh.read())
        except (OSError, ValueError):
            pass
        return dict(title=p.title, head=head, beaten=b is not None, figures=figs,
                    trophies=[(grade(a["points"]), a["title"]) for a in best[:3]],
                    player=self.account.s.get("name", "") if self.account.signed_in else "A player of Retro Companion",
                    level="Level %d · %s" % (pf.level(), pf.title()),
                    portrait=self.avatar_grid(),
                    banner=p.banner(), cover=pic, accent=p.accent, site="Retro Companion · retro.dieergames.hu")

    def share(self):
        """A picture of this game's progress to post anywhere. Nothing leaves the computer from here."""
        try:
            self._share_pic = sharepic.draw(self.share_facts(self.sel))
        except Exception as exc:
            return {"error": "The picture could not be drawn (%s)" % exc}
        return {"img": data_url(png.write(self._share_pic)), "name": "%s - Retro Companion.png" % self.sel.title}

    def share_copy(self):
        if not self._share_pic:
            return False
        return sharepic.to_clipboard(self._share_pic)

    def share_save(self, path):
        try:
            with open(path, "wb") as fh:
                fh.write(png.write(self._share_pic))
            return "Saved as " + path
        except (OSError, TypeError) as exc:
            return "!Could not save the picture (%s)" % exc

    # ------------------------------------------------------------------ profile and shop
    def milestones(self):
        pf = self.profile
        return badges(milestone_figures(pf.earned(), pf.trophies(), self.store.data["games"]))

    def set_public(self, on):
        self.net("public", "POST", "/api/public", {"on": on})

    def profile_page(self):
        pf, acc = self.profile, self.account
        marks = self.milestones()
        items = []
        for kind, head in KINDS:
            for item in (i for i in pf.items() if i["kind"] == kind):
                why = pf.why_not(item)
                items.append({"id": item["id"], "kind": kind, "head": head, "title": item["title"], "text": item["text"],
                              "price": item["price"], "owns": pf.owns(item["id"]), "used": pf.in_use(item),
                              "one_of": kind in ONE_OF, "why": why})
        page = acc.s.get("page")
        return {
            "level": pf.level(), "title": pf.title(), "earned": pf.earned(), "spent": pf.spent(), "balance": pf.balance(),
            "bar": pf.level_progress()[0] / float(pf.level_progress()[1]),
            "next": "%d more points to level %d" % (level_floor(pf.level() + 1) - pf.earned(), pf.level() + 1),
            "trophies": self.trophy_line(), "avatar": self.avatar_key(), "frame": T.TROPHY.get(pf.choice("frame")) or "",
            "bg": self.background_key(),
            "showcase": [{"grade": grade(a["points"]), "title": a["title"]} for gid, a in pf.showcase()],
            "showcase_max": SHOWCASE,
            "milestones": [{"title": m[1], "text": m[2], "have": m[3], "need": m[4]} for m in marks],
            "signed_in": acc.signed_in, "name": acc.s.get("name", ""), "email": acc.s.get("email", ""),
            "acct_line": self._acct_line(), "page": (acc.server + "/p/" + page) if page else "",
            "page_short": (acc.server.split("://")[-1] + "/p/" + page) if page else "",
            "shop": items,
        }

    def background_key(self):
        """What goes behind the profile head: 'css:<id>' for one the page draws, 'bg/<game>/<id>' for a game's
        picture, '' for none (or when the game's picture cannot be read without its ROM)."""
        c = self.profile.choice("background")
        if c == "nobg":
            return ""
        if not c.startswith("bg:"):
            return "css:" + c
        _, pid, bid = c.split(":", 2)
        p = self.by_id.get(pid)
        return "bg/%s/%s" % (pid, bid) if p and not p.data_status() else ""

    def avatar_grid(self):
        """The chosen picture as a grid of colours; None for an own picture (a photo is no pixel grid)."""
        s = self.store.settings.get("avatar")
        if avatars.setting_ok(s) and "file" in s:
            return None
        if avatars.setting_ok(s) and "game" in s:
            return avatars.game_grid(self.by_id.get(s["game"]), s["pic"]) or avatars.portrait(avatars.BUILT_IN[0])
        return avatars.portrait(avatars.BUILT_IN[s["id"] if avatars.setting_ok(s) else 0])

    def avatar_file(self):
        """(bytes, file extension) of the chosen picture, to save it."""
        s = self.store.settings.get("avatar")
        g = self.avatar_grid()
        if g is not None:
            return avatars.big_png(g), ".png"
        raw, _ = avatars.picture(s)
        return raw, os.path.splitext(s["file"])[1].lower()

    def avatar_list(self):
        cur = self.store.settings.get("avatar")
        out = [{"key": "avatar/%d" % i, "name": spec[0], "set": {"id": i},
                "cur": avatars.setting_ok(cur) and cur.get("id") == i and "file" not in cur}
               for i, spec in enumerate(avatars.BUILT_IN)]
        games = []
        for p in self.plugins:
            pics = avatars.game_list(p, self.ach[p.id])
            if pics is None:
                continue
            games.append({"title": p.title, "note": pics["note"], "items": [
                {"key": "gameav/%s/%s" % (p.id, a["id"]), "name": a["name"], "set": {"game": p.id, "pic": a["id"]},
                 "locked": a["locked"], "how": a["how"], "group": a["group"],
                 "cur": avatars.setting_ok(cur) and cur.get("game") == p.id and cur.get("pic") == a["id"]}
                for a in pics["items"]]})
        return {"built": out, "games": games, "own": bool(avatars.setting_ok(cur) and "file" in cur)}

    def set_avatar(self, setting):
        if isinstance(setting, dict) and "game" in setting:
            p = self.by_id.get(setting.get("game"))
            pics = avatars.game_list(p, self.ach[p.id]) if p else None
            ok = pics and any(a["id"] == setting.get("pic") and not a["locked"] for a in pics["items"])
            if not ok:
                return "That picture is still locked"
        elif not avatars.setting_ok(setting):
            return "That picture is not there"
        self.store.settings["avatar"] = setting
        self.store.save()
        return ""

    def shop(self, item_id, what):
        pf = self.profile
        item = self.profile.item(item_id)
        if item is None:
            return
        if what == "buy":
            if not pf.buy(item):
                return
        else:
            pf.use(item, what == "use")
        self.store.save()
        self._unsynced = True
        T.apply(pf.theme())
        if self.overlay:
            self.overlay.modules = set(pf.modules())
            self.overlay.render(force=True)
        if item["kind"] == "chime" and what != "off":
            sound.play(item["id"])
        self.sync()

    # -- updating the program ----------------------------------------------------------
    def check_update(self):
        if self._upd_busy:
            return
        self._upd_busy = "check"

        def work():
            try:
                self.q.put(("update", update.check(VERSION), ""))
            except update.UpdateError as exc:
                self.q.put(("update", None, str(exc)))
            except Exception as exc:
                self.q.put(("update", None, "The check failed (%s)" % exc))
        threading.Thread(target=work, daemon=True).start()

    def on_update(self, info, err):
        self._upd_busy, self._update, self._upd_error = "", info, err
        self.event("update", self.update_page())

    def update_page(self):
        info, busy = self._update, self._upd_busy
        why = update.can_install() if info else ""
        if busy == "check":
            head, note = "Looking for a new version", ""
        elif busy == "install":
            head, note = "Downloading version %s" % info["version"], self._upd_progress or "Starting the download"
        elif info:
            head = "Version %s is available. You have version %s" % (info["version"], VERSION)
            note = why or ("The new program is downloaded from the release page on GitHub, checked against the "
                           "checksum of the release, put in the place of this one and started. Settings and "
                           "progress stay as they are")
        elif self._upd_error:
            head, note = "The check did not work", self._upd_error
        else:
            head, note = "You have the newest version, %s" % VERSION, ""
        notes = info.get("notes") if info and info.get("notes") else "\n".join(
            "%s  %s\n%s" % (n["date"], n["title"], "\n".join("  " + it for it in n["items"])) for n in NEWS[:3])
        return {"head": head, "note": note, "error": bool(self._upd_error and not info and not busy), "notes": notes,
                "busy": busy, "can": bool(info and not why and info.get("url") and not busy), "release": bool(info)}

    def install_update(self):
        info = self._update
        if not info or self._upd_busy or update.can_install():
            return
        self._upd_busy, self._upd_error, self._upd_progress = "install", "", ""
        dest = update.paths(sys.executable)[0]

        def work():
            try:
                last = [0.0]

                def progress(done, total):
                    if time.time() - last[0] > 0.2:
                        last[0] = time.time()
                        self.q.put(("updl", done, total, None, ""))
                update.download(info, dest, progress)
                self.q.put(("updl", 0, 0, dest, ""))
            except update.UpdateError as exc:
                self.q.put(("updl", 0, 0, None, str(exc)))
            except Exception as exc:
                self.q.put(("updl", 0, 0, None, "The update failed (%s)" % exc))
        threading.Thread(target=work, daemon=True).start()

    def on_download(self, done, total, path, err):
        if path is None and not err:            # still coming
            mb = lambda n: "%.1f MB" % (n / 1048576.0)
            self._upd_progress = "%s of %s" % (mb(done), mb(total)) if total else mb(done)
            self.event("update", self.update_page())
            return
        self._upd_busy = ""
        if not err:
            try:
                exe = update.swap(sys.executable, path)
                self.store.save()
                update.restart(exe)
            except (update.UpdateError, OSError) as exc:
                err = str(exc)
        if err:
            self._upd_error = err
            self.event("update", self.update_page())
            return
        try:
            self.quit()
        finally:
            update.leave()

    # -- ideas: suggest a feature, vote on the others ---------------------------------
    def vote_idea(self, idea):
        if not self.account.signed_in:
            return "Voting needs a free account: open your profile and sign in"
        self.net("idea_vote", "POST", "/api/ideas/vote", {"id": int(idea)})
        return ""

    def send_idea(self, title, text):
        if not self.account.signed_in:
            return "Suggesting needs a free account: open your profile and sign in"
        title = (title or "").strip()
        if len(title) < 6:
            return "Give the idea a title of at least 6 characters"
        self.net("idea_send", "POST", "/api/ideas", {"title": title, "text": (text or "").strip()})
        return ""

    # ------------------------------------------------------------------ account and sync
    def net(self, tag, *call):
        """Run an account call on a worker thread; the answer comes back through the queue."""
        def work():
            try:
                self.q.put(("net", tag, self.account.call(*call), None))
            except AccountError as exc:
                self.q.put(("net", tag, None, exc))
            except Exception as exc:
                self.q.put(("net", tag, None, AccountError("Something went wrong (%s)" % exc)))
        threading.Thread(target=work, daemon=True).start()

    def _acct_line(self):
        a = self.account.s
        if self._sync_busy:
            return "Syncing"
        if a.get("sync_error"):
            return a["sync_error"]
        if not a.get("last_sync"):
            return "Not synced yet"
        return "%sSynced %s" % ("Rank %d · " % a["rank"] if a.get("rank") else "", fmt_when(a["last_sync"]))

    def sync(self):
        """Send this computer's trophies and progress, take back what other computers earned."""
        if not self.account.signed_in or self._sync_busy:
            return
        self._sync_busy = True
        self._last_sync = time.time()
        self.net("sync", "POST", "/api/sync", {"state": json.loads(json.dumps(snapshot(self.store.data)))})

    def on_net(self, tag, res, err):
        if tag == "sync":
            self._sync_busy = False
            a = self.account.s
            if err is not None:
                if err.status == 401:
                    self.account.forget()
                    self.say("You were signed out: %s" % err, error=True)
                else:
                    a["sync_error"] = "Not synced: %s" % err
            else:
                a.pop("sync_error", None)
                for gid, g in (res["state"].get("games") or {}).items():
                    merge_into(self.store.game(gid), g)
                merge_into(self.store.data["profile"], res["state"].get("profile") or {})
                for pr in self.progress.values():
                    pr.reload()
                a["rank"], a["last_sync"], a["name"] = res.get("rank"), time.time(), res["user"]["name"]
                a["page"] = res["user"].get("page") or ""
                self._unsynced = False
                self.store.save()
                T.apply(self.profile.theme())
                if self.overlay and self.overlay.modules != set(self.profile.modules()):
                    self.overlay.modules = set(self.profile.modules())
                    self.overlay.render(force=True)
            self.event("profile")
        elif tag == "board":
            self.event("board", {"error": str(err)} if err is not None else {
                "players": res.get("players") or [], "total": res.get("total", len(res.get("players") or [])),
                "me": [self.account.s.get("name"), self.account.s.get("rank")] if self.account.signed_in else None})
        elif tag == "rarity":
            if err is None and isinstance(res.get("players"), dict) and isinstance(res.get("ach"), dict):
                self._rarity = res
        elif tag == "public":
            if err is None:
                self.account.s["page"] = res.get("page") or ""
                self.store.save()
            else:
                self.account.s["sync_error"] = str(err)
            self.event("profile")
        elif tag == "ideas":
            self.event("ideas", {"error": str(err)} if err is not None else {"ideas": res.get("ideas", [])})
        elif tag in ("idea_vote", "idea_send"):
            if err is not None:
                if err.status == 401:
                    self.account.forget()
                    self.store.save()
                self.event("idea_msg", {"text": str(err), "error": True})
                return
            if tag == "idea_send":
                self.event("idea_msg", {"text": "Thank you. Your idea shows up for everyone once it has been read",
                                        "error": False, "sent": True})
            self.net("ideas", "GET", "/api/ideas")
        elif tag in ("auth", "code", "delete"):
            if err is not None:
                self.event("form", {"error": str(err)})
                return
            if tag == "code":                       # the reset code is on its way: ask for it
                self.event("form", {"next": "code", "email": self._form_email})
                return
            if tag == "delete":
                self.account.forget()
            else:
                self.account.keep(res)
            self.store.save()
            self.event("form", {"done": True})
            self.sync()

    def sign_out(self):
        if self.account.signed_in:
            self.net("logout", "POST", "/api/logout", {})
        self.account.forget()
        self.store.save()

    def account_send(self, mode, d):
        """One of the account forms was sent: login, create, forgot (ask for a reset code), code (use it), delete."""
        d = {k: (v if k == "password" else str(v or "").strip()) for k, v in (d or {}).items()}
        self._form_mode, self._form_email = mode, d.get("email", "")
        if mode == "login":
            self.net("auth", "POST", "/api/login", {"email": d.get("email", ""), "password": d.get("password", "")})
        elif mode == "create":
            self.net("auth", "POST", "/api/register", {"email": d.get("email", ""), "password": d.get("password", ""),
                                                        "name": d.get("name", "")})
        elif mode == "forgot":
            self.net("code", "POST", "/api/reset/request", {"email": d.get("email", "")})
        elif mode == "code":
            self.net("auth", "POST", "/api/reset/confirm", {"email": d.get("email", ""), "code": d.get("code", ""),
                                                             "password": d.get("password", "")})
        elif mode == "delete":
            self.net("delete", "POST", "/api/account/delete", {"password": d.get("password", "")})

    def rarity_text(self, pid, aid):
        """", 12% of players" from the server's count; '' while too few people play the game for it to mean anything."""
        r = self._rarity or {}
        n = (r.get("players") or {}).get(pid, 0)
        if n < RARITY_FROM:
            return ""
        return " · %d%% of players" % round(100.0 * ((r.get("ach") or {}).get(pid) or {}).get(aid, 0) / n)

    def toggle_show(self, aid):
        why = self.profile.show(self.sel.id, aid)
        self._unsynced = True
        self.say(why, error=bool(why))

    def toggle_step(self, i):
        self.progress[self.sel.id].toggle(int(i))
        if self.overlay:
            self.overlay.render(force=True)

    def reset_progress(self):
        self.progress[self.sel.id].reset()
        if self.overlay and self.overlay_pid == self.sel.id:
            self.overlay.render(force=True)

    # ------------------------------------------------------------------ actions
    def say(self, text, error=False):
        self.message = ("!" if error else "") + text

    def set_rom(self, p, path):
        self.store.game(p.id)["rom"] = path
        self.store.save()
        err = self.prepare_game(p, path)
        self.say(err, error=True) if err else self.say("")
        return not err

    def prepare_game(self, p, path):
        """Let a plugin read its tables from the player's ROM. '' or an error message."""
        if not p.data_status():
            return ""
        try:
            err = p.prepare(path)
        except Exception as exc:                 # a plugin bug must not take the library down
            err = "Could not read the game's tables (%s)" % exc
        if not err:
            self._images = {k: v for k, v in self._images.items() if not k.startswith(("banner/", "gameav/"))}
            if self.overlay and self.overlay_pid == p.id:
                self.overlay.render(force=True)
        return err

    def play(self):
        """'' when RetroArch was started, 'rom' when a ROM has to be chosen first, else a message is set."""
        p = self.sel
        if self.live_pid == p.id:
            self.say("%s is already running." % p.title)
            return ""
        exe = self.store.settings.get("retroarch") or ra.find_install()
        if not exe or not os.path.isfile(exe):
            self.say("RetroArch was not found. Set its location in Settings.", error=True)
            return "settings"
        rom = self.store.game(p.id).get("rom")
        if not rom or not os.path.isfile(rom):
            return "rom"
        name, core = ra.find_core(exe, p.cores)
        if not core:
            self.say("No suitable core is installed (%s). In RetroArch: Online Updater > Core Downloader."
                     % ", ".join(p.cores), error=True)
            return ""
        self.put_back_ra(force=True)              # an earlier session's settings first, so they are not taken as "before"
        if ra.running((self.store.settings.get("ra_undo") or {}).get("pid")):
            self.say("Close the RetroArch started earlier first: its settings are put back when it closes.", error=True)
            return ""
        try:
            _, undo = ra.launch(exe, core, rom, self.port, window=self.screen_plan(p)[0])
        except OSError as exc:
            self.say("Could not start RetroArch: %s" % exc, error=True)
            return ""
        self.store.settings["ra_undo"] = undo
        self.store.settings["retroarch"] = exe
        self.store.save()
        self.forced, self.dismissed = p.id, None
        self.say("Starting RetroArch with the %s core…" % name)
        return ""

    def layout_choice(self):
        """docked: the game's window at the left, the modules beside it; window: the game over the work area, the
        modules over it; fullscreen: RetroArch as its own settings say."""
        s = self.store.settings
        lay = s.get("ra_layout") or "docked"
        return lay if lay in LAYOUTS else "docked"

    def screen_plan(self, p):
        """(the rectangle for RetroArch's window or None, the strip for the overlay modules or None)."""
        lay = self.layout_choice()
        area = ra.work_area()
        if lay == "fullscreen" or not area:
            return None, None
        if lay == "docked":
            split = ra.dock_split(area, p.aspect)
            if split:
                return split
        return area, None

    def put_back_ra(self, force=False):
        """Once the RetroArch started with Play has closed, give its config file back the values Play's
        settings replaced (see retroarch.put_back). Checked every two seconds and at start."""
        undo = self.store.settings.get("ra_undo")
        if not undo or (not force and time.time() - self._undo_check < 2):
            return
        self._undo_check = time.time()
        if ra.running(undo.get("pid")):
            return
        if ra.put_back(undo):
            self.store.settings.pop("ra_undo", None)
            self.store.save()

    def toggle_overlay(self):
        p = self.sel
        if self.overlay_pid == p.id:
            self.overlay.action("quit")
            return
        self.forced, self.dismissed = p.id, None
        self.open_overlay(p.id)

    def open_overlay(self, pid):
        if self.shell is None:
            return
        if self.overlay:
            self.overlay.close()
        p = self.by_id[pid]
        ui = self.store.game(pid).setdefault("ui", {})
        self.overlay = Overlay(self.shell, p, self.progress[pid], ui, self.mark_dirty, self.overlay_closed,
                               ach=self.ach[pid], modules=self.profile.modules(),
                               log=self.store.game(pid).setdefault("log", []),
                               look=lambda: {"chime": self.profile.choice("chime"), "popup": self.profile.choice("popup")},
                               dock=self.screen_plan(p)[1], later=self.later, area=ra.work_area())
        self.overlay_pid = pid

    def overlay_closed(self):
        self.dismissed = self.overlay_pid
        if self.forced == self.overlay_pid:
            self.forced = None
        self.overlay = self.overlay_pid = None

    # -- settings ----------------------------------------------------------------
    def settings_page(self):
        s = self.store.settings
        from games import USER_DIR
        return {"retroarch": s.get("retroarch") or ra.find_install() or "", "auto_overlay": s.get("auto_overlay", True),
                "ra_msg": s.get("ra_msg", True), "ra_shot": s.get("ra_shot", False), "layout": self.layout_choice(),
                "layouts": [[k, v] for k, v in LAYOUTS.items()], "discord": s.get("discord", False),
                "discord_app": s.get("discord_app", ""), "need_discord_app": not discord.APP_ID,
                "moby_key": s.get("moby_key", ""), "update_check": s.get("update_check", True),
                "covers": s.get("covers", True), "user_dir": USER_DIR, "plugin_errors": self.plugin_errors,
                "check": self.check_ra(s.get("retroarch") or ra.find_install() or "")}

    def check_ra(self, e):
        e = (e or "").strip()
        if not e or not os.path.isfile(e):
            return {"error": True, "text": "Not found. Browse to retroarch.exe (or the RetroArch program on your system)"}
        cfg = ra.config_path(e)
        val = ra.config_value(e, "network_cmd_enable")
        port = ra.config_value(e, "network_cmd_port")
        net = {"true": "on", "false": "off"}.get(val, "unknown")
        cores = [n for n in sorted({c for p in self.plugins for c in p.cores}) if ra.find_core(e, (n,))[1]]
        return {"error": False, "text": "Config file: %s\nNetwork Commands: %s%s. Games started with Play get them "
                "switched on for that session\nInstalled cores your games can use: %s" % (
                    cfg or "not found", net, ", port " + port if port else "", ", ".join(cores) or "none found")}

    def settings_save(self, d):
        s = self.store.settings
        s["retroarch"] = str(d.get("retroarch") or "").strip()
        s["auto_overlay"] = bool(d.get("auto_overlay"))
        s["moby_key"] = str(d.get("moby_key") or "").strip()
        s["ra_msg"], s["ra_shot"], s["discord"] = bool(d.get("ra_msg")), bool(d.get("ra_shot")), bool(d.get("discord"))
        s["update_check"] = bool(d.get("update_check"))
        if d.get("layout") in LAYOUTS:
            s["ra_layout"] = d["layout"]
        s.pop("ra_window", None)
        if self.overlay:
            self.overlay.set_dock(self.screen_plan(self.overlay.p)[1])
        s["covers"] = bool(d.get("covers"))
        self.load_covers()
        s["discord_app"] = str(d.get("discord_app") or "").strip()
        self.presence.app_id = s["discord_app"] or discord.APP_ID
        if not s["discord"]:
            self.presence.set(None)
        self.store.save()
        if self.tab == "about":
            self.load_moby()

    # ------------------------------------------------------------------ polling
    def net_loop(self):
        conn = ra.RetroArch(self.host, self.port)
        last = None
        while not self.stop.is_set():
            st = conn.status()
            content = (st["name"], st["crc"]) if st and st["state"] != "CONTENTLESS" else None
            if content != last:
                conn.bad.clear()
                conn.cmd = "READ_CORE_MEMORY"
                last = content
            plugin = next((p for p in self.plugins if p.matches(st)), None) if content else None
            if plugin is None and self.forced and (st is None or content):
                plugin = self.by_id.get(self.forced)
            if plugin is not None:
                blocks, err = conn.read_blocks(plugin.memory)
                self.q.put(("frame", st, plugin.id, blocks, err))
                delay = plugin.poll_seconds
            else:
                self.q.put(("frame", st, None, None, None))
                delay = 1.0
            self.stop.wait(delay)

    def tell_ra(self, text):
        """A RetroArch command without a reply (SHOW_MSG, SCREENSHOT)."""
        if self._cmd is None:
            self._cmd = ra.RetroArch(self.host, self.port)
        return self._cmd.tell(text)

    def on_frame(self, st, pid, blocks, err):
        now = time.time()
        self.status = st
        if pid is None:
            self.presence.set(None)
            self.live_pid, self.live_conn, self.dismissed = None, "offline", None
            if self.overlay:
                self.overlay.update("offline", None)
            return
        p = self.by_id[pid]
        state = None
        if blocks is None:
            conn = "offline" if st is None else "nocore"
        else:
            try:
                state = p.parse(blocks)
            except Exception:
                state = None
            conn = "live" if state is not None else "nostate"
        self.live_pid = pid if (st is not None or blocks is not None) else None
        self.live_conn = conn
        if state is not None:
            gs = self.store.game(pid)
            log = gs.setdefault("log", [])              # what happened, for the overlay's log module
            pr = self.progress[pid]
            was = [pr.is_done(i) for i in range(len(p.steps))]
            pr.observe(state)
            for i, s in enumerate(p.steps):
                if not was[i] and pr.is_done(i):
                    log.append([now, "Step %d done: %s" % (i + 1, s["title"])])
                    if s["id"] == (p.final_step or p.steps[-1]["id"]) and not gs.get("beaten"):
                        gs["beaten"] = {"time": gs.get("playtime", 0), "when": now}     # the first time only
                        log.append([now, "Game beaten in %s of play" % fmt_time(gs["beaten"]["time"])])
            try:
                for text in p.events(state, self._prev.get(pid)) or ():
                    log.append([now, str(text)])
            except Exception:                           # a plugin bug must not stop the polling
                pass
            self._prev[pid] = state
            dt = min(2.0, max(0.0, now - self.last_frame)) if st is None or st["state"] == "PLAYING" else 0.0
            gs["playtime"] = gs.get("playtime", 0) + dt
            ach = self.ach[pid]
            self._unsynced = True
            for a in ach.observe(state, dt):
                log.append([now, "Achievement: %s (+%d points)" % (a["title"], a["points"])])
                self.later(0.5, self.sync)              # a new trophy goes to the server right away
                if self.overlay and self.overlay_pid == pid:
                    self.overlay.toast(a, ach.count(), len(ach.items))
                if self.store.settings.get("ra_msg", True):
                    self.tell_ra("SHOW_MSG Achievement unlocked: %s (+%d points)" % (a["title"], a["points"]))
                if self.store.settings.get("ra_shot", False):       # after the pop-up has slid in
                    self.later(1.2, lambda: self.tell_ra("SCREENSHOT"))
                if self.sel.id == pid:
                    self.say("Achievement unlocked: %s (+%d points)" % (a["title"], a["points"]))
            del log[:-LOG_KEEP]                         # in place: the overlay holds this very list
            gs["last_played"] = now
            gs["summary"] = p.summary(state)
            if self.store.settings.get("discord", False):
                if self._since[0] != pid:
                    self._since = (pid, now)
                self.presence.set(p.title, "%s · step %d of %d" % (gs["summary"], pr.current() + 1, len(p.steps)),
                                  self._since[1])
            self.dirty = True
        self.last_frame = now
        if (self.overlay is None and conn in ("live", "nostate") and self.dismissed != pid
                and self.store.settings.get("auto_overlay", True)):
            self.open_overlay(pid)
        if self.overlay and self.overlay_pid == pid:
            self.overlay.update(conn, state, err or "")

    def tick(self):
        try:
            while True:
                ev = self.q.get_nowait()
                if ev[0] == "key" and self.overlay:
                    self.overlay.action(ev[1])
                elif ev[0] == "frame":
                    self.on_frame(*ev[1:])
                elif ev[0] == "moby":
                    self.on_moby(*ev[1:])
                elif ev[0] == "net":
                    self.on_net(*ev[1:])
                elif ev[0] == "update":
                    self.on_update(*ev[1:])
                elif ev[0] == "cover":
                    self._images = {k: v for k, v in self._images.items() if not k.split("/")[1:2] == [ev[1]]}
                elif ev[0] == "updl":
                    self.on_download(*ev[1:])
        except queue.Empty:
            pass
        now = time.time()
        due = [t for t in self.timers if t[0] <= now]
        if due:
            self.timers = [t for t in self.timers if t[0] > now]
            for _, fn in due:
                try:
                    fn()
                except Exception as exc:
                    sys.stderr.write("timer: %r\n" % (exc,))
        self.watch_saves()
        self.put_back_ra()
        self.push()
        if self.dirty and time.time() - self.last_save > 15:
            self.store.save()
            self.dirty, self.last_save = False, time.time()
        if self._unsynced and time.time() - self._last_sync > 300:
            self.sync()                              # at most every five minutes while playing

    def quit(self):
        if self.stop.is_set():
            return
        self.stop.set()
        if self.overlay:
            self.overlay.close()
        self.store.save()
        if self.account.signed_in and self._unsynced and not self._sync_busy:
            try:                                     # one last short try; the next start syncs anyway
                self.account.call("POST", "/api/sync", {"state": snapshot(self.store.data)}, timeout=4)
            except Exception:
                pass
        if self.shell is not None:
            self.shell.close_all()


WEBVIEW2 = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"     # Microsoft's id of the runtime
WEBVIEW2_PAGE = "https://developer.microsoft.com/microsoft-edge/webview2/"


def webview2_version():
    """The version of the WebView2 runtime on this computer, "" when there is none (Windows only). Microsoft's
    documented places in the registry: for the whole computer, or for this user."""
    import winreg
    for root, key in ((winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\WOW6432Node\\" + WEBVIEW2),
                      (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\" + WEBVIEW2),
                      (winreg.HKEY_CURRENT_USER, "Software\\" + WEBVIEW2)):
        try:
            with winreg.OpenKey(root, key) as k:
                v = str(winreg.QueryValueEx(k, "pv")[0])
        except OSError:
            continue
        if v and v != "0.0.0.0":
            return v
    return ""


def need_webview2():
    """True when the windows cannot be drawn. There is no window of our own to say it in, so Windows says it."""
    if sys.platform != "win32" or webview2_version():
        return False
    import ctypes
    import webbrowser
    text = ("Retro Companion draws its windows with Microsoft Edge WebView2, which is missing from this computer.\n\n"
            "Open Microsoft's download page? Install the \"Evergreen Bootstrapper\", then start Retro Companion again. "
            "Your progress and settings are kept.")
    if ctypes.windll.user32.MessageBoxW(None, text, "Retro Companion", 0x4 | 0x40) == 6:     # Yes / No; 6 = Yes
        webbrowser.open(WEBVIEW2_PAGE)
    return True


def main():
    if need_webview2():
        return
    try:
        import webview  # noqa: F401  (pywebview draws the windows)
    except ImportError:
        sys.exit("Retro Companion needs pywebview:  python -m pip install -r requirements.txt")
    from .webui import Shell
    shell = Shell()
    app = App(shell=shell)
    shell.run(app)
