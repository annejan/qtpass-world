#!/usr/bin/env python3
"""When each person with a star first spoke up on QtPass's GitHub, if that was before their first commit:
many asked, reported or tried something before any line of theirs was on main.

count_first_contact.py [QTPASS_REPO] [REV]  ->  first_contact.json [{"key", "login", "first_commit", "first_contact",
"kind"}], oldest first commit first

"key" is the name the film gives their star (people.py), "first_commit" the time it rises (when their first
commit landed on main, or the first that names them beside its author). So the pull request that brought that
commit counts, if it was opened before it landed. The earliest of an issue or a pull request they
opened, a comment on one, or a review of one, by their GitHub account (faces.json), is "first_contact", and
"kind" is issue, pr, comment or review; both are null if nothing came strictly before the first commit. Who
has no account in faces.json has no contact: no one is matched by name. Counted up to the time of REV, the
commit the rest of the film is counted at; bots are left out. Uses `gh api graphql`.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from stars.people import people, BOTS  # noqa: E402

REPO = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Projects/QtPass")
REV = sys.argv[2] if len(sys.argv) > 2 else "88b3714de"
UNTIL = int(subprocess.check_output(["git", "-C", REPO, "log", "-1", "--format=%ct", REV], text=True))
WHO = "createdAt author { __typename login }"
PAGE = "pageInfo { hasNextPage endCursor } totalCount"
COMMENTS = "comments(first: 100%s) { " + PAGE + " nodes { " + WHO + " } }"
REVIEWS = "reviews(first: 100%s) { " + PAGE + " nodes { " + WHO + " } }"
# issues and pull requests, each with its comments (and a pull request's reviews, which hold its inline comments)
LIST = '''query($cursor: String) { rateLimit { remaining resetAt } repository(owner: "IJHack", name: "QtPass") {
  %s(first: 50, after: $cursor, orderBy: {field: CREATED_AT, direction: ASC}) { pageInfo { hasNextPage endCursor }
  nodes { number %s %s %s } } } }'''
# the rest of one issue's or pull request's comments or reviews, past the first hundred
MORE = '''query($cursor: String, $number: Int!) { rateLimit { remaining resetAt }
  repository(owner: "IJHack", name: "QtPass") { %s(number: $number) { %s } } }'''


def graphql(query, **variables):
    for attempt in range(6):
        cmd = ["gh", "api", "graphql", "-f", "query=" + query]
        for k, v in variables.items():
            if v is not None:
                cmd += ["-F" if isinstance(v, int) else "-f", f"{k}={v}"]
        run = subprocess.run(cmd, capture_output=True, text=True)
        if run.returncode == 0:
            data = json.loads(run.stdout)["data"]
            rate = data["rateLimit"]
            if rate["remaining"] < 50:   # wait for the hour to turn over rather than be refused
                wait = when(rate["resetAt"]) - time.time() + 5
                print("rate limit low, waiting", int(wait), "s", file=sys.stderr)
                time.sleep(max(wait, 0))
            return data["repository"]
        print("gh api graphql failed, retrying:", run.stderr.strip()[:200], file=sys.stderr)
        time.sleep(10 * (attempt + 1))
    raise SystemExit("gh api graphql kept failing")


def when(iso):
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rest(kind, number, field, conn):
    """All of one connection (comments or reviews) of issue or pull request `number`, from its first page on."""
    nodes, page = list(conn["nodes"]), conn["pageInfo"]
    while page["hasNextPage"]:
        sub = (COMMENTS if field == "comments" else REVIEWS) % ", after: $cursor"
        conn = graphql(MORE % (kind, sub), cursor=page["endCursor"], number=number)[kind][field]
        nodes += conn["nodes"]
        page = conn["pageInfo"]
    return nodes


def contacts():
    """(unix time, kind, login) for every issue, pull request, comment and review by a person up to REV."""
    out = []
    for kind, single, extra in [("issues", "issue", ""), ("pullRequests", "pullRequest", REVIEWS % "")]:
        cursor, done = None, 0
        while True:
            page = graphql(LIST % (kind, WHO, COMMENTS % "", extra), cursor=cursor)[kind]
            for n in page["nodes"]:
                out.append((n["createdAt"], "issue" if kind == "issues" else "pr", n["author"]))
                out += [(c["createdAt"], "comment", c["author"]) for c in rest(single, n["number"], "comments", n["comments"])]
                if extra:
                    out += [(r["createdAt"], "review", r["author"]) for r in rest(single, n["number"], "reviews", n["reviews"])]
            done += len(page["nodes"])
            print(kind, done, file=sys.stderr)
            if not page["pageInfo"]["hasNextPage"]:
                break
            cursor = page["pageInfo"]["endCursor"]
    return [(when(t), k, a["login"].lower()) for t, k, a in out
            if a and a["__typename"] == "User" and when(t) <= UNTIL and not any(b in a["login"].lower() for b in BOTS)]


def main():
    faces = json.load(open(os.path.join(HERE, "faces.json"), encoding="utf-8"))
    first = {}
    for t, kind, login in contacts():
        if login not in first or t < first[login][0]:
            first[login] = (t, kind)
    out = []
    for p in people():
        login = next((faces[n]["id"] for n in p["names"] if n in faces), None)
        t, kind = first.get(login.lower(), (None, None)) if login else (None, None)
        if t is not None and t >= p["first"]:
            t, kind = None, None
        out.append({"key": p["name"], "login": login, "first_commit": iso(p["first"]),
                    "first_contact": iso(t) if t is not None else None, "kind": kind})
    json.dump(out, open(os.path.join(HERE, "first_contact.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    lead = sorted((when(r["first_commit"]) - when(r["first_contact"])) / 86400 for r in out if r["first_contact"])
    print(len(out), "people with a star;", len(lead), "spoke up on GitHub before their first commit;",
          sum(1 for r in out if r["login"] and not r["first_contact"]), "with an account did not;",
          sum(1 for r in out if not r["login"]), "have no account")
    if lead:
        print("days ahead: median %.0f, max %.0f" % (lead[len(lead) // 2], lead[-1]))


if __name__ == "__main__":
    main()
