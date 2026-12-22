# -*- coding: utf-8 -*-
"""Dragon Warrior II (NES, USA): the plugin. The parts are in the package games/dw2:

    data.py          the game's tables, read from the player's own ROM      state.py   memory to a Game
    steps.py         the walkthrough and the notes by place                 world.py   maps, routes, what the maps draw
    battle.py        the battle module                                      tips.py    things, spells, shops, levels
    achievements.py  the achievements and what memory forgets               pictures.py  the monsters as profile pictures
    guides.py        the tables of the library's Guides page

This file only joins them into what companion/plugin.py asks for. No table of the game is in the source: without the
player's ROM the walkthrough still runs, with no map, routes, prices or monster figures."""
from companion.plugin import GamePlugin

from .dw2 import achievements, battle, data, guides, pictures, state, steps, tips
from .dw2.world import (ATLAS_FILTERS, COL_WORLD, ITEM_NAMES, MAPS, PLACE_OF, PLACES, WORLD, World, loot_name)

ATLAS_LEGEND = [("now", "The current step is here"), ("todo", "Still something to do"),
                ("later", "Needed later in the walkthrough"), ("done", "Done, nothing left here"),
                ("optional", "Optional, never needed")]
RANK = {"now": 0, "todo": 1, "later": 2, "done": 3, "optional": 4, "info": 5}
STATE_WORD = {"done": "done", "now": "the current step", "todo": "still open", "later": "later"}
LOW = 0.3                        # a hero with less than this share of his HP is shown in the warning colour


def step_place(step):
    """Index into PLACES of the place a step happens in, "world" for a tile of the world map, else None."""
    goal = step.get("goal")
    if not goal:
        return None
    return "world" if goal[1] == WORLD else PLACE_OF.get(goal[1])


