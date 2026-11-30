"""The ending: the padlocked heart in the sky, with the motion it has on qtpass.org.

The machines try it first: their cold streaks stop at the heart's rim, each on the side it came from, with a
cold spark, and glance off; the keyhole stays dark, and the lock shakes its head, as at a wrong password (the
site's 404 page). Then the people: every star sends one warm streak into the keyhole, the oldest first, and
stays tied to it by a thread. The keyhole fills with light, the shackle jumps up and swings open round its long
leg, at full speed on the downbeat and easing out to open, the heart beats free (each beat a pulse of light over
the world) through the party, and it locks again: the shackle drops home. What the people lit stays: the keyhole
holds their light, in the gold of the name; it flashes as the shackle drives home, and from the end title on it
beats once a bar with the shut heart; on the shut and on each beat a thin gold ring goes out from it over the
heart, as the greetings' rings went out round the names; and a glow stays round the heart. All of it on the
song's bars (shots.BAR). Geometry and timing are those of the site's javascripts/unlock.js, with more weight to
the open; the heart is its images/heart.svg.
"""
import math
import os

import bpy
from mathutils import Euler, Matrix, Vector

import shots

from . import swoosh
from .sky import CENTRE, FAR, HERE, LOCK_EL, LOCK_HALF, node, quad

EL = LOCK_EL                   # where it hangs in the sky, degrees up; the portraits leave a clearing for it
NEAR = FAR * .86               # a little this side of the stars
SIZE = 2 * NEAR * math.tan(math.radians(LOCK_HALF))  # metres across the logo's square
K = SIZE / 3230.0              # metres per unit of the logo
KEYHOLE = (0.0, 290.0)         # the keyhole's round, in logo units (x, y up from the shackle's foot)
# seconds into the party, on the song's bars: see party.py
from .party import APPEAR, BAR, BEAT, CLOSE, HEART, LIFT, LOCK, MACHINES, PEOPLE, SHAKE, SHUT, SPAN, SWING, VOLLEY  # noqa: E402,E501

FRAME = 1 / shots.FPS          # seconds
TRAVEL = .16 * 3230            # logo units the shackle lifts
DROP = SHUT - 2 * FRAME        # it falls home in two frames, and is home on the downbeat
TITLE = shots.TITLE_BAR * BAR  # the end title comes up (cards()) and the bells ring: the shut heart's first soft beat
COLD = (.55, .9, 1.0)          # the machines' colour
KEY_GOLD = (1.0, .72, .3)      # the keyhole's light once it shuts: the gold of the name (party.py's letters)
KEY_LOW = 1.0                  # its glow as the name hangs, all the way to the end: bright enough to read as light
#                                and not as paint, under the fog glow's threshold (build_scene), so it stays gold and
#                                blooms only on the beats (dimmer, gold goes brown: so the slot falls in light, not hue)
KEY_FLASH = 8.0                # as the shackle drives home; gone in a beat (exp(-7 t)), gold again within it
KEY_BEAT = 1.8                 # each soft lub of the shut heart from the end title on (the dub .6 of it), crisp (k 10):
#                                pale gold at its peak, not white (white is the shut's alone)
KEY_FALL = .7                  # the slot's foot, of the round's light: light through a door
KEY_WHITE = (1.0, .78, .42)    # and the round's hot core, white-gold (KEY_HOT more light, KEY_CORE wide: of the logo)
KEY_HOT, KEY_CORE = .45, .045
KEY_SPILL, KEY_SPILL_W = .2, 4  # what spills of it on the heart's blue right round the keyhole, of the light, and
#                                 how wide (pixels of heart.png): a thin warm lip, the keyhole's own edge kept hard
KEY_RING = 1.6                 # on the shut and on each lub, a thin gold ring goes out from the keyhole over the heart,
KEY_RING_GO = .9               # as the greetings' rings go out round the people's names: this long (seconds), out to
KEY_RING_TO = .36              # this far from the round's centre (of the logo's square: the heart's flanks), this thin
KEY_RING_THIN = .006
HALO_AFTER = .25               # and the glow round the heart (.8 open)
HALO = (1.0, .45, .55)         # the glow's colour (each burst of the fireworks leans it toward its own: build_scene)
SPARKS = 3                     # sparks at the rim at once, at most: each lasts two frames, they come 2.5 frames apart


