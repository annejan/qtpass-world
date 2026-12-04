#!/usr/bin/env bash
# Grade the rendered frames and lay the chapter cards over them.
#   ./finish.sh renders/world/frames qtpass-world.mp4      (FILM=world ./finish.sh from the top, or this one)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)   # films/world
root=$(cd "$here/../.." && pwd)
frames=${1:-$root/renders/world/frames}
out=${2:-qtpass-world.mp4}
crf=${CRF:-18}
# the cards and the commit log are timed from the film's first frame: the frames must start there
[ -f "$frames/f_0001.png" ] || { echo "$frames/f_0001.png is missing: the world's finish takes the film from its first frame" >&2; exit 1; }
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
read -r width height < <(ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height -of csv=s=x:p=0 "$frames/f_0001.png" | tr x ' ')
sigma=$((width / 90))
nframes=$(find "$frames" -name 'f_*.png' | wc -l)
fade_at=$(python3 -c "print(max($nframes / 24 - 2.5, 0))")
audio=${AUDIO:-$here/audio.wav}

cards=$(mktemp -d)
trap 'rm -rf "$cards"' EXIT
python3 "$here/cards.py" "$width" "$height" "$cards"

inputs=(-framerate 24 -i "$frames/f_%04d.png")
f="[0:v]format=gbrp,split[base][hi];"
f+="[hi]curves=all='0/0 0.5/0 1/1',gblur=sigma=$sigma[glow];"
f+="[base][glow]blend=all_mode=screen:all_opacity=0.55,"
f+="vignette=angle=PI/6,noise=alls=5:allf=t,"
f+="fade=t=in:st=0:d=1,fade=t=out:st=$fade_at:d=2.5[v0];"
n=0
while read -r png t0 dur out_at; do
  n=$((n + 1))
  inputs+=(-loop 1 -framerate 24 -t "$dur" -i "$png")
  f+="[$n:v]format=rgba,fade=t=in:st=0:d=0.9:alpha=1,"
  f+="fade=t=out:st=$out_at:d=0.9:alpha=1,setpts=PTS+$t0/TB[c$n];"
  f+="[v$((n - 1))][c$n]overlay=eof_action=pass:format=gbrp[v$n];"
done < "$cards/cards.txt"
# the commit log, lower left, while the planets are on screen: one strip per frame
read -r log lx ly < "$cards/log.txt"
n=$((n + 1))
inputs+=(-framerate 24 -start_number 1 -i "$log")
f+="[v$((n - 1))][$n:v]overlay=x=$lx:y=$ly:eof_action=pass:format=gbrp[v$n];"
f+="[v$n]format=yuv420p[v]"
maps=(-map "[v]")
if [ -f "$audio" ]; then
  inputs+=(-i "$audio")
  maps+=(-map "$((n + 1)):a" -c:a aac -b:a 192k -shortest)
else
  echo "no sound: $audio is missing (python3 $here/audio.py makes it; AUDIO=another.wav): the film is silent" >&2
fi

ffmpeg -hide_banner -loglevel error -y "${inputs[@]}" \
  -filter_complex "$f" "${maps[@]}" -c:v libx264 -preset slow -crf "$crf" \
  -movflags +faststart "$out"
echo "wrote $out"
