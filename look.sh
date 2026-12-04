#!/usr/bin/env bash
# Render test views of one frame: ./look.sh FRAME name=x,y,z,tx,ty,tz,lens ...
# FILM=world|party (the party if not set): renders/$FILM/look-<name>_FRAME.png. BLENDER=/path/to/blender: another one.
set -euo pipefail
cd "$(dirname "$0")"
f=$1; shift
pct=${PCT:-25}; samples=${SAMPLES:-8}
for v in "$@"; do
  name=${v%%=*}
  CAM=${v#*=} "${BLENDER:-$HOME/.local/bin/blender}" -b --factory-startup -P build_scene.py -- --film "${FILM:-party}" \
    --stills "$f" --pct "$pct" --samples "$samples" --prefix "look-$name" 2>&1 |
    grep -E 'Error|Traceback|Saved' || true
done
