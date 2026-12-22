"""Platform test against a simulated RetroArch:  python tests/test_platform.py

Needs the Dragon Warrior tables, which come only from a ROM: either they were read before
(the app saves them in ~/RetroCompanion/data) or set RC_DW_ROM to the path of
Dragon Warrior (USA).nes."""
import sys, os, time, tempfile, subprocess, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from mock_ra import Mock, setram
from companion.retroarch import RetroArch
from companion.plugin import GamePlugin, Progress
from companion.store import Store
import games.dragon_warrior as DW
P = DW.PLUGIN
if P.data_status():
    rom = os.environ.get("RC_DW_ROM")
    if not rom:
        sys.exit("The Dragon Warrior tables are not on this computer yet: set RC_DW_ROM to the ROM's path")
    err = P.prepare(rom); assert not err, err
assert DW.DATA and not P.data_status()
# the plugin itself carries nothing from the game, and works (without map or routes) before the ROM is chosen
src = open(DW.__file__, encoding="utf-8").read()
assert "DATA_B64" not in src and "b64decode" not in src
check = ("import sys; sys.path.insert(0, %r); import games.dragon_warrior as DW; P = DW.PLUGIN; "
         "assert DW.DATA is None and P.data_status() and P.banner() is None; "
         "g = DW.Game(bytes(0x110)); g.level, g.map, g.maxhp = 5, 1, 30; "
         "v = P.view(g, type('C', (), {'step': P.steps[3], 'index': 3, 'zoom': True})); "
         "assert 'map' not in v and any('choose your Dragon Warrior ROM' in w for w in v['warn']), v; "
         "bad = sys.argv[1]; open(bad, 'wb').write(b'NES\\x1a' + bytes(0x20000)); "
         "assert 'not Dragon Warrior' in P.prepare(bad) and P.data_status(); "
         "assert 'Could not read' in P.prepare(bad + '.missing'); print('no-data mode OK')") % os.path.dirname(HERE)
empty = tempfile.mkdtemp()
out = subprocess.run([sys.executable, "-c", check, os.path.join(empty, "x.nes")], env=dict(os.environ, RC_DATA_DIR=empty),
                     capture_output=True, text=True)
assert out.returncode == 0 and "no-data mode OK" in out.stdout, out.stderr
assert DW.BESTIARY == sorted({e for grp in DW.DATA["groups"] for e in grp} | {24})
print("data from the ROM OK; no-data mode OK")
if sys.platform == "win32":
    from companion import dashboard as _d
    assert _d.webview2_version() and not _d.need_webview2()      # found here, so no question at start
m = Mock(55396); ra = RetroArch("127.0.0.1", 55396)
print("status:", ra.status())
st = Store(tempfile.mktemp()); pr = Progress(P, st.game(P.id), st.save)
def cur(**k):
    setram(m.ram, **k); blocks, err = ra.read_blocks(P.memory); assert blocks, err
    g = P.parse(blocks); pr.observe(g); return g, P.steps[pr.current()]
blocks, err = ra.read_blocks(P.memory); print("title screen parse:", P.parse(blocks))
seq = [
 (dict(map=5, x=3, y=4, level=1, hp=15, maxhp=15, keys=1, gold=120, items=[1]), "throne"),
 (dict(map=4, pflags=8, keys=0), "brecc"), (dict(map=8, equip=0x44, mods=0x10), "lv3"),
 (dict(level=3, exp=23, map=1, x=43, y=40), "tablet"), (dict(map=0x1D), None), (dict(map=1), "gear1"),
 (dict(equip=0x69, level=5), "garinham"), (dict(map=9), "gear2"), (dict(equip=0x8E, level=7, map=1), "kol"),
 (dict(map=7, x=9, y=3), "flute"), (dict(items=[1,5]), "lv10"), (dict(level=10, equip=0x92, map=1, x=104, y=20), "swamp"),
 (dict(map=0x15), "rimuldar"), (dict(map=0x0B), "keys"), (dict(keys=6), "lv13"), (dict(level=13, equip=0xB6, map=4), "stones"),
 (dict(items=[5,12], keys=3), "harp"), (dict(items=[5,12,10]), "staff"), (dict(items=[5,12,13]), "lv15"),
 (dict(level=15, map=1, x=70, y=100), "golem"), (dict(story=2), "cantshop"), (dict(equip=0xD7), "lv17"),
 (dict(level=17, map=3, x=10, y=10), "armor"), (dict(equip=0xDF, map=0x15, x=4, y=10), "princess"), (dict(pflags=9), "return"),
 (dict(pflags=10, items=[5,12,13,8], map=1, x=80, y=110), "token"), (dict(items=[12,13,8,7]), "drop"),
 (dict(items=[8,14], x=70, y=49), "bridge"), (dict(items=[8], mods=0x18|3), "lv19"), (dict(level=19, map=2, x=10, y=8), "passage"),
 (dict(mods=0x1F), "sword"), (dict(equip=0xFF, map=0x12), "dlord"), (dict(story=6, map=6), "ending")]
for k, want in seq:
    g, s = cur(**k)
    if want: assert s["id"] == want, (s["id"], want)
print("step sequence OK;", pr.done_count(), "done; summary:", P.summary(g))
class C: step=P.steps[25]; index=25; zoom=True
setram(m.ram, map=1, x=80, y=110, items=[5,12,13,8], story=2, mods=0x10, pflags=10, level=18)
g = P.parse(ra.read_blocks(P.memory)[0]); v = P.view(g, C)
print(v["location"], "|", v["nav"], "| map", v["map"]["z"], len(v["map"]["path"]))
st.save(); st2 = Store(st.path); pr2 = Progress(P, st2.game(P.id), st2.save); print("persisted:", pr2.done_count(), pr2.current())
m.mode = "ramonly"; ra2 = RetroArch("127.0.0.1", 55396); b, e = ra2.read_blocks(P.memory); print("fallback cmd:", ra2.cmd, b is not None)
print("offline:", RetroArch("127.0.0.1", 55395).status())
# cellar and shrines: 3-bit maps on the town tile set; their chests must be reachable
W = P.world
assert [W.dun[k] for k in (0x0B, 0x0C, 0x0D, 0x0E, 0x0F)] == [False, False, False, False, True]
for mp, x, y, goal in ((0x0C, 0, 4, (4, 5)), (0x0D, 4, 9, (3, 4)), (0x04, 10, 10, (4, 5))):
    setram(m.ram, map=mp, x=x, y=y, keys=2)
    g = P.parse(ra2.read_blocks(P.memory)[0]); path = W.route(g, ("tile", 0x0C if mp != 0x0D else 0x0D) + goal)
    assert path and path[-1][1:] == goal and W.tile(*path[-1]) == "3", (mp, path)
    assert P.map_spec(g, path, None, False)["palette"] is (DW.COL_TOWN)
print("cellar/shrine routes OK")
from companion.dashboard import hotkeys_wanted as hw
assert hw(True, "retroarch.exe") and hw(True, "retroarch_debug.exe")
assert not hw(False, "retroarch.exe") and not hw(True, "notepad.exe") and not hw(True, "") and not hw(True, None)
print("hotkey scope OK")
# achievements: a short life story fed tick by tick
from companion.achievements import Achievements
m.ram[:] = bytearray(0x8000)
st3 = Store(tempfile.mktemp()); AC = Achievements(P, st3.game(P.id), st3.save); EN = DW.DATA["en"]
def feed(dt=1.0, **k):
    setram(m.ram, **k); return {a["id"] for a in AC.observe(P.parse(ra2.read_blocks(P.memory)[0]), dt)}
