# -*- coding: utf-8 -*-
"""Dragon Warrior II: the battle module. What stands in memory during a fight, and what it means.

    parse(read, D)                  the fight as it stands, or None           (read: address -> byte)
    view(g, D, fight=None)          {title, foes, lines, short} for the overlay
    worst_turn(g, D)                per hero: the most HP one round can take, and his chance to fall
    tips(D, ids)                    {monster name: [lines]}: everything about a kind, for the pointer
    encounters(D, map, x, y, ship)  [lines]: the monsters of a place, for the map notes

D is what data.load_data() returns; its part D["monsters"] was read from the player's own ROM. Without it
(None) the fight is still found, but there are no names and no figures. The arithmetic follows the game's
battle code (bank 4); the addresses are given where a rule could be doubted. Every formula was compared with
the ROM's own routines and with fights in the running game.
"""

# (bank, CPU address, bytes, meaning): the rules used here that the list in data.py does not have.
CODE_FACTS = [
    (4, 0xAA55, "A009B1B5AACA8A91B5A003A9FF91B720849AD004A9FE859820DC9CACE206A9FF91B560",
     "A monster that runs away is taken off the count and out of its group first; its place in the table is emptied "
     "only after the message."),
    (4, 0x961E, "ACDD06C000F017", "Monsters that have not seen the party do nothing in the first round."),
    (4, 0xA8B3, "A9082020A0ADEB06C599900FA000B1B7297F91B7A920",
     "A sleeping monster does nothing in its turn, not even when it wakes up."),
    (4, 0xB222, "20D4B2A20086C5B5A3C903F009", "A monster aims at any of the standing heroes with the same chance."),
]

# What has to be read from RAM for all of this (start, length).
RANGES = ((0x008E, 1), (0x0098, 1), (0x05FE, 1), (0x0600, 0x1A), (0x0162, 0x10), (0x0624, 0xC9))
HERO, GROUPS, SLOTS = 0x062D, 0x0663, 0x068F
HERO_NAMES = ("Midenhall", "Cannock", "Moonbrooke")
MONSTERS = 82
ATLAS, BAZUZU, ZARLOX, HARGON, MALROTH = 78, 79, 80, 81, 82       # nobody runs from these five ($95A2)
GREMLIN, EVIL_CLOWN, SABER_LION, OZWARG, GOLD_BATBOON = 30, 54, 58, 60, 76

# What a monster can do with its turn.
ATTACK, HEROIC, POISON, FAINT, PARRY, FLEE, DEFENCE = 0, 1, 2, 3, 4, 5, 16
SLEEP, STOPSPELL, SURROUND, DEFEAT, SACRIFICE, SWEET, FOCUS = 18, 19, 20, 21, 22, 27, 30
HELP, TWICE = 28, 29
CHANTS = range(6, 23)                                              # what Stopspell ends
ACTIONS = {
    0: "attack", 1: "heroic attack", 2: "poison attack", 3: "fainting blow", 4: "parry", 5: "run away",
    6: "Firebal", 7: "Firebane on all", 8: "Explodet on all", 9: "Heal on itself", 10: "Healmore on itself",
    11: "Healall on itself", 12: "Heal on another", 13: "Healmore on another", 14: "Healall on another",
    15: "Revive", 16: "Defence", 17: "Increase", 18: "Sleep", 19: "Stopspell", 20: "Surround", 21: "Defeat",
    22: "Sacrifice", 23: "weak flames on all", 24: "flames on all", 25: "deadly flames on all",
    26: "poison breath", 27: "sweet breath (sleep)", 28: "call for help", 29: "two attacks",
    31: "strange jig (takes MP)"}
# action -> (key of its power in D["monsters"]["power"], a spell and not breath, on all heroes)
MAGIC = {6: ("FIREBAL", True, False), 7: ("FIREBANE", True, True), 8: ("EXPLODET", True, True),
         23: ("weak flames", False, True), 24: ("strong flames", False, True), 25: ("deadly flames", False, True)}

# Our spells and the things that work like one: name -> (battle command, resistance asked).
SPELLS = {
    "Firebal": (1, "damage"), "Infernos": (5, "damage"), "Firebane": (3, "damage"), "Explodet": (14, "damage"),
    "Wizard's Wand": (23, "damage"), "Staff of Thunder": (24, "damage"), "Thunder Sword": (25, "damage"),
    "Sleep": (2, "sleep"), "Stopspell": (6, "stopspell"), "Surround": (7, "surround"),
    "Light Sword": (26, "surround"), "Defence": (8, "defence"), "Defeat": (4, "defeat")}
BATTLE_ITEMS = {0x03: "Wizard's Wand", 0x04: "Staff of Thunder", 0x10: "Thunder Sword", 0x0E: "Light Sword"}
RESISTS = (("damage", "Attack spells"), ("sleep", "Sleep"), ("stopspell", "Stopspell"), ("surround", "Surround"),
           ("defence", "Defence"), ("defeat", "Defeat"))
HOW_OFTEN = ("always", "mostly", "mostly", "half the time", "half the time", "seldom", "seldom", "never")

# Worn things the battle code asks for.
FALCON_SWORD, SWORD_OF_DESTRUCTION, CLOTHES_HIDING, WATER_CLOTH, GREMLINS_ARMOR = 0x09, 0x0C, 0x12, 0x13, 0x17
MAGIC_ARMOR, ERDRICKS_ARMOR, EVIL_SHIELD, MYSTERIOUS_HAT = 0x18, 0x1B, 0x1F, 0x21
FREEZING = {SWORD_OF_DESTRUCTION, GREMLINS_ARMOR, EVIL_SHIELD}     # the wearer loses 1 turn in 4


# --------------------------------------------------------------------------
# THE FIGHT IN MEMORY
# --------------------------------------------------------------------------
def fled(read, slot):
    """This monster has run away: its group is 0xFF at once, its place in the table is emptied only after the
    message ($AA57-$AA75), which waits for a button."""
    return read(SLOTS + 7 * slot + 3) == 0xFF


