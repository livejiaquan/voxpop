#!/usr/bin/env bash
# Runs in GitHub Actions: install voxpop exactly the way the README says (uvx from git), then ask
# the kind of questions an agent would. Output goes to the job log only; nothing is committed.
set -u
VP="uvx --from git+https://github.com/livejiaquan/voxpop@${GITHUB_SHA:-main} voxpop"
run() { echo; echo "===== \$ voxpop $*"; $VP "$@" | head -n 60; echo "[exit ${PIPESTATUS[0]}]"; }
run --version
run digest "vibe coding" --sources hn,lemmy,v2ex -n 3 --md
run doctor --md
run digest "cursor pricing" --md
run search ptt "面試" --board Soft_Job -n 3 --md
first_ptt=$($VP search ptt "面試" --board Soft_Job -n 1 | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['items'][0]['url'] if d['items'] else '')")
[ -n "$first_ptt" ] && run thread "$first_ptt" -n 8 --md
run feed v2ex hot -n 3 --md
first_v2=$($VP feed v2ex hot -n 1 | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['items'][0]['url'] if d['items'] else '')")
[ -n "$first_v2" ] && run thread "$first_v2" -n 8 --md
run search lemmy "self-hosting" -n 3 --md
run digest "mcp server" --sources hn,lemmy,mastodon -n 2 --md
run search nope "x"
