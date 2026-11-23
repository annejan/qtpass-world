#!/usr/bin/env bash
# The app's part of the film: frames of the QtPass 2.0 captures on qtpass.org (wizard, new password,
# menu bar, profiles), at twice their speed, 24 a second: stars/app/f_0001.jpg and on. Each capture is two
# bars of the song (shots.py: 144 a minute, so 80 frames, 3.33 s; 6.67 s of the clip), and each starts where
# its action still ends inside them: the wizard from its key page to Ready, a new password from typing its
# name to the entry in the list, the four menus opened in turn, a profile added from its + to its full path.
#   stars/app_frames.sh [QTPASS_REPO]     (reads the clips from its origin/gh-pages)
set -euo pipefail
cd "$(dirname "$0")"
repo=${1:-$HOME/Projects/QtPass}
per=80   # frames a capture: two bars (stars/screen.py cuts the screen on them)
mkdir -p app/src
rm -f app/f_*.jpg
n=1
# clip, from (s) in the source (on one of its frames, 12 a second); each plays at double speed
while read -r clip from; do
  git -C "$repo" show "origin/gh-pages:video/$clip.mp4" > "app/src/$clip.mp4"
  ffmpeg -v error -y -ss "$from" -i "app/src/$clip.mp4" -vf "setpts=PTS/2,fps=24" -frames:v "$per" \
    -q:v 2 -start_number "$n" app/f_%04d.jpg
  n=$(($(ls app/f_*.jpg | wc -l) + 1))
  [ $(( (n - 1) % per )) -eq 0 ] || { echo "$clip: short of $per frames" >&2; exit 1; }
  echo "$clip: up to frame $((n - 1))"
done <<'CLIPS'
wizard 4.0
addpassword 5.5
menubar 2.0
profiles 4.66
CLIPS