def in_battle(read):
    """True from the first message until the fight is decided. $8E is 0xFF in the name entry and while an inn
    keeper speaks too, so the table of monsters has to agree with itself as well."""
    if read(0x8E) != 0xFF or read(0x98) != 0:
        return False
    some = 0
    for k in range(4):
        a = GROUPS + 11 * k
        mid, n = read(a), read(a + 9)
        if n > 8 or n and not 1 <= mid <= MONSTERS:
            return False
        living = [(read(a + i), i) for i in range(1, 9)
                  if read(a + i) < 8 and not fled(read, read(a + i))]
        if n and (n != len(living)
                  or any(read(SLOTS + 7 * s + 2) != i or read(SLOTS + 7 * s + 3) != k for s, i in living)):
            return False
        some += n
    return 0 < some <= 8


def monster(D, mid):
    return D["monsters"]["monsters"][mid - 1]


def parse(read, D=None):
    """The fight as a dict, or None when there is none (or not all of RANGES could be read).
    groups: [{id, name, focus (the hero all of them aim at, or None), members: [{slot, name, alive, hp, df,
    asleep, stopped, surrounded}]}]; heroes: three dicts; placed: monsters at the start; exp: earned so far;
    unseen: the monsters have not noticed the party; first: still the first round."""
    try:
        return _parse(read, D)
    except (IndexError, KeyError, TypeError):
        return None


def _parse(read, D):
    if not in_battle(read):
        return None
    learn = D["state"]["spells"] if D and "state" in D else None
    heroes = []
    for i in range(3):
        a = HERO + 18 * i
        s = read(a)
        bag = [b for b in (read(0x0600 + 8 * i + k) for k in range(8)) if b]
        rows = learn[HERO_NAMES[i].lower()]["battle"] if learn and i else ()
        heroes.append({
            "present": bool(s & 0x04), "alive": s & 0x84 == 0x84, "asleep": bool(s & 0x40),
            "surrounded": bool(s & 0x02), "silenced": bool(s & 0x01), "max_hp": read(a + 3) | read(a + 4) << 8,
            "str": read(a + 9), "atk": read(a + 11), "df": read(a + 13), "df_base": read(a + 12),
            "hp": read(a + 14) | read(a + 15) << 8, "mp": read(a + 16), "level": read(a + 17),
            "worn": frozenset(b & 0x3F for b in bag if b & 0x40), "bag": frozenset(b & 0x3F for b in bag),
            "spells": [r["name"] for r in rows if r["name"] and read(0x0617 + i) & r["mask"]]})
    letters = [(read(0x0162 + k), read(0x016A + k)) for k in range(8)]
    many = {i for i, n in letters if 2 <= n <= 8}         # only then the game writes "-A", "-B" behind a name
    groups = []
    for k in range(4):
        a = GROUPS + 11 * k
        mid = read(a)
        if not 1 <= mid <= MONSTERS:
            continue
        name = monster(D, mid)["name"] if D else "Enemy"
        members = []
        for place in range(1, 9):
            v = read(a + place)
            if v >= 16 or v < 8 and fled(read, v):
                continue                          # nobody there, or it ran away
            b, alive = SLOTS + 7 * (v & 7), v < 8
            hp, st = read(b + 4) | read(b + 5) << 8, read(b)
            i, letter = letters[v & 7]
            members.append({"slot": v & 7, "name": name + ("-" + chr(64 + letter) if i == mid and i in many and 1 <= letter <= 8 else ""),
                            "alive": alive, "hp": hp if alive and hp < 0x8000 else 0, "df": read(b + 6),
                            "asleep": bool(st & 0x80), "stopped": bool(st & 0x40), "surrounded": bool(st & 0x01)})
        if members:
            focus = read(a + 10)
            groups.append({"id": mid, "name": name, "focus": focus if focus < 3 else None, "members": members})
    return {"groups": groups, "heroes": heroes, "placed": read(0x05FE) + 1,
            "exp": read(0x0626) | read(0x0627) << 8, "gold": read(0x06E6) | read(0x06EC) << 8,
            "unseen": read(0x06DD) == 0, "first": read(0x06DD) != 0xFF}


def living(b):
    return [(q, m) for q in b["groups"] for m in q["members"] if m["alive"]]


class Fight:
    """The most HP each monster was seen with: it starts with three quarters to all of its highest HP, and
    memory does not keep how many. Give the same object to every view(); it notices a new fight by itself,
    and at once when see(None) is called while there is none."""

    def __init__(self):
        self.top, self.was = {}, None

    def see(self, b):
        if b is None:
            self.top, self.was = {}, None
            return
        now = (b["first"], b["exp"], {m["slot"]: q["id"] for q in b["groups"] for m in q["members"]})
        if self.was and (now[0] and not self.was[0] or now[1] < self.was[1]
                         or any(now[2].get(s, i) != i for s, i in self.was[2].items())):
            self.top = {}
        self.was = now
        for _, m in living(b):
            self.top[m["slot"]] = max(m["hp"], self.top.get(m["slot"], 0))


# --------------------------------------------------------------------------
# THE DICE
# --------------------------------------------------------------------------
# Damage and healing are "number * R / 256", R = 8 + sixteen random 0-15 ($9FFB). The game's generator can
# only make 54 to 202 of it (all its 65,536 states were tried), about 128 on average.
R_MIN, R_MAX = 54, 202


def _dice():
    p = [1.0]
    for _ in range(16):
        q = [0.0] * (len(p) + 15)
        for i, v in enumerate(p):
            for k in range(16):
                q[i + k] += v / 16
        p = q
    p = {i + 8: v for i, v in enumerate(p) if R_MIN <= i + 8 <= R_MAX}
    s = sum(p.values())
    return [(r, v / s) for r, v in p.items()]


DICE = _dice()


def spread(n):
    """(least, most) of a spell or a breath of this power: never less than 1."""
    return max(1, n * R_MIN >> 8), max(1, n * R_MAX >> 8)


