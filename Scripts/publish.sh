#!/bin/bash
# Publishes the packs that packs.yml built from main, or takes one back. For the owner's Mac, where the signing key is. It
# builds nothing and starts no app. If it stops, start it again the same way: it goes on where it was.
#   Scripts/publish.sh [--approved NAME-VERSION]...     publishes what the run of this commit built
#   Scripts/publish.sh --withdraw NAME-VERSION          takes a version out of the index; its release stays
# A pack in which more than words changed is published only with --approved and its name and version. Ends with 0 when the
# users get exactly the committed index, 3 when it waits for --approved, 2 for a wrong call, 1 for everything else.
#
# For a dry run on a copy of the repository: --test-key FILE as the first option, with PUBLISH_REPOSITORY=OWNER/NAME and
# PUBLISH_SITE=<address> of the copy. PUBLISH_WAIT and PUBLISH_POLL are the seconds to wait in all and between two looks.
set -euo pipefail

REAL_REPOSITORY=MicroZ-LLC/AllInOneIME-languages
REAL_SITE=https://languages.allinoneime.com
REAL_DOWNLOADS=https://allinoneime.com/download
INDEX_FILES="packs.json packs.json.sig coding-packs.json coding-packs.json.sig"
# The python that reads gh's answers.
PICK_RUN="
ours = [r for r in d if r['headSha'] == sys.argv[2] and r['headBranch'] == 'main' and r['event'] in ('push', 'workflow_dispatch')]
good = [r for r in ours if r['status'] == 'completed' and r['conclusion'] == 'success']
print(good[0]['databaseId'] if good else 'running' if any(r['status'] != 'completed' for r in ours) else 'red' if ours else 'none')"
PICK_FILES="
found = [a for a in d['artifacts'] if a['name'] == 'packs']
print('none' if not found else 'expired' if found[0].get('expired') else 'there')"
RELEASE_STATE="
found = [r for r in d if r['tagName'] == sys.argv[2]]
print('none' if not found else 'draft' if found[0]['isDraft'] else 'there')"
CHECK_STATE="
checks = [c for c in d['statusCheckRollup'] or [] if c.get('name') == 'index']
done = [c for c in checks if c.get('status') == 'COMPLETED']
held = d.get('mergeStateStatus') in ('BLOCKED', 'UNKNOWN')
failed = [c for c in d['statusCheckRollup'] or [] if c.get('conclusion') in ('FAILURE', 'CANCELLED', 'TIMED_OUT', 'ACTION_REQUIRED', 'STARTUP_FAILURE')]
print('closed' if d['state'] != 'OPEN' else 'waiting' if d['headRefOid'] != sys.argv[2] else
      'red' if any(c.get('conclusion') != 'SUCCESS' for c in done) or held and failed else
      'waiting' if not checks or len(done) < len(checks) else 'held' if held else 'green')"
export GH_PROMPT_DISABLED=1 GH_PAGER=cat LC_ALL=C

fail() { echo "✗ $*" >&2; exit 1; }
step() { echo "== $*"; }
usage() { sed -n '4,5p' "$0" | sed 's/^# */usage: /' >&2; exit 2; }
# json FILE CODE: python that has the file's content in d.
json() { python3 -B -c "import json, sys
d = json.load(open(sys.argv[1], encoding='utf-8'))
$2" "$1" ${3:+"$3"} ${4:+"$4"}; }

cleanup() {
    [ -n "${work:-}" ] || return 0
    git -C "$root" worktree remove --force "$work/tree" 2>/dev/null || true
    rm -rf "${work:?}"
    git -C "$root" worktree prune 2>/dev/null || true
}

# Are the changes between two commits only a publication: entries and indexes?
publication() { # FROM TO
    local names
    names=$(git diff --name-only "$1" "$2") || return 1
    [ -n "$names" ] && ! echo "$names" | grep -Ev '^(entries/.*|(coding-)?packs\.json(\.sig)?)$' >/dev/null
}

need_clean_main() {
    local head main changes
    changes=$(git status --porcelain) || fail "git status failed: this clone's changes cannot be read"
    [ -z "$changes" ] || fail "this clone has changes: commit or remove them, then start again"
    git fetch -q origin "+refs/heads/main:refs/remotes/origin/main" || fail "origin cannot be read"
    head=$(git rev-parse HEAD) main=$(git rev-parse origin/main)
    [ "$head" != "$main" ] || return 0
    # This script itself may have stopped right after its pull request was merged.
    if git merge-base --is-ancestor "$head" "$main" && publication "$head" "$main"; then
        git merge -q --ff-only origin/main
        echo "This clone took over the last publication from origin/main."
        return 0
    fi
    fail "this clone is not at origin/main: git switch main && git pull, then start again"
}

# The versions in versions.mk that are neither published nor withdrawn.
unpublished() {
    local name version
    sed -n 's/^\([A-Z0-9_]*\)_VERSION := \(.*\)$/\1 \2/p' versions.mk | while read -r name version; do
        case $name in ZH_PINYIN | KO_HANGUL | HI_PHONETIC) ;; CODING_*) name=${name#CODING_} ;; *) continue ;; esac
        name=$(echo "$name" | tr 'A-Z_' 'a-z-')
        used "$name-$version" || echo "$name-$version"
    done
}
used() { [ -e "entries/packs/$1.json" ] || [ -e "entries/coding/$1.json" ] || [ -e "entries/withdrawn/$1.json" ]; }

