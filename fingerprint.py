"""A frame's fingerprint: a hash of everything the frame shows, so a render can pass over a frame that is already
made from the same picture, and make again only the frames a change reaches.

It is taken in Blender after the scene is set to the frame, and to each step of its motion blur (EEVEE's shutter:
the same sub-frames, in the same order, as the render evaluates them), from the evaluated depsgraph: the camera;
every object instance that renders, with its matrix, its visibility, its geometry (every attribute, hashed with
numpy) or its curve or text, and its materials; the lights; the world; every node tree (each node's own settings,
each socket's value, the links, the groups inside), the images (the file, its size and time) and the fonts; the
modifiers and their inputs; the collections and their light linking; and the scene's render, colour, film and
compositor settings, and the Blender it runs in.

Doubt is a render: what it cannot hash cleanly (an object type it does not know, an attribute it cannot read, a
shutter that is not even) puts something in that never matches, so the frame is rendered every time.

The fingerprint is a line in f_NNNN.fp beside f_NNNN.png: VERSION, then the hash. A new VERSION makes every old
sidecar stale, so a change to what this hashes (or how) renders everything again.
"""
import hashlib
import math
import os
import threading

import bpy
import numpy as np

VERSION = "qtpass-fp-1"

# never what a frame shows: book-keeping, UI, and state that depends on what the session did before the frame
SKIP = frozenset((
    "rna_type", "bl_rna", "is_evaluated", "original", "session_uid", "users", "use_fake_user", "use_extra_user",
    "is_embedded_data", "is_missing", "is_runtime_data", "is_editmode", "tag", "is_library_indirect", "library",
    "library_weak_reference", "override_library", "preview", "asset_data", "name_full", "id_type", "is_override_data",
    "select", "select_head", "select_tail", "select_control_point", "select_left_handle", "select_right_handle",
    "show_expanded", "bl_icon", "bl_description", "animation_data", "grease_pencil", "depsgraph",
    "execution_time",    # (a geometry nodes modifier: how long it took)
))
# an image's: what depends on whether the session has loaded it yet (image_key holds the file, or the packed bytes)
IMAGE_SKIP = frozenset(("name", "filepath", "filepath_raw", "pixels", "bindcode", "has_data", "size", "depth",
                        "channels", "is_float", "is_dirty", "frame_duration", "render_slots", "packed_file",
                        "packed_files", "tiles", "is_multiview", "is_stereo_3d"))
STRUCT_DEPTH = 4         # how deep into a node's own structs (a colour ramp's elements, a curve's points)
_props = {}              # the properties hashed per RNA type: (identifier, kind)


def _prop_list(st, base=frozenset()):
    """The properties of a struct to hash, and how: once per RNA type (base: what to leave out besides SKIP, the
    same set every time for a type)."""
    rna = st.bl_rna
    key = (rna.identifier, len(base))
    got = _props.get(key)
    if got is None:
        got = []
        for p in rna.properties:
            k = p.identifier
            if k in SKIP or k in base:
                continue
            if p.type == "POINTER":
                kind = "id" if isinstance(p.fixed_type, bpy.types.ID) or issubclass(
                    getattr(bpy.types, p.fixed_type.identifier, object), bpy.types.ID) else "struct"
            elif p.type == "COLLECTION":
                kind = "coll"
            elif p.type == "ENUM" and p.is_enum_flag:
                kind = "flag"
            else:
                kind = "value"
            got.append((k, kind))
        _props[key] = got
    return got


_PRIM = (bool, int, float, str, type(None))


def plain(v):
    """A value as plain Python: numbers, strings, tuples (vectors, colours, matrices, arrays)."""
    if isinstance(v, _PRIM):
        return v
    if isinstance(v, bytes):
        return hashlib.blake2b(v, digest_size=16).hexdigest()
    if isinstance(v, bpy.types.ID):
        return ("ID", type(v).__name__, v.name)
    if isinstance(v, (set, frozenset)):
        return tuple(sorted(v))
    if hasattr(v, "to_dict"):        # an ID property group
        return plain(v.to_dict())
    if hasattr(v, "to_list"):        # an ID property array
        return tuple(v.to_list())
    if isinstance(v, dict):
        return tuple((k, plain(x)) for k, x in sorted(v.items()))
    try:
        t = tuple(v)
    except TypeError:
        return ("?", type(v).__name__, repr(v))
    if all(isinstance(x, _PRIM) for x in t):   # a vector, a colour, an array
        return t
    try:
        return tuple(plain(x) for x in t)
    except TypeError:
        return ("?", type(v).__name__, repr(v))