def blow(atk, df, r):
    """A blow of a hero ($9F45): attack less half of the defense, times the dice."""
    return (atk - (df >> 1)) * r >> 8


def hero_hit(atk, df):
    """(least, most) of one ordinary blow of a hero; 0 or 1 when the defense is too strong."""
    return (0, 1) if atk - (df >> 1) < 2 else (blow(atk, df, R_MIN), blow(atk, df, R_MAX))


def critical(atk):
    """(least, most) of a critical blow ($A7A1), whatever the defense. Monsters call it a heroic attack."""
    return (atk >> 1) + (atk * R_MIN >> 8), (atk >> 1) + (atk * R_MAX >> 8)


def hero_mean(h, df, dodge=0):
    """What a hero's FIGHT takes off in a turn on average, with dodging and the curse of his things."""
    v = (h["atk"] - (df >> 1)) / 2.0
    v = (v if v >= 1 else 0.5) * (1 - dodge / 64.0)
    return v * (2 if FALCON_SWORD in h["worn"] else 1) * (0.75 if h["worn"] & FREEZING else 1) \
        * (0.75 if h["surrounded"] else 1)


def monster_blow(atk, df, r, asleep=False):
    """A blow of a monster that lands ($9F6C): against strong armor a quarter of the attack counts instead,
    then a quarter comes off; a sleeper takes a quarter more."""
    p = max(atk - (df >> 1), atk >> 2) * r >> 8
    v = max(1, p - (p >> 2))
    return v * 5 >> 2 if asleep else v


def magic_taken(v, spell, worn):
    """What armor leaves of a spell or a breath ($AF03)."""
    v = max(1, v)
    if WATER_CLOTH in worn:
        v >>= 1
    elif ERDRICKS_ARMOR in worn or MAGIC_ARMOR in worn and spell:
        v = (v >> 1) + (v >> 2)
    return max(1, v)


def monster_hit(m, h, asleep=None):
    """(least, most) of one ordinary blow of monster m that lands on hero h."""
    asleep = h["asleep"] if asleep is None else asleep
    return tuple(monster_blow(m["atk"], h["df"], r, asleep) for r in (R_MIN, R_MAX))


def most(D, m, a, h, asleep=False):
    """The most HP action a of monster m can take from hero h."""
    if a in (ATTACK, POISON, FAINT, TWICE):
        return monster_hit(m, h, asleep)[1] * (2 if a == TWICE else 1)
    if a == HEROIC:
        return critical(m["atk"])[1]
    if a in MAGIC:
        key, spell, _ = MAGIC[a]
        return magic_taken(D["monsters"]["power"][key] * R_MAX >> 8, spell, h["worn"])
    return 0


def turn_chances(D, b, q, me):
    """{action: chance} of the next turn of member me of group q. The cleverer half of the monsters (2 and 3)
    thinks again when a trick would be senseless ($B052)."""
    m, heroes = monster(D, q["id"]), b["heroes"]
    awake = [h for h in heroes if h["alive"]]
    hurt = any(o["hp"] < monster(D, p["id"])["hp"] >> 1 for p, o in living(b) if p is not q)

    def sense(a):
        if a == FOCUS:
            return False                                  # a mark, never an action: they all aim at one hero
        if a == SACRIFICE and me["hp"] >= m["hp"] >> 2:
            return False
        if a == FLEE and m["ai"] and heroes[0]["str"] >> 1 < m["atk"]:
            return False
        if m["ai"] < 2:
            return True
        if me["stopped"] and a in CHANTS:
            return False
        if a == SLEEP:
            return any(not h["asleep"] for h in awake)
        if a == STOPSPELL:
            return sum(h["silenced"] for h in awake) != len(awake)
        if a == SURROUND:
            return sum(h["surrounded"] for h in awake) != len(awake)
        if a in (9, 10, 11):
            return me["hp"] < m["hp"] >> 1
        if a in (12, 13, 14):
            return hurt
        return True
    return _shares(D, m, sense)


def _shares(D, m, sense):
    out, was = {}, -1
    for a, top in zip(m["actions"], D["monsters"]["patterns"][m["ai"]] + [255]):
        if sense(a):
            out[a] = out.get(a, 0) + top - was
        was = top
    s = float(sum(out.values()))
    return {a: v / s for a, v in out.items()} if s else {ATTACK: 1.0}


# --------------------------------------------------------------------------
# WHAT ONE ROUND CAN DO TO THE PARTY
# --------------------------------------------------------------------------
def _lose(D, m, me, shares, h, aim):
    """Chances of the HP hero h loses by one monster's turn: a list by HP, the last place is his fall."""
    top = h["hp"]
    out = [0.0] * (top + 1)

    def add(v, p):
        out[min(v, top)] += p
    dodge = 0 if h["asleep"] else 1 - 63 / 64.0 * (7 / 8.0 if CLOTHES_HIDING in h["worn"] else 1)
    x, quarter = m["atk"] - (h["df"] >> 1), m["atk"] >> 2
    fail = 0 if x > quarter else 0.25 if x > m["atk"] >> 3 else 0.5
    lands = (1 - dodge) * (0.75 if me["surrounded"] else 1)
    for a, p in shares.items():
        if me["stopped"] and a in CHANTS:
            add(0, p)
        elif a in (ATTACK, HEROIC, POISON, FAINT, TWICE):
            add(0, p * (1 - aim))
            p *= aim
            if a == HEROIC:                               # works 1 time in 8, else an ordinary blow
                for r, w in DICE:
                    add((m["atk"] >> 1) + (m["atk"] * r >> 8), p * lands * w / 8)
                add(0, p * (1 - lands) / 8)
                p *= 7 / 8.0
            one = {0: 1 - lands * (1 - fail)}
            for r, w in DICE:
                v = monster_blow(m["atk"], h["df"], r, h["asleep"])
                one[v] = one.get(v, 0) + lands * (1 - fail) * w
            if a == TWICE:
                for v, w in one.items():
                    for v2, w2 in one.items():
                        add(v + v2, p * w * w2)
            else:
                for v, w in one.items():
                    add(v, p * w)
        elif a in MAGIC:
            key, spell, everybody = MAGIC[a]
            if not everybody:
                add(0, p * (1 - aim))
                p *= aim
            for r, w in DICE:
                add(magic_taken(D["monsters"]["power"][key] * r >> 8, spell, h["worn"]), p * w)
        else:                                             # Defeat and Sacrifice are counted apart
            add(0, p)
    return out


