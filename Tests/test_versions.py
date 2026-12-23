"""versions.mk holds only comments and `NAME := value`: make never reads another line, and nothing in it runs."""
import os

from support import Case, versions, write


class VersionsFile(Case):
    def make(self, text, *arguments):
        write(self.world.at("repo/versions.mk"), text)
        return self.world.run("make", *(arguments or ("help",)))

    def test_comments_empty_lines_and_plain_values_are_accepted(self):
        self.good(self.make("# one\n\nZH_PINYIN_VERSION := 1.2.0\n# $(shell this is only a comment)\nRIME_ICE_TAG := 2026.06.30\n"),
                  "make packs")

    def test_a_line_with_code_is_refused_and_the_code_does_not_run(self):
        stolen = self.world.at("stolen")
        touch = "touch " + stolen
        lines = {
            "a call of the shell": "ZH_PINYIN_VERSION := $(shell %s)" % touch,
            "a call of the shell in braces": "ZH_PINYIN_VERSION := ${shell %s}" % touch,
            "a call of the shell alone": "$(shell %s)" % touch,
            "a call in a name": "$(shell %s)_VERSION := 1.0.0" % touch,
            "an eval": "$(eval X := $(shell %s))" % touch,
            "an eval that is not closed": "$(eval",
            "a rule in one line": "help: ; %s" % touch,
            "a rule": "help:\n\t%s" % touch,
            "a tab line": "\t%s" % touch,
            "a line that goes on": "ZH_PINYIN_VERSION := 1.0.0\\\n$(shell %s)" % touch,
            "a comment that goes on": "# a comment \\\n$(shell %s)" % touch,
            "+=": "ZH_PINYIN_VERSION += $(shell %s)" % touch,
            "=": "ZH_PINYIN_VERSION = 1.0.0",
            "?=": "ZH_PINYIN_VERSION ?= 1.0.0",
            "!=": "ZH_PINYIN_VERSION != %s" % touch,
            "::=": "ZH_PINYIN_VERSION ::= 1.0.0",
            "include": "include other.mk",
            "-include": "-include other.mk",
            "define": "define X_VERSION",
            "export": "export ZH_PINYIN_VERSION := 1.0.0",
            "a semicolon": "ZH_PINYIN_VERSION := 1.0.0;%s" % touch.replace(" ", "${IFS}"),
            "a backquote": "ZH_PINYIN_VERSION := `%s`" % touch,
            "a backquote without a space": "ZH_PINYIN_VERSION := `id`",
            "a second word": "ZH_PINYIN_VERSION := 1.0.0 2.0.0",
            "a comment behind a value": "ZH_PINYIN_VERSION := 1.0.0 # new",
            "a carriage return": "ZH_PINYIN_VERSION := 1.0.0\r",
            "a value that begins like an option": "ZH_PINYIN_VERSION := -rf",
        }
        write(self.world.at("repo/other.mk"), "$(shell %s)\n" % touch)
        for what, line in lines.items():
            with self.subTest(what):
                result = self.make("# first\n%s\n" % line)
                self.refused(result, "versions.mk line ", "Nothing was run")
                self.assertNotIn("make packs", result.out)
                self.assertFalse(os.path.exists(stolen), "the code in the line ran")

    def test_no_target_runs_after_a_bad_line(self):
        for target in ("packs", "changes", "type", "check-index", "lua-list"):
            with self.subTest(target):
                self.refused(self.make(versions() + "include other.mk\n", target), "versions.mk line ")
        self.assertEqual(self.world.calls(), [])

    def test_a_name_of_another_form_is_refused(self):
        for name in ("PATH", "SHELL", "MAKEFLAGS", "MAKEFILE_VERSION", "zh_pinyin_VERSION", "ENTRIES", "VERSION", "PYTHON"):
            with self.subTest(name):
                self.refused(self.make("%s := 1.0.0\n" % name), "line 1", "a name is in capitals")

    def test_an_unknown_name_of_the_right_form_is_accepted_and_builds_nothing(self):
        self.good(self.make(versions(SOMETHING_ELSE_VERSION="9.9.9"), "packs"), "Nothing to build")

    def test_a_name_that_is_there_twice_is_refused(self):
        self.refused(self.make("A_TAG := 1\nB_TAG := 1\nA_TAG := 2\n"), "line 3", "twice")

    def test_an_empty_value_is_refused(self):
        for line in ("ZH_PINYIN_VERSION :=", "ZH_PINYIN_VERSION := ", "ZH_PINYIN_VERSION :=  "):
            with self.subTest(line):
                self.refused(self.make(line + "\n"), "line 1")

    def test_a_checksum_or_commit_of_the_wrong_length_or_letters_is_refused(self):
        for line in ("X_SHA256 := " + "a" * 63, "X_SHA256 := " + "A" * 64, "X_COMMIT := " + "a" * 41, "X_COMMIT := main"):
            with self.subTest(line):
                self.refused(self.make(line + "\n"), "line 1", "hex digits")
        self.good(self.make("X_SHA256 := %s\nX_COMMIT := %s\n" % ("a" * 64, "0" * 40)))

    def test_a_file_that_is_missing_or_not_text_is_refused(self):
        self.refused(self.make(b"A_TAG := \xff\n"), "cannot be read")
        os.remove(self.world.at("repo/versions.mk"))
        self.refused(self.world.run("make", "help"), "cannot be read")

    def test_a_missing_version_of_a_pack_stops_the_build(self):
        text = "".join(line for line in versions().splitlines(True) if not line.startswith("KO_HANGUL_MIN_APP"))
        self.refused(self.make(text, "packs"), "versions.mk has no KO_HANGUL_MIN_APP")


if __name__ == "__main__":
    import unittest
    unittest.main()
