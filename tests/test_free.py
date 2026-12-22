"""The free games: the list itself, and fetching, checking, unpacking and deleting. No network: `python tests/test_free.py`."""
import hashlib
import io
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
TMP = tempfile.mkdtemp(prefix="rc_free_")
os.environ["USERPROFILE"] = os.environ["HOME"] = TMP
os.environ["RC_FILES"] = os.path.join(TMP, "files")
os.makedirs(os.environ["RC_FILES"])

from companion import hosted, shelf  # noqa: E402
from games.free import CATALOGUE  # noqa: E402


def wait(s, n=20):
    end = time.time() + n
    while s.busy() and time.time() < end:
        time.sleep(0.02)
    assert not s.busy(), s.jobs


def make(name, files):
    """A zip in the download folder, and its line for the list of files."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, t in files.items():
            z.writestr(n, t)
    data = b.getvalue()
    with open(os.path.join(os.environ["RC_FILES"], name), "wb") as fh:
        fh.write(data)
    return "https://example.org/" + name, (len(data), hashlib.sha256(data).hexdigest(), sum(len(t) for t in files.values()))


def test_list():
    games, files = CATALOGUE["games"], CATALOGUE["files"]
    ids = [g["id"] for g in games]
    assert len(ids) == len(set(ids)) and len(ids) > 60
    import games as built_in
    assert not set(ids) & {p.id for p in built_in.load_plugins(user=False)[0]}
    s = shelf.Shelf(CATALOGUE, home=os.path.join(TMP, "list"))
    for g in games:
        for k in ("title", "publisher", "group", "licence", "blurb", "start", "source"):
            assert g.get(k), (g["id"], k)
        assert g["blurb"].endswith((".", "!", "?")) and len(g["blurb"]) < 170, g["id"]
        assert re.fullmatch(r"[a-z0-9_]+", g["id"]) and g["source"].startswith("https://")
        assert not g.get("engine") or g["engine"] in CATALOGUE["engines"]
        for k in s.needs(g["id"]):
            for f in shelf.rows(s.entry(k)):
                assert f["url"].startswith("https://") and re.fullmatch(r"[0-9a-f]{64}", files[f["url"]][1]), f
        if "mamedev.org/roms" in str(g["files"]):           # may not be passed on: asked first, never from our server, no picture
            assert g["accept"] and not shelf.picture(g["id"])
            assert all("mamedev.org/" in f["url"] for f in shelf.rows(g))
        e = hosted.HostedGame(s.hosted(g["id"]))
        assert not e.counted and "{" not in str(e.entry["args"]).replace("{file}", "").replace("{folder}", ""), e.entry["args"]
    for name in os.listdir(shelf.PICS):
        assert name[:-5] in ids and name.endswith(".webp"), name
    print("the list of %d games OK" % len(ids))


def test_shelf():
    F = {}
    for name, files in (("one.zip", {"one-1.0/game.exe": "MZ one", "one-1.0/data/a.txt": "a" * 5000}), ("two.zip", {"two.dat": "two"}),
                        ("eng.zip", {"eng/run.exe": "MZ eng"}), ("bad.zip", {"../out.txt": "x", "ok.txt": "ok"}), ("wrong.zip", {"w.exe": "w"})):
        u, row = make(name, files)
        F[u] = row
    wrong = "https://example.org/wrong.zip"
    F[wrong] = (F[wrong][0], "0" * 64, F[wrong][2])
    base = dict(publisher="", year=None, group="G", licence="L", blurb="B.", source="https://example.org/")
    cat = {"files": F, "engines": {"eng": dict(title="Eng", licence="L", program="run.exe", files=["https://example.org/eng.zip"], args='-s "{saves}" "{file}"')},
           "games": [dict(base, id="one", title="One", start="game.exe", files=["https://example.org/one.zip"]),
                     dict(base, id="two", title="Two", start="two.dat", engine="eng", files=["https://example.org/two.zip"]),
                     dict(base, id="three", title="Three", start="two.dat", engine="eng", files=["https://example.org/two.zip"]),
                     dict(base, id="bad", title="Bad", start="ok.txt", files=["https://example.org/bad.zip"]),
                     dict(base, id="wrong", title="Wrong", start="w.exe", files=[wrong])]}
    said = []
    home = os.path.join(TMP, "home")
    s = shelf.Shelf(cat, home=home, changed=lambda gid, ok: said.append((gid, ok)))
    assert s.install("nothing") and not s.installed("one")
    for g in ("one", "two", "three", "bad", "wrong"):
        assert s.install(g) == ""
    wait(s)
    assert ("one", True) in said and ("wrong", False) in said, said
    assert s.installed("one") and os.path.isfile(os.path.join(home, "installed", "one", "game.exe")), "the folder around everything is taken off"
    assert not s.installed("wrong") and s.jobs["wrong"]["error"], "a file that is not the one in the list is thrown away"
    assert not os.path.exists(os.path.join(home, "installed", "out.txt")) and not os.path.exists(os.path.join(home, "out.txt"))
    m = {g["id"]: g for g in s.model()["games"]}
    assert m["one"]["state"] == "here" and m["wrong"]["state"] == ""

    # the engine stays while a game needs it; what the player made comes back
    e = s.hosted("two")
    assert e["kind"] == "program" and os.path.isfile(e["program"]) and os.path.join("saves", "two") in e["args"]
    with open(os.path.join(home, "installed", "one", "my.sav"), "w") as fh:
        fh.write("mine")
    keep = os.path.join(home, "saves", "two")
    os.makedirs(keep, exist_ok=True)
    open(os.path.join(keep, "slot1"), "w").close()
    assert s.delete("two") == "" and os.path.isdir(os.path.join(home, "installed", "_eng"))
    assert s.delete("three") == "" and not os.path.isdir(os.path.join(home, "installed", "_eng"))
    assert os.path.exists(os.path.join(keep, "slot1"))
    assert s.delete("one") == "" and not s.installed("one") and not os.path.isdir(os.path.join(home, "installed", "one"))
    s.install("one")
    wait(s)
    assert open(os.path.join(home, "installed", "one", "my.sav")).read() == "mine", "a save in the game's own folder comes back"

    # another start of the program sees the same; a changed file in the list is a newer version
    s2 = shelf.Shelf(cat, home=home)
    assert s2.installed("one") and not s2.outdated("one")
    u, row = make("one.zip", {"one-1.1/game.exe": "MZ one, newer"})
    F2 = dict(F)
    F2[u] = row
    s3 = shelf.Shelf(dict(cat, files=F2), home=home)
    assert s3.outdated("one")
    s3.install("one")
    wait(s3)
    assert not s3.outdated("one") and open(os.path.join(home, "installed", "one", "game.exe")).read() == "MZ one, newer"
    assert open(os.path.join(home, "installed", "one", "my.sav")).read() == "mine" and not os.path.exists(os.path.join(home, "installed", "one", "data"))
    print("fetching, checking, updating, deleting OK")


if __name__ == "__main__":
    try:
        test_list()
        test_shelf()
        print("ALL OK")
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
