"""The party: the lock's beats, and fireworks in the sky round it once it is open, on the song's bars.

From the downbeat on which the lock swings open to the one on which it snaps shut, a burst goes off on every
first and third beat, a pair on the first, and a small one low on the and of four, each where the camera of
its bar sees it and none over the faces it is close on, and the last bar is a salvo across the whole sky; as it snaps shut, one
shell high over the lock bursts into the name, QtPass, in gold, that hangs a moment and rains down slowly over
the crowd until the film ends; and two bars on, as the bells ring the chord once more, a heart on either side. They burst in the free
sky above the crowd of faces and low beside the end title, each in a colour of the stars. And before the party,
two releases (releases()): a small gold shell over the wall on v1.0.0's day that breaks in a ring of gold
sparks and bursts into "1.0", and one on 1.4.0's that bursts into "1.4", in the party's lettering. The timing and
schedule() are plain Python (audio.py hears the same bursts, padlock.py keeps the same beats); Party draws them in
Blender.
"""
import colorsys
import math
import os
import random

import shots

OPEN_BAR, SHUT_BAR = shots.OPEN_BAR, shots.SHUT_BAR   # bars into the party: the lock swings open, and snaps shut
# The lock's beats, seconds into the party (padlock.py moves it, audio.py plays it): it comes, the machines try
# it for two bars, the people for two, and on the downbeat of OPEN_BAR it swings open as the band comes in; it
# beats with the kick drum through the party, and snaps shut on the downbeat of SHUT_BAR
BAR, BEAT = shots.BAR, shots.BEAT
APPEAR, MACHINES, PEOPLE, SWING = BAR / 2, 3 * BAR, 5 * BAR, OPEN_BAR * BAR
SHAKE, LIFT = MACHINES + BEAT, SWING - BEAT
SHUT = SHUT_BAR * BAR          # the shackle home
OUT = shots.OUT_BAR * BAR      # and the film ends
LOCK = SHUT - .25              # it starts down
CLOSE = LOCK - .6              # it starts to swing back
VOLLEY = BEAT / 4              # one machine's try to the next: a sixteenth
SPAN = 2 * BAR - 2 * BEAT      # the people's streaks, the first to the last
HEART = SWING + 2 * BEAT       # the first beat of the freed heart, then one every half bar
NEAR = shots.SKY_FAR * .8           # metres: this side of the stars
LIFE = 2.6                          # seconds a burst burns
RISE = .45                          # seconds a shell climbs before it bursts
DIM = {"letters": 1.5, "heart": 1.8, "version": 1.5}   # how bright a drawing's sparks burn, of a burst's
# how long a spark's streak is, seconds of its path behind it: a willow's and a chrysanthemum's long and gold
TRAIL = {"peony": .11, "chrysanthemum": .34, "willow": .8, "palm": .5, "strobe": .04, "crackle": .08,
         "letters": .07, "heart": .12, "version": .07}
GOLD_TAIL = {"chrysanthemum", "willow", "palm"}   # their streaks burn gold behind a coloured head
# and they sparkle as they burn out, none of it down by the faces (TOP_ROW, below) or on a machine's name: how much
# a gold tail beads into glitter (0: steady; a peony's is too short to see it, and a palm's few fronds stay whole)
GLITTER = {"willow": 1.0, "chrysanthemum": .8}
# how far back along its streak a tail is gold enough to glitter (a willow's all): a chrysanthemum's from where its
# streak is more gold than its colour, so the coloured cone at its head stays whole
GOLD_FROM = {"chrysanthemum": .6}
# a bead of glitter: how bright the dark ones burn and the flaring ones flare, of the streak (a willow's dark beads
# all but out, so its tails read broken; a chrysanthemum's only dimmed, so its tails keep their body)
BEADS = {"willow": (.4, 3.5), "chrysanthemum": (.72, 3.0)}
VEIL = {"willow": .7}   # how far a willow's dark beads go from sight, so its long tails read broken, in beads
# how much (+-) a dying head twinkles, and how often it flitters white (a drawing's never, a strobe blinks already)
TWINKLE = {"peony": .45, "chrysanthemum": .35, "palm": .3, "willow": .3, "crackle": .2, "letters": .15, "heart": .15,
           "version": .4}   # (a release's number glitters as it droops: it has the sky to itself)
FLITTER = {"peony": 1.3, "chrysanthemum": .9, "palm": .8, "willow": .8, "crackle": .6}
WHITEN = .3     # how far a flittering head goes toward white: it keeps its burst's colour (white only in a glint's core)
# and of the flittering heads, how many on a frame glint: a little four-pointed star of the burst's own colour round a
# white-hot core, its arms this many degrees long (as the camera sees it, so it reads as a point on a phone), and
# shorter where it nears the faces or a name
GLINT, GLINT_DEG = .3, .38   # (in the wide; the close frames see a lower burst's thinner, as its streaks)
# and before a burst dies, from when its flash has gone, a few of its heads glint already (this many of a frame, of
# its flitter), so a young bright burst twinkles too; each glint its own size, its arms each their own length
EARLY_GLINT, EARLY_FROM = .045, .35   # (seconds after the burst)
CRACKLING = {"chrysanthemum": .4, "palm": .3, "crackle": 1.0}   # of the sparks clear of the faces, how many pop
# when in its life a spark pops (from, over), how bright, and how bright it burns on after it (a small low burst's
# are gone; a chrysanthemum's and a palm's burn on, so the burst keeps its body); the others' (.55, .25, 3.5, .5)
POP = {"crackle": (.62, .3, 5.0, 0.0), "chrysanthemum": (.55, .25, 4.0, .75)}
POP_SWELL = 2.2   # how much wider a spark's head swells as it pops, so a pop reads as a bright point, not a pixel
# and where it pops, a round white flash for a frame or two, this wide (of a head's), so a pop is its own event, not
# a glint: a round flash, then its rays, where a glint is a little star
POP_FLASH, POP_FOR = 4.5, .09   # (and for this many seconds)
MICRO = .08     # a pop's three to five tiny rays: how far they fly, of the burst's reach
LABEL = 1.0     # degrees: no sparkle within this of a machine's name (and fading in over another)
# where the sparkle stops, over the faces: the top edges of the faces' top row stand 43 to 45 degrees up, from 45
# degrees round to the west to 50 to the east (measured at the party, f3135), and a name over a face a degree higher;
# within BAND of the lock nothing sparkles under TOP_ROW, and all of it from 3 degrees over it (and a spark pops
# only from 1.5 over it); out past BAND (a wing's corner), none in the lowest part of a burst, from .6 of its
# reach under its middle down
TOP_ROW, BAND = 49.0, 52.0
STREAK = .07    # degrees, half across, a spark's head: a dot in a drawing
THIN = .6       # and a low burst's streaks, of that, where they may cross faces: hairlines
THICK = .9      # and a high one's, in the free sky above the faces
SLIM = .4       # and a high-ish one's that only the close frames see (a wing's corner, the break): as fine there as
                # a high one's in the wide (THICK x 17/34 mm)
# the bars the camera is close on the faces (shots.py cut("party")): the crowd's west wing for two bars, then its
# east, and the lock for the song's break bar; and the last phrase, with everything, into the salvo
WEST, EAST, BREAK, LAST = OPEN_BAR + 2, OPEN_BAR + 4, OPEN_BAR + 8, SHUT_BAR - 3
CUTS = (WEST * BAR, EAST * BAR, BREAK * BAR, SHUT)   # and the shut, as the name bursts
# the salvo's five big shells, the middle first and outward (degrees round from the lock, up, and across): the
# wide camera of the last bar sees them centred a seventh of its width apart, from a fifth in to a fifth from
# the far side, their tops at the frame's top and their lower edges on the faces' top row
SALVO = ((0, 57.0, 11.5), (-29, 54.5, 11.0), (29, 54.5, 11.0), (-49, 48.0, 10.0), (49, 48.0, 10.0))
GOLD = (1.0, .72, .3)   # the name's, and the releases'
# a release's number: half its width, in degrees (about 18 % of early's 30 mm frame, its dots a touch closer than
# the name's), and how high its shell climbs from: just over early's foot card (whose top is .41 under the middle)
VERSION_DEG, FROM_EL = 5.5, 20.0
# where a seen release's shell is launched from (az, el), if not straight under its burst: 1.0's from over the
# right end of early's foot card, toward Windows' ring, so its climb carries the eye from the welcome up to the
# number (in early's frame at f291: .45 left of the middle and .38 under it, over the card's top, clear of faces)
LAUNCH = {"1.0": (-46.5, 20.0)}
# the picture's burst comes a frame before the song's bang, as light comes before sound: the bang's frame already
# shows the flash (on 1.4's, the cut's first frame of the wide)
LEAD = 1 / shots.FPS


