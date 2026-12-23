"""The weekly look for a new rime-ice (Scripts/upstream.sh), with a fake gh."""
import os

from support import REPOSITORY, Case, versions, write

NEWER = "2026.09.01"


class Upstream(Case):
    def setUp(self):
        super().setUp()
        write(self.world.at("repo/versions.mk"), versions(RIME_ICE_TAG="2026.06.30"))
        self.world.state(issues=[], upstream=[])

    def look(self, *tags, **more):
        """Runs the look; tags are names, or whole releases."""
        self.world.state(upstream=[tag if isinstance(tag, dict) else {"tag_name": tag, "draft": False, "prerelease": False}
                                   for tag in tags])
        return self.world.run("Scripts/upstream.sh", GITHUB_REPOSITORY=REPOSITORY, **more)

    def titles(self):
        return [one["title"] for one in self.world.state()["issues"]]

    def test_a_newer_release_opens_one_issue_with_its_tag_and_the_pin(self):
        self.good(self.look("2026.07.15", NEWER, "2026.06.30"))
        self.assertEqual(self.titles(), ["rime-ice %s is out" % NEWER])
        self.assertIn("2026.06.30", self.world.state()["issues"][0]["body"])

    def test_a_second_look_opens_no_other_issue(self):
        self.look(NEWER)
        self.good(self.look(NEWER), "There is an issue already")
        self.assertEqual(len(self.titles()), 1)

    def test_a_second_look_opens_no_other_issue_when_the_first_was_closed(self):
        self.look(NEWER)
        issues = self.world.state()["issues"]
        issues[0]["state"] = "closed"
        self.world.state(issues=issues)
        self.good(self.look(NEWER), "There is an issue already")
        self.assertEqual(len(self.titles()), 1)

    def test_a_still_newer_release_opens_another_issue(self):
        self.look(NEWER)
        self.good(self.look(NEWER, "2026.10.01"))
        self.assertEqual(len(self.titles()), 2)

    def test_another_tag_opens_no_issue_and_runs_nothing(self):
        stolen = self.world.at("repo/x")
        for tag in ("nightly", "2026.13.99; rm -rf ~", "$(touch x)", "`touch x`", "2026.09.01$(touch x)", "2026.09.01\ntouch x",
                    "2026.09.01 ", "v2026.09.01", "2026.9.1", "2026.09.01.1", "'; touch x; '", "2026.09.01\n", None, "٢٠٢٦.٠٩.٠١"):
            with self.subTest(repr(tag)):
                write(self.world.at("home/kept"))
                self.good(self.look(tag), "no release after 2026.06.30")
                self.assertEqual(self.titles(), [])
                self.assertFalse(os.path.exists(stolen))
                self.assertTrue(os.path.exists(self.world.at("home/kept")))
        self.assertEqual(self.world.calls("gh issue"), [])

    def test_the_same_or_an_older_release_opens_no_issue(self):
        self.good(self.look("2026.06.30", "2026.06.29", "2025.12.31", "1999.01.01"), "no release after")
        self.good(self.look(), "no release after")
        self.assertEqual(self.titles(), [])

    def test_a_draft_or_a_prerelease_opens_no_issue(self):
        self.good(self.look({"tag_name": NEWER, "draft": True, "prerelease": False}, {"tag_name": NEWER, "draft": False, "prerelease": True}))
        self.assertEqual(self.titles(), [])

    def test_the_schedule_is_switched_on_again_also_when_nothing_is_new(self):
        for tag in ("2026.06.30", NEWER):
            self.world.state(changed=[])
            self.good(self.look(tag))
            self.assertEqual(self.world.state()["changed"], [["PUT", "repos/%s/actions/workflows/packs.yml/enable" % REPOSITORY]])

    def test_no_other_text_from_upstream_gets_into_the_issue(self):
        evil = "PLANTED @everyone"
        self.good(self.look({"tag_name": NEWER, "draft": False, "prerelease": False, "name": evil, "body": evil,
                             "html_url": "https://evil.example/PLANTED", "author": {"login": evil}}))
        issue = self.world.state()["issues"][0]
        self.assertNotIn("PLANTED", str(issue) + "\n".join(self.world.calls()))
        self.assertNotIn("evil.example", str(issue))

    def test_gh_that_fails_opens_no_issue_and_is_red(self):
        for call in ("1", "2", "3"):
            with self.subTest(call=call):
                write(self.world.at("fake/count"), "0\n")
                write(self.world.at("fake/fail"), call + " before\n")
                self.refused(self.look(NEWER))
                self.assertEqual(self.titles(), [])

    def test_it_needs_the_name_of_the_repository(self):
        self.refused(self.world.run("Scripts/upstream.sh"), "GITHUB_REPOSITORY")
        self.assertEqual(self.world.calls(), [])


if __name__ == "__main__":
    import unittest
    unittest.main()
