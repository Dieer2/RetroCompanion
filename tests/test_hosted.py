"""Games that do not run in RetroArch, and the developer kit:  python tests/test_hosted.py

Needs nothing from any game. With GODOT=<path to a Godot 4 console program> the Godot kit is tried too."""
import http.client, json, os, shutil, subprocess, sys, tempfile, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
TMP = tempfile.mkdtemp()
os.environ.update(RC_DATA_DIR=TMP, RC_STORE=os.path.join(TMP, "store.json"), RETROARCH_PORT="55377")
from companion import hosted, link
from companion.dashboard import App, hotkeys_wanted
from companion.store import Store

# ---- the description of a game
d, bad = hosted.clean({"id": "Bad Id", "title": " A  game ", "kind": "rom", "year": "1977", "accent": "red",
                       "achievements": [{"id": "a", "title": "A", "points": 5000, "count": 3}, {"id": "a", "title": "again"}, 7],
                       "steps": [{"id": "s", "title": "S", "lines": "one"}]})
assert d["title"] == "A game" and not d["id"] and not d["kind"] and d["year"] is None and not d["accent"] and len(bad) == 4, bad
assert d["achievements"] == [dict(id="a", title="A", group="", text="", secret=False, points=50, count=3)] and d["steps"][0]["lines"] == ["one"]
assert hosted.clean([])[1]
assert hosted.split_args('-p "{folder}" --auto-detect', r"C:\My games\x\a.dat") == ["-p", r"C:\My games\x", "--auto-detect"]
assert hosted.dos_name(r"C:\My long games\TRY.COM") and hosted.dos_name(r"C:\x\a game.conf") and not hosted.dos_name(r"C:\x\Long name game.com")
assert hosted.args_for(r"C:\x\scummvm.exe").startswith("-p") and hosted.args_for("DOSBox.exe").endswith("-exit") and hosted.args_for("frotz.exe") == '"{file}"'
os.makedirs(TMP + "/f/sub"); open(TMP + "/f/sub/a.exe", "w").close(); open(TMP + "/out.exe", "w").close()
assert hosted.inside(TMP + "/f", "sub/a.exe") and not hosted.inside(TMP + "/f", "../out.exe") and not hosted.inside(TMP + "/f", TMP + "/out.exe")
print("descriptions OK")

# ---- the line: only with the key, only this computer's names, only the game's own folder
L = link.Link(0); S = link.Session("g", ["a", "n"], ["s"], root=os.path.join(ROOT, "sdk", "example"), have=lambda: {"earned": ["a"]})
base = L.open(S); port = L.port
def ask(path, body=None, host=None, method=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method or ("POST" if body is not None else "GET"), path, body, {"Host": host} if host else {})
    r = c.getresponse(); b = r.read(); c.close(); return r.status, b, r
T = "/g/" + S.token
assert L.server.server_address[0] == "127.0.0.1"
assert ask(T + "/rc/state")[0] == 200 and json.loads(ask(T + "/rc/state")[1])["earned"] == ["a"]
assert ask("/g/wrong/rc/state")[0] == ask("/")[0] == ask("/rc/state")[0] == 404
assert ask(T + "/rc/state", host="evil.example")[0] == 404 and ask(T + "/rc/state", host="g.localhost:%d" % port)[0] == 200
s, b, r = ask(T + "/index.html"); assert s == 200 and b"lamplighter" in b and r.getheader("Content-Type").startswith("text/html")
assert not r.getheader("Access-Control-Allow-Origin") and ask(T + "/")[0] == 200 and ask(T + "/companion.js")[2].getheader("Content-Type") == "text/javascript"
for p in ("/../README.md", "/%2e%2e/README.md", "/..%5cREADME.md", "/%2e%2e%5c..%5crun.py", "/C:/Windows/win.ini", "/sub%00x", "/nothing.html"):
    assert ask(T + p)[0] == 404, p
