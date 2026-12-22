"""What is new, for players: one list, shown in the program (library window, "What's new")
and written to the website by tools/make_guides.py (site/news.html).

Only things a player can see or use belong here, newest first, each with its date. Server
upkeep and the admin page do not. `title` is a version of the program or a short name for
something on the website.
"""

NEWS = [
    dict(date="2026-12-22", title="Version 0.18", items=[
        "Guides: a new tab on the pages of Dragon Warrior and Dragon Warrior II, with 22 tables you can search and sort. Who can wear "
        "what and what it adds, the best gear in each town, items, spells, monsters and where they attack, bosses, shops, "
        "chests, levels, and how the game counts a blow",
        "Maps are drawn with the game's own ground, walls and trees, read from your ROM. Zoomed far out they keep the "
        "plain colours, which are easier to read there",
        "Chests that hold nothing are on the maps too, marked as empty. Moonbrooke Castle has two of them",
    ]),
    dict(date="2026-12-22", title="Version 0.17.1", items=[
        "No more slowdown in the first seconds of a game. On screens faster than 60 Hz the overlay could throw RetroArch "
        "out of step, and the picture ran at about 50 frames a second. Play now makes RetroArch keep the exact pace of "
        "the game, and puts your own setting back when you close it",
        "Dragon Warrior I and II: your level, the experience missing to the next one and your gold are the first line of "
        "the overlay's hero module",
        "Starting another game closes the overlay of the one before and opens its own",
    ]),
    dict(date="2026-12-22", title="Version 0.17", items=[
        "Free games: 67 of them, installed with one click and deleted with another. Spacewar! of 1962, Colossal Cave, "
        "Zork I to III, adventures such as Beneath a Steel Sky, NetHack, Freedoom, SuperTux, OpenTTD, homebrew for the "
        "NES and the Game Boy, and arcade games of the seventies and eighties. Each comes from its maker's own address, "
        "and your saves stay when you delete it",
        "Add a game: any game on this computer can stand in the library beside the built-in ones. It can be a Windows "
        "program, a file for ScummVM, DOSBox or another program, or a page made for the browser. Play time is counted",
        "The overlay shows the play time of the game and the clock at its top",
        "For people who make games: a developer kit for Godot 4, web pages and Python. A game made with it can show its "
        "achievements, steps and notes in the overlay",
    ]),
    dict(date="2026-12-22", title="Version 0.16", items=[
        "The violet look of the new website, now in the program too: the library, the overlay and the full map. It is "
        "the free theme every profile starts with. If you use another one, pick Violet in the shop of your profile",
        "The theme you use now colours every window. Before, the overlay, the achievement card and the full map did not "
        "follow it",
        "An achievement no longer pauses the game when the overlay is over it. The card took the focus from RetroArch, "
        "which then stopped until you clicked it",
        "The overlay and the full map stay in front of the game. On some starts they could open behind it",
    ]),
    dict(date="2026-12-21", title="Version 0.15.1", items=[
        "Play now really puts the overlay beside the game. In 0.15 it opened over the game unless the layout had "
        "been chosen in the settings",
        "Dragon Warrior II: the battle module stays when a monster runs away while others fight on",
        "The overlay fills its strip down to the taskbar",
        "A game's page opens at the top, with Play in view, instead of jumping down to the current step",
        "The games in the list and the profile can be reached and opened with the keyboard",
    ]),
    dict(date="2026-12-21", title="Version 0.15", items=[
        "A new look for the whole program: the library is led by the pictures of your games, with tabs for the "
        "walkthrough, achievements and notes. The overlay and the full map were redrawn to match. Your progress, "
        "trophies and settings stay as they are",
        "Play now puts the game at the left of the screen in a window as wide as its picture, and the overlay beside "
        "it, so nothing covers the game. The settings can switch back to the game filling the screen",
        "Games run smoothly with the overlay open. Over a fullscreen RetroArch the overlay could cost the game frames, "
        "mostly in fights",
        "Dragon Warrior and Dragon Warrior II monsters as profile pictures, 121 in all, read from your own ROM. A "
        "monster opens once you have defeated it. Twelve people of Dragon Warrior are there too, and the "
        "twenty built-in portraits were redrawn",
        "Profile backgrounds in the shop, for the points you earn: a night sky, a dawn, and pictures made from the "
        "games, such as the map of Alefgard, Charlock Castle or a monster parade",
        "The battle window no longer slips off the bottom of the overlay when the walkthrough text is long",
        "The program now needs Microsoft Edge WebView2, which Windows 11 has and Windows 10 usually has. If it is "
        "missing, the program says so and shows where to get it",
    ]),
    dict(date="2026-12-16", title="Version 0.14", items=[
        "The second game is here: Dragon Warrior II. A walkthrough of 56 steps, 58 achievements, and the route to the "
        "next goal on every map, by ship too. The battle window follows a whole group of enemies and tells who could "
        "fall this turn. The maps, monsters, shops and items are read from your own ROM. This game is new in the "
        "program and has not been played through in RetroArch with it yet: if something looks wrong, tell us under Ideas",
        "Share: a picture of your progress in a game, ready to paste into a post. It is drawn on your computer and "
        "sent nowhere",
        "Box art in the library, taken from RetroArch's own thumbnails or from libretro's public collection",
        "The profile window has a showcase for up to five trophies, and milestones that count across all games",
        "With an account you can switch on a public page with your level, trophies, play time and finished games. It "
        "is off until you switch it on",
        "Every achievement can show how many players have earned it, once at least five players have the game",
        "The full map keeps its filters in place when a description is long: the text scrolls instead",
    ]),
    dict(date="2026-12-16", title="Version 0.13", items=[
        "A finished game is marked in the library: a gold trophy beside it in the list, and on its page the day "
        "and the play time it was finished in. The mark stays when you load an older save",
        "The last step of Dragon Warrior now ticks itself off when the ending starts, so the walkthrough reaches "
        "32 of 32. The step also leads to the right place: the king waits on the castle's ground floor",
        "The time of the last save inside the game is now the real one. The event log no longer fills up with "
        "saves you did not make",
    ]),
    dict(date="2026-12-12", title="Version 0.12", items=[
        "The battle window now also shows in the last fight, against the Dragonlord's true form. Until now it "
        "stayed empty there, because the game draws that one enemy in a different way",
        "Every battle tells the worst the enemy can do in one turn, and warns when your HP is at or below it",
        "In the last fight the window gives the plan: when to cast HEALMORE, about how many hits and heals "
        "are left, and whether your MP is enough for them",
    ]),
    dict(date="2026-11-15", title="Version 0.11.1", items=[
        "Last save: the library and the overlay tell which RetroArch save state slot you saved to last and "
        "when, and when you last saved inside the game. A save you make while playing also goes into the "
        "event log with its slot number. The compact stats strip shows the last save too",
        "Play time: the time played in the game, in the adventure in hand, and in all games together. When a "
        "game is beaten, the play time it took is kept",
    ]),
    dict(date="2026-11-14", title="Version 0.10.1", items=[
        "The figures in the item and spell tips are now read from the game's own code: Herb 23 to 30 HP, HEAL "
        "10 to 17, HEALMORE 85 to 100, HURT 5 to 12, HURTMORE 58 to 65, a Torch lights 3 by 3 tiles and "
        "RADIANT 7 by 7, REPEL and Fairy Water last 127 steps, swamp costs 2 HP a step and a barrier 15",
        "New in the tips: Erdrick's Armor also stops an enemy's STOPSPELL, Magic Armor does not weaken fire "
        "breath, and the Fighter's Ring does nothing for your stats",
        "The battle window tells how much damage the enemy's spell or fire breath does, in the armor you wear",
    ]),
    dict(date="2026-11-14", title="Version 0.9", items=[
        "Rest the pointer on a weapon, armor, shield, item or spell named anywhere in the overlay and a small "
        "window tells what it does: attack or defense, how it compares with what you wear, its price, whether "
        "you have the gold, where it is sold and what a shop pays for it. It works for what you carry and for "
        "what the shops of a town sell",
    ]),
    dict(date="2026-11-14", title="Version 0.8", items=[
        "The program updates itself. It looks for a new version when it starts, tells you at the bottom of "
        "the library when there is one, and \"Update and restart\" downloads it, checks it against the "
        "checksum of the release and starts the new version. Your settings and progress stay as they are. "
        "The check can be switched off in the settings",
    ]),
    dict(date="2026-11-14", title="Version 0.7", items=[
        "Ideas: suggest a feature and vote on the ideas of other players, in the program (Ideas, at the bottom "
        "of the library) and on the website. The list shows what is planned, what is open for votes and what "
        "is done. It needs a free account; one account has one vote on each idea",
    ]),
    dict(date="2026-11-14", title="Version 0.6", items=[
        "The shop has more to spend points on: three more achievement chimes (Coin, Bells, Harp; each can be "
        "heard before buying), two more pop-up styles (a slim banner, and a card edged in the grade's colour) "
        "and bronze, silver, gold and platinum frames for the profile picture",
        "An earned achievement can also show as a message inside RetroArch, which helps in exclusive "
        "fullscreen where the overlay cannot show. RetroArch can save a screenshot at that moment too. Both "
        "are in the settings",
        "Discord can show the game you are playing, your level and place, and the step you are on. It is off "
        "until you switch it on in the settings",
    ]),
    dict(date="2026-11-14", title="Version 0.5", items=[
        "Achievement pop-up: an earned achievement slides in at the top of the screen with the trophy of its "
        "grade and Retro Companion's own chime. The sound can be switched off in the overlay's right-click menu",
        "Earned achievements carry a trophy in the colour of their grade in the overlay's achievements window",
        "Full-size map (F, or the corner icon of the map window): the whole of Alefgard with place names. "
        "Drag it to move, turn the wheel to zoom, click a place to read what is there",
        "The map tells for every town, cave and shrine whether you are done there, still have something to do, "
        "will need it later in the walkthrough, or never need it at all",
        "Every town, cave and dungeon floor has its own map with the chests, what is in them, and where each "
        "staircase leads. Filters switch towns, caves, quest spots, chests, stairs, monster zones, the route "
        "and the names on and off",
        "Profile picture in the library: twenty built-in portraits, or your own PNG or GIF picture",
        "This list: what is new, in the program and on the website",
    ]),
    dict(date="2026-11-14", title="Version 0.4", items=[
        "Compact form for every overlay window: one strip with an icon and the main figures, so the game "
        "stays visible. C switches all of them (Ctrl+Shift+C in RetroArch)",
    ]),
    dict(date="2026-11-14", title="Version 0.3", items=[
        "A beaten enemy now reads 0 HP in the battle window instead of a full bar",
        "Achievements window in the overlay: every achievement of the game, one group at a time",
        "Event log window: enemies beaten, levels, items, finished steps and achievements, newest first",
    ]),
    dict(date="2026-11-14", title="Open source", items=[
        "Retro Companion is open source under the MIT license. The program is downloaded from its release "
        "page on GitHub, where it is built from the public source",
    ]),
    dict(date="2026-11-13", title="Guides", items=[
        "Six Dragon Warrior guides on the website: the 32-step walkthrough, hidden items, levels and spells, "
        "shop prices, facts read from the game's code, and the game's history",
        "Tools inside the guides: experience, damage and gold calculators, Gwaelin's Love, tickable steps",
    ]),
    dict(date="2026-11-13", title="Supporters", items=[
        "A supporter page on the website. Retro Companion stays free; supporters pay for the server and the "
        "time each new game takes",
    ]),
    dict(date="2026-11-12", title="Version 0.2", items=[
        "First public version: the game library, the live walkthrough overlay for Dragon Warrior with map, "
        "routes and battle details, 50 achievements, trophies and levels, accounts and the leaderboard",
    ]),
]
