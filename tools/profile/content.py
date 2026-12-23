"""What the profile says. Facts come from the portfolio through data/profile.json (see sync.py).

Only what is specific to GitHub is written here: colours, labels, focus and sign-off.
"""

import json
from pathlib import Path

_data = json.loads((Path(__file__).parent / "data" / "profile.json").read_text())
_profile, _links = _data["profile"], _data["links"]

LOGIN = _links["github"].rstrip("/").split("/")[-1]
NAME = _profile["name"]
HEADLINE = _profile["headline"]
BIO = _profile["summary"]

PALETTE = {
    "back": "#0D1B33",  # page
    "light": "#FFF9EA",  # text and grid on the page
    "muted": "#D5D9E2",  # secondary text on the page
    "paper": "#FFF9EA",  # cards
    "ink": "#0D1B33",  # text on cards
    "accent": "#E5AE32",  # frame, card edges, bars
    "label": "#8A5A00",  # small coloured text on cards
    "highlight": "#7FB5FF",  # current year, cursor, footer paw
}

TITLE = "DEVELOPER BRIEF"
TAG = [NAME.upper(), f"@{LOGIN.upper()}", HEADLINE.split(" (")[0].upper(), _profile["location"].upper()]

LINKS = [  # (file, label, url)
    ("link-portfolio", "PORTFOLIO", _links["site"]),
    ("link-linkedin", "LINKEDIN", _links["linkedin"]),
    ("link-twitter", "X / TWITTER", _links["x"]),
    ("link-repos", "ALL REPOS", f"{_links['github']}?tab=repositories"),
]

FOCUS = [  # (heading, detail)
    ("BUILDING", "AI agents, LLM-powered apps and automation tools"),
    ("LEARNING", "Advanced TypeScript, best practices and domain-driven design"),
    ("ASK ME ABOUT", "TypeScript, Dart, React, Next.js, NestJS and Flutter"),
]

PROJECTS = {a["repo"].rstrip("/").split("/")[-1]: a["one_liner"] for a in _data["artifacts"]}  # repository -> brief
STACK = [(group["label"].upper(), ", ".join(group["items"])) for group in _data["stack"]]

SIGN_OFF = "Fun fact: I love cats."
