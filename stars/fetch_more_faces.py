#!/usr/bin/env python3
"""Pictures for the people GitHub has none for: who has no GitHub account, or only the pattern GitHub makes up.

fetch_more_faces.py [QTPASS_REPO] [REV] [--dry]  ->  faces.json entries {"file", "id", "face", "source"} and
avatars/<id>.jpg

For every address a person committed under, as author or co-author, and that is theirs (the name that used it
most is one of theirs: a patch applied under the maintainer's address does not get his picture), it tries:

- a GitHub no-reply address names its account: that account's picture
- Gravatar, then Libravatar (where many free-software people keep theirs), by the SHA-256 of the address

and keeps only a picture someone put there, never a generated one (Gravatar and Libravatar with d=404; on
GitHub, not the pattern it makes up for an account without one). Gravatar and Libravatar are sent a hash of
an address, GitHub a user name; no address itself is sent anywhere. (Weblate's pictures would help with the
translators, but hosted.weblate.org asks a script for proof of work, so it is not asked.)

Where none is found, a GitHub account's own picture that is not that pattern (a logo, a drawing: what they
chose) counts as a picture too. Every picture found is looked at: one that is of no one (a blank, a site's
logo) gets "face": false in faces.json, and its "source" says it was looked at, so it is not asked for again.

A person with a GitHub account keeps it as their id (it is what makes their names one person); someone without
gets the first ten digits of the hash as id. fetch_faces.py leaves pictures from elsewhere alone.
"""
import collections
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from stars.people import people  # noqa: E402

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
REPO = ARGS[0] if ARGS else os.path.expanduser("~/Projects/QtPass")
REV = ARGS[1] if len(ARGS) > 1 else "e2a9dea8a"
DRY = "--dry" in sys.argv
SIZE = 460
UA = {"User-Agent": "qtpass-film-faces/1.0"}


def get(url):
    """The bytes at url, or None for a 404 (or any other failure)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            return r.read()
    except (urllib.error.URLError, TimeoutError):
        return None


def addresses():
    """{address: Counter(name)}: who committed under each address, as author or co-author."""
    log = subprocess.check_output(["git", "-C", REPO, "log", "--format=%aN%x09%aE%x09%(trailers:key=Co-Authored-By,"
                                   "valueonly,separator=%x2C)", REV], text=True)
    use = collections.defaultdict(collections.Counter)
    for line in log.splitlines():
        name, mail, *rest = line.split("\t")
        use[mail.strip().lower()][name] += 1
        for who, addr in re.findall(r"([^,<]+)<([^>]*)>", rest[0] if rest else ""):
            use[addr.strip().lower()][who.strip()] += 1
    return use


GH_NOREPLY = re.compile(r"^(?:\d+\+)?([a-z0-9-]+)@users\.noreply\.github\.com$")


def generated(img):
    """The pattern GitHub makes up for an account without a picture: one colour on light grey, nearly all of it
    (give or take what JPEG does to it)."""
    import numpy as np
    a = np.asarray(Image.open(io.BytesIO(img)).convert("RGB").resize((64, 64), Image.NEAREST), dtype=float).reshape(-1, 3)
    grey = np.linalg.norm(a - 240, axis=1) < 14
    rest = a[~grey]
    if grey.mean() < .25 or not len(rest):
        return False
    ink = np.linalg.norm(rest - np.median(rest, axis=0), axis=1) < 40
    return grey.mean() + ink.sum() / len(a) >= .95


def github(login):
    """The picture of a GitHub account, unless it is the pattern GitHub makes for one without."""
    try:
        u = json.loads(subprocess.check_output(["gh", "api", f"users/{login}"], stderr=subprocess.DEVNULL))
    except subprocess.CalledProcessError:
        return None
    url = u["avatar_url"] + ("&" if "?" in u["avatar_url"] else "?") + f"s={SIZE}"
    img = get(url)
    return None if img is None or generated(img) else img


def by_hash(mail):
    h = hashlib.sha256(mail.encode()).hexdigest()
    for source, url in (("gravatar", f"https://gravatar.com/avatar/{h}?s={SIZE}&d=404"),
                        ("libravatar", f"https://seccdn.libravatar.org/avatar/{h}?s={SIZE}&d=404")):
        img = get(url)
        if img:
            return source, img
    return None, None


def save(img, path):
    """As a JPEG, any see-through part on white."""
    im = Image.open(io.BytesIO(img))
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(bg, im)
    im.convert("RGB").save(path, quality=92)


def main():
    path = os.path.join(HERE, "faces.json")
    faces = json.load(open(path, encoding="utf-8"))
    use = addresses()
    found, tried = [], 0
    for p in people():
        old = next((faces[n] for n in p["names"] if n in faces), None)
        if p["face"] or (old and "source" in old):   # it has one, or what was found was looked at and is no one
            continue
        tried += 1
        mails = sorted((m for m, c in use.items() if c.most_common(1)[0][0] in p["names"]),
                       key=lambda m: -use[m].total())   # the address they used most, first
        source = img = None
        for m in mails:
            if g := GH_NOREPLY.match(m):
                source, img = "github", github(g.group(1))
            elif "noreply" in m or "@" not in m:
                continue
            else:
                source, img = by_hash(m)
            if img:
                break
        if not img and old and not generated(open(os.path.join(HERE, old["file"]), "rb").read()):
            found.append((p["name"], "github, their own"))   # nothing elsewhere: what they chose on GitHub
            for n in p["names"]:
                faces[n] = dict(faces[n], face=True, source="github")
            continue
        if not img:
            continue
        pid = old["id"] if old else hashlib.sha256(m.encode()).hexdigest()[:10]
        file = os.path.join("avatars", (pid if not old else pid + "-" + source) + ".jpg")
        found.append((p["name"], source))
        if DRY:
            continue
        save(img, os.path.join(HERE, file))
        for n in p["names"]:
            faces[n] = {"file": file, "id": pid, "face": True, "source": source}
    if not DRY:
        json.dump(faces, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for name, source in found:
        print(f"{name}: {source}")
    print(f"{len(found)} of the {tried} people without a picture have one now" + (" (dry run)" if DRY else ""))


if __name__ == "__main__":
    main()
