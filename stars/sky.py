"""The contributors as the stars of the world's sky.

Every contributor is one star: it lights at their first commit, as bright as
their share of the work, and stands in the order they came (the first in the
west, the newest in the east, each with the same room). Arriving, it opens
for a moment into a face and a name, and a translator's language under it.
When a commit lands, a streak runs from its author's star down to the
glowing front. At the end the stars open into faces and names: the credits, packed so that no name lies on
a face or on another name (each under its face, or over or beside it where under it would). Who has no picture
opens into a smaller disc of their colour, their initials on it (initials.py).

Who opened an issue (count_reporters.py) is a star too: a small pale one, lit on the day they first asked, among
the others; at the end it opens into a small face in the crowd, without a name; without a picture, it stays a star.

Before it lights, a newcomer lurks: from their first contact on GitHub (an issue, a pull request, a comment or a review;
a bar for anyone without one), a faint point in their own colour breathes and brightens on their place, kindles into
their star, and their face is full on their bell.
"""
import colorsys
import hashlib
import json
import math
import os
from datetime import datetime

import bpy

import clock as C
import shots

HERE = os.path.dirname(os.path.abspath(__file__))
LATO = os.path.join(os.path.dirname(HERE), "assets", "fonts", "Lato-Regular.ttf")
FAR = shots.SKY_FAR           # metres to the sky's dome, beyond the planets
CENTRE = shots.SKY_CENTRE     # the dome's centre, at the foot of the wall
from .people import people  # noqa: E402,F401
from . import swoosh  # noqa: E402


azimuth, dome = shots.azimuth, shots.dome
TOWN = (shots.CITY_AT[0], shots.CITY_AT[1] + 10, 30.0)   # where the lasers come from: over the town


def place(p, rank, n):
    """Direction of a person's star: west to east in order of arrival, scattered like a real sky's
    (shots._places)."""
    return dome(*shots.home(rank, p["name"]))


def asked(rank, n, login):
    """Direction of the star of someone who opened an issue (shots._places)."""
    return dome(*shots.asked_home(login))


ASKED_PORT = 1.0    # degrees across, a reporter's face in the crowd (a committer's is 2.3 to 4.4); without a picture, a star
DISC = .7           # and someone without a picture opens into a disc this much of their portrait's size, their initials on it
INK = .72           # how wide a line of a name stands, of its Lato advance at the same size (as Blender sets it)
GAP = .12           # degrees: the least room in the crowd between one face or name and the next
SKYLINE = 12.0      # degrees up, where the platforms' logos stand: just over the far mesas, under the stars
LOGO_WIDE = 4.2     # degrees across, at most, a logo on the skyline
DONOR_PORT = 2.6    # and a donor's: as anyone's (giving is one way of many to make it, not a bigger one)
SWELL = .11         # how much larger a face in the crowd is on the kick, at most (0.7 to 1.3 of it: by who it is)
# the bars of 'everyone' in which who came back in 2026 stand open again: under the card that counts them, on its
# master, and close on them in the cut-away; not in the town's bar between, where two of them would hang cut at its
# top edge; shut on the cut to the newcomers
BACK_BARS = ((0, 2), (3, 4))
GOLD, GOLD_TEXT = (1.0, .76, .3), (1.0, .82, .45)


def unblurred(m):
    """A name in the sky is drawn as its star is, blended and (a very little) see-through: EEVEE gives such a
    surface no motion of its own, so its motion blur smears the name only as far as the view turns, as it does
    the star's glow, and not with the star's own flight (a bot crossing the sky, the lattice snapping in), which
    would wipe out the letters while the glow beside them stays sharp. Call it once the material is wired."""
    m.surface_render_method = "BLENDED"
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial")
    src = out.inputs["Surface"].links[0].from_socket
    see = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = .999
    nt.links.new(see.outputs[0], mix.inputs[1])
    nt.links.new(src, mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])


def text_label(name, body, rgb):
    """A line (or two) of Lato in rgb, hidden until shown: the object and its emission strength."""
    m = bpy.data.materials.new(name)
    m.node_tree.nodes.clear()
    o = node(m.node_tree, "ShaderNodeOutputMaterial", (300, 0))
    e = node(m.node_tree, "ShaderNodeEmission", (0, 0))
    e.inputs["Color"].default_value = (*rgb, 1)
    m.node_tree.links.new(e.outputs[0], o.inputs[0])
    unblurred(m)
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.align_x, cu.align_y = body, "CENTER", "TOP"
    cu.space_line = .92
    cu.font = bpy.data.fonts.load(LATO, check_existing=True)
    cu.materials.append(m)
    ob = bpy.data.objects.new(name, cu)
    ob.rotation_mode = "QUATERNION"
    ob.visible_shadow = False
    ob.hide_render = True
    bpy.context.scene.collection.objects.link(ob)
    return ob, e.inputs["Strength"]


def halo_material(name, rgb=None, thin=.035):
    """A thin ring that glows (for a quad), gold unless rgb: the material and its strength. It only adds light: on
    its line the sky shows through and the ring's glow on top of it, so as it fades it fades to nothing, not to a
    black line over whatever is behind it."""
    m = bpy.data.materials.new(name)
    m.surface_render_method = "BLENDED"
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial", (900, 0))
    tc = node(nt, "ShaderNodeTexCoord", (-900, 0))
    off = node(nt, "ShaderNodeVectorMath", (-700, 0), operation="SUBTRACT")
    off.inputs[1].default_value = (.5, .5, 0)
    nt.links.new(tc.outputs["UV"], off.inputs[0])
    r = node(nt, "ShaderNodeVectorMath", (-500, 0), operation="LENGTH")
    nt.links.new(off.outputs[0], r.inputs[0])
    d = node(nt, "ShaderNodeMath", (-350, 0), operation="SUBTRACT")   # how far from the ring at .45
    d.inputs[1].default_value = .45
    nt.links.new(r.outputs["Value"], d.inputs[0])
    ab = node(nt, "ShaderNodeMath", (-200, 0), operation="ABSOLUTE")
    nt.links.new(d.outputs[0], ab.inputs[0])
    band = node(nt, "ShaderNodeMapRange", (-50, 0))
    band.inputs["From Min"].default_value, band.inputs["From Max"].default_value = 0.0, thin
    band.inputs["To Min"].default_value, band.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(ab.outputs[0], band.inputs["Value"])
    em = node(nt, "ShaderNodeEmission", (300, -150))
    em.inputs["Color"].default_value = (*(rgb or GOLD), 1)
    tr = node(nt, "ShaderNodeBsdfTransparent", (300, 100))
    add = node(nt, "ShaderNodeAddShader", (450, -50))   # on the line: what is behind it, and the glow added
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    mix = node(nt, "ShaderNodeMixShader", (600, 0))
    nt.links.new(band.outputs["Result"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(add.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return m, em.inputs["Strength"]
# bars into the party in which a stadium wave runs through the crowd, west to east and back: the last two before the shut
WAVES = (shots.SHUT_BAR - 2, shots.SHUT_BAR - 1)


def swell(beat, film, h):
    """How much larger a face in the crowd is at film frame film, from the lock's opening to its shut: on every kick
    each face swells (by SWELL, more or less by who it is: h) and settles in an eighth of a second; a third of them,
    a different third on each open hat, a little on that too. So the people dance, each their own way, and not the
    lens. 0 before the opening and from the shut on, so the end title stands still."""
    if not beat or film is None:
        return 0.0
    bar = (C.t_of(film) - shots.start("party")) / shots.BAR
    if not shots.OPEN_BAR - 1e-6 <= bar < shots.SHUT_BAR - 1e-6:
        return 0.0
    k = beat["swell"]
    if (h + beat["hat_n"]) % 3 == 0:
        k = max(k, .35 * beat["hat"])
    return SWELL * (.7 + .6 * (h % 1000) / 1000) * k


def in_shot(p, room, film):
    """Whether the point p on the dome, and room degrees round it every way, is in the frame at film frame film
    (shots.camera: a sky being built has no camera of its own yet to ask)."""
    from mathutils import Vector
    v = shots.camera(film)
    eye = Vector(v["cam"])
    fw = (Vector(v["tgt"]) - eye).normalized()
    right = fw.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(fw)
    r = bpy.context.scene.render
    half = 18.0 / v["lens"]   # (a 36 mm sensor across)
    for q in (Vector(p) + d * FAR * math.radians(room) for d in (right, -right, up, -up)):
        d = q - eye
        z = d.dot(fw)
        if z <= 0 or abs(d.dot(right) / z) > half or abs(d.dot(up) / z) > half * r.resolution_y / r.resolution_x:
            return False
    return True


def on_top(ob, eye):
    """Bring a label along its line of sight to swoosh.OVER metres from the eye, scaled down to match: it looks
    just the same, and is drawn over everything."""
    k = swoosh.OVER / max((ob.location - eye).length, 1e-6)
    ob.location = eye + (ob.location - eye) * k
    ob.scale = [x * k for x in ob.scale]


def landing(front, eye):
    """Where a swoosh to the rock ends: a few metres this side of its glowing front."""
    from mathutils import Vector
    b, e = Vector(front), Vector(eye)
    return b + (e - b).normalized() * min(10.0, .03 * (e - b).length)


def wave(at, film):
    """How far up the wave lifts a face at at (a point on the dome) at film frame film: 0..1. In each bar of
    WAVES a crest crosses the crowd from one side to the other, the next bar back."""
    if film is None:
        return 0.0
    t = (C.t_of(film) - shots.start("party")) / shots.BAR
    k = next((n for n, b in enumerate(WAVES) if b <= t < b + 1), None)
    if k is None:
        return 0.0
    u = t - WAVES[k]
    v = [at[i] - CENTRE[i] for i in range(3)]
    x = (math.degrees(math.atan2(v[0], v[1])) / 48 + 1) / 2   # 0 at the west end of the crowd, 1 at the east
    crest = -.15 + 1.3 * u if k % 2 == 0 else 1.15 - 1.3 * u
    return math.exp(-((x - crest) / .09) ** 2)
BEHIND = 1.03       # and how much further away than the dome they stand


LOCK_EL = 31.0     # where the padlock of the ending hangs, degrees up (its shackle's foot)
LOCK_HALF = 10.0   # half the logo's square, degrees
HOLE = (LOCK_EL + 3.5, 12.5)   # the clearing the portraits leave for it: centre (degrees up) and radius
SPAN = (48.0, 17.0, 42.5)      # the portraits' middles stay within this: degrees to either side, lowest, highest
TITLE = (19.0, 24.5)           # and this clear for the end title: degrees to either side of the middle, up to


def clearing(p, half, faces):
    """How much of a machine's name shows at p (on the dome; half its width, degrees): none in the clearing round
    the padlock (HOLE) once the faces are open, fading in over two degrees at its edge, so no name hangs on the
    heart; the same everywhere before the faces open."""
    v = [p[k] - CENTRE[k] for k in range(3)]
    el = math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))
    across = max(abs(math.degrees(math.atan2(v[0], v[1]))) * math.cos(math.radians(el)) - half, 0.0)
    k = min(max((math.hypot(across, el - HOLE[0]) - HOLE[1] + 1) / 2, 0.0), 1.0)
    return 1 - faces * (1 - k * k * (3 - 2 * k))


def smooth(k):
    """0 up to 0, 1 from 1, and an S between: so nothing pops."""
    k = min(max(k, 0.0), 1.0)
    return k * k * (3 - 2 * k)


def arriving(x, film):
    """Where one who arrives is, at film frame film: (on, glow, u, hello). on: their star, lit over the KINDLE frames
    before the face opens. glow: their lurking light faded in (0 when not lurking). u: 0..1 along the lurk. hello:
    the face, full on the apex, closing from 44 to 64 frames after it."""
    k0 = x["open"] - shots.KINDLE
    on = smooth((film - k0) / shots.KINDLE)
    glow = u = 0.0
    if x["lurk"] is not None and x["lurk"] <= film < x["open"]:
        glow = smooth((film - x["lurk"]) / 12)
        u = min(max((film - x["lurk"]) / max(k0 - x["lurk"], 1.0), 0.0), 1.0)
    a = film - x["apex"]
    hello = (min(max((a + x["rise"]) / x["rise"], 0.0), 1.0) * min(max((64 - a) / 20, 0.0), 1.0)
             if a >= -x["rise"] and (x["rise"] > 1 or a >= 0) else 0.0)   # (on a cut on the bell: nothing before it)
    return on, glow, u, hello


def lurk_light(x, film, u, glow):
    """A lurker's light: (level, degrees across). Faint, it breathes on three slow waves that are no multiple of the
    beat (13, 29 and 47 frames: off the band, never on its hats), and grows on an ease-in, from a seventh of a
    reporter's light to a third more than one; one who lurks from a first contact (x['contact']) to two and a half
    reporters, so the long lurkers are seen to grow in their last second or two even in a wide shot."""
    tw = (.5 * math.sin(math.tau * film / 13 + x["ph"][0]) + .3 * math.sin(math.tau * film / 29 + x["ph"][1])
          + .2 * math.sin(math.tau * film / 47 + x["ph"][2]))
    grow, wide = (4.0, .08) if x.get("contact") is not None else (2.5, .06)
    return (1.0 + grow * u * u) * (1 + (.4 - .25 * u) * tw) * glow, .09 + wide * u * u


def phases(h):
    """Three phases of a lurker's breath, from its hash."""
    return (h % 997 / 997 * math.tau, h // 997 % 991 / 991 * math.tau, h // 987961 % 983 / 983 * math.tau)


def crowd(p, half):
    """How far a machine's name or square at p (on the dome; half its width, degrees) lies in the crowd of open
    faces: 1 inside SPAN with room round it for a face, and under its bottom row for the names that hang there,
    fading to 0 over two degrees past that, so a name moving out of the crowd comes up and one moving in goes."""
    v = [p[k] - CENTRE[k] for k in range(3)]
    el = math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))
    across = max(abs(math.degrees(math.atan2(v[0], v[1]))) * math.cos(math.radians(el)) - half, 0.0)
    out = max(across - (SPAN[0] + 3), SPAN[1] - 4 - el, el - (SPAN[2] + 3))
    return 1 - smooth(out / 2)


