# Retro Companion

A game library with live walkthrough overlays for RetroArch, and a place for your other games too. Pick a game, press PLAY, and an
always-on-top overlay follows what happens in the game by reading its memory: next step,
route on a live map, enemy stats in battle, your own stats.

Included games: **Dragon Warrior** (NES, 1989) and **Dragon Warrior II** (NES, 1990).

![Dragon Warrior running in RetroArch with the overlay windows around it: the current walkthrough step, the hero's stats, achievements, monster notes, the map with the route, and the event log](site/img/in-game.png)

Download: https://retro.dieergames.hu. Nothing from the games comes with the program: on
first start you choose your own ROM (Dragon Warrior (USA), first release), and the app reads
the maps, monster tables and the rest from it and keeps them in `~/RetroCompanion/data`.
Until then the walkthrough, achievements and stats work, but the map, routes, monster lists
and battle details are off.

## Start

    python -m pip install -r requirements.txt
    python run.py

Needs Python 3.8+ and pywebview, which draws the windows with Microsoft Edge WebView2 (part of
Windows 11, and usually there on Windows 10). To get a single `RetroCompanion.exe`, run `build_exe.bat` on Windows.

## RetroArch setup

- Nothing has to be set for the window: PLAY starts RetroArch in a window at the left of the screen, as
  wide as the game's picture, with the overlay beside it. The settings offer two other layouts: a
  borderless window over the screen with the overlay on top, or RetroArch as you set it up. For the
  last one switch on Settings > Video > Fullscreen Mode > **Windowed Fullscreen**, otherwise the
  overlay is hidden behind the game. RetroArch's own settings are put back when it closes.
- Settings > Network > **Network Commands = ON**. Games started with the PLAY button get this
  switched on for that session automatically.
- NES core: **Mesen** is recommended (it exposes the memory map). Other cores fall back to a
  second read command.

You can also start a game in RetroArch yourself; a supported game is detected and its
overlay opens on its own.

## Other games

"Add a game" under the library puts any game on this computer beside the built-in ones. There are
three ways to start one:

- **A program**: the game is a Windows program of its own.
- **A file for another program**: an interpreter or an emulator opens the game's file. The companion
  knows how ScummVM (choose any file in the game's folder) and DOSBox (choose the game's .exe, .com or
  .bat) want to be started; for any other program the field "What the program
  is started with" says it (`{file}` is the game's file, `{folder}` its folder).
- **A page**: a game or an emulator made for the browser, from a folder on this computer or from an
  https address. It opens in a window of the companion. What it saves in its page is kept in
  `~/RetroCompanion/webview`. Closing the library closes this window as well.

Play time is counted while the game runs, also when a small launcher starts it and then ends. A game
made with the **developer kit** reports more: achievements, steps, saves, and what the overlay shows
(see `sdk/README.md`; kits for Godot 4, web pages and Python). Its achievements are shown and kept on this
computer, but they do not count for your level: only the games that come with the program do, since
anybody can write such a description. The games you add are never sent to the server.

A game gets one address on this computer (127.0.0.1) with a new random key at every start. Nothing
listens until the first such game is started, and nothing is reachable from outside.

## Overlay keys

The bar at the top of the overlay shows the play time of the game and the time of day.

With the overlay focused, or on Windows with Ctrl+Shift held while RetroArch (or the program of a game
you added) is the active window (the shortcuts are left alone in every other program, and when no overlay is open):

| Key | Action |
| --- | --- |
| Left / Right | page through the steps |
| A | back to the automatic current step |
| D | mark the shown step done / skip it |
| M | map on/off |
| Z | map zoom |
| S | my stats on/off |
| L | location notes on/off |
| H | collapse / expand every module |
| C | compact / full size, every module |
| F | full-size map |

## Overlay modules

The overlay is a set of small windows: the guide (current step), your stats, the battle
(only during a fight), the map, the location notes, the achievements and the log.

The achievements module lists every achievement of the game one group at a time, earned or
still open; the arrows in its header page through the groups. The log shows what happened,
newest first: enemies beaten, levels gained, items found, steps finished, achievements earned.
It is kept on this computer. Both lists scroll with the mouse wheel. An earned achievement
carries a trophy in the colour of its grade.

Rest the pointer on a line of the overlay that names a weapon, an armor, a shield, an item or
a spell, and a small window beside the module tells what it does: its attack or defense, how
that compares with what you wear, the price, whether you have the gold, where it is sold
and what a shop pays for it. It follows the word under the pointer.

## Guides

The Guides tab on a game's page holds tables to look things up in, while you play or not: who can wear
what and what it adds, items, spells, monsters and where they attack, shops, chests, levels, and the rules
the game counts with. Search in a table, or click a heading to sort it. The figures of monsters, chests and
the like are read from your own ROM, so those tables appear once you have chosen it.

## The full-size map

F, or the corner icon in the map module's header, opens one large window with the whole
map. Drag it to move, turn the wheel to zoom, click a mark to read what is there, and
double-click a place to open its own map; every town, cave and dungeon floor has one, with
its chests, what is in them, and where each staircase leads. A click on open ground of the
overworld lists the monsters of that area.

Every place carries one of five marks: the current step is here, something is still to do,
it is needed later in the walkthrough (drawn faint), everything is done, or it is optional
and never needed. The filters switch towns, caves, quest spots, chests, stairs, monster
zones, the route and the names on and off.

Every module has a **compact form**: the two chevrons in its header shrink it to one
strip with an icon and the main figures (the step, your HP and gold, the enemy's HP bar, a
small map, the latest log line), so the overlay covers little of the game. The button at the
end of the strip, or a double-click, brings the full module back. C switches all of them.

Each module can be

- **moved**: drag its header. Until you move a module it stays docked in a column under the
  guide and follows it; a column that would run off the screen continues beside it.
- **resized**: drag its right edge (width), bottom edge (height) or the corner (both).
  Text re-wraps and the map rescales to fit. Height follows the content until you set it;
  after that longer content scrolls with the mouse wheel. Double-click the bottom edge to
  let the height follow the content again.
- **collapsed**: the arrow in its header. The × hides the module (on the guide it closes
  the overlay).

Right-click any module for the same actions, text size, transparency and **Reset layout**,
which docks everything again. The layout is remembered per game.

## RetroArch messages and Discord

Three switches in the settings. An earned achievement can also be shown as a message inside
RetroArch (on by default; it is the only sign in exclusive fullscreen, where the overlay
cannot show), and RetroArch can save a screenshot at that moment (off by default). Discord
can show the game, your level and place and the step you are on (off by default). It works
through the Discord program on the same computer and needs a Discord application ID, a
public number entered in the settings until Retro Companion has its own.

## Updates

The built program (`RetroCompanion.exe`) updates itself. At start it asks GitHub for the
latest release; when there is a newer one, a line at the bottom of the sidebar says so.
"Update and restart" downloads the new program from the release page, compares it with the
SHA-256 the release lists, puts it in the place of the running one and starts it. Settings
and progress are not touched. The check can be switched off in the settings; a click on the
version number checks by hand. Run from source, the window only points to the release page.

## Saves and play time

RetroArch does not say which save state slot you used last. The library's "Last save" tile and
the overlay's stats module do: the slot and the time of the newest save state, and the time
of the last save inside the game (the battery save). They are read from the times of the
files in RetroArch's save folders; nothing is written there. A save made while you play is
also noted in the event log.

"Play time" is the time the companion has seen the game running. Under it: the adventure in
hand, where the plugin tells adventures apart, and the play time the game was beaten in.
A finished game has a gold trophy in the library, and its page shows when it was finished. The
profile block adds up all games.

## Share picture and box art

"Share" on a game's page draws a picture (1200 x 630) of your progress: the day and the play
time the game was finished in, or the step you are on, your achievements and best trophies.
Copy it and paste it into a post, or save it as a PNG. It is drawn on your computer (Windows
only) and sent nowhere.

The library shows box art. No picture comes with the program: a cover is taken from
RetroArch's own thumbnails folder, or fetched once from libretro's public collection on
GitHub, and kept in `~/RetroCompanion/covers`. The settings switch it off.

## Ideas

"Ideas" at the bottom of the sidebar, and the Ideas page of the website, list the features
players have asked for: planned, open for votes, done. Anyone with an account can suggest
one and vote; one account has one vote on each idea. A new idea is read by the maintainer
before everyone sees it. On the server: `python app.py idea` lists them,
`idea <id> <status> [answer]` reviews one, `idea add <title> <text> [status]` adds one.

## Free games

"Free games" under the library lists games whose owners give them away, or whose licence lets anyone have
them: 67 at the moment, from Spacewar! (1962) and Zork to OpenTTD and Freedoom. One click installs a game,
another deletes it; what you saved stays in `~/RetroCompanion/saves`.

- Nothing is packed into the program. A game is fetched from its maker's own address when you install it, and
  its SHA-256 must be the one in the list (`games/free_files.py`), or it is thrown away.
- Five small packages come from our own server (`site/files`), because there is nothing ready to play to link
  to: Zork I-III, Colossal Cave Adventure and Spacewar!. Their pages, the Z-machine and the PDP-1 were written
  for this program (`free/`); `tools/make_packages.py` puts them together.
- Emulators and interpreters (ScummVM, Crispy Doom, Ironwail, MAME, mGBA) are fetched with the first game that
  needs them and deleted with the last one.
- The arcade games were given to mamedev.org for free, non-commercial use, on that site only. The program
  asks before each one, fetches it from there and never keeps a copy anywhere else.
- Free games have play time and an overlay; they do not count for your level and are not sent to the server.

To add a game: an entry in `games/free.py`, then `python tools/make_free.py <download folder>`, which fetches
every file once and writes down its size and SHA-256. Only games with a licence or a statement of the owner that
allows it: "abandoned" is not a licence. `tests/test_free.py` checks the list and the installer without a network.

## Where things are stored

`~/.retro_companion.json` holds settings, ROM locations, play time and progress.

## Achievements

Each game has its own achievements; the game page lists them on the **Achievements** tab,
with points, progress on the counted ones and the day each was earned. When one unlocks
while you play, a card slides in at the top of the screen for a few seconds with the trophy
of its grade and the companion's own chime (made in code; "Achievement sound on / off" in
the overlay's right-click menu). Achievements are kept for good: a new game or "Reset
progress" does not take them away.

Dragon Warrior has 50 of them, 940 points in all:

| Group | What it rewards |
| --- | --- |
| The quest (16) | every milestone from leaving the throne room to the Dragonlord |
| The hero (8) | levels 10, 20 and 30, all ten spells, Erdrick's full gear, gold, keys |
| Battle (10) | wins, Metal Slimes, Goldmen, the three dragons, all 38 kinds of monster |
| The land (5) | every town, every one of the 29 maps, rare finds |
| Challenge (7) | no deaths, no flute against the Golem, the Dragonlord early, fast, or without Erdrick's Sword |
| Hidden (4) | shown only once you stumble on them |

Some challenges ask for "an adventure followed from its first step": the companion has to
be running when you start the new game, because the game itself keeps no record of deaths
or play time. The stats module of the overlay says whether the current adventure is being
followed, with its deaths and play time. Adventures are told apart by the hero's name and
the save file, so the three save files do not mix. Everything is judged from the game's
memory while it runs, so only what happens with the companion open counts; milestones
that the save itself remembers (items, levels, story flags) are awarded as soon as that
save is loaded.

## Profile, trophies and the shop

The block at the bottom of the sidebar is your profile across all games; click it to open
it. Every achievement is also a trophy: bronze under 15 points, silver from 15, gold from
30, and all achievements of one game earn its platinum (100 points more). Points from
every game add up to a level (100, 300, 600, 1000, 1500 points and so on).

Points can also be spent, in the shop inside the profile window. It sells what can only be
had for points: other colour themes, extra overlay modules (the first one is a trophy
tracker), achievement chimes (each can be heard before buying), pop-up styles, frames
for the profile picture and profile backgrounds, some of them drawn from the games. Each item has a price and a level it needs. Spending does not lower your level.
The walkthrough, the map and the achievements themselves never cost anything.

The profile lives in the settings file on your computer. An account is optional.

Click an earned achievement on a game's page to put it into the **showcase**, the row of up to
five trophies at the top of your profile. Under it stand the **milestones**, counted over all
games: the first game finished, 50 achievements, 100 hours and so on. From five players up, the
Achievements tab also tells what share of them has each achievement.

The profile has a picture: one of twenty built-in portraits (drawn in code), a figure from a game
(people and monsters, read from your own ROM; a monster opens after its first defeat), or a picture
of your own, which is copied to `~/RetroCompanion` and stays on your computer. "What's new"
at the bottom of the sidebar lists the new features with their dates; the website shows
the same list (`companion/news.py`, written to `site/news.html` by `tools/make_guides.py`).

## Account and leaderboard

In the profile window you can create an account with an email address, a player name and
a password, or sign in to one. Signed in, the app sends your trophies, achievement
progress, walkthrough steps, play time and bought shop items to the server and takes back
what you earned on other computers: sign in on a second computer and everything is there.
Nothing is ever taken away by a sync; two computers end up with what both earned.

The server counts the points itself from the achievements unlocked and keeps the public
leaderboard (player name, points, level, trophy counts; never the email address). The
leaderboard is also on the website: https://retro.dieergames.hu. What is stored and for
how long: https://retro.dieergames.hu/privacy. "Delete account" in the profile window
removes it all.

You can switch on a **public page** of your own, `retro.dieergames.hu/p/<your name>`, in the
profile window: level, trophies, showcase, play time and finished games, for anyone with the link. It is
off until you switch it on, and gone at once when you switch it off.

The app syncs at start, when a trophy unlocks, every five minutes while you play and when
you quit. The password is sent once to get a sign-in token and is never stored.

## Game information from MobyGames

The **About** tab of a game shows its release date, genres, developer, publisher and
description from [MobyGames](https://www.mobygames.com/). It needs your own MobyGames API
key (their API is a paid subscription; the Hobbyist plan is enough): paste it in Settings.
The entry is fetched once and kept for a month.

## Design

The look follows the rules of [unslop](https://github.com/heydamir/unslop) by Damir
Sokolovsky (@heydamir), CC BY 4.0: quiet cool-neutral chrome, one accent, colour kept for
the pictures and maps. The tokens and the written direction are in `companion/theme.py`.

## Adding a game

A game is one Python file that defines `PLUGIN`, an instance of a `GamePlugin` subclass.
Put it in `games/` and list it in `games/__init__.py`, or drop it into
`~/RetroCompanion/games/` and it is loaded at start. `games/dragon_warrior.py` is the
worked example; `companion/plugin.py` documents the contract.

A plugin provides:

| Field / method | Purpose |
| --- | --- |
| `id`, `title`, `system`, `year`, `publisher`, `blurb`, `accent` | library entry |
| `cores`, `rom_exts` | how PLAY launches it |
| `crc32`, `name_pattern` | how the running game is recognised |
| `memory` | `(address, length, required)` ranges read every tick |
| `parse(blocks)` | bytes to a state object, or `None` on title screens |
| `steps` | the walkthrough: `id`, `ch`, `title`, `lines` |
| `step_done(step, state, seen)` | is a step finished |
| `observe(state, seen)` | remember facts memory forgets (places visited) |
| `view(state, ctx)` | what the overlay shows: stats, battle, directions, notes, map |
| `view()["tips"]` | `{name: [lines]}`: what a named thing is, shown when the pointer rests on a line naming it |
| `atlas(state, ctx)` | the full-size map: every map, its marks with a status, filters (see `companion/atlas.py`) |
| `cover` | which picture of libretro's thumbnail collection is the game's box art |
| `summary(state)`, `banner()` | library extras |
| `avatars(memo)`, `avatar(id)` | profile pictures read from the player's own ROM, and what opens them |
| `backgrounds()`, `background(id)` | profile backgrounds the game adds to the shop |
| `data_status()`, `prepare(rom_path)` | for tables read from the player's own ROM instead of being shipped |
| `achievements` | list of `id`, `group`, `title`, `text`, `points`, optional `secret` |
| `track(state, prev, memo, dt)` | note what memory forgets (kills, deaths, moments) in `memo` |
| `achieved(ach, state, memo)` | `True`/`False`, or `(current, total)` for counted ones |

The platform does the rest: finding and launching RetroArch, detection, polling, the
overlay window, map drawing, progress, play time.

A game that does not run in RetroArch needs no plugin: it describes itself in a
`retrocompanion.json` (see `sdk/README.md`). To make such a game part of the program, so that its
achievements count, a module in `games/` defines `PLUGIN = HostedGame({...}, counted=True)` with the
same description (`companion/hosted.py`).

`tests/test_hosted.py` tests all of this without any game data; with `GODOT` set to a Godot 4 console
program it tries the Godot kit too.

## Building and releases

`build_exe.bat` builds `dist\RetroCompanion.exe` on your own Windows machine. The published
builds are made by GitHub Actions from this repository (`.github/workflows/build.yml`): a
version tag builds the exe and attaches it to a release together with its SHA-256.

The program is not code signed yet, so Windows shows a warning for the download. Compare the
SHA-256 of your file with the one on the release page.

`tests/test_platform.py` needs the Dragon Warrior tables read from your own ROM (see above),
so it runs locally, not in the build.

## License

MIT, see `LICENSE`. The DieerGames name and logo (`site/img/dieergames.png`) are not part of
that grant: use your own mark in a fork. The packages in `site/files` and the pictures in
`companion/web/free` belong to the games they show and keep those licences. Game names belong to their owners. No game data is
in this repository.
