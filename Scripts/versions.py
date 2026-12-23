#!/usr/bin/env python3
"""Checks versions.mk before make reads it: every line must be a comment or `NAME := value`, so that no line can run
anything. Prints ok, or the first bad line and exits with 1.

  versions.py [--names] FILE     with --names: prints the names instead of ok
"""
import re
import sys

NAME = re.compile(r"(?!MAKE)[A-Z][A-Z0-9_]*_(VERSION|MIN_APP|TAG|TARBALL|SHA256|COMMIT)")
VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")
KINDS = {"SHA256": (r"[0-9a-f]{64}", "64 small hex digits"), "COMMIT": (r"[0-9a-f]{40}", "40 small hex digits")}


def wrong(line, seen):
    if line == "":
        return None
    if line.startswith("#"):
        return "a comment that ends in a backslash goes on in the next line" if line.endswith("\\") else (
            "a control character" if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", line) else None)
    match = re.fullmatch(r"(\S+) := (\S+)", line)
    if not match:
        return "only comments and lines like NAME := value belong here"
    name, value = match.groups()
    if not NAME.fullmatch(name):
        return "a name is in capitals and ends in _VERSION, _MIN_APP, _TAG, _TARBALL, _SHA256 or _COMMIT"
    if not VALUE.fullmatch(value):
        return "a value has only letters, digits and . _ + -"
    pattern, text = KINDS.get(name.rsplit("_", 1)[1], (None, None))
    if pattern and not re.fullmatch(pattern, value):
        return "this value must be " + text
    if name in seen:
        return "the name is there twice"
    seen.append(name)
    return None


def main(arguments):
    names = arguments[:1] == ["--names"]
    if names:
        arguments = arguments[1:]
    if len(arguments) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    seen = []
    try:
        with open(arguments[0], "rb") as file:
            lines = file.read().decode("utf-8").split("\n")
    except (OSError, ValueError) as error:
        print("%s cannot be read: %s" % (arguments[0], error))
        return 1
    for index, line in enumerate(lines, 1):
        problem = wrong(line, seen)
        if problem:
            print("%s line %d: %s. Nothing was run; correct the line" % (arguments[0], index, problem))
            return 1
    print(" ".join(seen) if names else "ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
