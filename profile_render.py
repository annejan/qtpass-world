"""Where the time of a frame goes, without touching build_scene.py: run build_scene.py's own code (its source but
the last line, main()) with timers round the parts of World.update and the fingerprint's hasher, Blender's render
handlers and stats (sync, samples, compositing, saving) logged with the wall clock, and the GPU's busy percent
sampled every quarter second beside it. It renders: through the lock, and into a scratch folder.
  renders/blender1.sh -b --factory-startup --python-exit-code 1 -P profile_render.py -- \\
      --film party --pct 50 --samples 48 --anim --start 2801 --end 2806 --out eff_profile/party
(the party's: it times the stars too) PROFILE_OUT=renders/party/eff_profile/party (the default:
renders/<film>/<out>): <prefix>_events.json and <prefix>_gpu.txt
(seconds, busy %, load average), and a table per frame on stdout, in seconds:
  pre_set    render()'s frame_set(f) before the render (World.update at f, and the depsgraph)
  set_f      the render's own setting of f (the depsgraph only: the world is at f already)
  stepN      the shutter's steps (f-.25, f+.25, f): World.update and the depsgraph
  fpN        the fingerprint's hash of each step (Recorder; the third, shaded, is the dear one)
  sync       from the last hash to EEVEE's first sample (sync, shaders, the first sample)
  samples    sample 1 to 48 (the GPU at work)
  comp       the compositor (setup_look; on the CPU)
  rest       saving the PNG, the os.replace, the fingerprint's sidecar, the print"""
import functools
import gc
import glob
import json
import os
import subprocess
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
EV = []   # (wall time, kind, name, seconds)


def ev(kind, name, dur=0.0):
    EV.append((time.time(), kind, name, dur))


def timed(obj, attr, label):
    fn = getattr(obj, attr)

    @functools.wraps(fn)
    def w(*a, **k):
        t = time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            ev("call", label, time.perf_counter() - t)
    setattr(obj, attr, w)


_gc = {}


def on_gc(phase, info):
    if phase == "start":
        _gc["t"] = time.perf_counter()
    elif "t" in _gc:
        ev("call", f"gc.gen{info['generation']}", time.perf_counter() - _gc["t"])


gc.callbacks.append(on_gc)
for h in ("render_init", "render_pre", "render_post", "render_write", "render_complete", "render_cancel",
          "frame_change_pre", "frame_change_post"):
    def mk(h):
        @bpy.app.handlers.persistent   # (main() reads the factory settings: plain handlers would go)
        def cb(scene, *a):
            ev("h", h + (f" {scene.frame_current}+{scene.frame_subframe:.3f}" if h.startswith("frame") else ""))
        return cb
    getattr(bpy.app.handlers, h).append(mk(h))


@bpy.app.handlers.persistent
def on_stats(st, *a):
    ev("stats", str(st))


bpy.app.handlers.render_stats.append(on_stats)

path = os.path.join(HERE, "build_scene.py")
src = open(path).read().rstrip()
assert src.endswith("main()"), "build_scene.py no longer ends on main()"
ns = {"__name__": "build_scene", "__file__": path}
exec(compile(src[:-len("main()")], path, "exec"), ns)

import fingerprint as FP  # noqa: E402
import shots  # noqa: E402
from canyon import scene as canyon  # noqa: E402
from city import scene as city  # noqa: E402
from planets import scene as planets  # noqa: E402
from stars import padlock, party, screen  # noqa: E402
from stars import sky  # noqa: E402

PARTS = [(ns["World"], "update", "World.update"), (ns["Camera"], "set", "camera"), (ns["Timeline"], "set", "timeline"),
         (canyon.Canyon, "update", "canyon"), (city.City, "update", "city"), (planets.Planets, "update", "planets"),
         (sky.Sky, "update", "sky"), (sky.Sky, "update_machines", "sky.machines"),
         (sky.Sky, "update_donors", "sky.donors"), (sky.Sky, "update_distros", "sky.distros"),
         (sky.Sky, "update_asked", "sky.asked"), (sky.Sky, "update_lasers", "sky.lasers"),
         (screen.Screen, "update", "screen"), (padlock.Finale, "update", "padlock"), (party.Party, "update", "party"),
         (FP, "_step", "fp.hash"), (FP, "frame", "fp.frame"), (FP, "write", "fp.write")]