assert feed(map=5, x=3, y=4, level=1, hp=15, maxhp=15) == set()                 # brand-new game: the run is followed
assert feed(map=4, pflags=8) == {"out"}
assert feed(map=1, en_id=0, en_hp=3, en_stats=EN[0], chr=3) == set()
assert feed(exp=1, hp=2) == {"win1", "thread"}                                 # slime down with 2 HP left
assert feed(en_id=16, en_hp=4, en_stats=EN[16], hp=15) == set()
assert feed(exp=116) == {"metal1"}                                             # metal slime: exactly +115 XP
assert feed(exp=120) == set() and AC.memo["wins"] == 2                         # +4 is not this enemy's XP: no kill
assert feed(hp=0) == {"dead"} and list(AC.memo["runs"].values())[0]["deaths"] == 1
assert feed(map=5, hp=15, gold=0) == set()                                     # revived in the throne room
assert feed(map=1, level=10, exp=2000) == {"lv10"}                             # died on the way: no "clean10"
assert feed(en_id=24, en_hp=70, en_stats=EN[24], x=73, y=100) == set()
assert feed(story=2, exp=2005) == {"golem", "noflute"}                         # no flute in the pack, none awarded
assert AC.progress["bestiary"] == [3, 38] and AC.progress["lv30"] == [10, 30]
assert feed(map=6, level=18, exp=19500) == {"maps"} - {"maps"}                 # arriving somewhere is not an event
assert feed(story=6) == {"dlord", "dl19", "nosword", "duty", "fast", "passage"}  # died once: no "clean"
assert feed(map=5, level=1, exp=0, pflags=0, story=0, x=3, y=4) == set()       # a new adventure
assert feed(map=1, pflags=8, level=10, exp=2000) == {"clean10"}
assert feed(map=6, level=20, exp=26000, pflags=9, equip=0xFF) == {"kit", "sword", "armor", "lv20", "princess", "gdragon"}
assert feed(story=4) == {"clean", "carry"} and "duty" in AC.unlocked
# a second save file (other hero name) is its own adventure: its death does not stain the first one
m.ram[0xB5:0xB9] = b"\x24\x25\x26\x27"
assert feed(map=1, story=0, level=3, exp=30, hp=9, pflags=8) == set() and feed(hp=0) == set()
assert len(AC.memo["runs"]) == 1 and list(AC.memo["runs"].values())[0]["deaths"] == 0 and "not followed" in P.run_line()
m.ram[0xB5:0xB9] = bytes(4); feed(hp=20, map=4); assert "no deaths" in P.run_line()
st3.save(); AC2 = Achievements(P, Store(st3.path).game(P.id), None)
assert AC2.count() == AC.count() == 23 and AC2.points() == AC.points(), (AC.count(), AC.points())
assert len(P.achievements) == 50 and AC.total_points() == 940 and len({a["id"] for a in P.achievements}) == 50
print("achievements OK: %d of %d, %d of %d points" % (AC.count(), len(P.achievements), AC.points(), AC.total_points()))
# profile: trophies, level, shop
from companion.profile import Profile, SHOP, grade, level_floor
assert [grade(x) for x in (5, 10, 15, 25, 30, 50)] == ["bronze", "bronze", "silver", "silver", "gold", "gold"]
assert [level_floor(n) for n in (1, 2, 3, 4, 5)] == [0, 100, 300, 600, 1000]
pd = {}; PF = Profile(pd, {P.id: AC}, lambda: None); item = {i["id"]: i for i in SHOP}
assert PF.earned() == 505 and PF.level() == 3 and PF.title() == "Adventurer" and PF.level_progress() == (205, 300)
assert sum(PF.trophies().values()) == 23 and PF.trophies()["platinum"] == 0 and PF.theme() == "warm"
assert PF.why_not(item["graphite"]) == "" and PF.buy(item["graphite"]) and PF.theme() == "graphite" and PF.balance() == 355
assert not PF.buy(item["graphite"]) and PF.buy(item["tracker"]) and PF.modules() == {"tracker"} and PF.balance() == 155
assert PF.why_not(item["paper"]) == "145 more points needed" and not PF.buy(item["paper"]) and PF.balance() == 155
PF.use(item["tracker"], False); PF.use(item["warm"]); assert PF.modules() == set() and PF.theme() == "warm"
PF2 = Profile(pd, {P.id: AC}, lambda: None); assert PF2.owns("graphite") and PF2.spent() == 350 and PF2.level() == 3
AC.unlocked.update({a["id"]: 1.0 for a in P.achievements})          # everything: platinum and its bonus
assert PF.trophies()["platinum"] == 1 and PF.earned() == 940 + 100 and PF.level() == 5
print("profile OK")
# MobyGames client against a local stand-in for api.mobygames.com/v2
import json, threading, http.server
from companion import moby
SAMPLE = {"games": [
    {"game_id": 8075, "title": "Dragon Warrior II", "platforms": [{"name": "NES", "release_date": "1987-01-26"}]},
    {"game_id": 9223, "title": "Dragon Warrior", "moby_url": "https://www.mobygames.com/game/9223/dragon-warrior/",
     "moby_score": 6.6, "release_date": "1986-05-27", "description": "<p>Once upon a time, the Balls of Light &amp; more.</p><p>Second.</p>",
     "genres": [{"category": "Setting", "name": "Fantasy"}, {"category": "Basic Genres", "name": "Role-playing (RPG)"}],
     "platforms": [{"name": "MSX", "release_date": "1986-11"}, {"name": "NES", "release_date": "1986-05-27"}],
     "developers": [{"name": "Chunsoft Co., Ltd."}], "publishers": [{"name": "Enix Corporation"}]}]}
seen_q = []
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        seen_q.append(self.path)
        ok = "api_key=good" in self.path
        body = json.dumps(SAMPLE if ok else {"error": "Authorization required"}).encode()
        self.send_response(200 if ok else 401); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
srv = http.server.HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d" % srv.server_address[1]
info = moby.fetch("good", "Dragon Warrior", "NES", base=base)
assert info["id"] == 9223 and info["released"] == "1986-05-27" and info["genres"] == ["Role-playing (RPG)", "Fantasy"]
assert info["description"] == "Once upon a time, the Balls of Light & more.\nSecond." and info["developers"] == ["Chunsoft Co., Ltd."]
assert "title=Dragon+Warrior" in seen_q[-1] and moby.fetch("good", "x", "NES", moby_id=9223, base=base) and "id=9223" in seen_q[-1]
try: moby.fetch("bad", "Dragon Warrior", "NES", base=base); raise SystemExit("401 not reported")
except moby.MobyError as exc: assert "API key" in str(exc)
srv.shutdown(); print("moby client OK")
# the account server, run in-process: register, sync from two "computers", leaderboard, reset, delete
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "server"))
import subprocess, copy
import app as SRV
from companion.account import Account, AccountError
from companion.merge import merge_into, snapshot
cat_path = tempfile.mktemp(suffix=".json")
subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "server", "make_catalogue.py"), cat_path], check=True, stdout=subprocess.DEVNULL)
mails = []
httpd, svc = SRV.build(tempfile.mktemp(suffix=".db"), cat_path, 0, lambda to, subject, text: mails.append((to, text)))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
os.environ["RC_SERVER"] = "http://127.0.0.1:%d" % httpd.server_address[1]
def fails(fn, status):
    try: fn()
    except AccountError as exc: return exc.status == status
    return False
pc1, pc2 = Account({}), Account({})
assert pc1.call("GET", "/api/health")["games"] == 2
assert fails(lambda: pc1.call("POST", "/api/register", {"email": "nope", "password": "longenough", "name": "Ann"}), 400)
assert fails(lambda: pc1.call("POST", "/api/register", {"email": "ann@example.com", "password": "short", "name": "Ann"}), 400)
pc1.keep(pc1.call("POST", "/api/register", {"email": "Ann@Example.com", "password": "test-pass-1", "name": "Ann"}))
assert pc1.signed_in and pc1.s["email"] == "ann@example.com"
assert fails(lambda: pc2.call("POST", "/api/register", {"email": "ann@example.com", "password": "test-pass-1", "name": "Ann2"}), 409)
assert fails(lambda: pc2.call("POST", "/api/login", {"email": "ann@example.com", "password": "wrong-pass"}), 401)
assert fails(lambda: pc2.call("POST", "/api/sync", {"state": {}}), 401)
# computer 1 has the 23 trophies of the story above; computer 2 has two others plus more wins
d1 = {"games": {P.id: {"ach": {i: 1000.0 + n for n, i in enumerate(sorted(AC2.unlocked))}, "ach_memo": {"wins": 12, "maps": [1, 4]},
                         "playtime": 500, "rom": "C:/secret/path.nes", "ui": {"pos": [1, 2]}}},
      "profile": {"owned": ["graphite"], "use": {"theme": "graphite"}}, "settings": {"moby_key": "never-sent"}}
