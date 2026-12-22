# -*- coding: utf-8 -*-
"""Dragon Warrior II: the tables of the library's Guides page (the shape stands in companion/plugin.py, guides()).

Every figure comes from the tables read out of the player's ROM; without them only the notes by place and the rules are
there. The rules repeat what data.py, tips.py and battle.py list in their CODE_FACTS."""
from . import battle, tips
from .state import HEROES, treasure_state
from .steps import LOC
from .world import CREST_NAMES, MAPS, PLACE_OF, PLACES, WORLD, around, loot_name

KIND_TITLE = {"weapon": "Weapons, added to attack", "armor": "Armor, added to defense",
              "shield": "Shields, added to defense", "helmet": "Helmets, added to defense"}
TOOLS = (("Keys", (56, 55, 57, 58)), ("Story and quest", (43, 46, 37, 42, 38, 36, 44, 45, 40, 39, 41)),
         ("Healing and magic", (60, 59, 61, 53, 52, 49)), ("Charms and money", (48, 47, 50, 51)))
RARE = 0.03                      # a monster in fewer fights than this is not named for a place
WORKS = (("always", 0, 0), ("mostly", 1, 2), ("half the time", 3, 4), ("seldom", 5, 6), ("never", 7, 7))


def guides(D, W, g=None, memo=None):
    out = []
    if tips.book(D) is not None and W is not None:
        B = tips.book(D)
        out = [gear(B, g), outfits(B, g), items(B), spells(B, g), monsters(D, W, B, memo), zones(D, W), bosses(D),
               shops(B), treasures(B, W, g), levels(B, g)]
    return out + [places(), rules()]


def _row(cells, group="", notes=()):
    return {"c": list(cells), "g": group, "n": [n for n in notes if n]}


def _names(g):
    return [tips.name_of(g, h) for h in range(3)]


def _sold(B, i):
    return ", ".join(map(tips.town, B.sold.get(i, ())))


# -- what can be worn --------------------------------------------------------------
def gear(B, g):
    names, rows = _names(g), []
    worn = {(h, i) for h, p in enumerate(g.party) if p.present for i, on in p.bag if on} if g is not None else ()
    for kind in tips.KINDS:
        for it in sorted((i for i in B.item.values() if i["kind"] == kind), key=lambda i: (B.plus(i["id"]), i["price"])):
            i = it["id"]
            notes = [tips._fill(B, n) for n in tips.NOTES.get(i, ())] + tips._use(it)
            notes += _origin(B, i)
            rows.append(_row([it["name"]] + [("worn" if (h, i) in worn else True) if h in it["heroes"] else False
                                             for h in range(3)] +
                             [B.plus(i), it["price"] if i in B.sold else None, _sold(B, i) or "not sold"],
                             KIND_TITLE[kind], notes))
    return dict(id="gear", title="Who can wear what",
                text="Attack is strength plus the weapon. Defense is half of the agility plus everything worn. "
                     "A shop pays three quarters of the price.",
                cols=[["Name", ""]] + [[n, "yes"] for n in names] + [["Adds", "num"], ["Price", "num"], ["Sold in", ""]],
                rows=rows, pick=[1, 2, 3])


def _origin(B, i):
    """Where a thing lies, who leaves it and what else gives it."""
    out, rows = [], {}
    for how, words in B.lies.get(i, ()):
        rows.setdefault(how, []).append(words)
    out += ["%s: %s" % (how, "; ".join(words)) for how, words in rows.items()]
    if i == tips.STAFF and "evil_clown" in B.people:
        out.append("The Evil Clown in the cellar of %s always leaves one" % B.people["evil_clown"])
    falls = sorted(B.falls.get(i, ()))[:4]
    if falls:
        out.append("Left by " + ", ".join("%s (1 in %d)" % (n, k) for k, n in falls))
    prizes = B.T["lottery"]["prizes"]
    if i in prizes:
        out.append("Lottery prize for three " + tips.SYMBOLS[prizes.index(i)])
    return out


