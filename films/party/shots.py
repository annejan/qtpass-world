"""Where the parts of the world stand, and the camera: a list of shots with
cuts between them, on the world's clock (clock.py). Plain Python, no bpy.

A shot is a time span, a space its camera keys are written in, and the
keys: (second, camera xyz, target xyz, lens, f-stop). Spaces:

- "world": metres in the world
- "canyon": metres of the canyon film; an x written "c+1.5" is that far
  from the front ("now") at that frame, so the camera keeps pace with it
- "city": metres of the city film
- "planets": units of the planets film (the system's own plane)
- "follow:<class>": (outward, along the orbit, up) from that planet, in
  the system's units, for both camera and target
- "under:<class>": metres in the world from that planet: (towards the sun,
  to the side, up), level with the ground, for both camera and target.
  From below a planet and sunward of it, its lit face has the sky behind

Planet shots roll the camera to the system's plane (roll 1), so its orbits
lie as they did in their own film.
"""
import bisect
import hashlib
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))   # films/party: the film's own files
ROOT = os.path.dirname(os.path.dirname(HERE))       # the repository: the world's parts, stars/
if ROOT not in sys.path:
    sys.path.append(ROOT)
import clock as C  # noqa: E402
from canyon import timeline as CANYON
from planets import timeline as PLANETS  # noqa: E402

# ---------------------------------------------------------------- the set
# The canyon is three times the size of its own film: the wall runs along x
# from 3 to 230 m with its face towards -y. The city stands on the plain in
# front of the 2026 end of the wall, at its own film's size; the solar
# system hangs in the sky a kilometre off, beyond the far mesas (so they
# stand in front of it, as mountains do of a sky), tilted to face the plain.
CANYON_SCALE = 3.0
CITY_AT, CITY_SCALE = (192.0, -75.0, 0.0), 1.0
PLANETS_AT, PLANETS_TILT, PLANETS_SCALE = (45.0, 1080.0, 310.0), 60.0, 12.0

FPS = C.FPS
X1 = CANYON.X1


def from_canyon(p):
    return tuple(v * CANYON_SCALE for v in p)


def from_city(p):
    return tuple(CITY_AT[i] + CITY_SCALE * p[i] for i in range(3))


def from_planets(p):
    a = math.radians(PLANETS_TILT)
    x, y, z = (PLANETS_SCALE * v for v in p)
    return (PLANETS_AT[0] + x,
            PLANETS_AT[1] + y * math.cos(a) - z * math.sin(a),
            PLANETS_AT[2] + y * math.sin(a) + z * math.cos(a))


def from_follow(k, p, frame):
    x, y, z = PLANETS.place(k, frame)
    r = math.hypot(x, y) or 1.0
    out, along = (x / r, y / r), (-y / r, x / r)
    return from_planets((x + p[0] * out[0] + p[1] * along[0],
                         y + p[0] * out[1] + p[1] * along[1], z + p[2]))


# ---------------------------------------------------------------- the shots
# Time in the film is not the world's time. Every shot says which stretch of the world's clock it shows, and
# how fast: its world keys are (film second into the shot, world second), and can run the clock fast, slow, or
# all but stop it; its camera keys are in film seconds into the shot.

# ---------------------------------------------------------------- the music's grid
# The film is cut to its song (audio.py): 144 beats a minute, so a beat is ten frames and a bar of four is
# forty. Every shot is a whole number of bars, and whoever arrives does so on an eighth note.
BPM = 144
BEAT = 60.0 / BPM
BAR = 4 * BEAT
OPEN_BAR, SHUT_BAR = 7, 19   # bars into the party: the lock swings open, and snaps shut (stars/party.py)
OUT_BAR = SHUT_BAR + 6       # and the film ends: six bars for the gold to rain down, the chord to ring out, and the fade
TITLE_BAR = SHUT_BAR + 2     # the name comes up over the party, as the bells ring the chord once more (cards())
APP_BARS, APP_CUTS = 8, (2, 4, 6)   # the app: eight bars, a capture every two, each on a bar line (stars/screen.py)


def on_grid(t, per_beat=2):
    """The first note of the grid (per_beat to a beat) at or after film second t."""
    step = BEAT / per_beat
    return math.ceil(round(t / step, 6)) * step


# ---------------------------------------------------------------- the sky of people
# Everyone is a star in a band of sky over the wall: the first in the west, the newest in the east, each with
# the same room (stars/sky.py), so a chapter's people stand in their own stretch of it.
SKY_CENTRE = (115.0, 0.0, 0.0)   # the dome's centre, at the foot of the wall
SKY_FAR = 2400.0                 # metres to the dome, beyond the planets
WEST, EAST = -34.0, 34.0         # the band the people fill, degrees east of north

from stars.people import people as _people  # noqa: E402

FOLK = _people()


def dome(az, el):
    """The point of the dome az degrees east of north and el degrees up."""
    a, e = math.radians(az), math.radians(el)
    return (SKY_CENTRE[0] + SKY_FAR * math.sin(a) * math.cos(e), SKY_CENTRE[1] + SKY_FAR * math.cos(a) * math.cos(e),
            SKY_CENTRE[2] + SKY_FAR * math.sin(e))


def azimuth(rank, n=len(FOLK)):
    return WEST + (EAST - WEST) * rank / max(n - 1, 1)


def _rand(key, k):
    """The k-th of a key's own random numbers, 0..1: the same every time."""
    return int(hashlib.sha1(f"{key}/{k}".encode()).hexdigest()[:12], 16) / 16 ** 12


def _gauss(key, k):
    return math.sqrt(-2 * math.log(max(_rand(key, k), 1e-9))) * math.cos(math.tau * _rand(key, k + 1))


def _places():
    """Where every star stands, as (az, el) degrees: {name: ...} for the people, {"@login": ...} for who opened
    an issue. West to east in the order they came (a reporter as far east as the people who came when they
    first asked), but as a real sky scatters its stars, not on a lattice: a person at the best of a few
    random spots, the one furthest from who arrived just before them; who opened an issue in loose clusters, with gaps between, each by their
    own name round a cluster near their place in the order (thirty clusters along the band, each its own height
    and spread). Whoever lands on someone else is pushed off them (a person keeps room for their face to open
    as they arrive), and no more, so the scatter stays a scatter; whoever falls outside the band is mirrored back in, not stacked along its edge. Clear of the far
    mesas, which reach 13 degrees."""
    LO, HI, SIDE = 16.0, 45.0, 44.0
    n_c = 30
    clusters = []
    for c in range(n_c):
        az = WEST * 1.18 + (EAST - WEST) * 1.18 * (c + .5 + .8 * (_rand("cluster", 3 * c) - .5)) / n_c
        clusters.append((az, LO + 3 + (HI - LO - 6) * _rand("cluster", 3 * c + 1), 3.0 + 4.0 * _rand("cluster", 3 * c + 2)))

    def near(az0, key):
        """A cluster near az0 (the nearer the likelier) and a spot in it."""
        ws = [math.exp(-((az0 - c[0]) / 4.5) ** 2) for c in clusters]
        x, acc = _rand(key, 5) * sum(ws), 0.0
        for w, c in zip(ws, clusters):
            acc += w
            if acc >= x:
                return c[0] + c[2] * 1.3 * _gauss(key, 6), c[1] + c[2] * _gauss(key, 8)
        return clusters[-1][0], clusters[-1][1]

    pts = []   # [key, az, el, radius]
    firsts = [p["first"] for p in FOLK]
    recent = []   # the last few people placed: who arrive together must stand apart, as their faces open at once
    for r, p in enumerate(FOLK):
        # the best of a handful of spots at random round their place in the order (each by their own name):
        # the one furthest from those who arrived just before. Apart, and no lattice
        best = None
        lo, hi = (20.0, 32.0) if p["first"] < C.ts("2014-08-01") else (LO + 1, HI - 1)   # (the first evening: in
        for k in range(14):                                                               # the first shot's view)
            az = azimuth(r) + 4.0 * _gauss(p["name"], 20 + 3 * k)
            el = lo + (hi - lo) * _rand(p["name"], 22 + 3 * k)
            gap = min([math.hypot((az - a) * math.cos(math.radians(el)), el - e) for a, e in recent]
                      + [2 * (el - LO), 2 * (HI - el)])   # (the edges count as neighbours, or they line up along them)
            if best is None or gap > best[0]:
                best = (gap, az, el)
        recent = (recent + [best[1:]])[-10:]
        pts.append([p["name"], best[1], best[2], 2.0])   # room for a face as it opens
    try:
        asked = json.load(open(os.path.join(ROOT, "stars", "reporters.json"), encoding="utf-8"))
    except FileNotFoundError:
        asked = []
    for a in asked:
        r = bisect.bisect_left(firsts, a["first"])
        az, el = near(azimuth(min(r, len(FOLK) - 1)) * 1.15, a["login"])
        pts.append(["@" + a["login"], az, el, .6])
    reported = {a["login"] for a in asked}
    for d in DONORS:   # a donor stands among the people who came when they began (one who asked stays put)
        if d["login"] in reported:
            continue
        r = bisect.bisect_left(firsts, d["since"])
        az, el = near(azimuth(min(r, len(FOLK) - 1)), d["key"])
        pts.append([d["key"], az, el, 1.6])

    def inside(q):
        for k, lo, hi in ((1, -SIDE, SIDE), (2, LO, HI)):
            while not lo <= q[k] <= hi:
                q[k] = 2 * lo - q[k] if q[k] < lo else 2 * hi - q[k]

    for q in pts:
        inside(q)
    for _ in range(12):
        moved = False
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                a, b = pts[i], pts[j]
                c = math.cos(math.radians((a[2] + b[2]) / 2))
                dx, dy = (a[1] - b[1]) * c, a[2] - b[2]
                d = math.hypot(dx, dy) or 1e-6
                gap = a[3] + b[3]
                if d < gap:
                    push = (gap - d) / 2 / d
                    a[1] += dx * push / c
                    a[2] += dy * push
                    b[1] -= dx * push / c
                    b[2] -= dy * push
                    moved = True
        for q in pts:
            inside(q)
        if not moved:
            break
    return {k: (az, el) for k, az, el, _ in pts}



