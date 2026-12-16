# -*- coding: utf-8 -*-
"""Dragon Warrior II: the walkthrough.

    STEPS               the steps in the order of play: id, ch, title, lines, and where they apply rec (level of the
                        Prince of Midenhall), optional, target (name, x, y on the world map), goal ("map", id) or
                        ("tile", map, x, y), soft, anchor
    DONE[id](g, f, v)   g = state.Game, f = flags(g), v = the set observe(g, v) fills (map ids and words)
    flags(g)            {milestone id: bool}
    observe(g, v)       to be called with every state: remembers what the game itself forgets
    goal_for(step, g, v)  the goal that fits this very state (else the step's own); may be ("area", map, x0, y0, x1, y1)
    current(g, v)       the step to do now, or None: the rule of companion/plugin.py
    LOC                 notes by map id; goods and prices are not here, tips.shop_notes() reads them from the ROM

Python 3.8, no imports but the state module of the plugin. Positions come from the ROM modules; what was also tried on
the running game is said in steps.md."""
from . import state as S

WORLD = 0x01
COPPER_SWORD, STAFF_THUNDER, ARMOR_GAIA = 0x06, 0x04, 0x1A
# Order of what can be worn, only to see whether a shopping step is already behind the player: it is done with the thing
# it names or with anything better.
BLADE = {0x01: 1, 0x05: 2, 0x02: 2, 0x06: 2, 0x03: 2, 0x07: 3, 0x04: 3, 0x08: 4, 0x09: 5, 0x0A: 5, 0x0B: 6, 0x0F: 7,
         0x0D: 8, 0x0E: 9, 0x10: 10, 0x0C: 11}
BODY = {0x11: 1, 0x15: 2, 0x16: 3, 0x12: 4, 0x18: 5, 0x19: 5, 0x1A: 6, 0x13: 6, 0x14: 6, 0x1B: 7, 0x17: 8}
SHIELD = {0x1C: 1, 0x1E: 2, 0x1D: 3, 0x20: 4, 0x1F: 5}

C1, C2, C3, C4, C5, C6, C7 = (
    "1 · Setting out", "2 · The lost princess", "3 · Over the strait", "4 · The wide sea", "5 · The five crests",
    "6 · The road to Rhone", "7 · Hargon's Castle")