def ev(**k): s, b, _ = ask(T + "/rc/event", json.dumps(k)); return s, json.loads(b)
assert ev(type="achievement", id="a")[0] == 200 and ev(type="achievement", id="n", value=3)[0] == 200
assert ev(type="achievement", id="zzz")[0] == 400 and "zzz" in ev(type="achievement", id="zzz")[1]["error"] and ev(type="what")[0] == 400
assert ask(T + "/rc/event", "[1]")[0] == ask(T + "/rc/event", "{")[0] == 400 and ask(T + "/rc/event", "x" * 70000)[0] == 413
assert ev(type="achievement", id="n", value=float("inf"))[0] == 200 and ev(type="achievement", id=["a"])[0] == 400
ev(type="show", view={"location": "x" * 999, "junk": 1, "party": [{"text": "hp", "value": 5, "of": 10}, {"text": "no", "value": 1}], "battle": {"title": "B", "foes": 3}}, summary="S")
ev(type="log", text="one\ntwo"); ev(type="save", text="slot"); ev(type="hello", earned=["a", "nope"], steps=["s"]); ev(type="finished")
n = S.take(); assert set(n.earned) == {"a"} and n.count["n"] == 0 and n.done == ["s"] and n.log == ["one two"] and n.saved[0] == "slot" and n.finished
assert len(n.view["location"]) == link.MAX_TEXT and "junk" not in n.view and n.view["party"][0] == ("hp", .5, "body") and n.view["battle"]["foes"] == []
assert not S.take().earned and S.take().view["location"]
L.close(S); assert ask(T + "/rc/state")[0] == 404; L.stop()
print("the local line OK (key, names, folder, sizes)")

# ---- the library: adding, playing, what counts
app = App(store=Store(os.path.join(TMP, "store.json"))); app.runner.link = app.link = link.Link(0)
def pump(until, secs=20):
    end = time.time() + secs
    while time.time() < end:
        run = app.runner.running()
        if run: app.on_frame(app.runner.status(), run.id, app.runner.snapshot(), "")
        else:
            last = app.runner.last()
            if last: app.on_frame({"state": "PAUSED", "name": "", "crc": ""}, last[0].id, last[1], "")
            else: app.on_frame(None, None, None, None)
        app.model()
        if until(): return True
        time.sleep(0.1)
    return False
points = app.profile.earned()
game = os.path.join(TMP, "game"); os.makedirs(game)
shutil.copy(os.path.join(ROOT, "sdk", "python", "companion.py"), game)
open(os.path.join(game, "play.py"), "w").write("""
import sys, time
from companion import Companion
rc = Companion("mine.json", "1.0")
rc.unlock("a"); rc.progress("n", 2); rc.step("s"); rc.display({"location": "Mill", "nav": ["go on"]}, "Level 2"); rc.note("hello")
time.sleep(1.2); rc.progress("n", 5); rc.unlock("typo"); rc.saved("at the mill"); rc.finished(); rc.close(); print(rc.refused); sys.exit(0 if rc.active else 3)
""")
json.dump({"id": "mill_game", "title": "Mill", "accent": "#112233", "publisher": "Us", "steps": [{"id": "s", "title": "S"}, {"id": "t", "title": "T"}],
           "achievements": [{"id": "a", "title": "A", "points": 50}, {"id": "n", "title": "N", "count": 5}]}, open(game + "/retrocompanion.json", "w"))
f = app.game_form(None, "program", game + "/play.py"); assert f["described"] and f["title"] == "Mill" and f["publisher"] == "Us", f
f.update(kind="program", program="", args="")
assert "program" in app.save_game(f) and app.save_game(dict(f, file="nope")) and app.save_game(dict(f, kind="web", file="http://x.y/"))
f["program"] = sys.executable; f["args"] = '"{file}"'
assert app.save_game(f) == "" and app.sel.id == "mill_game" and "already" in app.save_game(f)
assert app.play() == "" and "Starting" in app.message
assert pump(lambda: app.live_pid == "mill_game" and app.store.game("mill_game").get("summary") == "Level 2")
m = app.model(); assert m["page"]["kind"] == "program" and m["conn"] == "Mill is playing" and m["page"]["running"] and "Starting" not in m["page"]["message"] and m["page"]["added"]
assert pump(lambda: app.live_pid is None and app.runner.plugin is None)
gs = app.store.game("mill_game")
assert set(gs["ach"]) == {"a", "n"} and gs["done"] == ["s"] and gs["beaten"] and gs["saved"][0] == "at the mill" and gs["playtime"] > 0.5, gs
assert any("hello" in t for _, t in gs["log"]) and json.load(open(game + "/mine.json"))["earned"] == ["a", "typo"]
assert app.profile.earned() == points and "mill_game" not in app.synced()["games"]          # an added game buys nothing
assert app.model()["page"]["save_notes"] == ["at the mill"] and app.saves_of("mill_game")["battery"]
print("a game of its own, with the Python kit OK")

