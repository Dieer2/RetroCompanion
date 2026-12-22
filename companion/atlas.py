"""The full-size map: one large always-on-top window (web/atlas.html), the same for every game.

It shows what a plugin's atlas() returns and knows nothing about any game:

    {"here": map id or None, "player": (x, y) or None,
     "filters": [(key, label)],              what can be switched on and off
     "legend": [(status, label)],
     "order": [map id],                      the list of maps, in this order
     "maps": {id: {"name": str, "status": str,
                   "rows": [str], "palette": {char: colour},     one character per tile
                   "tiles": name of a set of squares (plugin.tiles()), "art": rows for them when they differ,
                   "notes": [str],           shown while nothing is selected
                   "marks": [mark], "areas": [(x0, y0, x1, y1, [str])],
                   "path": [(x, y)], "rects": [(x, y, colour) or (x, y, colour, character of the square)]}}}

    mark = {"x", "y", "kind": a filter key, "name": str, "status": str, "lines": [str],
            "goto": map id or None, "label": show the name on the map}

A status is one of: now (the current step is here), todo (something is still open), later
(needed later in the walkthrough: drawn faint), done (nothing left), optional (never
needed), info (a chest, a staircase). Two filter keys belong to the window itself: "route"
(the path) and "names" (the labels); "zone" draws the borders of the areas.

Drag the map to move it, turn the wheel to zoom, click a mark for what is there, double-click
one that leads to another map to open that map. Esc closes the window.

The tile rows of a map go to the window once; after that only what changes (marks, route, the
player) is sent on every tick.
"""
import json

from . import theme as T


def runs(path):
    """A route as the pieces that can be drawn: it breaks where one step is a jump (a travel door, or the
    edge of a world that goes round)."""
    out = []
    for p in path:
        if out and abs(p[0] - out[-1][-1][0]) + abs(p[1] - out[-1][-1][1]) <= 2:
            out[-1].append(p)
        else:
            out.append([p])
    return [r for r in out if len(r) >= 2]


class Atlas:
    def __init__(self, ov, data):
        self.ov = ov
        self.cfg = ov.ui.setdefault("atlas", {})
        self.data = data
        self.has = set()            # maps whose tiles the window holds
        self._sent = None
        self.closed = False
        self.win = ov.host.atlas_window(self, "%s: map" % ov.p.title, ov.area)

    def payload(self):
        maps = {}
        for k, mp in self.data["maps"].items():
            key = str(k)
            m = {a: b for a, b in mp.items() if a not in ("rows", "palette", "art")}
            m["w"], m["h"] = len(mp["rows"][0]), len(mp["rows"])
            if key not in self.has:
                m["rows"], m["palette"] = mp["rows"], mp["palette"]
                if mp.get("art"):
                    m["art"] = mp["art"]
            m["paths"] = runs(mp.get("path") or ())
            maps[key] = m
        d = {k: v for k, v in self.data.items() if k != "maps"}
        d["maps"] = maps
        new = {mp["tiles"] for k, mp in self.data["maps"].items() if mp.get("tiles") and str(k) not in self.has}
        if new:                     # each set once, with the first maps that use it
            d["sheets"] = {k: self.ov.p.tiles(k) for k in sorted(new)}
        d["order"] = [str(m) for m in self.data["order"]]
        d["here"] = None if self.data.get("here") is None else str(self.data["here"])
        for mk in (mm for mp in maps.values() for mm in mp.get("marks", ())):
            if mk.get("goto") is not None:
                mk["goto"] = str(mk["goto"])
        return {"data": d, "off": self.cfg.get("off", ["zone"]), "accent": self.ov.p.accent, "theme": T.NAME, "fs": self.ov.fsize}

    def push(self, full=False):
        if self.closed:
            return
        if full:
            self.has, self._sent = set(), None
        pl = self.payload()
        js = json.dumps(pl, default=str)
        if js != self._sent:
            self._sent = js
            self.has |= set(pl["data"]["maps"])
            self.win.call_raw("AT.set(%s)" % js)

    def update(self, data):
        """New data from the plugin (called on every tick while the window is open)."""
        if not self.closed and data:
            self.data = data
            self.push()

    def set_off(self, off):
        self.cfg["off"] = sorted(str(k) for k in off)
        self.ov.save_ui()

    def close(self):
        if not self.closed:
            self.closed = True
            self.ov.atlas = None
            self.win.destroy()