class Hasher:
    """One step's state: everything goes into one list of plain values, hashed at the end; the IDs met on the way
    (materials, node trees, images, fonts, textures) are hashed once each, after."""

    def __init__(self, dg):
        self.dg = dg
        self.out = []
        self.pending = {}        # pointer -> ID, to hash once
        self.done = set()
        self.meshes = {}         # geometry already hashed this step: pointer -> digest
        self.always = False      # something could not be hashed: the frame renders every time
        self.motion = False      # a step only for the motion blur: of a mesh or curves, only where its points are

    def put(self, *v):
        self.out.append(v)

    def doubt(self, why):
        if not self.always:
            print(f"fingerprint: cannot hash {why}: the frame will always render", flush=True)
        self.always = True
        self.put("doubt", why, os.urandom(16).hex())

    # ---------------------------------------------------------- references and generic structs
    def ref(self, v):
        """A reference to an ID: by what it is, not its name where the name depends on the session's history (an
        image loaded twice is image.001); the ID itself is hashed once, later."""
        if v is None:
            return None
        if isinstance(v, bpy.types.Image):
            self.queue(v)
            return ("image", self.image_key(v))
        if isinstance(v, bpy.types.VectorFont):
            return ("font", self.file_key(v.filepath, v.library))
        if isinstance(v, bpy.types.Object):
            ev = v.evaluated_get(self.dg) if not v.is_evaluated else v
            return ("object", v.name, plain(ev.matrix_world))
        if isinstance(v, (bpy.types.Material, bpy.types.NodeTree, bpy.types.Texture, bpy.types.World,
                          bpy.types.Light, bpy.types.Camera)):
            self.queue(v)
        if isinstance(v, bpy.types.Collection):
            return ("collection", v.name, tuple(sorted(o.name for o in v.all_objects)))
        return ("ID", type(v).__name__, v.name)

    def queue(self, idb):
        p = idb.as_pointer()
        if p not in self.done:
            self.pending[p] = idb

    def walk(self, st, depth=STRUCT_DEPTH, skip=()):
        """Every property of a struct: values as they are, IDs by reference, structs and collections inside to a
        depth."""
        out = self.out
        for k, kind in _prop_list(st):
            if k in skip:
                continue
            try:
                v = getattr(st, k)
            except Exception:
                out.append((k, "unreadable"))
                continue
            if kind == "value":
                out.append((k, v if isinstance(v, (bool, int, float, str, type(None))) else plain(v)))
            elif kind == "flag":
                out.append((k, tuple(sorted(v))))
            elif kind == "id":
                out.append((k, self.ref(v)))
            elif kind == "struct":
                if v is None:
                    out.append((k, None))
                elif isinstance(v, bpy.types.ID):
                    out.append((k, self.ref(v)))
                elif depth > 0:
                    out.append((k, "{"))
                    self.walk(v, depth - 1)
                    out.append("}")
            elif kind == "coll" and depth > 0:
                out.append((k, len(v), "["))
                for it in v:
                    if isinstance(it, bpy.types.ID):
                        out.append(self.ref(it))
                    else:
                        self.walk(it, depth - 1)
                out.append("]")
        self.custom(st)

    def custom(self, st):
        """Custom (ID) properties: a geometry nodes modifier's inputs, or what an Attribute node reads."""
        try:
            keys = st.keys()
        except Exception:
            return
        for k in keys:
            v = st[k]
            self.out.append(("prop", k, self.ref(v) if isinstance(v, bpy.types.ID) else plain(v)))

    # ---------------------------------------------------------- files
    @staticmethod
    def file_key(path, library=None):
        if not path or path.startswith("<"):
            return path
        p = os.path.normpath(bpy.path.abspath(path, library=library))
        try:
            st = os.stat(p)
            return (p, st.st_size, st.st_mtime_ns)
        except OSError:
            return (p, "missing")

    def image_key(self, im):
        if im.packed_file is not None:
            return ("packed", im.packed_file.size, hashlib.blake2b(bytes(im.packed_file.data),
                                                                   digest_size=16).hexdigest())
        if im.source in ("FILE", "SEQUENCE", "MOVIE", "TILED"):
            return (im.source, self.file_key(im.filepath_raw or im.filepath, im.library))
        return (im.source, im.name)

    def image(self, im):
        self.put("image", self.image_key(im))
        self.walk(im, 2, skip=IMAGE_SKIP)
        if im.is_dirty or im.source == "GENERATED":
            # pixels set in memory: what the file holds is not what shows
            try:
                px = np.empty(len(im.pixels), np.float32)
                im.pixels.foreach_get(px)
                self.put("pixels", hashlib.blake2b(px.tobytes(), digest_size=16).hexdigest())
            except Exception:
                self.doubt(f"image {im.name}")

    # ---------------------------------------------------------- node trees
    def tree(self, nt):
        out = self.out
        out.append(("tree", nt.bl_idname, len(nt.nodes), len(nt.links)))
        for n in nt.nodes:
            out.append(("node", n.bl_idname, n.name, n.mute))
            for k, kind in _prop_list(n, _NODE_BASE):
                v = getattr(n, k, None)
                if kind == "value":
                    out.append((k, plain(v)))
                elif kind == "flag":
                    out.append((k, tuple(sorted(v))))
                elif kind == "id" or isinstance(v, bpy.types.ID):
                    out.append((k, self.ref(v)))
                elif kind == "struct" and v is not None:
                    out.append((k, "{"))
                    self.walk(v, STRUCT_DEPTH)
                    out.append("}")
                elif kind == "coll":
                    out.append((k, len(v), "["))
                    for it in v:
                        if isinstance(it, bpy.types.ID):
                            out.append(self.ref(it))
                        else:
                            self.walk(it, STRUCT_DEPTH)
                    out.append("]")
            for side, socks in (("in", n.inputs), ("out", n.outputs)):
                for i, sk in enumerate(socks):
                    dv = getattr(sk, "default_value", None)
                    if isinstance(dv, bpy.types.ID):
                        dv = self.ref(dv)
                    elif not isinstance(dv, (bool, int, float, str, type(None))):
                        dv = plain(dv)
                    out.append((side, i, sk.identifier, sk.enabled, dv))
        for lk in nt.links:
            out.append(("link", lk.from_node.name, lk.from_socket.identifier, lk.to_node.name,
                        lk.to_socket.identifier, lk.is_muted, lk.is_valid))
        try:
            for it in nt.interface.items_tree:
                out.append(("io", it.item_type, it.name, getattr(it, "in_out", None),
                            getattr(it, "socket_type", None), plain(getattr(it, "default_value", None))))
        except AttributeError:
            pass

    # ---------------------------------------------------------- geometry
    def attributes(self, attrs, owner):
        out = []
        for a in attrs:
            spec = _ATTR.get(a.data_type)
            n = len(a.data)
            if spec is None:
                try:
                    vals = tuple(plain(getattr(e, "value")) for e in a.data)
                    out.append((a.name, a.domain, a.data_type, n, hash_bytes(repr(vals).encode())))
                except Exception:
                    self.doubt(f"attribute {a.name} ({a.data_type}) of {owner}")
                continue
            prop, comps, dt = spec
            buf = np.empty(n * comps, dt)
            try:
                a.data.foreach_get(prop, buf)
            except Exception:
                try:
                    buf = np.array([plain(getattr(e, prop)) for e in a.data], dt).ravel()
                except Exception:
                    self.doubt(f"attribute {a.name} ({a.data_type}) of {owner}")
                    continue
            out.append((a.name, a.domain, a.data_type, n, hash_bytes(buf.tobytes())))
        return out

    def arrays(self, attrs, owner):
        """Every attribute's values, by domain: {domain: [(name, data type, array (elements, ...))]}."""
        got = {}
        for a in attrs:
            spec = _ATTR.get(a.data_type)
            n = len(a.data)
            if spec is None:
                try:
                    vals = repr(tuple(plain(getattr(e, "value")) for e in a.data)).encode()
                    buf = np.frombuffer(hashlib.blake2b(vals, digest_size=16).digest(), np.uint8)
                    got.setdefault("WHOLE", []).append((a.name, a.data_type, buf))
                except Exception:
                    self.doubt(f"attribute {a.name} ({a.data_type}) of {owner}")
                continue
            prop, comps, dt = spec
            buf = np.empty(n * comps, dt)
            try:
                a.data.foreach_get(prop, buf)
            except Exception:
                try:
                    buf = np.array([plain(getattr(e, prop)) for e in a.data], dt).ravel()
                except Exception:
                    self.doubt(f"attribute {a.name} ({a.data_type}) of {owner}")
                    continue
            got.setdefault(a.domain, []).append((a.name, a.data_type, buf.reshape(n, -1) if n else buf))
        return got

    def mesh(self, me, plain_data=False):
        """A mesh's geometry: its points in order (the faces refer to them by number), and its faces (each with
        its corners in order, from the first) and edges as sets, not in the order the mesh keeps them: the planets'
        spheres (bmesh create_uvsphere) come out with the same faces in another order in every session, and
        EEVEE's picture of an opaque surface does not follow that order. A mesh with a blended material is drawn
        face by face in that order, so for one the order is hashed as it is. Custom normals are stored against that
        order too: a mesh straight from its data (plain_data: no modifiers) that says what its custom normals were
        set from (custom_normals_from, as planets/liquid.py marks it) is hashed by that instead."""
        p = me.as_pointer()
        d = self.meshes.get(p)
        if d is None and self.motion:   # (velocity.cc: a deforming mesh's motion is its points', point by point)
            pos = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", pos)
            d = self.meshes[p] = hash_bytes(pos.tobytes())
        if d is None:
            sub = Hasher(self.dg)
            sub.put("mesh", len(me.vertices), len(me.edges), len(me.loops), len(me.polygons))
            blended = any(m is not None and m.surface_render_method == "BLENDED" for m in me.materials)
            arrays = self.arrays(me.attributes, me.name)
            if plain_data and "custom_normals_from" in me.keys() and not blended:
                arrays["CORNER"] = [a for a in arrays.get("CORNER", ()) if a[0] != "custom_normal"]
                sub.put("custom normals from", me["custom_normals_from"])
            if blended:
                for dom in sorted(arrays):
                    for name, kind, buf in arrays[dom]:
                        sub.put(name, dom, kind, len(buf), hash_bytes(buf.tobytes()))
                for coll, prop, comps in ((me.loops, "vertex_index", 1), (me.polygons, "loop_start", 1),
                                          (me.edges, "vertices", 2)):
                    buf = np.empty(len(coll) * comps, np.int32)
                    coll.foreach_get(prop, buf)
                    sub.put(prop, hash_bytes(buf.tobytes()))
            else:
                for dom in ("POINT", "WHOLE"):
                    for name, kind, buf in arrays.get(dom, ()):
                        sub.put(name, dom, kind, len(buf), hash_bytes(buf.tobytes()))
                sub.put("edges", unordered_edges(me, arrays.get("EDGE", ())))
                sub.put("faces", unordered_faces(me, arrays.get("FACE", ()), arrays.get("CORNER", ())))
                sub.put("names", tuple((dom, name, kind) for dom in sorted(arrays) for name, kind, _ in arrays[dom]))
            sub.walk(me, 0)   # its own settings (the texture space that Generated coordinates follow)
            sub.put("materials", tuple(self.ref(m) for m in me.materials))
            if sub.always:
                self.doubt(f"mesh {me.name}")
            d = sub.digest()
            self.meshes[p] = d
        self.put("geometry", d)
        for m in me.materials:
            if m is not None:
                self.queue(m)

    def curves(self, cv):
        p = cv.as_pointer()
        d = self.meshes.get(p)
        if d is None and self.motion:
            pos = np.empty(len(cv.points) * 3, np.float32)
            if len(cv.points):
                cv.position_data.foreach_get("vector", pos)
            d = self.meshes[p] = hash_bytes(pos.tobytes())
        if d is None:
            sub = Hasher(self.dg)
            sub.put("curves", len(cv.points), len(cv.curves))
            sub.out.extend(self.attributes(cv.attributes, cv.name))
            if len(cv.curves):   # (no curves: no offsets to read)
                buf = np.empty(len(cv.curve_offset_data), np.int32)
                cv.curve_offset_data.foreach_get("value", buf)
                sub.put("offsets", hash_bytes(buf.tobytes()))
            sub.walk(cv, 0)
            sub.put("materials", tuple(self.ref(m) for m in cv.materials))
            if sub.always:
                self.doubt(f"curves {cv.name}")
            d = sub.digest()
            self.meshes[p] = d
        self.put("geometry", d)
        for m in cv.materials:
            if m is not None:
                self.queue(m)

    def data(self, ob):
        """What the object is made of, by its type."""
        d = ob.data
        t = ob.type
        if t == "MESH":
            self.mesh(d, plain_data=not ob.modifiers)
        elif t == "CURVES":
            self.curves(d)
        elif t == "POINTCLOUD":
            self.put("points", len(d.points))
            self.out.extend(self.attributes(d.attributes, d.name))
            self.put("materials", tuple(self.ref(m) for m in d.materials))
        elif t in ("CURVE", "SURFACE", "FONT", "META"):
            # a curve's points or a text's body, font, size, alignment and boxes, and their materials
            p = d.as_pointer()
            dd = self.meshes.get(p)
            if dd is None:
                sub = Hasher(self.dg)
                sub.walk(d, 3)
                for m in d.materials:
                    if m is not None:
                        sub.put("material", sub.ref(m))
                if sub.always:
                    self.doubt(f"curve {d.name}")
                dd = sub.digest()
                self.meshes[p] = dd
                for m in d.materials:
                    if m is not None:
                        self.queue(m)
            self.put("curve", dd)
        elif t in ("LIGHT", "CAMERA", "LIGHT_PROBE"):
            self.walk(d, 3, skip=("node_tree",))
            if getattr(d, "node_tree", None) is not None:
                self.queue(d.node_tree)
        elif t in ("EMPTY", "ARMATURE", "LATTICE", "SPEAKER"):
            pass   # nothing of its own renders (an empty's instances come as instances)
        else:
            self.doubt(f"object {ob.name} of type {t}")

    # ---------------------------------------------------------- the step
    def step(self, scene, shaded=True):
        """The state at one step of the shutter. shaded: the step EEVEE shades (the frame itself); at the others
        it only syncs where things are, for the motion blur (eevee velocity.cc: the camera, every object's matrix,
        and the points of what deforms), so there only those are hashed (with each object's own settings), not the
        materials, the lights' and the world's settings, the images or the scene's settings."""
        dg = self.dg
        put = self.put
        self.motion = not shaded
        put("step", scene.frame_current, scene.frame_subframe, shaded)
        if shaded:
            self.settings(scene)
        # the camera
        cam = scene.camera
        if cam is not None:
            ev = cam.evaluated_get(dg)
            put("camera", cam.name, plain(ev.matrix_world))
            self.walk(ev.data, 3)
        self.instances()
        if shaded:
            self.ids()

    def settings(self, scene):
        """The scene's settings: the render, EEVEE, colour management, the film, the view layer, the
        collections, the compositor."""
        put = self.put
        put("render")
        self.walk(scene.render, 4, skip=("filepath",))
        put("eevee")
        self.walk(scene.eevee, 3)
        put("view")
        self.walk(scene.view_settings, 4)
        self.walk(scene.display_settings, 2)
        self.walk(scene.sequencer_colorspace_settings, 2)
        put("scene", scene.frame_current, scene.frame_subframe, self.ref(scene.world), self.ref(scene.camera),
            plain(scene.unit_settings.scale_length))
        vl = self.dg.view_layer   # (the same as bpy.context.view_layer; no context in a thread)
        put("view layer", vl.name)
        self.walk(vl, 2, skip=("objects", "active_layer_collection", "layer_collection"))

        def layers(lc):
            put("lc", lc.name, lc.exclude, lc.holdout, lc.indirect_only, lc.hide_viewport)
            for c in lc.children:
                layers(c)
        layers(vl.layer_collection)
        for c in bpy.data.collections:
            # (as sets: the order objects are linked in is not the same in every session, and nothing shows it)
            links = getattr(c, "collection_objects", None)
            kids = getattr(c, "collection_children", None)
            put("collection", c.name, c.hide_render,
                tuple(sorted(zip((o.name for o in c.objects),
                                 (x.light_linking.link_state for x in links) if links is not None
                                 else [None] * len(c.objects)))),
                tuple(sorted(zip((k.name for k in c.children),
                                 (x.light_linking.link_state for x in kids) if kids is not None
                                 else [None] * len(c.children)))))
        comp = getattr(scene, "compositing_node_group", None)
        if comp is not None:
            put("compositor", comp.name)
            self.queue(comp)
        if getattr(scene, "node_tree", None) is not None:   # (before 5.0, the compositor's tree)
            self.queue(scene.node_tree)

    def instances(self):
        """Every object instance that renders: where it is, how it shows, what it is made of."""
        dg = self.dg
        put = self.put
        seen_obs = {}
        entries = []
        for inst in dg.object_instances:
            ob = inst.object
            if not inst.is_instance and ob.hide_render:
                entries.append(((ob.name, "", ()), ("hidden", ob.name)))
                continue
            pid = tuple(inst.persistent_id) if inst.is_instance else ()
            key = (ob.name, inst.parent.name if inst.parent else "", pid)
            e = [ob.name, ob.type, inst.is_instance, pid, inst.random_id if inst.is_instance else 0,
                 inst.show_self, inst.show_particles, plain(inst.matrix_world),
                 inst.parent.name if inst.parent else None]
            p = ob.as_pointer()
            od = seen_obs.get(p)
            if od is None:
                sub = Hasher(dg)
                sub.done, sub.pending = self.done, self.pending
                sub.walk(ob, 1, skip=_OBJECT_SKIP)
                sub.put("slots", tuple((s.link, sub.ref(s.material)) for s in ob.material_slots))
                for mod in getattr(ob, "modifiers", ()):
                    sub.put("modifier", mod.type, mod.name)
                    sub.walk(mod, 2)
                if ob.data is not None:
                    sub.put("data", type(ob.data).__name__)
                    sub.meshes, sub.motion = self.meshes, self.motion
                    sub.data(ob)
                if sub.always:
                    self.always = True
                od = sub.digest()
                seen_obs[p] = od
                for s in ob.material_slots:
                    if s.material is not None:
                        self.queue(s.material)
            e.append(od)
            entries.append((key, tuple(e)))
        entries.sort(key=lambda kv: kv[0])
        put("instances", len(entries))
        self.out.extend(e for _, e in entries)

    def ids(self):
        """Every ID met on the way (materials, node trees, images, textures, the world), once each, in the order of
        their names (not the order met: the depsgraph's order of objects is not the same in every session)."""
        blocks = []
        out = self.out
        while self.pending:
            p, idb = self.pending.popitem()
            if p in self.done:
                continue
            self.done.add(p)
            self.out = []
            self.one_id(idb)
            key = ("image", self.image_key(idb)) if isinstance(idb, bpy.types.Image) else (type(idb).__name__,
                                                                                          idb.name)
            blocks.append((repr(key), hash_bytes(repr(self.out).encode())))
        self.out = out
        out.extend(sorted(set(blocks)))

    def one_id(self, idb):
        put = self.put
        if isinstance(idb, bpy.types.NodeTree):
            put("ntree", idb.name)
            self.tree(idb)
        elif isinstance(idb, bpy.types.Image):
            self.image(idb)
        elif isinstance(idb, (bpy.types.Material, bpy.types.World, bpy.types.Light)):
            put(type(idb).__name__, idb.name)
            self.walk(idb, 2, skip=("node_tree", "texture_paint_images", "texture_paint_slots"))
            if getattr(idb, "node_tree", None) is not None:
                self.tree(idb.node_tree)
        elif isinstance(idb, bpy.types.Texture):
            put("texture", idb.name)
            self.walk(idb, 3, skip=("node_tree",))
        else:
            put("id", type(idb).__name__, idb.name)
            self.walk(idb, 1)

    def digest(self):
        return hash_bytes(repr(self.out).encode())


