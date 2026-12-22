"""The overlay: always on top of the game, the same for every game.

It knows nothing about any particular game. A plugin hands it a view dict (see GamePlugin.view)
and the walkthrough steps; this module turns them into modules, and the overlay window
(web/overlay.html) draws them. The modules:

    guide    the step being shown (closing it closes the overlay)
    hero     the player's stats
    tracker  the achievements closest to completion (an extra bought in the profile shop)
    battle   the enemy, only during a fight
    map      the live map and route
    notes    notes about the current place
    ach      every achievement of the game, one group at a time, earned or still open
    log      what happened, newest first: enemies beaten, levels, items, steps, achievements

All of them live in one window. Beside the game (the docked layout) the window fills the strip
next to RetroArch's window and the modules sit in one or two columns of it; the two lists share
what the others leave free. Otherwise the window is a column the player drags where they like
(its header) and makes wider or narrower (its right edge); its height follows the modules.

An earned achievement is announced by a pop-up: inside the strip beside the game, else in a small
window of its own at the top centre of the screen, with the companion's chime (sound.py). The map
module opens the full-size map (atlas.py). Resting the pointer on a name the plugin has a tip for
(view()["tips"]) shows what it is.

Every module can be collapsed (arrow in its header) and has a compact form (two chevrons, or C for
all of them): no header, one strip with an icon and the main figures.
"""
import json
import time

from . import sound
from . import theme as T
from .atlas import Atlas
from .profile import grade

WIDTH = 380            # the width a plugin's map zoom is meant for (MapView in overlay.js scales from it)
ORDER = ("guide", "hero", "tracker", "battle", "map", "notes", "ach", "log")
TOAST_MS = 7000        # how long an "achievement unlocked" pop-up stays up
TOGGLE = {"hero": "self", "battle": "battle", "map": "map", "notes": "loc", "tracker": "tracker",
          "ach": "ach", "log": "log"}       # module -> show flag
LOG_ROWS = 40          # how many log lines the module shows (the store keeps more)
LISTS = ("ach", "log")  # the modules that scroll and share the free room
MINW, MAXW = 260, 720  # width of the free window


NO_STEP = {"id": "", "ch": "", "title": "", "lines": ()}       # what is shown of a game without a walkthrough


class NoWin:
    """Stands in for the overlay's window when only the achievement cards are wanted."""

    def call(self, *a):
        pass

    call_raw = place = call
    destroy = call


class Ctx:
    """What a plugin gets alongside the state when asked for a view."""

    def __init__(self, step, index, zoom, current=None, done=(), seen=()):
        self.step = step            # the step being shown
        self.index = index
        self.zoom = zoom
        self.current = index if current is None else current    # the step the player is on
        self.done = done            # ids of the finished steps
        self.seen = seen            # what the plugin's observe() recorded


def R(kind, value, gap=T.S1, act=None):
    """One row of a module: kind is a text style (meta, body, strong, title, mono, warn, link), or
    bar, gauge, irow, map."""
    return [kind, value, gap, act]


def map_spec(spec, bases):
    """A plugin's map spec for the window: the tile rows travel once per map (by key), the rest each time."""
    key = json.dumps(spec["base"], default=str)
    bases[key] = (spec["rows"], spec["palette"], spec.get("tiles"), spec.get("art"))
    out = {k: v for k, v in spec.items() if k not in ("rows", "palette", "base", "tiles", "art")}
    out["base"] = key
    out["mw"], out["mh"] = len(spec["rows"][0]), len(spec["rows"])
    return out


