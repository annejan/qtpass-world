"""The party: the lock's beats, and fireworks in the sky round it once it is open, on the song's bars.

From the downbeat on which the lock swings open to the one on which it snaps shut, a burst goes off on every
first and third beat and a small one on the and of four, and the last bar is a salvo; as it snaps shut, one
shell high over the lock bursts into the name, QtPass, in gold, that hangs a moment and rains down slowly over
the crowd until the film ends; and two bars on, as the bells ring the chord once more, a heart on either side. They burst in the free
sky above the crowd of faces and low beside the end title, each in a colour of the stars. The timing and
schedule() are plain Python (audio.py hears the same bursts, padlock.py keeps the same beats); Party draws
them in Blender.
"""
import colorsys
import math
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
DIM = {"letters": .35, "heart": .55}   # how bright a drawing's sparks burn, of a burst's
# a spark and where it was a moment ago (seconds), and how bright each of those is; a palm's comets drag long tails
TRAILS = {None: ((0, .05, .1, .16), (1, .5, .28, .14)),
          "palm": (tuple(i * .022 for i in range(18)), tuple(1.7 * (1 - i / 18) ** 1.3 for i in range(18)))}


def schedule():
    """[(film seconds into the party, kind, (x, y, z), radius in metres, rgb)], kind "peony", "palm", "strobe" or
    "willow", and at the end "letters" and "heart". The same every time."""
    rnd = random.Random(2026)
    beats = []
    for bar in range(OPEN_BAR, SHUT_BAR):
        hits = ((0, True), (2, True), (3.5, False))
        if bar == SHUT_BAR - 1:   # the last bar: a salvo, an eighth apart
            hits = tuple((b / 2, True) for b in range(7))
        beats += [(bar * shots.BAR + b * shots.BEAT, big) for b, big in hits]
    out, odd = [], 0
    for n, (t, big) in enumerate(beats):
        if n % 3 == 2 or not big:   # low, beside the title, behind the mesas' rim
            az = rnd.choice((-1, 1)) * rnd.uniform(25, 44)
            el = rnd.uniform(13, 19)
        else:                       # high, above the faces, and to one side of the lock: not over it, or its
            az = rnd.choice((-1, 1)) * rnd.uniform(20, 40)   # sparks would fall across the shackle as it swings
            el = rnd.uniform(45, 51)
        a, e = math.radians(az), math.radians(el)
        c = (shots.SKY_CENTRE[0] + NEAR * math.sin(a) * math.cos(e), shots.SKY_CENTRE[1] + NEAR * math.cos(a) * math.cos(e),
             shots.SKY_CENTRE[2] + NEAR * math.sin(e))
        kind = "willow" if rnd.random() < .22 else "odd" if rnd.random() < .25 else "peony"
        if kind == "odd":   # (once a flat ring, which looked like a hoop on a stick) a palm or a strobe, in turn
            kind, odd = ("palm", "strobe")[odd % 2], odd + 1
        hue = rnd.random() if kind != "willow" else 0.0   # (drawn for a palm and a strobe too, as for the ring
        rgb = ((1.0, .78, .4) if kind == "willow" else (1.0, .7, .32) if kind == "palm"   # they were: the bursts
               else (.92, .95, 1.0) if kind == "strobe" else colorsys.hsv_to_rgb(hue, .55, 1.0))   # after stay put)
        r = NEAR * math.tan(math.radians(rnd.uniform(4.5, 6.5) if big else rnd.uniform(2.6, 3.4)))
        out.append((t, kind, c, r, rgb))
    # the lock snaps shut: one shell high over it bursts into the name, in gold, and rains down slowly
    out.append((SHUT, "letters", sky(0, 53.5), NEAR * math.tan(math.radians(15)), (1.0, .72, .3)))
    # and two bars on, as the bells ring the chord once more: a heart on either side, an eighth apart
    for k, az in enumerate((-39, 39)):
        out.append((SHUT + 2 * BAR + k * BEAT / 2, "heart", sky(az, 51), NEAR * math.tan(math.radians(5)), (1.0, .35, .55)))
    return out