_NODE_BASE = frozenset(p.identifier for p in bpy.types.Node.bl_rna.properties) | {"inputs", "outputs",
                                                                                   "internal_links"}
# the object's own settings that are hashed elsewhere or never show
_OBJECT_SKIP = frozenset(("modifiers", "constraints", "material_slots", "vertex_groups", "shape_key", "children",
                          "children_recursive", "users_collection", "users_scene", "lineart", "shader_effects",
                          "grease_pencil_modifiers", "image_user", "particle_systems", "data", "active_material",
                          "active_shape_key", "parent", "parent_bone", "track_axis", "matrix_parent_inverse",
                          "matrix_basis", "matrix_local", "location", "rotation_euler", "rotation_quaternion",
                          "rotation_axis_angle", "scale", "delta_location", "delta_rotation_euler",
                          "delta_rotation_quaternion", "delta_scale", "matrix_world", "proxy", "proxy_collection",
                          "pose_library", "display_bounds_type", "mode", "bound_box", "field",
                          "collision", "rigid_body", "rigid_body_constraint", "soft_body", "motion_path", "pose", "empty_display_size",
                          "empty_display_type", "show_name", "show_axis", "show_texture_space", "show_wire",
                          "show_all_edges", "show_in_front", "show_bounds", "hide_select", "hide_viewport",
                          "active_material_index"))
