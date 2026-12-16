# -*- coding: utf-8 -*-
"""The running game of Dragon Warrior II: from the memory polled through RetroArch to a Game.

    g = parse(blocks, D, last)  blocks in the order of MEMORY (None for an optional one that did not come in), D from
                                data.load_data() or None. None when this is not play: see phase()
    have_ship(g), MILESTONES    the story, judged by the game's own flags and the bags
    battery_part(data)          what only the player's own saving changes in a .srm file

Only addresses, decoding rules and names are in here. Everything was measured on the running game in an emulator
(2026-12-16), not yet on a real RetroArch."""
from .data import LETTERS

# (address, length, required), read on every tick. The first block holds the place, the battle and story flags and the
# ship, the second the crests, the names and the letters of the monsters, the fourth the bags, the three heroes and the
# battle. Without the third no chest is marked as opened, without the last two the log number is not known.
MEMORY = (
    (0x0016, 0xBE, True),        # $0016-$00D3
    (0x0112, 0x80, True),        # $0112-$0191
    (0x051A, 0xC0, False),       # $051A-$05D9: chests and doors opened on this trip, people ($0554 + 8n), the ship
    (0x05F8, 0xF5, True),        # $05F8-$06EC
    (0x7070, 0x01, False),       # not 0 once this quest has been saved in the game
    (0x75DA, 0x02, False),       # which logs are filled (bits 0-2), which one is being played (0-2)
)

HERO, HERO_SIZE, BAG = 0x062D, 18, 0x0600
NAME4, NAME8 = (0x0113, 0x0118, 0x011D), (0x0186, 0x018A, 0x018E)      # letters 1-4 and 5-8 of the three names
ALIVE, ASLEEP, POISONED, JOINED, SURROUNDED, SILENCED = 0x80, 0x40, 0x20, 0x04, 0x02, 0x01
WORN = 0x40
HEROES = ("midenhall", "cannock", "moonbrooke")
MAX_LEVEL = (50, 45, 35)
SUN, STARS, MOON, WATER, LIFE = 0x01, 0x02, 0x04, 0x08, 0x10
CRESTS = (("Sun", SUN), ("Stars", STARS), ("Moon", MOON), ("Water", WATER), ("Life", LIFE))
SAVE_PLACES = ("Midenhall", "Cannock", "Tantegel", "Osterfair", "Beran", "Rhone Shrine", "Hamlin")
OUTCOME = {0xFC: "ran", 0xFD: "ended", 0xFE: "won", 0xFF: "lost"}      # $98, of the last fight
# what the party stands on ($3B, high half) and the HP it costs each hero on it a step; lava only hurts in the Sea Cave
GROUND = {0x40: ("sea", 0), 0x70: ("swamp", 2), 0x80: ("barrier", 15), 0x90: ("strong barrier", 30),
          0xA0: ("lava", 1)}
SEA_CAVE = range(0x2E, 0x34)
LIANPORT, QUAY = 0x0B, (19, 5)   # the tile of Lianport where a ship lies at every visit (bank 2 $A7DC)
PEOPLE = 0x0554                  # 17 people of 8 bytes: x, y, ..., + 5 the picture ($FF = not there now)
SHIP_AT = PEOPLE + 8 * 16        # the last of them is the ship, on the world map and in Lianport

# the spell lists of the menus, in their order and spelled as the game does; "" = an empty place
SPELLS = {
    "cannock": {
        "battle": ("Firebal", "Heal", "Stopspell", "Healmore", "Firebane", "Increase", "Defeat", "Sacrifice"),
        "field": ("Heal", "Antidote", "Return", "Outside", "Healmore", "Stepguard", "Revive", "")},
    "moonbrooke": {
        "battle": ("Sleep", "Healmore", "Infernos", "Defence", "Surround", "Healall", "Explodet", "Chance"),
        "field": ("Healmore", "Repel", "Antidote", "Healall", "Outside", "Stepguard", "Open", "")}}
SPELL_AT = {"battle": (None, 0x0618, 0x0619), "field": (None, 0x061A, 0x061B)}
# the bit of a spell by its place in the list: the battle menu fills two columns
SPELL_BIT = {"battle": (7, 3, 6, 2, 5, 1, 4, 0), "field": (7, 6, 5, 4, 3, 2, 1, 0)}