def schedule():
    """[(film seconds into the party, kind, (x, y, z), radius in metres, rgb)], kind "peony", "chrysanthemum",
    "palm", "strobe", "crackle" or "willow", and at the end "letters" and "heart". The same every time.

    Bar by bar, as the camera sees them (shots.py cut("party")): on the wide, a pair high on the first beat, left
    and right of the lock, one high on the third, on the two sides in turn, and a small one low on the and of
    four. Nothing still burning when the camera cuts in to the faces may hang over them: the bar before the west
    wing goes off in the east and high over the lock; in the wings one small shell bursts in the corner of the sky
    the wing leaves open, and the rest go off where it is not looking (heard, not seen), and in the wing's last
    bar straight up over the lock, where neither wing looks; the bar before the song's break puts one high over
    the lock and three low, under the close-up; in the break, close on the beating heart, one small one in the sky
    over its right shoulder and nothing more; in the last phrase a pair on the third beat as well, and one low on
    the and of two; and the last bar before the shut is the salvo, five big shells across the sky an eighth apart
    from the middle out, and two small ones low. Nothing that would still be raining down (a willow, a palm) as
    the camera cuts in or the name bursts goes up before it, and a chrysanthemum that would becomes a peony, which
    burns out sooner and leaves no long gold tails."""
    rnd = random.Random(2026)
    plan = []                                      # (bar, beat, where)
    side = 1
    for bar in range(OPEN_BAR, SHUT_BAR):
        if bar == SHUT_BAR - 1:   # the salvo: five big ones, the middle first and outward, an eighth apart
            plan += [(bar, k / 2, "salvo%d" % k) for k in range(5)] + [(bar, 2.5, "low-1"), (bar, 3.0, "low+1")]
        elif bar == BREAK:
            plan += [(bar, 0, "break")]
        elif bar == BREAK - 1:    # into the close-up: high over the lock, out of its frame, and low, under it
            plan += [(bar, 0, "top"), (bar, 1.5, "low%+d" % side), (bar, 2, "low-1"), (bar, 2, "low+1")]
        elif bar == WEST - 1:     # into the west wing: in the east, and high over the lock
            plan += [(bar, 0, "top"), (bar, 0, "high+1"), (bar, 2, "high+1"), (bar, 3.5, "low+1")]
        elif WEST <= bar < EAST + 2:   # the wings: the camera turned west (az -30), then east (+30)
            away = 1 if bar < EAST else -1          # the side it is not looking at
            if bar == EAST - 1:   # the west wing's last bar: what still burns as it cuts east is out of both
                plan += [(bar, 0, "corner%+d" % -away), (bar, 0, "top"), (bar, 2, "top")]
            else:
                plan += [(bar, 0, "corner%+d" % -away), (bar, 0, "high%+d" % away), (bar, 2, "high%+d" % away),
                         (bar, 3.5, "low%+d" % away)]
        else:
            plan += [(bar, 0, "high-1"), (bar, 0, "high+1")]
            if bar >= LAST:       # the last phrase: a pair on the third beat too, and one low on the and of two
                plan += [(bar, 1.5, "low%+d" % side), (bar, 2, "high-1"), (bar, 2, "high+1")]
            else:
                plan += [(bar, 2, "high%+d" % side)]
            side = -side
            plan += [(bar, 3.5, "low%+d" % side)]
    out, odd = [], 0
    for n, (bar, beat, where) in enumerate(plan):
        t = bar * BAR + beat * BEAT
        sign = -1 if where.endswith("-1") else 1 if where.endswith("+1") else rnd.choice((-1, 1))
        if where.startswith("salvo"):   # across three quarters of the frame, each a fifth of its width, low enough
            az, el, deg = SALVO[int(where[5:])]   # to graze the faces' top row, high enough not to leave the top
            deg += rnd.uniform(-.25, .25)
        elif where.startswith("high"):  # high, above the faces, and to one side of the lock: not over it, or its
            # sparks would fall across the shackle as it swings; the left wider, past the shackle open; so high and
            # so small that their lower edges stay clear of the faces' top row, and their tops in the wide's frame
            az = rnd.uniform(20, 30) if sign > 0 else -rnd.uniform(24, 32)
            el, deg = rnd.uniform(56.5, 57.5), rnd.uniform(6.5, 7)
        elif where.startswith("corner"):   # the top corner of the sky a wing leaves open, over no one's name
            az, el, deg = sign * rnd.uniform(60, 61), rnd.uniform(35, 36), rnd.uniform(3.4, 3.7)
        elif where == "top":            # straight up over the lock (it stands open and still in these bars), out
            az, el, deg = rnd.uniform(-3, 3), rnd.uniform(59, 61), rnd.uniform(8, 8.5)   # of the wings' and the
            # close-up's frames; in the wide, between the two clouds of faces
        elif where == "break":          # over the open heart's right shoulder, clear of the shackle on its left
            az, el, deg = rnd.uniform(8, 10), rnd.uniform(43, 44), rnd.uniform(3.5, 3.8)
        else:                           # low, beside the title, behind the mesas' rim: under the faces' bottom row
            az, el, deg = sign * rnd.uniform(25, 44), rnd.uniform(8, 10), rnd.uniform(3.2, 4.2)   # (sky.SPAN)
        big = not where.startswith("low")
        c = sky(az, el)
        kind = "willow" if rnd.random() < .22 else "odd" if rnd.random() < .25 else "peony"
        if kind == "odd":   # (once a flat ring, which looked like a hoop on a stick) a palm or a strobe, in turn
            kind, odd = ("palm", "strobe")[odd % 2], odd + 1
        if kind in ("willow", "palm") and any(t < cut < t + Party.life(kind) for cut in CUTS):   # it would rain
            kind = "peony"   # on the faces close up, or on the name
        if kind == "peony" or bar == SHUT_BAR - 1:   # (a peony, and in turn a chrysanthemum; the small ones low
            kind = "crackle" if not big else ("peony", "chrysanthemum")[n % 2]   # crackle; and so the salvo's)
        if kind == "chrysanthemum" and any(t < cut < t + Party.life(kind) for cut in CUTS):   # its long gold tails
            kind = "peony"   # would still burn on the faces close up, or as the name bursts: a peony is gone by then
        if where == "top":   # over the lock: a peony, short, that leaves no long tails over the heart or the shackle
            kind = "peony"
        hue = rnd.random() if kind != "willow" else 0.0   # (drawn for a palm and a strobe too, as for the ring
        rgb = ((1.0, .78, .4) if kind == "willow" else (1.0, .7, .32) if kind == "palm"   # they were: the bursts
               else (.92, .95, 1.0) if kind == "strobe" else (1.0, .9, .7) if kind == "crackle"
               else colorsys.hsv_to_rgb(hue, .85, 1.0))   # after stay put)
        out.append((t, kind, c, NEAR * math.tan(math.radians(deg)), rgb))
    # the lock snaps shut: one shell high over it bursts into the name, in gold, and rains down slowly
    out.append((SHUT, "letters", sky(0, 53.5), NEAR * math.tan(math.radians(15)), GOLD))
    # and two bars on, as the bells ring the chord once more: a heart on either side, an eighth apart
    for k, az in enumerate((-39, 39)):
        out.append((SHUT + 2 * BAR + k * BEAT / 2, "heart", sky(az, 51), NEAR * math.tan(math.radians(5)), (1.0, .35, .55)))
    return out