def outfits(B, g):
    """The best a hero can buy in each town, and the best there is."""
    names, rows = _names(g), []

    def best(h, kind, ids):
        can = [i for i in ids if B.kind(i) == kind and h in B.item[i]["heroes"] and not B.cursed(i)]
        return max(can, key=lambda i: (B.plus(i), -B.item[i]["price"])) if can else None

    def cells(h, ids, price):
        out = []
        for kind in tips.KINDS:
            i = best(h, kind, ids)
            out.append("" if i is None else "%s +%d%s" % (B.name(i), B.plus(i), " · %d G" % B.item[i]["price"] if price else ""))
        return out

    for s in B.T["shops"]:
        if s["kind"] == "weapons":
            for h in range(3):
                line = cells(h, s["sells"], True)
                if any(line):
                    rows.append(_row([names[h]] + line, "%s (%d,%d)" % ((tips.town(s["map"]),) + tuple(s["keeper"]))))
    for h in range(3):
        rows.append(_row([names[h]] + cells(h, B.item, False), "The best in the game",
                         ["The Falcon Sword adds little but strikes twice"
                          if tips.FALCON in B.item and h in B.item[tips.FALCON]["heroes"] else ""]))
    return dict(id="outfits", title="Best gear by town",
                text="The strongest thing each hero can buy in a town, in the order the story reaches them. Cursed things "
                     "are left out. An empty place means the shop has nothing for that hero.",
                cols=[["Hero", ""], ["Weapon", ""], ["Armor", ""], ["Shield", ""], ["Helmet", ""]], rows=rows)


# -- things and spells ---------------------------------------------------------------
def items(B):
    rows, seen = [], set()

    def add(i, group):
        it = B.item[i]
        seen.add(i)
        notes = [tips._fill(B, n) for n in tips.NOTES.get(i, ())] + tips._use(it) + _origin(B, i)
        rows.append(_row([it["name"], it["price"] if i in B.sold else None, it["sell"] or None, _sold(B, i) or "not sold"],
                         group, notes))

    for group, ids in TOOLS:
        for i in ids:
            if i in B.item:
                add(i, group)
    for i, it in B.item.items():
        if it["kind"] == "tool" and i not in seen:
            add(i, "Other")
    for name in CREST_NAMES.values():
        notes = [tips._fill(B, tips.CREST_NOTES[name])] if name in tips.CREST_NOTES else []
        rows.append(_row([name, None, None, "not sold"], "Crests",
                         notes + ["%s: %s" % row for row in B.lies.get(name, ())]))
    return dict(id="items", title="Items and crests",
                text="With the Golden Card in a bag every price in weapon and item shops is a quarter lower. "
                     "Things without a selling price cannot be sold or thrown away.",
                cols=[["Name", ""], ["Price", "num"], ["Sells for", "num"], ["Sold in", ""]], rows=rows)


def spells(B, g):
    names, rows = _names(g), []
    for s in sorted(B.T["spells"], key=lambda s: (min(s["learn"].values()), s["name"])):
        b, f, (does, more) = s.get("battle"), s.get("field"), tips.SPELL_NOTES[s["name"]]
        if "{hp}" in does:
            figures = tips.amount(b["hp"])
            if f and f.get("hp", b["hp"]) != b["hp"]:
                figures += " in battle, %s outside" % tips.amount(f["hp"])
            does = does.replace("{hp}", figures)
        if more.isupper():
            more = ""
        rows.append(_row([s["name"], s["learn"].get(HEROES[1]), s["learn"].get(HEROES[2]), (b or f)["mp"],
                          b["mp_hat"] if b and b["mp_hat"] != b["mp"] else None,
                          "battle and outside" if b and f else "battle" if b else "outside"], "",
                         [does + (". Each enemy may resist" if s["name"] in tips.RESISTED else ""), more,
                          "%d MP outside battle" % f["mp"] if b and f and f["mp"] != b["mp"] else ""]))
    return dict(id="spells", title="Spells",
                text="%s casts none. The first two figures are the levels at which the others learn a spell." % names[0],
                cols=[["Name", ""], [names[1] + ", level", "num"], [names[2] + ", level", "num"], ["MP", "num"],
                      ["MP with the hat", "num"], ["Used in", ""]], rows=rows)


# -- monsters ------------------------------------------------------------------------
def _near(W):
    """{(zx, zy): name of the nearest place with a gate on the world map} for the zones of 16 by 16 tiles."""
    gates = [(x, y, PLACES[pi][0]) for pi, spots in W.entrances().items() for x, y, _, _ in spots if PLACES[pi][2] != "shrine"]
    out = {}
    for zy in range(16):
        for zx in range(16):
            cx, cy = zx * 16 + 8, zy * 16 + 8
            out[(zx, zy)] = min(gates, key=lambda t: max(abs(around(cx - t[0])), abs(around(cy - t[1]))))[2]
    return out


