"""Who the people are: one entry per person, from the canyon's commit log. Plain Python, no bpy.

A machine is not a person: the bots (Henk de Bot and Harrie de Bot among them) are counted by
count_machines.py and cross the sky as satellites.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
BOTS = ("weblate", "dependabot", "libretranslate", "coderabbit", "transifex", "fossabot", "bot]", "john doe",
        "your name", "anonymous", "publiccode", "translation memory", "de bot")


def people():
    """One entry per person: names merged by account, commits and first commit from the canyon's log."""
    faces = json.load(open(os.path.join(HERE, "faces.json")))
    who = {}
    root = os.path.dirname(HERE)
    logs = [os.path.join(root, "canyon", "data", "commits.tsv"),   # the authors
            os.path.join(HERE, "coauthors.tsv")]                   # and who is named beside them
    for path in logs:
        for line in open(path, encoding="utf-8"):
            t, name = line.rstrip("\n").split("\t")
            key = faces.get(name, {}).get("id") or "name:" + name
            p = who.setdefault(key, {"name": name, "names": {}, "commits": 0, "first": float(t), "face": None, "times": []})
            p["names"][name] = p["names"].get(name, 0) + 1
            p["commits"] += 1
            p["first"] = min(p["first"], float(t))
            p["times"].append(float(t))
            if name in faces and faces[name]["face"]:
                p["face"] = faces[name]["file"]
    # a machine is one under every name its account used ("Henk" is Henk de Bot)
    who = {k: p for k, p in who.items() if not any(b in n.lower() for n in p["names"] for b in BOTS)}
    for p in who.values():
        p["name"] = max(p["names"], key=p["names"].get)  # the name they used most
        p["name"] = re.sub(r"(?<=[a-z])(?=[0-9a-f]{12,}$)(?=.*[0-9])[0-9a-f]+$", "", p["name"])  # Weblate's tail on a user name
        p["times"].sort()
    return sorted(who.values(), key=lambda p: p["first"])
