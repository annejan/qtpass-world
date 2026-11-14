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
# how long a spark's streak is, seconds of its path behind it: a willow's and a chrysanthemum's long and gold
TRAIL = {"peony": .11, "chrysanthemum": .34, "willow": .8, "palm": .5, "strobe": .04, "crackle": .08,
         "letters": .07, "heart": .12}
GOLD_TAIL = {"chrysanthemum", "willow", "palm"}   # their streaks burn gold behind a coloured head
STREAK = .07    # degrees across, a spark's head


def schedule():
    """[(film seconds into the party, kind, (x, y, z), radius in metres, rgb)], kind "peony", "chrysanthemum",
    "palm", "strobe", "crackle" or "willow", and at the end "letters" and "heart". The same every time."""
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
        if kind == "peony":   # (a peony, and in turn a chrysanthemum; the small ones on the and of four crackle)
            kind = "crackle" if not big else ("peony", "chrysanthemum")[n % 2]
        hue = rnd.random() if kind != "willow" else 0.0   # (drawn for a palm and a strobe too, as for the ring
        rgb = ((1.0, .78, .4) if kind == "willow" else (1.0, .7, .32) if kind == "palm"   # they were: the bursts
               else (.92, .95, 1.0) if kind == "strobe" else (1.0, .9, .7) if kind == "crackle"
               else colorsys.hsv_to_rgb(hue, .85, 1.0))   # after stay put)
        r = NEAR * math.tan(math.radians(rnd.uniform(6.3, 9.0) if big else rnd.uniform(3.2, 4.2)))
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
    """The sparks, as fireworks are: each a streak, bright at its head and burning out along the path behind it,
    gold behind the coloured head of a willow, a chrysanthemum or a palm; a peony's sparks change colour half
    way; glitter twinkles in the long tails; the small bursts crackle at the end, every spark a pop."""

    def __init__(self):
        import bpy
        import numpy as np
        from .sky import node
        self.np = np
        rnd = random.Random(15)
        self.bursts = []
        for t, kind, c, r, rgb in schedule():
            n = 12 if kind == "palm" else 140 if kind == "strobe" else 90 if kind == "crackle" else 150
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
            # each spark's own: a drawing's drip, a strobe's blink, a crackle's moment to pop, glitter's phase
            fall = np.array([rnd.uniform(.6, 1.4) if kind != "strobe" else rnd.random() for _ in d])
            own = np.array([rnd.random() for _ in d])
            second = colorsys.hsv_to_rgb((colorsys.rgb_to_hsv(*rgb)[0] + .33 + .2 * rnd.random()) % 1.0, .85, 1.0)
            self.bursts.append((t, kind, np.array(c), r, np.array(d, dtype=float), rgb, fall, own, second))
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
        nt.links.new(mul.outputs[0], em.inputs["Strength"])
        alpha = node(nt, "ShaderNodeMath", (0, -300), operation="MULTIPLY")   # soft where it burns out
        alpha.inputs[1].default_value = 3.0
        alpha.use_clamp = True
        nt.links.new(ha.outputs["Fac"], alpha.inputs[0])
        tr = node(nt, "ShaderNodeBsdfTransparent", (300, 100))
        mix = node(nt, "ShaderNodeMixShader", (500, 0))
        nt.links.new(alpha.outputs[0], mix.inputs["Fac"])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        self.mat = m
        self.ob = None

    @staticmethod
    def life(kind):
        return {"letters": (OUT - SHUT) - .3}.get(kind, LIFE * {"willow": 1.5, "heart": 1.7, "palm": 1.2,
                                                                  "chrysanthemum": 1.15, "crackle": .8}.get(kind, 1.0))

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
        k, fall = {"willow": (2.6, 1.1), "palm": (1.2, .9), "chrysanthemum": (1.9, .7), "crackle": (2.2, .5)}.get(
            kind, (1.6, .55))
        r = r * (1.5 if kind == "palm" else .8 if kind == "crackle" else 1.0)
        tau = max(tau, 0.0)
        p = c + d * r * (1 - math.exp(-k * tau))
        p[:, 2] -= .5 * r * fall * tau * tau
        return p, max(1 - tau / self.life(kind), 0.0) ** 1.5

    def update(self, tc, eye=None):
        """tc: seconds into the party (negative: not yet); eye: where the camera is (the streaks face it)."""
        import bpy
        np = self.np
        segs = []   # (a, b, rgb at a, rgb at b, heat at a, heat at b): a at the head
        for t0, kind, c, r, d, rgb, jit, own, second in self.bursts if tc >= 0 else ():
            tau = tc - t0
            if -RISE <= tau < 0:   # the shell climbing to it: a short gold streak
                u0, u1 = (tau + RISE) / RISE, max(tau + RISE - .12, 0) / RISE
                a = c - np.array([0, 0, 2.2 * r * (1 - u0) ** 1.6])
                b = c - np.array([0, 0, 2.2 * r * (1 - u1) ** 1.6])
                segs.append((a[None], b[None], np.array([[1, .8, .5]]), np.array([[1, .6, .3]]),
                             np.array([.5]), np.array([0.0])))
                continue
            life = self.life(kind)
            if tau < 0 or tau > life:
                continue
            flash = 1 + 3 * math.exp(-tau * 9)
            warm = DIM.get(kind, 1.0)
            trail = TRAIL.get(kind, .11)
            head, glow = self.sparks(tau, kind, c, r, d, jit)
            if glow <= 0:
                continue
            mid, _ = self.sparks(tau - trail * .45, kind, c, r, d, jit)
            tail, _ = self.sparks(tau - trail, kind, c, r, d, jit)
            n = len(d)
            # the head's colour: a peony's turns half way; who blinks (a strobe), who pops (a crackle)
            h_rgb = np.tile(rgb, (n, 1))
            if kind == "peony":
                turn = min(max((tau / life - .35) / .15, 0.0), 1.0)
                h_rgb = h_rgb * (1 - turn) + np.array(second) * turn
            t_rgb = np.tile((1.0, .7, .35) if kind in GOLD_TAIL else rgb, (n, 1))
            hot = np.full(n, glow * flash * warm * (.85 + .15 * math.sin(tc * 31 + t0 * 7)))
            if kind == "strobe" and tau > .35:
                hot = hot * np.where((tc * 14 + jit) % 1.0 < .45, 1.8, 0.0)
            if kind == "crackle":   # at the end every spark pops, white, in its own moment, and is gone
                pop = (tau / life - (.62 + .3 * own)) / .05
                hot = np.where(pop > 1, 0.0, hot * (1 + 5 * np.exp(-np.abs(pop) * 3) * (pop > -1)))
                h_rgb = np.where((np.abs(pop) < 1)[:, None], np.array([1.0, 1.0, .9]), h_rgb)
            keep = hot > .003
            if not keep.any():
                continue
            hm = hot[keep]
            segs.append((head[keep], mid[keep], h_rgb[keep], (h_rgb[keep] + t_rgb[keep]) / 2, hm, hm * .45))
            segs.append((mid[keep], tail[keep], (h_rgb[keep] + t_rgb[keep]) / 2, t_rgb[keep], hm * .45, hm * 0.0))
            if kind in ("willow", "chrysanthemum") and tau > .3:   # glitter in the tail: points that twinkle
                g = keep & (((tc * 9 + own * 7) % 1.0) < .3)
                if g.any():
                    spot = head[g] + (tail[g] - head[g]) * ((own[g] * 3.7) % 1.0)[:, None]
                    segs.append((spot, spot + (tail[g] - head[g]) * .04, np.tile((1, .95, .8), (g.sum(), 1)),
                                 np.tile((1, .95, .8), (g.sum(), 1)), hot[g] * 1.2, hot[g] * 1.2))
        if self.ob is not None:
            me = self.ob.data
            bpy.data.objects.remove(self.ob)
            bpy.data.meshes.remove(me)   # or one mesh a frame is left behind
            self.ob = None
        if not segs:
            return
        A = np.concatenate([s_[0] for s_ in segs])
        B = np.concatenate([s_[1] for s_ in segs])
        CA = np.concatenate([s_[2] for s_ in segs])
        CB = np.concatenate([s_[3] for s_ in segs])
        HA = np.concatenate([s_[4] for s_ in segs])
        HB = np.concatenate([s_[5] for s_ in segs])
        E = np.array(eye if eye is not None else shots.SKY_CENTRE, dtype=float)
        along = B - A
        ln = np.linalg.norm(along, axis=1, keepdims=True)
        along = np.where(ln > 1e-6, along / np.maximum(ln, 1e-6), np.array([0, 0, 1.0]))
        side = np.cross(along, E - A)
        side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
        wa = np.linalg.norm(A - E, axis=1, keepdims=True) * math.radians(STREAK)          # the head: a hair wide
        wb = np.linalg.norm(B - E, axis=1, keepdims=True) * math.radians(STREAK) * (HB / np.maximum(HA, 1e-9))[:, None] ** .5
        A = A - along * wa   # (a round-ish head: a little past the point)
        verts = np.stack([A - side * wa, A + side * wa, B + side * wb, B - side * wb], axis=1).reshape(-1, 3)
        k = np.arange(len(A)) * 4
        faces = np.stack([k, k + 1, k + 2, k + 3], axis=1)
        me = bpy.data.meshes.new("Fireworks")
        me.vertices.add(len(verts))
        me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
        me.loops.add(len(faces) * 4)
        me.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
        me.polygons.add(len(faces))
        me.polygons.foreach_set("loop_start", (np.arange(len(faces)) * 4).astype(np.int32))
        me.polygons.foreach_set("loop_total", np.full(len(faces), 4, dtype=np.int32))
        me.update(calc_edges=True)
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        c4 = np.ones((len(verts), 4), dtype=np.float32)
        c4[:, :3] = np.stack([CA, CA, CB, CB], axis=1).reshape(-1, 3)
        ca.data.foreach_set("color", c4.ravel())
        ha = me.attributes.new("heat", "FLOAT", "POINT")
        ha.data.foreach_set("value", np.stack([HA, HA, HB, HB], axis=1).reshape(-1).astype(np.float32))
        me.materials.append(self.mat)
        self.ob = bpy.data.objects.new("Fireworks", me)
        self.ob.visible_shadow = False
        bpy.context.scene.collection.objects.link(self.ob)
