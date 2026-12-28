"""The world of the tests of Scripts/publish.sh: a clone, its origin (a local bare repository), a fake GitHub with a run of
packs.yml that built zh-pinyin 1.2.0, and a site that serves what main has. The indexes are signed with a test key: the fake
swift makes true Ed25519 signatures, so the script's own check of the signature runs as it is."""
import concurrent.futures
import json
import os

from support import REPOSITORY, SITE, Case, World, entry, entry_file, read, read_bytes, sign, versions, write

LABEL, BYTES = "zh-pinyin-1.2.0", b"the new pack"
INDEX_FILES = ("packs.json", "packs.json.sig", "coding-packs.json", "coding-packs.json.sig")
REAL = "https://github.com/MicroZ-LLC/AllInOneIME-languages.git"
SEED = b"a test key and never another one"
template = None


def made_template():
    """One world for all tests of this process; each test gets a copy of it."""
    global template
    if template is None:
        world = template = World()
        write(world.at("repo/versions.mk"), versions(ZH_PINYIN_VERSION="1.2.0", ZH_PINYIN_MIN_APP="0.7.9"))
        write(world.at("test.key"), "YSB0ZXN0IGtleSBhbmQgbmV2ZXIgYW5vdGhlciBvbmU=\n")
        for coding in ([], ["--coding"]):
            result = world.run("swift", "Scripts/build-packs-index.swift", "--test-key", world.at("test.key"), *coding, world.repo)
            if result.code:
                raise AssertionError(str(result))
        world.git("init", "-q", "--bare", "--template=", world.origin)
        world.git("--git-dir", world.origin, "symbolic-ref", "HEAD", "refs/heads/main")
        world.git("init", "-q", "--template=")
        world.git("symbolic-ref", "HEAD", "refs/heads/main")
        world.git("remote", "add", "origin", world.origin)
        world.git("config", "gc.auto", "0")
        world.git("add", "-A")
        world.git("commit", "-qm", "first")
        world.git("push", "-q", "origin", "main")
        world.forget_calls()
    return template


def tearDownModule():
    global template
    if template is not None:
        template.remove()
        template = None


