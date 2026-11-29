#!/usr/bin/env bash
# Render the film shot by shot: one Blender session per shot (its frames from shots.py), so a session starts
# and ends on a cut, and one shot can be rendered again on its own. On a crash (GPU reset), a hang or a Python
# error, go on after the last frame saved; give up on a shot after four tries without progress. Run again, it
# starts each shot after the frames it already has.
#   ./render_shots.sh [pct] [samples] [outdir] [shot ...]      e.g. ./render_shots.sh 50 48 frames party
# REVERSE=1 walks the film from its last frame back to its first. Run it beside a forward run into the same
# outdir (another terminal): one renders on the GPU while the other does its CPU part of a frame, and they meet
# in the middle, each passing over the frames the other has made (build_scene.py skips a frame already whole).
set -u
cd "$(dirname "$0")"
pct=${1:-25} samples=${2:-16} out=${3:-frames}
back=${REVERSE:-0}
blender=${BLENDER:-$HOME/.local/bin/blender}   # BLENDER=/path/to/blender: another one
[ -x "$blender" ] || blender=$(command -v blender) || { echo "no blender: set BLENDER" >&2; exit 1; }
shift $(( $# < 3 ? $# : 3 ))
mkdir -p "renders/$out"
# a frame is there when it is whole: a PNG ends on its IEND chunk (a frame cut off mid-write does not)
ok() { [ -s "$1" ] && [ "$(tail -c 8 "$1" | od -An -tx1 | tr -d ' \n')" = 49454e44ae426082 ]; }
have() { ok "renders/$out/$(printf 'f_%04d.png' "$1")"; }
python3 -c '
import sys, shots
back, want = sys.argv[1] == "1", set(sys.argv[2:])
order = list(zip(shots.SHOTS, shots.STARTS))
for sh, t in (order[::-1] if back else order):
    if not want or sh["name"] in want:
        print(sh["name"], round(t * shots.FPS) + 1, round((t + sh["dur"]) * shots.FPS))
' "$back" "$@" | while read -r name start end; do
  tries=0
  log="renders/shot_$name$([ "$back" = 1 ] && echo _r).log"
  # frames already there (an earlier run of this shot) are not rendered again
  if [ "$back" = 1 ]; then
    while [ "$start" -le "$end" ] && have "$end"; do end=$((end - 1)); done
  else
    while [ "$start" -le "$end" ] && have "$start"; do start=$((start + 1)); done
  fi
  while [ "$start" -le "$end" ]; do
    echo "$(date +%T) $name: frames $start-$end$([ "$back" = 1 ] && echo ', from the end')" >&2
    # six hours is far beyond any healthy shot (the party, the longest, is 1,000 frames: about 4.5 h)
    timeout 6h "$blender" -b --factory-startup --python-exit-code 1 -P build_scene.py -- \
        --pct "$pct" --samples "$samples" --anim --start "$start" --end "$end" --out "$out" \
        $([ "$back" = 1 ] && echo --step -1) > "$log" 2>&1 < /dev/null
    status=$?
    if [ "$status" -eq 0 ] && have "$([ "$back" = 1 ] && echo "$start" || echo "$end")"; then
      break
    fi
    # the last frame saved: the highest going forward, the lowest going back
    last=$(grep -o "f_[0-9]*\.png" "$log" | tr -dc '0-9\n' | sed 's/^0*//' | sort -n | \
           { [ "$back" = 1 ] && head -1 || tail -1; })
    if [ "$back" = 1 ] && [ -n "$last" ] && [ "$last" -le "$end" ]; then
      end=$((last - 1)) tries=0     # it got somewhere: go on from there
    elif [ "$back" != 1 ] && [ -n "$last" ] && [ "$last" -ge "$start" ]; then
      start=$((last + 1)) tries=0   # it got somewhere: go on from there
    else
      tries=$((tries + 1))
    fi
    echo "$name stopped (status $status) after frame ${last:-none}, try $tries" >&2
    grep -E "Traceback|Error" "$log" | tail -3 >&2
    [ "$tries" -ge 4 ] && exit 1
  done
done