# the things the story turns on (ids in the bags, low 6 bits)
SWORD_ERDRICK, THUNDER_SWORD, WATER_CLOTH = 0x0F, 0x10, 0x13
ARMOR_ERDRICK, SHIELD_ERDRICK, HELMET_ERDRICK = 0x1B, 0x20, 0x23
TOKEN, TRESURES, MOON_FRAGMENT, CHARM, EYE, WORLD_LEAF = 0x24, 0x25, 0x26, 0x27, 0x28, 0x29
FLUTE, MIRROR, YARN, LOOM, CLOAK_WIND = 0x2A, 0x2B, 0x2C, 0x2D, 0x2E
GOLDEN_KEY, SILVER_KEY, JAILORS_KEY, WATERGATE_KEY = 0x37, 0x38, 0x39, 0x3A


# --------------------------------------------------------------------------
# NAMES
# --------------------------------------------------------------------------
NAME_CODES = frozenset(c for c in LETTERS if c >= 0x0A)      # what the naming screen can give


def name_codes(ram, h):
    return ram[NAME4[h]:NAME4[h] + 4] + ram[NAME8[h]:NAME8[h] + 4]


def companions_of(codes):
    """(place in the list of princes, in the list of princesses): the game picks the companions' names by the first
    hero's, with an 8-bit sum in which the carry of each addition goes into the next one ($06:ACEB)."""
    a = carry = 0
    for i in (3, 2, 1, 0):
        for v in (codes[i], codes[4 + i]):
            a += v + carry
            carry, a = a >> 8, a & 0xFF
    return a & 7, a >> 3 & 7


# --------------------------------------------------------------------------
# PLAY OR NOT
# --------------------------------------------------------------------------
def assemble(blocks):
    """The polled blocks -> (the 2 KB of RAM, the 8 KB of cartridge RAM or None). What was not read is zero."""
    ram, sram, some = bytearray(0x800), bytearray(0x2000), False
    for (a, n, _), b in zip(MEMORY, blocks):
        if not b:
            continue
        b = bytes(b[:n])
        if a < 0x800:
            ram[a:a + len(b)] = b
        else:
            sram[a - 0x6000:a - 0x6000 + len(b)] = b
            some = True
    return bytes(ram), bytes(sram) if some else None


def phase(ram, data=None):
    """("play", ""), or what is going on instead and how it shows: "title" (the menus before the game), "prologue" (the
    opening story), "loading" (a moment between two maps) and "off" (nothing of this game in memory yet; the title
    picture reads so too). $1F is the kind of map, $FF in the menus of the title; $31 the map, $48 the saving place."""
    if not any(ram[0x16:0xD4]) and not any(ram[HERO:HERO + 3 * HERO_SIZE]):
        return "off", "empty memory"
    kind, m = ram[0x1F], ram[0x31]
    if kind == 0xFF:
        return "title", "title screen or its menus"
    if kind > 3:
        return "off", "no such kind of map"
    if ram[0x48] > 11:
        return "off", "no such saving place"
    if not ram[HERO] & JOINED:
        return "off", "no party yet"
    first = name_codes(ram, 0)
    if any(c not in NAME_CODES for c in first):
        return "off", "the first name is not a name"
    for h in (1, 2):                                       # both have their names from the start of a quest
        c = name_codes(ram, h)
        if any(not (0x0A <= v < 0x3E or v in (0x5F, 0x60)) for v in c) or not 0x24 <= c[0] < 0x3E:
            return "off", "a companion has no name"
        if data and list(c) != data["state"]["companions"][h - 1][companions_of(first)[h - 1]]:
            return "off", "a companion has another name than the game gives"
    for h in range(3):
        b = ram[HERO + HERO_SIZE * h:HERO + HERO_SIZE * (h + 1)]
        if h and not b[0] & JOINED:
            continue
        if not 1 <= b[17] <= MAX_LEVEL[h]:
            return "off", "no such level"
        top, hp = b[3] | b[4] << 8, b[14] | b[15] << 8
        if not 0 < top < 1000 or hp > top or b[16] > b[5]:
            return "off", "impossible HP or MP"
    if ram[0x48] > 6:
        return "prologue", "the opening story"
    if m > 0x6C or kind != (0 if m == 1 else 1 if m < 0x2B else 2 if m < 0x44 else 3):
        return "loading", "between two maps"
    return "play", ""


