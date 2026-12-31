#!/bin/bash
# Builds every pack version that versions.mk names and that is neither published nor withdrawn, into $BUILD/packs. Each
# pack comes with its entry (.entry). make calls it and gives it the values of versions.mk.
#   Scripts/build-packs.sh             what `make packs` runs
#   Scripts/build-packs.sh --lua-list  what `make lua-list` runs: writes zh-pinyin/lua.sha256 from the pinned rime-ice
# REBUILD=<name>-<version> builds that published version again, to compare it.
set -euo pipefail
export TZ=UTC LC_ALL=C
[ -n "${BUILD:-}" ] && [ -n "${DOWNLOADS:-}" ] && [ -n "${ENTRIES:-}" ] && [ -n "${VERSION_NAMES:-}" ] ||
    { echo "error: run it with make (make packs, make lua-list)" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
root=$(dirname "$here")
downloads_site=https://allinoneime.com/download
core_url=${CORE_REPOSITORY:-https://github.com/MicroZ-LLC/AllInOneIME-Core}
packs=$BUILD/packs work=$BUILD/work

fail() { echo "error: $*" >&2; exit 1; }
fetch() { "$here/fetch.sh" "$@"; }
# The value of versions.mk by its name.
value() { local name=$1; [ -n "${!name:-}" ] || fail "versions.mk has no $name"; echo "${!name}"; }
is_coding() { case $1 in zh-pinyin | ko-hangul | hi-phonetic) return 1 ;; *) return 0 ;; esac; }
# How a pack's names in versions.mk begin.
prefix() { if is_coding "$1"; then printf CODING_; fi; echo "$1" | tr 'a-z-' 'A-Z_'; }

# Every pack versions.mk names, one name in a line.
names() {
    local name
    echo zh-pinyin; echo ko-hangul; echo hi-phonetic
    for name in $VERSION_NAMES; do
        case $name in CODING_*_VERSION) name=${name#CODING_}; echo "${name%_VERSION}" | tr 'A-Z_' 'a-z-' ;; esac
    done
}

rime_ice() { # FOLDER: the pinned rime-ice, unpacked
    local zip=$DOWNLOADS/rime-ice-$RIME_ICE_TAG-full.zip
    fetch "https://github.com/iDvel/rime-ice/releases/download/$RIME_ICE_TAG/full.zip" "$RIME_ICE_SHA256" "$zip"
    rm -rf "${1:?}" && mkdir -p "$1"
    python3 -B "$here/unpack-zip.py" "$zip" "$1"
}

raw() { # OWNER/NAME COMMIT FILE SHA256 FOLDER: a file of a repository at a commit
    local file
    file=$DOWNLOADS/$(basename "$1")-$2-$3
    fetch "https://raw.githubusercontent.com/$1/$2/$3" "$4" "$file"
    mkdir -p "$5"
    cp "$file" "$5/$3"
}

archived() { # NAME COMMIT SHA256 FOLDER FILE...: files of rime/NAME's archive into FOLDER, its LICENSE and AUTHORS into FOLDER/NAME
    local name=$1 top=$1-$2 archive=$DOWNLOADS/$1-$2.tar.gz folder=$4 file files=()
    fetch "https://github.com/rime/$1/archive/$2.tar.gz" "$3" "$archive"
    shift 4
    for file in "$@"; do files+=("$top/$file"); done
    mkdir -p "$folder/$name"
    tar -xzf "$archive" -C "$folder" --strip-components 1 "${files[@]}"
    tar -xzf "$archive" -C "$folder/$name" --strip-components 1 "$top/LICENSE" "$top/AUTHORS"
}

