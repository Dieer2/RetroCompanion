"""Colour tokens shared by the Python side: the share picture and the colours a plugin's view
names. The windows themselves are HTML (companion/web); their stylesheet, common.css, carries the
same ramps as CSS variables, one block per theme. Change both together.

Direction (2026-12, owner's choice): the look of the website. A violet night: near-black violet
surfaces, one bright violet for Play and what is current, light large headings, the game's own
pictures for the rest of the colour. Roboto for text and Roboto Mono for figures.
"""

# surfaces, darkest first
DEEP = "#08060f"      # sidebar
PAGE = "#0d0918"      # window background
CARD = "#171226"      # cards, overlay modules
RAISED = "#221a38"    # inputs, selected rows, secondary buttons
# text roles
TEXT = "#f3f0fc"
TEXT2 = "#b5adcb"
MUTED = "#8d84a6"
INK = "#0b0e12"       # text on the accent
# meaning
POS = "#4cc38a"
NEG = "#ef5b5b"
ROUTE = "#7fd6e0"     # the route line on maps
# the grade of a trophy, the one place a mark carries its own colour
TROPHY = {"bronze": "#c08a5a", "silver": "#b9bdc4", "gold": "#e3b84b", "platinum": "#9fd6e0"}

LIGHT = False
NAME = "warm"          # the theme in use, for the pages

# Themes bought with trophy points in the profile. The ids stay (they are synced); "warm" is the free one.
THEMES = {
    "warm": dict(DEEP="#08060f", PAGE="#0d0918", CARD="#171226", RAISED="#221a38",
                 TEXT="#f3f0fc", TEXT2="#b5adcb", MUTED="#8d84a6", POS="#4cc38a", NEG="#ef5b5b", LIGHT=False),
    "graphite": dict(DEEP="#0e0e0f", PAGE="#131314", CARD="#1a1a1c", RAISED="#242427",
                     TEXT="#ededed", TEXT2="#a8a8ad", MUTED="#86868c", POS="#4cc38a", NEG="#ef5b5b", LIGHT=False),
    "ink": dict(DEEP="#070912", PAGE="#0a0d1a", CARD="#111528", RAISED="#1a2038",
                TEXT="#eef0f8", TEXT2="#a6adc8", MUTED="#7c84a3", POS="#4cc38a", NEG="#ef5b5b", LIGHT=False),
    "paper": dict(DEEP="#e9e6df", PAGE="#f4f2ed", CARD="#fbfaf7", RAISED="#e2ded5",
                  TEXT="#1c1b19", TEXT2="#56524b", MUTED="#7a756c", POS="#15803d", NEG="#c62828", LIGHT=True),
}


def apply(name):
    """Switch the ramp the Python side draws with (the share picture)."""
    name = name if name in THEMES else "warm"
    globals().update(THEMES[name], NAME=name)


def accent_text(accent):
    """The accent as a text colour: darkened on a light theme so it stays readable."""
    return mix(accent, "#000000", 0.5) if LIGHT else accent


# the share picture is drawn with the Windows font functions, which see installed fonts only
FONT = "Arial"
MONO = "Consolas"

S1, S2, S3, S4, S5, S6 = 4, 8, 12, 16, 20, 24      # spacing steps


def mix(a, b, t):
    """Colour a moved toward colour b by t (0..1)."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(min(255, max(0, int(round(x + (y - x) * t)))) for x, y in zip(ca, cb))


def hair(surface):
    """Hairline on a surface: the primary text colour at 8 %."""
    return mix(surface, TEXT, 0.08)


# -- line icons: one set, one size (16 px box), one stroke. The web side has the same list (icons.js)
ICONS = {
    "left": [(10, 4, 6, 8, 10, 12)],
    "right": [(6, 4, 10, 8, 6, 12)],
    "check": [(3.5, 8.5, 6.5, 11.5, 12.5, 4.5)],
    "up": [(4, 10, 8, 6, 12, 10)],
    "down": [(4, 6, 8, 10, 12, 6)],
    "close": [(4.5, 4.5, 11.5, 11.5), (11.5, 4.5, 4.5, 11.5)],
    "plus": [(8, 3.5, 8, 12.5), (3.5, 8, 12.5, 8)],
    "minus": [(3.5, 8, 12.5, 8)],
    "menu": [(3.5, 5, 12.5, 5), (3.5, 8, 12.5, 8), (3.5, 11, 12.5, 11)],
    "compact": [(5, 3.5, 8, 6.5, 11, 3.5), (5, 12.5, 8, 9.5, 11, 12.5)],
    "expand": [(5, 6.5, 8, 3.5, 11, 6.5), (5, 9.5, 8, 12.5, 11, 9.5)],
    "flag": [(4.5, 3, 4.5, 13), (4.5, 4, 12, 4, 10, 6.5, 12, 9, 4.5, 9)],
    "heart": [(8, 12.5, 3.5, 8, 3.5, 5.5, 5.5, 4, 8, 6.5, 10.5, 4, 12.5, 5.5, 12.5, 8, 8, 12.5)],
    "sword": [(12.5, 3.5, 6.5, 9.5), (4.5, 8, 8, 11.5), (5.5, 10.5, 3.5, 12.5)],
    "pin": [(8, 13, 4.5, 8.5, 4.5, 6, 6, 4, 10, 4, 11.5, 6, 11.5, 8.5, 8, 13), (7.5, 6.8, 8.5, 6.8)],
    "note": [(4, 3, 12, 3, 12, 13, 4, 13, 4, 3), (6, 6.5, 10, 6.5), (6, 9.5, 10, 9.5)],
    "trophy": [(5, 3.5, 11, 3.5, 11, 7, 8, 9.5, 5, 7, 5, 3.5), (8, 9.5, 8, 12), (5.5, 12.5, 10.5, 12.5)],
    "full": [(3.5, 6.5, 3.5, 3.5, 6.5, 3.5), (9.5, 3.5, 12.5, 3.5, 12.5, 6.5),
             (12.5, 9.5, 12.5, 12.5, 9.5, 12.5), (6.5, 12.5, 3.5, 12.5, 3.5, 9.5)],
    "list": [(3.5, 4.5, 4.5, 4.5), (6.5, 4.5, 12.5, 4.5), (3.5, 8, 4.5, 8), (6.5, 8, 12.5, 8),
             (3.5, 11.5, 4.5, 11.5), (6.5, 11.5, 12.5, 11.5)],
}
