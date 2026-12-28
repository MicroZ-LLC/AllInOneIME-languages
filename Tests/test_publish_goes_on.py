"""Scripts/publish.sh publishes; stopped after any step and started again, it ends well; and it waits for the site."""
import os
import unittest

from publishing import BYTES, INDEX_FILES, LABEL, PublishCase, tearDownModule
from support import DOWNLOADS, read, versions, write

# The calls that change something at GitHub, at origin or in the clone: these also fail right after they did their work.
CHANGING = ("gh release create", "gh release upload", "gh release edit", "gh pr create", "gh pr merge", " push ", " commit ",
            " merge ", " worktree add ", " fetch ")


class Publishes(PublishCase):
    def test_a_pack_in_which_only_words_changed_is_published(self):
        self.good(self.publish(), "Published: " + LABEL)
        self.published()
        self.assertEqual(self.world.state()["releases"][LABEL]["target"], self.commit)

    def test_the_release_is_there_before_the_index_names_it(self):
        self.good(self.publish())
        calls = self.world.calls()
        places = [next(at for at, call in enumerate(calls) if word in call) for word in (
            "gh release create", "gh release download", "curl -fsSL ", "swift ", " push ", "gh pr create", "gh pr view", "gh pr merge",
            "curl -fsS ")]
        self.assertEqual(places, sorted(places))

    def test_an_input_language_and_a_coding_language_are_published_in_one_pull_request(self):
        write(self.world.at("repo/versions.mk"), versions(ZH_PINYIN_VERSION="1.2.0", ZH_PINYIN_MIN_APP="0.7.9", CODING_C_VERSION="1.0.2"))
        self.commit_to_main()
        self.built("c", "1.0.2", "0.6.7", b"{}", coding=True)
        self.good(self.publish())
        state = self.world.state()
        self.assertEqual(sorted(state["releases"]), ["coding-c-1.0.2", LABEL])
        self.assertEqual([one["state"] for one in state["pulls"]], ["MERGED"])
        self.assertTrue({"coding/c-1.0.2", "packs/" + LABEL} <= set(self.entries_on_main()))
        self.index_is_right()

    def test_started_again_after_all_is_done_it_changes_nothing(self):
        self.good(self.publish())
        before = len(self.world.calls("gh "))
        self.good(self.publish(), "is the last publication")
        self.assertEqual(len(self.world.calls("gh ")), before)
        self.published()

    def test_a_release_without_its_archive_or_still_a_draft_is_finished(self):
        for draft in (True, False):
            with self.subTest(draft=draft):
                self.new_world()
                self.world.state(releases={LABEL: {"draft": draft, "assets": []}})
                self.good(self.publish())
                self.published()

    def test_a_pack_that_the_site_does_not_serve_yet_is_not_signed(self):
        url = DOWNLOADS + LABEL + ".tar.xz"
        for page, said in ((None, "does not answer with the pack"), (b"other bytes", "answers with other bytes")):
            with self.subTest(said):
                self.new_world()
                if page is None:
                    os.remove(self.world.at("fake/web.json"))
                else:
                    self.world.web(**{url: page})
                self.refused(self.publish(), said, "Nothing was signed", "start again")
                self.assertEqual(self.world.calls("swift"), [])
                self.assertEqual(self.world.state()["pulls"], [])
                self.assertEqual(self.world.git("--git-dir", self.world.origin, "rev-parse", "main"), self.commit)
                self.nothing_left()
                self.world.web(**{url: BYTES})
                self.good(self.publish())
                self.published()

    def test_an_index_with_a_wrong_signature_is_not_pushed(self):
        write(self.world.at("fake/bad-signature"))
        self.refused(self.publish(), "the signature is wrong", "nothing was pushed")
        self.assertEqual(self.world.state()["pulls"], [])
        self.assertEqual(self.world.git("--git-dir", self.world.origin, "rev-parse", "main"), self.commit)
        self.assertEqual([call for call in self.world.calls() if " push " in call], [])
        os.remove(self.world.at("fake/bad-signature"))
        self.good(self.publish())
        self.published()

    def test_a_pull_request_that_would_change_another_file_is_not_pushed(self):
        write(self.world.at("fake/stray-file"))
        self.refused(self.publish(), "would change more than entries/ and the indexes")
        self.assertEqual(self.world.state()["pulls"], [])
        self.assertEqual([call for call in self.world.calls() if " push " in call], [])

    def test_the_check_of_an_older_commit_of_the_pull_request_does_not_count(self):
        self.world.state(checks=["green"], stale=2)
        self.good(self.publish())
        self.assertEqual(len(self.world.calls("gh pr view")), 3)
        self.published()

    def test_a_red_check_of_the_pull_request_stops_it_and_a_green_one_later_ends_well(self):
        self.world.state(checks=["running", "red"])
        self.refused(self.publish(), "failed", "Nothing was merged")
        self.assertEqual([one["state"] for one in self.world.state()["pulls"]], ["OPEN"])
        self.assertEqual(self.world.git("--git-dir", self.world.origin, "rev-parse", "main"), self.commit)
        self.nothing_left()
        self.world.state(checks=["green"])
        self.good(self.publish())
        self.published()

    def test_a_check_that_never_ends_stops_it_with_nothing_merged(self):
        for check in ("none", "running"):
            with self.subTest(check):
                self.world.state(checks=[check])
                self.refused(self.publish(PUBLISH_WAIT="1"), "did not end in 1 seconds")
                self.assertEqual([one["state"] for one in self.world.state()["pulls"]], ["OPEN"])


