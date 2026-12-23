"""Scripts/publish.sh stops, and nothing is released, pushed or merged. The good way is in test_publish_goes_on.py."""
import json
import os
import unittest

from publishing import BYTES, LABEL, REAL, PublishCase, tearDownModule
from support import RELEASES, entry, entry_file, versions, write


class Clone(PublishCase):
    def test_a_clone_with_changes_stops_it(self):
        write(self.world.at("repo/new.txt"), "x")
        self.stops(self.publish(), "this clone has changes")
        os.remove(self.world.at("repo/new.txt"))
        write(self.world.at("repo/versions.mk"), versions())
        self.stops(self.publish(), "this clone has changes")

    def test_a_clone_with_changes_stops_it_also_when_git_cannot_tell(self):
        write(self.world.at("repo/new.txt"), "x")
        write(self.world.at("fake/fail"), "2 before\n")
        result = self.publish()
        self.assertEqual(self.world.calls()[1], "git status --porcelain")
        self.stops(result)

    def test_a_clone_that_is_ahead_of_origin_main_stops_it(self):
        ahead = self.commit
        write(self.world.at("repo/new.txt"), "x")
        self.world.git("add", "-A")
        self.world.git("commit", "-qm", "not pushed")
        self.refused(self.publish(), "not at origin/main")
        self.world.git("reset", "-q", "--hard", ahead)
        self.nothing_happened()

    def test_a_clone_behind_origin_main_stops_it_when_more_than_a_publication_is_new(self):
        old = self.commit
        write(self.world.at("repo/Scripts/new.sh"), "x")
        entry_file(self.world.entries, entry("ko-hangul", "1.0.1", "0.6.2"))
        self.commit_to_main()
        self.world.git("reset", "-q", "--hard", old)
        self.refused(self.publish(), "not at origin/main")
        self.assertEqual(self.world.git("rev-parse", "HEAD"), old)
        self.assertEqual(self.world.state()["releases"], {})

    def test_an_origin_that_cannot_be_read_stops_it(self):
        self.world.git("remote", "set-url", "origin", self.world.at("nowhere"))
        self.stops(self.publish(), "origin cannot be read")


class Runs(PublishCase):
    def test_no_run_stops_it(self):
        self.world.state(runs=[])
        self.stops(self.publish(), "has no run")

    def test_a_red_or_cancelled_run_stops_it(self):
        for conclusion in ("failure", "cancelled", "timed_out", "skipped"):
            with self.subTest(conclusion):
                self.world.state(runs=[self.a_run(conclusion=conclusion)])
                self.stops(self.publish(), "failed: nothing is published")

    def test_a_running_run_stops_it(self):
        for status in ("in_progress", "queued"):
            with self.subTest(status):
                self.world.state(runs=[self.a_run(status=status, conclusion="")])
                self.stops(self.publish(), "not finished")

    def test_a_run_of_a_pull_request_or_of_another_branch_stops_it(self):
        for changes in ({"event": "pull_request"}, {"event": "schedule"}, {"headBranch": "other"}):
            with self.subTest(changes):
                self.world.state(runs=[self.a_run(**changes)])
                self.stops(self.publish(), "has no run on main")

    def test_a_run_of_another_commit_stops_it(self):
        self.world.state(runs=[self.a_run(headSha="9" * 40)])
        self.stops(self.publish(), "has no run on main")

    def test_expired_files_stop_it(self):
        self.world.state(artifacts=[{"name": "packs", "expired": True}])
        self.stops(self.publish(), "no longer has the files")

    def test_a_run_that_built_nothing_is_green_and_publishes_nothing(self):
        self.world.state(artifacts=[])
        self.good(self.publish(), "nothing to publish")
        self.nothing_happened()


