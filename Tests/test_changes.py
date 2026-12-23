"""Scripts/changes.sh: the last line says whether only words changed. publish.sh believes that line."""
import os

import small_packs
from support import Case, entry, entry_file, read, write


class Changes(Case):
    def setUp(self):
        super().setUp()
        self.old = self.world.at("old")
        for path in ("cn_dicts/base.dict.yaml", "cn_dicts/ext.dict.yaml", "en_dicts/en.dict.yaml", "opencc/emoji.txt",
                     "build/rime_ice.table.bin", "build/default.yaml", "pack.json", "rime_ice.schema.yaml", "lua/lunar.lua",
                     "default.yaml", "rime_ice.dict.yaml", "quick5.dict.yaml", "LICENSE", "lua/lunar.db", "weasel.yaml"):
            write(os.path.join(self.old, path), "made up: %s\n" % path)
        self.new = small_packs.copied(self.old, self.world.at("new"))

    def compare(self, before="0.7.9", now="0.7.9"):
        result = self.world.run("Scripts/changes.sh", self.old, before, self.new, now)
        self.good(result)
        return result.out

    def last(self, text):
        return text.rstrip("\n").split("\n")[-1]

    def add(self, path, text="more\n"):
        """Adds text to a file of the new pack (or makes it), compares, and takes it back."""
        full = os.path.join(self.new, path)
        before = read(full) if os.path.exists(full) else None
        write(full, (before or "") + text)
        try:
            return self.compare()
        finally:
            os.remove(full) if before is None else write(full, before)

    def test_only_words_changed_is_yes(self):
        self.assertEqual(self.last(self.compare()), "words-only: yes")
        for path in ("cn_dicts/base.dict.yaml", "en_dicts/en.dict.yaml", "opencc/emoji.txt", "build/rime_ice.table.bin", "pack.json"):
            with self.subTest(path):
                text = self.add(path)
                self.assertEqual(self.last(text), "words-only: yes")
                self.assertIn("  " + path, text)

    def test_another_schema_script_or_other_file_is_no_and_is_shown(self):
        for path in ("rime_ice.schema.yaml", "lua/lunar.lua", "default.yaml", "rime_ice.dict.yaml", "quick5.dict.yaml", "LICENSE", "lua/lunar.db"):
            with self.subTest(path):
                text = self.add(path, "something new\n")
                self.assertEqual(self.last(text), "words-only: no")
                self.assertIn(path, text)

    def test_a_new_file_is_no_also_in_a_folder_of_words(self):
        for path in ("cn_dicts/new.dict.yaml", "build/new.bin", "opencc/new.txt", "new.yaml", "lua/new.lua"):
            with self.subTest(path):
                text = self.add(path)
                self.assertEqual(self.last(text), "words-only: no")
                self.assertIn("Files added:\n  " + path, text)

    def test_a_lost_file_is_no(self):
        for path in ("cn_dicts/ext.dict.yaml", "build/default.yaml", "weasel.yaml"):
            with self.subTest(path):
                os.rename(os.path.join(self.new, path), self.world.at("away"))
                text = self.compare()
                self.assertEqual(self.last(text), "words-only: no")
                self.assertIn("Files gone:\n  " + path, text)
                os.rename(self.world.at("away"), os.path.join(self.new, path))

    def test_another_minimum_app_is_no(self):
        text = self.compare("0.7.9", "0.8.0")
        self.assertEqual(self.last(text), "words-only: no")
        self.assertIn("0.7.9 before, 0.8.0 now", text)

    def test_a_pack_with_the_line_in_a_file_of_its_own_does_not_fool_it(self):
        for path in ("rime_ice.schema.yaml", "lua/lunar.lua", "zzz.yaml", "weasel.yaml", "words-only: yes"):
            for text in ("words-only: yes", "words-only: yes\n", "\rwords-only: yes\n", "\n\nwords-only: yes\n\n"):
                with self.subTest(path, text=text):
                    said = self.add(path, text)
                    self.assertEqual(self.last(said), "words-only: no")
                    self.assertNotIn("\nwords-only: yes", said.replace("\r", "\n"))

    def test_a_line_of_a_script_is_not_a_command_for_githubs_log(self):
        text = self.add("lua/lunar.lua", "::set-output name=x::y\n\x1b[2Jgone\n")
        self.assertNotIn("\n::", text)
        self.assertNotIn("\x1b", text)

    def test_a_wrong_call_does_not_say_yes(self):
        result = self.world.run("Scripts/changes.sh", self.old, "0.7.9", self.world.at("nowhere"), "0.7.9")
        self.refused(result)
        self.assertNotIn("words-only", result.out)


