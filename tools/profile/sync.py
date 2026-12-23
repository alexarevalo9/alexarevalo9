"""Copy the public facts from the portfolio to data/profile.json.

The portfolio is the source of truth. If it is down or sends something unexpected,
the last good copy stays in place and the build carries on with it.
Set PROFILE_URL to read from another address, such as a local server.
"""

import json
import os
import urllib.request
from pathlib import Path

URL = os.environ.get("PROFILE_URL", "https://alexarevalo.dev/profile.json")
OUT = Path(__file__).parent / "data" / "profile.json"


def check(data):
    """Fail on anything content.py could not use."""
    for section, keys in {"profile": ("name", "headline", "summary", "location"),
                          "links": ("site", "github", "linkedin", "x")}.items():
        for key in keys:
            if not (isinstance(data[section][key], str) and data[section][key].strip()):
                raise ValueError(f"{section}.{key} is empty")
    for key in ("site", "github", "linkedin", "x"):
        if not data["links"][key].startswith("https://"):
            raise ValueError(f"links.{key} is not an https link")
    if not data["stack"] or not all(g["label"] and g["items"] for g in data["stack"]):
        raise ValueError("stack is empty")
    if not data["artifacts"] or len(data["artifacts"]) % 2:
        raise ValueError("artifacts must be an even number, cards sit two per row")
    for a in data["artifacts"]:
        if not (a["name"] and a["one_liner"] and a["repo"].startswith(data["links"]["github"] + "/")):
            raise ValueError(f"artifact {a['name']!r} is incomplete")


def main():
    try:
        request = urllib.request.Request(URL, headers={"User-Agent": "profile-builder"})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        check(data)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"::warning::Kept the last copy of the profile. {URL}: {error!r}")
        return
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
