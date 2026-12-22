"""Builds the Guides section of the website from the articles in docs/guides/*.md.

    python tools/make_guides.py

Writes site/guides.html (the list), site/guides/<name>.html (one per article), site/games/<name>.html
(one per supported game, from docs/games/*.md), site/news.html, site/feed.xml, site/ideas.html and
site/sitemap.xml, and puts the shared header and footer into the hand-written pages (HAND). Standard library only. An article starts with "title:", "description:"
and "date:" lines, then a blank line, then a small subset of Markdown: "## " headings,
"### " questions, paragraphs, "- " and "1. " lists, tables with | and [text](address) links.

A line that starts with "::" places a figure or an interactive tool (see BLOCKS). The
figures are drawn here from the plugin's own numbers; the tools are run by site/guides.js.
Coordinates such as (9, 6) and code addresses such as $EDBB are set in mono: the site's
signature detail (see companion/theme.py).
"""
import datetime
import glob
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import games.dragon_warrior as DW       # noqa: E402  (only constants: no ROM data is read or written)
from companion.profile import grade     # noqa: E402
from games import load_plugins          # noqa: E402

BASE = "https://retro.dieergames.hu"
MONTHS = ("January February March April May June July August September October November December").split()
ORDER = ["dragon-warrior-walkthrough", "dragon-warrior-hidden-items", "dragon-warrior-levels-spells",
         "dragon-warrior-shops-prices", "dragon-warrior-game-code-facts", "dragon-warrior-history"]
GAMES = ["dragon-warrior", "dragon-warrior-2"]      # the order on the site; a game's guides start with its name
# the header and footer every page but the home page shares: (address, name)
LINKS = [("/#plan", "Our plan"), ("/#games", "Games"), ("/guides", "Guides"), ("/news", "What's new"), ("/ideas", "Ideas"),
         ("/#board", "Players"), ("/support", "Support")]
HAND = {"404.html": "", "support.html": "/support", "privacy.html": ""}     # hand-written page -> its link in the header
ART = {"dragon-warrior": "/img/home/w1.png", "dragon-warrior-2": "/img/home/w2.png"}    # the game's world map


def header(on=""):
    return ('<a class="skip" href="#main">Skip to the content</a>\n<header class="top">\n  <div class="wrap">\n'
            '    <a class="logo" href="/"><img src="/img/dieergames.png" width="203" height="22" alt="DieerGames"></a>\n'
            '    <nav aria-label="Main">%s</nav>\n    <a class="btn small" href="/#get">Download</a>\n  </div>\n</header>') % "".join(
        '<a%s href="%s">%s</a>' % (' class="on"' if u == on else "", u, n) for u, n in LINKS)


FOOTER = ('<footer><div class="wrap">\n  <p>Retro Companion has no connection to Square Enix or Nintendo. Game names belong to their owners. '
          'This site does not distribute ROMs.</p>\n  <p><a href="/">Home</a><a href="/news">What\'s new</a><a href="/ideas">Ideas</a>'
          '<a href="/support">Support</a><a href="/privacy">Privacy</a>'
          '<a href="https://github.com/Dieer2/RetroCompanion" rel="noopener">GitHub</a></p>\n</div></footer>')
COST = dict(zip(DW.SPELL_ORDER, [4, 2, 2, 3, 2, 6, 8, 2, 10, 5]))
TOWNS = ["Brecconary", "Garinham", "Kol", "Rimuldar", "Cantlin"]
# places on the 120 x 120 overworld: name, x, y, kind ("town", "cave", "hidden")
PLACES = [("Tantegel Castle", 43, 43, "home"), ("Brecconary", 48, 41, "town"), ("Garinham", 2, 2, "town"),
          ("Kol", 104, 10, "town"), ("Rimuldar", 102, 72, "town"), ("Cantlin", 73, 102, "town"),
          ("Hauksness", 25, 89, "town"), ("Charlock Castle", 48, 48, "cave"), ("Erdrick's Cave", 28, 12, "cave"),
          ("Swamp Cave", 104, 44, "cave"), ("Northern Shrine", 81, 1, "cave"), ("Southern Shrine", 108, 109, "cave"),
          ("Erdrick's Token", 83, 113, "hidden"), ("Rainbow Bridge", 65, 49, "hidden")]

