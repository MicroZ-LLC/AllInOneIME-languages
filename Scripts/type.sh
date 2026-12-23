#!/bin/bash
# Installs each new input language pack in the app and types with it: what `make type` runs, on a Mac with Xcode. It makes
# a library of all entries and the new packs on 127.0.0.1, signed with a test key, and runs the app's `make test-pack` at
# two of its tags: the pack's minimum app and the newest release.
#   APP_REFS="v0.7.9 v0.8.0"   other tags or branches of the app to take
#   APP_REPOSITORY=<address>   another clone of the app
set -euo pipefail
if [ $# -ne 0 ] || [ -z "${BUILD:-}" ] || [ ! -d "$BUILD/entries" ]; then
    echo "error: run it with make: make packs changes type" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
app_url=${APP_REPOSITORY:-https://github.com/MicroZ-LLC/AllInOneIME}
work=$BUILD/type library=$BUILD/type/library
# The first app that has `make test-pack`.
first=0.7.9
fail() { echo "error: $*" >&2; exit 1; }
warn() { echo "warning: $*" >&2; [ -z "${GITHUB_ACTIONS:-}" ] || echo "::warning::$*"; }

rm -rf "${work:?}"
mkdir -p "$library"
cp -R "$BUILD/entries" "$work/entries"
mkdir -p "$work/entries/packs" "$work/entries/coding"
new=""
for entry in "$BUILD"/packs/*.entry; do
    [ -f "$entry" ] || continue
    line=$(python3 -B "$here/entries.py" show "$entry")
    IFS=$'\t' read -r kind name version min_app _ <<< "$line"
    archive=$(basename "${entry%.entry}")
    cp "${entry%.entry}" "$library/$archive"
    # In the test library the new pack is beside the index; the published ones stay where they are.
    python3 -B - "$entry" "$work/entries/$kind/$name-$version.json" "$archive" <<'END'
import json, sys
entry = json.load(open(sys.argv[1], encoding="utf-8"))
entry["url"] = sys.argv[3]
json.dump(entry, open(sys.argv[2], "w", encoding="utf-8"))
END
    if [ "$kind" = packs ]; then new="$new $name:$version:$min_app"
    else echo "$name $version: a coding pack is not typed with here; AllInOneIME-Core tests its content"; fi
done
[ -n "$new" ] || { echo "Nothing to type with: no input language pack was built."; exit 0; }

said=$(swift "$here/build-packs-index.swift" --test-key "$work/test.key" --entries "$work/entries" "$library")
echo "$said"
swift "$here/build-packs-index.swift" --test-key "$work/test.key" --entries "$work/entries" --coding "$library"
key=$(echo "$said" | sed -n 's/^test public key: //p')
[ -n "$key" ] || fail "the signing script named no test key"
python3 -B "$here/check-index.py" --dir "$library" --entries "$work/entries" --public-key "$key"

cat > "$work/serve.py" <<'END'
import functools, http.server, os, sys
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=sys.argv[1])
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
with open(sys.argv[2] + ".new", "w") as file:
    file.write(str(server.server_address[1]))
os.rename(sys.argv[2] + ".new", sys.argv[2])
server.serve_forever()
END
python3 -B "$work/serve.py" "$library" "$work/port" 2> "$work/server.log" &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do [ -f "$work/port" ] && break; sleep 0.5; done
[ -f "$work/port" ] || fail "the test library did not start: see $work/server.log"
address=http://127.0.0.1:$(cat "$work/port")/

# Tags like v0.7.9 only; the highest is the newest release.
newest() {
    git ls-remote --tags --refs "$app_url" > "$work/tags" || fail "$app_url cannot be read"
    python3 -B - "$work/tags" <<'END'
import re, sys
tags = [m.group(1) for m in (re.search(r"refs/tags/(v[0-9]+(?:\.[0-9]+){2,3})$", line.strip()) for line in open(sys.argv[1])) if m]
print(max(tags, key=lambda tag: [int(part) for part in tag[1:].split(".")]) if tags else "")
END
}
# older A B: is version A lower than B?
older() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -t. -k1,1n -k2,2n -k3,3n -k4,4n | head -n 1)" = "$1" ]; }

release=""
if [ -z "${APP_REFS:-}" ]; then
    release=$(newest)
    [ -n "$release" ] || fail "$app_url has no release tag like v0.7.9"
fi
for pack in $new; do
    IFS=: read -r name version min_app <<< "$pack"
    refs=${APP_REFS:-v$min_app $release}
    done_refs=" " typed=""
    for ref in $refs; do
        case $done_refs in *" $ref "*) continue ;; esac
        done_refs="$done_refs$ref "
        case $ref in -* | *[!A-Za-z0-9._/-]*) fail "$ref is not a tag or branch of the app" ;; esac
        if [ -z "${APP_REFS:-}" ] && older "${ref#v}" "$first"; then
            warn "$name $version was not typed with in app ${ref#v}: before $first it has no 'make test-pack'. Test it there by hand, as README.md says."
            continue
        fi
        app=$work/app-$(echo "$ref" | tr '/' '-')
        if [ ! -d "$app" ]; then
            git -c advice.detachedHead=false clone -q --depth 1 --branch "$ref" "$app_url" "$app" ||
                fail "the app has no $ref yet: a pack can be tried only with an app that is there"
        fi
        app_version=$(python3 -B -c 'import plistlib, sys; print(plistlib.load(open(sys.argv[1], "rb"))["CFBundleShortVersionString"])' "$app/Resources/Info.plist")
        offered=$(python3 -B "$here/entries.py" offered "$name" "$app_version" "$work/entries")
        if [ "$offered" != "$version" ]; then
            warn "$name $version was not typed with in $ref: that app ($app_version) would take ${offered:-no version}, not this one."
            continue
        fi
        echo "== $name $version in the app $ref ($app_version)"
        # The app's make must not get this make's options and values.
        env -u MAKEFLAGS -u MFLAGS -u MAKELEVEL -u MAKEOVERRIDES -u MAKEFILES -u BUILD -u DOWNLOADS -u ENTRIES \
            make -C "$app" test-pack PACK_LIBRARY="$address" PACK_KEY="$key" PACK_ID="$name" ||
            fail "$name $version does not install and type in the app $ref"
        typed=yes
    done
    if [ -n "$typed" ]; then echo "$name $version installs and types"
    elif older "$min_app" "$first" && [ -z "${APP_REFS:-}" ]; then
        warn "$name $version was typed with in no app here. Do it by hand before it is published."
    else fail "$name $version was typed with in no app"; fi
done
