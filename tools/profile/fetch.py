"""Save public GitHub numbers to data/stats.json. Any failure leaves the old file in place."""

import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from content import LOGIN, PROJECTS

MISDETECTED = {"AGS Script"}  # what GitHub calls the Ansible files
OUT = Path(__file__).parent / "data" / "stats.json"


def query(q):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": q}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "profile-builder"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    return body["data"]


def main():
    today = datetime.now(timezone.utc).date().isoformat()
    # is:public keeps the total the same whichever token runs this.
    data = query(f"""{{
      merged: search(query: "author:{LOGIN} type:pr is:merged is:public", type: ISSUE) {{ issueCount }}
      user(login: "{LOGIN}") {{
        createdAt
        followers {{ totalCount }}
        contributionsCollection {{ contributionYears }}
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {{
          totalCount
          nodes {{
            name url stargazerCount forkCount
            languages(first: 2, orderBy: {{field: SIZE, direction: DESC}}) {{ nodes {{ name }} }}
          }}
        }}
      }}
    }}""")
    user = data["user"]
    repos = {r["name"]: r for r in user["repositories"]["nodes"]}

    years = " ".join(
        f'y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z")'
        " { contributionCalendar { weeks { contributionDays { date contributionCount } } } }"
        for y in user["contributionsCollection"]["contributionYears"]
    )
    calendars = query(f'{{ user(login: "{LOGIN}") {{ {years} }} }}')["user"]
    days = {
        day["date"]: day["contributionCount"]
        for calendar in calendars.values()
        for week in calendar["contributionCalendar"]["weeks"]
        for day in week["contributionDays"]
        if day["contributionCount"] and day["date"] <= today
    }

    stats = {
        "as_of": today,
        "created": user["createdAt"][:10],
        "followers": user["followers"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos.values()),
        "merged": data["merged"]["issueCount"],
        "projects": {
            name: {
                "url": repos[name]["url"],
                "stars": repos[name]["stargazerCount"],
                "forks": repos[name]["forkCount"],
                "languages": [n["name"] for n in repos[name]["languages"]["nodes"]
                              if n["name"] not in MISDETECTED],
            }
            for name in PROJECTS
        },
        "days": dict(sorted(days.items())),
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(stats, indent=1) + "\n")


if __name__ == "__main__":
    main()