def _world_zones(D, W):
    """[(formation, name of the nearest place, at sea)] of every zone of the world map where something can attack."""
    near, z, rows, out = _near(W), D["monsters"]["zones"]["world"], W.rows[WORLD], []
    for zy in range(16):
        for zx in range(16):
            tiles, v = "".join(r[zx * 16:zx * 16 + 16] for r in rows[zy * 16:zy * 16 + 16]), z[zy * 16 + zx]
            if tiles.strip("45j") and v & 63 != 63:
                out.append((v & 63, near[(zx, zy)], False))
            if "4" in tiles:
                out.append((64 + (v >> 6), near[(zx, zy)], True))
    return out


def _homes(D, W):
    """{monster: [(share of the fights, words)]}: where it is met, the likeliest first."""
    found = {}

    def put(i, share, words):
        d = found.setdefault(i, {})
        d[words] = max(d.get(words, 0), share)
    for f, name, sea in set(_world_zones(D, W)):
        for i, p in battle.formation_chances(D, f):
            put(i, p, "at sea" if sea else "near " + name)
    for name, maps, _ in PLACES:
        for m in maps:
            for i, p in battle.encounter_chances(D, m):
                put(i, p, name)
    for q in D["events"]["battles"]:
        for i, _ in q["monsters"]:
            if q["place"]:
                put(i, 2, "waiting in " + q["place"])
    return {i: sorted(((p, w) for w, p in d.items()), key=lambda t: (-t[0], t[1])) for i, d in found.items()}


def _resists(m):
    """What of our magic works, in words: "always Sleep; half the time Attack spells"."""
    out = []
    for word, low, high in WORKS:
        row = [name for key, name in battle.RESISTS if low <= m["resist"][key] <= high]
        if row:
            out.append("%s %s" % (word, ", ".join(row)))
    return "Your magic works: " + "; ".join(out)


def _does(D, m):
    shares = battle._shares(D, m, lambda a: a != battle.FOCUS)
    return "Does: " + ", ".join(battle.ACTIONS[a] for a, _ in sorted(shares.items(), key=lambda t: (-t[1], t[0])))


def monsters(D, W, B, memo):
    homes, kills, rows = _homes(D, W), (memo or {}).get("kills", {}), []
    for m in D["monsters"]["monsters"]:
        where = homes.get(m["id"], [])
        names = [w for p, w in where if p >= RARE] or [w for _, w in where]
        inside, near = [w for w in names if not w.startswith("near ")], [w[5:] for w in names if w.startswith("near ")]
        text = "; ".join(p + ", ".join(ws[:5]) + (" and %d more" % (len(ws) - 5) if len(ws) > 5 else "")
                         for p, ws in (("", inside), ("in the land near ", near)) if ws)
        rows.append(_row([m["name"], m["hp"], m["atk"], m["def"], m["agi"], m["exp"], m["gold"],
                          kills.get(str(m["id"]), 0) or None], "",
                         ["Where: " + text if text else "", _does(D, m), _resists(m),
                          "Leaves: %s, 1 in %d" % (B.name(m["drop"]), m["drop_in"])
                          if m["drop"] and m["id"] < tips.NO_SPOILS else "",
                          "Dodges %d blows in 64" % m["evade"] if m["evade"] > 3 else ""]))
    return dict(id="monsters", title="Monsters",
                text="HP is the most one can have: it starts with three quarters to all of it. Every living hero gets the "
                     "whole experience. Click a heading to sort.",
                cols=[["Name", ""], ["HP", "num"], ["Attack", "num"], ["Defense", "num"], ["Agility", "num"], ["XP", "num"],
                      ["Gold", "num"], ["You beat", "num"]], rows=rows)


def zones(D, W):
    """Who attacks where: around the places of the world map, floor by floor, and at sea."""
    M, rows, seen = D["monsters"]["monsters"], [], set()

    def add(name, chances, group):
        ids = [(i, p) for i, p in chances if p >= RARE]
        if ids:
            rows.append(_row([name, max(M[i - 1]["atk"] for i, _ in ids), max(M[i - 1]["exp"] for i, _ in ids),
                              ", ".join("%s %d%%" % (M[i - 1]["name"], round(100 * p)) for i, p in ids)], group))
    for pi, (name, _, kind) in enumerate(PLACES):
        for x, y, _, side in W.entrances().get(pi, ()) if kind != "shrine" else ():
            add(name + (", %s entrance" % side if side else ""), battle.encounter_chances(D, WORLD, x, y), "Around the places")
    for name, maps, _ in PLACES:
        floors = {}
        for m in maps:
            f = battle.formation_at(D, m)
            if f is not None:
                floors.setdefault(f, []).append(MAPS[m])
        for f, on in floors.items():
            short = [on[0]] + [n[len(name):].strip() or n if n.startswith(name) else n for n in on[1:]]
            add(", ".join(short), battle.formation_chances(D, f), "Castles, caves and towers")
    sea = {}
    for f, near, wet in _world_zones(D, W):
        if wet and near not in sea.setdefault(f, []):
            sea[f].append(near)
    for f in sorted(sea):
        add("Near " + ", ".join(sorted(sea[f])[:4]) + (" and elsewhere" if len(sea[f]) > 4 else ""),
            battle.formation_chances(D, f), "At sea")
    return dict(id="zones", title="Monsters by place",
                text="The share says in how many of the fights there a monster takes part. The two figures are the highest "
                     "among them: a quick look at how dangerous a place is, and what it is worth.",
                cols=[["Place", ""], ["Attack", "num"], ["XP", "num"], ["Monsters", ""]], rows=rows)


