#!/usr/bin/env python3
"""Which languages each person translated QtPass into, from the translation commits on QtPass main.

count_languages.py [QTPASS_REPO] [REV]  ->  languages.json: {name: {"translations": n, "languages": {language: n}}}

A translation commit changes only the .ts files under localization/. Its language is the one Weblate names in
the subject ("Translated using Weblate (Croatian)"), or else that of the one or two files it changes; Weblate's
merges of many languages at once, and every file refreshed together, count as translations but name nobody's
language. The author and every co-author get it, under the names count_coauthors.py gives them, so people.py can
merge them. "added" says when each language's file first came into the tree.
"""
import collections
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Projects/QtPass")
REV = sys.argv[2] if len(sys.argv) > 2 else "e2a9dea8a"
WEBLATE = re.compile(r"using Weblate \(((?:[^()]|\([^()]*\))*)\)")
LOCALE = re.compile(r"localization_(\w+)\.ts$")
SHORT = {"English (United Kingdom)": "English (UK)", "English (United States)": "English (US)",
         "Chinese (Simplified Han script)": "Chinese (Simplified)",
         "Chinese (Traditional Han script)": "Chinese (Traditional)",
         "Serbian (Cyrillic script)": "Serbian (Cyrillic)", "Frisian (fy_NL)": "Frisian"}
# the files Weblate never named, as Qt names their locales
CODES = {"ar": "Arabic", "eu": "Basque", "nl": "Dutch", "sv": "Swedish", "pl": "Polish", "gl": "Galician",
         "zh_TW": "Chinese (Traditional)", "es": "Spanish", "de": "German", "fr": "French", "it": "Italian",
         "pt": "Portuguese", "ru": "Russian", "et_ET": "Estonian", "ja_JA": "Japanese", "ko_KO": "Korean"}

NOT_A_PERSON = re.compile(r"bot\b|\[bot\]|^henk$|^nogeenhenk$|weblate|libretranslate|coderabbit|transifex|dependabot|"
                          r"claude|copilot|opencode|codex|gpt|gemini|cursor|aider|qwen|codeant|greptile|kody|"
                          r"anonymous|deleted user|your name|john doe", re.I)   # as count_coauthors.py

log = subprocess.check_output(["git", "-C", REPO, "log", "--format=%x01%aN%x09%aE%x09%s%x09"
                               "%(trailers:key=Co-Authored-By,valueonly,separator=%x2C)", "--name-only", REV], text=True)
commits, by_mail = [], collections.defaultdict(collections.Counter)
for block in log.split("\x01")[1:]:
    head, *files = block.strip("\n").split("\n")
    name, mail, subject, co = (head.split("\t") + [""] * 4)[:4]
    commits.append((name, subject, co, [f for f in files if f.strip()]))
    by_mail[mail.lower()][name] += 1

# what Weblate calls each file's language
named = collections.defaultdict(collections.Counter)
for name, subject, co, files in commits:
    w = WEBLATE.search(subject)
    ts = [f for f in files if LOCALE.search(f)]
    if w and len(ts) == 1:
        named[LOCALE.search(ts[0]).group(1)][re.sub(r"\s*\(#\d+\)$", "", w.group(1))] += 1
language = {code: c.most_common(1)[0][0] for code, c in named.items()}
language.update({k: v for k, v in CODES.items() if k not in language})

out = collections.defaultdict(lambda: {"translations": 0, "languages": collections.Counter()})
for name, subject, co, files in commits:
    if not files or not all(LOCALE.search(f) for f in files):
        continue
    w = WEBLATE.search(subject)
    if not w and (len(files) > 2 or "Weblate" in subject):
        langs = set()   # a merge of many languages, or every file refreshed at once: work, but nobody's language
    else:
        langs = {w.group(1)} if w else {language.get(LOCALE.search(f).group(1), LOCALE.search(f).group(1)) for f in files}
        langs = {SHORT.get(x, x) for x in (re.sub(r"\s*\(#\d+\)$", "", x) for x in langs)}
    who = {name}
    for person, addr in re.findall(r"([^,<]+)<([^>]*)>", co):
        person = person.strip()
        known = by_mail.get(addr.lower())
        who.add(max(known, key=known.get) if known else person)
    for person in who:
        if NOT_A_PERSON.search(person):
            continue
        out[person]["translations"] += 1
        out[person]["languages"].update(langs)
added = {}
for line in subprocess.check_output(["git", "-C", REPO, "log", "--reverse", "--diff-filter=A", "--format=%x01%ct",
                                     "--name-only", REV, "--", "localization"], text=True).split("\x01")[1:]:
    t, *files = line.split()
    for f in files:
        m = LOCALE.search(f)
        if m and m.group(1) not in added:
            added[m.group(1)] = int(t)
data = {k: {"translations": v["translations"], "languages": dict(v["languages"].most_common())}
        for k, v in sorted(out.items())}
data["_added"] = dict(sorted(added.items(), key=lambda kv: kv[1]))
with open(os.path.join(HERE, "languages.json"), "w", encoding="utf-8") as fh:
    json.dump(data, fh, ensure_ascii=False, indent=1)
for k, v in sorted(out.items(), key=lambda kv: -kv[1]["translations"]):
    print(f"{v['translations']:4d}  {k}: {', '.join(v['languages'])}")
