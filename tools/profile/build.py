"""Draw assets/*.svg and write README.md from content.py, data/profile.json and data/stats.json.

The page is a stack of SVG slices because GitHub only allows links around whole images.
The same input always produces the same files.
"""

import base64
import io
import json
import math
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

import content as c

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
ASSETS = ROOT / "assets"

BACK, LIGHT, MUTED, PAPER, INK, ACCENT, LABEL, HIGHLIGHT = (
    c.PALETTE[role] for role in ("back", "light", "muted", "paper", "ink", "accent", "label", "highlight"))
PAGE, MARGIN, RAIL = 840, 40, 14
FONTS = {"stencil": HERE / "fonts/AllertaStencil-Regular.ttf", "type": HERE / "fonts/SpecialElite-Regular.ttf"}
METRICS = {name: TTFont(path) for name, path in FONTS.items()}


def measure(string, font, size, spacing=0):
    face = METRICS[font]
    cmap, widths = face.getBestCmap(), face["hmtx"]
    missing = {ch for ch in string if ord(ch) not in cmap}
    if missing:
        raise SystemExit(f"The {font} font cannot draw {missing} in {string!r}")
    return sum(widths[cmap[ord(ch)]][0] for ch in string) * size / face["head"].unitsPerEm + spacing * len(string)


def embed(font, chars):
    options = subset.Options()
    options.flavor = "woff2"
    options.drop_tables += ["FFTM"]
    face = TTFont(FONTS[font], recalcTimestamp=False)
    subsetter = subset.Subsetter(options)
    subsetter.populate(text="".join(sorted(chars)))
    subsetter.subset(face)
    face.flavor = "woff2"
    buffer = io.BytesIO()
    face.save(buffer)
    data = base64.b64encode(buffer.getvalue()).decode()
    return f"@font-face{{font-family:{font};src:url(data:font/woff2;base64,{data}) format('woff2')}}"


class Slice:
    """One image of the page. `offset` is its x position, so the grid lines up across a row."""

    def __init__(self, height, width=PAGE, offset=0):
        self.height, self.width, self.offset = height, width, offset
        self.parts, self.css, self.chars = [], "", {}

    def add(self, markup):
        self.parts.append(markup)

    def rect(self, x, y, w, h, fill, extra=""):
        self.add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}" {extra}/>')

    def text(self, x, y, string, font="type", size=14, fill=None, fit=None, spacing=0, anchor="start", extra=""):
        """Draw one line, shrinking it when it is wider than `fit`."""
        width = measure(string, font, size, spacing)
        if fit and width > fit:
            size, spacing = size * fit / width, spacing * fit / width
        self.chars.setdefault(font, set()).update(string)
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size:.2f}" fill="{fill or INK}" '
                 f'letter-spacing="{spacing:.2f}" text-anchor="{anchor}" {extra}>{escape(string)}</text>')

    def paragraph(self, x, y, string, width, size, leading, fill=None):
        """Draw wrapped text and return the baseline after the last line."""
        line = ""
        for word in string.split():
            longer = f"{line} {word}".strip()
            if line and measure(longer, "type", size) > width:
                self.text(x, y, line, size=size, fill=fill)
                y, line = y + leading, word
            else:
                line = longer
        self.text(x, y, line, size=size, fill=fill)
        return y + leading

    def panel(self, x, y, w, h, edge="left"):
        self.rect(x, y, w, h, PAPER)
        self.rect(x + w - 64, y, 64, h, "url(#dots)")
        self.rect(x, y, *((7, h) if edge == "left" else (w, 5)), ACCENT)

    def heading(self, title, subtitle=""):
        width = max(measure(title, "stencil", 22, 2), measure(subtitle, "type", 13)) + 100
        self.panel(MARGIN, 20, width, 58 if subtitle else 40)
        self.text(MARGIN + 22, 49, title, "stencil", 22, spacing=2)
        if subtitle:
            self.text(MARGIN + 22, 68, subtitle, size=13)

    def frame(self, top, bottom):
        out = []
        for inset, weight, opacity in ((RAIL, 3, 1), (RAIL + 7, 1, 0.55)):
            left, right = inset - self.offset, PAGE - inset - self.offset
            y0, y1 = inset if top else -20, self.height - inset if bottom else self.height + 20
            out.append(f'<rect x="{left}" y="{y0}" width="{right - left}" height="{y1 - y0}" '
                       f'rx="{10 if top or bottom else 0}" fill="none" stroke="{ACCENT}" '
                       f'stroke-width="{weight}" opacity="{opacity}"/>')
        return "".join(out)

    def svg(self, top=False, bottom=False):
        fonts = "".join(embed(font, chars) for font, chars in sorted(self.chars.items()))
        size = f'width="{self.width}" height="{self.height}"'
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" {size} viewBox="0 0 {self.width} {self.height}">'
            f"<style>{fonts}{self.css}</style><defs>"
            f'<pattern id="grid" x="{-self.offset}" width="40" height="40" patternUnits="userSpaceOnUse">'
            f'<path d="M0 10.5H40M10.5 0V40" stroke="{LIGHT}" stroke-opacity=".07"/>'
            f'<path d="M0 30.5H40M30.5 0V40" stroke="{LIGHT}" stroke-opacity=".03"/></pattern>'
            '<pattern id="dots" width="6" height="6" patternUnits="userSpaceOnUse">'
            f'<circle cx="3" cy="3" r="1.1" fill="{INK}" opacity=".18"/></pattern></defs>'
            f'<rect {size} fill="{BACK}"/><rect {size} fill="url(#grid)"/>'
            f'{self.frame(top, bottom)}{"".join(self.parts)}</svg>\n'
        )