def bosses(D):
    M, rows = D["monsters"]["monsters"], []
    for q in D["events"]["battles"]:
        for i, n in q["monsters"]:
            m = M[i - 1]
            if q["place"]:
                rows.append(_row(["%s%s" % ("%d x " % n if n > 1 else "", m["name"]), m["hp"], m["atk"], m["def"], m["agi"]],
                                 q["place"], [_does(D, m), _resists(m),
                                              "RUN never works" if i >= battle.ATLAS else "",
                                              "No critical blows against him" if i == battle.MALROTH else ""]))
    return dict(id="bosses", title="Fixed fights and bosses",
                text="The fights that wait at one spot, in the order of the game's own list. While one of them goes on, the "
                     "overlay adds a plan for what your party can do.",
                cols=[["Enemy", ""], ["HP", "num"], ["Attack", "num"], ["Defense", "num"], ["Agility", "num"]], rows=rows)


# -- places ---------------------------------------------------------------------------
def shops(B):
    T, rows = B.T, []
    H = T["healing"]
    maps = sorted({s["map"] for s in T["shops"] + T["inns"] + H["places"] + T["lottery"]["places"]})

    def at(s):
        return "(%d,%d)" % tuple(s["keeper"])
    for m in maps:
        town = tips.town(m)
        for s in T["shops"]:
            if s["map"] == m:
                notes = ["The key is the empty line of the list"] if tips.JAILORS_KEY in s["sells"] else []
                rows.append(_row(["Weapons and armor" if s["kind"] == "weapons" else "Items", at(s),
                                  " · ".join("%s %d" % (B.name(i), B.item[i]["price"]) for i in s["sells"])], town, notes))
        for s in T["inns"]:
            if s["map"] == m:
                rows.append(_row(["Inn", at(s), "%d G a head" % s["price"]], town))
        for s in H["places"]:
            if s["map"] == m:
                rows.append(_row(["House of Healing", at(s), "poison %d G, curse %d G, revival %d G, each times the level" % (
                    H["poison"], H["curse"], H["revive"])], town))
        for s in T["lottery"]["places"]:
            if s["map"] == m:
                rows.append(_row(["Lottery", at(s), ", ".join("%s 1 in %d" % (B.name(i), round(n))
                                                             for i, n in tips.lottery_odds(T))], town))
    return dict(id="shops", title="Shops, inns and services",
                text="The numbers in brackets are where the keeper stands: the overlay's map counts the same way.",
                cols=[["What", ""], ["At", ""], ["Offers", ""]], rows=rows)


def treasures(B, W, g):
    rows = []
    for name, maps, _ in ((MAPS[WORLD], (WORLD,), ""),) + tuple(PLACES):
        for m in maps:
            for how, rows_of in (("Chest", W.chests.get(m, ())), ("Hidden: SEARCH", W.finds.get(m, ()))):
                for c in rows_of:
                    st = treasure_state(g, c, how == "Chest") if g is not None else "here"
                    at = "any tile, 1 in %d" % c["one_in"] if c["x"] is None else "(%d,%d)" % (c["x"], c["y"])
                    rows.append(_row([loot_name(c), how, MAPS[m], at, {"taken": "you have it", "opened": "opened"}.get(st, "")],
                                     name))
            for x, y in W.empty.get(m, ()):
                rows.append(_row(["Empty", "Chest", MAPS[m], "(%d,%d)" % (x, y), ""], name))
    return dict(id="treasures", title="Chests and hidden things",
                text="Ordinary chests are full again on the next visit. A thing that exists only once is not found while "
                     "somebody carries it.",
                cols=[["Holds", ""], ["How", ""], ["Map", ""], ["At", ""], ["Now", ""]], rows=rows)


