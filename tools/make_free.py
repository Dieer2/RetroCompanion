"""Write games/free_files.py: the size, SHA-256 and unpacked size of every file the free games are made of.

    python tools/make_free.py <folder for the downloads> [--check]

Files that are not in the folder yet are fetched from the addresses in games/free.py; those of this project are taken from
site/files/ (tools/make_packages.py). --check compares only, and says what a maker has replaced since. Several GB in all.
"""
import hashlib
import os
import subprocess
import sys
import types
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "games", "free_files.py")
sys.path.insert(0, ROOT)
if not os.path.isfile(OUT):
    m = types.ModuleType("games.free_files")
    m.FILES = {}
    sys.modules["games.free_files"] = m
from companion.shelf import file_name, rows      # noqa: E402
from games.free import ENGINES, GAMES, OURS       # noqa: E402


def unpacked(path):
    if zipfile.is_zipfile(path) and path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            return sum(i.file_size for i in z.infolist())
    if path.lower().endswith((".7z", ".exe")):
        text = subprocess.run([r"C:\Windows\System32\tar.exe", "-tvf", path], capture_output=True, text=True, errors="replace").stdout
        return sum(int(c[4]) for c in (line.split() for line in text.splitlines()) if len(c) > 5 and c[4].isdigit())
    return os.path.getsize(path)


def main(folder, check):
    from games.free_files import FILES as old
    urls = sorted({f["url"] for e in list(ENGINES.values()) + GAMES for f in rows(e)})
    new = {}
    for u in urls:
        p = os.path.join(ROOT, "site", "files", file_name(u)) if u.startswith(OURS) else os.path.join(folder, file_name(u))
        if not os.path.isfile(p):
            print("fetching", u)
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "RetroCompanion"}), timeout=60) as r, open(p + ".part", "wb") as out:
                for chunk in iter(lambda: r.read(1 << 20), b""):
                    out.write(chunk)
            os.replace(p + ".part", p)
        with open(p, "rb") as fh:
            digest = hashlib.file_digest(fh, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else hashlib.sha256(fh.read()).hexdigest()
        new[u] = (os.path.getsize(p), digest, unpacked(p))
        if u in old and old[u][1] != digest:
            print("CHANGED", u)
    if check:
        print("%d files, %d new or changed" % (len(new), sum(1 for u in new if old.get(u) != new[u])))
        return
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write('"""Written by tools/make_free.py: address -> (size, SHA-256, size when unpacked)."""\nFILES = {\n')
        for u, (n, d, k) in new.items():
            fh.write('    "%s":\n        (%d, "%s", %d),\n' % (u, n, d, k))
        fh.write("}\n")
    print("%d files, %.2f GB" % (len(new), sum(v[0] for v in new.values()) / 1e9))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1], "--check" in sys.argv)
