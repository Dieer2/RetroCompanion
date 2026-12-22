"""Helpers for NES plugins: the console's colours and its 8 x 8 tiles.

Nothing here comes from a game: RGB is the NES picture unit's 64 colours as emulators commonly show
them (the 2C02 palette of the FCEUX family), and tile() decodes the hardware's 2-bit tile format.
A plugin reads the game's own tile numbers and palette bytes from the player's ROM.
"""

RGB = (
    "#7c7c7c", "#0000fc", "#0000bc", "#4428bc", "#940084", "#a80020", "#a81000", "#881400",
    "#503000", "#007800", "#006800", "#005800", "#004058", "#000000", "#000000", "#000000",
    "#bcbcbc", "#0078f8", "#0058f8", "#6844fc", "#d800cc", "#e40058", "#f83800", "#e45c10",
    "#ac7c00", "#00b800", "#00a800", "#00a844", "#008888", "#000000", "#000000", "#000000",
    "#f8f8f8", "#3cbcfc", "#6888fc", "#9878f8", "#f878f8", "#f85898", "#f87858", "#fca044",
    "#f8b800", "#b8f818", "#58d854", "#58f898", "#00e8d8", "#787878", "#000000", "#000000",
    "#fcfcfc", "#a4e4fc", "#b8b8f8", "#d8b8f8", "#f8b8f8", "#f8a4c0", "#f0d0b0", "#fce0a8",
    "#f8d878", "#d8f878", "#b8f8b8", "#b8f8d8", "#00fcfc", "#f8d8f8", "#000000", "#000000",
)


def split(rom, prg_size):
    """(PRG, CHR) of a ROM file, with or without its 16-byte iNES header."""
    if rom[:4] == b"NES\x1a":
        rom = rom[16:]
    return rom[:prg_size], rom[prg_size:]


def tile(chr_data, n):
    """One 8 x 8 tile as 8 rows of colour numbers 0-3 (0 is see-through in a sprite)."""
    b = chr_data[n * 16:n * 16 + 16]
    if len(b) < 16:
        raise ValueError("tile %d is outside the graphics" % n)
    return [[((b[y] >> (7 - x)) & 1) | (((b[y + 8] >> (7 - x)) & 1) << 1) for x in range(8)] for y in range(8)]


def metasprite(chr_data, base, parts, palettes, bg="#000000"):
    """A 16 x 16 figure from four sprites, given as (tile number, attribute byte) in the order top left,
    top right, bottom left, bottom right. The attribute byte picks one of the four palettes (low two bits)
    and mirrors the tile (bit 6 across, bit 7 upside down). Returns dict(rows, palette)."""
    grid = [["." for _ in range(16)] for _ in range(16)]
    pal = {".": bg}
    for k, (num, attr) in enumerate(parts):
        t = tile(chr_data, base + num)
        if attr & 0x40:
            t = [row[::-1] for row in t]
        if attr & 0x80:
            t = t[::-1]
        p = attr & 3
        ox, oy = (k % 2) * 8, (k // 2) * 8
        for y in range(8):
            for x in range(8):
                c = t[y][x]
                if c:
                    ch = "abcdefghijkl"[p * 3 + c - 1]
                    grid[oy + y][ox + x] = ch
                    pal[ch] = RGB[palettes[p][c - 1] & 0x3F]
    return {"rows": ["".join(r) for r in grid], "palette": pal}


def sheet(pictures, cols, cell, bg):
    """Pictures (dicts of rows and palette, any size up to cell) in a grid, each centred across and
    standing on the bottom of its cell. Returns dict(rows, palette)."""
    n = len(pictures)
    nrows = (n + cols - 1) // cols
    grid = [[bg] * (cols * cell) for _ in range(nrows * cell)]
    for k, pic in enumerate(pictures):
        h, w = len(pic["rows"]), len(pic["rows"][0])
        ox = (k % cols) * cell + (cell - w) // 2
        oy = (k // cols) * cell + cell - h
        for y, row in enumerate(pic["rows"]):
            for x, ch in enumerate(row):
                if ch != ".":
                    grid[oy + y][ox + x] = pic["palette"][ch]
    keys, pal, rows = {}, {}, []
    for line in grid:
        out = []
        for c in line:
            if c not in keys:
                keys[c] = chr(0x41 + len(keys)) if len(keys) < 26 else chr(0x100 + len(keys))
                pal[keys[c]] = c
            out.append(keys[c])
        rows.append("".join(out))
    return {"rows": rows, "palette": pal}


def sprites(chr_data, base, parts, palettes, bg="#000000", pad=2, square=True):
    """A figure made of loose 8 x 8 sprites: parts are (tile number, x, y, attribute byte) in pixels,
    any origin, in the console's order (where two overlap, the earlier one shows). Returns figure()'s dict."""
    px = {}
    for num, x, y, attr in parts:
        t = tile(chr_data, base + num)
        if attr & 0x40:
            t = [row[::-1] for row in t]
        if attr & 0x80:
            t = t[::-1]
        p = attr & 3
        for yy in range(8):
            for xx in range(8):
                c = t[yy][xx]
                if c and (x + xx, y + yy) not in px:      # as on the console: the earlier sprite is in front
                    px[(x + xx, y + yy)] = palettes[p][c - 1] & 0x3F
    return figure(px, bg, pad, square)


def figure(px, bg="#000000", pad=2, square=True):
    """Pixels {(x, y): NES colour} as dict(rows, palette), cropped to the figure with pad pixels round it and,
    when square, centred across and standing on the bottom of a square. None without any pixel."""
    if not px:
        return None
    x0, x1 = min(k[0] for k in px), max(k[0] for k in px)
    y0, y1 = min(k[1] for k in px), max(k[1] for k in px)
    w, h = x1 - x0 + 1 + 2 * pad, y1 - y0 + 1 + 2 * pad
    ox, oy = x0 - pad, y0 - pad
    if square:
        side = max(w, h)
        ox -= (side - w) // 2
        oy -= side - h
        w = h = side
    if all(RGB[c] == bg for c in px.values()):
        bg = RGB[0x00]                  # a figure all in the background colour (a black silhouette): grey behind it
    keys, pal = {}, {".": bg}
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            c = px.get((x + ox, y + oy))
            if c is None:
                row.append(".")
                continue
            if c not in keys:
                keys[c] = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"[len(keys)]
                pal[keys[c]] = RGB[c]
            row.append(keys[c])
        rows.append("".join(row))
    return {"rows": rows, "palette": pal}


def blocks(chr_data, base, table, palettes, back):
    """The 16 x 16 squares a map is drawn with, side by side as one picture. table: {character: (four tile
    numbers in the order top left, top right, bottom left, bottom right, palette 0-3)}. Returns dict(chars,
    rows, palette): 16 rows, each square in the order of chars. companion/web/tiles.js draws from it."""
    chars = sorted(table)
    keys, pal, grid = {}, {}, [[] for _ in range(16)]
    for ch in chars:
        nums, p = table[ch]
        quarters = [tile(chr_data, base + n) for n in nums]
        for y in range(16):
            for q in (0, 1):
                for c in quarters[(y >> 3) * 2 + q][y & 7]:
                    rgb = RGB[(palettes[p & 3][c - 1] if c else back) & 0x3F]
                    if rgb not in keys:
                        keys[rgb] = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"[len(keys)]
                        pal[keys[rgb]] = rgb
                    grid[y].append(keys[rgb])
    return {"chars": "".join(chars), "rows": ["".join(r) for r in grid], "palette": pal}
