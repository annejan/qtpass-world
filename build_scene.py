"""QtPass 2.0, the party: everyone who made it, as the stars over one world
(the canyon of its history, the city of its tests in front of it, the solar
system of its classes), all on one clock (clock.py) and cut to one song.

blender -b --factory-startup -P build_scene.py -- [--stills 300,1100]
        [--check 1,2600]   (set those frames, and the motion blur's steps round them, and render nothing)
        [--anim --start N --end M [--step 4]] [--pct 25] [--samples 16] [--out frames]
        (--step -1 goes from M back to N; --anim passes over a frame already whole in --out whose fingerprint,
        f_NNNN.fp beside it, is the frame's as the code makes it now: see fingerprint.py. No fingerprint, or another
        one: the frame renders, and its fingerprint is written)
        [--anim ... --dry-run]   (render nothing: list the frames that would render, and why)
        [--anim ... --fingerprint-only]   (render nothing: take the frames already whole as they are, and write
        their fingerprints; for frames made by this same code before there were fingerprints)
        [--anim ... --trust-whole]   (as before fingerprints: pass over every frame already whole)
        [--res 4320x2160]   (the frame at 100 %: 2:1; 3840x1608 for scope, 3840x2160 for 16:9)

The camera follows shots.py; CAM=x,y,z,tx,ty,tz,lens overrides it for
tests.
"""
import atexit
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import clock as C  # noqa: E402
import fingerprint as FP  # noqa: E402
import pngland  # noqa: E402
import shots  # noqa: E402
from canyon import scene as canyon  # noqa: E402
from city import scene as city  # noqa: E402
from planets import scene as planets  # noqa: E402
from stars import padlock  # noqa: E402
from stars import party  # noqa: E402
from stars import screen  # noqa: E402
from stars import sky as stars  # noqa: E402

FPS, FRAMES = C.FPS, C.FRAMES
# the cuts whose motion blur runs across them, from the shot before: a whip into a drop's first hit, its flash on
# the cut frame (the drops into 2019 and into everyone). Every other cut is clean (main(): on_frame)
WHIP = {601, 1881}

# Where everything stands: see shots.py.
CITY_AT, CITY_SCALE = shots.CITY_AT, shots.CITY_SCALE
PLANETS_AT, PLANETS_TILT, PLANETS_SCALE = shots.PLANETS_AT, shots.PLANETS_TILT, shots.PLANETS_SCALE


def node(nt, kind, loc, **props):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in props.items():
        setattr(n, k, v)
    return n


# ---------------------------------------------------------------- the sky

