"""What the tests share: a small world in a temporary folder for each test, with a copy of the scripts, made-up entries,
and stand-ins for gh, curl, swift and git in front of PATH (fake_tools.py). Nothing here reaches the network, the real
repository, the user's settings or a key."""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
REPOSITORY, SITE = "somebody/copy", "https://copy.example"
RELEASES = "https://github.com/%s/releases/download/" % REPOSITORY
REAL_GIT = shutil.which("git")

# Every tool in front of PATH is this script: it counts and writes down the call, fails once if it is told to ("before"
# it does anything, or "after" it did it), and else passes the call on.
GATE = """#!/bin/sh
tool=${0##*/}
read -r n < "$FAKE/count"; n=$((n + 1)); echo "$n" > "$FAKE/count"
printf '%s\\n' "$tool $*" >> "$FAKE/calls"
at="" when=""
[ ! -f "$FAKE/fail" ] || read -r at when < "$FAKE/fail"
[ "$at$when" != "${n}before" ] || exit 1
if [ "$tool" != git ]; then "$REAL_PYTHON" -B "$TESTS/fake_tools.py" "$tool" "$@"
elif [ -f "$FAKE/origin" ] && [ "$*" = "remote get-url origin" ]; then cat "$FAKE/origin"
else "$REAL_GIT" "$@"; fi
code=$?
[ "$at$when" != "${n}after" ] || exit 1
exit $code
"""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data=b"", mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as file:
        file.write(data.encode("utf-8") if isinstance(data, str) else data)
    if mode is not None:
        os.chmod(path, mode)


def read(path):
    with open(path, encoding="utf-8") as file:
        return file.read()


def read_bytes(path):
    with open(path, "rb") as file:
        return file.read()


def entry(name, version, min_app, coding=False, data=b"", releases=RELEASES, **changes):
    """A made-up entry; changes replace a key, or take it out if the value is None."""
    file = "%s-%s.%s" % (name, version, "json" if coding else "tar.xz")
    made = {"minAppVersion": min_app, "sha256": sha256(data), "size": len(data) or 1, "version": version,
            "url": "%s%s%s-%s/%s" % (releases, "coding-" if coding else "", name, version, file)}
    made.update({"language": name, "title": name.upper()} if coding else {"id": name, "installedSize": 9, "upstream": "test"})
    made.update(changes)
    return {key: value for key, value in made.items() if value is not None}


def entry_file(folder, made, file=None):
    """Writes an entry into packs/ or coding/ (or withdrawn/, given as part of file) and returns its path."""
    name = made.get("id") or made.get("language")
    kind = "packs" if "id" in made else "coding"
    path = os.path.join(folder, file or "%s/%s-%s.json" % (kind, name, made["version"]))
    write(path, json.dumps(made, indent=2) + "\n")
    return path


def usual_entries(folder):
    """The fewest published packs with which every rule holds."""
    for made in (entry("zh-pinyin", "1.0.0", "0.6.2"), entry("ko-hangul", "1.0.0", "0.6.2"),
                 entry("hi-phonetic", "1.0.0", "0.6.2"), entry("c", "1.0.1", "0.6.7", coding=True)):
        entry_file(folder, made)
    write(os.path.join(folder, "withdrawn/.gitkeep"))


def index_text(packs, generated="2026-01-02T03:04:05Z"):
    """An index as the signing script writes it."""
    index = {"schema": 1, "generated": generated, "packs": packs}
    return (json.dumps(index, indent=2, sort_keys=True, ensure_ascii=False, separators=(",", " : ")) + "\n").encode("utf-8")


def versions(**changes):
    """The text of a versions.mk that names the usual entries; changes give other values."""
    values = {"ZH_PINYIN_VERSION": "1.0.0", "ZH_PINYIN_MIN_APP": "0.6.2", "KO_HANGUL_VERSION": "1.0.0",
              "KO_HANGUL_MIN_APP": "0.6.2", "HI_PHONETIC_VERSION": "1.0.0", "HI_PHONETIC_MIN_APP": "0.6.2",
              "CODING_C_VERSION": "1.0.1", "CODING_C_MIN_APP": "0.6.7", "CORE_COMMIT": "1" * 40, "RIME_ICE_TAG": "2026.06.30"}
    values.update(changes)
    return "# made up\n" + "".join("%s := %s\n" % pair for pair in values.items())


class Result:
    def __init__(self, done):
        self.code = done.returncode
        self.out = done.stdout.decode("utf-8", "replace")
        self.err = done.stderr.decode("utf-8", "replace")
        self.all = self.out + self.err

    def __str__(self):
        return "exit %d\n--- out\n%s\n--- err\n%s" % (self.code, self.out, self.err)


