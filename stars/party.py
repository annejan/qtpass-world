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
DIM = {"letters": 1.5, "heart": 1.8}   # how bright a drawing's sparks burn, of a burst's
# how long a spark's streak is, seconds of its path behind it: a willow's and a chrysanthemum's long and gold
TRAIL = {"peony": .11, "chrysanthemum": .34, "willow": .8, "palm": .5, "strobe": .04, "crackle": .08,
         "letters": .07, "heart": .12}
GOLD_TAIL = {"chrysanthemum", "willow", "palm"}   # their streaks burn gold behind a coloured head
STREAK = .07    # degrees, half across, a spark's head: a dot in a drawing
THIN = .6       # and a burst's streaks, of that: hairlines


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


POINTS = 12     # points along a spark's streak: enough that a willow's bends as it falls


class Party:
    """The sparks, as fireworks are: each a streak along the path it flew, bright at its head and burning out
    behind it, gold behind the coloured head of a willow, a chrysanthemum or a palm; a peony's sparks change colour
    half way; glitter twinkles in the long tails; the small bursts crackle at the end, every spark a pop.

    Drawn by Geometry Nodes: every spark of the night is a point (where its burst goes off, which way it flies,
    when, its colour; and every shell a point that climbs to it), made once; the node tree works out where each
    is at the party's second it is given, and draws the live ones as curves through the points they passed, which
    EEVEE draws as strips facing the camera. Python only tells it the time."""

    HOLD = {"letters": 1.8, "heart": .6}   # seconds a drawing hangs in the sky before it drips

    def __init__(self):
        import bpy
        import numpy as np
        from .sky import node
        rnd = random.Random(15)
        cols = {k: [] for k in ("c", "t0", "life", "a0", "d", "k", "g", "h", "s", "trail", "warm", "rgb", "second",
                                "tail", "strobe", "crackle", "shell", "glitter", "jit", "own", "thick")}

        vec = ("c", "d", "rgb", "second", "tail")

        def add(n, **kw):   # n seeds; a value per seed, or one for all
            for k, col in cols.items():
                v = np.asarray(kw.get(k, (0.0, 0.0, 0.0) if k in vec else 0.0), dtype=float)
                col.append(np.broadcast_to(v, (n, 3) if k in vec else (n,)))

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
            if kind in self.HOLD:   # the name drips, but stays over the lock
                k, fall = {"letters": (4.5, .025), "heart": (3.5, .22)}[kind]
                reach, g, h = r, .5 * r * fall * jit, self.HOLD[kind]
            else:
                k, fall = {"willow": (2.6, 1.1), "palm": (1.2, .9), "chrysanthemum": (1.9, .7),
                           "crackle": (2.2, .5)}.get(kind, (1.6, .55))
                reach = r * (1.5 if kind == "palm" else .8 if kind == "crackle" else 1.0)
                g, h = .5 * reach * fall, 0.0
            add(len(d), c=c, t0=t, life=self.life(kind), d=d * reach, k=k, g=g, h=h, trail=TRAIL.get(kind, .11),
                warm=DIM.get(kind, 1.0), rgb=rgb, second=second if kind == "peony" else rgb,
                tail=(1.0, .7, .35) if kind in GOLD_TAIL else rgb, strobe=float(kind == "strobe"),
                crackle=float(kind == "crackle"), glitter=float(kind in ("willow", "chrysanthemum")), jit=jit, own=own,
                thick=1.0 if kind in self.HOLD else THIN)
            # and the shell that climbs to it: a short gold streak, gone as it bursts
            add(1, c=c, t0=t, life=-1e-3, a0=-RISE, s=2.2 * r, trail=.12, warm=1.0, rgb=(1, .8, .5),
                second=(1, .8, .5), tail=(1, .6, .3), shell=1.0, thick=THIN)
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

        bpy.context.scene.render.hair_type = "STRIP"   # (the sparks are the film's only curves: flat, with width)
        cv = bpy.data.hair_curves.new("Fireworks")
        cv.materials.append(m)
        self.ob = bpy.data.objects.new("Fireworks", cv)
        self.ob.visible_shadow = False
        self.ob.hide_render = True
        bpy.context.scene.collection.objects.link(self.ob)
        self.mod = self.ob.modifiers.new("Fireworks", "NODES")
        self.mod.node_group, self.k_time, self.k_eye = self.tree(seeds, m)

    @staticmethod
    def life(kind):
        return {"letters": (OUT - SHUT) - .3}.get(kind, LIFE * {"willow": 1.5, "heart": 1.7, "palm": 1.2,
                                                                  "chrysanthemum": 1.15, "crackle": .8}.get(kind, 1.0))

    @staticmethod
    def tree(seeds, mat):
        """The node tree: the seeds, at the time it is given, as curves. Its group, and its inputs' keys."""
        import bpy
        from .gn import Expr
        ng = bpy.data.node_groups.new("Fireworks", "GeometryNodeTree")
        io = ng.interface
        io.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        k_time = io.new_socket("Time", in_out="INPUT", socket_type="NodeSocketFloat").identifier
        k_eye = io.new_socket("Eye", in_out="INPUT", socket_type="NodeSocketVector").identifier
        io.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        E = Expr(ng)
        gi, go = E.node("NodeGroupInput"), E.node("NodeGroupOutput")
        T, eye = gi.outputs["Time"], gi.outputs["Eye"]
        A = E.attr
        V = lambda name: E.attr(name, "FLOAT_VECTOR")   # noqa: E731
        info = E.node("GeometryNodeObjectInfo", transform_space="ORIGINAL")
        info.inputs["Object"].default_value = seeds
        pts = E.node("GeometryNodeMeshToPoints", [("Mesh", info.outputs["Geometry"])]).outputs[0]
        pts = E.store(pts, "sid", E.node("GeometryNodeInputIndex").outputs[0])

        # every spark at its head: how long since its burst, whether it burns, how bright, in what colour
        tau, life, h = E.sub(T, A("t0")), A("life"), A("h")
        alive = E.mul(E.gt(tau, E.sub(A("a0"), 1e-6)), E.lt(tau, E.add(life, 1e-6)))
        glow = E.pow(E.max(E.sub(1.0, E.div(E.max(E.sub(tau, h), 0.0), E.sub(life, h))), 0.0), 1.5)
        flash = E.add(1.0, E.mul(3.0, E.exp(E.mul(-9.0, tau))))
        flicker = E.add(.85, E.mul(.15, E.sin(E.add(E.mul(T, 31.0), E.mul(A("t0"), 7.0)))))
        hot = E.mul(E.mul(glow, flash), E.mul(A("warm"), flicker))
        blink = E.mul(E.lt(E.fract(E.add(E.mul(T, 14.0), A("jit"))), .45), 1.8)        # a strobe blinks
        hot = E.mul(hot, E.add(1.0, E.mul(E.mul(A("strobe"), E.gt(tau, .35)), E.sub(blink, 1.0))))
        pop = E.div(E.sub(E.div(tau, life), E.add(.62, E.mul(.3, A("own")))), .05)     # a crackle pops, white
        bang = E.mul(E.lt(pop, 1.0), E.add(1.0, E.mul(E.mul(5.0, E.exp(E.mul(-3.0, E.abs(pop)))), E.gt(pop, -1.0))))
        hot = E.mul(hot, E.add(1.0, E.mul(A("crackle"), E.sub(bang, 1.0))))
        hot = E.mix(hot, .5, A("shell"))
        head = E.vmix(V("rgb"), V("second"), E.clamp(E.div(E.sub(E.div(tau, life), .35), .15)))   # a peony turns
        head = E.vmix(head, (1.0, 1.0, .9), E.mul(A("crackle"), E.lt(E.abs(pop), 1.0)))
        gone = E.node("GeometryNodeDeleteGeometry", [("Geometry", pts),
                                                     ("Selection", E.where(E.mul(alive, hot), .003, "LESS_EQUAL"))],
                      domain="POINT")
        pts = E.store(gone.outputs[0], "tau", tau)
        pts = E.store(pts, "hot", hot)
        pts = E.store(pts, "head", head, "FLOAT_VECTOR")

        # its streak: POINTS points back along its path, burning out (w) and thinning (rw) to the tail, from a
        # head a little wider than the streak, round and hot
        dup = E.node("GeometryNodeDuplicateElements", [("Geometry", pts), ("Amount", POINTS)], domain="POINT")
        main = E.store(dup.outputs["Geometry"], "u", E.div(dup.outputs["Duplicate Index"], POINTS - 1))
        u = A("u")
        main = E.store(main, "w", E.pow(E.sub(1.0, u), E.add(1.4, E.mul(1.6, A("trail")))))   # a long one sooner
        main = E.store(main, "rw", E.mul(E.pow(E.sub(1.0, u), .7), E.add(1.0, E.mul(.4, E.exp(E.mul(-30.0, u))))))
        main = E.store(main, "Col", E.vmix(V("head"), V("tail"), u), "FLOAT_VECTOR")
        # glitter in a willow's or a chrysanthemum's tail: a fleck that twinkles, somewhere along it
        twinkle = E.mul(E.mul(A("glitter"), E.gt(A("tau"), .3)),
                        E.lt(E.fract(E.add(E.mul(T, 9.0), E.mul(A("own"), 7.0))), .3))
        gd = E.node("GeometryNodeDuplicateElements", [("Geometry", pts), ("Selection", E.where(twinkle)),
                                                      ("Amount", 2)], domain="POINT")
        fleck = E.store(gd.outputs["Geometry"], "u",
                        E.add(E.fract(E.mul(A("own"), 3.7)), E.mul(gd.outputs["Duplicate Index"], .04)))
        fleck = E.store(fleck, "w", 1.2)
        fleck = E.store(fleck, "rw", 1.0)
        fleck = E.store(fleck, "Col", (1.0, .95, .8), "FLOAT_VECTOR")
        fleck = E.store(fleck, "sid", E.add(A("sid"), 1e6))
        join = E.node("GeometryNodeJoinGeometry")
        E.links.new(main, join.inputs[0])
        E.links.new(fleck, join.inputs[0])

        def where(tu):   # out from the burst, slowing, and falling; a shell climbing to it
            flown = E.scale(V("d"), E.sub(1.0, E.exp(E.mul(E.mul(-1.0, A("k")), tu))))
            drop = E.add(E.mul(A("g"), E.pow(E.max(E.sub(tu, A("h")), 0.0), 2.0)),
                         E.mul(A("s"), E.pow(E.div(E.max(E.mul(-1.0, tu), 0.0), RISE), 1.6)))
            return E.vsub(E.vadd(V("c"), flown), E.xyz(z=drop))

        tu = E.max(E.sub(A("tau"), E.mul(A("u"), A("trail"))), A("a0"))
        at = where(tu)
        # the head a little past the point, the way it flies (up, if it hangs still): a spark that hangs in a
        # drawing is a round dot, not nothing
        ahead = E.vec("NORMALIZE", E.vadd(E.vsub(at, where(E.max(E.sub(tu, .02), A("a0")))), (0.0, 0.0, 1e-4)))
        reach = E.mul(E.mul(E.vec("DISTANCE", at, eye), math.radians(STREAK)), E.mul(E.lt(A("u"), 1e-3), A("thick")))
        at = E.vadd(at, E.scale(ahead, reach))
        geo = E.node("GeometryNodeSetPosition", [("Geometry", join.outputs[0]), ("Position", at)]).outputs[0]
        geo = E.store(geo, "heat", E.mul(A("hot"), A("w")))
        geo = E.node("GeometryNodePointsToCurves", [("Points", geo), ("Curve Group ID", A("sid")),
                                                    ("Weight", A("u"))]).outputs[0]
        pos = E.node("GeometryNodeInputPosition").outputs[0]
        wide = E.mul(E.mul(E.vec("DISTANCE", pos, eye), math.radians(STREAK)), E.mul(A("rw"), A("thick")))   # seen
        geo = E.node("GeometryNodeSetCurveRadius", [("Curve", geo), ("Radius", wide)]).outputs[0]
        geo = E.node("GeometryNodeSetMaterial", [("Geometry", geo), ("Material", mat)]).outputs[0]
        E.links.new(geo, go.inputs[0])
        return ng, k_time, k_eye

    def update(self, tc, eye=None):
        """tc: seconds into the party (negative: not yet); eye: where the camera is (a streak is as wide, seen
        from it, near or far)."""
        self.ob.hide_render = tc < 0
        if tc < 0:
            return
        self.mod[self.k_time] = float(tc)
        self.mod[self.k_eye] = [float(x) for x in (eye if eye is not None else shots.SKY_CENTRE)]
        self.ob.update_tag()
