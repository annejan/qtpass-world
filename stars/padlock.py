"""The ending: the padlocked heart in the sky, with the motion it has on qtpass.org.

The machines try it first: their cold streaks hit the lock and it shakes its head, as at a wrong password (the
site's 404 page). Then the people: every star sends one warm streak into the keyhole, the oldest first, and
stays tied to it by a thread. The keyhole fills with light, the shackle lifts and swings open round its long
leg, the heart beats free (each beat a pulse of light over the world) through the party, and it locks again.
All of it on the song's bars (shots.BAR). Geometry and timing
are those of the site's javascripts/unlock.js; the heart is its images/heart.svg.
"""
import math
import os

import bpy
from mathutils import Vector

from .sky import CENTRE, FAR, HERE, LOCK_EL, LOCK_HALF, node, quad

EL = LOCK_EL                   # where it hangs in the sky, degrees up; the portraits leave a clearing for it
NEAR = FAR * .86               # a little this side of the stars
SIZE = 2 * NEAR * math.tan(math.radians(LOCK_HALF))  # metres across the logo's square
K = SIZE / 3230.0              # metres per unit of the logo
KEYHOLE = (0.0, 290.0)         # the keyhole's round, in logo units (x, y up from the shackle's foot)
# seconds into the party, on the song's bars: see party.py
from .party import APPEAR, BEAT, CLOSE, HEART, LIFT, LOCK, MACHINES, PEOPLE, SHAKE, SPAN, SWING, VOLLEY  # noqa: E402


def ease(a, b, t):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def smooth(u):
    return u * u * (3 - 2 * u)


def beat(t, start, period):
    """A heartbeat, lub-dub, every period seconds from start on (as on the site)."""
    if t < start:
        return 0.0
    p = (t - start) % period
    return math.exp(-14 * p) + (0.6 * math.exp(-14 * max(0.0, p - 0.18)) if p > 0.18 else 0.0)


def emission(name, rgb, strength, image=None, blended=False):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial", (600, 0))
    em = node(nt, "ShaderNodeEmission", (200, -100))
    em.inputs["Color"].default_value = (*rgb, 1)
    em.inputs["Strength"].default_value = strength
    if image or blended:
        m.surface_render_method = "BLENDED"
        tr = node(nt, "ShaderNodeBsdfTransparent", (200, 100))
        mix = node(nt, "ShaderNodeMixShader", (400, 0))
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        if image:
            tex = node(nt, "ShaderNodeTexImage", (-200, 0))
            tex.image = bpy.data.images.load(os.path.join(HERE, image), check_existing=True)
            nt.links.new(tex.outputs["Color"], em.inputs["Color"])
            nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
        else:   # a soft round glow
            tc = node(nt, "ShaderNodeTexCoord", (-800, 0))
            off = node(nt, "ShaderNodeVectorMath", (-600, 0), operation="SUBTRACT")
            off.inputs[1].default_value = (.5, .5, 0)
            nt.links.new(tc.outputs["UV"], off.inputs[0])
            r = node(nt, "ShaderNodeVectorMath", (-400, 0), operation="LENGTH")
            nt.links.new(off.outputs[0], r.inputs[0])
            fall = node(nt, "ShaderNodeMapRange", (-200, 0))
            fall.inputs["From Min"].default_value, fall.inputs["From Max"].default_value = .5, 0
            nt.links.new(r.outputs["Value"], fall.inputs["Value"])
            sq = node(nt, "ShaderNodeMath", (0, 0), operation="POWER")
            sq.inputs[1].default_value = 2.5
            nt.links.new(fall.outputs[0], sq.inputs[0])
            nt.links.new(sq.outputs[0], mix.inputs["Fac"])
    else:
        nt.links.new(em.outputs[0], out.inputs[0])
    return m, em.inputs["Strength"]