def _join(a, b):
    n = len(a) - 1
    out = [0.0] * (n + 1)
    for i, p in enumerate(a):
        if p:
            for k, q in enumerate(b):
                if q:
                    out[min(n, i + k)] += p * q
    return out


_last = [None, None]         # the sums take some time: kept until something in the fight changes


def worst_turn(g, D):
    """[for each hero: None when he is not standing, else {most: HP lost if every monster goes for him with
    its hardest blow, fall: his chance to lose all his HP in one round as the monsters really choose, kill: his
    chance to be killed by Defeat or Sacrifice, whatever his HP, parts: [(monster, action, HP)]}].
    Monsters asleep do nothing: even one that wakes loses that turn ($A8B3). Counted without PARRY, without
    healing and without our own blows. Monsters that have not seen the party do not act in that round ($961E)."""
    b = g.battle if hasattr(g, "battle") else g
    if not b or not D:
        return [None] * 3
    key = repr((b["groups"], b["heroes"], b["unseen"]))
    if _last[0] != key:
        _last[:] = [key, _worst(b, D)]
    return _last[1]


def _worst(b, D):
    foes = []
    for q, me in living(b):
        if not me["asleep"] and not b["unseen"]:
            m, shares = monster(D, q["id"]), turn_chances(D, b, q, me)
            if m["ai"] > 1 and HELP in shares and len(shares) > 1:
                # The clever ones call for help only when there is room on the screen, and memory does not say
                # so: the worse case is that there is none and they do something else.
                rest = 1 - shares.pop(HELP)
                shares = {a: p / rest for a, p in shares.items()}
            foes.append((q, me, m, shares))
    standing = sum(h["alive"] for h in b["heroes"])
    out = []
    for i, h in enumerate(b["heroes"]):
        if not h["alive"]:
            out.append(None)
            continue
        parts, asleep, spared, chance, sums = [], [], 1.0, [1.0] + [0.0] * h["hp"], {}
        for q, me, m, shares in foes:
            able = [a for a in shares if not (me["stopped"] and a in CHANTS)]
            v, a = max((most(D, m, a, h, h["asleep"]), -a) for a in able + [PARRY])
            parts.append((me["name"], -a, v))
            # one of them can put him to sleep first, and then the others' blows take a quarter more
            first = most(D, m, FAINT, h) if FAINT in able else 0 if SLEEP in able or SWEET in able else None
            asleep.append((max(most(D, m, a, h, True) for a in able + [PARRY]), first))
            if not me["stopped"]:
                spared *= 1 - shares.get(DEFEAT, 0) / 8 - shares.get(SACRIFICE, 0)
            aim = 1.0 / standing if q["focus"] is None or not b["heroes"][q["focus"]]["alive"] \
                else float(q["focus"] == i)
            sig = (q["id"], aim, me["stopped"], me["surrounded"], tuple(sorted(shares.items())))
            if sig not in sums:
                sums[sig] = _lose(D, m, me, shares, h, aim)
            chance = _join(chance, sums[sig])
        total = sum(p[2] for p in parts)
        if not h["asleep"]:
            later = sum(v for v, _ in asleep)
            total = max([total] + [later - v + first for v, first in asleep if first is not None])
        parts.sort(key=lambda p: -p[2])
        out.append({"most": total, "fall": chance[-1], "kill": 1 - spared, "parts": parts})
    return out


def run_chance(g):
    """Chance that RUN gets the whole party away: 2 in 3 ($95C4), always while the monsters have not seen the
    party, never from the last five nor in front of the chest deep in the Sea Cave ($95A9)."""
    b = g.battle
    if any(q["id"] >= ATLAS for q, _ in living(b)) or g.map == 0x33 and g.x == 16 and g.y in (12, 13):
        return 0.0
    return 1.0 if b["unseen"] else 2 / 3.0


def reward(b, D):
    """(experience for every living hero, least gold, most gold) when all that still stand are killed."""
    left = [monster(D, q["id"]) for q, _ in living(b)]
    e, gold = b["exp"] + sum(m["exp"] for m in left), b["gold"] + sum(m["gold"] for m in left)
    if e and b["placed"] > 1:
        e += e * (b["placed"] - 1) // 10 + 1              # a tenth for every monster beyond the first
    return min(e, 9999), gold - ((gold >> 2) * 255 >> 8), gold


# --------------------------------------------------------------------------
# WORDS
# --------------------------------------------------------------------------
def percent(p):
    return "under 1%" if 0 < p < 0.01 else "%d%%" % round(100 * p)


def hero_name(g, i):
    """The first hero has the name the player gave him, his cousins the ones the game chose."""
    party = getattr(g, "party", None) or ()
    return getattr(party[i], "name", "") or HERO_NAMES[i] if i < len(party) else HERO_NAMES[i]


def item_name(D, i):
    """HOOK: the names of the things come with the items part of the data (D["items"]["items"], rows with "id"
    and "name"). Until it is there a drop is only called an item."""
    part = (D or {}).get("items") or {}
    for row in part.get("items", ()) if isinstance(part, dict) else part:
        if isinstance(row, dict) and row.get("id") == i and row.get("name"):
            return row["name"]
    return None


def power_range(D, spell):
    """(least, most) HP of one of our attack spells or things, or None when it does no damage."""
    n, kind = SPELLS[spell]
    return spread(D["monsters"]["commands"][n]["power"]) if kind == "damage" else None


