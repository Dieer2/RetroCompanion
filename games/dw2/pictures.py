# -*- coding: utf-8 -*-
"""The monsters of Dragon Warrior II as pictures, read from the player's own ROM (profile pictures).

    extract(rom_bytes)      {"m1": {"rows", "palette"}, ... "m82"} in the order of the game's monster numbers
    load() / save(path)     the pictures saved on this computer / read them from the ROM file and save them

Nothing of the graphics is in this file, only how the game keeps them. Read from its loader (bank 4 $87E0-$8A9B,
$8C80-$8E08), 2026-12-21. Bank 4 $90FC has five bytes for each monster: the number of tiles, a pointer into bank 1
(the packed picture) and one into bank 4 (the colours: low half of the first byte = palettes for sprites, high half =
for the background, then three colours for each). A packed tile is
    one or more places   bit 7 last one, bit 6 background (else sprite), bits 5-4 palette, bits 2-1 upside down and
                         mirrored; then x, y in pixels for a sprite, or one byte YYYXXXX in tiles for the background
    its 16 bytes         as they are, or, with bit 3 of the last place, a mask of 16 bits: 1 = the byte follows,
                         0 = the fill byte (which comes before the mask when bit 0 is set, else it is 0)
A big monster is background tiles with sprites on top for more colours."""
import json
import os

from ..nes import figure
from . import data

FILE = os.path.join(data.DATA_DIR, "dragon_warrior_2_faces.json")
VERSION = 1                     # raise it when the pictures change: the saved ones are read from the ROM again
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


def extract(rom_bytes):
    rom = data.Rom(rom_bytes)
    return {"m%d" % i: figure(monster(rom, i)) for i in range(1, data.MONSTERS + 1)}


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
