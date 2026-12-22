"""The free games the library can fetch: what they are, where their makers publish them and how they are started.
Sizes and checksums stand in free_files.py, written by tools/make_free.py; the code that uses all this is companion/shelf.py.

What may stand here: games whose licence allows it (open source, public domain), and games their owners released as
freeware, fetched from the address the owner or the project looking after the game publishes them at. Every licence named
here was read in the package itself or on the project's page. A game whose owner never released it does not belong here,
however old it is ("abandonware" is not a licence).
"""
from .free_files import FILES

SCUMMVM = "https://downloads.scummvm.org/frs/extras/"
GITHUB = "https://github.com/"
OURS = "https://retro.dieergames.hu/files/"
SHARE = "Freeware: may be given to anyone for free"
FREEWARE = "Freeware, published by ScummVM"
GPL2, GPL3 = "GNU GPL 2", "GNU GPL 3"
MAMEDEV = ("The makers of this arcade game gave it to mamedev.org for free, non-commercial use. It is fetched from there and may not be passed on: "
           "not on another site, not with other software.")

ENGINES = {
    "scummvm": dict(
        title="ScummVM", licence=GPL3, source="https://www.scummvm.org/", program="scummvm.exe",
        files=["https://downloads.scummvm.org/frs/scummvm/2026.4.0/scummvm-2026.4.0-win32-x86_64.zip"],
        args='-p "{folder}" --auto-detect --config="{saves}/scummvm.ini" --savepath="{saves}" {more}',
        seed={"scummvm.ini": "[scummvm]\nupdates_check=0\nconfirm_exit=false\n"}),
    "crispy": dict(
        title="Crispy Doom", licence=GPL2, source=GITHUB + "fabiangreffrath/crispy-doom", program="crispy-doom.exe",
        files=[GITHUB + "fabiangreffrath/crispy-doom/releases/download/crispy-doom-7.2/crispy-doom-7.2.0-win64.zip"],
        args='-iwad "{file}" -savedir "{saves}" -config "{saves}/default.cfg" -extraconfig "{saves}/crispy-doom.cfg"'),
    "ironwail": dict(
        title="Ironwail", licence=GPL2, source=GITHUB + "andrei-drexler/ironwail", program="ironwail.exe",
        files=[GITHUB + "andrei-drexler/ironwail/releases/download/v0.8.2/ironwail-0.8.2-win64.zip"], args='-basedir "{folder}"'),
    "mame": dict(
        title="MAME", licence="GNU GPL 2, most of it BSD", source="https://www.mamedev.org/", program="mame.exe",
        files=[GITHUB + "mamedev/mame/releases/download/mame0289/mame0289b_x64.exe"],
        args='{more} -rompath "{folder}" -skip_gameinfo -window -maximize -cfg_directory "{saves}/cfg" -nvram_directory "{saves}/nvram" '
             '-state_directory "{saves}/sta" -snapshot_directory "{saves}/snap" -input_directory "{saves}/inp" -diff_directory "{saves}/diff" '
             '-comment_directory "{saves}/comments" -hashpath "{engine}/hash" -pluginspath "{engine}/plugins" -languagepath "{engine}/language" -noreadconfig -inipath "{saves}"',
        seed={"ui.ini": "skip_warnings 1\n"}),
    "mgba": dict(
        title="mGBA", licence="MPL 2.0", source="https://mgba.io/", program="mGBA.exe",
        files=[GITHUB + "mgba-emu/mgba/releases/download/0.10.5/mGBA-0.10.5-win64.7z"], args='"{file}"'),
}


def _scumm(gid, title, year, publisher, files, start, blurb, licence=SHARE, more="", keys=""):
    return dict(id=gid, title=title, year=year, publisher=publisher, group="Adventures", engine="scummvm", start=start, licence=licence,
                files=[SCUMMVM + f for f in files], source="https://www.scummvm.org/games/", blurb=blurb, more=more,
                keys=keys or "Mouse. Ctrl+F5 opens the menu of ScummVM: save, load, sound. Alt+Enter switches full screen.")