# a program without a description; its launcher ends at once and leaves the game running
open(TMP + "/late.py", "w").write("import time; time.sleep(3)")
open(TMP + "/first.py", "w").write("import subprocess, sys, os; subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'late.py')])")
f = app.game_form(None, "program", TMP + "/first.py"); f.update(program=sys.executable, title="Zörk & co")
assert app.save_game(f) == "" and app.sel.id == "my_zork_co" and not app.sel.talks and app.model()["page"]["steps"] == []
app.play(); t0 = time.time(); assert pump(lambda: app.live_pid == "my_zork_co"); assert app.play() == "" and "already" in app.message
assert app.remove_game("my_zork_co") == "Close the game first"
assert pump(lambda: app.live_pid is None)
if sys.platform == "win32": assert time.time() - t0 > 2.5, "the game behind the launcher was lost"
assert app.store.game("my_zork_co")["playtime"] > (2 if sys.platform == "win32" else 0) and "my_zork_co" not in app.synced()["games"]
again = App(store=Store(os.path.join(TMP, "store.json"))) if app.store.save() is None else None
assert {"mill_game", "my_zork_co"} <= set(again.by_id) and again.ach["mill_game"].count() == 2
assert app.remove_game("my_zork_co") == "" and "my_zork_co" not in app.by_id and "my_zork_co" in app.store.data["games"] and "my_zork_co" not in app.synced()["games"] and app.remove_game("dragon_warrior")
# the overlay of every shape of game, and one that cannot be drawn: one window at most, never one per beat
class W:
    made = []; gone = False
    def __init__(self): W.made.append(self); self.sent = []
    def call_raw(self, js): self.sent.append(js)
    def call(self, *a): self.sent.append(a)
    def place(self, g): pass
    def show(self): pass
    def hide(self): pass
    def destroy(self): self.gone = True
class Sh:
    main = W()
    def overlay_window(self, *a): return W()
    popup_window = overlay_window
    def close_all(self): pass
app.shell = Sh()
now = {"state": "PLAYING", "name": "", "crc": ""}
A = [{"id": "a", "title": "A", "group": "", "text": "", "points": 5, "secret": False, "count": 0}]
for i, (steps, achs) in enumerate((([], A), ([{"id": "s", "title": "S", "ch": "", "lines": []}], []), ([{"id": "s", "title": "S", "ch": "", "lines": []}], A), ([], []))):
    q = hosted.HostedGame({"id": "shape%d" % i, "title": "Shape", "kind": "exe", "file": TMP + "/out.exe"}); q.steps, q.achievements = steps, achs
    app.plugins.append(q); app.by_id[q.id] = q; app.progress[q.id] = type(app.progress["mill_game"])(q, app.store.game(q.id), lambda: None)
    app.ach[q.id] = type(app.ach["mill_game"])(q, app.store.game(q.id), lambda: None)
    del W.made[:]; snap = link.Snapshot(); snap.earned = ["a"] if achs else []
    for _ in range(3): app.on_frame(now, q.id, snap, ""); app.watch_saves()
    assert len([w for w in W.made if not w.gone]) == (0 if q.talks is False else 1 + bool(achs)), (i, len(W.made))
    app.select(q.id)
    app.toggle_overlay() if app.overlay is None else [app.overlay.action(a) for a in ("next", "prev", "done", "compact", "atlas")]
    app.model(); app.watch_saves()
    if app.overlay: assert json.loads(app.overlay.win.sent[-1][10:-1])["played"], "play time in the bar"
    app.on_frame(None, None, None, None); assert app.live_pid is None and (app.overlay is None or not q.talks)
    if app.overlay: app.overlay.action("quit")
q.steps = A; q.view = lambda *a: 1 / 0; del W.made[:]
for _ in range(4):
    try: app.on_frame(now, q.id, link.Snapshot(), "")
    except ZeroDivisionError: pass