def _donors():
    """Who sponsor QtPass (stars/donors.json), as they show in the film: {key, login, name, since (unix time)},
    in the order they began."""
    try:
        data = json.load(open(os.path.join(ROOT, "stars", "donors.json"), encoding="utf-8"))
    except FileNotFoundError:
        return []
    out = [{"key": "$" + d["logins"][0], "login": d["logins"][0], "name": d.get("shown", d["name"]), "since": C.ts(d["since"]),
            "face": d.get("face")}
           for d in data["donors"] if d.get("since")]
    return sorted(out, key=lambda d: d["since"])


DONORS = _donors()
PLACES = _places()


def home(rank, name):
    """(az, el) of a person's star (see _places)."""
    return PLACES[name]


def asked_home(login):
    """(az, el) of the star of someone who opened an issue (see _places)."""
    return PLACES["@" + login]


def donor_home(d):
    """(az, el) of a donor's star: their own, or, if they opened an issue, that star's (see _places)."""
    return PLACES.get(d["key"]) or PLACES["@" + d["login"]]


def patch(d0, d1):
    """The middle of the stretch of sky (degrees east of north) of the people who arrive from day d0 to d1."""
    azs = sorted(PLACES[p["name"]][0] for p in FOLK if C.ts(d0) <= p["first"] < C.ts(d1))
    return (azs[len(azs) // 10] + azs[-1 - len(azs) // 10]) / 2 if azs else 0.0   # (the stray tenth either side aside)


def W(day):
    """The world's second at a date."""
    return C.sec_of_date(C.ts(day))


def _arrivals():
    import json
    import os
    out = [C.t_of(C.frame_of_date(p["first"])) for p in FOLK]
    machines = json.load(open(os.path.join(ROOT, "stars", "machines.json")))
    out += [C.t_of(C.frame_of_date(m["times"][0])) for m in machines.values()]
    return sorted(out)


ARRIVALS = _arrivals()   # world seconds at which a person or a machine first shows up


def people_clock(w0, w1, bars, lead=0.5, tail=0.6, room=0.4):
    """World keys that play world seconds w0 to w1 in so many bars, as fast as people arrive: the clock runs
    quick through empty years and slows for every newcomer, so each gets about the same moment of film.
    room is how much time passing counts against one arrival; lead and tail are film seconds at either end."""
    dur = bars * BAR
    arr = [a for a in ARRIVALS if w0 < a <= w1]
    eps = (w1 - w0) / 300
    base = max(len(arr) * room, 1.0)

    def weight(w):
        return sum(min(max((w - a) / eps + .5, 0.0), 1.0) for a in arr) + base * (w - w0) / (w1 - w0)

    total = weight(w1)
    grid = [w0 + (w1 - w0) * k / 240 for k in range(1, 241)]
    return [(0.0, w0)] + [(lead + (dur - lead - tail) * weight(w) / total, w) for w in grid] + \
        [(dur, w1 + (w1 - w0) * 0.004)]


def shot(name, bars, world, space, keys, opts=None):
    """A shot of so many bars: world is its world keys (film s into the shot, world s), keys its camera's. Of its
    opts, hello is how much larger than a face in the crowd one is as it says hello in this shot (stars/sky.py), and
    pump how far the lens pushes in on a kick (camera()); both 1 if not given."""
    return {"name": name, "dur": bars * BAR, "world": world, "space": space, "keys": keys, "opts": opts or {}}


def look(t, cam, az, el, lens):
    """A camera key that looks at the dome az degrees east of north and el degrees up."""
    return (t, cam, dome(az, el), lens, 0)


# The 2.0 film, the party: who made it. One person and one commit, then everyone who came after, era by era,
# each arriving on the beat with a face, a name and, for a translator, a language; the machines in 2026; what all
# of it made; and the lock that only the people open, with fireworks.
FIRST, SECOND = (C.t_of(C.frame_of_date(p["first"])) for p in FOLK[:2])
FIRST_COMMIT_FLARE = C.frame_at(FIRST)  # a world frame: the canyon's flare as the first star lights
A_EARLY = patch("2014-08-01", "2016-01-01")
A_BUILD = patch("2016-01-01", "2019-01-01")
A_FIXES = patch("2019-01-01", "2019-10-20")
A_WEBLATE = patch("2019-10-20", "2021-01-01")
A_WAIT = patch("2021-01-01", "2023-01-01")
A_2023 = patch("2023-01-01", "2024-01-01")
A_STAY = patch("2024-01-01", "2026-01-01")
A_2026 = patch("2026-01-01", "2027-01-01")

SHOTS = [
    # 30 July 2014: one star over the bare wall, the first commit a flare at its foot; the next evening, the first collaborator
    # (its star lights on the first note of the tune, the downbeat of bar 1; the next two on that of bar 3)
    shot("first", 5, [(0.0, 6.9), (BAR - 0.05, FIRST), (3 * BAR - 0.05, SECOND), (5 * BAR, SECOND + 0.04)],
         "world", [
             look(0.0, (-24, -62, 1.6), -15, 17, 18),
             look(5 * BAR, (-18, -58, 2.4), -17, 18, 19)],
         {"exposure": -0.1, "sky": True, "hello": 1.45}),
    # 2014 - 2015: the first crowd over the west end of the wall; v1.0.0 a year in
    shot("early", 4, people_clock(SECOND + 0.04, W("2016-01-01"), 4), "world", [
        look(0.0, (20, -150, 6), A_EARLY - 3, 27, 30),
        look(4 * BAR, (36, -162, 9), A_EARLY + 2, 28, 30)],
        {"dance": 0.35, "exposure": 0.4, "sky": True}),
    # 2016 - 2018: more and more, up and along the plain with them
    shot("builders", 6, people_clock(W("2016-01-01"), W("2019-01-01"), 6), "world", [
        look(0.0, (52, -190, 5), A_BUILD - 6, 26, 26),
        look(6 * BAR, (92, -214, 22), A_BUILD + 5, 29, 26)],
        {"dance": 0.5, "exposure": 0.6, "sky": True}),
    # 2019: new faces with a fix each, close up in a dark stretch of sky
    shot("fixes", 4, people_clock(W("2019-01-01"), W("2019-10-20"), 4), "world", [
        look(0.0, (100, -262, 12), A_FIXES - 2, 28, 40),
        look(4 * BAR, (103, -259, 13), A_FIXES + 2, 28.5, 40)],
        {"dance": 0.6, "exposure": 0.7, "sky": True}),
    # October 2019 - 2020: QtPass opens on Weblate; along the plain as the languages come in
    shot("weblate", 8, people_clock(W("2019-10-20"), W("2021-01-01"), 8), "world", [
        look(0.0, (92, -282, 16), A_WEBLATE - 6, 28, 34),
        look(8 * BAR, (150, -280, 22), A_WEBLATE + 6, 28, 34)],
        {"dance": 1.0, "exposure": 0.7, "sky": True}),
    # 2021 - 2022: the long wait for 1.4.0, high and still, the wall dark below
    shot("wait", 4, people_clock(W("2021-01-01"), W("2023-01-01"), 4), "world", [
        look(0.0, (128, -420, 58), A_WAIT - 4, 23, 15),
        look(4 * BAR, (129, -418, 59), A_WAIT - 3, 23, 15)],
        {"exposure": 0.7, "sky": True}),
    # 2023: 1.4.0 at last, and more newcomers than any other year; rising off the plain
    shot("1.4", 6, people_clock(W("2023-01-01"), W("2024-01-01"), 6), "world", [
        look(0.0, (168, -232, 3), A_2023 - 4, 25, 28),
        look(6 * BAR, (174, -252, 28), A_2023 + 3, 28, 28)],
        {"dance": 1.0, "exposure": 0.7, "sky": True}),
    # 2024 - 2025: back and back, until the whole sky of them is in view
    shot("stay", 4, people_clock(W("2024-01-01"), W("2026-01-01"), 4), "world", [
        look(0.0, (126, -330, 24), A_STAY - 10, 26, 18),
        look(4 * BAR, (114, -430, 38), 0.0, 25, 15)],
        {"dance": 0.4, "exposure": 0.7, "sky": True}),
    # 2026: the machines arrive, square and cold, across the whole sky
    shot("machines", 6, people_clock(W("2026-01-01"), W("2026-06-01"), 6, room=0.25), "world", [
        look(0.0, (150, -262, 5), 8, 33, 22),
        look(6 * BAR, (160, -250, 8), 16, 35, 22)],
        {"dance": 0.7, "exposure": 0.6, "sky": True}),
    # 2026: everyone at once, people and machines; the whole world alight, seen from the east
    shot("everyone", 6, people_clock(W("2026-06-01"), C.T_END, 6, room=0.6), "world", [
        look(0.0, (244, -232, 7), 14, 21, 18),
        look(6 * BAR, (226, -250, 15), 18, 23, 18)],
        {"dance": 1.0, "exposure": 0.6, "sky": True, "now": True, "hello": 1.25}),
    # what it made: QtPass 2.0 itself, on a screen over the plain; from the plain, in on it as the first capture
    # plays (the wizard) and to its right, so that its line has the dark land on the left (cut("app") for the rest)
    shot("app", APP_BARS, [(0.0, 134.0), (APP_BARS * BAR, 136.0)], "world", [
        (0.0, (118, -335, 26), (115, -150, 43), 30, 0),
        (APP_CUTS[0] * BAR, (83.6, -278.6, 36.9), (90.3, -150, 43.6), 30, 0)],
        {"dance": 0.15, "exposure": 0.6, "releases": False, "quiet": True, "screen": True}),
    # the party: up into the sky, where the stars are the people who made it; the lock opens for them
    shot("party", OUT_BAR, [(0.0, 179.9), (OUT_BAR * BAR, 179.98)], "world", [
        (0.0, (140, -290, 125), (115, 160, 104), 24, 0),
        (4.0, (130, -300, 60), (115, 1500, 900), 19, 0),
        (11.0, (118, -300, 30), (115, 1966, 1340), 17, 0),
        (SHUT_BAR * BAR, (117, -302, 29.3), (115, 1966, 1337), 17, 0),
        (OUT_BAR * BAR, (117, -330, 23.5), (115, 1966, 1322), 15.0, 0)],   # and after the last hit, a slow step back
        {"exposure": 0.7, "credits": True, "dance": [(0.0, 0.0), (OPEN_BAR * BAR, 1.0)], "pump": 0.0}),
]
NAMED = {sh["name"]: i for i, sh in enumerate(SHOTS)}


def cut(name, *angles):
    """Cut away within a shot, its clock running on: (from bar, to bar, camera keys from the cut, follow[, glide]),
    where follow turns the camera to whoever is arriving (True, or a number of degrees for each key: how far
    under the middle of them it looks, eased from key to key), and glide has it move from its first key to its
    last without the ease at either end: under way on the cut in, and still moving on the cut out (_hermite)."""
    SHOTS[NAMED[name]]["angles"] = [{"t0": a[0] * BAR, "t1": a[1] * BAR, "keys": a[2], "follow": a[3],
                                     "glide": len(a) > 4 and a[4]} for a in angles]


# 2016 - 2018 opens low on the plain, near the wall, the world in front of the sky: the lit front of the rock in
# frame, the lines landing on it, the wall sliding past the dome as the camera goes east with the front; then up
# to the master. It glides (cut()), so it is still moving when it cuts. Tilted up and wide enough (19 mm) that
# the highest faces greeted in it, Karl Grzeszczak, Philip Rinn and Scott Wehrenberg, stand whole under its top
# edge, with the lit rock and the lines landing on it still in the bottom of the frame
cut("builders",
    (0, 2, [look(0, (42, -112, 2), A_BUILD - 7, 22, 19), look(2 * BAR, (60, -106, 3), A_BUILD - 3, 22.5, 19)], False,
     True))
# the machines: one bar close in on the patch of sky where four of them are at once, Henk de Bot named and
# CodeRabbit, Harrie de Bot and CodeAnt AI arriving (aimed from their paths, stars/sky.py, so that all four and their
# names stay in the frame through the bar; at 36 mm they would come within a degree of its top and bottom)
cut("machines",
    (3, 4, [look(0, (155, -256, 6.5), 6.0, 31.7, 34), look(BAR, (156, -255, 7), 7.0, 32.2, 35)], False))
# the drops cut every bar or two: close on the newcomers, low under the wall, the planets, the town, the crowd
cut("fixes",
    (2, 3, [look(0, (96, -250, 1.5), A_FIXES, 27, 18), look(BAR, (98, -251, 1.8), A_FIXES + 1, 27.5, 18)], False))
cut("weblate",
    (2, 4, [look(0, (112, -300, 6), A_WEBLATE - 2, 28, 60), look(2 * BAR, (116, -298, 7), A_WEBLATE + 1, 28, 62)], True),
    (5, 6, [look(0, (100, -262, 1.5), A_WEBLATE, 26, 16), look(BAR, (104, -264, 2.0), A_WEBLATE + 2, 27, 16)], False),
    (6, 7, [look(0, (140, -300, 10), A_WEBLATE + 4, 30, 75), look(BAR, (141, -299, 10.5), A_WEBLATE + 5, 30, 75)], True))
cut("1.4",
    (2, 3, [look(0, (170, -260, 6), A_2023 - 2, 27, 62), look(BAR, (171, -259, 6.5), A_2023 - 1, 27, 64)], True),
    (3, 4, [(0, (95, -215, 6), (45, 1080, 330), 30, 0), (BAR, (99, -212, 7), (45, 1080, 334), 31, 0)], False),
    (4, 5, [look(0, (172, -255, 8), A_2023 + 2, 28, 75), look(BAR, (173, -254, 8.5), A_2023 + 3, 28, 76)], True))
# (bars 3-4: close over the people back in 2026, open again since the card that counts them, stars/sky.py; aimed so
# that eight of them stand whole in it, and none is cut by its edge but a sliver of Priit Jõerüüt's disc at the right;
# bars 4-5: the newcomers, looking 1.8 degrees under the middle of them as it cuts in and .85 as it ends, so that
# burne-code, the lowest, stands whole with his name over the bottom edge from the first frame, Daniel Nylander's
# disc stays under the top, and Claude Sonnet 5's name, over the top right, stays out of it)
cut("everyone",
    (2, 3, [(0, (150, -175, 22), (196, -62, 22), 24, 0), (BAR, (158, -170, 24), (196, -62, 24), 24, 0)], False),
    (3, 4, [look(0, (150, -262, 4), 12, 38, 44), look(BAR, (152, -260, 4.5), 12, 38, 47)], False),
    (4, 5, [look(0, (230, -240, 8), A_2026, 28, 55), look(BAR, (229, -241, 8.5), A_2026 + 1, 28, 56)], (1.8, .85)))
# the app: a cut at each new capture on the screen, on its bar line, each framed so the capture reads: from the
# east and low, a medium on the new password dialog, pushing in; from the west and high, close on the menu bar and
# its menus, drifting along it; from the front, a medium on profiles, easing back as the screen goes. The screen
# stands right of the middle in all of them, the world to its left, under the capture's line (cards()), and it
# is never edge to edge: its light is not the brightest in the film (stars/screen.py)
_ab = APP_CUTS + (APP_BARS,)   # its captures after the first, bar to bar
cut("app",
    (_ab[0], _ab[1], [(0, (120.8, -276.7, 34.0), (93.9, -150, 43.1), 32, 0),
                     ((_ab[1] - _ab[0]) * BAR, (124.4, -269.4, 34.4), (94.6, -150, 43.0), 32, 0)], False),
    (_ab[1], _ab[2], [(0, (64.9, -220.7, 62.9), (77.3, -150, 60.3), 32, 0),
                     ((_ab[2] - _ab[1]) * BAR, (71.2, -226.4, 63.4), (80.6, -150, 60.7), 32, 0)], False),
    (_ab[2], _ab[3], [(0, (96.8, -283.5, 58.9), (92.2, -150, 44.9), 34, 0),
                     ((_ab[3] - _ab[2]) * BAR, (93.0, -299.5, 60.5), (90.4, -150, 44.8), 34, 0)], False))
# the party, bar by bar: wide as the lock comes and the faces bloom (0-3); close on the lock while the machines try it
# and the people open it, pushing in and tilting up to the lifted shackle (3-7), and out to the wide on the downbeat
# it swings open, from the same place, into the flash; the crowd's west wing (9-11) and its east (11-13), still
# frames at 34 mm with the whole crowd in them; close on the open lock again for the bar the song breaks on (15-16:
# it was shut and tried, now it is open and beating); and wide through the salvo, the shut and the end.
# The close frames are worked out from the lock (padlock.py): aimed at its middle, at 47 mm the lock with its shackle
# at the top of its jump (1.25 of its lift) fits the frame's height with a little to spare (at 50 it would not), and
# at 44.5 so does the open lock: its swung shackle is the top of it (the heart, 6 % up at the top of a beat, has room)
cut("party",
    (3, OPEN_BAR, [look(0, (118, -300, 30), 0, 33.9, 40), look((OPEN_BAR - 3) * BAR, (118, -296, 31), 0, 35.9, 47)], False),
    (OPEN_BAR + 2, OPEN_BAR + 4, [look(0, (118, -300, 30), -30, 30, 34), look(2 * BAR, (118, -300, 30), -30, 30, 34)], False),
    (OPEN_BAR + 4, OPEN_BAR + 6, [look(0, (118, -300, 30), 30, 30, 34), look(2 * BAR, (118, -300, 30), 30, 30, 34)], False),
    (OPEN_BAR + 8, OPEN_BAR + 9, [look(0, (118, -300, 30), 0, 34.8, 42), look(BAR, (118, -298, 30.5), 0, 34.8, 44.5)], False))

# Per shot, the most EEVEE samples it renders with (render_shots.sh): None, or a shot left out, takes the command
# line's, and a value here only ever lowers it (a preview at 16 stays at 16). Fewer samples are the GPU's time
# saved where the noise they leave cannot be seen; changing one changes the fingerprint of the shot's frames
# (they render again). Measured against 48 (renders/eff_samples, 30 Nov): no difference seen in stills, zoomed in
# or at phone size (PSNR 49 or more); in motion only the star dust of the slow sky shots twinkles a little more
# (wait: 0.80 % of pixels changing by more than 4 levels at 48, 1.23 % at 32). So 32 everywhere, and 24 where the
# picture moves fast and the GPU works longest (the app, the party): about 3.1 h of a full render saved.
SAMPLES = {sh["name"]: 32 for sh in SHOTS} | {"app": 24, "party": 24}
for _sh in SHOTS:
    _sh["samples"] = SAMPLES[_sh["name"]]

STARTS = []
for _sh in SHOTS:
    STARTS.append(STARTS[-1] + SHOTS[len(STARTS) - 1]["dur"] if STARTS else 0.0)
FILM_SECONDS = STARTS[-1] + SHOTS[-1]["dur"]
FILM_FRAMES = int(round(FILM_SECONDS * FPS))


def start(name):
    """The film second at which the named shot starts."""
    return STARTS[NAMED[name]]
OPEN_END = 0.0   # this cut does not run time back first
# Two releases go up over the wall before the party: a shell launched on the day the release was tagged bursts on the
# beat into its number in gold sparks, as the party's name does (stars/party.py releases(), audio.py): (what it
# draws, its day, the film second it bursts, (az, el) where). 1.0 on the third beat of early's third bar, a bar after
# Windows' welcome, in the empty sky west of the faces, over the card that names it; 1.4 on the cut back to the wide
# for the shot's last bar, in the sky east of everyone, where no one has come yet (its shell goes up on the day,
# unseen behind the close-up on the newcomers)
RELEASES = [("1.0", "2015-08-01", start("early") + 2 * BAR + 2 * BEAT, (-55.0, 28.0)),   # f301
            ("1.4", "2023-09-17", start("1.4") + 5 * BAR, (55.0, 35.0))]               # f1441


def _hermite(ts, vs, t, glide=False):
    """The camera's path through its keys: a smooth curve that eases from rest at the first key and to rest at the
    last; with glide, it is already moving at the first and still moving at the last (as fast as to the next key)."""
    n = len(ts)
    i = min(max(bisect.bisect_right(ts, t) - 1, 0), n - 2)
    t0, t1 = ts[i], ts[i + 1]
    u = min(max((t - t0) / (t1 - t0), 0.0), 1.0)

    def slope(j):
        if j <= 0 or j >= n - 1:
            if not glide:
                return 0.0
            j0 = min(max(j, 0), n - 2)
            return (vs[j0 + 1] - vs[j0]) / (ts[j0 + 1] - ts[j0])
        return (vs[j + 1] - vs[j - 1]) / (ts[j + 1] - ts[j - 1])

    m0, m1 = slope(i) * (t1 - t0), slope(i + 1) * (t1 - t0)
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1
    h10 = u ** 3 - 2 * u ** 2 + u
    h01 = -2 * u ** 3 + 3 * u ** 2
    h11 = u ** 3 - u ** 2
    return h00 * vs[i] + h10 * m0 + h01 * vs[i + 1] + h11 * m1


def _pchip(xs, ys, x):
    """Monotone cubic through (xs, ys): no overshoot, so the world's clock
    never wobbles back where the keys only slow it down."""
    n = len(xs)
    if n == 2:
        u = min(max((x - xs[0]) / (xs[1] - xs[0]), 0.0), 1.0)
        return ys[0] + (ys[1] - ys[0]) * u
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0], m[-1] = d[0], d[-1]
    i = min(max(bisect.bisect_right(xs, x) - 1, 0), n - 2)
    u = min(max((x - xs[i]) / h[i], 0.0), 1.0)
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1
    h10 = u ** 3 - 2 * u ** 2 + u
    h01 = -2 * u ** 3 + 3 * u ** 2
    h11 = u ** 3 - u ** 2
    return h00 * ys[i] + h10 * h[i] * m[i] + h01 * ys[i + 1] + h11 * h[i] * m[i + 1]


def shot_index(t):
    return min(max(bisect.bisect_right(STARTS, t) - 1, 0), len(SHOTS) - 1)


def angle_at(sh, dt):
    """The cut-away shot sh is on dt seconds in, or None: from the frame on its bar line to the one before the next
    (with a microsecond's give: a frame's time a hair under its bar line would put the cut a frame late)."""
    return next((a for a in sh.get("angles", ()) if a["t0"] <= dt + 1e-6 < a["t1"]), None)


def _framings():
    """For every film frame, the first frame of the shot or cut-away it is in: the frame its cut is on."""
    out, last = [1], None   # (index 0: no frame)
    for f in range(1, FILM_FRAMES + 2):
        t = C.t_of(f)
        i = shot_index(t)
        a = angle_at(SHOTS[i], t - STARTS[i])
        key = (i, SHOTS[i].get("angles", []).index(a) if a else -1)
        out.append(f if key != last else out[-1])
        last = key
    return out


_CUT = _framings()


def cut_frame(frame):
    """The frame of the last cut at or before a (whole) film frame: the first frame of its shot or cut-away."""
    return _CUT[min(max(int(frame), 1), FILM_FRAMES + 1)]


def world_sec(t):
    """The world's second at film second t."""
    i = shot_index(t)
    sh = SHOTS[i]
    xs, ys = zip(*sh["world"])
    return _pchip(xs, ys, t - STARTS[i])


def world_frame(frame):
    """The world's frame (fractional) at a film frame."""
    return world_sec(C.t_of(frame)) * FPS + 1.0


_WS = [world_sec(C.t_of(f)) for f in range(1, FILM_FRAMES + 2)]


def calm(frame):
    """1 while the world's clock runs at up to twice its speed, 0 from six
    times on: what flashes for a moment (fireworks, shockwaves) is left out
    when time races, where it could only strobe."""
    i = min(max(int(frame), 2), FILM_FRAMES)
    speed = abs(_WS[i] - _WS[i - 2]) / 2 * FPS  # world frames per film frame
    return min(max(1 - (speed - 2) / 4, 0.0), 1.0)


def _sweep():
    """Seconds swept by what turns at its own pace (the searchlights): the
    world's clock, but never faster than the film's, and not across cuts."""
    out, s = [0.0, 0.0], 0.0
    for f in range(2, FILM_FRAMES + 2):
        s += min(max(_WS[f - 1] - _WS[f - 2], -1 / FPS), 1 / FPS)
        out.append(s)
    return out


_SWEEP = _sweep()


def film_times(w):
    """Every film second at which the world's clock passes world second w
    going forwards (a replay passes it again)."""
    out = []
    for f in range(1, len(_WS)):
        a, b = _WS[f - 1], _WS[f]
        if a < w <= b:
            out.append(C.t_of(f) + (w - a) / (b - a) / FPS)
    return out


def film(w):
    """The film second at which the story first reaches world second w,
    after the opening has run time back."""
    times = [t for t in film_times(w) if t >= OPEN_END]
    return times[0] if times else FILM_SECONDS


_PASSED = {}


def since(wf, frame):
    """Film seconds since the world's clock last passed world frame wf going
    forwards, at film frame frame (fractional: the shutter); None if it has
    not passed it yet. A moment of the world (the sun eating a class) plays
    out from there on the film's clock, so it is seen whole however fast the
    world's clock runs, and never strobes."""
    if wf not in _PASSED:
        _PASSED[wf] = film_times((wf - 1.0) / FPS)
    t = C.t_of(frame)
    # (the passes are found between whole frames: a step of the shutter just before one may see the world past wf)
    past = [x for x in _PASSED[wf] if x <= t + 1 / FPS]
    return max(t - past[-1], 0.0) if past else None


_LATER = {}
_TAKEN = set()


def greets(w, who):
    """The film second at which someone who arrives at world second w says who they are: on the first free
    eighth note once the story reaches them (into the next shot, if it is near a cut), or, if that shot does
    not show the sky, early in the next shot that does, one after the other. who is any key for the person: asked again, it gets the same answer."""
    if who in _LATER:
        return _LATER[who]
    t = 0.0 if w <= world_sec(0.0) else film(w)   # there before the story starts: at its start
    i = shot_index(t + 0.5)
    if not SHOTS[i]["opts"].get("sky"):
        nxt = next((j for j in range(i + 1, len(SHOTS)) if SHOTS[j]["opts"].get("sky")), None)
        if nxt is not None:
            t = STARTS[nxt] + 0.5
    t = on_grid(t)
    while round(t / (BEAT / 2)) in _TAKEN:   # two on the same day: one after the other
        t += BEAT / 2
    _TAKEN.add(round(t / (BEAT / 2)))
    _LATER[who] = t
    return t


def again(t, who):
    """The film second at which someone already in the sky opens again (stars/sky.py, who came back in 2026): the
    first free eighth note at or after film second t, as greets() gives it; asked again, the same answer. Ask
    after everyone's greeting, so no one's eighth note moves."""
    if who in _LATER:
        return _LATER[who]
    t = on_grid(t)
    while round(t / (BEAT / 2)) in _TAKEN:
        t += BEAT / 2
    _TAKEN.add(round(t / (BEAT / 2)))
    _LATER[who] = t
    return t


RISE = 8        # film frames a greeting takes to open: full on its bell, the commit's beat
GLIMMER = 40    # film frames (a bar): the least a lurker from a first contact lurks, and a glimmer's most
LURK_MAX = 240  # and the most (six bars): who first came five years before their first commit
LURK_DAYS = (3.0, 1826.0)   # a contact this many days before the first commit lurks GLIMMER .. LURK_MAX (on a log)
SHORTEST = 12   # a glimmer squeezed shorter than this by the crowd is none: the star only kindles
LURK_CROWD = 6  # no more than six lurk at once: who came long before get the room first, glimmers what is left
KINDLE = 6      # film frames the star takes to light, before its face opens


def opening(apex):
    """(open, rise): the film frame a greeting full on apex starts to open, and over how many frames, never across
    a cut. On a cut on the bell it opens in one frame: nothing on the frame before the cut, full on the cut."""
    o = max(apex - RISE, cut_frame(apex))
    return (o if o < apex else apex - 1), max(apex - o, 1)


def apex_of(w, who):
    """The film frame (whole) of the bell of someone who arrives at world second w: their greeting is full on it."""
    return int(round(greets(w, who) * FPS)) + 1


def lead_of(days):
    """How long (film frames) one whose first contact on GitHub came days before their first commit lurks: a bar
    for a few days (the pull request of that commit), six bars for five years, on a log between; None under a few
    days, who only glimmer."""
    d0, d1 = LURK_DAYS
    if days < d0:
        return None
    k = min(math.log(days / d0) / math.log(d1 / d0), 1.0)
    return int(round(GLIMMER + (LURK_MAX - GLIMMER) * k))


_LURKS = None


def lurks():
    """{who: (lurk, open, apex, contact)} in film frames for everyone in FOLK (by name) and every donor (by key):
    apex is their bell (greets()), open where their face starts to open (opening()), lurk where their faint star
    starts, or None (it only kindles). Who first came on GitHub (stars/first_contact.json) days before their first
    commit lurks lead_of(days) before the kindle, the longest first; then the donors who did not ask, and then the
    rest, glimmer a bar, or what the crowd leaves of it: no more than LURK_CROWD lurk (lurk to open) on any frame. contact is the
    unix time of the first contact they lurk from, or None (who only glimmer, a contact of a few days included)."""
    global _LURKS
    if _LURKS is not None:
        return _LURKS
    from stars.people import first_contacts
    contacts = first_contacts(FOLK)
    who = []   # (key, apex, open, contact, days)
    for p in FOLK:   # in FOLK order, then the donors: the order sky, audio and follow greet them in
        apex = apex_of(C.t_of(C.frame_of_date(p["first"])), p["name"])
        c = contacts.get(p["key"])
        who.append((p["name"], apex, opening(apex)[0], c, (p["first"] - c) / 86400 if c is not None else None))
    for d in DONORS:   # (one who asked has their pale star: no glimmer of their own)
        apex = apex_of(C.t_of(C.frame_of_date(d["since"])), d["key"])
        who.append((d["key"], apex, opening(apex)[0], None, None if d["key"] in PLACES else "asked"))
    count = {}

    def room(s, o):
        return all(count.get(f, 0) < LURK_CROWD for f in range(s, o))

    def take(s, o):
        for f in range(s, o):
            count[f] = count.get(f, 0) + 1

    out = {}
    leads = [(lead_of(w[4]) if isinstance(w[4], float) else None, w) for w in who]
    longs = sorted((x for x in leads if x[0]), key=lambda x: -x[0])
    # first everyone's floor, the bar before their kindle (a long lurker's later room taken by others would
    # otherwise squeeze a short one under it); only where six floors already wait is a floor cut, from its start
    floor = {}
    for lead, (key, apex, o, c, days) in longs:
        f0 = max(o - KINDLE - GLIMMER, 1)
        while f0 < o and not room(f0, o):
            f0 += 1
        take(f0, o)
        floor[key] = f0
    # then the rest of their lead, back from their floor, the longest first
    for lead, (key, apex, o, c, days) in longs:
        s = min(max(o - KINDLE - lead, 1), floor[key])
        while not room(s, floor[key]):   # (the longest have the room first)
            s += 1
        take(s, floor[key])
        out[key] = (s, o, apex, c)
    # then the glimmers: the donors' gold first (few, and a kind of their own), then everyone else in turn
    for lead, (key, apex, o, c, days) in sorted(leads, key=lambda x: not x[1][0].startswith("$")):
        if lead or days == "asked":
            out.setdefault(key, (None, o, apex, None))
            continue
        s = max(o - KINDLE - GLIMMER, 1)
        while s < o - KINDLE - SHORTEST and not room(s, o):
            s += 1
        if room(s, o) and o - KINDLE - s >= SHORTEST:
            take(s, o)
            out[key] = (s, o, apex, None)
        else:
            out[key] = (None, o, apex, None)
    _LURKS = out
    return out


def meets(w):
    """The film second at which a machine that first commits at world second w shows up: on a sixteenth."""
    return on_grid(film(w), 4)


def _track(space, keys, idx, t, frame, start, glide=False):
    """One of camera (idx 1) or target (idx 2), in world metres, at film
    second t into the shot and the world's frame (glide: _hermite)."""
    ts = [k[0] for k in keys]
    p = []
    for a in range(3):
        vals = []
        for k in keys:
            v = k[idx][a]
            if space == "canyon" and a == 0:
                # x relative to the cursor at that key, so the move keeps
                # pace with the front however fast time runs
                if isinstance(v, str):
                    v = float(v[1:])
                else:
                    v -= CANYON.cursor_x(world_sec(start + k[0]) * FPS + 1)
            vals.append(v)
        p.append(_hermite(ts, vals, t, glide))
    if space == "world":
        return tuple(p)
    if space == "canyon":
        p[0] += CANYON.cursor_x(frame)
        return from_canyon(p)
    if space == "city":
        return from_city(p)
    if space == "planets":
        return from_planets(p)
    if space.startswith("follow:"):
        return from_follow(space[7:], p, frame)
    if space.startswith("under:"):
        at = from_planets(PLANETS.place(space[6:], frame))
        sx, sy = PLANETS_AT[0] - at[0], PLANETS_AT[1] - at[1]
        d = math.hypot(sx, sy) or 1.0
        sx, sy = sx / d, sy / d
        return (at[0] + p[0] * sx - p[1] * sy, at[1] + p[0] * sy + p[1] * sx, at[2] + p[2])
    raise ValueError(space)


def _hand(t, amp, seed):
    """A slow drift, as from a hand-held camera: a few incommensurate sines."""
    if not amp:
        return (0.0, 0.0, 0.0)
    return tuple(amp * sum(math.sin(t * f + seed * 1.7 + a * 2.3 + f * 4.1) / (1 + j)
                           for j, f in enumerate((0.37, 0.71, 1.31)))
                 for a in range(3))


_BEATS = None


def framed(t):
    """A time within a hundredth of a frame of a frame's own is that frame's, exactly: beats.json keeps four decimals,
    and 31.6667 s, a hair after f761's 31.66666 s, would be seen a frame late (_since). An open hat half a frame off
    stays where it is."""
    k = round(t * FPS)
    return k / FPS if abs(t * FPS - k) < .01 else t


def beats():
    """What the song plays that the picture dances to (audio.py writes beats.json): kicks, open hats, the drops'
    hits and the lasers, in film seconds. Empty if the song has not been made yet."""
    global _BEATS
    if _BEATS is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "beats.json")
        b = json.load(open(path)) if os.path.exists(path) else {"kick": [], "hat": [], "hit": [], "laser": []}
        for k in ("kick", "hat", "hit", "pump", "pump_hat"):
            b[k] = [framed(t) for t in b.get(k, [])]
        b["laser"] = [[framed(t), pan] for t, pan in b["laser"]]
        b["laser_t"] = [t for t, _ in b["laser"]]
        _BEATS = b
    return _BEATS