def _arcade(gid, title, year, publisher, blurb, keys="", rom=None):
    rom = rom or gid
    return dict(id="mame_" + gid, title=title, year=year, publisher=publisher, group="Arcade", engine="mame", start=rom + ".zip", more=rom,
                files=[{"url": "https://www.mamedev.org/roms/%s/%s.zip" % (rom, rom), "keep": True}], system="Arcade", licence="Free for non-commercial use",
                source="https://www.mamedev.org/roms/", blurb=blurb, accept=MAMEDEV, credit="With thanks to %s and mamedev.org" % publisher,
                keys=keys or "5 puts in a coin, 1 starts. Arrows move, Ctrl and Alt are the buttons. Tab opens the settings, Esc closes the game.")


def _cart(gid, title, year, publisher, url, engine, blurb, licence, source, system):
    start = url.rsplit("/", 1)[-1]
    return dict(id=gid, title=title, year=year, publisher=publisher, group="Console homebrew", engine=engine, start=start, system=system,
                more="nes -cart \"{file}\"" if engine == "mame" else "", files=[GITHUB + url], licence=licence, source=GITHUB + source, blurb=blurb,
                keys="Arrows move, Ctrl is A, Alt is B, 1 is Start, 5 is Select. Esc closes the game." if engine == "mame"
                else "Arrows move, X is A, Z is B, Enter is Start, Backspace is Select.")


def _pc(gid, title, year, publisher, group, files, start, blurb, licence, source, **more):
    return dict(id=gid, title=title, year=year, publisher=publisher, group=group, files=files, start=start, blurb=blurb, licence=licence,
                source=source, **more)


