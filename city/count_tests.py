#!/usr/bin/env python3
"""Count Qt Test functions per suite over QtPass's history.

count_tests.py QTPASS_REPO [REV] [OUTDIR]
    -> OUTDIR/tests.json, rows.json, tags.json, commits.json

REV defaults to main; the film uses 88b3714de (29 November 2026). OUTDIR
defaults to data. Sampled at every first-parent commit up to REV that
touched tests/, and once a week besides, so the CI count (workflow files:
the searchlights) follows too. A test function is a `void name();`
declared under `private slots:` (or `private Q_SLOTS:`) in a test source,
minus the fixtures (init, cleanup, initTestCase, cleanupTestCase) and the
`_data` providers.

A data-driven test is one with a `_data` provider; its rows are the
`QTest::newRow` and `QTest::addRow` calls in that provider's body, so rows
made in a loop count once (a provider that only calls a helper gets the
helper's rows). A fuzz target is a `tests/fuzz/fuzz_*.cpp`.

tests.json: [{"t": unix, "rev": sha, "suites": {name: n}, "ci": n,
              "fuzz": [target, ...]}, ...]
rows.json: {suite: [rows, ...]}: for every test at REV, in the order the
tests arrived, its data rows (0: not data-driven). The windows, in order.
tags.json: [[tag, unix], ...] for every v* tag made by the time REV was
committed, oldest first.
commits.json: [[unix, kind], ...] for every commit up to REV (the traffic),
kind from the subject: l10n, ci, test, fix, docs, tidy, feat or other.
"""
import json
import os
import re
import subprocess
import sys

REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Projects/QtPass")
REV = sys.argv[2] if len(sys.argv) > 2 else "main"
OUT = sys.argv[3] if len(sys.argv) > 3 else "data"
FIXTURES = {"init", "cleanup", "initTestCase", "cleanupTestCase"}
SLOT = re.compile(r"^\s*void\s+(\w+)\s*\(\s*\)\s*;", re.M)
ACCESS = re.compile(r"^\s*(public|private|protected)(\s+(slots|Q_SLOTS))?\s*:", re.M)
WEEK = 7 * 86400


def git(*a):
    return subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True,
                          errors="replace").stdout


def tests_in(text):
    names = []
    parts = ACCESS.split(text)  # [pre, access, ' slots', 'slots', body, ...]
    for i in range(1, len(parts), 4):
        access, slots, body = parts[i], parts[i + 2], parts[i + 3]
        if access == "private" and slots:
            names += [n for n in SLOT.findall(body)
                      if n not in FIXTURES and not n.endswith("_data")]
    return names


PROVIDER = re.compile(r"^\s*void\s+(?:\w+::)?(\w+)_data\s*\(\s*\)\s*\{", re.M)
ROW = re.compile(r"QTest::(?:newRow|addRow)\s*\(")


def body_at(text, start):
    depth, i = 1, start
    while depth and i < len(text):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[start:i]


def rows_in(text):
    """{test: data rows} for every `_data` provider defined in a source. A
    provider with no rows of its own gets those of the helpers it calls."""
    rows = {}
    for m in PROVIDER.finditer(text):
        body = body_at(text, m.end())
        n = len(ROW.findall(body))
        for helper in ([] if n else re.findall(r"\b(\w+)\s*\(\s*\)\s*;", body)):
            h = re.search(r"^\s*(?:static\s+)?void\s+(?:\w+::)?%s\s*\(\s*\)\s*\{" % helper,
                          text, re.M)
            n += len(ROW.findall(body_at(text, h.end()))) if h else 0
        rows[m.group(1)] = max(n, 1)
    return rows


def sources_at(sha):
    """(suite, text) for every test source at a commit."""
    for f in git("ls-tree", "-r", "--name-only", sha).split("\n"):
        if f.startswith("tests/") and re.search(r"tst_\w+\.(cpp|h)$", f):
            yield re.search(r"tst_(\w+)\.", f).group(1), git("show", f"{sha}:{f}")


def names_at(sha):
    """{suite: [test, ...]} in the order they are declared."""
    suites = {}
    for s, text in sources_at(sha):
        for n in tests_in(text):
            if n not in suites.setdefault(s, []):
                suites[s].append(n)
    return {s: names for s, names in suites.items() if names}