def _since(times, t):
    """Seconds since the last of times at or before t, and which one it was."""
    i = bisect.bisect_right(times, t + 1e-6) - 1
    return (t - times[i], i) if i >= 0 else (1e9, -1)


def hat_since(t):
    """Seconds since the last open hat at or before t, and a count of them: the song's hats ("hat"), and the breath's
    ("pump_hat", the last drop's build bar), which count on from the hat before them, so a hat after the breath has
    the count it always had."""
    B = beats()
    age, n = _since(B["hat"], t)
    age2, j = _since(B["pump_hat"], t)
    if age2 < age:
        return age2, n + 1 + j - bisect.bisect_right(B["pump_hat"], t - age + 1e-6)
    return age, n


def dance_at(i, dt):
    """How much shot i dances dt seconds in: a number, or (seconds, level) steps."""
    d = SHOTS[i]["opts"].get("dance", 0.0)
    if isinstance(d, (int, float)):
        return float(d)
    return max([lv for t0, lv in d if t0 <= dt] or [0.0])


_SWAY = None


def _sway():
    """Seconds of sweep the beat adds, every film frame: on each kick, as much as the shot dances, the
    searchlights and the satellites swing a step further."""
    global _SWAY
    if _SWAY is None:
        out = [0.0] * (FILM_FRAMES + 2)
        for tk in beats()["kick"]:
            i = shot_index(tk + 1e-4)
            d = dance_at(i, tk - STARTS[i]) * .6
            if d <= 0:
                continue
            f0 = max(int(tk * FPS) + 1, 1)
            for f in range(f0, FILM_FRAMES + 2):
                u = min(max((C.t_of(f) - tk) / .2, 0.0), 1.0)
                out[f] += d * u * u * (3 - 2 * u)
                if u >= 1.0:
                    for g in range(f + 1, FILM_FRAMES + 2):
                        out[g] += d
                    break
        _SWAY = out
    return _SWAY


