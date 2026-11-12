#!/usr/bin/env python3
"""Which commits on QtPass main were made by or with a machine.

count_machines.py [QTPASS_REPO] [REV]  -> machines.json: {name: {"kind": "bot" | "ai", "times": [unix, ...]}}
A bot is an author that is one (its name says so); an AI is named in a Co-Authored-By trailer. A commit can
count for both a bot and an AI, and for several AIs.
"""
import json
import os
import re
import subprocess
import sys

REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Projects/QtPass")
REV = sys.argv[2] if len(sys.argv) > 2 else "acce8abde"
BOT = re.compile(r"bot\b|^henk$|^nogeenhenk$|weblate|libretranslate|coderabbit|transifex|dependabot|fossa|publiccode|translation memory", re.I)
AI = re.compile(r"claude|copilot|opencode|codex|gpt|gemini|cursor|aider", re.I)
NAMES = [(r"^henk$|^nogeenhenk$", "Henk de Bot"), (r"weblate|translation memory", "Weblate"), (r"dependabot", "dependabot"), (r"coderabbit", "CodeRabbit"),
         (r"transifex", "Transifex"), (r"copilot", "Copilot Autofix")]


def tidy(name):
    for pat, nice in NAMES:
        if re.search(pat, name, re.I):
            return nice
    return re.sub(r"\s*\(1M context\)|\[bot\]", "", name).strip()


out = {}
log = subprocess.check_output(["git", "-C", REPO, "log", "--format=%ct%x09%aN%x09%(trailers:key=Co-Authored-By,valueonly,separator=%x2C)", REV], text=True)
for line in log.splitlines():
    t, name, *rest = line.split("\t")
    if BOT.search(name):
        out.setdefault(tidy(name), {"kind": "bot", "times": []})["times"].append(int(t))
    for who in re.findall(r"([^,<]+)<", rest[0] if rest else ""):
        if AI.search(who):
            out.setdefault(tidy(who), {"kind": "ai", "times": []})["times"].append(int(t))
for v in out.values():
    v["times"].sort()
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "machines.json"), "w"), indent=1)
for k, v in sorted(out.items(), key=lambda kv: kv[1]["times"][0]):
    print(f"{k:28s} {v['kind']:3s} {len(v['times']):4d}")