def ease(a, b, t):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def smooth(u):
    return u * u * (3 - 2 * u)


def beat(t, start, period, k=14):
    """A heartbeat, lub-dub, every period seconds from start on (as on the site); k: how fast each dies away."""
    if t < start - 1e-6:
        return 0.0
    p = (t - start + 1e-6) % period   # (a beat on a frame falls on that frame, not the next)
    return math.exp(-k * p) + (0.6 * math.exp(-k * max(0.0, p - 0.18)) if p > 0.18 else 0.0)


def lifted(tc):
    """How far the shackle is up, of its travel: it jumps past the top in three frames, settles back by the
    eighth, and when it is shut it falls the whole way in two, home on the downbeat."""
    u = tc - LIFT
    if u <= 0:
        return 0.0
    if u < 3 * FRAME:
        up = 1.25 * (1 - (1 - u / (3 * FRAME)) ** 2)
    else:
        up = 1 + .25 * (1 - smooth(min((u - 3 * FRAME) / (5 * FRAME), 1.0)))
    if tc >= DROP:   # falling, faster and faster, until it is home
        up *= max(0.0, 1 - ((tc - DROP) / (SHUT - DROP)) ** 2)
    return up


def swung(tc):
    """Degrees the shackle has turned round its long leg: at full speed on the downbeat, easing out to open (180)
    over the next .6 s, with no overshoot; and back to shut before it drops."""
    a = 180 * (1 - (1 - ease(SWING, SWING + .6, tc)) ** 3)
    return a * (1 - smooth(ease(CLOSE, CLOSE + .6, tc)))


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


def rim(path, n=180):
    """The heart's outline as seen from the keyhole: for n directions round it (0 to the east, counter-clockwise),
    how far the heart reaches, in logo units. Read from the alpha of heart.png, which spans the logo's square."""
    import numpy as np
    im = bpy.data.images.load(path, check_existing=True)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    alpha = px.reshape(h, w, 4)[:, :, 3]   # rows from the bottom up

    def inside(x, y):
        i, j = int(w / 2 + x * w / 3230), int(h / 2 + (y - 571) * h / 3230)
        return 0 <= i < w and 0 <= j < h and alpha[j, i] > .5

    out = []
    for k in range(n):
        a = math.tau * k / n
        r = 0.0
        while inside(KEYHOLE[0] + (r + 8) * math.cos(a), KEYHOLE[1] + (r + 8) * math.sin(a)):
            r += 8
        out.append(r)
    return out


def glow_map(rgba):
    """The keyhole's light at full, laid over heart.png (rgba: its pixels, rows from the bottom up, 0..1): a hot
    white-gold core in the round, the gold of the name round its rim and down the slot, falling in light (not in
    hue: dimmed amber reads as brown paint) to KEY_FALL at its foot, as light through a door; and outside the
    keyhole a thin lip of it spilt on the heart's blue, as light does round a door left ajar. Linear RGB, the same
    size."""
    import numpy as np
    h, w = rgba.shape[:2]
    lum = rgba[:, :, :3] @ np.array([.2126, .7152, .0722])
    hole = np.clip((.02 - lum) / .02, 0, 1) * (rgba[:, :, 3] > .5)   # the keyhole's pure black (the blue: .036 up)
    y, x = np.mgrid[0:h, 0:w]
    cx, cy = w / 2 + KEYHOLE[0] * w / 3230, h / 2 + (KEYHOLE[1] - 571) * h / 3230   # the round's centre
    d = np.hypot(x - cx, y - cy) / w                     # of the logo's square
    core = np.exp(-(d / KEY_CORE) ** 2)
    inside = (KEY_FALL + (1 - KEY_FALL) * np.clip(1 - d / .22, 0, 1) + KEY_HOT * core)[..., None] * (
        np.array(KEY_GOLD) * (1 - core[..., None]) + np.array(KEY_WHITE) * core[..., None])
    spill = hole
    for _ in range(3):                                   # three box blurs: near enough a gaussian
        spill = _box(_box(spill, KEY_SPILL_W, 0), KEY_SPILL_W, 1)
    spill = KEY_SPILL * spill * (1 - hole)
    out = np.zeros((h, w, 4), np.float32)
    out[:, :, :3] = hole[..., None] * inside + spill[..., None] * np.array(KEY_GOLD)
    out[:, :, 3] = 1
    return out