# where a label sits when the default (right of its mark) would run into a neighbour: (left side?, y shift)
LABEL = {"Tantegel Castle": (True, 4), "Brecconary": (False, -3), "Charlock Castle": (True, 14), "Rainbow Bridge": (False, 12),
         "Southern Shrine": (True, -2), "Erdrick's Token": (True, 10)}

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{ogtype}">
<meta property="og:site_name" content="Retro Companion">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{base}/img/share.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" href="/img/favicon.png">
<link rel="alternate" type="application/rss+xml" title="What's new in Retro Companion" href="/feed.xml">
<link rel="stylesheet" href="/style.css">{ld}
</head>
<body>
{top}
<main id="main">
<div class="head{kind}">{art}
  <div class="wrap">
{head}
  </div>
  <div class="horizon"></div>
</div>
{body}
</main>
{footer}{scripts}
<script src="/motion.js" defer></script>
<script src="/hit.js" defer></script>
</body>
</html>
"""


# -- figures, drawn from the numbers ---------------------------------------------
def fig_xp():
    W, H, L, R, T, B = 640, 280, 56, 16, 16, 36
    xs = lambda lv: L + (W - L - R) * (lv - 1) / 29.0
    ys = lambda xp: H - B - (H - T - B) * xp / 65535.0
    grid = "".join('<line class="grid" x1="%d" x2="%d" y1="%.1f" y2="%.1f"/><text class="tick" x="%d" y="%.1f" text-anchor="end">%s</text>'
                   % (L, W - R, ys(v), ys(v), L - 8, ys(v) + 4, "{:,}".format(v)) for v in (0, 20000, 40000, 60000))
    ticks = "".join('<text class="tick" x="%.1f" y="%d" text-anchor="middle">%d</text>' % (xs(lv), H - 12, lv)
                    for lv in (1, 5, 10, 15, 20, 25, 30))
    line = " ".join("%s%.1f %.1f" % ("M" if i == 0 else "L", xs(i + 1), ys(xp)) for i, xp in enumerate(DW.XP_TABLE))
    dots = "".join('<circle class="spell" cx="%.1f" cy="%.1f" r="3"><title>Level %d: %s</title></circle>'
                   % (xs(lv), ys(DW.XP_TABLE[lv - 1]), lv, name) for lv, name in sorted(DW.SPELLS.items()))
    return ('<figure class="fig" data-reveal><svg viewBox="0 0 %d %d" role="img" aria-label="Total experience needed for each level, 1 to 30">'
            '%s%s<path class="curve" pathLength="1" d="%s"/>%s<circle id="xp-you" class="you" r="5" cx="-20" cy="-20"/></svg>'
            '<figcaption>Total experience for each level. The dots are the levels where a spell is learned. '
            'From level 20 on every level costs 4,000 more.</figcaption></figure>') % (W, H, grid, ticks, line, dots)


def fig_world():
    S, K = 480, 4.0
    grid = "".join('<line class="grid" x1="%d" x2="%d" y1="0" y2="%d"/><line class="grid" x1="0" x2="%d" y1="%d" y2="%d"/>'
                   % (v, v, S, S, v, v) for v in range(0, S + 1, 80))
    tx, ty = 43 * K, 43 * K
    axes = '<line class="axis" x1="%d" x2="%d" y1="0" y2="%d"/><line class="axis" x1="0" x2="%d" y1="%d" y2="%d"/>' % (tx, tx, S, S, ty, ty)
    pts = []
    for name, x, y, kind in PLACES:
        cx, cy = x * K + 2, y * K + 2
        left, dy = LABEL.get(name, (x > 84, 4))
        mark = ('<rect x="%.1f" y="%.1f" width="9" height="9"/>' % (cx - 4.5, cy - 4.5) if kind == "hidden"
                else '<circle cx="%.1f" cy="%.1f" r="%s"/>' % (cx, cy, "5" if kind == "home" else "3.5"))
        pts.append('<g class="pt %s" tabindex="0" data-name="%s" data-x="%d" data-y="%d">%s'
                   '<text x="%.1f" y="%.1f" text-anchor="%s">%s</text></g>'
                   % (kind, html.escape(name), x, y, mark, cx + (-9 if left else 9), cy + dy, "end" if left else "start",
                      html.escape(name)))
    return ('<figure class="fig world" data-reveal><svg viewBox="-8 -8 %d %d" role="img" aria-label="Where the places of Alefgard lie, '
            'measured from Tantegel Castle">%s%s%s<g id="love-you" class="you" visibility="hidden"><circle r="6"/></g></svg>'
            '<figcaption id="world-note">Places on the overworld, 120 by 120 tiles. The two lines cross at Tantegel Castle, '
            'where the game counts from. Squares are hidden spots. Pick a place to read its distance.</figcaption></figure>'
            ) % (S + 16, S + 16, grid, axes, "".join(pts))


def fig_timeline():
    rows = [("1986", "Dragon Quest comes out for the Famicom in Japan"), ("1989", "Nintendo publishes it in North America as Dragon Warrior"),
            ("1990", "Nintendo Power sends the game to its subscribers"), ("2000", "The Game Boy Color port reaches North America"),
            ("2014", "A phone version is released worldwide"), ("2019", "The game comes to the Nintendo Switch"),
            ("2025", "The HD-2D remake is released")]
    return '<ol class="timeline" data-reveal>%s</ol>' % "".join(
        '<li><span class="mono">%s</span><span>%s</span></li>' % r for r in rows)


def tool_xp():
    return ('<div class="tool" data-tool="xp"><label for="xp-in">Your experience</label>'
            '<input id="xp-in" type="number" inputmode="numeric" min="0" max="65535" placeholder="1420">'
            '<p class="out" id="xp-out" aria-live="polite">Type the experience from your status screen</p>'
            '<div class="meter"><span id="xp-bar"></span></div></div>')


def tool_damage():
    f = lambda i, label, ph: '<div><label for="%s">%s</label><input id="%s" type="number" inputmode="numeric" min="0" max="255" placeholder="%s"></div>' % (i, label, i, ph)
    return ('<div class="tool" data-tool="damage"><div class="fields">%s%s%s%s</div>'
            '<p class="out" id="dmg-out" aria-live="polite">Fill in the four numbers. The example in the text uses 40 and 22</p></div>'
            ) % (f("d-atk", "Your attack power", "40"), f("d-edef", "Enemy defense", "22"),
                 f("d-eatk", "Enemy attack power", "28"), f("d-def", "Your defense power", "36"))


def tool_gold():
    opts = "".join("<option>%s</option>" % t for t in TOWNS)
    return ('<div class="tool" data-tool="gold"><div class="fields"><div><label for="g-in">Your gold</label>'
            '<input id="g-in" type="number" inputmode="numeric" min="0" max="65535" placeholder="1290"></div>'
            '<div><label for="g-town">Town</label><select id="g-town"><option value="">Every town</option>%s</select></div></div>'
            '<p class="out" id="g-out" aria-live="polite">Type your gold and the tables below dim what you cannot buy yet</p></div>') % opts


def tool_love():
    return ('<div class="tool" data-tool="love"><div class="fields">'
            '<div><label for="l-ns">Gwaelin says</label><input id="l-ns" type="number" inputmode="numeric" min="0" max="119" placeholder="70"></div>'
            '<div><label for="l-nsd">to the</label><select id="l-nsd"><option>south</option><option>north</option></select></div>'
            '<div><label for="l-ew">and</label><input id="l-ew" type="number" inputmode="numeric" min="0" max="119" placeholder="40"></div>'
            '<div><label for="l-ewd">to the</label><select id="l-ewd"><option>east</option><option>west</option></select></div></div>'
            '<p class="out" id="l-out" aria-live="polite">Type what Gwaelin\'s Love tells you and see how far the Token is</p></div>')


def image_overlay():
    return ('<figure class="fig shot tall"><img src="/img/overlay-step.png" width="768" height="1582" loading="lazy" '
            'alt="The Retro Companion overlay at step 9: the guide, the hero\'s numbers and the map with the route to Kol">'
            '<figcaption>The overlay at step 9, with sample numbers. The line on the map is the way to Kol, where the Fairy Flute is.'
            '</figcaption></figure>')


def image_in_game():
    return ('<figure class="fig shot"><img src="/img/in-game.png" width="1919" height="1079" loading="lazy" '
            'alt="Dragon Warrior in RetroArch with the overlay windows around it: the step, the hero, the map with the route and the event log">'
            '<figcaption>A real game on step 5 of 32.</figcaption></figure>')


def achievement_list(plugin):
    """Every achievement of a game, in its groups. A hidden one stays hidden here too."""
    out, last = [], None
    for a in plugin.achievements:
        if a["group"] != last:
            out.append(("  </ul>\n" if last else "") + "  <h3 class=\"cupg\">%s</h3>\n  <ul class=\"cups\">" % html.escape(a["group"]))
            last = a["group"]
        hidden = a.get("secret")
        out.append('    <li><span class="cup %s"></span><strong>%s</strong><em>%s · %d&nbsp;points</em></li>' % (
            grade(a["points"]), "Hidden achievement" if hidden else html.escape(a["title"], quote=False),
            "Keep playing to find it" if hidden else html.escape(a["text"], quote=False), a["points"]))
    total = sum(a["points"] for a in plugin.achievements)
    return "  <p class=\"sub\">%d achievements worth %s points. All of them together earn the platinum trophy.</p>\n%s\n  </ul>" % (
        len(plugin.achievements), "{:,}".format(total), "\n".join(out).lstrip())


def slug_of(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def contents(body):
    """The list at the side of an article: it ticks off what has been read (site/motion.js)."""
    heads = re.findall(r"^## (.+)$", body, flags=re.M)
    return '<nav class="toc" aria-label="In this guide">\n    <p>In this guide</p>\n    <ol>%s</ol>\n  </nav>' % "".join(
        '<li><a href="#%s">%s</a></li>' % (slug_of(h), html.escape(h.strip(), quote=False)) for h in heads)


def cards(rows, lead=False):
    """Links to guides, [(slug, meta)]; with lead the first one is the large card."""
    return '<ul class="gcs">\n%s\n  </ul>' % "\n".join(
        '    <li class="gc%s"><a href="/guides/%s"><strong>%s</strong><em>%s</em></a></li>' % (
            " first" if lead and i == 0 else "", s, html.escape(m["title"], quote=False),
            html.escape(m["description"], quote=False)) for i, (s, m) in enumerate(rows))


def game_page(plugin, body, guides):
    """A game's page from its text: the first paragraph goes into the head, every "## " part becomes a section."""
    parts = re.split(r"^## ", body, flags=re.M)
    lead, _, rest = parts[0].strip().partition("\n\n")
    out = ["<section>\n%s\n</section>" % render(rest)] if rest.strip() else []
    for part in parts[1:]:
        name, _, text = part.partition("\n")
        name = name.strip()
        if name == "Questions":
            inner = '<div class="faq"><h2>Questions</h2>\n  <div>\n%s\n  </div></div>' % "\n".join(
                "    <details%s><summary>%s</summary><p>%s</p></details>" % (" open" if i == 0 else "", inline(q), inline(a))
                for i, (q, a) in enumerate(questions(body)))
        else:
            made = render(text, blocks={"achievements": lambda: achievement_list(plugin), "guides": lambda: cards(guides, True)})
            inner = "<h2>%s</h2>\n%s" % (inline(name), made.replace("<ul>", '<ul class="does">', 1))
        out.append('<section id="%s">\n  %s\n</section>' % (slug_of(name), inner))
    return lead, '<div class="wrap body">\n%s\n</div>' % "\n".join(out)