def sky(az, el):
    """A point in the sky this side of the stars, az and el in degrees from the dome's centre."""
    a, e = math.radians(az), math.radians(el)
    return (shots.SKY_CENTRE[0] + NEAR * math.sin(a) * math.cos(e), shots.SKY_CENTRE[1] + NEAR * math.cos(a) * math.cos(e),
            shots.SKY_CENTRE[2] + NEAR * math.sin(e))


def shape(kind, rnd):
    """Where the sparks of a burst that draws something end up: (x, y) in -1..1 across, y up."""
    if kind == "heart":   # its outline
        n = 110
        out = []
        for i in range(n):
            u = math.tau * i / n
            out.append((16 * math.sin(u) ** 3 / 17, (13 * math.cos(u) - 5 * math.cos(2 * u) - 2 * math.cos(3 * u)
                                                     - math.cos(4 * u) + 2) / 17))
        return out
    # the name, in Lato Bold, dotted: a jittered grid over its strokes
    import os
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(os.path.join(os.path.dirname(shots.__file__), "assets", "fonts", "Lato-Bold.ttf"), 200)
    x0, y0, x1, y1 = font.getbbox("QtPass")
    im = Image.new("L", (x1 - x0 + 20, y1 - y0 + 20))
    ImageDraw.Draw(im).text((10 - x0, 10 - y0), "QtPass", fill=255, font=font)
    w, h = im.size
    px = im.load()
    out, step = [], 7
    for y in range(0, h, step):
        for x in range(0, w, step):
            jx, jy = x + rnd.uniform(-2, 2), y + rnd.uniform(-2, 2)
            if 0 <= jx < w and 0 <= jy < h and px[int(jx), int(jy)] > 128:
                out.append(((2 * jx / w - 1), (1 - 2 * jy / h) * h / w))
    return out


