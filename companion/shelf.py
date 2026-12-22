"""The free games: fetching one from the internet, putting it into the library and deleting it again.

The list itself (games/free.py) comes with the program, together with the size and the SHA-256 of every file, so
neither a changed server nor a changed page can make the companion unpack anything else. Files come from the
address their makers publish them at; what this project packed itself comes from its own site.

    ~/RetroCompanion/installed/<id>        a game; <id>.json beside it lists the files that were unpacked
    ~/RetroCompanion/installed/_<engine>   a program several games need (an interpreter, an emulator)
    ~/RetroCompanion/saves/<id>            what the player made: saved games, settings. Never deleted from here

A game is written as a dict:
    id, title, year, publisher, group, blurb, keys, licence, source (its page), credit
    files    [address or {"url", "keep": leave it packed, "to": a folder inside the game's folder, "only": [prefixes]}]
    engine   the id of an entry of the engines it needs
    kind     exe, program or web (hosted.py); `start` is its file, `args` what it is started with. {folder}, {file},
             {saves} and {engine} are filled in
    seed     {name: text}: files put into the saves folder when they are not there yet
    accept   terms the player has to agree to before the download
"""
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile

PICS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "free")      # <id>.webp: what it looks like
HOME = os.path.join(os.path.expanduser("~"), "RetroCompanion")
AGENT = "RetroCompanion"            # says nothing about the player
SPARE = 200 << 20                   # this much stays free on the disk
ARCHIVES = (".zip", ".7z", ".exe")


class ShelfError(Exception):
    pass


class Stopped(Exception):
    pass


def file_name(url):
    return url.rsplit("/", 1)[-1].split("?")[0]


def picture(gid):
    p = os.path.join(PICS, gid + ".webp")
    return p if os.path.isfile(p) else ""


def rows(entry):
    """The files of an entry, each as a dict."""
    return [{"url": f} if isinstance(f, str) else f for f in entry["files"]]


def safe(name):
    """A path from inside an archive with / between its parts, or None when it would leave the folder."""
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".")]
    if not parts or ".." in parts or ":" in name or name.startswith(("/", "\\")):
        return None
    return "/".join(parts)


def top_folder(names):
    """'name/' when everything in an archive lies in one folder of that name."""
    tops = {n.split("/")[0] for n in names}
    return tops.pop() + "/" if len(tops) == 1 and all("/" in n for n in names) else ""


def remove_tree(path):
    """Delete a folder of ours; read-only files too."""
    def again(fn, p, _):
        try:
            os.chmod(p, 0o700)
            fn(p)
        except OSError:
            pass
    if os.path.isdir(path):
        shutil.rmtree(path, onerror=again)


