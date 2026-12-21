"""Profile pictures: twenty pixel portraits drawn here in code, pictures from the games, or the
player's own image.

The built-in portraits are 24 x 24 pixels, put together from parts (hair cut, head wear, one
extra) on a map of materials. Shading is done the way sprite artists do it by hand: light from
the upper left, a lighter tone on the lit edge of each part, a darker and cooler one on the far
edge, and a dark outline around the figure. No picture file comes with the program.

Pictures from a game come from its plugin (GamePlugin.avatars / avatar), which reads them out of
the player's own ROM; some open only with an achievement. An own image is a PNG, GIF, JPEG or
WebP; it is copied next to the game data and never leaves the computer.

The choice lives in the settings as {"id": n}, {"game": plugin id, "pic": id} or {"file": path}.
"""
import os
import shutil

from . import png

HOME = os.path.join(os.path.expanduser("~"), "RetroCompanion")
N = 24
OWN = (".png", ".gif", ".jpg", ".jpeg", ".webp")
MIME = {".png": "image/png", ".gif": "image/gif", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}

# (light, base, shadow) of each skin
SKIN = (("#ffe0c2", "#f2c29b", "#c98c6e"), ("#f0c39a", "#d9a074", "#a86c52"),
        ("#c99169", "#a8714b", "#74463a"), ("#93644a", "#6f4934", "#4a2d2a"))
INK = "#1a1420"           # eyes, outline base
COOL = "#2b2347"          # shadows lean towards this
WARM = "#fff1d0"          # light leans towards this

# name, hair cut, hair colour, skin, clothes, background, head wear, extra
BUILT_IN = [
    ("Squire", "short", "#6b4a2b", 0, "#56738f", "#24313d", None, None),
    ("Ranger", "short", "#3b2a1a", 1, "#4f7a4a", "#1f2d24", "hood", None),
    ("Knight", "short", "#2a2420", 0, "#8e98a4", "#2a2d36", "helmet", None),
    ("Rogue", "spiky", "#2a2320", 2, "#4a4458", "#221f2b", None, "patch"),
    ("Wizard", "short", "#d8d2c8", 1, "#3f55a0", "#1d2240", "hat", "beard"),
    ("Smith", "short", "#8a4b1e", 2, "#7a4f36", "#2f241d", None, "beard"),
    ("Scout", "short", "#d8b060", 0, "#b0683c", "#33281e", "cap", None),
    ("Monk", "bald", "#000000", 3, "#c98a2b", "#30271a", "band", None),
    ("Bard", "bob", "#c8742a", 0, "#9a3656", "#2f1f29", None, None),
    ("Prince", "short", "#e0c060", 1, "#6e3c96", "#261f38", "crown", None),
    ("Princess", "long", "#e6c765", 0, "#c45c8e", "#36222e", "crown", None),
    ("Archer", "tail", "#b8452a", 1, "#47703f", "#1f2d24", None, None),
    ("Witch", "long", "#3a2a5a", 0, "#523a82", "#211c36", "hat", None),
    ("Healer", "long", "#7a5230", 2, "#ddd6c8", "#2b3036", "hood", None),
    ("Warrior", "braids", "#d8a23c", 1, "#9a4434", "#33221f", "band", None),
    ("Scholar", "bun", "#2a2420", 3, "#3b6385", "#1e2a36", None, "glasses"),
    ("Dancer", "bob", "#1f1b18", 2, "#cf9d2a", "#332a1a", None, "bow"),
    ("Corsair", "long", "#8a2f2a", 1, "#2d4766", "#1b2431", "band", "patch"),
    ("Druid", "long", "#4f8a4a", 3, "#6a5a3a", "#252b1f", None, "flower"),
    ("Paladin", "braids", "#d6d0c4", 0, "#c4a85a", "#302c20", "helmet", None),
]
STEEL = "#a9b3bf"
GOLD = "#e3b84b"
RED = "#c8452f"


def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _mix(a, b, t):
    a, b = _rgb(a), _rgb(b)
    return "#%02x%02x%02x" % tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _shade(c, k):
    return "#%02x%02x%02x" % tuple(min(255, max(0, int(v * k))) for v in _rgb(c))