def odds(m, spell):
    """Chance that a spell works on one monster: 0-6 is thrown against its resistance of 0-7 ($A75A)."""
    return (7 - m["resist"][SPELLS[spell][1]]) / 7.0


def chanters(b, D, spell, command):
    """True when somebody knows this battle spell and can chant it now: awake, not silenced, with the MP."""
    cost = D["monsters"]["mp"]
    return any(h["alive"] and not h["asleep"] and not h["silenced"] and spell in h["spells"]
               and cost[MYSTERIOUS_HAT in h["worn"]][command - 1] <= h["mp"] for h in b["heroes"])


def ready(b, D):
    """Our attack and trouble spells somebody can chant now, and the things in the bags that do the same."""
    bags = {BATTLE_ITEMS[i] for h in b["heroes"] if h["alive"] and not h["asleep"]
            for i in h["bag"] if i in BATTLE_ITEMS}
    return [s for s, (n, _) in SPELLS.items() if s in bags or chanters(b, D, s, n)]


def spells_line(m, spells, D, short=False):
    """Explodet 27-102, Infernos 10-39 mostly; Sleep half the time; never Defeat. Of the attack spells the two
    strongest are named: they all work equally often. short: one of them, and what is of no use at all."""
    hurt = sorted((s for s in spells if SPELLS[s][1] == "damage"), key=lambda s: -power_range(D, s)[1])
    seen = {power_range(D, s): s for s in reversed(hurt)}           # Infernos and Firebane do the same
    hurt = [s for s in hurt if seen[power_range(D, s)] == s][:1 if short else 2]
    rows = {}
    if hurt:
        word = HOW_OFTEN[m["resist"]["damage"]]
        rows[word] = ["attack spells"] if word == "never" else ["%s %d-%d" % ((s,) + power_range(D, s)) for s in hurt]
    for s in spells:
        word = HOW_OFTEN[m["resist"][SPELLS[s][1]]]
        if SPELLS[s][1] != "damage" and (word == "never" or not short):
            rows.setdefault(word, []).append(s)
    return "; ".join(("never " + ", ".join(rows[w])) if w == "never" else "%s %s" % (", ".join(rows[w]), w)
                     for w in ("always", "mostly", "half the time", "seldom", "never") if w in rows)


def hit_text(h, df):
    """12-44, or 2 x 12-44 with the Falcon Sword."""
    return "%s%d-%d" % (("2 x " if FALCON_SWORD in h["worn"] else "",) + hero_hit(h["atk"], df))


def hits_line(g, df, m):
    """What FIGHT of every hero does to a monster of this kind, and the critical blow of the strongest."""
    row, best = [], None
    for i, h in enumerate(g.battle["heroes"]):
        if not h["alive"]:
            continue
        row.append("%s %s" % (hero_name(g, i), hit_text(h, df)))
        if best is None or h["atk"] > best["atk"]:
            best = h
    if not row:
        return ""
    crit = "" if m["id"] == MALROTH else "; critical up to %d, 1 in %d" % (
        critical(best["atk"])[1], 8 if SWORD_OF_DESTRUCTION in best["worn"] else 64)
    return "You hit: " + ", ".join(row) + crit


def does_line(b, D, q, members, room=4):
    """What this kind does with its turns, the likeliest first, and the most each can take from one hero. With
    little room the harmless and rare ones are left out (the tip of the name has them all)."""
    m, sums = monster(D, q["id"]), {}
    for me in members:
        for a, p in turn_chances(D, b, q, me).items():
            sums[a] = sums.get(a, 0) + p / len(members)
    tops = {a: max([most(D, m, a, h, h["asleep"]) for h in b["heroes"] if h["alive"]] or [0]) for a in sums}
    worst = max(tops, key=lambda a: (tops[a], sums[a]))
    keep = {a for a in sums if a in (DEFEAT, SACRIFICE)} | {worst}
    room -= SACRIFICE in m["actions"]
    for a in sorted(sums, key=lambda a: (-sums[a], a)):
        if len(keep) < room:
            keep.add(a)
    row = []
    for a in sorted(keep, key=lambda a: (-sums[a], a)):
        row.append("%s %s%s" % (ACTIONS[a], percent(sums[a]), " (up to %d)" % tops[a] if tops[a] else
                                " (kills 1 in 8)" if a == DEFEAT else " (kills all)" if a == SACRIFICE else ""))
    if SACRIFICE in m["actions"] and SACRIFICE not in sums and not all(me["stopped"] for me in members):
        row.append("Sacrifice below %d HP" % (m["hp"] >> 2))
    return ", ".join(row)


def stat_line(D, m, df=None):
    s = "ATK %d · DEF %d%s · AGI %d" % (m["atk"], m["def"], "" if df in (None, m["def"]) else ", now %d" % df, m["agi"])
    if m["exp"] or m["gold"]:
        s += " · %d XP · %d G" % (m["exp"], m["gold"])
    if m["evade"] > 3:
        s += " · dodges %d in 64" % m["evade"]
    if m["drop"]:
        s += " · drops %s 1 in %d" % (item_name(D, m["drop"]) or "an item", m["drop_in"])
    return s


# --------------------------------------------------------------------------
# PLANS for the fixed fights and the last five
# --------------------------------------------------------------------------
# Every plan follows from the monster's own figures (its resistances, its choices, half and a quarter of its
# HP) and is written so that only what the party can do now is advised. The advice itself was compared with
# the walkthroughs; numbers as in the source list of the research notes:
#   [2] mikesrpgcenter.com walkthrough, [4] shrines.rpgclassics.com walkthrough, [16] RetroAchievements guide,
#   [17] and [23] woodus.com (Dragon's Den) walkthroughs 1 and 2, [28] [41] [43] [57] [70] honestgamers.com
#   pages of the place, [72] [73] [75] [76] [78] dragon-quest.org pages of Atlas, Bazuzu, Zarlox, Hargon and
#   Malroth, [79] a GameFAQs answer on Malroth.
PLAN_SOURCES = {GREMLIN: (28, 2, 16), EVIL_CLOWN: (41, 2, 57), SABER_LION: (43, 2, 16), OZWARG: (2, 16),
                GOLD_BATBOON: (17, 23, 16), ATLAS: (70, 17, 72), BAZUZU: (70, 17, 73), ZARLOX: (70, 17, 75),
                HARGON: (17, 23, 76), MALROTH: (17, 23, 78, 79)}