zhuyin_and_wubi() { # FOLDER: Zhuyin's data, with Taiwan's words added to its dictionary, and Wubi's
    local own=$1 top=libchewing-data-$CHEWING_DATA_COMMIT archive=$DOWNLOADS/libchewing-data-$CHEWING_DATA_COMMIT.tar.gz
    local words=$work/libchewing-data
    archived rime-bopomofo "$RIME_BOPOMOFO_COMMIT" "$RIME_BOPOMOFO_SHA256" "$own" bopomofo.schema.yaml zhuyin.yaml
    archived rime-terra-pinyin "$RIME_TERRA_PINYIN_COMMIT" "$RIME_TERRA_PINYIN_SHA256" "$own" terra_pinyin.dict.yaml
    archived rime-stroke "$RIME_STROKE_COMMIT" "$RIME_STROKE_SHA256" "$own" stroke.schema.yaml stroke.dict.yaml
    archived rime-essay "$RIME_ESSAY_COMMIT" "$RIME_ESSAY_SHA256" "$own" essay.txt

    fetch "https://github.com/chewing/libchewing-data/archive/$CHEWING_DATA_COMMIT.tar.gz" "$CHEWING_DATA_SHA256" "$archive"
    rm -rf "${words:?}" && mkdir -p "$words" "$own/libchewing-data"
    tar -xzf "$archive" -C "$words" --strip-components 3 "$top/dict/chewing/tsi.csv"
    python3 -B "$here/merge-zhuyin-words.py" --spelling "$own/zhuyin.yaml" --essay "$own/essay.txt" --words "$words/tsi.csv" \
        --source "libchewing-data $CHEWING_DATA_COMMIT" --date "$ZHUYIN_MERGE_VERSION" "$own/terra_pinyin.dict.yaml" "$words/merged"
    mv "$words/merged" "$own/terra_pinyin.dict.yaml"
    # The word list has no license file: its own header is its notice.
    grep '^# dc:' "$words/tsi.csv" > "$own/libchewing-data/NOTICE"

    raw rime/rime-wubi "$RIME_WUBI_COMMIT" wubi86.schema.yaml "$RIME_WUBI_SCHEMA_SHA256" "$own"
    raw rime/rime-wubi "$RIME_WUBI_COMMIT" wubi86.dict.yaml "$RIME_WUBI_DICT_SHA256" "$own"
    raw rime/rime-wubi "$RIME_WUBI_COMMIT" LICENSE "$RIME_WUBI_LICENSE_SHA256" "$own/rime-wubi"
    raw rime/rime-wubi "$RIME_WUBI_COMMIT" AUTHORS "$RIME_WUBI_AUTHORS_SHA256" "$own/rime-wubi"
}