STEPS = [
    # ------------------------------------------------------------------ 1
    dict(id="sword", ch=C1, title="Midenhall Castle: take the Copper Sword", goal=("tile", 0x03, 14, 2),
         lines=["The king sends you out to find your two cousins and to stop Hargon.",
                "Go down the stairs. The chest beside them holds a Copper Sword and 50 gold: stand on it and use SEARCH.",
                "Open it before you leave the castle. Once you have been outside it is empty.",
                "Then use EQUIP to take the sword in hand."]),
    dict(id="lv3", ch=C1, title="Train to level 3 near the castle", rec=3,
         lines=["Fight Slimes and Big Slugs on the grass around Midenhall.",
                "The inn in the castle costs 4 gold. The king saves your game and tells how much experience you need.",
                "Buy some Medical Herbs (15 gold) in the castle: this prince never learns a spell."]),
    dict(id="gear1", ch=C1, title="Leftwyne: Leather Shield and Chain Mail", rec=5,
         target=("Leftwyne", 167, 50), goal=("tile", 0x05, 5, 5),
         lines=["Leftwyne lies far to the west of Midenhall.",
                "Buy the Leather Shield (90 gold) first, then save up for Chain Mail (480).",
                "The Chain Sickle (390) is the best weapon sold here.",
                "Fight close to the town and sleep at the inn for 6 gold."]),
    dict(id="cannock", ch=C1, title="Cannock Castle: ask for the prince", rec=5,
         target=("Cannock Castle", 159, 16), goal=("tile", 0x06, 3, 5),
         lines=["Cannock is north of Leftwyne. Talk to the king.",
                "His son has already left for the Spring of Bravery.",
                "The king also saves your game."]),
    dict(id="spring", ch=C1, title="Spring of Bravery: the old man", rec=6,
         target=("Spring of Bravery", 222, 8), goal=("tile", 0x40, 9, 11),
         lines=["The cave is in the far northeast, north of Midenhall.",
                "Talk to the old man at the spring. The prince has been here and is gone again.",
                "Carry Antidote Herbs (8 gold): the Babbles on the way there can poison you.",
                "After this talk the prince waits in Leftwyne."]),
    dict(id="prince", ch=C1, title="Leftwyne: the Prince of Cannock joins",
         target=("Leftwyne", 167, 50), goal=("tile", 0x05, 18, 17),
         lines=["The prince sits in the inn of Leftwyne. Talk to him and he joins you.",
                "You do not have to go back to the king of Midenhall first.",
                "He starts at level 1 and can cast Heal."]),
    dict(id="gear2", ch=C1, title="Leftwyne: armor and a weapon for the prince", rec=7,
         target=("Leftwyne", 167, 50), goal=("tile", 0x05, 5, 5),
         lines=["He can wear the same things: Chain Mail (480), Leather Shield (90) and Chain Sickle (390).",
                "Use EQUIP for him too.",
                "Fight around Leftwyne until he has gained a few levels. Experience is not shared: each of you gets all "
                "of it."]),
    dict(id="silver", ch=C1, title="Lake Cave: the Silver Key", rec=7,
         target=("Lake Cave", 93, 12), goal=("tile", 0x2D, 20, 20),
         lines=["The cave is on the lake west of Cannock.",
                "The key lies in a chest on the second floor down.",
                "Big Cobras poison. The prince learns Antidote at level 6. Until then carry Antidote Herbs.",
                "The key opens silver doors in towns and every door in caves and towers. It is never used up."]),
    # ------------------------------------------------------------------ 2
    dict(id="hamlin", ch=C2, title="Through the cave to Hamlin", rec=8,
         target=("Shrine southwest of Cannock", 142, 24), goal=("map", 0x07),
         lines=["The guards in the shrine southwest of Cannock let you pass now that you are two.",
                "Walk on through the short cave behind it and cross the land to Hamlin in the south.",
                "Zombies have 60 HP, and Centipods are hard to hurt with a weapon.",
                "The priest in the north of Hamlin saves your game."]),
    dict(id="gear3", ch=C2, title="Hamlin: Broad Sword, Full Plate, Steel Shield", rec=10,
         target=("Hamlin", 124, 85), goal=("tile", 0x07, 21, 17),
         lines=["For the Prince of Midenhall: Full Plate Armor (1000), Broad Sword (1500), Steel Shield (2000).",
                "For the Prince of Cannock: the Iron Spear (770).",
                "Sell the old pieces: a shop pays three quarters of the price.",
                "The Smokes near the Wind Tower in the south carry 40 gold each."]),
    dict(id="ruins", ch=C2, title="Moonbrooke Castle: what the dead tell", optional=True, rec=10,
         target=("Moonbrooke Castle", 97, 111), goal=("map", 0x09),
         lines=["The castle southwest of Hamlin lies in ruins.",
                "The ghost of the king says that his daughter was turned into a dog.",
                "Another flame tells where the Mirror of Ra was lost.",
                "Only the story is here. You can skip it."]),
    dict(id="mirror", ch=C2, title="Find the Mirror of Ra in the swamp", rec=10,
         target=("Mirror of Ra", 146, 109), goal=("tile", WORLD, 146, 109),
         lines=["Southeast of Hamlin is a swamp from which four bridges can be seen.",
                "Stand on the marked tile and use SEARCH.",
                "Each step in a swamp costs every hero 2 HP."]),
    dict(id="princess", ch=C2, title="Hamlin: turn the dog back into the princess",
         target=("Hamlin", 124, 85), goal=("tile", 0x07, 12, 3),
         lines=["A dog runs about in the north of Hamlin and follows you.",
                "When it is right beside you, choose ITEM and USE the Mirror of Ra.",
                "The Princess of Moonbrooke joins at level 1. She can cast Healmore already.",
                "She has only 32 HP. Let her parry at first."]),
    # ------------------------------------------------------------------ 3
    dict(id="cloak", ch=C3, title="Wind Tower: the Cloak of Wind", rec=11,
         target=("Wind Tower", 139, 123), goal=("tile", 0x59, 2, 4),
         lines=["The tower stands south of Hamlin, beyond the swamp of the mirror.",
                "The cloak is in a chest on the second floor, but you have to climb to the fifth and come down again.",
                "Megapedes have 110 defense: use spells on them.",
                "The princess learns Infernos at level 4."]),
    dict(id="horn", ch=C3, title="Dragon's Horn: glide over the strait", rec=12,
         target=("Dragon's Horn South", 12, 71), goal=("tile", 0x65, 3, 0),
         lines=["Save in Hamlin first. Then pass the shrine southwest of Moonbrooke: the guard wants to see all three of you.",
                "Walk through the desert to the southern Dragon's Horn and climb to the sixth floor.",
                "Choose ITEM and USE the Cloak of Wind, so that somebody wears it.",
                "Step off the north edge of the roof. You glide over the water to the northern shore."]),
    dict(id="gremlins", ch=C3, title="Lianport: beat the two Gremlins", rec=12,
         target=("Lianport", 28, 55), goal=("tile", 0x0B, 5, 8),
         lines=["Lianport is northeast of the northern Dragon's Horn. Rest at the inn first (20 gold).",
                "Then walk up to the two monsters that hold a girl in the west of the town.",
                "Each Gremlin has 60 HP, can put you to sleep and heals itself.",
                "Strike at one until it falls."]),
    dict(id="ship", ch=C3, title="Lianport: the ship is yours",
         target=("Lianport", 28, 55), goal=("tile", 0x0B, 19, 5),
         lines=["Talk to the old man at the pier in the east of the town. He is the girl's grandfather.",
                "He steps aside. Walk onto the ship and leave by sea.",
                "Clothes Hiding (1250 gold) from the shop here is good armor for the princess."]),
    # ------------------------------------------------------------------ 4
    dict(id="tantegel", ch=C4, title="Tantegel Castle: save and shop", rec=13,
         target=("Tantegel Castle", 57, 45), goal=("tile", 0x0C, 27, 7),
         lines=["Sail east from Lianport to Alefgard, the land of the first game.",
                "The old man in the east of the castle saves your game.",
                "The inn costs only 2 gold a head, so this is a cheap base for training.",
                "The weapon shop sells the Iron Helmet (3150)."]),
    dict(id="erdsword", ch=C4, title="Charlock Castle: the Sword of Erdrick", optional=True, rec=14,
         target=("Charlock Castle", 59, 51), goal=("tile", 0x34, 14, 16),
         lines=["Charlock is just south of Tantegel. Walk through the Cave to Rimuldar, or land there with the ship.",
                "Go down to the lower floors and come up again to the chest with the sword.",
                "It gives 40 attack and costs nothing. The Dragon Killer (8000) gives 50.",
                "The Dragonlord's grandson sits on the lowest floor."]),
    dict(id="tresures", ch=C4, title="The sunken treasure", optional=True,
         target=("Tresures", 30, 252), goal=("tile", WORLD, 30, 252),
         lines=["The pirate ship Relentless lies in the sea in the far northwest.",
                "Sail onto the marked tile and use SEARCH to bring up the Tresures.",
                "You cannot open them. They belong to a merchant in Lianport."]),
    dict(id="flute", ch=C4, title="Lianport: the Echoing Flute", optional=True,
         target=("Lianport", 28, 55), goal=("tile", 0x0B, 23, 13),
         lines=["The merchant lives in the southeast of Lianport behind a silver door.",
                "Talk to the old man at the pier, step onto the ship there and sail the few tiles south to that door.",
                "He takes the Tresures and gives you the Echoing Flute. It echoes where a crest is still to be found.",
                "This guide names the places, so you can do without it."]),
    dict(id="golden", ch=C4, title="Zahan: the Golden Key", rec=13,
         target=("Zahan", 239, 233), goal=("tile", 0x10, 18, 4),
         lines=["Zahan is a fishing village on an island in the far southeast.",
                "Go to the dog at the eastern houses. It runs to the place where the key is buried.",
                "Stand beside the dog on the marked tile and use SEARCH.",
                "Keep the Silver Key as well: in towns each key opens only its own doors."]),
    dict(id="sun", ch=C4, title="Fire Shrine: the Sun Crest", rec=13,
         target=("Fire Shrine", 208, 216), goal=("tile", 0x1E, 8, 0),
         lines=["The Fire Shrine is northwest of Zahan.",
                "The crest is not inside the walls: walk around them to the northeast corner.",
                "Stand on the marked tile and use SEARCH. This is the first of the five crests."]),
    dict(id="token", ch=C4, title="Midenhall Castle: the Token of Erdrick", optional=True,
         target=("Midenhall Castle", 213, 59), goal=("tile", 0x03, 21, 15),
         lines=["The golden door in the southeast of the castle leads to the treasure room.",
                "One of the chests holds the Token of Erdrick.",
                "The others hold a Lottery Ticket, a Medical Herb and some gold."]),
    dict(id="erdshield", ch=C4, title="Cannock Castle: the Shield of Erdrick", optional=True,
         target=("Cannock Castle", 159, 16), goal=("tile", 0x06, 10, 10),
         lines=["Open the golden door in the middle of the castle and walk to the chest.",
                "The shield gives 20 defense, more than any shield from a shop."]),
    dict(id="erdhelmet", ch=C4, title="The Helmet of Erdrick", optional=True,
         target=("Shrine southeast of Rimuldar", 77, 79), goal=("tile", 0x1C, 4, 5),
         lines=["Carry the Token of Erdrick to the keeper in the shrine southeast of Rimuldar.",
                "He gives you the helmet: 20 defense.",
                "Travel doors are the short way: behind the golden doors of the shrine southwest of Cannock one leads there "
                "by way of two more shrines."]),
    # ------------------------------------------------------------------ 5
    dict(id="jailor", ch=C5, title="Wellgarth: buy the Jailor's Key", rec=14,
         target=("Wellgarth", 147, 209), goal=("tile", 0x14, 3, 8),
         lines=["Wellgarth looks empty. Open the golden door and take the stairs: the town is underground.",
                "The item dealer in the west has an empty line in his list, the third one.",
                "Choose that empty line: it is the Jailor's Key for 2000 gold.",
                "It opens prison cells."]),
    dict(id="wgkey", ch=C5, title="Wellgarth: Roge Fastfinger and the Watergate Key",
         target=("Wellgarth", 147, 209), goal=("tile", 0x14, 22, 1),
         lines=["Open the cell in the northeast with the Jailor's Key. It looks empty.",
                "Go on through the second door: Roge hides in the corner behind the cell. Talk to him.",
                "He hands over the Watergate Key of Tuhn."]),
    dict(id="lv17", ch=C5, title="Osterfair: train to level 17", rec=17,
         target=("Osterfair Castle", 213, 141), goal=("tile", 0x0F, 8, 21),
         lines=["Osterfair is on the large island south of Midenhall.",
                "Most monsters here give 60 to 70 experience. A Metal Slime gives 135, if you hit it before it runs.",
                "The shop has the Dragon Killer (8000), Magic Armor (4300) and the Iron Helmet (3150).",
                "The Prince of Cannock learns Stepguard at his level 17: it protects you from striped floors."]),
    dict(id="moon", ch=C5, title="Osterfair: fight for the Moon Crest", rec=16,
         target=("Osterfair Castle", 213, 141), goal=("tile", 0x0F, 14, 6),
         lines=["Talk to the king. He saves your game and offers a fight. Say YES: it is a Saber Lion, 80 HP, attack 95.",
                "After the fight talk to the king AGAIN before you leave the castle.",
                "He gives you the Moon Crest. If you walk out first, you have to fight once more."]),
    dict(id="gaia", ch=C5, title="Osterfair: the Armor of Gaia", optional=True,
         target=("Osterfair Castle", 213, 141), goal=("tile", 0x0F, 6, 20),
         lines=["The armor is in a chest behind the weapon dealer's golden door.",
                "It gives the Prince of Midenhall 35 defense."]),
    dict(id="staff", ch=C5, title="Midenhall prison: the Staff of Thunder", optional=True, rec=16,
         target=("Midenhall Castle", 213, 59), goal=("tile", 0x04, 1, 7),
         lines=["An Evil Clown sits in a cell under Midenhall Castle and asks you to let him go.",
                "Talk to him and fight: 67 HP, attack 73. He leaves a Staff of Thunder, so keep a slot free.",
                "Anybody can use the staff in battle: 10 to 39 HP to every enemy of one group, without MP."]),
    dict(id="water", ch=C5, title="Hamlin waterway: the Water Crest", rec=17,
         target=("Hamlin", 124, 85), goal=("tile", 0x08, 5, 1),
         lines=["Open the golden door in the north of Hamlin and take the stairs down to the waterway.",
                "Open the cell with the Jailor's Key. Two Ozwargs wait there: 69 HP each, with Firebane and Sleep.",
                "Then SEARCH the marked tile in the cell for the Water Crest."]),
    dict(id="stars", ch=C5, title="Lighthouse: the Stars Crest", rec=18,
         target=("Lighthouse", 63, 103), goal=("tile", 0x51, 30, 28),
         lines=["The Lighthouse stands south of Alefgard.",
                "The way leads up to the seventh floor and down again to a chest on the second. Two doors open with your keys.",
                "You do not have to follow the old wizard.",
                "The chest looks empty, then four Gremlins attack. Beat them, do not run: they leave the Stars Crest."]),
    dict(id="weaver", ch=C5, title="Dew's Yarn and the Magic Loom", optional=True, rec=17,
         target=("Dragon's Horn North", 13, 67), goal=("tile", 0x68, 6, 9),
         lines=["Yarn: SEARCH on the third floor of the northern Dragon's Horn. Any tile will do, one try in four works.",
                "Loom: the chest in the western house of Zahan, behind a jail door.",
                "The striped floor there costs 15 HP a step. Use Stepguard.",
                "Together they become the Water Flying Cloth, the best armor for the princess."]),
    dict(id="watergate", ch=C5, title="Tuhn: open the watergate", rec=18,
         target=("Tuhn", 69, 133), goal=("tile", 0x12, 2, 4),
         lines=["Tuhn is south of the Lighthouse. Monsters are stronger here; the inn costs 40 gold a head.",
                "The jail door in the northwest of the village leads down to the watergate.",
                "USE the Watergate Key on the marked tile. The dry riverbed fills with water.",
                "Now your ship can reach the Tower of the Moon."]),
    dict(id="cloth", ch=C5, title="Tuhn: the Water Flying Cloth", optional=True,
         target=("Tuhn", 69, 133), goal=("tile", 0x11, 6, 22),
         lines=["Give the loom and the yarn to Don Mahone, behind the golden door in the southwest.",
                "The cloth is ready only after you save at a king or priest, reset the game and continue your quest.",
                "Then talk to him again. The princess needs a free slot.",
                "The cloth gives 35 defense and halves the damage of spells and breath."]),
    dict(id="fragment", ch=C5, title="Tower of the Moon: the Moon Fragment", rec=20,
         target=("Tower of the Moon", 71, 145), goal=("tile", 0x49, 16, 2),
         lines=["Sail down the new river from Tuhn to the tower in the south.",
                "The Moon Fragment is in a chest on the ground floor, but you have to climb to the fifth and come down again.",
                "Gold Orcs carry 255 gold each."]),
    # ------------------------------------------------------------------ 6
    dict(id="tide", ch=C6, title="Raise the tide with the Moon Fragment",
         target=("Shoals around the Sea Cave", 181, 167), goal=("tile", WORLD, 181, 172),
         lines=["Sail to the ring of shoals in the ocean southwest of Osterfair.",
                "Stop right beside the shoals and USE the Moon Fragment.",
                "The water rises and your ship can reach the cave."]),
    dict(id="malrotheye", ch=C6, title="Sea Cave: the Eye of Malroth", rec=22,
         target=("Sea Cave", 181, 167), goal=("tile", 0x33, 22, 2),
         lines=["Go down to the fifth floor. The lava costs 1 HP a step, and Stepguard does not help against it.",
                "Two Evil Clowns stand in the way at the bottom, and you cannot run from them.",
                "Behind them the chest holds the Eye of Malroth."]),
    dict(id="beran", ch=C6, title="Beran: save and stock up", rec=23,
         target=("Beran", 34, 193), goal=("tile", 0x15, 2, 2),
         lines=["Beran is in the far southwest. The priest in the northwest corner saves your game.",
                "The Shield of Strength (21500) heals its user in battle as often as you like, 27 to 101 HP.",
                "Give one to each prince before the end. The princess can use one from her bag.",
                "A travel door in Beran leads to the cave to Rhone."]),
    dict(id="cave", ch=C6, title="Open the cave to Rhone with the Eye", rec=23,
         target=("Cave to Rhone", 115, 197), goal=("tile", WORLD, 118, 200),
         lines=["Open the jail door in the north of Beran, cross the striped floor and take the travel door.",
                "From the shrine walk west into the swamp and USE the Eye of Malroth.",
                "A cave opens in the mountain.",
                "The game does not save this. After a reset use the Eye again."]),
    dict(id="life", ch=C6, title="Cave to Rhone: the Life Crest", rec=23,
         target=("Cave to Rhone", 115, 197), goal=("tile", 0x37, 16, 16),
         lines=["Near the entrance stairs lead down to a small cellar.",
                "The chest there holds the Life Crest.",
                "Go back now if you have all five crests: you need the Charm of Rubiss for Hargon's Castle."]),
    dict(id="charm", ch=C6, title="Rubiss's Shrine: the Charm of Rubiss",
         target=("Rubiss's Shrine", 200, 115), goal=("tile", 0x29, 3, 3),
         lines=["The shrine is in the sea between Midenhall and Osterfair.",
                "Walk down to the lowest floor and step into the middle with all five crests.",
                "Rubiss gives you her Charm. It breaks the illusion over Hargon's Castle."]),
    dict(id="armor", ch=C6, title="Cave to Rhone: the Armor of Erdrick", optional=True, rec=25,
         target=("Cave to Rhone", 115, 197), goal=("tile", 0x3E, 24, 14),
         lines=["The chest is on the fifth floor.",
                "40 defense, a quarter less damage from spells and breath, and no swamp or striped floor hurts the wearer.",
                "Most floors have pits that look like plain floor. Follow the marked route exactly."]),
    dict(id="thunder", ch=C6, title="Cave to Rhone: the Thunder Sword", optional=True, rec=25,
         target=("Cave to Rhone", 115, 197), goal=("tile", 0x3C, 14, 50),
         lines=["The strongest sword without a curse: 80 attack.",
                "It lies in a part of the third floor that you reach only by falling through a pit of the fourth floor.",
                "Every hero can use it in battle: 11 to 43 HP to every enemy of one group."]),
    dict(id="shrine", ch=C6, title="Over the plateau to the Rhone Shrine", rec=26,
         target=("Rhone Shrine", 138, 154), goal=("tile", 0x1F, 4, 3),
         lines=["Climb the cave to the sixth floor and walk out onto the plateau.",
                "Giants have 155 HP, and Blizzards cast Defeat, which can kill at once.",
                "Run from fights and walk northeast to the shrine. The priest heals, revives and saves for free.",
                "With your game saved here a defeat leaves everybody alive and healed."]),
    # ------------------------------------------------------------------ 7
    dict(id="lv30", ch=C7, title="Train to level 30 beside the shrine", rec=30, goal=("tile", 0x1F, 4, 3),
         lines=["Fight close to the Rhone Shrine and go back to the priest whenever MP run low.",
                "Use Explodet and Firebane against groups, and kill Blizzards first.",
                "The princess learns Healall at level 15 and Explodet at 19.",
                "More levels make the last fights calmer."]),
    dict(id="illusion", ch=C7, title="Hargon's Castle: break the illusion", rec=30,
         target=("Hargon's Castle", 94, 165), goal=("map", 0x16),
         lines=["The castle in the west of the plateau looks like Midenhall, and everybody is friendly. It is a trick.",
                "USE the Charm of Rubiss anywhere inside and you see the real castle.",
                "Nothing you find or buy in the false castle stays with you."]),
    dict(id="lift", ch=C7, title="Ground floor: use the Eye of Malroth", rec=30, goal=("tile", 0x16, 13, 4),
         lines=["Open the jail door, then the golden door to the throne room. The striped floors hurt: use Stepguard.",
                "Two Gold Batboons stand in the hall. The marked route leads around them.",
                "On the marked tile in the throne room USE the Eye of Malroth. It lifts you to the second floor."]),
    dict(id="atlas", ch=C7, title="Fourth floor: Atlas", rec=30, goal=("tile", 0x46, 13, 11),
         lines=["Atlas has 250 HP and 195 attack. He strikes twice a turn and has no magic.",
                "Let the princess cast Defence on him and the Prince of Cannock Increase.",
                "Heal early: two blows in one turn can kill."]),
    dict(id="bazuzu", ch=C7, title="Fifth floor: Bazuzu", rec=30, goal=("tile", 0x47, 3, 3),
         lines=["Bazuzu has 250 HP and 127 attack. He casts Sleep, Defeat, Firebane and Explodet.",
                "Sleep works on him about half of the time.",
                "He can heal himself fully, so strike with all you have once he is weak."]),
    dict(id="zarlox", ch=C7, title="Sixth floor: Zarlox", rec=30, goal=("tile", 0x48, 23, 7),
         lines=["Zarlox has 250 HP and 200 attack. He casts Explodet, breathes fire and can heal himself fully.",
                "Defence never fails on him: cast it a few times first.",
                "If MP are low afterwards, go back to the shrine and rest. The three stay dead until the game is reset."]),
    dict(id="hargon", ch=C7, title="Seventh floor: Hargon", rec=32, goal=("tile", 0x17, 7, 5),
         lines=["Hargon has 230 HP and 180 attack. He casts Explodet and Sleep and often heals himself fully.",
                "Stopspell can silence him, so try it in the first turns.",
                "Save MP: one more fight follows, with no rest between them."]),
    dict(id="malroth", ch=C7, title="Malroth", rec=35, goal=("tile", 0x17, 7, 7),
         lines=["Heal everybody first, then walk down from the altar. The hall shakes and Malroth comes.",
                "He has 250 HP and 255 attack. His flames hit all three of you, and he can heal himself fully.",
                "Damage spells do nothing to him. Cast Increase first, and Defence on him.",
                "The Prince of Midenhall strikes, the other two heal."]),
    dict(id="ending", ch=C7, title="Home to Midenhall",
         target=("Midenhall Castle", 213, 59), goal=("tile", 0x03, 15, 3),
         lines=["All three of you are alive and healed, and no ground hurts you any more.",
                "Walk into Midenhall Castle and go up to the king to see the ending.",
                "The game does not save this victory, so do not switch it off before you have seen the king."]),
]