# Without these there is nothing to publish: a failure of one must end the script with an error, before anything is merged.
NEEDED = ("gh release create", "gh release download", "gh pr create", "gh pr merge", " push -q --force", "swift ", "curl -fsSL ")


def one_failure(case, at, when, call):
    write(case.world.at("fake/fail"), "%d %s\n" % (at, when))
    first = case.publish()
    case.assertNotIn("Traceback", first.all)
    case.assertGreaterEqual(len(read(case.world.at("fake/count"))), at)
    if when == "before" and any(word in call for word in NEEDED):
        case.refused(first, "✗")
        case.assertNotIn("MERGED", [one["state"] for one in case.world.state()["pulls"]])
    case.good(case.publish())
    case.published()


class Stopped(PublishCase):
    """Each call of git, gh, curl and swift fails once, one after the other; then the script is started again."""
    def fail_each(self, *tools):
        self.good(self.publish())
        calls = self.world.calls()
        self.assertGreater(len(calls), 30)
        cases = [(at, when, call.replace(self.world.path, "")) for at, call in enumerate(calls, 1) if call.split()[0] in tools
                 for when in (("before", "after") if any(word in call for word in CHANGING) else ("before",))]
        self.assertGreater(len(cases), 5)
        self.each(cases, one_failure)

    def test_after_each_call_of_gh_it_ends_well(self):
        self.fail_each("gh")

    def test_after_each_call_of_git_it_ends_well(self):
        self.fail_each("git")

    def test_after_each_call_of_curl_or_swift_it_ends_well(self):
        self.fail_each("curl", "swift")


class Served(PublishCase):
    def test_it_waits_while_the_site_serves_other_bytes_and_then_goes_on(self):
        write(self.world.at("fake/late"), "10")
        self.good(self.publish(), "serves exactly the committed index")
        self.assertGreaterEqual(len(self.world.calls("curl")), 12)
        self.published()

    def test_it_looks_at_each_of_the_four_files(self):
        self.good(self.publish())
        for name in INDEX_FILES:
            self.assertTrue([call for call in self.world.calls("curl") if call.endswith("/" + name)], name)

    def test_a_site_that_never_serves_the_index_ends_it_with_an_error_that_says_what_to_do(self):
        write(self.world.at("fake/late"), "1000000")
        self.world.state(checks=["green"])
        self.refused(self.publish(PUBLISH_WAIT="1"), "still serves other bytes", "packs.json", "start this script again")
        self.published()
        self.refused(self.publish(PUBLISH_WAIT="1"), "still serves other bytes")
        os.remove(self.world.at("fake/late"))
        self.good(self.publish())
        self.published()


if __name__ == "__main__":
    unittest.main()
