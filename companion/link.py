"""The line between the companion and a game that knows about it.

When Play starts such a game, the companion opens a small web server on this computer (127.0.0.1
only) and hands the game one address, in the environment variable RC_LINK or, for a game that runs
in a page, as the address of the page itself:

    http://127.0.0.1:<port>/g/<token>

    GET  <address>/rc/state     what the companion already has of this game
    POST <address>/rc/event     something happened (one JSON object, see Session.event)
    GET  <address>/<file>       the game's own files, for a game that runs in a page

The token is new at every start and is the only key: without it every request gets a 404. No header
lets another web page read the answers. The full description for game makers is sdk/README.md.
"""
import json
import mimetypes
import os
import secrets
import socket
import socketserver
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

API = 1
PORT = 47810            # the same every time when it is free: a page's saved data belongs to its address
MAX_BODY = 64 * 1024
MAX_TEXT, MAX_LINES = 240, 40
TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm", ".json": "application/json",
         ".html": "text/html; charset=utf-8", ".htm": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".svg": "image/svg+xml", ".png": "image/png", ".ogg": "audio/ogg", ".mp3": "audio/mpeg", ".wav": "audio/wav"}


def text(v, n=MAX_TEXT):
    """A short piece of plain text on one line, whatever came in."""
    return "" if v is None else " ".join(str(v).split())[:n]


def lines(v):
    v = v if isinstance(v, (list, tuple)) else [v] if v else []
    return [t for t in (text(x) for x in v[:MAX_LINES]) if t]


def number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e15 else 0


def gauges(v):
    """[(text, fraction, style)], the rows with a bar of the overlay."""
    out = []
    for x in (v if isinstance(v, list) else [])[:8]:
        if isinstance(x, dict):
            of = number(x.get("of"))
            frac = number(x.get("value")) / float(of) if of else 0
            out.append((text(x.get("text")), max(0.0, min(1.0, frac)), "warn" if x.get("low") else "body"))
    return out


def clean_view(d):
    """What a game wants the overlay to show, cut down to what the overlay knows."""
    d = d if isinstance(d, dict) else {}
    out = {k: text(d[k]) for k in ("location", "stats", "gear") if d.get(k)}
    for k in ("nav", "warn", "notes"):
        if d.get(k):
            out[k] = lines(d[k])
    if d.get("about"):
        out["self"] = lines(d["about"])
    if d.get("party"):
        out["party"] = gauges(d["party"])
    b = d.get("battle")
    if isinstance(b, dict):
        out["battle"] = {"title": text(b.get("title")) or "Battle", "lines": lines(b.get("lines")), "foes": gauges(b.get("foes"))}
    return out


class Session:
    """One run of one game: what it has told so far."""

    def __init__(self, game, achievements=(), steps=(), root=None, have=None):
        self.game = game                    # its id in the library
        self.achs, self.steps = set(achievements), set(steps)
        self.root = os.path.realpath(root) if root else None
        self.have = have or (lambda: {})    # what the companion already has: {"earned": [...], "steps": [...]}
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()
        self.connected = False              # the game has said something
        self.version = ""
        self.paused = False
        self.summary = ""
        self.view = {}
        self.earned, self.count, self.done = [], {}, []         # waiting for the library to take them
        self.log = []
        self.saved = None                   # (text, unix time)
        self.finished = False

    def take(self):
        """The news since the last call, as a Snapshot."""
        with self.lock:
            s = Snapshot()
            s.connected, s.paused, s.summary, s.view = self.connected, self.paused, self.summary, dict(self.view)
            s.earned, s.count, s.done, s.log = self.earned, dict(self.count), self.done, self.log
            s.saved, s.finished = self.saved, self.finished
            self.earned, self.count, self.done, self.log = [], {}, [], []
            self.saved, self.finished = None, False
            return s

    def state(self):
        have = self.have() or {}
        return {"ok": True, "api": API, "game": self.game, "earned": sorted(have.get("earned", ())),
                "steps": sorted(have.get("steps", ()))}

    def event(self, d):
        """One message of the game. Returns '' or what is wrong with it (for the game's maker)."""
        kind = d.get("type")
        with self.lock:
            self.connected = True
            if kind == "hello":
                self.version = text(d.get("version"), 40)
                for a in d.get("earned") if isinstance(d.get("earned"), list) else ():
                    if a in self.achs:              # earned while the game ran on its own
                        self.earned.append(a)
                for s in d.get("steps") if isinstance(d.get("steps"), list) else ():
                    if s in self.steps:
                        self.done.append(s)
            elif kind == "achievement":
                if d.get("id") not in self.achs:
                    return "no achievement with the id %r in the game's description" % text(d.get("id"), 60)
                if "value" in d:
                    self.count[d["id"]] = int(number(d["value"]))
                else:
                    self.earned.append(d["id"])
            elif kind == "step":
                if d.get("id") not in self.steps:
                    return "no step with the id %r in the game's description" % text(d.get("id"), 60)
                self.done.append(d["id"])
            elif kind == "show":
                self.view = clean_view(d.get("view"))
                if "summary" in d:
                    self.summary = text(d["summary"], 120)
            elif kind == "log":
                self.log += lines(d.get("text"))
                del self.log[:-MAX_LINES]
            elif kind == "save":
                self.saved = (text(d.get("text"), 80), time.time())
            elif kind == "pause":
                self.paused = bool(d.get("on"))
            elif kind == "finished":
                self.finished = True
            else:
                return "unknown type %r" % text(kind, 40)
        return ""


