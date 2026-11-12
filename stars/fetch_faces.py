#!/usr/bin/env python3
"""Which GitHub account each author name on QtPass main belongs to, and its picture.

fetch_faces.py  ->  updates faces.json ({name: {"file", "id", "face"}}) and avatars/<login>.jpg

GitHub links a commit to an account by its e-mail address, not by its name. A patch someone else wrote,
applied by the maintainer under their name but his address, is linked to the maintainer. So on an account
with more than three names, a name is kept only if it is the main one (most commits) or shares a word with
that name or with the login; otherwise its next most frequent account is tried, and else it has none. Uses
`gh api graphql`; no e-mail address is sent anywhere.
"""
import collections
import json
import os
import re
import subprocess
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
Q = '''query($cursor: String) { repository(owner: "IJHack", name: "QtPass") { ref(qualifiedName: "refs/heads/main") {
  target { ... on Commit { history(first: 100, after: $cursor) { pageInfo { hasNextPage endCursor }
    nodes { author { name user { login avatarUrl(size: 460) } } } } } } } } }'''


def words(s):
    return {w for w in re.split(r"[^a-z0-9]+", s.lower()) if len(w) >= 3}


def main():
    logins, avatar, total, cursor = collections.defaultdict(collections.Counter), {}, collections.Counter(), None
    while True:
        cmd = ["gh", "api", "graphql", "-f", "query=" + Q] + (["-f", "cursor=" + cursor] if cursor else [])
        h = json.loads(subprocess.check_output(cmd))["data"]["repository"]["ref"]["target"]["history"]
        for c in h["nodes"]:
            a = c["author"]
            total[a["name"]] += 1
            if a["user"]:
                logins[a["name"]][a["user"]["login"]] += 1
                avatar[a["user"]["login"]] = a["user"]["avatarUrl"]
        if not h["pageInfo"]["hasNextPage"]:
            break
        cursor = h["pageInfo"]["endCursor"]
    owner = {}
    for name, c in logins.items():
        for login, n in c.items():
            if n > owner.get(login, ("", 0))[1]:
                owner[login] = (name, n)
    shared = collections.Counter(login for c in logins.values() for login in c)   # names per account
    path = os.path.join(HERE, "faces.json")
    faces = json.load(open(path, encoding="utf-8"))
    changed = []
    for name in total:
        pick = None
        for login, _ in logins[name].most_common():
            # two or three names on one account are one person's; many are other people's patches
            if shared[login] <= 3 or owner[login][0] == name or words(name) & (words(owner[login][0]) | words(login)):
                pick = login
                break
        old = faces.get(name, {})
        if old.get("id") == pick or (pick is None and old.get("id") not in owner):
            continue   # unchanged, or a picture from elsewhere (Gravatar)
        if pick is None:
            faces.pop(name, None)
            changed.append((name, old.get("id"), None))
            continue
        file = os.path.join("avatars", pick + ".jpg")
        if not os.path.exists(os.path.join(HERE, file)):
            urllib.request.urlretrieve(avatar[pick], os.path.join(HERE, file))
        known = next((v for v in faces.values() if v.get("id") == pick), None)
        faces[name] = {"file": file, "id": pick, "face": known["face"] if known else True}
        changed.append((name, old.get("id"), pick))
    json.dump(faces, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for name, was, now in changed:
        print(f"{name!r}: {was} -> {now}")
    print(len(total), "names,", len({v['id'] for v in faces.values()}), "accounts or pictures")


if __name__ == "__main__":
    main()