def game_of(slug):
    """The site's game a guide belongs to: the longest game name its own name starts with."""
    return max((g for g in GAMES if slug.startswith(g + "-")), key=len, default=None)


def ld(data):
    """A block of structured data for search engines."""
    return '\n<script type="application/ld+json">%s</script>' % json.dumps(
        dict({"@context": "https://schema.org"}, **data), ensure_ascii=False).replace("</", "<\\/")


def crumbs(*path):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": name, "item": BASE + url} for i, (name, url) in enumerate(path, 1)]}


def questions(body):
    """[(question, answer)] of the "### " headings of a page."""
    out = []
    for part in re.split(r"^### ", body, flags=re.M)[1:]:
        q, _, a = part.partition("\n")
        a = re.split(r"^#+ ", a, flags=re.M)[0]
        out.append((q.strip(), re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", " ".join(a.split()))))
    return out


BLOCKS = {"image in-game": image_in_game, "figure xp": fig_xp, "figure world": fig_world, "figure timeline": fig_timeline, "tool xp": tool_xp,
          "tool damage": tool_damage, "tool gold": tool_gold, "tool love": tool_love, "image overlay": image_overlay}


# -- markdown ------------------------------------------------------------------
def mono(text):
    """Coordinates and code addresses in the site's mono face (text is already escaped)."""
    text = re.sub(r"\((\d{1,3}), (\d{1,3})\)", r'<span class="mono">(\1, \2)</span>', text)
    return re.sub(r"(\$[0-9A-F]{2,4})\b", r'<span class="mono">\1</span>', text)


def inline(text):
    out, pos = [], 0
    for m in re.finditer(r"\[([^\]]+)\]\(([^)\s]+(?:\([^)]*\))?[^)\s]*)\)", text):
        out.append(mono(html.escape(text[pos:m.start()], quote=False)))
        href = m.group(2)
        rel = ' rel="noopener"' if href.startswith("http") else ""
        out.append('<a href="%s"%s>%s</a>' % (html.escape(href), rel, html.escape(m.group(1), quote=False)))
        pos = m.end()
    out.append(mono(html.escape(text[pos:], quote=False)))
    return "".join(out)


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def render(md, steps=False, blocks=None):
    lines, out, i = md.split("\n"), [], 0
    blocks = dict(BLOCKS, **(blocks or {}))
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
        elif ln.startswith("::"):
            out.append("  " + blocks[ln[2:].strip()]().lstrip())
            i += 1
        elif ln.startswith("## "):
            out.append('  <h2 id="%s">%s</h2>' % (slug_of(ln[3:].strip()), inline(ln[3:].strip())))
            i += 1
        elif ln.startswith("### "):
            out.append("  <h3>%s</h3>" % inline(ln[4:].strip()))
            i += 1
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            head, body = rows[0], [r for r in rows[2:]]
            num = [all(re.match(r"^[\d,. ]*$", r[c]) for r in body if c < len(r)) for c in range(len(head))]
            cls = lambda c: ' class="num"' if num[c] and c else ""
            out.append('  <div class="table"><table>\n    <thead><tr>%s</tr></thead>\n    <tbody>' % "".join(
                "<th%s>%s</th>" % (cls(c), inline(h)) for c, h in enumerate(head)))
            for r in body:
                out.append("      <tr>%s</tr>" % "".join("<td%s>%s</td>" % (cls(c), inline(v)) for c, v in enumerate(r)))
            out.append("    </tbody>\n  </table></div>")
        elif re.match(r"^(- |\d+\. )", ln):
            ordered = not ln.startswith("- ")
            first = int(re.match(r"^(\d+)", ln).group(1)) if ordered else 1
            items = []
            while i < len(lines) and re.match(r"^(- |\d+\. )", lines[i]):
                items.append(re.sub(r"^(- |\d+\. )", "", lines[i]))
                i += 1
            tag = "ol" if ordered else "ul"
            attr = (' start="%d"' % first if ordered and first != 1 else "") + (
                ' class="steps" style="counter-reset:s %d"' % (first - 1) if ordered and steps else "")
            out.append("  <%s%s>\n%s\n  </%s>" % (tag, attr, "\n".join("    <li>%s</li>" % inline(t) for t in items), tag))
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"^(###? |\||- |\d+\. |::)", lines[i]):
                para.append(lines[i].strip())
                i += 1
            out.append("  <p>%s</p>" % inline(" ".join(para)))
    return "\n".join(out)


def rss_date(day):
    y, mo, d = (int(v) for v in day.split("-"))
    return "%s, %02d %s %d 12:00:00 GMT" % (("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[datetime.date(y, mo, d).weekday()],
                                            d, MONTHS[mo - 1][:3], y)


def load(path):
    text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    head, _, body = text.partition("\n\n")
    meta = dict(ln.split(":", 1) for ln in head.split("\n"))
    return {k.strip(): v.strip() for k, v in meta.items()}, body


# the ideas page: the list is filled in by site/ideas.js from /api/ideas
IDEAS_BODY = """<div class="wrap body igrid">
  <div id="ideas" aria-live="polite"><p class="status">Loading the list</p></div>

  <div class="iside">
    <p class="card who status"><span id="who"></span>
      <button type="button" class="linkish" id="sign-in">Sign in</button>
      <button type="button" class="linkish" id="sign-out" hidden>Sign out</button></p>

    <form id="gate" class="card gate" hidden>
      <h2 id="gate-title">Sign in</h2>
      <p class="sub">The same account as in the program. One account has one vote on each idea.</p>
      <div id="name-row" hidden><label for="name">Player name</label><input id="name" type="text" autocomplete="nickname" maxlength="24"></div>
      <label for="email">Email</label>
      <input id="email" type="email" autocomplete="email" required>
      <label for="password">Password</label>
      <input id="password" type="password" autocomplete="current-password" required minlength="8">
      <div class="gate-row"><button class="btn small" type="submit" id="gate-go">Sign in</button>
        <button type="button" class="linkish" id="mode">Create an account</button></div>
      <p class="status" id="gate-note" role="status"></p>
    </form>

    <form id="send" class="card gate">
      <h2>Suggest a feature or a game</h2>
      <p class="sub">One idea at a time. I read each one before it shows up for everyone.</p>
      <label for="title">Title</label>
      <input id="title" type="text" required minlength="6" maxlength="80">
      <label for="text">What should it do, and why would it help?</label>
      <textarea id="text" rows="4" maxlength="600"></textarea>
      <button class="btn small" type="submit">Send the idea</button>
      <p class="status" id="send-note" role="status"></p>
    </form>
  </div>
</div>"""


def write(path, on, head, body, title, desc, url, ogtype="website", ld="", scripts="", kind="", art=""):
    page = PAGE.format(title=title, desc=desc, url=BASE + url, base=BASE, ogtype=ogtype, ld=ld, scripts=scripts, kind=kind, art=art,
                       top=header(on), footer=FOOTER, head=head, body=body)
    with open(os.path.join(ROOT, "site", path), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(page)


def main():
    arts = []
    for path in glob.glob(os.path.join(ROOT, "docs", "guides", "*.md")):
        meta, body = load(path)
        arts.append((os.path.splitext(os.path.basename(path))[0], meta, body))
    arts.sort(key=lambda a: (GAMES.index(game_of(a[0])), ORDER.index(a[0]) if a[0] in ORDER else len(ORDER)))
    games = {}                          # slug -> (meta, body), only for games that have their page written
    for slug in GAMES:
        f = os.path.join(ROOT, "docs", "games", slug + ".md")
        if os.path.isfile(f):
            games[slug] = load(f)
    plugins = {p.id: p for p in load_plugins(user=False)[0]}
    for d in ("guides", "games"):
        os.makedirs(os.path.join(ROOT, "site", d), exist_ok=True)
    esc = lambda s: html.escape(s, quote=True)
    data = {"xp": DW.XP_TABLE, "spells": {str(k): v for k, v in DW.SPELLS.items()}, "cost": COST,
            "token": [83, 113], "home": [43, 43]}
    scripts = ('\n<script type="application/json" id="rc-data">%s</script>\n<script src="/guides.js" defer></script>'
               % json.dumps(data, separators=(",", ":")))
    for slug, meta, body in arts:
        game = game_of(slug)
        gname = games[game][0]["name"]
        others = [(s, m) for s, m, _ in arts if s != slug and game_of(s) == game]
        more = '\n  <h2 id="more">More %s guides</h2>\n  %s' % (gname, cards(others)) if others else ""
        write("guides/%s.html" % slug, "/guides",
              '    <p class="crumb"><a href="/guides">Guides</a><i>/</i><a href="/games/%s">%s</a></p>\n    <h1>%s</h1>\n    <p class="lead">%s</p>'
              % (game, gname, html.escape(meta["title"], quote=False), html.escape(meta["description"], quote=False)),
              '<div class="wrap reading">\n  %s\n  <article class="article">\n%s%s\n  </article>\n</div>'
              % (contents(body), render(body, steps=slug.endswith("walkthrough")), more),
              esc(meta["title"]), esc(meta["description"]), "/guides/" + slug, ogtype="article", scripts=scripts,
              ld=ld({"@graph": [
                  {"@type": "Article", "headline": meta["title"], "description": meta["description"], "datePublished": meta["date"],
                   "image": BASE + "/img/share.png", "mainEntityOfPage": "%s/guides/%s" % (BASE, slug),
                   "author": {"@type": "Person", "name": "Kemény Gergely"}, "about": {"@type": "VideoGame", "name": gname}},
                  crumbs(("Guides", "/guides"), (gname, "/games/" + game), (meta["title"], "/guides/" + slug))]}))
    of = lambda game: [(s, m) for s, m, _ in arts if game_of(s) == game]
    listing = "\n".join(
        '<section class="gsec">\n  <a class="gcard" href="/games/%s" style="--map:url(%s)"><span><strong>%s</strong><small>%s, %s</small></span></a>\n  %s\n</section>'
        % (g, ART[g], html.escape(games[g][0]["name"]), plugins[games[g][0]["game"]].system, plugins[games[g][0]["game"]].year, cards(of(g), True))
        for g in games if of(g))
    names = " and ".join(games[g][0]["name"] for g in games)
    desc = "Guides for %s on the NES: walkthroughs, hidden items, level charts, shop prices and the rules read from the games' code." % names
    write("guides.html", "/guides", '    <h1>Guides</h1>\n    <p class="lead">Walkthroughs, hidden items, prices and the rules under the hood. '
          'The facts come from the games themselves.</p>', '<div class="wrap body">\n%s\n</div>' % listing,
          esc(names) + " guides · Retro Companion", esc(desc), "/guides")
    # one page for each game: what the overlay does in it, its achievements and the usual questions
    for slug, (meta, body) in games.items():
        plugin = plugins[meta["game"]]
        lead, made = game_page(plugin, body, of(slug))
        figs = [(len(plugin.steps), "walkthrough steps"), (len(plugin.achievements), "achievements"), (len(of(slug)), "guides" if len(of(slug)) > 1 else "guide")]
        write("games/%s.html" % slug, "/#games",
              '    <p class="crumb"><a href="/#games">Games</a><i>/</i>%s, %s</p>\n    <h1>%s</h1>\n    <p class="lead">%s</p>\n    <dl class="figs">%s</dl>\n'
              '    <p class="get"><a class="btn" href="/api/download" rel="noopener">Download on GitHub</a> <span class="meta">Free, for Windows</span></p>'
              % (plugin.system, plugin.year, html.escape(meta["name"]), inline(" ".join(lead.split())),
                 "".join("<div><dt>%s</dt><dd>%d</dd></div>" % (name, n) for n, name in figs)),
              made, esc(meta["title"]), esc(meta["description"]), "/games/" + slug, kind=" game",
              art='\n  <div class="gmap" style="--map:url(%s)"></div>' % ART[slug],
              ld=ld({"@graph": [
                  {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                                                      for q, a in questions(body)]},
                  crumbs(("Games", "/#games"), (meta["name"], "/games/" + slug))]}))
    # what is new: the same list the program shows (companion/news.py)
    from companion.news import NEWS
    parts = []
    for n in NEWS:
        y, mo, d = n["date"].split("-")
        parts.append('  <section class="news%s">\n    <p><time datetime="%s">%d %s %s</time></p>\n    <div>\n    <h2>%s</h2>\n    <ul>\n%s    </ul>\n    </div>\n  </section>'
                     % (" up" if parts else " new", n["date"], int(d), MONTHS[int(mo) - 1], y, html.escape(n["title"], quote=False),
                        "".join("      <li>%s</li>\n" % html.escape(it, quote=False) for it in n["items"])))
    desc = "What is new in Retro Companion and on its website, with dates: new versions of the program, guides and features."
    write("news.html", "/news", '    <h1>What\'s new</h1>\n    <p class="lead">New things in the program and on this site. '
          'The program shows the same list in its library window, and there is an <a class="ext" href="/feed.xml">RSS feed</a>.</p>',
          '<div class="wrap body"><div class="log">\n%s\n</div></div>' % "\n".join(parts), "What's new · Retro Companion", esc(desc), "/news")
    entry = lambda n: ("  <item>\n    <title>%s</title>\n    <link>%s/news</link>\n    <guid isPermaLink=\"false\">%s %s</guid>\n"
                       "    <pubDate>%s</pubDate>\n    <description>%s</description>\n  </item>\n") % (
        html.escape(n["title"]), BASE, n["date"], html.escape(n["title"]), rss_date(n["date"]),
        html.escape("<ul>%s</ul>" % "".join("<li>%s</li>" % html.escape(it, quote=False) for it in n["items"])))
    with open(os.path.join(ROOT, "site", "feed.xml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n<channel>\n'
                 '  <title>What\'s new in Retro Companion</title>\n  <link>%s/news</link>\n'
                 '  <atom:link href="%s/feed.xml" rel="self" type="application/rss+xml"/>\n'
                 '  <description>New versions of Retro Companion, the free library for old games, with new games and new guides</description>\n'
                 '  <language>en</language>\n%s</channel>\n</rss>\n' % (BASE, BASE, "".join(entry(n) for n in NEWS)))
    desc = "Suggest a feature for Retro Companion and vote on the ideas of other players. The most wanted ones are built first."
    write("ideas.html", "/ideas", '    <h1>Ideas</h1>\n    <p class="lead">Tell me what Retro Companion should do next, or which game it should learn, '
          'and vote for the ideas of others. The most wanted ones are built first.</p>', IDEAS_BODY,
          "Ideas · Retro Companion", esc(desc), "/ideas", scripts='\n<script src="/ideas.js" defer></script>')
    for name, on in HAND.items():           # one header and one footer for the hand-written pages too
        path = os.path.join(ROOT, "site", name)
        text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
        text = re.sub(r'<a class="skip".*?</header>', lambda m: header(on), text, count=1, flags=re.S)
        text = re.sub(r'(?<=<!-- footer -->\n).*?(?=\n<!-- /footer -->)', lambda m: FOOTER, text, count=1, flags=re.S)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    urls = ["/"] + ["/games/" + g for g in games] + ["/guides"] + ["/guides/" + s for s, _, _ in arts] + ["/news", "/ideas", "/support", "/privacy"]
    with open(os.path.join(ROOT, "site", "sitemap.xml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                 + "".join("  <url><loc>%s%s</loc></url>\n" % (BASE, u) for u in urls) + "</urlset>\n")
    print("%d guides and %d game pages written" % (len(arts), len(games)))


if __name__ == "__main__":
    main()
