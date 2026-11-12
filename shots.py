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
import math

import clock as C
from canyon import timeline as CANYON
from planets import timeline as PLANETS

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
FIRST_COMMIT_FLARE = C.frame_at(8.0)  # a world frame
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
# Time in the film is not the world's time. Every shot says which stretch
# of the world's clock it shows, and how fast: linear(w0, w1, ...) plays
# world seconds w0 to w1 at their own speed (camera keys in world
# seconds); timed(duration, [(film s into the shot, world s)], ...) can
# run the world's clock backwards, replay it or all but stop it (camera
# keys in film seconds into the shot).

def linear(w0, w1, space, keys, opts=None):
    return {"dur": w1 - w0, "world": [(0.0, w0), (w1 - w0, w1)], "space": space,
            "keys": [(k[0] - w0, *k[1:]) for k in keys], "opts": opts or {}}


def timed(dur, world, space, keys, opts=None):
    return {"dur": dur, "world": world, "space": space, "keys": keys,
            "opts": opts or {}}


PEAK = C.CLIMAX  # the world's second of the peak: 22 September 2026, about 02:54


def aim(cam, az, el):
    """A target a kilometre from cam, az degrees east of north and el degrees up: for shots of the sky."""
    a, e = math.radians(az), math.radians(el)
    return (cam[0] + 1000 * math.sin(a) * math.cos(e), cam[1] + 1000 * math.cos(a) * math.cos(e),
            cam[2] + 1000 * math.sin(e))


# The 2.0 film: who made it. The first part runs on the people's clock: the years go by as fast as
# people arrive, so every newcomer has a moment and the quiet years are a full, still sky. Then 2026
# and its machines, what all of it made, and the lock that only the people open.
SHOTS = [
    # 30 July 2014: the first commit, a flare at the foot of the bare wall (world 8.0 s)
    timed(4.5, [(0.0, 6.8), (4.5, 10.0)], "canyon", [
        (0.0, ("c-0.75", -0.85, 0.09), ("c+0.1", -0.15, 0.05), 40, 1.4),
        (4.5, ("c-1.1", -1.05, 0.14), ("c+0.0", -0.1, 0.08), 38, 1.4)],
     {"exposure": -0.4, "hand": 0.004}),
    # 2014 - 2015: the first stars over the west end of the wall, the first layers under them
    timed(6.0, [(0.0, 10.0), (6.0, 26.0)], "world", [
        (0.0, (40, -120, 4), aim((40, -120, 4), -12, 23), 17, 0),
        (6.0, (52, -138, 7), aim((52, -138, 7), -10, 23), 17, 0)],
     {"exposure": 0.4, "sky": True}),
    # 2016 - 2018: people join, a star each; the wall and the first planets under their sky
    timed(12.0, [(0.0, 26.0), (12.0, 62.0)], "world", [
        (0.0, (62, -165, 7), aim((62, -165, 7), -10, 23), 17, 0),
        (12.0, (104, -195, 14), aim((104, -195, 14), -5, 23), 17, 0)],
     {"exposure": 0.7, "sky": True}),
    # 2019 - 2025: seven quiet years in the rock, and more people than ever in the sky
    timed(15.0, [(0.0, 62.0), (15.0, 70.0)], "world", [
        (0.0, (118, -300, 26), aim((118, -300, 26), -7, 25), 19, 0),
        (15.0, (132, -300, 30), aim((132, -300, 30), 9, 25), 19, 0)],
     {"exposure": 0.7, "sky": True}),
    # 2026: the machines arrive, square and cold, and the rock catches fire
    timed(8.0, [(0.0, 70.0), (8.0, 84.0)], "world", [
        (0.0, (150, -250, 12), aim((150, -250, 12), 4, 26), 18, 0),
        (8.0, (162, -235, 16), aim((162, -235, 16), 8, 27), 18, 0)],
     {"exposure": 0.6, "sky": True}),
    # April and May: the city of tests goes up
    timed(7.0, [(0.0, 84.0), (7.0, 97.0)], "city", [
        (0.0, (-8.0, -24.0, 3.2), (6.0, -4.0, 1.6), 28, 0),
        (7.0, (-14.0, -18.0, 5.6), (2.0, 2.0, 2.6), 26, 0)],
     {"hand": 0.03}),
    # September: from the east, the town in front of the glowing rock, warm and cold streaks above
    timed(10.0, [(0.0, 101.0), (10.0, PEAK - 0.75)], "world", [
        (0.0, (278, -152, 2.5), (170, -10, 52), 21, 0),
        (10.0, (262, -170, 6), (168, -10, 60), 21, 0)],
     {"exposure": 0.6, "hand": 0.04}),
    # 22 September: on the peak's boom the whole world at once, time all but stopped
    timed(9.0, [(0.0, PEAK - 0.75), (0.75, PEAK), (1.7, PEAK + 0.7), (6.0, PEAK + 0.95),
                (7.3, PEAK + 1.8), (9.0, 121.5)], "world", [
        (0.0, (140, -250, 10), (186, -20, 46), 24, 0),
        (6.0, (172, -150, 24), (194, -48, 22), 24, 0),
        (9.0, (186, -126, 31), (198, -40, 23), 24, 0)],
     {"exposure": 0.5}),
    # today: the finished world, quiet
    timed(6.0, [(0.0, 131.0), (6.0, 134.0)], "world", [
        (0.0, (60, -330, 20), aim((60, -330, 20), 12, 25), 18, 0),
        (6.0, (100, -350, 26), aim((100, -350, 26), 8, 26), 18, 0)],
     {"exposure": 0.8, "releases": False, "quiet": True, "sky": True}),
    # what it made: QtPass 2.0 itself, on a screen over the plain
    timed(20.0, [(0.0, 134.0), (20.0, 136.0)], "world", [
        (0.0, (118, -335, 26), (115, -150, 43), 30, 0),
        (20.0, (112, -305, 30), (115, -150, 44), 30, 0)],
     {"exposure": 0.6, "releases": False, "quiet": True, "screen": True}),
    # the credits: up into the sky, where the stars are the people who made it
    timed(18.0, [(0.0, 179.9), (18.0, 179.98)], "world", [
        (0.0, (140, -290, 125), (115, 160, 104), 24, 0),
        (4.0, (130, -300, 60), (115, 1500, 900), 19, 0),
        (18.0, (118, -300, 30), (115, 1966, 1340), 17, 0)],
     {"exposure": 0.7, "credits": True}),
]