class Packs(PublishCase):
    def test_an_archive_with_another_checksum_or_size_than_its_entry_stops_it(self):
        archive = self.world.at("fake/run", LABEL + ".tar.xz")
        for data in (b"THE NEW PACK", BYTES + b"\n", b""):
            with self.subTest(data):
                write(archive, data)
                self.stops(self.publish(), LABEL, "SHA-256")
        self.built("zh-pinyin", "1.2.0", "0.7.9", BYTES, size=len(BYTES) + 1)
        self.stops(self.publish(), LABEL)

    def test_a_missing_archive_or_list_of_changes_stops_it(self):
        for file, said in ((LABEL + ".tar.xz", "no archive for "), (LABEL + ".changes.txt", "no list of changes for ")):
            with self.subTest(file):
                os.rename(self.world.at("fake/run", file), self.world.at("away"))
                self.stops(self.publish(), said + LABEL)
                os.rename(self.world.at("away"), self.world.at("fake/run", file))

    def test_a_number_that_was_used_before_stops_it(self):
        self.built("ko-hangul", "1.0.0", "0.6.2", b"other")
        self.stops(self.publish(), "ko-hangul-1.0.0", "never used again")

    def test_a_number_that_was_withdrawn_stops_it(self):
        entry_file(self.world.entries, entry("ko-hangul", "1.0.1", "0.6.2"), "withdrawn/ko-hangul-1.0.1.json")
        self.commit_to_main()
        self.built("ko-hangul", "1.0.1", "0.6.2", b"other")
        self.stops(self.publish(), "ko-hangul-1.0.1", "never used again")

    def test_an_address_that_is_not_of_its_release_stops_it(self):
        for url in (RELEASES + "zh-pinyin-1.1.0/zh-pinyin-1.2.0.tar.xz", RELEASES + LABEL + "/zh-pinyin-1.1.0.tar.xz",
                    "https://evil.example/zh-pinyin-1.2.0.tar.xz", RELEASES + "coding-" + LABEL + "/zh-pinyin-1.2.0.tar.xz"):
            with self.subTest(url):
                self.built("zh-pinyin", "1.2.0", "0.7.9", BYTES, url=url)
                self.stops(self.publish(), LABEL, "address")

    def test_an_address_in_another_repository_stops_the_real_way(self):
        """The real repository only by name: origin's address is made up by the fake git, and nothing real is reached."""
        write(self.world.at("fake/origin"), REAL + "\n")
        self.stops(self.world.run("Scripts/publish.sh"), LABEL, "not of this repository")

    def test_a_minimum_app_for_which_the_index_would_not_be_signed_stops_it(self):
        self.built("zh-pinyin", "1.2.0", "0.7.8", BYTES)
        result = self.publish()
        self.stops(result, "would not be signed")
        self.assertEqual(result.code, 1)
        self.assertNotIn("--approved", result.all)

    def test_a_release_that_holds_other_bytes_stops_it_and_keeps_them(self):
        kept = self.world.at("fake/assets", LABEL, LABEL + ".tar.xz")
        write(kept, b"other bytes")
        for draft in (False, True):
            with self.subTest(draft=draft):
                releases = {LABEL: {"draft": draft, "assets": [LABEL + ".tar.xz"]}}
                self.world.state(releases=releases)
                self.refused(self.publish(), "holds other bytes")
                self.assertEqual(self.world.state()["releases"], releases)
                self.world.state(releases={})
                self.nothing_happened()
                with open(kept, "rb") as file:
                    self.assertEqual(file.read(), b"other bytes")