def plan(g, D):
    """[short lines] for a fight with one kind of monster that a plan exists for."""
    b = g.battle
    foes = living(b)
    kinds = {q["id"] for q, _ in foes}
    if len(kinds) != 1 or not kinds & set(PLAN_SOURCES):
        return []
    q, me = foes[0]
    m, can, alone = monster(D, q["id"]), set(ready(b, D)), len(foes) == 1
    half, quarter = m["hp"] >> 1, m["hp"] >> 2
    i = m["id"]
    out = []

    def of7(spell):
        n = 7 - m["resist"][SPELLS[spell][1]]
        return "always" if n == 7 else "%d in 7" % n

    def have(*spells):
        return [s for s in spells if s in can and odds(m, s)]

    stopped = all(x["stopped"] for _, x in foes)
    weaker = "Defence" in can and odds(m, "Defence") and me["df"] > m["def"] >> 1
    blind = "Surround" if "Surround" in can else "Light Sword" if "Light Sword" in can else None
    blind = blind if blind and odds(m, blind) and not all(x["surrounded"] for _, x in foes) else None
    raises = chanters(b, D, "Increase", 10)
    best = max((k for k, h in enumerate(b["heroes"]) if h["alive"]),
               key=lambda k: hero_mean(b["heroes"][k], me["df"], m["evade"]), default=None)
    per = hero_mean(b["heroes"][best], me["df"], m["evade"]) if best is not None else 0
    left = sum(x["hp"] for _, x in foes)
    blows = "About %d more turns of %s's blows." % (-(-left // per), hero_name(g, best)) \
        if per >= 2 and left > per else ""

    if i == GREMLIN:
        out.append("Below %d HP a Gremlin heals itself: finish one before you turn to the next." % half
                   if not stopped else "Its Sleep and Heal are stopped: strike one until it falls.")
        tricks = [] if stopped else ["%s (works %s)" % (s, of7(s)) for s in have("Stopspell", "Sleep")]
        if tricks:
            out.append("%s keeps it from chanting." % " or ".join(tricks))
    elif i == EVIL_CLOWN:
        if not stopped:
            out.append("Firebane takes up to %d from everybody: heal whoever has less." % spread(
                D["monsters"]["power"]["FIREBANE"])[1])
        if have("Sleep"):
            out.append("Sleep works %s, and a sleeper loses its turns." % of7("Sleep"))
        if g.map == 4:
            out.append("It always leaves the Staff of Thunder: keep a free place in a bag.")
    elif i == SABER_LION:
        out.append("It only strikes, and it stays with one hero until he falls.")
        row = []
        if blind:
            row.append("%s (%s): 1 blow in 4 misses" % (blind, of7(blind)))
        if weaker:
            row.append("Defence (%s): your blows do more" % of7("Defence"))
        out += [". ".join(row) + "."] if row else []
    elif i == OZWARG:
        if not stopped and have("Stopspell"):
            out.append("Stopspell (%s) ends Firebane, Sleep and Healmore." % of7("Stopspell"))
        if not stopped:
            out.append("Below %d HP an Ozwarg heals itself: finish one before the next." % half)
        else:
            out.append("Its spells are stopped: only blows and weak flames are left.")
    elif i == GOLD_BATBOON:
        if stopped:
            out.append("Sacrifice is stopped: strike them down.")
        else:
            out.append("Below %d HP one can chant Sacrifice, which kills everybody." % quarter)
            out.append("Stopspell (%s) prevents it: chant it first." % of7("Stopspell") if have("Stopspell")
                       else "Take the last %d HP of each in one turn." % quarter)
    elif i == ATLAS:
        out.append("Two blows every turn and nothing else. Attack spells and Sleep never work.")
        row = (["Increase on the party"] if raises else []) + (["Defence (%s)" % of7("Defence")] if weaker else []) \
            + (["%s (%s)" % (blind, of7(blind))] if blind else [])
        if row:
            out.append("Cast " + ", ".join(row) + ". Heal every turn.")
        out.append(blows)
    elif i == BAZUZU:
        out.append("Below %d HP he heals fully, below %d he can chant Sacrifice, which kills everybody." % (
            half, quarter))
        if me["asleep"]:
            out.append("He sleeps: everybody strikes now.")
        elif have("Sleep"):
            out.append("Sleep (%s) stops all of it: chant it whenever he is awake." % of7("Sleep"))
        out.append(blows)
    elif i == ZARLOX:
        row = (["Defence"] if weaker else []) + ([blind] if blind else [])
        if row:
            out.append("%s always work%s on him." % (" and ".join(row), "" if len(row) > 1 else "s"))
        out.append("Below %d HP he heals fully: from there everybody strikes at once." % half)
        out.append("Defeat kills him outright %s." % of7("Defeat") if have("Defeat") else blows)
    elif i == HARGON:
        if me["stopped"]:
            out.append("His spells are stopped: no more Healall, Explodet or Sleep. Strike.")
        else:
            out.append(("Stopspell until it lands (%s): it ends " % of7("Stopspell") if have("Stopspell")
                        else "Only Stopspell ends ") + "Healall, Explodet and Sleep.")
            out.append("Below %d HP most of his turns are Healall." % half)
        out.append("Malroth is next: heal everybody before you walk down.")
    elif i == MALROTH:
        lo, hi = spread(D["monsters"]["power"]["deadly flames"])
        out.append("Half of his turns are flames on all, %d-%d: keep everybody above that." % (lo, hi))
        row = (["Defence (%s)" % of7("Defence")] if weaker else []) + (["Increase"] if raises else []) \
            + (["%s (%s)" % (blind, of7(blind))] if blind else [])
        if row:
            out.append("Cast " + ", ".join(row) + ", then strike.")
        out.append("1 turn in 4 he heals fully, nothing stops it. " + blows)
    focus = q["focus"]
    if alone and i in (SABER_LION, ATLAS) and focus is not None and b["heroes"][focus]["alive"]:
        out.insert(1, "He aims at %s now: PARRY halves the blows." % hero_name(g, focus))
    return [x.strip() for x in out if x]


# --------------------------------------------------------------------------
# THE MODULE
# --------------------------------------------------------------------------
MAX_LINES = 8                 # with up to 4 enemies; one less for each more, whose bar takes the room
DANGER = 0.01                 # a chance to fall below this is not worth a warning
_own = Fight()


def in_danger(g, D):
    """{hero: chance to fall this round} of those who should be warned about."""
    return {i: w["fall"] for i, w in enumerate(worst_turn(g, D)) if w and w["fall"] >= DANGER}


def foes_of(b, D, fight):
    out = []
    for q, m in living(b):
        top = max(fight.top.get(m["slot"], 0), m["hp"])
        if not m["hp"]:
            out.append(("%s   draws near" % m["name"], 1.0, "body"))   # its HP are thrown a moment later
            continue
        state = [w for k, w in (("asleep", "asleep"), ("stopped", "spells stopped"), ("surrounded", "surrounded"))
                 if m[k]]
        out.append(("%s   HP %d of %d%s" % (m["name"], m["hp"], top, "".join(" · " + s for s in state)),
                    m["hp"] / float(top), "body"))
    return out


def view(g, D, fight=None):
    """The battle module of the overlay, or None outside a fight. fight: a Fight the plugin keeps; left out,
    one of this module's own is used."""
    b = g.battle
    fight = fight or _own
    fight.see(b)
    if not b:
        return None
    foes = living(b)
    v = {"title": foes[0][1]["name"] if len(foes) == 1 else "%d enemies" % len(foes),
         "foes": foes_of(b, D, fight)}
    if not D:
        v["lines"] = ["Choose your Dragon Warrior II ROM in the library for names, figures and advice."]
        return v
    worst, danger = worst_turn(g, D), in_danger(g, D)
    run = run_chance(g)
    away = "RUN never works here" if not run else "RUN works for sure now" if run == 1 \
        else "RUN works 2 times in 3"
    lines, short = [], ""
    doom = [(p, m) for q, m in foes if not m["asleep"] and not m["stopped"] and not b["unseen"]
            for p in (turn_chances(D, b, q, m).get(SACRIFICE),) if p]
    if doom:                                              # nothing else matters as much
        p, m = max(doom, key=lambda t: t[0])
        lines.append("%s can chant Sacrifice now (%s), which kills everybody. Finish it." % (m["name"], percent(p)))
        short = "Sacrifice may come: %s" % percent(p)
    if danger:
        lines.append("Can fall this turn: %s. Heal%s" % (
            ", ".join("%s (HP %d, %s)" % (hero_name(g, i), b["heroes"][i]["hp"], percent(p))
                      for i, p in sorted(danger.items(), key=lambda t: -t[1])),
            "." if not run else " or run: it works %s." % ("now" if run == 1 else "2 times in 3")))
        i = max(danger, key=danger.get)
        short = short or "%s can fall: %s" % (hero_name(g, i), percent(danger[i]))
    top = max([w["most"] for w in worst if w] or [0])
    if top:
        lines.append("Worst this turn, all on one: " + ", ".join(
            "%s %d" % (hero_name(g, i), w["most"]) for i, w in enumerate(worst) if w))
        kill = max(w["kill"] for w in worst if w)
        if kill and not doom:
            lines[-1] += ". Defeat may kill at once: %s each" % percent(kill)
    elif b["unseen"]:
        lines.append("They have not seen you: only you act this turn.")
    elif any(w and w["kill"] for w in worst) and not doom:
        lines.append("Defeat may kill at once: %s each" % percent(max(w["kill"] for w in worst if w)))
        short = short or lines[-1][:-5]
    elif not doom:
        lines.append("They can do no harm this turn.")
    lines += plan(g, D)

    kinds = {}
    for q, m in foes:
        kinds.setdefault(q["id"], (q, []))[1].append(m)
    spells = ready(b, D)
    hard = lambda i: -max(most(D, monster(D, i), a, h) for a in monster(D, i)["actions"] for h in b["heroes"])
    more, rest = [], []
    for i in sorted(kinds, key=hard):
        q, members = kinds[i]
        m, df = monster(D, i), members[0]["df"]
        if len(kinds) == 1:
            more = [hits_line(g, df, m), "It does: " + does_line(b, D, q, members)]
            if spells:
                more.append("Works on it: " + spells_line(m, spells, D))
            more.append(stat_line(D, m, df))
        else:
            hit = ", ".join(hit_text(h, df) for h in b["heroes"] if h["alive"])
            more.append("%s: you hit %s%s" % (m["name"], hit, "; " + spells_line(m, spells, D, True) if spells else ""))
            rest.append("%s: %s" % (m["name"], does_line(b, D, q, members, 3)))
    xp, _, gold = reward(b, D)
    if xp or gold:
        rest.append("In all: %d XP for each hero, up to %d G%s" % (xp, gold, "" if danger else " · " + away))
    elif not danger:
        rest.append(away)
    v["lines"] = [x for x in lines + more + rest if x][:MAX_LINES - max(0, len(foes) - 4)]
    if not short:
        h = max((h for h in b["heroes"] if h["alive"]), key=lambda h: h["atk"], default=None)
        short = ("you hit %s · " % hit_text(h, foes[0][1]["df"]) if h else "") + "worst turn %d" % top
    v["short"] = short
    return v


def tips(D, ids):
    """{name: [lines]} for the overlay's "tips": all that is known about each kind of monster, for the line the
    pointer rests on. ids: monster ids (those of the fight, or encounter_ids() of the place)."""
    if not D:
        return {}
    out = {}
    for i in ids:
        m = monster(D, i)
        shares = _shares(D, m, lambda a: a != FOCUS)
        lines = ["HP %s" % m["hp"] if m["hp_min"] == m["hp"] else "HP %d to %d" % (m["hp_min"], m["hp"]), stat_line(D, m)]
        lines.append("Can: " + ", ".join(ACTIONS[a] for a, _ in sorted(shares.items(), key=lambda t: (-t[1], t[0]))))
        for word in ("always", "mostly", "half the time", "seldom", "never"):
            row = [name for key, name in RESISTS if HOW_OFTEN[m["resist"][key]] == word]
            if row:
                lines.append("Works %s: %s" % (word, ", ".join(row)))
        if SACRIFICE in m["actions"]:
            lines.append("Sacrifice comes only below %d HP" % (m["hp"] >> 2) + " and kills everybody")
        if m["focus"]:
            lines.append("All of a group strike the same hero until he falls")
        if i >= ATLAS:
            lines.append("RUN never works")
        out[m["name"]] = lines
    return out


# --------------------------------------------------------------------------
# WHO LIVES WHERE
# --------------------------------------------------------------------------
def formation_at(D, m, x=0, y=0, ship=False):
    """Number of the formation that rules a place, or None where nothing attacks."""
    z = D["monsters"]["zones"]
    if m == 1:
        v = z["world"][(y >> 4) * 16 + (x >> 4)]
        f = 64 + (v >> 6) if ship else v & 63
    else:
        f = z["moonbrooke"] if m == 9 else z["dungeon"].get(str(m))
    return None if f == 63 else f


def _draws(D, f):
    """[(weight, [(id, place, count or None for a thrown one)])]: the troops a formation gives ($80DC)."""
    form, out = D["monsters"]["formations"][f], []
    s, place = form["slots"], (1, 0, 3)

    def put(w, row):
        out.append((w, [r for r in row if r[0] is not None]))
    if form["special"] is not None:
        put(32, [(i, k, n) for k, (i, n) in enumerate(zip(D["monsters"]["specials"][form["special"]], (1, 2, 3, 8)))])
    if s[5] is not None:
        put(32, [(s[5], 2, 1)])
    if s[4] is not None:
        put(32, [(s[4], 2, 6)])
    if s[3] is not None:
        for w, more in ((42, (0,)), (42, (1,)), (42, (2,)), (26, (2, 0)), (26, (0, 1)), (26, (1, 2)), (52, (0, 1, 2))):
            put(w / 8.0, [(s[3], 2, 1)] + [(s[k], place[k], None) for k in more])
    for first, w in ((0, 2), (1, 1), (2, 1)):
        if s[first] is not None:
            for v, more in ((126, ()), (39, (1,)), (39, (2,)), (52, (1, 2))):
                put(w * v / 8.0, [(s[k], place[k], None) for k in [first] + [(first + d) % 3 for d in more]])
    return out


def _present(row, limit, sizes):
    """{id: chance that it is there} of one draw: in the early zones the game takes monsters away, going round
    the groups, until no more than `limit` are left ($8283)."""
    if not limit:
        return {i: 1.0 for i, _, _ in row}
    row = sorted(row, key=lambda r: r[1])
    cases = {(0, tuple(r[2] for r in row)): 1.0}                  # (last throw, counts) -> chance
    for k, r in enumerate(row):
        if r[2] is None:
            after = {}
            for (_, ns), p in cases.items():
                for y, n in enumerate(sizes):
                    key = y, ns[:k] + (n,) + ns[k + 1:]
                    after[key] = after.get(key, 0) + p / len(sizes)
            cases = after
    at, out = {r[1]: k for k, r in enumerate(row)}, {}
    for (y, ns), p in cases.items():
        ns = list(ns)
        while sum(ns) > limit:
            y = 0 if y + 1 >= 4 else y + 1
            k = at.get(y)
            if k is not None and ns[k]:
                ns[k] -= 1
        for i in {r[0] for r, n in zip(row, ns) if n}:
            out[i] = out.get(i, 0) + p
    return out


_zones = {}                   # formation -> its monsters: the same for as long as the tables are


def encounter_chances(D, m, x=0, y=0, ship=False):
    """[(monster id, share of the fights it is in)], the commonest first; [] where nothing attacks."""
    f = formation_at(D, m, x, y, ship)
    return [] if f is None else formation_chances(D, f)


def formation_chances(D, f):
    if _zones.get("of") is not D:
        _zones.clear()
        _zones["of"] = D
    if f not in _zones:
        seen, total = {}, 0.0
        for w, row in _draws(D, f):
            total += w
            for i, p in _present(row, 3 if f < 13 else 4 if f < 18 else None, D["monsters"]["sizes"]).items():
                seen[i] = seen.get(i, 0) + w * p
        _zones[f] = sorted(((i, w / total) for i, w in seen.items()), key=lambda t: (-t[1], t[0]))
    return _zones[f]


def encounter_ids(D, m, x=0, y=0, ship=False):
    return [i for i, _ in encounter_chances(D, m, x, y, ship)]


def encounters(D, m, x=0, y=0, ship=False):
    """Lines for the notes of a place: who attacks there, the commonest first, the rare ones apart."""
    if not D:
        return []
    often, rare = [], []
    for i, p in encounter_chances(D, m, x, y, ship):
        q = monster(D, i)
        (often if p >= 0.05 else rare).append("%s (HP %d, ATK %d)" % (q["name"], q["hp"], q["atk"]))
    out = ["%s: %s" % ("Monsters at sea here" if m == 1 and ship else "Monsters here", ", ".join(often or rare))] \
        if often or rare else []
    if often and rare:
        out.append("Rarely: " + ", ".join(rare))
    return out
