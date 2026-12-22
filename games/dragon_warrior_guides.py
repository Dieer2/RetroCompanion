# -*- coding: utf-8 -*-
"""Dragon Warrior: the tables of the library's Guides page (the shape stands in companion/plugin.py, guides()).

Monsters, chests and where they are come from the tables read out of the player's ROM; gear, items, spells, shops and
rules stand in the plugin and were checked against the game's code (see CODE_FACTS there)."""
from . import dragon_warrior as dw

INNS = {0x08: 6, 0x09: 25, 0x07: 20, 0x0B: 55, 0x0A: 100}        # gold a night, as in the notes by place
# what no chest holds: (map, x, y, thing, how); read from the game's own checks
FINDS = ((0x07, 9, 6, "Fairy Flute", "SEARCH"), (0x01, 83, 113, "Erdrick's Token", "SEARCH"),
         (0x03, 18, 12, "Erdrick's Armor", "SEARCH"), (0x02, 10, 1, "Hidden stairs", "SEARCH"))
WORKS = (("always", 16, 16), ("mostly", 11, 15), ("about half the time", 6, 10), ("seldom", 1, 5), ("never", 0, 0))


def guides(W, g=None, memo=None):
    out = [gear(g), items(g), spells(g)]
    if W is not None:
        out += [monsters(W, memo), zones(W)]
    out.append(shops())
    if W is not None:
        out.append(treasures(W, g))
    return out + [levels(g), places(), rules()]


def _row(cells, group="", notes=()):
    return {"c": list(cells), "g": group, "n": [n for n in notes if n]}


def _sold(name):
    return ", ".join(t for t, stock in dw.SHOPS.items() if name in stock)


def gear(g):
    rows = []
    for title, names, table, mine in (("Weapons, added to attack", dw.WEAPONS, dw.ATK_BONUS, g and g.weapon),
                                      ("Armor, added to defense", dw.ARMORS, dw.DEF_ARMOR, g and g.armor),
                                      ("Shields, added to defense", dw.SHIELDS, dw.DEF_SHIELD, g and g.shield)):
        for i, name in enumerate(names):
            if i:
                sold = _sold(name)
                rows.append(_row([name, table[i], dw.PRICE[name] if sold else None, dw.PRICE[name] // 2, sold or "not sold",
                                  "worn" if mine == i else ""], title, dw.ITEM_NOTES.get(name, ())))
    return dict(id="gear", title="Weapons, armor and shields",
                text="There is one hero, and he can wear everything. Attack is strength plus the weapon, defense half of "
                     "the agility plus armor and shield. A Dragon's Scale adds 2 more.",
                cols=[["Name", ""], ["Adds", "num"], ["Price", "num"], ["Sells for", "num"], ["Sold in", ""], ["Now", ""]],
                rows=rows)


