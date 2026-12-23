#!/usr/bin/env python3
"""Checks the content of a language pack before it is packed: what the app refuses, and what would harm people who have
an earlier version. Says everything that is wrong and exits with 1.

  check-pack.py FOLDER NAME VERSION MIN_APP [LAST_FOLDER]     LAST_FOLDER: the last published version, unpacked
  check-pack.py --coding FILE LANGUAGE VERSION                a coding language's file: prints its title
  check-pack.py --lua-list FOLDER                             prints FOLDER's scripts as zh-pinyin/lua.sha256 has them

The lists it reads are zh-pinyin/lua.sha256 and zh-pinyin/files.txt.
"""
import difflib
import hashlib
import json
import os
import re
import stat
import sys

import entries

LISTS = os.path.join(entries.ROOT, "zh-pinyin")
CODE = {".lua", ".dylib", ".so", ".bundle", ".app", ".framework", ".sh", ".py", ".js", ".rb", ".pl", ".command", ".plugin",
        ".exe", ".dll", ".com", ".bat", ".cmd", ".ps1", ".psm1", ".vbs", ".wsf", ".hta", ".msi", ".scr", ".lnk"}
# How programs begin: a script's #!, ELF, Mach-O (thin and universal, both byte orders).
PROGRAM = (b"#!", b"\x7fELF", b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe",
           b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf")
# What the app itself puts into the pack's folder. The pack's own file would win over the app's.
APP_OWNS = {"lua/aux_code.lua", "lua/allinoneime_removed.lua",
            "bopomofo.schema.yaml", "zhuyin.yaml", "terra_pinyin.dict.yaml", "stroke.schema.yaml", "stroke.dict.yaml", "essay.txt",
            "wubi86.schema.yaml", "wubi86.dict.yaml"}
SHUANGPIN = ["double_pinyin%s.schema.yaml" % end for end in ("", "_abc", "_flypy", "_jiajia", "_mspy", "_sogou", "_ziguang")]
# What the app asks a Chinese pack for, whatever files.txt says.
CHINESE = ["default.yaml", "rime_ice.schema.yaml", "rime_ice.dict.yaml", "build/rime_ice.table.bin", "build/rime_ice.schema.yaml",
           "quick5.schema.yaml", "quick5.dict.yaml", "quick5.supplement.dict.yaml", "cangjie5.base.dict.yaml",
           "aux_code/cangjie5_quick_code.txt"]
TABLES = {"ko-hangul": "hangul.json", "hi-phonetic": "hindi.json"}
KEPT_PERCENT = 95


def text_of(path):
    with open(path, encoding="utf-8", errors="replace") as file:
        return file.read()


def sha256(path):
    with open(path, "rb") as file:
        return hashlib.sha256(file.read()).hexdigest()


def walk(folder):
    """(relative path, full path, lstat) of everything in the folder, but the folder itself."""
    for base, directories, names in os.walk(folder):
        directories.sort()
        for name in sorted(directories + names):
            full = os.path.join(base, name)
            yield os.path.relpath(full, folder), full, os.lstat(full)


def list_lines(name):
    return [line for line in text_of(os.path.join(LISTS, name)).splitlines() if line and not line.startswith("#")]


def scripts(folder):
    return [path for path, _, info in walk(folder) if path.startswith("lua/") and path.endswith(".lua") and stat.S_ISREG(info.st_mode)]


def general(folder, name):
    """Links, programs, compiled Lua, lua/ in another pack, and names a Mac's disk cannot keep apart: what the app refuses."""
    problems, names = [], {}
    for path, full, info in walk(folder):
        if not re.fullmatch(r"[A-Za-z0-9._+@/-]+", path):
            problems.append("a file name with unusual characters: %r" % path)
        twin = names.setdefault(path.lower(), path)
        if twin != path:
            problems.append("%s and %s differ only in capital letters" % (twin, path))
        extension = os.path.splitext(path)[1].lower()
        if stat.S_ISLNK(info.st_mode):
            problems.append("%s is a link" % path)
            continue
        if stat.S_ISDIR(info.st_mode):
            if path == "lua" and name != "zh-pinyin":
                problems.append("lua/ is there: only the Chinese pack may have scripts")
            if path.startswith("lua/") and "." in os.path.basename(path):
                problems.append("%s/: a folder in lua/ has no dot in its name" % path)
            continue
        if not stat.S_ISREG(info.st_mode):
            problems.append("%s is not an ordinary file" % path)
            continue
        with open(full, "rb") as file:
            start = file.read(4)
        in_lua = path.startswith("lua/")
        if start.startswith(PROGRAM) or info.st_mode & 0o111:
            problems.append("%s is a program" % path)
        elif start.startswith(b"\x1bLua"):
            problems.append("%s is compiled Lua" % path)
        elif in_lua and path.endswith(".lua"):
            if start[:1] == b"\x1b":
                problems.append("%s is compiled Lua" % path)
        elif in_lua and path not in ("lua/lunar.db", "lua/LICENSE"):
            problems.append("%s: lua/ holds only Lua scripts, lunar.db and LICENSE" % path)
        elif extension in CODE:
            problems.append("%s is code" % path)
    return problems


def unlisted(folder, last):
    """The scripts nobody has read, each with its changes since the last pack."""
    listed = {tuple(line.split("  ", 1)) for line in list_lines("lua.sha256")}
    problems = []
    for path in scripts(folder):
        full = os.path.join(folder, path)
        if (sha256(full), path) in listed:
            continue
        old = os.path.join(last, path) if last else ""
        before = text_of(old).splitlines() if old and os.path.isfile(old) else []
        # The bar keeps a line of the script from being read as a command by GitHub's log.
        changes = ["    | " + "".join(char if char >= " " or char == "\t" else "?" for char in line)
                   for line in difflib.unified_diff(before, text_of(full).splitlines(), "last pack", "this pack", lineterm="")]
        problems.append("\n".join(["%s is not in zh-pinyin/lua.sha256. Read it, then run `make lua-list`:" % path] + changes))
    return problems


def block(text, key):
    """The direct children of a top-level block of a YAML file, as text. The files are plain: no flow style there."""
    children, inside, indent, times = {}, False, None, 0
    for line in text.splitlines():
        content = line.strip()
        if not content or content.startswith("#"):
            continue
        depth = len(line) - len(line.lstrip(" "))
        found = re.fullmatch(r"""["']?([^"'\s:]+)["']?\s*:(?:\s+(.*))?""", content)
        if depth == 0:
            inside, indent = bool(found) and found.group(1) == key, None
            times += inside
            if inside and re.sub(r"(^|\s)#.*", "", found.group(2) or ""):
                raise ValueError("%s: is not a plain block" % key)
            continue
        if inside:
            indent = depth if indent is None else indent
            if depth == indent and found:
                children[found.group(1)] = re.sub(r"(^|\s+)#.*", "", found.group(2) or "").strip("\"' ")
    if times != 1:
        raise ValueError("%s: is there %d times" % (key, times))
    return children


def translator(folder):
    """People's learned words are kept under the name and the kind of the main translator's dictionary."""
    problems = []
    schemas = ["rime_ice.schema.yaml", "build/rime_ice.schema.yaml"]
    for path in schemas + [name for name in SHUANGPIN if os.path.exists(os.path.join(folder, name))]:
        try:
            values = block(text_of(os.path.join(folder, path)), "translator")
        except ValueError as error:
            problems.append("%s: %s" % (path, error))
            continue
        if values.get("dictionary") != "rime_ice":
            problems.append("%s: the main translator has `dictionary: %s`, not rime_ice: learned words would be lost" % (
                path, values.get("dictionary")))
        for key in ("user_dict", "db_class"):
            if key in values:
                problems.append("%s: the main translator has a new `%s: %s`: learned words would be lost" % (path, key, values[key]))
    return problems


def table(folder, name, seen=None):
    """(words, syllables) of a Rime dictionary and the ones it imports."""
    seen = seen if seen is not None else set()
    path = os.path.join(folder, name + ".dict.yaml")
    if name in seen:
        return set(), set()
    seen.add(name)
    if not os.path.isfile(path):
        raise ValueError("%s.dict.yaml is missing" % name)
    header, own, imports, columns, listing = False, "", [], [], None
    words, syllables = set(), set()
    with open(path, encoding="utf-8", errors="replace") as file:
        for line in file:
            content = re.sub(r"(^|\s+)#.*", "", line.rstrip("\r\n"))
            if content.strip() == "---":
                header = True
            elif content.strip() == "...":
                break
            elif header and content.strip():
                key, _, value = content.partition(":")
                if content[0] not in " -\t" and _:
                    listing = {"import_tables": imports, "columns": columns}.get(key.strip())
                    value = value.strip().strip("\"'")
                    if key.strip() == "name":
                        own = value
                    if listing is not None and value.startswith("["):
                        listing += [item.strip(" \"'") for item in value.strip("[]").split(",") if item.strip()]
                elif listing is not None and content.strip().startswith("- "):
                    listing.append(content.strip()[2:].strip().strip("\"'"))
        else:
            raise ValueError("%s.dict.yaml has no line `...` before its words" % name)
        if name == "rime_ice" and own != name:
            raise ValueError("%s.dict.yaml calls itself %r" % (name, own))
        columns = columns or ["text", "code", "weight", "stem"]
        word, code, comments = columns.index("text"), columns.index("code") if "code" in columns else None, True
        for line in file:
            line = line.rstrip("\r\n")
            if line == "# no comment":
                comments = False
            if not line.strip() or (comments and line.startswith("#")):
                continue
            cells = line.split("\t")
            if len(cells) > word:
                words.add(cells[word])
            if code is not None and len(cells) > code:
                syllables.update(part for part in cells[code].split(" ") if part and not part[0].isdigit())
    for imported in imports:
        more = table(folder, imported, seen)
        words |= more[0]
        syllables |= more[1]
    return words, syllables


def some(items):
    return " ".join(sorted(items)[:20]) + (" and %d more" % (len(items) - 20) if len(items) > 20 else "")


def words(folder, last):
    """No syllable may go, and 95 % of the last pack's words must still be there: the pinyin and the English ones."""
    problems = []
    for name in ("rime_ice", "melt_eng"):
        try:
            new = table(folder, name)
            old = table(last, name) if last else (set(), set())
        except ValueError as error:
            problems.append(str(error))
            continue
        lost = old[1] - new[1]
        if name == "rime_ice" and lost:
            problems.append("%s lost %d syllables: learned words with them would be lost: %s" % (name, len(lost), some(lost)))
        kept = len(old[0] & new[0])
        if kept * 100 < len(old[0]) * KEPT_PERCENT:
            problems.append("%s has only %d of the last pack's %d words, less than %d %%" % (name, kept, len(old[0]), KEPT_PERCENT))
        print("%s: %d words, %s" % (name, len(new[0]), "%d of the last pack's %d" % (kept, len(old[0])) if last else "no earlier pack to compare with"))
    return problems


def chinese(folder, min_app, last):
    problems = []
    if entries.number(min_app) < entries.number("0.7.7"):
        problems.append("it has scripts, and an app before 0.7.7 refuses them: the minimum app must be 0.7.7 or later")
    present = {path for path, _, info in walk(folder) if stat.S_ISREG(info.st_mode)}
    owned = {name.lower() for name in APP_OWNS}
    problems += ["%s: the app brings this file, and the pack's own would take its place" % path
                 for path in sorted(present) if path.lower() in owned]
    missing = [name for name in CHINESE + SHUANGPIN if name not in present]
    problems += ["%s is missing: the app needs it" % name for name in missing]
    problems += ["%s is missing: 1.1.0 has it. If nothing needs it any more, take its line out of zh-pinyin/files.txt" % name
                 for name in list_lines("files.txt") if name not in present and name not in missing]
    problems += unlisted(folder, last)
    if not {"rime_ice.schema.yaml", "build/rime_ice.schema.yaml"} & set(missing):
        problems += translator(folder)
    if "rime_ice.dict.yaml" not in missing:
        problems += words(folder, last)
    return problems


def coding(path, name, version):
    """The title of a coding language's file, whose language and version must be the ones versions.mk says."""
    try:
        pack = json.loads(text_of(path))
    except (OSError, ValueError) as error:
        raise ValueError("it is missing at CORE_COMMIT or is not JSON: %s" % error)
    for key, wanted in (("language", name), ("version", version)):
        if pack.get(key) != wanted:
            raise ValueError("it has the %s %r, but versions.mk says %r: both must be the same" % (key, pack.get(key), wanted))
    title = pack.get("title")
    if not isinstance(title, str) or not re.fullmatch(r"[^\x00-\x1f\x7f\"\\]+", title):
        raise ValueError("it has no plain title")
    return title


def main(arguments):
    if len(arguments) == 2 and arguments[0] == "--lua-list":
        for path in sorted(scripts(arguments[1])):
            print("%s  %s" % (sha256(os.path.join(arguments[1], path)), path))
        return 0
    if len(arguments) == 4 and arguments[0] == "--coding":
        try:
            print(coding(*arguments[1:]))
        except ValueError as error:
            print("✗ CodingPacks/%s: %s" % (os.path.basename(arguments[1]), error), file=sys.stderr)
            return 1
        return 0
    if len(arguments) not in (4, 5):
        print(__doc__, file=sys.stderr)
        return 2
    folder, name, version, min_app = arguments[:4]
    last = arguments[4] if len(arguments) == 5 else ""
    problems = ["%s %r is not three or four numbers" % (what, value)
                for what, value in (("the version", version), ("the minimum app", min_app)) if not entries.is_version(value)]
    if not re.fullmatch(r"[a-z0-9-]{1,32}", name):
        problems.append("%r is not a pack's name" % name)
    if not problems:
        problems = general(folder, name)
        if name == "zh-pinyin":
            problems += chinese(folder, min_app, last)
        elif name in TABLES:
            try:
                json.loads(text_of(os.path.join(folder, TABLES[name])))
            except (OSError, ValueError) as error:
                problems.append("%s is missing or is not JSON: %s" % (TABLES[name], error))
    for problem in problems:
        print("✗ %s %s: %s" % (name, version, problem), file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
