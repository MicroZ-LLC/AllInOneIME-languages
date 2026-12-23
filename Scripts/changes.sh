#!/bin/bash
# Compares a new pack with the last published one: files, lines of each dictionary, and the full diff of scripts, schemas
# and everything else that is not words. The last line is `words-only: yes` or `words-only: no`.
#   Scripts/changes.sh                                     `make changes`: every pack in $BUILD/packs; writes *.changes.txt
#   Scripts/changes.sh OLD_FOLDER OLD_MIN_APP NEW_FOLDER NEW_MIN_APP     two unpacked packs; prints the comparison
# Yes means: the same minimum app, the same files, and changes only in cn_dicts/, en_dicts/, opencc/, build/ and pack.json.
set -euo pipefail
export LC_ALL=C
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/changes.XXXXXX")
trap 'rm -rf "${work:?}"' EXIT

files() { (cd "$1" && find . ! -type d | sed 's|^\./||' | sort); }

compare() { # OLD_FOLDER OLD_MIN_APP NEW_FOLDER NEW_MIN_APP
    local old=$1 new=$3 only=yes file
    if [ "$2" = "$4" ]; then echo "Minimum app: $4, as before"; else echo "Minimum app: $2 before, $4 now"; only=no; fi
    files "$old" > "$work/old"
    files "$new" > "$work/new"
    comm -13 "$work/old" "$work/new" > "$work/added"
    comm -23 "$work/old" "$work/new" > "$work/gone"
    if [ -s "$work/added" ]; then echo "Files added:"; sed 's/^/  /' "$work/added"; only=no; fi
    if [ -s "$work/gone" ]; then echo "Files gone:"; sed 's/^/  /' "$work/gone"; only=no; fi

    : > "$work/diffs"
    comm -12 "$work/old" "$work/new" > "$work/both"
    echo "Files changed:"
    while IFS= read -r file; do
        if cmp -s "$old/$file" "$new/$file"; then continue; fi
        case $file in
            cn_dicts/* | en_dicts/* | opencc/* | build/* | pack.json) ;;
            *)
                only=no
                diff -u -L "last/$file" -L "new/$file" "$old/$file" "$new/$file" >> "$work/diffs" || true ;;
        esac
        case $file in
            build/* | *.bin | *.db) echo "  $file" ;;
            *)
                sort "$old/$file" > "$work/a"
                sort "$new/$file" > "$work/b"
                echo "  $file: $(($(comm -13 "$work/a" "$work/b" | wc -l))) lines added, $(($(comm -23 "$work/a" "$work/b" | wc -l))) gone" ;;
        esac
    done < "$work/both"
    if [ -s "$work/diffs" ]; then
        echo
        # The bar keeps a line from being read as a command by GitHub's log; control characters could change a terminal.
        tr -d '\000-\010\013-\037\177' < "$work/diffs" | sed 's/^/| /'
        echo
    fi
    echo "words-only: $only"
}

if [ $# -eq 4 ]; then
    if [ ! -d "$1" ] || [ ! -d "$3" ]; then echo "error: $1 or $3 is not a folder" >&2; exit 2; fi
    compare "$1" "$2" "$3" "$4"
    exit 0
fi
if [ $# -ne 0 ] || [ -z "${BUILD:-}" ] || [ -z "${DOWNLOADS:-}" ]; then
    echo "usage: make changes, or Scripts/changes.sh OLD_FOLDER OLD_MIN_APP NEW_FOLDER NEW_MIN_APP" >&2
    exit 2
fi

found=""
for entry in "$BUILD"/packs/*.entry; do
    [ -f "$entry" ] || continue
    found=yes archive=${entry%.entry}
    line=$(python3 -B "$here/entries.py" show "$entry")
    IFS=$'\t' read -r kind name version min_app _ <<< "$line"
    report=$BUILD/packs/$name-$version.changes.txt
    last=$("$here/last-pack.sh" "$name" "$version" "$BUILD/entries" "$DOWNLOADS" "$work/last")
    if [ -z "$last" ]; then
        { echo "$name $version is the first version: there is nothing to compare it with"; echo "words-only: no"; } > "$report"
    else
        rm -rf "$work/pack"; mkdir "$work/pack"
        if [ "$kind" = coding ]; then cp "$archive" "$work/pack/$name.json"; else tar -xf "$archive" -C "$work/pack"; fi
        { echo "$name $version compared with ${last% *}"; compare "$work/last" "${last#* }" "$work/pack" "$min_app"; } > "$report"
    fi
    cat "$report"
done
[ -n "$found" ] || echo "Nothing to compare: no pack was built."
