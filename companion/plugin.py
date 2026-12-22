"""The contract between the platform and a game.

A game is one Python module that defines PLUGIN = <GamePlugin subclass>(). The platform
handles everything that is the same for every game (finding and launching RetroArch,
detecting the running game, polling memory, the overlay window, drawing maps, progress,
play time, the library). The plugin only answers game questions:

    memory      which address ranges to read each tick
    parse()     turn those bytes into a state object (or None on title screens)
    steps       the walkthrough
    step_done() is a step finished, judging by the state
    view()      what the overlay should show for a state

See games/dragon_warrior.py for a complete example and README.md for the field list.
"""
import re


class GamePlugin:
    id = ""               # unique, file-name safe
    title = ""
    system = ""           # shown in the library, e.g. "NES"
    year = None
    publisher = ""
    blurb = ""            # one or two sentences for the game page
    accent = "#f2c14e"
    cores = ()            # libretro core names, best first, e.g. ("mesen", "fceumm")
    aspect = 4 / 3.0      # width / height of the picture RetroArch shows (sizes the game window beside the modules)
    rom_exts = ()         # e.g. (".nes",)
    crc32 = ()            # content CRCs as RetroArch reports them (lowercase hex)
    name_pattern = ""     # regex matched against the lowercase content name
    cover = ()            # box art: (system, file name) in libretro's thumbnail collection; () = none
    moby_id = None        # MobyGames game id, if known; otherwise the title is searched
    memory = ()           # (address, length, required) read every tick
    poll_seconds = 0.4
    steps = ()            # dicts: id, ch (chapter), title, lines; optional: rec, optional, soft, anchor
    kind = "retroarch"    # how it is started; the others are in companion/hosted.py
    counted = True        # its achievements count for the player's level and go to the server
    talks = True          # it has something for the overlay to show
    final_step = ""       # id of the step whose completion means the game is beaten ("" = the last step)

    # -- data from the player's own copy -------------------------------------------
    def data_status(self):
        """'' when the plugin has all it needs, else one sentence telling the player what to do.
        A plugin that reads tables from the player's ROM (instead of shipping them) says here
        that the ROM still has to be chosen."""
        return ""

    def prepare(self, path):
        """Read what the plugin needs from the player's ROM at `path`. '' or an error message."""
        return ""

    # -- detection ---------------------------------------------------------------
    def matches(self, status):
        if status.get("crc") and status["crc"] in self.crc32:
            return True
        return bool(self.name_pattern and re.search(self.name_pattern, status.get("name", "").lower()))

    # -- state -------------------------------------------------------------------
    def parse(self, blocks):
        """blocks: list of bytes (or None for optional ranges that failed). Return a state or None."""
        raise NotImplementedError

    def is_fresh_start(self, state):
        """True on a brand-new game, so old progress can be cleared."""
        return False

    def observe(self, state, seen):
        """Record durable facts the memory itself forgets (e.g. places visited) into the `seen` set."""

    def step_done(self, step, state, seen):
        return False

    def summary(self, state):
        """One line for the library, e.g. 'Lv 7 · Kol'."""
        return ""

    def battery_part(self, data):
        """The bytes of the battery save file (`data`) that change only when the player saves inside the
        game; b"" when it holds no saved game. RetroArch rewrites the file every few seconds when the
        game also uses that memory for its own work, so the file's time alone says little. None (the
        default) means the plugin cannot tell, and the file's time is taken as the time of the save."""
        return None

    # -- achievements ------------------------------------------------------------
    achievements = ()     # dicts: id, group, title, text, points; optional: secret (hidden until unlocked)

    def track(self, state, prev, memo, dt):
        """Called for every live state, before achieved(). prev is the state before it (None
        on the first one), memo a dict kept in the store (JSON types only), dt the seconds
        of play since prev. Record here what memory itself forgets: counts, places, and
        things that are only true for a moment."""

    def achieved(self, ach, state, memo):
        """True/False, or (current, total) for a counted achievement."""
        return False

    def playthrough(self, memo):
        """Seconds played in the adventure the player was last seen in, if the plugin follows
        adventures apart from each other (memo is the same dict track() gets). None if unknown."""
        return None

    def events(self, state, prev):
        """Short lines for the overlay's log about what changed between prev and state
        (an enemy beaten, a level gained, an item found). prev is None on the first state."""
        return ()

    # -- presentation ------------------------------------------------------------
    def view(self, state, ctx):
        """Return a dict; every key is optional:
             location  str            header line
             stats     str or [str]   the main figures, first in the module (level, what is missing to the next, gold)
             gear      str            secondary line
             self      [str]          'my stats' panel
             party     [(text, fraction, style)]   members of a party, each with a bar of its own;
                                      style: "body", "strong", or "warn" for one in danger
             battle    {title, frac, lines, foes}   foes: the same shape as party, one per enemy
             nav       [str]          directions for the shown step
             warn      [str]
             notes     [str]          notes about the current place
             map       map spec, see companion/overlay.py MapView
             short     {stats, level, nav}   one short line each, for the compact modules (optional;
                                      battle may carry its own "short")
             tips      {name: [str]}  what a named thing is (an item, a weapon, a spell): shown
                                      when the pointer rests on a line of the overlay that names it
           ctx.step is the step being shown, ctx.zoom the map zoom toggle. state may be None
           (no connection): then return whatever static help makes sense."""
        return {}

    def atlas(self, state, ctx):
        """Everything known about the game's maps, for the full-size map window (see
        companion/atlas.py for the shape), or None when the plugin has no map. ctx.current is
        the step the player is on, ctx.done the ids of the finished steps, ctx.seen what
        observe() recorded; state may be None."""
        return None

    def guides(self, state=None, memo=None):
        """Tables for the Guides tab of the library, [] when the game has none:
             {id, title, text,
              cols  [[heading, kind]]     kind: "" words, "num" a figure (sorts from the highest), "yes" for whom
              rows  [{"c": [cells], "g": heading of its group, "n": [lines below the row]}]
              pick  [numbers of the "yes" columns the reader can choose one of]    optional}
           A cell is text, a number, True or False in a "yes" column (text there counts as yes), or None. state is
           the running game's, or None; memo the notes track() keeps. What needs the player's ROM is left out
           without it: data_status() tells the reader why."""
        return []

    def wants_rom(self):
        """True when something should be read from the player's ROM again (at start, if the ROM is known)."""
        return bool(self.data_status())

    def avatars(self, memo=None):
        """Profile pictures this game offers: [{"id", "name", "group", "need": achievement id or None}], or
        instead of need the plugin's own verdict "open" (bool) with "how" (what opens it), worked out from
        memo, its achievement notes. The pictures themselves come from the player's ROM (see avatar), never
        from the plugin's source."""
        return []

    def avatar(self, pid):
        """One of them: dict(rows=[str], palette={char: colour}), or None when it cannot be read."""
        return None

    def backgrounds(self):
        """Profile backgrounds this game adds to the shop: [{"id", "title", "text", "price", "level"}]."""
        return []

    def background(self, bid):
        """One of them as dict(rows=[str], palette={char: colour}), read from the player's ROM; None without it."""
        return None

    def tiles(self, key):
        """A set of map squares read from the player's ROM (games/nes.py, blocks()), by the name a map gives as its
        "tiles" (the live map and the full-size one). None: that map is drawn in plain colours."""
        return None

    def banner(self):
        """Optional backdrop for the game page: dict(rows=[str], palette={char: color}, y0, h)."""
        return None