_GREETED = None


def follow(t, fallback):
    """Where to look to see whoever is arriving at film second t: the middle of their stars, leaning on
    fallback when nobody is."""
    global _GREETED
    if _GREETED is None:
        _GREETED = [(greets(C.t_of(C.frame_of_date(p["first"])), p["name"]), dome(*home(r, p["name"])))
                    for r, p in enumerate(FOLK)]
    w0 = .35
    acc = [v * w0 for v in fallback]
    for g, pt in _GREETED:
        w = math.exp(-((t - g - .6) / 1.0) ** 2)
        if w > 1e-3:
            w0 += w
            acc = [acc[k] + w * pt[k] for k in range(3)]
    return tuple(v / w0 for v in acc)


def _under(cam, tgt, deg):
    """The target tgt seen from cam, turned deg degrees down (as far from cam, the same way round)."""
    d = [tgt[k] - cam[k] for k in range(3)]
    flat, far = math.hypot(d[0], d[1]), math.sqrt(sum(v * v for v in d))
    el = math.atan2(d[2], flat) - math.radians(deg)
    k = far * math.cos(el) / max(flat, 1e-9)
    return (cam[0] + d[0] * k, cam[1] + d[1] * k, cam[2] + far * math.sin(el))


def camera(frame):
    """{cam, tgt, lens, fstop, exposure, labels, roll, shot, world, beat} at a film frame; world is the world's
    (fractional) frame to show, beat what the picture dances to."""
    t = C.t_of(frame)
    i = shot_index(t)
    sh = SHOTS[i]
    space, keys, opts = sh["space"], sh["keys"], sh["opts"]
    dt = t - STARTS[i]
    wf = world_frame(frame)
    ts = [k[0] for k in keys]
    cam = _track(space, keys, 1, dt, wf, STARTS[i])
    tgt = _track(space, keys, 2, dt, wf, STARTS[i])
    lens = _hermite(ts, [k[3] for k in keys], dt)
    fstop = _hermite(ts, [k[4] for k in keys], dt)
    # a cut-away: its own camera, the shot's clock (angle_at)
    angle = angle_at(sh, dt)
    if angle:
        lt, ak = dt - angle["t0"], angle["keys"]
        ats = [k[0] for k in ak]
        g = angle["glide"]
        cam = _track("world", ak, 1, lt, wf, STARTS[i] + angle["t0"], g)
        tgt = _track("world", ak, 2, lt, wf, STARTS[i] + angle["t0"], g)
        if angle["follow"]:
            tgt = follow(t, tgt)
            if angle["follow"] is not True:   # and looks a little under them
                tgt = _under(cam, tgt, _hermite(ats, list(angle["follow"]), lt, g))
        lens = _hermite(ats, [k[3] for k in ak], lt, g)
        fstop = _hermite(ats, [k[4] for k in ak], lt, g)
    h = opts.get("hand", 0.0) * (CANYON_SCALE if space == "canyon" else 1.0)
    hc, ht = _hand(t, h, i), _hand(t, h * 0.6, i + 9)
    # the beat: a flash and a push in on every kick, a bigger one on a drop's hit, as much as the shot dances; a shot
    # whose people dance themselves (pump 0: the party) does without the push on the kick, which smears the frame
    d = dance_at(i, dt)
    B = beats()
    kick_age = _since(B["kick"], t)[0]
    pump_age = _since(B["pump"], t)[0]   # the breath's kicks on two and four: softer, and the sweep does not step on them
    kick = max(math.exp(-kick_age / .09), .6 * math.exp(-pump_age / .09))
    hat_age, hat_n = hat_since(t)
    hit = math.exp(-_since(B["hit"], t)[0] / .25)
    lasers = [(t - lt_, pan, j) for j, (lt_, pan) in enumerate(B["laser"]) if -1e-6 <= t - lt_ < .35]
    f = min(max(int(frame), 1), FILM_FRAMES + 1)
    return {
        "cam": tuple(cam[a] + hc[a] for a in range(3)),
        "tgt": tuple(tgt[a] + ht[a] for a in range(3)),
        "lens": lens * (1 + d * (.008 * kick * opts.get("pump", 1.0) + .06 * hit)),
        "fstop": fstop,
        "exposure": opts.get("exposure", 0.0) + d * (.12 * kick + 1.0 * hit),
        "labels": opts.get("labels", 0.0),
        "roll": opts.get("roll", 0),
        "releases": opts.get("releases", True),
        "shot": i,
        "world": wf,
        "credits": dt if opts.get("credits") else -1.0,
        "screen": dt if opts.get("screen") else -1.0,
        "beat": {"dance": d, "kick": kick, "hit": hit, "hat": math.exp(-hat_age / .07), "hat_n": hat_n, "lasers": lasers,
                 "now": bool(opts.get("now")), "swell": max(math.exp(-kick_age / .12), .6 * math.exp(-pump_age / .12))},   # (the faces': stars/sky.py)
        "calm": calm(frame),
        "card": card_at(t),
        "sweep": _SWEEP[f] + _sway()[f],
    }