assert len(W.made) == 1 and W.made[0].gone, len(W.made)
app.on_frame(None, None, None, None); app.shell = None
q = hosted.HostedGame({"id": "quick", "title": "Quick", "kind": "program", "file": TMP + "/a.dat", "program": TMP + "/scummvm.exe"})
app.plugins.append(q); app.by_id[q.id] = q
for ago, told in ((1, True), (60, False)):          # a program that found nothing closes at once: say so
    app.say(""); app.live_pid, app.started = q.id, time.time() - ago
    app.on_frame(None, None, None, None); assert ("scummvm closed right after" in app.message) is told, app.message
app.plugins.remove(q); del app.by_id[q.id]; app.say("")
print("overlays of every kind of game OK")
os.remove(game + "/play.py"); app.select("mill_game"); assert app.play() == "rom"
assert hotkeys_wanted(True, "lashup.exe", ("retroarch", "lashup.exe")) and not hotkeys_wanted(True, "word.exe", ("retroarch",))
# a game that comes with the program: its achievements count, and no file beside it can change them
own = hosted.HostedGame({"id": "own", "title": "Own", "kind": "program", "file": game + "/companion.py", "achievements": [{"id": "x", "title": "X", "points": 5}]}, counted=True)
assert own.counted and [a["id"] for a in own.achievements] == ["x"]
assert "RC_LINK" not in hosted.child_env() and hosted.child_env("u")["RC_LINK"] == "u"
sys._MEIPASS = os.path.join(TMP, "_MEI1"); was = os.environ["PATH"]; os.environ["PATH"] = os.pathsep.join((TMP + os.sep + "_MEI1" + os.sep + "lib", was))
assert hosted.child_env()["PATH"] == was; os.environ["PATH"] = was; del sys._MEIPASS
assert open(os.path.join(ROOT, "sdk/web/companion.js"), "rb").read() == open(os.path.join(ROOT, "sdk/example/companion.js"), "rb").read()
ex, _, bad = hosted.read(os.path.join(ROOT, "sdk", "example")); assert ex and not bad
print("adding, following, removing OK")

# ---- the Godot kit
godot = os.environ.get("GODOT")
if godot:
    g = os.path.join(TMP, "godot"); shutil.copytree(os.path.join(ROOT, "sdk", "godot", "addons"), g + "/addons")
    open(g + "/project.godot", "w").write('config_version=5\n[application]\nconfig/name="rc_kit_test_%d"\nrun/main_scene="res://m.tscn"\n[autoload]\nCompanion="*res://addons/retro_companion/companion.gd"\n' % os.getpid())
    open(g + "/m.tscn", "w").write('[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://m.gd" id="1"]\n[node name="M" type="Node"]\nscript = ExtResource("1")\n')
    open(g + "/m.gd", "w").write('extends Node\nfunc _ready():\n\tget_tree().paused = true\n\tCompanion.unlock("a")\n\tCompanion.step("s")\n\tCompanion.progress("n", 4)\n\tfor i in 5: Companion.display({"stats": "HP %d" % i}, "Level %d" % i)\n\tCompanion.progress("typo", 1)\n\tCompanion.saved("camp")\n\tCompanion.refused.connect(func(w): print("REFUSED ", w))\n\tawait get_tree().create_timer(2.0).timeout\n\tprint("ACTIVE ", Companion.active)\n\tget_tree().quit()\n')
    L = link.Link(0); S = link.Session("g", ["a", "n"], ["s"]); url = L.open(S)
    run = lambda env: subprocess.run([godot, "--headless", "--path", g], env=env, capture_output=True, text=True, timeout=60)
    r = run(hosted.child_env()); assert "ACTIVE false" in r.stdout and "SCRIPT ERROR" not in r.stderr, r.stdout + r.stderr       # on its own
    r = run(hosted.child_env(url)); out = r.stdout + r.stderr
    assert "ACTIVE true" in out and "REFUSED" in out and "typo" in out and "SCRIPT ERROR" not in out, out
    n = S.take(); assert "a" in n.earned and "s" in n.done and n.count == {"n": 4} and n.view["stats"] == "HP 4" and n.summary == "Level 4" and n.saved[0] == "camp", vars(n)
    L.stop(); r = run(hosted.child_env(url)); assert "ACTIVE false" in r.stdout and "SCRIPT ERROR" not in r.stderr      # the companion has gone
    shutil.rmtree(os.path.join(os.environ.get("APPDATA", TMP), "Godot", "app_userdata", "rc_kit_test_%d" % os.getpid()), ignore_errors=True)
    print("the Godot kit OK, with, without and after the companion")
print("ALL OK")