def releases():
    """The releases before the party (shots.RELEASES): [(seconds into the party, "version", (x, y, z), radius, rgb,
    text, end, rise, climb, side)], at negative times. end is when it has gone out: with the quarter second's ramp,
    on the frame before the next cut. rise is how long its shell climbs, from the day the release was tagged (.4 s
    at least, 1.5 at most); climb is how far up, and side how far across (x, y, 0), from where it is launched
    (LAUNCH, or straight under it at FROM_EL) to where it bursts."""
    p0, out = shots.start("party"), []
    for text, day, t, (az, el) in shots.RELEASES:
        rise = min(max(t - shots.film(shots.W(day)), .4), 1.5)   # 1.0: .415 s from f291; 1.4: 1.239 s from f1411
        end = shots.next_cut(t) - .25 - 1 / shots.FPS
        c = sky(az, el)
        if text in LAUNCH:
            p = sky(*LAUNCH[text])
            climb, side = c[2] - p[2], (c[0] - p[0], c[1] - p[1], 0.0)
        else:
            e = math.radians(el)
            climb, side = NEAR * (math.sin(e) - math.cos(e) * math.tan(math.radians(FROM_EL))), (0.0, 0.0, 0.0)
        out.append((t - p0, "version", c, NEAR * math.tan(math.radians(VERSION_DEG)), GOLD, text,
                    end - p0, rise, climb, side))
    return out


_LIGHTS = None


def answer(tc):
    """How the world answers the bursts, tc seconds into the party: (rgb, 0 to .5), the colour the horizon's glow
    and the lock's halo lean toward, and how far. Each burst's colour dies away as exp(-4 t) from the moment it
    bursts; the name in gold and the hearts after the shut leave the dawn as it is. Only the hue: lean() keeps the
    light as bright as it was (the heartbeat alone moves the exposure)."""
    global _LIGHTS
    if _LIGHTS is None:
        _LIGHTS = ([(t, rgb) for t, kind, c, r, rgb in schedule() if kind not in ("letters", "heart")]
                   + [(t, rgb) for t, _, _, _, rgb, *_ in releases()])   # (the releases lean the horizon gold)
    w, c = 0.0, [0.0, 0.0, 0.0]
    for t, rgb in _LIGHTS:
        a = tc - t
        if -1e-6 <= a < 1.5:   # (a burst on a frame lights that frame)
            e = math.exp(-4 * max(a, 0.0))
            w += e
            c = [c[i] + rgb[i] * e for i in range(3)]
    if w <= 0:
        return (0.0, 0.0, 0.0), 0.0
    return tuple(x / w for x in c), .5 * (1 - math.exp(-w))


def lean(rgb, toward, k):
    """rgb moved k of the way toward toward's colour, as bright as it was (the same Rec. 709 luminance)."""
    if k <= 0:
        return tuple(rgb)
    y = lambda c: .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
    s = y(rgb) / max(y(toward), 1e-6)
    return tuple(a * (1 - k) + b * s * k for a, b in zip(rgb, toward))


def sky(az, el):
    """A point in the sky this side of the stars, az and el in degrees from the dome's centre."""
    a, e = math.radians(az), math.radians(el)
    return (shots.SKY_CENTRE[0] + NEAR * math.sin(a) * math.cos(e), shots.SKY_CENTRE[1] + NEAR * math.cos(a) * math.cos(e),
            shots.SKY_CENTRE[2] + NEAR * math.sin(e))


def elevation(c):
    """How high a burst at c goes off: degrees up, from the dome's centre."""
    v = [a - b for a, b in zip(c, shots.SKY_CENTRE)]
    return math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))


def high(c):
    """Whether a burst at c goes off high, in the free sky above the faces (not low, by the mesas' rim)."""
    return elevation(c) > 30


def shape(kind, rnd, text="QtPass"):
    """Where the sparks of a burst that draws something end up: (x, y) in -1..1 across, y up: a heart, or text
    (the name; a release's number)."""
    if kind == "heart":   # its outline
        n = 110
        out = []
        for i in range(n):
            u = math.tau * i / n
            out.append((16 * math.sin(u) ** 3 / 17, (13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u)
                                                     - math.cos(4 * u) + 2) / 17))
        return out
    # the name (or a number), in Lato Bold, dotted: a jittered grid over its strokes
    import os
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(os.path.join(os.path.dirname(shots.__file__), "assets", "fonts", "Lato-Bold.ttf"), 200)
    x0, y0, x1, y1 = font.getbbox(text)
    im = Image.new("L", (x1 - x0 + 20, y1 - y0 + 20))
    ImageDraw.Draw(im).text((10 - x0, 10 - y0), text, fill=255, font=font)
    w, h = im.size
    px = im.load()
    out, step = [], 7
    for y in range(0, h, step):
        for x in range(0, w, step):
            jx, jy = x + rnd.uniform(-2, 2), y + rnd.uniform(-2, 2)
            if 0 <= jx < w and 0 <= jy < h and px[int(jx), int(jy)] > 128:
                out.append(((2 * jx / w - 1), (1 - 2 * jy / h) * h / w))
    if "." in text:   # a number's point: a round cluster, a third bigger than the font's, so "1.4" never reads "1-4"
        i = text.index(".")
        a = ImageDraw.Draw(im).textlength(text[:i], font=font) + 10 - x0
        b = a + ImageDraw.Draw(im).textlength(".", font=font)
        dot = [(x, y) for x, y in out if a <= (x + 1) * w / 2 <= b]
        out = [p for p in out if p not in dot]
        if dot:
            cx, cy = sum(x for x, _ in dot) / len(dot), sum(y for _, y in dot) / len(dot)
            rr = 1.3 * max(max(abs(x - cx) for x, _ in dot), max(abs(y - cy) for _, y in dot))
            out += [(cx, cy)] + [(cx + rr * f * math.cos(u), cy + rr * f * math.sin(u))
                                 for f, m, o in ((.55, 6, 0.0), (1.0, 10, .3)) for u in
                                 (o + math.tau * j / m for j in range(m))]
    return out


_BURSTS = None