SOFT = ("hamlin", "tantegel", "beran")               # visits: not asked for any more once something later is done
for _s in STEPS:
    _gear = _s["id"].startswith(("gear", "lv"))
    _s["soft"] = bool(_s.get("optional") or _gear or _s["id"] in SOFT)
    _s["anchor"] = not (_s.get("optional") or _gear)
BY_ID = {s["id"]: s for s in STEPS}


# --------------------------------------------------------------------------
# PROGRESS
# --------------------------------------------------------------------------
def flags(g):
    return {name: bool(test(g)) for name, test, _ in S.MILESTONES}


def observe(g, v):
    """Remembers the maps that were entered, and what the game itself does not keep: sold, used up, not saved."""
    v.add(g.map)
    for word, seen in (("staff", g.has(STAFF_THUNDER)), ("gaia", g.has(ARMOR_GAIA)), ("flute", S.have_flute(g)),
                       ("ended", S.ending_started(g))):
        if seen:
            v.add(word)


def _best(g, hero, table):
    """The rank of the best thing of this kind the hero carries, worn or not; 0 without one."""
    p = g.party[hero]
    return max([table.get(i, 0) for i, _ in p.bag] or [0]) if p.present else 0


def _outfit(g, hero, blade, body, shield):
    return _best(g, hero, BLADE) >= blade and _best(g, hero, BODY) >= body and _best(g, hero, SHIELD) >= shield


