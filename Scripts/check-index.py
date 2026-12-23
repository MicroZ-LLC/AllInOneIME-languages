#!/usr/bin/env python3
"""Checks the signed indexes (packs.json, coding-packs.json): the signature with the app's public key, and that they
list exactly what entries/ has. Says everything that is wrong and exits with 1. It needs no key and changes nothing.

  check-index.py [--fetch] [--dir DIR] [--entries DIR] [--public-key BASE64]

--fetch also downloads every address in the indexes and compares the size and the SHA-256. --dir is where the indexes
are, --entries what they are made from; both are this repository's if not given. --public-key is for a test key.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse

import entries

PUBLIC_KEY = "MYnQfpeOxhKUAowyQUmJU0RgCZe5/tA8oFc2YszlGQ8="
LIBRARY = "https://languages.allinoneime.com/"
INDEXES = {"packs": "packs.json", "coding": "coding-packs.json"}

# Ed25519 as RFC 8032 (5.1) has it, only the check of a signature: python's own library has none, and openssl on a Mac
# cannot do it. Points are in extended coordinates.
P = 2**255 - 19
ORDER = 2**252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
ROOT_OF_MINUS_1 = pow(2, (P - 1) // 4, P)


def add(p, q):
    a, b = (p[1] - p[0]) * (q[1] - q[0]) % P, (p[1] + p[0]) * (q[1] + q[0]) % P
    c, d = 2 * p[3] * q[3] * D % P, 2 * p[2] * q[2] % P
    e, f, g, h = b - a, d - c, d + c, b + a
    return e * f % P, g * h % P, f * g % P, e * h % P


def times(scalar, point):
    result = (0, 1, 1, 0)
    while scalar:
        if scalar & 1:
            result = add(result, point)
        point = add(point, point)
        scalar >>= 1
    return result


def equal(p, q):
    return (p[0] * q[2] - q[0] * p[2]) % P == 0 and (p[1] * q[2] - q[1] * p[2]) % P == 0


def point(data):
    y = int.from_bytes(data, "little")
    sign, y = y >> 255, y & ((1 << 255) - 1)
    if y >= P:
        return None
    square = (y * y - 1) * pow(D * y * y + 1, P - 2, P) % P
    x = pow(square, (P + 3) // 8, P)
    if (x * x - square) % P:
        x = x * ROOT_OF_MINUS_1 % P
    if (x * x - square) % P or (x == 0 and sign):
        return None
    if x & 1 != sign:
        x = P - x
    return x, y, 1, x * y % P


BASE = point((4 * pow(5, P - 2, P) % P).to_bytes(32, "little"))


def signed(public, data, signature):
    if len(public) != 32 or len(signature) != 64:
        return False
    key, r, s = point(public), point(signature[:32]), int.from_bytes(signature[32:], "little")
    if key is None or r is None or s >= ORDER:
        return False
    h = int.from_bytes(hashlib.sha512(signature[:32] + public + data).digest(), "little") % ORDER
    return equal(times(s, BASE), add(r, times(h, key)))


def decoded(text):
    try:
        return base64.b64decode(text.strip(), validate=True)
    except ValueError:
        return b""


def differences(name, listed, wanted):
    if not isinstance(listed, list) or not all(isinstance(entry, dict) and ("id" in entry or "language" in entry)
                                               and "version" in entry for entry in listed):
        return ["%s: its packs are not a list of entries" % name]
    problems = []
    have = {entries.label(entry): entry for entry in listed}
    want = {entries.label(entry): entry for entry in wanted}
    for label in sorted(set(have) | set(want)):
        if label not in want:
            problems.append("%s lists %s, which has no file in entries/" % (name, label))
        elif label not in have:
            problems.append("%s does not list %s, which is in entries/" % (name, label))
        elif json.dumps(have[label], sort_keys=True) != json.dumps(want[label], sort_keys=True):
            keys = sorted(key for key in set(have[label]) | set(want[label]) if have[label].get(key) != want[label].get(key))
            problems.append("%s and entries/ differ on %s: %s" % (name, label, ", ".join(keys)))
    if not problems and [entries.label(entry) for entry in listed] != [entries.label(entry) for entry in wanted]:
        problems.append("%s lists the entries in another order, or one twice" % name)
    return problems


def index(folder, name, wanted, public):
    try:
        with open(os.path.join(folder, name), "rb") as file:
            data = file.read()
        with open(os.path.join(folder, name + ".sig"), encoding="ascii", errors="replace") as file:
            signature = decoded(file.read())
    except OSError as error:
        return ["%s cannot be read: %s" % (name, error)]
    problems = []
    if not signed(public, data, signature):
        problems.append("%s: the signature is wrong. Make the index again with Scripts/build-packs-index.swift" % name)
    try:
        content = json.loads(data, object_pairs_hook=entries.unique)
    except (ValueError, entries.Bad) as error:
        return problems + ["%s is not JSON: %s" % (name, error)]
    if not isinstance(content, dict) or set(content) != {"schema", "generated", "packs"}:
        return problems + ["%s must have exactly schema, generated and packs" % name]
    if content["schema"] != 1 or isinstance(content["schema"], bool):
        problems.append("%s: schema must be 1; every app refuses another number" % name)
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", str(content["generated"])):
        problems.append("%s: generated is not a time" % name)
    return problems + differences(name, content["packs"], wanted)


def fetch(entry):
    url = urllib.parse.urljoin(LIBRARY, entry["url"])
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "file")
        answer = subprocess.run(["curl", "-fsSL", "--retry", "3", "--max-time", "900", "--max-filesize", str(entry["size"]),
                                 "-o", path, url], stderr=subprocess.PIPE)
        if answer.returncode or not os.path.isfile(path):
            return "%s: %s does not answer with its file: %s" % (
                entries.label(entry), url, answer.stderr.decode("utf-8", "replace").strip())
        with open(path, "rb") as file:
            data = file.read()
    if len(data) != entry["size"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
        return "%s: %s answers with another file: size %d and SHA-256 %s, not %d and %s" % (
            entries.label(entry), url, len(data), hashlib.sha256(data).hexdigest(), entry["size"], entry["sha256"])
    print("✓ %s: %s" % (entries.label(entry), url))
    return None


def main():
    parser = argparse.ArgumentParser(usage=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--dir", default=entries.ROOT)
    parser.add_argument("--entries", default=os.path.join(entries.ROOT, "entries"))
    parser.add_argument("--public-key", default=PUBLIC_KEY)
    options = parser.parse_args()
    found, _ = entries.checked(options.entries)
    problems = []
    for kind, name in INDEXES.items():
        problems += index(options.dir, name, found[kind], decoded(options.public_key))
    if options.fetch and not problems:
        problems = [problem for kind in INDEXES for problem in map(fetch, found[kind]) if problem]
    for problem in problems:
        print("✗ " + problem, file=sys.stderr)
    if problems:
        return 1
    print("✓ both indexes are signed and list exactly what is in entries/ (%d input language, %d coding)" % (
        len(found["packs"]), len(found["coding"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
