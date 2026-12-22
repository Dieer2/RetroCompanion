"""Games that do not run in RetroArch: a program of their own, a file for an interpreter or an
emulator, or a page.

    exe       Play starts the game's program
    program   Play starts another program with the game's file (ScummVM, DOSBox, a Z-machine
              interpreter, any stand-alone emulator)
    web       Play opens a page in a window of the companion: a folder on this computer
              (an emulator written for the browser, a game exported for the web), or an https address

The companion counts the play time of all of them. A game that uses the developer kit (sdk/) also
reports achievements, steps, saves and what the overlay should show; what it has is described in a
file next to the game, retrocompanion.json (see sdk/README.md). HostedGame turns that description
into a GamePlugin, so the library, the overlay and the profile treat it like any other game.
"""
import json
import os
import re
import subprocess
import sys
import unicodedata

from .link import Session, Snapshot
from .plugin import GamePlugin

FILE = "retrocompanion.json"
KINDS = ("exe", "program", "web")
SYSTEM = {"exe": "PC", "program": "Interpreter", "web": "Browser"}
DEFAULT_ARGS = '"{file}"'
# How known programs want to be started. ScummVM and DOSBox: from their documentation, tried with ScummVM 2026.4.0 and DOSBox 0.74-3.
ARGS = (("scummvm", '-p "{folder}" --auto-detect'), ("dosbox", '"{file}" -exit'))
PICTURES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
MAX_POINTS = 50         # of one achievement


def slug(title):
    s = unicodedata.normalize("NFKD", str(title)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:40] or "game"


def args_for(program):
    name = os.path.basename(program or "").lower()
    return next((a for k, a in ARGS if name.startswith(k)), DEFAULT_ARGS)


def dos_name(file):
    """Whether DOSBox can start this file: a longer name makes it close at once without a word. Folders may have any name."""
    return bool(re.match(r"^[^\s.]{1,8}(\.[^\s.]{1,3})?$", os.path.basename(file))) or file.lower().endswith(".conf")


def split_args(template, file):
    """The arguments as a list: words, or anything between double quotes, with {file} and {folder} filled in."""
    out = []
    for m in re.finditer(r'(?:[^\s"]|"[^"]*")+', template or ""):
        out.append(m.group().replace('"', "").replace("{file}", file).replace("{folder}", os.path.dirname(file)))
    return out


def _str(d, key, n):
    return " ".join(str(d.get(key) or "").split())[:n]


def clean(d):
    """A game's description, checked: (what was understood, [what is wrong with it])."""
    if not isinstance(d, dict):
        return {}, ["the description has to be one JSON object"]
    bad = []
    out = {k: _str(d, k, n) for k, n in (("id", 40), ("title", 80), ("publisher", 80), ("blurb", 400), ("start", 200),
                                        ("picture", 200), ("kind", 10), ("system", 20))}
    if out["id"] and not re.match(r"^[a-z0-9_]{2,40}$", out["id"]):
        bad.append("id: only small letters, digits and _ (2 to 40 of them)")
        out["id"] = ""
    if not out["title"]:
        bad.append("title is missing")
    if out["kind"] and out["kind"] not in KINDS:
        bad.append("kind: one of %s" % ", ".join(KINDS))
        out["kind"] = ""
    out["year"] = d["year"] if isinstance(d.get("year"), int) and not isinstance(d.get("year"), bool) else None
    out["accent"] = d["accent"] if re.match(r"^#[0-9a-fA-F]{6}$", str(d.get("accent") or "")) else ""
    out["aspect"] = d["aspect"] if isinstance(d.get("aspect"), (int, float)) and 0.5 <= d["aspect"] <= 3 else 4 / 3.0
    for key, most in (("achievements", 300), ("steps", 300)):
        rows, ids = [], set()
        for i, a in enumerate(d[key] if isinstance(d.get(key), list) else ()):
            a = a if isinstance(a, dict) else {}
            r = {"id": _str(a, "id", 40), "title": _str(a, "title", 80)}
            if not r["id"] or not r["title"] or r["id"] in ids or len(rows) >= most:
                bad.append("%s, number %d: needs an id of its own and a title" % (key, i + 1))
                continue
            ids.add(r["id"])
            if key == "achievements":
                p, c = a.get("points", 10), a.get("count")
                r.update(group=_str(a, "group", 40), text=_str(a, "text", 200), secret=bool(a.get("secret")),
                         points=max(1, min(MAX_POINTS, p)) if isinstance(p, int) else 10,
                         count=c if isinstance(c, int) and c > 1 else 0)
            else:
                ls = a.get("lines")
                r.update(ch=_str(a, "chapter", 60),
                         lines=[" ".join(str(x).split())[:400] for x in (ls if isinstance(ls, list) else [ls] if ls else [])][:12])
            rows.append(r)
        out[key] = rows
    return out, bad


