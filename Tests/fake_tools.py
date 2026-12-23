"""The stand-ins for gh, curl and swift. support.py puts them in front of PATH; they answer from the files in $FAKE.

  gh      a small GitHub: runs, releases, pull requests and issues are in $FAKE/gh.json, the repository is $ORIGIN
  curl    answers with the pages in $FAKE/web.json, and for the site with what main has in $ORIGIN
  swift   does what Scripts/build-packs-index.swift does, with a true Ed25519 signature of a test key
"""
import base64
import json
import os
import sys

import plain

FAKE, ORIGIN = os.environ["FAKE"], os.environ["ORIGIN"]
STATE = os.path.join(FAKE, "gh.json")


def stop(text, code=1):
    print(text, file=sys.stderr)
    sys.exit(code)


def copy(path, other):
    plain.write(other, plain.read_bytes(path))


def git(*arguments):
    import subprocess
    done = subprocess.run([os.environ["REAL_GIT"], "-C", ORIGIN] + list(arguments), stdout=subprocess.PIPE)
    if done.returncode:
        stop("fake: git %s failed" % " ".join(arguments))
    return done.stdout


def options(arguments, plain=("--squash",)):
    """(words, options) of a gh call. An option this stand-in does not know the form of takes a value."""
    words, found, rest = [], {}, list(arguments)
    while rest:
        one = rest.pop(0)
        if "=" in one and one.startswith("--"):
            key, value = one.split("=", 1)
            found[key] = value
        elif one in plain:
            found[one] = True
        elif one.startswith("-"):
            found[{"-R": "--repo"}.get(one, one)] = rest.pop(0)
        else:
            words.append(one)
    return words, found


def gh(arguments):
    with open(STATE, encoding="utf-8") as file:
        before = file.read()
    state = json.loads(before)
    words, given = options(arguments)
    if words[0] == "api":
        answer = gh_api(state, words[1], given)
    else:
        answer = globals()["gh_%s_%s" % (words[0], words[1])](state, words[2:], given)
    if json.dumps(state) != before:
        plain.write(STATE, json.dumps(state))
    if answer is not None:
        print(answer if isinstance(answer, str) else json.dumps(answer))


def gh_api(state, path, given):
    if given.get("--method", "GET") != "GET":
        state.setdefault("changed", []).append([given["--method"], path])
        return None
    if path.startswith("repos/iDvel/rime-ice/releases"):
        return state["upstream"]
    if path.endswith("/artifacts"):
        return {"total_count": len(state["artifacts"]), "artifacts": state["artifacts"]}
    return stop("fake gh: no answer for %s" % path)


def gh_run_list(state, words, given):
    return state["runs"]


def gh_run_download(state, words, given):
    for name in os.listdir(os.path.join(FAKE, "run")):
        copy(os.path.join(FAKE, "run", name), os.path.join(given["--dir"], name))


def gh_release_list(state, words, given):
    return [{"tagName": tag, "isDraft": one["draft"]} for tag, one in state["releases"].items()]


def asset(tag, name):
    return os.path.join(FAKE, "assets", tag, name)


def gh_release_create(state, words, given):
    if words[0] in state["releases"]:
        stop("a release with the same tag name already exists: %s" % words[0])
    state["releases"][words[0]] = {"draft": False, "assets": [], "target": given["--target"]}
    gh_release_upload(state, words, given)


def gh_release_upload(state, words, given):
    release = state["releases"][words[0]]
    for path in words[1:]:
        name = os.path.basename(path)
        if name in release["assets"]:
            stop("asset under the same name already exists: %s" % name)
        copy(path, asset(words[0], name))
        release["assets"].append(name)


def gh_release_view(state, words, given):
    if words[0] not in state["releases"]:
        stop("release not found")
    return {"assets": [{"name": name} for name in state["releases"][words[0]]["assets"]]}


def gh_release_download(state, words, given):
    names = [name for name in state["releases"].get(words[0], {"assets": []})["assets"] if name == given["--pattern"]]
    if not names:
        stop("no assets match the file pattern")
    for name in names:
        copy(asset(words[0], name), os.path.join(given["--dir"], name))


def gh_release_edit(state, words, given):
    if given.get("--draft") == "false":
        state["releases"][words[0]]["draft"] = False


def gh_pr_list(state, words, given):
    """The newest first, and also the ones of forks: gh looks only at the branch's name. A pull request of the test's state
    that says nothing about "fork" is answered without isCrossRepository."""
    return [dict({"number": pull["number"]}, **({"isCrossRepository": pull["fork"]}
                                                if "fork" in pull and "isCrossRepository" in given["--json"].split(",") else {}))
            for pull in sorted(state["pulls"], key=lambda pull: -pull["number"])
            if pull["head"] == given["--head"] and pull["state"] == given["--state"].upper()]


def gh_pr_create(state, words, given):
    if [pull for pull in state["pulls"] if pull["head"] == given["--head"] and pull["state"] == "OPEN" and not pull.get("fork")]:
        stop("a pull request for branch %s already exists" % given["--head"])
    number = max([39] + [pull["number"] for pull in state["pulls"]]) + 1
    state["pulls"].append({"number": number, "head": given["--head"], "state": "OPEN", "title": given["--title"]})
    return "https://github.com/%s/pull/%d" % (given["--repo"], number)


