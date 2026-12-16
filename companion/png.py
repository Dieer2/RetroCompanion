"""Just enough PNG for the program's own needs: read, shrink and write 8-bit pictures.

A picture is (width, height, pixels) with three bytes (red, green, blue) per pixel. Standard
library only; interlaced and 16-bit files are refused."""
import struct
import zlib

MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_PIXELS = 12 * 1000 * 1000


def read(data):
    if data[:8] != MAGIC:
        raise ValueError("not a PNG picture")
    pos, idat, pal, head = 8, [], None, None
    while pos + 8 <= len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            pal = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    if head is None:
        raise ValueError("a damaged PNG picture")
    w, h, depth, color, _, _, lace = head
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color)
    if depth != 8 or lace or bpp is None or not 0 < w * h <= MAX_PIXELS or (color == 3 and not pal):
        raise ValueError("a kind of PNG this program does not read")
    stride = w * bpp
    raw = zlib.decompressobj().decompress(b"".join(idat), (stride + 1) * h)
    if len(raw) < (stride + 1) * h:
        raise ValueError("a damaged PNG picture")
    out, prev = bytearray(), bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, prev))
        elif f == 3:
            for i in range(stride):
                line[i] = (line[i] + (((line[i - bpp] if i >= bpp else 0) + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else (b if pb <= pc else c))) & 255
        elif f:
            raise ValueError("a damaged PNG picture")
        prev = line
        if color == 2:
            out += line
        elif color == 6:
            row = bytearray(w * 3)
            row[0::3], row[1::3], row[2::3] = line[0::4], line[1::4], line[2::4]
            out += row
        else:
            grey = line[0::2] if color == 4 else line
            row = bytearray(w * 3)
            if color == 3:
                table = [bytes(pal[k::3]).ljust(256, b"\0") for k in range(3)]
                row[0::3], row[1::3], row[2::3] = (grey.translate(t) for t in table)
            else:
                row[0::3] = row[1::3] = row[2::3] = grey
            out += row
    return w, h, bytes(out)


def shrink(pic, width):
    """The picture scaled down to `width`, every new pixel the mean of the ones it covers."""
    w, h, px = pic
    if width >= w:
        return pic
    height = max(1, int(round(h * width / float(w))))
    xs = [(x * w // width, max(x * w // width + 1, (x + 1) * w // width)) for x in range(width)]
    out = bytearray()
    for y in range(height):
        y0 = y * h // height
        rows = [px[r * w * 3:(r + 1) * w * 3] for r in range(y0, max(y0 + 1, (y + 1) * h // height))]
        for x0, x1 in xs:
            n = (x1 - x0) * len(rows)
            for c in range(3):
                out.append(sum(sum(r[x0 * 3 + c:x1 * 3:3]) for r in rows) // n)
    return width, height, bytes(out)


def write(pic):
    w, h, px = pic
    chunk = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    raw = b"".join(b"\0" + px[y * w * 3:(y + 1) * w * 3] for y in range(h))
    return (MAGIC + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))