GAMES = [
    # -- the first ones: packed by this project, tools/make_packages.py
    dict(id="spacewar", title="Spacewar!", year=1962, publisher="Steve Russell and others, MIT", group="Where it all began", kind="web", start="index.html",
         files=[OURS + "spacewar.zip"], licence="Public domain", source="https://www.masswerk.at/spacewar/sources/", accent="#9fd0c0",
         blurb="Two ships, a star that pulls at both, and torpedoes. The program of 1962 itself, on a PDP-1 written for this library.",
         keys="Two players at one keyboard: A, D, W, S and the arrow keys."),
    dict(id="adventure", title="Colossal Cave Adventure", year=1977, publisher="Will Crowther and Don Woods", group="Where it all began", kind="web",
         start="index.html", files=[OURS + "adventure.zip"], licence="BSD 2-Clause", source="https://gitlab.com/esr/open-adventure", accent="#c9a35a",
         blurb="The first text adventure: a cave drawn from a real one in Kentucky, with treasures, dwarves and two mazes.",
         keys="Type one or two words: enter building, take lamp, go north."),
    dict(id="zork1", title="Zork I: The Great Underground Empire", year=1980, publisher="Infocom", group="Where it all began", kind="web",
         start="index.html", files=[OURS + "zork1.zip"], licence="MIT, Microsoft 2025", source=GITHUB + "historicalsource/zork1", accent="#8fb4e6",
         blurb="A white house, a mailbox and a trap door under the rug: below lies the Great Underground Empire.", keys="Type what you want to do."),
    dict(id="zork2", title="Zork II: The Wizard of Frobozz", year=1981, publisher="Infocom", group="Where it all began", kind="web",
         start="index.html", files=[OURS + "zork2.zip"], licence="MIT, Microsoft 2025", source=GITHUB + "historicalsource/zork2", accent="#d08fe6",
         blurb="Deeper in the Underground Empire, where the Wizard of Frobozz turns up when he is least wanted.", keys="Type what you want to do."),
    dict(id="zork3", title="Zork III: The Dungeon Master", year=1982, publisher="Infocom", group="Where it all began", kind="web",
         start="index.html", files=[OURS + "zork3.zip"], licence="MIT, Microsoft 2025", source=GITHUB + "historicalsource/zork3", accent="#e6a88f",
         blurb="The last part. It does not count treasures: it wants to know whether you are fit to be the Dungeon Master.", keys="Type what you want to do."),
    # -- adventures, through ScummVM
    _scumm("mystery_house", "Mystery House", 1980, "On-Line Systems", ["Mystery%20House/MYSTHOUS.zip"], "MYSTHOUS.DSK",
           "Roberta and Ken Williams' first game, and the first adventure with pictures: seven guests in an old house, and one of them kills.",
           licence="Public domain", keys="Type one or two words: go door, take key, look house. Alt+Enter switches full screen."),
    _scumm("bass", "Beneath a Steel Sky", 1994, "Revolution Software", ["Beneath%20a%20Steel%20Sky/bass-cd-1.2.zip"], "sky.dsk",
           "Robert Foster is taken to a city of towers where the poor work at the top and the rich live below. With voices. Pictures by Dave Gibbons."),
    _scumm("queen", "Flight of the Amazon Queen", 1995, "Interactive Binary Illusions", ["Flight%20of%20the%20Amazon%20Queen/FOTAQ_Talkie-1.1.zip"], "queen.1c",
           "Pilot for hire Joe King crashes in the Amazon with a film star on board. A jungle comedy, with voices."),
    _scumm("lure", "Lure of the Temptress", 1992, "Revolution Software", ["Lure%20of%20the%20Temptress/lure-1.1.zip"], "disk1.vga",
           "The village of Turnvale is held by an enchantress and her Skorl. Its people go about their own business while you look for a way to stop her."),
    _scumm("dreamweb", "Dreamweb", 1994, "Creative Reality", ["Dreamweb/dreamweb-cd-uk-1.1.zip"], "DREAMWEB.EXE",
           "A dark story in a city of the near future, seen from above, with voices. For adults: it has violence and some nudity."),
    _scumm("drascula", "Drascula: The Vampire Strikes Back", 1996, "Alcachofa Soft",
           ["Drascula_%20The%20Vampire%20Strikes%20Back/drascula-1.0.zip", "Drascula_%20The%20Vampire%20Strikes%20Back/drascula-audio-mp3-2.0.zip"],
           "Packet.001", "John Hacker meets a girl, and the count carries her off the same night. A Spanish comedy with a vampire."),
    _scumm("nippon", "Nippon Safes, Inc.", 1992, "Dynabyte Software", ["Nippon%20Safes/nippon-1.0.zip"], "ADV.EXE",
           "Three crooks, one robbery in Tokyo, and three ways to play it: as Doug, as Donna or as Dino."),
    _scumm("soltys", "Soltys", 1995, "Laboratorium Komputerowe Avalon", ["Soltys/soltys-en-v1.0.zip"], "vol.cat",
           "The groom has run away from the wedding, and the head of a Polish village sets out to bring him back. A short, silly adventure."),
    _scumm("sfinx", "Sfinx", 1997, "Laboratorium Komputerowe Avalon", ["Sfinx/sfinx-en-v1.1.zip"], "vol.cat",
           "A flying saucer has landed somewhere on Earth. Two school children set out to find it, from the makers of Soltys."),
    _scumm("griffon", "The Griffon Legend", 2005, "Syn9", ["Griffon%20Legend/griffon-1.0.zip"], "objectdb.dat",
           "The dragons are back after five hundred years, and one Griffon Knight is left to stop them. An action role-playing game by one person.", licence=FREEWARE,
           keys="Arrows move, Space strikes, Ctrl uses an item or a spell, Esc opens the menu."),
    _scumm("thunder", "God of Thunder", 1993, "Adept Software", ["God%20of%20Thunder/gotfree.zip"], "GOTRES.DAT",
           "Thor solves puzzles with his hammer, screen after screen, through all three episodes.", licence=FREEWARE,
           keys="Arrows move, Alt throws the hammer, Space uses magic, Ctrl+F5 opens the menu of ScummVM."),
    _scumm("outoforder", "Out of Order", 2003, "Hungry Software", ["SLUDGE/outoforder.zip"], "gamedata",
           "Hurford Schlitzting wakes up in the future, in a town full of aliens, still in his bedroom.", licence=FREEWARE),
    _scumm("frasse", "Frasse and the Peas of Kejick", 2006, "Trumgottist Entertainment", ["SLUDGE/frasse-2.03.zip"], "Gamedata.slg",
           "Small, blue and furry, Frasse looks for the legendary magical Peas of Kejick, and the reward the King has promised.", licence=FREEWARE),
    _scumm("cubert", "Cubert Badbone, P.I.", 2003, "Squinky", ["SLUDGE/cubert.zip"], "gamedata",
           "Ekrat, an island floating near Earth, is where humans like to spend their holidays, until they begin to disappear. A case for a detective.", licence=FREEWARE),
    _scumm("lifeflashes", "Life Flashes By", 2010, "Squinky", ["SLUDGE/lifeflashesby.zip"], "LifeFlashesBy.slg",
           "Novelist Charlotte Barclay has a car accident on her book tour and wakes up in a world made of her own memories.", licence=FREEWARE),
    _scumm("robin", "Robin's Rescue", 2015, "JBush Productions", ["SLUDGE/robinsrescue.zip"], "robins_rescue.slg", "A short adventure, made to show what the free adventure engine SLUDGE can do.", licence=FREEWARE),
    _scumm("nathan", "Nathan's Second Chance", 2005, "Upper Orbit Software", ["SLUDGE/nsc.zip"], "gamedata", "Nathan dies, and an old woman in a flying yellow bus is there to meet him. The journey starts after that.", licence=FREEWARE),
    _scumm("helga", "Helga Deep in Trouble", 2013, "Off Studio", ["Wintermute/helga_deep_in_trouble.zip"], "data.dcp",
           "Helga used to manage a small game studio. Then she was replaced, and the trouble began.", licence=FREEWARE, more="--language=en"),
    # -- dungeons and long evenings
    _pc("nethack", "NetHack", 1987, "The NetHack DevTeam", "Dungeons", ["https://www.nethack.org/download/5.0.0/nethack-500-win-x64-4.zip"], "NetHackW.exe",
        "Fetch the Amulet of Yendor from the bottom of the dungeon. Every game is another dungeon, and you die once.", "NetHack General Public License",
        "https://www.nethack.org/", keys="The keyboard, and ? for the list of commands."),
    _pc("angband", "Angband", 1990, "The Angband team", "Dungeons", [GITHUB + "angband/angband/releases/download/4.2.6/Angband-4.2.6-win.zip"], "angband.exe",
        "A hundred levels down to Morgoth, out of Tolkien's Silmarillion.", GPL2, "https://rephial.org/", keys="The keyboard; Enter opens the list of commands."),
    _pc("crawl", "Dungeon Crawl Stone Soup", 2006, "The DCSS team", "Dungeons", [GITHUB + "crawl/crawl/releases/download/0.35.0/dcss-0.35.0-win32-tiles.zip"],
        "crawl.exe", "Bring up the Orb of Zot. A dungeon crawler that lets you skip the dull parts: o explores by itself. It has a good tutorial.",
        "GNU GPL 2 or later", "https://crawl.develz.org/", keys="Mouse or keyboard, ? for help."),
    _pc("brogue", "Brogue: Community Edition", 2009, "Brian Walker and others", "Dungeons",
        [GITHUB + "tmewett/BrogueCE/releases/download/v1.16/BrogueCE-v1.16-windows-x86_64.zip"], "brogue.exe",
        "Twenty-six floors to the Amulet of Yendor, drawn in glowing letters. Easy to learn, short to play, hard to win.", "GNU AGPL 3", GITHUB + "tmewett/BrogueCE",
        keys="Mouse or arrow keys, ? for help."),
    _pc("shattered", "Shattered Pixel Dungeon", 2014, "Evan Debenham", "Dungeons",
        [GITHUB + "00-Evan/shattered-pixel-dungeon/releases/download/v4.0.4/ShatteredPD-v4.0.4-Windows.zip"], "Shattered Pixel Dungeon.exe",
        "A dungeon in pixels, made for short sittings: pick a hero, go down, try again.", GPL3, "https://shatteredpixel.com/", keys="Mouse, keyboard or controller."),
    _pc("cataclysm", "Cataclysm: Dark Days Ahead", 2013, "The Cataclysm DDA team", "Dungeons",
        [GITHUB + "CleverRaven/Cataclysm-DDA/releases/download/0.I-1/cdda-windows-with-graphics-x64-2026-09-19-2324.zip"], "cataclysm-tiles.exe",
        "The world has ended. Find water, a coat and a car, in a game that keeps track of everything.", "CC BY-SA 3.0", "https://cataclysmdda.org/",
        keys="The keyboard, ? for help."),
    # -- action
    _pc("freedoom1", "Freedoom: Phase 1", None, "The Freedoom project", "Action", [GITHUB + "freedoom/freedoom/releases/download/v0.13.0/freedoom-0.13.0.zip"],
        "freedoom1.wad", "A whole new game for the engine of Doom, with its own levels, monsters and music, made by volunteers. Four episodes.", "BSD 3-Clause",
        "https://freedoom.github.io/", engine="crispy", keys="Arrows or W A S D and the mouse, Ctrl fires, Space opens doors."),
    _pc("freedoom2", "Freedoom: Phase 2", None, "The Freedoom project", "Action", [GITHUB + "freedoom/freedoom/releases/download/v0.13.0/freedoom-0.13.0.zip"],
        "freedoom2.wad", "The second game of the project: thirty-two levels in one long campaign.", "BSD 3-Clause", "https://freedoom.github.io/",
        engine="crispy", keys="Arrows or W A S D and the mouse, Ctrl fires, Space opens doors."),
    _pc("librequake", "LibreQuake", None, "The LibreQuake project", "Action", [{"url": GITHUB + "lavenderdotpet/LibreQuake/releases/download/v0.09-beta/full.zip"}],
        "id1/pak0.pak", "A new game for the engine of Quake, with everything in it made anew and free. Still a beta.", "BSD 3-Clause", GITHUB + "lavenderdotpet/LibreQuake",
        engine="ironwail", keys="W A S D and the mouse, left button fires, Space jumps."),
    _pc("tyrian", "Tyrian", 1995, "Eclipse Productions, Epic MegaGames", "Action",
        [GITHUB + "opentyrian/opentyrian/releases/download/v2.1.20260913/opentyrian-v2.1.20260913-windows-x86_64.zip"], "opentyrian.exe",
        "A shoot 'em up from the days of shareware: buy better weapons between the levels and read the news of the galaxy.",
        "Program GNU GPL 2; the game's data is freeware", GITHUB + "opentyrian/opentyrian", keys="Arrows move, Space fires, Ctrl and Alt fire the sidekicks. Alt+Enter switches full screen."),
    _pc("supertux", "SuperTux", None, "The SuperTux team", "Action", [GITHUB + "SuperTux/supertux/releases/download/v0.7.0.1/SuperTux-v0.7.0.1-win64-portable.zip"],
        "bin/supertux2.exe", "Tux the penguin runs, jumps and slides through snow, forest and castle.", GPL3, "https://www.supertux.org/",
        args='--userdir "{saves}"', keys="Arrows move, Space jumps, Ctrl acts."),
    _pc("stk", "SuperTuxKart", None, "The SuperTuxKart team", "Action", [GITHUB + "supertuxkart/stk-code/releases/download/1.5/SuperTuxKart-1.5-win.zip"],
        "stk-code/build-x86_64/bin/supertuxkart.exe", "Kart racing with the mascots of free software: grand prix, a story, split screen and races over the net.",
        "GNU GPL 3, art under free licences", "https://supertuxkart.net/", keys="Arrows steer, Space fires, N is nitro, V drifts."),
    _pc("teeworlds", "Teeworlds", 2007, "Magnus Auvinen and others", "Action", [GITHUB + "teeworlds/teeworlds/releases/download/0.7.5/teeworlds-0.7.5-win64.zip"],
        "teeworlds.exe", "Small round fighters with a grappling hook, against other players over the net.", "zlib, art CC BY-SA 3.0", "https://www.teeworlds.com/",
        keys="A and D move, Space jumps, the mouse aims, right button throws the hook."),
    _pc("ddnet", "DDNet", 2013, "The DDNet team", "Action", ["https://ddnet.org/downloads/DDNet-20.2.1-win64.zip"], "DDNet.exe",
        "Teeworlds as a team sport: get through the map together, hook by hook. It also runs maps alone.", "zlib, art CC BY-SA 3.0", "https://ddnet.org/",
        keys="A and D move, Space jumps, the mouse aims, right button throws the hook."),
    _pc("xonotic", "Xonotic", 2011, "Team Xonotic", "Action", ["https://dl.xonotic.org/xonotic-0.8.6.zip"], "xonotic.exe",
        "A fast arena shooter, over the net or against bots.", "GNU GPL 3", "https://xonotic.org/", keys="W A S D and the mouse, left and right button fire."),
    # -- strategy
    _pc("openttd", "OpenTTD", 2004, "The OpenTTD team", "Strategy",
        ["https://cdn.openttd.org/openttd-releases/16.0/openttd-16.0-windows-win64.zip", {"url": "https://cdn.openttd.org/opengfx-releases/8.0/opengfx-8.0-all.zip", "to": "baseset"},
         {"url": "https://cdn.openttd.org/opensfx-releases/1.0.3/opensfx-1.0.3-all.zip", "to": "baseset"},
         {"url": "https://cdn.openttd.org/openmsx-releases/0.4.2/openmsx-0.4.2-all.zip", "to": "baseset"}],
        "openttd.exe", "Trains, road vehicles, ships and planes between growing towns: the transport business, with free graphics, sounds and music of its own.", "GNU GPL 2, sounds CC BY-SA 3.0", "https://www.openttd.org/", keys="Mouse."),
    _pc("unciv", "Unciv", None, "Yair Morgenstern and others", "Strategy", [GITHUB + "yairm210/Unciv/releases/download/5.0.8/Unciv-Windows64.zip"], "Unciv.exe",
        "Lead a people from the first village to the stars, turn by turn, on a small and quick board.", "MPL 2.0", GITHUB + "yairm210/Unciv", keys="Mouse."),
    _pc("warzone", "Warzone 2100", 1999, "Pumpkin Studios, Warzone 2100 Project", "Strategy",
        [GITHUB + "Warzone2100/warzone2100/releases/download/4.7.0/warzone2100_win_x64_archive.zip"], "bin/warzone2100.exe",
        "Rebuild a world after the bombs, with vehicles you design yourself. A big game of 1999, set free by its publisher in 2004.", GPL2, "https://wz2100.net/",
        args='--configdir="{saves}"', keys="Mouse, arrows move the view."),
    _pc("endless_sky", "Endless Sky", 2015, "Michael Zahniser and others", "Strategy", [GITHUB + "endless-sky/endless-sky/releases/download/v0.11.4/EndlessSky-win64-v0.11.4.zip"],
        "Endless Sky.exe", "One small ship, a loan to pay back and a galaxy to trade and fight in. A civil war is about to begin.", "GNU GPL 3, pictures CC BY-SA 4.0",
        "https://endless-sky.github.io/", args='--config "{saves}"', keys="Arrows fly, Tab fires, L lands, M is the map."),
    # -- new games for old consoles
    _cart("ucity", "µCity", 2017, "Antonio Niño Díaz", "AntonioND/ucity/releases/download/v1.3/ucity.gbc", "mgba",
          "Build a city on a Game Boy Color: homes, power, roads, and the taxes that pay for them.", GPL3, "AntonioND/ucity", "Game Boy Color"),
    _cart("libbet", "Libbet and the Magic Floor", 2018, "Damian Yerrick", "pinobatch/libbet/releases/download/v0.08/libbet.gb", "mgba",
          "Roll and jump over a floor of tiles in four shades, leave a track nearly everywhere and reach the exit. A puzzle game.", "zlib", "pinobatch/libbet", "Game Boy"),
    _cart("thwaite", "Thwaite", 2011, "Damian Yerrick", "pinobatch/thwaite-nes/releases/download/v0.04/thwaite.nes", "mame",
          "Missiles fall on a small town for seven nights. Shoot them down before they reach the houses.", GPL3, "pinobatch/thwaite-nes", "NES"),
    _cart("croom", "Concentration Room", 2010, "Damian Yerrick", "pinobatch/croom-nes/releases/download/v0.02a/croom.nes", "mame",
          "Turn over two cards and find the pairs, alone or for two.", GPL3, "pinobatch/croom-nes", "NES"),
    _cart("nova", "Nova the Squirrel", 2018, "NovaSquirrel", "NovaSquirrel/NovaTheSquirrel/releases/download/v1.0.6a/nova.nes", "mame",
          "A squirrel copies the abilities of what it meets, in a full-size platform game for the NES.", GPL3, "NovaSquirrel/NovaTheSquirrel", "NES"),
    # -- arcade games their makers gave to mamedev.org
    _arcade("circus", "Circus", 1977, "Exidy", "Two clowns on a seesaw throw each other up to pop the balloons.", keys="Mouse or Left and Right move the seesaw. 5 puts in a coin, 1 starts. Tab opens the settings, Esc closes the game."),
    _arcade("robotbwl", "Robot Bowl", 1977, "Exidy", "Bowling with a robot. The ball can still be hooked to the left or right once it is thrown."),
    _arcade("carpolo", "Car Polo", 1977, "Exidy", "Cars push a ball into the goal, for up to four players. One of the first games with a processor and a colour picture."),
    _arcade("sidetrac", "Side Trak", 1979, "Exidy", "Pick up every passenger with your train and keep away from the killer engine. Each lap adds another car."),
    _arcade("ripcord", "Rip Cord", 1979, "Exidy", "Jump from the plane, dodge the helicopters, open the parachute in time and land on a target."),
    _arcade("fireone", "Fire One", 1979, "Exidy", "Submarine against submarine, on two halves of one screen, seen through the periscope. Play a friend or the machine."),
    _arcade("crash", "Crash", 1979, "Exidy", "A car without brakes in a maze of dots, and another one coming the other way to ram you."),
    _arcade("starfire", "Star Fire", 1979, "Exidy", "A cockpit, a crosshair and enemy ships in space. The first game where the best players could enter their initials."),
    _arcade("targ", "Targ", 1980, "Exidy", "Riders have taken Crystal City. Hunt them down in a grid of nine by nine blocks with the Whummel."),
    _arcade("spectar", "Spectar", 1980, "Exidy", "The game after Targ: now the gems in the maze have to be collected too, and the streets have barricades."),
    _arcade("hardhat", "Hard Hat", 1982, "Exidy", "A carpenter on a scaffold pushes letters into place to spell a word, with hammers and whirlwinds behind him."),
    _arcade("victory", "Victory", 1982, "Exidy", "A battlestar with lasers, shields and a doomsday device against the force that has overrun your planet."),
    _arcade("teetert", "Teeter Torture", 1982, "Exidy", "A cannon rolls on a seesaw. Shoot what comes down before the weight tips it over. Only one machine was ever found."),
    _arcade("fax", "FAX", 1983, "Exidy", "A quiz with nearly 3,700 questions on history, sports, entertainment and the rest, for one or two players."),
    _arcade("topgunnr", "Top Gunner", 1986, "Exidy", "A flight simulator that was played in a moving cockpit, said to be the last vector game made for the arcades.", keys="It first asks to set its yoke and throttle: push them to both ends with the mouse and press Ctrl. 5 puts in a coin, 1 starts. Esc closes the game."),
    _arcade("robby", "The Adventures of Robby Roto!", 1981, "Bally/Midway", "Dig tunnels, free the prisoners and keep out of the way of what lives down there."),
    _arcade("supertnk", "Super Tank", 1981, "Video Games GmbH", "Clear the minefield, then face the Super Tank, whose only weak point is the tip of its gun. One or two players."),
    _arcade("looping", "Looping", 1982, "Video Games GmbH", "Fly a small plane over the city and through the pipes, past balloons and rockets, all the way to The End."),
    _arcade("gridlee", "Gridlee", 1982, "Videa", "Balls bounce in over a grid of tiles: catch as many as you can. It was finished in 1982 and never released."),
    _arcade("alienar", "Alien Arena", 1985, "Duncan Brown", "Capture the flag in space, written at home over a year for the hardware of the Williams games."),
]

CATALOGUE = {"games": GAMES, "engines": ENGINES, "files": FILES}