MOOD = {}   # the world's sockets an era's mood sets (setup_world fills it, World.update sets it)
# the Milky Way's great circle: the sky's directions square to this axis; it rises out of the south-west, arches
# high over the north-east of the people's stars, and sets in the east-north-east
MILKY_WAY_AXIS = (.62, -.42, .66)
MILKY_WAY_LEVEL = 10.0   # (the sky shader scales it down: the stars' level, .25 at night, and the background's .25)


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
    pt.inputs["From Max"].default_value = 0.13
    pt.inputs["To Min"].default_value = 1.0
    pt.inputs["To Max"].default_value = 0.0
    nt.links.new(vor.outputs["Distance"], pt.inputs["Value"])
    bright = node(nt, "ShaderNodeMath", (-280, -300), operation="POWER")
    bright.inputs[1].default_value = 4.0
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
    lv2.inputs[1].default_value = 90.0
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
    # the Milky Way: a soft band along a great circle, clumped and cut by dark lanes of dust, and a second, finer
    # sky of tiny stars, thickest in it: so the sky is full beyond the people's stars too. It fades with the
    # stars at dusk and dawn (star_level)
    mw_dot = node(nt, "ShaderNodeVectorMath", (-650, -1900), operation="DOT_PRODUCT")
    mw_dot.inputs[1].default_value = MILKY_WAY_AXIS
    nt.links.new(tc.outputs["Generated"], mw_dot.inputs[0])
    mw_abs = node(nt, "ShaderNodeMath", (-480, -1900), operation="ABSOLUTE")
    nt.links.new(mw_dot.outputs["Value"], mw_abs.inputs[0])
    mw_band = node(nt, "ShaderNodeMapRange", (-320, -1900))
    mw_band.inputs["From Min"].default_value, mw_band.inputs["From Max"].default_value = 0.0, 0.24
    mw_band.inputs["To Min"].default_value, mw_band.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(mw_abs.outputs[0], mw_band.inputs["Value"])
    mw_soft = node(nt, "ShaderNodeMath", (-160, -1900), operation="POWER")
    mw_soft.inputs[1].default_value = 2.2
    nt.links.new(mw_band.outputs["Result"], mw_soft.inputs[0])
    clump = node(nt, "ShaderNodeTexNoise", (-480, -2100))
    clump.inputs["Scale"].default_value = 16.0
    clump.inputs["Detail"].default_value = 6.0
    clump.inputs["Roughness"].default_value = .6
    nt.links.new(tc.outputs["Generated"], clump.inputs["Vector"])
    lanes = node(nt, "ShaderNodeTexNoise", (-480, -2300))
    lanes.inputs["Scale"].default_value = 5.0
    lanes.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Generated"], lanes.inputs["Vector"])
    lane_cut = node(nt, "ShaderNodeMapRange", (-320, -2300))          # dark where the dust is: 0.15 .. 1
    lane_cut.inputs["From Min"].default_value, lane_cut.inputs["From Max"].default_value = .47, .56
    lane_cut.inputs["To Min"].default_value, lane_cut.inputs["To Max"].default_value = 1.0, .15
    nt.links.new(lanes.outputs["Fac"], lane_cut.inputs["Value"])
    clumpy = node(nt, "ShaderNodeMapRange", (-320, -2100))
    clumpy.inputs["From Min"].default_value, clumpy.inputs["From Max"].default_value = .35, .75
    clumpy.inputs["To Min"].default_value = .3
    nt.links.new(clump.outputs["Fac"], clumpy.inputs["Value"])
    glow_mw = node(nt, "ShaderNodeMath", (0, -2000), operation="MULTIPLY")
    nt.links.new(mw_soft.outputs[0], glow_mw.inputs[0])
    nt.links.new(clumpy.outputs["Result"], glow_mw.inputs[1])
    glow_mw2 = node(nt, "ShaderNodeMath", (150, -2050), operation="MULTIPLY")
    nt.links.new(glow_mw.outputs[0], glow_mw2.inputs[0])
    nt.links.new(lane_cut.outputs["Result"], glow_mw2.inputs[1])
    mw_tint = node(nt, "ShaderNodeMix", (150, -2250), data_type="RGBA")
    mw_tint.inputs["A"].default_value = (.55, .65, 1.0, 1)
    mw_tint.inputs["B"].default_value = (1.0, .82, .62, 1)
    nt.links.new(clump.outputs["Fac"], mw_tint.inputs["Factor"])
    fine = node(nt, "ShaderNodeTexVoronoi", (-650, -2500))              # the finer sky of tiny stars
    fine.inputs["Scale"].default_value = 600.0   # (finer, and they are under a pixel: a haze, not stars)
    nt.links.new(tc.outputs["Generated"], fine.inputs["Vector"])
    fine_pt = node(nt, "ShaderNodeMapRange", (-480, -2500))
    fine_pt.inputs["From Min"].default_value, fine_pt.inputs["From Max"].default_value = 0.0, 0.12
    fine_pt.inputs["To Min"].default_value, fine_pt.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(fine.outputs["Distance"], fine_pt.inputs["Value"])
    fine_b = node(nt, "ShaderNodeMath", (-320, -2500), operation="POWER")
    fine_b.inputs[1].default_value = 2.5
    nt.links.new(fine_pt.outputs["Result"], fine_b.inputs[0])
    fine_v = node(nt, "ShaderNodeMath", (-160, -2500), operation="MULTIPLY")
    nt.links.new(fine_b.outputs[0], fine_v.inputs[0])
    nt.links.new(fine.outputs["Color"], fine_v.inputs[1])
    thick = node(nt, "ShaderNodeMath", (0, -2450), operation="MULTIPLY_ADD")   # .35 everywhere, 1.35 in the band
    nt.links.new(mw_soft.outputs[0], thick.inputs[0])
    thick.inputs[1].default_value = 1.0
    thick.inputs[2].default_value = .35
    fine_r = node(nt, "ShaderNodeSeparateColor", (-160, -2650))       # each cell's own random number
    nt.links.new(fine.outputs["Color"], fine_r.inputs[0])
    dense = node(nt, "ShaderNodeMath", (0, -2650), operation="MULTIPLY_ADD")   # few outside the band, many in it
    nt.links.new(mw_soft.outputs[0], dense.inputs[0])
    dense.inputs[1].default_value = .85
    dense.inputs[2].default_value = .25
    keep = node(nt, "ShaderNodeMath", (150, -2650), operation="LESS_THAN")
    nt.links.new(fine_r.outputs["Red"], keep.inputs[0])
    nt.links.new(dense.outputs[0], keep.inputs[1])
    fine_s0 = node(nt, "ShaderNodeMath", (150, -2450), operation="MULTIPLY")
    nt.links.new(fine_v.outputs[0], fine_s0.inputs[0])
    nt.links.new(thick.outputs[0], fine_s0.inputs[1])
    fine_s = node(nt, "ShaderNodeMath", (250, -2550), operation="MULTIPLY")
    nt.links.new(fine_s0.outputs[0], fine_s.inputs[0])
    nt.links.new(keep.outputs[0], fine_s.inputs[1])
    mw_col = node(nt, "ShaderNodeVectorMath", (300, -2100), operation="SCALE")
    nt.links.new(mw_tint.outputs["Result"], mw_col.inputs[0])
    mw_soft_k = node(nt, "ShaderNodeMath", (300, -2000), operation="MULTIPLY")   # the glow faint: dust, not smoke
    mw_soft_k.inputs[1].default_value = .14
    nt.links.new(glow_mw2.outputs[0], mw_soft_k.inputs[0])
    nt.links.new(mw_soft_k.outputs[0], mw_col.inputs["Scale"])
    fine_k = node(nt, "ShaderNodeMath", (300, -2450), operation="MULTIPLY")
    fine_k.inputs[1].default_value = 25.0
    nt.links.new(fine_s.outputs[0], fine_k.inputs[0])
    # and the stars a real night has: a few bright ones and more middling ones, a star in only some of the
    # cells, each its own brightness, over the dust; so the sky is full where the people's stars are not
    layers = [fine_k.outputs[0]]
    for k, (scale, radius, keep, gain) in enumerate(((160.0, .16, .25, 6.0), (60.0, .07, .3, 14.0))):
        y = -2800 - 260 * k
        vo = node(nt, "ShaderNodeTexVoronoi", (-650, y))
        vo.inputs["Scale"].default_value = scale
        nt.links.new(tc.outputs["Generated"], vo.inputs["Vector"])
        dot = node(nt, "ShaderNodeMapRange", (-480, y))
        dot.inputs["From Min"].default_value, dot.inputs["From Max"].default_value = 0.0, radius
        dot.inputs["To Min"].default_value, dot.inputs["To Max"].default_value = 1.0, 0.0
        nt.links.new(vo.outputs["Distance"], dot.inputs["Value"])
        sharp = node(nt, "ShaderNodeMath", (-320, y), operation="POWER")
        sharp.inputs[1].default_value = 2.0
        nt.links.new(dot.outputs["Result"], sharp.inputs[0])
        rnd = node(nt, "ShaderNodeSeparateColor", (-480, y - 120))
        nt.links.new(vo.outputs["Color"], rnd.inputs[0])
        lit = node(nt, "ShaderNodeMath", (-320, y - 120), operation="LESS_THAN")
        lit.inputs[1].default_value = keep
        nt.links.new(rnd.outputs["Red"], lit.inputs[0])
        how = node(nt, "ShaderNodeMath", (-160, y - 120), operation="MULTIPLY_ADD")   # .25 .. 1 of the gain
        nt.links.new(rnd.outputs["Green"], how.inputs[0])
        how.inputs[1].default_value = .75 * gain
        how.inputs[2].default_value = .25 * gain
        one = node(nt, "ShaderNodeMath", (-160, y), operation="MULTIPLY")
        nt.links.new(sharp.outputs[0], one.inputs[0])
        nt.links.new(lit.outputs[0], one.inputs[1])
        both_ = node(nt, "ShaderNodeMath", (0, y), operation="MULTIPLY")
        nt.links.new(one.outputs[0], both_.inputs[0])
        nt.links.new(how.outputs[0], both_.inputs[1])
        hue_ = node(nt, "ShaderNodeMix", (150, y), data_type="RGBA")    # blue-white to warm
        hue_.inputs["A"].default_value = (.75, .85, 1.0, 1)
        hue_.inputs["B"].default_value = (1.0, .88, .72, 1)
        nt.links.new(rnd.outputs["Blue"], hue_.inputs["Factor"])
        col_ = node(nt, "ShaderNodeVectorMath", (300, y), operation="SCALE")
        nt.links.new(hue_.outputs["Result"], col_.inputs[0])
        nt.links.new(both_.outputs[0], col_.inputs["Scale"])
        layers.append(col_.outputs[0])
    stars_sum = layers[0]
    for out_ in layers[1:]:
        add_ = node(nt, "ShaderNodeVectorMath", (450, -2700), operation="ADD")
        nt.links.new(stars_sum, add_.inputs[0])
        nt.links.new(out_, add_.inputs[1])
        stars_sum = add_.outputs[0]
    mw_all = node(nt, "ShaderNodeVectorMath", (450, -2200), operation="ADD")
    nt.links.new(mw_col.outputs[0], mw_all.inputs[0])
    nt.links.new(stars_sum, mw_all.inputs[1])
    mw_fade = node(nt, "ShaderNodeVectorMath", (600, -2200), operation="SCALE")   # with the stars: dusk and dawn
    nt.links.new(mw_all.outputs[0], mw_fade.inputs[0])
    nt.links.new(star_level.outputs[0], mw_fade.inputs["Scale"])
    mw_hz = node(nt, "ShaderNodeVectorMath", (750, -2200), operation="SCALE")   # and none below the horizon
    nt.links.new(mw_fade.outputs[0], mw_hz.inputs[0])
    nt.links.new(hz.outputs["Result"], mw_hz.inputs["Scale"])
    mw_level = node(nt, "ShaderNodeVectorMath", (900, -2200), operation="SCALE")
    mw_level.inputs["Scale"].default_value = MILKY_WAY_LEVEL
    nt.links.new(mw_hz.outputs[0], mw_level.inputs[0])
    # the mood of each era (shots.mood): a glow along the horizon in its colour, and for the languages an aurora
    up = node(nt, "ShaderNodeMapRange", (-450, -750))               # 1 at the horizon, 0 high overhead
    up.inputs["From Min"].default_value, up.inputs["From Max"].default_value = 0.0, 0.75
    up.inputs["To Min"].default_value, up.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(sep.outputs["Z"], up.inputs["Value"])
    band = node(nt, "ShaderNodeMath", (-280, -750), operation="POWER")
    band.inputs[1].default_value = 1.8
    nt.links.new(up.outputs["Result"], band.inputs[0])
    hcol = node(nt, "ShaderNodeRGB", (-280, -900))
    hcol.label = "horizon"
    glow = node(nt, "ShaderNodeVectorMath", (-100, -800), operation="SCALE")
    nt.links.new(hcol.outputs[0], glow.inputs[0])
    nt.links.new(band.outputs[0], glow.inputs["Scale"])
    # the aurora: thin bright ridges of 4D noise on the view direction, stretched upright like curtains, between
    # low and high in the sky, green below and violet above, drifting with the film's clock (W)
    stretch = node(nt, "ShaderNodeVectorMath", (-650, -1050), operation="MULTIPLY")
    stretch.inputs[1].default_value = (1.8, 1.8, .55)
    nt.links.new(tc.outputs["Generated"], stretch.inputs[0])
    nz = node(nt, "ShaderNodeTexNoise", (-450, -1050), noise_dimensions="4D")
    nz.inputs["Scale"].default_value = 1.6
    nz.inputs["Detail"].default_value = 3.0
    nt.links.new(stretch.outputs[0], nz.inputs["Vector"])
    centre = node(nt, "ShaderNodeMath", (-280, -1050), operation="SUBTRACT")
    centre.inputs[1].default_value = .5
    nt.links.new(nz.outputs["Fac"], centre.inputs[0])
    ab = node(nt, "ShaderNodeMath", (-140, -1050), operation="ABSOLUTE")
    nt.links.new(centre.outputs[0], ab.inputs[0])
    ridge = node(nt, "ShaderNodeMapRange", (0, -1050))               # 1 on the ridge, 0 a little off it
    ridge.inputs["From Min"].default_value, ridge.inputs["From Max"].default_value = 0.0, 0.035
    ridge.inputs["To Min"].default_value, ridge.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(ab.outputs[0], ridge.inputs["Value"])
    low = node(nt, "ShaderNodeMapRange", (-450, -1250))
    low.inputs["From Min"].default_value, low.inputs["From Max"].default_value = 0.1, 0.3
    nt.links.new(sep.outputs["Z"], low.inputs["Value"])
    high = node(nt, "ShaderNodeMapRange", (-450, -1400))
    high.inputs["From Min"].default_value, high.inputs["From Max"].default_value = 0.8, 0.45
    nt.links.new(sep.outputs["Z"], high.inputs["Value"])
    span = node(nt, "ShaderNodeMath", (-280, -1300), operation="MULTIPLY")
    nt.links.new(low.outputs["Result"], span.inputs[0])
    nt.links.new(high.outputs["Result"], span.inputs[1])
    rays_at = node(nt, "ShaderNodeVectorMath", (-650, -1650), operation="MULTIPLY")   # and rays down the curtains
    rays_at.inputs[1].default_value = (16, 16, .25)
    nt.links.new(tc.outputs["Generated"], rays_at.inputs[0])
    rays = node(nt, "ShaderNodeTexNoise", (-450, -1650), noise_dimensions="4D")
    rays.inputs["Scale"].default_value = 2.0
    rays.inputs["Detail"].default_value = 1.0
    nt.links.new(rays_at.outputs[0], rays.inputs["Vector"])
    rmap = node(nt, "ShaderNodeMapRange", (-280, -1650))
    rmap.inputs["From Min"].default_value, rmap.inputs["From Max"].default_value = .38, .68
    rmap.inputs["To Min"].default_value = .25
    nt.links.new(rays.outputs["Fac"], rmap.inputs["Value"])
    curtain = node(nt, "ShaderNodeMath", (0, -1300), operation="MULTIPLY")
    nt.links.new(span.outputs[0], curtain.inputs[0])
    nt.links.new(rmap.outputs["Result"], curtain.inputs[1])
    veil = node(nt, "ShaderNodeMath", (140, -1150), operation="MULTIPLY")
    nt.links.new(ridge.outputs["Result"], veil.inputs[0])
    nt.links.new(curtain.outputs[0], veil.inputs[1])
    hue = node(nt, "ShaderNodeMapRange", (-280, -1500))
    hue.inputs["From Min"].default_value, hue.inputs["From Max"].default_value = 0.2, 0.6
    nt.links.new(sep.outputs["Z"], hue.inputs["Value"])
    tint = node(nt, "ShaderNodeMix", (140, -1400), data_type="RGBA")
    tint.inputs["A"].default_value = (.1, 1.0, .45, 1)
    tint.inputs["B"].default_value = (.75, .25, 1.0, 1)
    nt.links.new(hue.outputs["Result"], tint.inputs["Factor"])
    aur = node(nt, "ShaderNodeVectorMath", (300, -1250), operation="SCALE")
    nt.links.new(tint.outputs["Result"], aur.inputs[0])
    nt.links.new(veil.outputs[0], aur.inputs["Scale"])
    alevel = node(nt, "ShaderNodeVectorMath", (450, -1250), operation="SCALE")
    alevel.inputs["Scale"].default_value = 0.0
    nt.links.new(aur.outputs[0], alevel.inputs[0])
    both0 = node(nt, "ShaderNodeVectorMath", (600, -1000), operation="ADD")
    nt.links.new(glow.outputs[0], both0.inputs[0])
    nt.links.new(alevel.outputs[0], both0.inputs[1])
    both = node(nt, "ShaderNodeVectorMath", (750, -900), operation="ADD")
    nt.links.new(both0.outputs[0], both.inputs[0])
    nt.links.new(mw_level.outputs[0], both.inputs[1])
    mood = node(nt, "ShaderNodeMix", (650, 0), data_type="RGBA", blend_type="ADD")
    mood.inputs["Factor"].default_value = 1.0
    nt.links.new(add.outputs["Result"], mood.inputs["A"])
    nt.links.new(both.outputs[0], mood.inputs["B"])
    nt.links.new(mood.outputs["Result"], bg.inputs["Color"])
    MOOD.update(night=night.inputs["B"], horizon=hcol.outputs[0], aurora=alevel.inputs["Scale"],
                drift=(nz.inputs["W"], rays.inputs["W"]))
    bg.inputs["Strength"].default_value = 0.25
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    # the sun: just set at the first commit, far below by 2016, and
    # climbing back towards the horizon at the end
    for f in range(1, FRAMES + 2, 6):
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
        star_level.outputs[0].default_value = 0.25 * (1.0 - 0.75 * max(d, dw))  # faint: the people are the stars
        star_level.outputs[0].keyframe_insert("default_value", frame=f)
    return bg.inputs["Strength"]


