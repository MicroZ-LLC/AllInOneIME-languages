#!/usr/bin/env python3
"""Reads and checks the entries of the published packs (entries/): what the signed indexes are made from.

  entries.py check [DIR]                     every rule; says what is wrong and exits with 1
  entries.py list packs|coding [DIR]         every rule, then the entries of that index as JSON, in the index's order
  entries.py show FILE                       one entry: kind, name, version, minimum app, SHA-256, size, address (tabs between)
  entries.py last NAME VERSION [DIR]         the last published version before VERSION, as `show` prints it, or nothing
  entries.py offered NAME APP_VERSION [DIR]  the version that app gets, or nothing

DIR is entries/ of this repository if it is not given. A wrong call exits with 2.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = {
    "packs": {"id": str, "installedSize": int, "minAppVersion": str, "sha256": str, "size": int, "upstream": str,
              "url": str, "version": str},
    "coding": {"language": str, "minAppVersion": str, "sha256": str, "size": int, "title": str, "url": str,
               "version": str},
}
NAME_KEY = {"packs": "id", "coding": "language"}
# The apps that must always find a pack, and the first app that can go back by itself from a bad pack.
OLDEST_PACK_APP, OLDEST_CODING_APP, FIRST_SAFE_APP = "0.6.2", "0.6.7", "0.7.9"
INPUT_PACKS = {"zh-pinyin": "Chinese", "ko-hangul": "Korean", "hi-phonetic": "Hindi"}
VERSION = re.compile(r"(0|[1-9][0-9]{0,5})(\.(0|[1-9][0-9]{0,5})){2,3}")


class Bad(Exception):
    pass


def is_version(text):
    return isinstance(text, str) and VERSION.fullmatch(text) is not None


def number(version):
    """A version to compare with: 1.2 follows 1.1.9, and 0.7.1.1 follows 0.7.1."""
    parts = [int(part) for part in version.split(".")]
    return parts + [0] * (4 - len(parts))


def name_of(entry):
    return entry["id"] if "id" in entry else entry["language"]


def label(entry):
    return "%s-%s" % (name_of(entry), entry["version"])


def unique(pairs):
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise Bad("a key is there twice")
    return dict(pairs)


def read(path):
    """One entry file: (kind, entry). Raises Bad."""
    if os.path.islink(path) or not os.path.isfile(path):
        raise Bad("%s: not a file" % path)
    try:
        with open(path, encoding="utf-8") as file:
            entry = json.load(file, object_pairs_hook=unique)
    except (ValueError, Bad) as error:
        raise Bad("%s: not a JSON entry (%s)" % (path, error))
    if not isinstance(entry, dict) or ("id" in entry) == ("language" in entry):
        raise Bad("%s: not a pack entry: it needs either \"id\" (input language) or \"language\" (coding)" % path)
    kind = "packs" if "id" in entry else "coding"
    if "minAppVersion" not in entry:
        raise Bad("%s: the minimum app (minAppVersion) is missing: an app would read that as \"every app\"" % path)
    if not is_version(entry["minAppVersion"]):
        raise Bad("%s: the minimum app %r is not three or four numbers, like 0.7.9" % (path, entry["minAppVersion"]))
    wanted = KEYS[kind]
    if set(entry) != set(wanted):
        raise Bad("%s: missing keys: %s; unknown keys: %s" % (
            path, ", ".join(sorted(set(wanted) - set(entry))) or "none", ", ".join(sorted(set(entry) - set(wanted))) or "none"))
    for key, type_ in wanted.items():
        if type(entry[key]) is not type_ or (type_ is int and entry[key] <= 0) or entry[key] == "":
            raise Bad("%s: %s is not a %s" % (path, key, "number above 0" if type_ is int else "text"))
        if type_ is str and any(ord(char) < 32 or ord(char) == 127 for char in entry[key]):
            raise Bad("%s: %s has a control character" % (path, key))
    if not re.fullmatch(r"[a-z0-9][a-z0-9+#-]{0,31}", name_of(entry)):
        raise Bad("%s: %r is not a pack's name (small letters, digits, + # -)" % (path, name_of(entry)))
    if not is_version(entry["version"]):
        raise Bad("%s: the version %r is not three or four numbers, like 1.2.0" % (path, entry["version"]))
    if not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
        raise Bad("%s: sha256 is not 64 small hex digits" % path)
    url = entry["url"]
    if " " in url or not (url.startswith("https://") or ":" not in url):
        raise Bad("%s: the address %r is not https" % (path, url))
    return kind, entry


def files(folder):
    """The entry files of a folder; names that begin with a dot are left out."""
    if not os.path.isdir(folder):
        return []
    return [os.path.join(folder, name) for name in sorted(os.listdir(folder)) if not name.startswith(".")]


def load(directory):
    """Every entry: ({"packs": [...], "coding": [...]}, withdrawn, problems)."""
    found, withdrawn, problems, seen = {"packs": [], "coding": []}, [], [], {}
    if not os.path.isdir(directory):
        return found, withdrawn, ["%s: no such folder" % directory]
    for path in files(directory):
        if os.path.basename(path) not in ("packs", "coding", "withdrawn") or not os.path.isdir(path):
            problems.append("%s: entries belong in packs/, coding/ or withdrawn/" % path)
    for folder in ("packs", "coding", "withdrawn"):
        for path in files(os.path.join(directory, folder)):
            try:
                kind, entry = read(path)
            except Bad as error:
                problems.append(str(error))
                continue
            if folder != "withdrawn" and folder != kind:
                problems.append("%s: this entry belongs in %s/" % (path, kind))
                continue
            if os.path.basename(path) != label(entry) + ".json":
                problems.append("%s: the file must be called %s.json" % (path, label(entry)))
            same = (name_of(entry), tuple(number(entry["version"])))
            if same in seen:
                problems.append("%s: this number is used already by %s; a number is never used again" % (path, seen[same]))
            seen.setdefault(same, path)
            (withdrawn if folder == "withdrawn" else found[kind]).append(entry)
    both = {name_of(entry) for entry in found["packs"]} & {name_of(entry) for entry in found["coding"]}
    problems += ["%s is the name of an input language and of a coding language" % name for name in sorted(both)]
    for entries in found.values():
        # As the index always had it: by name, and in a name the higher version first (compared as text).
        entries.sort(key=lambda entry: entry["version"], reverse=True)
        entries.sort(key=name_of)
    return found, withdrawn, problems


def fits(entry, app):
    return number(entry["minAppVersion"]) <= number(app)


def newest(entries, name, app):
    """The entry of NAME that an app takes: the highest version whose minimum fits."""
    fitting = [entry for entry in entries if name_of(entry) == name and fits(entry, app)]
    return max(fitting, key=lambda entry: number(entry["version"])) if fitting else None


def rules(found):
    problems, addresses = [], {}
    for entry in found["packs"] + found["coding"]:
        first = addresses.setdefault(entry["url"], entry)
        if first is not entry:
            problems.append("%s has the address of %s" % (label(entry), label(first)))
    for entries in found.values():
        ordered = sorted(entries, key=lambda entry: (name_of(entry), number(entry["version"])))
        for before, after in zip(ordered, ordered[1:]):
            if name_of(before) == name_of(after) and number(after["minAppVersion"]) < number(before["minAppVersion"]):
                problems.append("%s is for app %s, but the lower version %s needs %s: the minimum app must not go down" % (
                    label(after), after["minAppVersion"], before["version"], before["minAppVersion"]))
    for entry in found["packs"]:
        if number(entry["minAppVersion"]) < number(FIRST_SAFE_APP) and number(entry["version"])[:2] not in ([1, 0], [1, 1]):
            problems.append("%s is for app %s: only 1.0.x and 1.1.x may go to an app before %s, which cannot go back by "
                            "itself from a bad pack" % (label(entry), entry["minAppVersion"], FIRST_SAFE_APP))
    for entry in found["coding"]:
        if number(entry["minAppVersion"]) < number(OLDEST_CODING_APP):
            problems.append("%s is for app %s: coding languages begin with app %s" % (
                label(entry), entry["minAppVersion"], OLDEST_CODING_APP))
    for name, language in INPUT_PACKS.items():
        if newest(found["packs"], name, OLDEST_PACK_APP) is None:
            problems.append("app %s would get no %s pack (%s): keep a version whose minimum app fits it" % (
                OLDEST_PACK_APP, language, name))
    if not any(fits(entry, OLDEST_CODING_APP) for entry in found["coding"]):
        problems.append("app %s would get no coding pack: keep a version whose minimum app fits it" % OLDEST_CODING_APP)
    return problems


def checked(directory):
    """The entries, if every rule holds; else the problems are printed and the script ends with 1."""
    found, withdrawn, problems = load(directory)
    # A file that cannot be read makes every other rule say things that are not so.
    problems = problems or rules(found)
    if problems:
        for problem in problems:
            print("✗ " + problem, file=sys.stderr)
        sys.exit(1)
    return found, withdrawn


def line(kind, entry):
    return "\t".join([kind, name_of(entry), entry["version"], entry["minAppVersion"], entry["sha256"], str(entry["size"]),
                      entry["url"]])


def usage():
    print(__doc__, file=sys.stderr)
    sys.exit(2)


def main(arguments):
    command, rest = (arguments[0] if arguments else ""), arguments[1:]
    wanted = {"check": 0, "list": 1, "show": 1, "last": 2, "offered": 2}.get(command)
    if wanted is None or not wanted <= len(rest) <= wanted + (command != "show"):
        usage()
    directory = rest[wanted] if len(rest) > wanted else os.path.join(ROOT, "entries")
    if command == "show":
        print(line(*read(rest[0])))
    elif command == "list":
        if rest[0] not in KEYS:
            usage()
        print(json.dumps(checked(directory)[0][rest[0]], ensure_ascii=False, sort_keys=True))
    elif command == "check":
        found, withdrawn = checked(directory)
        print("✓ %d input language and %d coding entries, %d withdrawn" % (
            len(found["packs"]), len(found["coding"]), len(withdrawn)))
    else:
        if not is_version(rest[1]):
            raise Bad("%r is not a version" % rest[1])
        found, _, problems = load(directory)
        if problems:
            raise Bad(problems[0])
        for kind, entries in found.items():
            if command == "offered":
                entry = newest(entries, rest[0], rest[1])
            else:
                lower = [e for e in entries if name_of(e) == rest[0] and number(e["version"]) < number(rest[1])]
                entry = max(lower, key=lambda e: number(e["version"])) if lower else None
            if entry:
                print(entry["version"] if command == "offered" else line(kind, entry))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Bad as error:
        print("✗ %s" % error, file=sys.stderr)
        sys.exit(1)