def read(path):
    """The description of the game in a folder (or beside a file): (description, folder, [errors]); description is None when
    there is none."""
    folder = path if os.path.isdir(path) else os.path.dirname(path)
    f = os.path.join(folder, FILE)
    if not os.path.isfile(f):
        return None, folder, []
    try:
        with open(f, encoding="utf-8-sig") as fh:
            d, bad = clean(json.loads(fh.read(1 << 20)))
    except (OSError, ValueError) as exc:
        return None, folder, ["%s could not be read (%s)" % (FILE, exc)]
    return d, folder, bad


def inside(folder, name):
    """A file of the game's own folder, or '' (nothing outside of it, nothing that is not there)."""
    if not folder or not name or os.path.isabs(name) or ".." in name.replace("\\", "/").split("/"):
        return ""
    f = os.path.normpath(os.path.join(folder, name))
    return f if os.path.isfile(f) else ""


class HostedGame(GamePlugin):
    """A game started without RetroArch, made from its description. `entry` is what the library keeps of it
    (kind, file, program, args and the texts typed in); a retrocompanion.json beside the game goes first.

    counted: its achievements count for the player's level and are sent to the server. Only for games that come
    with the program (games/__init__.py), since anybody can write a description."""

    poll_seconds = 0.4

    def __init__(self, entry, counted=False):
        self.counted = counted
        self.entry = dict(entry)
        self.errors = []
        self.load()

    def load(self):
        e = self.entry
        f = "" if self.is_address(e.get("file")) else e.get("file") or ""
        d, self.folder, self.errors = read(f) if f and not self.counted else (None, os.path.dirname(f), [])
        own, bad = clean(e)
        self.described = d is not None
        d = d or own
        self.id = e.get("id") or d["id"] or own["id"]
        self.kind = e.get("kind") if e.get("kind") in KINDS else d["kind"] or "exe"
        self.title = own["title"] or d["title"] or self.id
        self.system = d["system"] or SYSTEM[self.kind]
        self.year, self.publisher = own["year"] or d["year"], own["publisher"] or d["publisher"]
        self.blurb, self.accent, self.aspect = d["blurb"], d["accent"] or "#b39bff", d["aspect"]
        self.achievements, self.steps = d["achievements"], d["steps"]
        self.final_step = ""
        pic = e.get("picture") or ""
        self.picture = pic if os.path.isfile(pic) else inside(self.folder, d["picture"])
        if os.path.splitext(self.picture)[1].lower() not in PICTURES:
            self.picture = ""

    @staticmethod
    def is_address(s):
        return str(s or "").lower().startswith(("https://", "http://"))

    @property
    def talks(self):
        """It has something for the overlay to show."""
        return bool(self.steps or self.achievements)

    # -- the contract ------------------------------------------------------------
    def matches(self, status):
        return False                    # never what RetroArch is running

    def parse(self, blocks):
        return blocks                   # the Snapshot itself (link.py)

    def observe(self, state, seen):
        seen.update(state.done)

    def step_done(self, step, state, seen):
        return step["id"] in seen

    def summary(self, state):
        return state.summary

    def track(self, state, prev, memo, dt):
        got = memo.setdefault("earned", [])
        got += [a for a in state.earned if a not in got]
        count = memo.setdefault("count", {})
        for k, v in state.count.items():
            count[k] = max(int(v), count.get(k, 0))

    def achieved(self, ach, state, memo):
        if ach["id"] in memo.get("earned", ()):
            return (ach["count"], ach["count"]) if ach.get("count") else True
        return (memo.get("count", {}).get(ach["id"], 0), ach["count"]) if ach.get("count") else False

    def events(self, state, prev):
        return state.log

    def view(self, state, ctx):
        return state.view if state is not None else {}