def _level(g):
    return g.party[0].level


def _rhone(g, v):
    """The cave is behind the party: it has been in the Rhone Shrine."""
    return g.save_point == 5 or 0x1F in v


def _past(f, v):
    """The three on the stairs do not matter any more."""
    return f["hargon_beaten"] or f["malroth_beaten"] or "ended" in v


DONE = {
    "sword":     lambda g, f, v: g.has(COPPER_SWORD) or WORLD in v or _level(g) >= 2,
    "lv3":       lambda g, f, v: _level(g) >= 3,
    "gear1":     lambda g, f, v: _outfit(g, 0, 0, 3, 1),
    "cannock":   lambda g, f, v: f["asked_cannock"],
    "spring":    lambda g, f, v: f["asked_spring"],
    "prince":    lambda g, f, v: f["cannock_joined"],
    "gear2":     lambda g, f, v: _outfit(g, 1, 3, 3, 1),
    "silver":    lambda g, f, v: f["silver_key"] or f["golden_key"],
    "hamlin":    lambda g, f, v: 0x07 in v or f["moonbrooke_joined"],
    "gear3":     lambda g, f, v: _outfit(g, 0, 5, 5, 2),
    "ruins":     lambda g, f, v: 0x09 in v,
    "mirror":    lambda g, f, v: f["mirror_of_ra"],
    "princess":  lambda g, f, v: f["moonbrooke_joined"],
    "cloak":     lambda g, f, v: f["cloak_of_wind"] or f["gremlins_beaten"] or 0x0B in v,
    "horn":      lambda g, f, v: f["gremlins_beaten"] or 0x0B in v,
    "gremlins":  lambda g, f, v: f["gremlins_beaten"],
    "ship":      lambda g, f, v: f["ship"],
    "tantegel":  lambda g, f, v: 0x0C in v,
    "erdsword":  lambda g, f, v: f["sword_of_erdrick"] or _best(g, 0, BLADE) >= 8,
    "tresures":  lambda g, f, v: f["tresures"] or "flute" in v,
    "flute":     lambda g, f, v: f["echoing_flute"] or "flute" in v,
    "golden":    lambda g, f, v: f["golden_key"],
    "sun":       lambda g, f, v: f["sun_crest"],
    "token":     lambda g, f, v: f["token"],
    "erdshield": lambda g, f, v: f["shield_of_erdrick"],
    "erdhelmet": lambda g, f, v: f["helmet_of_erdrick"],
    "jailor":    lambda g, f, v: f["jailors_key"],
    "wgkey":     lambda g, f, v: f["watergate_key"],
    "lv17":      lambda g, f, v: _level(g) >= 17,
    "moon":      lambda g, f, v: f["moon_crest"],
    "gaia":      lambda g, f, v: "gaia" in v or f["armor_of_erdrick"],
    "staff":     lambda g, f, v: "staff" in v,
    "water":     lambda g, f, v: f["water_crest"],
    "stars":     lambda g, f, v: f["stars_crest"],
    "weaver":    lambda g, f, v: f["loom"] and f["yarn"],
    "watergate": lambda g, f, v: f["watergate_open"],
    "cloth":     lambda g, f, v: f["water_flying_cloth"],
    "fragment":  lambda g, f, v: f["moon_fragment"],
    "tide":      lambda g, f, v: f["shoals_down"],
    "malrotheye": lambda g, f, v: f["eye_of_malroth"],
    "beran":     lambda g, f, v: 0x15 in v,
    "cave":      lambda g, f, v: f["rhone_open"] or f["life_crest"] or _rhone(g, v),
    "life":      lambda g, f, v: f["life_crest"],
    "charm":     lambda g, f, v: f["charm_of_rubiss"],
    "armor":     lambda g, f, v: f["armor_of_erdrick"],
    "thunder":   lambda g, f, v: f["thunder_sword"],
    "shrine":    lambda g, f, v: _rhone(g, v),
    "lv30":      lambda g, f, v: _level(g) >= 30,
    "illusion":  lambda g, f, v: 0x16 in v,
    "lift":      lambda g, f, v: 0x44 in v,
    "atlas":     lambda g, f, v: f["atlas_beaten"] or _past(f, v),
    "bazuzu":    lambda g, f, v: f["bazuzu_beaten"] or _past(f, v),
    "zarlox":    lambda g, f, v: f["zarlox_beaten"] or _past(f, v),
    "hargon":    lambda g, f, v: _past(f, v),
    "malroth":   lambda g, f, v: f["malroth_beaten"] or "ended" in v,
    "ending":    lambda g, f, v: "ended" in v,
}