def bursts():
    """Every burst of the night and its sparks, as Party draws them and audio.py hears their pops: a dict each,
    (t, kind, c, r, rgb), and its sparks' ways out (d, of its reach), their own randoms (jit, own), a peony's second
    colour, how they fly (k, g, h, reach), and which pop (crackle) and when (pop0, popw: of its life) and how
    brightly (bang, after). Worked out once; the same every time."""
    global _BURSTS
    if _BURSTS is not None:
        return _BURSTS
    import numpy as np
    rnd = random.Random(15)
    rnd2 = random.Random(16)   # the sparkle's own: a draw from rnd would move every spark of the night
    out = []
    for t, kind, c, r, rgb in schedule():
        n = {"palm": 16, "strobe": 200, "crackle": 150, "willow": 150}.get(kind, 260)   # (dense: they are cheap)
        if kind in ("letters", "heart"):   # a drawing that faces the crowd: across and up as seen from it
            v = np.array(c) - np.array(shots.SKY_CENTRE)
            v /= np.linalg.norm(v)
            across = np.cross(v, (0, 0, 1))
            across /= np.linalg.norm(across)
            up = np.cross(across, v)
            d = [x * across + y * up for x, y in shape(kind, rnd)]
        elif kind == "palm":   # a few thick comets, out and up, that bend over like the fronds of a palm
            d = []
            for i in range(n):
                u, up = math.tau * (i + rnd.uniform(-.25, .25)) / n, math.radians(rnd.uniform(20, 65))
                d.append(np.array((math.cos(up) * math.cos(u), math.cos(up) * math.sin(u), math.sin(up)))
                         * rnd.uniform(.85, 1.1))
        else:
            d = []
            for _ in range(n):
                v = np.array([rnd.gauss(0, 1) for _ in range(3)])
                d.append(v / (np.linalg.norm(v) + 1e-9) * rnd.uniform(.85, 1.0))
        d = np.array(d, dtype=float)
        # each spark's own: a drawing's drip, a strobe's blink, a crackle's moment to pop, glitter's phase
        jit = np.array([rnd.uniform(.6, 1.4) if kind != "strobe" else rnd.random() for _ in d])
        own = np.array([rnd.random() for _ in d])
        second = colorsys.hsv_to_rgb((colorsys.rgb_to_hsv(*rgb)[0] + .33 + .2 * rnd.random()) % 1.0, .85, 1.0)
        # out from the shell, slowing (k), and down (g, after a drawing's hold h)
        if kind in Party.HOLD:   # the name drips, but stays over the lock
            k, fall = {"letters": (4.5, .025), "heart": (3.5, .22)}[kind]
            reach, g, h = r, .5 * r * fall * jit, Party.HOLD[kind]
        else:
            k, fall = {"willow": (2.6, 1.1), "palm": (1.2, .9), "chrysanthemum": (1.9, .7),
                       "crackle": (2.2, .5)}.get(kind, (1.6, .55))
            # a palm's fronds reach out wide, but a high one's less: at half as wide again they ran out of the
            # wide's top and fell toward the faces' top row; a tenth wider than its shell's radius, the whole
            # burst closes in on where it goes off, so they stay in the frame and over the faces
            reach = r * ((1.1 if elevation(c) > 45 else 1.5) if kind == "palm" else .8 if kind == "crackle" else 1.0)
            if elevation(c) > 58:   # straight up over the lock, the highest of all: its sparks reach out only as
                reach *= .8         # far as a high one's, or the wide's frame cuts the top of its sphere off
            # high over the faces, a burst falls half as far, so its sparks burn out over the faces' top row, not
            # on it; but a willow, which is meant to droop (the only high one is in a wing's open corner)
            g, h = .5 * reach * fall * (.5 if high(c) and kind != "willow" else 1.0), 0.0
        # which sparks crackle at the end: every one of a small low burst's, and of a chrysanthemum's or a
        # palm's some of those well clear of the faces as they pop (worked out here, where each will be then:
        # over TOP_ROW, or past BAND still high in its burst), so no pop goes off down by the faces
        pop0, popw, bang, after = POP.get(kind, (.55, .25, 3.5, .5))
        crackle = np.zeros(len(d))
        if kind in CRACKLING:
            life = Party.life(kind)
            for i in range(len(d)):
                tp = (pop0 + popw * own[i]) * life
                zrel = d[i][2] * (1 - math.exp(-k * tp)) - (g / reach) * max(tp - h, 0.0) ** 2
                at = np.array(c) + d[i] * reach * (1 - math.exp(-k * tp)) - (0, 0, g * max(tp - h, 0.0) ** 2)
                v = at - np.array(shots.SKY_CENTRE)
                if abs(math.degrees(math.atan2(v[0], v[1]))) < BAND:   # over the faces: well above them
                    ok = elevation(at) > TOP_ROW + 1.5
                else:
                    ok = zrel > -.35
                ok = ok or kind == "crackle"
                crackle[i] = float(rnd2.random() < CRACKLING[kind] and ok)   # (drawn for every spark)
            if kind != "crackle" and os.environ.get("CRACKLE_COUNT"):
                print(f"party: {kind} at {t:.2f} s, el {elevation(c):.1f}: {int(crackle.sum())} of {len(d)} pop")
        out.append(dict(t=t, kind=kind, c=c, r=r, rgb=rgb, d=d, jit=jit, own=own, second=second, k=k, g=g,
                        h=h, reach=reach, crackle=crackle, pop0=pop0, popw=popw, bang=bang, after=after))
    # and the releases before the party, after the night's (so every spark of the party and its index stay as they
    # were), from their own randoms: the number, set square to the camera that sees it burst, so it stands level in
    # the frame (facing the dome's centre, as the name does dead ahead, it would lean 13 to 18 degrees there); it
    # forms in a quarter of a second, hangs a second and droops a little as it dims
    rnd3 = random.Random(17)
    for t, kind, c, r, rgb, text, end, rise, climb, side in releases():
        cv = shots.camera(int(round((t + shots.start("party")) * shots.FPS)) + 1)
        eye = np.array(cv["cam"])
        right = np.cross(np.array(cv["tgt"]) - eye, (0, 0, 1))
        v = np.array(c) - eye
        v /= np.linalg.norm(v)
        across = right - right.dot(v) * v
        across /= np.linalg.norm(across)
        up = np.cross(across, v)
        d = np.array([x * across + y * up for x, y in shape(kind, rnd3, text)], dtype=float)
        jit = np.array([rnd3.uniform(.6, 1.4) for _ in d])
        own = np.array([rnd3.random() for _ in d])
        k, fall = 8.0, .25   # (formed in a quarter second, read from the fourth frame)
        # the picture's burst a frame ahead of the song's (LEAD), its shell still launched on the day
        out.append(dict(t=t - LEAD, kind=kind, c=c, r=r, rgb=rgb, d=d, jit=jit, own=own, second=rgb, k=k,
                        g=.5 * r * fall * jit, h=Party.HOLD[kind], reach=r, crackle=np.zeros(len(d)),
                        pop0=.55, popw=.25, bang=3.5, after=.5, end=end, rise=rise - LEAD, climb=climb,
                        side=np.array(side)))
    _BURSTS = out
    return out


# points along a spark's streak: enough that a willow's bends as it falls, and that a long gold tail glitters in
# beads, not in single points; the others 12
POINTS = {"willow": 28, "palm": 24, "chrysanthemum": 18}