STARTS = []
for _sh in SHOTS:
    STARTS.append(STARTS[-1] + SHOTS[len(STARTS) - 1]["dur"] if STARTS else 0.0)
FILM_SECONDS = STARTS[-1] + SHOTS[-1]["dur"]
FILM_FRAMES = int(round(FILM_SECONDS * FPS))
OPEN_END = 0.0   # this cut does not run time back first


def _hermite(ts, vs, t):
    n = len(ts)
    i = min(max(bisect.bisect_right(ts, t) - 1, 0), n - 2)
    t0, t1 = ts[i], ts[i + 1]
    u = min(max((t - t0) / (t1 - t0), 0.0), 1.0)

    def slope(j):
        if j <= 0 or j >= n - 1:
            return 0.0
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


_LATER = {}


def greets(w, who):
    """The film second at which someone who arrives at world second w says who they are: when the story
    reaches it, or, if that shot does not show the sky, early in the next shot that does, one after the
    other. who is any key for the person: asked again, it gets the same answer."""
    if who in _LATER:
        return _LATER[who]
    t = 0.0 if w <= world_sec(0.0) else film(w)   # there before the story starts: at its start
    i = shot_index(t + 0.5)
    if not (SHOTS[i]["opts"].get("sky") and shot_index(t + 2.5) == i):
        nxt = next((j for j in range(i + 1, len(SHOTS)) if SHOTS[j]["opts"].get("sky")), None)
        if nxt is not None:
            n = sum(1 for v in _LATER.values() if STARTS[nxt] <= v < STARTS[nxt] + 0.5 + 60)
            queue = sum(1 for k, v in _LATER.items() if isinstance(k, tuple) and k[0] == nxt)
            t = STARTS[nxt] + 0.5 + 0.22 * queue
            _LATER[(nxt, who)] = t
    _LATER[who] = t
    return t