def ramp(base):
    """(light, base, shadow): the light warmer, the shadow darker and cooler."""
    return _mix(base, WARM, 0.3), base, _mix(_shade(base, 0.62), COOL, 0.25)


def _rows(spans):
    """{y: (x0, x1)} -> set of points."""
    return {(x, y) for y, (a, b) in spans.items() for x in range(a, b + 1)}


def _box(x0, y0, x1, y1):
    return {(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)}


HEAD = _rows({5: (8, 15), 6: (7, 16), **{y: (6, 17) for y in range(7, 15)}, 15: (7, 16), 16: (8, 15)})
BODY = _rows({19: (5, 18), 20: (4, 19), **{y: (3, 20) for y in range(21, 24)}})
NECK = _box(10, 16, 13, 18)
HAIR_TOP = _rows({3: (8, 15), 4: (7, 16), 5: (6, 17), 6: (6, 17), 7: (6, 17)}) | _box(6, 8, 7, 9) | _box(16, 8, 17, 9)


def portrait(spec):
    """The 24 x 24 grid of colours of one built-in portrait."""
    _, cut, hair, skin, cloth, bg, wear, extra = spec
    m = {}                                  # (x, y) -> material

    def put(points, mat):
        for p in points:
            if 0 <= p[0] < N and 0 <= p[1] < N:
                m[p] = mat

    if cut == "long":                       # hair that falls behind the shoulders
        put(_box(5, 8, 18, 21), "hair")
    put(BODY, "cloth")
    put(_rows({19: (10, 13), 20: (11, 12)}), "collar")
    put(NECK, "neck")
    put(HEAD, "skin")
    put({(5, 10), (5, 11), (18, 10), (18, 11)}, "skin")        # ears
    if cut != "bald":
        put(HAIR_TOP, "hair")
    if cut == "spiky":
        put({(7, 2), (8, 2), (8, 1), (11, 2), (12, 2), (12, 1), (15, 2), (16, 2), (16, 1)}, "hair")
    elif cut == "bob":
        put(_box(5, 8, 7, 15) | _box(16, 8, 18, 15), "hair")
    elif cut == "long":
        put(_box(5, 8, 7, 18) | _box(16, 8, 18, 18) | _box(4, 19, 7, 21) | _box(16, 19, 19, 21), "hair")
    elif cut == "tail":
        put(_box(18, 5, 19, 7) | _box(19, 8, 20, 14) | {(20, 15)}, "hair")
    elif cut == "bun":
        put(_box(10, 0, 13, 2), "hair")
    elif cut == "braids":
        put(_box(5, 8, 6, 21) | _box(17, 8, 18, 21), "hair")
        put({(5, 12), (6, 12), (17, 12), (18, 12), (5, 16), (6, 16), (17, 16), (18, 16)}, "hairlo")
        put({(5, 21), (6, 21), (17, 21), (18, 21)}, "red")
    # the face
    put({(9, 11), (9, 12), (14, 11), (14, 12)}, "eye")
    put({(12, 13)}, "skinlo")
    put({(11, 15), (12, 15)}, "mouth")
    if wear == "hood":
        put(_rows({2: (8, 15), 3: (7, 16), 4: (6, 17)}) | _box(4, 5, 6, 18) | _box(17, 5, 19, 18), "cloth")
        put(_rows({5: (7, 16)}), "clothlo")
    elif wear == "helmet":
        put(_rows({1: (8, 15), 2: (7, 16), 3: (6, 17), 4: (5, 18), 5: (5, 18), 6: (5, 18), 7: (5, 18)}), "steel")
        put(_box(5, 8, 7, 14) | _box(16, 8, 18, 14), "steel")
        put(_box(11, 8, 12, 12), "steel")
        put(_rows({7: (5, 18)}), "steello")
    elif wear == "hat":
        put(_rows({0: (14, 16), 1: (13, 15), 2: (12, 15), 3: (11, 15), 4: (10, 15), 5: (9, 15), 6: (8, 16)}), "felt")
        put(_rows({7: (4, 19), 8: (3, 20)}), "felt")
        put(_rows({6: (8, 16)}), "gold")
    elif wear == "cap":
        put(_rows({2: (8, 15), 3: (7, 16), 4: (6, 17), 5: (6, 17)}), "cloth")
        put(_rows({6: (6, 20)}), "clothlo")
    elif wear == "band":
        put(_rows({7: (6, 17)}), "red")
        put({(18, 8), (19, 8), (19, 9), (20, 10)}, "red")
    elif wear == "crown":
        put(_rows({4: (8, 15)}), "gold")
        put({(8, 3), (8, 2), (11, 3), (12, 3), (11, 2), (12, 2), (15, 3), (15, 2)}, "gold")
        put({(11, 4), (12, 4)}, "gem")
    if extra == "patch":
        put(_box(13, 10, 15, 12), "ink")
        put({(6, 8), (7, 8), (8, 9), (9, 9), (10, 9), (11, 10), (12, 10)}, "ink")
    elif extra == "beard":
        put(_rows({14: (7, 16), 15: (7, 16), 16: (7, 16), 17: (8, 15), 18: (9, 14), 19: (10, 13)}), "hair")
        put({(10, 14), (11, 14), (12, 14), (13, 14)}, "hairlo")
        put({(11, 15), (12, 15)}, "mouth")
    elif extra == "glasses":
        put(_box(8, 10, 10, 13) | _box(13, 10, 15, 13) | {(11, 11), (12, 11)}, "frame")
        put({(9, 11), (14, 11)}, "eye")
        put({(9, 12), (14, 12)}, "lens")
    elif extra == "bow":
        put(_box(15, 2, 16, 4) | _box(18, 2, 19, 4) | {(17, 3)}, "red")
    elif extra == "flower":
        put({(16, 3), (18, 3), (17, 2), (17, 4)}, "petal")
        put({(17, 3)}, "gold")

    sk = SKIN[skin]
    flat = {"eye": INK, "ink": INK, "mouth": _mix(sk[2], RED, 0.25), "skinlo": sk[2], "lens": "#cfe3f0",
            "frame": "#3a3640", "gem": RED, "petal": "#f4eee2", "neck": sk[2],
            "hairlo": ramp(hair)[2], "clothlo": ramp(cloth)[2], "steello": ramp(STEEL)[2],
            "collar": _mix(ramp(cloth)[2], INK, 0.3)}
    ramps = {"hair": ramp(hair), "cloth": ramp(cloth), "steel": ramp(STEEL), "gold": ramp(GOLD), "red": ramp(RED),
             "felt": ramp(_shade(cloth, 0.85))}
    group = {"hairlo": "hair", "clothlo": "cloth", "steello": "steel", "collar": "cloth", "skinlo": "skin",
             "neck": "skin", "eye": "skin", "mouth": "skin", "lens": "frame"}
    same = lambda p, q: group.get(m.get(q), m.get(q)) == group.get(m.get(p), m.get(p))
    g = [[bg] * N for _ in range(N)]
    for (x, y), mat in m.items():
        if mat in flat:
            g[y][x] = flat[mat]
        elif mat == "skin":
            above = m.get((x, y - 1))
            lo = not same((x, y), (x + 1, y)) and x >= 12 or above in ("hair", "steel", "red", "felt", "gold", "cloth") \
                and y > 4
            g[y][x] = sk[2] if lo else (sk[0] if (x, y) in ((8, 8), (9, 8), (8, 9)) else sk[1])
        else:
            lt, base, lo = ramps[mat]
            if not same((x, y), (x + 1, y)) or not same((x, y), (x, y + 1)):
                g[y][x] = lo
            elif not same((x, y), (x - 1, y)) or not same((x, y), (x, y - 1)):
                g[y][x] = lt
            else:
                g[y][x] = base
    if cut == "bald":
        g[6][9] = g[6][10] = g[7][9] = sk[0]
    out = _mix(INK, bg, 0.25)
    for y in range(N):                      # the outline: background pixels next to the figure
        for x in range(N):
            if (x, y) not in m and any((x + dx, y + dy) in m for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                g[y][x] = out
    return g


def setting_ok(s):
    if not isinstance(s, dict):
        return False
    if "file" in s:
        return os.path.isfile(str(s["file"]))
    if "game" in s:
        return isinstance(s.get("game"), str) and isinstance(s.get("pic"), str)
    return isinstance(s.get("id"), int) and 0 <= s["id"] < len(BUILT_IN)


def name(setting):
    if setting_ok(setting) and "file" in setting:
        return "Own picture"
    if setting_ok(setting) and "game" in setting:
        return "Picture from a game"
    return BUILT_IN[setting["id"] if setting_ok(setting) else 0][0]


def grid_png(g):
    """A picture with one pixel per cell of a grid of colours."""
    return png.write((len(g[0]), len(g), b"".join(bytes(_rgb(c)) for row in g for c in row)))


def picture(setting):
    """(bytes, mime type) of a built-in portrait or an own picture. Pictures from games: game_picture()."""
    if setting_ok(setting) and "file" in setting:
        try:
            with open(setting["file"], "rb") as fh:
                return fh.read(8 << 20), MIME.get(os.path.splitext(setting["file"])[1].lower(), "image/png")
        except OSError:
            pass
    n = setting["id"] if setting_ok(setting) and "id" in setting else 0
    return grid_png(portrait(BUILT_IN[n])), "image/png"


def game_list(plugin, ach):
    """The pictures a game offers: {"note", "items": [{"id", "name", "how", "locked"}]}, or None."""
    if plugin is None:
        return None
    try:
        try:
            items = plugin.avatars(ach.memo)
        except TypeError:                       # a plugin written before avatars() took the memo
            items = plugin.avatars()
    except Exception:
        return None
    if not items:
        return None
    ready = not plugin.data_status()
    out = []
    for a in items:
        need = a.get("need")
        if "open" in a:
            locked, how = not a["open"], a.get("how", "")
        else:
            locked = bool(need and need not in ach.unlocked)
            how = "" if not need else "Earn “%s”" % next((x["title"] for x in ach.items if x["id"] == need), need)
        out.append({"id": a["id"], "name": a["name"], "group": a.get("group", ""), "how": how,
                    "locked": locked or not ready})
    note = "Drawn from your own ROM of %s." % plugin.title if ready else \
        "Choose your ROM of %s first: the pictures are read from it." % plugin.title
    return {"note": note, "items": out}


def game_grid(plugin, pid):
    """A picture from a game as a grid of colours, or None."""
    try:
        pic = plugin.avatar(pid) if plugin is not None else None
    except Exception:
        return None
    if not pic:
        return None
    return [[pic["palette"].get(ch, "#000000") for ch in row] for row in pic["rows"]]


def game_picture(plugin, pid):
    """A picture from a game as PNG bytes, or None."""
    g = game_grid(plugin, pid)
    return grid_png(g) if g else None


def big_png(g, size=384):
    """A grid of colours enlarged without smoothing, for saving."""
    z = max(1, size // len(g))
    rows = [b"".join(bytes(_rgb(c)) * z for c in row) for row in g]
    return png.write((len(g[0]) * z, len(g) * z, b"".join(r * z for r in rows)))


def keep(path):
    """Copy the player's own picture next to the game data. Returns the setting, or an error text."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in OWN:
        return "Choose a PNG, GIF, JPEG or WebP picture"
    try:
        if os.path.getsize(path) > 8 << 20:
            return "Choose a picture under 8 MB"
        os.makedirs(HOME, exist_ok=True)
        for e in OWN:                       # only one own picture is kept
            old = os.path.join(HOME, "avatar" + e)
            if e != ext and os.path.isfile(old):
                os.remove(old)
        dst = os.path.join(HOME, "avatar" + ext)
        if os.path.abspath(path) != os.path.abspath(dst):
            shutil.copyfile(path, dst)
    except OSError as exc:
        return "Could not copy the picture (%s)" % exc
    return {"file": dst}
