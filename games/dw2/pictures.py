# -*- coding: utf-8 -*-
"""The pictures of Dragon Warrior II, read from the player's own ROM: the monsters (profile pictures) and the squares
the maps are drawn with.

    extract(rom_bytes)      {"m1": {"rows", "palette"}, ... "m82"} in the order of the game's monster numbers, and
                            "_tiles": {key: nes.blocks()}, "_map_tiles": {map: key}, "_coast": what coast() needs
    load() / save(path)     the pictures saved on this computer / read them from the ROM file and save them

Nothing of the graphics is in this file, only how the game keeps them. Read from its loader (bank 4 $87E0-$8A9B,
$8C80-$8E08), 2026-12-21. Bank 4 $90FC has five bytes for each monster: the number of tiles, a pointer into bank 1
(the packed picture) and one into bank 4 (the colours: low half of the first byte = palettes for sprites, high half =
for the background, then three colours for each). A packed tile is
    one or more places   bit 7 last one, bit 6 background (else sprite), bits 5-4 palette, bits 2-1 upside down and
                         mirrored; then x, y in pixels for a sprite, or one byte YYYXXXX in tiles for the background
    its 16 bytes         as they are, or, with bit 3 of the last place, a mask of 16 bits: 1 = the byte follows,
                         0 = the fill byte (which comes before the mask when bit 0 is set, else it is 0)
A big monster is background tiles with sprites on top for more colours.

The squares of the maps (read 2026-12-22, bank 0 $8015-$80E4 and bank 15 $DF4A, $E27A, $E01F): bank 15 $DEBD points to
five bytes for each square, four tiles and the palette in the low two bits of the fifth. Their graphics come from bank 0
by the table at $8161 (from, to, place in the picture memory), one row for each kind of map; caves and towers then
replace some of them, by the bits of a byte for each map at $81C1. The colours are 13 bytes at bank 3 $BC91 plus the
last byte of the map's header. Along a coast the game picks the square of the sea by its neighbours."""
import json
import os

from ..nes import blocks, figure
from . import data

FILE = os.path.join(data.DATA_DIR, "dragon_warrior_2_faces.json")
VERSION = 2                     # raise it when the pictures change: the saved ones are read from the ROM again
INDEX = (4, 0x90FC)
BACK_Y = (10 * 8) - 0x18        # the background part starts at tile row 10, a sprite's y counts from line 0x18


def _bits(b):
    return int("{:08b}".format(b)[::-1], 2)


def monster(rom, mid):
    """One monster's pixels: {(x, y): NES colour}. The first tile to colour a pixel keeps it, sprites before
    the background, as on the console."""
    at = INDEX[1] + 5 * mid
    count, p, colours = rom.byte(4, at), rom.word(4, at + 1), rom.word(4, at + 3)
    size = rom.byte(4, colours)
    n_sprite, n_back = size & 15, size >> 4
    pal = [rom.at(4, colours + 1 + 3 * i, 3) for i in range(n_sprite + n_back)]
    layers = {False: {}, True: {}}                       # by "is background"
    for _ in range(count):
        places = []
        while True:
            e = rom.byte(1, p)
            if e & 0x40:
                b = rom.byte(1, p + 1)
                places.append((e, (b & 15) * 8, (b >> 4 & 7) * 8 + BACK_Y))
                p += 2
            else:
                places.append((e, rom.byte(1, p + 1), rom.byte(1, p + 2)))
                p += 3
            if e & 0x80:
                break
        if e & 0x08:
            fill = 0
            if e & 0x01:
                fill = rom.byte(1, p)
                p += 1
            mask = rom.byte(1, p + 1) << 8 | rom.byte(1, p)
            p += 2
            tile = []
            for k in range(15, -1, -1):
                if mask >> k & 1:
                    tile.append(rom.byte(1, p))
                    p += 1
                else:
                    tile.append(fill)
        else:
            tile = list(rom.at(1, p, 16))
            p += 16
        for e, x, y in places:
            back = bool(e & 0x40)
            lo, hi = tile[:8], tile[8:]
            if e & 0x02:
                lo, hi = [_bits(b) for b in lo], [_bits(b) for b in hi]
            if e & 0x04:
                lo, hi = lo[::-1], hi[::-1]
            colour = pal[(e >> 4 & 3) + (n_sprite if back else 0)]
            for yy in range(8):
                for xx in range(8):
                    c = (lo[yy] >> (7 - xx) & 1) | (hi[yy] >> (7 - xx) & 1) << 1
                    if c:
                        layers[back].setdefault((x + xx, y + yy), colour[c - 1] & 0x3F)
    return {**layers[True], **layers[False]}


