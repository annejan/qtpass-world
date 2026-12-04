#!/usr/bin/env python3
"""How many languages QtPass is translated into, month by month.

count_locales.py QTPASS_REPO [REV] [OUT]   -> OUT (data/locales.json)

For the first day of every month from the first commit's month to REV's:
the number of translations (the .ts files) in the tree of the last commit
made by the end of that day (by commit time, local time), of every commit
up to REV. The film uses 88b3714de (29 November 2026).

locales.json: [["YYYY-MM-01", n], ...]
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta

REPO = sys.argv[1]
REV = sys.argv[2] if len(sys.argv) > 2 else "main"
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(__file__) or ".", "data", "locales.json")


def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], check=True, capture_output=True, text=True).stdout


def main():
    commits = sorted((int(t), sha) for sha, t in
                     (l.split() for l in git("log", "--format=%H %ct", REV).split("\n") if l.strip()))
    first = datetime.fromtimestamp(commits[0][0])
    last = datetime.fromtimestamp(commits[-1][0])
    month, out, i = datetime(first.year, first.month, 1), [], -1
    while month <= last:
        end = (month + timedelta(days=1)).timestamp()
        while i + 1 < len(commits) and commits[i + 1][0] < end:
            i += 1
        n = 0
        if i >= 0:
            n = sum(p.endswith(".ts") for p in
                    git("ls-tree", "-r", "--name-only", commits[i][1]).split("\n"))
        out.append([month.strftime("%Y-%m-%d"), n])
        month = datetime(month.year + month.month // 12, month.month % 12 + 1, 1)
    out = [r for r in out if r[1]]   # from the first translation on
    json.dump(out, open(OUT, "w"))
    print(len(out), "months,", out[-1][1], "locales on", out[-1][0], "at", REV)


if __name__ == "__main__":
    main()
