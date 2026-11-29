#!/usr/bin/env python3
"""The people named in a Co-Authored-By line of a commit on QtPass main (many translations arrive so).

count_coauthors.py [QTPASS_REPO] [REV]  ->  coauthors.tsv (unix time, name), one line per person and commit.
Machines are left out (count_machines.py has them), and so is who gave no name. A co-author whose
address is also an author's gets that author's name, so the two are one person.
"""
import collections
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Projects/QtPass")
REV = sys.argv[2] if len(sys.argv) > 2 else "88b3714de"
NOT_A_PERSON = re.compile(r"bot\b|\[bot\]|^henk$|^nogeenhenk$|weblate|libretranslate|coderabbit|transifex|dependabot|"
                          r"claude|copilot|opencode|codex|gpt|gemini|cursor|aider|qwen|codeant|greptile|kody|"
                          r"anonymous|deleted user|your name|john doe", re.I)

log = subprocess.check_output(["git", "-C", REPO, "log", "--format=%ct%x09%aN%x09%aE%x09%(trailers:key=Co-Authored-By,valueonly,separator=%x2C)", REV], text=True)
rows = [line.split("\t") for line in log.splitlines()]
by_mail = collections.defaultdict(collections.Counter)
for t, name, mail, *rest in rows:
    by_mail[mail.lower()][name] += 1
out = []
for t, name, mail, *rest in rows:
    seen = {name}
    for who, addr in re.findall(r"([^,<]+)<([^>]*)>", rest[0] if rest else ""):
        who = who.strip()
        if NOT_A_PERSON.search(who):
            continue
        known = by_mail.get(addr.lower())
        who = max(known, key=known.get) if known else who
        if who not in seen:   # once per commit, and not the author again
            seen.add(who)
            out.append((int(t), who))
with open(os.path.join(HERE, "coauthors.tsv"), "w", encoding="utf-8") as fh:
    for t, who in sorted(out):
        fh.write(f"{t}\t{who}\n")
count = collections.Counter(who for _, who in out)
for who, n in count.most_common():
    print(f"{n:4d}  {who}")