snap = snapshot(d1); assert "rom" not in snap["games"][P.id] and "ui" not in snap["games"][P.id] and "settings" not in snap
r1 = pc1.call("POST", "/api/sync", {"state": snap})
assert r1["summary"]["points"] == 505 and r1["summary"]["level"] == 3 and r1["rank"] == 1
pc2.keep(pc2.call("POST", "/api/login", {"email": "ann@example.com", "password": "test-pass-1"}))
d2 = {"games": {P.id: {"ach": {"metal10": 2000.0, "out": 900.0, "not-a-real-id": 5.0}, "ach_memo": {"wins": 40, "maps": [4, 9]}, "playtime": 90}},
      "profile": {}}
r2 = pc2.call("POST", "/api/sync", {"state": snapshot(d2)})
g2 = r2["state"]["games"][P.id]
assert r2["summary"]["points"] == 535 and "not-a-real-id" not in g2["ach"] and g2["ach"]["out"] == 900.0      # earliest time kept
assert g2["ach_memo"] == {"wins": 40, "maps": [1, 4, 9]} and g2["playtime"] == 500 and r2["state"]["profile"]["use"] == {"theme": "graphite"}
merge_into(d2["games"][P.id], g2); merge_into(d2["profile"], r2["state"]["profile"])
assert len(d2["games"][P.id]["ach"]) == 25 and d2["profile"]["owned"] == ["graphite"]   # 23 + its own 2: it has it all
# a cheater cannot send points, only ids the catalogue knows; a second player ranks below
pc3 = Account({}); pc3.keep(pc3.call("POST", "/api/register", {"email": "bob@example.com", "password": "test-pass-2", "name": "Bob"}))
r3 = pc3.call("POST", "/api/sync", {"state": {"games": {P.id: {"ach": {"out": 1.0}}, "fake_game": {"ach": {"x": 1}}}, "points": 99999}})
assert r3["summary"]["points"] == 5 and r3["rank"] == 2 and "fake_game" not in r3["state"]["games"]
board = pc3.call("GET", "/api/leaderboard?limit=10")
assert [(p["rank"], p["name"], p["points"]) for p in board["players"]] == [(1, "Ann", 535), (2, "Bob", 5)] and board["total"] == 2
assert "email" not in json.dumps(board) and "example.com" not in json.dumps(board)
# how rare an achievement is: numbers only, from the accounts
rar = Account({}).call("GET", "/api/rarity")
assert rar["players"] == {P.id: 2} and rar["ach"][P.id]["out"] == 2 and rar["ach"][P.id]["metal10"] == 1, rar
svc.hits.clear()
# the public page is off until the player switches it on; the showcase shows only what is earned; no e-mail address on it
import urllib.request as _u, urllib.error as _ue
def web(path):
    try:
        with _u.urlopen(os.environ["RC_SERVER"] + path, timeout=5) as r: return r.status, r.read().decode("utf-8")
    except _ue.HTTPError as exc: return exc.code, exc.read().decode("utf-8")
assert web("/p/ann")[0] == 404 and r2["user"]["page"] == "" and all(p["page"] == "" for p in board["players"])
assert fails(lambda: Account({}).call("POST", "/api/public", {"on": True}), 401)
assert pc2.call("POST", "/api/public", {"on": True}) == {"ok": True, "page": "ann"}
d2["profile"]["showcase"] = [P.id + ":metal10", P.id + ":lv30", "x", P.id + ":out"]
d2["games"][P.id]["beaten"] = {"time": 7300, "when": 1765843200}
r2 = pc2.call("POST", "/api/sync", {"state": snapshot(d2)}); assert r2["user"]["page"] == "ann"
code, page = web("/p/ann"); assert code == 200 and "<h1>Ann</h1>" in page and "example.com" not in page
assert "Finished on 16 December 2025, in 2 h 01 min" in page and "Credits rolled" in page and "24 / 50" in page
a30, a10 = ([a["title"] for a in P.achievements if a["id"] == i][0] for i in ("lv30", "metal10"))
import html as _html
assert page.count('class="cup bronze"') + page.count('class="cup silver"') + page.count('class="cup gold"') == 2 and _html.escape(a10) in page and _html.escape(a30) not in page
pc4 = Account({}); pc4.keep(pc4.call("POST", "/api/register", {"email": "x@example.com", "password": "test-pass-4", "name": "<b>Ann"}))
assert pc4.call("POST", "/api/public", {"on": True})["page"] == "b-ann" and "<h1>&lt;b&gt;Ann</h1>" in web("/p/b-ann")[1]
pc5 = Account({}); pc5.keep(pc5.call("POST", "/api/register", {"email": "y@example.com", "password": "test-pass-5", "name": "ann"}))
assert pc5.call("POST", "/api/public", {"on": True})["page"] == "ann-2"
assert pc2.call("POST", "/api/public", {"on": False})["page"] == "" and web("/p/ann")[0] == 404 and web("/p/../etc")[0] == 404
assert pc2.call("POST", "/api/public", {"on": True})["page"] == "ann"           # the address is kept for the same player
for a, pw in ((pc4, "test-pass-4"), (pc5, "test-pass-5")): a.call("POST", "/api/account/delete", {"password": pw})
assert pc2.call("POST", "/api/public", {"on": False})["page"] == ""
svc.hits.clear(); print("rarity and public pages OK")
# supporters are marked on the server by hand; the client cannot claim it
pc3.call("POST", "/api/sync", {"state": {"supporter": "hero", "profile": {"supporter": "hero"}}})
assert pc3.call("GET", "/api/supporters") == {"supporters": []}
assert svc.set_supporter("Ann@example.com", "knight") and not svc.set_supporter("nobody@example.com", "hero")
assert pc3.call("GET", "/api/supporters") == {"supporters": [{"name": "Ann", "tier": "knight"}]}
assert [p.get("supporter") for p in pc3.call("GET", "/api/leaderboard")["players"]] == ["knight", ""]
assert svc.set_supporter("ann@example.com", "none") and pc3.call("GET", "/api/supporters") == {"supporters": []}
# visits and downloads: one visitor a day, sources by host, no bots, no unknown pages, no stored address
UA = "Mozilla/5.0 (test)"
svc.hit("1.1.1.1", UA, "/", "https://www.reddit.com/r/dragonquest/x"); svc.hit("1.1.1.1", UA, "/support.html", "https://retro.dieergames.hu/")
svc.hit("2.2.2.2", UA, "/", ""); svc.hit("2.2.2.2", UA, "/", "Reddit-DQ"); svc.hit("3.3.3.3", "Googlebot/2.1", "/", "")
svc.hit("3.3.3.3", UA, "/wp-admin", ""); svc.hit("3.3.3.3", UA, None, "<script>")
svc.download("1.1.1.1", UA); svc.download("1.1.1.1", UA); svc.download("9.9.9.9", "curl/8.0")
assert pc3.call("POST", "/api/hit", {"page": "/", "ref": "x.com"}) == {}          # the test client is a program: not counted
import hashlib as _h
os.environ["RC_ADMIN"] = "00" * 16 + ":" + _h.scrypt(b"admin-test-pass", salt=bytes(16), n=2 ** 14, r=8, p=1, dklen=32).hex()
stats = svc.admin_stats("9.9.9.9", "admin-test-pass"); today = stats["days"][0]
assert (today["views"], today["visitors"], today["downloads"]) == (4, 2, 1) and len(stats["days"]) == 30
assert stats["total"] == {"views": 4, "visitors": 2, "downloads": 1}
assert {s["ref"]: s["views"] for s in stats["sources"]} == {"reddit.com": 1, "direct": 1, "reddit-dq": 1}
assert {p["page"]: p["views"] for p in stats["pages"]} == {"/": 3, "/support": 1} and stats["accounts"]["all"] == 2
svc.hit("1.1.1.1", UA, "/guides/dragon-warrior-walkthrough", ""); svc.hit("1.1.1.1", UA, "/guides/../etc", "")
assert {p["page"] for p in svc.admin_stats("9.9.9.9", "admin-test-pass")["pages"]} == {"/", "/support", "/guides/dragon-warrior-walkthrough"}
for bad in ("wrong-pass", ""):
    try:
        svc.admin_stats("9.9.9.9", bad); raise SystemExit("admin stats opened with a wrong password")
    except SRV.Fail as f:
        assert f.status == 401
