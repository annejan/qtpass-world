"""Who the people are: one entry per person, from the canyon's commit log, with the language a translator
brought. Plain Python, no bpy.

A machine is not a person: the bots (Henk de Bot and Harrie de Bot among them) are counted by
count_machines.py and cross the sky as satellites.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
# GitHub accounts that are one person: a name and a nickname, each with an account of its own. Each still has
# its own star (both are how they came); the titles count them once ("person")
SAME = {"mblumenfrucht": "realitygaps"}
# the name a star shows, where it is not the one its person committed under most (by account): zx2c4 committed
# as "jason", and is known as zx2c4
SHOWN = {"zx2c4": "zx2c4"}
# and a word under the name as they arrive, where a translator's language goes, for whom it says the most
NOTES = {"zx2c4": "made pass"}
# names without a GitHub account that one address (one Weblate account) used: one account, so one star
ALIAS = {"Eric": "大王叫我来巡山", "Xose M": "Xose M."}
BOTS = ("weblate", "dependabot", "libretranslate", "coderabbit", "transifex", "fossabot", "bot]", "john doe",
        "your name", "anonymous", "publiccode", "translation memory", "de bot", "codefactor")


def people():
    """One entry per account (or name, without one): names merged by account, commits and first commit from
    the canyon's log; "person" is the same for accounts that are one person (SAME)."""
    faces = json.load(open(os.path.join(HERE, "faces.json")))
    who = {}
    root = os.path.dirname(HERE)
    logs = [os.path.join(root, "canyon", "data", "commits.tsv"),   # the authors
            os.path.join(HERE, "coauthors.tsv")]                   # and who is named beside them
    for path in logs:
        for line in open(path, encoding="utf-8"):
            t, name = line.rstrip("\n").split("\t")
            key = faces.get(name, {}).get("id") or "name:" + ALIAS.get(name, name)
            p = who.setdefault(key, {"name": name, "names": {}, "commits": 0, "first": float(t), "face": None, "times": [],
                                     "person": SAME.get(key, key), "key": key})
            p["names"][name] = p["names"].get(name, 0) + 1
            p["commits"] += 1
            p["first"] = min(p["first"], float(t))
            p["times"].append(float(t))
    # a machine is one under every name its account used ("Henk" is Henk de Bot)
    who = {k: p for k, p in who.items() if not any(b in n.lower() for n in p["names"] for b in BOTS)}
    langs = json.load(open(os.path.join(HERE, "languages.json"), encoding="utf-8"))
    for p in who.values():
        p["name"] = max(p["names"], key=p["names"].get)  # the name they used most
        account = next((faces[n]["id"] for n in p["names"] if n in faces), None)
        p["name"] = SHOWN.get(account, p["name"])
        # and the picture of the name they used most that has one
        p["face"] = next((faces[n]["file"] for n in sorted(p["names"], key=lambda n: -p["names"][n])
                          if n in faces and faces[n]["face"]), None)
        p["name"] = re.sub(r"(?<=[a-z])(?=[0-9a-f]{12,}$)(?=.*[0-9])[0-9a-f]+$", "", p["name"])  # Weblate's tail on a user name
        p["times"].sort()
        account = next((faces[n]["id"] for n in p["names"] if n in faces), None)
        p["account"] = account
        p["language"] = NOTES.get(account) or language(p, langs)
    return sorted(who.values(), key=lambda p: p["first"])


def first_contacts(folk):
    """{key: unix time} of each person's first contact with QtPass on GitHub before their first commit
    (first_contact.json, count_first_contact.py): an issue, a pull request, a comment or a review. Nothing else
    counts, and nothing at or after the first commit (or within the hour before it: the push that landed it)."""
    from datetime import datetime
    path = os.path.join(HERE, "first_contact.json")
    if not os.path.exists(path):
        return {}
    data = json.load(open(path, encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("contacts", data)
        data = [dict(v, key=k) if isinstance(v, dict) else {"key": k, "first_contact": v} for k, v in data.items()]
    by_key, by_login = {}, {}
    for r in data:
        at = r.get("first_contact") or r.get("at")
        if not at:
            continue
        t = datetime.fromisoformat(at.replace("Z", "+00:00")).timestamp()
        by_key[r["key"].lower()] = t
        if r.get("login"):
            by_login[r["login"].lower()] = t
    out, late, joined = {}, 0, 0
    for p in folk:
        t = by_key.get(p["key"].lower(), by_key.get(p["name"].lower()))
        if t is None and p["key"].startswith("name:"):
            t = next((by_key[k] for n in p["names"] for k in ("name:" + n.lower(), n.lower()) if k in by_key), None)
        if t is None and p.get("account"):
            t = by_login.get(p["account"].lower())
        if t is None:
            continue
        joined += 1
        if 1406678400 <= t < p["first"] - 3600:   # (from QtPass's first day, 30 July 2014)
            out[p["key"]] = t
        else:
            late += 1
    print("%d first contacts joined, %d not an hour before a first commit, %d with a contact unmatched"
          % (joined, late, len(by_key) - joined))
    return out


def language(p, langs):
    """What a translator brought: the language they translated most, and a second one if it comes close.
    None for whoever mostly wrote code: a translator is someone at least half of whose commits are
    translations (count_languages.py)."""
    done, by = 0, {}
    for n in p["names"]:
        entry = langs.get(n, {})
        done += entry.get("translations", 0)
        for k, v in entry.get("languages", {}).items():
            by[k] = by.get(k, 0) + v
    if not by or 2 * done < p["commits"]:   # (the _added entry is no one's name)
        return None
    top = sorted(by, key=lambda k: -by[k])
    return " · ".join(top[:2] if len(top) > 1 and 2 * by[top[1]] >= by[top[0]] else top[:1])
