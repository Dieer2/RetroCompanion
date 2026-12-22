"""Dragon Warrior II: the parts that need no ROM, and, when its tables or the ROM are at hand, the rest.

RC_DW2_ROM=<path to the ROM> reads the tables from it first; without it the saved file of the program is used."""
import os, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from companion.overlay import Ctx
from companion.plugin import Progress
import games
import games.dragon_warrior_2 as M
from games.dw2 import data, state, steps, tips, world
P = M.PLUGIN

# the library: both games, and neither takes the other's name
both = {p.id: p for p in games.load_plugins(user=False)[0]}
assert list(both) == ["dragon_warrior", "dragon_warrior_2"]
for name, pid in (("Dragon Warrior (USA)", "dragon_warrior"), ("Dragon Warrior II (USA)", "dragon_warrior_2"),
                  ("Dragon Warrior 2", "dragon_warrior_2"), ("Dragon Warrior III (USA)", None), ("Dragon Warrior IV (USA)", None)):
    hit = [p.id for p in both.values() if p.matches({"state": "PLAYING", "system": "nes", "name": name, "crc": ""})]
    assert hit == ([pid] if pid else []), (name, hit)

ids = [s["id"] for s in P.steps]
assert len(set(ids)) == len(ids) and set(ids) == set(steps.DONE) and P.final_step in ids
assert len({a["id"] for a in P.achievements}) == len(P.achievements)


def memory(level=1, m=1, x=213, y=62, **more):
    """The least a running quest has in memory: one hero called AAAA on the world map."""
    ram, sram = bytearray(0x800), bytearray(0x2000)
    ram[0x16], ram[0x17], ram[0x31] = x, y, m
    ram[0x1F] = 0 if m == 1 else 1
    for i in range(4):
        ram[0x0113 + i] = 0x24
        ram[0x0186 + i] = 0x5F
    h = 0x062D
    ram[h] = 0x84
    ram[h + 3], ram[h + 14], ram[h + 17] = 28, 20, level
    for a, v in more.get("poke", {}).items():
        ram[a] = v
    first = state.name_codes(bytes(ram), 0)
    for k, a in enumerate(state.companions_of(first)):      # the two others have their names from the start
        codes = P.d["state"]["companions"][k][a] if P.d else [0x24] * 8
        for i in range(4):
            ram[(0x0118, 0x011D)[k] + i], ram[(0x018A, 0x018E)[k] + i] = codes[i], codes[4 + i]
    return [bytes(ram[a:a + n]) if a < 0x800 else bytes(sram[a - 0x6000:a - 0x6000 + n]) for a, n, _ in P.memory]


def ctx(pr):
    i = pr.current()
    return Ctx(P.steps[i], i, True, i, {s["id"] for k, s in enumerate(P.steps) if pr.is_done(k)}, pr.seen)


def through(blocks):
    P._last = None
    g = P.parse(blocks)
    assert g is not None
    pr = Progress(P, {}, lambda: None)
    pr.observe(g)
    memo = {}
    P.track(g, None, memo, 0.4)
    for a in P.achievements:
        P.achieved(a, g, memo)
    P.events(g, None)
    return g, pr, P.view(g, ctx(pr)), P.atlas(g, ctx(pr))


saved = P.d
P._use(None)                                                # nobody chose a ROM yet
assert P.parse([bytes(n) for _, n, _ in P.memory]) is None  # the title screen is not play
assert P.data_status() and P.banner() is None
g, pr, v, a = through(memory())
assert a is None and v["party"][0][0].startswith("AAAA") and "choose your Dragon Warrior II ROM" in v["warn"][-1]
assert P.summary(g) == "Lv 1 · Overworld" and pr.is_done(0)
for i, s in enumerate(P.steps):
    P.view(None, Ctx(s, i, True, i, set(), set()))
assert P.prepare(os.path.abspath(__file__)).startswith("That file is not Dragon Warrior II")
print("DW2 without a ROM OK")

P._use(saved)
rom = os.environ.get("RC_DW2_ROM")
if rom:
    with open(rom, "rb") as fh:
        raw = fh.read()
    assert data.code_facts(raw) == [] and data.fingerprint(data.extract(raw)) == data.FINGERPRINT
    P._use(data.extract(raw))
    print("DW2 tables read from the ROM, facts in its code agree")
    from games.dw2 import pictures
    pics = pictures.extract(raw)
    squares = {k: pics.pop(k) for k in list(pics) if k.startswith("_")}         # what the maps are drawn with
    assert set(squares) == {"_tiles", "_map_tiles", "_coast"} and squares["_tiles"] and squares["_coast"]
    assert len(pics) == 82 and all(len(p["rows"]) == len(p["rows"][0]) <= 104 for p in pics.values())
    assert all(p["palette"]["."] == "#000000" and len(p["palette"]) > 2 for p in pics.values())
    assert len(pics["m1"]["rows"]) < len(pics["m82"]["rows"])           # a Slime and Malroth
    print("DW2 monster pictures from the ROM OK (82)")