def head_of(pull):
    return "7" * 40 if pull.get("fork") else git("rev-parse", "refs/heads/" + pull["head"]).decode().strip()


def gh_pr_view(state, words, given):
    """One of the state's checks after the other, the last one for ever. Each is up to three words: how the check `index` is,
    mergeStateStatus (without it the answer has none), and how the check `pack` ended (without it `pack` still runs)."""
    pull = next(one for one in state["pulls"] if str(one["number"]) == words[0])
    checks = state["checks"]
    now, merge_state, pack = ((checks.pop(0) if len(checks) > 1 else checks[0]).split() + ["", ""])[:3]
    rollup = [] if now == "none" else [{"name": "pack", "status": "COMPLETED" if pack else "IN_PROGRESS", "conclusion": pack}, {
        "name": "index", "status": "IN_PROGRESS" if now == "running" else "COMPLETED",
        "conclusion": {"green": "SUCCESS", "red": "FAILURE"}.get(now, "")}]
    head = head_of(pull)
    if state.get("stale"):
        # GitHub still shows the commit before the last push, and its check.
        state["stale"], head = state["stale"] - 1, "8" * 40
    answer = {"state": pull["state"], "headRefOid": head, "statusCheckRollup": rollup}
    if merge_state and "mergeStateStatus" in given["--json"].split(","):
        answer["mergeStateStatus"] = merge_state
    return answer


def gh_pr_merge(state, words, given):
    pull = next(one for one in state["pulls"] if str(one["number"]) == words[0])
    head = head_of(pull)
    if pull["state"] != "OPEN" or head != given["--match-head-commit"] or not given.get("--squash"):
        stop("fake gh: not mergeable")
    made = git("commit-tree", head + "^{tree}", "-p", "refs/heads/main", "-m", pull["title"]).decode().strip()
    git("update-ref", "refs/heads/main", made)
    pull["state"] = "MERGED"


def gh_issue_list(state, words, given):
    wanted = given.get("--state", "open")
    return [{"title": one["title"]} for one in state["issues"] if wanted in ("all", one["state"])]


def gh_issue_create(state, words, given):
    state["issues"].append({"title": given["--title"], "body": given["--body"], "state": "open"})
    return "https://github.com/%s/issues/1" % given["--repo"]


def curl(arguments):
    path, url = arguments[arguments.index("-o") + 1], arguments[-1]
    if url.startswith(plain.SITE + "/"):
        name, late = url[len(plain.SITE) + 1:], os.path.join(FAKE, "late")
        data = git("show", "main:" + name)
        if os.path.exists(late):
            left = int(plain.read(late))
            plain.write(late, str(left - 1))
            data = b"old\n" if left > 0 else data
    else:
        web = os.path.join(FAKE, "web.json")
        pages = json.loads(plain.read(web)) if os.path.exists(web) else {}
        if url not in pages:
            stop("curl: (22) The requested URL returned error: 404", 22)
        data = base64.b64decode(pages[url])
    cut = os.path.join(FAKE, "cut")
    if os.path.exists(cut):
        os.remove(cut)
        plain.write(path, data[:len(data) // 2])
        stop("curl: (18) transfer closed with outstanding read data remaining", 18)
    plain.write(path, data)


def swift(arguments):
    import subprocess
    script, rest, key_file = os.path.abspath(arguments[0]), arguments[1:], None
    folder = os.path.dirname(script)
    entries = os.path.join(os.path.dirname(folder), "entries")
    if rest[0] == "--test-key":
        key_file, rest = rest[1], rest[2:]
    if rest[0] == "--entries":
        entries, rest = rest[1], rest[2:]
    kind, name = ("coding", "coding-packs.json") if rest[0] == "--coding" else ("packs", "packs.json")
    done = subprocess.run(["python3", "-B", os.path.join(folder, "entries.py"), "list", kind, entries], stdout=subprocess.PIPE)
    if done.returncode:
        stop("the entries are not in order: nothing was signed")
    if key_file is None:
        stop("fake swift: there is no real key here")
    if not os.path.exists(key_file):
        plain.write(key_file, base64.b64encode(b"a test key and never another one"))
    data = plain.index_text(json.loads(done.stdout))
    public, signature = plain.sign(base64.b64decode(plain.read(key_file)), data)
    if os.path.exists(os.path.join(FAKE, "bad-signature")):
        signature = plain.sign(base64.b64decode(plain.read(key_file)), data + b"other")[1]
    if os.path.exists(os.path.join(FAKE, "stray-file")):
        plain.write(os.path.join(rest[-1], "Scripts/stray.sh"), "x")
    print("test public key: %s" % public)
    plain.write(os.path.join(rest[-1], name), data)
    plain.write(os.path.join(rest[-1], name + ".sig"), signature + "\n")


def main(arguments):
    {"gh": gh, "curl": curl, "swift": swift}[arguments[0]](arguments[1:])