def paw(x, y, scale, fill):
    toes = "".join(f'<ellipse cx="{cx}" cy="{cy}" rx="5" ry="7" transform="rotate({turn} {cx} {cy})"/>'
                   for cx, cy, turn in ((-16, -4, -25), (-6, -15, -8), (6, -15, 8), (16, -4, 25)))
    return (f'<g transform="translate({x} {y}) scale({scale})" fill="{fill}">{toes}'
            '<path d="M0-3C8-3 15 8 13 14 11 20 5 16 0 16S-11 20-13 14C-15 8-8-3 0-3z"/></g>')


def ecuador_flag(x, y):
    """66x44 flag. The coat of arms is simplified, but it is what sets it apart from Colombia's."""
    return (
        f'<g transform="translate({x} {y})">'
        f'<path d="M0 0H66V22H0z" fill="#FFD100"/><path d="M0 22H66V33H0z" fill="#0072CE"/>'
        f'<path d="M0 33H66V44H0z" fill="#D7263D"/>'
        # laurel-green rim of the shield
        '<ellipse cx="33" cy="26" rx="8.5" ry="11" fill="#2E7D32"/>'
        # shield: sky, sun, Chimborazo, river
        '<clipPath id="shield"><ellipse cx="33" cy="26" rx="6.8" ry="9.3"/></clipPath><g clip-path="url(#shield)">'
        f'<path d="M26 16H40V36H26z" fill="#9BD3F5"/><circle cx="33" cy="20.5" r="2" fill="#FFD100"/>'
        '<path d="M25 31L33 22.5 41 31z" fill="#5E8C4A"/><path d="M30.6 25L33 22.5 35.4 25 33 26z" fill="#FFF"/>'
        '<path d="M25 30.5H41V37H25z" fill="#2F7FC1"/></g>'
        # condor with open wings
        '<path d="M33 16.5C30 16 28 13.5 24 13.5 20 13.5 18 11 16 6.5 21 8.5 26 7 30.5 9.5L32 7.5 33 5.5 34.6 6.5 34 7.5 '
        '35.5 9.5C40 7 45 8.5 50 6.5 48 11 46 13.5 42 13.5 38 13.5 36 16 33 16.5z" fill="#3B2A20"/>'
        '</g>'
    )


def header():
    s = Slice(320)
    size, start, step = 30, 0.5, 0.12
    x = (PAGE - measure(c.TITLE, "type", size)) / 2
    for i, char in enumerate(c.TITLE):
        if char != " ":
            s.text(x, 72, char, size=size, fill=LIGHT,
                   extra=f'class="key" style="animation-delay:{start + i * step:.2f}s"')
        x += measure(char, "type", size)
    s.rect(x + 4, 47, 3, 30, HIGHLIGHT, 'class="cursor"')
    s.css = ("@keyframes show{from{opacity:0}}@keyframes blink{50%{opacity:0}}"
             ".key{animation:show .01s both}.cursor{animation:blink 1s steps(1) infinite}"
             "@media(prefers-reduced-motion:reduce){.key,.cursor{animation:none}}")

    left, top, width, height = 190, 108, 460, 186
    middle = top + height / 2
    s.add(f'<path d="M{left + 34} {middle}C{left - 30} {middle - 60} {left - 50} 50 {left - 96} 0" fill="none" '
          f'stroke="{MUTED}" stroke-width="5" stroke-linecap="round" stroke-dasharray="0 8"/>')
    s.rect(left - 6, top - 6, width + 12, height + 12, LIGHT, 'rx="46" opacity=".12"')
    s.rect(left, top, width, height, PAPER, 'rx="40"')
    s.rect(left + 10, top + 10, width - 20, height - 20, "none", f'rx="31" stroke="{MUTED}" stroke-width="2"')
    s.add(f'<circle cx="{left + 34}" cy="{middle}" r="10" fill="{BACK}" stroke="{MUTED}" stroke-width="2"/>')
    y = top + 56
    for i, line in enumerate(c.TAG):
        for shift, opacity in ((1.2, 0.33), (0, 1)):
            s.text(left + 76 + shift, y + shift, line, "stencil", 34 if i == 0 else 21, fit=300,
                   extra=f'opacity="{opacity}"')
        y += 38 if i == 0 else 32
    s.add(paw(left + width - 62, top + 48, 1, ACCENT))
    s.add(ecuador_flag(left + width - 95, top + 108))
    return s.svg(top=True)