# --------------------------------------------------------------------------
# THE STATE
# --------------------------------------------------------------------------
class Hero:
    """One of the three, also before he has joined (present says if he has)."""

    def __init__(self, ram, h):
        b = ram[HERO + HERO_SIZE * h:HERO + HERO_SIZE * (h + 1)]
        st = b[0]
        self.key = HEROES[h]
        self.name = "".join(LETTERS.get(c, "?") for c in name_codes(ram, h)).rstrip()
        self.status = st
        self.present, self.alive = bool(st & JOINED), bool(st & ALIVE)
        self.poisoned, self.asleep = bool(st & POISONED), bool(st & ASLEEP)
        self.silenced, self.surrounded = bool(st & SILENCED), bool(st & SURROUNDED)
        self.dead = self.present and not self.alive
        self.target, self.command = b[1], b[2]             # what he was told to do in this round
        self.maxhp, self.maxmp = b[3] | b[4] << 8, b[5]
        self.exp = b[6] | b[7] << 8 | b[8] << 16
        self.str, self.agi, self.atk, self.df = b[9], b[10], b[11], b[12]
        self.df_battle = b[13]                             # copied at the start of a battle, raised by Increase
        self.hp, self.mp, self.level = b[14] | b[15] << 8, b[16], b[17]
        self.ground = GROUND.get(ram[0x0159 + h] & 0xF0, ("", 0))[0]        # each is hurt by what is under himself
        self.bag = [(v & 0x3F, bool(v & WORN)) for v in ram[BAG + 8 * h:BAG + 8 * h + 8] if v]
        self.spells = {"battle": [], "field": []}
        for where in self.spells if h else ():
            bits = ram[SPELL_AT[where][h]]
            self.spells[where] = [name for name, bit in zip(SPELLS[self.key][where], SPELL_BIT[where])
                                  if name and bits >> bit & 1]

    def has(self, item):
        return any(i == item for i, _ in self.bag)

    def wears(self, item):
        return (item, True) in self.bag