def _box(a, r, axis):
    import numpy as np
    c = np.cumsum(np.pad(a, [(r + 1, r) if k == axis else (0, 0) for k in range(2)], mode="edge"), axis=axis)
    n = a.shape[axis]
    hi, lo = [slice(None)] * 2, [slice(None)] * 2
    hi[axis], lo[axis] = slice(2 * r + 1, 2 * r + 1 + n), slice(0, n)
    return (c[tuple(hi)] - c[tuple(lo)]) / (2 * r + 1)


def keyhole_light(heart):
    """glow_map() of the heart's image, as an image of its own (made here, in memory)."""
    import numpy as np
    w, h = heart.size
    px = np.empty(w * h * 4, dtype=np.float32)
    heart.pixels.foreach_get(px)
    im = bpy.data.images.new("Keyhole light", w, h, alpha=True, float_buffer=True)
    im.pixels.foreach_set(glow_map(px.reshape(h, w, 4)).ravel())
    im.pack()
    return im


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
        # drawn into the depth (not blended over it), so the shackle's legs hidden behind it leave no ghost of their
        # motion blur on it as the shackle jumps up on the lift and drops home on the shut
        hm.surface_render_method = "DITHERED"
        # the light in the keyhole once it shuts is the heart's own, drawn from the keyhole's black in heart.png, so
        # nothing in front of it can be lost in the depth (glow_map() lays it out: its colour at full light)
        nt = hm.node_tree
        tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
        em = next(n for n in nt.nodes if n.type == "EMISSION")
        mix = next(n for n in nt.nodes if n.type == "MIX_SHADER")
        lit = node(nt, "ShaderNodeTexImage", (-200, -400))
        lit.image = keyhole_light(tex.image)   # (on the heart's own UV)
        val = node(nt, "ShaderNodeValue", (0, -600))
        val.outputs[0].default_value = 0.0
        on = node(nt, "ShaderNodeMath", (200, -500), operation="MULTIPLY")   # only on the heart: not past its rim
        nt.links.new(tex.outputs["Alpha"], on.inputs[0])
        nt.links.new(val.outputs[0], on.inputs[1])
        kem = node(nt, "ShaderNodeEmission", (400, -400))
        nt.links.new(lit.outputs["Color"], kem.inputs["Color"])
        nt.links.new(on.outputs[0], kem.inputs["Strength"])
        add = node(nt, "ShaderNodeAddShader", (450, -150))
        nt.links.new(em.outputs[0], add.inputs[0])
        nt.links.new(kem.outputs[0], add.inputs[1])
        # and the ring that goes out from it, on the heart's own face too: it cannot pass the heart's rim (so it never
        # reaches a face or a name) nor be lost in the depth; its radius and light are set each frame (update)
        uv = node(nt, "ShaderNodeTexCoord", (-900, -900))
        off = node(nt, "ShaderNodeVectorMath", (-700, -900), operation="SUBTRACT")
        off.inputs[1].default_value = (.5 + KEYHOLE[0] / 3230, .5 + (KEYHOLE[1] - 571) / 3230, 0)   # the round's centre
        nt.links.new(uv.outputs["UV"], off.inputs[0])
        far = node(nt, "ShaderNodeVectorMath", (-500, -900), operation="LENGTH")
        nt.links.new(off.outputs[0], far.inputs[0])
        out_to = node(nt, "ShaderNodeValue", (-500, -1100))
        out_to.outputs[0].default_value = 0.0
        gap = node(nt, "ShaderNodeMath", (-300, -900), operation="SUBTRACT")
        nt.links.new(far.outputs["Value"], gap.inputs[0])
        nt.links.new(out_to.outputs[0], gap.inputs[1])
        dist = node(nt, "ShaderNodeMath", (-150, -900), operation="ABSOLUTE")   # how far from the ring
        nt.links.new(gap.outputs[0], dist.inputs[0])
        band = node(nt, "ShaderNodeMapRange", (0, -900), interpolation_type="SMOOTHSTEP")
        band.inputs["From Min"].default_value, band.inputs["From Max"].default_value = 0.0, KEY_RING_THIN
        band.inputs["To Min"].default_value, band.inputs["To Max"].default_value = 1.0, 0.0
        nt.links.new(dist.outputs[0], band.inputs["Value"])
        ring_val = node(nt, "ShaderNodeValue", (0, -1100))
        ring_val.outputs[0].default_value = 0.0
        lit_ring = node(nt, "ShaderNodeMath", (200, -900), operation="MULTIPLY")
        nt.links.new(band.outputs["Result"], lit_ring.inputs[0])
        nt.links.new(ring_val.outputs[0], lit_ring.inputs[1])
        on_heart = node(nt, "ShaderNodeMath", (350, -900), operation="MULTIPLY")
        nt.links.new(lit_ring.outputs[0], on_heart.inputs[0])
        nt.links.new(tex.outputs["Alpha"], on_heart.inputs[1])
        rem = node(nt, "ShaderNodeEmission", (500, -800))
        rem.inputs["Color"].default_value = (*KEY_GOLD, 1)
        nt.links.new(on_heart.outputs[0], rem.inputs["Strength"])
        add2 = node(nt, "ShaderNodeAddShader", (650, -300))
        nt.links.new(add.outputs[0], add2.inputs[0])
        nt.links.new(rem.outputs[0], add2.inputs[1])
        nt.links.remove(next(lk for lk in nt.links if lk.to_socket == mix.inputs[2]))
        nt.links.new(add2.outputs[0], mix.inputs[2])
        self.key_light = val.outputs[0]
        self.ring_out, self.ring_light = out_to.outputs[0], ring_val.outputs[0]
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
        # the light in the keyhole while it is open, small and in front (once it shuts the light is the heart's own:
        # key_light); and a wide soft halo behind the heart
        gm, self.key_glow = emission("Keyhole light", (1.0, .7, .4), 0.0, blended=True)
        # (and as it goes it lets the keyhole's own light through: it does not stand dark over it)
        fac = next(lk for lk in gm.node_tree.links
                   if lk.to_node.type == "MIX_SHADER" and lk.to_socket.identifier == "Fac")
        see = node(gm.node_tree, "ShaderNodeMath", (200, 250), operation="MULTIPLY")
        see.inputs[1].default_value = 1.0
        gm.node_tree.links.new(fac.from_socket, see.inputs[0])
        gm.node_tree.links.new(see.outputs[0], fac.to_socket)
        self.glow_seen = see.inputs[1]
        self.glow = quad("Keyhole light", gm)
        self.glow.rotation_mode = "XYZ"
        self.glow.parent = self.root
        self.glow.location = (KEYHOLE[0], KEYHOLE[1], 40)
        # where a machine's try stops: a cold spark on the heart's rim, a few at a time, in front of the heart
        self.sparks = []
        for k in range(SPARKS):
            sm2, strength = emission(f"Turned away {k}", COLD, 0.0, blended=True)
            ob = quad(f"Turned away {k}", sm2)
            ob.rotation_mode = "XYZ"
            ob.parent = self.root
            self.sparks.append((ob, strength))
        self.rim = rim(os.path.join(HERE, "heart.png"))
        hm2, self.halo_glow = emission("Halo", HALO, 0.0, blended=True)
        self.halo_colour = next(n for n in hm2.node_tree.nodes if n.type == "EMISSION").inputs["Color"]
        self.halo = quad("Halo", hm2)
        self.halo.rotation_mode = "XYZ"
        self.halo.parent = self.root
        self.halo.location = (0, 571, -400)
        self.halo.scale = (9000, 9000, 1)
        # one swoosh and thread per person, in their colour, and one per machine
        self.people = swoosh.ribbons("Person", swoosh.material("To the lock", 3.0, .3), len(sky.stars))
        self.machines = swoosh.ribbons("Machine", swoosh.material("Tried the lock", 4.0, .6), len(sky.machines))
        self.glance = swoosh.ribbons("Glanced off", swoosh.material("Glanced off", 4.0, .6), len(sky.machines))
        order = sorted(range(len(sky.stars)), key=lambda i: sky.stars[i]["p"]["first"])
        self.when = {i: PEOPLE + SPAN * (r / max(len(order) - 1, 1)) ** .75 for r, i in enumerate(order)}

    def update(self, tc, eye):
        """tc: seconds into the credits (negative: not yet). Returns the pulse of light (0..1) for the world."""
        show = tc >= APPEAR
        for ob in [self.heart, self.shackle, self.glow, self.halo] + ([] if show else self.people + self.machines):
            ob.hide_render = not show
        if not show:
            for ob in self.glance + [ob for ob, _ in self.sparks]:
                ob.hide_render = True
            return 0.0
        eye = Vector(eye)
        come = smooth(ease(APPEAR, APPEAR + 1.5, tc))
        # wrong password: it shakes its head at the machines
        volley = MACHINES + VOLLEY * len(self.machines)   # it shakes for as long as they try, then settles
        shake = (math.sin((tc - SHAKE) * math.tau * 2.4) * .3 * ease(SHAKE, SHAKE + .3, tc)
                 * math.exp(-max(tc - volley - .3, 0.0) * 2.2)) if tc > SHAKE else 0.0
        self.root.rotation_euler = (self.tilt, shake, 0)
        self.root.scale = [K * (.6 + .4 * come)] * 3
        # the lock's own matrix, as it is now (its matrix_world is still the last frame's until the scene updates)
        lock = Matrix.LocRotScale(self.at, Euler((self.tilt, shake, 0), "XYZ"), Vector(self.root.scale))
        self.shackle.location = (-630, lifted(tc) * TRAVEL, -260)   # the whole bar behind the heart: its legs go into it
        self.shackle.rotation_euler = (0, math.radians(swung(tc)), 0)
        held = ease(SWING + .5, SWING + .8, tc)          # it has opened (and stays so, for the light it leaves)
        opened = held * (1 - ease(CLOSE, CLOSE + .3, tc))
        pulse = beat(tc, HEART, 2 * BEAT) * opened       # the light of each beat, over the world
        # the heart itself beats with its light, a little (the halo carries the beat in the wide); and once it is
        # shut, from the end title on, once a bar, softly and slower: the heart only, never the world's light (no
        # kick under it)
        soft = .4 * beat(tc, TITLE, BAR, 6)
        swell = 1 + .06 * pulse + .14 * soft
        self.heart.scale = (3230 * swell, 3230 * swell, 1)
        self.heart_glow.default_value = come * (1.0 + 2.5 * (pulse + .4 * beat(tc, TITLE, BAR)) + 1.2 * opened)
        key = lock @ Vector((KEYHOLE[0], KEYHOLE[1], 60))
        # the machines: a cold streak each, in quick succession; it stops at the heart's rim on its own side, with a
        # cold spark, and glances off outward. The keyhole stays dark: it does not let them in
        to_lock = lock.inverted()
        for ob, _ in self.sparks:
            ob.hide_render = True
        for i, (ob, back, m) in enumerate(zip(self.machines, self.glance, self.sky.machines)):
            t = tc - (MACHINES + i * VOLLEY)
            if m["ob"].hide_render or not -.25 <= t < 1.1:
                ob.hide_render = back.hide_render = True
                continue
            flare = math.exp(-abs(t) * 6)                 # the machine lights up as it fires
            m["em"].default_value *= 1 + 5 * flare
            m["ob"].scale = [x * (1 + 1.2 * flare) for x in m["ob"].scale]
            if t < 0:
                ob.hide_render = back.hide_render = True
                continue
            at = to_lock @ m["ob"].location               # where it is, in the lock's plane
            a = math.atan2(at.y - KEYHOLE[1], at.x - KEYHOLE[0])
            r = self.rim[int(round(a / math.tau * len(self.rim))) % len(self.rim)]
            out = Vector((math.cos(a), math.sin(a)))
            stop = Vector(KEYHOLE) + out * r
            swoosh.draw(ob, m["ob"].location, lock @ Vector((stop.x, stop.y, 60)), eye, min(t / .4, 1.0),
                        min(max(t / .4 - .5, 0.0), 1.0), .0018, COLD, 1.0, .1 if i % 2 else -.1)
            u = (t - .4) / (2 * FRAME)   # it hits: a spark for two frames, the ones on the beat a little bigger
            if 0 <= u < 1:
                sp, strength = self.sparks[i % SPARKS]
                sp.hide_render = False
                sp.location = (stop.x, stop.y, 70)
                d = 3230 * (.1 if i % 4 == 0 else .08) * (.8 + .2 * u)
                sp.scale = (d, d, 1)
                strength.default_value = 5 * (1 - u) ** 1.5
            v = (t - .4) / .25           # and glances off, outward, 30 to 50 degrees aside from where it came
            if 0 <= v < 1:
                turn = math.radians((30 + 20 * ((i * 7) % 5) / 4) * (1 if i % 2 else -1))
                ca, sa = math.cos(turn), math.sin(turn)
                away = Vector((out.x * ca - out.y * sa, out.x * sa + out.y * ca))
                end = stop + away * 900
                swoosh.draw(back, lock @ Vector((stop.x, stop.y, 60)), lock @ Vector((end.x, end.y, 60)), eye,
                            1 - (1 - v) ** 2, .95 * v ** 1.5, .0012, COLD, 1 - v, .05 if i % 2 else -.05)
            else:
                back.hide_render = True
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
            glow = (1.0 if not arrived else .35 + .65 * math.exp(-(t - .45) * 4)) * (.3 + .7 * fade)
            swoosh.draw(ob, s["ob"].location, key, eye, min(t / .45, 1.0), 0.0, w * 1.6, s["rgb"], glow,
                        .08 if s["h"] % 2 else -.08)
        fill = hit / max(len(self.people), 1)
        left = 1 - ease(CLOSE, LOCK + .5, tc)
        # once it is open the keyhole has done its work: it settles to a glow, and beats softly with the heart. As the
        # shackle swings back the light goes into the whole keyhole, in the gold of the name, and the glow in front of
        # it goes; it flashes as the shackle drives home, then holds low under the name, and from the end title on it
        # beats once a bar with the shut heart
        settle = 1 - .6 * held
        self.key_glow.default_value = 10 * fill * settle + 4 * pulse
        self.glow_seen.default_value = left
        g = 3230 * (.1 + .16 * fill * settle + .04 * pulse)
        self.glow.scale = (g, g, 1)
        self.glow.hide_render = left <= 0
        light = smooth(ease(CLOSE, CLOSE + .3, tc)) * KEY_LOW
        if tc >= SHUT - 1e-6:   # (the shut's own frame, whatever the rounding: as beat() does)
            light += KEY_FLASH * math.exp(-(tc - SHUT) * 7)
        light += KEY_BEAT * beat(tc, TITLE, BAR, 10)
        self.key_light.default_value = come * light
        # and a ring goes out from it over the heart on the shut and on each lub, fading as it goes
        rings = [r for r in [SHUT] + [TITLE + k * BAR for k in range(shots.OUT_BAR - shots.TITLE_BAR)]
                 if r - 1e-6 <= tc < r + KEY_RING_GO]
        u = (tc - rings[-1]) / KEY_RING_GO if rings else 1.0
        self.ring_out.default_value = .07 + (KEY_RING_TO - .07) * (1 - (1 - max(u, 0.0)) ** 2)
        self.ring_light.default_value = come * KEY_RING * (1 - u) ** 2 if rings else 0.0
        self.halo_glow.default_value = (.8 * held + 1.5 * pulse) * left + HALO_AFTER * (1 - left)
        return pulse