dump = json.dumps(svc.db.execute("SELECT * FROM seen").fetchall() + svc.db.execute("SELECT * FROM views").fetchall())
assert "1.1.1.1" not in dump and "2.2.2.2" not in dump
import http.client as _hc
c = _hc.HTTPConnection("127.0.0.1", httpd.server_address[1]); c.request("GET", "/api/download", headers={"User-Agent": UA})
r = c.getresponse(); r.read(); assert r.status == 302 and r.getheader("Location") == SRV.DOWNLOAD and "github.com" in SRV.DOWNLOAD
c.request("GET", "/api/admin/stats", headers={"Authorization": "Bearer admin-test-pass"}); r = c.getresponse()
assert r.status == 200 and json.loads(r.read())["total"]["downloads"] == 2; c.close()
del os.environ["RC_ADMIN"]
# ideas: a new one waits for the owner, then everyone sees it; one vote per account, taken back by a second call
anon = Account({})
assert anon.call("GET", "/api/ideas") == {"ideas": [], "signed_in": False}
assert fails(lambda: anon.call("POST", "/api/ideas", {"title": "A second game", "text": "x"}), 401)
assert fails(lambda: pc3.call("POST", "/api/ideas", {"title": "short", "text": ""}), 400)
i1 = pc3.call("POST", "/api/ideas", {"title": "  A second   game ", "text": "Final Fantasy\n  would be  nice"})["id"]
mine = pc3.call("GET", "/api/ideas")
assert mine["signed_in"] and [(i["title"], i["text"], i["status"], i["votes"], i["voted"], i["mine"], i["name"]) for i in mine["ideas"]] == [
    ("A second game", "Final Fantasy\nwould be nice", "new", 1, True, True, "Bob")]
assert anon.call("GET", "/api/ideas")["ideas"] == [] and pc1.call("GET", "/api/ideas")["ideas"] == []      # not public yet
assert fails(lambda: pc1.call("POST", "/api/ideas/vote", {"id": i1}), 400)                                  # nor votable
os.environ["RC_ADMIN"] = "00" * 16 + ":" + _h.scrypt(b"admin-test-pass", salt=bytes(16), n=2 ** 14, r=8, p=1, dklen=32).hex()
try:
    svc.admin_idea("9.9.9.9", "wrong", i1, "open"); raise SystemExit("an idea was changed with a wrong password")
except SRV.Fail as f:
    assert f.status == 401
assert svc.admin_ideas("9.9.9.9", "admin-test-pass")["ideas"][0]["status"] == "new"
svc.admin_idea("9.9.9.9", "admin-test-pass", i1, "open", "Good one")
i2 = svc.admin_idea("9.9.9.9", "admin-test-pass", None, "planned", None, "Rarity of achievements", "How many players have each one")["id"]
i3 = pc1.call("POST", "/api/ideas", {"title": "Something rude", "text": ""})["id"]
svc.admin_idea("9.9.9.9", "admin-test-pass", i3, "declined")
assert pc1.call("POST", "/api/ideas/vote", {"id": i1}) == {"ok": True, "voted": True, "votes": 2}
assert pc1.call("POST", "/api/ideas/vote", {"id": i2})["votes"] == 1 and fails(lambda: anon.call("POST", "/api/ideas/vote", {"id": i1}), 401)
assert fails(lambda: pc1.call("POST", "/api/ideas/vote", {"id": 999}), 400) and fails(lambda: pc1.call("POST", "/api/ideas/vote", {"id": "1"}), 400)
pub = anon.call("GET", "/api/ideas")["ideas"]
assert [(i["title"], i["status"], i["votes"], i["name"], i["reply"], i["voted"]) for i in pub] == [
    ("Rarity of achievements", "planned", 1, "Retro Companion", "", False), ("A second game", "open", 2, "Bob", "Good one", False)]
assert "example.com" not in json.dumps(pub)
assert [i["title"] for i in pc1.call("GET", "/api/ideas")["ideas"]] == ["Rarity of achievements", "A second game", "Something rude"]
assert pc1.call("POST", "/api/ideas/vote", {"id": i1}) == {"ok": True, "voted": False, "votes": 1}
c = _hc.HTTPConnection("127.0.0.1", httpd.server_address[1])
c.request("POST", "/api/admin/idea", json.dumps({"id": i2, "status": "done"}), {"Authorization": "Bearer admin-test-pass", "Content-Type": "application/json"})
r = c.getresponse(); assert r.status == 200 and json.loads(r.read())["ok"]; c.close()
assert svc.admin_stats("9.9.9.9", "admin-test-pass")["ideas_waiting"] == 0
del os.environ["RC_ADMIN"]
# password reset by mailed code, then the old token and the old password are dead
pc1.call("POST", "/api/reset/request", {"email": "ann@example.com"}); pc1.call("POST", "/api/reset/request", {"email": "nobody@example.com"})
assert len(mails) == 1 and mails[0][0] == "ann@example.com"
code = re.search(r"\b(\d{6})\b", mails[0][1]).group(1) if (re := __import__("re")) else None
assert fails(lambda: pc1.call("POST", "/api/reset/confirm", {"email": "ann@example.com", "code": "000000" if code != "000000" else "111111", "password": "test-pass-3"}), 400)
pc1.keep(pc1.call("POST", "/api/reset/confirm", {"email": "ann@example.com", "code": code, "password": "test-pass-3"}))
assert fails(lambda: pc2.call("POST", "/api/sync", {"state": {}}), 401) and fails(lambda: pc2.call("POST", "/api/login", {"email": "ann@example.com", "password": "test-pass-1"}), 401)
# deleting needs the password and removes the player from the board
assert fails(lambda: pc3.call("POST", "/api/account/delete", {"password": "wrong-pass"}), 401)
pc3.call("POST", "/api/account/delete", {"password": "test-pass-2"})
assert pc3.call("GET", "/api/leaderboard")["total"] == 1 and fails(lambda: pc3.call("POST", "/api/sync", {"state": {}}), 401)
left = anon.call("GET", "/api/ideas")["ideas"]            # Bob is gone: his public idea stays without his name, his vote goes
assert [(i["title"], i["name"], i["votes"]) for i in left] == [("A second game", "A former player", 0), ("Rarity of achievements", "Retro Companion", 1)]
row = svc.db.execute("SELECT pw, state FROM users").fetchone(); assert b"test-pass" not in row[0] and "test-pass" not in row[1]
httpd.shutdown(); del os.environ["RC_SERVER"]; print("account server OK")
# a beaten enemy: the HP byte wraps below zero and must read as 0, never as a full bar; the log lines
from companion.overlay import Ctx
def G(**k):
    r = bytearray(0x8000); d = dict(map=1, level=5, hp=20, maxhp=30); d.update(k); setram(r, **d)
    return DW.Game(bytes(r[:0x110]), bytes(r[0x6000:0x6030]))
g = G(en_id=0, en_hp=245, en_stats=EN[0], chr=3); assert g.en_hp == 0 and g.in_battle
P._fight = (0, 3); b = P.view(g, Ctx(P.steps[0], 0, False))["battle"]
assert b["title"] == "SLIME   defeated" and b["frac"] == 0 and "more hit" not in " ".join(b["lines"])
P._fight = None; b = P.view(G(en_id=0, en_hp=0, en_stats=EN[0], chr=3), Ctx(P.steps[0], 0, False))["battle"]
assert b["title"] == "SLIME   draws near" and b["frac"] == 1.0            # the fight starts before the HP byte is filled
from companion.atlas import runs
assert runs([(1, 1), (2, 1), (3, 1), (60, 9), (60, 10), (0, 0)]) == [[(1, 1), (2, 1), (3, 1)], [(60, 9), (60, 10)]] and runs([]) == []
g = G(en_id=0, en_hp=3, en_stats=EN[0], chr=3); assert g.en_hp == 3
assert "HP 3 / 3" in P.view(g, Ctx(P.steps[0], 0, False))["battle"]["title"]
assert G(en_id=35, en_hp=160, en_stats=EN[35], chr=3).en_hp == 160           # the Stoneman's full 160 is real
before = G(exp=10, gold=5, en_id=0, en_stats=EN[0], en_hp=2, chr=3)
assert P.events(G(exp=11, gold=7, en_id=0, en_stats=EN[0], en_hp=250, chr=3), before) == ["Defeated Slime \u00b7 +1 XP, +2 G"]
assert P.events(G(level=7), G(level=6)) == ["Reached level 7. Learned SLEEP"]
assert P.events(G(map=7), G()) == ["Entered Kol"] and P.events(G(), None) == []
assert P.events(G(items=[5]), G()) == ["Got Fairy Flute"] and P.events(G(equip=0x60), G(equip=0x20)) == ["Equipped Copper Sword"]
assert P.events(G(hp=0), G()) == ["Fell in battle. Half of the gold is lost"]
print("battle bar and log lines OK")
# the full-size map: every place has a status that follows the walkthrough
def AT(cur, seen=(5, 4, 1, 8), g=None):
    return P.atlas(g, Ctx(P.steps[cur], cur, False, cur, frozenset(s["id"] for s in P.steps[:cur]), frozenset(seen)))