def middles():
    """The middle film frame of every shot: a storyboard."""
    return [C.frame_at(STARTS[i] + sh["dur"] / 2) for i, sh in enumerate(SHOTS)]


# ---------------------------------------------------------------- titles

# every era its own light: the night's floor, a glow along the horizon (its colour and how strong), an aurora
MOODS = {
    "first":    ((.006, .010, .026), (.55, .20, .07), 1.0, 0.0),   # dusk: the sun just down in the west
    "early":    ((.006, .010, .028), (.35, .10, .22), .7, 0.0),    # violet, the light going
    "builders": ((.007, .008, .032), (.10, .05, .30), .6, 0.0),    # indigo night
    "fixes":    ((.005, .012, .024), (.03, .20, .22), .55, 0.0),   # teal, strangers no more
    "weblate":  ((.004, .012, .022), (.04, .25, .14), .45, 1.0),   # the languages: an aurora
    "wait":     ((.011, .012, .016), (.08, .09, .11), .7, 0.0),    # cold and grey, the long wait
    "1.4":      ((.008, .008, .022), (.55, .12, .20), .9, 0.0),    # warm again: v1.4.0
    "stay":     ((.005, .011, .022), (.05, .16, .24), .5, 0.0),    # still here
    "machines": ((.004, .012, .026), (.03, .28, .42), .8, 0.0),    # cold machine cyan
    "everyone": ((.008, .008, .022), (.60, .20, .06), 1.0, .35),   # the eruption's orange, the aurora back
    "app":      ((.006, .008, .020), (.12, .09, .12), .4, 0.0),    # the screen's the light
    "party":    ((.006, .012, .040), (.40, .10, .32), .85, 0.0),   # pink
}
# and the party's dawn: from the downbeat the lock opens on to the one it shuts, the horizon warms from pink to rose,
# and stays; the night and the zenith as they were, for the stars, the gold and the fireworks. Held to about three
# times the pink's light along the horizon and no more: there the end title's small lines (cards()) keep 7:1 and
# the names over it 5:1 (worked out through AgX from the v7 frames, not yet seen in a render)
DAWN = ((.006, .012, .040), (1.0, .28, .30), .85, 0.0)