def trying(i, film):
    """How far the machine i is trying the lock at film frame film: 1 from just before it fires until its streak
    has struck the heart's rim, 0 before and after (padlock.py: one after another, a sixteenth apart)."""
    from .party import MACHINES, VOLLEY
    if film is None:
        return 0.0
    t = C.t_of(film) - shots.start("party") - (MACHINES + i * VOLLEY)
    return smooth((t + .3) / .25) * smooth((.6 - t) / .2)


def looking(rot, eye):
    """Where a point falls in the picture of the camera at eye, turned rot: a function of the point that gives its
    across and up (as tangents: x / depth) and its depth, or None behind the camera."""
    from mathutils import Vector
    to_cam = rot.inverted()

    def at(p):
        d = to_cam @ (Vector(p) - eye)
        return (d.x / -d.z, d.y / -d.z, -d.z) if d.z < 0 else None
    return at


def apart(a, b):
    """How far apart two boxes in the picture are, each (across, up, half its width, half its height) in tangents:
    0 where they touch or overlap. A point is a box of no size."""
    return math.hypot(max(abs(a[0] - b[0]) - a[2] - b[2], 0.0), max(abs(a[1] - b[1]) - a[3] - b[3], 0.0))


def _seg_box(u, v, b):
    """How far the segment u-v in the picture keeps from a box (across, up, half width, half height), in tangents:
    0 where it crosses or touches it."""
    x0, x1, y0, y1 = b[0] - b[2], b[0] + b[2], b[1] - b[3], b[1] + b[3]
    dx, dy = v[0] - u[0], v[1] - u[1]
    lo, hi = 0.0, 1.0   # (Liang-Barsky: the part of the segment inside the box)
    for p, q in ((-dx, u[0] - x0), (dx, x1 - u[0]), (-dy, u[1] - y0), (dy, y1 - u[1])):
        if p == 0:
            if q < 0:
                lo, hi = 1.0, 0.0
        elif p < 0:
            lo = max(lo, q / p)
        else:
            hi = min(hi, q / p)
    if lo <= hi:
        return 0.0

    def to_seg(c):
        n = dx * dx + dy * dy
        k = min(max(((c[0] - u[0]) * dx + (c[1] - u[1]) * dy) / n, 0.0), 1.0) if n else 0.0
        return math.hypot(u[0] + dx * k - c[0], u[1] + dy * k - c[1])
    return min([apart((u[0], u[1], 0, 0), b), apart((v[0], v[1], 0, 0), b)]
               + [to_seg(c) for c in ((x0, y0), (x0, y1), (x1, y0), (x1, y1))])


def ink(lines, shape):
    """A name's ink, line by line, in units of its text size: (width, top, foot) each, up from where the name
    hangs (its object's origin). Lato's lines are measured (as wide as Blender sets them, INK); a name drawn as a
    picture (shape: its width, height and drop) is one block round its middle."""
    global _LATO
    if shape[2]:
        return [(shape[0], shape[1] / 2, -shape[1] / 2)]
    if _LATO is None:
        from PIL import ImageFont
        _LATO = ImageFont.truetype(LATO, 1000)
    return [(INK * _LATO.getlength(x) / 1000, -.18 - .92 * k, -.86 - .92 * k) for k, x in enumerate(lines)]


_LATO = None


def hang(side, size, text, block, drop=0.0):
    """Where a name hangs from its face's middle, along the view's right and up (in the units of size and text,
    the face's quad and the name's text): under it, as everyone arriving; or in the crowd, if there it would lie on
    another, over it or beside it. block is its ink (ink()), drop how far under where it hangs a picture's is."""
    if side == "below":
        return 0.0, -(size * .5 + text * (.25 + drop))
    top, foot = max(b[1] for b in block), min(b[2] for b in block)
    if side == "above":
        return 0.0, size * .5 + text * (.3 - foot)
    wide = max(b[0] for b in block)
    return (1 if side == "right" else -1) * (size * .5 + text * (.3 + wide / 2)), -text * (top + foot) / 2


SIDES = ("below", "above", "left", "right")


def figure(port, text, block, drop, sides=SIDES):
    """Someone in the crowd as spread() packs them, in degrees: their face (a radius), and for each side their
    name may hang on, its lines as capsules (across, up from the face's middle; half their length; radius), a
    row of small circles each; GAP round all of it. A capsule's round ends reach past the line's ends far enough
    to hold its corners too (a capital at the start, a descender at the end), so two names in a row keep GAP
    between them end to end as well as above and below."""
    names = {}
    for side in sides:
        x, y = hang(side, port, text, block, drop)
        names[side] = [(x, y + text * (top + foot) / 2, max(text * w / 2 - .4 * text * (top - foot) / 2, 0.0),
                        text * (top - foot) / 2 + GAP / 2) for w, top, foot in block]
    return {"face": port * .47 + GAP / 2, "names": names}


ASPECT = 2.0          # the film's frame: twice as wide as high (build_scene.py)
MARGIN = (.02, .06)   # how far in from its edges the crowd keeps (of half the frame, across and up: up, as far
                      # as a hit pushes in, shots.camera, so the east wing coming in on one cuts no name at its foot)


def crowd_views():
    """The frames the open crowd is seen in (shots.cut("party")): the wide over the party, and the still frames on
    its west wing and its east; each the eye, its forward, right and up, its lens over half the sensor, and which
    wing (-1 west, 1 east, 0 the wide). As the cuts key them: the song's push in on a hit is not in it, so the crowd
    does not hang on the song (shots.camera)."""
    party = shots.SHOTS[shots.NAMED["party"]]
    out = []
    for bars, wing in ((1.5, 0), (3, -1), (5, 1)):   # (bars from the lock's opening: OPEN_BAR+1 to +2, +2 to +4, +4 to +6)
        dt = (shots.OPEN_BAR + bars) * shots.BAR
        v = shots.camera(round((shots.start("party") + dt) * C.FPS) + 1)
        cut = next((a for a in party.get("angles", ()) if a["t0"] <= dt < a["t1"]), None)
        keys, lt = (cut["keys"], dt - cut["t0"]) if cut else (party["keys"], dt)
        lens = shots._hermite([k[0] for k in keys], [k[3] for k in keys], lt)
        fw = [v["tgt"][k] - v["cam"][k] for k in range(3)]
        n = math.sqrt(sum(x * x for x in fw))
        fw = [x / n for x in fw]
        r = [fw[1], -fw[0], 0.0]
        n = math.hypot(r[0], r[1])
        r = [x / n for x in r]
        u = [r[1] * fw[2] - r[2] * fw[1], r[2] * fw[0] - r[0] * fw[2], r[0] * fw[1] - r[1] * fw[0]]
        out.append({"eye": v["cam"], "fw": fw, "r": r, "u": u, "k": lens / 18.0, "wing": wing})
    return out


def seen(p, w):
    """Where the point p falls in the frame w: across and up its picture (as tangents: x / depth), and its depth."""
    rel = [p[k] - w["eye"][k] for k in range(3)]
    z = sum(rel[k] * w["fw"][k] for k in range(3))
    return sum(rel[k] * w["r"][k] for k in range(3)) / z, sum(rel[k] * w["u"][k] for k in range(3)) / z, z


def outside(p, body, w):
    """How far (in the frame w, -1..1 edge to edge each way) the body (capsules in metres, figure()) with its face
    at p must move to stand whole inside it, MARGIN in from its edges: (across, up). A wing asks it only of who
    stands in it, and not at its inner edge, where the crowd goes on into the other wing."""
    x, y, z = seen(p, w)
    if z <= 0 or w["wing"] and abs(x * w["k"]) >= 1:
        return 0.0, 0.0
    k, a = w["k"] / z, w["k"] * ASPECT / z
    x0 = min(x * w["k"] + (ox - h - r) * k for ox, oy, h, r in body)
    x1 = max(x * w["k"] + (ox + h + r) * k for ox, oy, h, r in body)
    y0 = min(y * w["k"] * ASPECT + (oy - r) * a for ox, oy, h, r in body)
    y1 = max(y * w["k"] * ASPECT + (oy + r) * a for ox, oy, h, r in body)
    lo, hi = -1 + MARGIN[0], 1 - MARGIN[0]
    dx = lo - x0 if w["wing"] <= 0 and x0 < lo else 0.0
    if w["wing"] >= 0 and x1 > hi:
        dx = hi - x1 if not dx else 0.0   # (wider than the frame: leave it)
    lo, hi = -1 + MARGIN[1], 1 - MARGIN[1]
    dy = lo - y0 if y0 < lo else hi - y1 if y1 > hi else 0.0
    return dx, (0.0 if y0 < lo and y1 > hi else dy)


def lies(a, b, gap=0.0):
    """How far two bodies lie on each other in one frame (each its face's place there, seen(), and its capsules
    in metres), summed over their capsules, less gap for each pair: in the picture's units (tangents)."""
    (xa, ya, za), sa = a
    (xb, yb, zb), sb = b
    out = 0.0
    for oa, pa, ha, ra in sa:
        for ob, pb, hb, rb in sb:
            dx = xa + oa / za - xb - ob / zb
            along = max(abs(dx) - ha / za - hb / zb, 0.0)
            out += max(ra / za + rb / zb - gap - math.hypot(along, ya + pa / za - yb - pb / zb), 0.0)
    return out


def spread(points, bodies, views, rounds=1500):
    """Push the crowd apart until nothing in it lies on anything else in the frames that see it, or as near as it
    will go. Each one is a body of capsules (figure(): degrees across and up the frame from their face's middle,
    half-length, radius) that moves whole: their face, and their name a row of circles as wide as its letters,
    which hangs from it along each frame's own up. Keep them out of the padlock's clearing, out of the end title's
    place, and whole inside the frames (crowd_views()). Unequal faces pack unevenly, so the portraits stand like
    a crowd, not in rows. A body of None stays where it is and takes no room (a star). It settles when nothing
    lies on anything, or when the worst of it has not got better for a hundred rounds (the crowd is a little
    more than its sky will hold: who is left touching, touches by a hair)."""
    m = FAR * math.radians(1)
    shape = [None if b is None else [(x * m, y * m, h * m, r * m) for x, y, h, r in b] for b in bodies]
    reach = [0.0 if b is None else max(math.hypot(x, y) + h + r for x, y, h, r in b) for b in shape]
    live = [i for i, b in enumerate(shape) if b is not None]
    pts = [list(p) for p in points]
    hole = dome(0.0, HOLE[0])
    clear = FAR * math.radians(HOLE[1])
    slack = FAR * math.radians(1.55)
    R = views[0]["r"]
    near, then = [], None
    low, since = 1e9, 0
    for _ in range(rounds):
        if then is None or max(sum((pts[i][k] - then[i][k]) ** 2 for k in range(3)) for i in live) > (slack / 2) ** 2:
            then = [list(p) for p in pts]   # who is near whom (and who stands in which frame): again whenever anyone
            near = []                         # has moved far
            for a, i in enumerate(live):
                for j in live[a + 1:]:
                    if sum((pts[i][k] - pts[j][k]) ** 2 for k in range(3)) < (reach[i] + reach[j] + slack) ** 2:
                        near.append((i, j))
            member = [{i for i in live if not w["wing"] or abs(seen(pts[i], w)[0] * w["k"]) < 1.1} for w in views]
        worst = 0.0
        for w, inside in zip(views, member):   # in each frame, as it is seen there
            at = {i: list(seen(pts[i], w)) for i in inside}
            for i, j in near:
                if i not in inside or j not in inside:
                    continue
                a, b = at[i], at[j]
                for oa, pa, ha, ra in shape[i]:
                    for ob, pb, hb, rb in shape[j]:
                        dx = a[0] + oa / a[2] - b[0] - ob / b[2]   # (a row of letters lies along the frame's across)
                        along = max(abs(dx) - ha / a[2] - hb / b[2], 0.0)
                        along = along if dx >= 0 else -along
                        dy = a[1] + pa / a[2] - b[1] - pb / b[2]
                        dist = math.hypot(along, dy) or 1e-9
                        gap = ra / a[2] + rb / b[2]
                        if dist < gap:
                            push = (gap - dist) / 2 / dist
                            a[0] += along * push
                            a[1] += dy * push
                            b[0] -= along * push
                            b[1] -= dy * push
                            worst = max(worst, (gap - dist) * a[2])
            for i in inside:   # each moved as far as its picture did
                x, y, z = seen(pts[i], w)
                dx, dy = at[i][0] - x, at[i][1] - y
                for k in range(3):
                    pts[i][k] += (w["r"][k] * dx + w["u"][k] * dy) * z
        for n in live:
            p = pts[n]
            for ox, oy, h, r in shape[n]:   # out of the clearing, all of it (as the wide sees it)
                c = [p[k] + views[0]["r"][k] * ox + views[0]["u"][k] * oy for k in range(3)]
                t = min(max(sum((hole[k] - c[k]) * R[k] for k in range(3)), -h), h)
                d = [c[k] + R[k] * t - hole[k] for k in range(3)]
                dist = math.sqrt(sum(x * x for x in d)) or 1e-6
                need = clear + r * .6
                if dist < need:
                    for k in range(3):
                        p[k] += d[k] * (need / dist - 1)
                    worst = max(worst, need - dist)
            v = [p[k] - CENTRE[k] for k in range(3)]   # back onto the dome
            az = math.degrees(math.atan2(v[0], v[1]))
            el = math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))
            if abs(az) < TITLE[0] and el < TITLE[1]:   # its face out of the end title's place: up, or aside if nearer
                if TITLE[1] - el <= (TITLE[0] - abs(az)) * .6:
                    el = TITLE[1]
                else:
                    az = math.copysign(TITLE[0], az or 1.0)
            az, el = math.radians(min(max(az, -SPAN[0]), SPAN[0])), math.radians(min(max(el, SPAN[1]), SPAN[2]))
            p[:] = (CENTRE[0] + FAR * math.sin(az) * math.cos(el), CENTRE[1] + FAR * math.cos(az) * math.cos(el),
                    CENTRE[2] + FAR * math.sin(el))
            for w in views:   # and all of it in the frames that see it
                dx, dy = outside(p, shape[n], w)
                if dx or dy:
                    z = seen(p, w)[2]
                    for k in range(3):
                        p[k] += (w["r"][k] * dx + w["u"][k] * dy / ASPECT) * z / w["k"]
                    worst = max(worst, (abs(dx) + abs(dy)) * z / w["k"])
            v = [p[k] - CENTRE[k] for k in range(3)]
            d = math.sqrt(sum(x * x for x in v))
            p[:] = [CENTRE[k] + v[k] * FAR / d for k in range(3)]
        if worst < FAR * math.radians(.01):
            break
        low, since = (worst, 0) if worst < low * .98 else (low, since + 1)
        if since >= 100:
            break
    return [tuple(p) for p in pts]


