"""QtPass, one world: the canyon of its history, the city of its tests in front of it, and the solar system of its
classes in the sky above, all on one clock (clock.py, with this film's calendar, days.py). Its own sky (twilight,
night and stars, dawn) and its World: the world's parts (engine.py), as main's build_scene.py had them.
build_scene.py --film world.

The scene's frame is the film's, as for every film: the world's keys are played at the world's frame by the
engine's Timeline (main set the scene to the world's frame instead; the same values)."""
import math

import bpy

import clock as C
import engine as E
import shots
from canyon import scene as canyon
from engine import node

NAME = "world"
RES = "3840x1608"        # 2.39:1 (scope) at 100 %
CLIP_END = 3000.0
MOTION_BLUR = False      # (the scene's own default: the film never had it)
FRAMES = shots.FILM_FRAMES
FPS = C.FPS


def frame_time(f):
    """The world's time for the scene's frame f: the frame itself (no motion blur, no steps between frames)."""
    return f


def setup_look(scene=None):
    """No look in Blender: finish.sh grades the frames (bloom, vignette, grain)."""


# ---------------------------------------------------------------- the sky

def setup_world():
    """Twilight from a sun just under the horizon at the first commit, night
    and stars from 2016 on, and the first light of dawn at the end."""
    s = bpy.context.scene
    w = bpy.data.worlds.new("Sky")
    s.world = w
    nt = w.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputWorld", (900, 0))
    bg = node(nt, "ShaderNodeBackground", (700, 0))
    sky = node(nt, "ShaderNodeTexSky", (-150, 250), sky_type="MULTIPLE_SCATTERING")
    for prop, val in (("sun_disc", False), ("air_density", 1.4),
                      ("aerosol_density", 2.5), ("dust_density", 2.5)):
        if hasattr(sky, prop):
            setattr(sky, prop, val)
    twi = node(nt, "ShaderNodeMix", (150, 150), data_type="RGBA", blend_type="MULTIPLY")
    twi.inputs["Factor"].default_value = 1.0
    nt.links.new(sky.outputs["Color"], twi.inputs["A"])
    sky_level = node(nt, "ShaderNodeValue", (-150, 0))
    sky_level.label = "twilight"
    comb = node(nt, "ShaderNodeCombineColor", (0, 0))
    for i in range(3):
        nt.links.new(sky_level.outputs[0], comb.inputs[i])
    nt.links.new(comb.outputs[0], twi.inputs["B"])
    # stars: sparse Voronoi points on the view direction, above the horizon
    tc = node(nt, "ShaderNodeTexCoord", (-900, -300))
    vor = node(nt, "ShaderNodeTexVoronoi", (-650, -300))
    vor.inputs["Scale"].default_value = 420.0
    nt.links.new(tc.outputs["Generated"], vor.inputs["Vector"])
    pt = node(nt, "ShaderNodeMapRange", (-450, -300))
    pt.inputs["From Min"].default_value = 0.0
    pt.inputs["From Max"].default_value = 0.09
    pt.inputs["To Min"].default_value = 1.0
    pt.inputs["To Max"].default_value = 0.0
    nt.links.new(vor.outputs["Distance"], pt.inputs["Value"])
    bright = node(nt, "ShaderNodeMath", (-280, -300), operation="POWER")
    bright.inputs[1].default_value = 6.0
    nt.links.new(pt.outputs["Result"], bright.inputs[0])
    tw = node(nt, "ShaderNodeMath", (-120, -360), operation="MULTIPLY")
    nt.links.new(bright.outputs["Value"], tw.inputs[0])
    nt.links.new(vor.outputs["Color"], tw.inputs[1])  # varied brightness
    sep = node(nt, "ShaderNodeSeparateXYZ", (-650, -520))
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    hz = node(nt, "ShaderNodeMapRange", (-450, -520))
    hz.inputs["From Min"].default_value = 0.02
    hz.inputs["From Max"].default_value = 0.2
    nt.links.new(sep.outputs["Z"], hz.inputs["Value"])
    star = node(nt, "ShaderNodeMath", (40, -400), operation="MULTIPLY")
    nt.links.new(tw.outputs["Value"], star.inputs[0])
    nt.links.new(hz.outputs["Result"], star.inputs[1])
    star_level = node(nt, "ShaderNodeValue", (40, -560))
    star_level.label = "stars"
    lv = node(nt, "ShaderNodeMath", (220, -450), operation="MULTIPLY")
    nt.links.new(star.outputs["Value"], lv.inputs[0])
    nt.links.new(star_level.outputs[0], lv.inputs[1])
    lv2 = node(nt, "ShaderNodeMath", (380, -450), operation="MULTIPLY")
    lv2.inputs[1].default_value = 30.0
    nt.links.new(lv.outputs["Value"], lv2.inputs[0])
    # the night: a deep blue floor under everything
    night = node(nt, "ShaderNodeMix", (380, 150), data_type="RGBA", blend_type="ADD")
    night.inputs["Factor"].default_value = 1.0
    nt.links.new(twi.outputs["Result"], night.inputs["A"])
    night.inputs["B"].default_value = (0.006, 0.01, 0.026, 1)
    add = node(nt, "ShaderNodeMix", (550, 100), data_type="RGBA", blend_type="ADD")
    add.inputs["Factor"].default_value = 1.0
    nt.links.new(night.outputs["Result"], add.inputs["A"])
    nt.links.new(lv2.outputs["Value"], add.inputs["B"])
    nt.links.new(add.outputs["Result"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.25
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    # the sun: just set at the first commit, far below by 2016, and
    # climbing back towards the horizon at the end
    for f in range(1, C.FRAMES + 2, 6):
        t = C.t_of(f)
        d, dw = C.dusk(t), C.dawn(t)
        el = -1.5 - 16 * (1 - d) + 15.5 * dw
        az = -70 + 140 * dw  # sets in the west, rises in the east
        sky.sun_elevation = math.radians(el)
        sky.sun_rotation = math.radians(az + 180)
        sky.keyframe_insert("sun_elevation", frame=f)
        sky.keyframe_insert("sun_rotation", frame=f)
        sky_level.outputs[0].default_value = 3.0 * max(d, dw)
        sky_level.outputs[0].keyframe_insert("default_value", frame=f)
        star_level.outputs[0].default_value = 1.0 - 0.75 * max(d, dw)
        star_level.outputs[0].keyframe_insert("default_value", frame=f)


class World:
    def __init__(self):
        setup_world()
        self.moon = E.setup_moon()
        E.build_mist()
        self.camera = E.Camera(CLIP_END)
        canyon.FLARE = shots.FIRST_COMMIT_FLARE
        self.canyon, self.city, self.planets = E.world_parts(self.camera)   # (the searchlights without lamps)
        E.keep_lights_off(self.planets)
        self.timeline = E.Timeline()
        self.last = None

    def update(self, f):
        """Film frame f: the camera follows the film, the world shows the
        moment of its own clock that the shot asks for."""
        v = self.camera.set(f)
        w = v["world"]
        self.timeline.set(w)   # keyed lamps and fades, at the world's frame (the scene's is the film's)
        self.canyon.update(w, v.get("releases", True))
        self.city.update(w, v["calm"], v["sweep"], film=f)
        self.planets.update(w, v["cam"], v.get("labels", 1.0), v["calm"], v["card"],
                            v["log"])
