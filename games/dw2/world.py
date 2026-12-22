"""Dragon Warrior II: the world. Tiles, the rules of a step, routes over every map, and what the map windows draw.

    W = World(D)                        D is what data.extract() gives; nothing of the ROM is in this file
    path = W.route(g, goal)             goal: ("map", id), ("tile", map, x, y) or ("area", map, x0, y0, x1, y1)
    W.describe_route(path)              one line: length, what comes next, doors, harmful floors
    W.map_spec(g, path, goal, zoomed)   for companion/overlay.py MapView
    W.atlas_maps(g, path), PLACES       for companion/atlas.py: every map with its marks; statuses are the plugin's work

A route is searched backwards, from the goal to the party, and the search is kept (class Field). While the party
walks, the same Field answers every tick; it goes on searching only when the party leaves the part already known.

Every tile of every map has one number (a node): the world map first, on foot, then the world map aboard the ship,
then the other maps, each with a rim of one tile, then Lianport's harbour aboard the ship."""
import heapq
from bisect import bisect_right

from . import battle, pictures
from .data import DIGITS, FIRST_CAVE, FIRST_TOWER, LIANPORT, PROLOGUE, WORLD, tile_set
from .state import (ARMOR_ERDRICK, CHARM, CLOAK_WIND, EYE, GOLDEN_KEY, JAILORS_KEY, SILVER_KEY, WATER_CLOTH,
                    chest_key, treasure_state)

ILLUSION = 0x00
CHEST_TILE = "k"                                 # in every set of squares: caves and towers count its first quarter
SHIP = 0x10000                                   # added to a node of the world map: the same tile, aboard

MAPS = {
    0x00: "Hargon's Castle (the false Midenhall)", 0x01: "Overworld",
    0x02: "Midenhall Castle 2F", 0x03: "Midenhall Castle 1F", 0x04: "Midenhall Castle B1",
    0x05: "Leftwyne", 0x06: "Cannock Castle", 0x07: "Hamlin", 0x08: "Hamlin waterway",
    0x09: "Moonbrooke Castle", 0x0A: "Moonbrooke Castle B1", 0x0B: "Lianport",
    0x0C: "Tantegel Castle", 0x0D: "Tantegel town 2F", 0x0E: "Tantegel Castle 2F",
    0x0F: "Osterfair Castle", 0x10: "Zahan", 0x11: "Tuhn", 0x12: "Tuhn watergate",
    0x13: "Wellgarth", 0x14: "Wellgarth underground", 0x15: "Beran",
    0x16: "Hargon's Castle 1F", 0x17: "Hargon's Castle 7F", 0x18: "Charlock Castle B8",
    0x19: "Shrine northwest of Midenhall", 0x1A: "Shrine southwest of Cannock",
    0x1B: "Shrine northwest of Lianport", 0x1C: "Shrine southeast of Rimuldar",
    0x1D: "Shrine northwest of Beran", 0x1E: "Fire Shrine", 0x1F: "Rhone Shrine",
    0x20: "Shrine southwest of Moonbrooke", 0x21: "Shrine at the Cave to Rhone",
    0x22: "Shrine south of Midenhall", 0x2A: "Shrine west of Zahan",
    0x2B: "Cave to Hamlin", 0x2C: "Lake Cave B1", 0x2D: "Lake Cave B2",
    0x2E: "Sea Cave B1", 0x2F: "Sea Cave B2", 0x30: "Sea Cave B3 (first part)",
    0x31: "Sea Cave B3 (second part)", 0x32: "Sea Cave B4", 0x33: "Sea Cave B5",
    0x34: "Charlock Castle B1-B2", 0x35: "Charlock Castle B3-B5", 0x36: "Charlock Castle B4-B6",
    0x37: "Cave to Rhone B1", 0x38: "Cave to Rhone 1F", 0x39: "Cave to Rhone 2F (first part)",
    0x3A: "Cave to Rhone 2F (second part)", 0x3B: "Cave to Rhone 2F (third part)",
    0x3C: "Cave to Rhone 3F", 0x3D: "Cave to Rhone 4F", 0x3E: "Cave to Rhone 5F", 0x3F: "Cave to Rhone 6F",
    0x40: "Spring of Bravery", 0x43: "Cave to Rimuldar",
}
MAPS.update({0x23 + i: "Rubiss's Shrine B%d" % (i + 1) for i in range(7)})
MAPS.update({0x44 + i: "Hargon's Castle %dF" % (i + 2) for i in range(5)})
MAPS.update({0x49 + i: "Tower of the Moon %dF" % (i + 1) for i in range(7)})
MAPS.update({0x50 + i: "Lighthouse %dF" % (i + 1) for i in range(8)})
MAPS.update({0x58 + i: "Wind Tower %dF" % (i + 1) for i in range(8)})
MAPS.update({0x60 + i: "Dragon's Horn South %dF" % (i + 1) for i in range(6)})
MAPS.update({0x66 + i: "Dragon's Horn North %dF" % (i + 1) for i in range(7)})

# A place is one name for the maps that belong together, the one you enter first. kind: the filter it is listed under.
PLACES = [
    ("Midenhall Castle", (0x03, 0x02, 0x04), "town"), ("Leftwyne", (0x05,), "town"),
    ("Cannock Castle", (0x06,), "town"), ("Hamlin", (0x07, 0x08), "town"),
    ("Moonbrooke Castle", (0x09, 0x0A), "town"), ("Lianport", (0x0B,), "town"),
    ("Tantegel Castle", (0x0C, 0x0D, 0x0E), "town"), ("Osterfair Castle", (0x0F,), "town"),
    ("Zahan", (0x10,), "town"), ("Tuhn", (0x11, 0x12), "town"), ("Wellgarth", (0x13, 0x14), "town"),
    ("Beran", (0x15,), "town"),
    ("Shrine northwest of Midenhall", (0x19,), "shrine"), ("Shrine south of Midenhall", (0x22,), "shrine"),
    ("Shrine southwest of Cannock", (0x1A,), "shrine"), ("Shrine southwest of Moonbrooke", (0x20,), "shrine"),
    ("Shrine northwest of Lianport", (0x1B,), "shrine"), ("Shrine southeast of Rimuldar", (0x1C,), "shrine"),
    ("Shrine west of Zahan", (0x2A,), "shrine"), ("Fire Shrine", (0x1E,), "shrine"),
    ("Shrine northwest of Beran", (0x1D,), "shrine"), ("Shrine at the Cave to Rhone", (0x21,), "shrine"),
    ("Rhone Shrine", (0x1F,), "shrine"), ("Rubiss's Shrine", tuple(range(0x23, 0x2A)), "shrine"),
    ("Spring of Bravery", (0x40,), "cave"), ("Lake Cave", (0x2C, 0x2D), "cave"),
    ("Cave to Hamlin", (0x2B,), "cave"), ("Wind Tower", tuple(range(0x58, 0x60)), "cave"),
    ("Dragon's Horn South", tuple(range(0x60, 0x66)), "cave"),
    ("Dragon's Horn North", tuple(range(0x66, 0x6D)), "cave"),
    ("Cave to Rimuldar", (0x43,), "cave"), ("Charlock Castle", (0x34, 0x35, 0x36, 0x18), "cave"),
    ("Lighthouse", tuple(range(0x50, 0x58)), "cave"), ("Tower of the Moon", tuple(range(0x49, 0x50)), "cave"),
    ("Sea Cave", tuple(range(0x2E, 0x34)), "cave"), ("Cave to Rhone", tuple(range(0x38, 0x40)) + (0x37,), "cave"),
    ("Hargon's Castle", (0x00, 0x16, 0x44, 0x45, 0x46, 0x47, 0x48, 0x17), "cave"),
]
PLACE_OF = {m: i for i, (_, maps, _) in enumerate(PLACES) for m in maps}

ATLAS_FILTERS = [("town", "Towns and castles"), ("shrine", "Shrines"), ("cave", "Caves and towers"),
                 ("quest", "Quest spots"), ("chest", "Chests"), ("find", "Hidden things"), ("fight", "Fixed fights"),
                 ("door", "Locked doors"), ("stairs", "Stairs and exits"), ("zone", "Monster zones"),
                 ("route", "Route"), ("names", "Names")]