at = AT(8, (5, 4, 1, 8, 9, 7))                          # on "Fairy Flute in Kol"
st = {m["name"]: m["status"] for m in at["maps"][1]["marks"]}
assert st["Kol"] == "now" and st["Brecconary"] == "done" and st["Rimuldar"] == "later", st
assert st["Mountain Cave"] == "optional" and st["Erdrick's Cave"] == "optional"     # never needed / skipped unseen
assert st["Garinham"] == "later" and st["Erdrick's Token (swamp)"] == "later"       # the harp waits under Garinham
assert st["Swamp Cave (north entrance)"] == st["Swamp Cave (south entrance)"] == "later"
assert len(at["order"]) == 29 and at["order"][0] == 1 and at["here"] is None
kol = {m["name"]: m for m in at["maps"][0x07]["marks"]}
assert kol["Fairy Flute in Kol"]["status"] == "now" and (kol["Fairy Flute in Kol"]["x"], kol["Fairy Flute in Kol"]["y"]) == (9, 6)
assert kol["To Alefgard (overworld)"]["goto"] == 1
gg = {m["name"]: m for m in at["maps"][0x1A]["marks"]}
assert any(n.endswith("Silver Harp") for n in gg) and gg["Silver Harp (Garin's Grave)"]["status"] == "later"
assert len(at["maps"][1]["areas"]) == 64 and "Slime" in at["maps"][1]["areas"][3 * 8 + 2][4][0]
end = AT(len(P.steps) - 1, range(1, 0x1E))
assert all(m["status"] in ("done", "now", "optional") for m in end["maps"][1]["marks"])
g = G(map=1, x=45, y=43)
live = AT(1, (5, 4, 1), g)
assert live["here"] == 1 and live["player"] == (45, 43) and live["maps"][1]["path"][-1] == (48, 41)
assert {m["name"]: m["status"] for m in live["maps"][1]["marks"]}["Brecconary"] == "now"
print("full-size map OK")

# the chime is made in code; the portraits and the news list are complete
import wave
from companion import avatars, sound
from companion.news import NEWS
w = wave.open(sound.path("trophy"), "rb")
assert w.getframerate() == sound.RATE and 0.8 < w.getnframes() / float(sound.RATE) < 1.6
w.close()
assert len(avatars.BUILT_IN) == 20 and len({s[0] for s in avatars.BUILT_IN}) == 20
assert all(len(avatars.portrait(s)) == avatars.N and all(len(r) == avatars.N for r in avatars.portrait(s)) for s in avatars.BUILT_IN)
assert len({str(avatars.portrait(s)) for s in avatars.BUILT_IN}) == 20
assert avatars.keep("x.bmp") == "Choose a PNG, GIF, JPEG or WebP picture" and not avatars.setting_ok({"id": 20})
assert NEWS[0]["title"] == "Version " + __import__("companion").VERSION
assert [n["date"] for n in NEWS] == sorted((n["date"] for n in NEWS), reverse=True)
# the shop's choices: one chime, one pop-up style, one frame in use at a time
from companion import discord
from companion.profile import ONE_OF, KINDS
ids = [i["id"] for i in SHOP]
assert len(ids) == len(set(ids)) and {i["kind"] for i in SHOP} == {k for k, _ in KINDS}
assert all(any(i["id"] == d and i["kind"] == k and i["price"] == 0 for i in SHOP) for k, d in ONE_OF.items())
assert all(i["id"] in sound.SOUNDS for i in SHOP if i["kind"] == "chime")
assert all(i["id"] in ("plain",) or i["id"] in __import__("companion.theme", fromlist=["x"]).TROPHY
           for i in SHOP if i["kind"] == "frame")
class _A:
    items = [{"id": "a", "points": 600}]; unlocked = {"a": 1}
    def count(self): return 1
    def points(self): return 600
pd = {}
pq = Profile(pd, {"g": _A()}, lambda: None)
assert pq.choice("chime") == "trophy" and pq.choice("frame") == "plain" and pq.level() == 4      # 600 + platinum 100
coin = next(i for i in SHOP if i["id"] == "coin"); banner = next(i for i in SHOP if i["id"] == "banner")
assert pq.buy(coin) and pq.choice("chime") == "coin" and pq.buy(banner) and pq.choice("popup") == "banner"
pq.use(next(i for i in SHOP if i["id"] == "trophy")); assert pq.choice("chime") == "trophy" and pq.owns("coin")
assert pq.spent() == 250 and not pq.buy(next(i for i in SHOP if i["id"] == "platinum"))        # needs level 7
pd["use"]["frame"] = "gold"; assert pq.choice("frame") == "plain"                                 # not owned: the default
for nm in sound.SOUNDS:
    w = wave.open(sound.path(nm), "rb"); assert 0.5 < w.getnframes() / float(sound.RATE) < 1.8; w.close()