class Approval(PublishCase):
    def test_more_than_words_without_approved_stops_it_with_3_and_shows_the_changes(self):
        for last in ("words-only: no", "words-only: yes ", "", "| words-only: yes", "words-only: yes\nmore"):
            with self.subTest(last):
                self.built("zh-pinyin", "1.2.0", "0.7.9", BYTES, last=last)
                result = self.publish()
                self.stops(result, "the list of changes", "--approved " + LABEL)
                self.assertEqual(result.code, 3)

    def test_more_than_words_with_approved_is_published(self):
        self.built("zh-pinyin", "1.2.0", "0.7.9", BYTES, last="words-only: no")
        self.good(self.publish("--approved", LABEL))
        self.published()

    def test_approved_for_another_version_stops_it(self):
        for last in ("words-only: yes", "words-only: no"):
            for other in ("zh-pinyin-1.2.1", "zh-pinyin-1.2.0.0", "ko-hangul-1.2.0"):
                with self.subTest(last, other=other):
                    self.built("zh-pinyin", "1.2.0", "0.7.9", BYTES, last=last)
                    self.stops(self.publish("--approved", other), "--approved " + other)

    def test_approved_for_one_pack_does_not_approve_the_other(self):
        self.built("zh-pinyin", "1.2.0", "0.7.9", BYTES, last="words-only: no")
        self.built("ko-hangul", "1.0.1", "0.6.2", b"ko", last="words-only: no")
        result = self.publish("--approved", LABEL)
        self.stops(result, "More than words changed in: ko-hangul-1.0.1")
        self.assertIn("--approved %s --approved ko-hangul-1.0.1" % LABEL, result.all)

    def test_a_wrong_call_ends_with_2(self):
        for arguments in (("--approved",), ("--approved", "zh-pinyin"), ("--approved", "x; touch y-1.0.0"), ("--force",),
                          ("--withdraw",), ("--withdraw", "../x"), ("--withdraw", "zh-pinyin-1.0.0", "--approved", LABEL)):
            with self.subTest(arguments):
                result = self.publish(*arguments)
                self.stops(result)
                self.assertEqual(result.code, 2)


class OldApps(PublishCase):
    """A pack for apps before 0.7.9: no program has typed with it, so it waits for a yes."""
    def run_built(self, *packs):
        """The run built these packs and no other: (name, version, minimum app, last line of the list of changes)."""
        for name in os.listdir(self.world.at("fake/run")):
            os.remove(self.world.at("fake/run", name))
        for name, version, min_app, last in packs:
            self.built(name, version, min_app, BYTES, last=last)

    def asks(self, result, *labels):
        """It ends with 3, with nothing signed or done, and with the command that holds each of the labels once."""
        self.stops(result)
        self.assertEqual(result.code, 3, str(result))
        self.assertEqual(self.world.calls("swift"), [])
        commands = [line for line in result.out.splitlines() if line.startswith("  Scripts/publish.sh")]
        self.assertEqual(len(commands), 1, str(result))
        words = commands[0].split()
        self.assertEqual(words[1::2], ["--approved"] * len(labels))
        self.assertEqual(sorted(words[2::2]), sorted(labels))

    def test_a_pack_for_an_old_app_waits_for_a_yes_and_is_then_published(self):
        for name, version, min_app in (("zh-pinyin", "1.1.1", "0.7.7"), ("zh-pinyin", "1.1.1", "0.7.8"), ("ko-hangul", "1.0.1", "0.6.2"),
                                       ("ko-hangul", "1.0.1", "0.7.8.5")):
            with self.subTest(name, min_app=min_app):
                self.new_world()
                label = "%s-%s" % (name, version)
                self.run_built((name, version, min_app, "words-only: yes"))
                result = self.publish()
                self.asks(result, label)
                self.assertIn("Note: %s goes to apps before 0.7.9" % label, result.out)
                self.good(self.publish("--approved", label), "Published: " + label)
                self.published(label)

    def test_only_the_pack_for_an_old_app_is_asked_about(self):
        for min_app in ("0.7.9", "0.7.9.0", "0.7.10", "0.8.0", "0.10.0", "1.0.0"):
            with self.subTest(min_app):
                self.run_built(("ko-hangul", "1.0.1", min_app, "words-only: yes"), ("hi-phonetic", "1.0.1", "0.7.8", "words-only: yes"))
                result = self.publish()
                self.asks(result, "hi-phonetic-1.0.1")
                self.assertNotIn("ko-hangul-1.0.1 goes to apps before", result.all)
        self.good(self.publish("--approved", "hi-phonetic-1.0.1"))
        self.assertEqual(sorted(self.world.state()["releases"]), ["hi-phonetic-1.0.1", "ko-hangul-1.0.1"])

    def test_one_approved_answers_for_the_changes_and_for_the_old_app(self):
        self.run_built(("zh-pinyin", "1.1.1", "0.7.7", "words-only: no"))
        result = self.publish()
        self.asks(result, "zh-pinyin-1.1.1")
        self.assertIn("the list of changes", result.out)
        self.assertIn("Note: zh-pinyin-1.1.1 goes to apps before 0.7.9", result.out)
        self.good(self.publish("--approved", "zh-pinyin-1.1.1"))
        self.published("zh-pinyin-1.1.1")

    def test_the_command_holds_the_labels_that_were_approved_already(self):
        self.run_built(("zh-pinyin", "1.2.0", "0.7.9", "words-only: no"), ("ko-hangul", "1.0.1", "0.6.2", "words-only: yes"),
                       ("hi-phonetic", "1.0.1", "0.6.2", "words-only: yes"))
        self.asks(self.publish("--approved", LABEL), LABEL, "ko-hangul-1.0.1", "hi-phonetic-1.0.1")
        self.asks(self.publish("--approved", LABEL, "--approved", "ko-hangul-1.0.1"), LABEL, "ko-hangul-1.0.1", "hi-phonetic-1.0.1")

    def test_the_command_holds_every_label_that_waits_for_whatever_reason(self):
        self.run_built(("zh-pinyin", "1.2.0", "0.7.9", "words-only: no"), ("ko-hangul", "1.0.1", "0.6.2", "words-only: yes"))
        self.asks(self.publish(), LABEL, "ko-hangul-1.0.1")


