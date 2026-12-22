"""Pack the games this project puts together itself (free/) into site/files/, where the program fetches them.

    python tools/make_packages.py <folder with zork1.z3, zork2.z3, zork3.z3> <COPYING of Open Adventure 1.20>

The three story files are the ones in github.com/historicalsource/zork1, zork2 and zork3 (MIT, Microsoft 2025); their
SHA-256 is checked here. The same input always gives the same bytes. Afterwards: python tools/make_free.py
"""
import hashlib
import json
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "site", "files")
FONTS = os.path.join(ROOT, "companion", "web", "fonts")
MIT = """Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation
files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy,
modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""
STORY = {"zork1": "37084966477dff679282de42974b2077156b1bd68fad92a65d4ea94d8eb64d79",
         "zork2": "3ae7d5558943e9721f3e4b273c8a7faec1a03a604e1ae4ee1cde472c21cb24ac",
         "zork3": "b637a242865d059890184164ce8dec28554cc80901dcbf26c740b2d1ed0d4eb8"}


def ach(rows, group):
    return [dict(id=i, group=group, title=t, text=x, points=p) for i, t, x, p in rows]


Z_NAMES = [("amateur", "Amateur Adventurer", 5), ("novice", "Novice Adventurer", 5), ("junior", "Junior Adventurer", 10),
           ("adventurer", "Adventurer", 15), ("master", "Master", 20), ("wizard", "Wizard", 25), ("full", "Master Adventurer", 30)]


def zork(n, title, year, scale, blurb):
    """scale: the score each of the game's own ranks needs, read from its source (V-SCORE)."""
    top = scale[-1]
    if n < 3:
        ranks = [{"from": 0, "name": "Beginner"}] + [{"from": s, "name": name, "id": i} for s, (i, name, _) in zip(scale, Z_NAMES)]
        rows = [(i, name, "Reach %d of %d points" % (s, top), p) for s, (i, name, p) in zip(scale, Z_NAMES)]
        unit = ""
    else:
        ranks = [{"from": s, "name": "Potential %d of 7" % s, "id": "potential%d" % s} for s in scale]
        rows = [("potential%d" % s, "Potential %d" % s, "Reach a potential of %d out of 7" % s, 5 + 3 * s) for s in scale]
        unit = "Potential"
    return dict(
        title=title, year=year, publisher="Infocom", blurb=blurb, achievements=ach(rows, "Ranks of the game"),
        story=dict(name=title, kind="z", file="story.z3", max=top, unit=unit, ranks=ranks,
                   about="Type what you want to do, such as: open mailbox, go north, take lamp, inventory. \"save\" and \"restore\" work too."),
        licence="Zork %s\nCopyright (c) 2025 Microsoft\n\nThe story file is the one in https://github.com/historicalsource/zork%d.\n"
                "Zork is a name of its owner; it is used here only to say which game this is.\n\n" % ("I" * n, n) + MIT)


GAMES = {
    "zork1": zork(1, "Zork I: The Great Underground Empire", 1980, [26, 51, 101, 201, 301, 331, 350],
                  "A white house, a mailbox and a trap door under the rug: below lies the Great Underground Empire with its treasures and its thief."),
    "zork2": zork(2, "Zork II: The Wizard of Frobozz", 1981, [41, 81, 161, 241, 321, 361, 400],
                  "Deeper in the Underground Empire, where the Wizard of Frobozz turns up when he is least wanted, wand in hand."),
    "zork3": zork(3, "Zork III: The Dungeon Master", 1982, [1, 2, 3, 4, 5, 6, 7],
                  "The last part. It does not count treasures: it wants to know whether you are fit to take the Dungeon Master's place."),
    "adventure": dict(
        title="Colossal Cave Adventure", year=1977, publisher="Will Crowther and Don Woods",
        blurb="The first text adventure: a cave drawn from a real one in Kentucky, with treasures, dwarves and two mazes. This is Open Adventure, "
              "the last version by its own authors, with 430 points to earn.",
        achievements=ach([("novice", "Novice class adventurer", "Reach 46 of 430 points", 5), ("experienced", "Experienced Adventurer", "Reach 121 points", 10),
                          ("seasoned", "Seasoned Adventurer", "Reach 171 points", 15), ("junior", "Junior Master", "Reach 251 points", 20),
                          ("c", "Master Adventurer Class C", "Reach 321 points", 20), ("b", "Master Adventurer Class B", "Reach 376 points", 25),
                          ("a", "Master Adventurer Class A", "Reach 411 points", 30), ("grand", "Adventurer Grandmaster", "Reach 427 points", 40),
                          ("champion", "World champion", "Earn all 430 points", 50)], "Ranks of the game"),
        story=dict(name="Colossal Cave Adventure", kind="wasm", file="advent.wasm", max=430, unit="",
                   ranks=[{"from": 0, "name": "Rank amateur"}] + [{"from": s, "name": n, "id": i} for s, n, i in (
                       (46, "Novice class adventurer", "novice"), (121, "Experienced Adventurer", "experienced"), (171, "Seasoned Adventurer", "seasoned"),
                       (251, "Junior Master", "junior"), (321, "Master Adventurer Class C", "c"), (376, "Master Adventurer Class B", "b"),
                       (411, "Master Adventurer Class A", "a"), (427, "Adventurer Grandmaster", "grand"), (430, "World champion", "champion"))],
                   about="Type one or two words, such as: enter building, take lamp, go north, inventory. \"help\" says more."),
        licence="advent.wasm is Open Adventure 1.20 (https://gitlab.com/esr/open-adventure), built for WebAssembly from its unchanged source.\n"
                "How it was built: free/adventure/source in https://github.com/Dieer2/RetroCompanion\n\n"),
}


