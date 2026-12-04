#!/usr/bin/env bash
# Grade a film's rendered frames, lay its cards over them and add its song: the film's own finish.sh
# (films/<name>/finish.sh), with the same arguments and settings.
#   FILM=world|party ./finish.sh [frames] [out.mp4]      (the party if FILM is not set)
#   e.g. BAKED=1 FILM=party ./finish.sh renders/party/frames qtpass-2.0.mp4
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
film=${FILM:-party}
[ -x "$here/films/$film/finish.sh" ] || { echo "no film '$film' (FILM): see films/" >&2; exit 1; }
exec "$here/films/$film/finish.sh" "$@"