def link(index, label):
    width, gap = PAGE // len(c.LINKS), 40
    s = Slice(80, width, index * width)
    button = (PAGE - 2 * MARGIN - (len(c.LINKS) - 1) * gap) / len(c.LINKS)
    x = MARGIN + index * (button + gap) - s.offset
    s.rect(x, 20, button, 40, PAPER, 'rx="4"')
    s.rect(x, 20, 7, 40, ACCENT, 'rx="2"')
    s.text(x + button / 2 + 4, 46, label, "stencil", 16, spacing=1, anchor="middle")
    return s.svg()


def about():
    s = Slice(160)
    s.heading("SITUATION")
    s.text(MARGIN, 108, c.HEADLINE.upper(), "stencil", 19, LIGHT, fit=760)
    s.text(MARGIN, 137, c.BIO, size=16, fill=MUTED, fit=760)
    return s.svg()


def focus():
    s = Slice(200)
    s.heading("CURRENT FOCUS")
    for i, (title, detail) in enumerate(c.FOCUS):
        x = MARGIN + i * 260
        s.panel(x, 84, 240, 96, "top")
        s.text(x + 18, 116, title, "stencil", 20, fit=204)
        s.paragraph(x + 18, 138, detail, 208, 12.5, 16)
    return s.svg()


def record(stats):
    s = Slice(320)
    s.heading("TRACK RECORD")
    created, today = date.fromisoformat(stats["created"]), date.fromisoformat(stats["as_of"])
    age = today.year - created.year - ((today.month, today.day) < (created.month, created.day))
    s.text(MARGIN, 116, f"{age} YEARS ON GITHUB", "stencil", 24, LIGHT, spacing=1)
    s.text(MARGIN, 142, f"SHIPPING SINCE {created.year}", size=14, fill=MUTED)

    per_year = Counter()
    for day, count in stats["days"].items():
        per_year[int(day[:4])] += count
    years = range(created.year, today.year + 1)
    peak = max(per_year.values(), default=1)
    slot = min(52, 420 / len(years))
    for i, year in enumerate(years):
        x, tall = PAGE - MARGIN - (len(years) - i) * slot, 3 + 78 * per_year[year] / peak
        s.rect(x + 6, 146 - tall, slot - 12, tall, ACCENT if year < today.year else HIGHLIGHT, f'stroke="{LIGHT}"')
        s.text(x + slot / 2, 140 - tall, f"{per_year[year]:,}", "stencil", 11, LIGHT, anchor="middle")
        s.text(x + slot / 2, 163, str(year), size=11, fill=MUTED, anchor="middle")

    tiles = [("FOLLOWERS", stats["followers"]), ("STARS", stats["stars"]), ("PUBLIC REPOS", stats["repos"]),
             ("PUBLIC PRS MERGED", stats["merged"]), (f"CONTRIBUTIONS {today.year}", per_year[today.year]),
             ("ALL TIME", sum(per_year.values()))]
    for i, (label, value) in enumerate(tiles):
        x = MARGIN + i * 128
        s.panel(x, 196, 120, 92, "top")
        s.text(x + 60, 244, f"{value:,}", "stencil", 28, anchor="middle")
        s.text(x + 60, 270, label, size=11, fit=106, anchor="middle")
    return s.svg()


