#!/usr/bin/env bash
# Render the film shot by shot: one Blender session per shot (its frames from shots.py), so a session starts
# and ends on a cut, and one shot can be rendered again on its own. On a crash (GPU reset), a hang or a Python
# error, go on after the last frame saved (or passed over); give up on a shot after four tries without progress.
#   ./render_shots.sh [pct] [samples] [outdir] [shot ...]      e.g. ./render_shots.sh 50 48 frames party
# FILM=world|party (the party if not set): the film; its frames go to renders/$FILM/<outdir>, with each shot's
# log (shot_<name>.log), so that two runs into two outdirs never read each other's.
# A shot is named in the film's shots.py (the party's), or by its place in the film (the world's: s01, s02, ...).
# A shot with samples of its own in shots.SAMPLES renders with those when they are fewer than [samples].
# Run again, it renders only the frames that are not there or not as the code makes them now: build_scene.py
# passes over a frame that is whole and whose fingerprint (f_NNNN.fp beside it, see fingerprint.py) is the one
# it takes of the frame now, so every shot is handed over whole and build_scene.py decides frame by frame.
# REVERSE=1 walks the film from its last frame back to its first. Run it beside a forward run into the same
# outdir (another terminal): one renders on the GPU while the other does its CPU part of a frame, and they meet
# in the middle, each passing over the frames the other has made.
# DRY=1: render nothing, list per shot the frames that would render (renders/$FILM/<outdir>/shot_<name>_dry.log
# has each).
# ADOPT=1: render nothing, write the fingerprints of the frames already whole, as they are (frames made by this
# same code before there were fingerprints). TRUST=1: as before fingerprints, pass over any frame already whole.
set -u
cd "$(dirname "$0")"
pct=${1:-25} samples=${2:-16} out=${3:-frames}
back=${REVERSE:-0} dry=${DRY:-0} adopt=${ADOPT:-0} trust=${TRUST:-0}
film=${FILM:-party}
blender=${BLENDER:-$HOME/.local/bin/blender}   # BLENDER=/path/to/blender: another one
[ -x "$blender" ] || blender=$(command -v blender) || { echo "no blender: set BLENDER" >&2; exit 1; }
cpu=${BLENDER_CPU:-$blender}   # the Blender for DRY=1 and ADOPT=1, which render nothing
shift $(( $# < 3 ? $# : 3 ))
[ -f "films/$film/shots.py" ] || { echo "no film '$film' (FILM): see films/" >&2; exit 1; }
logs=renders/$film
mkdir -p "$logs/$out"
# a frame is there when it is whole: a PNG ends on its IEND chunk (a frame cut off mid-write does not)
ok() { [ -s "$1" ] && [ "$(tail -c 8 "$1" | od -An -tx1 | tr -d ' \n')" = 49454e44ae426082 ]; }
have() { ok "$logs/$out/$(printf 'f_%04d.png' "$1")"; }
list=$(python3 -c '
import sys
sys.path[:0] = ["films/" + sys.argv[1], "."]
import shots
back, want = sys.argv[2] == "1", set(sys.argv[3:])
order = [(sh.get("name") or "s%02d" % (k + 1), sh, t) for k, (sh, t) in enumerate(zip(shots.SHOTS, shots.STARTS))]
unknown = want - {name for name, _, _ in order}
if unknown:   # (a shot of the other film, or a typo: nothing would render, and it would look like success)
    sys.exit("no shot %s in the %s film; its shots: %s" % (", ".join(sorted(unknown)), sys.argv[1],
                                                           " ".join(name for name, _, _ in order)))
for name, sh, t in (order[::-1] if back else order):
    if not want or name in want:
        print(name, round(t * shots.FPS) + 1, round((t + sh["dur"]) * shots.FPS), sh.get("samples") or 0)
' "$film" "$back" "$@") || exit 1
while read -r name start end cap; do
  tries=0
  # the shot's own samples (shots.SAMPLES), when it has them and they are fewer than the command line's
  n=$samples
  [ "$cap" -gt 0 ] && [ "$cap" -lt "$samples" ] && n=$cap
  log="$logs/$out/shot_$name$([ "$back" = 1 ] && echo _r).log"
  if [ "$dry" = 1 ] || [ "$adopt" = 1 ]; then   # one pass over the shot, on the CPU: no GPU, nothing to retry
    log="$logs/$out/shot_${name}_$([ "$dry" = 1 ] && echo dry || echo adopt)$([ "$back" = 1 ] && echo _r).log"
    "$cpu" -b --factory-startup --python-exit-code 1 -P build_scene.py -- --film "$film" \
        --pct "$pct" --samples "$n" --anim --start "$start" --end "$end" --out "$out" \
        $([ "$back" = 1 ] && echo --step -1) $([ "$dry" = 1 ] && echo --dry-run || echo --fingerprint-only) \
        > "$log" 2>&1 < /dev/null || { echo "$name: failed (status $?), see $log" >&2; exit 1; }
    echo "$name ($start-$end): $(grep -E '^(dry run|fingerprint-only):' "$log" | tail -1)"
    continue
  fi
  # TRUST=1: frames already whole (an earlier run of this shot) are not rendered again, nor looked at
  if [ "$trust" = 1 ] && [ "$back" = 1 ]; then
    while [ "$start" -le "$end" ] && have "$end"; do end=$((end - 1)); done
  elif [ "$trust" = 1 ]; then
    while [ "$start" -le "$end" ] && have "$start"; do start=$((start + 1)); done
  fi
  while [ "$start" -le "$end" ]; do
    echo "$(date +%T) $film $name: frames $start-$end, $n samples$([ "$back" = 1 ] && echo ', from the end')" >&2
    # six hours is far beyond any healthy shot (the party, the longest, is 1,000 frames: about 4.5 h)
    timeout 6h "$blender" -b --factory-startup --python-exit-code 1 -P build_scene.py -- --film "$film" \
        --pct "$pct" --samples "$n" --anim --start "$start" --end "$end" --out "$out" \
        $([ "$back" = 1 ] && echo --step -1) $([ "$trust" = 1 ] && echo --trust-whole) > "$log" 2>&1 < /dev/null
    status=$?
    if [ "$status" -eq 0 ] && have "$([ "$back" = 1 ] && echo "$start" || echo "$end")"; then
      break
    fi
    # the last frame saved or passed over (its fingerprint the same): the highest going forward, the lowest back
    last=$(grep -E "^(Saved as|Kept): " "$log" | grep -o "f_[0-9]*\.png" | tr -dc '0-9\n' | sed 's/^0*//' | sort -n | \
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
done <<< "$list"