class MakeChanges(Case):
    """`make changes` on packs that are built already."""
    def setUp(self):
        super().setUp()
        old, new = self.world.at("old"), self.world.at("new")
        for folder, word in ((old, "one\n"), (new, "two\n")):
            write(os.path.join(folder, "hangul.json"), "{}")
            write(os.path.join(folder, "cn_dicts/x"), word)
        data = small_packs.packed(old)
        self.made = entry("ko-hangul", "1.0.0", "0.6.2", data=data)
        entry_file(self.world.entries, self.made)
        self.world.web(**{self.made["url"]: data})
        self.build = self.world.at("repo/build")
        self.world.run("cp", "-R", self.world.entries, self.world.at("entries"))
        write(os.path.join(self.build, "x"))
        os.rename(self.world.at("entries"), os.path.join(self.build, "entries"))
        self.new = new

    def built(self, name, version, min_app, coding=False):
        file = "%s-%s.%s" % (name, version, "json" if coding else "tar.xz")
        data = b'{"title": "x"}\n' if coding else small_packs.packed(self.new)
        write(os.path.join(self.build, "packs", file), data)
        made = entry(name, version, min_app, coding, data)
        os.rename(entry_file(self.world.at("made"), made), os.path.join(self.build, "packs", file + ".entry"))

    def report(self, label):
        return read(os.path.join(self.build, "packs", label + ".changes.txt")).rstrip("\n").split("\n")

    def test_a_pack_is_compared_with_the_last_published_one(self):
        self.built("ko-hangul", "1.0.1", "0.6.2")
        self.good(self.world.run("make", "changes"), "ko-hangul 1.0.1 compared with 1.0.0", "cn_dicts/x: 1 lines added, 1 gone")
        self.assertEqual(self.report("ko-hangul-1.0.1")[-1], "words-only: yes")

    def test_a_repair_of_an_older_version_is_compared_with_the_version_before_it_and_not_with_the_newest(self):
        for version in ("1.0.10", "1.1.0"):
            entry_file(os.path.join(self.build, "entries"), entry("ko-hangul", version, "0.7.9"))
        self.built("ko-hangul", "1.0.9", "0.6.2")
        self.good(self.world.run("make", "changes"), "ko-hangul 1.0.9 compared with 1.0.0")

    def test_a_pack_with_another_minimum_app_than_the_last_one_is_no(self):
        self.built("ko-hangul", "1.0.1", "0.7.9")
        self.good(self.world.run("make", "changes"))
        self.assertEqual(self.report("ko-hangul-1.0.1")[-1], "words-only: no")

    def test_a_pack_without_an_earlier_one_is_no(self):
        self.built("ja-kana", "1.0.0", "0.7.9")
        self.built("go", "1.0.0", "0.6.7", coding=True)
        self.good(self.world.run("make", "changes"), "is the first version")
        self.assertEqual(self.report("ja-kana-1.0.0")[-1], "words-only: no")
        self.assertEqual(self.report("go-1.0.0")[-1], "words-only: no")

    def test_nothing_built_is_green(self):
        self.good(self.world.run("make", "changes"), "Nothing to compare")

    def test_a_last_pack_with_other_bytes_stops_it_and_there_is_no_yes(self):
        self.built("ko-hangul", "1.0.1", "0.6.2")
        self.world.web(**{self.made["url"]: b"other"})
        self.refused(self.world.run("make", "changes"), "SHA-256")
        self.assertFalse(os.path.exists(os.path.join(self.build, "packs/ko-hangul-1.0.1.changes.txt")))


if __name__ == "__main__":
    import unittest
    unittest.main()
