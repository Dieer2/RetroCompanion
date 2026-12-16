# -*- coding: utf-8 -*-
"""The tables of Dragon Warrior II (NES, USA), read from the player's own ROM.

    D = extract(rom_bytes)      {"maps", "events", "monsters", "state"}: plain lists and dicts with string keys,
                                the same after a round trip through JSON
    D = load_data()             the tables saved earlier on this computer, or None
    D, why = read_rom(path)     read, check and save them: (tables, "") or (None, what is wrong)
    code_facts(rom_bytes)       the entries of CODE_FACTS that this ROM does not agree with ([] for the supported one)

Nothing of the game's tables is in this file: only where they stand and how they are coded. Addresses are
(bank, CPU address): place in the ROM = bank * 0x4000 + (address & 0x3FFF); bank 15 is the fixed one. They were found
with a public disassembly of the game, read again in the ROM and compared with the running game (an emulator,
2026-12-16). Map numbers, x and y are the game's own ($31, $16, $17 in memory)."""
import hashlib
import json
import os

DATA_DIR = os.environ.get("RC_DATA_DIR") or os.path.join(os.path.expanduser("~"), "RetroCompanion", "data")
DATA_FILE = os.path.join(DATA_DIR, "dragon_warrior_2.json")
# SHA-256 of what extract() makes from Dragon Warrior II (USA); anything else is refused, since the addresses
# are only known for that release
FINGERPRINT = "1298b24eb876a97b6915e3cd5cfdf8cd5a910eb85a4ad782aafa709b667b2b27"
PRG_SIZE = 0x40000
PRG_CRC32 = "8c5a784e"          # of the 262,144 bytes without a header


# --------------------------------------------------------------------------
# THE ROM
# --------------------------------------------------------------------------
def prg(rom):
    """The 256 KB program ROM out of a file with or without an iNES / NES 2.0 header."""
    d = bytes(rom)
    if d[:4] == b"NES\x1a":
        d = d[16 + (512 if len(d) > 6 and d[6] & 4 else 0):]      # bit 2 of byte 6: 512 bytes of trainer come first
        d = d[:PRG_SIZE]                                          # the game has no CHR ROM: all else is padding
    if len(d) != PRG_SIZE:
        raise ValueError("it does not hold the 256 KB of that game")
    return d


class Rom:
    def __init__(self, data):
        self.d = prg(data)

    def at(self, bank, cpu, n=1):
        o = bank * 0x4000 + (cpu & 0x3FFF)
        return self.d[o:o + n]

    def byte(self, bank, cpu):
        return self.d[bank * 0x4000 + (cpu & 0x3FFF)]

    def word(self, bank, cpu):
        return self.byte(bank, cpu) | self.byte(bank, cpu + 1) << 8


