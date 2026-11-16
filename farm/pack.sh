#!/usr/bin/env bash
# Pack what a helper needs to render shots of the film on their own machine: the repository as committed
# (git archive HEAD) and the app's screenshots (stars/app/, kept out of git). See farm/README.md.
#   farm/pack.sh            ->  renders/qtpass-render-kit.tar.gz
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "uncommitted changes: the kit is HEAD ($(git rev-parse --short HEAD)), without them" >&2
fi
[ -d stars/app ] || { echo "stars/app/ is missing: the app's shot needs it" >&2; exit 1; }
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/qtpass-render"
git archive HEAD | tar -x -C "$work/qtpass-render"
cp -r stars/app "$work/qtpass-render/stars/app"
git rev-parse HEAD > "$work/qtpass-render/farm/REVISION"
mkdir -p renders
tar -czf renders/qtpass-render-kit.tar.gz -C "$work" qtpass-render
ls -lh renders/qtpass-render-kit.tar.gz