# Sets run to a successful run of packs.yml of this commit on main.
find_run() {
    local commit
    commit=$(git rev-parse HEAD)
    gh run list -R "$repository" --workflow packs.yml --commit "$commit" --limit 50 \
        --json databaseId,headSha,headBranch,event,status,conclusion > "$work/runs.json" || fail "gh cannot list the runs of packs.yml"
    run=$(json "$work/runs.json" "$PICK_RUN" "$commit")
    case $run in
        running) fail "the run of packs.yml for $commit is not finished: wait for it, then start again" ;;
        red) fail "the run of packs.yml for $commit failed: nothing is published from it" ;;
        none) fail "packs.yml has no run on main, by a push or by hand, for $commit: start one with gh workflow run packs.yml" ;;
        *[!0-9]*) fail "gh named no run" ;;
    esac
}

# Downloads what the run kept into $work/run. Returns 1 if it built nothing.
take_run() {
    local state
    gh api "repos/$repository/actions/runs/$run/artifacts" > "$work/artifacts.json" || fail "gh cannot list the files of run $run"
    state=$(json "$work/artifacts.json" "$PICK_FILES")
    [ "$state" != none ] || return 1
    [ "$state" = there ] || fail "GitHub no longer has the files of run $run: start a new one with gh workflow run packs.yml"
    mkdir "$work/run"
    gh run download "$run" -R "$repository" --name packs --dir "$work/run" || fail "the files of run $run cannot be downloaded"
}

# Reads one pack of the run into kind, name, version, min_app, sha, size, url, label, archive and tag, and checks it.
read_pack() { # ENTRY_FILE
    local line found
    line=$(python3 -B Scripts/entries.py show "$1") || fail "the run has a bad entry"
    IFS=$'\t' read -r kind name version min_app sha size url <<< "$line"
    label=$name-$version archive=${1%.entry} tag=$name-$version
    [ "$kind" = packs ] || tag=coding-$label
    ! used "$label" || fail "$label is in entries/ or entries/withdrawn/ already: a number is never used again. Raise the version in versions.mk"
    [ -f "$archive" ] || fail "the run has no archive for $label"
    found=$(shasum -a 256 "$archive" | cut -d' ' -f1)
    [ "$found" = "$sha" ] && [ "$(($(wc -c < "$archive")))" = "$size" ] ||
        fail "$label: the archive's SHA-256 is $found, but its entry says $sha"
    case $url in
        "$REAL_DOWNLOADS/$(basename "$archive")") ;;
        */download/"$(basename "$archive")") [ -n "$test_key" ] || fail "$label: the address $url is not on $REAL_DOWNLOADS" ;;
        *) fail "$label: the address $url is not the one of its download" ;;
    esac
}

changes_of() { echo "$work/run/$label.changes.txt"; }

make_tree() { git worktree prune; git worktree add -q --detach "$work/tree" HEAD; }
check_tree() { python3 -B Scripts/entries.py check "$work/tree/entries" || fail "$1"; }