# ---- the kinds of ground as this module keeps them: one code per node ----
(WALL, OPEN, WOOD, HILL, SWAMP, STRIPES, BARRIER, LAVA, WATER, WAY, GATE, SILVER, GOLD, JAIL, DOOR, PIT, SHAFT,
 SEA, GUARD, PERSON, HERE) = range(21)           # somebody who never moves: PERSON perhaps, HERE for sure
CODE_OF_GROUND = {0: OPEN, 1: WAY, 2: WAY, 3: GATE, 4: WATER, 5: WOOD, 6: HILL, 7: SWAMP, 8: STRIPES, 9: BARRIER,
                  10: OPEN}
TOWN_DOORS = {0x18: SILVER, 0x19: GOLD, 0x1A: JAIL}
NO_WADING = (0x2C, 0x2D, 0x40)                   # bank 15 $D400: pools stop the party in these maps
LAVA_MAPS = range(0x2E, 0x34)                    # bank 6 $A12F: pools are lava here, 1 HP a step
PIT_MAPS = range(0x38, 0x40)                     # bank 15 $D61A: the top right quarter of a pool cell is a pit
SHAFT_MAPS = range(0x61, 0x65)                   # bank 15 $D5E9: a carved cell is the open shaft down to 1F
HARM = {SWAMP: 2, LAVA: 1, STRIPES: 15, BARRIER: 30}        # HP a step for each hero without protection
KEYS = {SILVER: "Silver Key", GOLD: "Golden Key", JAIL: "Jailor's Key", DOOR: "Silver or Golden Key"}

# Tiles of the world map that the story changes (bank 15 $DFA7 and on).
GONE = frozenset((x, y) for x in (0x5E, 0x5F) for y in (0xA4, 0xA5))             # Hargon's Castle after Malroth
CANAL = frozenset((0x44, y) for y in (0x86, 0x87, 0x88))                         # behind the watergate of Tuhn
RHONE_MOUTH = (0x73, 0xC5)                                                       # a mountain until the Eye is used
SHOALS = frozenset((x, y) for x in range(0xB2, 0xB9) for y in range(0xA3, 0xAC))  # around the Sea Cave

# People who stand in the only way until something has happened: (map, their tiles, field of Means, value it needs,
# words). Found by looking for people whose tile cuts a map in two; all three seen in the running game.
GUARDS = [
    (0x1A, ((3, 4), (4, 4)), "size", 2, "the guards let nobody pass alone, come with the Prince of Cannock"),
    (0x20, ((4, 4),), "size", 3, "the guard lets you pass only when all three are together"),
    (0x0B, ((16, 7),), "quay", True, "the ship owner lets you pass when the Gremlins are beaten: talk to him"),
]

OWNER = (0x0B, 16, 7)  # he is back at every visit, so it takes a talk each time (seen in the running game)

STEP = 4               # cost of a plain step; the other costs are measured in quarters of a step
USE_KEY = 16           # the menu work of opening a door
LOCKED = 4000          # a door without its key, a guard: only when there is no other way, so that it can be named
DETOUR = 12            # falls, shafts and story items: not for saving a step or two
PITFALL = 2000         # a pit lands at random: only for what nothing else leads to (the Thunder Sword)
AROUND = 250           # past a person who never moves, on another map: he may be gone by now, the story removes some
LEAVE = 24             # off the edge of a map: two screens load, so nobody walks through a castle to save a step
EXTRA = {"edge": LEAVE, "fall": DETOUR, "shaft": DETOUR, "charm": DETOUR, "eye": DETOUR, "pit": PITFALL}
INF = 1 << 30

WAYS = ("UP", "RIGHT", "DOWN", "LEFT")
DELTA = ((0, -1), (1, 0), (0, 1), (-1, 0))
SIDES = ("north", "east", "south", "west")

# Names of the items that are part of the story. Hook: the module with the shops and items fills in the rest with
# ITEM_NAMES.update(...); until then a chest with anything else says "item 60".
ITEM_NAMES = {
    0x0F: "Sword of Erdrick", 0x10: "Thunder Sword", 0x13: "Water Flying Cloth", 0x1B: "Armor of Erdrick",
    0x20: "Shield of Erdrick", 0x23: "Helmet of Erdrick", 0x24: "Token of Erdrick", 0x25: "Tresures",
    0x26: "Moon Fragment", 0x27: "Charm of Rubiss", 0x28: "Eye of Malroth", 0x29: "Leaf of the World Tree",
    0x2A: "Echoing Flute", 0x2B: "Mirror of Ra", 0x2C: "Dew's Yarn", 0x2D: "Magic Loom", 0x2E: "Cloak of Wind",
    0x37: "Golden Key", 0x38: "Silver Key", 0x39: "Jailor's Key", 0x3A: "Watergate Key",
}
CREST_NAMES = {0x01: "Sun Crest", 0x02: "Stars Crest", 0x04: "Moon Crest", 0x08: "Water Crest", 0x10: "Life Crest"}


def item_name(i):
    return ITEM_NAMES.get(i, "item %d" % i)


def loot_name(row):
    """What a row of D["events"]["chests"] or ["search"] holds."""
    kind = row["kind"]
    if kind == "item":
        return item_name(row["item"])
    if kind == "gold":
        return "%d-%d gold" % tuple(row["gold"])
    if kind == "crest":
        return CREST_NAMES.get(row["crest"], "a crest")
    return "trapped" if kind == "trap" else "empty"


# --------------------------------------------------------------------------
# DIRECTIONS
# --------------------------------------------------------------------------
def around(d):
    """A difference of two world coordinates, the short way round: the world wraps on all four sides."""
    return (d + 128) % 256 - 128


def compass(dx, dy):
    """dx > 0 = east, dy > 0 = south (game coordinates)."""
    if dx == 0 and dy == 0:
        return "YOU ARE HERE"
    parts = []
    if dy:
        parts.append("%d %s" % (abs(dy), "south" if dy > 0 else "north"))
    if dx:
        parts.append("%d %s" % (abs(dx), "east" if dx > 0 else "west"))
    return " · ".join(parts)


def rel(x, y, x0, y0):
    """Where the world tile (x, y) lies, seen from (x0, y0)."""
    return compass(around(x - x0), around(y - y0))


# --------------------------------------------------------------------------
# WHAT THE PARTY CAN DO NOW
# --------------------------------------------------------------------------
class Means:
    """The part of a state that changes where a step leads: read from a Game, or given by name (tests, tools)."""
    FIELDS = ("watergate", "shoals", "rhone", "malroth", "aboard", "ship", "pier", "keys", "doors", "wet", "shock",
              "cloak", "charm", "eye", "size", "quay", "danger", "people")

    def __init__(self, **kw):
        self.watergate = self.shoals = self.rhone = self.malroth = self.aboard = False
        self.ship = None             # (map, x, y) where the ship waits, if the party may board it
        self.pier = False            # a ship lies at the pier of Lianport as well: so it is at every visit
        self.keys = frozenset()      # of SILVER, GOLD, JAIL
        self.doors = (None, ())      # (map, places already unlocked there), as the game notes them
        self.wet = self.shock = 1.0  # share of the living heroes hurt by swamp and lava, by stripes and barriers
        self.cloak = self.charm = self.eye = self.danger = False
        self.people = None           # (map, the tiles of those who never move and are there now); None: not known
        self.size, self.quay = 3, True                  # heroes in the party; the way to Lianport's quay is free
        for k, v in kw.items():
            setattr(self, k, v)
        self.key = tuple(getattr(self, k) for k in self.FIELDS)

    @classmethod
    def of(cls, g, danger=False, people=None):
        """From a state.Game. World.means() knows the people as well."""
        ship = (g.ship_map,) + tuple(g.ship_pos) if g.ship_pos and not g.aboard else None
        worn = [set(i for i, w in h.bag if w) for h in g.party if h.present and h.alive]
        n = float(len(worn) or 1)
        if g.calm:                                      # nothing hurts after Malroth
            worn = []
        shock = 0 if g.stepguard else sum(ARMOR_ERDRICK not in w for w in worn)
        have = ((SILVER, SILVER_KEY), (GOLD, GOLDEN_KEY), (JAIL, JAILORS_KEY))
        return cls(watergate=bool(g.watergate), shoals=bool(g.shoals), rhone=bool(g.rhone), malroth=bool(g.malroth),
                   aboard=g.aboard, ship=ship, pier=bool(g.ship & 3) and g.map != LIANPORT, keys=frozenset(k for k, i in have if g.has(i)),
                   doors=(g.map, tuple(sorted(g.unlocked))) if g.unlocked and g.map != WORLD else (None, ()),
                   wet=round(sum(not w & {ARMOR_ERDRICK, WATER_CLOTH} for w in worn) / n, 2), shock=round(shock / n, 2),
                   cloak=any(i == CLOAK_WIND and w for h in g.party if h.present for i, w in h.bag),
                   charm=g.has(CHARM), eye=g.has(EYE), size=g.size, quay=bool(g.ship & 3), danger=danger,
                   people=people)