for obj, attr, label in PARTS:
    timed(obj, attr, label)
_print = print


def saved(*a, **k):   # (build_scene's "Saved as:" line closes a frame)
    if a and isinstance(a[0], str) and a[0].startswith("Saved as"):
        ev("saved", a[0])
    return _print(*a, **k)


ns["print"] = saved
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out = argv[argv.index("--out") + 1] if "--out" in argv else "frames"
prefix = os.environ.get("PROFILE_OUT", os.path.join(HERE, "renders", ns["FILM"], out))
os.makedirs(os.path.dirname(prefix) or ".", exist_ok=True)
busy = (glob.glob("/sys/class/drm/card*/device/gpu_busy_percent") or ["/dev/null"])[0]
sampler = subprocess.Popen(["sh", "-c", f'while :; do echo "$(date +%s.%N) $(cat {busy}) '
                            f'$(cut -d" " -f1 /proc/loadavg)"; sleep .25; done'],
                           stdout=open(prefix + "_gpu.txt", "w"))
try:
    ns["main"]()
finally:
    sampler.kill()
    with open(prefix + "_events.json", "w") as fh:
        json.dump(EV, fh)


def table():
    gpu = []
    for line in open(prefix + "_gpu.txt"):
        v = line.split()
        if len(v) >= 2 and v[1].isdigit():
            gpu.append((float(v[0]), int(v[1])))
    ends = [e[0] for e in EV if e[1] == "saved"]
    cols = ["pre_set", "set_f", "step1", "fp1", "step2", "fp2", "step3", "fp3", "sync", "samples", "comp", "rest"]
    _print("profile:  " + " ".join(f"{c:>7}" for c in cols) + "   period  not-GPU  GPU<10%")
    parts = {}
    for i in range(1, len(ends)):
        a, b = ends[i - 1], ends[i]
        seg = [e for e in EV if a < e[0] <= b]
        hs = [(e[0], e[2]) for e in seg if e[1] in ("h", "stats")]
        at = lambda p, k=0: [t for t, n in hs if n.startswith(p)][k]   # noqa: E731
        pre, post = [t for t, n in hs if n.startswith("frame_change_pre")], \
            [t for t, n in hs if n.startswith("frame_change_post")]
        fp = [e[3] for e in seg if e[1] == "call" and e[2] == "fp.hash"] or [0.0, 0.0, 0.0]
        try:
            s1, s48, comp, done, init = (at("Rendering 1 /"), at("Rendering 48"), at("Compositing"),
                                         at("render_complete"), at("render_init"))
            row = [init - a, post[1] - pre[1], post[2] - pre[2], pre[3] - post[2], post[3] - pre[3],
                   pre[4] - post[3], post[4] - pre[4], fp[-1], s1 - post[4] - fp[-1], s48 - s1, done - comp,
                   b - done + comp - s48]
        except IndexError:   # (no motion blur, other sample counts: the period only)
            row = [float("nan")] * len(cols)
            s48 = s1 = 0.0
        idle = .25 * sum(1 for t, v in gpu if a < t <= b and v < 10)
        _print(f"profile {i:>2} " + " ".join(f"{x:7.2f}" for x in row) +
               f"   {b - a:6.2f}  {b - a - (s48 - s1):7.2f}  {idle:7.2f}")
        for e in seg:
            if e[1] == "call":
                parts[e[2]] = parts.get(e[2], 0.0) + e[3]
    n = max(1, len(ends) - 1)
    _print("profile, seconds per frame: " + ", ".join(f"{k} {v / n:.3f}" for k, v in
                                                       sorted(parts.items(), key=lambda kv: -kv[1]) if v / n >= .005))


table()