# ---------------------------------------------------------------- starting and following it
def child_env(link=None):
    """The environment for a game: without what the built program (PyInstaller) left in it, with the link."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI")) and k != "RC_LINK"}
    own = getattr(sys, "_MEIPASS", "")              # the built program's unpacked files
    if own:
        env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep)
                                      if not os.path.normcase(p).startswith(os.path.normcase(own)))
    if link:
        env["RC_LINK"] = link
    return env


class Job:
    """The started program and everything it starts, so that a game behind a small launcher program is still
    followed when the launcher has ended (a Windows job object; elsewhere the process alone)."""

    def __init__(self, args, cwd, env):
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.kernel32.SetDllDirectoryW(None)       # a built program's own folder is not for the game
        self.proc = subprocess.Popen(args, cwd=cwd or None, env=env)
        self.job = None
        if sys.platform == "win32":
            k = self._kernel()
            job = k.CreateJobObjectW(None, None)
            if job and k.AssignProcessToJobObject(job, int(self.proc._handle)):
                self.job = job

    @staticmethod
    def _kernel():
        import ctypes
        from ctypes import wintypes as w
        k = ctypes.WinDLL("kernel32")
        k.CreateJobObjectW.restype = w.HANDLE
        k.CreateJobObjectW.argtypes = (w.LPVOID, w.LPCWSTR)
        k.AssignProcessToJobObject.argtypes = (w.HANDLE, w.HANDLE)
        k.QueryInformationJobObject.argtypes = (w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD, w.LPVOID)
        k.CloseHandle.argtypes = (w.HANDLE,)
        return k

    def running(self):
        if self.proc.poll() is None:
            return True
        if not self.job:
            return False
        import ctypes
        # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION: four 64-bit times, then faults, processes, active, terminated
        buf = (ctypes.c_uint32 * 12)()
        k = self._kernel()
        ok = k.QueryInformationJobObject(self.job, 1, buf, ctypes.sizeof(buf), None)
        if ok and buf[10] > 0:
            return True
        k.CloseHandle(self.job)             # the game goes on without it, nothing is ended by this
        self.job = None
        return False


class Page:
    """A game in a window of the companion."""

    def __init__(self, win):
        self.win = win

    def running(self):
        return not self.win.gone


class Runner:
    """The game that is running now, if it is one of these. One at a time."""

    def __init__(self, link):
        self.link = link
        self.plugin = self.session = self.what = None

    def start(self, p, have=None, page=None):
        """Start game p. page(title, url) opens a window and returns its Win. '' or why it did not work."""
        e, file = p.entry, p.entry.get("file") or ""
        remote = p.is_address(file)
        if remote and (p.kind != "web" or not file.lower().startswith("https://")):
            return "The address has to start with https://"
        if not remote and not os.path.isfile(file):
            return "file"
        file = file if remote else os.path.normpath(file)       # DOSBox does not find a file written with /
        s = Session(p.id, [a["id"] for a in p.achievements], [x["id"] for x in p.steps],
                    root=os.path.dirname(file) if p.kind == "web" and not remote else None, have=have)
        try:
            if p.kind == "web":
                if page is None:
                    return "There is no window to open the game in"
                if remote:                                  # somebody else's page gets no line to the companion
                    what = Page(page(p.title, file))
                else:
                    self.link.open(s)
                    from urllib.parse import quote
                    host = p.id.replace("_", "-").strip("-") + ".localhost"     # each game's saved data apart
                    what = Page(page(p.title, self.link.address(s, host) + "/" + quote(os.path.basename(file))))
            else:
                if p.kind == "program":
                    prog = e.get("program") or ""
                    if not os.path.isfile(prog):
                        return "program"
                    if os.path.basename(prog).lower() == "dosbox.exe" and not dos_name(file):
                        return "DOSBox opens only files with a DOS name, at most 8 letters and 3 after the dot. " \
                               "Rename %s, or choose another file of the game" % os.path.basename(file)
                    args = [prog] + split_args(e.get("args") or args_for(prog), file)
                else:
                    args = [file] + split_args(e.get("args"), file)
                what = Job(args, os.path.dirname(file), child_env(self.link.open(s)))
        except OSError as exc:
            self.link.close(s)
            if getattr(exc, "winerror", 0) == 740:
                return "Windows runs this program only as administrator, and the companion does not start programs that way"
            return "It could not be started: %s" % exc
        self.plugin, self.session, self.what = p, s, what
        return ""

    def running(self):
        """The game being played, or None. Called from the polling thread."""
        if self.what is None:
            return None
        if not self.what.running():
            self.link.close(self.session)
            self.what = None                # the last news stays to be taken once more
            return None
        return self.plugin

    def last(self):
        """(game, its last news) once, after it has ended."""
        if self.what is not None or self.session is None:
            return None
        p, s = self.plugin, self.session
        self.plugin = self.session = None
        return p, s.take()

    def snapshot(self):
        return self.session.take() if self.session else Snapshot()

    def status(self):
        return {"state": "PAUSED" if self.session and self.session.paused else "PLAYING", "name": self.plugin.title, "crc": ""}