def write(name, files):
    """A zip with the same bytes every time: files in order, one fixed date."""
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for n in sorted(files):
            i = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0))
            i.compress_type, i.create_system, i.external_attr = zipfile.ZIP_DEFLATED, 3, 0o644 << 16
            z.writestr(i, files[n])
    print("%-14s %7d bytes" % (name, os.path.getsize(path)))


def read(*path):
    with open(os.path.join(ROOT, *path), "rb") as fh:
        return fh.read()


def text(*path):
    return read(*path).replace(b"\r\n", b"\n")


def main(stories, adventure_licence):
    page = {n: text("free", "text", n) for n in ("index.html", "page.css", "page.js", "story.js", "zmachine.js")}
    shared = {"companion.js": text("sdk", "web", "companion.js"), "roboto-latin.woff2": read(FONTS, "roboto-latin.woff2"),
              "OFL-Roboto.txt": text(FONTS, "OFL-Roboto.txt")}
    ours = ("The page the game runs in (everything but the game's own file and the fonts) is part of Retro Companion,\n"
            "https://github.com/Dieer2/RetroCompanion. Copyright (c) 2026 DieerGames. MIT licence:\n\n" + MIT)
    for gid, g in GAMES.items():
        d = dict(id=gid, title=g["title"], kind="web", start="index.html", year=g["year"], publisher=g["publisher"], blurb=g["blurb"], achievements=g["achievements"])
        files = dict(page, **shared)
        files["roboto-mono-latin.woff2"], files["OFL-RobotoMono.txt"] = read(FONTS, "roboto-mono-latin.woff2"), text(FONTS, "OFL-RobotoMono.txt")
        lic = g["licence"]
        if gid == "adventure":
            files["advent.wasm"] = read("free", "adventure", "advent.wasm")
            with open(adventure_licence, encoding="utf-8") as fh:
                lic += fh.read().replace("\r\n", "\n")
        else:
            with open(os.path.join(stories, gid + ".z3"), "rb") as fh:
                files["story.z3"] = fh.read()
            if hashlib.sha256(files["story.z3"]).hexdigest() != STORY[gid]:
                raise SystemExit("%s.z3 is not the file this package was made from" % gid)
        files["LICENCE.txt"] = lic.rstrip() + "\n\n" + "-" * 80 + "\n\n" + ours
        files["story.json"] = json.dumps(g["story"], indent=1, ensure_ascii=False)
        files["retrocompanion.json"] = json.dumps(d, indent=1, ensure_ascii=False)
        write(gid, files)
    files = {n: text("free", "spacewar", n) for n in ("index.html", "pdp1.js", "spacewar.js", "spacewar31.txt")}
    files.update(shared, **{"spacewar.rim": read("free", "spacewar", "spacewar.rim")})
    credit = files["index.html"].decode("utf-8")
    credit = credit[credit.index("Spacewar! was conceived"):credit.index("versions of the program.") + 24]
    files["LICENCE.txt"] = credit + "\n\nspacewar31.txt is its source, spacewar.rim the paper tape assembled from it.\n\n" + "-" * 80 + "\n\n" + ours
    files["retrocompanion.json"] = json.dumps(dict(
        id="spacewar", title="Spacewar!", kind="web", start="index.html", year=1962, publisher="Steve Russell and others, MIT",
        blurb="Two ships, a star that pulls at both, and the first video game that travelled from computer to computer. The program of 1962 itself, for two "
              "players at one keyboard.",
        achievements=ach([("round", "First blood", "Win a round, with either ship", 5), ("jump", "Into the unknown", "Jump into hyperspace", 5),
                          ("five", "Ace", "Win five rounds in one game with the same ship", 15), ("ahead", "Outclassed", "Lead by three rounds", 15)], "In orbit")),
        indent=1, ensure_ascii=False)
    write("spacewar", files)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