class Party:
    """The sparks: a small octahedron each, with a short trail behind it, glowing in its burst's colour."""

    def __init__(self):
        import bpy
        import numpy as np
        from .sky import node
        self.np = np
        rnd = random.Random(15)
        self.bursts = []
        for t, kind, c, r, rgb in schedule():
            n = 12 if kind == "palm" else 140 if kind == "strobe" else 120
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
            # each spark of a drawing drips at its own pace; each of a strobe blinks at its own (a phase)
            fall = np.array([rnd.uniform(.6, 1.4) if kind != "strobe" else rnd.random() for _ in d])
            self.bursts.append((t, kind, np.array(c), r, np.array(d, dtype=float), rgb, fall))
        m = bpy.data.materials.new("Firework")
        nt = m.node_tree
        nt.nodes.clear()
        out = node(nt, "ShaderNodeOutputMaterial", (400, 0))
        em = node(nt, "ShaderNodeEmission", (200, 0))
        ca = node(nt, "ShaderNodeAttribute", (-200, 100), attribute_name="Col")
        ha = node(nt, "ShaderNodeAttribute", (-200, -100), attribute_name="heat")
        mul = node(nt, "ShaderNodeMath", (0, -100), operation="MULTIPLY")
        mul.inputs[1].default_value = 60.0
        nt.links.new(ha.outputs["Fac"], mul.inputs[0])
        nt.links.new(ca.outputs["Color"], em.inputs["Color"])
        nt.links.new(mul.outputs[0], em.inputs["Strength"])
        nt.links.new(em.outputs[0], out.inputs[0])
        self.mat = m
        self.ob = None
        self.size = NEAR * math.tan(math.radians(.1))

    @staticmethod
    def life(kind):
        return {"letters": (OUT - SHUT) - .3}.get(kind, LIFE * {"willow": 1.4, "heart": 1.7, "palm": 1.2}.get(kind, 1.0))

    HOLD = {"letters": 1.8, "heart": .6}   # seconds a drawing hangs in the sky before it drips

    def sparks(self, tau, kind, c, r, d, jit):
        """Where a burst's sparks are tau seconds after it goes off, and how bright (0..1)."""
        if kind in self.HOLD:   # out from the shell to their place in the drawing, a moment there, then down
            hold = self.HOLD[kind]
            k, fall = {"letters": (4.5, .025), "heart": (3.5, .22)}[kind]   # the name drips, but stays over the lock
            p = c + d * r * (1 - math.exp(-k * tau))
            drop = max(tau - hold, 0.0)
            p[:, 2] -= .5 * r * fall * drop * drop * jit
            glow = 1.0 if tau < hold else max(1 - (tau - hold) / (self.life(kind) - hold), 0.0) ** 1.5
            return p, glow
        k, fall = {"willow": (2.6, 1.1), "palm": (1.2, .9)}.get(kind, (1.6, .55))
        r = r * (1.5 if kind == "palm" else 1.0)   # a palm's few fronds reach further than a peony's sparks
        p = c + d * r * (1 - math.exp(-k * tau))
        p[:, 2] -= .5 * r * fall * tau * tau
        return p, max(1 - tau / self.life(kind), 0.0) ** 1.5

    def update(self, tc):
        """tc: seconds into the party (negative: not yet)."""
        import bpy
        np = self.np
        pts, cols, heat = [], [], []
        for t0, kind, c, r, d, rgb, jit in self.bursts if tc >= 0 else ():
            tau = tc - t0
            if -RISE <= tau < 0:   # the shell climbing to it, a spark and its tail
                for j, lag in enumerate((0, .04, .08, .12)):
                    u = max(tau - lag + RISE, 0) / RISE
                    pts.append(c - np.array([0, 0, 2.2 * r * (1 - u) ** 1.6]))
                    cols.append((1, .85, .6))
                    heat.append(.5 * (1 - j / 4))
                continue
            if tau < 0 or tau > self.life(kind):
                continue
            flicker = .75 + .25 * math.sin(tc * 31 + t0 * 7)
            # a strobe's sparks blink, each in its own time, once the first flash is over
            blink = (np.where((tc * 14 + jit) % 1.0 < .45, 1.8, 0.0) if kind == "strobe" and tau > .35
                     else np.ones(len(d)))
            lags, weights = TRAILS.get(kind, TRAILS[None])
            for j, lag in enumerate(lags):   # the spark, and where it was a moment ago
                if tau - lag < 0:
                    break
                p, glow = self.sparks(tau - lag, kind, c, r, d, jit)
                if glow <= 0:
                    break
                flash = 1 + 3 * math.exp(-tau * 9)
                warm = DIM.get(kind, 1.0)   # a drawing's sparks close together: dimmer each, or they burn white
                for q, b in zip(p, blink):
                    if b <= 0:
                        continue
                    pts.append(q)
                    cols.append(rgb)
                    heat.append(glow * flash * flicker * warm * b * weights[j])
        if self.ob is not None:
            me = self.ob.data
            bpy.data.objects.remove(self.ob)
            bpy.data.meshes.remove(me)   # or one mesh a frame is left behind
            self.ob = None
        if not pts:
            return
        s = self.size
        oct_v = np.array([(s, 0, 0), (-s, 0, 0), (0, s, 0), (0, -s, 0), (0, 0, s), (0, 0, -s)])
        oct_f = np.array([(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)])
        P = np.asarray(pts)
        verts = (P[:, None, :] + oct_v[None, :, :]).reshape(-1, 3)
        faces = (oct_f[None, :, :] + 6 * np.arange(len(P))[:, None, None]).reshape(-1, 3)
        me = bpy.data.meshes.new("Fireworks")
        me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        c4 = np.ones((len(verts), 4), dtype=np.float32)
        c4[:, :3] = np.repeat(np.asarray(cols, dtype=np.float32), 6, axis=0)
        ca.data.foreach_set("color", c4.ravel())
        ha = me.attributes.new("heat", "FLOAT", "POINT")
        ha.data.foreach_set("value", np.repeat(np.asarray(heat, dtype=np.float32), 6))
        me.materials.append(self.mat)
        self.ob = bpy.data.objects.new("Fireworks", me)
        self.ob.visible_shadow = False
        bpy.context.scene.collection.objects.link(self.ob)