def _track(space, keys, idx, t, frame, start):
    """One of camera (idx 1) or target (idx 2), in world metres, at film
    second t into the shot and the world's frame."""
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
        p.append(_hermite(ts, vals, t))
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


def camera(frame):
    """{cam, tgt, lens, fstop, exposure, labels, roll, shot, world} at a film
    frame; world is the world's (fractional) frame to show."""
    t = C.t_of(frame)
    i = shot_index(t)
    sh = SHOTS[i]
    space, keys, opts = sh["space"], sh["keys"], sh["opts"]
    dt = t - STARTS[i]
    wf = world_frame(frame)
    ts = [k[0] for k in keys]
    cam = _track(space, keys, 1, dt, wf, STARTS[i])
    tgt = _track(space, keys, 2, dt, wf, STARTS[i])
    h = opts.get("hand", 0.0) * (CANYON_SCALE if space == "canyon" else 1.0)
    hc, ht = _hand(t, h, i), _hand(t, h * 0.6, i + 9)
    return {
        "cam": tuple(cam[a] + hc[a] for a in range(3)),
        "tgt": tuple(tgt[a] + ht[a] for a in range(3)),
        "lens": _hermite(ts, [k[3] for k in keys], dt),
        "fstop": _hermite(ts, [k[4] for k in keys], dt),
        "exposure": opts.get("exposure", 0.0),
        "labels": opts.get("labels", 0.0),
        "roll": opts.get("roll", 0),
        "releases": opts.get("releases", True),
        "shot": i,
        "world": wf,
        "credits": dt if opts.get("credits") else -1.0,
        "screen": dt if opts.get("screen") else -1.0,
        "calm": calm(frame),
        "card": card_at(t),
        "sweep": _SWEEP[min(max(int(frame), 1), FILM_FRAMES + 1)],
    }


def middles():
    """The middle film frame of every shot: a storyboard."""
    return [C.frame_at(STARTS[i] + sh["dur"] / 2) for i, sh in enumerate(SHOTS)]


# ---------------------------------------------------------------- titles

NUMBER = {n: w for n, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split())}


def stats():
    """The numbers the titles quote, from the three data sets."""
    from datetime import datetime

    from city import timeline as TESTS
    from planets import system as S

    def system_at(day):
        b = S.SIZES[S.sample_at(C.ts(day))]
        return len(b), sum(b.values())

    total = [(o["t"], sum(o["suites"].values())) for o in TESTS.SAMPLES]

    def tests_at(day):
        return max([n for t, n in total if t <= C.ts(day)], default=0)

    # the densest half hour of tests: what landed, and in how many minutes
    burst = max(((total[j][1] - total[i - 1][1], total[j][0] - total[i][0])
                 for i in range(1, len(total)) for j in range(i, min(i + 8, len(total)))
                 if total[j][0] - total[i][0] <= 1800), key=lambda b: b[0])
    last = TESTS.SAMPLES[-1]["suites"]
    split = [k for k in S.DONOR if datetime.fromtimestamp(S.TIMES[S.BORN[k]]).date()
             .isoformat() in ("2026-09-16", "2026-09-17")]
    q_classes, q_lines = system_at("2025-12-31")
    import json
    import os

    from stars.people import people

    year = lambda u: datetime.fromtimestamp(u).year
    folk = people()
    joined = lambda y0, y1: sum(1 for p in folk if y0 <= year(p["first"]) <= y1)
    machines = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stars", "machines.json")))
    marked = {u for m in machines.values() for u in m["commits"] if year(u) == 2026}
    st = dict(CANYON.STATS)
    st.update({
        "people": len(folk), "joined_14_15": joined(2014, 2015), "joined_16_18": joined(2016, 2018), "joined_19_25": joined(2019, 2025),
        "machines": len(machines), "machines_2026": sum(1 for m in machines.values() if year(m["times"][0]) == 2026),
        "machines_before": sum(1 for m in machines.values() if year(m["times"][0]) < 2026),
        "machine_commits_2026": len(marked), "tests_may": tests_at("2026-05-31"),
        "tests": sum(last.values()), "suites": len(last),
        "classes": len(S.SIZES[-1]), "class_lines": sum(S.SIZES[-1].values()),
        "quiet_classes": q_classes, "quiet_lines": q_lines,
        "spring_from": system_at("2026-03-01")[1], "spring_to": system_at("2026-05-31")[1],
        "split": NUMBER.get(len(split), len(split)),
        "september": tests_at("2026-09-22T21:00") - tests_at("2026-09-13T21:00"),
        "burst": burst[0], "burst_minutes": math.ceil(burst[1] / 60),
    })
    return st