class Route(list):
    """The tiles [(map, x, y)] of a way, the first one is the party's. A stair or an entrance stands in it before the
    place it leads to. steps: key presses; keys: the presses themselves (None: an item is used); events: [(steps done,
    index, kind, side, tile passed or None)] for everything that is not a plain step; doors: [(map, x, y, code,
    key in the bag)]; guards: why people stand in the way; harm: HP an unprotected hero loses,
    barrier: the part of it Stepguard saves."""
    steps = harm = barrier = 0
    keys = events = doors = guards = ()


# --------------------------------------------------------------------------
# THE WORLD
# --------------------------------------------------------------------------
class World:
    def __init__(self, data):
        self.d = data
        md = self.md = data["maps"]
        self.ground = md["terrain"]
        self.rows = {WORLD: md["world"]}
        self.size = {WORLD: (256, 256)}
        self.zones = {}
        for k, q in md["maps"].items():
            m = int(k)
            self.rows[m], self.size[m] = q["rows"], (q["w"], q["h"])
            if q["zones"]:
                self.zones[m] = q["zones"]
        self.pier = tuple(md["pier"])
        self.at, self.edge, self.seam = {}, {}, {}      # (map, x, y) -> (to, kind); map -> to; (map, x, y) -> to
        self.links = []                                 # the stairs and entrances as a list, for the atlas
        for sm, sx, sy, tm, tx, ty, kind in md["links"]:
            to = (tm, tx, ty)
            if kind == "edge":
                self.edge[sm] = to
            elif kind == "seam":
                self.seam.setdefault((sm, sx, sy), to)
            elif kind == "charm":
                self.charm_to = to
            elif kind == "eye":
                self.eye_at, self.eye_to = (sm, sx, sy), to
            else:
                self.at[(sm, sx, sy)] = (to, kind)
                self.links.append((sm, sx, sy, tm, tx, ty, kind))
        self.chests, self.finds = {}, {}                # map -> rows of the game's two treasure lists
        for name, by in (("chests", self.chests), ("search", self.finds)):
            for c in data["events"][name]:
                by.setdefault(c["map"], []).append(c)
        # the people who never leave their tile: routes go round them when that is not much longer
        self.standing = {int(m): [tuple(p) for p in v] for m, v in data["events"]["standing"].items()}
        # chests that stand on a map without being in that list: the game opens them and says "But it was empty"
        self.empty = {}
        for m, rows in self.rows.items():
            for y, r in enumerate(rows) if m not in (WORLD, PROLOGUE) else ():
                for x, c in enumerate(r):
                    if c == CHEST_TILE and (x, y) not in {(q["x"], q["y"]) for q in self.chests.get(m, ())}:
                        self.empty.setdefault(m, []).append((x, y))
        self.coast = self._coast = None                 # how the game picks the squares of a coast (pictures.py)
        self.squares = {}                               # map -> name of its set of squares (pictures.py)
        self._graph = None
        self._fields = []                               # the last few searches, newest first
        self._static = {}                               # what is worked out once: marks, areas, monsters

    def means(self, g, danger=False):
        people = None
        if g.people is not None and g.map in self.standing:
            people = (g.map, tuple(p for p in self.standing[g.map] if p in g.people))
        return Means.of(g, danger, people)

    # -- tiles -------------------------------------------------------------------
    def inside(self, m, x, y):
        w, h = self.size[m]
        return 0 <= x < w and 0 <= y < h

    def tile(self, m, x, y, means=None):
        """The tile number at a place, with the changes the story makes (bank 15 $DFA7); without `means` as the
        ROM has it."""
        f = means
        if m == WORLD:
            x, y = x & 255, y & 255
            t = int(self.rows[WORLD][y][x], 32)
            if f is None:
                return t
            if f.malroth and (x, y) in GONE:
                return 2                                # sand
            if f.watergate and (x, y) in CANAL:
                return 4
            if not f.rhone and (x, y) == RHONE_MOUTH:
                return 5
            return 4 if f.shoals and t >= 0x13 and (x, y) in SHOALS else t
        if not self.inside(m, x, y):
            return 4 if m == 0x12 and f and f.watergate else self.md["maps"][str(m)]["border"]
        if m == 0x12 and f and f.watergate and y == 5 and x in (2, 3):
            return 4
        t = int(self.rows[m][y][x], 32)
        if f and f.doors[0] == m and self.is_door(m, t) and self.noted(m, x, y) in f.doors[1]:
            return 0
        return t

    @staticmethod
    def is_door(m, t):
        return t in TOWN_DOORS if tile_set(m) == 1 else m != WORLD and 0x18 <= t < 0x1C

    @staticmethod
    def noted(m, x, y):
        """How $051A (chests) and $052A (doors) write a place: caves and towers count cells of 2 by 2 tiles."""
        return (x >> 1, y >> 1) if m >= FIRST_CAVE else (x, y)

    def ground_at(self, m, x, y, means=None):
        """The game's ground number of a tile (0-15)."""
        t = self.tile(m, x, y, means)
        return self.ground[tile_set(m)][t] if t < 32 else 0

    def zone(self, m, x, y):
        z = self.zones.get(m)
        return z[y][x] if z and self.inside(m, x, y) else "0"

    def can_enter(self, m, x, y, means, aboard=False):
        """May the party go there? (bank 15 $D388). A closed door counts as blocked."""
        k = self.ground_at(m, x, y, means)
        if aboard:
            return k < 10
        if k == 4:
            here = (m, x & 255, y & 255) if m == WORLD else (m, x, y)
            return means.ship == here or means.pier and self.pier == here
        return m not in NO_WADING if k == 10 else k < 10

    # -- one step ----------------------------------------------------------------
    def step(self, m, x, y, way, means, aboard=False):
        """Where one step leads: (map, x, y, kind, aboard after it), or None when something is in the way.
        way: 0 up, 1 right, 2 down, 3 left. kind: walk, door, board, land, sail, enter, down, up, gate, sea, seam,
        edge, fall, shaft; "pit" has no x, y, because the game draws the landing place at random."""
        dx, dy = DELTA[way]
        nx, ny = x + dx, y + dy
        if m == WORLD:
            nx, ny = nx & 255, ny & 255
        kind = "sail" if aboard else "walk"
        s = tile_set(m)
        t = self.tile(m, nx, ny, means)
        k = self.ground[s][t] if t < 32 else 0
        if not self.can_enter(m, nx, ny, means, aboard):
            need = (TOWN_DOORS.get(t),) if s == 1 else (SILVER, GOLD)
            if aboard or not self.is_door(m, t) or not means.keys.intersection(need):
                return None
            kind = "door"
        after = aboard
        if aboard and k != 4:
            kind, after = "land", False
        elif not aboard and k == 4:
            return (m, nx, ny, "board", True)
        ins = self.inside(m, nx, ny)
        if s == 2 and (not ins or self.zone(m, nx, ny) != self.zone(m, x, y)) and (m, nx, ny) in self.seam:
            return self.seam[(m, nx, ny)] + ("seam", after)     # the game joins two maps here without a sign
        to = self.at.get((m, nx, ny))
        if to and (to[1] == "sea" or (k in (1, 2, 3) and not (k == 1 and self.ground_at(m, x, y, means) == 1))):
            return to[0] + (to[1], after)
        if not ins:
            if m in self.edge:
                return self.edge[m] + ("edge", after)
            if s >= 2:
                return self.fall(m, way, means.cloak) + ("fall", False)
        elif m in SHAFT_MAPS and t >> 2 == 1:
            return (0x60, nx, ny, "shaft", False)
        elif m in PIT_MAPS and t == 5:
            return (self.md["pits"][str(m)][0], None, None, "pit", False)
        return (m, nx, ny, kind, after)

    def fall(self, m, way, cloak):
        """Stepping off a cave or tower floor: one tile from the dungeon's door, and with the Cloak of Wind worn one
        more for every two floors (bank 15 $D557)."""
        tm, tx, ty, floor = self.md["outside"][str(m)]
        dx, dy = self.md["fall_step"][way]
        k = 1 + (floor >> 1 if cloak else 0)
        return (tm, (tx + dx * k) & 255, (ty + dy * k) & 255)

    def step_cost(self, m, x, y, means, aboard=False):
        """Cost of stepping onto a tile, in quarters of a plain step, or None when it cannot be walked on."""
        c = self._codes(means)[0].translate(self._table(means))[self.node(m, x, y, aboard)]
        return None if not c else LOCKED if c == 255 else c

    # -- nodes -------------------------------------------------------------------
    def node(self, m, x, y, aboard=False):
        if m == WORLD:
            return (y & 255) << 8 | (x & 255) | (SHIP if aboard else 0)
        base, stride = self.graph().base["harbour" if aboard and m == LIANPORT else m]
        return base + (y + 1) * stride + x + 1

    def where(self, n):
        """(map, x, y, aboard) of a node."""
        if n < 2 * SHIP:
            return WORLD, n & 255, n >> 8 & 255, n >= SHIP
        G = self._graph
        i = bisect_right(G.starts, n) - 1
        m = G.order[i]
        y, x = divmod(n - G.starts[i], G.strides[i])
        return (LIANPORT, x - 1, y - 1, True) if m == "harbour" else (m, x - 1, y - 1, False)

    def graph(self):
        if self._graph is None:
            Graph(self)
        return self._graph

    def _codes(self, means):
        """(the ground codes of all nodes with the changes of the story, the entrances that are gone)."""
        c, off = bytearray(self.graph().codes), set()
        water = list(CANAL) if means.watergate else []
        if means.shoals:
            water += [(x, y) for x, y in SHOALS if int(self.rows[WORLD][y][x], 32) >= 0x13]
        for x, y in water:
            c[y << 8 | x], c[y << 8 | x | SHIP] = WATER, SEA
        if means.malroth:
            off.update(y << 8 | x for x, y in GONE)
            for n in off:
                c[n] = WOOD
        if not means.rhone:
            c[RHONE_MOUTH[1] << 8 | RHONE_MOUTH[0]] = WALL
        m, places = means.doors
        k = 2 if places and m >= FIRST_CAVE else 1
        for px, py in places:
            for x, y in ((px * k + i, py * k + j) for j in range(k) for i in range(k)):
                if self.inside(m, x, y) and c[self.node(m, x, y)] in KEYS:
                    c[self.node(m, x, y)] = OPEN
        if means.people:
            m, there = means.people
            for x, y in self.standing[m]:
                n = self.node(m, x, y)
                if c[n] == PERSON and (m, x, y) != OWNER:
                    c[n] = HERE if (x, y) in there else self.graph().under[n]
        for m, tiles, field, need, _ in GUARDS:
            if getattr(means, field) < need:
                for x, y in tiles:
                    c[self.node(m, x, y)] = GUARD
        return c, off

    def _table(self, means):
        """The cost of every ground code as a table for bytes.translate(): 0 blocked, 255 a door without its key
        or somebody in the way. Ground where monsters come more often costs a little more, with means.danger a lot more."""
        hp = 2 * STEP
        t = {OPEN: STEP, WOOD: STEP + 1, HILL: STEP + 2, SWAMP: STEP + int(2 * hp * means.wet),
             LAVA: STEP + int(hp * means.wet), STRIPES: STEP + int(15 * hp * means.shock),
             BARRIER: STEP + int(30 * hp * means.shock), WAY: STEP, GATE: STEP, SHAFT: STEP, PERSON: AROUND,
             SEA: STEP if means.ship or means.pier or means.aboard else 0}
        if means.danger:
            r = self.d["monsters"]["rates"]             # grass, room, dungeon, sea, forest, hill, swamp, deep
            for code, i in ((WOOD, 4), (HILL, 5), (SWAMP, 6)):
                t[code] += max(0, r[i] - r[0])
        for code in KEYS:
            t[code] = STEP + USE_KEY if means.keys & ({SILVER, GOLD} if code == DOOR else {code}) else 255
        t[GUARD] = t[HERE] = 255
        return bytes(t.get(i, 0) for i in range(256))

    # -- routes ------------------------------------------------------------------
    def route(self, g, goal, limit=400000, danger=False):
        """The cheapest way from the party to the goal as a Route, or None. danger=True keeps off the ground where
        monsters come more often. limit: give up after so many tiles."""
        return self.find((g.map,) + self.spot(g), goal, self.means(g, danger), limit)

    def spot(self, g):
        """Where the party is. Stepping over the rim of a map leaves x or y one outside of it (255 for -1) until the next
        map is there, up to three seconds in a fall: the last tile counts then, or the route would vanish."""
        if g.map not in self.size or self.inside(g.map, g.x, g.y):
            return g.x, g.y
        w, h = self.size[g.map]
        return tuple(0 if v > 200 else min(v, n - 1) for v, n in ((g.x, w), (g.y, h)))

    def find(self, start, goal, means, limit=400000):
        key = (tuple(goal), means.key)
        for i, f in enumerate(self._fields):
            if f.key == key:
                if i:
                    self._fields.insert(0, self._fields.pop(i))
                break
        else:
            f = Field(self, goal, means, key)
            self._fields = [f] + self._fields[:3]
        return f.path(tuple(start), limit)

    def describe_route(self, path):
        """One line: the length, the next thing to do, doors and ground that hurts."""
        if not path or len(path) < 2:
            return "You are on the spot."
        steps = getattr(path, "steps", 0) or len(path) - 1
        s = "Route: %d step%s" % (steps, "" if steps == 1 else "s")
        nxt = self.next_turn(path)
        if nxt:
            s += " · next: " + nxt
        doors = getattr(path, "doors", ())
        if doors:
            s += " · %d locked door%s on the way" % (len(doors), "" if len(doors) == 1 else "s")
            lack = sorted(set(KEYS[d[3]] for d in doors if not d[4]))
            if lack:
                s += " (you still need the %s)" % " and the ".join(lack)
        for words in getattr(path, "guards", ()):
            s += " · " + words
        if getattr(path, "harm", 0):
            s += " · the ground costs %d HP a hero" % path.harm
            if path.barrier:
                s += ", %s with Stepguard" % ("%d" % (path.harm - path.barrier) if path.harm > path.barrier else "none")
        return s

    def next_turn(self, path):
        """The first thing on a route that is more than a step, in words; "" when it is a plain walk."""
        m, x, y = path[0]
        for done, i, kind, side, w in getattr(path, "events", ()):
            if kind in ("seam", "door"):                # a seam does not show on the screen
                continue
            a, b = path[i], path[i + (2 if w else 1)]
            far = "%d step%s away" % (done + 1, "" if done == 0 else "s")
            name = MAPS.get(b[0], "?")
            if kind == "enter":
                if b[0] in PLACE_OF:
                    name = PLACES[PLACE_OF[b[0]]][0]
                return "enter %s, %s" % (name, rel(w[1], w[2], x, y) if m == WORLD else far)
            if kind == "board":
                return "go aboard your ship, %s" % (rel(b[1], b[2], x, y) if m == b[0] == WORLD else far)
            if kind == "land":
                return "sail %s and go ashore" % rel(b[1], b[2], x, y) if m == b[0] == WORLD else "go ashore, %s" % far
            if kind == "sea":
                return "sail out of the harbour at (%d,%d), %s" % (w[1], w[2], far)
            if kind in ("down", "up"):
                return "stairs %s at (%d,%d) to %s, %s" % (kind, w[1], w[2], name, far)
            if kind == "gate":
                return "travel door at (%d,%d) to %s, %s" % (w[1], w[2], name, far)
            if kind == "edge":
                return "walk off the %s edge to %s, %s" % (side, "the overworld" if b[0] == WORLD else name, far)
            if kind == "fall":
                return "step off the %s side, you land outside, %s" % (side, far)
            if kind == "shaft":
                return "drop down the shaft to %s, %s" % (name, far)
            if kind == "pit":
                return "step into the pit at (%d,%d), it drops you to %s, %s" % (w[1], w[2], name, far)
            if kind == "charm":
                return "use the Charm of Rubiss, it breaks the illusion"
            if kind == "eye":
                return "use the Eye of Malroth at (%d,%d), it takes you up, %s" % (
                    a[1], a[2], "%d steps away" % done if done else "right here")
        return ""

    # -- places on the world map ---------------------------------------------------
    def entrances(self):
        """{index into PLACES: [(x, y, map entered, "north" / ... or "")]}: the tiles of the world map that lead in;
        the two halves of a town count once."""
        if "entrances" not in self._static:
            out = {}
            for sm, sx, sy, tm, _, _, _ in sorted(self.links, key=lambda l: (l[2], l[1])):
                if sm == WORLD and tm in PLACE_OF:
                    spots = out.setdefault(PLACE_OF[tm], [])
                    if not any(abs(sx - x) + abs(sy - y) == 1 for x, y, _ in spots):
                        spots.append((sx, sy, tm))
            for pi, spots in out.items():
                named = []
                for x, y, tm in spots:
                    side = ""
                    if len(spots) > 1:
                        ox, oy, _ = next(s for s in spots if s[:2] != (x, y))
                        dx, dy = around(x - ox), around(y - oy)
                        side = ("east" if dx > 0 else "west") if abs(dx) > abs(dy) else "south" if dy > 0 else "north"
                    named.append((x, y, tm, side))
                out[pi] = named
            self._static["entrances"] = out
        return self._static["entrances"]

    def near(self, x, y):
        """A world tile in words, seen from the nearest town or castle: "12 south · 3 east of Cannock Castle"."""
        best = None
        for pi, spots in self.entrances().items():
            for ex, ey, _, _ in spots if PLACES[pi][2] == "town" else ():
                d = max(abs(around(x - ex)), abs(around(y - ey)))
                if best is None or d < best[0]:
                    best = (d, ex, ey, PLACES[pi][0])
        r = rel(x, y, best[1], best[2])
        return best[3] if r == "YOU ARE HERE" else "%s of %s" % (r, best[3])

    # -- monsters ----------------------------------------------------------------
    def enemies_at(self, g):
        return self.enemies(g.map, g.x, g.y, g.aboard)

    def enemies(self, m, x=0, y=0, ship=False):
        """The ids of the monsters of the random battles at a place, the commonest first."""
        return battle.encounter_ids(self.d, m, x, y, ship)

    def _kinds(self, f):
        return [i for i, _ in battle.formation_chances(self.d, f)]

    def enemy_names(self, ids, stats=True):
        rows = [self.d["monsters"]["monsters"][i - 1] for i in ids]
        return ", ".join("%s (HP %d, ATK %d)" % (r["name"], r["hp"], r["atk"]) if stats else r["name"] for r in rows)

    # -- drawing -----------------------------------------------------------------
    def palette(self, m):
        s = tile_set(m)
        if s < 2:
            return COL_TOWN if s else COL_WORLD
        return COL_DUN["water" if m in NO_WADING else "lava" if m in LAVA_MAPS else "pit" if m in PIT_MAPS
                       else "shaft" if m in SHAFT_MAPS else "floor"]

    def repaint(self, m, means):
        """[(x, y, colour, character)] of the tiles that do not look as the ROM has them: story changes and opened doors."""
        out = []
        if m == WORLD:
            if means.malroth:
                out += [(x, y, COL_WORLD["2"], "2") for x, y in sorted(GONE)]
            if means.watergate:
                out += [(x, y, COL_WORLD["4"], "4") for x, y in sorted(CANAL)]
            if not means.rhone:
                out.append(RHONE_MOUTH + (COL_WORLD["5"], "5"))
            if means.shoals:
                out += [(x, y, COL_WORLD["4"], "4") for x, y in sorted(SHOALS) if int(self.rows[WORLD][y][x], 32) >= 0x13]
        elif m == 0x12 and means.watergate:
            out += [(2, 5, COL_TOWN["4"], "4"), (3, 5, COL_TOWN["4"], "4")]
        elif means.doors[0] == m:
            floor = self.palette(m)["0"]
            out += [(x, y, floor, "0") for x, y, _ in self.doors(m, whole=True) if self.tile(m, x, y, means) == 0]
        return out

    def map_spec(self, g, path, goal, zoomed):
        """The live map for MapView: a window around the party on the world map (zoomed), or a whole map."""
        m, means = g.map, self.means(g)
        if m not in self.rows:
            return None
        w, h = self.size[m]
        px, py = self.spot(g)
        if m == WORLD and zoomed:                       # the window may hang over the rim: the world goes round
            vw = vh = SPAN
            x0, y0, z = px - SPAN // 2, py - SPAN // 2, MAP_W // SPAN
        else:
            x0 = y0 = 0
            vw, vh = w, h
            z = MAP_W / 256.0 if m == WORLD else max(2, min(MAP_W // w, 330 // h, 14))
        rects, labels = self.repaint(m, means), []
        for i, c in enumerate(self.chests.get(m, ()), 1):
            st = treasure_state(g, c)
            if st != "here":
                rects += self.gone_chest(c["x"], c["y"], st)
            elif z >= 9:
                labels.append((c["x"], c["y"], str(i)))
        for x, y in self.empty.get(m, ()):
            if chest_key(m, x, y) in g.opened:
                rects += self.gone_chest(x, y, "opened")
        on_map = [(x, y) for (pm, x, y) in (path or ()) if pm == m]
        mark = None
        if goal and goal[0] == "tile" and goal[1] == m:
            mark = (goal[2], goal[3])
        elif path and len(path) > 1:
            mark = on_map[-1]
            for _, i, kind, _, w_ in getattr(path, "events", ()):       # where this map is left
                if kind not in ("door", "board", "land"):
                    mark = w_[1:] if w_ else path[i][1:]
                    break
        return dict(base=("dw2", m), tiles=self.squares.get(str(m)), art=self.art(m), rows=self.rows[m], palette=self.palette(m), x0=x0, y0=y0, vw=vw, vh=vh, z=z,
                    rects=rects, labels=labels, path=on_map, goal=mark, player=(px, py), wrap=m == WORLD)

    def gone_chest(self, x, y, state):
        """The changed square of a chest: the floor once it is open, darker when what it held is already the party's."""
        return [(x, y, COL_OPENED, "0") if state == "opened" else (x, y, COL_OPENED)]

    def art(self, m):
        """The rows for the squares of the ROM where they are not the map's own: the sea along the coasts."""
        if m != WORLD or not self.coast:
            return None
        if self._coast is None:
            self._coast = pictures.coast(self.rows[WORLD], self.coast)
        return self._coast

    # -- the full-size map -------------------------------------------------------
    def areas(self):
        """The monster zones of the world map for the atlas: [(x0, y0, x1, y1, [lines])], equal neighbours joined."""
        if "areas" not in self._static:
            z = self.d["monsters"]["zones"]["world"]
            rows = self.rows[WORLD]

            def face(zx, zy):
                tiles = "".join(r[zx * 16:zx * 16 + 16] for r in rows[zy * 16:zy * 16 + 16])
                v = z[zy * 16 + zx]
                return (v & 63 if tiles.strip("45j") else None, v >> 6 if "4" in tiles else None)

            left = {(x, y): face(x, y) for y in range(16) for x in range(16)}
            out = []
            while left:
                x0, y0 = min(left, key=lambda p: (p[1], p[0]))
                f = left[(x0, y0)]
                x1, y1 = x0, y0
                while left.get((x1 + 1, y0)) == f:
                    x1 += 1
                while all(left.get((x, y1 + 1)) == f for x in range(x0, x1 + 1)):
                    y1 += 1
                for y in range(y0, y1 + 1):
                    for x in range(x0, x1 + 1):
                        del left[(x, y)]
                lines = []
                if f[0] is not None and f[0] != 63:
                    lines.append("Monsters on land: " + self.enemy_names(self._kinds(f[0])))
                if f[1] is not None:
                    lines.append("Monsters at sea: " + self.enemy_names(self._kinds(64 + f[1])))
                out.append((x0 * 16, y0 * 16, x1 * 16 + 15, y1 * 16 + 15, lines or ["No monsters here"]))
            self._static["areas"] = out
        return self._static["areas"]

    def _seam_spots(self, m):
        """One tile for every place where the floor goes on in another map: [(x, y, map)]."""
        left = {a[1:]: to[0] for a, to in self.seam.items() if a[0] == m and to[0] != m and self.inside(*a)
                and self.can_enter(m, a[1], a[2], Means())}
        out = []
        while left:
            first = min(left, key=lambda p: (p[1], p[0]))
            tm, todo, blob = left.pop(first), [first], [first]
            while todo:
                x, y = todo.pop()
                for dx, dy in DELTA:
                    if left.get((x + dx, y + dy)) == tm:
                        del left[(x + dx, y + dy)]
                        todo.append((x + dx, y + dy))
                        blob.append((x + dx, y + dy))
            out.append(blob[len(blob) // 2] + (tm,))
        return out

    def marks(self, m):
        """What lies on a map and never changes: marks for the atlas, status "info" (quest spots and the status of a
        place are the plugin's). A place's mark has its index as "place", a chest or hidden thing its row
        of D["events"] as "loot"."""
        key = ("marks", m)
        if key in self._static:
            return self._static[key]
        out = []

        def add(x, y, kind, name, lines, goto=None, label=False, **more):
            out.append(dict(more, x=x, y=y, kind=kind, name=name, status="info", lines=lines, goto=goto, label=label))

        for pi, spots in sorted(self.entrances().items()) if m == WORLD else ():
            for x, y, tm, side in spots:
                name, _, kind = PLACES[pi]
                add(x, y, kind, name + (" (%s entrance)" % side if side else ""), [], tm, True, place=pi)
        for i, c in enumerate(self.chests.get(m, ()), 1):
            add(c["x"], c["y"], "chest", "%d %s" % (i, loot_name(c)), ["Chest: %s" % loot_name(c)], loot=c)
        for x, y in self.empty.get(m, ()):
            add(x, y, "chest", "Empty chest", ["This chest holds nothing"], bare=True)
        for c in self.finds.get(m, ()):
            if c["x"] is not None:
                add(c["x"], c["y"], "find", loot_name(c),
                    ["Hidden here: %s. Stand on the tile and search" % loot_name(c)], loot=c)
        for x, y, code in self.doors(m):
            add(x, y, "door", "Door", ["Locked door: %s" % KEYS[code]])
        for sm, x, y, tm, _, _, kind in self.links:
            if sm == m != WORLD:
                word = {"up": "Stairs up", "down": "Stairs down", "gate": "Travel door",
                        "sea": "The way out to sea"}[kind]
                add(x, y, "stairs", "To %s" % MAPS[tm], ["%s to %s" % (word, MAPS[tm])], tm)
        for x, y, tm in self._seam_spots(m):
            add(x, y, "stairs", "To %s" % MAPS[tm], ["The floor goes on in %s" % MAPS[tm]], tm)
        E, rows = self.d["events"], self.d["monsters"]["monsters"]
        for q in E["minions"]:
            if q["map"] == m:
                n = rows[q["monster"] - 1]["name"]
                add(q["x"], q["y"], "fight", n, ["%s attacks whoever steps here" % n], label=True, bit=q["bit"])
        for name, fight in (("lianport_fight", 0), ("clowns_1", 6)):
            tm, x, y = E["tiles"][name]
            if tm == m:
                troop = ", ".join("%d %s" % (n, rows[i - 1]["name"]) for i, n in E["battles"][fight]["monsters"])
                add(x, y, "fight", troop, ["A fight waits here: %s" % troop], label=True)
        self._static[key] = out
        return out

    def doors(self, m, whole=False):
        """[(x, y, code)] of the locked doors of a map. A door in a cave or tower is 2 by 2 tiles: it is given once,
        by its upper left tile, or tile by tile with whole=True."""
        if m == WORLD:
            return []
        want = {"o": SILVER, "p": GOLD, "q": JAIL} if tile_set(m) == 1 else \
            {c: DOOR for c in ("opqr" if whole else "o")}
        return [(x, y, want[c]) for y, row in enumerate(self.rows[m]) for x, c in enumerate(row) if c in want]

    def notes(self, m):
        """Lines about a map that its marks do not say."""
        out = []
        if m in self.edge:
            to = self.edge[m][0]
            out.append("Walk off the edge to get to %s" % ("the overworld" if to == WORLD else MAPS[to]))
        elif m >= FIRST_CAVE and any(r[3] == "fall" and self.where(r[0])[0] == m
                                     for rows in self.graph().into(False).values() for r in rows):
            out.append("Stepping off the edge drops you outside, beside the entrance")
        if m in PIT_MAPS and any("5" in r for r in self.rows[m]):
            out.append("The dark tiles are pits: in the game they look like plain floor")
        if m != WORLD and self.enemies(m):
            out.append("Monsters: " + self.enemy_names(self.enemies(m)))
        for c in self.finds.get(m, ()):
            if c["x"] is None:
                out.append("%s: search any tile, 1 chance in %d each time" % (loot_name(c), c["one_in"]))
        return out

    def order(self):
        """The maps in the order of PLACES, the world first."""
        return [WORLD] + [m for _, maps, _ in PLACES for m in maps]

    def atlas_maps(self, g=None, path=None):
        """{map: the part of an atlas map this module knows}: name, rows, palette, notes, marks, areas, path, rects.
        Lists and marks are new on every call, so the plugin may add to them; `status` is None until it does."""
        on = {}
        for pm, x, y in path or ():
            on.setdefault(pm, []).append((x, y))
        means = self.means(g) if g is not None else Means()
        out = {}
        for m in self.order():
            if ("notes", m) not in self._static:
                self._static[("notes", m)] = self.notes(m)
            marks, rects = [], self.repaint(m, means)
            for mk in self.marks(m):
                mk = dict(mk, lines=list(mk["lines"]))
                row, bare = mk.pop("loot", None), mk.pop("bare", False)
                if bare and g is not None and g.map == m and chest_key(m, mk["x"], mk["y"]) in g.opened:
                    mk["lines"].append("Opened")
                    rects += self.gone_chest(mk["x"], mk["y"], "opened")
                st = treasure_state(g, row, mk["kind"] == "chest") if row is not None and g is not None else "here"
                if st != "here":
                    mk["lines"].append({"taken": "You have it", "opened": "Opened",
                                        "other spot": "Not here now: the dog stands at the other spot"}[st])
                    if st == "taken":
                        mk["status"] = "done"
                    if mk["kind"] == "chest":
                        rects += self.gone_chest(mk["x"], mk["y"], st)
                marks.append(mk)
            out[m] = dict(name=MAPS[m], status=None, tiles=self.squares.get(str(m)), art=self.art(m), rows=self.rows[m], palette=self.palette(m),
                          notes=list(self._static[("notes", m)]), marks=marks,
                          areas=self.areas() if m == WORLD else [], path=on.get(m, []), rects=rects)
        return out


# --------------------------------------------------------------------------
# THE GRAPH
# --------------------------------------------------------------------------
class Graph:
    """What never changes: a ground code per node, and every step that is not "go to the next tile", by the node it
    ends on: into(cloak)[node] = [(from node, extra cost, node of the tile passed or -1, kind, way)]. through[node]
    lists the neighbours a tile is entered from by a plain step, where that is not all of them (stairs, seams, shafts).
    special[node] is 1 when a node is in one of the two."""

    def __init__(self, W):
        self.W = W
        cv = [{DIGITS[t]: CODE_OF_GROUND.get(W.ground[s][t], WALL) for t in range(32)} for s in range(4)]
        cv[1].update({DIGITS[t]: c for t, c in TOWN_DOORS.items()})
        for s in (2, 3):
            cv[s].update({DIGITS[t]: DOOR for t in range(0x18, 0x1C)})
        sea = bytes(SEA if i == WATER else 0 for i in range(256))
        foot = "".join(W.rows[WORLD]).translate({ord(c): v for c, v in cv[0].items()}).encode("latin-1")
        self.codes = codes = bytearray(foot + foot.translate(sea))
        self.base, self.starts, self.order, self.strides = {}, [], [], []
        for name in sorted(m for m in W.rows if m not in (WORLD, PROLOGUE)) + ["harbour"]:
            m = LIANPORT if name == "harbour" else name
            t = dict(cv[tile_set(m)])
            for maps, code in ((NO_WADING, WALL), (LAVA_MAPS, LAVA), (SHAFT_MAPS, SHAFT)):
                if m in maps:
                    t.update((c, code) for c in "4567")
            if m in PIT_MAPS:
                t["5"] = PIT
            t = {ord(c): v for c, v in t.items()}
            w = W.size[m][0]
            self.base[name] = (len(codes), w + 2)
            self.starts.append(len(codes))
            self.order.append(name)
            self.strides.append(w + 2)
            rim = bytes(w + 2)
            part = rim + b"".join(b"\0" + r.translate(t).encode("latin-1") + b"\0" for r in W.rows[m]) + rim
            codes.extend(part.translate(sea) if name == "harbour" else part)
        self.under = {}                                 # what the people stand on
        for m, spots in W.standing.items():
            for x, y in spots if m in self.base else ():
                n = self.base[m][0] + (y + 1) * self.base[m][1] + x + 1
                if W.inside(m, x, y) and codes[n] in (OPEN, WOOD, HILL, SWAMP, STRIPES, BARRIER, LAVA):
                    self.under[n], codes[n] = codes[n], PERSON
        W._graph = self                                 # node() and where() work from here on
        self.special = bytearray(len(codes))
        self.through = {}
        self._into = {False: {}, True: {}}              # without and with the Cloak of Wind: a fall lands elsewhere
        self._build()

    def into(self, cloak):
        return self._into[cloak]

    def _note(self, a, r, w=-1, way=None, cloaks=(False, True)):
        """One special step from node a, with the result r of World.step()."""
        to = self.W.node(r[0], r[1], r[2], r[4])
        for c in cloaks:
            self._into[c].setdefault(to, []).append((a, EXTRA.get(r[3], 0), w, r[3], way))
        self.special[to] = 1

    def _build(self):
        W, codes = self.W, self.codes
        walked = frozenset(range(21)) - {WALL, WATER, PIT, SHAFT}
        free = {c: Means(rhone=True, keys=frozenset((SILVER, GOLD, JAIL)), cloak=c) for c in (False, True)}

        # tiles that lead elsewhere when stepped on: from every neighbour, on foot and aboard
        spots = set(W.at) | set(W.seam)
        for m in SHAFT_MAPS:
            spots.update((m, x, y) for y, r in enumerate(W.rows[m]) for x, c in enumerate(r) if c in "4567")
        for m, x, y in spots:
            ins, plain = W.inside(m, x, y), []
            w = W.node(m, x, y) if ins else -1
            for way, (dx, dy) in enumerate(DELTA):
                ax, ay = x - dx, y - dy
                if m != WORLD and not W.inside(m, ax, ay):
                    continue
                for aboard in (False, True) if m in (WORLD, LIANPORT) else (False,):
                    a = W.node(m, ax, ay, aboard)
                    r = W.step(m, ax & 255, ay & 255, way, free[False], aboard) if codes[a] in walked else None
                    if r is None:
                        continue
                    if r[3] in ("walk", "door"):
                        plain.append(a)
                    elif r[3] not in ("sail", "land"):
                        self._note(a, r, w if r[3] != "seam" else -1, way)
            if ins:
                self.through[w] = tuple(plain)
                self.special[w] = 1
            if W.at.get((m, x, y), (0, ""))[1] == "sea":
                w = W.node(m, x, y, True)               # sailing onto it leads out
                self.through[w] = ()
                self.special[w] = 1

        # over the rim of a map
        for m, (w, h) in W.size.items():
            for y in range(h) if m not in (WORLD, PROLOGUE) else ():
                for x in range(w) if y in (0, h - 1) else (0, w - 1):
                    a = W.node(m, x, y)
                    for way, (dx, dy) in enumerate(DELTA) if codes[a] in walked else ():
                        for cloak in (False, True) if not W.inside(m, x + dx, y + dy) else ():
                            r = W.step(m, x, y, way, free[cloak])
                            if r and r[3] in ("edge", "fall"):
                                self._note(a, r, -1, way, (cloak,))

        # pits: one may land on any of the places the game draws from
        for m in PIT_MAPS:
            tm, xs, ys = W.md["pits"][str(m)]
            land = [(tm, x, y, "pit", False) for x in xs for y in ys if codes[W.node(tm, x, y)] in walked]
            for y, row in enumerate(W.rows[m]):
                for x, c in enumerate(row):
                    for way, (dx, dy) in enumerate(DELTA) if c == "5" else ():
                        if W.inside(m, x - dx, y - dy) and codes[W.node(m, x - dx, y - dy)] in walked:
                            for to in land:
                                self._note(W.node(m, x - dx, y - dy), to, W.node(m, x, y), way)

        # the two story items that move the party, and going ashore inside Lianport
        for y in range(W.size[ILLUSION][1]):
            for x in range(W.size[ILLUSION][0]):
                if codes[W.node(ILLUSION, x, y)] in walked:
                    self._note(W.node(ILLUSION, x, y), W.charm_to + ("charm", False))
        self._note(W.node(*W.eye_at), W.eye_to + ("eye", False))
        w, h = W.size[LIANPORT]
        for y in range(h):
            for x in range(w):
                a = W.node(LIANPORT, x, y, True)
                for way in range(4) if codes[a] else ():
                    r = W.step(LIANPORT, x, y, way, free[False], True)
                    if r and r[3] == "land":
                        self._note(a, r, -1, way)


# --------------------------------------------------------------------------
# THE SEARCH
# --------------------------------------------------------------------------
class Field:
    """The cost of the way to one goal from every node searched so far: Dijkstra backwards from the goal, with the
    open nodes in buckets of equal cost. It stops as soon as the party's tile is reached, and goes on when asked for a
    tile it does not know yet."""

    def __init__(self, W, goal, means, key):
        self.W, self.goal, self.means, self.key = W, tuple(goal), means, key
        G = self.G = W.graph()
        self.codes, self.off = W._codes(means)
        self.cost = self.codes.translate(W._table(means))
        self.into = G.into(means.cloak)
        self.special = bytearray(G.special)
        self.through = {}                               # what is different in this search: the goal and the ship
        for m, x, y in {means.ship, W.pier if means.pier else None} - {None}:
            n = W.node(m, x, y, True) if W.inside(m, x, y) else -1
            if n >= 0 and self.codes[n] == SEA:         # aboard from the shore, or sailing over the spot
                self.through[n] = tuple(W.node(m, x + dx, y + dy, sea) for dx, dy in DELTA for sea in (False, True)
                                        if m == WORLD or W.inside(m, x + dx, y + dy))
                self.special[n] = 1
        self.dist = [INF] * len(self.cost)
        self.next = {}
        self.buckets, self.queue = {}, []
        self.settled, self.across = 0, False
        self._start(self._sources())
        self.last = (None, None)

    def _start(self, nodes):
        for n in nodes:
            self.dist[n] = 0
        if nodes:
            self.buckets[0] = list(nodes)
            heapq.heappush(self.queue, 0)

    def _sources(self):
        W, goal = self.W, self.goal
        if goal[0] == "map":                            # wherever one arrives in that map
            m = goal[1]
            return [n for n, rows in self.into.items()
                    if W.where(n)[0] == m and any(W.where(r[0])[0] != m for r in rows)]
        if goal[0] == "area":
            _, m, x0, y0, x1, y1 = goal
            spots = [W.node(m, x, y, sea) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)
                     for sea in ((False, True) if m == WORLD else (False,))]
            return [n for n in spots if self.cost[n]]
        _, m, x, y = goal
        n = W.node(m, x, y)
        if self.codes[n] == WATER and m in (WORLD, LIANPORT):
            n = W.node(m, x, y, True)
            if self.G.through.get(n) == ():             # the way out of the harbour
                self.through[n] = tuple(W.node(m, x + dx, y + dy, True) for dx, dy in DELTA)
            return [n]
        # the goal itself may be anything: a stair that is stepped on, a throne, the tile a person stands on
        self.through[n] = tuple(W.node(m, x + dx, y + dy, sea) for dx, dy in DELTA
                                for sea in ((False, True) if m == WORLD else (False,)))
        self.special[n] = 1
        return [n]

    def _across_counter(self):
        """Who stands behind a counter is talked to from the other side of it."""
        W, (_, m, x, y) = self.W, self.goal
        for dx, dy in DELTA:
            if tile_set(m) == 1 and W.inside(m, x + 2 * dx, y + 2 * dy) and W.rows[m][y + dy][x + dx] == "d":
                n = W.node(m, x + 2 * dx, y + 2 * dy)
                if self.cost[n] and self.dist[n] == INF:
                    yield n

    def search(self, start, limit):
        """Goes on until `start` is settled. True when the way from it is known."""
        dist, nxt, cost, buckets, queue = self.dist, self.next, self.cost, self.buckets, self.queue
        special, starts, strides = self.special, self.G.starts, self.G.strides
        while queue:
            d = queue[0]
            if dist[start] <= d:
                return True
            if self.settled > limit:
                return False
            heapq.heappop(queue)
            bucket = buckets.pop(d)
            self.settled += len(bucket)
            for b in bucket:
                if dist[b] != d:
                    continue                            # a cheaper way was found meanwhile
                c = cost[b] or STEP
                nd = d + (LOCKED if c == 255 else c)
                near = None
                if special[b]:
                    for a, extra, w, kind, _ in self.into.get(b, ()):
                        if nd + extra < dist[a] and cost[a] and self._open(w, kind):
                            dist[a] = nd + extra
                            nxt[a] = b
                            self._push(nd + extra, a)
                    near = self._plain(b)
                if near is None:
                    if b < SHIP:                        # the world map on foot: from land, or ashore from the ship
                        row = b & 0xFF00
                        near = [a if cost[a] else a | SHIP for a in
                                ((b - 256) & 0xFFFF, row | (b + 1) & 255, (b + 256) & 0xFFFF, row | (b - 1) & 255)]
                    elif b < 2 * SHIP:
                        row = b & 0x1FF00
                        near = ((b - 256) & 0xFFFF | SHIP, row | (b + 1) & 255, (b + 256) & 0xFFFF | SHIP,
                                row | (b - 1) & 255)
                    else:
                        s = strides[bisect_right(starts, b) - 1]
                        near = (b - s, b + 1, b + s, b - 1)
                for a in near:
                    if nd < dist[a] and cost[a]:
                        dist[a] = nd
                        nxt[a] = b
                        if nd in buckets:
                            buckets[nd].append(a)
                        else:
                            buckets[nd] = [a]
                            heapq.heappush(queue, nd)
        return dist[start] < INF

    def _push(self, d, a):
        if d in self.buckets:
            self.buckets[d].append(a)
        else:
            self.buckets[d] = [a]
            heapq.heappush(self.queue, d)

    def _plain(self, b):
        """The nodes a special tile is entered from by a plain step; None: all its neighbours."""
        if b in self.through:
            return self.through[b]
        return None if b in self.off else self.G.through.get(b)

    def _open(self, w, kind):
        """Is a special step possible now: the cave shown, the castle still there, the item in the bag?"""
        if kind in ("charm", "eye"):
            return getattr(self.means, kind)
        return w < 0 or (w not in self.off and self.codes[w] != WALL)

    def _reach(self, n, limit):
        if self.search(n, limit):
            return True
        if self.goal[0] == "tile" and not self.across and not self.queue:
            self.across = True
            self._start(list(self._across_counter()))
            return self.search(n, limit)
        return False

    def path(self, start, limit):
        if self.last[0] != (start, limit):              # the party stands still most of the time
            self.last = ((start, limit), self._path(start, limit))
        return self.last[1]

    def _path(self, start, limit):
        W, means, goal = self.W, self.means, self.goal
        m, x, y = start
        out = Route([start])
        if goal in (("map", m), ("tile", m, x, y)) or (
                goal[0] == "area" and goal[1] == m and goal[2] <= x <= goal[4] and goal[3] <= y <= goal[5]):
            return out
        if m not in W.rows or m == PROLOGUE or not W.inside(m, x, y):
            return None
        keys, events, doors = out.keys, out.events, out.doors = [], [], []
        out.guards = []
        n = W.node(m, x, y, means.aboard and m in (WORLD, LIANPORT))
        if self.cost[n]:
            if not self._reach(n, limit):
                return None
        else:                                           # put down where nobody walks (a throne, a mountain)
            best = None
            for way in range(4):
                r = W.step(m, x, y, way, means, means.aboard)
                a = W.node(r[0], r[1], r[2], r[4]) if r and r[1] is not None else None
                if a is not None and self._reach(a, limit) and (best is None or self.dist[a] < best[0]):
                    best = (self.dist[a], a, r, way)
            if best is None:
                return None
            _, n, r, way = best
            if r[3] not in ("walk", "sail"):
                events.append((0, 0, r[3], SIDES[way], None))
            keys.append(WAYS[way])
            out.append(r[:3])
        codes = self.codes
        while self.dist[n]:
            b = self.next[n]
            am, ax, ay, asea = W.where(n)
            bm, bx, by, bsea = W.where(b)
            kind = tile = None
            d = (around(bx - ax), around(by - ay)) if am == WORLD else (bx - ax, by - ay)
            if am == bm and d in DELTA:
                near = self._plain(b) if self.special[b] else None
                if near is None or n in near:
                    way = DELTA.index(d)
                    kind = "board" if bsea > asea else "land" if asea > bsea else "walk"
                    if codes[b] in KEYS:
                        kind = "door"
                        doors.append((bm, bx, by, codes[b], self.cost[b] != 255))
                    elif codes[b] == GUARD:
                        out.guards += [g[4] for g in GUARDS if g[0] == bm and (bx, by) in g[1]]
                    elif (bm, bx, by) == OWNER and (not means.people or means.people[0] != bm or (bx, by) in means.people[1]):
                        out.guards.append("the ship owner stands in the way: talk to him and he steps aside")
                    elif codes[b] == HERE and self.dist[b]:
                        out.guards.append("somebody stands in the only way, at (%d,%d)" % (bx, by))
            if kind is None:
                _, _, w, kind, way = min((r for r in self.into[b] if r[0] == n and self._open(r[2], r[3])),
                                         key=lambda r: r[1])
                tile = W.where(w)[:3] if w >= 0 else None
            if kind != "walk":
                events.append((len(keys), len(out) - 1, kind, SIDES[way] if way is not None else "", tile))
            if tile:
                out.append(tile)
            out.append((bm, bx, by))
            keys.append(WAYS[way] if way is not None else None)
            c = codes[b]
            if c in HARM and (means.wet if c in (SWAMP, LAVA) else means.shock):
                out.harm += HARM[c]
                out.barrier += HARM[c] if c in (STRIPES, BARRIER) else 0
            n = b
        out.steps = len(keys)
        return out


# --------------------------------------------------------------------------
# COLOURS
# --------------------------------------------------------------------------
MAP_W = 354            # what the map module has room for at its default width
SPAN = 35              # tiles of the world map shown around the party
COL_OPENED = "#5a5142"
COL_WORLD = {"0": "#ffd24a", "1": "#3f9142", "2": "#d8c37c", "3": "#1f6a2c", "4": "#2b5ea6", "5": "#7b6a58",
             "6": "#5aa24e", "7": "#86a14e", "8": "#7a4f9a", "9": "#c08a45", "a": "#ffffff", "b": "#ff9ad5",
             "c": "#111111", "d": "#c08a45", "e": "#ffd24a", "f": "#ffd24a", "g": "#ffd24a", "h": "#ffd24a",
             "i": "#ffd24a", "j": "#6fa0c8"}
COL_TOWN = {"0": "#a89c8a", "1": "#3f9142", "2": "#d8c37c", "3": "#1f6a2c", "4": "#2b5ea6", "5": "#55565e",
            "6": "#5aa24e", "7": "#45464d", "8": "#7a4f9a", "9": "#c08a45", "a": "#c96a4a", "b": "#5f86b8",
            "c": "#9fc4ff", "d": "#6b4a2f", "e": "#6b2f2f", "f": "#6b2f2f", "g": "#f4f4ff", "h": "#b65fd0",
            "i": "#6b2f2f", "j": "#ff9ad5", "k": "#f2c14e", "l": "#c08a45", "m": "#8d8272", "n": "#7d7466",
            "o": "#c3c9d6", "p": "#ff8c3a", "q": "#8a4b1e", "r": "#6b2f2f", "s": "#c3c9d6", "t": "#94836d",
            "u": "#e04fd0", "v": "#cfc6b8"}


def _dungeon(pool, pit=None):
    """Caves and towers: a character is cell * 4 + quarter (0 top left, 1 top right, 2 bottom left, 3 bottom right);
    of a stair or chest cell only one quarter counts."""
    floor, rock = "#8d8272", "#20222b"
    d = {c: {1: pool, 2: rock, 6: "#8a4b1e", 7: rock}.get(i >> 2, floor) for i, c in enumerate(DIGITS)}
    d.update({"e": "#9fc4ff", "h": "#f4f4ff", "k": "#f2c14e"})       # stairs down, stairs up, chest
    if pit:
        d["5"] = pit
    return d


COL_DUN = {"floor": _dungeon("#9a8f7e"), "water": _dungeon("#2b5ea6"), "lava": _dungeon("#c9502e"),
           "pit": _dungeon("#8d8272", "#4a3550"), "shaft": _dungeon("#4a3550")}