def current(g, v, f=None):
    """The first step that is not done; a soft one only while no anchor behind it is done."""
    f = f or flags(g)
    done = [bool(DONE[s["id"]](g, f, v)) for s in STEPS]
    last = max([i for i, s in enumerate(STEPS) if done[i] and s["anchor"]] or [-1])
    for i, s in enumerate(STEPS):
        if not done[i] and not (s["soft"] and i < last):
            return s
    return None


# --------------------------------------------------------------------------
# GOALS THAT DEPEND ON THE STATE
# --------------------------------------------------------------------------
TIDE_AREA = ("area", WORLD, 177, 162, 185, 172)      # where the Moon Fragment works, from the ship
EYE_AREA = ("area", WORLD, 113, 198, 118, 200)       # where the Eye of Malroth opens the cave
IN_CAVE = frozenset(range(0x37, 0x40))
CASTLE = (0x16, 0x44, 0x45, 0x46, 0x47, 0x48, 0x17)


def _beyond(g):
    """On the plateau of Rhone or in one of its buildings. The plateau spans these tiles of the world map; no other
    land that can be walked on lies among them."""
    if g.map == WORLD:
        return 84 <= g.x <= 145 and 145 <= g.y <= 185
    return g.map in (0x00, 0x1F) or g.map in CASTLE