class Party:
    """The sparks, as fireworks are: each a streak along the path it flew, bright at its head and burning out
    behind it, gold behind the coloured head of a willow, a chrysanthemum or a palm; a peony's sparks change colour
    half way; the gold tails glitter in beads that hang where they were shed; a dying head twinkles, and on every
    frame a few flitter, lighter in their own colour, more high in the sky and on the open hat, and some of those
    glint, a little four-pointed star round a white-hot core; a chrysanthemum's and a palm's highest
    sparks, and every spark of the small low bursts, crackle at the end, each pop a white flash and a little star
    of rays; the name and the hearts shimmer as they drip; none of it down by the faces, nor on a machine's name.

    Drawn by Geometry Nodes: every spark of the night is a point (where its burst goes off, which way it flies,
    when, its colour; and every shell a point that climbs to it), made once; the node tree works out where each
    is at the party's second it is given, and draws the live ones as curves through the points they passed, which
    EEVEE draws as strips facing the camera. Python only tells it the time, and where the machines' names are."""

    HOLD = {"letters": 1.8, "heart": .6, "version": 1.0}   # seconds a drawing hangs in the sky before it drips

    def __init__(self):
        import bpy
        import numpy as np
        from .sky import node
        cols = {k: [] for k in ("c", "t0", "life", "a0", "d", "k", "g", "h", "s", "trail", "warm", "rgb", "second",
                                "tail", "strobe", "crackle", "shell", "glitter", "jit", "own", "thick", "end",
                                "n", "bead", "tw", "flk", "step", "flit", "pop0", "popw", "bang", "after", "rho", "rad", "fade",
                                "gold0", "veilk", "dark", "flare")}

        vec = ("c", "d", "rgb", "second", "tail")

        def add(count, **kw):   # so many seeds; a value per seed, or one for all (and no end: they burn their life)
            for k, col in cols.items():
                v = np.asarray(kw.get(k, (0.0, 0.0, 0.0) if k in vec else 1e9 if k == "end" else 0.0), dtype=float)
                col.append(np.broadcast_to(v, (count, 3) if k in vec else (count,)))

        for B in bursts():
            t, kind, c, r, rgb, d, reach = B["t"], B["kind"], B["c"], B["r"], B["rgb"], B["d"], B["reach"]
            k, g, h, jit, own, second, crackle = B["k"], B["g"], B["h"], B["jit"], B["own"], B["second"], B["crackle"]
            pop0, popw, bang, after = B["pop0"], B["popw"], B["bang"], B["after"]
            n = POINTS.get(kind, 12)
            add(len(d), c=c, t0=t, life=self.life(kind), d=d * reach, k=k, g=g, h=h, trail=TRAIL.get(kind, .11),
                warm=DIM.get(kind, 1.0), rgb=rgb, second=second if kind == "peony" else rgb,
                tail=(1.0, .7, .35) if kind in GOLD_TAIL else rgb, strobe=float(kind == "strobe"),
                crackle=crackle, glitter=GLITTER.get(kind, 0.0), jit=jit, own=own,
                thick=1.0 if kind in self.HOLD else THICK if elevation(c) > 45 else SLIM if high(c) else THIN,
                # what still burns as the lock snaps shut (the salvo, the last low ones) goes out with it, at once
                # but not in a frame, so none of its sparks still rains on the faces as the name bursts over them
                end=B.get("end", SHUT if kind not in self.HOLD and t < SHUT else 1e9),
                # its sparkle: a bead of glitter (path seconds: 3.5 points of the streak, so a bead still reads on
                # a phone), from how far back its tail is gold, and how far its dark beads go from sight; how much a
                # dying head twinkles and on how many frames it holds (a drawing on threes), how often it flitters
                # white (not a drawing, nor a strobe, which blinks already), each spark's own flicker (a drawing's
                # only as it twinkles), its pop, its pop's rays, and whether it comes down by the faces (a high
                # burst, a drawing: there, none of it; but a willow, which droops only in a wing's open corner)
                n=n, bead=3.5 * TRAIL.get(kind, .11) / (n - 1), gold0=GOLD_FROM.get(kind, -1.0),
                dark=BEADS.get(kind, (.4, 3.5))[0], flare=BEADS.get(kind, (.4, 3.5))[1],
                veilk=VEIL.get(kind, 0.0), tw=TWINKLE.get(kind, 0.0),
                flk=0.0 if kind in self.HOLD else .18, step=3 if kind in self.HOLD else 2,
                flit=FLITTER.get(kind, 0.0), pop0=pop0, popw=popw, bang=bang, after=after,
                rho=MICRO * reach, rad=reach,
                # (a release's number is far from any face: it twinkles all over, as the name does)
                fade=1.0 if ((high(c) and kind != "willow") or kind in self.HOLD) and kind != "version" else 0.0)
            if kind != "version":   # and the shell that climbs to it: a short gold streak, gone as it bursts
                add(1, c=c, t0=t, life=-1e-3, a0=-RISE, s=2.2 * r, trail=.12, warm=1.0, rgb=(1, .8, .5),
                    second=(1, .8, .5), tail=(1, .6, .3), shell=1.0, thick=THIN, n=12, rad=1.0, step=2)
                continue
            # a release's shell is the only thing in its sky: gold, twice as bright as a party shell's (its heat
            # a fifth its own, 3.4, and the rest a shell's .5), as wide as a drawing's dots, with a longer tail that
            # shimmers on twos; it climbs from where it was launched, for as long as from its day: the tree's drop
            # s (-tu / RISE)^1.6 is then climb (-tu / rise)^1.6, and its way across d (1 - e^(k |tu|)) is side at
            # the launch and slows as it climbs, as the drop does
            rise, ks = B["rise"], 3.0
            add(1, c=c, t0=t, life=-1e-3, a0=-rise, s=B["climb"] * (RISE / rise) ** 1.6,
                d=B["side"] / (math.exp(ks * rise) - 1), k=ks, trail=.2, warm=1.0, rgb=(1, .82, .5),
                second=(1, .82, .5), tail=(1, .6, .22), shell=.8, thick=1.0, flk=.35, n=16, rad=1.0, step=2)
            # and it bursts: a small quick gold peony round the number, as a shell's break, out to a third past
            # the number's half width in a third of a second and gone in six tenths, its flash on the bang's frame
            rs = np.random.default_rng(int(round(-t * shots.FPS)))
            way = rs.standard_normal((48, 3))
            way *= (rs.uniform(.8, 1.0, 48) / np.linalg.norm(way, axis=1))[:, None]
            add(48, c=c, t0=t, life=.6, d=way * 1.3 * r, k=7.0, g=.06 * r, trail=.1, warm=DIM[kind], rgb=GOLD,
                second=GOLD, tail=(1.0, .62, .25), jit=rs.uniform(.6, 1.4, 48), own=rs.random(48), thick=THICK,
                end=B["end"], n=12, bead=1.0, gold0=-1.0, tw=.3, flk=.18, step=2, flit=.8, rho=MICRO * r, rad=r)
        cols = {k: np.concatenate(v) for k, v in cols.items()}
        me = bpy.data.meshes.new("Firework seeds")
        me.vertices.add(len(cols["c"]))
        me.vertices.foreach_set("co", cols["c"].astype(np.float32).ravel())
        for k, v in cols.items():
            a = me.attributes.new(k, "FLOAT_VECTOR" if v.ndim == 2 else "FLOAT", "POINT")
            a.data.foreach_set("vector" if v.ndim == 2 else "value", v.astype(np.float32).ravel())
        seeds = bpy.data.objects.new("Firework seeds", me)   # (not in the scene: the tree reads it)

        m = bpy.data.materials.new("Firework")
        m.surface_render_method = "BLENDED"
        nt = m.node_tree
        nt.nodes.clear()
        out = node(nt, "ShaderNodeOutputMaterial", (700, 0))
        em = node(nt, "ShaderNodeEmission", (300, -100))
        ca = node(nt, "ShaderNodeAttribute", (-200, 100), attribute_name="Col")
        ha = node(nt, "ShaderNodeAttribute", (-200, -100), attribute_name="heat")
        mul = node(nt, "ShaderNodeMath", (0, -100), operation="MULTIPLY")
        mul.inputs[1].default_value = 12.0   # (bright enough to bloom, not so bright its colour burns white)
        nt.links.new(ha.outputs["Fac"], mul.inputs[0])
        nt.links.new(ca.outputs["Color"], em.inputs["Color"])
        # and its sparkle: in its light (spark), and in how much of it shows (veil): a flare shows more where a dim
        # spark is soft (veil over 1, before the clamp), a dark bead or a head that twinkles down less (under 1, after)
        sa = node(nt, "ShaderNodeAttribute", (-200, -200), attribute_name="spark")
        lit = node(nt, "ShaderNodeMath", (150, -150), operation="MULTIPLY")
        nt.links.new(mul.outputs[0], lit.inputs[0])
        nt.links.new(sa.outputs["Fac"], lit.inputs[1])
        nt.links.new(lit.outputs[0], em.inputs["Strength"])
        va = node(nt, "ShaderNodeAttribute", (-200, -400), attribute_name="veil")
        more = node(nt, "ShaderNodeMath", (-50, -300), operation="MAXIMUM")
        more.inputs[1].default_value = 1.0
        nt.links.new(va.outputs["Fac"], more.inputs[0])
        less = node(nt, "ShaderNodeMath", (-50, -450), operation="MINIMUM")
        less.inputs[1].default_value = 1.0
        nt.links.new(va.outputs["Fac"], less.inputs[0])
        soft = node(nt, "ShaderNodeMath", (0, -250), operation="MULTIPLY")
        soft.inputs[1].default_value = 3.0
        nt.links.new(ha.outputs["Fac"], soft.inputs[0])
        alpha = node(nt, "ShaderNodeMath", (100, -300), operation="MULTIPLY")   # soft where it burns out
        alpha.use_clamp = True
        nt.links.new(soft.outputs[0], alpha.inputs[0])
        nt.links.new(more.outputs[0], alpha.inputs[1])
        veil = node(nt, "ShaderNodeMath", (200, -350), operation="MULTIPLY")
        nt.links.new(alpha.outputs[0], veil.inputs[0])
        nt.links.new(less.outputs[0], veil.inputs[1])
        tr = node(nt, "ShaderNodeBsdfTransparent", (300, 100))
        mix = node(nt, "ShaderNodeMixShader", (500, 0))
        nt.links.new(veil.outputs[0], mix.inputs["Fac"])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        self.mat = m

        bpy.context.scene.render.hair_type = "STRIP"   # (the sparks are the film's only curves: flat, with width)
        cv = bpy.data.hair_curves.new("Fireworks")
        cv.materials.append(m)
        self.ob = bpy.data.objects.new("Fireworks", cv)
        self.ob.visible_shadow = False
        self.ob.hide_render = True
        bpy.context.scene.collection.objects.link(self.ob)
        self.mod = self.ob.modifiers.new("Fireworks", "NODES")
        # where the machines' names are, seen from the camera (Party.update, every frame): no sparkle on them
        self.keep = bpy.data.meshes.new("Firework keep-out")
        keep = bpy.data.objects.new("Firework keep-out", self.keep)   # (not in the scene either)
        self.mod.node_group, self.k_time, self.k_eye, self.k_hat = self.tree(seeds, m, keep)
        # before the party only a release shows: from its shell's climb to its end
        self.early = [(t, end, rise) for t, _, _, _, _, _, end, rise, _, _ in releases()]

    @staticmethod
    def life(kind):
        return {"letters": (OUT - SHUT) - .3, "version": 2.4}.get(
            kind, LIFE * {"willow": 1.5, "heart": 1.7, "palm": 1.2, "chrysanthemum": 1.15, "crackle": .8}.get(kind, 1.0))

    @staticmethod
    def tree(seeds, mat, keep):
        """The node tree: the seeds, at the time it is given, as curves. Its group, and its inputs' keys."""
        import bpy
        from .gn import Expr
        ng = bpy.data.node_groups.new("Fireworks", "GeometryNodeTree")
        io = ng.interface
        io.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        k_time = io.new_socket("Time", in_out="INPUT", socket_type="NodeSocketFloat").identifier
        k_eye = io.new_socket("Eye", in_out="INPUT", socket_type="NodeSocketVector").identifier
        k_hat = io.new_socket("Hat", in_out="INPUT", socket_type="NodeSocketFloat").identifier
        io.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        E = Expr(ng)
        gi, go = E.node("NodeGroupInput"), E.node("NodeGroupOutput")
        T, eye, hat = gi.outputs["Time"], gi.outputs["Eye"], gi.outputs["Hat"]
        A = E.attr
        V = lambda name: E.attr(name, "FLOAT_VECTOR")   # noqa: E731
        K = E.math("FLOOR", E.add(E.mul(T, shots.FPS), .5))   # the frame: the same at each step of the motion blur

        def rnd(i, seed):   # 0..1, the same for the same id and seed (whole numbers), another for another
            nd = E.node("FunctionNodeRandomValue", data_type="FLOAT")
            E.wire(nd.inputs["ID"], i)
            E.wire(nd.inputs["Seed"], seed)
            out = [s for s in nd.outputs if s.enabled and s.type == "VALUE"]
            assert len(out) == 1, [(s.identifier, s.enabled, s.type) for s in nd.outputs]
            return out[0]

        def held(k, seed):   # a seed that changes every k frames; each use its own (seeds 20000 apart)
            return E.add(E.math("FLOOR", E.div(K, k)), seed)

        def where(tu):   # out from the burst, slowing, and falling; a shell climbing to it
            flown = E.scale(V("d"), E.sub(1.0, E.exp(E.mul(E.mul(-1.0, A("k")), tu))))
            drop = E.add(E.mul(A("g"), E.pow(E.max(E.sub(tu, A("h")), 0.0), 2.0)),
                         E.mul(A("s"), E.pow(E.div(E.max(E.mul(-1.0, tu), 0.0), RISE), 1.6)))
            return E.vsub(E.vadd(V("c"), flown), E.xyz(z=drop))

        z = lambda v: E.node("ShaderNodeSeparateXYZ", [("Vector", v)]).outputs["Z"]   # noqa: E731
        info = E.node("GeometryNodeObjectInfo", transform_space="ORIGINAL")
        info.inputs["Object"].default_value = seeds
        names = E.node("GeometryNodeObjectInfo", transform_space="ORIGINAL")
        names.inputs["Object"].default_value = keep
        names = E.node("GeometryNodeMeshToPoints", [("Mesh", names.outputs["Geometry"])]).outputs[0]

        def clear_of_names(p):   # 0 within LABEL of a machine's name as the camera sees it, 1 from twice that
            near = E.node("GeometryNodeProximity", target_element="POINTS")
            E.wire(near.inputs[0], names)
            E.wire(next(s for s in near.inputs if s.name in ("Sample Position", "Source Position")),
                   E.vec("NORMALIZE", E.vsub(p, eye)))   # (both on a sphere a metre round the eye: apart, in radians)
            return E.clamp(E.div(E.sub(E.mul(near.outputs["Distance"], 180 / math.pi), LABEL), LABEL))

        pts = E.node("GeometryNodeMeshToPoints", [("Mesh", info.outputs["Geometry"])]).outputs[0]
        pts = E.store(pts, "sid", E.node("GeometryNodeInputIndex").outputs[0])
        pts = E.store(pts, "clear", clear_of_names(where(E.sub(T, A("t0")))))
        seeds_all = pts

        # every spark at its head: how long since its burst, whether it burns, how bright, in what colour (a burst
        # once breathed as one, .85 on average; now each spark flickers on its own, below)
        tau, life, h = E.sub(T, A("t0")), A("life"), A("h")
        alive = E.mul(E.gt(tau, E.sub(A("a0"), 1e-6)), E.lt(tau, E.add(life, 1e-6)))
        glow = E.pow(E.max(E.sub(1.0, E.div(E.max(E.sub(tau, h), 0.0), E.sub(life, h))), 0.0), 1.5)
        flash = E.add(1.0, E.mul(3.0, E.exp(E.mul(-9.0, E.max(tau, 0.0)))))   # (not before: a burst ten seconds off
        # flashed so brightly it came out not a number, and its sparks were never let go)
        hot = E.mul(E.mul(glow, flash), E.mul(A("warm"), .85))
        blink = E.mul(E.lt(E.fract(E.add(E.mul(T, 14.0), A("jit"))), .45), 1.8)        # a strobe blinks
        hot = E.mul(hot, E.add(1.0, E.mul(E.mul(A("strobe"), E.gt(tau, .35)), E.sub(blink, 1.0))))
        hot = E.mul(hot, E.clamp(E.div(E.sub(E.add(A("end"), .25), T), .25)))   # out over a quarter second at its end
        hot0 = hot   # (and so its pop's rays)
        # a crackling spark pops, white (but not on a machine's name), and a small low burst's is gone, white all
        # over as it swells to it; a chrysanthemum's or a palm's burns on after it, dimmer, so the burst keeps its
        # body, and pops at once, white only at its head, so its colour stays its own (sharp)
        cr, sharp = A("crackle"), E.gt(A("after"), 0.0)
        pop = E.div(E.sub(E.div(tau, life), E.add(A("pop0"), E.mul(A("popw"), A("own")))), .05)
        bang = E.mul(E.mul(A("bang"), E.exp(E.mul(-3.0, E.abs(pop)))),
                     E.mul(E.mix(E.gt(pop, -1.0), E.gt(pop, 0.0), sharp), E.lt(pop, 1.0)))
        past = E.sub(1.0, E.lt(pop, 1.0))
        hot = E.mul(hot, E.mul(E.add(1.0, E.mul(E.mul(cr, A("clear")), bang)),
                               E.sub(1.0, E.mul(E.mul(cr, E.sub(1.0, A("after"))), past))))
        hot = E.mix(hot, .5, A("shell"))
        head = E.vmix(V("rgb"), V("second"), E.clamp(E.div(E.sub(E.div(tau, life), .35), .15)))   # a peony turns
        head = E.vmix(head, (1.0, 1.0, .9), E.mul(E.mul(cr, A("clear")), E.mul(E.lt(E.abs(pop), 1.0), E.sub(1.0, sharp))))
        gone = E.node("GeometryNodeDeleteGeometry", [("Geometry", pts),
                                                     ("Selection", E.where(E.mul(alive, hot), .003, "LESS_EQUAL"))],
                      domain="POINT")
        pts = E.store(gone.outputs[0], "tau", tau)
        pts = E.store(pts, "pp", E.mul(E.mul(cr, A("clear")), E.div(bang, E.max(A("bang"), 1e-4))))   # (its pop, 0..1)
        pts = E.store(pts, "hot", hot)
        pts = E.store(pts, "pw", E.mul(E.mul(E.mul(cr, A("clear")), sharp),
                                       E.mul(E.exp(E.mul(-3.0, pop)), E.mul(E.gt(pop, 0.0), E.lt(pop, 1.0)))))
        # how it sparkles, none of it down by the faces' top row (a high burst's, a drawing's) nor on a machine's
        # name: how far from those (safe: over TOP_ROW within BAND, past it high in its burst; and clear of the
        # names), each spark's own flicker on twos, and as it dies (late) its twinkle, and on a few frames, more of
        # them high in the sky and on the open hat, a flitter: a flare, lighter (in its own colour) and a little bigger
        sid = A("sid")
        now = where(tau)
        px, py, pz = E.node("ShaderNodeSeparateXYZ", [("Vector", E.vsub(now, shots.SKY_CENTRE))]).outputs
        el = E.mul(E.math("ARCTAN2", pz, E.vec("LENGTH", E.xyz(px, py))), 180 / math.pi)
        over = E.clamp(E.div(E.sub(el, TOP_ROW), 3.0))                                   # within BAND: over the faces
        zr = E.div(E.sub(z(now), z(V("c"))), E.max(A("rad"), 1e-4))
        high_in = E.clamp(E.div(E.add(zr, .6), .4))                                        # past it: high in its burst
        band = E.lt(E.abs(E.mul(E.math("ARCTAN2", px, py), 180 / math.pi)), BAND)
        pts = E.store(pts, "safe", E.mul(E.sub(1.0, E.mul(A("fade"), E.sub(1.0, E.mix(high_in, over, band)))),
                                         clear_of_names(now)))
        safe = A("safe")
        late = E.clamp(E.div(E.sub(E.sub(tau, h), .2), .25))
        pts = E.store(pts, "flick", E.add(1.0, E.mul(E.mul(A("flk"), safe), E.sub(E.mul(2.0, rnd(sid, held(2, 0))), 1.0))))
        twk = E.add(1.0, E.mul(E.mul(E.mul(A("tw"), late), safe),
                               E.sub(E.mul(2.0, rnd(sid, held(A("step"), 20000))), 1.0)))
        often = E.mul(A("flit"), E.add(E.add(.08, E.mul(.08, E.clamp(E.div(E.sub(el, 52.0), 2.0)))), E.mul(.18, hat)))
        fl = E.mul(E.gt(rnd(sid, E.add(K, 40000)), E.sub(1.0, often)), E.mul(late, safe))
        pts = E.store(pts, "fl", fl)
        pts = E.store(pts, "tw_h", E.mul(twk, E.add(1.0, E.mul(2.0, A("fl")))))   # (its light)
        pts = E.store(pts, "tw_a", E.mul(twk, E.add(1.0, E.mul(1.5, A("fl")))))   # (and how much of it shows)
        pts = E.store(pts, "hue", head, "FLOAT_VECTOR")   # (its own colour, for its glint)
        pts = E.store(pts, "head", E.vmix(head, (1.0, 1.0, .92), E.mul(WHITEN, A("fl"))), "FLOAT_VECTOR")

        # its streak: n points back along its path, burning out (w) and thinning (rw) to the tail, from a head a
        # little wider than the streak, round and hot
        dup = E.node("GeometryNodeDuplicateElements", [("Geometry", pts), ("Amount", A("n"))], domain="POINT")
        main = E.store(dup.outputs["Geometry"], "u",
                       E.div(dup.outputs["Duplicate Index"], E.max(E.sub(A("n"), 1.0), 1.0)))
        u = A("u")
        main = E.store(main, "w", E.pow(E.sub(1.0, u), E.add(1.4, E.mul(1.6, A("trail")))))   # a long one sooner
        # a gold tail glitters: it is cut into beads, each where in the sky it was shed (by its time along the
        # path), and every two frames each bead flares white-gold, bigger, or dims (BEADS: a fifth flare; a willow's
        # others all but go out and from sight, so its tails read broken, a chrysanthemum's only dim, so it keeps its
        # body); only where its tail is gold (a chrysanthemum's coloured cone stays whole) and clear of a name;
        # the head twinkles; and none of it ever so bright the lens streaks it (heat 1.1 of the streak's 1.167),
        # unless the burst's own flash was
        tu = E.max(E.sub(A("tau"), E.mul(u, A("trail"))), A("a0"))
        bead = E.math("FLOOR", E.div(tu, E.max(A("bead"), 1e-4)))
        br = E.gt(rnd(E.add(E.mul(sid, 128.0), bead), held(2, 60000)), .78)
        gl = E.mul(E.mul(E.mul(A("glitter"), E.gt(A("tau"), .25)), E.mul(E.gt(u, .08), safe)),
                   E.mul(E.clamp(E.div(E.sub(u, A("gold0")), .2)), clear_of_names(where(tu))))
        main = E.store(main, "gl", E.mul(gl, br))   # (a flaring bead)
        m = E.add(1.0, E.mul(gl, E.sub(E.add(A("dark"), E.mul(E.sub(A("flare"), A("dark")), br)), 1.0)))
        headw = E.exp(E.mul(-12.0, u))
        main = E.store(main, "veil", E.mul(E.mul(E.sub(1.0, E.mul(E.mul(A("veilk"), gl), E.sub(1.0, br))),
                                                 E.add(1.0, A("gl"))),
                                           E.add(1.0, E.mul(E.sub(A("tw_a"), 1.0), headw))))
        sp = E.mul(E.mul(A("flick"), m), E.add(1.0, E.mul(E.sub(A("tw_h"), 1.0), headw)))
        heat0 = E.mul(A("hot"), A("w"))
        main = E.store(main, "spark", E.min(sp, E.max(1.0, E.div(1.1, E.max(heat0, 1e-4)))))
        main = E.store(main, "rw", E.mul(E.mul(E.mul(E.pow(E.sub(1.0, u), .7), E.add(1.0, E.mul(.4, E.exp(E.mul(-30.0, u))))),
                                               E.add(1.0, E.mul(E.add(E.mul(1.4, A("fl")), E.mul(POP_SWELL, A("pp"))),
                                                                E.exp(E.mul(-30.0, u))))),
                                         E.add(1.0, E.mul(.9, A("gl")))))
        col = E.vmix(E.vmix(V("head"), V("tail"), u), (1.0, .95, .85), E.mul(.5, A("gl")))
        main = E.store(main, "Col", E.vmix(col, (1.0, 1.0, .9), E.mul(A("pw"), headw)), "FLOAT_VECTOR")   # (a pop)

        # a pop's rays: three to five tiny white streaks out from where a crackling spark popped, each its own
        # length, for a sixth of a second (from all the seeds: a small low burst's spark is gone a moment after
        # its pop); none on a machine's name
        a = E.sub(tau, E.mul(E.add(A("pop0"), E.mul(A("popw"), A("own"))), life))   # seconds since its pop
        sel = E.mul(E.mul(E.mul(A("crackle"), E.gt(a, -1e-4)), E.mul(E.lt(a, .16), E.lt(tau, life))),
                    E.mul(E.gt(hot0, .003), E.gt(A("clear"), .5)))
        md = E.node("GeometryNodeDuplicateElements", [("Geometry", seeds_all), ("Selection", E.where(sel)),
                                                      ("Amount", 10)], domain="POINT")
        j = md.outputs["Duplicate Index"]
        kk = E.math("FLOOR", E.div(j, 2.0))   # which ray
        uu = E.sub(j, E.mul(2.0, kk))         # its head (0) or its tail (1)
        ray = E.add(E.mul(sid, 8.0), kk)
        way = E.vec("NORMALIZE", E.xyz(*[E.sub(E.mul(2.0, rnd(ray, s)), 1.0) for s in (11, 12, 13)]))
        short = E.sub(1.0, E.mul(.6, uu))
        rays = E.lt(kk, E.add(3.0, E.math("FLOOR", E.mul(rnd(sid, 14), 2.999))))   # (3 to 5 of them)
        micro = E.store(md.outputs["Geometry"], "tau", tau)   # (Join would leave it 0: the burst's centre)
        micro = E.store(micro, "hot", hot0)
        micro = E.store(micro, "w", E.mul(E.mul(E.mul(3.2, E.sub(1.0, E.div(a, .16))), short), rays))
        micro = E.store(micro, "u", uu)
        micro = E.store(micro, "rw", E.mul(.95, short))
        micro = E.store(micro, "lag", a)
        micro = E.store(micro, "off", E.scale(way, E.mul(E.mul(E.mul(A("rho"), E.sub(1.0, E.exp(E.div(a, -.04)))), short),
                                                         E.add(.6, E.mul(.8, rnd(ray, 15))))), "FLOAT_VECTOR")
        micro = E.store(micro, "micro", 1.0)
        micro = E.store(micro, "spark", 1.0)
        micro = E.store(micro, "veil", 1.0)
        micro = E.store(micro, "Col", (1.0, 1.0, .9), "FLOAT_VECTOR")
        micro = E.store(micro, "sid", E.add(3e6, ray))   # (last: the rest read the spark's own)

        # a pop's flash: a round white disc facing the camera where the spark popped, for a frame or two, a strip
        # up through it as wide as the disc there (a strip of width, so a disc of points along it)
        fsel = E.mul(sel, E.lt(a, POP_FOR))
        fd = E.node("GeometryNodeDuplicateElements", [("Geometry", seeds_all), ("Selection", E.where(fsel)),
                                                      ("Amount", 9)], domain="POINT")
        xf = E.sub(E.div(fd.outputs["Duplicate Index"], 4.0), 1.0)   # (-1 to 1, up through it)
        lookf = E.vec("NORMALIZE", E.vsub(where(tau), eye))
        upf = E.vec("CROSS_PRODUCT", E.vec("NORMALIZE", E.vec("CROSS_PRODUCT", lookf, (0.0, 0.0, 1.0))), lookf)
        fr = E.mul(POP_FLASH, E.sub(1.0, E.mul(.4, E.div(a, POP_FOR))))   # (as wide, shrinking a little)
        flash_ = E.store(fd.outputs["Geometry"], "tau", tau)
        flash_ = E.store(flash_, "hot", 1.0)
        flash_ = E.store(flash_, "w", E.mul(E.min(1.1, E.max(.6, E.mul(3.0, hot0))),
                                            E.pow(E.clamp(E.sub(1.0, E.div(a, POP_FOR))), .5)))
        flash_ = E.store(flash_, "u", E.mul(.5, E.add(xf, 1.0)))
        flash_ = E.store(flash_, "rw", E.mul(fr, E.math("SQRT", E.max(E.sub(1.0, E.mul(xf, xf)), .02))))
        flash_ = E.store(flash_, "lag", a)
        flash_ = E.store(flash_, "off", E.scale(upf, E.mul(E.mul(E.vec("DISTANCE", where(tau), eye), math.radians(STREAK)),
                                                         E.mul(E.mul(fr, xf), A("thick")))), "FLOAT_VECTOR")
        flash_ = E.store(flash_, "micro", 1.0)
        flash_ = E.store(flash_, "spark", 1.0)
        flash_ = E.store(flash_, "veil", 1.0)
        flash_ = E.store(flash_, "Col", (1.0, 1.0, .9), "FLOAT_VECTOR")
        flash_ = E.store(flash_, "sid", E.add(4e6, sid))   # (last)

        # a glint: on a frame, some of the flittering heads (a new few every frame, so the burst twinkles) are a
        # four-pointed star facing the camera, two strokes through the head, white-hot at its core and the burst's
        # own colour out along its arms, none so bright the lens streaks it; only where the head flitters in full,
        # so never by the faces or on a name, and its arms shorter the nearer it comes to them
        young = E.mul(E.gt(E.mul(E.clamp(E.div(E.sub(A("tau"), EARLY_FROM), .2)), A("safe")), .5),
                      E.lt(rnd(sid, E.add(K, 110000)), E.mul(EARLY_GLINT, A("flit"))))
        gsel = E.max(E.mul(E.gt(A("fl"), .5), E.lt(rnd(sid, E.add(K, 80000)), GLINT)), young)
        gd = E.node("GeometryNodeDuplicateElements", [("Geometry", pts), ("Selection", E.where(gsel)), ("Amount", 8)],
                    domain="POINT")
        j = gd.outputs["Duplicate Index"]
        kk = E.math("FLOOR", E.div(j, 2.0))   # which arm
        uu = E.sub(j, E.mul(2.0, kk))         # its root (0) or its tip (1)
        look = E.vec("NORMALIZE", E.vsub(now, eye))
        across = E.vec("NORMALIZE", E.vec("CROSS_PRODUCT", look, (0.0, 0.0, 1.0)))
        up = E.vec("CROSS_PRODUCT", across, look)
        turn = E.add(E.mul(kk, math.pi / 2), E.add(.35, E.mul(.3, rnd(sid, E.add(K, 90000)))))
        arm = E.vadd(E.scale(across, E.math("COSINE", turn)), E.scale(up, E.math("SINE", turn)))
        reach_g = E.mul(E.mul(E.vec("DISTANCE", now, eye), math.radians(GLINT_DEG)),
                        E.mul(E.mul(E.mul(E.add(.55, E.mul(.9, rnd(E.add(E.mul(sid, 4.0), kk), E.add(K, 100000)))),
                                          E.add(.65, E.mul(.7, rnd(sid, E.add(K, 120000))))), uu),
                              E.mul(E.clamp(E.mul(2.0, E.sub(A("safe"), .5))), E.div(A("thick"), THICK))))
        core = E.min(1.1, E.max(.6, E.mul(3.0, A("hot"))))
        glint = E.store(gd.outputs["Geometry"], "w", E.mul(core, E.sub(1.0, E.mul(.85, uu))))
        glint = E.store(glint, "hot", 1.0)
        glint = E.store(glint, "u", uu)
        glint = E.store(glint, "rw", E.sub(1.6, E.mul(1.3, uu)))
        glint = E.store(glint, "lag", 0.0)
        glint = E.store(glint, "off", E.scale(arm, reach_g), "FLOAT_VECTOR")
        glint = E.store(glint, "micro", 1.0)
        glint = E.store(glint, "spark", 1.0)
        glint = E.store(glint, "veil", 1.0)
        glint = E.store(glint, "Col", E.vmix(V("hue"), (1.0, 1.0, .95), E.mul(.6, E.sub(1.0, uu))), "FLOAT_VECTOR")
        glint = E.store(glint, "sid", E.add(5e6, E.add(E.mul(A("sid"), 4.0), kk)))   # (last)
        join = E.node("GeometryNodeJoinGeometry")
        E.links.new(main, join.inputs[0])
        E.links.new(micro, join.inputs[0])
        E.links.new(glint, join.inputs[0])
        E.links.new(flash_, join.inputs[0])

        # (a streak's lag, off and micro are 0: Join leaves them so)
        mu = A("micro")
        tu = E.max(E.sub(E.sub(A("tau"), E.mul(E.mul(A("u"), A("trail")), E.sub(1.0, mu))), A("lag")), A("a0"))
        at = where(tu)
        # the head a little past the point, the way it flies (up, if it hangs still): a spark that hangs in a
        # drawing is a round dot, not nothing
        ahead = E.vec("NORMALIZE", E.vadd(E.vsub(at, where(E.max(E.sub(tu, .02), A("a0")))), (0.0, 0.0, 1e-4)))
        reach = E.mul(E.mul(E.vec("DISTANCE", at, eye), math.radians(STREAK)),
                      E.mul(E.mul(E.lt(A("u"), 1e-3), A("thick")), E.sub(1.0, mu)))
        at = E.vadd(E.vadd(at, E.scale(ahead, reach)), V("off"))
        geo = E.node("GeometryNodeSetPosition", [("Geometry", join.outputs[0]), ("Position", at)]).outputs[0]
        geo = E.store(geo, "heat", E.mul(A("hot"), A("w")))
        geo = E.node("GeometryNodePointsToCurves", [("Points", geo), ("Curve Group ID", A("sid")),
                                                    ("Weight", A("u"))]).outputs[0]
        pos = E.node("GeometryNodeInputPosition").outputs[0]
        wide = E.mul(E.mul(E.vec("DISTANCE", pos, eye), math.radians(STREAK)), E.mul(A("rw"), A("thick")))   # seen
        geo = E.node("GeometryNodeSetCurveRadius", [("Curve", geo), ("Radius", wide)]).outputs[0]
        geo = E.node("GeometryNodeSetMaterial", [("Geometry", geo), ("Material", mat)]).outputs[0]
        E.links.new(geo, go.inputs[0])
        return ng, k_time, k_eye, k_hat

    def update(self, tc, eye=None, names=()):
        """tc: seconds into the party (negative: before it, when only a release shows); eye: where the camera is
        (a streak is as wide, seen from it, near or far); names: points along the machines' names that show (no
        sparkle on them)."""
        import numpy as np
        on = tc >= 0 or any(t - rise - .05 <= tc <= end + .25 for t, end, rise in self.early)
        self.ob.hide_render = not on
        if not on:
            return
        eye = [float(x) for x in (eye if eye is not None else shots.SKY_CENTRE)]
        self.mod[self.k_time] = float(tc)
        self.mod[self.k_eye] = eye
        # the names, as the eye sees them: on a sphere a metre round it (and one straight down, under the ground,
        # so there is always one)
        p = np.array([(0.0, 0.0, -1.0)] + [tuple(q) for q in names], dtype=float)
        p[1:] -= eye
        p /= np.linalg.norm(p, axis=1)[:, None] + 1e-12
        self.keep.clear_geometry()
        self.keep.vertices.add(len(p))
        self.keep.vertices.foreach_set("co", p.astype(np.float32).ravel())
        self.keep.update()
        # the open hat, as it is on the frame (the same at each step of the motion blur): the heads flare on it
        t = shots.start("party") + round(tc * shots.FPS) / shots.FPS
        self.mod[self.k_hat] = math.exp(-shots._since(shots.beats()["hat"], t)[0] / .07)
        self.ob.update_tag()