def arrange(points, figures, views):
    """Where everyone in the crowd stands, and on which side of their face their name hangs (figure(); None for
    who stays a star). First they pack with every name under its face; then whoever's name still lies on a face
    or a name, in any frame, hangs it over or beside their own instead where it lies on less, and the crowd packs
    again; twice at most."""
    m = FAR * math.radians(1)
    live = [i for i, f in enumerate(figures) if f is not None]
    shapes = {i: {side: [(0.0, 0.0, 0.0, figures[i]["face"] * m)] + [(x * m, y * m, h * m, r * m) for x, y, h, r in caps]
                  for side, caps in (figures[i]["names"].items() or [("", ())])} for i in live}
    reach = {i: max(math.hypot(x, y) + h + r for s in shapes[i].values() for x, y, h, r in s) for i in live}
    sides = [None if f is None else ("below" if f["names"] else "") for f in figures]
    bodies = lambda: [None if f is None else [(0.0, 0.0, 0.0, f["face"])] + list(f["names"].get(sides[i], ()))
                      for i, f in enumerate(figures)]
    pts = spread(points, bodies(), views)
    hole, clear, R = dome(0.0, HOLE[0]), FAR * math.radians(HOLE[1]), views[0]["r"]
    for _ in range(2):
        near = {i: [j for j in live if j != i and sum((pts[i][k] - pts[j][k]) ** 2 for k in range(3))
                    < (reach[i] + reach[j]) ** 2] for i in live}
        at = [{i: seen(pts[i], w) for i in live} for w in views]
        inside = [{i for i in live if not w["wing"] or abs(at[n][i][0] * w["k"]) < 1.1} for n, w in enumerate(views)]

        def cost(i, side):
            s = shapes[i][side]
            out = 0.0
            for n, w in enumerate(views):   # on whom it lies, in each frame that sees it; out of the frame
                if i in inside[n]:
                    out += sum(lies((at[n][i], s[1:]), (at[n][j], shapes[j][sides[j]]), math.radians(GAP)) * at[n][i][2]
                               for j in near[i] if j in inside[n])
                dx, dy = outside(pts[i], s, w)
                out += 2 * (abs(dx) + abs(dy)) * at[n][i][2] / w["k"]
            for ox, oy, h, r in s[1:]:   # or on the lock
                c = [pts[i][k] + views[0]["r"][k] * ox + views[0]["u"][k] * oy for k in range(3)]
                t = min(max(sum((hole[k] - c[k]) * R[k] for k in range(3)), -h), h)
                out += 2 * max(clear + r * .6 - math.sqrt(sum((c[k] + R[k] * t - hole[k]) ** 2 for k in range(3))), 0.0)
            return out

        now = {i: cost(i, sides[i]) for i in live if len(shapes[i]) > 1}
        changed = False
        for i in sorted(now, key=lambda i: -now[i]):
            c = cost(i, sides[i])
            if c <= 0:
                continue
            best = min(SIDES, key=lambda side: (cost(i, side), SIDES.index(side)))
            if best != sides[i] and cost(i, best) < c * .5:
                sides[i], changed = best, True
        if not changed:
            break
        pts = spread(pts, bodies(), views)
    return pts, sides


def two_lines(name):
    """A long name on two lines, split at the space nearest its middle."""
    if len(name) <= 11 or " " not in name:
        return name
    cut = min((i for i, c in enumerate(name) if c == " "), key=lambda i: abs(i - len(name) / 2))
    return name[:cut] + "\n" + name[cut + 1:]


def three_lines(name):
    """A very long name on three lines, split at the two spaces that leave its longest line shortest (or as
    two_lines, with fewer than two spaces in it)."""
    spaces = [i for i, c in enumerate(name) if c == " "]
    if len(spaces) < 2:
        return two_lines(name)
    a, b = min(((a, b) for n, a in enumerate(spaces) for b in spaces[n + 1:]),
               key=lambda c: max(c[0], c[1] - c[0] - 1, len(name) - c[1] - 1))
    return name[:a] + "\n" + name[a + 1:b] + "\n" + name[b + 1:]


SMALLEST = .5   # a name's text, at least, of a line of Lato (the most is .74): never under about two thirds of the
                # size of the names round it in the crowd, so even the longest reads in the wides


def name_forms(name, port, shape):
    """How a name is set under a face port degrees across (shape: a line of Lato, or a picture, as ink()), on its
    own and in the crowd: each its body, its text size (of a line of Lato), its ink and its number of lines. On its
    own (greeted, back in 2026) it stands on two lines at most, as large as the face's width allows, so a long name
    stays small and clear of what is round it; in the crowd it is never under SMALLEST, and a name too long for
    two lines at that size goes on three."""
    def form(body, least):
        lines = body.split("\n")
        wide = shape[0] if shape[2] else max(len(x) for x in lines) * .5
        return {"body": body, "text": max(least, min(.74, (port + 1.5) / wide)), "block": ink(lines, shape),
                "lines": len(lines)}
    if shape[2]:   # (a picture: one line, its own width)
        return form(name, 0.0), form(name, SMALLEST)
    alone = form(two_lines(name), 0.0)
    return alone, form(two_lines(name) if alone["text"] >= SMALLEST else three_lines(name), SMALLEST)


LOGO_EL = 34.0   # where in the sky the faces gather into the logo
NAME_PICTURE = .62  # how tall a name drawn as a picture stands, of a line of Lato: under a capital's height, as
                    # a CJK glyph fills its whole square and its line runs unbroken, so at a capital's height it
                    # reads a size bigger than the Latin names beside it


def logo_slots(n):
    """n places that together draw the QtPass logo in the sky: (position, colour, size), the middle first."""
    from PIL import Image
    im = Image.open(os.path.join(os.path.dirname(HERE), "assets", "qtpass-logo.png")).convert("RGBA")
    w, h = im.size
    step = 0.5
    while True:   # the coarsest grid that still has n cells inside the logo
        cells = []
        m = int(1 / step)
        for iy in range(-m, m + 1):
            for ix in range(-m, m + 1):
                x, y = ix * step + (step / 2 if iy % 2 else 0), iy * step * .87
                if abs(x) < 1 and abs(y) < 1:
                    r, g, b, a = im.getpixel((int((x + 1) / 2 * (w - 1)), int((1 - (y + 1) / 2) * (h - 1))))
                    if a > 128:
                        cells.append((x, y, (r / 255, g / 255, b / 255)))
        if len(cells) >= n:
            break
        step *= .96
    cells.sort(key=lambda c: c[0] ** 2 + c[1] ** 2)
    el = math.radians(LOGO_EL)
    half = FAR * math.tan(math.radians(21))
    cx, cy, cz = CENTRE[0], CENTRE[1] + FAR * math.cos(el), CENTRE[2] + FAR * math.sin(el)
    return [((cx + x * half, cy - y * half * math.sin(el), cz + y * half * math.cos(el)), rgb, step * half * .98)
            for x, y, rgb in cells[:n]]


def node(nt, kind, loc, **props):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in props.items():
        setattr(n, k, v)
    return n


def deep(rgb):
    """A deep shade of a star's colour, to write on its disc: the same hue, fuller, about L* 30 as it is seen
    (AgX, the party's exposure), whatever the hue."""
    h, _, _ = colorsys.rgb_to_hsv(*rgb)
    d = colorsys.hsv_to_rgb(h, .7, 1.0)
    return tuple(c * .05 / (.2126 * d[0] + .7152 * d[1] + .0722 * d[2]) for c in d)