# The GitHub release with the archive. One that is there must hold the same bytes.
release() {
    local file state assets
    file=$(basename "$archive")
    gh release list -R "$repository" --limit 1000 --json tagName,isDraft > "$work/releases.json" || fail "gh cannot list the releases"
    state=$(json "$work/releases.json" "$RELEASE_STATE" "$tag")
    if [ "$state" = none ]; then
        step "GitHub release $tag"
        gh release create "$tag" "$archive" -R "$repository" --target "$(git rev-parse HEAD)" --title "$name $version" \
            --notes "For AllInOneIME $min_app and later. The app downloads it." || fail "the release $tag was not made: start again"
    else
        step "GitHub release $tag is there already"
        gh release view "$tag" -R "$repository" --json assets > "$work/release.json" || fail "gh cannot read the release $tag"
        assets=$(json "$work/release.json" "print('yes' if any(a['name'] == sys.argv[2] for a in d['assets']) else 'no')" "$file")
        [ "$assets" = yes ] || gh release upload "$tag" "$archive" -R "$repository" || fail "the archive was not uploaded to $tag: start again"
    fi
    rm -rf "$work/back" && mkdir "$work/back"
    gh release download "$tag" -R "$repository" --pattern "$file" --dir "$work/back" || fail "$file cannot be read back from the release $tag"
    cmp -s "$archive" "$work/back/$file" ||
        fail "the release $tag holds other bytes than run $run built. Nothing was replaced. Look at it, then raise the version"
    [ "$state" != draft ] || gh release edit "$tag" -R "$repository" --draft=false || fail "the draft $tag was not published"
}

# The users download from the site, not from the release: it must serve the same bytes before an index names them.
on_site() {
    local file
    file=$(basename "$archive")
    step "Download $url"
    rm -rf "$work/served" && mkdir "$work/served"
    curl -fsSL --retry 3 --max-time 900 --max-filesize "$size" -o "$work/served/$file" "$url" ||
        fail "$url does not answer with the pack. Nothing was signed. Put $file from the release $tag on the site (README.md, \"Publish\"), then start again"
    cmp -s "$archive" "$work/served/$file" ||
        fail "$url answers with other bytes than run $run built. Nothing was signed. Correct the file on the site, then start again"
}

sign() { # KIND
    local coding=""
    [ "$1" = packs ] || coding=--coding
    if [ -n "$test_key" ]; then
        swift "$work/tree/Scripts/build-packs-index.swift" --test-key "$test_key" $coding "$work/tree" > "$work/signed"
        public_key=$(sed -n 's/^test public key: //p' "$work/signed")
        [ -n "$public_key" ] || fail "the signing script named no test key"
        grep -v '^test public key' "$work/signed" || true
    else
        swift "$work/tree/Scripts/build-packs-index.swift" $coding "$work/tree"
    fi
}

# Signs the indexes of $work/tree and brings them to main by a pull request.
publish_index() { # TITLE BRANCH KIND...
    local title=$1 branch=$2 kind commit pull state deadline
    shift 2
    step "Sign the index"
    # The test key has signed neither index yet.
    [ -z "$test_key" ] || set -- packs coding
    for kind in "$@"; do sign "$kind" || fail "the index was not signed"; done
    python3 -B Scripts/check-index.py --dir "$work/tree" --entries "$work/tree/entries" ${public_key:+--public-key "$public_key"} ||
        fail "the signed index is not right: nothing was pushed"

    step "Pull request: $title"
    git -C "$work/tree" add -A
    git -C "$work/tree" commit -q -m "$title"
    publication HEAD "$(git -C "$work/tree" rev-parse HEAD)" || fail "the pull request would change more than entries/ and the indexes"
    commit=$(git -C "$work/tree" rev-parse HEAD)
    git -C "$work/tree" push -q --force origin "$commit:refs/heads/$branch" || fail "the branch $branch was not pushed"
    gh pr list -R "$repository" --head "$branch" --base main --state open --json number,isCrossRepository > "$work/pulls.json" || fail "gh cannot list the pull requests"
    pull=$(json "$work/pulls.json" "print(next((p['number'] for p in d if not p.get('isCrossRepository')), ''))")
    if [ -z "$pull" ]; then
        pull=$(gh pr create -R "$repository" --head "$branch" --base main --title "$title" \
            --body "Made by Scripts/publish.sh. The check \`index\` looks at the signature, entries/ and every address.") || fail "the pull request was not made"
        pull=${pull##*/}
    fi
    case $pull in '' | *[!0-9]*) fail "gh named no pull request" ;; esac

    step "Wait for the checks of pull request $pull"
    began=$(date +%s)
    while :; do
        state=waiting
        if gh pr view "$pull" -R "$repository" --json state,headRefOid,statusCheckRollup,mergeStateStatus > "$work/pull.json"; then
            state=$(json "$work/pull.json" "$CHECK_STATE" "$commit")
        fi
        case $state in
            green) break ;;
            red) fail "a check of pull request $pull failed: see what it says. Nothing was merged" ;;
            closed) fail "pull request $pull was closed or merged by somebody else: look at it, then start again" ;;
        esac
        allowed=$limit
        [ "$state" != held ] || allowed=$((limit * 4)) # another check that main asks for may build a pack
        [ $(($(date +%s) - began)) -lt "$allowed" ] || fail "the checks of pull request $pull did not end in $allowed seconds: start again later"
        sleep "$poll"
    done
    gh pr merge "$pull" -R "$repository" --squash --match-head-commit "$commit" || fail "pull request $pull was not merged: see why, then start again"

    deadline=$(($(date +%s) + limit))
    while :; do
        git fetch -q origin "+refs/heads/main:refs/remotes/origin/main" || true
        if git diff --quiet "$commit" origin/main -- entries packs.json packs.json.sig coding-packs.json coding-packs.json.sig; then break; fi
        [ "$(date +%s)" -lt "$deadline" ] || fail "main does not have the signed index after the merge: look at pull request $pull"
        sleep "$poll"
    done
    git merge -q --ff-only origin/main || fail "this clone cannot follow origin/main: git pull, then start again"
    git push -q origin --delete "$branch" 2>/dev/null || true
}