class Snapshot:
    """The state object of a hosted game, see hosted.HostedGame."""
    connected = paused = finished = False
    summary = ""
    saved = None

    def __init__(self):
        self.view, self.count = {}, {}
        self.earned, self.done, self.log = [], [], []


class Handler(BaseHTTPRequestHandler):
    timeout = 15
    server_version, sys_version = "RetroCompanion", ""

    def log_message(self, *a):
        pass

    def session(self):
        """(the session named in the address, the rest of the path), or (None, '')."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].lower()
        if not (host in ("127.0.0.1", "localhost") or host.endswith(".localhost")):
            return None, ""                 # another name that was made to point here
        parts = unquote(urlsplit(self.path).path).split("/", 3)
        if len(parts) < 3 or parts[1] != "g":
            return None, ""
        return self.server.link.find(parts[2]), parts[3] if len(parts) > 3 else ""

    def answer(self, code, body, ctype="application/json"):
        self.send_response(code)
        for k, v in (("Content-Type", ctype), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                     ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer")):
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json(self, code, d):
        self.answer(code, json.dumps(d).encode("utf-8"))

    def do_GET(self):
        s, rest = self.session()
        if s is None:
            return self.json(404, {"error": "not found"})
        if rest == "rc/state":
            return self.json(200, s.state())
        f = self.file(s, rest)
        if not f:
            return self.json(404, {"error": "not found"})
        try:
            with open(f, "rb") as fh:
                data = fh.read()
        except OSError:
            return self.json(404, {"error": "not found"})
        ext = os.path.splitext(f)[1].lower()
        self.answer(200, data, TYPES.get(ext) or mimetypes.guess_type(f)[0] or "application/octet-stream")

    do_HEAD = do_GET

    @staticmethod
    def file(s, rest):
        """The file of the game's folder that was asked for; nothing outside the folder."""
        if not s.root or "\0" in rest:
            return None
        f = os.path.realpath(os.path.join(s.root, *[p for p in rest.replace("\\", "/").split("/") if p] or ["index.html"]))
        try:
            inside = os.path.commonpath((os.path.normcase(f), os.path.normcase(s.root))) == os.path.normcase(s.root)
        except ValueError:                  # another drive
            return None
        return f if inside and os.path.isfile(f) else None

    def do_POST(self):
        s, rest = self.session()
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if s is None or rest != "rc/event" or not 0 < n <= MAX_BODY:
            self.close_connection = True
            return self.json(404 if s is None or rest != "rc/event" else 413, {"error": "not accepted"})
        try:
            d = json.loads(self.rfile.read(n).decode("utf-8"))
            if not isinstance(d, dict):
                raise ValueError
        except ValueError:
            return self.json(400, {"error": "the message has to be one JSON object"})
        try:
            err = s.event(d)
        except (TypeError, ValueError, AttributeError, OverflowError):
            err = "a field of the message has the wrong kind of value"
        self.json(400 if err else 200, {"error": err} if err else {"ok": True})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"       # on Windows it would let two programs share the port

    def server_bind(self):                              # without the slow name lookup of HTTPServer
        self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class Link:
    """The server and the sessions that are open. Nothing listens before the first game that needs it."""

    def __init__(self, port=PORT):
        self.want, self.server, self.sessions = port, None, {}

    def open(self, session):
        if self.server is None:
            try:
                self.server = Server(("127.0.0.1", self.want), Handler)
            except OSError:                             # taken: any free one
                self.server = Server(("127.0.0.1", 0), Handler)
            self.server.link = self
            threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.sessions[session.token] = session
        return self.address(session)

    @property
    def port(self):
        return self.server.server_port if self.server else 0

    def address(self, session, host="127.0.0.1"):
        return "http://%s:%d/g/%s" % (host, self.port, session.token)

    def find(self, token):
        return self.sessions.get(token)

    def close(self, session):
        self.sessions.pop(session.token, None)

    def stop(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
