"""Swooshes: the lines from a star to the rock, from a satellite, from a face to the lock. Not hard white lines:
a curved ribbon in the colour of whoever sent it, see-through, brightest and widest at its head and fading to
nothing at its tail, that flies in like a comet and is gone.

A ribbon is a strip of quads along a quadratic curve that bows to one side; every vertex carries its colour and
alpha in the "glow" attribute, which its material shines with.
"""
import bpy
from mathutils import Vector

SEGMENTS = 20


def material(name, strength=3.0, opacity=.55):
    """Emission in each vertex's colour, as see-through as its alpha (times opacity)."""
    m = bpy.data.materials.new(name)
    m.surface_render_method = "BLENDED"
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "glow"
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    nt.links.new(at.outputs["Color"], em.inputs["Color"])
    fac = nt.nodes.new("ShaderNodeMath")
    fac.operation = "MULTIPLY"
    fac.inputs[1].default_value = opacity
    nt.links.new(at.outputs["Alpha"], fac.inputs[0])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fac.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    return m


def ribbons(name, mat, n):
    """n ribbons, hidden until drawn."""
    out = []
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(SEGMENTS)]
    for k in range(n):
        me = bpy.data.meshes.new(f"{name} {k}")
        me.from_pydata([(0, 0, 0)] * (2 * SEGMENTS + 2), [], faces)
        me.color_attributes.new("glow", "FLOAT_COLOR", "POINT")
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"{name} {k}", me)
        ob.visible_shadow = False
        ob.hide_render = True
        bpy.context.scene.collection.objects.link(ob)
        out.append(ob)
    return out


OVER = 25.0   # metres from the eye a swoosh drawn over everything is laid at


def draw(ob, a, b, eye, head, tail, width, rgb, alpha=1.0, bow=.16, over=False):
    """Show the stretch from tail to head (0 at a, 1 at b) of the curve from a to b, bowing sideways by bow of
    its length; width is the head's half-width as a fraction of its distance from the eye (so it is as thin on
    screen near as far), the tail a point. The alpha fades in from the tail. over: draw it over everything (the
    mesas do not hide it): each point is brought along its line of sight to OVER metres from the eye, where it
    looks just the same."""
    if head <= tail + 1e-4 or alpha <= .01:
        ob.hide_render = True
        return
    a, b, eye = Vector(a), Vector(b), Vector(eye)
    span = b - a
    side = span.cross(eye - (a + b) / 2)
    if side.length < 1e-6:
        ob.hide_render = True
        return
    c = (a + b) / 2 + side.normalized() * span.length * bow + Vector((0, 0, span.length * .08))
    co, glow = [], []
    for i in range(SEGMENTS + 1):
        s = i / SEGMENTS                       # 0 at the tail, 1 at the head
        t = tail + (head - tail) * s
        p = (1 - t) ** 2 * a + 2 * (1 - t) * t * c + t * t * b
        d = 2 * (1 - t) * (c - a) + 2 * t * (b - c)
        across = d.cross(eye - p)
        across = across.normalized() if across.length > 1e-9 else Vector((0, 0, 1))
        w = (p - eye).length * width * s ** .7
        for q in (p - across * w, p + across * w):
            if over:
                q = eye + (q - eye) * (OVER / max((q - eye).length, 1e-6))
            co.extend(q)
        glow.extend((*rgb, alpha * s ** 1.6) * 2)
    me = ob.data
    me.vertices.foreach_set("co", co)
    me.color_attributes["glow"].data.foreach_set("color", glow)
    me.update()
    ob.hide_render = False