def mood(t):
    """The light of the era at film second t: {night, horizon, glow, aurora}; a cut takes a beat to settle."""
    i = shot_index(t)
    m = MOODS[SHOTS[i]["name"]]
    k = min((t - STARTS[i]) / BEAT, 1.0) if i else 1.0
    if k < 1:
        p = MOODS[SHOTS[i - 1]["name"]]
        k = k * k * (3 - 2 * k)
        m = tuple(tuple(a + (b - a) * k for a, b in zip(x, y)) if isinstance(x, tuple) else x + (y - x) * k
                  for x, y in zip(p, m))
    if SHOTS[i]["name"] == "party":   # the dawn the opened lock lets in
        u = min(max((t - STARTS[i] - OPEN_BAR * BAR) / ((SHUT_BAR - OPEN_BAR) * BAR), 0.0), 1.0)
        u = u * u * (3 - 2 * u)
        m = tuple(tuple(a + (b - a) * u for a, b in zip(x, y)) if isinstance(x, tuple) else x + (y - x) * u
                  for x, y in zip(m, DAWN))
    return {"night": m[0], "horizon": m[1], "glow": m[2], "aurora": m[3]}


# CVE-2017-18021: before 1.2.1 the password generator QtPass had built in could make predictable passwords.
# Jason A. Donenfeld (zx2c4, who made pass) reported it on 22 December 2017 (#338), it was fixed on 2 January
# 2018 with his help (#342), released in 1.2.1 on the 4th. The film shows it in a few frames, on the beat of the fix
CVE = {"id": "CVE-2017-18021", "by": "zx2c4", "fixed": "1.2.1", "fix": "2018-01-02",
       "what": "predictable passwords"}