# Discord's wire format, and a command without a reply reaching RetroArch
f = discord.frame(1, discord.command(discord.activity("Dragon Warrior", "Lv 9 · Kol · step 9 of 32", 100), pid=7))
op, n = __import__("struct").unpack("<II", f[:8]); body = json.loads(f[8:].decode("utf-8"))
assert (op, n) == (1, len(f) - 8) and body["cmd"] == "SET_ACTIVITY" and body["args"]["pid"] == 7
assert body["args"]["activity"] == {"details": "Dragon Warrior", "state": "Lv 9 · Kol · step 9 of 32", "timestamps": {"start": 100}}
assert not discord.Presence("").usable and discord.Presence("").set("x") is None
print("shop choices, Discord frame OK")
print("sound, portraits, news OK")
# updating: a newer release is found, downloaded, checked against its checksum and swapped in
from companion import update as UP
assert UP.parse("v0.10") == (0, 10) and UP.newer("v0.10", "0.9") and not UP.newer("v0.8", "0.8") and not UP.newer("nightly", "0.1")
assert UP.newer("1.0", "0.99") and not UP.newer("v0.7", "0.8") and UP.parse("") == ()
NEWEXE = b"MZ" + bytes(range(256)) * 40
REL = {"tag": "v9.1", "sum": __import__("hashlib").sha256(NEWEXE).hexdigest(), "assets": True}
class _Rel(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        base = "http://127.0.0.1:%d/files/" % self.server.server_address[1]
        if self.path == "/latest":
            body = json.dumps({"tag_name": REL["tag"], "body": "Notes of the release", "html_url": "https://example.org/rel",
                               "assets": [{"name": "RetroCompanion.exe", "browser_download_url": base + "RetroCompanion.exe"},
                                          {"name": "SHA256.txt", "browser_download_url": base + "SHA256.txt"}] if REL["assets"] else []}).encode()
        elif self.path == "/files/RetroCompanion.exe":
            body = NEWEXE
        elif self.path == "/files/SHA256.txt":
            body = ("%s  RetroCompanion.exe\n" % REL["sum"]).encode()
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
rel = http.server.HTTPServer(("127.0.0.1", 0), _Rel)
threading.Thread(target=rel.serve_forever, daemon=True).start()
RB = "http://127.0.0.1:%d" % rel.server_address[1]
info = UP.check("0.8", RB + "/latest", RB + "/files/")
assert info["version"] == "9.1" and info["notes"] == "Notes of the release" and info["url"].endswith("RetroCompanion.exe")
assert UP.check("9.1", RB + "/latest", RB + "/files/") is None and UP.check("10.0", RB + "/latest", RB + "/files/") is None
assert UP.check("0.8", RB + "/latest")["url"] == ""                 # files from anywhere but the project's releases are not taken
try:
    UP.check("0.8", RB + "/nothing"); raise SystemExit("a missing release did not fail")
except UP.UpdateError:
    pass
folder = tempfile.mkdtemp(); exe = os.path.join(folder, "RetroCompanion.exe")
with open(exe, "wb") as fh: fh.write(b"the old program")
new, old = UP.paths(exe)
assert os.path.basename(new) == "RetroCompanion.new.exe" and os.path.basename(old) == "RetroCompanion.old.exe"
seen_progress = []
assert UP.download(info, new, lambda d, t: seen_progress.append((d, t))) == new and seen_progress[-1] == (len(NEWEXE), len(NEWEXE))
assert UP.swap(exe, new) == exe and open(exe, "rb").read() == NEWEXE and open(old, "rb").read() == b"the old program"
UP.cleanup(exe); assert os.listdir(folder) == ["RetroCompanion.exe"] and UP.can_install(exe) == ""
REL["sum"] = "0" * 64                                               # a file that does not match its checksum is thrown away
try:
    UP.download(UP.check("0.8", RB + "/latest", RB + "/files/"), new); raise SystemExit("a wrong checksum was accepted")
except UP.UpdateError:
    assert not os.path.exists(new) and open(exe, "rb").read() == NEWEXE
REL["assets"] = False
try:
    UP.download(UP.check("0.8", RB + "/latest", RB + "/files/"), new); raise SystemExit("a release without files was accepted")
except UP.UpdateError:
    pass
assert "source" in UP.can_install()                                 # the tests run from source: nothing to replace
rel.shutdown(); print("update OK")
# tips: what the gear is worth, set against what the hero wears; every name a tip can be asked for exists
tp = DW.item_tips(G(gold=600, equip=0x8E, hp=20, mp=9, level=9))          # Hand Axe, Chain Mail, Large Shield
assert tp["Hand Axe"][:2] == ["Weapon · attack +15", "You are wearing it"]
assert tp["Broad Sword"][:4] == ["Weapon · attack +20", "+5 attack against your Hand Axe (+15)",
                                 "1500 G · sold in Rimuldar, Cantlin", "You have 600 G: 900 G short"]
assert tp["Copper Sword"][1] == "-5 attack against your Hand Axe (+15)" and tp["Copper Sword"][-1] == "A shop pays 90 G for it"
assert tp["Silver Shield"][1] == "+10 defense against your Large Shield (+10)" and "enough" in tp["Clothes"][3]
assert tp["Erdrick's Armor"][0] == "Armor · defense +28" and tp["Magic Armor"][0] == "Armor · defense +24"
assert tp["Herb"][0] == "Restores 23 to 30 HP" and "You carry 0" in tp["Herb"] and "24 G · sold in Brecconary, Garinham, Kol, Cantlin" in tp["Herb"]
assert tp["HEAL"][0] == "Spell · 4 MP · learned at level 3" and tp["HEALMORE"][-1] == "Not learned yet"
assert all(tp[n] for n in DW.WEAPONS + DW.ARMORS + DW.SHIELDS + list(DW.ITEMS.values()) + DW.SPELL_ORDER)
assert all(n in DW.PRICE for stock in DW.SHOPS.values() for n in stock)
assert [DW.PRICE[n] for n in DW.WEAPONS[1:]] == [10, 60, 180, 560, 1500, 9800, 2] and len(DW.ATK_BONUS) == len(DW.WEAPONS)
for town, stock in DW.SHOPS.items():                                     # the shop lists agree with the town notes
    notes = " ".join(DW.LOC[DW.TARGET_MAP[town]])
    assert all("%s %d" % (n, DW.PRICE[n]) in notes for n in stock), town
assert DW.stats_lines(G(level=5, exp=100, gold=1234, hp=9, maxhp=30, mp=0, maxmp=0)) == ["Lv 5  ·  120 XP to Lv 6  ·  G 1,234", "HP 9/30  ·  MP 0/0"]
import tempfile as _tf
from companion import retroarch as _ra
assert _ra.pace_settings(144) == {"vrr_runloop_enable": "true"} and _ra.pace_settings(60) == _ra.pace_settings(0) == {}
_c = os.path.join(_tf.mkdtemp(), "retroarch.cfg"); open(_c, "w").write('a = "1"\nvrr_runloop_enable = "true"\n')    # as RetroArch leaves it
assert _ra.put_back({"cfg": _c, "ours": _ra.pace_settings(144), "before": {"vrr_runloop_enable": "false"}})
assert open(_c).read() == 'a = "1"\nvrr_runloop_enable = "false"\n'
assert "the highest level" in DW.stats_lines(G(level=30, exp=65535))[0]
assert "tips" in P.view(None, Ctx(P.steps[0], 0, False)) and "You are wearing it" not in " ".join(DW.item_tips(None)["Club"])
# the figures in the tips are the ones in the game's code (checked whenever the ROM is at hand)
assert all(len(bytes.fromhex(hx)) >= 2 and 0xC000 <= a < 0x10000 for a, hx, _ in DW.CODE_FACTS)
rom_path = os.environ.get("RC_DW_ROM") or Store().game(P.id).get("rom") or ""
if os.path.isfile(rom_path):
    with open(rom_path, "rb") as fh:
        assert DW.code_facts(fh.read()) == [], DW.code_facts(open(rom_path, "rb").read())
    print("code facts agree with the ROM: %d of %d" % (len(DW.CODE_FACTS), len(DW.CODE_FACTS)))
    with open(rom_path, "rb") as fh:                    # the profile pictures: 16 x 16, a few colours each
        faces = DW.extract_faces(fh.read())
    people = {f[0] for f in DW.FACES}
    assert people <= set(faces) and all(len(faces[k]["rows"]) == 16 and 3 <= len(faces[k]["palette"]) <= 13
                                        for k in people)
    assert faces["hero"] != faces["hero0"] and faces["gwaelin"] != faces["carry"]
    assert len([k for k in faces if k.startswith("en")]) == 39 and all(len(faces["en%d" % n]["rows"]) <= 64 for n in range(39))
    sl = faces["en0"]                                   # the slime: its face in front of the shadow, black behind it
    assert sl["palette"]["."] == "#000000" and "#fcfcfc" in sl["palette"].values()
    assert faces["en28"]["palette"]["."] != "#000000"   # the all-black Demon Knight gets grey behind it
    print("profile pictures from the ROM OK (12 people, 39 monsters)")
# monsters open after their first defeat, the Dragonlord's first form with his achievement
av = {a["id"]: a for a in P.avatars({"kills": {"3": 2}})}
assert av["en3"]["open"] and not av["en0"]["open"] and av["en38"]["need"] == "dlord" and av["lorik"]["group"] == "People"
# a game's backgrounds join the shop; what was paid stays counted even if the game is gone
from companion.profile import game_items
gi = game_items(P)
assert {i["id"] for i in gi} == {"bg:dragon_warrior:" + b for b in ("alefgard", "tantegel", "charlock", "parade")}
pb = Profile({"owned": ["bg:dragon_warrior:tantegel"], "paid": {"bg:x:y": 70}}, {}, lambda: None)
pb.d["owned"].append("bg:x:y"); pb.extra = gi
assert pb.spent() == 150 + 70 and pb.owns("bg:dragon_warrior:tantegel") and pb.choice("background") == "nobg"
pb.use(pb.item("bg:dragon_warrior:tantegel")); assert pb.choice("background") == "bg:dragon_warrior:tantegel"
pb.extra = []; assert pb.choice("background") == "nobg"
if DW.DATA:
    assert len(P.background("alefgard")["rows"]) == 120 and P.background("nope") is None
assert all(n == "" or n in {a["id"] for a in DW.ACHIEVEMENTS} for n in (f[3] or "" for f in DW.FACES))
assert DW.code_facts(bytes(0x10000)) != []
assert tp["Fairy Water"][0] == "Keeps weak monsters away for 127 steps, the same as REPEL" and "127 steps" in tp["REPEL"][1]
assert DW.enemy_spells(0x01) == ["HURT 25% (3-10 damage)"] and DW.enemy_spells(0x06, 6) == ["HURTMORE 50% (20-30 damage in your armor)"]
assert DW.enemy_spells(0x0F, 6) == ["strong fire breath 75% (65-72 damage)"]            # Magic Armor does not ease fire
assert DW.enemy_spells(0x0F, 7) == ["strong fire breath 75% (42-48 damage in your armor)"]
assert DW.enemy_spells(0x62) == ["STOPSPELL 50%", "HURT 50% (3-10 damage)"]
print("tips OK")
# RetroArch's saves: the newest save state and the battery save, wherever the settings put them
from companion import retroarch as RA
home = tempfile.mkdtemp(); exe = os.path.join(home, "retroarch.exe"); open(exe, "w").close()
def touch(path, when):
    os.makedirs(os.path.dirname(path), exist_ok=True); open(path, "w").close(); os.utime(path, (when, when))
with open(os.path.join(home, "retroarch.cfg"), "w") as fh:
    fh.write('savestate_directory = ":\\states"\nsavefile_directory = "default"\nsavestates_in_content_dir = "false"\n')
N = "Dragon Warrior (USA)"
assert RA.save_files(exe, N) == RA.save_files(exe, "") == {"states": [], "battery": None, "battery_file": None}
touch(os.path.join(home, "states", "Mesen", N + ".state"), 1000); touch(os.path.join(home, "states", "Mesen", N + ".state7"), 3000)
touch(os.path.join(home, "states", "FCEUmm", N + ".state12"), 2000); touch(os.path.join(home, "states", N + ".state.auto"), 500)
touch(os.path.join(home, "states", "Mesen", N + ".state7.png"), 9000)                    # a thumbnail is not a save
touch(os.path.join(home, "states", "Mesen", "Dragon Warrior II (USA).state3"), 9000)     # nor is another game's
touch(os.path.join(home, "saves", "Mesen", N + ".srm"), 2500)
found = RA.save_files(exe, N)
assert found["states"] == [(7, 3000.0), (12, 2000.0), (0, 1000.0), ("auto", 500.0)] and found["battery"] == 2500.0
assert found["battery_file"].endswith(N + ".srm")
roms = tempfile.mkdtemp(); touch(os.path.join(roms, N + ".state2"), 4000)
assert RA.save_files(exe, N, os.path.join(roms, N + ".nes"))["states"][0] == (7, 3000.0)   # not looked for beside the ROM...
with open(os.path.join(home, "retroarch.cfg"), "w") as fh:
    fh.write('savestates_in_content_dir = "true"\n')
assert RA.save_files(exe, N, os.path.join(roms, N + ".nes"))["states"][0] == (2, 4000.0)   # ...unless RetroArch is set to
from companion.dashboard import App, fmt_time
assert App.save_text([(7, time.time())]).startswith("Slot 7 · ") and App.save_text([("auto", time.time())]).startswith("Auto save")
assert App.save_text([]) == "" and P.final_step == "dlord" and P.playthrough({}) is None
assert P.playthrough({"runs": {"aa-1": {"time": 4000.0, "deaths": 0}}, "last_run": "aa-1"}) == 4000.0
print("save states and play time OK")
# the last fight: the true form is drawn from CHR bank 0, and it is still a battle
hero = dict(map=6, level=19, hp=130, maxhp=130, mp=115, maxmp=115, atk=127, dfn=91, equip=0xFF, spells=0xFF, mods=0x03)
g = G(en_id=39, en_hp=130, en_stats=EN[39], chr=0, **hero)
assert g.in_battle and g.armor == 7 and "HEALMORE" in g.spells
assert not G(en_id=39, en_hp=130, en_stats=EN[39], chr=0, **dict(hero, map=1)).in_battle       # only on his floor
assert not G(en_id=39, en_hp=130, en_stats=EN[39], chr=0, story=0x04, **hero).in_battle        # and while he lives
assert not G(en_id=39, en_hp=130, en_stats=EN[39], chr=2, **hero).in_battle
assert not G(en_id=5, en_hp=10, en_stats=EN[5], chr=0, **hero).in_battle
assert G(en_id=38, en_hp=90, en_stats=EN[38], chr=3, **hero).in_battle
P._fight = None; b = P.view(g, Ctx(P.steps[0], 0, False))["battle"]; text = " | ".join(b["lines"])
assert b["title"] == "DRAGONLORD (TRUE FORM)   HP 130 / 130" and "Your hit: 6-13" in text, text
assert "strong fire breath 50% (42-48 damage in your armor)" in text and "Worst it can do in one turn: 48" in text
assert "HEALMORE when your HP is 48 or lower" in text and "more hits and" in text and "your MP is enough for 11" in text
assert b["short"] == "you hit 6-13 \u00b7 it hits up to 48", b["short"]
low = G(en_id=39, en_hp=60, en_stats=EN[39], chr=0, **dict(hero, hp=40, mp=20))
text = " | ".join(P.view(low, Ctx(P.steps[0], 0, False))["battle"]["lines"])
assert "your HP is 40: heal now" in text and "too few" in text, text
bare = G(en_id=39, en_hp=130, en_stats=EN[39], chr=0, **dict(hero, equip=0xE3, mods=0))
text = " | ".join(P.view(bare, Ctx(P.steps[0], 0, False))["battle"]["lines"])
assert "Worst it can do in one turn: 72" in text and "fire does 65-72" in text and "do not know HEALMORE" in text, text
assert "true form follows at once" in " ".join(P.view(G(en_id=38, en_hp=90, en_stats=EN[38], chr=3, **hero),
                                                         Ctx(P.steps[0], 0, False))["battle"]["lines"])
assert DW.heals_needed(130, 130, 10, 40) == 8 and DW.heals_needed(100, 10, 10, 40) == 0 and DW.heals_needed(50, 50, 10, 95) is None
P._fight = None
print("the last fight OK")
# the ending: seen when the hero steps in front of the king, and only once the Dragonlord is dead
gs3 = {}; pr3 = Progress(P, gs3, lambda: None); end = [s["id"] for s in P.steps].index("ending")
pr3.observe(G(map=4, x=10, y=8, level=20)); assert not pr3.is_done(end)                       # an ordinary visit
pr3.observe(G(map=4, x=10, y=9, level=20, story=6)); assert not pr3.is_done(end) and "dlord" in pr3.auto
pr3.observe(G(map=4, x=11, y=8, level=20, story=6)); assert pr3.is_done(end) and "ending" in gs3["done"]
pr3.observe(G(map=1, x=43, y=43, level=20, story=2)); assert not pr3.is_done(end)             # an older save loaded
path = P.route_for(G(map=1, x=48, y=48, level=20, story=6, mods=0x1B), P.steps[end]["goal"])
assert path and path[-1] == (4, 10, 8), path and path[-1]
# a save inside the game is told from RetroArch's own rewriting of the battery file
class Lib:                                                              # what App.beaten / App.game_saved need
    store, by_id, progress, dirty = Store(tempfile.mktemp()), {P.id: P}, {}, False
    def __init__(self): self._battery = {}; self.progress = {P.id: Progress(P, self.store.game(P.id), self.store.save)}
    beaten, game_saved = App.beaten, App.game_saved
L = Lib(); srm = os.path.join(home, "x.srm")
def battery(when, work=0, game=0, valid=0xC8):
    d = bytearray(0x2000); d[3] = work; d[0x35] = valid; d[0x68] = game
    with open(srm, "wb") as fh: fh.write(d)
    return L.game_saved(P.id, srm, when)
assert battery(100.0) is None and battery(110.0, work=3) is None        # there before we looked: the time is not known
assert battery(120.0, work=3, game=1) == 120.0 and battery(130.0, work=2, game=1) == 120.0
L._battery = {}; assert battery(140.0, work=1, game=1) == 120.0         # and it is remembered over a restart
L.store.game(P.id).pop("battery"); assert L.game_saved(P.id, None, None) is None and battery(150.0, valid=0) is None
assert battery(160.0, game=5) == 160.0                                  # the first save ever made
assert L.beaten(P.id) is None
L.progress[P.id].auto.add("dlord"); assert L.beaten(P.id) == {}
L.store.game(P.id)["beaten"] = {"time": 50.0, "when": 900.0}; assert L.beaten(P.id)["when"] == 900.0
b1 = {"beaten": {"time": 50.0, "when": 900.0}}
assert snapshot({"games": {P.id: b1}})["games"][P.id] == b1
assert merge_into(dict(b1), {"beaten": {"time": 80.0, "when": 950.0}}) == b1 == merge_into({"beaten": {"time": 80.0, "when": 950.0}}, b1)
assert merge_into({}, b1) == b1
print("the ending, saves inside the game, finished games OK")
# pictures: every PNG filter and colour kind the program reads, shrinking, covers, the share picture
import zlib, struct
from companion import png, covers, sharepic, avatars
from companion.profile import BADGES, badges, milestone_figures, SHOWCASE
w0, h0 = 7, 10; rgb = bytes((x * 31 + y * 17 + c * 50) & 255 for y in range(h0) for x in range(w0) for c in range(3))
def pack(rows, color, extra=b""):
    ch = lambda k, b: struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b) & 0xFFFFFFFF)
    return png.MAGIC + ch(b"IHDR", struct.pack(">IIBBBBB", w0, h0, 8, color, 0, 0, 0)) + extra + ch(b"IDAT", zlib.compress(b"".join(rows))) + ch(b"IEND", b"")