def project_card(index, name, brief, repo):
    left = index % 2 == 0
    s = Slice(160, PAGE // 2, 0 if left else PAGE // 2)
    x, width = (MARGIN if left else 10), 370
    s.panel(x, 12, width, 136, "top")
    s.text(x + 20, 48, name.upper(), "stencil", 19, fit=width - 40)
    s.paragraph(x + 20, 74, brief, width - 50, 13, 18)
    s.add(f'<path d="M{x + 20} 118H{x + width - 20}" stroke="{INK}" stroke-opacity=".25"/>')
    facts = [f"{repo[k]} {k[:-1] if repo[k] == 1 else k}".upper() for k in ("stars", "forks")]
    facts.append(" / ".join(repo["languages"]).upper())
    s.text(x + 20, 137, " · ".join(filter(None, facts)), size=12, fill=LABEL, fit=width - 40)
    return s.svg()


def stack():
    draft, y = Slice(0), 116
    for label, items in c.STACK:
        draft.text(MARGIN + 24, y, label, "stencil", 14, LABEL, spacing=1)
        y = draft.paragraph(MARGIN + 160, y, items, 560, 15, 22) + 6
    panel = y - 88
    s = Slice(math.ceil((80 + panel + 20) / 40) * 40)
    s.heading("TECH STACK")
    s.panel(MARGIN, 80, PAGE - 2 * MARGIN, panel)
    s.parts += draft.parts
    for font, chars in draft.chars.items():
        s.chars.setdefault(font, set()).update(chars)
    return s.svg()


def footer():
    s = Slice(240)
    s.rect(MARGIN + 14, 30, PAGE - 2 * MARGIN - 28, 2, ACCENT)
    s.add(paw(PAGE / 2, 80, 1.5, HIGHLIGHT))
    s.text(PAGE / 2, 144, c.SIGN_OFF, size=18, fill=MUTED, anchor="middle")
    s.text(PAGE / 2, 190, "END OF BRIEF", "stencil", 30, LIGHT, spacing=4, anchor="middle")
    return s.svg(bottom=True)


def title_slice(title):
    s = Slice(80)
    s.heading(title)
    return s.svg()


def image(name, alt, width=100, url=None):
    tag = f'<img src="./assets/{name}.svg" alt="{escape(alt)}" width="{width}%" align="top">'
    return f'<a href="{escape(url)}">{tag}</a>' if url else tag


def plain_text():
    """The key facts as real text: search engines and screeners cannot read the images."""
    projects = "\n".join(
        f'- <a href="{escape(url)}">{escape(name)}</a>: {escape(brief)}'
        for name, brief, url in ((n, b, f"https://github.com/{c.LOGIN}/{n}") for n, b in c.PROJECTS.items()))
    stack = "\n".join(f"- **{escape(label.capitalize() if label != 'AI' else label)}:** {escape(items)}"
                      for label, items in c.STACK)
    return (f"\n### {escape(c.NAME)}\n\n**{escape(c.HEADLINE)}**\n\n{escape(c.BIO)}\n\n"
            f"<details>\n<summary>Text version: projects and tech stack</summary>\n\n"
            f"{projects}\n\n{stack}\n\n</details>\n")


def main():
    stats = json.loads((HERE / "data/stats.json").read_text())
    projects = [(name, brief, stats["projects"][name]) for name, brief in c.PROJECTS.items()]
    cards = [image(f"project-{i + 1}", f"{name}: {brief}", 50, repo["url"])
             for i, (name, brief, repo) in enumerate(projects)]

    files = {
        "header": header(), "about": about(), "focus": focus(), "record": record(stats),
        "projects": title_slice("PROJECTS"), "stack": stack(), "footer": footer(),
    }
    files |= {name: link(i, label) for i, (name, label, _) in enumerate(c.LINKS)}
    files |= {f"project-{i + 1}": project_card(i, *project) for i, project in enumerate(projects)}

    # Images that share a row must touch: whitespace between them would show as a gap.
    rows = [
        image("header", ", ".join(c.TAG)),
        "".join(image(name, label, 100 // len(c.LINKS), url) for name, label, url in c.LINKS),
        image("about", f"{c.HEADLINE}. {c.BIO}"),
        image("focus", "Current focus. " + ". ".join(f"{k}: {v}" for k, v in c.FOCUS)),
        image("record", f"Track record: {stats['followers']:,} followers, {stats['stars']:,} stars, "
                        f"{stats['repos']:,} public repositories, {stats['merged']:,} public pull requests merged, "
                        f"{sum(stats['days'].values()):,} contributions"),
        image("projects", "Projects"),
        *("".join(cards[i:i + 2]) for i in range(0, len(cards), 2)),
        image("stack", "Tech stack. " + ". ".join(f"{k}: {v}" for k, v in c.STACK)),
        image("footer", f"{c.SIGN_OFF} End of brief."),
    ]
    ASSETS.mkdir(exist_ok=True)
    for name, svg in files.items():
        (ASSETS / f"{name}.svg").write_text(svg)
    note = "<!-- Generated by tools/profile/build.py. Facts: portfolio.json in the portfolio. Style: tools/profile/content.py. -->"
    (ROOT / "README.md").write_text("\n".join([note, '<div align="center">', *rows, "</div>"]) + "\n" + plain_text())


if __name__ == "__main__":
    main()
