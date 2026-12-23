#!/bin/bash
# Downloads a file once and checks its SHA-256, also when the file is there already. Prints nothing if all is well.
#   Scripts/fetch.sh URL SHA256 FILE
set -euo pipefail
[ $# -eq 3 ] || { echo "usage: Scripts/fetch.sh URL SHA256 FILE" >&2; exit 2; }
url=$1 wanted=$2 file=$3

sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
if [ -f "$file" ]; then
    found=$(sha "$file")
    [ "$found" = "$wanted" ] && exit 0
    echo "error: $file has the SHA-256 $found, not $wanted. Delete it and start again, or correct the pin." >&2
    exit 1
fi
mkdir -p "$(dirname "$file")"
part=$file.part.$$
trap 'rm -f "$part"' EXIT
echo "Downloading $url" >&2
curl -fsSL --retry 3 -o "$part" "$url" || { echo "error: $url cannot be downloaded" >&2; exit 1; }
found=$(sha "$part")
if [ "$found" != "$wanted" ]; then
    echo "error: $url has the SHA-256 $found, not $wanted: it is not the pinned file. Nothing was kept." >&2
    exit 1
fi
mv "$part" "$file"