def cards():
    """(start, end, layout, big line, small line), in film seconds: one chapter per shot. Layouts:
    "lower" (a chapter, top left), "foot" (the same, bottom left), "centre" and "low" (the logo and the name, mid-frame or in the
    lower half); a newline in the small line starts a second one."""
    s = stats()
    lines = [
        ("30 July 2014", "the first commit"),
        ("2014 – 2015", f"v1.0.0 · {s['joined_14_15']} people in the first two years"),
        ("2016 – 2018", f"{s['joined_16_18']} more people join"),
        ("2019 – 2025", f"seven quiet years · {s['joined_19_25']} more people"),
        ("2026", f"{s['machines_2026']} new machines, and now they write"),
        ("April – May", f"from 3 tests in February to {s['tests_may']:,}"),
        ("September", f"{s['september']:,} tests in nine days"),
        ("22 September", f"{s['burst']} tests in {s['burst_minutes']} minutes"),
        ("2026", f"{s['commits_2026']:,} commits · {s['machine_commits_2026']:,} with a machine's name on them"),
    ]
    # over a sky full of names the chapter stands at the foot of the frame, on the dark plain
    out = [(round(STARTS[i] + 0.5, 2), round(STARTS[i] + SHOTS[i]["dur"] - 0.5, 2),
            "foot" if SHOTS[i]["opts"].get("sky") else "lower", big, small)
           for i, (big, small) in enumerate(lines)]
    app = STARTS[len(lines)] + 0.6   # what it all made: one line per capture on the screen
    out += [(round(app + a + 0.3, 2), round(app + b - 0.3, 2), "lower", "QtPass 2.0", small) for a, b, small in (
        (0.0, 5.0, "the first-run wizard"), (5.0, 10.0, "the new password dialog"),
        (10.0, 14.0, "a menu bar"), (14.0, 19.0, "profiles"))]
    end = STARTS[-1]   # the credits: the name once the lock has closed again
    out.append((round(end + 15.9, 2), round(FILM_SECONDS - 0.5, 2), "low", "QtPass 2.0",
                f"{s['people']} people · {s['commits']:,} commits · {s['locales']} locales\n"
                "a GUI for pass, the standard Unix password manager · qtpass.org"))
    return sorted(out)


_CARDS = None


def card_at(t):
    """(0..1, right edge): how much of a chapter card (top left) is on screen
    at film second t, and how far right it reaches (-1 the frame's left
    edge, 1 its right); the planets' names keep out of its corner."""
    global _CARDS
    if _CARDS is None:
        # widths as cards.py sets them: Lato at 7.5 % and 4.2 % of a 2.39:1 frame
        _CARDS = [(c[0], c[1], 2 * (0.06 + max(0.019 * len(c[3]), 0.0102 * len(c[4]))) - 1)
                  for c in cards() if c[2] == "lower"]
    return max([(min(max(min(t - a, b - t) / 0.9, 0.0), 1.0), x) for a, b, x in _CARDS],
               default=(0.0, -1.0))