def goal_for(step, g, v=()):
    """The goal of this step in this state. Without a state (g None) the one written in the step."""
    goal, sid = step.get("goal"), step["id"]
    if g is None:
        return goal
    if sid == "golden" and g.map == 0x10 and g.person5_x not in (None, 0, 18):
        return ("tile", 0x10, 22, 8)                 # the key lies where the dog ran to
    if sid == "tide":
        return TIDE_AREA
    if sid == "cave":
        return EYE_AREA
    if sid in ("life", "armor", "thunder", "shrine") and not g.rhone and g.map not in IN_CAVE and not _beyond(g):
        return EYE_AREA                              # closed again by a reset: use the Eye first
    if sid == "weaver" and S.have_yarn(g):
        return ("tile", 0x10, 2, 2)
    if sid == "cloth" and g.mahone == 1:
        return ("tile", 0x0C, 27, 7)                 # save, reset, go on: Tantegel can be reached by ship
    return goal


# --------------------------------------------------------------------------
# NOTES BY MAP
# --------------------------------------------------------------------------
LOC = {
    0x00: ["This is not Midenhall. USE the Charm of Rubiss anywhere to see the real castle.",
           "Nothing you find, buy or spend here stays with you."],
    0x02: ["The king saves your game and tells how much experience each of you needs."],
    0x03: ["Copper Sword and 50 gold: the chest beside the stairs, only before you leave the castle for the first "
           "time.",
           "Treasure room behind the golden door in the southeast: Token of Erdrick, Lottery Ticket, Medical Herb, "
           "gold.",
           "The travel door leads to the shrine west of Zahan."],
    0x04: ["Evil Clown in the southwestern cell: 67 HP, attack 73. He leaves a Staff of Thunder.",
           "The prisoner behind the other jail door tells that the Crest of Life is on the dark road to Rhone."],
    0x05: ["House of Healing: poison 2, revival 20, curse 100 gold, each times the level.",
           "Lottery: three equal marks win. Item shops sometimes add a ticket to what you buy."],
    0x06: ["The king saves your game.",
           "Shield of Erdrick: the chest behind the golden door in the middle.",
           "House of Healing in the northeast."],
    0x07: ["The priest in the north saves your game. House of Healing and lottery in the east.",
           "The dog in the north is the Princess of Moonbrooke.",
           "Waterway with the Water Crest: golden door in the north, then the stairs."],
    0x08: ["Two Ozwargs behind the jail doors: 69 HP each, Firebane, Sleep and Healmore.",
           "Water Crest: SEARCH the marked tile in the cell."],
    0x09: ["One of the flames tells that the Mirror of Ra lies in a swamp southeast of Hamlin, where four bridges can "
           "be seen.",
           "There is no shop and no inn here."],
    0x0B: ["Two Gremlins hold a girl in the west of the town. Beat them and her grandfather lets you onto his ship.",
           "The merchant in the southeast trades the Tresures for the Echoing Flute. Sail to his door from the pier.",
           "House of Healing and lottery. Nobody saves your game here."],
    0x0C: ["The old man in the east saves your game. The one in the southeast corner restores MP for free.",
           "Another old man lifts curses. House of Healing in the east."],
    0x0F: ["The king saves your game and gives the Moon Crest after a fight. Talk to him again before you leave.",
           "Armor of Gaia: the chest behind the weapon dealer's golden door."],
    0x10: ["Golden Key: the dog in the east shows the place.",
           "Magic Loom: the chest in the western house, behind a jail door and a striped floor of 15 HP a step.",
           "Nobody saves your game here."],
    0x11: ["Watergate: the jail door in the northwest. Don Mahone the weaver: the golden door in the southwest.",
           "House of Healing. Nobody saves your game here."],
    0x12: ["USE the Watergate Key on the marked tile. The key is used up."],
    0x13: ["The town is underground: golden door, then the stairs."],
    0x14: ["Roge Fastfinger has the Watergate Key. He hides in the northeast corner, behind the cell.",
           "House of Healing and lottery. Nobody saves your game here."],
    0x15: ["The priest in the northwest saves your game. House of Healing and lottery.",
           "Travel door to the cave to Rhone: behind the jail door in the north. The floor there costs 30 HP a step "
           "without Stepguard."],
    0x16: ["USE the Eye of Malroth on the marked tile in the throne room to go up.",
           "Striped floors cost 15 and 30 HP a step: cast Stepguard before each stretch.",
           "The two Gold Batboons come back every time. You can walk around them."],
    0x17: ["Hargon stands at the altar. Heal before you walk down from it: Malroth comes next."],
    0x18: ["The Dragonlord's grandson lives here.",
           "Behind the golden door: gold, a Medical Herb and two Lottery Tickets."],
    0x19: ["The old man tells that the Eye of Malroth is in an island cave, and that only the Moon Fragment lets you "
           "in."],
    0x1A: ["The two guards let you through once the Prince of Cannock is with you.",
           "The travel door behind the golden doors leads to the shrine northwest of Beran."],
    0x1B: ["The travel door behind the golden door leads to the Fire Shrine."],
    0x1C: ["Bring the Token of Erdrick to the keeper: he gives you the Helmet of Erdrick.",
           "The travel door leads to the Fire Shrine."],
    0x1D: ["Travel doors, from the left: shrine southwest of Cannock, Fire Shrine, shrine southwest of Moonbrooke.",
           "The old man warns of the spell over Hargon's Castle."],
    0x1E: ["Sun Crest: SEARCH outside the walls, in the northeast corner.",
           "Travel doors, from the left: shrine northwest of Lianport, northwest of Beran, southeast of Rimuldar."],
    0x1F: ["The priest heals and revives everybody for free and saves your game.",
           "With your game saved here a defeat leaves everybody alive and healed.",
           "The travel door goes back to the shrine at the Cave to Rhone."],
    0x20: ["The guard lets you pass only when all three are together.",
           "The travel door behind the golden door leads to the shrine northwest of Beran."],
    0x21: ["The swamp where the Eye of Malroth opens the cave to Rhone is west of here.",
           "One travel door leads to Beran."],
    0x22: ["The old man tells that the Silver Key is in the Lake Cave west of Cannock.",
           "The travel door behind the golden doors leads to Osterfair."],
    0x29: ["Step into the middle with all five crests to get the Charm of Rubiss."],
    0x2A: ["The travel door leads to Midenhall Castle."],
    0x2B: ["The cave joins Cannock's land with the land of Hamlin and Moonbrooke."],
    0x2C: ["The Silver Key is one floor down."],
    0x2D: ["Silver Key: the marked chest. Big Cobras poison."],
    0x2E: ["The lava costs 1 HP a step. Stepguard does not help against it.",
           "The Eye of Malroth is on the fifth floor down."],
    0x33: ["Two Evil Clowns guard the Eye of Malroth. They are there on every visit, and you cannot run from them."],
    0x34: ["Sword of Erdrick: the chest. The way to it goes down and up again.",
           "The Dragonlord's grandson lives on the lowest floor."],
    0x37: ["Life Crest: the chest."],
    0x38: ["Life Crest: take the stairs down near the entrance.",
           "After a reset the cave is closed again: USE the Eye of Malroth in the swamp outside.",
           "Some pits look like plain floor. The map shows them."],
    0x3B: ["Some pits look like plain floor. The map shows them."],
    0x3C: ["The Thunder Sword lies in a part you reach only by falling from the fourth floor.",
           "Metal Babbles live here."],
    0x3D: ["Some pits look like plain floor. One of them drops you into the part with the Thunder Sword."],
    0x3E: ["Armor of Erdrick: the marked chest. One of the other chests is a trap.",
           "Some pits look like plain floor. The map shows them."],
    0x3F: ["The way out leads to the plateau of Rhone."],
    0x40: ["The old man stands at the spring. Two chests hold Medical Herbs, one a little gold."],
    0x43: ["The cave joins Tantegel's part of Alefgard with the south and Charlock. There is nothing to find."],
    0x46: ["Atlas stands on this floor: 250 HP, attack 195, two blows a turn."],
    0x47: ["Bazuzu stands on this floor: 250 HP, Sleep, Defeat, Explodet and Healall."],
    0x48: ["Zarlox stands on this floor: 250 HP, attack 200, Explodet, flames and Healall."],
    0x49: ["Moon Fragment: the chest in the north. The way goes up to the fifth floor and down again."],
    0x50: ["The chest with the fight for the Stars Crest is on the second floor. The way goes up to the seventh first."],
    0x51: ["Stars Crest: the chest looks empty, then four Gremlins attack."],
    0x58: ["Cloak of Wind: second floor. The way goes up to the fifth floor and down again."],
    0x59: ["Cloak of Wind: the chest."],
    0x60: ["Climb to the sixth floor and step off the north edge while somebody wears the Cloak of Wind."],
    0x65: ["USE the Cloak of Wind, then step off the north edge to glide over the strait."],
    0x68: ["Dew's Yarn: SEARCH any tile here. One try in four finds it."],
}
