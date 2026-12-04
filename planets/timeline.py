"""Where every planet is and how big, on the world's clock (clock.py).
Plain Python, no bpy."""
import bisect
import math
from datetime import datetime

from . import system as S

from clock import (FPS, FRAMES, NOW, date_at, frame_of_date,  # noqa: F401
                   t_of, ts)

# ---------------------------------------------------------------- bodies

BIRTH = {k: frame_of_date(S.TIMES[i]) for k, i in S.BORN.items()}
DEATH = {k: frame_of_date(S.TIMES[i]) for k, i in S.DIED.items()}
DRIFT = 2.5 * FPS   # frames a split-off moon takes to reach its own orbit
FALL = 2.0 * FPS    # frames a dead class takes to fall into the sun
SPEED = 0.45        # rad/s at the innermost orbit


def _sizes():
    """Planet radius per body per frame, easing towards the lines it has."""
    out = {k: [0.0] * (FRAMES + 2) for k in S.ORDER}
    last = {k: 0.0 for k in S.ORDER}
    for f in range(1, FRAMES + 2):
        b = S.SIZES[S.sample_at(date_at(f))]
        for k in S.ORDER:
            n = b.get(k, 0)
            if not n and k in DEATH and f >= DEATH[k]:
                n = S.SIZES[S.DIED[k] - 1][k]  # keep its size while it falls
            target = S.radius(n) if n else 0.0
            last[k] += (target - last[k]) * 0.12
            out[k][f] = last[k]
    return out


SIZE = _sizes()


def size(k, frame):
    """Radius of body k at a frame; frames may be fractional."""
    f = min(max(frame, 1.0), FRAMES + 1.0)
    i = min(int(f), FRAMES)
    return SIZE[k][i] + (SIZE[k][i + 1] - SIZE[k][i]) * (f - i)


def lines_at(k, frame):
    return S.SIZES[S.sample_at(date_at(frame))].get(k, 0)


def _ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def _orbit_xyz(k, r, film_s):
    a = S.PHASE[k] + film_s * SPEED * (S.ORBIT[S.ORDER[0]] / S.ORBIT[k]) ** 1.5
    tilt = S.TILT[k]
    return (r * math.cos(a), r * math.sin(a), r * math.sin(a - S.PHASE[k]) * tilt)


def place(k, frame, depth=0):
    """(x, y, z) of body k at a frame: on its orbit, still drifting off its
    donor if it was just split off, or falling into the sun if it died."""
    film_s = t_of(frame)
    r = S.ORBIT[k]
    if k in DEATH and frame >= DEATH[k]:
        r *= 1 - _ease((frame - DEATH[k]) / FALL)
    p = _orbit_xyz(k, r, film_s)
    d = S.DONOR.get(k)
    if d and depth < 3 and frame < BIRTH[k] + DRIFT:
        u = _ease((frame - BIRTH[k]) / DRIFT)
        q = place(d, frame, depth + 1)
        gap = size(d, frame) * 0.8  # it buds out of its donor's surface
        a = S.PHASE[k]
        moon = (q[0] + gap * math.cos(a), q[1] + gap * math.sin(a), q[2] + 0.2)
        p = tuple(moon[i] + (p[i] - moon[i]) * u for i in range(3))
    return p


def alive(k, frame):
    """0..1: how present the body is (fades in at birth, out in the sun)."""
    if frame < BIRTH[k]:
        return 0.0
    if k in DEATH and frame >= DEATH[k] + FALL:
        return 0.0
    return 1.0


def touched(k, frame):
    """0..1: a glow when the body's lines just changed (a commit landed)."""
    i = S.sample_at(date_at(frame))
    j = S.sample_at(date_at(max(frame - 6, 1)))
    if i == j:
        return 0.0
    a, b = S.SIZES[j].get(k, 0), S.SIZES[i].get(k, 0)
    return min(abs(b - a) / 40.0, 1.0) if a and b else 0.0


def releases():
    """(frame, name) for every tag, at the frame the calendar reaches it."""
    return [(frame_of_date(t), name) for name, t in S.TAGS if t <= NOW + 86400]


# ---------------------------------------------------------------- quiet
# The seven quiet years, from the data: how few commits land around each
# frame of the world's clock, between 2019 and the day 2026 wakes up. The
# sun dims by it (and the crickets in audio.py sing by it).

