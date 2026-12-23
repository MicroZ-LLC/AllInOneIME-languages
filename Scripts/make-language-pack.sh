#!/bin/bash
# Checks an engine's data folder (Scripts/check-pack.py) and packs it, with pack.json at its top, into OUT (.tar.xz).
# Also writes OUT.sha256 and OUT.entry, the pack's entry for the signed index. Called by Scripts/build-packs.sh.
#   Scripts/make-language-pack.sh DATA NAME VERSION MIN_APP UPSTREAM URL OUT [LAST]
# LAST is the folder of the last published version; without it no words are compared. Nothing is written if a check fails.
set -euo pipefail
export TZ=UTC LC_ALL=C
if [ $# -lt 7 ] || [ $# -gt 8 ]; then
    echo "usage: Scripts/make-language-pack.sh DATA NAME VERSION MIN_APP UPSTREAM URL OUT [LAST]" >&2
    exit 2
fi
data=$1 name=$2 version=$3 min_app=$4 upstream=$5 url=$6 out=$7 last=${8:-}
here=$(cd "$(dirname "$0")" && pwd)
case "$upstream$url" in *[\"\\]*) echo "error: no quotes or backslashes in UPSTREAM and URL" >&2; exit 2 ;; esac
stamp=$(python3 -B "$here/pack-time.py" "$version")

work=$(mktemp -d "${TMPDIR:-/tmp}/language-pack.XXXXXX")
trap 'rm -rf "${work:?}"' EXIT
stage=$work/stage
mkdir "$stage"
rsync -a --exclude '*.userdb' --exclude user.yaml --exclude installation.yaml "$data/" "$stage/"
# An empty or missing data folder would make a pack of pack.json alone.
[ -n "$(find "$stage" -type f -size +0)" ] || { echo "error: no data in $data" >&2; exit 1; }
printf '{"id":"%s","upstream":"%s","version":"%s"}\n' "$name" "$upstream" "$version" > "$stage/pack.json"

python3 -B "$here/check-pack.py" "$stage" "$name" "$version" "$min_app" ${last:+"$last"}

# The data keeps its own times: Rime compares them with the ones in build/. Only what is made here gets the fixed one.
find "$stage" -type f -exec chmod 644 {} +
touch -t "$stamp" "$stage/pack.json"
find "$stage" -type d -exec chmod 755 {} +
find "$stage" -type d -exec touch -t "$stamp" {} +

mkdir -p "$(dirname "$out")"
rm -f "$out" "$out.sha256" "$out.entry"
# The files in one order, no owner names of this machine and no Mac metadata (._ files, extended attributes).
(cd "$stage" && find . | sort) > "$work/files"
if tar --version | grep bsdtar >/dev/null; then
    COPYFILE_DISABLE=1 tar -n --no-mac-metadata --no-xattrs --uid 0 --gid 0 --uname root --gname wheel \
        -cJf "$out" -C "$stage" -T "$work/files"
else
    tar --no-recursion --owner=root:0 --group=wheel:0 -cJf "$out" -C "$stage" -T "$work/files"
fi

sha=$(shasum -a 256 "$out" | cut -d' ' -f1)
size=$(($(wc -c < "$out")))
installed=$(($(find "$stage" -type f -exec cat {} + | wc -c)))
echo "$sha" > "$out.sha256"
printf '{\n  "id": "%s",\n  "installedSize": %s,\n  "minAppVersion": "%s",\n  "sha256": "%s",\n  "size": %s,\n  "upstream": "%s",\n  "url": "%s",\n  "version": "%s"\n}\n' \
    "$name" "$installed" "$min_app" "$sha" "$size" "$upstream" "$url" "$version" > "$out.entry"
echo "Built $out ($size bytes, $installed unpacked), sha256 $sha"
