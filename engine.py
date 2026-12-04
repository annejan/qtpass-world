"""The engine both films are built on: what every film's World is made of besides its own sky and wiring
(films/<name>/film.py). The moon, the mist, the camera that follows the film's shots, the render settings, the
timeline that plays the world's keys at the world's frame, and the three parts of the world (canyon, city,
planets) where the film's shots.py stands them.

`shots` here is the film's own (films/<name>/shots.py): build_scene.py puts the film's folder on the path first."""
import math
import os

import bpy

import clock as C
import shots
from canyon import scene as canyon
from city import scene as city
from planets import scene as planets

FPS, FRAMES = C.FPS, C.FRAMES


def node(nt, kind, loc, **props):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in props.items():
        setattr(n, k, v)
    return n


# ---------------------------------------------------------------- the moon and the mist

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
    def __init__(self, clip_end):
        s = bpy.context.scene
        cd = bpy.data.cameras.new("Cam")
        cd.sensor_width = 36
        cd.clip_start = 0.02
        cd.clip_end = clip_end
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
        self.tgt.rotation_euler = (math.radians(shots.PLANETS_TILT) * v["roll"], 0, 0)
        cd.lens = v["lens"]
        cd.dof.use_dof = v["fstop"] > 0
        if v["fstop"] > 0:
            cd.dof.aperture_fstop = v["fstop"]
        bpy.context.scene.view_settings.exposure = v.get("exposure", 0.0)
        return v


# ---------------------------------------------------------------- render

def setup_render(pct, samples, res, blur):
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x, s.render.resolution_y = (int(v) for v in res.split("x"))   # the film's frame at 100 %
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
    # motion blur (blur: the film's own), as a film camera has it: the shutter open half the frame (180 degrees).
    # NOBLUR=1: off
    s.render.use_motion_blur = blur and os.environ.get("NOBLUR") != "1"
    s.render.motion_blur_shutter = 0.5
    vs = s.view_settings
    vs.view_transform = "AgX"
    for look in ("AgX - Punchy", "Punchy"):
        try:
            vs.look = look
            break
        except TypeError:
            pass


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



# ---------------------------------------------------------------- the world's parts

def world_parts(camera, shafts=False):
    """The canyon, the city and the planets, where the film's shots.py stands them (shafts: the searchlights carry
    lamps that light shafts in the mist, the party's; see city.scene.Searchlights)."""
    canyon_ = canyon.Canyon(scale=shots.CANYON_SCALE)
    city_ = city.City(shots.CITY_AT, shots.CITY_SCALE, shafts=shafts)
    planets_ = planets.Planets(camera.ob, shots.PLANETS_AT, (math.radians(shots.PLANETS_TILT), 0, 0),
                               shots.PLANETS_SCALE)
    return canyon_, city_, planets_


def keep_lights_off(planets_):
    """The moon and the canyon's lamps (every lamp but the sun's own) light the ground, not the sky: called last,
    once every lamp of the film is made."""
    keep_off = bpy.data.collections.new("Not the planets")
    keep_off.children.link(planets_.bodies)
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and ob.name != "Sunlight":
            ob.light_linking.receiver_collection = keep_off
    for c in keep_off.collection_children:
        c.light_linking.link_state = "EXCLUDE"