class World:
    def __init__(self, template=None):
        self.path = os.path.realpath(tempfile.mkdtemp(prefix="packs-test-"))
        self.repo, self.fake = self.at("repo"), self.at("fake")
        self.entries, self.origin = self.at("repo/entries"), self.at("origin.git")
        if template:
            os.rmdir(self.path)
            shutil.copytree(template.path, self.path, symlinks=True)
            config = self.at("repo/.git/config")
            write(config, read(config).replace(template.path, self.path))
            return
        for folder in ("home", "tmp", "fake/bin", "repo"):
            os.makedirs(self.at(folder))
        for tool in ("git", "gh", "curl", "swift"):
            write(self.at("fake/bin", tool), GATE, 0o755)
        # The scripts run with the python that runs the tests.
        write(self.at("fake/bin/python3"), '#!/bin/sh\nexec "$REAL_PYTHON" "$@"\n', 0o755)
        write(self.at("fake/count"), "0\n")
        write(self.at("fake/calls"))
        shutil.copytree(os.path.join(ROOT, "Scripts"), self.at("repo/Scripts"), ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(os.path.join(ROOT, "zh-pinyin"), self.at("repo/zh-pinyin"))
        for name in ("Makefile", ".gitignore"):
            shutil.copy(os.path.join(ROOT, name), self.repo)
        usual_entries(self.entries)
        write(self.at("repo/versions.mk"), versions())

    def at(self, *parts):
        return os.path.join(self.path, *parts)

    def remove(self):
        shutil.rmtree(self.path, ignore_errors=True)

    def run(self, *command, **more):
        """Runs a command in the repository's copy with a clean environment; more are values for it."""
        values = {"PATH": self.at("fake/bin") + ":/usr/bin:/bin:/usr/sbin:/sbin", "HOME": self.at("home"),
                  "TMPDIR": self.at("tmp"), "FAKE": self.fake, "TESTS": TESTS, "ORIGIN": self.origin,
                  "REAL_GIT": REAL_GIT, "REAL_PYTHON": sys.executable,
                  "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
                  "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                  "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}
        cwd = more.pop("cwd", self.repo)
        values.update(more)
        return Result(subprocess.run(command, cwd=cwd, env=values, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, timeout=100))

    def python(self, script, *arguments):
        return self.run("python3", "-B", "Scripts/" + script, *arguments)

    def git(self, *arguments, **more):
        """Git itself, not written down as a call."""
        result = self.run(REAL_GIT, *arguments, **more)
        if result.code:
            raise AssertionError("git %s: %s" % (" ".join(arguments), result))
        return result.out.strip()

    def calls(self, start=""):
        return [line for line in read(self.at("fake/calls")).splitlines() if line.startswith(start)]

    def web(self, **pages):
        """What the fake curl answers with: address (as "url") to bytes."""
        path = self.at("fake/web.json")
        known = json.loads(read(path)) if os.path.exists(path) else {}
        known.update({url: base64.b64encode(data).decode() for url, data in pages.items()})
        write(path, json.dumps(known))

    def state(self, **changes):
        """The fake GitHub's memory; changes are written into it."""
        path = self.at("fake/gh.json")
        known = json.loads(read(path)) if os.path.exists(path) else {}
        if changes:
            known.update(changes)
            write(path, json.dumps(known))
        return known


class Case(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.world = World()
        self.addCleanup(self.world.remove)

    def good(self, result, *said):
        self.assertEqual(result.code, 0, str(result))
        for text in said:
            self.assertIn(text, result.all)

    def refused(self, result, *said):
        self.assertNotEqual(result.code, 0, "this was not refused:\n%s" % result)
        self.assertNotIn("Traceback", result.all)
        for text in said:
            self.assertIn(text, result.all)


# Ed25519 (RFC 8032), to sign with a test key where there is no Swift. It is written apart from Scripts/check-index.py,
# whose check of the signature stays as it is.
P = 2**255 - 19
ORDER = 2**252 + 27742317777372353535851937790883648493
D = -121665 * pow(121666, P - 2, P) % P
BASE = (15112221349535400772501151409588531511454012693041857206046113283949847762202,
        46316835694926478169428394003475163141307993866256225615783033603165251855960)


def multiplied(scalar):
    """scalar times the base point, as 32 bytes."""
    def add(p, q):
        a, b = (p[1] - p[0]) * (q[1] - q[0]) % P, (p[1] + p[0]) * (q[1] + q[0]) % P
        c, d = 2 * p[3] * q[3] * D % P, 2 * p[2] * q[2] % P
        return (b - a) * (d - c) % P, (d + c) * (b + a) % P, (d - c) * (d + c) % P, (b - a) * (b + a) % P

    result, step = (0, 1, 1, 0), (BASE[0], BASE[1], 1, BASE[0] * BASE[1] % P)
    while scalar:
        if scalar & 1:
            result = add(result, step)
        step, scalar = add(step, step), scalar >> 1
    inverse = pow(result[2], P - 2, P)
    return (result[1] * inverse % P | (result[0] * inverse % P & 1) << 255).to_bytes(32, "little")


def sign(seed, data):
    """(public key, signature) of data with a 32-byte seed, both as base64 text."""
    digest = hashlib.sha512(seed).digest()
    secret = int.from_bytes(digest[:32], "little") & ((1 << 254) - 8) | (1 << 254)
    public = multiplied(secret)
    r = int.from_bytes(hashlib.sha512(digest[32:] + data).digest(), "little") % ORDER
    start = multiplied(r)
    h = int.from_bytes(hashlib.sha512(start + public + data).digest(), "little") % ORDER
    signature = start + ((r + h * secret) % ORDER).to_bytes(32, "little")
    return base64.b64encode(public).decode(), base64.b64encode(signature).decode()