class Game:
    def __init__(self, blocks, data=None):
        blocks = list(blocks) + [None] * (len(MEMORY) - len(blocks))
        ram, sram = assemble(blocks)
        self.ram, self.data = ram, data
        self.phase, self.why = phase(ram, data)
        self.valid = self.phase == "play"
        self.map, self.x, self.y = ram[0x31], ram[0x16], ram[0x17]
        self.kind = ram[0x1F]                              # 0 world, 1 town, castle or shrine, 2 cave, 3 tower
        self.zone = ram[0x1D]                              # the walled-off part of the map the party is in
        g = ram[0x3B] & 0xF0
        self.ground, self.ground_hp = GROUND.get(g, ("", 0))
        self.calm = ram[0xD0] & 0x80 != 0                  # Malroth is beaten: no ground hurts any more ($0F:C882)
        if self.calm or g == 0xA0 and self.map not in SEA_CAVE:
            self.ground_hp = 0
        self.menu = ram[0x35] != 0
        self.party = [Hero(ram, h) for h in range(3)]
        self.size = sum(p.present for p in self.party)
        self.gold = ram[0x0624] | ram[0x0625] << 8
        t = ram[0x46]                                      # falls by 2 a step; odd when it was Fairy Water
        self.repel, self.repel_by = (t + 1) // 2, "" if not t else "Fairy Water" if t & 1 else "Repel"
        self.stepguard = ram[0x47] != 0
        self.steps = ram[0x05FB]                           # 0-255; poison bites when it is a multiple of 4
        self.message_delay = ram[0x062C]
        # the story, as it stands in memory (the functions below read it)
        self.quest, self.mahone, self.watergate, self.ship = ram[0xCA], ram[0xCD], ram[0xCE], ram[0xCF]
        self.malroth, self.bosses, self.event = ram[0xD0], ram[0xD1], ram[0x44]
        self.crests = ram[0x0112] & 0x1F
        self.shoals, self.rhone, self.illusion = ram[0x05F8], ram[0x05F9], ram[0x05FC] != 0
        self.save_point = ram[0x48]                        # where the party wakes up: SAVE_PLACES
        self.last_battle = ram[0x98]                       # 0 from the start of a fight until it is decided
        self.outcome = OUTCOME.get(self.last_battle)
        self.ship_owned, self.aboard = bool(self.ship & 2), bool(self.ship & 4)
        # Where the ship is: under the party while it is aboard; in Lianport where the game draws it, which is the quay at
        # every visit, wherever the ship was left; else at $D2/$D3 of the world map. Those are the town's own coordinates
        # when the party went ashore inside Lianport, and the ship really stands there once it leaves by the gate.
        self.ship_map = self.ship_pos = None
        if self.aboard:
            self.ship_map, self.ship_pos = self.map, (self.x, self.y)
        elif self.ship & 3 and (self.map == LIANPORT or not self.ship_owned):
            drawn = self.map == LIANPORT and blocks[2] and ram[SHIP_AT + 5] != 0xFF
            self.ship_map, self.ship_pos = LIANPORT, (ram[SHIP_AT], ram[SHIP_AT + 1]) if drawn else QUAY
        elif self.ship_owned:
            self.ship_map, self.ship_pos = 1, (ram[0xD2], ram[0xD3])
        # Opened on this trip: up to eight each, without the map (chest_key() says how a place is written). Forgotten
        # on the world map, where the chests are full again. In a fresh memory the places are (0, 0).
        self.opened, self.unlocked = self._places(0x051A), self._places(0x052A)
        # where the people of this map stand, or None; some 20 frames after a map is drawn nobody is there yet
        self.people = None if not blocks[2] or self.map == 1 else frozenset(
            (ram[a], ram[a + 1]) for a in range(PEOPLE, SHIP_AT + 8, 8) if ram[a + 5] != 0xFF)
        self.person5_x = ram[0x057C] if blocks[2] else None                # the dog of Zahan: see treasure_state()
        self.log = self.saved_once = None                                  # None: not known
        if blocks[5] and sram[0x15DB] < 3 and sram[0x15DA] >> sram[0x15DB] & 1:
            self.log = sram[0x15DB] + 1
            self.saved_once = sram[0x1070] != 0 if blocks[4] else None
        self.battle = self._battle() if self.valid else None

    def _places(self, a):
        p = [(self.ram[a + 2 * i], self.ram[a + 2 * i + 1]) for i in range(8)]
        return {q for q in p if q != (0, 0)}

    def _battle(self):
        from . import battle
        return battle.parse(self.read, self.data) or None

    def read(self, a):
        """A byte of memory; only what MEMORY covers is real."""
        return self.ram[a]

    @property
    def adventure(self):
        """The same as long as the same quest is played: the first hero's name and the number of the log. Without
        cartridge RAM the name alone."""
        return self.party[0].name + ("/%d" % self.log if self.log else "")

    @property
    def new_game(self):
        """A quest that was only just begun: nobody has joined, nothing was fought or saved."""
        p = self.party[0]
        return (self.save_point == 0 and self.size == 1 and p.level == 1 and p.exp == 0 and self.quest == 0
                and not self.crests and self.saved_once is not True)

    @property
    def first_moment(self):
        """new_game, and still in the throne room where every quest begins."""
        return self.new_game and self.map == 0x02

    def has(self, item):
        """Somebody in the party carries it, worn or not: the game's own test ($06:A360)."""
        return any(p.present and p.has(item) for p in self.party)


def parse(blocks, data=None, last=None):
    """A Game, or None when this is not play. last = the Game before this one, if the caller keeps it (and forgets it
    when None came back). It is given again for the third of a second in which a new map is loaded, so that the overlay
    does not blink; and when the log number did not come in this time, it is taken from there, so that the adventure
    does not seem to change."""
    for (_, n, required), b in zip(MEMORY, blocks):
        if required and (not b or len(b) < n):
            return None
    g = Game(blocks, data)
    if g.phase == "loading":
        return last
    if not g.valid:
        return None
    if last is not None and last.party[0].name == g.party[0].name and (g.log or last.log) == last.log:
        g.log = last.log
        g.saved_once = last.saved_once if g.saved_once is None else g.saved_once
    return g


