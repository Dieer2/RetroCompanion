# -*- coding: utf-8 -*-
"""Dragon Warrior II: things, spells, shops and levels, and what the overlay says about them.

    extract_items(rom_bytes, maps)  the tables, kept as D["items"]; maps is D["maps"]
    item_tips(g, D)                 {name: [lines]} for view()["tips"]; the same dict until something changes: copy it
                                    before adding to it
    gear_line(g, D), bag_lines(g, D), self_lines(g, D), better_gear(g, D)     the party
    shop_notes(D, map, g=None)      what is traded in a place
    check_facts(rom_bytes)          the entries of CODE_FACTS that this ROM does not agree with

Prices, strengths, levels and the like come from the player's ROM; names, words, rules and addresses stand here.
Without the tables (D None) everything is empty. g is a state.Game, and may be None too.

Spells are written in capitals (HEAL, RETURN): many of their names are ordinary words, and "Return to the king" must
not explain a spell. The others (Healmore, Firebal) are also known as the game writes them, and the battle spells in
every spelling while a battle goes on, because the battle module names them so."""
from .state import (ARMOR_ERDRICK, CHARM, CLOAK_WIND, EYE, FLUTE, GOLDEN_KEY, HELMET_ERDRICK, HEROES, JAILORS_KEY, LOOM,
                    MIRROR, MOON_FRAGMENT, SAVE_PLACES, SILVER_KEY, TOKEN, TRESURES, WATER_CLOTH, WATERGATE_KEY,
                    WORLD_LEAF, YARN)
from .world import CREST_NAMES, MAPS, PLACE_OF, PLACES, WORLD, around, rel

NAMES = ("Midenhall", "Cannock", "Moonbrooke")           # until the party gives them their own
KINDS = ("weapon", "armor", "shield", "helmet")
WAND, STAFF, FALCON, DESTRUCTION, DRAGON_KILLER, LIGHT_SWORD, HIDING = 0x03, 0x04, 0x09, 0x0C, 0x0D, 0x0E, 0x12
GREMLINS_ARMOR, MAGIC_ARMOR, STRENGTH, EVIL_SHIELD, HAT = 0x17, 0x18, 0x1D, 0x1F, 0x21
TAIL, BANE, POTION, CARD, TICKET, FAIRY_WATER, WING = 0x2F, 0x30, 0x31, 0x32, 0x33, 0x34, 0x35
ANTIDOTE, HERB, RING = 0x3B, 0x3C, 0x3D
TANTEGEL, RHONE_SHRINE, LIGHTHOUSE_2F = 0x0C, 0x1F, 0x51

# --------------------------------------------------------------------------
# THE ROM
# --------------------------------------------------------------------------
# (bank, CPU address) as in data.py
T_PRICES = (6, 0x9FFC)           # a word an id; 0 = cannot be sold or thrown away
T_SHOPS = (6, 0x9F8A)            # 19 shops of 6 ids, 0 = empty; the first 8 sell weapons and armor
T_INNS = (6, 0x9F80)             # gold a head
T_EQUIP = (6, 0xA3BD)            # ids 0-0x23: bit 0 Midenhall, 1 Cannock, 2 Moonbrooke
T_BONUS = (4, 0xBEEB)            # ids 1-0x23: attack or defense
T_KINDS = (15, 0xF757)           # first id of the weapons, armors, shields, helmets and of all the rest
T_CURSED = (6, 0x861C)           # 4 ids, with the bit of a worn thing
T_PRIZES, T_REELS = (6, 0x873F), (6, 0x88D5)              # lottery: 5 ids; 3 x 16 symbols
T_HEALING = {"poison": (6, 0x85A4), "curse": (6, 0x85FB), "revive": (6, 0x8649)}       # operands: gold a level
T_EXP = (4, 0xBCC3)              # 49 + 44 + 34 words: experience from one level to the next
T_FIRST = (4, 0xBDC1)            # 3 x strength, agility, HP, MP at level 1
T_GAINS = (4, 0xBDCD)            # 2 bytes a level and hero, a nibble each
T_LEARN = (4, 0xBECB)            # 4 x 8 levels
T_SPELL_NAME = (6, 0xAE4E)       # + spell id: place in the list of names
T_SPELLS = {"field": (6, 0xAE66), "battle": (6, 0xAE76)}  # 2 x 8 ids
T_MP = {"field": (6, 0x8CE6), "battle": (4, 0xB4FA), "hat": (4, 0xB509)}   # from spell 9, from spell 1, from spell 1
T_EFFECTS = (4, 0xA7C0)          # 5 bytes a battle command: target, power, ...
T_BATTLE_ITEMS, T_BATTLE_AIM = (4, 0xB527), (4, 0xB52F)   # 8 ids with the commands 0x17 and on; what the menu asks
T_FIELD_HP = {"Heal": (6, 0x8BD0), "Healmore": (6, 0x8BD8), "Medical Herb": (6, 0x95F2)}    # operands: power
P_PEOPLE = (2, 0xA539)           # a pointer a map -> x, y, movement | facing, sprite, dialogue; 0xFF ends
P_SPELL_NAMES = (6, 0x8026)
P_NAMES = (((6, 0x8022), 32), ((6, 0x8030), 31)), (((6, 0x8024), 32), ((6, 0x8032), 31))   # first and second line
T_TILES = (15, 0xDEBF)           # pointer into bank 2: 5 bytes a tile of the towns, byte 4 high half = the ground
COUNTERS = (0x0D, 0x1A)          # tiles one can talk across
TARGETS = ("one ally", "party", "one enemy", "one group", "all enemies", "random", "fallen ally")
DAMAGE, HEALING, MP_GAIN = (1, 3, 5, 14, 0x17, 0x18, 0x19), (9, 11, 13, 0x1B, 0x1C), 0x1E      # battle commands
LEVELS = (50, 45, 35)
NEVER_GIVEN = (0x36, 0x3E, 0x3F)                          # two without a name, and "Perilous"
NO_SPOILS = 81                                            # Hargon and Malroth leave nothing ($04:9761)