chinese_data() { # FOLDER VERSION: rime-ice with its tables built, Quick, the Cangjie shape codes, Zhuyin and Wubi
    local data=$1 stamp librime=$work/librime own=$work/zh-pinyin-own archive
    stamp=$(python3 -B "$here/pack-time.py" "$2")
    archive=$DOWNLOADS/$LIBRIME_TARBALL
    fetch "https://github.com/rime/librime/releases/download/$LIBRIME_VERSION/$LIBRIME_TARBALL" "$LIBRIME_SHA256" "$archive"
    rm -rf "${librime:?}" && mkdir -p "$librime"
    tar -xjf "$archive" -C "$librime"

    rime_ice "$data"
    cp "$root/zh-pinyin/default.custom.yaml" "$data/"
    # Rime writes this time into the tables it builds.
    touch -t "$stamp" "$data/default.custom.yaml"
    if ! DYLD_LIBRARY_PATH="$librime/dist/lib" "$librime/dist/bin/rime_deployer" --build \
        "$data" "$data" "$data/build" > "$work/rime-deployer.log" 2>&1; then
        tail -n 30 "$work/rime-deployer.log" | sed 's/^/| /' >&2
        fail "rime_deployer could not build the tables; all it said is in $work/rime-deployer.log"
    fi
    find "$data" -mindepth 1 -maxdepth 1 \( -name user.yaml -o -name installation.yaml -o -name '*.userdb' \) -exec rm -rf {} +
    [ -s "$data/build/rime_ice.table.bin" ] || fail "rime_deployer built no rime_ice.table.bin; see $work/rime-deployer.log"

    rm -rf "${own:?}" && mkdir -p "$own/lua"
    cp "$data/LICENSE" "$own/lua/LICENSE"
    raw rime/rime-quick "$RIME_QUICK_COMMIT" quick5.schema.yaml "$RIME_QUICK_SCHEMA_SHA256" "$own"
    raw rime/rime-quick "$RIME_QUICK_COMMIT" quick5.dict.yaml "$RIME_QUICK_DICT_SHA256" "$own"
    raw rime/rime-quick "$RIME_QUICK_COMMIT" quick5.supplement.dict.yaml "$RIME_QUICK_SUPPLEMENT_SHA256" "$own"
    raw rime/rime-quick "$RIME_QUICK_COMMIT" LICENSE "$RIME_QUICK_LICENSE_SHA256" "$own/rime-quick"
    raw rime/rime-quick "$RIME_QUICK_COMMIT" AUTHORS "$RIME_QUICK_AUTHORS_SHA256" "$own/rime-quick"
    raw rime/rime-cangjie "$RIME_CANGJIE_COMMIT" cangjie5.base.dict.yaml "$RIME_CANGJIE_BASE_SHA256" "$own"
    raw rime/rime-cangjie "$RIME_CANGJIE_COMMIT" LICENSE "$RIME_CANGJIE_LICENSE_SHA256" "$own/rime-cangjie"
    raw rime/rime-cangjie "$RIME_CANGJIE_COMMIT" AUTHORS "$RIME_CANGJIE_AUTHORS_SHA256" "$own/rime-cangjie"
    archive=$DOWNLOADS/rime-lua-aux-code-$AUX_CODE_COMMIT.tar.gz
    fetch "https://github.com/HowcanoeWang/rime-lua-aux-code/archive/$AUX_CODE_COMMIT.tar.gz" "$AUX_CODE_SHA256" "$archive"
    tar -xzf "$archive" -C "$own" --strip-components 1 "rime-lua-aux-code-$AUX_CODE_COMMIT/aux_code/cangjie5_quick_code.txt"
    zhuyin_and_wubi "$own"
    # What is not from rime-ice's zip has the time of this build: give it the fixed one.
    find "$own" "$data/build" -type f -exec touch -t "$stamp" {} +
    rsync -a "$own/" "$data/"
}

core_data() { # FOLDER: LanguagePacks/ and CodingPacks/ of the Core at CORE_COMMIT
    local git=$DOWNLOADS/AllInOneIME-Core.git
    case $CORE_COMMIT in *[!0]*) ;; *) fail "CORE_COMMIT in versions.mk is not set: put the commit of AllInOneIME-Core there" ;; esac
    [ -d "$git" ] || git init -q --bare "$git"
    if ! git -C "$git" cat-file -e "$CORE_COMMIT^{commit}" 2>/dev/null; then
        echo "Downloading $core_url at $CORE_COMMIT" >&2
        git -C "$git" fetch -q --depth 1 "$core_url" "$CORE_COMMIT" || fail "$core_url has no commit $CORE_COMMIT, or cannot be read"
    fi
    # The commit's name is a checksum of everything in it. Git checks it here, also for what was there already.
    git -C "$git" fsck --full --no-dangling >"$work/fsck.log" 2>&1 || fail "$git is damaged ($work/fsck.log): delete it and start again"
    rm -rf "${1:?}" && mkdir -p "$1"
    git -C "$git" archive "$CORE_COMMIT" LanguagePacks CodingPacks | tar -xf - -C "$1"
}

build_coding() { # LANGUAGE VERSION MIN_APP
    local name=$1 version=$2 min_app=$3 file=$work/core/CodingPacks/$1.json out=$packs/$1-$2.json title sha
    title=$(python3 -B "$here/check-pack.py" --coding "$file" "$name" "$version")
    cp "$file" "$out"
    chmod 644 "$out"
    sha=$(shasum -a 256 "$out" | cut -d' ' -f1)
    printf '{\n  "language": "%s",\n  "minAppVersion": "%s",\n  "sha256": "%s",\n  "size": %s,\n  "title": "%s",\n  "url": "%s",\n  "version": "%s"\n}\n' \
        "$name" "$min_app" "$sha" "$(($(wc -c < "$out")))" "$title" "$downloads_site/$name-$version.json" "$version" > "$out.entry"
    echo "Built $out, sha256 $sha"
}