class Overlay:
    def __init__(self, host, plugin, progress, ui, save_ui, on_close, ach=None, modules=(), log=None,
                 look=None, dock=None, later=None, area=None, cards=False):
        self.host = host            # webui.Shell: makes the windows
        self.later = later or (lambda secs, fn: None)
        self.dock = dock            # (x, y, w, h): the strip beside the game's window; None = a free column
        self.area = area            # the screen's work area, for the free column and the pop-up
        self.look = look or (lambda: {})    # the player's choices from the shop: {"chime": id, "popup": id}
        self.ach = ach
        self.log = log if log is not None else []      # [[unix time, text]], oldest first; the library appends
        self.ach_page = 0
        self.modules = set(modules)
        self.p = plugin
        self.progress = progress
        self.ui = ui
        self.save_ui = save_ui
        self.on_close = on_close
        self.state = None
        self.conn = "offline"       # live | nostate | nocore | offline
        self.conn_msg = ""
        self.view = None            # None = follow progress automatically
        self.show = {k: ui.get(k, True) for k in ("loc", "map", "self", "zoom", "battle", "tracker", "ach", "log")}
        self.fsize = int(ui.get("fsize", 10))
        self.closed = False
        self.toasts = []            # achievements waiting to be shown; the first one is on screen
        self._toast_n = 0           # counts announcements, so an old timer does not end a newer one
        self.info = []              # lines the library adds to the stats module (play time, last save)
        self.info_short = ""
        self.played = ""            # play time of this game, for the bar at the top
        self.bases = {}             # map key -> (rows, palette, squares, their rows), handed to the window when it asks
        self._sent = None
        self._height = 0
        self.atlas = None
        self.popwin = None          # the pop-up's own window (free layout only)
        self.win = NoWin() if cards else host.overlay_window(self, self.geometry(120))
        try:
            self.render()
        except Exception:                   # a fault of a plugin must not leave an empty window behind
            self.win.destroy()
            raise

    # -- window ----------------------------------------------------------------
    def width(self):
        return max(MINW, min(MAXW, int(self.ui.get("width", WIDTH))))

    def geometry(self, h):
        """(x, y, w, h) of the window: the strip beside the game, or the free column."""
        if self.dock:
            return tuple(self.dock)
        ax, ay, aw, ah = self.area or (0, 0, 1920, 1040)
        x, y = self.ui.get("pos", [ax + 40, ay + 40])
        w = self.width()
        x, y = max(ax - w + 80, min(int(x), ax + aw - 80)), max(ay, min(int(y), ay + ah - 60))
        return x, y, w, max(80, min(int(h), ay + ah - y))

    def content_height(self, h):
        """The window reports how tall the modules are (free layout): it grows at once and shrinks only
        when the content has become much shorter, so a line more or less in a fight does not resize it."""
        if self.dock or self.closed:
            return
        h = int(h)
        if h > self._height or h * 3 < self._height * 2 or abs(h - self._height) > 400:
            self._height = h
            self.win.place(self.geometry(h))

    def set_width(self, w):
        if not self.dock:
            self.ui["width"] = max(MINW, min(MAXW, int(w)))
            self.win.place(self.geometry(self._height or 120))
            self.render(force=True)

    def moved(self, x, y):
        if not self.dock and not self.closed:
            self.ui["pos"] = [int(x), int(y)]
            self.save_ui()

    def set_dock(self, dock):
        """Beside the game (a strip of the screen) or free on the screen (None)."""
        self.dock = dock
        self._height = 0
        self.win.place(self.geometry(120))
        self.render(force=True)

    def dock_cols(self):
        """How many columns the strip beside the game has: two when two fit."""
        return 2 if self.dock and self.dock[2] >= 2 * MINW + 24 else 1

    # -- settings ----------------------------------------------------------------
    def set_font(self, d):
        self.fsize = max(8, min(18, self.fsize + d))
        self.ui["fsize"] = self.fsize
        self.save_ui()
        self.render(force=True)

    # -- achievements ----------------------------------------------------------
    def toast(self, ach, count, total):
        """Announce an earned achievement: pop-up and chime; several queue up one after another."""
        self.toasts.append((ach, count, total))
        groups = self._groups()
        if ach.get("group", "") in groups:              # the achievements module turns to its group
            self.ach_page = groups.index(ach.get("group", ""))
        if len(self.toasts) == 1:
            self._announce()
        self.render(force=True)

    def _announce(self):
        look = self.look()
        a, count, total = self.toasts[0]
        g = grade(a["points"])
        card = {"title": a["title"], "text": a["text"], "points": a["points"], "grade": g, "tint": T.TROPHY[g],
                "count": count, "total": total, "theme": T.NAME, "style": look.get("popup", "card")}
        if self.dock and self.dock[2] >= 440:
            self.win.call("OV.popup", card)
        else:
            if self.popwin is None:
                ax, ay, aw, ah = self.area or (0, 0, 1920, 1040)
                self.popwin = self.host.popup_window(self, (ax + (aw - 460) // 2, ay + 16, 460, 96))
            self.popwin.call("OV.popup", card)
            self.popwin.show()
        if self.ui.get("sound", True):
            sound.play(look.get("chime", "trophy"))
        self._toast_n += 1
        n = self._toast_n
        self.later(TOAST_MS / 1000.0, lambda: self._toast_next(n))

    def _toast_next(self, n=None):
        if self.closed or (n is not None and n != self._toast_n):
            return
        del self.toasts[:1]
        if self.toasts:
            self._announce()
            return
        self.win.call("OV.popup", None)
        if self.popwin is not None:
            self.popwin.call("OV.popup", None)
            self.later(0.4, lambda: self.popwin is not None and not self.toasts and self.popwin.hide())

    def _groups(self):
        groups = []
        for a in (self.ach.items if self.ach is not None else ()):
            if a.get("group", "") not in groups:
                groups.append(a.get("group", ""))
        return groups

    def ctx(self, idx=None):
        """What the plugin gets with the state: the step shown and where the walkthrough stands."""
        pr, steps = self.progress, self.p.steps
        cur = pr.current()
        idx = (cur if self.view is None else self.view) if idx is None else idx
        return Ctx(steps[idx] if steps else NO_STEP, idx, self.show["zoom"], cur,
                   frozenset(s["id"] for i, s in enumerate(steps) if pr.is_done(i)), frozenset(pr.seen))

    # -- events --------------------------------------------------------------
    def action(self, a):
        if self.closed:
            return
        if a == "toast_next":
            self._toast_next()
            return
        if a == "sound":
            self.ui["sound"] = not self.ui.get("sound", True)
            self.save_ui()
            if self.ui["sound"]:
                sound.play(self.look().get("chime", "trophy"))
            self.render(force=True)
            return
        if a == "atlas":
            if self.atlas is not None:
                self.atlas.close()
            else:
                data = self.p.atlas(self.state if self.conn == "live" else None, self.ctx())
                if data:
                    self.atlas = Atlas(self, data)
            return
        if a in ("bigger", "smaller"):
            self.set_font(1 if a == "bigger" else -1)
            return
        if ":" in a:                        # one module: fold:<name>, compact:<name>, close:<name>
            what, name = a.split(":", 1)
            cfg = self.ui.setdefault("panels", {}).setdefault(name, {})
            if what == "close":
                return self.action("quit" if name == "guide" else TOGGLE.get(name, ""))
            if what in ("fold", "compact"):
                key = "collapsed" if what == "fold" else "compact"
                cfg[key] = not cfg.get(key, False)
                self.save_ui()
            self.render(force=True)
            return
        steps = self.p.steps
        shown = self.progress.current() if self.view is None else self.view
        if not steps and a in ("next", "prev", "done"):
            return
        if a == "quit":
            self.close()
            self.on_close()
            return
        if a == "next":
            self.view = min(len(steps) - 1, shown + 1)
        elif a == "prev":
            self.view = max(0, shown - 1)
        elif a == "auto":
            self.view = None
        elif a in ("ach_prev", "ach_next"):
            self.ach_page += 1 if a == "ach_next" else -1
        elif a == "done":
            self.progress.toggle(shown)
            self.view = None
        elif a in ("compact", "hide"):      # all of them compact (collapsed), or all back
            key = "compact" if a == "compact" else "collapsed"
            panels = self.ui.setdefault("panels", {})
            on = not all(panels.get(n, {}).get(key) for n in ORDER)
            for n in ORDER:
                panels.setdefault(n, {})[key] = on
            self.save_ui()
        elif a == "reset":
            self.ui.pop("panels", None)
            self.ui.pop("width", None)
            self.ui.pop("pos", None)
            self.save_ui()
            self.set_dock(self.dock)
        elif a in self.show:
            self.show[a] = not self.show[a]
            self.ui[a] = self.show[a]
            self.save_ui()
        self.render(force=True)

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.atlas is not None:
            self.atlas.close()
        for w in (self.win, self.popwin):
            if w is not None:
                w.destroy()

    def set_info(self, lines, short="", played=""):
        """Lines from the library for the stats module (short: one line for its compact form) and the
        play time for the bar at the top."""
        if (list(lines), short, played) != (self.info, self.info_short, self.played):
            self.info, self.info_short, self.played = list(lines), short, played
            self.render()

    def update(self, conn, state, msg=""):
        self.conn, self.state, self.conn_msg = conn, state, msg
        self.render()

    # -- the modules -------------------------------------------------------------
    def panels(self):
        """[(name, title, rows, dot, short, tools)] for every module that has something to show."""
        p = self.p
        g = self.state if self.conn == "live" else None
        ctx = self.ctx()
        idx, step = ctx.index, ctx.step
        pv = p.view(g, ctx) or {}
        self.tips = pv.get("tips") or {}
        out = []

        rows = []
        if g is not None:
            dot = "pos"
        elif p.kind != "retroarch":
            dot = "muted"
            rows.append(R("meta", "The game is not running. Paging by hand works" if p.steps else "The game is not running"))
        elif self.conn == "nostate":
            dot = "muted"
            rows.append(R("meta", "Connected. Load a save or start a game"))
        elif self.conn == "nocore":
            dot = "muted"
            rows.append(R("meta", "RetroArch answers but sends no memory data (%s). Try the %s core. Paging by hand works"
                          % (self.conn_msg or "no data", (p.cores or ("recommended",))[0])))
        else:
            dot = "neg"
            rows.append(R("meta", "No connection to RetroArch. Paging by hand works. "
                                  "In RetroArch: Settings > Network > Network Commands = ON"))
        rows.append(R("meta", step.get("ch", "") + ("  ·  done" if p.steps and self.progress.is_done(idx) else ""),
                      T.S2 if rows else 0))
        rows.append(R("title", step["title"] or p.title, 2))
        for i, ln in enumerate(step["lines"]):
            rows.append(R("body", ln, T.S2 if i == 0 else T.S1))
        for i, ln in enumerate(x for x in pv.get("nav", ()) if x):
            rows.append(R("mono", ln, T.S3 if i == 0 else T.S1))
        for i, ln in enumerate(pv.get("warn", ())):
            rows.append(R("warn", ln, T.S3 if i == 0 else T.S1))
        if self.view is not None:
            rows.append(R("link", "Browsing. Back to the current step (A)", T.S3, "auto"))
        sh = pv.get("short") or {}
        nav = sh.get("nav") or next((x for x in reversed(pv.get("nav", ())) if x), "")
        srows = [R("mono", nav, 0)] if nav and g is not None else []
        if g is None:
            srows.append(R("meta", "The game is not running" if p.kind != "retroarch" else {"nostate": "Load a save or start a game", "nocore": "No memory data from RetroArch"}.get(
                self.conn, "No connection to RetroArch"), 0))
        srows += [R("warn", ln, T.S1) for ln in pv.get("warn", ())]
        if self.view is not None:
            srows.append(R("link", "Browsing. Back to the current step (A)", T.S1, "auto"))
        out.append(("guide", "Step %d of %d" % (idx + 1, len(p.steps)) if p.steps else "Game", rows, dot,
                    ("flag", "%d/%d  %s" % (idx + 1, len(p.steps), step["title"]) if p.steps else p.title, srows, dot),
                    (("left", "prev"), ("right", "next"), ("check", "done")) if p.steps else ()))

        rows, short = [], None
        if "tracker" in self.modules and self.show["tracker"] and self.ach is not None:
            near = []
            for a in self.ach.items:
                pr = self.ach.progress.get(a["id"])
                if pr and pr[1] > 0 and a["id"] not in self.ach.unlocked and not a.get("secret"):
                    near.append((pr[0] / float(pr[1]), a, pr))
            near.sort(key=lambda x: -x[0])
            for i, (_, a, pr) in enumerate(near[:3]):
                rows.append(R("strong", a["title"], T.S2 if i else 0))
                rows.append(R("mono", "%s / %s   +%d points" % ("{:,}".format(pr[0]), "{:,}".format(pr[1]), a["points"]), 0))
            rows = rows or [R("meta", "Nothing in progress yet")]
            first = "%s  %s / %s" % (near[0][1]["title"], "{:,}".format(near[0][2][0]), "{:,}".format(near[0][2][1])) \
                if near else "Nothing in progress yet"
            short = ("trophy", first, [], None)
        out.append(("tracker", "Closest trophies", rows, None, short, ()))

        rows, stats = [], ""
        if g is not None and self.show["self"]:
            stats = pv.get("stats") or ()
            rows = [R("strong", x, T.S1) for x in ([stats] if isinstance(stats, str) else stats) if x]
            rows += [R("gauge", x, T.S2 if rows or i else 0) for i, x in enumerate(pv.get("party", ()))]
            rows += [R("body", x) for x in (pv.get("gear"),) if x]
            rows += [R("meta", x, T.S2 if i == 0 else T.S1) for i, x in enumerate(pv.get("self", ()))]
            rows += [R("meta", x, T.S2 if i == 0 else T.S1) for i, x in enumerate(self.info)]
        out.append(("hero", pv.get("location", p.title), rows, None,
                    ("heart", sh.get("stats") or (stats if isinstance(stats, str) else "  ".join(stats)),
                     [R(k, x, 0) for k, x in (("mono", sh.get("level")), ("meta", self.info_short)) if x], None), ()))

        b = pv.get("battle") if self.show["battle"] else None
        rows = []
        if b:
            if b.get("frac") is not None:
                rows.append(R("bar", b["frac"]))
            rows += [R("gauge", x, T.S2 if rows or i else 0) for i, x in enumerate(b.get("foes", ()))]
            rows += [R("body", x, T.S2 if i == 0 else T.S1) for i, x in enumerate(b.get("lines", ()))]
            rows = rows or [R("body", "In battle")]
        out.append(("battle", b["title"] if b else "", rows, None,
                    ("sword", b["title"], ([R("bar", b["frac"], T.S1)] if b.get("frac") is not None else [])
                     + [R("gauge", x, T.S1) for x in b.get("foes", ())]
                     + ([R("mono", b["short"], T.S1)] if b.get("short") else []), None) if b else None, ()))

        spec = pv.get("map") if self.show["map"] else None
        if spec:
            spec = map_spec(spec, self.bases)
        out.append(("map", "Map", [R("map", spec)] if spec else [], None,
                    ("pin", pv.get("location", "Map"), [R("map", spec, T.S1)], None) if spec else None,
                    (("full", "atlas"), ("minus" if self.show["zoom"] else "plus", "zoom"))))

        notes = pv.get("notes", ()) if self.show["loc"] else ()
        first = notes[0] if notes else ""
        out.append(("notes", "Notes", [R("body", x, T.S2) for x in notes], None,
                    ("note", (first if len(first) <= 64 else first[:62].rstrip() + "...")
                     + ("  (+%d more)" % (len(notes) - 1) if len(notes) > 1 else ""), [], None), ()))

        rows, title, short = [], "Achievements", None
        if self.show["ach"] and self.ach is not None and self.ach.items:
            A = self.ach
            groups = self._groups()
            self.ach_page %= len(groups)
            grp = groups[self.ach_page]
            mine = [a for a in A.items if a.get("group", "") == grp]
            got = sum(1 for a in mine if a["id"] in A.unlocked)
            title = "Achievements  %d / %d" % (A.count(), len(A.items))
            rows.append(R("meta", "%s · %d of %d · group %d of %d" % (grp or "General", got, len(mine),
                                                                     self.ach_page + 1, len(groups)), 0))
            for a in mine:
                when = A.unlocked.get(a["id"])
                if when:                    # earned: a trophy in the colour of its grade
                    g_ = grade(a["points"])
                    rows.append(R("irow", ("trophy", T.TROPHY[g_], "strong", a["title"]), T.S2))
                    rows.append(R("irow", (None, None, "meta", "%s · +%d points · %s · earned %s" % (
                        a["text"], a["points"], g_, time.strftime("%d %b", time.localtime(when)))), 0))
                elif a.get("secret"):
                    rows.append(R("irow", (None, None, "body", "Hidden achievement"), T.S2))
                    rows.append(R("irow", (None, None, "meta", "Shown when you earn it · %d points" % a["points"]), 0))
                else:
                    pr = A.progress.get(a["id"])
                    rows.append(R("irow", (None, None, "body", a["title"]), T.S2))
                    rows.append(R("irow", (None, None, "meta", "%s · %s%d points" % (
                        a["text"], "%s / %s · " % ("{:,}".format(pr[0]), "{:,}".format(pr[1])) if pr and pr[1] > 1 else "",
                        a["points"])), 0))
            near = [(pr[0] / float(pr[1]), a, pr) for a in A.items for pr in (A.progress.get(a["id"]),)
                    if pr and pr[1] > 1 and a["id"] not in A.unlocked and not a.get("secret")]
            near.sort(key=lambda x: -x[0])
            short = ("trophy", "%d / %d  ·  %d points" % (A.count(), len(A.items), A.points()),
                     [R("meta", "Next: %s  %s / %s" % (near[0][1]["title"], "{:,}".format(near[0][2][0]),
                                                      "{:,}".format(near[0][2][1])), 0)] if near else [], None)
        out.append(("ach", title, rows, None, short, (("left", "ach_prev"), ("right", "ach_next"))))

        rows = []
        if self.show["log"]:
            for i, (when, text) in enumerate(reversed(self.log[-LOG_ROWS:])):
                rows.append(R("body" if i == 0 else "meta", "%s  %s" % (time.strftime("%H:%M", time.localtime(when)), text),
                              0 if i == 0 else 2))
            rows = rows or [R("meta", "Nothing has happened yet. Wins, levels, items, steps and achievements show up here")]
        last = self.log[-1] if self.log else None
        out.append(("log", "Log", rows, None, ("list", "%s  %s" % (time.strftime("%H:%M", time.localtime(last[0])), last[1])
                                               if last else "Nothing has happened yet", [], None), ()))
        if self.atlas is not None:
            self.atlas.update(p.atlas(g, ctx))
        return out

    def model(self):
        cfgs = self.ui.get("panels") or {}
        mods = []
        for name, title, rows, dot, short, tools in self.panels():
            if not rows:
                continue
            cfg = cfgs.get(name) or {}
            mods.append({"name": name, "title": title, "rows": rows, "dot": dot, "tools": [list(t) for t in tools],
                         "short": None if short is None else {"icon": short[0], "text": short[1], "rows": short[2],
                                                               "tint": short[3]},
                         "compact": bool(cfg.get("compact")), "collapsed": bool(cfg.get("collapsed")),
                         "list": name in LISTS})
        return {"fs": self.fsize, "dock": bool(self.dock), "cols": self.dock_cols(), "modules": mods,
                "tips": self.tips, "sound": self.ui.get("sound", True), "title": self.p.title,
                "accent": self.p.accent, "theme": T.NAME, "tracker": "tracker" in self.modules, "show": self.show,
                "width": self.width(), "played": self.played, "clock": time.strftime("%H:%M")}

    def render(self, force=False):
        if self.closed:
            return
        m = json.dumps(self.model(), default=str)
        if m != self._sent or force:
            self._sent = m
            self.win.call_raw("OV.render(%s)" % m)

    def resend(self):
        """The window has (re)loaded: everything again."""
        self._sent = None
        self.render()
