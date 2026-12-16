# -*- coding: utf-8 -*-
"""Dragon Warrior II: the achievements, and the notes that memory itself does not keep.

    ACHIEVEMENTS                 the list, made with A(...) as in games/dragon_warrior.py
    track(g, prev, m, dt)        once for every live state, before achieved(); m is the memo kept in the store
    achieved(ach, g, m)          True / False, or (current, total) for a counted one
    playthrough(m), run_line(m)   the adventure last played: its time, and a line for the stats module

Every condition rests on memory that was watched in the running game (an emulator, 2026-12-16; not yet a real
RetroArch). There are two kinds:
  - HELD: memory shows it at any later time (a crest, a level, a thing in a bag). A saved game that has it proves it,
    so loading such a save gives these, as in the first plugin.
  - all others are seen happening. They come from a change between two states of the same adventure, so neither the
    title screen nor loading another save can give them.

What the second kind rests on:
  - $98 is 0 from the start of a battle until it is decided, then 0xFE won, 0xFF lost, 0xFC ran, 0xFD over without
    spoils; $8E stays 0xFF and then 1 while the messages run, and as long the table of monsters ($0663) stands: a
    place holds 0-7 for a living monster, 8-15 for a beaten one and 0xFF for one that ran away ($04:A6C5, $04:AA6D).
    At the quickest message speed that is 246 frames, so a look every 0.4 s cannot miss it.
  - the last monster may also run away: then $98 is 0xFE as well, but nobody was beaten. That is no win here.
  - when all are dead, every hero has status $04 and 0 HP for 157 frames at the quickest speed; then the party wakes.
  - the five boss bits of $D1 and Malroth's $D0 are not saved, so they are noted in the memo when they are seen.
  - $051A holds the chests opened on this trip, without the map; a new pair is a chest opened on the map of the party.
"An adventure followed from its first step": the companion saw the new quest in the throne room ($48 = 0, level 1, no
experience, never saved, no more than FIRST_STEPS steps, no battle lost). A party that fell there with no experience
stands in the same room, but $98 is still 0xFF then. Experience that grew while nobody looked shows as a jump without a
battle; more than a little of it ends the claim (MISSED)."""
from .state import (ARMOR_ERDRICK, CHARM, CLOAK_WIND, EYE, FLUTE, GOLDEN_KEY, HELMET_ERDRICK, JAILORS_KEY, LIFE,
                    MAX_LEVEL, MOON, SHIELD_ERDRICK, SILVER_KEY, STARS, SUN, SWORD_ERDRICK, THUNDER_SWORD, WATER,
                    WATER_CLOTH, hargon_beaten, have_crest, have_ship, malroth_beaten, reached_rhone, shoals_down)

# things only the achievements ask for
DESTRUCTION, MINK_COAT, GREMLINS_ARMOR, EVIL_SHIELD, GREMLINS_TAIL, GOLDEN_CARD = 0x0C, 0x14, 0x17, 0x1F, 0x2F, 0x32
CURSED = (DESTRUCTION, GREMLINS_ARMOR, EVIL_SHIELD, GREMLINS_TAIL)
RELICS = (SWORD_ERDRICK, ARMOR_ERDRICK, SHIELD_ERDRICK, HELMET_ERDRICK)
METAL_SLIME, METAL_BABBLE, MALROTH = 48, 66, 82
BABOONS = (21, 28, 73, 76)                       # Baboon, Magic Baboon, Silver Batboon, Gold Batboon
BESTIARY = tuple(range(1, 83))                   # 1-77 can all be met by chance, 78-82 are the five bosses (tested)
COMMANDERS = {"atlas": 0x04, "bazuzu": 0x08, "zarlox": 0x10}            # bits of $D1
WORLD, THRONE_ROOM, LEFTWYNE, RHONE_SHRINE = 0x01, 0x02, 0x05, 0x1F
REAL_CASTLE = (0x16, 0x17) + tuple(range(0x44, 0x49))
TOWNS = (0x05, 0x06, 0x07, 0x09, 0x0B, 0x0C, 0x0F, 0x10, 0x11, 0x13, 0x15)
SHRINES = (0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x21, 0x22, 0x23, 0x2A)
ALL_MAPS = tuple(m for m in range(0x6D) if m not in (0x41, 0x42))       # those two are empty headers
OPENING_CHEST = "3:14:2"                         # the Copper Sword of Midenhall: only before the castle is first left
ALL_SPELLS = 30                                  # 16 battle and 14 field places of the two spell lists