def items(g):
    rows = []
    groups = (("For the road", ("Herb", "Magic Key", "Torch", "Fairy Water", "Wings", "Dragon's Scale")),
              ("The quest", ("Fairy Flute", "Silver Harp", "Stones of Sunlight", "Staff of Rain", "Erdrick's Token",
                             "Rainbow Drop", "Gwaelin's Love")),
              ("Better left alone", ("Fighter's Ring", "Cursed Belt", "Death Necklace")))
    for group, names in groups:
        for name in names:
            sold, price = _sold(name), dw.PRICE.get(name)
            if name == "Magic Key":
                sold = "Rimuldar, Tantegel, Cantlin"
            rows.append(_row([name, price if sold else None, price // 2 if price else None, sold or "not sold"], group,
                             dw.ITEM_NOTES.get(name, ())))
    return dict(id="items", title="Items", text="A shop pays half of the price.",
                cols=[["Name", ""], ["Price", "num"], ["Sells for", "num"], ["Sold in", ""]], rows=rows)


def spells(g):
    cost = dw.DATA["cost"] if dw.DATA else [4, 2, 2, 3, 2, 6, 8, 2, 10, 5]
    level = {v: k for k, v in dw.SPELLS.items()}
    rows = [_row([name, level[name], cost[i], "yes" if g is not None and name in g.spells else ""], "", [dw.SPELL_NOTES[name]])
            for i, name in enumerate(dw.SPELL_ORDER)]
    return dict(id="spells", title="Spells", text="Every hero learns the same spells at the same levels.",
                cols=[["Name", ""], ["Level", "num"], ["MP", "num"], ["Known", ""]], rows=rows)


# -- monsters ----------------------------------------------------------------------------
def _gates(W):
    """[(x, y, name)] of the places entered from the world map."""
    return [(x, y, dw.PLACES[dw.PLACE_OF[m]][0]) for m, (_, x, y) in W.entry.items() if m in dw.PLACE_OF]


def _zones(W):
    """[(name of the nearest place, enemy ids)] of the 64 zones of 15 by 15 tiles that have land in them."""
    gates, out = _gates(W), []
    for zy in range(8):
        for zx in range(8):
            if "".join(r[zx * 15:zx * 15 + 15] for r in W.rows[1][zy * 15:zy * 15 + 15]).strip("4"):
                cx, cy = zx * 15 + 7, zy * 15 + 7
                near = min(gates, key=lambda t: max(abs(cx - t[0]), abs(cy - t[1])))[2]
                out.append((near, W.enemies(1, cx, cy)))
    return out


def _works(e):
    odds = {"SLEEP": 16 - (e[4] >> 4), "STOPSPELL": 16 - (e[4] & 15), "HURT and HURTMORE": 16 - (e[5] >> 4)}
    out = []
    for word, low, high in WORKS:
        row = [name for name, n in odds.items() if low <= n <= high]
        if row:
            out.append("%s %s" % (word, ", ".join(row)))
    return "Your spells work: " + "; ".join(out)


def monsters(W, memo):
    kills, homes = (memo or {}).get("kills", {}), {}
    for near, ids in _zones(W):
        for i in ids:
            homes.setdefault(i, [])
            if "near " + near not in homes[i]:
                homes[i].append("near " + near)
    for name, maps, _ in dw.PLACES:
        for m in maps:
            for i in W.enemies(m):
                homes.setdefault(i, [])
                if name not in homes[i]:
                    homes[i].append(name)
    for i, where in ((24, "at the gate of Cantlin"), (30, "guarding the princess in the Swamp Cave"),
                     (33, "on the tile of Erdrick's Armor in Hauksness"), (38, "on the lowest floor of Charlock Castle"),
                     (39, "right after his first form")):
        homes.setdefault(i, []).insert(0, where)
    rows = []
    for i, name in enumerate(dw.ENEMIES):
        e, where = dw.DATA["en"][i], homes.get(i, [])
        does = dw.enemy_spells(e[3])
        rows.append(_row([name, e[2], e[0], e[1], e[6], e[7], kills.get(str(i), 0) or None], "",
                         ["Where: " + ", ".join(where[:5]) + (" and %d more" % (len(where) - 5) if len(where) > 5 else "")
                          if where else "", "Uses: " + ", ".join(does) if does else "Only blows", _works(e),
                          "Dodges %d blows in 64" % (e[5] & 15) if e[5] & 15 > 3 else ""]))
    return dict(id="monsters", title="Monsters",
                text="HP is the most one can have: it starts with three quarters to all of it. The share behind a spell is how "
                     "often it is tried. Click a heading to sort.",
                cols=[["Name", ""], ["HP", "num"], ["Attack", "num"], ["Defense", "num"], ["XP", "num"], ["Gold", "num"],
                      ["You beat", "num"]], rows=rows)


def zones(W):
    rows, E = [], dw.DATA["en"]

    def add(name, ids, group):
        if ids:
            rows.append(_row([name, max(E[i][0] for i in ids), max(E[i][6] for i in ids),
                              ", ".join(dw.ENEMIES[i] for i in sorted(ids))], group))
    for x, y, name in _gates(W):
        add(name, W.enemies(1, x, y), "Around the places")
    for name, maps, _ in dw.PLACES:
        floors = {}
        for m in maps:
            ids = tuple(W.enemies(m))
            if ids:
                floors.setdefault(ids, []).append(dw.MAPS[m])
        for ids, on in floors.items():
            add(", ".join(on), ids, "Castles, caves and ruins")
    return dict(id="zones", title="Monsters by place",
                text="The two figures are the highest among the monsters of a place: a quick look at how dangerous it is, and "
                     "what it is worth.",
                cols=[["Place", ""], ["Attack", "num"], ["XP", "num"], ["Monsters", ""]], rows=rows)


# -- places --------------------------------------------------------------------------------
def shops():
    rows = []
    for m, town in ((0x04, "Tantegel Castle"), (0x08, "Brecconary"), (0x09, "Garinham"), (0x07, "Kol"), (0x0B, "Rimuldar"),
                    (0x0A, "Cantlin")):
        stock = dw.SHOPS.get(town, ())
        gear_ = [n for n in stock if n in dw.WEAPONS + dw.ARMORS + dw.SHIELDS]
        for what, names in (("Weapons and armor", gear_), ("Items", [n for n in stock if n not in gear_])):
            if names:
                rows.append(_row([what, " · ".join("%s %d" % (n, dw.PRICE[n]) for n in names)], town))
        key = {0x04: 85, 0x0B: 53, 0x0A: 98}.get(m)
        if key:
            rows.append(_row(["Magic Keys", "%d G each" % key], town))
        if m in INNS:
            rows.append(_row(["Inn", "%d G a night" % INNS[m]], town))
        if m == 0x04:
            rows.append(_row(["The king", "saves the game"], town))
            rows.append(_row(["Old man right of the entrance", "restores MP for nothing"], town))
        if m == 0x08:
            rows.append(_row(["Curse remover", "lifts the curse of the Cursed Belt and the Death Necklace"], town))
    return dict(id="shops", title="Shops, inns and services", text="Prices in gold.", cols=[["What", ""], ["Offers", ""]],
                rows=rows)


def treasures(W, g):
    rows = []
    for name, maps, _ in ((dw.MAPS[1], (1,), ""),) + tuple(dw.PLACES):
        for m in maps:
            for x, y, what in W.chests.get(m, ()):
                rows.append(_row([what, "Chest: TAKE", dw.MAPS[m], "(%d,%d)" % (x, y)], name))
            for fm, x, y, what, how in FINDS:
                if fm == m:
                    rows.append(_row([what, "Hidden: " + how, dw.MAPS[m], "(%d,%d)" % (x, y)], name))
            for x, y in W.empty.get(m, ()):
                rows.append(_row(["Nothing, only for show", "Chest", dw.MAPS[m], "(%d,%d)" % (x, y)], name))
    return dict(id="treasures", title="Chests and hidden things",
                text="The full map of the overlay marks the chests at the same places.",
                cols=[["Holds", ""], ["How", ""], ["Map", ""], ["At", ""]], rows=rows)


def levels(g):
    T, rows = dw.XP_TABLE, []
    for i, xp in enumerate(T):
        rows.append(_row([i + 1, xp, T[i + 1] - xp if i + 1 < len(T) else None,
                          dw.SPELLS.get(i + 1, "") + (" (you are here)" if g is not None and g.level == i + 1 else "")]))
    return dict(id="levels", title="Levels",
                text="How much strength, agility, HP and MP a level brings depends on the name you gave the hero, so those "
                     "figures are not here.",
                cols=[["Level", "num"], ["XP in all", "num"], ["To the next", "num"], ["Learns", ""]], rows=rows)


def places():
    rows = [_row([dw.MAPS[m]], name, dw.LOC[m]) for name, maps, _ in dw.PLACES for m in maps if m in dw.LOC]
    return dict(id="places", title="Notes by place", text="What to know about each town, castle and cave.",
                cols=[["Place", ""]], rows=rows)


RULES = (
    ("Blows", (
        ("Your blow", "Take your attack minus half of the enemy's defense: a blow does between a quarter and a half of that. "
                       "When next to nothing is left, it does 0 or 1."),
        ("Excellent move", "1 blow in 32. It does between half and all of your attack, whatever the enemy's defense. Never "
                           "against either form of the Dragonlord."),
        ("An enemy's blow", "Its attack minus half of your defense, then between a quarter and a half of that. Against strong "
                            "armor it never does more than a sixth of its attack and 1."),
        ("Your armor", "Erdrick's Armor and Magic Armor take a third off HURT and HURTMORE, only Erdrick's off fire. "
                       "STOPSPELL never works on Erdrick's Armor."),
        ("What enemies cast", "HURT 3 to 10, HURTMORE 30 to 45, fire 16 to 23, strong fire 65 to 72 damage."))),
    ("Fights", (
        ("Who goes first", "Your agility times a random number up to 255 against the enemy's defense times one up to 63."),
        ("Enemies that run", "When your strength is at least twice the enemy's attack, it runs 1 time in 4."),
        ("HP of an enemy", "Between three quarters and all of the figure in the monster table. The Dragonlord's true form "
                           "always has all of it."),
        ("Rewards", "Always the same experience for the same enemy."))),
    ("On the way", (
        ("Swamp", "2 HP a step, nothing in Erdrick's Armor."),
        ("Barriers", "15 HP a step, nothing in Erdrick's Armor."),
        ("Walking heals", "Magic Armor gives 1 HP on every fourth step, Erdrick's Armor on every step."),
        ("Light", "A Torch lights 3 by 3 tiles. RADIANT starts with 7 by 7 and shrinks: 80 steps, then 60 for each smaller size."),
        ("REPEL and Fairy Water", "127 steps each."),
        ("What you can carry", "6 Magic Keys and 6 Herbs."))),
    ("Saving and dying", (
        ("Saving", "Only by talking to the king in the throne room."),
        ("Dying", "You wake at the castle with half of your gold. Experience and things stay."),
        ("Cursed", "A game you load starts at 1 HP until the curse is lifted in Brecconary."),
        ("The end", "After the last fight go back to Tantegel: the king waits on the ground floor. The game cannot be saved "
                    "after it."))),
)


def rules():
    return dict(id="rules", title="How the game counts",
                text="Read from the game's own code. Useful when a choice between two things is close.",
                cols=[["Rule", ""]], rows=[_row([name], group, [text]) for group, part in RULES for name, text in part])
