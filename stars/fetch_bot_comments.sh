#!/usr/bin/env bash
# Every comment on QtPass issues and pull requests, and every review, by an account that is not a
# person: stars/bot_comments.tsv (unix time, login). Needs gh; reads public data only.
#   stars/fetch_bot_comments.sh [OWNER/REPO]
set -euo pipefail
cd "$(dirname "$0")"
repo=${1:-IJHack/QtPass}
pick='.[] | select(.user != null) | select(.user.type == "Bot" or (.user.login | test("^(coveralls|fossabot|codecov-io|codacy-badger|gitter-badger|travis-ci|houndci-bot)$"))) | "\(.created_at // .submitted_at | fromdateiso8601)\t\(.user.login)"'
{
  gh api --paginate "repos/$repo/issues/comments?per_page=100" --jq "$pick"
  gh api --paginate "repos/$repo/pulls/comments?per_page=100" --jq "$pick"
} | sort -n > bot_comments.tsv.part   # a fetch that fails halfway leaves the old list
mv bot_comments.tsv.part bot_comments.tsv
cut -f2 bot_comments.tsv | sort | uniq -c | sort -rn