def fuzz_at(sha):
    files = git("ls-tree", "--name-only", sha, "tests/fuzz/").split()
    return sorted(m.group(1) for m in (re.search(r"fuzz_(\w+)\.cpp$", f) for f in files) if m)


def ci_at(sha):
    flows = git("ls-tree", "--name-only", sha, ".github/workflows/").split()
    root = git("ls-tree", "--name-only", sha).split()
    return (len([f for f in flows if f.endswith((".yml", ".yaml"))])
            + sum(f in root for f in (".travis.yml", "appveyor.yml", ".appveyor.yml")))


# What a commit was, from its subject: the colour of its snake. First match.
KINDS = [
    ("l10n", r"translat|weblate|l10n|locali[sz]ation|\.ts\b|lupdate"),
    ("ci", r"^ci\b|^ci:|bump |dependabot|workflow|github action|\bCI\b|appveyor|travis"),
    ("test", r"\btests?\b|^test|coverage|tst_"),
    ("fix", r"\bfix|bug|crash|^revert|regression"),
    ("docs", r"readme|changelog|\bdocs?\b|faq|doxygen|typo|comment"),
    ("tidy", r"refactor|clean|simplif|rename|move|extract|style|format|lint|clang|prettier|tidy"),
    ("feat", r"^feat|\badd|support|implement|new |allow|option|enable"),
]


def kind_of(subject):
    return next((k for k, p in KINDS if re.search(p, subject, re.I)), "other")


def revs(*paths):
    log = git("log", "--first-parent", "--format=%H %ct", REV, "--", *paths)
    return [(l.split()[0], int(l.split()[1])) for l in log.split("\n") if l.strip()][::-1]


def main():
    every = revs()
    picked, last = {}, None
    for sha, t in every:
        if last is None or t - last >= WEEK:
            picked[sha] = t
            last = t
    picked[every[-1][0]] = every[-1][1]
    for sha, t in revs("tests"):
        picked[sha] = t
    out, seen = [], {}
    for sha, t in sorted(picked.items(), key=lambda x: x[1]):
        names = names_at(sha)
        for s, ns in names.items():
            for n in ns:
                seen.setdefault((s, n), len(seen))  # the order the tests arrived in
        out.append({"t": t, "rev": sha[:9], "suites": {s: len(ns) for s, ns in names.items()},
                    "ci": ci_at(sha), "fuzz": fuzz_at(sha)})
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "tests.json"), "w"))
    last = every[-1][0]
    rows = {}
    for s, text in sources_at(last):
        rows.setdefault(s, {}).update(rows_in(text))
    json.dump({s: [rows.get(s, {}).get(n, 0) for n in sorted(ns, key=lambda n: seen[(s, n)])]
               for s, ns in names_at(last).items()},
              open(os.path.join(OUT, "rows.json"), "w"))
    driven = [r for rs in rows.values() for r in rs.values()]
    # the tags made by the time REV was committed: the film is pinned there, and
    # a tag made later (v1.8.5 and v2.0.0-rc4 on 30 November, the day after the
    # film's 88b3714de) was not yet in the world (the sibling films, counted at
    # their own last commit, kept the two days after it)
    end = int(git("log", "-1", "--format=%ct", REV))
    tags = git("for-each-ref", "--sort=creatordate",
               "--format=%(refname:short) %(creatordate:unix)", "refs/tags").split("\n")
    json.dump([[n, int(t)] for n, t in (l.split() for l in tags if l.startswith("v"))
               if int(t) <= end],
              open(os.path.join(OUT, "tags.json"), "w"))
    commits = sorted([int(t), kind_of(subject)] for t, subject in
                     (l.split("\t", 1) for l in git("log", "--format=%ct%x09%s", REV).split("\n")
                      if l.strip()))
    json.dump(commits, open(os.path.join(OUT, "commits.json"), "w"))
    print(len(out), "samples,", sum(out[-1]["suites"].values()), "tests in",
          len(out[-1]["suites"]), "suites at", REV + ";", len(driven), "data-driven,",
          sum(driven), "rows,", len(out[-1]["fuzz"]), "fuzz targets")


if __name__ == "__main__":
    main()
