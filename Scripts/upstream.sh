#!/bin/bash
# Opens one issue when rime-ice has a newer release than versions.mk pins. The weekly job of packs.yml runs it, with gh
# signed in and GITHUB_REPOSITORY set. It takes only the release's name from upstream, and only one like 2026.06.30.
#   Scripts/upstream.sh
set -euo pipefail
: "${GITHUB_REPOSITORY:?this script runs in the workflow packs.yml}"
cd "$(dirname "$0")/.."

# GitHub pauses a schedule after 60 days without a commit. This switches it on again.
gh api --method PUT "repos/$GITHUB_REPOSITORY/actions/workflows/packs.yml/enable" >/dev/null

pin=$(sed -n 's/^RIME_ICE_TAG := //p' versions.mk)
work=$(mktemp -d "${TMPDIR:-/tmp}/upstream.XXXXXX")
trap 'rm -rf "${work:?}"' EXIT
gh api "repos/iDvel/rime-ice/releases?per_page=50" > "$work/releases"
tag=$(python3 -B - "$work/releases" "$pin" <<'END'
import json, re, sys
releases = json.load(open(sys.argv[1], encoding="utf-8"))
names = [str(one.get("tag_name")) for one in releases if not one.get("draft") and not one.get("prerelease")]
names = [name for name in names if re.fullmatch(r"[0-9]{4}\.[0-9]{2}\.[0-9]{2}", name) and name > sys.argv[2]]
print(max(names) if names else "")
END
)
if [ -z "$tag" ]; then echo "rime-ice has no release after $pin"; exit 0; fi

title="rime-ice $tag is out"
gh issue list --repo "$GITHUB_REPOSITORY" --state all --limit 1000 --json title > "$work/issues"
if python3 -B -c 'import json, sys; sys.exit(sys.argv[2] not in [one["title"] for one in json.load(open(sys.argv[1], encoding="utf-8"))])' \
    "$work/issues" "$title"; then
    echo "There is an issue already: $title"
    exit 0
fi
gh issue create --repo "$GITHUB_REPOSITORY" --title "$title" --body "versions.mk pins $pin. The release: https://github.com/iDvel/rime-ice/releases/tag/$tag

README.md says how a new pack is made."
