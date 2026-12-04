"""The films of QtPass's world, built and rendered in Blender: one engine (engine.py) and the world's parts
(canyon/, city/, planets/, stars/) at the top, and every film its own folder, films/<name>/ (shots.py, film.py,
days.py, cards.py, audio.py, finish.sh): "world" is QtPass, one world (the history film, 3840x1608), "party" is
QtPass 2.0, the party (everyone who made it, as the stars over that world, 4320x2160).

blender -b --factory-startup -P build_scene.py -- [--film world|party] [--stills 300,1100]
        (--film, or FILM=world|party in the environment; the party if neither)
        [--check 1,2600]   (set those frames, and the motion blur's steps round them, and render nothing)
        [--anim --start N --end M [--step 4]] [--pct 25] [--samples 16] [--out frames]
        (--out is under renders/<film>/, as are the stills; --step -1 goes from M back to N; --anim passes over a
        frame already whole in --out whose fingerprint, f_NNNN.fp beside it, is the frame's as the code makes it
        now: see fingerprint.py. No fingerprint, or another one: the frame renders, and its fingerprint is written)
        [--anim ... --dry-run]   (render nothing: list the frames that would render, and why)
        [--anim ... --fingerprint-only]   (render nothing: take the frames already whole as they are, and write
        their fingerprints; for frames made by this same code before there were fingerprints)
        [--anim ... --trust-whole]   (as before fingerprints: pass over every frame already whole)
        [--res 4320x2160]   (the frame at 100 %: the film's own (film.RES) unless given)

The camera follows the film's shots.py; CAM=x,y,z,tx,ty,tz,lens overrides it for
tests.
"""
import atexit
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
FILMS = sorted(d for d in os.listdir(os.path.join(HERE, "films")) if os.path.isfile(os.path.join(HERE, "films", d,
                                                                                                  "film.py")))


def _film():
    """The film asked for (--film, else FILM, else the party), before anything of a film is imported: its folder
    goes first on the path, so `shots`, `days` and `film` are its own (and clock.py's calendar is its)."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    name = argv[argv.index("--film") + 1] if "--film" in argv else os.environ.get("FILM") or "party"
    if name not in FILMS:
        sys.exit(f"no film {name!r}: one of {', '.join(FILMS)}")
    return name


FILM = _film()
sys.path[:0] = [os.path.join(HERE, "films", FILM), HERE]
import clock as C  # noqa: E402
import fingerprint as FP  # noqa: E402
import pngland  # noqa: E402
import shots  # noqa: E402
import film as F  # noqa: E402
import engine as E  # noqa: E402
from engine import Camera, Timeline  # noqa: E402,F401  (profile_render.py times them by these names)

FP.FILM = FILM
FPS, FRAMES = C.FPS, C.FRAMES
World = F.World


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"pct": 25, "stills": "", "anim": False, "samples": 16,
            "start": 1, "end": shots.FILM_FRAMES, "out": "frames", "save": "",
            "prefix": "still", "step": 1, "res": "", "check": "", "film": FILM,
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
    E.setup_render(int(opts["pct"]), int(opts["samples"]), opts["res"] or F.RES, F.MOTION_BLUR)
    F.setup_look(bpy.context.scene)
    w = World()
    s = bpy.context.scene

    def on_frame(scene, depsgraph=None):
        """The scene's frame is the film's: set the world for it, and for each step of motion blur (EEVEE moves
        the frame a little before and after, and back); the same frame twice running, only once. The time a step
        sets is the film's to say (film.frame_time: the party keeps its cuts clean)."""
        f = F.frame_time(scene.frame_current + scene.frame_subframe)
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
        os.makedirs(folder, exist_ok=True)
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
        render(f, os.path.join(HERE, "renders", FILM, f"{opts['prefix']}_{f:04d}.png"))
    if opts["anim"]:
        s.render.image_settings.file_format = "PNG"
        a, b, step = int(opts["start"]), int(opts["end"]), int(opts["step"])   # step: every nth, a preview;
        dry, adopt = opts["dry-run"], opts["fingerprint-only"]
        recorder = None if dry or adopt else FP.Recorder(s)
        frames = list(range(a, b + 1, step) if step > 0 else range(b, a - 1, step))  # below 0: from the end back
        todo, kept, took, same, missing = [], 0, 0, 0, 0
        for f in frames:
            path = os.path.join(HERE, "renders", FILM, opts["out"], f"f_{f:04d}.png")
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
