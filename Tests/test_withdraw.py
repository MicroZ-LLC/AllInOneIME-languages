"""Scripts/publish.sh --withdraw: a version goes out of the index, and nothing else changes."""
import unittest

from publishing import PublishCase, tearDownModule
from support import entry, entry_file, versions, write

# The calls that change something; that each call of all may fail is shown in test_publish_goes_on.py.
OLD, CHANGING = "zh-pinyin-1.1.0", (" push ", "gh pr create", "gh pr merge", " merge ")


def one_failure(case, at, when, _):
    write(case.world.at("fake/fail"), "%d %s\n" % (at, when))
    case.publish("--withdraw", OLD)
    case.good(case.publish("--withdraw", OLD))
    case.withdrawn()


class Withdraw(PublishCase):
    def setUp(self):
        super().setUp()
        self.publish_1_1_0()

    def publish_1_1_0(self):
        entry_file(self.world.entries, entry("zh-pinyin", "1.1.0", "0.7.7"))
        write(self.world.at("repo/versions.mk"), versions(ZH_PINYIN_VERSION="1.1.0", ZH_PINYIN_MIN_APP="0.7.7"))
        self.world.git("add", "-A")
        self.world.git("commit", "-qm", "1.1.0")
        for coding in ([], ["--coding"]):
            self.good(self.world.run("swift", "Scripts/build-packs-index.swift", "--test-key", self.world.at("test.key"), *coding, self.world.repo))
        self.commit_to_main()
        self.releases = {OLD: {"draft": False, "assets": [OLD + ".tar.xz"]}}
        self.world.state(releases=self.releases, runs=[])
        self.before = self.entries_on_main()
        self.text = self.main_has("entries/packs/%s.json" % OLD)
        self.world.forget_calls()

    def withdrawn(self):
        self.assertEqual(self.entries_on_main(), sorted([one for one in self.before if one != "packs/" + OLD] + ["withdrawn/" + OLD]))
        self.assertEqual(self.main_has("entries/withdrawn/%s.json" % OLD), self.text)
        self.assertNotIn(OLD, self.main_has("packs.json"))
        self.assertIn("zh-pinyin-1.0.0", self.main_has("packs.json"))
        self.assertEqual(self.world.state()["releases"], self.releases)
        self.assertEqual([one["state"] for one in self.world.state()["pulls"]], ["MERGED"])
        self.index_is_right()

    def test_the_entry_moves_and_the_other_entries_and_the_release_stay(self):
        self.good(self.publish("--withdraw", OLD), OLD + " is not offered any more")
        self.withdrawn()
        self.assertEqual([call for call in self.world.calls("gh release")], [])

    def test_a_coding_pack_is_withdrawn_too(self):
        entry_file(self.world.entries, entry("go", "1.0.0", "0.6.7", coding=True))
        self.commit_to_main()
        self.good(self.publish("--withdraw", "go-1.0.0"))
        self.assertIn("withdrawn/go-1.0.0", self.entries_on_main())
        self.assertNotIn("coding/go-1.0.0", self.entries_on_main())
        self.index_is_right()

    def test_withdrawing_twice_does_no_harm(self):
        self.good(self.publish("--withdraw", OLD))
        self.good(self.publish("--withdraw", OLD), "withdrawn already")
        self.withdrawn()

    def test_the_last_pack_for_app_0_6_2_cannot_be_withdrawn(self):
        for label in ("zh-pinyin-1.0.0", "ko-hangul-1.0.0", "hi-phonetic-1.0.0"):
            with self.subTest(label):
                self.refused(self.publish("--withdraw", label), "app 0.6.2 would get no", "cannot be withdrawn")
        self.refused(self.publish("--withdraw", "c-1.0.1"), "app 0.6.7 would get no coding pack")
        self.unchanged()

    def test_a_pull_request_of_a_fork_with_the_same_branch_name_is_not_taken(self):
        self.takes_its_own_pull_request("withdraw-" + OLD, self.withdrawn, "--withdraw", OLD)

    def unchanged(self):
        self.assertEqual(self.entries_on_main(), self.before)
        self.assertEqual(self.world.state()["pulls"], [])
        self.assertEqual(self.world.git("rev-parse", "HEAD"), self.commit)
        self.assertEqual(self.world.git("status", "--porcelain"), "")
        self.nothing_left()

    def test_an_unknown_version_is_refused(self):
        for label in ("zh-pinyin-1.1.9", "ja-kana-1.0.0", "coding-c-1.0.1", "zh-pinyin-1.1.0.0"):
            with self.subTest(label):
                self.refused(self.publish("--withdraw", label), label + " is not in entries/")
        self.unchanged()

    def test_a_clone_with_changes_stops_it(self):
        write(self.world.at("repo/new.txt"), "x")
        self.refused(self.publish("--withdraw", OLD), "this clone has changes")

    def test_stopped_after_a_step_and_started_again_it_ends_well(self):
        self.good(self.publish("--withdraw", OLD))
        cases = [(at, when, call.replace(self.world.path, "")) for at, call in enumerate(self.world.calls(), 1)
                 if any(word in call for word in CHANGING) for when in ("before", "after")]
        self.assertGreater(len(cases), 8)
        self.each(cases, one_failure)


if __name__ == "__main__":
    unittest.main()