def cve_at():
    """The film second the fix lands: on the beat."""
    return round(film(C.t_of(C.frame_of_date(C.ts(CVE["fix"])))) / BEAT) * BEAT


def glitch(t):
    """0..1: how far the sky has fallen into a lattice at film second t (the passwords were predictable): it snaps
    in at once, holds a beat, and the fix scatters it back over half a beat."""
    t0 = cve_at()
    if t < t0 - 1 / FPS or t > t0 + 1.5 * BEAT:
        return 0.0
    if t < t0 + BEAT:
        return min(max((t - t0 + 1 / FPS) * FPS / 2, 0.0), 1.0)
    u = (t - t0 - BEAT) / (.5 * BEAT)
    return 1 - u * u * (3 - 2 * u)


def stats():
    """The numbers the titles quote, from the data sets."""
    import json
    import os
    from datetime import datetime

    year = lambda u: datetime.fromtimestamp(u).year
    between = lambda u, d0, d1: C.ts(d0) <= u < C.ts(d1)
    # the titles count people, not stars: two accounts of one person are one (stars/people.py's SAME)
    one = {}
    for p in FOLK:
        q = one.setdefault(p["person"], {"first": p["first"], "times": []})
        q["first"] = min(q["first"], p["first"])
        q["times"] = sorted(q["times"] + p["times"])
    FOLK_ = sorted(one.values(), key=lambda p: p["first"])
    joined = lambda d0, d1: sum(1 for p in FOLK_ if between(p["first"], d0, d1))
    machines = json.load(open(os.path.join(ROOT, "stars", "machines.json")))
    added = json.load(open(os.path.join(ROOT, "stars", "languages.json")))["_added"]
    marked = {u for m in machines.values() for u in m["commits"] if year(u) == 2026}
    founder = FOLK_[0]
    since = [p for p in FOLK_ if between(p["first"], "2019-01-01", "2026-01-01")]
    busy = {y: sum(1 for p in FOLK_ if year(p["first"]) == y) for y in range(2014, 2027)}
    st = dict(CANYON.STATS)
    st.update({
        "people": len(FOLK_),
        "evening": sum(1 for p in FOLK_[1:] if p["first"] < C.ts("2014-08-01")),
        "early": joined("2014-08-01", "2016-01-01"), "builders": joined("2016-01-01", "2019-01-01"),
        "fixes": joined("2019-01-01", "2019-10-20"), "weblate": joined("2019-10-20", "2021-01-01"),
        "weblate_languages": sum(1 for u in added.values() if between(u, "2019-10-20", "2021-01-01")),
        "wait": joined("2021-01-01", "2023-01-01"),
        "founder_wait": sum(1 for u in founder["times"] if between(u, "2021-01-01", "2023-01-01")),
        "in_2023": busy[2023], "busiest": max(busy, key=busy.get) == 2023,
        "stay": joined("2024-01-01", "2026-01-01"), "since": len(since),
        "still": sum(1 for p in since if any(year(u) == 2026 for u in p["times"])),
        "new_2026": busy[2026], "active_2026": sum(1 for p in FOLK_ if any(year(u) == 2026 for u in p["times"])),
        "machines": len(machines),
        "asked": len(json.load(open(os.path.join(ROOT, "stars", "reporters.json"), encoding="utf-8"))),
        "machines_2026": sum(1 for m in machines.values() if year(m["times"][0]) == 2026),
        "machine_commits_2026": len(marked),
    })
    st["back_2026"] = st["active_2026"] - st["new_2026"]
    st["evening_who"] = ("the first collaborator" if st["evening"] == 1 else
                         f"{['two', 'three', 'four'][st['evening'] - 2] if st['evening'] <= 4 else st['evening']} more people")
    assert st["busiest"], "the 2023 card says no other year brought more newcomers"
    return st