if [ "${1:-}" = --lua-list ]; then
    rime_ice "$work/rime-ice"
    list=$root/zh-pinyin/lua.sha256
    { grep '^#' "$list"; python3 -B "$here/check-pack.py" --lua-list "$work/rime-ice"; } > "$work/lua.sha256"
    diff "$list" "$work/lua.sha256" || true
    cp "$work/lua.sha256" "$list"
    echo "Wrote zh-pinyin/lua.sha256 from rime-ice $RIME_ICE_TAG. Commit it only if you have read every script that changed."
    exit 0
fi
[ $# -eq 0 ] || { echo "usage: Scripts/build-packs.sh [--lua-list]" >&2; exit 2; }

rm -rf "${packs:?}" "${BUILD:?}/entries" "${BUILD:?}/last" "${work:?}"
mkdir -p "$packs" "$work" "$DOWNLOADS"
cp -R "$ENTRIES" "$BUILD/entries"
[ -z "${REBUILD:-}" ] || rm -f "$BUILD/entries/packs/$REBUILD.json" "$BUILD/entries/coding/$REBUILD.json" "$BUILD/entries/withdrawn/$REBUILD.json"

# The entries as they will be, with a stand-in for each pack still to be built: a wrong minimum app is found before the
# long build.
planned=$work/entries wanted="" labels=" "
zeros=0000000000000000000000000000000000000000000000000000000000000000
cp -R "$BUILD/entries" "$planned"
mkdir -p "$planned/packs" "$planned/coding"
for name in $(names); do
    version=$(value "$(prefix "$name")_VERSION")
    min_app=$(value "$(prefix "$name")_MIN_APP")
    label=$name-$version
    if [ -e "$BUILD/entries/packs/$label.json" ] || [ -e "$BUILD/entries/coding/$label.json" ] ||
        [ -e "$BUILD/entries/withdrawn/$label.json" ]; then continue; fi
    wanted="$wanted $name" labels="$labels$label "
    if is_coding "$name"; then
        printf '{"language":"%s","minAppVersion":"%s","sha256":"%s","size":1,"title":"-","url":"planned/%s","version":"%s"}\n' \
            "$name" "$min_app" "$zeros" "$label" "$version" > "$planned/coding/$label.json"
    else
        printf '{"id":"%s","installedSize":1,"minAppVersion":"%s","sha256":"%s","size":1,"upstream":"-","url":"planned/%s","version":"%s"}\n' \
            "$name" "$min_app" "$zeros" "$label" "$version" > "$planned/packs/$label.json"
    fi
done
if [ -n "${REBUILD:-}" ]; then
    case $labels in *" $REBUILD "*) ;; *) fail "REBUILD=$REBUILD: versions.mk does not name this version" ;; esac
fi
python3 -B "$here/entries.py" check "$planned" >/dev/null ||
    fail "with these versions and minimum apps the index would not be signed: correct versions.mk (or entries/)"
if [ -z "$wanted" ]; then
    echo "Nothing to build: every version in versions.mk is published or withdrawn."
    exit 0
fi

if [ "$wanted" != " zh-pinyin" ]; then core_data "$work/core"; fi
for name in $wanted; do
    version=$(value "$(prefix "$name")_VERSION")
    min_app=$(value "$(prefix "$name")_MIN_APP")
    if is_coding "$name"; then build_coding "$name" "$version" "$min_app"; continue; fi
    if [ "$name" = zh-pinyin ]; then
        data=$work/zh-pinyin upstream="rime-ice $RIME_ICE_TAG"
        chinese_data "$data" "$version"
    else
        data=$work/core/LanguagePacks/$name upstream=AllInOneIME
        [ -d "$data" ] || fail "AllInOneIME-Core has no LanguagePacks/$name at CORE_COMMIT"
    fi
    last=$BUILD/last/$name
    "$here/last-pack.sh" "$name" "$version" "$BUILD/entries" "$DOWNLOADS" "$last" >/dev/null
    [ -d "$last" ] || last=""
    "$here/make-language-pack.sh" "$data" "$name" "$version" "$min_app" "$upstream" \
        "$downloads_site/$name-$version.tar.xz" "$packs/$name-$version.tar.xz" ${last:+"$last"}
done