def setup_moon():
    """Cold light from the plain onto the wall face."""
    s = bpy.context.scene
    md = bpy.data.lights.new("Moon", "SUN")
    md.color = (0.55, 0.66, 1.0)
    md.angle = math.radians(0.6)
    moon = bpy.data.objects.new("Moon", md)
    moon.rotation_euler = (math.radians(55), 0, math.radians(-25))
    s.collection.objects.link(moon)
    for f in range(1, FRAMES + 2, 6):
        t = C.t_of(f)
        md.energy = 0.6 + 1.4 * (1 - C.dusk(t))
        md.keyframe_insert("energy", frame=f)
    return moon


def build_mist():
    """Ground mist over the plain and the canyon floor, thin above."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(110, 150, 70))
    box = bpy.context.active_object
    box.name = "Mist"
    box.scale = (1700, 1700, 140)
    box.visible_shadow = False
    m = bpy.data.materials.new("Mist")
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial", (600, 0))
    vol = node(nt, "ShaderNodeVolumePrincipled", (350, 0))
    vol.inputs["Color"].default_value = (0.8, 0.82, 0.9, 1)
    vol.inputs["Anisotropy"].default_value = 0.45
    tc = node(nt, "ShaderNodeNewGeometry", (-500, 0))
    sep = node(nt, "ShaderNodeSeparateXYZ", (-300, 0))
    nt.links.new(tc.outputs["Position"], sep.inputs["Vector"])
    k = node(nt, "ShaderNodeMath", (-120, 0), operation="MULTIPLY")
    k.inputs[1].default_value = -0.12
    nt.links.new(sep.outputs["Z"], k.inputs[0])
    ex = node(nt, "ShaderNodeMath", (40, 0), operation="EXPONENT")
    nt.links.new(k.outputs["Value"], ex.inputs[0])
    dens = node(nt, "ShaderNodeMath", (200, 0), operation="MULTIPLY")
    dens.inputs[1].default_value = 0.012
    nt.links.new(ex.outputs["Value"], dens.inputs[0])
    haze = node(nt, "ShaderNodeMath", (280, -150), operation="ADD")
    haze.inputs[1].default_value = 0.0003
    nt.links.new(dens.outputs["Value"], haze.inputs[0])
    nt.links.new(haze.outputs["Value"], vol.inputs["Density"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    box.data.materials.append(m)
    return box


# ---------------------------------------------------------------- camera

class Camera:
    def __init__(self):
        s = bpy.context.scene
        cd = bpy.data.cameras.new("Cam")
        cd.sensor_width = 36
        cd.clip_start = 0.02
        cd.clip_end = 6000
        self.ob = bpy.data.objects.new("Cam", cd)
        s.collection.objects.link(self.ob)
        s.camera = self.ob
        self.tgt = bpy.data.objects.new("Target", None)
        s.collection.objects.link(self.tgt)
        tr = self.ob.constraints.new("TRACK_TO")
        tr.target = self.tgt
        tr.track_axis = "TRACK_NEGATIVE_Z"
        tr.up_axis = "UP_Y"
        tr.use_target_z = True  # the target's rotation sets the roll
        cd.dof.focus_object = self.tgt

    def set(self, f):
        v = shots.camera(f)
        if os.environ.get("CAM"):  # x,y,z,tx,ty,tz,lens: a fixed view for tests
            c = [float(x) for x in os.environ["CAM"].split(",")]
            v = dict(v, cam=tuple(c[0:3]), tgt=tuple(c[3:6]), lens=c[6], fstop=0,
                     roll=float(os.environ.get("ROLL", 0)))
        cd = self.ob.data
        self.ob.location = v["cam"]
        self.tgt.location = v["tgt"]
        # planet shots: up is the system's own up, so its orbits lie level
        self.tgt.rotation_euler = (math.radians(PLANETS_TILT) * v["roll"], 0, 0)
        cd.lens = v["lens"]
        cd.dof.use_dof = v["fstop"] > 0
        if v["fstop"] > 0:
            cd.dof.aperture_fstop = v["fstop"]
        bpy.context.scene.view_settings.exposure = v.get("exposure", 0.0)
        return v


# ---------------------------------------------------------------- render

def setup_render(pct, samples, res="4320x2160"):
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x, s.render.resolution_y = (int(v) for v in res.split("x"))   # 2:1; 3840x1608 is scope
    s.render.resolution_percentage = pct
    s.render.fps = FPS
    s.frame_start, s.frame_end = 1, FRAMES
    ee = s.eevee
    ee.taa_render_samples = samples
    for prop, val in (("use_raytracing", True), ("use_shadows", True),
                      ("shadow_pool_size", "1024"),
                      ("volumetric_end", 800.0), ("volumetric_tile_size", "4"),
                      ("volumetric_samples", 128), ("volumetric_sample_distribution", 0.85),
                      ("use_volumetric_shadows", True)):
        if hasattr(ee, prop):
            try:
                setattr(ee, prop, val)
            except Exception as e:  # enum names shift between versions
                print("skip", prop, e)
    # motion blur, as a film camera has it: the shutter open half the frame (180 degrees). NOBLUR=1: off
    s.render.use_motion_blur = os.environ.get("NOBLUR") != "1"
    s.render.motion_blur_shutter = 0.5
    vs = s.view_settings
    vs.view_transform = "AgX"
    for look in ("AgX - Punchy", "Punchy"):
        try:
            vs.look = look
            break
        except TypeError:
            pass


def setup_look():
    """The look, in Blender's compositor (not ffmpeg afterwards): a soft fog glow round what is bright, thin
    anamorphic streaks across only the brightest (fireworks, the sun-hot stars, the searchlights' cores), a
    trace of colour fringing towards the edges, and a vignette. finish.sh adds the grain, the cards and the
    song (BAKED=1: without its own glow and vignette)."""
    s = bpy.context.scene
    ng = bpy.data.node_groups.new("Look", "CompositorNodeTree")
    ng.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    s.compositing_node_group = ng
    nn = ng.nodes
    rl = nn.new("CompositorNodeRLayers")
    fog = nn.new("CompositorNodeGlare")
    for k, v in (("Type", "Fog Glow"), ("Quality", "High"), ("Threshold", 1.3), ("Smoothness", .4),
                 ("Strength", .4), ("Size", .7), ("Saturation", 1.0)):
        fog.inputs[k].default_value = v
    streak = nn.new("CompositorNodeGlare")
    for k, v in (("Type", "Streaks"), ("Quality", "High"), ("Threshold", 14.0), ("Smoothness", .2),
                 ("Strength", .14), ("Streaks", 2), ("Streaks Angle", 0.0), ("Fade", .9), ("Iterations", 4),
                 ("Saturation", .6)):
        streak.inputs[k].default_value = v
    lens = nn.new("CompositorNodeLensdist")
    # the colour fringe at the edges: small, so the names in the crowd stay sharp
    for k, v in (("Type", "Radial"), ("Distortion", 0.0), ("Dispersion", .003), ("Fit", True)):
        lens.inputs[k].default_value = v
    ell = nn.new("CompositorNodeEllipseMask")
    ell.inputs["Size"].default_value = (1.05, 1.1)
    soft = nn.new("CompositorNodeBlur")
    w = s.render.resolution_x * s.render.resolution_percentage / 100
    soft.inputs["Size"].default_value = (w * .18, w * .18)
    vig = nn.new("ShaderNodeMix")
    vig.data_type, vig.blend_type = "RGBA", "MULTIPLY"
    vig.inputs["Factor"].default_value = .38
    out = nn.new("NodeGroupOutput")
    lk = ng.links.new
    lk(rl.outputs["Image"], fog.inputs["Image"])
    lk(fog.outputs[0], streak.inputs["Image"])
    lk(streak.outputs[0], lens.inputs["Image"])
    lk(ell.outputs["Mask"], soft.inputs["Image"])
    lk(lens.outputs[0], vig.inputs[6])     # A (colour)
    lk(soft.outputs[0], vig.inputs[7])     # B (colour): the mask
    lk(vig.outputs[2], out.inputs[0])


class Timeline:
    """Everything keyed to the world's clock (the sky, the moon, the canyon's lamps and fades, the planets):
    Blender's own animation would play it at the scene's frame, which is the film's now (so that motion blur,
    stepping a little before and after a frame, steps the film's time). So its curves are taken off what they
    animate and set here, at the world's frame, by hand."""

    def __init__(self):
        import re
        from bpy_extras import anim_utils
        self.curves = []
        ids = []
        for coll in (bpy.data.objects, bpy.data.lights, bpy.data.cameras, bpy.data.worlds, bpy.data.materials,
                     bpy.data.node_groups, bpy.data.meshes, bpy.data.curves, bpy.data.scenes):
            for idb in coll:
                ids.append(idb)
                if getattr(idb, "node_tree", None) is not None:
                    ids.append(idb.node_tree)
        for idb in ids:
            ad = getattr(idb, "animation_data", None)
            if not ad or not ad.action:
                continue
            cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
            if cb is not None:
                ad.action.use_fake_user = True   # (kept, though nothing plays it now)
                for fc in cb.fcurves:
                    m = re.match(r"^(.*)\.([A-Za-z_][A-Za-z0-9_]*)$", fc.data_path)
                    owner = idb.path_resolve(m.group(1)) if m else idb
                    attr = m.group(2) if m else fc.data_path
                    self.curves.append((owner, attr, fc.array_index, fc, type(getattr(owner, attr))))
            ad.action = None

    def set(self, w):
        """Everything keyed, as it is at world frame w."""
        for owner, attr, i, fc, kind in self.curves:
            v = fc.evaluate(w)
            cur = getattr(owner, attr)
            if hasattr(cur, "__len__") and not isinstance(cur, str):
                cur[i] = v
            elif kind is bool:
                setattr(owner, attr, v >= .5)
            elif kind is int:
                setattr(owner, attr, int(round(v)))
            else:
                setattr(owner, attr, v)


