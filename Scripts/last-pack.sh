#!/bin/bash
# Downloads the last published version before VERSION of a pack and unpacks it into OUT.
# Prints that version and its minimum app; prints nothing and makes no folder if there is none.
#   Scripts/last-pack.sh NAME VERSION ENTRIES DOWNLOADS OUT
set -euo pipefail
[ $# -eq 5 ] || { echo "usage: Scripts/last-pack.sh NAME VERSION ENTRIES DOWNLOADS OUT" >&2; exit 2; }
name=$1 version=$2 entries=$3 downloads=$4 out=$5
here=$(cd "$(dirname "$0")" && pwd)

found=$(python3 -B "$here/entries.py" last "$name" "$version" "$entries")
rm -rf "${out:?}"
[ -n "$found" ] || exit 0
IFS=$'\t' read -r kind _ last min_app sha _ url <<< "$found"
file=$downloads/$(basename "$url")
"$here/fetch.sh" "$url" "$sha" "$file"
mkdir -p "$out"
if [ "$kind" = coding ]; then cp "$file" "$out/$name.json"; else tar -xf "$file" -C "$out"; fi
echo "$last $min_app"