class Keys(PublishCase):
    def test_the_real_key_is_refused_for_a_copy(self):
        for values in ({}, {"PUBLISH_REPOSITORY": "somebody/copy"}, {"PUBLISH_SITE": "https://copy.example"}):
            with self.subTest(values):
                self.stops(self.world.run("Scripts/publish.sh", **values), "the real key is only for")

    def test_the_real_key_is_refused_for_the_real_origin_with_another_repository_or_site(self):
        write(self.world.at("fake/origin"), REAL + "\n")
        for values in ({"PUBLISH_REPOSITORY": "somebody/copy"}, {"PUBLISH_SITE": "https://copy.example"}):
            with self.subTest(values):
                self.stops(self.world.run("Scripts/publish.sh", **values), "the real key is only for")

    def test_the_real_key_is_accepted_for_the_real_repository(self):
        self.world.state(runs=[])
        for origin in (REAL, REAL[:-4], "git@github.com:MicroZ-LLC/AllInOneIME-languages.git"):
            with self.subTest(origin):
                write(self.world.at("fake/origin"), origin + "\n")
                self.stops(self.world.run("Scripts/publish.sh"), "has no run on main")

    def test_a_repository_whose_name_only_looks_like_the_real_one_is_a_copy(self):
        for origin in ("https://github.com/evil/MicroZ-LLC/AllInOneIME-languages2", "https://github.com/x/AllInOneIME-languages.git",
                       "https://evil.example/MicroZ-LLC/AllInOneIME-languages.git"):
            with self.subTest(origin):
                write(self.world.at("fake/origin"), origin + "\n")
                self.stops(self.world.run("Scripts/publish.sh"), "the real key is only for")

    def test_a_test_key_is_refused_for_the_real_repository(self):
        real, site = "MicroZ-LLC/AllInOneIME-languages", "https://languages.allinoneime.com"
        for values in ({"PUBLISH_REPOSITORY": real}, {"PUBLISH_SITE": site}, {"PUBLISH_REPOSITORY": "", "PUBLISH_SITE": ""}):
            with self.subTest(values):
                self.stops(self.publish(**values), "a test key must not reach the real repository")
        write(self.world.at("fake/origin"), REAL + "\n")
        self.stops(self.publish(), "a test key must not reach the real repository")
        self.assertEqual(self.world.calls("swift") + self.world.calls("gh"), [])


if __name__ == "__main__":
    unittest.main()
