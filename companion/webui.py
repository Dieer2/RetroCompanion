"""The windows: HTML pages (companion/web) in Windows' own web view, WebView2, through pywebview.

    library   the main window: library, game pages, profile, settings and the rest
    overlay   the modules beside or over the game (frameless, always on top, never takes the focus,
              so clicking it does not pause a RetroArch that pauses when it loses the focus)
    popup     "achievement unlocked" at the top of the screen, when the overlay is not beside the game
    atlas     the full-size map

A page talks to Python through its window's api object (window.pywebview.api in the page); every
call takes the core's lock, so the core never sees two things at once. Python talks to a page with
Win.call(), which waits until the page has said hello.
"""
import ctypes
import functools
import json
import os
import socket
import sys
import threading
import time
import webbrowser

import webview

from . import APP_NAME

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
BG = "#0d0918"


def page(name):
    return os.path.join(WEB, name)


class Win:
    """One window and the calls waiting for its page."""

    def __init__(self):
        self.w = None
        self.ready = False
        self.gone = False
        self.waiting = []
        self.lock = threading.Lock()
        self.on_top = False
        self.quiet = False              # never takes the focus: a RetroArch that loses it pauses the game

    def handle(self):
        """The window's handle on Windows, or None."""
        try:
            return self.w.native.Handle.ToInt64() if sys.platform == "win32" and not self.gone else None
        except Exception:               # not made yet, or closing
            return None

    def give_back_focus(self, before):
        """pywebview activates every window it makes. For the first seconds of a quiet one the focus goes
        straight back to the window that had it."""
        u = ctypes.windll.user32
        end = time.time() + 3
        while time.time() < end and not self.gone:
            h = self.handle()
            if h and u.GetForegroundWindow() == h:
                u.SetForegroundWindow(ctypes.c_void_p(before))
            time.sleep(0.01)

    def keep_on_top(self):
        """Ask again for "always on top" when the window has not got it. Windows can leave the request of a
        window that opens while another program (RetroArch) is in front without effect and still report
        success, and the overlay would then open behind the game (seen on Windows 11, 2026-12-22)."""
        h = self.handle() if self.on_top else None
        if not h:
            return
        u, hwnd = ctypes.windll.user32, ctypes.c_void_p(h)
        if u.IsWindowVisible(hwnd) and not u.GetWindowLongW(hwnd, -20) & 0x8:              # WS_EX_TOPMOST
            # HWND_TOPMOST; keep size and place, do not activate, do not wait for the window's thread
            u.SetWindowPos(hwnd, ctypes.c_void_p(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x200 | 0x4000)

    def call_raw(self, js):
        with self.lock:
            if self.gone:
                return
            if not self.ready or self.w is None:
                self.waiting.append(js)
                del self.waiting[:-40]
                return
        self._run(js)

    def call(self, fn, *args):
        self.call_raw("%s(%s)" % (fn, ",".join(json.dumps(a, default=str) for a in args)))

    def _run(self, js):
        try:
            self.w.run_js(js)
        except Exception:               # the window is closing
            pass

    def hello(self):
        with self.lock:
            self.ready = True
            todo, self.waiting = self.waiting, []
        for js in todo:
            self._run(js)

    def place(self, geom):
        self.geom = geom
        x, y, w, h = (int(v) for v in geom)
        if self.w is not None and not self.gone:
            try:
                self.w.resize(w, h)
                self.w.move(x, y)
            except Exception:
                pass

    def show(self):
        h = self.handle() if self.quiet else None
        if h:                           # pywebview's own show() activates the window
            ctypes.windll.user32.ShowWindowAsync(ctypes.c_void_p(h), 4)                    # SW_SHOWNOACTIVATE
        elif self.w is not None and not self.gone:
            self.w.show()

    def hide(self):
        h = self.handle() if self.quiet else None
        if h:
            ctypes.windll.user32.ShowWindowAsync(ctypes.c_void_p(h), 0)                    # SW_HIDE
        elif self.w is not None and not self.gone:
            self.w.hide()

    def destroy(self):
        with self.lock:
            if self.gone:
                return
            self.gone = True
        if self.w is not None:
            try:
                self.w.destroy()
            except Exception:
                pass


def locked(fn):
    @functools.wraps(fn)
    def run(self, *a):
        with self._app.lock:
            return fn(self, *a)
    return run


class LibraryApi:
    """What the library page can ask for."""

    def __init__(self, app, shell):
        self._app, self._shell = app, shell

    @locked
    def hello(self):
        self._shell.main.hello()
        self._app._sent = None
        return self._app.model()

    @locked
    def image(self, key):
        return self._app.image(key)

    @locked
    def select(self, pid):
        self._app.select(pid)
        self._app.push()

    @locked
    def tab(self, key):
        self._app.show_tab(key)

    @locked
    def guides(self, pid):
        return self._app.guides(pid)

    @locked
    def play(self):
        r = self._app.play()
        self._app.push()
        return r

    def choose_rom(self, play=False):
        """The file dialog runs without the lock: the core keeps beating while it is open."""
        app = self._app
        p = app.sel
        types = ("%s ROM (%s)" % (p.system, ";".join("*" + e for e in p.rom_exts) or "*.*"), "All files (*.*)")
        if p.kind != "retroarch":
            types = ("Pages (*.html;*.htm)" if p.kind == "web" else "Programs (*.exe)", "All files (*.*)")
        got = self._shell.main.w.create_file_dialog(webview.FileDialog.OPEN, file_types=types)
        if not got:
            return False
        with app.lock:
            ok = app.set_rom(p, got[0] if isinstance(got, (list, tuple)) else got)
            if ok and play:
                app.play()
            app.push()
            return ok

    @locked
    def game_form(self, pid=None, kind="exe", path=""):
        return self._app.game_form(pid, kind, str(path or ""))

    def browse_game(self, what, kind="exe"):
        """A file for the "Add a game" page: what is file, program or picture."""
        types = {"picture": ("Pictures (*.png;*.jpg;*.jpeg;*.webp)",), "program": ("Programs (*.exe)",)}.get(what) or {
            "exe": ("Programs (*.exe;*.bat;*.cmd)",), "web": ("Pages (*.html;*.htm)",)}.get(kind, ())
        got = self._shell.main.w.create_file_dialog(webview.FileDialog.OPEN, file_types=types + ("All files (*.*)",))
        return (got[0] if isinstance(got, (list, tuple)) else got) if got else ""

    @locked
    def program_args(self, program):
        from . import hosted
        return hosted.args_for(str(program or ""))

    @locked
    def save_game(self, d):
        err = self._app.save_game(d or {})
        self._app.push()
        return err

    @locked
    def remove_game(self, pid):
        err = self._app.remove_game(pid)
        self._app.push()
        return err

    @locked
    def free_games(self):
        return self._app.shelf.model()

    @locked
    def free_get(self, gid):
        err = self._app.shelf_get(str(gid))
        self._app.push()
        return err

    @locked
    def free_stop(self, gid):
        self._app.shelf.cancel(str(gid))
        self._app.push()

    def free_delete(self, gid):
        err = self._app.shelf_delete(str(gid))
        with self._app.lock:
            self._app.push()
        return err

    @locked
    def toggle_overlay(self):
        self._app.toggle_overlay()
        self._app.push()

    @locked
    def toggle_step(self, i):
        self._app.toggle_step(i)
        self._app.push()

    @locked
    def reset_progress(self):
        self._app.reset_progress()
        self._app.push()

    @locked
    def toggle_show(self, aid):
        self._app.toggle_show(aid)
        self._app.push()

    @locked
    def share(self):
        return self._app.share()

    @locked
    def share_copy(self):
        return self._app.share_copy()

    def share_save(self):
        app = self._app
        name = "%s - Retro Companion.png" % app.sel.title
        got = self._shell.main.w.create_file_dialog(webview.FileDialog.SAVE, save_filename=name,
                                                    file_types=("PNG picture (*.png)",))
        if not got:
            return ""
        with app.lock:
            return app.share_save(got[0] if isinstance(got, (list, tuple)) else got)

    @locked
    def profile(self):
        return self._app.profile_page()

    @locked
    def shop(self, item, what):
        self._app.shop(item, what)
        self._app.push()
        return self._app.profile_page()

    @locked
    def avatars(self):
        return self._app.avatar_list()

    @locked
    def set_avatar(self, setting):
        err = self._app.set_avatar(setting)
        self._app.push()
        return err

    def own_avatar(self):
        from . import avatars
        got = self._shell.main.w.create_file_dialog(
            webview.FileDialog.OPEN, file_types=("Pictures (*.png;*.gif;*.jpg;*.jpeg;*.webp)", "All files (*.*)"))
        if not got:
            return ""
        res = avatars.keep(got[0] if isinstance(got, (list, tuple)) else got)
        if not isinstance(res, dict):
            return res
        with self._app.lock:
            self._app._images = {k: v for k, v in self._app._images.items() if not k.startswith("avatar/own")}
            err = self._app.set_avatar(res)
            self._app.push()
            return err

    def save_avatar(self):
        with self._app.lock:
            raw, ext = self._app.avatar_file()
        got = self._shell.main.w.create_file_dialog(webview.FileDialog.SAVE, save_filename="Profile picture" + ext,
                                                    file_types=("Picture (*%s)" % ext,))
        if not got:
            return ""
        path = got[0] if isinstance(got, (list, tuple)) else got
        try:
            with open(path, "wb") as fh:
                fh.write(raw)
            return "Saved as " + path
        except OSError as exc:
            return "Could not save it (%s)" % exc

    @locked
    def settings(self):
        return self._app.settings_page()

    @locked
    def check_ra(self, path):
        return self._app.check_ra(path)

    def browse_ra(self):
        got = self._shell.main.w.create_file_dialog(webview.FileDialog.OPEN, file_types=("Programs (*.exe)", "All files (*.*)"))
        if not got:
            return ""
        return got[0] if isinstance(got, (list, tuple)) else got

    @locked
    def detect_ra(self):
        from . import retroarch as ra
        return ra.find_install() or ""

    @locked
    def settings_save(self, d):
        self._app.settings_save(d or {})
        self._app.push()

    @locked
    def news(self):
        from .news import NEWS
        return NEWS

    @locked
    def ideas(self):
        self._app.net("ideas", "GET", "/api/ideas")
        return {"signed_in": self._app.account.signed_in}

    @locked
    def vote_idea(self, idea):
        return self._app.vote_idea(idea)

    @locked
    def send_idea(self, title, text):
        return self._app.send_idea(title, text)

    @locked
    def board(self):
        self._app.net("board", "GET", "/api/leaderboard?limit=50")

    @locked
    def update_page(self):
        app = self._app
        if app._update is None and not app._upd_busy:
            app.check_update()
        return app.update_page()

    @locked
    def update_check(self):
        self._app.check_update()
        return self._app.update_page()

    @locked
    def update_install(self):
        self._app.install_update()
        return self._app.update_page()

    @locked
    def account(self, mode, fields):
        self._app.account_send(mode, fields)

    @locked
    def sign_out(self):
        self._app.sign_out()
        self._app.push()

    @locked
    def sync(self):
        self._app.sync()

    @locked
    def set_public(self, on):
        self._app.set_public(bool(on))

    @locked
    def open(self, what):
        """Links the page may open in the browser: only these."""
        from . import SUPPORT_URL, update
        app = self._app
        if str(what).startswith("free:"):
            what, free = "free", app.shelf.games.get(str(what)[5:]) or {}
        url = {"free": free.get("source", "") if what == "free" else "", "support": SUPPORT_URL, "release": (app._update or {}).get("page") or update.PAGE,
               "privacy": "https://retro.dieergames.hu/privacy",
               "public": (app.account.server + "/p/" + app.account.s.get("page", "")) if app.account.s.get("page") else "",
               "moby": (app.store.game(app.sel.id).get("moby") or {}).get("url", "")}.get(what, "")
        if url.startswith("https://"):
            webbrowser.open(url)

    @locked
    def chime(self, name):
        from . import sound
        sound.play(name)


class OverlayApi:
    def __init__(self, app, ov, win):
        self._app, self._ov, self._win = app, ov, win

    @locked
    def hello(self):
        self._win.hello()
        self._ov.resend()

    @locked
    def action(self, a):
        self._ov.action(str(a))

    @locked
    def map_base(self, key):
        rows, pal, tiles, art = self._ov.bases.get(key, ([], {}, None, None))
        return {"rows": rows, "palette": pal, "tiles": self._ov.p.tiles(tiles) if tiles else None, "art": art}

    @locked
    def height(self, h):
        self._ov.content_height(h)

    @locked
    def width(self, w):
        self._ov.set_width(w)


class AtlasApi:
    def __init__(self, app, atlas, win):
        self._app, self._at, self._win = app, atlas, win

    @locked
    def hello(self):
        self._win.hello()
        self._at.push(full=True)

    @locked
    def off(self, keys):
        self._at.set_off(keys or [])

    @locked
    def close(self):
        self._at.close()


class Shell:
    """Makes the windows and runs them."""

    def __init__(self):
        self.app = None
        self.main = Win()
        self.wins = []

    def run(self, app):
        self.app = app
        w = webview.create_window(APP_NAME, url=page("library.html"), js_api=LibraryApi(app, self),
                                  width=1240, height=800, min_size=(960, 640), background_color=BG)
        self.main.w = w
        w.events.closed += lambda: app.quit()
        # Not the private mode: what a page game saves in its page has to be there the next time. The library's own
        # pages keep nothing there. The port is any free one, as in the private mode.
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        webview.start(app.boot, http_server=True, http_port=port, private_mode=False,
                      storage_path=os.path.join(os.path.expanduser("~"), "RetroCompanion", "webview"), debug=bool(os.environ.get("RC_DEBUG")))

    def _window(self, title, name, api_of, geom, **kw):
        win = Win()
        api = api_of(win)
        x, y, w, h = (int(v) for v in geom)
        win.quiet = kw.get("focus") is False
        before = ctypes.windll.user32.GetForegroundWindow() if win.quiet and sys.platform == "win32" else 0
        if before:
            threading.Thread(target=win.give_back_focus, args=(before,), daemon=True).start()
        win.w = webview.create_window(title, url=page(name), js_api=api, x=x, y=y, width=w, height=h,
                                      background_color=BG, **kw)
        self.wins.append(win)
        win.geom = geom
        win.on_top = bool(kw.get("on_top"))
        if kw.get("frameless"):         # taking the frame off made the window smaller by the frame (16 x 39 pixels)
            win.w.events.shown += lambda: win.place(win.geom)
        return win

    def overlay_window(self, ov, geom):
        win = self._window("%s: overlay" % ov.p.title, "overlay.html",
                           lambda win: OverlayApi(self.app, ov, win), geom, frameless=True, easy_drag=False,
                           on_top=True, focus=False, shadow=False, min_size=(160, 60))
        win.w.events.moved += lambda x, y: self._locked(ov.moved, x, y)
        return win

    def popup_window(self, ov, geom):
        return self._window("%s: achievement" % ov.p.title, "overlay.html?popup=1",
                            lambda win: OverlayApi(self.app, ov, win), geom, frameless=True, easy_drag=False,
                            on_top=True, focus=False, shadow=False, min_size=(100, 40))

    def atlas_window(self, atlas, title, area):
        ax, ay, aw, ah = area or (0, 0, 1600, 900)
        w, h = min(aw - 80, 1500), min(ah - 60, 960)
        win = self._window(title, "atlas.html", lambda win: AtlasApi(self.app, atlas, win),
                           (ax + (aw - w) // 2, ay + (ah - h) // 2, w, h), on_top=True, min_size=(720, 480))
        win.w.events.closed += lambda: self._locked(atlas.close)
        return win

    def game_window(self, title, url, geom, area):
        """A game that runs in a page: an ordinary window with no way into the companion but the link (link.py)."""
        ax, ay, aw, ah = area or (0, 0, 1920, 1040)
        w, h = min(1280, aw), min(840, ah)
        x, y, w, h = geom or (ax + (aw - w) // 2, ay + (ah - h) // 2, w, h)
        win = Win()
        win.w = webview.create_window(title, url=url, x=int(x), y=int(y), width=int(w), height=int(h),
                                      background_color="#000000", min_size=(320, 240))
        win.w.events.closed += lambda: setattr(win, "gone", True)
        self.wins.append(win)
        return win

    def keep_on_top(self):
        for win in list(self.wins):
            win.keep_on_top()

    def _locked(self, fn, *a):
        with self.app.lock:
            fn(*a)

    def close_all(self):
        for win in self.wins:
            win.destroy()
        self.main.destroy()
