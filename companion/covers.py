"""Box art for the library. No picture comes with the program: a cover is taken from RetroArch's
own thumbnail folder when it has one, else fetched once from libretro's public thumbnail
collection, scaled down and kept in ~/RetroCompanion/covers. The "covers" setting switches it off. A plugin names its picture with `cover` = (system, file name)."""
import os
import urllib.parse
import urllib.request

from . import png
from . import retroarch as ra

DIR = os.environ.get("RC_COVER_DIR") or os.path.join(os.path.expanduser("~"), "RetroCompanion", "covers")
BASE = "https://raw.githubusercontent.com/libretro-thumbnails/%s/master/Named_Boxarts/%s.png"
WIDTH = 260                       # the share picture shows it at this size
SMALL = 72                        # the library list
MAX_BYTES = 6 * 1024 * 1024


def path(gid, small=False):
    """The kept cover of a game, '' when there is none."""
    p = os.path.join(DIR, gid + ("-small" if small else "") + ".png")
    return p if os.path.isfile(p) else ""


def address(cover):
    system, name = cover
    return BASE % (urllib.parse.quote(system.replace(" ", "_")), urllib.parse.quote(name))


def local(exe, cover):
    """The cover in RetroArch's own thumbnails folder, '' when it is not there."""
    if not exe:
        return ""
    p = os.path.join(ra._folder(exe, "thumbnails_directory", "thumbnails"), cover[0], "Named_Boxarts", cover[1] + ".png")
    return p if os.path.isfile(p) else ""


def fetch(plugin, exe=""):
    """Get a game's cover and keep it. Returns its path; raises OSError or ValueError. Blocks: call it
    on a worker thread."""
    if not plugin.cover:
        raise ValueError("no cover is known for this game")
    src = local(exe, plugin.cover)
    if src:
        with open(src, "rb") as fh:
            data = fh.read(MAX_BYTES)
    else:
        req = urllib.request.Request(address(plugin.cover), headers={"User-Agent": "RetroCompanion"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("the picture is too large")
    big = png.shrink(png.read(data), WIDTH)
    os.makedirs(DIR, exist_ok=True)
    for name, pic in ((plugin.id + "-small.png", png.shrink(big, SMALL)), (plugin.id + ".png", big)):
        out = os.path.join(DIR, name)
        with open(out + ".tmp", "wb") as fh:
            fh.write(png.write(pic))
        os.replace(out + ".tmp", out)
    return out


# the library's backdrop and gallery: the title screen and a picture of play, from the same collection.
# They are kept as they come (the window shows any PNG), one file each.
ART = {"title": "Named_Titles", "snap": "Named_Snaps"}


def art_path(gid, kind):
    p = os.path.join(DIR, "%s-%s.png" % (gid, kind))
    return p if os.path.isfile(p) else ""


def fetch_art(plugin, kind, exe=""):
    """Get a game's title screen (kind "title") or picture of play ("snap") and keep it. Returns its path;
    raises OSError or ValueError. Blocks: call it on a worker thread."""
    if not plugin.cover:
        raise ValueError("no picture is known for this game")
    system, name = plugin.cover
    src = ""
    if exe:
        src = os.path.join(ra._folder(exe, "thumbnails_directory", "thumbnails"), system, ART[kind], name + ".png")
    if src and os.path.isfile(src):
        with open(src, "rb") as fh:
            data = fh.read(MAX_BYTES)
    else:
        url = BASE.replace("Named_Boxarts", ART[kind]) % (urllib.parse.quote(system.replace(" ", "_")),
                                                         urllib.parse.quote(name))
        req = urllib.request.Request(url, headers={"User-Agent": "RetroCompanion"})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or data[:8] != png.MAGIC:
        raise ValueError("not a picture this program keeps")
    os.makedirs(DIR, exist_ok=True)
    out = os.path.join(DIR, "%s-%s.png" % (plugin.id, kind))
    with open(out + ".tmp", "wb") as fh:
        fh.write(data)
    os.replace(out + ".tmp", out)
    return out