class Finale:
    def __init__(self, sky):
        self.sky = sky
        link = bpy.context.scene.collection.objects.link
        el = math.radians(EL)
        self.root = bpy.data.objects.new("Padlock", None)
        link(self.root)
        # the logo's plane faces the plain: its x to the east, its y up the sky, its z towards the viewer
        self.at = Vector((CENTRE[0], CENTRE[1] + NEAR * math.cos(el), CENTRE[2] + NEAR * math.sin(el)))
        self.root.location = self.at
        self.tilt = math.radians(90) + el
        self.root.rotation_euler = (self.tilt, 0, 0)
        self.root.scale = (K, K, K)
        hm, self.heart_glow = emission("Heart", (1, 1, 1), 1.0, image="heart.png")
        self.heart = quad("Heart", hm)
        self.heart.rotation_mode = "XYZ"
        self.heart.parent = self.root
        self.heart.location = (0, 571, 0)       # the logo's square, centred on its own middle
        self.heart.scale = (3230, 3230, 1)
        # the shackle: a round bar, up the long left leg, over, and down the short right one
        cu = bpy.data.curves.new("Shackle", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps = 180, 6, True
        pts = [(-630, 0), (-630, 1320)] + [(-630 * math.cos(a), 1320 + 630 * math.sin(a))
                                           for a in (math.pi * i / 28 for i in range(1, 28))] + [(630, 1320), (630, 900)]
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, (x, y) in zip(sp.points, pts):
            p.co = (x + 630, y, 0, 1)             # drawn from its long leg, which it turns round
        sm = bpy.data.materials.new("Shackle")
        b = sm.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (.55, .57, .6, 1)
        b.inputs["Metallic"].default_value = 1.0
        b.inputs["Roughness"].default_value = .35
        b.inputs["Emission Color"].default_value = (.6, .62, .66, 1)
        b.inputs["Emission Strength"].default_value = .55
        cu.materials.append(sm)
        self.shackle = bpy.data.objects.new("Shackle", cu)
        self.shackle.visible_shadow = False
        link(self.shackle)
        self.shackle.parent = self.root
        # light in the keyhole, small and in front; and a wide soft halo behind the heart while it is open
        gm, self.key_glow = emission("Keyhole light", (1.0, .7, .4), 0.0, blended=True)
        self.glow = quad("Keyhole light", gm)
        self.glow.rotation_mode = "XYZ"
        self.glow.parent = self.root
        self.glow.location = (KEYHOLE[0], KEYHOLE[1], 40)
        dm, self.denied_glow = emission("Denied", (.5, .85, 1.0), 0.0, blended=True)   # a cold flash: no
        self.denied = quad("Denied", dm)
        self.denied.rotation_mode = "XYZ"
        self.denied.parent = self.root
        self.denied.location = (KEYHOLE[0], KEYHOLE[1], 50)
        hm2, self.halo_glow = emission("Halo", (1.0, .45, .55), 0.0, blended=True)
        self.halo = quad("Halo", hm2)
        self.halo.rotation_mode = "XYZ"
        self.halo.parent = self.root
        self.halo.location = (0, 571, -400)
        self.halo.scale = (9000, 9000, 1)
        # one streak and thread per person and per machine
        warm, _ = emission("To the lock", (1.0, .8, .5), 4.0, blended=True)
        cold, _ = emission("Tried the lock", (.55, .9, 1.0), 4.0, blended=True)
        for m in (warm, cold):   # flat, not a round glow
            nt = m.node_tree
            mix = [n for n in nt.nodes if n.type == "MIX_SHADER"][0]
            for l in list(mix.inputs["Fac"].links):
                nt.links.remove(l)
            mix.inputs["Fac"].default_value = .5
        self.people = self.lines("Person", warm, len(sky.stars))
        self.machines = self.lines("Machine", cold, len(sky.machines))
        order = sorted(range(len(sky.stars)), key=lambda i: sky.stars[i]["p"]["first"])
        self.when = {i: PEOPLE + SPAN * (r / max(len(order) - 1, 1)) ** .75 for r, i in enumerate(order)}

    @staticmethod
    def lines(name, mat, n):
        out = []
        for i in range(n):
            me = bpy.data.meshes.new(f"{name} line {i}")
            me.from_pydata([(0, 0, 0)] * 4, [], [(0, 1, 2, 3)])
            me.materials.append(mat)
            ob = bpy.data.objects.new(f"{name} line {i}", me)
            ob.visible_shadow = False
            ob.hide_render = True
            bpy.context.scene.collection.objects.link(ob)
            out.append(ob)
        return out

    @staticmethod
    def draw(ob, a, b, eye, head, tail, w0, w1):
        """A line from a towards b, between fractions tail and head of the way, thin on screen."""
        p0, p1 = a + (b - a) * tail, a + (b - a) * head
        side = (b - a).cross(eye - a)
        if side.length < 1e-6 or head <= tail:
            ob.hide_render = True
            return
        side.normalize()
        w0, w1 = (p0 - eye).length * w0, (p1 - eye).length * w1
        v = ob.data.vertices
        v[0].co, v[1].co, v[2].co, v[3].co = p0 - side * w0, p0 + side * w0, p1 + side * w1, p1 - side * w1
        ob.data.update()
        ob.hide_render = False

    def update(self, tc, eye):
        """tc: seconds into the credits (negative: not yet). Returns the pulse of light (0..1) for the world."""
        show = tc >= APPEAR
        for ob in [self.heart, self.shackle, self.glow, self.halo, self.denied] + ([] if show else self.people + self.machines):
            ob.hide_render = not show
        if not show:
            return 0.0
        eye = Vector(eye)
        come = smooth(ease(APPEAR, APPEAR + 1.5, tc))
        # wrong password: it shakes its head at the machines
        volley = MACHINES + VOLLEY * len(self.machines)   # it shakes for as long as they try, then settles
        shake = (math.sin((tc - SHAKE) * math.tau * 2.4) * .3 * ease(SHAKE, SHAKE + .3, tc)
                 * math.exp(-max(tc - volley - .3, 0.0) * 2.2)) if tc > SHAKE else 0.0
        self.root.rotation_euler = (self.tilt, shake, 0)
        self.root.scale = [K * (.6 + .4 * come)] * 3
        lift = (smooth(ease(LIFT, LIFT + .4, tc)) - smooth(ease(LOCK, LOCK + .25, tc))) * .16 * 3230
        swing = smooth(ease(SWING, SWING + .8, tc)) * (1 - smooth(ease(CLOSE, CLOSE + .6, tc)))
        opened = ease(SWING + .5, SWING + .8, tc) * (1 - ease(CLOSE, CLOSE + .3, tc))
        click = math.sin((tc - LOCK - .25) * 60) * .012 * 3230 if LOCK + .25 < tc < LOCK + .45 else 0.0
        self.shackle.location = (-630, lift + click, -260)   # the whole bar behind the heart: its legs go into it
        self.shackle.rotation_euler = (0, swing * math.pi, 0)
        pulse = beat(tc, HEART, 2 * BEAT) * opened
        self.heart.scale = (3230 * (1 + .06 * pulse), 3230 * (1 + .06 * pulse), 1)
        self.heart_glow.default_value = come * (1.0 + 2.5 * pulse + 1.2 * opened)
        key = self.root.matrix_world @ Vector((KEYHOLE[0], KEYHOLE[1], 60))
        # the machines: a cold streak each, in quick succession; it hits and is gone
        denied = 0.0
        for i, (ob, m) in enumerate(zip(self.machines, self.sky.machines)):
            t = tc - (MACHINES + i * VOLLEY)
            if m["ob"].hide_render or not -.25 <= t < 1.1:
                ob.hide_render = True
                continue
            flare = math.exp(-abs(t) * 6)                 # the machine lights up as it fires
            m["em"].default_value *= 1 + 5 * flare
            m["ob"].scale = [x * (1 + 1.2 * flare) for x in m["ob"].scale]
            if t < 0:
                ob.hide_render = True
                continue
            if t >= .4:
                denied = max(denied, math.exp(-(t - .4) * 7))   # it hits, and the lock says no
            self.draw(ob, Vector(m["ob"].location), key, eye, min(t / .4, 1.0), max(t / .4 - .6, 0.0) if t < .7 else 1.0,
                      .0026, .0012)
        self.denied_glow.default_value = 9 * denied
        d = 3230 * (.22 + .3 * denied)
        self.denied.scale = (d, d, 1)
        # the people: a warm streak each, the oldest first, and a thread that stays until it opens
        hit = 0
        for i, (ob, s) in enumerate(zip(self.people, self.sky.stars)):
            t = tc - self.when[i]
            if s["ob"].hide_render or t < 0:
                ob.hide_render = True
                continue
            arrived = t >= .45
            hit += arrived
            fade = 1 - ease(SWING + .8, SWING + 2.2, tc)
            if fade <= 0:
                ob.hide_render = True
                continue
            w = (.0009 if not arrived else .00022 + .0005 * math.exp(-(t - .45) * 5)) * (.3 + .7 * fade)
            self.draw(ob, Vector(s["ob"].location), key, eye, min(t / .45, 1.0), 0.0, w, w * .6)
        fill = hit / max(len(self.people), 1)
        left = 1 - ease(CLOSE, LOCK + .5, tc)
        self.key_glow.default_value = (10 * fill + 14 * pulse) * left
        g = 3230 * (.1 + .16 * fill + .1 * pulse)
        self.glow.scale = (g, g, 1)
        self.halo_glow.default_value = (1.2 * opened + 2.5 * pulse) * left
        return pulse