def filt(px, bpp):
    out, prev = [], bytes(w0 * bpp)
    for y in range(h0):
        ln, f = px[y * w0 * bpp:(y + 1) * w0 * bpp], y % 5
        a = lambda i: ln[i - bpp] if i >= bpp else 0
        c = lambda i: prev[i - bpp] if i >= bpp else 0
        def paeth(i):
            p = a(i) + prev[i] - c(i); d = [(abs(p - a(i)), 0, a(i)), (abs(p - prev[i]), 1, prev[i]), (abs(p - c(i)), 2, c(i))]
            return min(d)[2]
        guess = (lambda i: 0, a, lambda i: prev[i], lambda i: (a(i) + prev[i]) // 2, paeth)[f]
        out.append(bytes([f]) + bytes((ln[i] - guess(i)) & 255 for i in range(len(ln)))); prev = ln
    return out
assert png.read(pack(filt(rgb, 3), 2)) == (w0, h0, rgb) == png.read(png.write((w0, h0, rgb)))
rgba = b"".join(rgb[i:i + 3] + b"\x80" for i in range(0, len(rgb), 3)); assert png.read(pack(filt(rgba, 4), 6))[2] == rgb
idx = bytes(i % 3 for i in range(w0 * h0)); plte = bytes(range(9))
pal = struct.pack(">I", 9) + b"PLTE" + plte + struct.pack(">I", zlib.crc32(b"PLTE" + plte) & 0xFFFFFFFF)
assert png.read(pack(filt(idx, 1), 3, pal))[2] == b"".join(plte[i * 3:i * 3 + 3] for i in idx)
for bad in (b"GIF89a", png.MAGIC, png.write((w0, h0, rgb))[:60]):
    try: png.read(bad); raise SystemExit("a broken picture was read")
    except (ValueError, zlib.error): pass
assert png.shrink((4, 2, bytes([0, 0, 0, 100, 100, 100] * 4)), 2) == (2, 1, bytes([50] * 6)) and png.shrink((2, 1, bytes(6)), 5)[0] == 2
assert covers.address(P.cover) == ("https://raw.githubusercontent.com/libretro-thumbnails/Nintendo_-_Nintendo_Entertainment_System/"
                                   "master/Named_Boxarts/Dragon%20Warrior%20%28USA%29.png")
ra_home = tempfile.mkdtemp(); art = os.path.join(ra_home, "thumbnails", P.cover[0], "Named_Boxarts"); os.makedirs(art)
with open(os.path.join(art, P.cover[1] + ".png"), "wb") as fh: fh.write(png.write((300, 400, bytes(360000))))
covers.DIR = os.path.join(ra_home, "covers"); exe0 = os.path.join(ra_home, "retroarch.exe"); open(exe0, "w").close()
assert not covers.path(P.id) and covers.fetch(P, exe0) == covers.path(P.id)           # RetroArch's own copy is used, no net needed
assert png.read(open(covers.path(P.id), "rb").read())[0] == covers.WIDTH and png.read(open(covers.path(P.id, True), "rb").read())[0] == covers.SMALL
if sharepic.available():
    pic = sharepic.draw(dict(title="A very long name of a game that cannot fit on one line", head="Finished", beaten=True,
                             figures=[("Play time", "1 h")], trophies=[("gold", "x")], player="P", level="Level 1",
                             portrait=avatars.portrait(avatars.BUILT_IN[0]), banner=P.banner(), cover=None, accent=P.accent, site="s"))
    assert pic[:2] == (1200, 630) and len(pic[2]) == 1200 * 630 * 3 and len(set(pic[2][:1200 * 300])) > 10
# the showcase holds earned trophies only, a full one refuses more; milestones count over all games
pd2 = {}; PF2 = Profile(pd2, {P.id: AC}, lambda: None); ids = sorted(AC.unlocked)[:SHOWCASE + 1]
assert [PF2.show(P.id, i) for i in ids[:SHOWCASE]] == [""] * SHOWCASE and "Take one out" in PF2.show(P.id, ids[-1])
assert PF2.show(P.id, ids[0]) == "" and [a["id"] for _, a in PF2.showcase()] == ids[1:SHOWCASE]
AC.unlocked.pop("lv30", None); PF2.show(P.id, "lv30"); assert "lv30" not in [a["id"] for _, a in PF2.showcase()]   # not earned: never shown
fig = milestone_figures(505, {"bronze": 10, "silver": 9, "gold": 4, "platinum": 0}, {P.id: {"beaten": {"when": 1}, "playtime": 36000}, "x": {"playtime": True}})
assert fig == {"points": 505, "trophies": 23, "platinum": 0, "finished": 1, "hours": 10}
assert [b[0] for b in badges(fig) if b[3] >= b[4]] == ["first", "p500", "end1", "h10"] and len({b[0] for b in BADGES}) == len(BADGES)
assert merge_into({"showcase": ["a", "b"]}, {"showcase": ["b"]}) == {"showcase": ["b"]}
class R: _rarity = {"players": {P.id: 12}, "ach": {P.id: {"out": 3}}}
assert App.rarity_text(R, P.id, "out") == " \u00b7 25% of players" and App.rarity_text(R, P.id, "lv30") == " \u00b7 0% of players"
R._rarity["players"][P.id] = 4; assert App.rarity_text(R, P.id, "out") == ""            # too few players to say anything
print("pictures, covers, showcase, milestones, rarity OK")
from types import SimpleNamespace as NS
from companion.retroarch import dock_split
lay = lambda **k: App.layout_choice(NS(store=NS(settings=k)))
assert lay() == "docked" == lay(ra_layout="nonsense") and lay(ra_layout="window") == "window"   # nothing chosen: beside the game
game, strip = dock_split((0, 0, 1920, 1032), P.aspect)
assert game[2] == strip[0] and game[2] + strip[2] == 1920 and dock_split((0, 0, 1280, 1024), P.aspect) is None
print("layouts OK")
# the tables of the Guides tab: every row as wide as its heading, figures only in figure columns, and what the game tells
import json
def check_guides(tables):
    assert len({t["id"] for t in tables}) == len(tables) and json.dumps(tables)
    for t in tables:
        assert t["rows"] and t["title"] and all(kind in ("", "num", "yes") for _, kind in t["cols"]), t["id"]
        for r in t["rows"]:
            assert len(r["c"]) == len(t["cols"]) and all(isinstance(n, str) and n for n in r["n"]), (t["id"], r)
            for c, (_, kind) in zip(r["c"], t["cols"]):
                assert (c is None or type(c) is int) if kind == "num" else isinstance(c, (bool, str)) if kind == "yes" else isinstance(c, str), (t["id"], r)
    return {t["id"]: {r["c"][0]: r for r in t["rows"]} for t in tables}
T1 = check_guides(P.guides())
assert T1["gear"]["Erdrick's Sword"]["c"][1] == 40 and T1["gear"]["Flame Sword"]["c"][1:5] == [28, 9800, 4900, "Cantlin"]
assert P.guides.__func__ is not GamePlugin.guides and GamePlugin.guides(P) == []
if P.world is not None:
    assert len(T1["monsters"]) == 40 and T1["monsters"]["Slime"]["c"][1] == 3 and "Fairy Flute" in T1["treasures"]
    assert P.world.empty and P.tiles("no such set") is None
    bare, P.world = P.world, None
    assert "monsters" not in check_guides(P.guides()) and "rules" in check_guides(P.guides()); P.world = bare
class GA: sel, by_id, live_pid, live_state, store = P, {P.id: P}, None, None, NS(game=lambda i: {"ach_memo": {"kills": {"0": 7}}})
shown = App.guides(GA, P.id)["guides"]
check_guides(shown)
assert "Now" not in [c[0] for c in shown[0]["cols"]]                                # nothing worn: no such column
if P.world is not None:
    assert next(t for t in shown if t["id"] == "monsters")["rows"][0]["c"][-1] == 7
print("guides OK: %d tables" % len(shown))
print("ALL OK")
