"""The party: the lock's beats, and fireworks in the sky round it once it is open, on the song's bars.

From the downbeat on which the lock swings open to the one on which it snaps shut, a burst goes off on every
first and third beat and a small one on the and of four, and the last bar is a salvo; as it snaps shut, five
gold ones at once rain down slowly over the crowd until the film ends. They burst in the free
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
LOCK = SHUT - .25              # it starts down
CLOSE = LOCK - .6              # it starts to swing back
VOLLEY = BEAT / 4              # one machine's try to the next: a sixteenth
SPAN = 2 * BAR - 2 * BEAT      # the people's streaks, the first to the last
HEART = SWING + 2 * BEAT       # the first beat of the freed heart, then one every half bar
NEAR = shots.SKY_FAR * .8           # metres: this side of the stars
LIFE = 2.6                          # seconds a burst burns
RISE = .45                          # seconds a shell climbs before it bursts


def schedule():
    """[(film seconds into the party, kind, (x, y, z), radius in metres, rgb)], kind "peony", "ring" or
    "willow". The same every time."""
    rnd = random.Random(2026)
    beats = []
    for bar in range(OPEN_BAR, SHUT_BAR):
        hits = ((0, True), (2, True), (3.5, False))
        if bar == SHUT_BAR - 1:   # the last bar: a salvo, an eighth apart
            hits = tuple((b / 2, True) for b in range(7))
        beats += [(bar * shots.BAR + b * shots.BEAT, big) for b, big in hits]
    out = []
    for n, (t, big) in enumerate(beats):
        if n % 3 == 2 or not big:   # low, beside the title, behind the mesas' rim
            az = rnd.choice((-1, 1)) * rnd.uniform(25, 44)
            el = rnd.uniform(13, 19)
        else:                       # high, above the faces
            az = rnd.uniform(-40, 40)
            el = rnd.uniform(45, 51)
        a, e = math.radians(az), math.radians(el)
        c = (shots.SKY_CENTRE[0] + NEAR * math.sin(a) * math.cos(e), shots.SKY_CENTRE[1] + NEAR * math.cos(a) * math.cos(e),
             shots.SKY_CENTRE[2] + NEAR * math.sin(e))
        kind = "willow" if rnd.random() < .22 else "ring" if rnd.random() < .25 else "peony"   # "finale": the last
        rgb = (1.0, .78, .4) if kind == "willow" else colorsys.hsv_to_rgb(rnd.random(), .55, 1.0)
        r = NEAR * math.tan(math.radians(rnd.uniform(4.5, 6.5) if big else rnd.uniform(2.6, 3.4)))
        out.append((t, kind, c, r, rgb))
    # the lock snaps shut: one last salvo, all at once, gold, that rains down slowly over the crowd as it ends
    for az, el in ((-34, 46), (-17, 49), (0, 51), (17, 49), (34, 46)):
        a, e = math.radians(az), math.radians(el)
        c = (shots.SKY_CENTRE[0] + NEAR * math.sin(a) * math.cos(e), shots.SKY_CENTRE[1] + NEAR * math.cos(a) * math.cos(e),
             shots.SKY_CENTRE[2] + NEAR * math.sin(e))
        out.append((SHUT_BAR * shots.BAR, "finale", c, NEAR * math.tan(math.radians(7.0)), (1.0, .8, .45)))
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
            n = 70 if kind == "ring" else 220 if kind == "finale" else 120
            if kind == "ring":   # a ring that faces the plain, tilted a little
                tilt = rnd.uniform(-.5, .5)
                d = [(math.cos(u), math.sin(u) * math.sin(tilt), math.sin(u) * math.cos(tilt))
                     for u in (math.tau * i / n for i in range(n))]
            else:
                d = []
                for _ in range(n):
                    v = np.array([rnd.gauss(0, 1) for _ in range(3)])
                    d.append(v / (np.linalg.norm(v) + 1e-9) * rnd.uniform(.85, 1.0))
            self.bursts.append((t, kind, np.array(c), r, np.array(d, dtype=float), rgb))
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
        return LIFE * {"willow": 1.4, "finale": 2.4}.get(kind, 1.0)

    def sparks(self, tau, kind, c, r, d):
        """Where a burst's sparks are tau seconds after it goes off, and how bright (0..1)."""
        k, fall = {"willow": (2.6, 1.1), "finale": (2.2, .45)}.get(kind, (1.6, .55))
        p = c + d * r * (1 - math.exp(-k * tau))
        p[:, 2] -= .5 * r * fall * tau * tau
        return p, max(1 - tau / self.life(kind), 0.0) ** 1.5

    def update(self, tc):
        """tc: seconds into the party (negative: not yet)."""
        import bpy
        np = self.np
        pts, cols, heat = [], [], []
        for t0, kind, c, r, d, rgb in self.bursts if tc >= 0 else ():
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
            for j, lag in enumerate((0, .05, .1, .16)):   # the spark, and where it was a moment ago
                if tau - lag < 0:
                    break
                p, glow = self.sparks(tau - lag, kind, c, r, d)
                if glow <= 0:
                    break
                flash = 1 + 3 * math.exp(-tau * 9)
                for q in p:
                    pts.append(q)
                    cols.append(rgb)
                    heat.append(glow * flash * flicker * (1, .5, .28, .14)[j])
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