def spread(power):
    """[least, middle, most] of damage and healing. The factor is 8 plus sixteen random 0-15, over 256; the game's
    generator gives 54 to 202 (all its 65,536 states were tried), 98 times in 100 between a third and two thirds."""
    return [power * 54 // 256, power // 2, power * 202 // 256]


def extract_items(rom_bytes, maps):
    """{"items": [{id, name, kind, price, sell, cursed, (attack | defense, heroes), (battle), (field)}], "shops", "inns",
    "healing", "lottery", "spells": [{id, name, learn: {hero: level}, battle, field}], "levels": {hero: [[level,
    experience, strength, agility, HP, MP]]}, "outfit": {hero: [ids]}}. Lists and string keys only.
    A place is {map, keeper, stand, walks}: where the keeper is at first and where to stand to talk to him."""
    from .data import LETTERS, Rom
    r = Rom(rom_bytes)
    letters = dict(LETTERS)
    letters.update({0x67: "'", 0x68: "'", 0x69: "'", 0xC0: ""})

    def at(place, n=1, skip=0):
        return r.at(place[0], place[1] + skip, n)

    def words(pointer, n):
        raw = at((pointer[0], r.word(*pointer)), 20 * n).split(b"\xff")[:n]
        return ["".join(letters.get(c, "") for c in w).strip() for w in raw]

    def price(i):
        return r.word(T_PRICES[0], T_PRICES[1] + 2 * i)

    def effect(n):
        target, power = at(T_EFFECTS, 2, 5 * n)
        e = {"target": TARGETS[target]}
        if n in DAMAGE or n in HEALING:
            e["hp"] = spread(power) if power < 0xFF else "all"
        elif n == MP_GAIN:
            e["mp"] = spread(power)
        return e

    # the things
    one, two = ([w for p, n in part for w in words(p, n)] for part in P_NAMES)
    first, used = at(T_KINDS, 5), at(T_BATTLE_ITEMS, 8)
    cursed = {c & 0x3F for c in at(T_CURSED, 4)}
    things = []
    for i in range(1, 0x40):
        if i in NEVER_GIVEN:
            continue
        it = {"id": i, "name": (one[i - 1] + " " + two[i - 1]).strip(), "kind": "tool", "price": price(i),
              "sell": price(i) - price(i) // 4, "cursed": i in cursed}
        if i < first[4]:
            k = sum(i >= f for f in first[1:4])
            it["kind"] = KINDS[k]
            it["defense" if k else "attack"] = at(T_BONUS, 1, i - 1)[0]
            it["heroes"] = [h for h in range(3) if at(T_EQUIP, 1, i)[0] >> h & 1]
        if i in used:
            it["battle"] = effect(0x17 + used.index(i))
            if it["battle"]["target"] == "one ally" and not at(T_BATTLE_AIM, 1, used.index(i))[0]:
                it["battle"]["target"] = "the user"      # the menu asks for nobody
        if it["name"] in T_FIELD_HP:
            it["field"] = {"hp": spread(at(T_FIELD_HP[it["name"]])[0])}
        things.append(it)

    # the spells
    names, learn, spells = words(P_SPELL_NAMES, 32), at(T_LEARN, 32), {}
    for h in (0, 1):
        for i in range(8):
            for where, level in (("battle", learn[16 * h + (i >> 1) + 4 * (i & 1)]), ("field", learn[16 * h + 8 + i])):
                n = at(T_SPELLS[where], 16)[8 * h + i]   # the battle menu has two columns, the levels go down them
                if not n:
                    continue
                s = spells.setdefault(n, {"id": n, "name": names[at(T_SPELL_NAME, 1, n)[0]], "learn": {}})
                s["learn"][HEROES[h + 1]] = level
                if where == "battle":
                    s["battle"] = dict(effect(n), mp=at(T_MP["battle"], 1, n - 1)[0], mp_hat=at(T_MP["hat"], 1, n - 1)[0])
                else:
                    s["field"] = {"mp": at(T_MP["field"], 1, n - 9)[0]}
                    if s["name"] in T_FIELD_HP:
                        s["field"]["hp"] = spread(at(T_FIELD_HP[s["name"]])[0])

    # the levels: attack = strength + weapon, defense = half the agility + what is worn
    levels, skip = {}, 0
    for h, top in enumerate(LEVELS):
        row = [1, 0] + list(at(T_FIRST, 4, 4 * h))
        rows = [row]
        for lv in range(2, top + 1):
            n = skip + lv - 2
            step = r.word(T_EXP[0], T_EXP[1] + 2 * n) + (0x10000 if 2 * n >= 0xF2 else 0)
            n = lv - 2                                   # gains: three heroes a level up to 35, two up to 45, then one
            n = 3 * n + h if n < 34 else 102 + 2 * (n - 34) + h if n < 44 else 122 + n - 44
            a, b = at(T_GAINS, 2, 2 * n)
            row = [lv, row[1] + step, row[2] + (a >> 4), row[3] + (a & 15), row[4] + (b >> 4), row[5] + (b & 15)]
            rows.append(row)
        levels[HEROES[h]], skip = rows, skip + top - 1

    # who trades where: everybody who says one of these lines
    grids = (maps or {}).get("maps", maps) or {}
    people = []
    for m in range(0x2B):
        p = r.word(P_PEOPLE[0], P_PEOPLE[1] + 2 * m)
        for n in range(40 if p else 0):
            x, y, way, _, says = r.at(P_PEOPLE[0], p + 5 * n, 5)
            if x == 0xFF:
                break
            people.append((m, x, y, way, says))
    taken, tiles = {q[:3] for q in people}, r.word(*T_TILES)

    def tile(m, x, y):
        rows = grids[str(m)]["rows"]
        return int(rows[y][x], 32) if 0 <= y < len(rows) and 0 <= x < len(rows[0]) else None

    def free(t):
        ground = r.byte(2, tiles + 5 * t + 4) >> 4
        return ground != 4 and ground < 0x0B             # 4 is water, 0xB and up are walls

    def place(m, x, y, way):
        ways, d, stand = ((0, -1), (1, 0), (0, 1), (-1, 0)), way & 3, None
        for k in (d, (d + 1) % 4, (d + 3) % 4, (d + 2) % 4) if grids else ():
            dx, dy = ways[k]
            near, far = tile(m, x + dx, y + dy), tile(m, x + 2 * dx, y + 2 * dy)
            if near in COUNTERS and far is not None and free(far) and (m, x + 2 * dx, y + 2 * dy) not in taken:
                stand = [x + 2 * dx, y + 2 * dy]
                break
            if stand is None and near is not None and near not in COUNTERS and free(near):
                stand = [x + dx, y + dy]
        return {"map": m, "keeper": [x, y], "stand": stand or [x + 2 * ways[d][0], y + 2 * ways[d][1]], "walks": way > 15}

    shops, inns, healing, lottery = [], [], [], []
    for m, x, y, way, says in people:
        if m == 0:                                       # the false Midenhall: nobody there trades
            continue
        if 0x0A <= says <= 0x13:
            inns.append(dict(place(m, x, y, way), price=at(T_INNS, 1, says - 0x0A)[0]))
        elif 0x14 <= says <= 0x26:
            row = says - 0x14
            shops.append(dict(place(m, x, y, way), kind="weapons" if row < 8 else "items",
                              sells=[i for i in at(T_SHOPS, 6, 6 * row) if i]))
        elif says == 0x27:
            healing.append(place(m, x, y, way))
        elif says == 0x28:
            lottery.append(place(m, x, y, way))
    reels = [list(at(T_REELS, 16, 16 * n)) for n in range(3)]
    return {"items": things, "spells": [spells[n] for n in sorted(spells)], "levels": levels, "shops": shops, "inns": inns,
            "healing": dict({k: at(a)[0] for k, a in T_HEALING.items()}, places=healing),
            "lottery": {"places": lottery, "prizes": list(at(T_PRIZES, 5)), "reels": reels},
            "outfit": {HEROES[h]: [i & 0x3F for i in at((15, 0xC78F), 8, 8 * h) if i] for h in range(3)}}


# Rules told below that the list in data.py does not have: (bank, CPU address, the bytes there, what they mean).
CODE_FACTS = [
    (6, 0x84E1, "4690668F4690668F", "A shop buys a thing for its price less a quarter (the quarter rounded down)."),
    (6, 0x8D5B, "A9322069A3C9FFF0174690668F4690668F",
     "With the Golden Card in anybody's bag every price in weapon and item shops is a quarter lower."),
    (6, 0x9A8B, "B9FC9F19FD9FF02A", "Things without a price cannot be thrown away."),
    (6, 0x846F, "A532C92BB0F4",
     "An item shop adds a Lottery Ticket to 43 of 256 purchases, when the buyer has room for it."),
    (6, 0x8459, "A9322069A3C9FFF00A20118D202EFA71",
     "While somebody carries the Golden Card, item shops give no Lottery Ticket."),
    (6, 0x8609, "A904850CA40CB91B8620C38DC60CD0F4",
     "Lifting a curse destroys every cursed thing the patient wears."),
    (6, 0x861C, "6F4C575F",
     "Cursed when put on: Gremlin's Tail, Sword of Destruction, Gremlin's Armor and Evil Shield."),
    (6, 0x8803, "BD6306C903F00BC902F009E8E005D0F0A2FF8A60A90560",
     "In the lottery three equal marks win, two equal marks leave the ticket for another try."),
    (4, 0x9DDE, "B9C1BD8599B9C2BD859AB9C3BD859BB9C4BD859C",
     "The strength, agility, HP and MP of a level come from a table alone: the name changes nothing."),
    (4, 0x9E42, "469A", "Defense is half of the agility (rounded down) plus everything worn."),
    (4, 0x9E5F, "BDAABE18799900999900", "Attack is the strength plus the weapon in hand."),
    (6, 0x8B04, "20ECD0",
     "Attack and defense are reckoned again when EQUIP is used, not when a thing is sold or destroyed."),
    (4, 0xA4C1, "A90A4C20A0", "The Wizard's Ring breaks once in 10 uses."),
    (4, 0xA9E2, "A95220B0C490162007B0B011", "In the Clothes Hiding a hero dodges 1 blow in 8 more."),
    (4, 0xAF20, "A95820CCAFB05A", "The Magic Armor weakens damage spells."),
    (4, 0xAF27, "A95B20CCAFB053", "The Armor of Erdrick weakens spells and breath."),
    (4, 0xAF9E, "46B166B0A5B1859AA5B08599469A6699ADE506C953F00D18A59965B085B0A59A65B185B1",
     "The Water Flying Cloth halves the damage, the two armors take off a quarter."),
    (4, 0xA1B2, "A96120E7A490058A18690FAABDF9B4",
     "The Mysterious Hat makes spells cheaper in battle (the second price list, 15 bytes on)."),
    (6, 0x8BCF, "A240", "Heal outside battle has a power of 64."),
    (6, 0x8BD7, "A264", "Healmore outside battle has a power of 100, less than the 128 it has in battle."),
    (6, 0x95F1, "A264202BF7", "The Medical Herb has a power of 100 outside battle, as in battle."),
    (6, 0x965E, "201D964C518C", "The Wing of the Wyvern is taken from the bag before the game looks if it can work."),
    (6, 0x92BA, "A92C2069A33026A92D2069A3301F", "Don Mahone takes the Magic Loom and the Dew's Yarn together."),
    (4, 0xB42D, "A9322020A0F00DA9072020A018690F85A9",
     "Chance: 1 in 50 revives and heals a dead prince, otherwise one of seven effects."),
    (4, 0xB527, "0304100E1D3C3B3D",
     "The eight things that can be used in battle for an effect; who may wear them is not asked."),
    (6, 0x9813, "202EFA432032FA87205DA3202EFA47", "The Dragon's Potion saves the game anywhere and is not used up."),
]


def check_facts(rom_bytes):
    """The entries of CODE_FACTS a ROM does not agree with ([] for the supported one)."""
    from .data import Rom
    r = Rom(rom_bytes)
    return [(b, a, what) for b, a, hx, what in CODE_FACTS if r.at(b, a, len(hx) // 2) != bytes.fromhex(hx)]


# --------------------------------------------------------------------------
# THE TABLES, READY TO ASK
# --------------------------------------------------------------------------
SYMBOLS = ("suns", "stars", "moons", "water drops", "hearts")


def town(m):
    """The name of the place a map belongs to, short: "Cannock" and not "Cannock Castle"."""
    return PLACES[PLACE_OF[m]][0].replace(" Castle", "") if m in PLACE_OF else MAPS.get(m, "map %d" % m)


class Book:
    """D["items"] by id, and where things are sold, lie and fall, put together once."""

    def __init__(self, D):
        T, E = D["items"], D.get("events") or {}
        self.D, self.T = D, T
        self.item = {row["id"]: row for row in T["items"]}
        self.spell = {s["name"]: s for s in T["spells"]}
        self.sold = {}                                   # id -> maps, in the order of the story
        self.people = {k: "%s (%d,%d)" % ((town(v[0]),) + tuple(v[1:3])) for k, v in E.get("people", {}).items()}
        for s in sorted(T["shops"], key=lambda s: s["map"]):
            for i in s["sells"]:
                if s["map"] not in self.sold.setdefault(i, []):
                    self.sold[i].append(s["map"])
            if JAILORS_KEY in s["sells"]:
                self.people["key_shop"] = "%s (%d,%d)" % ((town(s["map"]),) + tuple(s["keeper"]))
        self.gates = [(l[1], l[2], PLACES[PLACE_OF[l[3]]][0]) for l in (D.get("maps") or {}).get("links", ())
                      if l[0] == WORLD and l[3] in PLACE_OF and PLACES[PLACE_OF[l[3]]][2] == "town"]
        self.lies, self.falls = {}, {}                   # thing or crest -> [(how, words)]; thing -> [(1 in n, monster)]
        for how, rows in (("In a chest", E.get("chests", ())), ("Hidden, SEARCH there", E.get("search", ()))):
            for c in rows:
                key = c.get("item") or CREST_NAMES.get(c.get("crest"))
                if key:
                    self.lies.setdefault(key, []).append((how, self.spot(c)))
                elif c["map"] == LIGHTHOUSE_2F and c["kind"] == "empty":
                    self.people["gremlin_chest"] = self.spot(c)
        for m in (D.get("monsters") or {}).get("monsters", ()):
            if m["drop"] and m["id"] < NO_SPOILS:
                self.falls.setdefault(m["drop"], []).append((m["drop_in"], m["name"]))

    def spot(self, c):
        """Where a row of the treasure lists lies: "Lake Cave B2 (20,20)"."""
        x, y = c["x"], c["y"]
        if x is None:
            return "%s, any tile, 1 chance in %d each time" % (MAPS[c["map"]], c["one_in"])
        if c["map"] != WORLD:
            return "%s (%d,%d)" % (MAPS[c["map"]], x, y)
        near = min(self.gates, default=None, key=lambda t: max(abs(around(x - t[0])), abs(around(y - t[1]))))
        return "overworld (%d,%d)" % (x, y) + (", %s of %s" % (rel(x, y, near[0], near[1]), near[2]) if near else "")

    def name(self, i):
        it = self.item.get(i)
        return it["name"] if it else "item %d" % i

    def kind(self, i):
        return self.item[i]["kind"] if i in self.item else "tool"

    def cursed(self, i):
        return i in self.item and self.item[i]["cursed"]

    def plus(self, i):
        """The attack or defense a thing gives; 0 for None."""
        it = self.item.get(i) or {}
        return it.get("attack", it.get("defense", 0))

    def worn(self, p):
        """{kind: id} of the gear a hero wears."""
        return {self.kind(i): i for i, on in p.bag if on and self.kind(i) != "tool"}

    def price(self, i, g):
        """What a shop asks the party: a quarter less with the Golden Card."""
        p = self.item[i]["price"]
        return p - p // 4 if g is not None and g.has(CARD) else p

    def mp(self, name, p, battle=False):
        """What a spell costs a hero now: the Mysterious Hat helps in battle only."""
        s = self.spell[name]
        if "battle" in s and (battle or "field" not in s):
            return s["battle"]["mp_hat" if p.wears(HAT) else "mp"]
        return s["field"]["mp"]


_book = [None, None]


def book(D):
    """The Book of these tables, or None when there are none (or not the part about things)."""
    if not D or not D.get("items"):
        return None
    if _book[0] is not D:
        _book[:] = D, Book(D)
    return _book[1]


def name_of(g, h):
    """A hero as the overlay calls him: by his own name once he is in the party."""
    p = g.party[h] if g is not None else None
    return p.name if p is not None and p.present and p.name else NAMES[h]


def listed(words):
    words = list(words)
    return " and ".join([", ".join(words[:-1]), words[-1]]) if len(words) > 1 else "".join(words)


def amount(e, unit="HP"):
    return "%d-%d %s (about %d)" % (e[0], e[2], unit, e[1])


# --------------------------------------------------------------------------
# WORDS
# --------------------------------------------------------------------------
# What a thing does beyond its figures. {name}: where a person of the story stands (Book.people).
CURSE = "Cursed: once put on it cannot be taken off or replaced. A House of Healing lifts the curse and destroys it"
FREEZES = "The wearer freezes in 1 attack of 4"
NO_RETURN = "caves, towers, the false Midenhall, Hargon's Castle 7F and Charlock Castle B8"
NOTES = {
    FALCON: ["FIGHT strikes twice"],
    DESTRUCTION: [CURSE, "1 blow in 8 is critical, not 1 in 64", FREEZES],
    DRAGON_KILLER: ["No stronger against dragons than against others"],
    HIDING: ["The wearer dodges 1 blow in 8 more"],
    WATER_CLOTH: ["Halves the damage of spells and breath",
                  "No harm from swamp and from the lava of the Sea Cave. Barriers still hurt",
                  "From Don Mahone, {don_mahone}, for the Magic Loom and the Dew's Yarn. He has it ready after you save, "
                  "reset and load. The princess needs a free place in her bag"],
    GREMLINS_ARMOR: [CURSE, FREEZES],
    EVIL_SHIELD: [CURSE, FREEZES],
    MAGIC_ARMOR: ["A quarter less damage from spells, not from breath"],
    ARMOR_ERDRICK: ["A quarter less damage from spells and breath", "No harm from any floor: swamp, lava, barriers",
                    "Trapped chests do nothing while Midenhall wears it"],
    HAT: ["Spells cost about a quarter less MP, in battle only"],
    HELMET_ERDRICK: ["From the keeper in the shrine southeast of Rimuldar, for the Token of Erdrick"],
    TOKEN: ["The keeper in the shrine southeast of Rimuldar gives the Helmet of Erdrick for it"],
    TRESURES: ["The merchant in {treasure_merchant} gives the Echoing Flute for them"],
    MOON_FRAGMENT: ["USE it at the shoals around the Sea Cave, and the ship can pass. It is kept"],
    CHARM: ["USE it in the false Midenhall inside Hargon's Castle: the illusion ends. It is kept",
            "From Rubiss, when you have all five crests"],
    EYE: ["USE it in the swamp before the Cave to Rhone: the mountain opens. After a reset it has to be used again",
          "On (13,4) of Hargon's Castle 1F it takes the party up. It is kept"],
    WORLD_LEAF: ["Brings a dead hero back with 1 HP, outside battle. Wasted on a living one",
                 "Only one at a time, but another can be found after use"],
    FLUTE: ["Its tune has an echo where a crest is still to be found. Nothing is written then: listen",
            "From the merchant in {treasure_merchant}, for the Tresures"],
    MIRROR: ["USE it in Hamlin when the dog stands beside you: the Princess of Moonbrooke joins. Used up then"],
    YARN: ["Don Mahone, {don_mahone}, makes the Water Flying Cloth of it on the Magic Loom",
           "Not found while you have the cloth"],
    LOOM: ["Don Mahone, {don_mahone}, makes the Water Flying Cloth on it from the Dew's Yarn"],
    CLOAK_WIND: ["USE puts it on. Then the party glides when it steps off a tower: the way across the strait at the "
                 "Dragon's Horns"],
    TAIL: ["Cursed. USE puts it on, and an enemy's Sleep and Stopspell work 24 times in 32, not 12",
           "A House of Healing lifts the curse and destroys it"],
    BANE: ["USE puts it on, and an enemy's Sleep and Stopspell work 3 times in 32, not 12"],
    POTION: ["USE saves the game on the spot, as often as you like",
             "After loading you still start at the king or priest where you saved last"],
    CARD: ["Nothing to USE: while it is in a bag, weapon and item shops are a quarter cheaper",
           "Item shops give no Lottery Tickets then"],
    TICKET: ["One game at a lottery. Two equal marks give it back",
             "Item shops add one to 1 purchase in 6, if the buyer has room"],
    FAIRY_WATER: ["On the overworld it keeps off troops whose strongest has less attack than half of Midenhall's",
                  "Gone after 128 steps on any map. The same as REPEL"],
    WING: ["Takes the party and the ship to the place where you saved last",
           "Lost for nothing where it does not work: " + NO_RETURN],
    GOLDEN_KEY: ["Opens golden doors in towns and castles, and every door in caves and towers. It is kept",
                 "The dog of Zahan shows which of the two places it is"],
    SILVER_KEY: ["Opens silver doors in towns and castles, and every door in caves and towers. It is kept"],
    JAILORS_KEY: ["Opens prison cells in towns and castles, nothing in caves and towers. It is kept",
                  "The item shop of {key_shop} has it on the empty line of its list: choose that line"],
    WATERGATE_KEY: ["USE it at (2,4) in the watergate house of Tuhn. Used up then",
                    "From Roge Fastfinger, {roge_fastfinger}"],
    ANTIDOTE: ["Cures poison, in battle and outside"],
    RING: ["It breaks 1 time in 10"],
}
LEFT_AGAIN = (TICKET, FAIRY_WATER, WING, ANTIDOTE, HERB)                  # these fall also when one is carried
USED_UP = (WORLD_LEAF, TICKET, FAIRY_WATER, WING, ANTIDOTE, HERB)
AIM = {"one enemy": "to one enemy", "one group": "to every enemy of one group", "all enemies": "to every enemy"}
CREST_NOTES = {
    "Moon Crest": "From the King of {king_osterfair}: accept, beat his Saber Lion, then talk to him again before you "
                  "leave",
    "Stars Crest": "The empty chest in {gremlin_chest} brings four Gremlins: beat them",
    "Water Crest": "Two monsters stand before it",
}
# spell -> what it does, {hp} for the figures of the tables; then the same from a monster: words, or the name of its
# power in D["monsters"]["power"]
TRICK = "A monster's works 12 times in 32 on each hero"
SPELL_NOTES = {
    "Firebal": ("{hp} to one enemy", "FIREBAL"),
    "Firebane": ("{hp} to every enemy", "FIREBANE"),
    "Infernos": ("{hp} to every enemy of one group", ""),
    "Explodet": ("{hp} to every enemy", "EXPLODET"),
    "Sleep": ("Puts a group to sleep", TRICK + ", with the Dragon's Bane 3 times"),
    "Stopspell": ("A group can cast no more spells", TRICK + ", with the Dragon's Bane 3 times"),
    "Surround": ("A group misses 1 blow in 4", TRICK),
    "Defeat": ("Kills every enemy of a group it works on", "A monster's kills each hero 1 time in 8"),
    "Defence": ("Lowers the defense of all enemies by about an eighth a cast, down to half", ""),
    "Increase": ("Raises the defense of the whole party by about an eighth a cast, up to one and a half", ""),
    "Sacrifice": ("Kills the caster and all enemies, but not the last five bosses. No experience, no gold",
                  "A monster's kills the whole party"),
    "Heal": ("Heals {hp}", ""),
    "Healmore": ("Heals {hp}", ""),
    "Healall": ("Heals all HP of one hero", ""),
    "Chance": ("One of seven by chance: the enemies are confused, killed, put to sleep, weakened or driven off, or the "
               "party is healed or better defended", "1 time in 50 a dead prince comes back"),
    "Antidote": ("Cures poison", ""),
    "Outside": ("Takes the party out of a cave or tower", ""),
    "Repel": ("On the overworld it keeps off troops whose strongest has less attack than half of Midenhall's",
              "Gone after 127 steps on any map"),
    "Return": ("Takes the party and the ship to the place where you saved last", "Does not work in " + NO_RETURN),
    "Open": ("Opens any locked door beside you", ""),
    "Stepguard": ("No harm from barriers until you step off them", "Swamp and lava still hurt"),
    "Revive": ("Brings a dead hero back with 1 HP", ""),
}
RESISTED = ("Firebal", "Firebane", "Infernos", "Explodet", "Sleep", "Stopspell", "Surround", "Defeat", "Defence")
# Names that are ordinary words too: known in capitals only, or as the game writes them while a battle goes on.
ORDINARY = {"Sleep", "Surround", "Defeat", "Defence", "Increase", "Sacrifice", "Heal", "Chance", "Antidote", "Outside",
            "Repel", "Return", "Open", "Revive"}
OTHER_NAMES = {HERB: "Medical Herbs", ANTIDOTE: "Antidote Herbs", WING: "Wings of the Wyvern", TICKET: "Lottery Tickets",
               RING: "Wizard's Rings", STRENGTH: "Shields of Strength", WORLD_LEAF: "Leaf of the World Tree"}


# --------------------------------------------------------------------------
# TIPS
# --------------------------------------------------------------------------
_last = [None, None, None]


def item_tips(g, D):
    """name -> lines: every thing, crest and spell: what it does, for whom, against what they wear, price and place."""
    B = book(D)
    if B is None:
        return {}
    key = None if g is None else (
        g.gold, g.crests, g.save_point, g.map, bool(g.battle), g.party[0].atk,
        tuple((p.present, p.name, p.level, p.str, p.mp, tuple(p.bag), len(p.spells["battle"]), len(p.spells["field"]))
              for p in g.party))
    if _last[0] is D and _last[1] == key:
        return _last[2]
    tips = {}
    for i, it in B.item.items():
        tips[it["name"]] = _thing(B, g, it)
        if i in OTHER_NAMES:
            tips[OTHER_NAMES[i]] = tips[it["name"]]
    for bit, name in CREST_NAMES.items():
        tips[name] = _crest(B, g, name, bit)
    for name, s in B.spell.items():
        tips[name.upper()] = _spell(B, g, s)
        if name not in ORDINARY or (g is not None and g.battle and "battle" in s):
            tips[name] = tips[name.upper()]
    rows = offers(g, B) if g is not None else ()
    for kind in KINDS:                                   # what gear_line() writes for an empty place
        tips["no " + kind] = ["Nothing in this place"] + [_offer_line(g, B, o) for o in rows if o[1] == kind and o[2] is None]
    _last[:] = D, key, tips
    return tips


def _thing(B, g, it):
    i, kind = it["id"], it["kind"]
    party = [(h, p) for h, p in enumerate(g.party) if p.present] if g is not None else []
    out = []
    if kind != "tool":
        stat = "attack" if kind == "weapon" else "defense"
        who = "for everybody" if len(it["heroes"]) == 3 else "only for " + listed(name_of(g, h) for h in it["heroes"])
        out.append("%s, %s +%d, %s" % (kind.capitalize(), stat, it[stat], who))
        out += [_against(B, p, it, stat) for h, p in party if h in it["heroes"]]
    out += [_fill(B, note) for note in NOTES.get(i, ())] + _use(it)
    if it["cursed"]:
        out += ["To free %s costs %d G" % (p.name, B.T["healing"]["curse"] * p.level) for _, p in party if p.wears(i)]
    if party:
        if i == WING:
            out.append("Now it leads to " + SAVE_PLACES[g.save_point])
        elif i == FAIRY_WATER:
            out.append(_kept_off(g))
        elif i == FLUTE and g.has(i):
            out.append("Here: an echo" if any(
                f["first"] <= g.map <= f["last"] and not g.crests & f["crest"]
                for f in (B.D.get("events") or {}).get("flute", ())) else "Here: no echo")
        have = [(p.name, sum(k == i and (kind == "tool" or not on) for k, on in p.bag)) for _, p in party]
        have = ["%s%s" % (n, " (%d)" % k if k > 1 else "") for n, k in have if k]
        if have:
            out.append("%s by %s" % ("Carried" if kind == "tool" else "Carried, not worn,", listed(have)))
    return out + _money(B, g, it)


def _fill(B, note):
    """The place of a person put into a note; without the tables of the story the bare note."""
    for k, v in B.people.items():
        note = note.replace("{%s}" % k, v)
    return note if "{" not in note else note.split(", {")[0].split(" {")[0]


def _against(B, p, it, stat):
    """What a thing would change for a hero who can use it, against what he wears in that place."""
    i, kind = it["id"], it["kind"]
    old = B.worn(p).get(kind)
    if old == i:
        return p.name + " wears it"
    if B.cursed(old):
        return "%s cannot change the %s: it is cursed" % (p.name, B.name(old))
    if FALCON in (i, old):                               # two blows against one: the attack alone does not tell
        new, now = ("%d blow%s with attack %d" % ((2, "s") + (p.str + B.plus(k),) if k == FALCON else
                                                  (1, "") + (p.str + B.plus(k),)) for k in (i, old))
        return "%s: %s, now %s (%s)" % (p.name, new, now, B.name(old) if old else "no weapon")
    return "%s: %s %+d, now %s" % (p.name, stat, B.plus(i) - B.plus(old),
                                   "%s +%d" % (B.name(old), B.plus(old)) if old else "no " + kind)


def _use(it):
    """What USE does, with the figures of the tables."""
    i, b, f, out = it["id"], it.get("battle"), it.get("field"), []
    if i == HERB:
        out.append("Heals %s" % amount(b["hp"]) + (", in battle and outside" if f["hp"] == b["hp"] else
                                                   " in battle, %s outside" % amount(f["hp"])))
    elif i == RING:
        out.append("Gives the user %s, in battle and outside" % amount(b["mp"], "MP"))
    elif i == STRENGTH:
        out.append("USE in battle: heals the user by %s" % amount(b["hp"]))
    elif i == LIGHT_SWORD:
        out.append("USE in battle: all enemies it works on miss 1 blow in 4")
    elif b and "hp" in b:
        out.append("USE in battle: %s %s" % (amount(b["hp"]), AIM[b["target"]]))
    if b and it["kind"] != "tool":
        out.append("That works from anybody's bag, without MP, as often as you like")
    if i in USED_UP:
        out.append("Used up")
    return out


def _kept_off(g):
    return "Now: troops with attack below %d" % (g.party[0].atk // 2)


def _money(B, g, it):
    """Where a thing comes from, its price and what a shop pays."""
    i, gear, out = it["id"], it["kind"] != "tool", []
    towns = B.sold.get(i)
    if towns:
        p = B.price(i, g)
        out.append("%d G%s in %s" % (p, " with your Golden Card" if p != it["price"] else "", ", ".join(map(town, towns))))
        if g is not None:
            out.append("You have %d G: %s" % (g.gold, "enough" if g.gold >= p else "%d G short" % (p - g.gold)))
    if gear or not towns:
        rows = {}
        for how, words in B.lies.get(i, ()):
            rows.setdefault(how, []).append(words)
        out += ["%s: %s" % (how, "; ".join(words)) for how, words in rows.items()]
        if i == STAFF and "evil_clown" in B.people:
            out.append("The Evil Clown in the cellar of %s always leaves one" % B.people["evil_clown"])
        falls = sorted(B.falls.get(i, ()))[:4]
        if falls:
            out.append("Left by " + ", ".join("%s (1 in %d)" % (n, k) for k, n in falls))
            if i not in LEFT_AGAIN:
                out.append("Not left again while the party has one")
    prizes = B.T["lottery"]["prizes"]
    if i in prizes and i != HERB:
        out.append("Lottery prize for three " + SYMBOLS[prizes.index(i)])
    out.append("A shop pays %d G for it" % it["sell"] if it["sell"] else "Cannot be sold or thrown away")
    return out


def _enough(mp, cost, name=""):
    n = mp // cost
    return "%d MP is %s%s" % (mp, "enough for %d" % n if n else "not enough" + (" for" if name else ""), " " + name if name else "")


def _crest(B, g, name, bit):
    out = [] if g is None else ["You have it" if g.crests & bit else "Not found yet"]
    if name in CREST_NOTES:
        out.append(_fill(B, CREST_NOTES[name]))
    out += ["%s: %s" % row for row in B.lies.get(name, ())]
    out.append("For all five Rubiss gives the Charm of Rubiss")
    if g is not None:
        out[-1] += ". You have %d" % bin(g.crests & 0x1F).count("1")
    return out


def _spell(B, g, s):
    name, b, f = s["name"], s.get("battle"), s.get("field")
    does, more = SPELL_NOTES[name]
    cost = "%d MP" % (b or f)["mp"]
    if b and f and f["mp"] != b["mp"]:
        cost = "%d MP in battle, %d outside" % (b["mp"], f["mp"])
    if b and b["mp_hat"] != b["mp"]:
        cost += ", %d%s with the Mysterious Hat" % (b["mp_hat"], " in battle" if f else "")
    out = ["Spell %s, %s" % ("in battle and outside" if b and f else "in battle" if b else "outside battle", cost)]
    if "{hp}" in does:
        figures = amount(b["hp"])
        if f and f.get("hp", b["hp"]) != b["hp"]:
            figures += " in battle, %s outside" % amount(f["hp"])
        does = does.replace("{hp}", figures)
    out.append(does + (". Each enemy may resist" if name in RESISTED else ""))
    if more.isupper():
        power = ((B.D.get("monsters") or {}).get("power") or {}).get(more)
        more = power and "A monster's does %s to %s" % (
            amount(spread(power)), "one hero" if AIM.get(b["target"]) == "to one enemy" else "every hero")
    if more:
        out.append(more)
    for h in (1, 2):
        level = s["learn"].get(HEROES[h])
        p = g.party[h] if g is not None and g.party[h].present else None
        if level is None:
            continue
        if p is not None and (name in p.spells["battle"] or name in p.spells["field"]):
            out.append("%s knows it: %s" % (p.name, _enough(p.mp, B.mp(name, p, bool(g.battle)))))
        else:
            out.append("%s learns it at level %d" % (name_of(g, h), level) + (", now %d" % p.level if p else ""))
    if g is not None and name == "Return":
        out.append("Now it leads to " + SAVE_PLACES[g.save_point])
    elif g is not None and name == "Repel":
        out.append(_kept_off(g))
    return out


# --------------------------------------------------------------------------
# THE PARTY
# --------------------------------------------------------------------------
def gear_line(g, D):
    """What each hero wears: one text, a line a hero."""
    B = book(D)
    if B is None or g is None:
        return ""
    out = []
    for p in g.party:
        if p.present:
            on = B.worn(p)
            out.append("%s: ATK %d · DEF %d · %s" % (p.name, p.atk, p.df, " · ".join(
                B.name(on[k]) if k in on else "no " + k for k in KINDS)))
    return "\n".join(out)


def bag_lines(g, D):
    """What each hero carries beyond the gear he wears, and how many of his eight places are taken; nothing about
    a hero who has only what he wears."""
    B = book(D)
    if B is None or g is None:
        return []
    out = []
    for p in g.party:
        if p.present:
            rows = {}
            for i, on in p.bag:
                if not on or B.kind(i) == "tool":
                    word = B.name(i) + (" (worn)" if on else "")
                    rows[word] = rows.get(word, 0) + 1
            if rows:
                out.append("%s's bag, %d of 8: %s" % (p.name, len(p.bag), ", ".join(
                    w + (" x%d" % n if n > 1 else "") for w, n in rows.items())))
    return out


def to_next(g, D):
    """[(hero, "123 XP to Lv 8")] for everybody in the party; [] without the tables."""
    B, out = book(D), []
    for h, p in enumerate(g.party) if B else ():
        if p.present:
            rows = B.T["levels"][HEROES[h]]
            out.append((p, "highest level" if p.level >= len(rows) else
                        "%s XP to Lv %d" % ("{:,}".format(max(0, rows[p.level][1] - p.exp)), rows[p.level][0])))
    return out


def self_lines(g, D):
    """What the next level brings, the spells with their MP, and what is at work now."""
    B = book(D)
    if B is None or g is None:
        return []
    party, out, fighting = [(h, p) for h, p in enumerate(g.party) if p.present], [], bool(g.battle)
    for h, p in party:
        rows = B.T["levels"][HEROES[h]]
        if not p.alive:
            out.append("%s is dead and earns no XP" % p.name)
        if p.level >= len(rows):
            continue
        now, then = rows[p.level - 1], rows[p.level]
        new = {}
        for s in B.T["spells"]:
            if s["learn"].get(HEROES[h], 0) > p.level:
                new.setdefault(s["learn"][HEROES[h]], []).append(s["name"].upper())
        gain = ["%s +%d" % (w, b - a) for w, a, b in zip(("STR", "AGI", "HP", "MP"), now[2:], then[2:]) if b > a]
        gain += new.pop(then[0], [])
        later = "%s at Lv %d" % (listed(new[min(new)]), min(new)) if new else ""
        if gain or later:
            out.append("%s, %s" % (p.name, ". ".join(x for x in (
                "Lv %d brings %s" % (then[0], ", ".join(gain)) if gain else "", later) if x)))
    for h, p in party:
        known = p.spells["battle"] + [n for n in p.spells["field"] if n not in p.spells["battle"]]
        if known:
            line = "%s's spells, MP: %s" % (p.name, " · ".join("%s %d" % (n.upper(), B.mp(n, p, fighting)) for n in known))
            heals = [n for n in ("Healmore", "Heal") if n in known]
            if heals and p.alive:
                heal = next((n for n in heals if p.mp >= B.mp(n, p, fighting)), heals[-1])
                line += ". " + _enough(p.mp, B.mp(heal, p, fighting), heal.upper())
            out.append(line)
    if g.repel:
        out.append("%s: %d more steps" % ("Fairy Water" if g.repel_by == "Fairy Water" else "REPEL", g.repel))
    if g.stepguard:
        out.append("STEPGUARD: no harm from barriers")
    for h, p in party:
        bad = [B.name(i) for i, on in p.bag if on and B.cursed(i)]
        if bad:
            out.append("%s is cursed by the %s. A House of Healing lifts that for %d G and destroys it" % (
                p.name, listed(bad), B.T["healing"]["curse"] * p.level))
        on = B.worn(p)
        real = (p.str + B.plus(on.get("weapon")), p.agi // 2 + sum(B.plus(i) for k, i in on.items() if k != "weapon"))
        if p.alive and not fighting and (p.atk, p.df) != real:
            out.append("%s still has the power of other gear: ATK %d and DEF %d after the next EQUIP or level" % (
                (p.name,) + real))
    return out


def offers(g, B):
    """[(hero, kind, id worn or None, id to buy, gain, price, maps)]: for every place of every hero the best thing the
    gold is enough for, else the cheapest that beats what he has; what lies unused in a bag counts as his. The Falcon
    Sword is left out on both sides, because its two blows do not compare by attack. Each row is for itself: the gold
    may not be enough for two."""
    out = []
    spare = [i for p in g.party if p.present for i, on in p.bag if not on]
    for h, p in enumerate(g.party):
        on = B.worn(p) if p.present else {}
        for kind in KINDS if p.present else ():
            old = on.get(kind)
            if old == FALCON or B.cursed(old):
                continue
            can = [i for i, it in B.item.items()
                   if it["kind"] == kind and h in it["heroes"] and not it["cursed"] and i != FALCON]
            have = max([B.plus(old)] + [B.plus(i) for i in can if i in spare])
            rows = [(B.plus(i), B.price(i, g), i) for i in can if i in B.sold and B.plus(i) > have]
            rich = [r for r in rows if r[1] <= g.gold]
            if rows:
                plus, price, i = max(rich, key=lambda r: (r[0], -r[1])) if rich else min(rows, key=lambda r: (r[1], -r[0]))
                out.append((h, kind, old, i, plus - B.plus(old), price, B.sold[i]))
    return out


def _offer_line(g, B, o):
    h, kind, _, i, gain, price, maps = o
    where = "here" if g.map in maps else "in " + ", ".join(map(town, maps[:2])) + (
        " and %d more" % (len(maps) - 2) if maps[2:] else "")
    return "%s: %s, %s +%d, %d G %s%s" % (name_of(g, h), B.name(i), "attack" if kind == "weapon" else "defense", gain, price,
                                          where, "" if price <= g.gold else ", %d G short" % (price - g.gold))


def better_gear(g, D, limit=6):
    """What is better than what they wear: first what lies unused in the bags, then what the gold is enough for, the
    greatest gain first, then the rest, the cheapest first."""
    B = book(D)
    if B is None or g is None:
        return []
    out = []
    spare = [(p, i) for p in g.party if p.present for i, on in p.bag if not on and B.kind(i) != "tool"]
    for h, p in enumerate(g.party):
        on = B.worn(p) if p.present else {}
        for kind in KINDS if p.present else ():
            old = on.get(kind)
            rows = [(B.plus(i), q is p, n) for n, (q, i) in enumerate(spare)
                    if B.kind(i) == kind and h in B.item[i]["heroes"] and not B.cursed(i) and FALCON not in (i, old)]
            if rows and not B.cursed(old) and max(rows)[0] > B.plus(old):
                plus, own, n = max(rows)
                q, i = spare.pop(n)
                out.append("%s can put on the %s%s: %s +%d" % (
                    p.name, B.name(i), "" if own else " from %s's bag" % q.name,
                    "attack" if kind == "weapon" else "defense", plus - B.plus(old)))
    rows = sorted(offers(g, B), key=lambda o: (o[5] > g.gold, -o[4] if o[5] <= g.gold else o[5], o[0]))
    return (out + [_offer_line(g, B, o) for o in rows])[:limit]


# --------------------------------------------------------------------------
# PLACES
# --------------------------------------------------------------------------
def shop_notes(D, m, g=None):
    """What is traded on a map: goods with prices, inn, House of Healing, lottery. With g the prices are those the party
    pays now: Golden Card, number of heroes, their levels."""
    B = book(D)
    if B is None:
        return []
    T, out = B.T, []
    party = [p for p in g.party if p.present] if g is not None else []

    def here(rows):
        return [(s, "(%d,%d)" % tuple(s["keeper"])) for s in rows if s["map"] == m]

    for s, at in here(T["shops"]):
        out.append("%s %s: %s" % ("Weapons and armor" if s["kind"] == "weapons" else "Items", at, ", ".join(
            "%s %d" % (B.name(i), B.price(i, g)) for i in s["sells"])))
        if JAILORS_KEY in s["sells"]:
            out[-1] += ". The key is the empty line of the list"
    for s, at in here(T["inns"]):
        out.append("Inn %s: %d G a head" % (at, s["price"]))
        if len(party) > 1:
            out[-1] += ", %d G for you" % (s["price"] * len(party))
        if any(p.dead for p in party):
            out[-1] += ". The dead pay too and stay dead"
    H = T["healing"]
    for s, at in here(H["places"]):
        out.append("House of Healing %s: poison %d G, curse %d G, revival %d G, each times the level" % (
            at, H["poison"], H["curse"], H["revive"]))
        need = []
        for p in party:
            if p.dead:
                need.append("revive %s %d G" % (p.name, H["revive"] * p.level))
            if p.poisoned:
                need.append("cure %s %d G" % (p.name, H["poison"] * p.level))
            if any(on and B.cursed(i) for i, on in p.bag):
                need.append("free %s of the curse %d G" % (p.name, H["curse"] * p.level))
        if need:
            out[-1] += ". Now: " + ", ".join(need)
    for s, at in here(T["lottery"]["places"]):
        out.append("Lottery %s: a ticket wins %s" % (at, ", ".join(
            "%s 1 in %d" % (B.name(i), round(n)) for i, n in lottery_odds(T))))
    if m == TANTEGEL and "magic_tantegel" in B.people:
        out.append("The wizard at %s restores MP for nothing" % B.people["magic_tantegel"].split(" ")[-1])
    if m == RHONE_SHRINE:
        out.append("The priest revives and heals everybody for nothing")
    return out


def lottery_odds(T):
    """[(item, n)]: a ticket wins it 1 time in n, the likeliest first. Every mark of a reel stops equally often (2,100
    games on the running game fitted that), and a ticket that comes back is played again."""
    count = [[reel.count(s) for s in range(5)] for reel in T["lottery"]["reels"]]
    three = [count[0][s] * count[1][s] * count[2][s] for s in range(5)]
    none = sum(count[0][i] * count[1][j] * count[2][k] for i in range(5) for j in range(5) for k in range(5)
               if len({i, j, k}) == 3)
    ends = float(sum(three) + none)                      # the games that use the ticket up
    return sorted(((i, ends / n) for i, n in zip(T["lottery"]["prizes"], three) if n), key=lambda row: row[1])
