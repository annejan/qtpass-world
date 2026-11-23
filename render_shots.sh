#!/usr/bin/env bash
# Render the film shot by shot: one Blender session per shot (its frames from shots.py), so a session starts
# and ends on a cut, and one shot can be rendered again on its own. On a crash (GPU reset), a hang or a Python
# error, go on after the last frame saved; give up on a shot after four tries without progress. Run again, it
# starts each shot after the frames it already has.
#   ./render_shots.sh [pct] [samples] [outdir] [shot ...]      e.g. ./render_shots.sh 50 48 frames party
set -u
cd "$(dirname "$0")"
pct=${1:-25} samples=${2:-16} out=${3:-frames}
blender=${BLENDER:-$HOME/.local/bin/blender}   # BLENDER=/path/to/blender: another one
[ -x "$blender" ] || blender=$(command -v blender) || { echo "no blender: set BLENDER" >&2; exit 1; }
shift $(( $# < 3 ? $# : 3 ))
mkdir -p "renders/$out"
# a frame is there when it is whole: a PNG ends on its IEND chunk (a frame cut off mid-write does not)
ok() { [ -s "$1" ] && [ "$(tail -c 8 "$1" | od -An -tx1 | tr -d ' \n')" = 49454e44ae426082 ]; }
have() { ok "renders/$out/$(printf 'f_%04d.png' "$1")"; }
python3 -c '
import sys, shots
want = set(sys.argv[1:])
for sh, t in zip(shots.SHOTS, shots.STARTS):
    if not want or sh["name"] in want:
        print(sh["name"], round(t * shots.FPS) + 1, round((t + sh["dur"]) * shots.FPS))
' "$@" | while read -r name start end; do
  tries=0
  # frames already there (an earlier run of this shot) are not rendered again
  while [ "$start" -le "$end" ] && have "$start"; do start=$((start + 1)); done
  while [ "$start" -le "$end" ]; do
    echo "$(date +%T) $name: frames $start-$end" >&2
    # six hours is far beyond any healthy shot (the party, the longest, is 1,000 frames: about 4.5 h)
    timeout 6h "$blender" -b --factory-startup --python-exit-code 1 -P build_scene.py -- \
        --pct "$pct" --samples "$samples" --anim --start "$start" --end "$end" --out "$out" \
        > "renders/shot_$name.log" 2>&1 < /dev/null
    status=$?
    if [ "$status" -eq 0 ] && have "$end"; then
      break
    fi
    last=$(grep -o "f_[0-9]*\.png" "renders/shot_$name.log" | tail -1 | tr -dc 0-9 | sed 's/^0*//')
    if [ -n "$last" ] && [ "$last" -ge "$start" ]; then
      start=$((last + 1)) tries=0   # it got somewhere: go on from there
    else
      tries=$((tries + 1))
    fi
    echo "$name stopped (status $status) after frame ${last:-none}, try $tries" >&2
    grep -E "Traceback|Error" "renders/shot_$name.log" | tail -3 >&2
    [ "$tries" -ge 4 ] && exit 1
  done
done