class World:
    def __init__(self):
        self.sky_glow = setup_world()
        self.moon = setup_moon()
        build_mist()
        self.camera = Camera()
        canyon.FLARE = shots.FIRST_COMMIT_FLARE
        self.canyon = canyon.Canyon(scale=shots.CANYON_SCALE)
        self.city = city.City(CITY_AT, CITY_SCALE)
        self.planets = planets.Planets(self.camera.ob, PLANETS_AT,
                                       (math.radians(PLANETS_TILT), 0, 0), PLANETS_SCALE)
        self.sky = stars.Sky(self.camera.ob)
        self.finale = padlock.Finale(self.sky)
        self.party = party.Party()
        self.screen = screen.Screen()
        # the moon and the canyon's lamps light the ground, not the sky
        keep_off = bpy.data.collections.new("Not the planets")
        keep_off.children.link(self.planets.bodies)
        for ob in bpy.data.objects:
            if ob.type == "LIGHT" and ob.name != "Sunlight":
                ob.light_linking.receiver_collection = keep_off
        for c in keep_off.collection_children:
            c.light_linking.link_state = "EXCLUDE"
        self.timeline = Timeline()
        self.last = None

    def update(self, f):
        """Film frame f: the camera follows the film, the world shows the
        moment of its own clock that the shot asks for."""
        v = self.camera.set(f)
        w = v["world"]
        s = bpy.context.scene
        self.timeline.set(w)   # keyed lamps and fades, at the world's frame (the scene's is the film's)
        self.canyon.update(w, v.get("releases", True))
        self.city.update(w, v["calm"], v["sweep"], film=f)
        # a meal of the sun's, and its waking, play out on the film's clock: the world's races past them here and there
        self.planets.update(w, v["cam"], v.get("labels", 1.0), v["calm"], v["card"], since=lambda wf: shots.since(wf, f))
        st = self.canyon.wall_front(w)
        tc = v["credits"]   # seconds into the credits, or -1
        pt = C.t_of(f) - shots.start("party")   # seconds into the party; before it, negative (the releases: party.py)
        ease = lambda x: x * x * (3 - 2 * x)
        faces = ease(min(max((tc - 2.5) / 2.5, 0.0), 1.0)) if tc >= 0 else float(os.environ.get("FACES", 0))
        # the camera as the planets had it evaluated (nothing since moves it); and no evaluation of the scene after
        # the sky: nothing from here on reads what the depsgraph works out (the lock makes its own matrix), and the
        # frame's own evaluation follows the handler (each evaluation is about .1 s with the GPU waiting)
        self.sky.update(w, faces, st, float(os.environ.get("GATHER", 0)), v["sweep"], v["calm"], f, v["beat"],
                        seen=self.planets.seen)
        self.screen.update(v["screen"])
        pulse = self.finale.update(tc, v["cam"])   # each heartbeat lights the world
        self.party.update(pt, v["cam"], self.sky.machine_names() if tc >= 0 else ())
        bpy.context.scene.view_settings.exposure = v.get("exposure", 0.0) + .7 * pulse
        # the drops light the sky itself, and the moon floods the wall and the plain; the kicks pump it a little
        b = v["beat"]
        flash = b["dance"] * (1.6 * b["hit"] + .1 * b["kick"])
        self.sky_glow.default_value = 0.25 * (1 + 4 * flash * (1 - .65 * C.dawn(w / FPS)))   # less into a dawn sky
        m = shots.mood(C.t_of(f))   # and every era its own colour
        MOOD["night"].default_value = (*[c * 1.8 for c in m["night"]], 1)   # a blue hour, not a black one
        alarm = shots.glitch(C.t_of(f))   # the CVE's few frames: an alarm-red sky
        horizon = [c * m["glow"] * (1 - alarm) + r * 1.4 * alarm for c, r in zip(m["horizon"], (1.0, .06, .1))]
        # the fireworks answered: the horizon's glow and the lock's halo lean toward each burst's colour as it goes
        # off, and back as it dies (and toward a release's gold before the party); the hue only, never the light
        # (away from a burst: nothing, to the last bit)
        burst, k = party.answer(pt)
        MOOD["horizon"].default_value = (*party.lean(horizon, burst, k), 1)
        self.finale.halo_colour.default_value = (*party.lean(padlock.HALO, burst, k), 1)
        MOOD["aurora"].default_value = m["aurora"]
        for k, sock in enumerate(MOOD["drift"]):
            sock.default_value = C.t_of(f) * (.06, .15)[k]
        self.moon.data.energy = self.moon.data.energy * (1 + 3 * flash)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"pct": 25, "stills": "", "anim": False, "samples": 16,
            "start": 1, "end": shots.FILM_FRAMES, "out": "frames", "save": "",
            "prefix": "still", "step": 1, "res": "4320x2160", "check": "",
            "dry-run": False, "fingerprint-only": False, "trust-whole": False}
    i = 0
    while i < len(argv):
        k = argv[i].lstrip("-")
        if k in ("anim", "dry-run", "fingerprint-only", "trust-whole"):
            opts[k] = True
            i += 1
        else:
            opts[k] = argv[i + 1]
            i += 2
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_render(int(opts["pct"]), int(opts["samples"]), opts["res"])
    setup_look()
    w = World()
    s = bpy.context.scene
    HITS = {int(round(h * FPS)) + 1 for h in shots.beats()["hit"]}   # the frames the drops' hits come on

    def on_frame(scene, depsgraph=None):
        """The scene's frame is the film's: set the world for it, and for each step of motion blur (EEVEE moves
        the frame a little before and after, and back); the same frame twice running, only once. A step before
        the cut that the frame is on is the cut's own frame: a cut is clean, no smear across two cameras and two
        clocks (but on a WHIP). A drop's hit that falls inside a shot (the shut, 3201) is kept as clean as a
        cut: its lens push would come on inside the shutter and smear the frame out from the middle."""
        f = scene.frame_current + scene.frame_subframe
        n = int(f + .5)   # the frame being made: the steps are a quarter frame either side of it
        if n not in WHIP:
            f = max(f, shots.cut_frame(n), n if n in HITS else 0)
        if w.last != f:
            w.last = f
            w.update(f)

    bpy.app.handlers.frame_change_pre.append(on_frame)

    def whole(path):
        """A frame is there when it is whole: a PNG ends on its IEND chunk (as render_shots.sh's ok())."""
        try:
            with open(path, "rb") as fh:
                fh.seek(-8, 2)
                return fh.read() == bytes.fromhex("49454e44ae426082")
        except OSError:
            return False

    lander = pngland.Lander(FP.write, FP.forget, say=print, digest=FP.png_digest)
    atexit.register(lander.wait, strict=False)   # (a run that stops on an error still lands the frames it has made)
    swept = set()

    def render(f, path, recorder=None):
        """Frame f to path, whole or not at all: Blender writes the PNG where it is told, so it goes to a hidden
        name beside it first and takes its own name only once it is written. A run that is killed (a timeout, a GPU
        reset, out of memory) leaves no half a frame that the next run would count as done. With a recorder, the
        frame's fingerprint, taken from the render's own steps, is written beside it once it is there.
        Blender writes it uncompressed (its compression only for that save, after the render and its fingerprint:
        the settings the fingerprint takes stay as they are), and pngland packs it and gives it its name behind
        the next frame's render, the same pixels as Blender's own compression 15."""
        folder = os.path.dirname(path)
        if folder not in swept:   # (the parts runs that were killed left there)
            swept.add(folder)
            pngland.sweep(folder)
        s.frame_set(f)
        # (its own hidden name per session: two renders of one frame at once must not take each other's)
        part = os.path.join(folder, "." + os.path.basename(path)[:-4] + f".{os.getpid()}.part.png")
        s.render.filepath = part
        if recorder:
            recorder.arm(f)
        try:
            bpy.ops.render.render()
        finally:
            if recorder:
                recorder.wait()   # (the hash behind the render ends with it, even when the render fails)
        fp = recorder.result() if recorder else None
        im = s.render.image_settings
        keep = im.compression
        im.compression = 0
        try:
            bpy.data.images["Render Result"].save_render(part, scene=s)
        finally:
            im.compression = keep
        # its name, its fingerprint (or none: not the one it replaced) and "Saved as" in the log (the render
        # scripts go on after the last frame named there), once it is packed
        lander.land(part, path, fp, recorder is not None)
        return fp

    if opts["save"]:
        f = int(opts["stills"].split(",")[0]) if opts["stills"] else 1
        s.frame_set(f)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, opts["save"]))
    for f in [int(v) for v in opts["check"].split(",") if v]:   # a test of the code without the GPU
        for sub in (-.25, .25, 0):
            s.frame_set(f + (sub < 0) * -1, subframe=sub % 1)
        print(f"check f{f}: ok", flush=True)
    for f in [int(v) for v in opts["stills"].split(",") if v]:
        render(f, os.path.join(HERE, "renders", f"{opts['prefix']}_{f:04d}.png"))
    if opts["anim"]:
        s.render.image_settings.file_format = "PNG"
        a, b, step = int(opts["start"]), int(opts["end"]), int(opts["step"])   # step: every nth, a preview;
        dry, adopt = opts["dry-run"], opts["fingerprint-only"]
        recorder = None if dry or adopt else FP.Recorder(s)
        frames = list(range(a, b + 1, step) if step > 0 else range(b, a - 1, step))  # below 0: from the end back
        todo, kept, took, same, missing = [], 0, 0, 0, 0
        for f in frames:
            path = os.path.join(HERE, "renders", opts["out"], f"f_{f:04d}.png")
            # made already (by an earlier run, or by another render of the same frames from the other end), and
            # from the same picture as now: passed over. Whole but without a fingerprint, or with another one: made
            # again (--fingerprint-only takes it as it is)
            have = whole(path)
            old = FP.read(path) if have else None
            if have and opts["trust-whole"]:
                continue
            if adopt:
                if not have:
                    missing += 1
                    print(f"No frame: '{path}'", flush=True)
                    continue
                fp = FP.frame(s, f)
                if fp:
                    FP.write(path, fp)
                    took += 1
                    same += fp == old
                print(f"{'Took' if fp else 'Cannot take'}: '{path}'{' (as it was)' if fp and fp == old else ''}",
                      flush=True)
                continue
            # (no frame or no fingerprint: it renders, so no need; a frame that changed: only up to the first step
            # that shows it)
            now = FP.frame(s, f, old) if old else None
            why = "no frame" if not have else "no fingerprint" if not old else "changed" if now != old else None
            if why is None:
                kept += 1
                print(f"Kept: '{path}'", flush=True)   # (a frame the render scripts go on after, as after Saved)
                continue
            todo.append(f)
            if dry:
                print(f"Would render: '{path}' ({why})", flush=True)
                continue
            fp = render(f, path, recorder)
            if now and now.whole and fp and fp != now:   # (the render's own steps and the frame set without it agree)
                print(f"fingerprint: frame {f} as rendered is not as it was taken before the render", flush=True)
        runs = []
        for f in sorted(todo):
            if runs and f == runs[-1][1] + abs(step):
                runs[-1][1] = f
            else:
                runs.append([f, f])
        spans = ", ".join(f"{x}-{y}" if x != y else f"{x}" for x, y in runs) or "none"
        if adopt:
            print(f"fingerprint-only: {took} of {len(frames)} frames taken ({same} as they were), "
                  f"{missing} without a frame", flush=True)
        else:
            lander.wait()
            print(f"{'dry run: ' if dry else ''}{len(todo)} of {len(frames)} frames "
                  f"{'would render' if dry else 'rendered'} ({kept} kept): {spans}", flush=True)
    lander.wait()


main()
