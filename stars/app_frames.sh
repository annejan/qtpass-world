#!/usr/bin/env bash
# The app's part of the film: frames of the QtPass 2.0 captures on qtpass.org (wizard, new password,
# menu bar, profiles), at twice their speed, 24 a second: stars/app/f_0001.jpg and on.
#   stars/app_frames.sh [QTPASS_REPO]     (reads the clips from its origin/gh-pages)
set -euo pipefail
cd "$(dirname "$0")"
repo=${1:-$HOME/Projects/QtPass}
mkdir -p app/src
rm -f app/f_*.jpg
n=1
# clip, from (s), length (s) of the source; each plays at double speed
while read -r clip from len; do
  git -C "$repo" show "origin/gh-pages:video/$clip.mp4" > "app/src/$clip.mp4"
  ffmpeg -v error -y -ss "$from" -t "$len" -i "app/src/$clip.mp4" -vf "setpts=PTS/2,fps=24" \
    -q:v 2 -start_number "$n" app/f_%04d.jpg
  n=$(($(ls app/f_*.jpg | wc -l) + 1))
  echo "$clip: up to frame $((n - 1))"
done <<'CLIPS'
wizard 0.5 10
addpassword 1 10
menubar 1 8
profiles 4 10
CLIPS