CHAPTERS = {   # the chapter card of every shot of the people: (big line, small line), filled from stats(); a newline
    # in the small line starts a second one, and each line is short enough to stand clear of the names
    "first": ("30 July 2014", "the first commit\nthe next evening, {evening_who}"),
    "early": ("2014 – 2015", "{early} more people\nv1.0.0 a year in"),
    "builders": ("2016 – 2018", "{builders} more people"),
    "fixes": ("2019", "{fixes} new faces,\neach with a fix"),
    "weblate": ("2019 – 2020", "Weblate opens\n{weblate} people, {weblate_languages} new languages"),
    "wait": ("2021 – 2022", "{founder_wait} commits from its founder in two years\n{wait} newcomers"),
    "1.4": ("2023", "v1.4.0 at last\na record {in_2023} newcomers"),   # (the record: stats() asserts it)
    "stay": ("2024 – 2025", "{stay} more\n{still} of the {since} since 2019 are still here"),
    "machines": ("2026", "{machines_2026} machines arrive, and now they write"),
    "everyone": ("2026", "{active_2026} people, {back_2026} of them back\n{commits_2026:,} commits"),
}
APP_LINES = ("First-run\nwizard", "New password\ndialog", "Menu bar", "Profiles")   # the app's captures, in turn
READ = 3.0   # words a second: a card is up for as long as it takes to read it


def words(*lines):
    """How many words a card asks to be read (a '·' or a '–' between two is not one)."""
    return sum(1 for line in lines for w in line.split() if w not in ("·", "–"))


def framed_at(t):
    """Film second t on its frame: a card comes and goes with the picture's frames."""
    return round(t * FPS) / FPS


def next_cut(t):
    """The film second of the first cut after film second t: inside its shot, or the next shot's start."""
    f = C.frame_at(t) + 1
    while f <= FILM_FRAMES and _CUT[f] != f:
        f += 1
    return C.t_of(f)


def chapter(t0, big, small, layout, until=0.0):
    """One card from film second t0: (start, end, layout, big line, small line, fade in, fade out). It comes in
    over a beat and stays as long as it takes to read at READ words a second, two bars at least, then goes over a
    beat; a release that bursts in the shot (RELEASES) holds it to until, a bar past the burst, so the card names
    the number while it hangs in the sky. When that would run to within a beat of the next cut it ends on the cut
    instead, at once, with the picture: no card lies across a cut, half faded, over the close faces of the next
    angle."""
    cut = next_cut(t0)
    end = max(t0 + max(BEAT + words(big, small) / READ + BEAT, 2 * BAR), until)
    if end > cut - BEAT:
        return (framed_at(t0), cut, layout, big, small, BEAT, 0.0)
    return (framed_at(t0), framed_at(end), layout, big, small, BEAT, BEAT)


def cards():
    """(start, end, layout, big line, small line, fade in, fade out), in film seconds: the name on the first frame,
    a chapter for every shot of the people, one line per capture of the app, the CVE, and the name at the end of
    the party. Layouts (cards.py): "low" (the name in the lower third), "lower" (top left), "foot" (bottom left),
    "alert" and "aside" (the CVE and what it was, top right), "end" (the name, the site and the counts); a newline
    in a line starts another. A fade of 0 is none: the card is there, or gone, at once."""
    s = stats()
    out = []
    # what the film is, on its first frame (the chat's thumbnail): no fade in, so it stands on the black the
    # picture comes up out of; it leaves on the second bar line, and the date comes after it
    out.append((0.0, 2 * BAR, "low", "QtPass 2.0", "a password manager, and the {people} people who made it"
                .format(**s), 0.0, 0.9))
    for name, (big, small) in CHAPTERS.items():
        i = NAMED[name]
        # over a sky full of names the chapter stands at the foot of the frame, on the dark plain, from the cut
        # (the first shot's: after the name) to the shot's first cut inside it: then the people have the screen
        t0 = 2 * BAR + 0.4 if name == "first" else STARTS[i]
        until = max((b + BAR for _, _, b, _ in RELEASES if STARTS[i] <= b < STARTS[i] + SHOTS[i]["dur"]), default=0.0)
        out.append(chapter(t0, big.format(**s), small.format(**s), "foot" if SHOTS[i]["opts"].get("sky") else "lower",
                           until))
    app = start("app")   # what it all made: one line per capture on the screen, top left on the world, cut to cut
    out += [chapter(app + a * BAR, line, "QtPass 2.0" if a == 0 else "", "lower")
            for a, line in zip((0,) + APP_CUTS, APP_LINES)]
    last = out[-1]   # the last capture's goes as the screen does, into the party
    out[-1] = last[:6] + (BEAT,)
    t0 = cve_at()   # the CVE, red, top right, for as long as the sky is a lattice and a little after; what it was
    out.append((t0, framed_at(t0 + .75 * BAR), "alert", CVE["id"], "", 0.04, 0.2))   # (comes and goes in frames)
    out.append((t0, framed_at(t0 + 1.75 * BAR), "aside", "",   # under it, a bar longer: his face stays clear
                f"{CVE['what']}\nreported by {CVE['by']}\nfixed in {CVE['fixed']}", 0.04, BEAT))
    party = start("party")   # the name, two bars after the shut, as the bells ring the chord once more; the site on
    # a line of its own, then who made it; it stays to the end, standing on black after the picture's fade (finish.sh)
    out.append((framed_at(party + TITLE_BAR * BAR), FILM_SECONDS, "end", "QtPass 2.0",
                f"qtpass.org\n{s['people']} people · {s['asked']} more who opened an issue · {s['locales']} locales",
                0.9, 0.6))
    return sorted(out)


_CARDS = None


def card_at(t):
    """(0..1, right edge): how much of a chapter card (top left) is on screen
    at film second t, and how far right it reaches (-1 the frame's left
    edge, 1 its right); the planets' names keep out of its corner."""
    global _CARDS
    if _CARDS is None:
        # widths as cards.py sets them: Lato at 6.5 % and 5.5 % of the frame's height, the longest line of each
        wide = lambda text, k: max((k * len(line) for line in text.split("\n")), default=0.0)
        _CARDS = [(c[0], c[1], c[5], c[6], 2 * (0.06 + max(wide(c[3], 0.0185), wide(c[4], 0.0155))) - 1)
                  for c in cards() if c[2] == "lower"]

    def up(a, b, fin, fout):
        if not a <= t < b:
            return 0.0
        return min((t - a) / fin if fin else 1.0, (b - t) / fout if fout else 1.0, 1.0)
    return max([(up(a, b, fin, fout), x) for a, b, fin, fout, x in _CARDS], default=(0.0, -1.0))


_FEET = None


def foot_card_at(t):
    """(0..1, (left, right, bottom, top)): how much of a chapter's foot card (bottom left) is on screen at film
    second t, and the box its lines and their shade cover, in the frame's -1..1 (left to right, bottom to top); the
    skyline's logos dim under it (stars/sky.py update_distros)."""
    global _FEET
    if _FEET is None:
        # as cards.py sets them: from 6 % of the width and 74 % of the height down, the year in Lato Light at 8 % of
        # the height, a line 1.08 of it, the small lines in Lato at 5.5 %, 1.25 apart and a little in; each line
        # as wide as cards.py draws it (measured in the same fonts at the same sizes and tracking, on a frame of
        # 2160 lines), and the shade round the glyphs, 3.5 % of the height. (The box is the English card's: a
        # translated one, CARDS_LANG, is laid on later and may run a little wider.)
        import cards as CARDS
        from PIL import Image, ImageDraw, ImageFont
        w, h = 4320, 2160
        draw = ImageDraw.Draw(Image.new("L", (1, 1)))
        bsize, ssize = int(h * .08), int(h * .055)
        bf, sf = ImageFont.truetype(CARDS.BIG_FACE, bsize), ImageFont.truetype(CARDS.SMALL_FACE, ssize)
        lines = lambda text: [line for line in text.split("\n") if line]
        _FEET = []
        for c in cards():
            if c[2] != "foot":
                continue
            big, small = lines(c[3]), lines(c[4])
            ink = max([CARDS.width_of(draw, x, bf, bsize * .02) for x in big]
                      + [int(bsize * .04) + CARDS.width_of(draw, x, sf, ssize * .1) for x in small])
            right = .06 + ink / w + .0175   # (the shade)
            bottom = min(.74 + .08 * 1.08 * len(big) + .055 * 1.25 * len(small) + .035, 1.0)
            _FEET.append((c[0], c[1], c[5], c[6], (2 * (.06 - .0175) - 1, 2 * right - 1,
                                                   1 - 2 * bottom, 1 - 2 * (.74 - .035))))

    def up(a, b, fin, fout):
        if not a <= t < b:
            return 0.0
        return min((t - a) / fin if fin else 1.0, (b - t) / fout if fout else 1.0, 1.0)
    return max([(up(a, b, fin, fout), box) for a, b, fin, fout, box in _FEET], default=(0.0, (0.0, 0.0, 0.0, 0.0)))