# --------------------------------------------------------------------------
# THE STORY
# --------------------------------------------------------------------------
# True from the moment the step is done, also later, when the thing has been used up. $D0, $D1, $44 and $05F9 are not
# saved: after a reset the bosses are there again and even Malroth's end is forgotten (third field of MILESTONES). A
# thing carried in a bag can be sold or thrown away. So a tracker should remember each id once it was true.
def has(g, item): return g.has(item)
def asked_cannock(g): return g.quest >= 1 or cannock_joined(g)
def asked_spring(g): return g.quest >= 2 or cannock_joined(g)
def asked_midenhall(g): return g.quest >= 3 or cannock_joined(g)         # not needed: the prince waits from 2 on
def cannock_joined(g): return g.party[1].present
def moonbrooke_joined(g): return g.party[2].present
def have_silver_key(g): return g.has(SILVER_KEY)
def have_mirror(g): return g.has(MIRROR) or moonbrooke_joined(g)
def have_cloak(g): return g.has(CLOAK_WIND)
def gremlins_beaten(g): return bool(g.ship & 0x03)
def have_ship(g): return bool(g.ship & 0x02)
def on_ship(g): return bool(g.ship & 0x04)
def have_tresures(g): return g.has(TRESURES) or have_flute(g)
def have_flute(g): return g.has(FLUTE)
def have_golden_key(g): return g.has(GOLDEN_KEY)
def have_jailors_key(g): return g.has(JAILORS_KEY)
def have_watergate_key(g): return g.has(WATERGATE_KEY) or watergate_open(g)
def watergate_open(g): return g.watergate != 0
def have_moon_fragment(g): return g.has(MOON_FRAGMENT) or shoals_down(g)
def shoals_down(g): return g.shoals != 0
def have_loom(g): return g.has(LOOM) or cloth_ordered(g)
def have_yarn(g): return g.has(YARN) or cloth_ordered(g)
def cloth_ordered(g): return g.mahone != 0 or have_cloth(g)
def cloth_ready(g): return g.mahone == 3 or have_cloth(g)                # only after saving, a reset and loading
def have_cloth(g): return g.has(WATER_CLOTH)
def have_crest(g, bit): return bool(g.crests & bit)
def have_sun(g): return have_crest(g, SUN)
def have_stars(g): return have_crest(g, STARS)
def have_moon(g): return have_crest(g, MOON)
def have_water(g): return have_crest(g, WATER)
def have_life(g): return have_crest(g, LIFE)
def crest_count(g): return bin(g.crests).count("1")
def have_all_crests(g): return g.crests == 0x1F
def have_charm(g): return g.has(CHARM)
def have_eye(g): return g.has(EYE)
def rhone_open(g): return g.rhone != 0                                   # lost by a reset: use the Eye again
def have_token(g): return g.has(TOKEN) or have_helmet(g)
def have_helmet(g): return g.has(HELMET_ERDRICK)
def have_sword(g): return g.has(SWORD_ERDRICK)
def have_shield(g): return g.has(SHIELD_ERDRICK)
def have_armor(g): return g.has(ARMOR_ERDRICK)
def have_thunder_sword(g): return g.has(THUNDER_SWORD)
def reached_rhone(g): return g.save_point == 5
def in_illusion(g): return g.map == 0x00 and g.illusion
def won_osterfair_fight(g): return g.map == 0x0F and g.last_battle == 0xFE and not have_moon(g)   # talk to him now
def clown_beaten(g): return bool(g.bosses & 0x01)
def waterway_beaten(g): return bool(g.bosses & 0x02)
def atlas_beaten(g): return bool(g.bosses & 0x04)
def bazuzu_beaten(g): return bool(g.bosses & 0x08)
def zarlox_beaten(g): return bool(g.bosses & 0x10)
def hargon_beaten(g): return g.malroth != 0 or (g.map == 0x17 and g.event == 0x64)
def malroth_beaten(g): return g.malroth == 0xFF
def ending_started(g): return malroth_beaten(g) and (g.map, g.x, g.y) == (0x03, 0x0F, 0x03)
def ending_finished(g): return ending_started(g) and g.message_delay == 0xFF     # it stands there until a reset


