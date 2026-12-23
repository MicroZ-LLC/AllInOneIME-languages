"""What the tests share: a small world in a temporary folder for each test, with a copy of the scripts, made-up entries,
and stand-ins for gh, curl, swift and git in front of PATH (fake_tools.py). Nothing here reaches the network, the real
repository, the user's settings or a key."""
import atexit
import base64
import compileall
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from plain import REPOSITORY, SITE, index_text, read, read_bytes, sha256, sign, write  # noqa: F401 the tests take them from here

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
RELEASES = "https://github.com/%s/releases/download/" % REPOSITORY
REAL_GIT = shutil.which("git")

# Every tool in front of PATH is this script: it counts and writes down the call, fails once if it is told to ("before"
# it does anything, or "after" it did it), and else passes the call on.
GATE = """#!/bin/sh
tool=${0##*/}
printf x >> "$FAKE/count"; read -r n < "$FAKE/count" || true; n=${#n}
printf '%s\\n' "$tool $*" >> "$FAKE/calls"
at="" when=""
[ ! -f "$FAKE/fail" ] || read -r at when < "$FAKE/fail"
[ "$at$when" != "${n}before" ] || exit 1
if [ "$tool" != git ]; then "$REAL_PYTHON" -SEs -c "$START" "$TOOLS" "$tool" "$@"
elif [ -f "$FAKE/origin" ] && [ "$*" = "remote get-url origin" ]; then cat "$FAKE/origin"
else "$REAL_GIT" "$@"; fi
code=$?
[ "$at$when" != "${n}after" ] || exit 1
exit $code
"""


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


def versions(**changes):
    """The text of a versions.mk that names the usual entries; changes give other values."""
    values = {"ZH_PINYIN_VERSION": "1.0.0", "ZH_PINYIN_MIN_APP": "0.6.2", "KO_HANGUL_VERSION": "1.0.0",
              "KO_HANGUL_MIN_APP": "0.6.2", "HI_PHONETIC_VERSION": "1.0.0", "HI_PHONETIC_MIN_APP": "0.6.2",
              "CODING_C_VERSION": "1.0.1", "CODING_C_MIN_APP": "0.6.7", "CORE_COMMIT": "1" * 40, "RIME_ICE_TAG": "2026.06.30"}
    values.update(changes)
    return "# made up\n" + "".join("%s := %s\n" % pair for pair in values.items())


# Starts a stand-in from the compiled copy in $TOOLS.
START = "import sys; sys.path.insert(0, sys.argv.pop(1)); import fake_tools; fake_tools.main(sys.argv[1:])"
tools = ""


def tools_folder():
    """The stand-ins, compiled once for all tests of this process, because they start many hundred times."""
    global tools
    if not tools:
        tools = tempfile.mkdtemp(prefix="packs-tools-", dir=fast_folder())
        atexit.register(shutil.rmtree, tools, True)
        for name in ("plain.py", "fake_tools.py"):
            shutil.copy(os.path.join(TESTS, name), tools)
        compileall.compile_dir(tools, quiet=1)
    return tools


class Result:
    def __init__(self, done):
        self.code = done.returncode
        self.out = done.stdout.decode("utf-8", "replace")
        self.err = done.stderr.decode("utf-8", "replace")
        self.all = self.out + self.err

    def __str__(self):
        return "exit %d\n--- out\n%s\n--- err\n%s" % (self.code, self.out, self.err)


def fast_folder():
    """A folder in memory on Linux (hundreds of tiny files wait long for a busy disk), or None for the usual one."""
    folder = "/dev/shm"
    if os.environ.get("TMPDIR") or not sys.platform.startswith("linux") or not os.access(folder, os.W_OK | os.X_OK):
        return None
    disk = os.statvfs(folder)
    return folder if disk.f_bavail * disk.f_frsize > 200 << 20 and not disk.f_flag & os.ST_NOEXEC else None


class World:
    def __init__(self, template=None):
        self.path = os.path.realpath(tempfile.mkdtemp(prefix="packs-test-", dir=fast_folder()))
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
        # The scripts run with the python that runs the tests, and without the packages of this machine.
        write(self.at("fake/bin/python3"), '#!/bin/sh\nexec "$REAL_PYTHON" -SEs "$@"\n', 0o755)
        self.forget_calls()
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
                  "TMPDIR": self.at("tmp"), "FAKE": self.fake, "TOOLS": tools_folder(), "START": START, "ORIGIN": self.origin,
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

    def forget_calls(self):
        """The next call is number 1."""
        write(self.at("fake/count"))
        write(self.at("fake/calls"))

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