LOADS = (0, 0x8161)             # six bytes each: first byte, last byte, place in the picture memory
EXTRAS = (0, 0x81C1)            # a byte for each map from the first cave on: bit 7 = row 7 of LOADS, bit 6 = row 8 ...
REPEATS = {10: 16, 11: 16, 12: 2}
COLOURS = (3, 0xBC91)
COAST = (15, 0xE08C)            # by the neighbours that are land: 16 cases, then dx, dy and the square of 8 of them


def _load(rom, chr_ram, row, times=1):
    a, b, to = (rom.word(LOADS[0], LOADS[1] + 6 * row + k) for k in (0, 2, 4))
    if not 0 <= b - a < 0x1000:
        raise ValueError("no graphics where they should be")
    for k in range(times):
        chr_ram[to + 16 * k:to + 16 * k + b - a + 1] = rom.at(LOADS[0], a, b - a + 1)


def tiles(rom):
    """({key: the squares}, {map: key}): a set of squares for every mixture of graphics and colours."""
    sets, by_map = {}, {}
    for m in range(data.PROLOGUE + 1):
        if m in data.UNUSED:
            continue
        s = data.tile_set(m)
        colours = rom.byte(data.HEADERS[0], data.HEADERS[1] + 8 * (m if m != data.PROLOGUE else 9) + 7)
        extra = rom.byte(EXTRAS[0], EXTRAS[1] + m - data.FIRST_CAVE) if data.FIRST_CAVE <= m < data.PROLOGUE else 0
        key = "%d-%d-%d" % (s, colours, extra)
        by_map[str(m)] = key
        if key in sets:
            continue
        chr_ram = bytearray(0x2000)
        _load(rom, chr_ram, s)
        for k in range(7):
            if extra << k & 0x80:
                _load(rom, chr_ram, 7 + k, REPEATS.get(7 + k, 1))
        c = rom.at(COLOURS[0], COLOURS[1] + colours, 13)
        at = rom.word(15, data.TILE_DEFS + 2 * s)
        table = {}
        for t, ch in enumerate(data.DIGITS):
            d = rom.at(2, at + 5 * t, 5)
            table[ch] = (tuple(d[:4]), d[4] & 3)
        sets[key] = blocks(bytes(chr_ram), 0, table, [c[1:4], c[4:7], c[7:10], c[10:13]], c[0])
    return sets, by_map


def coast(world, table):
    """The rows of the world map with the squares of the sea along the coasts, as the game chooses them."""
    case, dx, dy, tile = table[:16], table[16:24], table[24:32], table[32:40]
    sea = [[c in "49d" for c in row] for row in world]
    out = []
    for y, row in enumerate(world):
        up, here, down, new = sea[y - 1], sea[y], sea[(y + 1) % 256], []
        for x, c in enumerate(row):
            if c == "4":
                land = (not up[x]) | (not here[(x + 1) % 256]) << 1 | (not down[x]) << 2 | (not here[x - 1]) << 3
                k = case[land]
                if k < 8 and world[(y + _step(dy[k])) % 256][(x + _step(dx[k])) % 256] == "4":
                    c = data.DIGITS[tile[k]]
            new.append(c)
        out.append("".join(new))
    return out


def _step(b):
    return b - 256 if b > 127 else b


def extract(rom_bytes):
    rom = data.Rom(rom_bytes)
    out = {"m%d" % i: figure(monster(rom, i)) for i in range(1, data.MONSTERS + 1)}
    out["_tiles"], out["_map_tiles"] = tiles(rom)
    out["_coast"] = list(rom.at(COAST[0], COAST[1], 40))
    return out


def load():
    """The saved pictures, or None when there are none or they are from an older version."""
    try:
        with open(FILE, encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        return None
    return d if d.get("_v") == VERSION else None


def save(path):
    """Reads them from the ROM file and saves them; the pictures, or None. Missing pictures never stop the rest."""
    try:
        with open(path, "rb") as fh:
            d = dict(extract(fh.read(data.PRG_SIZE + 0x10000)), _v=VERSION)
        os.makedirs(data.DATA_DIR, exist_ok=True)
        with open(FILE + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(d, fh, separators=(",", ":"))
        os.replace(FILE + ".tmp", FILE)
    except (OSError, ValueError, IndexError):
        return None
    return d