# an attribute's data: its RNA property, components per element, and numpy type
_ATTR = {
    "FLOAT": ("value", 1, np.float32), "INT": ("value", 1, np.int32), "FLOAT_VECTOR": ("vector", 3, np.float32),
    "FLOAT_COLOR": ("color", 4, np.float32), "BYTE_COLOR": ("color", 4, np.float32),
    "BOOLEAN": ("value", 1, np.bool_), "FLOAT2": ("vector", 2, np.float32), "INT8": ("value", 1, np.int32),
    "INT16_2D": ("value", 2, np.int32), "INT32_2D": ("value", 2, np.int32), "QUATERNION": ("value", 4, np.float32),
    "FLOAT4X4": ("value", 16, np.float32),
}


def hash_bytes(b):
    return hashlib.blake2b(b, digest_size=16).hexdigest()


_M1, _M2 = np.uint64(0xbf58476d1ce4e5b9), np.uint64(0x94d049bb133111eb)
_GOLD = np.uint64(0x9e3779b97f4a7c15)


def _mix(z):
    """splitmix64's finisher, on a uint64 array (it wraps, as it should)."""
    z = (z ^ (z >> np.uint64(30))) * _M1
    z = (z ^ (z >> np.uint64(27))) * _M2
    return z ^ (z >> np.uint64(31))