def _letters():
    d = {0x5F: " ", 0x60: " ", 0x67: "'", 0x69: ",", 0x6B: ".", 0x6E: "?", 0x6F: "!", 0x70: ";", 0x75: ".."}
    for i, c in enumerate("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        d[i] = c
    return d


LETTERS = _letters()             # the game's own character codes


def text(codes):
    return "".join(LETTERS.get(c, "?") for c in codes).rstrip()


# --------------------------------------------------------------------------
# MAPS
# --------------------------------------------------------------------------
# One character a tile, base 32 (DIGITS): the number the game itself looks up ($DF89). Four tile sets ("set" of a
# map, the game's $1F): 0 world map, 1 towns, castles and shrines (maps below 0x2B), 2 caves (0x2B-0x43), 3 towers
# (0x44 and up). Caves and towers are stored in cells of 2 by 2 tiles; the rows here are already in tiles, and a
# character is cell * 4 + quadrant (0 top left, 1 top right, 2 bottom left, 3 bottom right).
DIGITS = "0123456789abcdefghijklmnopqrstuv"
WORLD = 1
FIRST_CAVE, FIRST_TOWER = 0x2B, 0x44
UNUSED = (0x41, 0x42)            # headers without map data
PROLOGUE = 0x6D                  # Moonbrooke before its fall; only drawn during the opening

HEADERS = (2, 0x8018)            # 8 bytes a map: border tile, width - 1, height - 1, data pointer, areas (2), palette
PROLOGUE_PTR = (2, 0x86D7)
WORLD_ROWS = (3, 0xDF81)         # bank of the rows; address in bank 15 of the pointer to the row pointers
TILE_DEFS = 0xDEBD               # bank 15: four pointers into bank 2, 5 bytes a tile; byte 4 high half = the ground
WARP_A = 0xD7EC                  # bank 15: pointer to the list in bank 3 (the lower / inner end of every warp)
WARP_B = 0xD7EA                  # bank 15: pointer to the list in bank 2 (the upper / outer end, same index)
WARP_COUNT_END = 0xA539          # bank 2: that list ends where the table of the people's pointers starts
GROUND_FLOORS = (0xD69B, 6)      # bank 15: dungeon maps that are left on foot over the edge
FALL_STEP = 0xD6A1               # bank 15: dx, dy for up, right, down, left
PITS = (0xD6B2, 0xD6BA, 0xD6CA, 0xD6C2, 0xD6D2)   # bank 15: map, x range, x base, y range, y base; maps 0x38-0x3F
SEAMS = (6, 0xA3E1)              # a pointer per map 0x2B-0x47
SAVE_POINTS = 0xC7EF             # bank 15: map, x, y, facing for the saving places 0-6
RETURN_PTR = (6, 0xBFA9)         # pointers into the bank 2 list
RETURN_SHIP = (6, 0xBF74)        # where the ship lies after Return or a defeat
OUTSIDE_FIRST = (6, 0xBF82, 13)  # first map of every dungeon
OUTSIDE_PTR = (6, 0xBF8F)        # where Outside (and a fall from a tower) leads
LIANPORT = 0x0B
LIANPORT_SEA = (0xD6AD, LIANPORT, 25, 1)   # bank 15: the tile over which the ship sails out
CHARM_PTR = (6, 0x9959)          # pointer into the bank 3 list for the Charm of Rubiss
EYE_STAIRS = (6, 0x96BA, 0x16)   # x, y in Hargon's Castle 1F for the Eye of Malroth
N_SAVE = 7
P_PEOPLE = (2, 0xA539)           # a pointer per map (0 = nobody) -> x, y, movement | facing, sprite, dialogue; 0xFF ends
WANDERS = 0x10                   # bit of the third byte: without it the person stays on his tile
SHIP_SPRITE = 0x0D               # in Lianport's list: a ship lies at the pier at every visit


def _people(rom, m):
    p, out = rom.word(P_PEOPLE[0], P_PEOPLE[1] + 2 * m), []
    while p and rom.byte(P_PEOPLE[0], p) != 0xFF:
        out.append(tuple(rom.at(P_PEOPLE[0], p, 5)))
        p += 5
        if len(out) > 40:
            raise ValueError("a list of people without an end")
    return out


def tile_set(m):
    """The game's kind of map ($1F, code at $E3FD). The castle of the opening scene is drawn as a town."""
    if m == PROLOGUE:
        return 1
    return 0 if m == WORLD else 1 if m < FIRST_CAVE else 2 if m < FIRST_TOWER else 3


class _Bits:
    LIMIT = 0x800                # no map takes more bytes than this: a strange ROM must not keep us reading for ever

    def __init__(self, rom, bank, cpu):
        self.r, self.b, self.p, self.n = rom, bank, cpu, 0

    def get(self, n):
        v = 0
        if self.n >> 3 > self.LIMIT:
            raise ValueError("a map without an end")
        for _ in range(n):
            v = v << 1 | (self.r.byte(self.b, self.p + (self.n >> 3)) >> (7 - (self.n & 7)) & 1)
            self.n += 1
        return v


def _unpack_map(rom, cpu, border, towns):
    """The game's own map drawing (bank 2 $AB89): (width, height, bytes), tile | area << 5."""
    w, h, b2 = rom.at(2, cpu, 3)
    size = w * h
    if not 0 < size <= 0x800:
        raise ValueError("a map of an impossible size")
    bits = _Bits(rom, 2, cpu + 3)
    nb = max(1, (size - 1).bit_length())
    buf = bytearray(0x800)
    tb = (b2 >> 6) + 2
    buf[:size] = bytes([bits.get(tb)]) * size
    move = (-w, 1, w, -1)

    def phase(roof, tb):
        blk = [0, 0, 0, 0]
        two = False

        def put(a, v):
            if 0 <= a < 0x800:
                buf[a] = ((buf[a] & 31) | (v << 5) & 0xFF) if roof else v

        def stamp(a):
            put(a, blk[0])
            if two:
                put(a + 1, blk[1])
                put(a + w, blk[2])
                put(a + w + 1, blk[3])

        op = bits.get(2)
        while True:
            if op == 0:                                    # choose the tile
                two = False
                blk[0] = bits.get(tb)
                op = bits.get(2)
                if op:
                    continue
                if bits.get(1):
                    return
                two = True                                 # a block of 2 by 2 different tiles
                blk[1], blk[2], blk[3] = bits.get(tb), bits.get(tb), bits.get(tb)
            elif op == 1:                                  # a filled rectangle
                a, b = bits.get(nb), bits.get(nb)
                dy, dx = (b // w - a // w) & 255, (b % w - a % w) & 255
                if two:
                    dx, dy = dx >> 1, dy >> 1
                if two and not roof:
                    for j in range(dy + 1):
                        for i in range(dx + 1):
                            stamp(a + j * 2 * w + i * 2)
                else:
                    for j in range(dy + 1):
                        for i in range(dx + 1):
                            put(a + j * w + i, blk[0])
            elif op == 3:                                  # a single tile
                stamp(bits.get(nb))
            else:                                          # a line with turns and branches
                stack = []
                run = True
                while run:
                    a = bits.get(nb)
                    stamp(a)
                    d = bits.get(2)
                    while True:
                        if bits.get(1):
                            k = bits.get(2)
                            if k == 3:
                                if not bits.get(1):
                                    break                  # go on from a new place
                                if not stack:
                                    run = False
                                    break
                                a, d = stack.pop()
                                continue
                            if k == 2:
                                stack.append((a, d))
                                k = bits.get(1)
                            d = (d + (1 if k == 0 else -1)) & 3
                        a += move[d] * (2 if two else 1)
                        stamp(a)
            op = bits.get(2)

    phase(False, tb)
    n = bits.get(2)
    if n:
        phase(True, n)
    if towns:                                              # $ABD0: the lowest tile of a wall shows its front
        for y in range(h):
            for x in range(w):
                t = buf[y * w + x]
                if t & 31 != 5:
                    continue
                if y + 1 >= h:
                    front = border != 5
                else:
                    u = buf[(y + 1) * w + x]
                    d = ((u & 0xE0) - (t & 0xE0)) & 255
                    front = (d == 0 or d & 0x80) and u & 31 not in (5, 7)
                if front:
                    buf[y * w + x] = t & 0xE0 | 7
    return w, h, bytes(buf[:size])


def _unpack_world(rom):
    """256 rows, run-length coded."""
    bank, at = WORLD_ROWS
    ptrs = rom.word(15, at)
    rows = []
    for y in range(256):
        p = rom.word(bank, ptrs + 2 * y)
        row = []
        while len(row) < 256:
            b = rom.byte(bank, p)
            p += 1
            if b & 0xE0:
                row += [b >> 5] * ((b & 31) + 1)
            else:
                row.append(b)
        if len(row) != 256:
            raise ValueError("a row of the world map has the wrong length")
        rows.append("".join(DIGITS[t] for t in row))
    return rows


def _signed(v):
    return v - 256 if v >= 0xF0 else v


def map_tables(rom):
    """maps {"5": {w, h, border, set, palette, rows, zones}}, world (256 strings of 256), terrain [set][tile number]
    = the ground number the game tests, links [[map, x, y, to map, to x, to y, kind]] (enter, down, up, gate, edge:
    x and y None = anywhere over the rim, sea, seam, charm, eye), outside {map: [1, x, y, floor]}, pits,
    save_points, ground, fall_step, pier [map, x, y], no_link, unused_warps."""
    terrain = []
    for s in range(4):
        p = rom.word(15, TILE_DEFS + 2 * s)
        terrain.append([rom.byte(2, p + 5 * t + 4) >> 4 for t in range(32)])
    maps = {}
    for m in range(0, 0x6E):
        if m == WORLD or m in UNUSED:
            continue
        head = rom.at(HEADERS[0], HEADERS[1] + 8 * (m if m != PROLOGUE else 9), 8)
        border, ptr = head[0], head[3] | head[4] << 8
        if m == PROLOGUE:
            border, ptr = 2, rom.word(*PROLOGUE_PTR)
        s = tile_set(m)
        w, h, buf = _unpack_map(rom, ptr, border, s == 1)
        if (w, h) != (head[1] + 1, head[2] + 1):
            raise ValueError("map %02x: header and data disagree" % m)
        areas = bool(head[5] or head[6])
        if s == 1:
            rows = ["".join(DIGITS[t & 31] for t in buf[y * w:y * w + w]) for y in range(h)]
            zones = ["".join(str(t >> 5) for t in buf[y * w:y * w + w]) for y in range(h)]
        else:
            if any(t & 0x18 for t in buf):
                raise ValueError("map %02x: cell above 7" % m)
            rows = ["".join(DIGITS[(buf[y // 2 * w + x // 2] & 7) * 4 + (y & 1) * 2 + (x & 1)]
                            for x in range(2 * w)) for y in range(2 * h)]
            zones = ["".join(str(buf[y // 2 * w + x // 2] >> 5) for x in range(2 * w)) for y in range(2 * h)]
            w, h = 2 * w, 2 * h
        maps[str(m)] = dict(w=w, h=h, border=border, set=s, palette=head[7], rows=rows,
                            zones=zones if areas else None)
    out = dict(maps=maps, world=_unpack_world(rom), terrain=terrain)
    _warps(rom, out)
    return out


def _warps(rom, out):
    """Where stairs, doors, edges, seams and falls lead. Ground 1 (a way in or down) looks itself up in the outer
    list and goes to the inner one, 2 (stairs up) and 3 (travel doors) the other way round; the first match counts."""
    maps, terrain = out["maps"], out["terrain"]
    b_at, a_at = rom.word(15, WARP_B), rom.word(15, WARP_A)
    n = (WARP_COUNT_END - b_at) // 3
    inner = [tuple(rom.at(3, a_at + 3 * i, 3)) for i in range(n)]
    outer = [tuple(rom.at(2, b_at + 3 * i, 3)) for i in range(n)]

    def clean(t):
        return t[0] & 0x7F, t[1], t[2]
    first_in, first_out, first_map = {}, {}, {}
    for i in range(n):
        first_in.setdefault(clean(inner[i]), i)
        first_out.setdefault(clean(outer[i]), i)
        first_map.setdefault(inner[i][0] & 0x7F, i)
    links, lost, used = [], [], set()
    for m in [WORLD] + [int(k) for k in maps]:
        if m in (0, PROLOGUE):
            continue
        rows = out["world"] if m == WORLD else maps[str(m)]["rows"]
        t = terrain[tile_set(m)]
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                k = t[DIGITS.index(c)]
                if k == 1:
                    i = first_out.get((m, x, y))
                    to = None if i is None else clean(inner[i])
                    kind = "enter" if m == WORLD else "down"
                elif k in (2, 3):
                    i = first_in.get((m, x, y))
                    to = None if i is None else clean(outer[i])
                    kind = "up" if k == 2 else "gate"
                else:
                    continue
                if to is None:
                    lost.append([m, x, y])
                else:
                    used.add(i)
                    links.append([m, x, y] + list(to) + [kind])
    ground = list(rom.at(15, *GROUND_FLOORS))
    for m in [0] + [int(k) for k in maps if int(k) not in (0, PROLOGUE)]:
        if (tile_set(m) == 1 or m in ground) and m in first_map:
            links.append([m, None, None] + list(clean(outer[first_map[m]])) + ["edge"])
    p, m, x, y = LIANPORT_SEA
    links.append([m, x, y] + list(rom.at(15, p, 3)) + ["sea"])
    out["pier"] = [LIANPORT] + next([x, y] for x, y, _, sprite, _ in _people(rom, LIANPORT) if sprite == SHIP_SPRITE)
    for m in range(FIRST_CAVE, 0x48):                      # two pieces of a cave glued together, 2 by 2 tiles each
        p = rom.word(SEAMS[0], SEAMS[1] + 2 * (m - FIRST_CAVE))
        while p and rom.byte(SEAMS[0], p) != 0xFF:
            tm, tx, ty, sx, sy = rom.at(SEAMS[0], p, 5)
            for j in (0, 1):
                for i in (0, 1):
                    links.append([m, _signed(sx) + i, _signed(sy) + j, tm, tx + i, ty + j, "seam"])
            p += 5
    to = rom.word(*CHARM_PTR) - a_at                       # the Charm of Rubiss, anywhere in the illusion
    links.append([0, None, None] + list(clean(rom.at(3, a_at + to, 3))) + ["charm"])
    x, y = rom.at(EYE_STAIRS[0], EYE_STAIRS[1], 2)         # the Eye of Malroth opens the way up here
    links.append([EYE_STAIRS[2], x, y] + list(clean(outer[first_in[(EYE_STAIRS[2], x, y)]])) + ["eye"])
    out["links"] = links
    out["no_link"] = lost                                  # stairs the game never gave a destination
    out["unused_warps"] = [[list(inner[i]), list(outer[i])] for i in range(n) if i not in used]

    def place(p):
        return [rom.byte(2, p) & 0x7F, rom.byte(2, p + 1), rom.byte(2, p + 2)]
    first = list(rom.at(*OUTSIDE_FIRST))
    out["outside"] = {}
    for m in list(range(FIRST_CAVE, PROLOGUE)) + [0x17, 0x18]:
        if m in UNUSED:
            continue
        f = {0x17: 0x44, 0x18: 0x34}.get(m, m)
        i = max(k for k in range(len(first)) if first[k] <= f)
        out["outside"][str(m)] = place(rom.word(OUTSIDE_PTR[0], OUTSIDE_PTR[1] + 2 * i)) + [f - first[i]]
    out["ground"] = ground
    d = rom.at(15, FALL_STEP, 8)
    out["fall_step"] = [[_signed(d[2 * i]), _signed(d[2 * i + 1])] for i in range(4)]
    tab = [rom.at(15, p, 8) for p in PITS]
    out["pits"] = {str(0x38 + i): [tab[0][i],
                                   sorted({2 * (tab[1][i] * r >> 8) + tab[2][i] for r in range(256)}),
                                   sorted({2 * (tab[3][i] * r >> 8) + tab[4][i] for r in range(256)})]
                   for i in range(8)}
    out["save_points"] = []
    for i in range(N_SAVE):
        out["save_points"].append(dict(
            wake=list(rom.at(15, SAVE_POINTS + 4 * i, 3)),
            back=place(rom.word(RETURN_PTR[0], RETURN_PTR[1] + 2 * i)),
            ship=list(rom.at(RETURN_SHIP[0], RETURN_SHIP[1] + 2 * i, 2))))


DOOR_KEYS = {0x18: "silver", 0x19: "golden", 0x1A: "jailor"}


def doors(maps):
    """[(map, x, y, key)] from D["maps"]["maps"]. Towns, castles and shrines have one tile per key; a door in a cave
    or tower is 2 by 2 tiles, opens with the silver or the golden key and is given once, by its upper left tile."""
    out = []
    for m in sorted(maps, key=int):
        n = int(m)
        if n == PROLOGUE:
            continue
        for y, row in enumerate(maps[m]["rows"]):
            for x, c in enumerate(row):
                t = DIGITS.index(c)
                if n < FIRST_CAVE and t in DOOR_KEYS:
                    out.append((n, x, y, DOOR_KEYS[t]))
                elif n >= FIRST_CAVE and t == 0x18:
                    out.append((n, x, y, "silver or golden"))
    return out


# --------------------------------------------------------------------------
# EVENTS: treasures, hidden things, fixed battles, people of the story
# --------------------------------------------------------------------------
P_CHESTS = (6, 0x9E2A)           # pointer to the chest list: map, x, y, content; 0xFF ends
P_SEARCH = (6, 0x9E2C)           # pointer to the list of hidden things, same format
P_UNIQUE = (6, 0x9F24)           # pointer to the ids that are not found twice
N_UNIQUE = (6, 0x9DCE)           # operand: how many of them
T_GOLD = (6, 0x9F38)             # contents 0x45-0x51: base (word), mask of a random byte
T_BATTLES = (4, 0x8346)          # fixed battles: id, count, id, count; 0xFF = no monster
N_BATTLES = 13
T_MINIONS = (15, 0xC870)         # Atlas, Bazuzu, Zarlox: map, x / 2, y / 2, bit in $D1, fixed battle
T_FLUTE = (6, 0x998D)            # Echoing Flute: first map, last map + 1, bit in $0112
T_PRICES = (6, 0x9FFC)           # a word per item id; 0 = cannot be sold or thrown away
T_SHOPS = (6, 0x9F8A)            # 19 shops of 6 item ids
YARN_MAP, YARN_ITEM, YARN_MASK = (6, 0x9B48), (6, 0x9B4C), (6, 0x9B63)
JAILORS_KEY = 0x39

TILES = {                        # name -> (map or where it stands in the code, address of x followed by y)
    "watergate":      ((6, 0x9790), (6, 0x9796)),      # use the Watergate Key here
    "castle_up":      ((6, 0x96B4), (6, 0x96BA)),      # use the Eye of Malroth here
    "rubiss":         ((15, 0xC90E), (15, 0xC914)),    # stand here with the five crests
    "lianport_fight": (0x0B, (15, 0xC92E)),            # step here: two Gremlins
    "clowns_1":       (0x33, (15, 0xCC67)),            # step here: two Evil Clowns in the Sea Cave
    "clowns_2":       (0x33, (15, 0xCC6E)),
    "ending":         (0x03, (6, 0xBB40)),             # step here after Malroth
}
AREAS = {                        # address of x0, x1 + 1, y0, y1 + 1, all on the world map
    "moon_fragment":  ((6, 0x98DF), (6, 0x98E3), (6, 0x98E9), (6, 0x98ED)),
    "eye_of_malroth": ((6, 0x9697), (6, 0x969B), (6, 0x96A1), (6, 0x96A5)),
}
MALROTH_ROW = (6, 0xBC90)        # after Hargon: Malroth comes when the party stands on this row of map 0x17
PEOPLE = {                       # name -> (map, dialogue id); the positions come out of the ROM
    "king_midenhall": (0x02, 0x9D), "evil_clown": (0x04, 0xD9), "prince": (0x05, 0x01),
    "king_cannock": (0x06, 0xA1), "princess_halla": (0x06, 0xA2), "dog_hamlin": (0x07, 0x02),
    "priest_hamlin": (0x07, 0x05), "lianport_girl": (0x0B, 0xAA), "ship_owner": (0x0B, 0xA8),
    "treasure_merchant": (0x0B, 0xA9), "priest_tantegel": (0x0C, 0xAF), "curse_tantegel": (0x0C, 0xAD),
    "magic_tantegel": (0x0C, 0xAE), "king_osterfair": (0x0F, 0xB0), "dog_zahan": (0x10, 0xB4),
    "don_mahone": (0x11, 0xB5), "roge_fastfinger": (0x14, 0xB6), "priest_beran": (0x15, 0xC0),
    "helmet_keeper": (0x1C, 0xBF), "priest_rhone": (0x1F, 0xC1), "hargon": (0x17, 0xBB),
    "batboon": (0x16, 0xBA), "waterway_monster": (0x08, 0xA5),
}
CREST_CODES = {0x40: 0x01, 0x43: 0x08, 0x44: 0x10}      # contents of the treasure lists that are crests ($06:9E05)
BATTLE_PLACES = ("Lianport", "Midenhall prison", "Osterfair", "Hamlin waterway", "Hargon's Castle 1F",
                 "Lighthouse 2F, the empty chest", "Sea Cave B5", None, "Hargon's Castle 4F", "Hargon's Castle 5F",
                 "Hargon's Castle 6F", "Hargon's Castle 7F", "Hargon's Castle 7F, after Hargon")


def _treasures(rom, pointer):
    bank, a, out = pointer[0], rom.word(*pointer), []
    while rom.byte(bank, a + 4 * len(out)) != 0xFF:
        out.append(tuple(rom.at(bank, a + 4 * len(out), 4)))
        if len(out) > 200:
            raise ValueError("a treasure list without an end")
    return out


def _content(rom, code):
    """What the last byte of a treasure record means."""
    if code == 0:
        return {"kind": "empty"}
    if code == 0xFF:
        return {"kind": "trap"}
    if code in CREST_CODES:
        return {"kind": "crest", "crest": CREST_CODES[code]}
    if code < 0x40:
        return {"kind": "item", "item": code}
    lo, hi, mask = rom.at(T_GOLD[0], T_GOLD[1] + 3 * (code - 0x45), 3)
    return {"kind": "gold", "gold": [lo | hi << 8, (lo | hi << 8) + mask]}


def event_tables(rom):
    """chests and search [{map, x, y, code, unique, kind, item | gold | crest}], unique, battles, minions, flute,
    tiles {name: [map, x, y]}, areas {name: [map, x0, y0, x1, y1]}, malroth_row, people {name: [map, x, y, facing,
    RAM address]}, standing {map: [[x, y]]} (who never leaves his tile), jailors_key {shop, price}, keep (ids that
    cannot be sold or thrown away)."""
    unique = list(rom.at(P_UNIQUE[0], rom.word(*P_UNIQUE), rom.byte(*N_UNIQUE)))
    lists = []
    for pointer in (P_CHESTS, P_SEARCH):
        rows = []
        for m, x, y, code in _treasures(rom, pointer):
            row = {"map": m, "x": x, "y": y, "code": code, "unique": code in unique}
            row.update(_content(rom, code))
            rows.append(row)
        lists.append(rows)
    chests, search = lists
    yarn = rom.byte(*YARN_ITEM)
    search.append({"map": rom.byte(*YARN_MAP), "x": None, "y": None, "code": yarn, "unique": True,
                   "kind": "item", "item": yarn, "one_in": rom.byte(*YARN_MASK) + 1})
    battles = []
    for n in range(N_BATTLES):
        a, na, b, nb = rom.at(T_BATTLES[0], T_BATTLES[1] + 4 * n, 4)
        battles.append({"id": n, "place": BATTLE_PLACES[n],
                        "monsters": [[i, c] for i, c in ((a, na), (b, nb)) if i != 0xFF]})
    minions = []
    for i in range(3):
        m, x, y, bit, battle = rom.at(T_MINIONS[0], T_MINIONS[1] + 5 * i, 5)
        minions.append({"map": m, "x": 2 * x, "y": 2 * y, "size": 2, "bit": bit, "battle": battle,
                        "monster": battles[battle]["monsters"][0][0]})
    flute = []
    for i in range(5):
        a, b, c = rom.at(T_FLUTE[0], T_FLUTE[1] + 3 * i, 3)
        flute.append({"first": a, "last": b - 1, "crest": c})
    tiles = {}
    for name, (m, at) in TILES.items():
        tiles[name] = [m if isinstance(m, int) else rom.byte(*m)] + list(rom.at(at[0], at[1], 2))
    areas = {}
    for name, (x0, x1, y0, y1) in AREAS.items():
        areas[name] = [WORLD, rom.byte(*x0), rom.byte(*y0), rom.byte(*x1) - 1, rom.byte(*y1) - 1]
    people = {}
    for name, (m, talk) in PEOPLE.items():
        for n, (x, y, d, sprite, dialogue) in enumerate(_people(rom, m)):
            if dialogue == talk:
                people[name] = [m, x, y, d & 3, 0x554 + 8 * n]
                break
        if name not in people:
            raise ValueError("a person of the story is missing: " + name)
    standing = {}
    for m in range(PROLOGUE):
        spots = [[x, y] for x, y, d, sprite, _ in _people(rom, m) if not d & WANDERS and sprite != SHIP_SPRITE]
        if spots:
            standing[str(m)] = spots

    def price(i):
        return rom.word(T_PRICES[0], T_PRICES[1] + 2 * i)
    shops = [n for n in range(19) if JAILORS_KEY in rom.at(T_SHOPS[0], T_SHOPS[1] + 6 * n, 6)]
    return {"chests": chests, "search": search, "unique": unique, "battles": battles, "minions": minions,
            "flute": flute, "tiles": tiles, "areas": areas, "malroth_row": [0x17, rom.byte(*MALROTH_ROW)],
            "people": people, "standing": standing,
            "jailors_key": {"shop": shops[0] if shops else None, "price": price(JAILORS_KEY)},
            "keep": [i for i in range(1, 0x40) if price(i) == 0]}


# --------------------------------------------------------------------------
# MONSTERS, encounters and what the battle code uses (bank 4 unless said otherwise)
# --------------------------------------------------------------------------
MONSTERS = 82                    # ids 1..82 (0x52 = Malroth)
A_STATS = 0xB7F5                 # 15 bytes a monster
A_DROPS = 0xBF0E                 # 1 byte a monster
A_PATTERNS = 0xB2F6              # 4 rows of 7 running totals for the 8 actions
A_WORLD = 0x83C6                 # 16 x 16 blocks of 16 x 16 tiles
A_DUNGEON = 0x84C6               # maps 0x2B..0x6C
A_MOONBROOKE = 0x8069            # operand: the formation of the ruins
A_FORMATIONS = 0x8509            # 68 x 6 bytes (64 land, 4 sea)
A_SPECIALS = 0x86A1              # 19 x 4 bytes
A_RATES = 0x832C                 # 8 bytes: encounter rate by kind of ground
A_SIZES = 0x8336                 # 16 bytes: size of a group
A_SPELLS = 0xA7C0                # 31 x 5 bytes: what a command does in battle (target, power, 3 texts)
A_MP = 0xB4FA                    # 15 bytes, then 15 with the Mysterious Hat
FIRST_DUNGEON, LAST_DUNGEON = 0x2B, 0x6C
NAME_TABLE = ((0x8028, 0x8034), (0x802A, 0x8036))        # bank 6: pointers (ids 1-50, ids 51-83) of part 1 and 2
A_POWER = {"FIREBAL": 0xAA80, "FIREBANE": 0xAA8C, "EXPLODET": 0xAA96, "HEAL": 0xAABA, "HEALMORE": 0xAAC5,
           "weak flames": 0xAD76, "strong flames": 0xAD85, "deadly flames": 0xAD8D}      # operands in the code
RESIST = ("damage", "sleep", "stopspell", "defeat", "surround", "defence")               # order of the 3-bit fields


def _monster_name(codes):
    return "".join(LETTERS[c] if c < 0x3E else {0x5F: " ", 0x60: " ", 0x6A: "-"}.get(c, "'") for c in codes)


def monster_names(rom):
    """Names by id (index 0 is empty, 83 is the word for a mixed troop)."""
    parts = []
    for tables in NAME_TABLE:
        words = []
        for where, count in zip(tables, (50, 33)):
            o = 6 * 0x4000 + (rom.word(6, where) & 0x3FFF)
            for _ in range(count):
                end = rom.d.index(b"\xff", o)
                words.append(_monster_name(rom.d[o:end]))
                o = end + 1
        parts.append(words)
    return [""] + [(a.strip() + " " + b.strip()).strip() for a, b in zip(*parts)]


def monster_tables(rom):
    """monsters[id - 1] {id, name, hp, hp_min, evade (of 64), gold, exp, agi, atk, def, ai, resist, actions (8 ids),
    focus, drop, drop_in}, patterns, zones {world, dungeon, moonbrooke}, formations, specials, fixed, fixed_squares,
    rates, sizes, commands, mp, power."""
    def at(cpu, n, bank=4):
        return list(rom.at(bank, cpu, n))

    names = monster_names(rom)
    stats, drops = at(A_STATS, 15 * MONSTERS), at(A_DROPS, MONSTERS)
    monsters = []
    for k in range(MONSTERS):
        s = stats[15 * k:15 * k + 15]
        acts = []
        for i in range(8):
            b = s[10 + i // 2]
            acts.append((b & 15 if i & 1 else b >> 4) | (s[14] >> i & 1) << 4)
        res = [s[7] & 7, s[7] >> 3 & 7, s[8] & 7, s[8] >> 3 & 7, s[9] & 7, s[9] >> 3 & 7]
        d = drops[k]
        m = {"id": k + 1, "name": names[k + 1], "hp": s[0], "hp_min": s[0] - ((s[0] >> 2) * 255 >> 8),
             "evade": s[1] >> 4, "gold": s[2], "exp": s[3] + 256 * ((s[9] >> 6) << 2 | s[8] >> 6),
             "agi": s[4], "atk": s[5], "def": s[6], "ai": s[7] >> 6,
             "resist": dict(zip(RESIST, res)), "actions": acts,
             "focus": acts[7] == 30, "drop": d & 63 or None,
             "drop_in": {0: 8, 1: 16, 2: 32, 3: 128}[d >> 6] if d else None}
        if k + 1 >= 0x51:                                  # Hargon and Malroth: the code skips the spoils ($9761)
            m["drop"] = m["drop_in"] = None
        monsters.append(m)

    def slot(b):
        return None if b & 0x7F == 0x7F else b & 0x7F
    formations, raw = [], at(A_FORMATIONS, 68 * 6)
    for k in range(68):
        f, sp = raw[6 * k:6 * k + 6], 0
        for b in f:                                        # the six top bits are the number of a special formation
            sp = sp << 1 | b >> 7
        formations.append({"slots": [slot(b) for b in f], "special": None if sp == 0x3F else sp})
    fixed = []
    for k in range(N_BATTLES):
        a, n, b, c = at(T_BATTLES[1] + 4 * k, 4)
        fixed.append([[i, q] for i, q in ((a, n), (b, c)) if i != 0xFF and q])
    minions, table = at(T_MINIONS[1], 15, 15), at(A_SPELLS, 31 * 5)
    return {
        "monsters": monsters,
        "patterns": [at(A_PATTERNS + 7 * k, 7) for k in range(4)],
        "zones": {"world": at(A_WORLD, 256),
                  "dungeon": {str(FIRST_DUNGEON + k): v
                              for k, v in enumerate(at(A_DUNGEON, LAST_DUNGEON - FIRST_DUNGEON + 1))},
                  "moonbrooke": at(A_MOONBROOKE, 1)[0]},
        "formations": formations,
        "specials": [[slot(b) for b in at(A_SPECIALS + 4 * k, 4)] for k in range(19)],
        "fixed": fixed,
        # x, y: the upper left tile of a square of 2 x 2 tiles; done when the bit "flag" of $D1 is set
        "fixed_squares": [{"map": minions[5 * k], "x": 2 * minions[5 * k + 1], "y": 2 * minions[5 * k + 2],
                           "flag": minions[5 * k + 3], "battle": minions[5 * k + 4]} for k in range(3)],
        "rates": at(A_RATES, 8),
        "sizes": at(A_SIZES, 16),
        "commands": [{"target": table[5 * k], "power": table[5 * k + 1]} for k in range(31)],
        "mp": [at(A_MP, 15), at(A_MP + 15, 15)],
        "power": {k: at(a, 1)[0] for k, a in A_POWER.items()},
    }


# --------------------------------------------------------------------------
# STATE: what state.py needs to know about names, spells and saving places
# --------------------------------------------------------------------------
T_DELAYS = (6, 0xADBF)           # frames between battle messages: fast, normal, slow
T_SIGNATURE = (6, 0xADB9)
T_PRINCE, T_PRINCESS = (6, 0xAD39), (6, 0xAD79)          # 8 names of 8 letters each
T_LEARN = (4, 0xBECB)            # 4 x 8 levels, bit 7 first: battle, field (Cannock), battle, field (Moonbrooke)
P_SPELLS = (6, 0x8026)           # -> 4 x 8 spell names, 0xFF ends each: in list order
BATTLE_BIT = (7, 3, 6, 2, 5, 1, 4, 0)    # the bit of a spell of the battle list, by its place: the menu has 2 columns


def state_tables(rom):
    """save_points, return_to, harbours (7 each), message_delays, signature, companions (letter codes of the 8 + 8
    names), spells {"cannock" | "moonbrooke": {"battle" | "field": [{name, mask, level}]}}."""
    out = {"save_points": [], "return_to": [], "harbours": []}
    for i in range(N_SAVE):
        out["save_points"].append(list(rom.at(15, SAVE_POINTS + 4 * i, 3)))
        b = rom.at(2, rom.word(RETURN_PTR[0], RETURN_PTR[1] + 2 * i), 3)
        out["return_to"].append([b[0] & 0x7F, b[1], b[2]])
        out["harbours"].append(list(rom.at(RETURN_SHIP[0], RETURN_SHIP[1] + 2 * i, 2)))
    out["message_delays"] = list(rom.at(T_DELAYS[0], T_DELAYS[1], 3))
    out["signature"] = list(rom.at(T_SIGNATURE[0], T_SIGNATURE[1], 6))
    out["companions"] = [[list(rom.at(t[0], t[1] + 8 * i, 8)) for i in range(8)] for t in (T_PRINCE, T_PRINCESS)]
    names = [text(part) for part in rom.at(6, rom.word(*P_SPELLS), 400).split(b"\xff")[:32]]
    learn = rom.at(T_LEARN[0], T_LEARN[1], 32)
    out["spells"] = {}
    for k, (hero, where) in enumerate((h, w) for h in ("cannock", "moonbrooke") for w in ("battle", "field")):
        rows = []
        for i in range(8):
            bit = BATTLE_BIT[i] if where == "battle" else 7 - i
            lv = learn[8 * k + 7 - bit]
            rows.append({"name": names[8 * k + i], "mask": 1 << bit, "level": None if lv == 0xFF else lv})
        out["spells"].setdefault(hero, {})[where] = rows
    return out


# --------------------------------------------------------------------------
# ALL OF IT
# --------------------------------------------------------------------------
TABLES = [("maps", map_tables), ("events", event_tables), ("monsters", monster_tables), ("state", state_tables)]


def _canonical(d):
    return json.dumps(d, sort_keys=True, separators=(",", ":"))


def fingerprint(d):
    return hashlib.sha256(_canonical(d).encode("utf-8")).hexdigest()


def extract(rom):
    """The game's tables from the bytes of a ROM file (with or without a header)."""
    r = Rom(rom)
    from .tips import extract_items              # that module stands on this one
    d = {name: f(r) for name, f in TABLES}
    d["items"] = extract_items(rom, d["maps"]["maps"])
    return json.loads(json.dumps(d))             # the shape it has after the file


def load_data():
    """The tables saved earlier on this computer, or None."""
    try:
        with open(DATA_FILE, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return None
    return d if fingerprint(d) == FINGERPRINT else None


def save_data(d):
    """'' or an error message."""
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(DATA_FILE + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(d, fh, separators=(",", ":"))
        os.replace(DATA_FILE + ".tmp", DATA_FILE)
    except OSError as exc:
        return "Could not save the game's tables (%s)" % exc
    return ""


def read_rom(path):
    """(tables, "") from the player's ROM, saved for the next time; (None, one sentence) when that is not possible."""
    try:
        with open(path, "rb") as fh:
            rom = fh.read(PRG_SIZE + 0x10000)
    except OSError as exc:
        return None, "Could not read that file (%s)" % exc
    other = ("That file is not Dragon Warrior II (USA). Other versions and changed copies keep their tables elsewhere "
             "and are not supported yet")
    try:
        if code_facts(rom):              # first the code, so that the tables of a strange file are not even tried
            return None, other
        d = extract(rom)
    except (ValueError, IndexError, KeyError) as exc:
        return None, "That file is not Dragon Warrior II (USA): %s" % str(exc).strip("'")
    if fingerprint(d) != FINGERPRINT:
        return None, other
    why = save_data(d)
    return (None, why) if why else (d, "")


# --------------------------------------------------------------------------
# FACTS IN THE GAME'S CODE
# --------------------------------------------------------------------------
# What the overlay tells about the rules, with the place in the program where it stands: (bank, CPU address, the
# bytes there, what they mean). code_facts() checks a ROM against the list. Map numbers are the game's own.
CODE_FACTS = [
    (2, 0xA7DC, "1305000D00",
     "In Lianport a ship lies at the pier (x 19, y 5) at every visit, wherever you left yours."),
    (4, 0x80A8, "BD2C83C53290BE",
     "A step starts a battle when a random number 1-255 is not above the rate of the ground (10 grass, 4 sea, 16 "
     "forest, desert and swamp, 25 mountain, 8 dungeon)."),
    (4, 0x81F5, "AD4600F055A531C901D04F", "REPEL and Fairy Water work on the world map only."),
    (4, 0x8242, "AD38064AC5D5F005900360",
     "REPEL and Fairy Water stop a battle only when half of the Prince of Midenhall's attack power is higher than "
     "the attack of the strongest monster in it."),
    (4, 0x8286, "A5D8C912B052A205C90DB001",
     "In the early zones a troop is never bigger than 3 (zones 0-12) or 4 monsters (zones 13-17)."),
    (4, 0x9553, "A9202020A08DDD06C901901ED024A903",
     "In 1 battle of 32 the monsters do not see the party, and in 1 of 32 they strike before it is ready."),
    (4, 0x95A2, "AD6101C94EB029", "Nobody runs away from Atlas, Bazuzu, Zarlox, Hargon or Malroth."),
    (4, 0x95A9, "A531C933D010A516C910D00AA517C90CF017C90DF013ADDD",
     "Nobody runs away from the fight deep in the Sea Cave (map 0x33, x 16, y 12 or 13)."),
    (4, 0x95C4, "A9032020A0F007", "Running away works 2 times out of 3."),
    (4, 0x96C2, "20E49EA000B1B91049A006B1B9186D",
     "Every living hero gets the full experience of the battle; the dead get nothing."),
    (4, 0x97A0, "C904F035",
     "On map 4, the cellar of Midenhall castle, the battle always leaves item 4, the Staff of Thunder."),
    (4, 0x97A4, "AE6101CABD0EBFD0034C6A", "Only the monster that fell last can leave an item."),
    (4, 0x97BC, "A90FD00AA907D006A91FD002A97F",
     "The chance of an item is 1/16, 1/8, 1/32 or 1/128, by the top two bits of its byte."),
    (4, 0x984A, "C933F09DC934F099C935F095C93BF091C93CF08DA90085A4",
     "Only Lottery Tickets, Fairy Water, Wings of the Wyvern and the two herbs are dropped again when the party "
     "has one already."),
    (4, 0x9864, "0EE6062EEC06",
     "When the item is one the party already has, the chest is empty and the gold is doubled."),
    (4, 0x9878, "469A6699469A669920ABC3A532859B205BA0",
     "A battle gives between three quarters and all of the gold its monsters carry."),
    (4, 0x9991, "ADFE05F035859BAD26068599AD2706859A0599F03F205B",
     "Every monster beyond the first adds a tenth to the experience of the battle."),
    (4, 0x99CB, "AD2706C9279013D007AD2606C910900AA90F8D2606A9278D2706",
     "One battle never gives more than 9,999 experience points."),
    (4, 0x9F45, "469C669B20E3A09019A599C902B004A59A",
     "A hero's blow counts his attack minus half of the monster's defense; below 2 it does 0 or 1."),
    (4, 0x9FAD, "A9022020A0A599D00BA9008599859A60A904D0EE",
     "Against strong armor a blow of a monster fails 1 time in 4 or 1 in 2, and otherwise counts a quarter of its "
     "attack."),
    (4, 0x9FD2, "469E669D469E669DA59938E59D", "A quarter is taken off every ordinary blow of a monster."),
    (4, 0x9FFB, "A90F859FA988859BA21020ABC3A532259F18659B859BCAD0F1A59B38",
     "Damage and healing are multiplied by 8 plus sixteen random numbers of 0-15, over 256: about half, hardly "
     "ever under a third or above two thirds."),
    (4, 0xA116, "A9082020A0C904B00F", "A sleeping hero wakes up 1 time out of 2 when his turn comes."),
    (4, 0xA264, "A94920E7A49004A5A8F004A900", "The Falcon Sword strikes twice."),
    (4, 0xA280, "A009B1B5D00160",
     "When the chosen group is gone before the turn comes, the blow or the spell is lost."),
    (4, 0xA290, "A9042020A0F00B20C2A2",
     "Three blows out of four go to the monster of the group with the fewest hit points, the fourth to a random "
     "one."),
    (4, 0xA388, "A5AB85AEA598F004A9FD8598", "A battle ended by SACRIFICE gives neither experience nor gold."),
    (4, 0xA56A, "A5AEC94EB0F0", "SACRIFICE does nothing to Atlas, Bazuzu, Zarlox, Hargon and Malroth."),
    (4, 0xA5E3, "A90885A6A94C20E7A4B012", "The Sword of Destruction lands a critical blow 1 time out of 8."),
    (4, 0xA5EE, "A94085A6", "Without it a blow is critical 1 time out of 64."),
    (4, 0xA600, "A9042020A0F072",
     "The Sword of Destruction, the Gremlin's Armor and the Evil Shield freeze their wearer 1 turn out of 4."),
    (4, 0xA60E, "AD6101C952F00F", "There are no critical blows against Malroth."),
    (4, 0xA649, "A9042020A0D006A90085B085B1A0", "A hero who is surrounded misses 1 blow out of 4."),
    (4, 0xA656, "A000B1B7301AA001B1BB4A4A4A4A85A6A9402020A0A599C5A6B005",
     "An awake monster dodges a blow with its own chance in 64; a sleeping one never."),
    (4, 0xA75A, "2907859BA9072020A0A599C59BA6A5",
     "A spell fails when a number 0-6 is below the monster's resistance 0-7."),
    (4, 0xA7A1, "85994A85A6A599208CAEA5A61865B085B0A5B1690085B160",
     "A critical blow does half the attack plus a random part of the attack, whatever the defense."),
    (4, 0xA8B3, "A908", "A sleeping monster wakes up 1 to 4 times out of 8, by its cleverness (0-3)."),
    (4, 0xAA7F, "A918", "A monster's FIREBAL has power 24: 5 to 18, about 12."),
    (4, 0xAA8B, "A932", "A monster's FIREBANE has power 50: 10 to 39, about 25."),
    (4, 0xAA95, "A982", "A monster's EXPLODET has power 130: 27 to 102, about 65."),
    (4, 0xAD75, "A918", "Weak flames have power 24: 5 to 18, about 12, on every hero."),
    (4, 0xAD84, "A932", "Scorching flames have power 50: 10 to 39, about 25, on every hero."),
    (4, 0xAD8C, "A98C", "Malroth's flames have power 140: 29 to 110, about 70, on every hero."),
    (4, 0xAEB7, "A002B1B9C93CD00446B166B0AD", "Parrying halves the blows and spells of monsters."),
    (4, 0xAF19, "A953", "The Water Flying Cloth halves the damage of spells and breath."),
    (4, 0xAF97, "C958D003", "The Magic Armor takes a quarter off spells, but not off breath."),
    (4, 0xAFE6, "A218", "The Gremlin's Tail makes SLEEP and STOPSPELL work 24 times out of 32 on its wearer."),
    (4, 0xAFEF, "A203", "The Dragon's Bane lets SLEEP and STOPSPELL through 3 times out of 32."),
    (4, 0xAFF3, "A20C", "Without a charm SLEEP and STOPSPELL of monsters work 12 times out of 32."),
    (4, 0xB036, "A905", "A sleeping hero takes a quarter more damage from blows."),
    (4, 0xB1A4, "AD36064A",
     "A monster runs away only when half of the Prince of Midenhall's strength reaches its attack (those of "
     "cleverness 0 run anyway)."),
    (4, 0xB6B9, "46994699", "A monster starts with three quarters to all of its highest hit points."),
    (4, 0xB790, "4A859920ABC3A53265999002A9FF9DD206",
     "The order of a round: half of the agility plus a random 0-255, the highest first."),
    (6, 0x8135, "A90385CA", "The quest for the Prince of Cannock is over when he joins."),
    (6, 0x85A3, "A902", "A House of Healing cures poison for 2 gold a level."),
    (6, 0x85FA, "A964", "A House of Healing lifts a curse for 100 gold a level."),
    (6, 0x8648, "A914", "A House of Healing brings a hero back for 20 gold a level."),
    (6, 0x8664, "A901993B06", "A hero brought back there has 1 HP."),
    (6, 0x8C47, "A9FE8546", "The Repel spell starts the count at 254."),
    (6, 0x8D06, "9008A9FF8D24068D2506", "The party can carry 65,535 gold at most."),
    (6, 0x8F39, "4E25066E2406", "When the whole party dies, half of the gold is lost."),
    (6, 0x90B3, "A5CFD008A9AE", "The ship owner lets nobody pass before the Gremlins are beaten."),
    (6, 0x90DE, "A92A9D0006", "The treasure merchant takes the Tresures and gives the Echoing Flute."),
    (6, 0x9197, "A598F006C9FCF044", "The Moon Crest is handed over by the king after the fight: talk to him again."),
    (6, 0x91A1, "AD12012904D04C", "The King of Osterfair offers his fight until the Moon Crest is yours."),
    (6, 0x92A1, "A9028597A913",
     "Don Mahone gives the Water Flying Cloth to the princess only, so she needs a free slot."),
    (6, 0x92FE, "A5CED022A93A",
     "Roge Fastfinger gives the Watergate Key, and gives it again if it is lost while the gate is closed."),
    (6, 0x93E1, "A9048548",
     "Talking to someone who can save already moves the waking place there, whatever you answer."),
    (6, 0x9677, "A9FF8546", "Fairy Water starts the count at 255."),
    (6, 0x9694, "A516C971902FC977B02BA517C9C69025C9C9B021",
     "The Eye of Malroth opens the Cave to Rhone when used on the world map at x 113 to 118, y 198 to 200."),
    (6, 0x96B3, "C916D0122026CD0D04",
     "Used in Hargon's Castle 1F at x 13, y 4, the Eye of Malroth takes the party up to 2F."),
    (6, 0x9702, "A597A64920D4C4", "The Mirror of Ra is used up when it turns the dog back into the princess."),
    (6, 0x972A, "A9848D5106", "The princess joins the moment the mirror is used next to the dog."),
    (6, 0x978D, "A531C912D04A2026CD0204",
     "The Watergate Key works in one place only: x 2, y 4 in the watergate house (map 0x12)."),
    (6, 0x97A1, "A597859CA93A20B6C4", "The Watergate Key is used up by opening the gate; the other keys are not."),
    (6, 0x98DC, "A516C9B1901EC9BAB01AA517C9A29014C9ADB010",
     "The Moon Fragment works on the world map at x 177 to 185, y 162 to 172, around the Sea Cave."),
    (6, 0x98F8, "A9018DF805", "The Moon Fragment lowers the shoals around the Sea Cave; it is kept."),
    (6, 0x9933, "A58E3024A531D020202EFA30",
     "The Charm of Rubiss works only in the false Midenhall that Hargon's Castle shows at first (map 0)."),
    (6, 0x9975, "B98F992D1201D00B", "The Echoing Flute echoes only where a crest is still to be found."),
    (6, 0x9B45, "A531C968D01EA92C",
     "Dew's Yarn is found on the third floor of the northern Dragon's Horn, on any tile."),
    (6, 0x9B60, "A5322903D017", "Each search there finds Dew's Yarn with a chance of one in four."),
    (6, 0x9B96, "A531C951D007A5D03003",
     "That empty chest starts the fight every time, whether or not the old wizard was followed."),
    (6, 0x9BA6, "A95B2069A3C908B00B",
     "A trapped chest does nothing while the Prince of Midenhall wears the Armor of Erdrick."),
    (6, 0x9BC1, "A532302D", "Half of the trapped chests poison the opener, the other half take half of his HP."),
    (6, 0x9D86, "C925D009A92A2069A3106D",
     "The sunken Tresures cannot be found while the party has the Echoing Flute."),
    (6, 0x9D93, "C92BD009AD51062904D060", "The Mirror of Ra cannot be found after the princess has joined."),
    (6, 0x9DA4, "A517C904D009AD7C05C912D03D",
     "In Zahan the Golden Key lies at one of two spots; which one depends on where the dog went."),
    (6, 0x9DC8, "D10CF008C8C012D0F7", "Eighteen things are unique: they are not found while the party has them."),
    (6, 0x9DD8, "2060A31021",
     "For a unique thing the game only looks through the bags of the party: one that was thrown away can be found "
     "again in its old place."),
    (6, 0xA07C, "A5471008C004D011A9078547",
     "Stepguard covers striped floor and barriers only, not swamp or lava, and it is spent when you step off them."),
    (6, 0xA09E, "AD5A018D5B01AD59018D5A01A53B8D5901",
     "The Prince of Midenhall is hurt by the tile just stepped on, the Prince of Cannock by the one before it, the "
     "Princess by the one before that; this stays so when somebody in front of them has fallen."),
    (6, 0xA0DA, "C646C646", "Repel and Fairy Water run down with every step, 127 and 128 steps in all."),
    (6, 0xA0DE, "EEFB05ADFB052903", "Poison costs 1 HP on every fourth step, outside towns and castles."),
    (6, 0xA0E8, "A51FC901F020", "Poison does nothing in towns, castles and shrines."),
    (6, 0xA100, "A90120C7A1", "Each bite of the poison takes 1 HP."),
    (6, 0xA123, "C970D004A902", "A step on poison swamp costs 2 HP."),
    (6, 0xA12B, "C9A0D00EA531C92E901EC934B01AA901", "A step on the lava of the Sea Cave costs 1 HP."),
    (6, 0xA13D, "C980D007207CA0A90F", "A step on the blue striped floor costs 15 HP."),
    (6, 0xA148, "C990D007207CA0A91E", "A step on the yellow barrier costs 30 HP."),
    (6, 0xA16A, "A95B20B5A1B030", "Whoever wears the Armor of Erdrick takes no damage from any floor."),
    (6, 0xA171, "A5CCC90AB007A95320B5A1B023",
     "The Water Flying Cloth, when worn, stops swamps and lava, but not barriers."),
    (6, 0xA1F5, "A904992D06", "Death in the field clears poison; the hero stays in the party at 0 HP."),
    (6, 0xA2AA, "291FC91FF001", "Rubiss answers only those who have all five crests."),
    (6, 0xA2B1, "A9272069A3C9FFD0F6", "She gives her Charm again when it has been lost."),
    (6, 0xABCC, "AD0170F002A90385CD",
     "He finishes the cloth only when a saved game is loaded: save, reset and go on."),
    (6, 0xBC8D, "A517C907", "After Hargon, Malroth comes when the party walks down from the altar."),
    (6, 0xBD41, "A9848D2D068D3F068D5106", "After Malroth all three heroes are alive again with full HP and MP."),
    (6, 0xBEF8, "A531C917D011A5D03007AD6105C9FFF01A",
     "On Hargon's Castle 7F, Outside fails between Hargon's death and Malroth's."),
    (6, 0xBF1B, "D982BFB0058810F8",
     "Outside works on all maps of a dungeon and leads to the dungeon's door."),
    (6, 0xBF3A, "A531F01FC92BB01BC917F017C918F013",
     "Return (and the Wing of the Wyvern) fails in the false Midenhall, in every cave and tower, on Hargon's "
     "Castle 7F and in Charlock's last cellar (map 0x18)."),
    (6, 0xBF4D, "A5480AA8B9A9BF850CB9AABF850D", "Return goes to the place where you last saved."),
    (6, 0xBF5F, "A5CF290385CF",
     "Return, a wing, a wipe or loading brings the ship to the harbour near the last saving place."),
    (6, 0xBF69, "B974BF85D2B975BF85D3",
     "Return takes the ship along: it has a place near each of the seven save points."),
    (15, 0xC6CF, "AD7070D019", "A quest that was never saved in the game starts again from the opening story."),
    (15, 0xC7B3, "A5480A0AA8B9EFC7", "You wake up where you last saved or asked to save."),
    (15, 0xC882, "A5D01015", "Once Malroth is beaten, floors and poison do no more harm."),
    (15, 0xC8AF, "D970C8D02FA5164AD971C8",
     "Atlas, Bazuzu and Zarlox stand on fixed squares of two by two tiles."),
    (15, 0xC8D4, "A598C9FCF012A5D10DFD0585D1",
     "Atlas, Bazuzu and Zarlox stay dead until the game is reset; fleeing does not count."),
    (15, 0xC99F, "A90185CF", "Beating the two Gremlins of Lianport is remembered in the save."),
    (15, 0xCC3B, "A598C9FCF01BAD12012902",
     "The four Gremlins at the empty chest of the Lighthouse give the Stars Crest; fleeing from them does not "
     "count."),
    (15, 0xCE06, "A5CAC902B0EA",
     "The Prince of Cannock sits in the Leftwyne inn as soon as the old man at the Spring of Bravery has been "
     "asked; going back to Midenhall is not needed."),
    (15, 0xCE12, "C90FD005A9008598", "Leaving Osterfair before that talk throws the victory away."),
    (15, 0xCFB6, "C91890F5C91BB0F1", "In towns and castles every door has its own key: silver, gold or jailor's."),
    (15, 0xCFC4, "A5C9186918C50C", "In towns and castles each kind of door opens with its own key only."),
    (15, 0xCFFE, "C902B0ADA50CC91890A7C91CB0A3",
     "In caves and towers the Silver Key and the Golden Key both open every door; the Jailor's Key opens none."),
    (15, 0xD0B8, "C010D0F2",
     "The game remembers eight opened chests; a ninth cannot be opened before the party has been on the world map."),
    (15, 0xD244, "A9018DF905", "The Eye of Malroth opens the cave to Rhone. The save does not remember it."),
    (15, 0xD279, "A9848D2D06", "After that only the Prince of Midenhall is alive again."),
    (15, 0xD2C4, "A548C905D00EA9848D2D068D3F068D5106207BC7",
     "If the Rhone Shrine was the last saving place, all three are alive again with full HP and MP."),
    (15, 0xD38E, "A53B29F0C940D0034C29D4C9A0",
     "Aboard the ship, only water keeps you sailing; stepping on any other free ground puts the party ashore and "
     "leaves the ship behind."),
    (15, 0xD399, "C9A0B077", "Aboard the ship, ground numbered 10 or higher (mountains, shoals) cannot be entered."),
    (15, 0xD3CF, "A53B29F0C940D021A531C901F004C90BD033",
     "On foot, water can be entered only on the world map or in Lianport, and only on the tile where a ship lies."),
    (15, 0xD400, "A531C92CF00EC92DF00AC940F006",
     "Cave water stops the party only in the Lake Cave and the Spring of Bravery; the same ground number elsewhere "
     "can be walked on."),
    (15, 0xD49C, "A90605CF85CF", "The ship is yours when you first step aboard."),
    (15, 0xD4B1, "A531C90BD01BA516C919D015A517C901",
     "In Lianport the ship leaves the harbor over the tile at x 25, y 1."),
    (15, 0xD587, "A96E2069A3", "A fall looks for a worn Cloak of Wind in the party's packs."),
    (15, 0xD5A0, "460EF012A5101865128512",
     "With the cloak worn, a fall carries one tile further for every two floors of height: 3 tiles in all from the "
     "top floors of the Dragon's Horn South, 4 from the North."),
    (15, 0xD5E9, "A531C965B0F9C9619027",
     "The open shafts on floors 2 to 5 of the Dragon's Horn South (maps 0x61 to 0x64) drop the party to the ground "
     "floor at the same x and y."),
    (15, 0xD625, "A50CC905D0BDA53138E938",
     "A pit in the Cave to Rhone is the top right quarter of a two by two floor block; it looks like the floor "
     "around it."),
    (15, 0xD631, "BDB2D6855ABDBAD62083D67DCAD6855B",
     "Where a pit leads stands in a table for the maps 0x38 to 0x3F; the landing place is drawn at random."),
    (15, 0xD69B, "384950586066",
     "Only these dungeon maps are left on foot over their edge: 0x38, 0x49, 0x50, 0x58, 0x60 and 0x66. Over the "
     "edge of any other cave or tower map the party falls."),
    (15, 0xD6A1, "00FF01000001FF00",
     "A fall lands one tile from the dungeon's door, on the side you stepped off (up, right, down, left)."),
    (15, 0xDFCC, "A5D0F019A512C95E9013C960B00FA513C9A49009C9A6B005A902",
     "Once the Malroth flag is set, Hargon's Castle is plain sand on the world map (x 94-95, y 164-165)."),
    (15, 0xDFE9, "A5CEF013A512C944D00DA513C9869007C989B003",
     "With the watergate open, the world tiles x 68, y 134 to 136 are water and the ship can pass."),
    (15, 0xE000, "ADF905D010A512C973D00AA513C9C5D004A905",
     "Until then the mouth of the Cave to Rhone (x 115, y 197) is a mountain."),
    (15, 0xE13C, "ADF805F01EA512C9B29018C9B9B014A513C9A3900EC9ACB00A",
     "Once the Moon Fragment has been used, the shoals at x 178 to 184, y 163 to 171 count as water."),
    (15, 0xE425, "D004A9FFD007",
     "On entering the false Midenhall the game stores bags, gold, HP, MP and status, and puts them back "
     "afterwards: nothing found, bought or lost there stays."),
    (15, 0xE448, "A531C901D00320A2E5",
     "The list of opened chests and doors is wiped when the world map is loaded, so ordinary chests are full again "
     "on the next visit."),
    (15, 0xE540, "A5CF2906C902D020A5D28DD405A5D38DD505",
     "If you land inside Lianport and leave the town on foot, the ship is no longer outside the town: sail out of "
     "the harbor, or take the ship at the pier again."),
]


def code_facts(rom):
    """The entries of CODE_FACTS a ROM does not agree with ([] for the supported one)."""
    from .tips import CODE_FACTS as MORE
    r = Rom(rom)
    return [(b, a, what) for b, a, hx, what in CODE_FACTS + MORE if r.at(b, a, len(hx) // 2) != bytes.fromhex(hx)]


if __name__ == "__main__":       # after a change of the tables: the fingerprint of what comes out of a ROM now
    import sys
    with open(sys.argv[1], "rb") as _fh:
        _rom = _fh.read()
    print(fingerprint(extract(_rom)), "facts that do not agree:", code_facts(_rom))
