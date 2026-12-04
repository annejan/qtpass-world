#!/usr/bin/env bash
# Pack what a helper needs to render shots of the film on their own machine: the repository as committed
# (git archive HEAD) and the app's screenshots (stars/app/, kept out of git). See farm/README.md.
#   farm/pack.sh            ->  renders/qtpass-render-kit.tar.gz   (FILM=world: stars/app/ only if it is there)
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "uncommitted changes: the kit is HEAD ($(git rev-parse --short HEAD)), without them" >&2
fi
# the party's app shot needs the screenshots (the world film does not): FILM=world packs without them
film=${FILM:-party}
if [ "$film" = party ]; then
  [ -d stars/app ] || { echo "stars/app/ is missing: the party's app shot needs it (FILM=world: a kit without)" >&2; exit 1; }
fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/qtpass-render"
git archive HEAD | tar -x -C "$work/qtpass-render"
# -L: stars/app is often a link to another worktree's; the kit needs the screenshots, not the link
[ -d stars/app ] && cp -rL stars/app "$work/qtpass-render/stars/app"
git rev-parse HEAD > "$work/qtpass-render/farm/REVISION"
mkdir -p renders
tar -czf renders/qtpass-render-kit.tar.gz -C "$work" qtpass-render
ls -lh renders/qtpass-render-kit.tar.gz
