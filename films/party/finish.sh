#!/usr/bin/env bash
# Grade the rendered frames and lay the chapter cards over them.
#   ./finish.sh renders/party/frames qtpass-2.0.mp4      (FILM=party ./finish.sh from the top, or this one)
# FPS=6 for a preview rendered with --step 4; FADE is the picture's fade to black at the end, in seconds, and
# BLACK how long the end card then stands on black; START the film second the frames begin at, for a stretch
# from the middle (the cards and the song start there too). LIFT=0 leaves the shadows as rendered (lift.py).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)   # films/party
root=$(cd "$here/../.." && pwd)
frames=${1:-$root/renders/party/frames}
out=${2:-qtpass-2.0.mp4}
crf=${CRF:-18}
# every frame whole (a PNG ends on its IEND chunk): one cut off mid-write would pass into the film unseen
python3 -c '
import glob, os, sys
def whole(p):
    with open(p, "rb") as f:
        f.seek(max(os.path.getsize(p) - 8, 0))
        return f.read() == bytes.fromhex("49454e44ae426082")
bad = [p for p in sorted(glob.glob(sys.argv[1] + "/f_*.png")) if not whole(p)]
if bad:
    sys.exit("broken frames, render them again: " + " ".join(bad[:20]) + (" ..." if len(bad) > 20 else ""))
' "$frames"
first=$(find "$frames" -name 'f_*.png' | sort | sed -n 1p)   # (head would end the pipe early: pipefail)
read -r width height < <(ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height -of csv=s=x:p=0 "$first" | tr x ' ')
sigma=$((width / 90))
fps=${FPS:-24}
fade=${FADE:-2}   # (the song fades on its own, from 140.83 s to the last frame: audio.py FADE)
nframes=$(find "$frames" -name 'f_*.png' | wc -l)
audio=${AUDIO:-$here/audio.wav}
start=${START:-0}

cards=$(mktemp -d)
trap 'rm -rf "$cards"' EXIT
python3 "$here/cards.py" "$width" "$height" "$cards"
# the end card stands on black for its last BLACK seconds (if it is in these frames): the picture fades before it
black=$(awk -v s="$start" -v e="$(python3 -c "print($nframes / $fps)")" -v b="${BLACK:-1.1}" \
  '$7 == 1 && $2 - s < e { x = b } END { print x + 0 }' "$cards/cards.txt")
fade_at=$(python3 -c "print(max($nframes / $fps - $black - $fade, 0))")

inputs=(-framerate "$fps" -pattern_type glob -i "$frames/f_*.png")
if [ "${BAKED:-0}" = 1 ]; then   # the frames have Blender's look already (build_scene.setup_look): the lift, grain
  f="[0:v]format=gbrp,"
  if [ "${LIFT:-1}" = 1 ]; then   # the shadows up, the hue kept, nothing over a luma of .55 moved (lift.py)
    python3 "$root/lift.py" "$cards/lift.cube"
    f+="lut3d=file=$cards/lift.cube:interp=tetrahedral,"
  fi
  f+="noise=alls=5:allf=t,"
else
  f="[0:v]format=gbrp,split[base][hi];"
  f+="[hi]curves=all='0/0 0.5/0 1/1',gblur=sigma=$sigma[glow];"
  f+="[base][glow]blend=all_mode=screen:all_opacity=0.55,"
  f+="vignette=angle=PI/6,noise=alls=5:allf=t,"
fi
f+="fade=t=in:st=0:d=1[v0];"   # (the picture only: the title on the first frame stands on its black)
n=0
last=v0
lay() {   # lay the cards of one pass (black 0: on the picture, 1: after its fade) over $last
  while read -r png t0 dur out_at fin fout on_black; do
    [ "$on_black" = "$1" ] || continue
    # from START on: a card already up is there from the first frame, one already gone is left out
    read -r t0 dur out_at fin < <(awk -v t="$t0" -v d="$dur" -v o="$out_at" -v s="$start" -v f="$fin" \
      'BEGIN { t -= s; fin = f; if (t < 0) { d += t; o += t; t = 0; fin = 0 } printf "%.6f %.6f %.6f %g\n", t, d, o, fin }')
    awk -v d="$dur" 'BEGIN { exit !(d <= 0) }' && continue
    n=$((n + 1))
    inputs+=(-loop 1 -framerate 24 -t "$dur" -i "$png")
    f+="[$n:v]format=rgba,"
    # a fade of 0 is none: an ffmpeg fade in, however short, leaves the first frame empty
    awk -v x="$fin" 'BEGIN { exit !(x > 0) }' && f+="fade=t=in:st=0:d=$fin:alpha=1,"
    awk -v x="$fout" 'BEGIN { exit !(x > 0) }' && f+="fade=t=out:st=$out_at:d=$fout:alpha=1,"
    f+="setpts=PTS+$t0/TB[c$n];"
    f+="[$last][c$n]overlay=eof_action=pass:format=gbrp[v$n];"
    last=v$n
  done < "$cards/cards.txt"
}
lay 0
f+="[$last]fade=t=out:st=$fade_at:d=$fade[faded];"
last=faded
lay 1
# BT.709, limited range, and tagged so: players no longer guess the matrix; even sides, as 4:2:0 needs (a --pct 12
# preview is 518x259)
f+="[$last]scale=w=trunc(iw/2)*2:h=trunc(ih/2)*2:out_color_matrix=bt709:out_range=tv,format=yuv420p,"
f+="setparams=colorspace=bt709:color_primaries=bt709:color_trc=iec61966-2-1:range=tv[v]"
maps=(-map "[v]")
if [ -f "$audio" ]; then
  inputs+=(-ss "$start" -i "$audio")
  maps+=(-map "$((n + 1)):a" -c:a aac -b:a 192k -shortest)
fi

ffmpeg -hide_banner -loglevel error -y "${inputs[@]}" \
  -filter_complex "$f" "${maps[@]}" -c:v libx264 -preset slow -crf "$crf" \
  -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 -color_range tv \
  -movflags +faststart "$out"
echo "wrote $out"
