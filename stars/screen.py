"""What it all made: QtPass 2.0 itself, on a screen that stands over the plain like a drive-in's.

The pictures are the captures of the 2.0 development build shown on qtpass.org (stars/app_frames.sh
fetches them): the first-run wizard, the new password dialog, the menu bar, profiles.
"""
import glob
import os

import bpy

import shots

from .sky import HERE, node, quad

AT = (115.0, -150.0, 44.0)     # the screen's middle: this side of the town and its searchlights
WIDE = 96.0                    # metres; the captures are 3:2
CUTS = tuple(b * shots.BAR for b in shots.APP_CUTS)   # seconds at which the next capture starts: on the bar lines
END = shots.SHOTS[shots.NAMED["app"]]["dur"]           # and the shot's end, where the last one stops
GAMMA = 2.4    # the capture's light, before it is shown: white stays white, and the greys under it go down, so the
               # view's roll-off does not flatten the UI (a field 195 against its window 180, not 195 against 189)
GONE = .5      # seconds the screen takes to go at the shot's end: the last capture (profiles) is typed out first


class Screen:
    def __init__(self):
        self.frames = sorted(glob.glob(os.path.join(HERE, "app", "f_*.jpg")))
        m = bpy.data.materials.new("Screen")
        m.surface_render_method = "BLENDED"
        nt = m.node_tree
        nt.nodes.clear()
        out = node(nt, "ShaderNodeOutputMaterial", (600, 0))
        self.tex = node(nt, "ShaderNodeTexImage", (-200, 0))
        em = node(nt, "ShaderNodeEmission", (200, -100))
        curve = node(nt, "ShaderNodeGamma", (0, -100))
        curve.inputs["Gamma"].default_value = GAMMA
        nt.links.new(self.tex.outputs["Color"], curve.inputs["Color"])
        nt.links.new(curve.outputs["Color"], em.inputs["Color"])
        tr = node(nt, "ShaderNodeBsdfTransparent", (200, 100))
        mix = node(nt, "ShaderNodeMixShader", (400, 0))
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        self.level, self.there = em.inputs["Strength"], mix.inputs["Fac"]
        self.ob = quad("Screen", m)
        self.ob.rotation_mode = "XYZ"
        self.ob.rotation_euler = (1.5708, 0, 0)     # upright, facing the plain to the south
        self.ob.location = AT
        self.ob.scale = (WIDE, WIDE * 2 / 3, 1)
        self.ob.hide_render = True
        self.image = None

    def update(self, t):
        """t: seconds into the screen's shot, or negative when it is not there."""
        if t < 0 or not self.frames:
            self.ob.hide_render = True
            return
        # the captures run from the shot's first frame, two bars each (stars/app_frames.sh), so a new one comes
        # up on the frame the camera cuts to it
        k = min(max(int(t * 24 + 1e-3), 0), len(self.frames) - 1)
        image = bpy.data.images.load(self.frames[k], check_existing=True)
        if image is not self.image:
            self.tex.image = image
            if self.image is not None:
                bpy.data.images.remove(self.image)
            self.image = image
        up = min(max(t / .9, 0.0), 1.0) * min(max((END - t) / GONE, 0.0), 1.0)   # it comes on, and goes by the cut
        up = up * up * (3 - 2 * up)
        self.ob.hide_render = up <= 0
        self.there.default_value = up   # up, it is solid: nothing from the sky shows through the app
        self.level.default_value = 1.15 * up