class DragonWarrior2(GamePlugin):
    id = "dragon_warrior_2"
    title = "Dragon Warrior II"
    system = "NES"
    year = 1990
    publisher = "Enix"
    blurb = ("Three descendants of Erdrick against the wizard Hargon. Find your cousins, sail the whole world, "
             "gather the five crests and climb to the plateau of Rhone.")
    accent = "#7fb2e5"
    cores = ("mesen", "fceumm", "nestopia")
    # Mesen's "Auto" aspect (the default) gives the NES picture its NTSC pixel shape, 8:7: 256 * 8/7 by 240.
    # Measured on the owner's RetroArch (2026-12-21): a 1032 px tall picture was about 1260 px wide.
    aspect = 256 * 8 / 7.0 / 240
    rom_exts = (".nes",)
    crc32 = ("8c5a784e", "e9f5be99")       # the owner's file without a header; the same with a plain iNES header
    name_pattern = r"^dragon warrior[\s_\-]*(ii|2)(?![a-z0-9])"
    memory = state.MEMORY
    cover = ("Nintendo - Nintendo Entertainment System", "Dragon Warrior II (USA)")
    steps = steps.STEPS
    achievements = achievements.ACHIEVEMENTS
    final_step = "malroth"

    def __init__(self):
        self.d = self.world = None
        self._last = None                  # the Game before, for the moments between two maps
        self._fight = battle.Fight()
        self._flags = (None, None)
        self._run = ""
        self._seen = ()
        self._faces = None                 # the monsters' pictures, loaded when first asked for
        self._use(data.load_data())

    def _use(self, d):
        self.d, self.world = d, World(d) if d else None
        if d:
            self.world.coast, self.world.squares = self._pictures().get("_coast"), self._pictures().get("_map_tiles", {})
            ITEM_NAMES.update((it["id"], it["name"]) for it in d["items"]["items"])

    # -- the game's tables, from the player's own copy ----------------------------
    def data_status(self):
        if self.world is not None:
            return ""
        return ("Choose your Dragon Warrior II (USA) ROM once: the map, routes, monsters, shops and item details are "
                "read from it. Nothing from the game comes with Retro Companion")

    def prepare(self, path):
        d, why = data.read_rom(path)
        if d:
            self._faces = pictures.save(path)
            self._use(d)
        return why

    def wants_rom(self):
        return bool(self.data_status()) or pictures.load() is None

    # -- state ---------------------------------------------------------------------
    def parse(self, blocks):
        self._last = state.parse(blocks, self.d, self._last)
        return self._last

    def is_fresh_start(self, g):
        return g.first_moment

    def observe(self, g, seen):
        steps.observe(g, seen)
        self._seen = seen

    def step_done(self, step, g, seen):
        if self._flags[0] is not g:
            self._flags = (g, steps.flags(g))
        return bool(steps.DONE[step["id"]](g, self._flags[1], seen))

    def battery_part(self, raw):
        return state.battery_part(raw)

    def summary(self, g):
        return "Lv %s · %s" % ("/".join(str(p.level) for p in g.party if p.present), MAPS.get(g.map, "?"))

    # -- achievements ----------------------------------------------------------------
    def track(self, g, prev, m, dt):
        achievements.track(g, prev, m, dt)
        self._run = achievements.run_line(m)

    def achieved(self, ach, g, m):
        return achievements.achieved(ach, g, m)

    def playthrough(self, m):
        return achievements.playthrough(m)

    def events(self, g, prev):
        """What just happened, for the overlay's log; another adventure (a loaded save) says nothing."""
        if prev is None or prev is g or prev.adventure != g.adventure or g.first_moment:
            return []
        out = []
        if prev.map != g.map:
            out.append("Entered %s" % MAPS.get(g.map, "an unknown place"))
        if g.last_battle != prev.last_battle and g.outcome in ("won", "ran", "lost"):
            out.append({"won": "Won the battle", "ran": "Ran from the battle",
                        "lost": "The party fell. Half of the gold is lost"}[g.outcome])
        for now, was in zip(g.party, prev.party):
            if now.present and not was.present:
                out.append("%s joined the party" % now.name)
                continue
            if not now.present:
                continue
            if was.alive and not now.alive:
                out.append("%s has fallen" % now.name)
            elif now.alive and not was.alive:
                out.append("%s is alive again" % now.name)
            if now.level > was.level:
                had = set(was.spells["battle"] + was.spells["field"])
                new = []
                for n in now.spells["battle"] + now.spells["field"]:
                    if n not in had and n not in new:
                        new.append(n)
                out.append("%s reached level %d%s" % (now.name, now.level,
                                                      ". Learned %s" % ", ".join(n.upper() for n in new) if new else ""))
            for i, on in now.bag:
                if on and not was.wears(i) and was.has(i) and self.d:
                    out.append("%s puts on the %s" % (now.name, ITEM_NAMES.get(i, "?")))
        for name, bit in state.CRESTS:
            if g.crests & ~prev.crests & bit:
                out.append("Got the %s Crest" % name)
        if self.d:
            have, had = self._things(g), self._things(prev)
            new = [i for i in have if have[i] > had.get(i, 0)]
            if 0 < len(new) <= 2:
                out += ["Got %s" % ITEM_NAMES[i] for i in new if i in ITEM_NAMES]
        if g.ship_owned and not prev.ship_owned:
            out.append("The ship is yours")
        return out

    @staticmethod
    def _things(g):
        out = {}
        for p in g.party:
            for i, _ in p.bag if p.present else ():
                out[i] = out.get(i, 0) + 1
        return out

    def avatars(self, memo=None):
        """The monsters, each open after its first defeat; their names come from the player's ROM."""
        if not self.d:
            return []
        kills = (memo or {}).get("kills", {})
        out = []
        for i, m in enumerate(self.d["monsters"]["monsters"], 1):
            name = m["name"]
            a = "" if i >= battle.ATLAS else "an " if name[0] in "AEIOU" else "a "      # the last five are persons
            out.append({"id": "m%d" % i, "name": name, "group": "Monsters", "open": kills.get(str(i), 0) > 0,
                        "how": "Defeat " + a + name})
        return out

    def avatar(self, pid):
        pic = self._pictures().get(pid) if self.world is not None and not pid.startswith("_") else None
        return pic if isinstance(pic, dict) else None

    def _pictures(self):
        if self._faces is None:
            self._faces = pictures.load() or {}
        return self._faces

    def guides(self, g=None, memo=None):
        return guides.guides(self.d, self.world, g, memo)

    def tiles(self, key):
        return self._pictures().get("_tiles", {}).get(key)

    def backgrounds(self):
        return [dict(id="world", title="The world of Dragon Warrior II", price=250, level=2,
                     text="the whole world map, in the colours of the overlay's map")]

    def background(self, bid):
        if bid == "world" and self.world:
            return dict(rows=self.world.rows[WORLD], palette=COL_WORLD)
        return None

    def banner(self):
        return dict(rows=self.world.rows[WORLD], palette=COL_WORLD, y0=20, h=76) if self.world else None

    # -- directions ------------------------------------------------------------------
    def describe(self, step, g):
        """Where the step happens, as a compass line when the party is on the world map."""
        t = step.get("target")
        if not t:
            return ""
        if g is None or g.map != WORLD:
            return "Target: %s%s" % (t[0], "" if g is None or g.map != step.get("goal", (0, 0))[1] else ", you are in it")
        from .dw2.world import rel
        return "%s: %s" % (t[0], rel(t[1], t[2], g.x, g.y))

    # -- the full-size map -------------------------------------------------------------
    def atlas(self, g, ctx):
        W = self.world
        if W is None:
            return None
        all_steps, done, seen = self.steps, ctx.done, ctx.seen
        # "now" is the step the player is on; a training step has no place, so the next one that has
        now = next((i for i in range(ctx.current, len(all_steps))
                    if all_steps[i]["id"] not in done and step_place(all_steps[i]) is not None), None)

        def status(i):
            if all_steps[i]["id"] in done:
                return "done"
            return "now" if i == now else "todo" if i < ctx.current else "later"

        def step_lines(idx):
            return ["Step %d: %s (%s)" % (i + 1, all_steps[i]["title"], STATE_WORD[status(i)]) for i in idx]

        by_place = {}
        for i, s in enumerate(all_steps):
            by_place.setdefault(step_place(s), []).append(i)
        info = []                                    # per place: its status and the lines of its mark
        for pi, (name, maps, kind) in enumerate(PLACES):
            idx = by_place.get(pi, [])
            visited = any(m in seen for m in maps)
            st = min((status(i) for i in idx), key=RANK.get) if idx else "optional"
            if st == "done" and not visited and all(all_steps[i].get("optional") for i in idx):
                st = "optional"
            lines = step_lines(idx) or ["No step of the walkthrough leads here"]
            lines.append("You have been here" if visited else "Not visited yet")
            loot = [loot_name(c) for m in maps for c in W.chests.get(m, ())]
            if loot:
                lines.append("Chests: " + ", ".join(loot))
            kinds = []
            for m in maps:
                kinds += [e for e in W.enemies(m) if e not in kinds]
            if kinds:
                lines.append("Monsters: " + W.enemy_names(kinds, stats=False))
            for m in maps:
                lines += tips.shop_notes(self.d, m, g)
            info.append((st, lines + steps.LOC.get(maps[0], [])[:2]))

        goal = steps.goal_for(ctx.step, g, seen)
        path = W.route(g, goal) if g is not None and goal else None
        maps = W.atlas_maps(g, path)

        def quest(marks, i, x, y):
            for mk in marks:                         # two steps on one tile: one mark carries both
                if (mk["x"], mk["y"], mk["kind"]) == (x, y, "quest"):
                    mk["lines"] += step_lines([i]) + all_steps[i]["lines"]
                    if RANK[status(i)] < RANK[mk["status"]]:
                        mk["status"], mk["name"] = status(i), all_steps[i]["title"]
                    return
            marks.append(dict(x=x, y=y, kind="quest", name=all_steps[i]["title"], status=status(i),
                              lines=step_lines([i]) + all_steps[i]["lines"], goto=None, label=True))

        for m, mp in maps.items():
            for mk in mp["marks"]:
                pi = mk.pop("place", None)
                if pi is not None:
                    mk["status"], mk["lines"] = info[pi][0], mk["lines"] + info[pi][1]
                bit = mk.pop("bit", None)
                if bit and g is not None and g.bosses & bit:
                    mk["status"] = "done"
            for i, s in enumerate(all_steps):
                gl = s.get("goal")
                if gl and gl[0] == "tile" and gl[1] == m:
                    quest(mp["marks"], i, gl[2], gl[3])
            if m == WORLD:
                left = sum(1 for s in all_steps if s["id"] not in done)
                mp["status"] = status(now) if now is not None else "done"
                mp["notes"] = (["Next: step %d, %s" % (now + 1, all_steps[now]["title"])] if now is not None else []) + [
                    "%d of %d steps done" % (len(all_steps) - left, len(all_steps)),
                    "Click a place for what is there and whether you still have something to do in it. A double click "
                    "opens its own map. Click anywhere else for the monsters of that area"] + mp["notes"]
            else:
                pi = PLACE_OF[m]
                mp["status"] = info[pi][0]
                here = [i for i in by_place.get(pi, []) if all_steps[i]["goal"][1] == m or len(PLACES[pi][1]) == 1]
                mp["notes"] = step_lines(here) + ["You have been here" if m in seen else "Not visited yet"] + \
                    steps.LOC.get(m, []) + tips.shop_notes(self.d, m, g) + mp["notes"]
        return {"here": g.map if g is not None else None, "player": W.spot(g) if g is not None else None,
                "filters": ATLAS_FILTERS, "legend": ATLAS_LEGEND, "order": W.order(), "maps": maps}

    # -- the overlay content -------------------------------------------------------------
    def view(self, g, ctx):
        step, W, D = ctx.step, self.world, self.d
        if g is None:
            return {"nav": [self.describe(step, None)], "tips": tips.item_tips(None, D)}
        goal = steps.goal_for(step, g, ctx.seen)
        here = [p for p in g.party if p.present]
        place = MAPS.get(g.map, "?")
        v = {"location": "%s  (%s)" % (place, W.near(g.x, g.y) if W and g.map == WORLD else "%d,%d" % (g.x, g.y))}
        crests = bin(g.crests).count("1")
        # what is looked at most, first: the level with what is missing to the next one, and the gold
        gold = "G %s%s" % ("{:,}".format(g.gold), "  ·  %d of 5 crests" % crests if crests else "")
        alone, togo = len(here) == 1, tips.to_next(g, D)
        if alone:
            level = "  ·  ".join(["Lv %d" % here[0].level] + [t for _, t in togo])
            v["stats"] = [level + "  ·  " + gold]
        else:
            level = "Next level: " + "  ·  ".join("%s %s" % (p.name, t.split(" to ")[0]) for p, t in togo) if togo else ""
            v["stats"] = [gold, level]
        v["party"] = [self._gauge(p, not alone) for p in here]
        v["gear"] = tips.gear_line(g, D)
        extra = [] if g.battle else tips.better_gear(g, D, 3) + tips.bag_lines(g, D)      # nobody shops in a battle
        v["self"] = tips.self_lines(g, D) + extra + [x for x in (self._run,) if x]
        v["short"] = {"stats": "  ".join("%s %d/%d" % (p.name[:4], p.hp, p.maxhp) for p in here) + "  G %d" % g.gold, "level": level}
        v["tips"] = dict(tips.item_tips(g, D))
        if g.battle:
            v["battle"] = battle.view(g, D, self._fight)
            v["tips"].update(battle.tips(D, {q["id"] for q in g.battle["groups"]}))
        else:
            self._fight.see(None)

        path = W.route(g, goal) if goal and W else None
        nav = [self.describe(step, g)]
        if goal and W:
            nav.append(W.describe_route(path) if path else
                       "No way found from here. A key, the ship or another step may be missing")
        v["nav"] = [n for n in nav if n]
        if path:                                     # the compact guide: the route's length, or the compass line
            v["short"]["nav"] = nav[-1].split(" · ")[0]
        elif nav[0]:
            v["short"]["nav"] = nav[0]

        warn = []
        if step.get("rec") and g.party[0].level < step["rec"]:
            warn.append("Recommended level: %d (%s is %d)" % (step["rec"], g.party[0].name, g.party[0].level))
        low = [p.name for p in here if p.alive and p.hp <= max(6, p.maxhp * LOW)]
        if low and not g.battle:
            warn.append("Low HP: %s" % ", ".join(low))
        sick = [p.name for p in here if p.poisoned]
        if sick:
            warn.append("Poisoned: %s. An Antidote Herb or ANTIDOTE cures it" % ", ".join(sick))
        dead = [p.name for p in here if p.dead]
        if dead:
            warn.append("Fallen: %s. A House of Healing brings a hero back" % ", ".join(dead))
        if g.ground_hp and not g.battle:
            warn.append("This ground costs %d HP a step" % g.ground_hp)
        if W is None:
            warn.append("Map and routes are off: choose your Dragon Warrior II ROM in the library")
        v["warn"] = warn

        notes = []
        if W:
            notes += battle.encounters(D, g.map, g.x, g.y, g.aboard)
            v["tips"].update((k, t) for k, t in battle.tips(D, W.enemies_at(g)).items() if k not in v["tips"])
            rows = W.chests.get(g.map)
            if rows:
                word = {"taken": " (you have it)", "opened": " (opened)"}
                notes.append("Chests: " + " · ".join(
                    "%d %s%s" % (i, loot_name(c), word.get(state.treasure_state(g, c), "")) for i, c in enumerate(rows, 1)))
            bare = W.empty.get(g.map, ())
            if bare:
                notes.append("%s empty chest%s here" % (("One" if len(bare) == 1 else str(len(bare))) + (" more" if rows else ""),
                                                        "" if len(bare) == 1 else "s"))
            notes += tips.shop_notes(D, g.map, g)
        v["notes"] = steps.LOC.get(g.map, []) + notes
        if W:
            v["map"] = W.map_spec(g, path, goal, ctx.zoom)
        return v

    @staticmethod
    def _gauge(p, level=True):
        """One hero: a line with his figures and how full his HP are."""
        text = "%s%s  HP %d/%d" % (p.name, "  Lv %d" % p.level if level else "", p.hp, p.maxhp) + ("  MP %d/%d" % (p.mp, p.maxmp) if p.maxmp else "")
        bad = [w for on, w in ((p.dead, "fallen"), (p.poisoned, "poisoned"), (p.asleep, "asleep"),
                               (p.silenced, "silenced"), (p.surrounded, "surrounded")) if on]
        frac = p.hp / float(max(1, p.maxhp))
        return (text + "".join("  · " + w for w in bad), frac, "warn" if p.dead or frac <= LOW else "strong")


PLUGIN = DragonWarrior2()