# id, function, whether the game's own save keeps the sign
MILESTONES = (
    ("asked_cannock", asked_cannock, True), ("asked_spring", asked_spring, True),
    ("asked_midenhall", asked_midenhall, True), ("cannock_joined", cannock_joined, True),
    ("silver_key", have_silver_key, True), ("mirror_of_ra", have_mirror, True),
    ("moonbrooke_joined", moonbrooke_joined, True), ("cloak_of_wind", have_cloak, True),
    ("gremlins_beaten", gremlins_beaten, True), ("ship", have_ship, True),
    ("tresures", have_tresures, True), ("echoing_flute", have_flute, True),
    ("golden_key", have_golden_key, True), ("sun_crest", have_sun, True), ("stars_crest", have_stars, True),
    ("moon_crest", have_moon, True), ("jailors_key", have_jailors_key, True),
    ("waterway_beaten", waterway_beaten, False), ("water_crest", have_water, True),
    ("clown_beaten", clown_beaten, False), ("watergate_key", have_watergate_key, True),
    ("watergate_open", watergate_open, True), ("moon_fragment", have_moon_fragment, True),
    ("loom", have_loom, True), ("yarn", have_yarn, True), ("cloth_ordered", cloth_ordered, True),
    ("cloth_ready", cloth_ready, True), ("water_flying_cloth", have_cloth, True),
    ("token", have_token, True), ("helmet_of_erdrick", have_helmet, True), ("shield_of_erdrick", have_shield, True),
    ("sword_of_erdrick", have_sword, True), ("shoals_down", shoals_down, True), ("eye_of_malroth", have_eye, True),
    ("rhone_open", rhone_open, False), ("life_crest", have_life, True), ("all_crests", have_all_crests, True),
    ("charm_of_rubiss", have_charm, True), ("armor_of_erdrick", have_armor, True),
    ("thunder_sword", have_thunder_sword, True), ("rhone_shrine", reached_rhone, False),
    ("atlas_beaten", atlas_beaten, False), ("bazuzu_beaten", bazuzu_beaten, False),
    ("zarlox_beaten", zarlox_beaten, False), ("hargon_beaten", hargon_beaten, False),
    ("malroth_beaten", malroth_beaten, False), ("ending_started", ending_started, False),
    ("ending_finished", ending_finished, False),
)


def milestones(g):
    """The ids that are true now, in story order."""
    return [name for name, test, _ in MILESTONES if test(g)]


def chest_key(m, x, y):
    """How Game.opened and Game.unlocked write a place: in caves and towers in cells of 2 by 2 tiles."""
    return (x >> 1, y >> 1) if m >= 0x2B else (x, y)


def treasure_state(g, row, chest=True):
    """What has become of a row of D["events"]["chests"], or of ["search"] with chest=False: "taken" (the game does not
    give it while this is so), "opened" (on this trip; full again after a visit to the world map), "other spot" (the
    Golden Key in Zahan) or "here". The rules are those of $06:9D58-$9E28. An opened chest can only be told on the map
    the party is on, because the game does not note the map."""
    item, crest = row.get("item"), row.get("crest")
    if crest:
        return "taken" if g.crests & crest else "here"
    if item and row["unique"] and (
            g.has(item) or (item == TRESURES and g.has(FLUTE)) or (item == TOKEN and g.has(HELMET_ERDRICK))
            or (item == MIRROR and g.party[2].present) or (item == YARN and g.has(WATER_CLOTH))):
        return "taken"
    if row["map"] != g.map:
        return "here"
    if item == GOLDEN_KEY and g.person5_x is not None and (g.person5_x == 0x12) != (row["y"] == 4):
        return "other spot"
    return "opened" if chest and chest_key(row["map"], row["x"], row["y"]) in g.opened else "here"


# --------------------------------------------------------------------------
# THE SAVED GAMES (.srm, or cartridge RAM $6000-$7FFF)
# --------------------------------------------------------------------------
LOGS, LOG_SIZE, COPIES = 0x1073, 115, 4      # place in the file; a log is stored four times, the three side by side


def _checksum(b):
    """The two bytes the game puts behind the 113 bytes of a saved game ($06:ACBB, $0F:C3B6)."""
    v = 0x7070
    for d in reversed(b):
        for _ in range(8):
            top = (v >> 8 ^ d) & 0x80
            v, d = v << 1 & 0xFFFF, d << 1 & 0xFF
            if top:
                v ^= 0x1021
    return bytes((v & 0xFF, v >> 8))


def saved_log(data, log):
    """The 115 bytes of a saved game (log 0-2): the first copy with the right checksum, as the game itself looks for
    it. None when there is none."""
    for c in range(COPIES):
        o = LOGS + LOG_SIZE * (log + 3 * c)
        b = bytes(data[o:o + LOG_SIZE])
        if len(b) == LOG_SIZE and any(b) and _checksum(b[:113]) == b[113:]:
            return b
    return None


def battery_part(data):
    """Only what the player's own saving changes: the logs that were saved in the game, without the message speed (the
    title menu changes that) and the checksum. The rest of the file is the game's working memory. A quest that was
    only begun does not count; b"" when nothing has been saved."""
    out = b""
    for log in range(3):
        b = saved_log(data, log)
        if b and b[112]:
            out += bytes((log + 1,)) + b[:111]
    return out