if P.world is None:
    print("DW2: no tables on this computer, the rest is left out (set RC_DW2_ROM)")
    sys.exit(0)
g, pr, v, a = through(memory())
assert "Route" not in " ".join(v["nav"])                    # level 3 has no place
assert v["location"] == "Overworld  (3 south of Midenhall Castle)", v["location"]
assert any("Slime" in n for n in v["notes"]) and v["map"]["wrap"] and set(a["maps"]) == set(world.MAPS)
av = {x["id"]: x for x in P.avatars({"kills": {"1": 2}})}
assert len(av) == 82 and av["m1"]["open"] and not av["m82"]["open"] and av["m82"]["how"] == "Defeat Malroth"
assert av["m1"]["how"] == "Defeat a Slime" and not any(x["open"] for x in P.avatars())
W = P.world
g = P.parse(memory(level=3))
path = W.route(g, ("tile", 0x05, 5, 5))
assert path and path[-1] == (5, 5, 5) and not path.doors
assert {m for m, _, _ in path} == {1, 5}                    # round the castle, not through it
none = [s["id"] for s in P.steps if s.get("goal") and s["goal"][1] not in world.MAPS]
assert none == []
low = through(memory(level=3, poke={0x062D + 14: 3}))[2]
assert any("Low HP" in w for w in low["warn"]) and low["party"][0][2] == "warn"
v3, need = through(memory(level=3))[2], tips.book(P.d).T["levels"][state.HEROES[0]][3][1] - g.party[0].exp
assert v3["stats"][0].startswith("Lv 3  ·  %s XP to Lv 4  ·  G " % "{:,}".format(need)) and v3["short"]["level"].endswith("XP to Lv 4"), v3["stats"]
assert " Lv " not in v3["party"][0][0] and not any("XP to Lv" in x for x in v3["self"])       # said once, at the top
v3 = through(memory(level=3, poke={0x063F: 0x84, 0x063F + 3: 20, 0x063F + 14: 20, 0x063F + 17: 1}))[2]
assert v3["stats"][0].startswith("G ") and v3["stats"][1].startswith("Next level: AAAA %s XP  ·  " % "{:,}".format(need)), v3["stats"]
assert len(v3["party"]) == 2 and all("  Lv " in x[0] for x in v3["party"])
print("DW2 with the tables OK: route to Leftwyne %d steps" % path.steps)
# Three Slimes, one is running away (seen on a real RetroArch, 2026-12-21): until its message is closed it still has its
# place in the table, but it is off the count and out of its group.
from games.dw2 import battle as FB
def slimes(count, group_of_c, place_of_c=2):
    m = {0x8E: 0xFF, 0x98: 0}
    for k in range(4):
        m.update({FB.GROUPS + 11 * k + i: 0xFF for i in range(9)}); m[FB.GROUPS + 11 * k + 9] = 0
    m.update({FB.GROUPS + 33: 1, FB.GROUPS + 34: 0, FB.GROUPS + 35: 1, FB.GROUPS + 36: place_of_c, FB.GROUPS + 42: count})
    for s in range(3):
        m.update({FB.SLOTS + 7 * s + 2: s + 1, FB.SLOTS + 7 * s + 3: 3, FB.SLOTS + 7 * s + 4: 5})
    m[FB.SLOTS + 14 + 3] = group_of_c
    return lambda a: m.get(a, 0)
for n, state in ((3, slimes(3, 3)), (2, slimes(2, 0xFF)), (2, slimes(2, 0xFF, 0xFF))):
    assert FB.in_battle(state) and [x["slot"] for _, x in FB.living(FB.parse(state))] == list(range(n))
assert not FB.in_battle(slimes(2, 3))                  # a table that does not agree with itself is still no battle
print("a monster that runs away OK")
# the tables of the Guides tab
import json
def tables(q, *a):
    out = q.guides(*a)
    for t in out:
        assert t["rows"] and all(len(r["c"]) == len(t["cols"]) for r in t["rows"]) and json.dumps(t), t["id"]
    return {t["id"]: {(r["g"], r["c"][0]): r["c"] for r in t["rows"]} for t in out}
T2 = tables(P, g, {"kills": {"1": 5}})
worn = {k[1]: c for k, c in T2["gear"].items()}
assert [bool(x) for x in worn["Full Plate Armor"][1:4]] == [bool(x) for x in worn["Steel Shield"][1:4]] == [True, False, False]
assert [bool(x) for x in worn["Magic Armor"][1:4]] == [True, True, False] and worn["Iron Spear"][4:6] == [20, 770]
assert T2["monsters"][("", "Slime")][-1] == 5 and len(T2["monsters"]) == len({m["name"] for m in P.d["monsters"]["monsters"]})
assert sorted(P.world.empty[9]) == [(11, 6), (12, 3)]          # Moonbrooke: two chests that hold nothing
assert ("Moonbrooke Castle", "Empty") in T2["treasures"]
print("guides OK: %d tables" % len(T2))
print("ALL OK")
