"""The sky: QtPass as a solar system, every class a planet, sized by its
lines, circling the sun in order of age (from qtpass-orbits).

Planets(...) builds it under one empty; update(frame, camera) sets every
planet, orbit, label and release shockwave, the sun (which dims through the
quiet years and grows by the classes it swallows) and the belt of tests
from timeline.py.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

from . import system as S
from . import timeline as TL
from .liquid import Liquid

COLLECTION = None

FPS, FRAMES = TL.FPS, TL.FRAMES
LATO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets",
                    "fonts", "Lato-Regular.ttf")
# The colour of a planet: the era it was born in.
ERA = [(2014, (1.0, 0.72, 0.32)), (2016, (1.0, 0.48, 0.25)), (2018, (0.95, 0.32, 0.5)),
       (2019, (0.6, 0.45, 1.0)), (2026, (0.3, 0.8, 1.0))]
LABEL_LINES = 500   # planets this big carry their name


def era(k):
    from datetime import datetime
    y = datetime.fromtimestamp(S.TIMES[S.BORN[k]]).year
    c = ERA[0][1]
    for y0, col in ERA:
        if y >= y0:
            c = col
    return c


def node(nt, kind, loc, **props):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in props.items():
        setattr(n, k, v)
    return n


def link(ob):
    COLLECTION.objects.link(ob)
    return ob


def glow_material(name, rgb, strength, blended=True):
    """Emission, additive over what is behind it."""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial", (600, 0))
    em = node(nt, "ShaderNodeEmission", (200, 100))
    em.inputs["Color"].default_value = (*rgb, 1)
    em.inputs["Strength"].default_value = strength
    if blended:
        tr = node(nt, "ShaderNodeBsdfTransparent", (200, -100))
        add = node(nt, "ShaderNodeAddShader", (400, 0))
        nt.links.new(em.outputs[0], add.inputs[0])
        nt.links.new(tr.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], out.inputs[0])
        m.surface_render_method = "BLENDED"
    else:
        nt.links.new(em.outputs[0], out.inputs[0])
    return m, em.inputs["Strength"]


def sphere(name, radius, mat, segments=48):
    import bmesh
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=segments // 2,
                              radius=radius, calc_uvs=True)
    # the same mesh in every session: create_uvsphere's points come in one order, but its faces in another each
    # time, and its edges either way round; a blended sphere (the gulp's corona) is drawn, and fingerprinted, in
    # that order, so the faces are sorted (each by its three lowest points, which no two share) and the mesh made
    # from them, its edges worked out from the faces
    bm.verts.index_update()
    n = len(bm.verts)
    bm.faces.sort(key=lambda f: (lambda i: (i[0] * n + i[1]) * n + i[2])(sorted(v.index for v in f.verts)))
    verts = [v.co[:] for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    uvs = [c for f in bm.faces for lp in f.loops for c in lp[uvl].uv]
    bm.free()
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uvs)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me))


def ring_mesh(name, k, width, mat, n=256):
    """A flat band along body k's orbit (radius 1, scaled per frame), tilted
    as the orbit is. width is relative to the radius."""
    verts, faces = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        z = math.sin(a - S.PHASE[k]) * S.TILT[k] if k else 0.0
        for r in (1 - width / 2, 1 + width / 2):
            verts.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(n):
        j = (i + 1) % n
        faces.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    ob = link(bpy.data.objects.new(name, me))
    ob.visible_shadow = False
    return ob


# ---------------------------------------------------------------- the sun

def sun_material():
    """A star, not a disc: granulated, darker and redder towards the limb,
    so it keeps a surface instead of clipping to flat white."""
    m = bpy.data.materials.new("Sun")
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial", (900, 0))
    em = node(nt, "ShaderNodeEmission", (700, 0))
    tc = node(nt, "ShaderNodeTexCoord", (-700, 200))
    gran = node(nt, "ShaderNodeTexNoise", (-500, 200), noise_dimensions="4D")
    gran.inputs["Scale"].default_value = 9.0
    gran.inputs["Detail"].default_value = 10.0
    gran.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], gran.inputs["Vector"])
    for f, w in ((1, 0.0), (FRAMES + 1, FRAMES / FPS * 0.05)):  # the surface boils
        gran.inputs["W"].default_value = w
        gran.inputs["W"].keyframe_insert("default_value", frame=f)
    lw = node(nt, "ShaderNodeLayerWeight", (-500, -100))
    lw.inputs["Blend"].default_value = 0.35
    limb = node(nt, "ShaderNodeMath", (-300, -100), operation="ADD")
    nt.links.new(lw.outputs["Facing"], limb.inputs[0])
    sub = node(nt, "ShaderNodeMath", (-300, 100), operation="MULTIPLY_ADD")
    sub.inputs[1].default_value = 0.35
    sub.inputs[2].default_value = -0.17
    nt.links.new(gran.outputs["Fac"], sub.inputs[0])
    nt.links.new(sub.outputs[0], limb.inputs[1])
    ramp = node(nt, "ShaderNodeValToRGB", (-100, 0))
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (1.0, 0.93, 0.78, 1)
    e[1].position, e[1].color = 0.95, (0.85, 0.22, 0.04, 1)
    e.new(0.55).color = (1.0, 0.62, 0.25, 1)
    nt.links.new(limb.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    bright = node(nt, "ShaderNodeMath", (300, -200), operation="MULTIPLY")
    inv = node(nt, "ShaderNodeMath", (100, -250), operation="SUBTRACT")
    inv.inputs[0].default_value = 1.15
    nt.links.new(limb.outputs[0], inv.inputs[1])
    nt.links.new(inv.outputs[0], bright.inputs[0])
    level = node(nt, "ShaderNodeValue", (100, -400))
    nt.links.new(level.outputs[0], bright.inputs[1])
    nt.links.new(bright.outputs[0], em.inputs["Strength"])
    nt.links.new(em.outputs[0], out.inputs[0])
    return m, level.outputs[0]


def corona_material():
    """A shell that glows at its edge and is clear in the middle: a corona
    round the sun, blended over what is behind it."""
    m = bpy.data.materials.new("Corona")
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial", (600, 0))
    lw = node(nt, "ShaderNodeLayerWeight", (-400, -100))
    lw.inputs["Blend"].default_value = 0.5
    edge = node(nt, "ShaderNodeMath", (-200, -100), operation="POWER")
    edge.inputs[1].default_value = 2.5
    nt.links.new(lw.outputs["Facing"], edge.inputs[0])
    level = node(nt, "ShaderNodeValue", (-200, -300))
    mul = node(nt, "ShaderNodeMath", (0, -150), operation="MULTIPLY")
    nt.links.new(edge.outputs[0], mul.inputs[0])
    nt.links.new(level.outputs[0], mul.inputs[1])
    em = node(nt, "ShaderNodeEmission", (200, 100))
    em.inputs["Color"].default_value = (1.0, 0.45, 0.12, 1)
    nt.links.new(mul.outputs[0], em.inputs["Strength"])
    tr = node(nt, "ShaderNodeBsdfTransparent", (200, -100))
    add = node(nt, "ShaderNodeAddShader", (400, 0))
    nt.links.new(em.outputs[0], add.inputs[0])
    nt.links.new(tr.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs[0])
    m.surface_render_method = "BLENDED"
    return m, level.outputs[0]


class Sun:
    def __init__(self):
        m, self.core = sun_material()
        self.ob = sphere("Sun", 1.0, m, 64)
        self.ob.visible_shadow = False
        # no corona shell: blended over the inner planets it washed them
        # out; the glow comes from the bloom in finish.sh
        lamp = bpy.data.lights.new("Sunlight", "POINT")
        lamp.energy = 6000
        lamp.color = (1.0, 0.9, 0.75)
        lamp.shadow_soft_size = 1.0  # times the system's scale, in Planets
        self.lamp = lamp
        link(bpy.data.objects.new("Sunlight", lamp))

        self.energy = lamp.energy  # Planets scales it by the system's size
        # the sun is white already, so a flare alone would not show: a meal
        # (and 2026 waking) throws off a corona of orange fire, for a moment
        m, self.gulp_glow = corona_material()
        self.gulp = sphere("Gulp", 1.0, m, 48)
        self.gulp.visible_shadow = False

    def update(self, frame, flare, calm=1.0, since=None):
        """Dim through the quiet years; a flare, a gulp and a little more
        sun for every class it swallows. With since (the party's: see
        TL.sun), a meal plays out on the film's clock and calm leaves it be
        (the shockwaves' flare comes in already calmed); without it (the
        world film's), on the world's clock, calmed as the shockwaves are."""
        r, meal, light = TL.sun(frame, since)
        if since is None:
            meal *= calm
        else:
            meal = max(meal - 0.02, 0.0) / 0.98   # out, not a long tail of nothing (each step of it a new fingerprint)
        self.ob.scale = [r] * 3
        self.core.default_value = (7.0 + 14.0 * max(flare, meal)) * light ** 3.5
        self.lamp.energy = self.energy * (0.35 + 0.65 * light) * (1 + 0.6 * meal)
        self.gulp.scale = [r * (1.05 + 0.9 * (1 - meal) ** 0.6)] * 3
        self.gulp_glow.default_value = 9.0 * meal ** 1.5
        self.gulp.hide_render = meal < 0.02 if since is None else meal <= 0.0
        return r


# ---------------------------------------------------------------- planets

def band_image(k):
    """The planet's bands: its own lines, pole to pole, long lines bright,
    short and blank ones dark, stretched to the planet's own range."""
    p = S.PROFILES.get(k) or [0.5] * 8
    lo, hi = min(p), max(p)
    v = [(x - lo) / (hi - lo) if hi > lo else 0.5 for x in p]
    img = bpy.data.images.new("Bands " + k, 4, len(v), float_buffer=True)
    px = np.repeat(np.array(v, dtype=np.float32)[::-1], 4)  # row 0 is the south pole
    rgba = np.ones((len(v) * 4, 4), dtype=np.float32)
    rgba[:, 0] = rgba[:, 1] = rgba[:, 2] = px
    img.colorspace_settings.name = "Non-Color"  # before the pixels: it reloads the buffer
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return img


def planet_material(k):
    """A gas giant banded by its own source code, swirled by noise, with a
    rim of its era's colour that flares while commits land on it."""
    rgb = era(k)
    m = bpy.data.materials.new("Planet " + k)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.55
    b.inputs["Specular IOR Level"].default_value = 0.25
    b.inputs["Emission Color"].default_value = (*rgb, 1)
    b.inputs["Emission Strength"].default_value = 0.03
    out = nt.nodes["Material Output"]
    seed = (sum(map(ord, k)) % 97) * 0.37
    # the bands: latitude, swirled
    tc = node(nt, "ShaderNodeTexCoord", (-1400, 0))
    sep = node(nt, "ShaderNodeSeparateXYZ", (-1200, 100))
    nt.links.new(tc.outputs["UV"], sep.inputs[0])
    swirl = node(nt, "ShaderNodeTexNoise", (-1200, -150))
    swirl.inputs["Scale"].default_value = 2.2
    swirl.inputs["Detail"].default_value = 6.0
    swirl.inputs["Distortion"].default_value = 1.5
    swirl.noise_dimensions = "4D"
    swirl.inputs["W"].default_value = seed
    nt.links.new(tc.outputs["Object"], swirl.inputs["Vector"])
    off = node(nt, "ShaderNodeMath", (-1000, -150), operation="MULTIPLY_ADD")
    off.inputs[1].default_value = 0.07
    off.inputs[2].default_value = -0.035
    nt.links.new(swirl.outputs["Fac"], off.inputs[0])
    lat = node(nt, "ShaderNodeMath", (-850, 50), operation="ADD")
    nt.links.new(sep.outputs["Y"], lat.inputs[0])
    nt.links.new(off.outputs[0], lat.inputs[1])
    comb = node(nt, "ShaderNodeCombineXYZ", (-700, 50))
    comb.inputs["X"].default_value = 0.5
    nt.links.new(lat.outputs[0], comb.inputs["Y"])
    tex = node(nt, "ShaderNodeTexImage", (-550, 50))
    tex.image = band_image(k)
    tex.extension = "EXTEND"
    nt.links.new(comb.outputs[0], tex.inputs["Vector"])
    # fine grain, so close-ups are not smooth
    grain = node(nt, "ShaderNodeTexNoise", (-550, -250))
    grain.inputs["Scale"].default_value = 28.0
    grain.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], grain.inputs["Vector"])
    # big classes average many lines into each band, which flattens them:
    # stretch their bands harder
    c = min(max(S.SIZES[-1].get(k, max(s.get(k, 0) for s in S.SIZES)) / 2000.0, 0.0), 1.0)
    stretch = node(nt, "ShaderNodeMapRange", (-400, 50))
    stretch.inputs["From Min"].default_value = 0.3 * c
    stretch.inputs["From Max"].default_value = 1.0 - 0.3 * c
    nt.links.new(tex.outputs["Color"], stretch.inputs["Value"])
    mixv = node(nt, "ShaderNodeMix", (-300, 0), data_type="FLOAT")
    mixv.inputs["Factor"].default_value = 0.18 - 0.08 * c
    nt.links.new(stretch.outputs["Result"], mixv.inputs["A"])
    nt.links.new(grain.outputs["Fac"], mixv.inputs["B"])
    ramp = node(nt, "ShaderNodeValToRGB", (-120, 0))
    # the sun is a point light, so the inner planets get far more of it:
    # darker surfaces there keep every planet's bands readable
    lit = min(max((S.ORBIT[k] / 9.0) ** 2, 0.15), 1.0)
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (*[c * 0.05 * lit for c in rgb], 1)
    e[1].position, e[1].color = 1.0, (*[min(c * 1.05 + 0.08, 1) * lit for c in rgb], 1)
    e.new(0.45).color = (*[c * 0.45 * lit for c in rgb], 1)
    nt.links.new(mixv.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = node(nt, "ShaderNodeBump", (-120, -300))
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.02
    nt.links.new(mixv.outputs["Result"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    # a rim of the planet's own colour, brighter while commits land on it
    lw = node(nt, "ShaderNodeLayerWeight", (-400, -500))
    lw.inputs["Blend"].default_value = 0.3
    pw = node(nt, "ShaderNodeMath", (-200, -500), operation="POWER")
    pw.inputs[1].default_value = 5.0
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    glow = node(nt, "ShaderNodeValue", (-200, -700))
    glow.outputs[0].default_value = 0.0
    base = node(nt, "ShaderNodeMath", (-50, -700), operation="ADD")
    base.inputs[1].default_value = 0.7
    nt.links.new(glow.outputs[0], base.inputs[0])
    mul = node(nt, "ShaderNodeMath", (0, -500), operation="MULTIPLY")
    nt.links.new(pw.outputs[0], mul.inputs[0])
    nt.links.new(base.outputs[0], mul.inputs[1])
    em = node(nt, "ShaderNodeEmission", (150, -500))
    em.inputs["Color"].default_value = (*rgb, 1)
    nt.links.new(mul.outputs[0], em.inputs["Strength"])
    add = node(nt, "ShaderNodeAddShader", (350, -300))
    nt.links.new(b.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs["Surface"])
    return m, glow.outputs[0]


RING = (1.4, 2.3)   # the ring, in radii of its planet
RING_TILT = 0.47    # and how far it leans, as Saturn's does


def planet_ring(k):
    """A ring banded by the class's .ui: bright where its lines are long,
    gaps where they are short."""
    v = np.array(S.RING_BANDS, dtype=np.float32)
    lo, hi = np.percentile(v, 10), np.percentile(v, 90)
    v = np.clip((v - lo) / max(hi - lo, 1e-6), 0.0, 1.0) ** 1.5
    img = bpy.data.images.new("Ring " + k, len(v), 1, float_buffer=True)
    rgba = np.ones((len(v), 4), dtype=np.float32)
    rgba[:, 0] = rgba[:, 1] = rgba[:, 2] = v
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    rgb = era(k)
    m = bpy.data.materials.new("Ring " + k)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tex = node(nt, "ShaderNodeTexImage", (-600, 0))
    tex.image = img
    tex.extension = "EXTEND"
    tex.interpolation = "Closest"
    nt.links.new(tex.outputs["Color"], b.inputs["Alpha"])
    b.inputs["Base Color"].default_value = (*[min(c * 0.7 + 0.3, 1) for c in rgb], 1)
    b.inputs["Roughness"].default_value = 0.8
    b.inputs["Emission Color"].default_value = (*rgb, 1)
    b.inputs["Emission Strength"].default_value = 0.6
    m.surface_render_method = "BLENDED"
    n = 192
    verts, faces, uvs = [], [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        verts += [(r * math.cos(a), r * math.sin(a), 0.0) for r in RING]
    for i in range(n):
        j = (i + 1) % n
        faces.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
        uvs += [(0.0, 0.5), (1.0, 0.5), (1.0, 0.5), (0.0, 0.5)]
    me = bpy.data.meshes.new("Ring " + k)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [c for p in uvs for c in p])
    me.materials.append(m)
    ob = link(bpy.data.objects.new("Ring " + k, me))
    ob.visible_shadow = False
    ob.rotation_euler = (RING_TILT, 0.0, 0.0)
    return ob


class Planet:
    def __init__(self, k, cam):
        self.k = k
        mat, self.glow = planet_material(k)
        self.ob = sphere("Planet " + k, 1.0, mat)
        # the class with the largest .ui wears it as a ring
        self.ring = planet_ring(k) if k == S.RINGED else None
        om, self.orbit_glow = glow_material("Orbit " + k, era(k), 0.0)
        self.orbit = ring_mesh("Orbit " + k, k, 0.022 / S.ORBIT[k], om)
        self.orbit.scale = [S.ORBIT[k]] * 3
        self.label = None
        lm, self.label_glow = glow_material("Label " + k, (0.92, 0.95, 1.0), 0.0)
        cu = bpy.data.curves.new("Label " + k, "FONT")
        cu.body = S.DISPLAY[k]
        cu.size = 0.32
        cu.font = bpy.data.fonts.load(LATO, check_existing=True)
        cu.align_x = "CENTER"
        cu.materials.append(lm)
        self.label = link(bpy.data.objects.new("Label " + k, cu))
        self.label.visible_shadow = False
        self.label.rotation_mode = "QUATERNION"

    def update(self, frame, cam_loc, cam_rot, labels=1.0):
        k = self.k
        on = TL.alive(k, frame)
        r = TL.size(k, frame) if on else 0.0
        hidden = r < 0.01
        self.ob.hide_render = hidden
        self.label.hide_render = hidden
        x, y, z = TL.place(k, frame)
        self.ob.location = (x, y, z)
        self.ob.scale = [max(r, 0.001)] * 3
        # each planet spins on its own tilted axis
        n = S.ORDER.index(k)
        self.ob.rotation_euler = (RING_TILT if self.ring else 0.25 * math.sin(n * 2.1), 0.0,
                                  TL.t_of(frame) * (0.25 + 0.1 * math.sin(n)))
        if self.ring:
            self.ring.location = (x, y, z)
            self.ring.scale = [max(r, 0.001)] * 3
            self.ring.hide_render = hidden
        self.glow.default_value = 6.0 * TL.touched(k, frame)
        # the orbit appears once the planet has reached it
        drift = 1.0
        if S.DONOR.get(k):
            drift = min(max((frame - TL.BIRTH[k]) / TL.DRIFT, 0.0), 1.0)
        dead = 1.0 if k not in TL.DEATH or frame < TL.DEATH[k] else 0.0
        self.ob.visible_shadow = bool(dead)  # falling into the lamp, it would black out the system
        self.orbit_glow.default_value = 0.12 * on * drift * dead
        self.orbit.hide_render = not (on and drift * dead > 0)
        # names: on the big planets (fewer of them the further out the
        # camera is), and on new ones for their first seconds
        n = TL.lines_at(k, frame)
        need = LABEL_LINES + 45 * max(math.dist(cam_loc, (0, 0, 0)) - 10, 0)
        big = min(max((n - need) / 250 + 1, 0.0), 1.0)
        age = (frame - TL.BIRTH[k]) / FPS
        fresh = min(max(4 - age, 0.0), 1.0) if age >= 0 else 0.0
        g = 0.0 if hidden else max(big, fresh, 1.0 if k == "mainwindow" else 0.0)
        g *= labels
        # a billboard: turned as the camera is, so the name is level on
        # screen however the camera rolls, and set above the planet's
        # outline as the camera sees it, so it never runs across its planet
        d = math.dist(cam_loc, (x, y, z))
        up = cam_rot @ Vector((0.0, 1.0, 0.0))
        top = 1.16
        if self.ring:  # clear of the ring as well: its reach along screen-up
            normal = Vector((0.0, -math.sin(RING_TILT), math.cos(RING_TILT)))
            top = max(top, RING[1] * math.sqrt(max(1 - up.dot(normal) ** 2, 0.0)) + 0.06)
        gap = r * top + 0.1 + 0.02 * d
        self.label.rotation_quaternion = cam_rot
        self.label.location = (x + up.x * gap, y + up.y * gap, z + up.z * gap)
        self.label.scale = [0.06 * d + 0.24] * 3
        self.shown = g  # Planets.declutter has the last word


# ---------------------------------------------------------------- releases

class Shockwaves:
    """A ring of light out from the sun for every release."""

    POOL = 12   # 2015 has eleven releases in the air at once
    LIFE = 3.0 * FPS

    def __init__(self):
        self.rel = TL.releases()
        self.rings = []
        for i in range(self.POOL):
            m, s = glow_material(f"Wave {i}", (1.0, 0.8, 0.5), 0.0)
            ob = ring_mesh(f"Wave {i}", None, 0.006, m)
            self.rings.append((ob, s))

    def update(self, frame, calm=1.0, sun=1.0):
        live = [(frame - f0, name) for f0, name in self.rel if 0 <= frame - f0 < self.LIFE]
        live = live[-self.POOL:] if calm > 0 else []  # the newest, if more than the pool
        flare = 0.0
        for i, (ob, s) in enumerate(self.rings):
            if i < len(live):
                age, name = live[i]
                u = age / self.LIFE
                big = "rc" not in name and "beta" not in name
                ob.scale = [1.2 * sun + 26 * u ** 0.7] * 3
                s.default_value = (4.0 if big else 2.0) * (1 - u) ** 2 * calm
                ob.hide_render = False
                flare = max(flare, (1 - u) ** 4 * (1.0 if big else 0.5))
            else:
                ob.hide_render = True
        return flare * calm


# ---------------------------------------------------------------- tests

class Belt:
    """The tests: a belt of rocks round the whole system, one for every
    ROCK_LINES lines under tests/, in the colour of the year it was written.
    One mesh; a rock that is not there yet is a point."""

    def __init__(self):
        import bmesh
        from datetime import datetime
        rng = np.random.default_rng(43547)
        n = int(max(TL.ROCKS)) + 1
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        base = np.array([v.co[:] for v in bm.verts], dtype=np.float32)
        tris = np.array([[v.index for v in f.verts] for f in bm.faces])
        bm.free()
        nv = len(base)
        size = 0.035 + 0.11 * rng.random(n) ** 3
        a = rng.uniform(0, 2 * math.pi, n)
        rad = TL.BELT + np.clip(rng.normal(0, 0.55, n), -1.4, 1.4)
        self.centre = np.stack([rad * np.cos(a), rad * np.sin(a),
                                rng.normal(0, 0.22, n)], axis=1).astype(np.float32)
        # every rock its own lump: the vertices pushed in and out, squashed
        lump = base[None] * rng.uniform(0.6, 1.25, (n, nv, 1)) * rng.uniform(0.6, 1.2, (n, 1, 3))
        self.local = (lump * size[:, None, None]).astype(np.float32)
        faces = (tris[None] + (np.arange(n) * nv)[:, None, None]).reshape(-1, 3)
        me = bpy.data.meshes.new("Belt")
        me.from_pydata((self.centre[:, None] + self.local).reshape(-1, 3).tolist(), [],
                       faces.tolist())
        col = me.color_attributes.new("Era", "FLOAT_COLOR", "POINT")
        rgba = []
        for i in range(n):
            y = datetime.fromtimestamp(S.TIMES[TL.rock_born(min(i, n - 2))]).year
            c = [c for y0, c in ERA if y >= y0][-1]
            rgba += [(*[v * 0.55 + 0.3 for v in c], 1.0)] * nv
        col.data.foreach_set("color", np.array(rgba, dtype=np.float32).ravel())
        m = bpy.data.materials.new("Belt")
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 0.9
        vc = node(nt, "ShaderNodeVertexColor", (-300, 0), layer_name="Era")
        nt.links.new(vc.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(vc.outputs["Color"], b.inputs["Emission Color"])
        self.glow = b.inputs["Emission Strength"]
        me.materials.append(m)
        self.me = me
        self.ob = link(bpy.data.objects.new("Belt", me))
        self.ob.visible_shadow = False
        self.n = n

    def update(self, frame):
        have = TL.rocks(frame)
        s = np.clip(have - np.arange(self.n), 0.0, 1.0).astype(np.float32)
        co = self.centre[:, None] + self.local * s[:, None, None]
        self.me.vertices.foreach_set("co", co.ravel())
        self.me.update()
        self.ob.rotation_euler = (0.0, 0.0, TL.t_of(frame) * TL.SPEED
                                  * (S.ORBIT[S.ORDER[0]] / TL.BELT) ** 1.5)
        # it glints while tests are being written
        new = have - TL.rocks(frame - 6)
        self.glow.default_value = 0.25 + 1.5 * min(new / 6.0, 1.0)
        self.ob.hide_render = have < 0.01


# ---------------------------------------------------------------- the system

class Planets:
    """The whole system under one empty: place, tilt and scale it with
    root. Its sun lights only its planets (light linking)."""

    def __init__(self, cam, location, rotation, scale):
        global COLLECTION
        COLLECTION = bpy.data.collections.new("Planets")
        bpy.context.scene.collection.children.link(COLLECTION)
        self.root = bpy.data.objects.new("Planets", None)
        COLLECTION.objects.link(self.root)
        self.root.location = location
        self.root.rotation_euler = rotation
        self.root.scale = [scale] * 3
        self.scale = scale
        self.cam = cam
        self.sun = Sun()
        final = {k: max(b.get(k, 0) for b in S.SIZES) for k in S.ORDER}
        self.planets = sorted((Planet(k, cam) for k in S.ORDER),
                              key=lambda p: (p.k != "mainwindow", -final[p.k]))
        self.waves = Shockwaves()
        self.belt = Belt()
        self.liquid = Liquid(self.planets)
        self.bodies = bpy.data.collections.new("Planet bodies")
        for p in self.planets:
            self.bodies.objects.link(p.ob)
            if p.ring:
                self.bodies.objects.link(p.ring)
        self.bodies.objects.link(self.belt.ob)
        self.sun.lamp.energy *= scale * scale
        self.sun.energy = self.sun.lamp.energy
        self.sun.lamp.shadow_soft_size *= scale
        lamp_ob = bpy.data.objects["Sunlight"]
        lamp_ob.light_linking.receiver_collection = self.bodies
        for ob in COLLECTION.objects:
            if ob is not self.root and ob.parent is None:
                ob.parent = self.root
        self.labels = 1.0

    def declutter(self, seen, card, log=0.0):
        """Names give way on screen: to the frame's edge, to the chapter
        card's corner while one is up (card: how much of it, and how far
        right it reaches), to the commit log's corner (log: how much of
        it), and to the names of bigger classes. Every step
        is gradual, so nothing pops."""
        cd = self.cam.data
        k0 = cd.lens / (cd.sensor_width / 2)
        s = bpy.context.scene.render
        top = s.resolution_y / s.resolution_x  # half the frame's height; its half width is 1
        to_cam = seen.inverted() @ self.root.matrix_world
        strength, right = card
        boxes = []
        for p in self.planets:
            g = p.shown
            c = to_cam @ p.label.location
            if g < 0.02 or c.z > -0.01:
                p.label.hide_render = True
                continue
            k = k0 / -c.z
            size = 0.32 * p.label.scale[0] * self.scale * k
            hw, hh = 0.28 * size * len(p.label.data.body), 0.45 * size
            x, y = c.x * k, c.y * k + hh
            f = min(max(min(1 - abs(x) - hw, top - abs(y) - hh) / 0.03, 0.0), 1.0)
            # a chapter card stands top left: x from the left edge to the
            # middle, y down to a quarter of the height
            inside = min(right + 0.03 - (x - hw), (y + hh) - (top - 0.27 * 2 * top))
            f *= 1 - strength * min(max(inside / 0.04, 0.0), 1.0)
            # the log stands bottom left: x to 0.52, y up to 0.3 of the height
            inside = min(0.55 - (x - hw), (-top + 0.3 * 2 * top) - (y - hh))
            f *= 1 - log * min(max(inside / 0.04, 0.0), 1.0)
            for x2, y2, hw2, hh2, f2 in boxes:
                over = min(hw + hw2 - abs(x - x2), hh + hh2 - abs(y - y2))
                f *= 1 - f2 * min(max(over / hh, 0.0), 1.0)
            boxes.append((x, y, hw, hh, f * min(g, 1.0)))
            p.label_glow.default_value = 2.0 * g * f
            p.label.hide_render = g * f < 0.02

    def local(self, p):
        """A world point in the system's own coordinates."""
        return tuple(self.root.matrix_world.inverted() @ Vector(p))

    def update(self, f, cam_world, labels=1.0, calm=1.0, card=(0.0, -1.0), log=0.0, since=None):
        bpy.context.view_layer.update()
        cam = self.local(cam_world)
        # the camera's turn (with its tracking and roll), in the system's frame
        seen = self.cam.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
        self.seen = seen.copy()   # (the camera as evaluated now: the sky takes it from here, see World.update)
        rot = self.root.matrix_world.to_quaternion().inverted() @ seen.to_quaternion()
        flare = self.waves.update(f, calm, TL.sun(f, since)[0])
        self.sun.update(f, flare, calm, since)
        self.belt.update(f)
        for p in self.planets:
            p.update(f, cam, rot, labels)
        self.declutter(seen, card, log)
        if os.environ.get("LIQUID", "1") != "0":
            self.liquid.update()  # planets that touch run together