# Until the site serves exactly what main has. Each file is kept 5 minutes there, on its own.
wait_served() {
    local file other deadline
    step "Wait until $site serves the committed index"
    mkdir -p "$work/want" "$work/got"
    for file in $INDEX_FILES; do git show "HEAD:$file" > "$work/want/$file"; done
    deadline=$(($(date +%s) + limit))
    while :; do
        other=""
        for file in $INDEX_FILES; do
            rm -f "$work/got/$file"
            if curl -fsS --max-time 30 -o "$work/got/$file" "$site/$file" 2>/dev/null && cmp -s "$work/want/$file" "$work/got/$file"; then continue; fi
            other="$other $file"
        done
        if [ -z "$other" ]; then echo "✓ $site serves exactly the committed index"; return 0; fi
        [ "$(date +%s)" -lt "$deadline" ] ||
            fail "after $limit seconds $site still serves other bytes than main has:$other. The index is merged; start this script again to look once more"
        sleep "$poll"
    done
}

withdraw() { # LABEL
    local kind=""
    for kind in packs coding ""; do [ -z "$kind" ] || [ ! -f "entries/$kind/$1.json" ] || break; done
    if [ -z "$kind" ]; then
        [ -f "entries/withdrawn/$1.json" ] || fail "$1 is not in entries/: nothing to withdraw"
        echo "$1 is withdrawn already."
    else
        make_tree
        mkdir -p "$work/tree/entries/withdrawn"
        mv "$work/tree/entries/$kind/$1.json" "$work/tree/entries/withdrawn/$1.json"
        check_tree "$1 cannot be withdrawn: see above. Nothing was changed"
        publish_index "Withdraw $1" "withdraw-$1" "$kind"
    fi
    wait_served
    echo "$1 is not offered any more. Its GitHub release stays. The way back for people who have it is a higher version."
}