def levels(B, g):
    names, rows = _names(g), []
    for h, key in enumerate(HEROES):
        table, learn = B.T["levels"][key], {}
        for s in B.T["spells"]:
            if key in s["learn"]:
                learn.setdefault(s["learn"][key], []).append(s["name"])
        now = g.party[h].level if g is not None and g.party[h].present else None
        for k, r in enumerate(table):
            rows.append(_row([r[0], r[1], table[k + 1][1] - r[1] if k + 1 < len(table) else None] + r[2:6] +
                             [", ".join(learn.get(r[0], ())) + (" (you are here)" if r[0] == now else "")], names[h]))
    return dict(id="levels", title="Levels",
                text="The name you give changes nothing here: a level always brings the same strength, agility, HP and MP.",
                cols=[["Level", "num"], ["XP in all", "num"], ["To the next", "num"], ["Strength", "num"], ["Agility", "num"],
                      ["HP", "num"], ["MP", "num"], ["Learns", ""]], rows=rows)


def places():
    rows = [_row([MAPS[m]], PLACES[PLACE_OF[m]][0], LOC[m]) for _, maps, _ in PLACES for m in maps if m in LOC]
    return dict(id="places", title="Notes by place", text="What to know about each town, shrine, cave and tower.",
                cols=[["Place", ""]], rows=rows)


# -- rules -----------------------------------------------------------------------------
RULES = (
    ("Blows", (
        ("Attack and defense", "Attack is the strength plus the weapon. Defense is half of the agility plus everything worn."),
        ("Your blow", "It counts your attack minus half of the monster's defense."),
        ("Critical blow", "1 in 64, with the Sword of Destruction 1 in 8. It ignores defense. None against Malroth."),
        ("Whom you hit", "3 blows in 4 go to the weakest of the group you chose. If the group is gone before your turn, the "
                         "blow or the spell is lost."),
        ("Parry", "It halves the blows and the spells of monsters."),
        ("Sleep", "A sleeping hero wakes 1 time in 2 when the turn comes, and takes a quarter more damage from blows."),
        ("Order", "Half of the agility plus a random number up to 255: the highest goes first."))),
    ("Fights", (
        ("Running", "Works 2 times in 3, never from the last five bosses or from the fight deep in the Sea Cave."),
        ("Experience", "Every living hero gets all of it. Each monster beyond the first adds a tenth. The dead get nothing."),
        ("Gold", "Between three quarters and all of what the monsters carry."),
        ("Things left behind", "Only the monster that falls last can leave something. If it is a thing you have only once and "
                               "already carry, the gold is doubled."),
        ("Surprise", "In 1 fight of 32 the monsters do not see you, in 1 of 32 they strike first."),
        ("How often", "Mountains 25, forest, desert and swamp 16, grass 10, caves 8, sea 4 chances in 255 a step."))),
    ("On the way", (
        ("Swamp and lava", "Swamp costs 2 HP a step, the lava of the Sea Cave 1. The Water Flying Cloth and the Armor of "
                           "Erdrick stop both."),
        ("Striped floors", "15 HP a step on the blue ones, 30 on the yellow. Stepguard or the Armor of Erdrick stops them."),
        ("Poison", "1 HP on every fourth step, nothing in towns, castles and shrines."),
        ("Repel and Fairy Water", "They work on the world map, against troops whose strongest has less attack than half of "
                                  "the first hero's."),
        ("Keys", "In towns each door needs its own key: silver, golden or jailor's. In caves and towers the Silver and the "
                 "Golden Key open every door."),
        ("Chests", "The game remembers eight opened chests. A ninth opens only after a visit to the world map."),
        ("Falling from a tower", "It drops you outside, beside the door."))),
    ("Saving and dying", (
        ("The whole party falls", "Half of the gold is lost and only the first hero is alive again. With the last save at "
                                  "the Rhone Shrine all three are."),
        ("Return and the wing", "They lead to the place where you last saved, and the ship comes along."),
        ("The Cave to Rhone", "The save does not remember that it was opened. After a reset, use the Eye of Malroth again."),
        ("The false Midenhall", "Nothing found, bought or lost there stays with you."))),
)


def rules():
    return dict(id="rules", title="How the game counts",
                text="Read from the game's own code. Useful when a choice between two things is close.",
                cols=[["Rule", ""]], rows=[_row([name], group, [text]) for group, part in RULES for name, text in part])