class Shelf:
    def __init__(self, catalogue, home=None, changed=None):
        self.games = {g["id"]: g for g in catalogue["games"]}
        self.engines = catalogue["engines"]
        self.files = catalogue["files"]         # address -> (size, SHA-256, size when unpacked)
        self.root = os.path.join(home or os.environ.get("RC_FREE_DIR") or HOME, "installed")
        self.saves = os.path.join(os.path.dirname(self.root), "saves")
        self.changed = changed or (lambda gid, ok: None)     # called from the worker when a game came in or failed
        self.lock = threading.Lock()
        self.jobs = {}                          # id -> {"state", "done", "total", "error"}
        self.q = queue.Queue()
        self.thread = None
        self._installed = {}
        self.look()

    # -- what is there -----------------------------------------------------------
    def entry(self, key):
        return self.engines[key[1:]] if key.startswith("_") else self.games[key]

    def folder(self, key):
        return os.path.join(self.root, key)

    def look(self):
        """Read what is installed. Leftovers of a download that was cut off are cleared away, once they are old enough not to
        belong to a second companion that is fetching right now."""
        got = {}
        for name in os.listdir(self.root) if os.path.isdir(self.root) else ():
            full = os.path.join(self.root, name)
            if name.endswith(".part"):
                if time.time() - os.path.getmtime(full) > 3600:
                    remove_tree(full)
            elif name.endswith(".json") and os.path.isdir(full[:-5]):
                try:
                    with open(full, encoding="utf-8") as fh:
                        got[name[:-5]] = json.load(fh)
                except (OSError, ValueError):
                    pass
        self._installed = got

    def installed(self, gid):
        g = self.games.get(gid)
        return bool(g and gid in self._installed and (not g.get("engine") or "_" + g["engine"] in self._installed)
                    and os.path.isfile(self.start_file(gid)))

    def start_file(self, gid):
        return os.path.join(self.folder(gid), *self.games[gid]["start"].split("/"))

    def version(self, key):
        """Changes when one of the files of an entry does."""
        return hashlib.sha256("".join(self.files[f["url"]][1] for f in rows(self.entry(key))).encode()).hexdigest()[:16]

    def outdated(self, gid):
        return self.installed(gid) and any(self._installed[k].get("version") != self.version(k) for k in self.needs(gid))

    def needs(self, gid):
        e = self.games[gid].get("engine")
        return (["_" + e] if e else []) + [gid]

    def missing(self, gid):
        return [k for k in self.needs(gid) if k not in self._installed or self._installed[k].get("version") != self.version(k)
                or (k == gid and not self.installed(gid))]

    def size(self, gid):
        """(bytes to fetch now, bytes on the disk afterwards)."""
        fs = [self.files[f["url"]] for k in self.missing(gid) or self.needs(gid) for f in rows(self.entry(k))]
        return sum(f[0] for f in fs), sum(f[2] for f in fs)

    def used(self):
        """Bytes of everything installed."""
        return sum(m.get("size", 0) for m in self._installed.values())

    def free(self):
        p = self.root
        while not os.path.isdir(p):
            p = os.path.dirname(p)
        return shutil.disk_usage(p).free

    def hosted(self, gid):
        """The game as an entry for hosted.HostedGame."""
        g = self.games[gid]
        fill = {"{folder}": self.folder(gid), "{saves}": os.path.join(self.saves, gid), "{engine}": self.folder("_" + g["engine"]) if g.get("engine") else ""}
        args, program = g.get("args") or "", ""
        if g.get("engine"):
            e = self.engines[g["engine"]]
            program = os.path.join(self.folder("_" + g["engine"]), *e["program"].split("/"))
            args = g.get("args") or e.get("args") or ""
        args = args.replace("{more}", g.get("more") or "")
        for k, v in fill.items():
            args = args.replace(k, v)
        return {"id": gid, "kind": g.get("kind") or ("program" if program else "exe"), "file": self.start_file(gid),
                "program": program, "args": args, "title": g["title"], "year": g.get("year"), "publisher": g.get("publisher", ""),
                "blurb": g.get("blurb", ""), "system": g.get("system") or (self.engines[g["engine"]]["title"] if g.get("engine") else ""), "picture": picture(gid), "accent": g.get("accent", "")}

    # -- fetching ----------------------------------------------------------------
    def install(self, gid):
        """Put a game on the list of downloads. '' or why not."""
        if gid not in self.games:
            return "There is no such game"
        with self.lock:
            if self.jobs.get(gid, {}).get("state") in ("waiting", "fetching", "unpacking"):
                return ""
            self.jobs[gid] = {"state": "waiting", "done": 0, "total": self.size(gid)[0], "error": "", "stop": False}
            self.q.put(gid)
            if self.thread is None or not self.thread.is_alive():
                self.thread = threading.Thread(target=self._work, daemon=True)
                self.thread.start()
        return ""

    def cancel(self, gid):
        with self.lock:
            if gid in self.jobs:
                self.jobs[gid]["stop"] = True
                if self.jobs[gid]["state"] in ("waiting", "failed"):
                    del self.jobs[gid]

    def busy(self):
        return any(j["state"] != "failed" for j in list(self.jobs.values()))

    def _work(self):
        while True:
            try:
                gid = self.q.get(timeout=20)
            except queue.Empty:
                with self.lock:
                    if self.q.empty():
                        self.thread = None
                        return
                continue
            job = self.jobs.get(gid)
            if job is None or job["state"] != "waiting":        # cancelled while it waited
                continue
            ok, err = False, ""
            try:
                self._bring(gid, job)
                ok = True
            except Stopped:
                pass
            except ShelfError as exc:
                err = str(exc)
            except OSError as exc:
                err = "It could not be written to the disk (%s)" % exc
            except Exception as exc:
                err = "It could not be installed (%s)" % exc
            self.look()
            with self.lock:
                if err:
                    job.update(state="failed", error=err)
                else:
                    self.jobs.pop(gid, None)
            self.changed(gid, ok)

    def _bring(self, gid, job):
        todo = self.missing(gid)
        fs = [self.files[f["url"]] for k in todo for f in rows(self.entry(k))]
        job.update(state="fetching", total=sum(f[0] for f in fs))
        need = sum(f[0] + f[2] for f in fs) + SPARE
        os.makedirs(self.root, exist_ok=True)
        if self.free() < need:
            raise ShelfError("There is not enough room: it needs %s free, and there is %s" % (fmt_size(need), fmt_size(self.free())))
        for key in todo:
            self._one(key, job)
        self._seed(gid)

    def _one(self, key, job):
        part = self.folder(key) + ".part"
        remove_tree(part)
        try:
            os.makedirs(os.path.join(part, "in"))
            got = []
            for i, f in enumerate(rows(self.entry(key))):
                to = os.path.join(part, "%d_%s" % (i, file_name(f["url"])))
                self._fetch(f["url"], to, job)
                got.append((f, to))
            job["state"] = "unpacking"
            for f, path in got:
                self._unpack(f, path, os.path.join(part, "in"), job)
                if os.path.exists(path):
                    os.remove(path)
            self._settle(key, os.path.join(part, "in"))
        finally:
            remove_tree(part)
        job["state"] = "fetching"

    def _fetch(self, url, to, job):
        size, want, _ = self.files[url]
        near = os.environ.get("RC_FILES")                      # tests: a folder that already holds the files
        if near and os.path.isfile(os.path.join(near, file_name(url))):
            url = "file:///" + os.path.join(near, file_name(url)).replace("\\", "/")
        before = job["done"]
        for attempt in (1, 2, 3):
            h, n = hashlib.sha256(), 0
            job["done"] = before
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=30) as r, open(to, "wb") as out:
                    while True:
                        if job["stop"]:
                            raise Stopped()
                        chunk = r.read(1 << 17)
                        if not chunk:
                            break
                        n += len(chunk)
                        if n > size:
                            break
                        out.write(chunk)
                        h.update(chunk)
                        job["done"] = before + n
            except OSError as exc:                              # no connection, or it was cut off
                if attempt == 3:
                    raise ShelfError("%s could not be downloaded (%s)" % (file_name(url), getattr(exc, "reason", exc)))
                time.sleep(attempt)
                continue
            if n == size and h.hexdigest() == want:
                return
            if n >= size:                                       # whole, but not the file on the list
                raise ShelfError("%s is not the file it should be: its maker has replaced it. A newer version of Retro Companion "
                                 "will know it. Nothing was installed" % file_name(url))
        raise ShelfError("%s was cut off while it was downloaded. Try it again" % file_name(url))

    # -- unpacking ---------------------------------------------------------------
    def _unpack(self, f, path, folder, job):
        name = file_name(f["url"])
        folder = os.path.join(folder, *f["to"].split("/")) if f.get("to") else folder
        os.makedirs(folder, exist_ok=True)
        if f.get("keep") or not name.lower().endswith(ARCHIVES):
            shutil.move(path, os.path.join(folder, name))
        elif name.lower().endswith(".zip"):
            self._unzip(path, folder, f.get("only"), job)
        else:
            self._untar(path, folder, job)

    @staticmethod
    def _unzip(path, folder, only, job):
        with zipfile.ZipFile(path) as z:
            infos = [i for i in z.infolist() if not i.is_dir()]
            names = [safe(i.filename) for i in infos]
            if None in names:
                raise ShelfError("The package holds a file that would lie outside of its folder")
            top = top_folder(names)
            for i, name in zip(infos, names):
                if job["stop"]:
                    raise Stopped()
                name = name[len(top):]
                if only and not name.startswith(tuple(only)):
                    continue
                to = os.path.join(folder, *name.split("/"))
                os.makedirs(os.path.dirname(to), exist_ok=True)
                with z.open(i) as src, open(to, "wb") as out:
                    shutil.copyfileobj(src, out, 1 << 18)

    @staticmethod
    def _untar(path, folder, job):
        """7z, and programs that unpack themselves: by the tar.exe of Windows 10 and later, which refuses paths with .. by itself."""
        tar = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe") if sys.platform == "win32" else "bsdtar"
        tmp = os.path.join(folder, ".tmp")
        os.makedirs(tmp)
        try:
            p = subprocess.Popen([tar, "-xf", path, "-C", tmp], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError:
            raise ShelfError("Windows has no unpacker for this package; it came with Windows 10, version 1803")
        while p.poll() is None:
            if job["stop"]:
                p.kill()
                p.wait()
                raise Stopped()
            time.sleep(0.1)
        inner = os.listdir(tmp)
        if p.returncode or not inner:
            raise ShelfError("The package could not be unpacked")
        base = os.path.join(tmp, inner[0]) if len(inner) == 1 and os.path.isdir(os.path.join(tmp, inner[0])) else tmp
        for n in os.listdir(base):
            os.replace(os.path.join(base, n), os.path.join(folder, n))
        remove_tree(tmp)

    def _settle(self, key, fresh):
        """Move what was unpacked to its place, with a list of its files; what the player had made in there comes along."""
        files, size = {}, 0
        for base, _, names in os.walk(fresh):
            for n in names:
                p = os.path.join(base, n)
                st = os.stat(p)
                files[os.path.relpath(p, fresh).replace("\\", "/")] = [st.st_size, int(st.st_mtime)]
                size += st.st_size
        if key in self._installed:
            self._put_aside(key)
        home = self.folder(key)
        remove_tree(home)
        for attempt in range(20):
            try:
                os.replace(fresh, home)
                break
            except PermissionError:             # a virus scanner is still reading the new files
                if attempt == 19:
                    raise
                time.sleep(0.5)
        version = self.version(key)
        with open(home + ".json", "w", encoding="utf-8") as fh:
            json.dump({"version": version, "when": int(time.time()), "size": size, "files": files}, fh)
        self._installed[key] = {"version": version, "size": size, "files": files}
        self._put_back(key, version)

    def _seed(self, gid):
        g = self.games[gid]
        folder = os.path.join(self.saves, gid)
        os.makedirs(folder, exist_ok=True)
        seed = dict(self.engines[g["engine"]].get("seed") or {}) if g.get("engine") else {}
        seed.update(g.get("seed") or {})
        for name, text in seed.items():
            p = os.path.join(folder, name)
            if not os.path.exists(p):
                with open(p, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(text)

    # -- what the player made inside the game's own folder ------------------------
    def _put_aside(self, key):
        """Files that were not in the package, or have changed since, go to saves/<id>/in the game's folder."""
        home, m = self.folder(key), self._installed.get(key) or {}
        listed, aside = m.get("files") or {}, os.path.join(self.saves, key, "in the game's folder")
        moved = {}
        for base, dirs, names in os.walk(home):
            for n in names:
                p = os.path.join(base, n)
                rel = os.path.relpath(p, home).replace("\\", "/")
                try:
                    st = os.stat(p)
                    if rel in listed and listed[rel] == [st.st_size, int(st.st_mtime)]:
                        continue
                    to = os.path.join(aside, *rel.split("/"))
                    os.makedirs(os.path.dirname(to), exist_ok=True)
                    shutil.copy2(p, to)
                    moved[rel] = rel in listed
                except OSError as exc:
                    raise ShelfError("%s could not be kept, so nothing was deleted (%s)" % (rel, exc))
        if moved:
            with open(os.path.join(aside, "kept.json"), "w", encoding="utf-8") as fh:
                json.dump({"version": m.get("version"), "files": moved}, fh)

    def _put_back(self, key, version):
        aside = os.path.join(self.saves, key, "in the game's folder")
        try:
            with open(os.path.join(aside, "kept.json"), encoding="utf-8") as fh:
                kept = json.load(fh)
        except (OSError, ValueError):
            return
        for rel, changed in kept["files"].items():
            if changed and kept.get("version") != version:      # a changed file of another version does not fit this one
                continue
            src, to = (os.path.join(x, *rel.split("/")) for x in (aside, self.folder(key)))
            if safe(rel) == rel and os.path.isfile(src) and (changed or not os.path.exists(to)):
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.copy2(src, to)
        remove_tree(aside)

    # -- deleting ----------------------------------------------------------------
    def delete(self, gid):
        """Delete a game from this computer. Saves stay. '' or why not."""
        if gid not in self.games:
            return "There is no such game"
        keys = [gid]
        e = self.games[gid].get("engine")
        waiting = [k for k, j in list(self.jobs.items()) if j["state"] != "failed" and self.games[k].get("engine") == e]
        if e and not waiting and not any(k != gid and k in self.games and self.games[k].get("engine") == e for k in self._installed):
            keys.append("_" + e)
        try:
            for k in keys:
                home = self.folder(k)
                if k in self._installed and k == gid:
                    self._put_aside(k)
                if os.path.isdir(home):
                    gone = home + ".part"                       # renamed first: a game that is still running stops it here
                    remove_tree(gone)
                    os.replace(home, gone)
                    remove_tree(gone)
                if os.path.exists(home + ".json"):
                    os.remove(home + ".json")
                self._installed.pop(k, None)
        except ShelfError as exc:
            return str(exc)
        except OSError:
            self.look()
            return "Some of its files are in use. Close the game and try again"
        return ""

    # -- for the page ------------------------------------------------------------
    def model(self):
        out = []
        for gid, g in self.games.items():
            have = self.installed(gid)
            get, disk = self.size(gid)
            out.append({"id": gid, "title": g["title"], "year": g.get("year"), "publisher": g.get("publisher", ""), "group": g["group"],
                        "blurb": g.get("blurb", ""), "keys": g.get("keys", ""), "licence": g["licence"], "credit": g.get("credit", ""),
                        "accept": g.get("accept", ""), "accent": g.get("accent", ""), "pic": "free/%s.webp" % gid if picture(gid) else "", "get": fmt_size(get),
                        "disk": fmt_size(self._installed[gid].get("size", 0) if have else disk),      # without what other games share
                        "engine": self.engines[g["engine"]]["title"] if g.get("engine") else "",
                        "state": "newer" if have and self.outdated(gid) else "here" if have else ""})
        return {"games": out, "used": fmt_size(self.used()) if self._installed else "", "free": fmt_size(self.free()), "folder": self.root}


def fmt_size(n):
    for unit, k in (("GB", 1 << 30), ("MB", 1 << 20)):
        if n >= k:
            return "%.*f %s" % (1 if n < 10 * k else 0, n / k, unit)
    return "%d KB" % max(1, round(n / 1024))