publish() { # APPROVED_LABELS (one text, with a space before and after each)
    local approved=$1 labels="" kinds="" waiting="" untyped="" entry one
    if publication HEAD^ HEAD && [ -z "$(unpublished)" ]; then
        echo "Every version in versions.mk is published or withdrawn, and this commit is the last publication."
        wait_served
        return 0
    fi
    find_run
    step "Run $run of packs.yml"
    if ! take_run || ! ls "$work"/run/*.entry >/dev/null 2>&1; then
        echo "The run built nothing: there is nothing to publish."
        wait_served
        return 0
    fi
    for entry in "$work"/run/*.entry; do
        read_pack "$entry"
        [ -f "$(changes_of)" ] || fail "the run has no list of changes for $label"
        labels="$labels $label"
        case " $kinds " in *" $kind "*) ;; *) kinds="$kinds $kind" ;; esac
        if [ "$(tail -n 1 "$(changes_of)")" != "words-only: yes" ]; then
            case $approved in *" $label "*) ;; *) waiting="$waiting $label"; cat "$(changes_of)" ;; esac
        fi
        if [ "$kind" = packs ] && [ "$(printf '%s\n0.7.9\n' "$min_app" | sort -t. -k1,1n -k2,2n -k3,3n | head -n 1)" != 0.7.9 ]; then
            echo "Note: $label goes to apps before 0.7.9, which packs.yml cannot type with. README.md says how to test that by hand."
            case $approved in *" $label "*) ;; *) untyped="$untyped $label" ;; esac
        fi
    done
    for one in $approved; do
        case "$labels " in *" $one "*) ;; *) fail "--approved $one: this run built$labels" ;; esac
    done
    if [ -n "$waiting" ]; then
        echo "More than words changed in:$waiting. Nothing was published. If that is all right, start again with:"
        [ -z "$untyped" ] || echo "(No app has typed with:$untyped. Test by hand first.)"
        for one in $(printf '%s\n' $approved $waiting $untyped | awk '!seen[$0]++'); do printf ' --approved %s' "$one"; done |
            sed 's|^|  Scripts/publish.sh|'
        echo
        exit 3
    fi

    make_tree
    for entry in "$work"/run/*.entry; do
        read_pack "$entry"
        cp "$entry" "$work/tree/entries/$kind/$label.json"
    done
    check_tree "with these entries the index would not be signed: nothing was published"
    if [ -n "$untyped" ]; then
        echo "No app has typed with:$untyped. Nothing was published. After the test by hand, start again with:"
        for one in $approved $untyped; do printf ' --approved %s' "$one"; done | sed 's|^|  Scripts/publish.sh|'
        echo
        exit 3
    fi
    for entry in "$work"/run/*.entry; do read_pack "$entry"; release; done
    for entry in "$work"/run/*.entry; do read_pack "$entry"; on_site; done
    # shellcheck disable=SC2086 # one word each
    publish_index "Publish$(echo "$labels" | sed 's/ /, /g; s/^,//')" "publish$(echo "$labels" | tr ' +#' '---')" $kinds
    wait_served
    echo "Published:$labels. Now install it once from the public address on another Mac: README.md, \"Publish\"."
}

main() {
    local approved=" " withdrawn="" origin tool
    test_key="" public_key="" work=""
    while [ $# -gt 0 ]; do
        case $1 in
            --test-key) [ $# -ge 2 ] || usage; test_key=$2; shift 2 ;;
            --approved) [ $# -ge 2 ] || usage; approved="$approved$2 "; shift 2 ;;
            --withdraw) [ $# -ge 2 ] && [ -z "$withdrawn" ] || usage; withdrawn=$2; shift 2 ;;
            *) usage ;;
        esac
    done
    [ -z "$withdrawn" ] || [ "$approved" = " " ] || usage
    for one in $approved $withdrawn; do
        echo "$one" | grep -Eq '^[a-z0-9][a-z0-9+#-]*-[0-9]+(\.[0-9]+){2,3}$' || { echo "✗ $one is not a name and version like zh-pinyin-1.2.0" >&2; exit 2; }
    done
    for tool in git gh curl python3 swift shasum; do command -v "$tool" >/dev/null || fail "$tool is not installed"; done

    limit=${PUBLISH_WAIT:-1800} poll=${PUBLISH_POLL:-15}
    repository=${PUBLISH_REPOSITORY:-$REAL_REPOSITORY} site=${PUBLISH_SITE:-$REAL_SITE}
    root=$(cd "$(dirname "$0")/.." && pwd)
    cd "$root"
    origin=$(git remote get-url origin) || fail "this is not a clone: it has no origin"
    case $origin in
        *github.com*[:/]"$REAL_REPOSITORY" | *github.com*[:/]"$REAL_REPOSITORY".git) origin=real ;;
    esac
    if [ -z "$test_key" ]; then
        [ "$origin" = real ] && [ "$repository" = "$REAL_REPOSITORY" ] && [ "$site" = "$REAL_SITE" ] ||
            fail "the real key is only for $REAL_REPOSITORY and $REAL_SITE. For a dry run give --test-key FILE"
    else
        [ "$origin" != real ] && [ "$repository" != "$REAL_REPOSITORY" ] && [ "$site" != "$REAL_SITE" ] ||
            fail "a test key must not reach the real repository: clone a copy, and set PUBLISH_REPOSITORY and PUBLISH_SITE"
        case $test_key in /*) ;; *) test_key=$OLDPWD/$test_key ;; esac
    fi

    need_clean_main
    trap cleanup EXIT
    trap 'exit 1' INT TERM
    work=$(mktemp -d "${TMPDIR:-/tmp}/publish.XXXXXX")
    if [ -n "$withdrawn" ]; then withdraw "$withdrawn"; else publish "$approved"; fi
}

# In a function, so that the merge of a newer version of this file does not change what runs.
main "$@"
exit 0
