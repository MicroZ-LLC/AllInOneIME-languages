"""Scripts/publish.sh and its pull request: which one it takes, how long it waits for the checks, and when it merges."""
import unittest

from publishing import LABEL, PublishCase, tearDownModule
from support import write

# A clock that goes on only when the script sleeps: hours pass at once, and a slow machine changes nothing.
DATE = '#!/bin/sh\n[ "$*" = +%s ] || exec /bin/date "$@"\ncat "$FAKE/clock"\n'
SLEEP = '#!/bin/sh\nread -r now < "$FAKE/clock"\necho $((now + $1)) > "$FAKE/clock"\n'


class Checks(PublishCase):
    """In these tests PUBLISH_WAIT is 100 seconds, and the script looks every 50."""
    def new_world(self):
        super().new_world()
        write(self.world.at("fake/clock"), "1000000\n")
        write(self.world.at("fake/bin/date"), DATE, 0o755)
        write(self.world.at("fake/bin/sleep"), SLEEP, 0o755)

    def with_checks(self, *checks):
        """Publishes in a new world where GitHub gives these answers, one after the other: see gh_pr_view in fake_tools.py."""
        self.new_world()
        self.world.state(checks=list(checks))
        return self.publish(PUBLISH_WAIT="100", PUBLISH_POLL="50")

    def looked(self, times):
        self.assertEqual(len(self.world.calls("gh pr view")), times)

    def merged_after(self, times, result):
        self.good(result)
        self.looked(times)
        self.published()

    def not_merged(self, times, result, *said):
        self.refused(result, *said)
        self.looked(times)
        self.assertEqual(self.world.calls("gh pr merge"), [])
        self.assertEqual([one["state"] for one in self.world.state()["pulls"]], ["OPEN"])
        self.assertEqual(self.world.git("--git-dir", self.world.origin, "rev-parse", "main"), self.commit)
        self.nothing_left()

    def test_while_main_does_not_let_it_merge_it_waits_also_when_index_is_green(self):
        for held in ("BLOCKED", "UNKNOWN"):
            with self.subTest(held):
                self.merged_after(4, self.with_checks("green " + held, "green " + held, "green " + held + " SUCCESS", "green CLEAN"))

    def test_with_index_green_and_any_other_state_it_merges_at_once_while_pack_still_runs(self):
        # A second look would find a red check.
        for state in ("CLEAN", "UNSTABLE", "HAS_HOOKS", ""):
            with self.subTest(state):
                self.merged_after(2, self.with_checks("green BLOCKED", "green " + state, "red " + state))

    def test_while_it_is_held_any_check_that_failed_ends_it(self):
        cases = [("green BLOCKED", conclusion) for conclusion in ("FAILURE", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE")]
        for before, conclusion in cases + [("green UNKNOWN", "FAILURE"), ("running BLOCKED", "FAILURE"), ("running UNKNOWN", "CANCELLED")]:
            with self.subTest(before, conclusion=conclusion):
                self.not_merged(2, self.with_checks(before, before + " " + conclusion),
                                "a check of pull request 40 failed", "Nothing was merged")

    def test_while_it_is_held_a_check_that_ended_without_failing_does_not_end_it(self):
        for conclusion in ("SUCCESS", "SKIPPED", "NEUTRAL"):
            with self.subTest(conclusion):
                self.merged_after(2, self.with_checks("green BLOCKED " + conclusion, "green CLEAN " + conclusion))

    def test_when_it_is_not_held_a_red_pack_does_not_matter_and_a_red_index_ends_it(self):
        self.merged_after(3, self.with_checks("green BLOCKED", "running UNSTABLE FAILURE", "green UNSTABLE FAILURE"))
        for state in ("CLEAN", "UNSTABLE", ""):
            with self.subTest(state):
                self.not_merged(2, self.with_checks("running " + state, "red " + state), "a check of pull request 40 failed")

    def test_index_has_publish_wait_and_a_block_that_is_left_has_four_times_as_long(self):
        for state in ("", " CLEAN", " BLOCKED", " UNKNOWN"):
            with self.subTest("running" + state):
                self.not_merged(3, self.with_checks("running" + state), "did not end in 100 seconds")
        for state in (" BLOCKED", " UNKNOWN"):
            with self.subTest("green" + state):
                self.not_merged(9, self.with_checks("green" + state), "did not end in 400 seconds")
        self.world.state(checks=["green CLEAN"])
        self.good(self.publish())
        self.published()

    def test_one_start_is_enough_for_a_long_block_and_nothing_is_done_twice(self):
        self.merged_after(9, self.with_checks(*["running BLOCKED"] * 2 + ["green BLOCKED"] * 6 + ["green CLEAN"]))
        calls = self.world.calls()
        # The test key signs both indexes.
        for word, times in (("swift ", 2), (" commit ", 1), (" push -q --force ", 1), ("gh release create ", 1),
                            ("gh pr create ", 1), ("gh pr merge ", 1)):
            self.assertEqual(len([call for call in calls if word in call]), times, word)


class Forks(PublishCase):
    def test_a_pull_request_of_a_fork_with_the_same_branch_name_is_not_taken(self):
        self.takes_its_own_pull_request("publish-" + LABEL, self.published)


if __name__ == "__main__":
    unittest.main()