def _quiet():
    idx = [S.sample_at(date_at(f)) for f in range(FRAMES + 2)]
    half = int(0.75 * FPS)
    dens = [idx[min(f + half, FRAMES)] - idx[max(f - half, 1)] for f in range(FRAMES + 2)]
    f0 = frame_of_date(ts("2019-01-01"))
    wake = next(f for f in range(frame_of_date(ts("2025-01-01")), FRAMES) if dens[f] >= 30)
    raw = [1 - min(dens[f] / 120.0, 1.0) if f0 <= f < wake else 0.0 for f in range(FRAMES + 2)]
    w = int(0.5 * FPS)
    q = [sum(raw[max(f - w, 0):f + w + 1]) / (2 * w + 1) if f < wake else 0.0
         for f in range(FRAMES + 2)]
    return q, wake


QUIET, WAKE = _quiet()   # 0..1 per world frame, and the frame 2026 hits
YEARS = [(frame_of_date(ts(f"{y}-01-01")), y) for y in range(2019, 2026)]


def quiet(frame):
    return QUIET[min(max(int(frame), 0), FRAMES + 1)]


# ---------------------------------------------------------------- the sun
# A dead class falls into the sun, and the sun eats it: a flare, a gulp,
# and it is that many lines bigger.
MEALS = sorted((int(f + FALL), S.SIZES[S.DIED[k] - 1][k], k) for k, f in DEATH.items())
SUN_GROWTH = 0.0055   # volume per line swallowed


def sun(frame, since=None):
    """(radius, flare 0..1, light 0..1) of the sun at a world frame.

    since(f): seconds since the clock passed world frame f, on a clock of the
    caller's (the film's: a meal and the wake then play out whole however
    fast the world's clock runs); by default the world's own."""
    eaten, flare, bulge = 0.0, 0.0, 0.0
    for f, n, _ in MEALS:
        if frame < f:
            continue
        age = (frame - f) / FPS if since is None else since(f)
        age = 1e9 if age is None else age   # passed before the clock was watched: long eaten
        eaten += n * _ease(age / 0.6)
        flare = max(flare, math.exp(-age * 2.5))
        if since is None or age < 4.0:   # (past it, under a float's step; the world film keeps its whole tail)
            bulge += 0.15 * math.exp(-age * 3.5) * math.cos(age * 16)  # the gulp
    if frame >= WAKE:
        wake = (frame - WAKE) / FPS if since is None else since(WAKE)
        flare = max(flare, math.exp(-(1e9 if wake is None else wake) * 1.5))
    r = (1 + SUN_GROWTH * eaten) ** (1 / 3) * (1 + bulge)
    return r, flare, 1 - 0.65 * quiet(frame)


# ---------------------------------------------------------------- the belt
# The tests are not classes of the app, so no planets: a belt of rocks
# round the whole system, one for every ROCK_LINES lines under tests/.
ROCK_LINES = 50
BELT = S.ORBIT[S.ORDER[-1]] + 2.6   # radius, outside the youngest orbit


def _rocks():
    out, last = [0.0], 0.0
    for f in range(1, FRAMES + 2):
        last += (S.TESTS[S.sample_at(date_at(f))] / ROCK_LINES - last) * 0.12
        out.append(last)
    return out


ROCKS = _rocks()   # how many rocks there are at every world frame (eased)


def rocks(frame):
    """Rocks at a world frame; frames may be fractional."""
    f = min(max(frame, 1.0), FRAMES + 1.0)
    i = min(int(f), FRAMES)
    return ROCKS[i] + (ROCKS[i + 1] - ROCKS[i]) * (f - i)


def rock_born(i):
    """Sample at which the tests first reach rock i's lines."""
    return next(j for j, n in enumerate(S.TESTS) if n >= (i + 1) * ROCK_LINES)


# ---------------------------------------------------------------- the log
def log():
    """(world frame, head, message) for a corner of the screen while the
    planets are on it: what the commit behind every split and every death
    said (a merge's pull request title), and the quiet years going by."""
    rows = []
    for i in sorted(set(S.BORN[k] for k in S.DONOR) | set(S.DIED.values())):
        f, msg = frame_of_date(S.TIMES[i]), "“" + S.subject(i) + "”"
        donors = {}
        for k in S.ORDER:
            if S.BORN[k] == i and k in S.DONOR:
                donors.setdefault(S.DONOR[k], []).append(S.DISPLAY[k])
        for d, moons in donors.items():
            rows.append((f, ", ".join(moons) + " ← " + S.DISPLAY[d], msg))
            msg = ""
        for k, j in S.DIED.items():
            if j == i:
                rows.append((f, "† " + S.DISPLAY[k], msg))
                msg = ""
    rows += [(f, str(y), ". .") for f, y in YEARS]
    return sorted(rows, key=lambda r: r[0])
