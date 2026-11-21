#!/usr/bin/env python3
"""Who opened an issue on QtPass (or a pull request that was never merged) and has no commit of their own on main:
they contributed too, by asking, reporting and trying.

count_reporters.py [QTPASS_REPO] [REV]  ->  reporters.json [{"login", "name", "first", "issues", "prs", "face"}] and
avatars-reporters/<login>.jpg, oldest first

Counted up to the time of REV, the commit the rest of the film is counted at. Left out: bots, and whoever already
has a star, by their GitHub account (faces.json) or by their name on GitHub matching a name on a commit. A
picture is kept only if it is not the pattern GitHub makes up for an account without one. Uses `gh api graphql`.
"""
import io
import json
import os
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from stars.fetch_more_faces import generated  # noqa: E402
from stars.people import people, BOTS  # noqa: E402

REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Projects/QtPass")
REV = sys.argv[2] if len(sys.argv) > 2 else "e2a9dea8a"
UNTIL = int(subprocess.check_output(["git", "-C", REPO, "log", "-1", "--format=%ct", REV], text=True))
Q = '''query($cursor: String) { repository(owner: "IJHack", name: "QtPass") { %s(first: 100, after: $cursor) {
  pageInfo { hasNextPage endCursor } nodes { createdAt %s author { __typename login avatarUrl(size: 160)
  ... on User { name } } } } } }'''


def nodes(kind, extra=""):
    cursor, out = None, []
    while True:
        cmd = ["gh", "api", "graphql", "-f", "query=" + Q % (kind, extra)] + (["-f", "cursor=" + cursor] if cursor else [])
        page = json.loads(subprocess.check_output(cmd))["data"]["repository"][kind]
        out += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return out
        cursor = page["pageInfo"]["endCursor"]


def when(iso):
    from datetime import datetime
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


def main():
    faces = json.load(open(os.path.join(HERE, "faces.json"), encoding="utf-8"))
    logins = {v["id"].lower() for v in faces.values()}
    names = {n.lower() for p in people() for n in p["names"]}
    who = {}
    for kind, node in [("issues", n) for n in nodes("issues")] + [("prs", n) for n in nodes("pullRequests", "merged")]:
        a = node["author"]
        if (not a or a["__typename"] != "User" or when(node["createdAt"]) > UNTIL or (kind == "prs" and node["merged"])
                or any(b in a["login"].lower() for b in BOTS)):
            continue
        r = who.setdefault(a["login"], {"login": a["login"], "name": a.get("name") or a["login"], "first": None,
                                        "issues": 0, "prs": 0, "avatar": a["avatarUrl"]})
        r[kind] += 1
        t = when(node["createdAt"])
        r["first"] = t if r["first"] is None else min(r["first"], t)
    keep = [r for r in who.values() if r["login"].lower() not in logins
            and r["login"].lower() not in names and r["name"].lower() not in names]
    os.makedirs(os.path.join(HERE, "avatars-reporters"), exist_ok=True)
    for r in keep:
        path = os.path.join(HERE, "avatars-reporters", r["login"] + ".jpg")
        if not os.path.exists(path):
            img = urllib.request.urlopen(urllib.request.Request(r.pop("avatar"), headers={"User-Agent": "qtpass-film"}),
                                         timeout=30).read()
            from PIL import Image
            Image.open(io.BytesIO(img)).convert("RGB").save(path, quality=90)
        else:
            r.pop("avatar")
        r["face"] = None if generated(open(path, "rb").read()) else os.path.join("avatars-reporters", r["login"] + ".jpg")
    keep.sort(key=lambda r: r["first"])
    json.dump(keep, open(os.path.join(HERE, "reporters.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(len(keep), "who opened an issue or a pull request and have no commit of their own;",
          sum(1 for r in keep if r["face"]), "with a picture;", len(who) - len(keep), "already a star")


if __name__ == "__main__":
    main()