class Progress:
    """Walkthrough progress for one game. Works with or without a live state."""

    def __init__(self, plugin, gstate, save):
        self.p = plugin
        self.g = gstate
        self._save = save
        self.manual = set(gstate.get("manual", []))
        self.seen = set(gstate.get("seen", []))
        self.auto = set(gstate.get("done", []))      # last known automatically detected steps

    def reload(self):
        """Take the sets from the store again (after a sync merged another computer's data in)."""
        self.manual = set(self.g.get("manual", []))
        self.seen = set(self.g.get("seen", []))
        self.auto = set(self.g.get("done", []))

    def save(self):
        self.g["manual"] = sorted(self.manual)
        self.g["seen"] = sorted(self.seen, key=str)
        self.g["done"] = sorted(self.auto)
        self._save()

    def reset(self):
        self.manual.clear()
        self.seen.clear()
        self.auto.clear()
        self.save()

    def observe(self, state):
        before = (len(self.seen), frozenset(self.auto))
        if self.p.is_fresh_start(state) and (self.manual or len(self.seen) > 1):
            self.manual.clear()
            self.seen.clear()
            before = None
        self.p.observe(state, self.seen)
        self.auto = {s["id"] for s in self.p.steps if self.p.step_done(s, state, self.seen)}
        if before != (len(self.seen), frozenset(self.auto)):
            self.save()
            return True
        return False

    def is_done(self, i, state=None):
        sid = self.p.steps[i]["id"]
        return sid in self.manual or sid in self.auto

    def done_count(self):
        return sum(1 for i in range(len(self.p.steps)) if self.is_done(i))

    def current(self):
        """First step not done. Soft steps (training, shopping, visits) never drag you back
        behind a later story step that is already finished."""
        steps = self.p.steps
        done = [self.is_done(i) for i in range(len(steps))]
        last = max([i for i, d in enumerate(done) if d and steps[i].get("anchor", True)] or [-1])
        for i, d in enumerate(done):
            if d or (steps[i].get("soft") and i < last):
                continue
            return i
        return len(steps) - 1

    def toggle(self, i):
        sid = self.p.steps[i]["id"]
        if sid in self.manual:
            self.manual.discard(sid)
        elif sid in self.auto:
            return
        else:
            self.manual.add(sid)
        self.save()
