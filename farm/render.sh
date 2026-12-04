#!/usr/bin/env bash
# Render some shots of the film on this machine, and pack the frames to send back. See farm/README.md.
#   farm/render.sh [--get-blender] SHOT [SHOT ...]       e.g. farm/render.sh party
# BLENDER=/path/to/blender to use one already installed (5.1); --get-blender fetches 5.1.2 into farm/blender/.
# FILM=world|party (the party if not set): the frames are renders/$FILM/frames, and the tar holds them as
# $FILM/frames/f_NNNN.png (unpacked into renders/, a film's frames never land among the other's). PCT and SAMPLES
# default to the party's (50 and 48: 2160x1080; the world at 50 % is 1920x804): the maker says which, the same on
# every machine. NOBLUR=1 renders without motion blur (the party's; the world has none).
set -euo pipefail
cd "$(dirname "$0")/.."
version=5.1.2
if [ "${1:-}" = "--get-blender" ]; then
  shift
  if [ ! -x farm/blender/blender ]; then
    tarball=blender-$version-linux-x64.tar.xz
    curl -fL -o "farm/$tarball" "https://download.blender.org/release/Blender5.1/$tarball"
    echo "aaccb355f50183979b698bcce7467103a76261b5fa59f4972295842662a285fb  farm/$tarball" | sha256sum -c -
    mkdir -p farm/blender
    tar -xJf "farm/$tarball" -C farm/blender --strip-components=1
    rm "farm/$tarball"
  fi
  export BLENDER=$PWD/farm/blender/blender
fi
[ $# -gt 0 ] || { echo "which shots? e.g. farm/render.sh party (the shots: see farm/README.md)" >&2; exit 1; }
blender=${BLENDER:-$(command -v blender || true)}
[ -n "$blender" ] && [ -x "$blender" ] || { echo "no blender: set BLENDER=/path/to/blender, or use --get-blender" >&2; exit 1; }
export BLENDER=$blender
"$blender" --version | head -1 | grep -q "Blender 5\.1" || { echo "this needs Blender 5.1: $("$blender" --version | head -1)" >&2; exit 1; }
# Pillow, in Blender's own Python (the fireworks' name and the CJK names are drawn with it)
if ! "$blender" -b --factory-startup --python-exit-code 1 --python-expr "import PIL" >/dev/null 2>&1; then
  echo "installing Pillow into Blender's Python" >&2
  "$blender" -b --factory-startup --python-exit-code 1 --python-expr \
    "import subprocess, sys; subprocess.run([sys.executable, '-m', 'ensurepip'], check=False); subprocess.run([sys.executable, '-m', 'pip', 'install', '--user', 'pillow'], check=True)"
fi
export FILM=${FILM:-party}
./render_shots.sh "${PCT:-50}" "${SAMPLES:-48}" frames "$@" || { echo "render_shots.sh failed: see its message above" >&2; exit 1; }
name=frames-$FILM-$(hostname -s)-$(echo "$@" | tr ' ' '+').tar
# only this machine's frames: those of the shots asked for
python3 -c '
import sys
sys.path[:0] = ["films/" + sys.argv[1], "."]
import shots
want = set(sys.argv[2:])
for k, (sh, t) in enumerate(zip(shots.SHOTS, shots.STARTS)):
    if (sh.get("name") or "s%02d" % (k + 1)) in want:
        for f in range(round(t * shots.FPS) + 1, round((t + sh["dur"]) * shots.FPS) + 1):
            print("%s/frames/f_%04d.png" % (sys.argv[1], f))
' "$FILM" "$@" > renders/.send
[ -s renders/.send ] || { echo "no frames of shots $* in the $FILM film" >&2; rm renders/.send; exit 1; }
tar -cf "renders/$name" -C renders -T renders/.send
rm renders/.send
echo "done: send renders/$name back ($(du -h "renders/$name" | cut -f1))"