def _rows(n, arrays):
    """One 64-bit hash per element of a domain, from all its values (each array: n rows)."""
    h = np.full(n, _GOLD, np.uint64)
    if n == 0:
        return h
    parts = [np.ascontiguousarray(a).reshape(n, -1).view(np.uint8) for a in arrays if len(a) == n]
    if not parts:
        return h
    raw = np.concatenate(parts, axis=1)
    pad = (-raw.shape[1]) % 8
    if pad:
        raw = np.concatenate([raw, np.zeros((n, pad), np.uint8)], axis=1)
    words = raw.view(np.uint64)
    with np.errstate(over="ignore"):
        for j in range(words.shape[1]):
            h = _mix(h ^ (words[:, j] + _GOLD * np.uint64(j + 1)))
    return h


def unordered_edges(me, edge_arrays):
    """A mesh's edges as a set: each by its two points (either way round) and its own attributes."""
    n = len(me.edges)
    ev = np.empty(n * 2, np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = np.sort(ev.reshape(n, 2), axis=1)
    own = [buf for name, _, buf in edge_arrays if name != ".edge_verts"]
    return hash_bytes(np.sort(_rows(n, [ev] + own)).tobytes())


def unordered_faces(me, face_arrays, corner_arrays):
    """A mesh's faces as a set: each by its corners in order from its first (its points, and every attribute of a
    corner but the number of its edge, which follows the order of the edges) and its own attributes."""
    nf, nc = len(me.polygons), len(me.loops)
    if nf == 0:
        return hash_bytes(b"")
    start = np.empty(nf, np.int32)
    me.polygons.foreach_get("loop_start", start)
    total = np.empty(nf, np.int32)
    me.polygons.foreach_get("loop_total", total)
    cv = np.empty(nc, np.int32)
    me.loops.foreach_get("vertex_index", cv)
    own = [buf for name, _, buf in corner_arrays if name not in (".corner_edge", ".corner_vert")]
    corner = _rows(nc, [cv] + own)
    # face by face, its corners (the run loop_start .. loop_start + loop_total) and each one's place in it, so a
    # face's hash follows the order of its corners but not where the face is in the mesh
    begin = np.cumsum(total) - total
    place = np.arange(int(total.sum()), dtype=np.int64) - np.repeat(begin, total)
    idx = np.repeat(start, total) + place
    with np.errstate(over="ignore"):
        v = _mix(corner[idx] ^ (place.astype(np.uint64) * _GOLD + np.uint64(1)))
        face = np.add.reduceat(v, begin)
        face = _mix(face ^ _rows(nf, [buf for _, _, buf in face_arrays] + [total]))
    return hash_bytes(np.sort(face).tobytes())


def shutter_steps(scene):
    """The sub-frames the render evaluates, as (offset from the frame, shaded), in its order. EEVEE (eevee
    motion_blur.cc) takes 2n + 1 times over the shutter (n: motion_blur_steps), spread by the shutter curve and
    placed by its position (start, centre, end): it syncs the first and the third for their motion, then sets the
    second and shades it, and each further step the next two the same way. Without motion blur: the frame alone.
    None: a shutter curve that is not flat, whose times this does not work out (every frame renders)."""
    r = scene.render
    if not r.use_motion_blur:
        return [(0.0, True)]
    pts = [tuple(p.location) for p in r.motion_blur_shutter_curve.curves[0].points]
    if len({round(y, 6) for _, y in pts}) != 1:
        return None
    n = max(1, getattr(scene.eevee, "motion_blur_steps", 1))
    centre = {"START": 0.0, "CENTER": .5, "END": 1.0}[r.motion_blur_position]
    times = [(i / (2 * n) - centre) * r.motion_blur_shutter for i in range(2 * n + 1)]
    order = [0, 2, 1]
    for k in range(1, n):
        order += [2 * k + 2, 2 * k + 1]
    return [(times[i], i % 2 == 1) for i in order]


def _combine(f, steps, digests):
    h = hashlib.blake2b(digest_size=16)
    h.update(repr((VERSION, bpy.app.version_string, bpy.app.build_hash, bpy.app.build_commit_date, f)).encode())
    for (off, shaded), d in zip(steps, digests):
        h.update(repr((off, shaded, d)).encode())
    return f"{VERSION} {h.hexdigest()}"


def _hash(dg, scene, shaded):
    hs = Hasher(dg)
    hs.step(scene, shaded)
    return hs.digest()


def _step(scene, shaded):
    return _hash(bpy.context.evaluated_depsgraph_get(), scene, shaded)


def frame(scene, f):
    """Frame f's fingerprint, without rendering it: the scene is set to the frame (as the render sets it first),
    then to each step of the shutter, and the evaluated state hashed at each. The scene is left at the frame. None:
    a frame that renders every time (a shutter this does not follow)."""
    steps = shutter_steps(scene)
    if steps is None:
        print("fingerprint: the shutter curve is not flat: every frame renders", flush=True)
        return None
    scene.frame_set(f)
    digests = []
    for off, shaded in steps:
        t = f + off
        fr = math.floor(t)
        scene.frame_set(fr, subframe=t - fr)
        digests.append(_step(scene, shaded))
    if steps[-1][0] != 0.0:
        scene.frame_set(f)
    return _combine(f, steps, digests)


class Recorder:
    """The fingerprint of a frame as it renders, from the render's own steps (no extra evaluation of the frame):
    after the render sets the scene to each step of the shutter (frame_change_post), the same state is hashed as
    frame() hashes, from the same depsgraph. If the render does not step through the shutter as shutter_steps()
    says, there is no fingerprint (and the frame renders again next time).
    The last step, the shaded one (the frame itself, and the dearest to hash: the materials, node trees and
    settings), is hashed behind the render, in a thread of its own: the depsgraph is evaluated for it here (in
    Blender's own thread), and from then on nothing sets the scene or its data until the render is over (EEVEE syncs
    and samples from the render's own depsgraph, and Blender lets go of Python while it does), so the thread only
    reads what stays as it is, while the GPU works, instead of holding the GPU up before it. result() waits for it.
    behind=False (FP_BEHIND=0): hashed at the step, as the others."""

    def __init__(self, scene, behind=None):
        self.scene = scene
        self.f = None
        self.behind = behind if behind is not None else os.environ.get("FP_BEHIND", "1") != "0"
        self.thread = None
        bpy.app.handlers.frame_change_post.append(self)

    def arm(self, f):
        self.f, self.steps, self.seen, self.got, self.error = f, shutter_steps(self.scene), [], [], None

    def __call__(self, scene, depsgraph=None):
        if self.f is None or self.steps is None or self.error:
            return
        t = scene.frame_current + scene.frame_subframe
        self.seen.append(t)
        k = len(self.got)
        if k < len(self.steps) and abs(t - (self.f + self.steps[k][0])) < 1e-6:
            try:
                if self.behind and k == len(self.steps) - 1:
                    self.got.append(None)
                    self.thread = threading.Thread(target=self._behind, daemon=True,
                                                   args=(bpy.context.evaluated_depsgraph_get(), scene,
                                                         self.steps[k][1], k))
                    self.thread.start()
                else:
                    self.got.append(_step(scene, self.steps[k][1]))
            except Exception as e:   # (an error in a handler does not stop the render: no fingerprint)
                import traceback
                traceback.print_exc()
                self.error = repr(e)
        elif k < len(self.steps):
            self.got = []            # (the render's first setting of the frame, before the shutter's steps)
        elif abs(t - self.f) > 1e-6:
            self.error = "a step after the shutter's last"

    def _behind(self, dg, scene, shaded, k):
        try:
            self.got[k] = _hash(dg, scene, shaded)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.error = repr(e)

    def wait(self):
        """The hash behind the render, done (before anything sets the scene again)."""
        if self.thread is not None:
            self.thread.join()
            self.thread = None

    def result(self):
        """The fingerprint of the frame just rendered, or None."""
        self.wait()
        f, self.f = self.f, None
        if self.steps is None:
            return None
        if self.error or len(self.got) != len(self.steps) or None in self.got:
            print(f"fingerprint: the render of frame {f} did not step as expected ({self.error or 'steps'}: "
                  f"{self.seen}): no fingerprint", flush=True)
            return None
        return _combine(f, self.steps, self.got)


def sidecar(png):
    return png[:-4] + ".fp"


def read(png):
    try:
        with open(sidecar(png)) as fh:
            return fh.read().strip()
    except OSError:
        return None


def write(png, fp):
    """Beside the frame, whole or not at all: a hidden name first, then its own (two runs into one folder)."""
    path = sidecar(png)
    part = os.path.join(os.path.dirname(path), "." + os.path.basename(path) + f".{os.getpid()}.part")
    with open(part, "w") as fh:
        fh.write(fp + "\n")
    os.replace(part, path)


def forget(png):
    try:
        os.remove(sidecar(png))
    except OSError:
        pass