# Choices, not game facts. Guides name level 30 for the last castle; a normal run takes 30 to 37 hours (web.md).
LOW_LEVEL = 27
SPEED_LIMIT = 20 * 3600
CHESTS = 40                                      # of the 53 that can be opened at any time
TROOP = 6                                        # most natural troops have 1 to 5 monsters, 8 is the game's limit
FIRST_STEPS = 8                                  # the companion looks every 0.4 s; a step takes 0.27 s


def MISSED(top):
    """How much experience may have come unseen (a moment without an answer from RetroArch) in a followed adventure."""
    return max(50, top // 50)


# --------------------------------------------------------------------------
# QUESTIONS TO THE MEMO
# --------------------------------------------------------------------------
def _kills(m, *ids):
    k = m.get("kills", {})
    return sum(k.get(str(i), 0) for i in ids)


def _types(m, ids):
    return sum(1 for i in ids if _kills(m, i))


def _ev(m, name):
    return bool(m.get("ev", {}).get(name))


def _visited(m, maps):
    return sum(1 for i in maps if i in m.get("maps", ()))


def _clean(m, g):
    run = m.get("runs", {}).get(g.adventure)
    return _followed(run) and run.get("deaths", 1) == 0


def _followed(run):
    return run is not None and run.get("missed", 0) <= MISSED(run.get("top", 0))


def _wears(g, *items):
    return sum(1 for i in items if any(p.present and p.wears(i) for p in g.party))


def _count(g, item):
    return sum(1 for p in g.party if p.present for i, _ in p.bag if i == item)


def _levels(g):
    return [p.level if p.present else 0 for p in g.party]


def _spells(g):
    return sum(len(v) for p in g.party if p.present for v in p.spells.values())


def A(id, group, points, title, text, test, secret=False):
    return dict(id=id, group=group, points=points, title=title, text=text, test=test, secret=secret)


ACHIEVEMENTS = [
    # -- the quest itself ---------------------------------------------------------------
    A("out", "The quest", 5, "The road from Midenhall", "Walk out of Midenhall Castle into the world",
      lambda g, m: g.map == WORLD or g.size > 1 or g.save_point != 0),
    A("cannock", "The quest", 10, "The prince who was always elsewhere", "Catch up with the Prince of Cannock",
      lambda g, m: g.party[1].present),
    A("silver", "The quest", 10, "First of three keys", "Find the Silver Key in the Lake Cave",
      lambda g, m: g.has(SILVER_KEY)),
    A("moonbrooke", "The quest", 15, "What the mirror showed", "Free the Princess of Moonbrooke from her curse",
      lambda g, m: g.party[2].present),
    A("cloak", "The quest", 10, "A cloak for jumping", "Bring the Cloak of Wind out of the Wind Tower",
      lambda g, m: g.has(CLOAK_WIND)),
    A("ship", "The quest", 15, "Captain at last", "Step aboard the ship of Lianport",
      lambda g, m: have_ship(g)),
    A("flute", "The quest", 10, "An echo answers", "Receive the Echoing Flute for the sunken Tresures",
      lambda g, m: g.has(FLUTE)),
    A("golden", "The quest", 10, "Follow the dog", "Find the Golden Key in Zahan",
      lambda g, m: g.has(GOLDEN_KEY)),
    A("sun", "The quest", 10, "Sun Crest", "Find the Sun Crest in the Fire Shrine",
      lambda g, m: have_crest(g, SUN)),
    A("stars", "The quest", 15, "Stars Crest", "Win the Stars Crest from the Gremlins of the Lighthouse",
      lambda g, m: have_crest(g, STARS)),
    A("moon", "The quest", 15, "Moon Crest", "Earn the Moon Crest from the King of Osterfair",
      lambda g, m: have_crest(g, MOON)),
    A("water", "The quest", 15, "Water Crest", "Take the Water Crest from the waterway under Hamlin",
      lambda g, m: have_crest(g, WATER)),
    A("life", "The quest", 20, "Life Crest", "Find the Life Crest in the Cave to Rhone",
      lambda g, m: have_crest(g, LIFE)),
    A("cloth", "The quest", 20, "Woven from dew", "Receive the Water Flying Cloth from Don Mahone",
      lambda g, m: g.has(WATER_CLOTH)),
    A("shoals", "The quest", 15, "High tide", "Open the way to the Sea Cave with the Moon Fragment",
      lambda g, m: shoals_down(g)),
    A("eye", "The quest", 20, "The eye that opens the mountain", "Take the Eye of Malroth from the bottom of the Sea Cave",
      lambda g, m: g.has(EYE)),
    A("charm", "The quest", 20, "Five crests, one charm", "Receive the Charm of Rubiss",
      lambda g, m: g.has(CHARM)),
    A("rhone", "The quest", 25, "The plateau of Rhone", "Reach the Rhone Shrine behind the long cave",
      lambda g, m: reached_rhone(g) or g.map == RHONE_SHRINE),
    A("illusion", "The quest", 15, "Home was never here", "Break the illusion in Hargon's Castle",
      lambda g, m: g.map in REAL_CASTLE),
    A("three", "The quest", 25, "Up the tower of Hargon", "Defeat Atlas, Bazuzu and Zarlox",
      lambda g, m: (sum(_ev(m, n) for n in COMMANDERS), 3)),
    A("hargon", "The quest", 40, "The high priest falls", "Defeat Hargon",
      lambda g, m: _ev(m, "hargon")),
    A("malroth", "The quest", 50, "The god of destruction", "Defeat Malroth",
      lambda g, m: malroth_beaten(g)),
    # -- the heroes ----------------------------------------------------------------------
    A("lv10", "The heroes", 10, "No longer a boy", "Reach level 10 with the Prince of Midenhall",
      lambda g, m: (g.party[0].level, 10)),
    A("lv20", "The heroes", 20, "Three grown heroes", "Bring all three heroes to level 20",
      lambda g, m: (sum(1 for v in _levels(g) if v >= 20), 3)),
    A("lvmax", "The heroes", 50, "Nothing left to learn",
      "Reach the last level with one hero: 50 for Midenhall, 45 for Cannock, 35 for Moonbrooke",
      lambda g, m: any(v >= top for v, top in zip(_levels(g), MAX_LEVEL))),
    A("spells", "The heroes", 25, "Two full spellbooks", "Learn every spell of both spellcasters",
      lambda g, m: (_spells(g), ALL_SPELLS)),
    A("relics", "The heroes", 30, "The line of Erdrick", "Wear Erdrick's Sword, Armor, Shield and Helmet together",
      lambda g, m: (sum(g.party[0].wears(i) for i in RELICS), 4)),
    A("mink", "The heroes", 30, "Dressed to impress", "Own a Mink Coat, the dearest thing in any shop: 65,000 gold",
      lambda g, m: g.has(MINK_COAT)),
    # -- battle --------------------------------------------------------------------------
    A("win1", "Battle", 5, "First blood", "Win a battle",
      lambda g, m: m.get("wins", 0) >= 1),
    A("win100", "Battle", 10, "Road-tested", "Win 100 battles",
      lambda g, m: (m.get("wins", 0), 100)),
    A("win500", "Battle", 25, "Veterans of three kingdoms", "Win 500 battles",
      lambda g, m: (m.get("wins", 0), 500)),
    A("metal1", "Battle", 15, "Quicksilver", "Defeat a Metal Slime before it runs",
      lambda g, m: _kills(m, METAL_SLIME) >= 1),
    A("babble1", "Battle", 30, "A thousand in one blow", "Defeat a Metal Babble, worth 1,050 experience",
      lambda g, m: _kills(m, METAL_BABBLE) >= 1),
    A("baboons", "Battle", 15, "The whole family", "Defeat a Baboon, a Magic Baboon, a Silver Batboon and a Gold Batboon",
      lambda g, m: (_types(m, BABOONS), len(BABOONS))),
    A("troop", "Battle", 15, "Outnumbered", "Defeat %d monsters in a single battle" % TROOP,
      lambda g, m: _ev(m, "troop")),
    A("laststand", "Battle", 15, "The last one standing", "Win a battle with two of three heroes fallen",
      lambda g, m: _ev(m, "laststand")),
    A("bestiary", "Battle", 50, "Monster manual", "Defeat every kind of monster: all %d, the five bosses included" % len(BESTIARY),
      lambda g, m: (_types(m, BESTIARY), len(BESTIARY))),
    # -- the land ------------------------------------------------------------------------
    A("towns", "The land", 10, "Grand tour", "Visit every town and castle beyond Midenhall: all %d" % len(TOWNS),
      lambda g, m: (_visited(m, TOWNS), len(TOWNS))),
    A("shrines", "The land", 20, "Pilgrim", "Enter all twelve shrines of the world",
      lambda g, m: (_visited(m, SHRINES), len(SHRINES))),
    A("maps", "The land", 40, "Cartographer", "Set foot on all %d maps, every floor of every cave and tower" % len(ALL_MAPS),
      lambda g, m: (_visited(m, ALL_MAPS), len(ALL_MAPS))),
    A("chests", "The land", 25, "What's in the box", "Open %d different treasure chests" % CHESTS,
      lambda g, m: (len(m.get("chests", ())), CHESTS)),
    A("charlock", "The land", 15, "An old enemy's cellar", "Find the Sword of Erdrick in the depths of Charlock",
      lambda g, m: g.has(SWORD_ERDRICK)),
    A("thunder", "The land", 25, "Worth the fall", "Own the Thunder Sword",
      lambda g, m: g.has(THUNDER_SWORD)),
    A("clown", "The land", 10, "Behind bars", "Defeat the Evil Clown in the prison of Midenhall",
      lambda g, m: _ev(m, "clown")),
    A("lottery", "The land", 15, "Three of a kind", "Win the Golden Card in the lottery",
      lambda g, m: g.has(GOLDEN_CARD)),
    # -- challenges ----------------------------------------------------------------------
    A("clean3", "Challenge", 20, "All together now",
      "Bring the three heroes together without the party falling, in an adventure followed from its first step",
      lambda g, m: g.size == 3 and _clean(m, g)),
    A("climb", "Challenge", 25, "Nobody left in the cave",
      "Walk into the Rhone Shrine for the first time with all three heroes alive",
      lambda g, m: _ev(m, "climb")),
    A("standing", "Challenge", 25, "All three of them", "Defeat Malroth with all three heroes standing",
      lambda g, m: _ev(m, "mal_standing")),
    A("low", "Challenge", 40, "Ahead of schedule",
      "Defeat Malroth with the Prince of Midenhall at level %d or lower" % LOW_LEVEL,
      lambda g, m: 0 < m.get("ev", {}).get("mal_level", 0) <= LOW_LEVEL),
    A("merit", "Challenge", 40, "On his own merit", "Defeat Malroth while the Prince of Midenhall wears nothing of Erdrick's",
      lambda g, m: _ev(m, "mal_norelic")),
    A("fast", "Challenge", 30, "Before the weekend is over",
      "Defeat Malroth within %d hours of play, in an adventure followed from its first step" % (SPEED_LIMIT // 3600),
      lambda g, m: 0 < m.get("ev", {}).get("mal_time", 0) <= SPEED_LIMIT),
    A("clean", "Challenge", 50, "Unbroken",
      "Defeat Malroth without the party falling once, in an adventure followed from its first step",
      lambda g, m: _ev(m, "mal_clean")),
    # -- hidden until found ----------------------------------------------------------------
    A("dead", "Hidden", 5, "Utterly destroyed", "Lose the whole party. Half of the gold stays behind",
      lambda g, m: m.get("deaths", 0) >= 1, secret=True),
    A("cursed", "Hidden", 5, "It will not come off", "Put on a cursed thing",
      lambda g, m: _wears(g, *CURSED) > 0, secret=True),
    A("jailor", "Hidden", 10, "The line left blank", "Buy the Jailor's Key, which no shop has on its list",
      lambda g, m: g.has(JAILORS_KEY), secret=True),
    A("shortcut", "Hidden", 10, "No need to ask Father",
      "Find the Prince of Cannock in Leftwyne without going back to the King of Midenhall",
      lambda g, m: _ev(m, "shortcut"), secret=True),
    A("twocloths", "Hidden", 25, "Cut from the same cloth", "Carry two Water Flying Cloths at once",
      lambda g, m: _count(g, WATER_CLOTH) >= 2, secret=True),
    A("lone", "Hidden", 40, "The last of the line", "Defeat Malroth with a single hero left standing",
      lambda g, m: _ev(m, "mal_lone"), secret=True),
]

# Proved by memory at any later time, so also by a loaded save that has it. All the others must be seen happening.
HELD = frozenset("out cannock silver moonbrooke cloak ship flute golden sun stars moon water life cloth shoals eye charm "
                 "rhone lv10 lv20 lvmax spells relics mink charlock thunder lottery cursed jailor twocloths".split())


# --------------------------------------------------------------------------
# WHAT MEMORY FORGETS
# --------------------------------------------------------------------------
def _fallen(g):
    """Nobody of the party is alive."""
    return not any(p.present and p.alive for p in g.party)


def _troop(g):
    """{place: [monster id, 1 alive or 0 beaten]} of the battle on the screen; one that ran away is not in it."""
    out = {}
    for k in range(4):
        a = 0x0663 + 11 * k
        mid = g.read(a)
        if 1 <= mid <= 82:
            for place in range(1, 9):
                v = g.read(a + place)
                if v < 16:
                    out["%d%d" % (k, place)] = [mid, int(v < 8)]
    return out


def _watch_battle(g, same, m):
    """Counts the beaten while the battle runs: a place in the table can be taken again by a monster called for help.
    Returns the count when the battle is won, else None."""
    f = m.get("fight")
    of = [g.adventure, g.map, g.x, g.y]          # the party cannot move in a battle
    if g.battle:
        if not f or not same or f["of"] != of:
            f = m["fight"] = {"of": of, "was": {}, "beaten": {}}
            m.pop("stood", None)
        _note(f, _troop(g))
        return None
    if not f or g.read(0x8E) == 0xFF and g.last_battle == 0:
        return None                              # none, or the table was caught while the game wrote to it
    del m["fight"]
    if not same or f["of"] != of or g.last_battle != 0xFE:
        return None
    if g.read(0x8E):                             # 0 after the messages: the table has been overwritten by then
        _note(f, _troop(g))
    return f["beaten"] or None                   # won, but every one of them ran away


def _note(f, now):
    for place, (mid, alive) in now.items():
        was = f["was"].get(place)
        if not alive and (was is None or was[1] or was[0] != mid):
            f["beaten"][str(mid)] = f["beaten"].get(str(mid), 0) + 1
    f["was"] = now


def _follow(g, prev, same, m, dt):
    """The record of this adventure, or None when its beginning was not seen."""
    runs = m.setdefault("runs", {})
    run = runs.get(g.adventure)
    if g.first_moment and g.steps <= FIRST_STEPS and g.last_battle == 0:
        if run is None or not run.get("new"):    # a new quest, also one in the place of an old one of the same name
            run = runs[g.adventure] = {"deaths": 0, "time": 0.0, "top": 0, "missed": 0, "new": 1}
    elif run is not None:
        run.pop("new", None)
    if run is None:
        return None
    run["time"] += dt
    exp = g.party[0].exp
    if same and prev.battle and g.last_battle == 0xFE:
        run["due"] = 1                           # a battle was won: its experience comes some frames later
    if exp > run["top"]:
        if not run.pop("due", 0):
            run["missed"] += exp - run["top"]
        run["top"] = exp
    if g.battle:
        run.pop("due", None)
    return run


def track(g, prev, m, dt):
    """prev is the live state before g, however long ago that was; the title screen gives no state at all."""
    same = prev is not None and prev.adventure == g.adventure
    run = _follow(g, prev, same, m, dt)
    m["last_run"] = g.adventure
    maps = m.setdefault("maps", [])
    if g.map not in maps:
        maps.append(g.map)
    ev = m.setdefault("ev", {})
    # The boss bits and the end of Hargon stand in memory until a reset and are never loaded from a save
    for name, bit in COMMANDERS.items():
        if g.bosses & bit:
            ev[name] = 1
    if g.bosses & 0x01:
        ev["clown"] = 1
    if hargon_beaten(g):
        ev["hargon"] = 1

    beaten = _watch_battle(g, same, m)
    if not same:
        return
    if beaten:
        kills = m.setdefault("kills", {})
        for i, n in beaten.items():
            kills[i] = kills.get(i, 0) + n
        m["wins"] = m.get("wins", 0) + 1
        standing = sum(p.present and p.alive for p in g.party)
        if sum(beaten.values()) >= TROOP:
            ev["troop"] = 1
        if g.size == 3 and standing == 1:
            ev["laststand"] = 1
        if str(MALROTH) in beaten:               # 500 frames before $D0 says so and the others are revived
            m["stood"] = [standing, g.size]
    lost = g.last_battle == 0xFF and prev.last_battle != 0xFF
    if not _fallen(prev) and (_fallen(g) or lost):
        m["deaths"] = m.get("deaths", 0) + 1
        if run is not None:
            run["deaths"] += 1
    if malroth_beaten(g) and not malroth_beaten(prev):
        _end(g, m, ev, run)

    if prev.map == g.map:
        if g.map == LEFTWYNE and prev.quest == 2 and g.party[1].present and not prev.party[1].present:
            ev["shortcut"] = 1                   # 3 = the King of Midenhall was asked as well
        _chests(g, prev, m)
    elif (prev.map == WORLD and g.map == RHONE_SHRINE and not reached_rhone(g) and g.size == 3
          and all(p.alive for p in g.party)):
        ev["climb"] = 1


def _chests(g, prev, m):
    new = g.opened - prev.opened
    if not new or g.illusion:
        return
    real = None
    if g.data:
        half = int(g.map >= 0x2B)                # in caves and towers a place is written in cells of 2 by 2 tiles
        real = {(c["x"] >> half, c["y"] >> half) for c in g.data["events"]["chests"] if c["map"] == g.map}
    chests = m.setdefault("chests", [])
    for x, y in sorted(new):
        key = "%d:%d:%d" % (g.map, x, y)
        if key not in chests and key != OPENING_CHEST and (real is None or (x, y) in real):
            chests.append(key)


def _end(g, m, ev, run):
    """Malroth has just fallen. The level and the things worn are still those of the battle."""
    hero = g.party[0]
    ev["mal_level"] = min(hero.level, ev.get("mal_level") or hero.level)
    if not any(hero.wears(i) for i in RELICS):
        ev["mal_norelic"] = 1
    standing, size = m.pop("stood", None) or (0, 0)
    if standing == 3:
        ev["mal_standing"] = 1
    if standing == 1 and size == 3:
        ev["mal_lone"] = 1
    if _followed(run):
        ev["mal_time"] = min(run["time"], ev.get("mal_time") or run["time"])
        if run["deaths"] == 0:
            ev["mal_clean"] = 1


# --------------------------------------------------------------------------
# FOR THE PLUGIN
# --------------------------------------------------------------------------
def achieved(ach, g, m):
    return ach["test"](g, m)


def playthrough(m):
    """Seconds played in the adventure last seen, or None when its beginning was not seen."""
    run = (m.get("runs") or {}).get(m.get("last_run"))
    return run.get("time") if run else None


def run_line(m):
    """One line for the stats module: is this adventure being followed, and how is it going."""
    run = (m.get("runs") or {}).get(m.get("last_run"))
    if run is None:
        return "Adventure not followed from its start: the no-defeat and timed challenges are off"
    if not _followed(run):
        return "Part of this adventure was played unseen: the no-defeat and timed challenges are off"
    t, d = int(run["time"]), run["deaths"]
    return "Adventure followed from its start · %s · %d h %02d min" % (
        "never defeated" if d == 0 else "1 defeat" if d == 1 else "%d defeats" % d, t // 3600, t % 3600 // 60)
