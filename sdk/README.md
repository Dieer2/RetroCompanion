# The developer kit

A game that uses this kit can report to the Retro Companion library what the player does: achievements,
steps, saves, and what the overlay should show. The game stays a game of its own. Started without the
library it runs exactly the same, only remembers what was earned, and tells it the next time it is
started from there.

| Folder | For |
| --- | --- |
| `godot/addons/retro_companion` | Godot 4, desktop and web exports |
| `web/companion.js` | games that run in a page |
| `python/companion.py` | Python 3.8 or newer, standard library only |
| `example` | a small page game that uses everything below |

Everything here is MIT licensed, like the program. Copy the file for your engine into your game.

## 1. Describe the game

Put a file named `retrocompanion.json` beside the game's program or page:

```json
{
  "id": "my_game",
  "title": "My game",
  "kind": "exe",
  "start": "my_game.exe",
  "year": 2026,
  "publisher": "Me",
  "blurb": "One or two sentences for the game's page.",
  "accent": "#e9bf55",
  "picture": "box.png",
  "steps": [
    {"id": "gate", "chapter": "The road", "title": "Open the gate", "lines": ["The key hangs in the mill."]}
  ],
  "achievements": [
    {"id": "gate", "group": "The road", "title": "Through", "text": "Open the gate", "points": 10},
    {"id": "coins", "group": "The road", "title": "Heavy pockets", "text": "Find 50 coins", "points": 20, "count": 50}
  ]
}
```

- `id`: small letters, digits and `_`, 2 to 40 of them. Never change it: the player's data belongs to it.
- `kind`: `exe` (a program of its own), `web` (a page) or `program` (another program opens the file).
- `start` and `picture`: file names inside the game's folder. The picture is a PNG, JPG or WebP, 3 wide and 4 tall.
- `points`: 1 to 50. Under 15 is a bronze trophy, from 15 silver, from 30 gold.
- `count`: the achievement is earned when `progress` reaches this number.
- `secret`: `true` hides the title and text until it is earned.
- `steps` and `achievements` can both be left out.

The player picks "Add a game" in the library and chooses the program or the page. Everything else is
read from this file.

## 2. Report from the game

The calls have the same names in every kit.

| Call | What it says |
| --- | --- |
| `unlock(id)` | an achievement is earned; calling it again does no harm |
| `progress(id, value)` | how far a counted achievement is |
| `step(id)` | a step is done |
| `display(view, summary)` | what the overlay shows, and one line for the library |
| `note(text)` | a line for the overlay's log |
| `saved(text)` | the player saved the game; the text names the save |
| `paused(on)` | play time stands still while it is on |
| `finished()` | the game has been finished |

**Godot 4.** Copy `addons/retro_companion` into the project and switch the plugin on in Project Settings >
Plugins. It adds an autoload named `Companion`:

```gdscript
Companion.unlock("gate")
Companion.display({"location": "The mill", "stats": "HP 12 of 20"}, "Level 3, the mill")
```

**Page.** `<script src="companion.js"></script>`, then `Companion.unlock("gate")`.

**Python.** `rc = Companion("earned.json")`, then `rc.unlock("gate")`, and `rc.close()` before the program ends.

An unknown id is refused, and the kit says so: a warning in Godot and in the browser's console, the
list `rc.refused` in Python.

## What the overlay can show

`display` takes any of these fields:

| Field | Shape |
| --- | --- |
| `location`, `stats`, `gear` | one line of text each |
| `nav`, `warn`, `notes`, `about` | a list of lines: where to go, what to look out for, the place, the player |
| `party` | rows with a bar: `[{"text": "Hero 12 of 20", "value": 12, "of": 20, "low": false}]` |
| `battle` | `{"title": "Wolf", "lines": [...], "foes": [rows with a bar]}`, only while it lasts |

Send it when something changed, not in every frame: each change draws the overlay again. The map module
is not open to added games yet.

## The line itself, for other engines

The library starts the game with the environment variable `RC_LINK`, an address such as
`http://127.0.0.1:47810/g/<key>`. When it is missing, the game was started on its own. A page game finds
the same in its own address: the path begins with `/g/<key>`.

Send one JSON object at a time with `POST <address>/rc/event` (64 KB at most). The answer is 200, or 400
with `{"error": "what is wrong"}`. A 404 means that the library is gone. `GET <address>/rc/state` gives
back what the library already has: `{"earned": [...], "steps": [...]}`.

```json
{"type": "hello", "version": "1.0", "earned": ["gate"], "steps": []}
{"type": "achievement", "id": "gate"}
{"type": "achievement", "id": "coins", "value": 12}
{"type": "step", "id": "gate"}
{"type": "show", "view": {"location": "The mill"}, "summary": "Level 3"}
{"type": "log", "text": "The miller waved"}
{"type": "save", "text": "Slot 1"}
{"type": "pause", "on": true}
{"type": "finished"}
```

Send `hello` first, with what was earned while the game ran on its own.

## What counts

The achievements of an added game are kept and shown on the player's computer. They give no points for
the level or the leaderboard: a description is a text file that anybody can write. Games that come with
Retro Companion do count.
