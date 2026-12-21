"""A picture of a game's progress to post anywhere: 1200 x 630 pixels, drawn with the Windows
drawing functions straight into memory (no window, nothing to install), saved as a PNG or put on
the clipboard. Nothing is sent anywhere: the player posts it, or does not.

Other systems have no such drawing library at hand, so there available() is False and the
button is not shown."""
import struct
import sys

from . import png
from . import theme as T

W, H = 1200, 630


def available():
    return sys.platform == "win32"


def _rgb(c):
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


class Sheet:
    """A drawing surface: 32-bit pixels (blue, green, red, unused), top row first."""

    def __init__(self, w=W, h=H, bg="#161513"):
        import ctypes
        from ctypes import wintypes as wt
        self.ct, self.wt, self.w, self.h = ctypes, wt, w, h
        g = self.g = ctypes.WinDLL("gdi32")
        P, I = ctypes.c_void_p, ctypes.c_int
        for name, res, args in (
                ("CreateCompatibleDC", P, (P,)), ("CreateDIBSection", P, (P, P, wt.UINT, P, P, wt.DWORD)),
                ("SelectObject", P, (P, P)), ("DeleteObject", I, (P,)), ("DeleteDC", I, (P,)),
                ("CreateFontW", P, (I,) * 5 + (wt.DWORD,) * 8 + (wt.LPCWSTR,)), ("SetTextColor", wt.DWORD, (P, wt.DWORD)),
                ("SetBkMode", I, (P, I)), ("TextOutW", I, (P, I, I, wt.LPCWSTR, I)),
                ("GetTextExtentPoint32W", I, (P, wt.LPCWSTR, I, P)), ("GdiFlush", I, ()),
                ("ExtCreatePen", P, (wt.DWORD, wt.DWORD, P, wt.DWORD, P)), ("Polyline", I, (P, P, I))):
            f = getattr(g, name)
            f.restype, f.argtypes = res, args
        head = struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        bits = P()
        self.dc = g.CreateCompatibleDC(None)
        self.bmp = g.CreateDIBSection(self.dc, head, 0, ctypes.byref(bits), None, 0)
        if not self.dc or not self.bmp:
            raise OSError("Windows did not give a drawing surface")
        self.old = g.SelectObject(self.dc, self.bmp)
        self.px = (ctypes.c_ubyte * (w * h * 4)).from_address(bits.value)
        g.SetBkMode(self.dc, 1)
        self.box(0, 0, w, h, bg)

    def box(self, x, y, w, h, color):
        """A filled rectangle."""
        r, gr, b = _rgb(color)
        x, y, x1, y1 = max(0, int(x)), max(0, int(y)), min(self.w, int(x + w)), min(self.h, int(y + h))
        if x1 <= x or y1 <= y:
            return
        self.g.GdiFlush()
        line = bytes((b, gr, r, 0)) * (x1 - x)
        for yy in range(y, y1):
            o = (yy * self.w + x) * 4
            self.px[o:o + len(line)] = line

    def rows(self, grid, x, y, zoom, width=None, height=None):
        """Rows of colours as squares of zoom x zoom pixels, cut at width and height."""
        self.g.GdiFlush()
        width = min(width or self.w, self.w - x)
        height = min(height or self.h, self.h - y)
        for i, row in enumerate(grid):
            line = b"".join(bytes((_rgb(c)[2], _rgb(c)[1], _rgb(c)[0], 0)) * zoom for c in row)[:width * 4]
            for yy in range(i * zoom, min((i + 1) * zoom, height)):
                o = ((y + yy) * self.w + x) * 4
                self.px[o:o + len(line)] = line

    def picture(self, pic, x, y):
        w, h, px = pic
        self.g.GdiFlush()
        for yy in range(min(h, self.h - y)):
            src = px[yy * w * 3:(yy + 1) * w * 3]
            line = bytearray(w * 4)
            line[0::4], line[1::4], line[2::4] = src[2::3], src[1::3], src[0::3]
            o = ((y + yy) * self.w + x) * 4
            self.px[o:o + len(line)] = bytes(line)

    def _font(self, size, mono):
        return self.g.CreateFontW(-size, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 4, 0, T.MONO if mono else T.FONT)   # antialiased

    def measure(self, text, size, mono=False):
        f = self._font(size, mono)
        old = self.g.SelectObject(self.dc, f)
        box = (self.wt.LONG * 2)()
        self.g.GetTextExtentPoint32W(self.dc, text, len(text), box)
        self.g.SelectObject(self.dc, old)
        self.g.DeleteObject(f)
        return box[0]

    def text(self, x, y, text, size, color, mono=False, width=None):
        """One line of text with its top at y; cut with dots when it is wider than `width`. Returns its right edge."""
        if width and self.measure(text, size, mono) > width:
            while text and self.measure(text + "...", size, mono) > width:
                text = text[:-1]
            text = text.rstrip(" ,·") + "..."
        f = self._font(size, mono)
        old = self.g.SelectObject(self.dc, f)
        r, gr, b = _rgb(color)
        self.g.SetTextColor(self.dc, r | gr << 8 | b << 16)
        self.g.TextOutW(self.dc, int(x), int(y), text, len(text))
        self.g.SelectObject(self.dc, old)
        self.g.DeleteObject(f)
        return x + self.measure(text, size, mono)

    def icon(self, name, x, y, scale, color):
        """One of the line icons of theme.ICONS."""
        ct, (r, gr, b) = self.ct, _rgb(color)
        brush = struct.pack("<IIQ" if ct.sizeof(ct.c_void_p) == 8 else "<III", 0, r | gr << 8 | b << 16, 0)
        pen = self.g.ExtCreatePen(0x00010000, max(1, int(1.5 * scale)), brush, 0, None)     # geometric, round ends
        old = self.g.SelectObject(self.dc, pen)
        for pts in T.ICONS[name]:
            arr = (self.wt.LONG * len(pts))(*[int(round(v * scale + (x if i % 2 == 0 else y))) for i, v in enumerate(pts)])
            self.g.Polyline(self.dc, arr, len(pts) // 2)
        self.g.SelectObject(self.dc, old)
        self.g.DeleteObject(pen)

    def pixels(self):
        self.g.GdiFlush()
        raw = bytes(self.px)
        out = bytearray(self.w * self.h * 3)
        out[0::3], out[1::3], out[2::3] = raw[2::4], raw[1::4], raw[0::4]
        return self.w, self.h, bytes(out)

    def close(self):
        if self.dc:
            self.g.SelectObject(self.dc, self.old)
            self.g.DeleteObject(self.bmp)
            self.g.DeleteDC(self.dc)
            self.dc = None


def draw(d):
    """The picture as (width, height, pixels). d: title, sub, head, figures [(label, value)], trophies
    [(grade, title)], player, level, portrait (rows of colours or a picture), banner (like GamePlugin.banner()),
    cover (a picture), accent, site."""
    s = Sheet(bg=T.PAGE)
    try:
        split, pad = 720, 56
        b = d.get("banner")
        if b:
            zoom = max(6, -(-(W - split) // 48))
            cols, need = -(-(W - split) // zoom), -(-H // zoom)
            x0 = max(0, min(b.get("x0", (len(b["rows"][0]) - cols) // 2), len(b["rows"][0]) - cols))
            y0 = max(0, min(b["y0"], len(b["rows"]) - need))
            pal = {k: T.mix(v, T.PAGE, 0.3) for k, v in b["palette"].items()}
            s.rows([[pal.get(c, T.PAGE) for c in r[x0:x0 + cols]] for r in b["rows"][y0:y0 + need]], split, 0, zoom)
            s.box(split, 0, 1, H, T.hair(T.PAGE))
        if d.get("cover"):
            cw, ch, _ = d["cover"]
            cx, cy = split + (W - split - cw) // 2, (H - ch) // 2
            s.box(cx - 6, cy - 6, cw + 12, ch + 12, T.DEEP)
            s.picture(d["cover"], cx, cy)
        y, x = pad, pad
        if d.get("portrait"):
            s.rows(d["portrait"], x, y - 4, max(1, 72 // len(d["portrait"])))
            x += 72 + 20
        if d.get("player"):
            s.text(x, y + 4, d["player"], 28, T.TEXT, width=split - x - pad)
            s.text(x, y + 38, d["level"], 20, T.MUTED, width=split - x - pad)
        y += 64 + 44
        s.text(pad, y, d["title"], 60, T.TEXT, width=split - 2 * pad)
        x = pad
        if d.get("beaten"):
            s.icon("trophy", pad - 6, y + 78, 2.2, T.TROPHY["gold"])
            x += 36
        s.text(x, y + 82, d["head"], 26, T.accent_text(d["accent"]), width=split - x - pad)
        y += 150
        col = (split - 2 * pad) // max(1, len(d["figures"]))
        for i, (label, value) in enumerate(d["figures"]):
            s.text(pad + i * col, y, label, 18, T.MUTED, width=col - 16)
            s.text(pad + i * col, y + 24, value, 26, T.TEXT, mono=True, width=col - 16)
        y += 92
        for g, title in d.get("trophies") or ():
            s.icon("trophy", pad - 4, y - 1, 1.7, T.TROPHY[g])
            s.text(pad + 32, y, title, 22, T.TEXT2, width=split - 2 * pad - 32)
            y += 34
        s.text(pad, H - pad - 14, d["site"], 20, T.MUTED, mono=True)
        return s.pixels()
    finally:
        s.close()


def to_clipboard(pic):
    """Put the picture on the clipboard, as a bitmap and as a PNG. True when it worked."""
    import ctypes
    from ctypes import wintypes as wt
    w, h, px = pic
    pad = b"\0" * (-(w * 3) % 4)
    lines = []
    for y in range(h - 1, -1, -1):
        src = px[y * w * 3:(y + 1) * w * 3]
        line = bytearray(w * 3)
        line[0::3], line[1::3], line[2::3] = src[2::3], src[1::3], src[0::3]
        lines.append(bytes(line) + pad)
    body = b"".join(lines)
    dib = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, len(body), 0, 0, 0, 0) + body
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    k.GlobalAlloc.restype, k.GlobalAlloc.argtypes = ctypes.c_void_p, (wt.UINT, ctypes.c_size_t)
    k.GlobalLock.restype, k.GlobalLock.argtypes = ctypes.c_void_p, (ctypes.c_void_p,)
    k.GlobalUnlock.argtypes = k.GlobalFree.argtypes = (ctypes.c_void_p,)
    u.SetClipboardData.restype, u.SetClipboardData.argtypes = ctypes.c_void_p, (wt.UINT, ctypes.c_void_p)
    u.OpenClipboard.argtypes = (ctypes.c_void_p,)
    u.RegisterClipboardFormatW.argtypes = (wt.LPCWSTR,)
    if not u.OpenClipboard(None):
        return False
    ok = True
    try:
        u.EmptyClipboard()
        for fmt, data in ((8, dib), (u.RegisterClipboardFormatW("PNG"), png.write(pic))):      # 8 = CF_DIB
            mem = k.GlobalAlloc(0x0002, len(data))
            ptr = k.GlobalLock(mem) if mem else None
            if not ptr:
                ok = False
                continue
            ctypes.memmove(ptr, data, len(data))
            k.GlobalUnlock(mem)
            if not u.SetClipboardData(fmt, mem):        # from here on the memory belongs to Windows
                k.GlobalFree(mem)
                ok = False
    finally:
        u.CloseClipboard()
    return ok