class PublishCase(Case):
    def setUp(self):
        self.new_world()

    def new_world(self):
        self.world = World(made_template())
        self.addCleanup(self.world.remove)
        self.commit = self.world.git("rev-parse", "HEAD")
        self.world.state(runs=[self.a_run()], artifacts=[{"name": "packs", "expired": False}], releases={}, pulls=[],
                         checks=["none", "running", "green"], issues=[])
        self.built("zh-pinyin", "1.2.0", "0.7.9", BYTES)

    def each(self, cases, check):
        """Calls check(case, ...) for each of the cases, each with a new world; three at a time, because each takes a second."""
        def one(values):
            case = type(self)()
            try:
                case.setUp()
                check(case, *values)
                return ""
            except AssertionError as error:
                return str(error) or repr(error)
            finally:
                case.doCleanups()

        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            for values, problem in zip(cases, pool.map(one, cases)):
                with self.subTest(values):
                    self.assertEqual(problem, "")

    def a_run(self, **changes):
        return dict({"databaseId": 77, "headSha": self.commit, "headBranch": "main", "event": "push", "status": "completed",
                     "conclusion": "success"}, **changes)

    def built(self, name, version, min_app, data, last="words-only: yes", coding=False, **changes):
        """What the run built: the archive, its entry and its list of changes. The site has the archive already."""
        made = entry(name, version, min_app, coding, data, **changes)
        self.world.web(**{made["url"]: data})
        archive = self.world.at("fake/run", "%s-%s.%s" % (name, version, "json" if coding else "tar.xz"))
        write(archive, data)
        os.rename(entry_file(self.world.at("made"), made), archive + ".entry")
        write(self.world.at("fake/run/%s-%s.changes.txt" % (name, version)), "the list of changes\n%s\n" % last)
        return made

    def commit_to_main(self, message="more"):
        """Commits what the clone has now, and pushes it; the run is one of this commit."""
        self.world.git("add", "-A")
        self.world.git("commit", "-qm", message)
        self.world.git("push", "-q", "origin", "main")
        self.commit = self.world.git("rev-parse", "HEAD")
        self.world.state(runs=[self.a_run()])

    def publish(self, *arguments, **more):
        values = {"PUBLISH_REPOSITORY": REPOSITORY, "PUBLISH_SITE": SITE, "PUBLISH_WAIT": "60", "PUBLISH_POLL": "0"}
        values.update(more)
        return self.world.run("Scripts/publish.sh", "--test-key", self.world.at("test.key"), *arguments, **values)

    def takes_its_own_pull_request(self, branch, check, *arguments):
        """Publishes (or withdraws) with pull requests open whose branch has the same name. Those of forks stay as they are;
        they are taken out of the state at the end, and check() looks at the rest as ever."""
        def pull(number, fork):
            return {"number": number, "head": branch, "state": "OPEN", "title": "pull request %d" % number, "fork": fork}

        for forks, own in (([41], 40), ([39], 40), ([39, 41, 42], 40), ([41], None)):
            with self.subTest(forks=forks, own=own):
                self.setUp()
                strangers = [pull(number, True) for number in forks]
                self.world.state(pulls=strangers + ([pull(own, False)] if own else []), checks=["green"])
                self.good(self.publish(*arguments, PUBLISH_WAIT="20"))
                pulls = self.world.state()["pulls"]
                self.assertEqual([one for one in pulls if one.get("fork")], strangers)
                self.world.state(pulls=[one for one in pulls if not one.get("fork")])
                self.assertEqual([one["number"] for one in self.world.state()["pulls"]], [own or 42])
                for word in ("view", "merge"):
                    self.assertEqual({call.split()[3] for call in self.world.calls("gh pr " + word)}, {str(own or 42)})
                self.assertEqual(len(self.world.calls("gh pr create")), 0 if own else 1)
                check()

    def main_has(self, path):
        """The content of a file on main at origin, or None."""
        names = self.world.git("--git-dir", self.world.origin, "ls-tree", "-r", "--name-only", "main").splitlines()
        return self.world.git("--git-dir", self.world.origin, "show", "main:" + path) if path in names else None

    def entries_on_main(self):
        names = self.world.git("--git-dir", self.world.origin, "ls-tree", "-r", "--name-only", "main", "entries/").splitlines()
        return sorted(name[len("entries/"):-len(".json")] for name in names if name.endswith(".json"))

    def nothing_happened(self):
        """Nothing was released, pushed or merged, and the clone is where it was."""
        state = self.world.state()
        self.assertEqual((state["releases"], state["pulls"]), ({}, []))
        self.assertEqual(self.world.git("ls-remote", self.world.origin).splitlines()[1:], ["%s\trefs/heads/main" % self.commit])
        self.assertEqual(self.world.git("rev-parse", "HEAD"), self.commit)
        for line in self.world.calls():
            for word in ("release create", "release upload", "release edit", "pr create", "pr merge", " push "):
                self.assertNotIn(word, line)
        self.nothing_left()

    def nothing_left(self):
        self.assertEqual(os.listdir(self.world.at("tmp")), [])
        self.assertEqual(len(self.world.git("worktree", "list").splitlines()), 1)

    def stops(self, result, *said):
        self.refused(result, *said)
        self.nothing_happened()

    def published(self, label=LABEL, data=BYTES, tag=None, kind="packs"):
        """One release with the right bytes, one entry on main in a signed index, one merged pull request."""
        state, tag = self.world.state(), tag or label
        self.assertEqual(list(state["releases"]), [tag])
        release = state["releases"][tag]
        self.assertFalse(release["draft"])
        self.assertEqual(len(release["assets"]), 1)
        self.assertEqual(read_bytes(self.world.at("fake/assets", tag, release["assets"][0])), data)
        self.assertEqual([one["state"] for one in state["pulls"]], ["MERGED"])
        self.assertEqual([one for one in self.entries_on_main() if one.endswith("/" + label)], ["%s/%s" % (kind, label)])
        self.index_is_right()

    def index_is_right(self):
        """The clone is at main, which is one commit further, and its indexes are signed and made from its entries."""
        self.assertEqual(self.world.git("rev-parse", "HEAD"), self.world.git("--git-dir", self.world.origin, "rev-parse", "main"))
        self.assertEqual(self.world.git("rev-parse", "HEAD^"), self.commit)
        self.assertEqual(self.world.git("status", "--porcelain"), "")
        for kind, name in (("packs", "packs.json"), ("coding", "coding-packs.json")):
            folder, data = os.path.join(self.world.entries, kind), read_bytes(self.world.at("repo", name))
            wanted = [json.loads(read(os.path.join(folder, file))) for file in os.listdir(folder)]
            self.assertEqual(sorted(json.dumps(one, sort_keys=True) for one in json.loads(data)["packs"]),
                             sorted(json.dumps(one, sort_keys=True) for one in wanted))
            # One key gives one signature for the same bytes.
            self.assertEqual(read(self.world.at("repo", name + ".sig")).strip(), sign(SEED, data)[1])
        self.nothing_left()
