#!/usr/bin/env python3
"""Which machines worked on QtPass, and when.

count_machines.py [QTPASS_REPO] [REV]  ->  machines.json:
    {name: {"kind": "bot" | "ai", "times": [unix, ...], "commits": [unix, ...]}}

"commits" are the commits on main made by or with the machine: a bot is an author that is one (its
name says so, under every name its account used), and a bot or an AI can be named in a Co-Authored-By
trailer. A commit can count for several machines. "times" is everything it did: its commits, and its
comments and reviews on issues and pull requests (bot_comments.tsv, from fetch_bot_comments.sh), which
is where the machines of the early years are: they tested and measured, they did not commit. The
services that built every commit (Travis CI, AppVeyor, GitHub Actions) left only their configuration in
the tree: they count as at work on every commit made while it was there.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Projects/QtPass")
REV = sys.argv[2] if len(sys.argv) > 2 else "42e8db8b3"
BOT = re.compile(r"bot\b|\[bot\]|^henk$|^nogeenhenk$|weblate|libretranslate|coderabbit|transifex|dependabot|fossa|"
                 r"publiccode|translation memory|codeant|greptile|kody|coveralls|codecov|hound|mergestorm|"
                 r"github-advanced-security|github-code-quality|codefactor", re.I)
AI = re.compile(r"claude|copilot|opencode|codex|gpt|gemini|cursor|aider|qwen|codeant|greptile|kody|coderabbit", re.I)
NAMES = [(r"^henk$|^nogeenhenk$", "Henk de Bot"), (r"weblate|translation memory", "Weblate"),
         (r"dependabot", "dependabot"), (r"coderabbit", "CodeRabbit"), (r"transifex", "Transifex"),
         (r"copilot", "Copilot Autofix"), (r"codeant", "CodeAnt AI"), (r"greptile", "Greptile"), (r"kody", "Kody"),
         (r"coveralls", "Coveralls"), (r"codecov", "Codecov"), (r"hound", "Hound"), (r"fossa", "fossabot"),
         (r"github-advanced-security", "GitHub Advanced Security"), (r"github-code-quality", "GitHub Code Quality"),
         (r"codefactor", "CodeFactor")]


def tidy(name):
    for pat, nice in NAMES:
        if re.search(pat, name, re.I):
            return nice
    return re.sub(r"\s*\(1M context\)|\[bot\]", "", name).strip()


out = {}


def note(name, t, commit):
    m = out.setdefault(tidy(name), {"kind": "ai" if AI.search(name) else "bot", "times": [], "commits": []})
    m["times"].append(int(t))
    if commit:
        m["commits"].append(int(t))


log = subprocess.check_output(["git", "-C", REPO, "log", "--format=%ct%x09%aN%x09%(trailers:key=Co-Authored-By,valueonly,separator=%x2C)", REV], text=True)
for line in log.splitlines():
    t, name, *rest = line.split("\t")
    names = {tidy(name)} if BOT.search(name) else set()
    for who in re.findall(r"([^,<]+)<", rest[0] if rest else ""):
        if AI.search(who) or BOT.search(who.strip()):
            names.add(tidy(who))
    for n in names:   # once per commit, however often it is named
        note(n, t, True)
# the services that built and tested every commit: at work for as long as their configuration was in the tree
SERVICES = [("Travis CI", [".travis.yml"]), ("AppVeyor", ["appveyor.yml", ".appveyor.yml"]),
            ("GitHub Actions", [".github/workflows"])]
every = sorted(int(line.split("\t")[0]) for line in log.splitlines())
for name, paths in SERVICES:
    seen = subprocess.check_output(["git", "-C", REPO, "log", "--format=%ct", "--diff-filter=AD", "--name-status", REV, "--"] + paths, text=True)
    t, added, gone = None, [], []
    for line in seen.splitlines():
        if line.strip().isdigit():
            t = int(line)
        elif line[:1] in ("A", "D") and t:
            (added if line[0] == "A" else gone).append(t)
    if not added:
        continue
    still = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", "--name-only", REV, "--"] + paths, capture_output=True, text=True).stdout.strip()
    until = every[-1] if still else max(gone)
    out[name] = {"kind": "bot", "times": [u for u in every if min(added) <= u <= until], "commits": []}
PIN_TIME = int(subprocess.run(["git", "-C", REPO, "log", "-1", "--format=%ct", REV], capture_output=True, text=True, check=True).stdout)
comments = os.path.join(HERE, "bot_comments.tsv")
if os.path.exists(comments):
    for line in open(comments, encoding="utf-8"):
        t, login = line.rstrip("\n").split("\t")
        if int(t) <= PIN_TIME:   # the tsv is fetched later than the pin: keep what came by its commit time
            note(login, t, False)
for v in out.values():
    v["times"].sort()
    v["commits"].sort()
json.dump(out, open(os.path.join(HERE, "machines.json"), "w"), indent=1)
for k, v in sorted(out.items(), key=lambda kv: kv[1]["times"][0]):
    print(f"{k:26s} {v['kind']:3s} since {__import__('datetime').datetime.fromtimestamp(v['times'][0]).year}  {len(v['commits']):5d} commits {len(v['times']):5d} in all")