def star_material(name, rgb, image, initials=None):
    """A soft point of light that can open into a round portrait (mix by the 'face' value); without a picture,
    a disc of its colour, with the initials (a picture of them: initials.py) in a deep shade of it."""
    m = bpy.data.materials.new(name)
    m.surface_render_method = "BLENDED"
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial", (900, 0))
    tc = node(nt, "ShaderNodeTexCoord", (-900, 0))
    off = node(nt, "ShaderNodeVectorMath", (-700, 0), operation="SUBTRACT")
    off.inputs[1].default_value = (.5, .5, 0)
    nt.links.new(tc.outputs["UV"], off.inputs[0])
    r = node(nt, "ShaderNodeVectorMath", (-500, 0), operation="LENGTH")
    nt.links.new(off.outputs[0], r.inputs[0])
    glow = node(nt, "ShaderNodeMapRange", (-300, 150))       # the star: bright core, soft falloff
    glow.inputs["From Min"].default_value, glow.inputs["From Max"].default_value = .5, .0
    nt.links.new(r.outputs["Value"], glow.inputs["Value"])
    core = node(nt, "ShaderNodeMath", (-120, 150), operation="POWER")
    core.inputs[1].default_value = 5.0
    nt.links.new(glow.outputs[0], core.inputs[0])
    disc = node(nt, "ShaderNodeMapRange", (-300, -150))      # the portrait: a disc with a soft edge
    disc.inputs["From Min"].default_value, disc.inputs["From Max"].default_value = .47, .44
    nt.links.new(r.outputs["Value"], disc.inputs["Value"])
    face = node(nt, "ShaderNodeValue", (-300, -400))
    level = node(nt, "ShaderNodeValue", (-300, -520))
    alpha = node(nt, "ShaderNodeMix", (100, 0), data_type="FLOAT")
    nt.links.new(face.outputs[0], alpha.inputs["Factor"])
    nt.links.new(core.outputs[0], alpha.inputs["A"])
    nt.links.new(disc.outputs[0], alpha.inputs["B"])
    col = node(nt, "ShaderNodeMix", (100, -250), data_type="RGBA")
    col.inputs["A"].default_value = (*rgb, 1)
    nt.links.new(face.outputs[0], col.inputs["Factor"])
    if image:
        tex = node(nt, "ShaderNodeTexImage", (-300, -700))
        tex.image = bpy.data.images.load(os.path.join(HERE, image), check_existing=True)
        nt.links.new(tex.outputs["Color"], col.inputs["B"])
    elif initials:
        tex = node(nt, "ShaderNodeTexImage", (-300, -700))
        tex.image = bpy.data.images.load(os.path.join(HERE, "initials", initials), check_existing=True)
        letters = node(nt, "ShaderNodeMix", (-50, -700), data_type="RGBA")
        letters.inputs["A"].default_value = (*[c * .35 for c in rgb], 1)
        letters.inputs["B"].default_value = (*deep(rgb), 1)
        nt.links.new(tex.outputs["Alpha"], letters.inputs["Factor"])
        nt.links.new(letters.outputs["Result"], col.inputs["B"])
    else:
        col.inputs["B"].default_value = (*[c * .35 for c in rgb], 1)
    tint = node(nt, "ShaderNodeMix", (250, -250), data_type="RGBA")        # gathered: the logo's own colour over the face
    tint.inputs["Factor"].default_value = 0.0
    nt.links.new(col.outputs["Result"], tint.inputs["A"])
    strength = node(nt, "ShaderNodeMix", (100, -520), data_type="FLOAT")   # stars burn, portraits only show
    nt.links.new(face.outputs[0], strength.inputs["Factor"])
    nt.links.new(level.outputs[0], strength.inputs["A"])
    strength.inputs["B"].default_value = 1.6
    em = node(nt, "ShaderNodeEmission", (350, -250))
    nt.links.new(tint.outputs["Result"], em.inputs["Color"])
    nt.links.new(strength.outputs["Result"], em.inputs["Strength"])
    tr = node(nt, "ShaderNodeBsdfTransparent", (350, 100))
    mix = node(nt, "ShaderNodeMixShader", (650, 0))
    nt.links.new(alpha.outputs["Result"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return m, face.outputs[0], level.outputs[0], tint


def quad(name, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, co in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = co
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.visible_shadow = False
    ob.rotation_mode = "QUATERNION"
    bpy.context.scene.collection.objects.link(ob)
    return ob


def name_image(png):
    """A name Lato cannot draw, as a picture (stars/name_images.py): the quad and its aspect."""
    img = bpy.data.images.load(os.path.join(HERE, "names", png), check_existing=True)
    m = bpy.data.materials.new("Name " + png)
    m.surface_render_method = "BLENDED"
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial", (600, 0))
    tex = node(nt, "ShaderNodeTexImage", (-200, 0))
    tex.image = img
    em = node(nt, "ShaderNodeEmission", (200, -100))
    em.inputs["Color"].default_value = (.92, .95, 1, 1)
    tr = node(nt, "ShaderNodeBsdfTransparent", (200, 100))
    mix = node(nt, "ShaderNodeMixShader", (400, 0))
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return quad("Name " + png, m), em.inputs["Strength"], img.size[0] / img.size[1]


class Sky:
    def __init__(self, cam):
        self.cam = cam
        self.people = people()
        pictures = json.load(open(os.path.join(HERE, "names", "index.json"), encoding="utf-8"))
        initials = json.load(open(os.path.join(HERE, "initials", "index.json"), encoding="utf-8"))   # (initials.py)
        top = max(p["commits"] for p in self.people)
        self.stars = []
        for i, p in enumerate(self.people):
            L = shots.lurks()[p["name"]]   # (lurk, open, apex, contact): when they lurk, open and are full
            rgb = colorsys.hsv_to_rgb((i * .381966) % 1.0, .45, 1.0)
            mat, face, level, tint = star_material("Star " + p["name"], rgb, p["face"], initials.get(p["name"]))
            ob = quad("Star " + p["name"], mat)
            ob.location = place(p, i, len(self.people))
            big = math.log1p(p["commits"]) / math.log1p(top)
            lm = bpy.data.materials.new("Name " + p["name"])
            lm.node_tree.nodes.clear()
            o = node(lm.node_tree, "ShaderNodeOutputMaterial", (300, 0))
            e = node(lm.node_tree, "ShaderNodeEmission", (0, 0))
            e.inputs["Color"].default_value = (.92, .95, 1, 1)
            lm.node_tree.links.new(e.outputs[0], o.inputs[0])
            unblurred(lm)
            h = int(hashlib.sha1(p["name"].encode()).hexdigest(), 16)
            port = (2.3 + 2.1 * big) * (.86 + .3 * (h // 10 ** 6 % 1000) / 1000)   # degrees across, as a portrait
            cu = bpy.data.curves.new("Name " + p["name"], "FONT")
            cu.body, cu.align_x, cu.align_y = two_lines(p["name"]), "CENTER", "TOP"
            cu.space_line = .92
            cu.font = bpy.data.fonts.load(LATO, check_existing=True)
            cu.materials.append(lm)
            shape, strength = (1.0, 1.0, 0.0), e.inputs["Strength"]                  # label: width, height, drop
            if p["name"] in pictures:
                label, strength, aspect = name_image(pictures[p["name"]])
                # the picture is the glyphs' own height, which is more than Lato's capitals (about .72 of the
                # line) and CJK glyphs fill their square: a little under a capital's height reads the same size
                shape = (aspect * NAME_PICTURE, NAME_PICTURE, NAME_PICTURE / 2)
            else:
                label = bpy.data.objects.new("Name " + p["name"], cu)
                label.rotation_mode = "QUATERNION"
                label.visible_shadow = False
                bpy.context.scene.collection.objects.link(label)
            alone, many = name_forms(p["name"], port, shape)   # on its own, and in the crowd (update sets which)
            disc = 1.0 if p["face"] else DISC   # (no picture: a smaller disc, and their initials on it)
            lang = lang_em = None
            if p["language"]:   # a translator: their language, small and warm, under the name while they arrive
                gm = bpy.data.materials.new("Language " + p["name"])
                gm.node_tree.nodes.clear()
                go = node(gm.node_tree, "ShaderNodeOutputMaterial", (300, 0))
                ge = node(gm.node_tree, "ShaderNodeEmission", (0, 0))
                ge.inputs["Color"].default_value = (1, .8, .5, 1)
                gm.node_tree.links.new(ge.outputs[0], go.inputs[0])
                unblurred(gm)
                gc = bpy.data.curves.new("Language " + p["name"], "FONT")
                gc.body, gc.align_x, gc.align_y = p["language"], "CENTER", "TOP"
                gc.font = bpy.data.fonts.load(LATO, check_existing=True)
                gc.materials.append(gm)
                lang = bpy.data.objects.new("Language " + p["name"], gc)
                lang.rotation_mode = "QUATERNION"
                lang.visible_shadow = False
                lang.hide_render = True
                bpy.context.scene.collection.objects.link(lang)
                lang_em = ge.inputs["Strength"]
            self.stars.append({"p": p, "ob": ob, "face": face, "level": level, "big": big, "label": label, "tint": tint, "rgb": rgb,
                               "name": strength, "born": C.frame_of_date(p["first"]),
                               "lurk": L[0], "open": L[1], "apex": L[2], "rise": shots.opening(L[2])[1], "contact": L[3],
                               "seen": L[1], "port": port, "shape": shape,
                               "forms": (alone, many), "form": alone, "text": alone["text"],
                               "block": alone["block"], "lines": alone["lines"],
                               "disc": disc, "figure": figure(port * disc, many["text"], many["block"], shape[2]),
                               "lang": lang, "lang_em": lang_em,
                               "picture": p["name"] in pictures,
                               "now": any(datetime.fromtimestamp(u).year == 2026 for u in p["times"]),
                               "h": int(hashlib.sha1(p["name"].encode()).hexdigest()[:8], 16),
                               "frames": sorted(C.frame_of_date(t) for t in p["times"]),
                               "cve": p["name"] == shots.CVE["by"]})
            self.stars[-1]["ph"] = phases(self.stars[-1]["h"])
            # greeted as large as the shot they say hello in has it (shots: hello)
            self.stars[-1]["hi"] = shots.SHOTS[shots.shot_index(C.t_of(L[2]) + 1e-6)]["opts"].get("hello", 1.0)
        long_ = [s["open"] - shots.KINDLE - s["lurk"] for s in self.stars if s["contact"] is not None]
        print("%d lurk from a first contact (longest %d frames), %d glimmer, %d only kindle"
              % (len(long_), max(long_ or [0]), sum(s["lurk"] is not None for s in self.stars) - len(long_),
                 sum(s["lurk"] is None for s in self.stars)))
        # who opened an issue: small pale stars among them, a small face each at the end
        reporters = json.load(open(os.path.join(HERE, "reporters.json"), encoding="utf-8"))
        self.asked = []
        for i, r in enumerate(reporters):
            h = int(hashlib.sha1(r["login"].encode()).hexdigest()[:8], 16)
            rgb = colorsys.hsv_to_rgb(.58 + .08 * (h % 1000) / 1000, .22, 1.0)
            mat, face, level, _ = star_material("Asked " + r["login"], rgb, r["face"])
            ob = quad("Asked " + r["login"], mat)
            ob.location = asked(i, len(reporters), r["login"])
            ob.hide_render = True
            self.asked.append({"r": r, "ob": ob, "face": face, "level": level, "h": h, "opens": bool(r["face"]),
                               "born": C.frame_of_date(r["first"]),
                               "figure": {"face": ASKED_PORT * .47 + GAP / 2, "names": {}} if r["face"] else None})
        # who sponsor it: a star each, on the day they began (greeted after everyone, so no greeting moves)
        self.donors = self.build_donors()
        # where each star stands: as a star, as a portrait (spread apart, and which side of it its name hangs on),
        # and in the logo
        homes = ([tuple(s["ob"].location) for s in self.stars] + [tuple(a["ob"].location) for a in self.asked]
                 + [tuple(d["ob"].location) for d in self.donors])
        apart, sides = arrange(homes, [x["figure"] for x in self.stars + self.asked + self.donors], crowd_views())
        for s, side in zip(self.stars, sides):
            s["side"] = side
        for i, a in enumerate(self.asked):
            a["home"], a["apart"] = homes[len(self.stars) + i], apart[len(self.stars) + i]
        for i, d in enumerate(self.donors):
            d["home"] = d["apart"] = homes[len(self.stars) + len(self.asked) + i]
            d["apart"] = apart[len(self.stars) + len(self.asked) + i]
        # the lattice the sky falls into for the CVE's few frames: every star on a grid, in the order they stand
        every_star = homes   # (people, then who asked, then the donors: as below)
        cols = int(math.ceil(math.sqrt(len(every_star) * 80 / 28)))
        rows = int(math.ceil(len(every_star) / cols))
        def az_el(p):
            v = [p[k] - CENTRE[k] for k in range(3)]
            return math.degrees(math.atan2(v[0], v[1])), math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))
        by_az = sorted(range(len(every_star)), key=lambda i: az_el(every_star[i])[0])
        grid = [None] * len(every_star)
        for c in range(cols):
            col = sorted(by_az[c * rows:(c + 1) * rows], key=lambda i: -az_el(every_star[i])[1])
            for r, i in enumerate(col):
                grid[i] = dome(-40 + 80 * (c + .5) / cols, 44 - 28 * (r + .5) / rows)
        for i, x in enumerate(self.stars + self.asked + self.donors):
            x["grid"] = grid[i]
        order = sorted(range(len(self.stars)), key=lambda i: -self.stars[i]["p"]["commits"])
        slots = logo_slots(len(self.stars))
        for i, s in enumerate(self.stars):
            s["home"], s["apart"] = homes[i], apart[i]
        for rank, i in enumerate(order):   # the busiest hands in the heart of it
            self.stars[i]["slot"], rgb, self.stars[i]["cell"] = slots[rank]
            self.stars[i]["tint"].inputs["B"].default_value = (*rgb, 1)
        # streaks: a few thin lines from a star to the front, for whoever just committed
        sm = bpy.data.materials.new("Streak")
        sm.surface_render_method = "BLENDED"
        nt = sm.node_tree
        nt.nodes.clear()
        o = node(nt, "ShaderNodeOutputMaterial", (500, 0))
        e = node(nt, "ShaderNodeEmission", (0, -100))
        e.inputs["Color"].default_value = (1, .86, .6, 1)
        e.inputs["Strength"].default_value = 3.0
        tr = node(nt, "ShaderNodeBsdfTransparent", (0, 100))
        mx = node(nt, "ShaderNodeMixShader", (250, 0))
        mx.inputs["Fac"].default_value = .35
        nt.links.new(tr.outputs[0], mx.inputs[1])
        nt.links.new(e.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], o.inputs[0])
        cold = sm.copy()
        cold.node_tree.nodes["Emission"].inputs["Color"].default_value = (.55, .9, 1, 1)

        def pool(name, mat, n):
            out = []
            for i in range(n):
                me = bpy.data.meshes.new(f"{name} {i}")
                me.from_pydata([(0, 0, 0)] * 4, [], [(0, 1, 2, 3)])
                me.materials.append(mat)
                ob = bpy.data.objects.new(f"{name} {i}", me)
                ob.visible_shadow = False
                bpy.context.scene.collection.objects.link(ob)
                out.append(ob)
            return out

        # swooshes, in the colour of whoever sent them: a commit, a first commit (brighter), a machine's
        self.streaks = swoosh.ribbons("Streak", swoosh.material("Streak", 2.0, .32), 6)
        self.firsts = swoosh.ribbons("First commit", swoosh.material("First commit", 4.0, .6), 16)
        self.cold_streaks = swoosh.ribbons("Cold streak", swoosh.material("Cold streak", 2.2, .35), 10)
        # the lasers: from the party in town up to a satellite, pink and green, on the song's pews
        self.lasers = []
        for k, rgb in enumerate(((1, .25, .9), (.3, 1, .45), (1, .25, .9), (.3, 1, .45))):
            lm = sm.copy()
            lm.node_tree.nodes["Emission"].inputs["Color"].default_value = (*rgb, 1)
            lm.node_tree.nodes["Emission"].inputs["Strength"].default_value = 14.0
            lm.node_tree.nodes["Mix Shader"].inputs["Fac"].default_value = .8
            self.lasers += pool(f"Laser {k}", lm, 1)
        # (each beam takes its colour from these, kept as they were made: not from another beam, whose own may by
        # then have been swapped, so a beam's colour does not hang on the frames rendered before it in the session)
        self.laser_mats = [ob.data.materials[0] for ob in self.lasers]
        self.machines = self.build_machines()
        self._drawings = self.drawings()
        self.distros = self.build_distros()
        self.find_back()   # (after every greeting, so none moves)

    def find_back(self):
        """Who came back in 2026 (a first commit before it and one in it: the card of 'everyone' counts them) opens
        again in that shot, as they did arriving but with no swoosh and no language: at their first commit in it,
        or with its card if that is later or they have none in it; each on a free eighth note. Not who stands out of
        its frame then, or at its edge, cut (the founder, far in the west of it)."""
        i = shots.NAMED["everyone"]
        t0 = shots.STARTS[i]
        card = min(c[0] for c in shots.cards() if shots.shot_index(c[0]) == i)
        since = C.date_at(shots.world_sec(t0) * C.FPS + 1)   # the shot's first day
        self.back_at = t0
        for s in self.stars:
            s["back"] = None
            p = s["p"]
            if not s["now"] or datetime.fromtimestamp(p["first"]).year >= 2026:
                continue
            u = next((u for u in p["times"] if u >= since), None)
            t = max(shots.film(C.t_of(C.frame_of_date(u))) if u is not None else card, card)
            if not in_shot(s["home"], (s["port"] + 1.5) / 2, shots.on_grid(t) * C.FPS + 1):
                continue
            s["back"] = shots.again(t, "back " + p["name"]) * C.FPS + 1

    def opened(self, s, film):
        """How far someone who came back in 2026 stands open again at film frame film (find_back): 0..1."""
        if s["back"] is None or film is None or film < s["back"]:
            return 0.0
        bar = (C.t_of(film) - self.back_at) / shots.BAR
        if not any(a - 1e-6 <= bar < b - 1e-6 for a, b in BACK_BARS):
            return 0.0
        o = min((film - s["back"]) / 8, 1.0)
        return o * o * (3 - 2 * o)

    def build_machines(self):
        """The bots and the AI models: not stars but satellites, square and cold, crossing the sky in
        straight lines. One each; it appears with its first commit."""
        data = json.load(open(os.path.join(HERE, "machines.json")))
        top = max(len(v["times"]) for v in data.values())
        out = []
        for i, (name, v) in enumerate(sorted(data.items(), key=lambda kv: kv[1]["times"][0])):
            m = bpy.data.materials.new("Machine " + name)
            nt = m.node_tree
            nt.nodes.clear()
            o = node(nt, "ShaderNodeOutputMaterial", (300, 0))
            e = node(nt, "ShaderNodeEmission", (0, 0))
            e.inputs["Color"].default_value = (.55, .9, 1, 1) if v["kind"] == "ai" else (.75, .8, 1, 1)
            nt.links.new(e.outputs[0], o.inputs[0])
            ob = quad("Machine " + name, m)
            lm = bpy.data.materials.new("Machine name " + name)
            lm.node_tree.nodes.clear()
            lo = node(lm.node_tree, "ShaderNodeOutputMaterial", (300, 0))
            le = node(lm.node_tree, "ShaderNodeEmission", (0, 0))
            le.inputs["Color"].default_value = (.6, .9, 1, 1)
            lm.node_tree.links.new(le.outputs[0], lo.inputs[0])
            unblurred(lm)
            cu = bpy.data.curves.new("Machine name " + name, "FONT")
            cu.body, cu.align_x = name.upper(), "CENTER"
            cu.font = bpy.data.fonts.load(LATO.replace("Regular", "Bold"), check_existing=True)
            cu.space_character = 1.25
            cu.materials.append(lm)
            label = bpy.data.objects.new("Machine name " + name, cu)
            label.rotation_mode = "QUATERNION"
            label.visible_shadow = False
            bpy.context.scene.collection.objects.link(label)
            h = int(hashlib.sha1(name.encode()).hexdigest(), 16)
            out.append({"name": name, "ob": ob, "em": e.inputs["Strength"], "label": label, "lname": le.inputs["Strength"],
                        "big": math.log1p(len(v["times"])) / math.log1p(top), "born": C.frame_of_date(v["times"][0]),
                        "seen": shots.meets(C.t_of(C.frame_of_date(v["times"][0]))) * C.FPS + 1,
                        "frames": sorted(C.frame_of_date(t) for t in v["times"]),
                        "el": 16 + 40 * (i * .381966 % 1.0), "az0": (h % 1000) / 1000 * 150 - 75,
                        "speed": (2.2 + (h // 1000 % 100) / 100 * 2.4) * (1 if h // 7 % 2 else -1), "i": i})
        return out

    def drawings(self):
        """The drawings in the fireworks after the shut (party.py): the name in gold, and a heart either side. Each
        its burst's second into the party and the corners of the box its shape fills, as it faces the crowd."""
        import random
        from mathutils import Vector
        from . import party
        out = []
        for t, kind, c, r, _ in party.schedule():
            if kind not in ("letters", "heart"):
                continue
            pts = party.shape(kind, random.Random(0))
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            v = (Vector(c) - Vector(CENTRE)).normalized()
            across = v.cross(Vector((0, 0, 1))).normalized()
            up = across.cross(v)
            out.append((t, [Vector(c) + (across * x + up * y) * r
                            for x in (min(xs), max(xs)) for y in (min(ys), max(ys))]))
        return out

    def cover(self, rot, eye):
        """near(box): how much a face or name standing open on its own (greeted, the CVE's reporter, back in 2026)
        lies on, or within a degree of, a box in the picture (across, up, half its width, half its height, as
        tangents), by how open: what a machine's name and square and a lurker's point give way to."""
        at = looking(rot, eye)
        gap, fall = math.radians(GAP), math.radians(1)
        alone = []
        for s in self.stars:
            o = s.get("alone", 0.0)
            c, n = (at(s["ob"].location), at(s["label"].location)) if o > .02 else (None, None)
            if c is None or n is None:
                continue
            t = s["label"].scale[2] / n[2]
            alone.append((o, (c[0], c[1], 0.0, 0.0), s["ob"].scale[0] * .47 / c[2],
                          [(n[0], n[1] + t * (top + foot) / 2, t * w / 2, t * (top - foot) / 2)
                           for w, top, foot in s["block"]]))

        def near(box):
            """How much an open face or name lies on (or within a degree of) the box in the picture: by how open."""
            out = 0.0
            for o, mid, r, lines in alone:
                d = min([apart(mid, box) - r] + [apart(line, box) for line in lines])
                out = max(out, o * (1 - smooth((d - gap) / fall)))
            return out
        near.alone = alone
        return near

    def update_machines(self, f, sweep, faces, gather, front, rot, up, eye, film=None, near=None):
        """The machines, after the stars (whose faces and names they keep off, this frame's: near, from cover())."""
        import bisect
        from mathutils import Vector
        el0 = math.radians(LOGO_EL)
        centre = Vector((CENTRE[0], CENTRE[1] + FAR * math.cos(el0), CENTRE[2] + FAR * math.sin(el0)))
        ring = FAR * math.tan(math.radians(21)) * 1.45
        at = looking(rot, eye)
        gap, fall = math.radians(GAP), math.radians(1)
        if near is None:
            near = self.cover(rot, eye)
        # after the shut: the name in gold and the hearts burn over the crowd, and no machine sits in them or within a
        # degree of them (their sparks' glow, and the first of their drip), fading back over the next; as each bursts,
        # over twelve frames. What drips further falls into the crowd, where the machines are faded anyway
        tc = C.t_of(film) - shots.start("party") if film is not None else -1e9
        drawn = []
        for t, corners in self._drawings:
            w = smooth((tc - t) * C.FPS / 12)
            pts = [at(p) for p in corners] if w > 0 else [None]
            if None not in pts:
                x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
                y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
                drawn.append((w, ((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2)))

        def burning(box):
            return max([w * (1 - smooth((apart(b, box) - gap - fall) / fall)) for w, b in drawn] or [0.0])
        recent = []
        for m in self.machines:
            on = min(max((f - m["born"]) / 12, 0.0), 1.0)
            if film is not None and f >= m["born"] and film - m["seen"] > -6:
                on = max(on, min((film - m["seen"] + 6) / 6, 1.0))
            for ob in (m["ob"], m["label"]):
                ob.hide_render = on <= 0
            if on <= 0:
                continue
            i = bisect.bisect_right(m["frames"], f)
            since = f - m["frames"][i - 1] if i else 1e9
            pulse = max(1 - since / 10, 0.0)
            if pulse > 0:
                recent.append((since, m))
            az = math.radians((m["az0"] + m["speed"] * sweep + 80) % 160 - 80)   # straight across, and round again
            el = math.radians(m["el"])
            sky = Vector((CENTRE[0] + FAR * math.sin(az) * math.cos(el), CENTRE[1] + FAR * math.cos(az) * math.cos(el),
                          CENTRE[2] + FAR * math.sin(el)))
            a = m["i"] / len(self.machines) * math.tau + sweep * .12           # gathered: circling the logo, outside it
            orbit = centre + Vector((math.cos(a), -math.sin(a) * math.sin(el0), math.sin(a) * math.cos(el0))) * ring
            g = gather * gather * (3 - 2 * gather)
            m["ob"].location = sky.lerp(orbit, g)
            m["ob"].rotation_quaternion = rot
            # arriving: it flares and says what it is, for four seconds of film
            age = (film - m["seen"]) if film is not None else -1
            hello = min(max(age / 6, 0.0), 1.0) * min(max((96 - age) / 24, 0.0), 1.0) if age >= 0 else 0.0
            shown = max(faces, hello)
            # with the faces open, a machine in the crowd is small and dim, and does not hide a name; but while it
            # tries the lock it flares as large as out in the open sky, and says its name
            tries = trying(m["i"], film) if faces > 0 else 0.0
            clear = max(1 - crowd(m["ob"].location, 0.0), tries)
            size = FAR * math.radians(.16 + .26 * m["big"]) * (1 + 1.4 * max(hello, faces * clear))
            blink = .75 + .25 * math.sin(sweep * 7 + m["i"] * 2.1)             # they blink; people do not
            em = on * (14 + 30 * m["big"]) * blink * (1 + 2.5 * pulse) * (1 + 3 * hello)
            em *= 1 - .8 * faces * (1 - clear)
            text = FAR * math.radians(.5 * (1 + 1.1 * hello))
            m["label"].rotation_quaternion = rot
            m["label"].scale = (text, text, text)
            m["label"].location = m["ob"].location - up * (size * .5 + text * 1.2)
            half = len(m["name"]) * .27 * math.degrees(text / FAR)
            shown *= clearing(m["label"].location, half, faces)
            shown *= 1 - faces * crowd(m["label"].location, half) * (1 - tries)   # (names in the crowd go)
            # in the picture: its name (from its baseline up a capital's height) and its square
            name, core, gone = at(m["label"].location), at(m["ob"].location), 1.0
            if name is not None and core is not None:
                t = text / name[2]
                name = (name[0], name[1] + .36 * t, len(m["name"]) * .27 * t, .36 * t)
                core = (core[0], core[1], size / 2 / core[2], size / 2 / core[2])
                if near.alone:   # by a face or name open on its own, its square shrinks away, as in the gold
                    shown *= 1 - near(name)
                    gone = 1 - near(core)
                if drawn:
                    shown *= 1 - burning(name)
                    gone = min(gone, 1 - burning(core))
            # it goes altogether, smaller as it fades: only dimmed it burns white on the face, and dark (an emission
            # at nothing) it would be a black square on the face or the dawn
            size *= gone
            m["ob"].scale = (size, size, size)
            m["ob"].hide_render = gone < .02
            m["em"].default_value = em * gone
            on_top(m["label"], eye)
            m["lname"].default_value = 2.0 * shown * on
            m["label"].hide_render = shown * on < .02
        recent.sort(key=lambda r: r[0])
        for k, ob in enumerate(self.cold_streaks):
            if front is None or k >= len(recent) or faces > .5:
                ob.hide_render = True
                continue
            since, m = recent[k]
            swoosh.draw(ob, m["ob"].location, landing(front, eye), eye, min(since / 6 + .2, 1.0),
                        min(max(since / 6 - .25, 0.0), 1.0), .0008, (.55, .9, 1.0), .8,
                        .14 if m["i"] % 2 else -.14, over=True)

    def machine_names(self):
        """Where the machines' names that show stand, this frame: points along each, a little under half a degree
        apart, at half a capital's height, and its square (party.py keeps its sparkle off them)."""
        out = []
        for m in self.machines:
            lb = m["label"]
            if lb.hide_render:
                continue
            text = lb.scale[0]
            half = len(m["name"]) * .27 * text
            from mathutils import Vector
            right, up = lb.rotation_quaternion @ Vector((1, 0, 0)), lb.rotation_quaternion @ Vector((0, 1, 0))
            n = max(int(2 * half / (.8 * text)) + 1, 2)
            out += [lb.location + right * (-half + 2 * half * i / (n - 1)) + up * (.36 * text) for i in range(n)]
            if not m["ob"].hide_render:
                out.append(m["ob"].location.copy())
        return out

    def build_donors(self):
        """Who sponsor QtPass (shots.DONORS): a star each, no bigger than anyone's (a comment can be worth more
        than months of giving), with a thin gold ring round it; on the day they began, a greeting like a
        newcomer's, with "sponsor" under the name in gold. One who opened an issue has a star already: from
        that day it is theirs as a donor (their reporter's star goes out)."""
        out = []
        logins = {}
        initials = json.load(open(os.path.join(HERE, "initials", "index.json"), encoding="utf-8"))   # (initials.py)
        for d in shots.DONORS:
            # without a picture, as anyone without one: a smaller disc, their initials on it (inside the gold ring)
            mat, face, level, _ = star_material("Donor " + d["login"], GOLD, d["face"],
                                                None if d["face"] else initials.get(d["key"]))
            ob = quad("Donor " + d["login"], mat)
            ob.location = dome(*shots.donor_home(d))
            ob.hide_render = True
            ring_mat, ring_level = halo_material("Halo " + d["login"])
            ring = quad("Halo " + d["login"], ring_mat)
            ring.hide_render = True
            label, name_em = text_label("Donor " + d["login"], two_lines(d["name"]), (.92, .95, 1))   # as anyone's
            tag, tag_em = text_label("Sponsor " + d["login"], "sponsor", GOLD_TEXT)
            born = C.frame_of_date(d["since"])
            lurk, seen, apex, _ = shots.lurks()[d["key"]]   # a gold glimmer, then full on their bell, as a newcomer
            rise = shots.opening(apex)[1]
            hi = shots.SHOTS[shots.shot_index(C.t_of(apex) + 1e-6)]["opts"].get("hello", 1.0)
            h = int(hashlib.sha1(d["login"].encode()).hexdigest()[:8], 16)
            reporter = any(a["r"]["login"] == d["login"] for a in self.asked)   # (their pale star is their lurk)
            lines = len(two_lines(d["name"]).split("\n"))
            out.append({"d": d, "ob": ob, "face": face, "level": level, "ring": ring, "ring_level": ring_level,
                        "disc": 1.0 if d["face"] else DISC,
                        "label": label, "name": name_em, "tag": tag, "tag_em": tag_em, "born": born, "seen": seen,
                        "open": seen, "apex": apex, "rise": rise, "ph": phases(h), "contact": None,
                        "lurk": None if reporter else lurk,
                        "lines": lines, "h": h, "hi": hi,
                        # in the crowd: the gold ring round the face, the name under it (where update_donors hangs it;
                        # a smaller disc keeps the room of a whole one, so the crowd packs as it did)
                        "figure": dict(figure(DONOR_PORT, .74, ink(two_lines(d["name"]).split("\n"), (1.0, 1.0, 0.0)),
                                              .85, ("below",)), face=DONOR_PORT * .6 + GAP / 2)})
            logins[d["login"]] = (born, seen - shots.KINDLE)
        for a in self.asked:
            if a["r"]["login"] in logins:
                a["donor_from"], a["donor_open"] = logins[a["r"]["login"]]
        return out

    def update_donors(self, f, every, rot, up, eye, beat, film=None, near=None):
        from mathutils import Vector
        at_ = looking(rot, eye)
        for d in self.donors:
            if film is not None:   # (as a newcomer: a gold glimmer, then full on their bell)
                on, glow, u, hello = arriving(d, film)
            else:
                on, glow, u, hello = min(max((f - d["born"]) / 24, 0.0), 1.0), 0.0, 0.0, 0.0
            age = film - d["apex"] if film is not None else -1
            d["ob"].hide_render = on <= 0 and glow <= 0
            for ob in (d["ring"], d["label"]):
                ob.hide_render = on <= 0
            if on <= 0 and glow <= 0:
                d["tag"].hide_render = True
                continue
            faces = max(every, hello * hello * (3 - 2 * hello))
            grow = d["hi"] if faces > every else 1.0   # saying hello: as large as the shot has it
            at = [d["home"][k] + (d["apart"][k] - d["home"][k]) * every for k in range(3)]
            at = [at[k] + (d["grid"][k] - at[k]) * self.lattice for k in range(3)]
            d["ob"].location = at
            d["ob"].rotation_quaternion = rot
            twinkle = .35 * beat["dance"] * beat["hat"] if beat and (d["h"] + beat["hat_n"]) % 3 == 0 and on >= 1 else 0.0
            pop = (.28 * math.exp(-max(age, 0.0) / 5) * min(max((age + d["rise"]) / d["rise"], 0.0), 1.0)
                   if film is not None and -d["rise"] <= age < 32 else 0.0)
            ang = .32 * (1 + .4 * twinkle)
            l_level = 0.0
            if glow > 0:
                l_level, l_ang = lurk_light(d, film, u, glow)
                ang = l_ang + (ang - l_ang) * on
            ang = ang + (DONOR_PORT * d["disc"] * grow * (1 + pop) - ang) * faces
            ang *= 1 + .45 * wave(d["apart"], film) * every
            size = FAR * math.radians(ang) * (2.6 - 1.6 * faces)
            dance = 1 + swell(beat, film, d["h"]) * every   # (the name hangs from the size without it)
            d["ob"].scale = (size * dance, size * dance, size * dance)
            d["face"].default_value = faces
            # (the gold glimmer gives way to a face or name open on its own, as a newcomer's does)
            under = 0.0
            if glow > 0 and near is not None and near.alone:
                c = at_(d["ob"].location)
                under = near((c[0], c[1], 0.0, 0.0)) if c else 0.0
            d["level"].default_value = on * 8 * (1 + 2 * twinkle) + (1 - on) * l_level * (1 - under)
            # a thin gold ring round it: that is all that sets it apart
            r = size * dance * (.62 + .05 * faces)
            d["ring"].location = at
            d["ring"].rotation_quaternion = rot
            d["ring"].scale = (r * 2, r * 2, r * 2)
            d["ring_level"].default_value = on * .6
            # the name, as anyone's, and while they arrive, "sponsor" under it in gold (as a translator's language)
            text = FAR * math.radians(.74 * grow * (1 + .3 * max(faces - every, 0.0)))
            d["label"].rotation_quaternion = rot
            d["label"].scale = (text, text, text)
            d["label"].location = Vector(at) - up * (size * .5 + text * 1.1)
            d["name"].default_value = 2.2 * faces * on
            d["label"].hide_render = faces * on < .02
            say = hello * hello * (3 - 2 * hello) * on if every < .5 else 0.0
            small = text * .6
            d["tag"].rotation_quaternion = rot
            d["tag"].scale = (small, small, small)
            d["tag"].location = d["label"].location - up * (text * (.92 * (d["lines"] - 1) + .85) + small * .35)
            d["tag_em"].default_value = 2.0 * say
            d["tag"].hide_render = say < .02
            on_top(d["label"], eye)
            on_top(d["tag"], eye)

    def build_distros(self):
        """Where QtPass can be installed from (distros.json): each platform's logo (or, without one, its name)
        on the skyline, west to east in the order they took it in, just over the mesas. On the day a platform
        took QtPass in it lights up and hugs it: its logo swells, its name under it, and two arms of light in
        its colour reach round either side down to the rock; then it stays, a small logo glowing on the
        horizon with its name under it (not everyone knows a snowflake for NixOS), and at the party it beats
        with the kick. Greeted after everyone, so no one's greeting moves."""
        data = json.load(open(os.path.join(HERE, "distros.json"), encoding="utf-8"))
        plats = sorted(data["platforms"], key=lambda p: p["date"])
        self.hugs = swoosh.ribbons("Hug", swoosh.material("Hug", 3.0, .55), 4)
        out = []
        for i, p in enumerate(plats):
            az = -40 + 80 * (i + .5) / len(plats)
            el = SKYLINE + 1.1 * ((i * 7) % 3 - 1)
            rgb = tuple(int(p["colour"][k:k + 2], 16) / 255 for k in (1, 3, 5))
            ob = aspect = strength = None
            if p.get("logo"):
                img = bpy.data.images.load(os.path.join(HERE, p["logo"]), check_existing=True)
                aspect = img.size[0] / img.size[1]
                m = bpy.data.materials.new("Logo " + p["name"])
                m.surface_render_method = "BLENDED"
                nt = m.node_tree
                nt.nodes.clear()
                o = node(nt, "ShaderNodeOutputMaterial", (600, 0))
                tex = node(nt, "ShaderNodeTexImage", (-200, 0))
                tex.image = img
                em = node(nt, "ShaderNodeEmission", (200, -100))
                nt.links.new(tex.outputs["Color"], em.inputs["Color"])
                tr = node(nt, "ShaderNodeBsdfTransparent", (200, 100))
                mx = node(nt, "ShaderNodeMixShader", (400, 0))
                nt.links.new(tex.outputs["Alpha"], mx.inputs["Fac"])
                nt.links.new(tr.outputs[0], mx.inputs[1])
                nt.links.new(em.outputs[0], mx.inputs[2])
                nt.links.new(mx.outputs[0], o.inputs[0])
                ob = quad("Logo " + p["name"], m)
                ob.hide_render = True
                strength = em.inputs["Strength"]
            label = name_em = None
            if not p.get("wordmark"):
                label, name_em = text_label("Platform " + p["name"], p["name"], (.92, .95, 1))
            born = C.frame_of_date(C.ts(p["date"]))
            seen = shots.greets(C.t_of(born), "#" + p["name"]) * C.FPS + 1
            rm, ring_level = halo_material("Welcome " + p["name"], rgb, .018)
            ring = quad("Welcome " + p["name"], rm)
            ring.hide_render = True
            out.append({"p": p, "at": dome(az, el), "rgb": rgb, "ob": ob, "aspect": aspect, "strength": strength,
                        "label": label, "name": name_em, "born": born, "seen": seen, "ring": ring,
                        "ring_level": ring_level})
        return out

    def into_view(self, p, rot, eye, margin=.12):
        """How far (metres, along the view's up) the point p must rise to sit margin (of half the frame's
        height) above its bottom edge: 0 if it is there already, or behind the camera."""
        d = rot.inverted() @ (p - eye)
        if d.z >= 0:
            return 0.0
        r = bpy.context.scene.render
        tan_y = self.cam.data.sensor_width / 2 / self.cam.data.lens * r.resolution_y / r.resolution_x
        y = d.y / -d.z / tan_y   # -1 at the bottom edge, 1 at the top
        return max(-1 + margin - y, 0.0) * tan_y * -d.z

    def update_distros(self, f, rot, up, eye, beat, film, front):
        from mathutils import Vector
        t = C.t_of(film) if film is not None else 0.0
        party = (t - shots.start("party")) / shots.BAR
        gone = 1 - min(max((party - shots.TITLE_BAR + .6) / .6, 0.0), 1.0)   # out of the end title's way
        if shots.SHOTS[shots.shot_index(t)]["opts"].get("screen"):
            gone = 0.0   # and not over the app's screen: drawn over everything, they would be
        pulse = beat["dance"] * beat["kick"] if beat and party >= 0 else 0.0
        # under a chapter's foot card (bottom left) the logos and their names dim, so its lines stand clear of them;
        # a platform being greeted does not (shots.foot_card_at: the card's box, in the frame's -1..1)
        card, (bx0, bx1, by0, by1) = shots.foot_card_at(t) if film is not None else (0.0, (0.0, 0.0, 0.0, 0.0))
        if card > 0:
            to_cam = rot.inverted()
            res = bpy.context.scene.render
            tan_x = self.cam.data.sensor_width / 2 / self.cam.data.lens
            tan_y = tan_x * res.resolution_y / res.resolution_x

            def under(p, wide, high):
                """How far the thing at p (wide and high: metres across and up, at p) lies under the card: 1 on or
                in it, down to 0 a twentieth of the frame clear of it."""
                d = to_cam @ (p - eye)
                if d.z >= 0:
                    return 0.0
                x, y = d.x / -d.z / tan_x, d.y / -d.z / tan_y
                hx, hy = wide / 2 / -d.z / tan_x, high / 2 / -d.z / tan_y
                out = max(bx0 - hx - x, x - bx1 - hx, by0 - hy - y, y - by1 - hy)
                return min(max(1 - out / .1, 0.0), 1.0)
        hugging = []
        for x in self.distros:
            age = (film - x["seen"]) if film is not None else -1
            on = min(max((f - x["born"]) / 24, 0.0), 1.0)
            if film is not None and f >= x["born"] and age > -6:
                on = max(on, min((age + 6) / 6, 1.0))
            on *= gone
            hello = min(max(age / 6, 0.0), 1.0) * min(max((60 - age) / 18, 0.0), 1.0) if age >= 0 else 0.0
            flare = math.exp(-age / 10) if age >= 0 else 0.0
            tall = 1.4 * (1 + .9 * hello + .3 * flare) * (1 + .12 * pulse)          # degrees
            h = tall if x["ob"] is None else min(tall * x["aspect"], LOGO_WIDE * (1 + .9 * hello)) / x["aspect"]
            at = Vector(x["at"])
            if hello > 0:   # greeted: it rises as far as it must to be seen whole, name and all, and settles back
                foot = at - up * FAR * math.radians(h * .55 + .75)
                at = at + up * self.into_view(foot, rot, eye) * hello
            x["now"] = at
            if x["ob"] is not None:
                x["ob"].hide_render = on <= .01
                wide = h * x["aspect"]
                x["ob"].location = at
                x["ob"].rotation_quaternion = rot
                x["ob"].scale = (FAR * math.radians(wide), FAR * math.radians(h), 1)
                x["strength"].default_value = on * (.8 + 2.5 * flare + 1.4 * hello) * (1 + .6 * pulse)
                on_top(x["ob"], eye)
                bottom = at - up * FAR * math.radians(h) * .55
            else:
                bottom = at
            text = FAR * math.radians(.62 * (1 + .5 * hello if x["ob"] is None else 1))
            dim = 1.0
            if card > 0 and on > .01:
                lies = under(bottom - up * text * .6, text * .5 * len(x["p"]["name"]), text * 1.2)   # its name
                if x["ob"] is not None:
                    lies = max(lies, under(at, FAR * math.radians(h * x["aspect"]), FAR * math.radians(h)))
                dim = 1 - .8 * card * lies * (1 - hello)
            if x["ob"] is not None:
                x["strength"].default_value *= dim
            if x["label"] is not None:   # its name, always: under its logo, bright as it hugs, softer after
                say = max(hello, .55) * on
                x["label"].rotation_quaternion = rot
                x["label"].scale = (text, text, text)
                x["label"].location = bottom - up * text * .15
                x["name"].default_value = 2.2 * say * (1 + .6 * pulse) * dim
                x["label"].hide_render = say < .02
                on_top(x["label"], eye)
            ring = x["ring"]
            u = (age - 9) / 22   # (as the streak arrives)
            ring.hide_render = not (0 <= u < 1 and on > .01)
            if not ring.hide_render:
                rr = FAR * math.radians(LOGO_WIDE * .5) * (1 + .8 * u)
                ring.location = at
                ring.rotation_quaternion = rot
                ring.scale = (rr * 2, rr * 2, rr * 2)   # (a thin line: the ring is a twentieth of the quad)
                x["ring_level"].default_value = 1.2 * (1 - u) ** 2
                on_top(ring, eye)
            if front is not None and 0 <= age < 30 and on > .01:
                hugging.append((age, x))
        k = 0
        for age, x in sorted(hugging, key=lambda r: r[0])[:len(self.hugs)]:
            # QtPass goes to it: a warm streak from the rock up to the logo
            r = FAR * math.radians(LOGO_WIDE * .5)
            swoosh.draw(self.hugs[k], landing(front, eye), x["now"] - up * r, eye, min(age / 10, 1.0),
                        min(max((age - 6) / 12, 0.0), 1.0), .0011, (1, .86, .6), .9, .08, over=True)
            k += 1
        for ob in self.hugs[k:]:
            ob.hide_render = True

    def update_asked(self, f, faces, rot, beat, film=None):
        """Who opened an issue: a small pale star from the day they first asked (a flicker as it lights), that
        twinkles with the others; with the credits it opens into a small face in the crowd."""
        for a in self.asked:
            since = f - a["born"]
            on = min(max(since / 24, 0.0), 1.0)
            if film is not None and "donor_open" in a:   # gone gold: a donor now, kindling on the same place
                on *= 1 - smooth((film - a["donor_open"]) / shots.KINDLE)
            else:
                on *= f < a.get("donor_from", 1e12)
            a["ob"].hide_render = on <= 0
            if on <= 0:
                continue
            flare = math.exp(-since / 10)
            twinkle = .35 * beat["dance"] * beat["hat"] if beat and (a["h"] + beat["hat_n"]) % 3 == 0 else 0.0
            # a little beyond the others, so the names and faces of the commits stand in front of them
            opens = faces if a["opens"] else 0.0   # (without a picture: a star still, where it stood)
            at = [a["home"][k] + (a["apart"][k] - a["home"][k]) * opens for k in range(3)]
            at = [at[k] + (a["grid"][k] - at[k]) * self.lattice for k in range(3)]
            a["ob"].location = [CENTRE[k] + (at[k] - CENTRE[k]) * BEHIND for k in range(3)]
            a["ob"].rotation_quaternion = rot
            ang = .13 * (1 + .8 * flare + .4 * twinkle)
            ang = ang + (ASKED_PORT - ang) * opens
            ang *= 1 + .45 * wave(a["apart"], film) * opens
            size = FAR * BEHIND * math.radians(ang) * (2.6 - 1.6 * opens) * (1 + swell(beat, film, a["h"]) * opens)
            a["ob"].scale = (size, size, size)
            a["face"].default_value = opens
            a["level"].default_value = on * 3.5 * (1 + 4 * flare + 2 * twinkle)

    def in_view(self, rot, eye, lock=False):
        """What a laser must keep off this frame: every face and name open in the picture (people's, donors', who
        asked, as the crowd opens; the platforms' logos and their names; with lock, the padlock; the machines'
        squares while they say who they are, and their names), each as a disc (across, up, radius) or a box (across,
        up, half width, half height), in tangents, by the camera at eye turned rot; only what lies in the frame or
        within a little of its edge. Each comes paired with whose it is: a machine's square and name with its name
        (a beam to it ends in its own square, and is cut short under its own name), a logo and its name with
        "logo", the rest with None."""
        at = looking(rot, eye)
        res = bpy.context.scene.render
        tan_x = self.cam.data.sensor_width / 2 / self.cam.data.lens
        tan_y = tan_x * res.resolution_y / res.resolution_x
        frame = (0.0, 0.0, tan_x * 1.05, tan_y * 1.05)
        discs, boxes = [], []

        def face(ob, open_, own=None):
            c = at(ob.location) if open_ > .05 and not ob.hide_render else None
            if c is not None:
                r = ob.scale[0] * .47 / c[2]
                if apart((c[0], c[1], r, r), frame) <= 0:
                    discs.append(((c[0], c[1], r), own))

        def box(b, own=None):
            if apart(b, frame) <= 0:
                boxes.append((b, own))
        for s in self.stars:
            o = s["name"].default_value / 2.2
            face(s["ob"], o)
            n = at(s["label"].location) if o > .05 and not s["label"].hide_render else None
            if n is not None:
                t = s["label"].scale[2] / n[2]
                for w, top, foot in s["block"]:
                    box((n[0], n[1] + t * (top + foot) / 2, t * w / 2, t * (top - foot) / 2))
        for d in self.donors:
            o = d["name"].default_value / 2.2
            face(d["ob"], o)
            n = at(d["label"].location) if o > .05 and not d["label"].hide_render else None
            if n is not None:
                t = d["label"].scale[2] / n[2]
                tall = .72 + .92 * (d["lines"] - 1)   # (from the first line's capitals to the last line's baseline)
                wide = max(len(line) for line in d["label"].data.body.split("\n"))
                box((n[0], n[1] + t * (.72 - tall / 2), wide * .27 * t, t * (tall / 2 + .1)))
        for a in self.asked:
            face(a["ob"], a["face"].default_value)
        for x in self.distros:   # the platforms' logos on the skyline, and their names under them
            if x["ob"] is not None and not x["ob"].hide_render:
                c = at(x["ob"].location)
                if c is not None:
                    box((c[0], c[1], x["ob"].scale[0] / 2 / c[2], x["ob"].scale[1] / 2 / c[2]), "logo")
            if x["label"] is not None and not x["label"].hide_render:
                n = at(x["label"].location)   # (hung from its top)
                if n is not None:
                    t = x["label"].scale[2] / n[2]
                    box((n[0], n[1] - .45 * t, len(x["p"]["name"]) * .27 * t, .5 * t), "logo")
        if lock:   # the padlock of the party, the whole square of its logo (its shackle at the top of its jump in it)
            from mathutils import Vector
            el, near = math.radians(LOCK_EL), FAR * .86
            half = near * math.tan(math.radians(LOCK_HALF))
            east, sky = Vector((1, 0, 0)), Vector((0, -math.sin(el), math.cos(el)))
            mid = Vector((CENTRE[0], CENTRE[1] + near * math.cos(el), CENTRE[2] + near * math.sin(el)))
            mid = mid + sky * (2 * half * 571 / 3230)   # (the logo's middle, over the shackle's foot: padlock.py)
            pts = [at(mid + east * half * i + sky * half * j) for i in (-1, 1) for j in (-1, 1)]
            if None not in pts:
                x0, x1 = min(q[0] for q in pts), max(q[0] for q in pts)
                y0, y1 = min(q[1] for q in pts), max(q[1] for q in pts)
                box(((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2))
        for m in self.machines:
            o = m["lname"].default_value / 2.0
            if o > .05 and not m["label"].hide_render:
                face(m["ob"], 1.0, m["name"])
                n = at(m["label"].location)
                if n is not None:
                    t = m["label"].scale[2] / n[2]
                    box((n[0], n[1] + .36 * t, len(m["name"]) * .27 * t, .36 * t), m["name"])
        return at, (tan_x, tan_y), discs, boxes

    def update_lasers(self, beat, rot, eye, film=None):
        """A laser for every pew of the song: from the party in town up to the satellite on the side the pew is
        panned to, quick, then gone. No beam ever crosses a face or a name: in any shot, wide or close, it goes only
        to a satellite whose line from the town, as the camera sees it, keeps a degree clear of every face and name
        open in the picture (the one the pew is panned to, or else the nearest one in the row that does); with
        none, no beam (the pew still sounds). Its own square and name are not in its way: it ends in the square,
        and where it would run up through its own name, which hangs under the square, it stops just short of the
        name's foot, pointing up at it. The platforms' logos on the skyline and their names are kept clear too: in
        a cut-away, where they are large, always; in a wide, by the nearest satellite whose line misses them as
        well (by a third of a degree, or else at all), unless none does, when it takes the one that keeps farthest
        from them. At the party the lock is kept clear too, as
        the faces are. A beam fired before a cut into a cut-away carries on into it only on the satellite its pew
        is panned to, and only where that one is clear in the new framing (another would swing it about). Close on
        the crowd or the lock (the party's cut-aways: the wings, the break), where the faces fill the frame, it is
        stricter still: there it goes only to a satellite out past the same edge of the frame as the town, so all
        of it stays out of the picture (both ends past one edge: the line between them is too)."""
        from mathutils import Vector
        seen = sorted((m for m in self.machines if not m["ob"].hide_render), key=lambda m: m["ob"].location[0])
        shots_ = beat["lasers"] if beat and seen else []
        if not shots_:
            for ob in self.lasers:
                ob.hide_render = True
            return
        t = C.t_of(film) if film is not None else 0.0
        i = shots.shot_index(t)
        close = film is not None and shots.angle_at(shots.SHOTS[i], t - shots.STARTS[i]) is not None
        at, (tan_x, tan_y), discs, boxes = self.in_view(rot, eye, lock=i == shots.NAMED["party"])
        cut = C.t_of(shots.cut_frame(film)) if close else -1e9   # (the frame of the cut into this cut-away)
        to_cam = rot.inverted()
        # (skirt: the logos', less than the faces', or no beam would ever thread the skyline; gap: how far short of
        # its own name a beam stops, in tangents)
        room, skirt, gap = math.radians(1.0), math.radians(.3), .006
        A = to_cam @ (Vector(TOWN) - eye)

        def seen_at(k, B):   # where the point k of the way from the town to B (both by the camera) is in the picture
            q = A + (B - A) * k
            return (q.x / -q.z, q.y / -q.z) if q.z < -1.0 else None

        def reach(m):
            """How far up its line, 0..1, a beam to m goes: all the way, or to just short of its own name."""
            B = to_cam @ (m["ob"].location - eye)
            own = [b for b, o in boxes if o == m["name"]]
            if not own:
                return 1.0
            n = 96
            inside = [k / n for k in range(n + 1)
                      if (lambda q: q is not None and apart((q[0], q[1], 0, 0), own[0]) <= 0)(seen_at(k / n, B))]
            if not inside or inside[0] <= 0:
                return 1.0
            lo, hi = max(inside[0] - 1 / n, 0.0), inside[0]   # (the beam enters its name between them)
            for _ in range(24):
                mid = (lo + hi) / 2
                q = seen_at(mid, B)
                if q is not None and apart((q[0], q[1], 0, 0), own[0]) <= gap:
                    hi = mid
                else:
                    lo = mid
            return lo

        def clear(m, k):
            """How far the line from the town k of the way to m, cut where it passes behind the camera, keeps from
            all but m's own: from the faces and names (a whole picture's width where nothing is near), and from the
            logos and their names."""
            a, b = A, A + (to_cam @ (m["ob"].location - eye) - A) * k
            near = -1.0
            if a.z > near and b.z > near:
                return 9.0, 9.0
            if a.z > near:
                a = a + (b - a) * ((near - a.z) / (b.z - a.z))
            elif b.z > near:
                b = b + (a - b) * ((near - b.z) / (a.z - b.z))
            u, v = (a.x / -a.z, a.y / -a.z), (b.x / -b.z, b.y / -b.z)
            return (min([_seg_box(u, v, (x, y, r, r)) for (x, y, r), o in discs if o != m["name"]]
                        + [_seg_box(u, v, q) for q, o in boxes if o not in (m["name"], "logo")] + [9.0]),
                    min([_seg_box(u, v, q) for q, o in boxes if o == "logo"] + [9.0]))
        ks = [reach(m) for m in seen]
        far = [clear(m, k) for m, k in zip(seen, ks)]
        # how well each keeps clear, best first: 0 of the logos too, 1 not touching one, 2 of the faces and names
        # only, 3 not at all; in a cut-away, where the logos are large, only 0, and with the faces' room
        rank = [3 if fa <= room else 0 if lo > (room if close else skirt) else 3 if close else 1 if lo > 0 else 2
                for fa, lo in far]
        if close and i == shots.NAMED["party"]:
            def edges(p):   # the edges of the frame p lies out past (a little: the beam has a width)
                q = at(p)
                if q is None:
                    return set()
                x, y = q[0] / tan_x, q[1] / tan_y
                return {e for e, out in (("right", x > 1.03), ("left", x < -1.03), ("top", y > 1.03),
                                         ("foot", y < -1.03)) if out}
            town = edges(TOWN)
            rank = [r if town & edges(Vector(TOWN) + (m["ob"].location - Vector(TOWN)) * k) else 3
                    for r, m, k in zip(rank, seen, ks)]
        for k, ob in enumerate(self.lasers):
            if k >= len(shots_):
                ob.hide_render = True
                continue
            age, pan, j = shots_[k]
            want = min(int(pan * len(seen)), len(seen) - 1)
            if t - age < cut - 1e-6:   # fired before the cut: on into the cut-away only on its own satellite
                free = [(0, 0, 0, want)] if rank[want] == 0 else []
            else:   # (the best kept clear, and of those the nearest the pew's side; crossing a logo, the least)
                free = sorted((rank[n], -far[n][1] if rank[n] == 2 else 0, abs(n - want), n)
                              for n in range(len(seen)) if rank[n] < 3)
            if not free:
                ob.hide_render = True
                continue
            n = free[0][-1]
            m = seen[n]
            a, b = Vector(TOWN), Vector(TOWN) + (m["ob"].location - Vector(TOWN)) * ks[n]
            head, tail = min(age / .1, 1.0), max(age / .1 - .6, 0.0) if age < .2 else min((age - .2) / .15, 1.0)
            p0, p1 = a + (b - a) * tail, a + (b - a) * head
            side = (b - a).cross(eye - a).normalized()
            w0, w1 = (p0 - eye).length * .0016, (p1 - eye).length * .0011
            ob.data.vertices[0].co, ob.data.vertices[1].co = p0 - side * w0, p0 + side * w0
            ob.data.vertices[2].co, ob.data.vertices[3].co = p1 + side * w1, p1 - side * w1
            ob.data.update()
            ob.data.materials[0] = self.laser_mats[j % len(self.laser_mats)]
            ob.hide_render = head <= tail

    def update(self, f, faces=0.0, front=None, gather=0.0, sweep=0.0, calm=1.0, film=None, beat=None, seen=None):
        """World frame f, film frame film; faces 0..1 opens the stars into portraits and names; front is
        the world position of the canyon's glowing front (streaks end there); beat is what the song plays
        (shots.camera): a third of the stars twinkle on every open hat, a different third each time, and in
        2026 whoever is at work flashes on every kick. seen: the camera's matrix as evaluated for this frame
        already (else the depsgraph is evaluated for it here)."""
        from mathutils import Vector
        import bisect
        mw = seen if seen is not None else self.cam.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
        rot, eye = mw.to_quaternion(), mw.translation
        up, right = rot @ Vector((0, 1, 0)), rot @ Vector((1, 0, 0))
        lattice = shots.glitch(C.t_of(film)) if film is not None else 0.0
        self.lattice = lattice
        recent, greeting = [], []
        for s in self.stars:
            # arriving: a faint point lurks on their place (arriving, lurk_light), kindles into their star, and on the
            # bell of their first commit (apex) it shows who it is, for its first three seconds of film, then closes
            # to a point of light; counted on the film's clock, so it reads however fast the years go by
            if film is not None:
                on, glow, u, hello = arriving(s, film)
            else:
                on, glow, u, hello = min(max((f - s["born"]) / 24, 0.0), 1.0), 0.0, 0.0, 0.0
            age = film - s["apex"] if film is not None else -1
            every = faces
            greet = hello * hello * (3 - 2 * hello)
            faces = max(every, greet)
            cve = 0.0
            if s["cve"] and film is not None and on > 0:   # who reported the CVE: his face, for a moment, as it is fixed
                cve = min(math.exp(-abs(C.t_of(film) - shots.cve_at() - shots.BEAT) / .35) * 1.6, 1.0)
                faces = max(faces, cve)
            back = self.opened(s, film) if on > 0 else 0.0   # back in 2026: open again in 'everyone'
            faces = max(faces, back)
            grow = s["hi"] if greet > every and greet >= faces else 1.0   # saying hello: as large as the shot has it
            if hello > 0 and every < .5 and age >= 0:   # (the line to the rock leaves on the bell)
                greeting.append((age, hello, s))
            # how far it stands open on its own, out of the crowd (greeted, the CVE, back): machines give way to it
            s["alone"] = max(greet, cve, back) * on if every < .5 else 0.0
            i = bisect.bisect_right(s["frames"], f)
            since = f - s["frames"][i - 1] if i else 1e9
            pulse = max(1 - since / 18, 0.0) if since >= 0 else 0.0
            if pulse > 0 and on > 0:
                recent.append((since, s))
            s["ob"].hide_render = on <= 0 and glow <= 0
            s["label"].hide_render = on <= 0
            # a little later for every next one, so they leave like a flock
            g = min(max(gather * 1.6 - .6 * (self.stars.index(s) / len(self.stars)), 0.0), 1.0)
            g = g * g * (3 - 2 * g)
            at = [s["home"][k] + (s["apart"][k] - s["home"][k]) * every for k in range(3)]   # arriving: at home
            at = [at[k] + (s["grid"][k] - at[k]) * lattice for k in range(3)]                # (the CVE: a grid)
            s["ob"].location = [at[k] + (s["slot"][k] - at[k]) * g for k in range(3)]
            s["tint"].inputs["Factor"].default_value = .6 * g
            s["ob"].rotation_quaternion = rot
            bounce = beat["dance"] * beat["kick"] if beat and beat["now"] and s["now"] else 0.0
            if beat and (s["h"] + beat["hat_n"]) % 3 == 0:
                bounce = max(bounce, .35 * beat["dance"] * beat["hat"])
            if on < 1:   # (lurking or kindling: no twinkle on the hats, no kick)
                bounce = 0.0
            ang = (.2 + .4 * s["big"]) * (1 + .6 * pulse + .4 * bounce)   # degrees across, as a star
            l_level = 0.0
            if glow > 0:   # still lurking: a faint point, growing into the star as it kindles
                l_level, l_ang = lurk_light(s, film, u, glow)
                ang = l_ang + (ang - l_ang) * on
            # arriving it pops: a little past its size and back, like a ball landing, from the bell; in the crowd, the
            # wave
            pop = (.28 * math.exp(-max(age, 0.0) / 5) * min(max((age + s["rise"]) / s["rise"], 0.0), 1.0)
                   if film is not None and -s["rise"] <= age < 32 else 0.0)
            if back > 0:   # (and opening again, the same pop)
                bage = film - s["back"]
                pop = max(pop, .28 * math.exp(-max(bage - 8, 0.0) / 5) * min(bage / 8, 1.0) if bage < 40 else 0.0)
            ang = ang + (s["port"] * s["disc"] * grow * (1 + .15 * max(faces - every, 0.0) + pop) - ang) * faces   # a portrait
            ang *= 1 + .45 * wave(s["apart"], film) * every
            size = FAR * math.radians(ang) * (2.6 - 1.6 * faces)      # the quad holds the star's whole glow
            size = size + (s["cell"] / .9 - size) * g                  # in the logo: one cell each
            dance = 1 + swell(beat, film, s["h"]) * every              # (the name hangs from the size without it)
            s["ob"].scale = (size * dance, size * dance, size * dance)
            s["face"].default_value = faces
            star = (5 + 22 * s["big"]) * (1 + 3 * pulse + 2 * bounce)
            s["_star"], s["_lurk"] = on * star, (1 - on) * l_level   # (the lurk gives way to open faces: below)
            s["level"].default_value = s["_star"] + s["_lurk"]
            # alone in the sky a name can be large; among all the others it takes the room it has, and never less
            # than SMALLEST (name_forms): the crowd's form from the moment the crowd opens, while its name is still
            # too faint to see (under 2 % lit), and the one of its own before that
            form = s["forms"][1 if every > 0 else 0]
            if form is not s["form"]:
                s["form"], s["text"], s["block"], s["lines"] = form, form["text"], form["block"], form["lines"]
                if not s["picture"]:
                    s["label"].data.body = form["body"]
            text = FAR * math.radians(s["text"] * grow * (1 + .3 * max(faces - every, 0.0)))
            s["label"].rotation_quaternion = rot
            s["label"].scale = (text * s["shape"][0], text * s["shape"][1], text)
            if s["side"] == "below" or every <= 0:
                s["label"].location = Vector(s["ob"].location) - up * (size * .5 + text * (.25 + s["shape"][2]))
            else:   # in the crowd, where under it would lie on another: over the face, or beside it
                x, y = hang(s["side"], size, text, s["block"])
                y0 = -(size * .5 + text * (.25 + s["shape"][2]))
                s["label"].location = Vector(s["ob"].location) + right * (x * every) + up * (y0 + (y - y0) * every)
            s["name"].default_value = 2.2 * faces * on * (1 - g)
            s["label"].hide_render = faces * on * (1 - g) < .02
            if s["lang"]:   # only while they arrive: in the crowd at the end a face and a name are enough
                say = max(hello * hello * (3 - 2 * hello), cve) * on if every < .5 else 0.0
                small = text * .6
                foot = (text * s["shape"][1] * .5 if s["picture"]
                        else text * (.92 * (s["lines"] - 1) + .85))                   # the bottom of the name
                s["lang"].rotation_quaternion = rot
                s["lang"].scale = (small, small, small)
                s["lang"].location = Vector(s["label"].location) - up * (foot + small * .35)
                s["lang_em"].default_value = 2.0 * say
                s["lang"].hide_render = say < .02
            on_top(s["label"], eye)   # a name over everything, as a swoosh is: no mesa or face hides it
            if s["lang"]:
                on_top(s["lang"], eye)
            faces = every
        # a first commit: a swoosh flies from the newcomer's star down into the rock, in their colour, and is gone
        greeting.sort(key=lambda r: r[0])
        for k, ob in enumerate(self.firsts):
            if front is None or k >= len(greeting):
                ob.hide_render = True
                continue
            age, hello, s = greeting[k]
            a, b = Vector(s["ob"].location), landing(front, eye)
            a = a + (b - a).normalized() * s["ob"].scale[0] * .55   # from the portrait's edge, not across the face
            warm = [c * .7 + w * .3 for c, w in zip(s["rgb"], (1, .9, .75))]
            # over everything: the mesas between the sky and the rock do not hide it
            swoosh.draw(ob, a, b, eye, min(age / 10, 1.0), min(max((age - 5) / 14, 0.0), 1.0), .0016, warm, 1.0,
                        .18 if s["h"] % 2 else -.18, over=True)
        # a lurking or kindling point gives way to a face or name standing open on its own, as a machine's square does:
        # none sits on, or within a degree of, one
        near = self.cover(rot, eye)
        at = looking(rot, eye)
        for s in self.stars:
            if s.get("_lurk", 0.0) > 0:
                c = at(s["ob"].location)
                k = near((c[0], c[1], 0.0, 0.0)) if c else 0.0
                s["level"].default_value = s["_star"] + s["_lurk"] * (1 - k)
        # the machines after the stars: they give way to the faces and names open this frame, where they are now
        self.update_machines(f, sweep, faces, gather, front, rot, up, eye, film, near)
        self.update_asked(f, faces, rot, beat, film)
        self.update_donors(f, faces, rot, up, eye, beat, film, near)
        self.update_distros(f, rot, up, eye, beat, film, front)
        self.update_lasers(beat, rot, eye, film)
        recent.sort(key=lambda r: r[0])
        for k, ob in enumerate(self.streaks):
            if front is None or k >= len(recent) or faces > .5:
                ob.hide_render = True
                continue
            since, s = recent[k]   # runs down in half a second, and its tail after it
            swoosh.draw(ob, s["ob"].location, landing(front, eye), eye, min(since / 10 + .15, 1.0),
                        min(max(since / 10 - .3, 0.0), 1.0), .0009, s["rgb"], .7, .14 if s["h"] % 2 else -.14, over=True)
