"""entries/: one file for each published version. What Scripts/entries.py refuses, and the good case beside it."""
import json
import os

from support import Case, entry, entry_file, write


class Entries(Case):
    def add(self, name, version, min_app, coding=False, file=None, **changes):
        return entry_file(self.world.entries, entry(name, version, min_app, coding, **changes), file)

    def check(self):
        return self.world.python("entries.py", "check")

    def without(self, path):
        os.remove(os.path.join(self.world.entries, path))

    def test_the_usual_entries_are_accepted(self):
        self.good(self.check(), "3 input language and 1 coding entries, 0 withdrawn")

    def test_a_missing_minimum_app_is_refused(self):
        self.add("ko-hangul", "1.0.1", None)
        self.refused(self.check(), "ko-hangul-1.0.1.json", "minimum app", "missing")

    def test_a_mistyped_minimum_app_is_refused(self):
        for text in ("0,7,9", "0.7", "v0.7.9", "", "0.7.9 ", " 0.7.9", "0.7.9\n", "0.7.x", "00.7.9", "0.7.09", "0..9",
                     "0.7.9.1.2", "0.7.-9", "٠.٧.٩", 7, 0, ["0.7.9"], True):
            with self.subTest(repr(text)):
                path = self.add("ko-hangul", "1.0.1", "0.7.9", minAppVersion=text)
                self.refused(self.check(), "ko-hangul-1.0.1.json", "minimum app")
                os.remove(path)
        self.add("ko-hangul", "1.0.1", "0.7.9")
        self.good(self.check())

    def test_a_minimum_app_that_goes_down_while_the_version_goes_up_is_refused(self):
        self.add("zh-pinyin", "1.1.9", "0.7.8")
        path = self.add("zh-pinyin", "1.1.10", "0.7.7")
        self.refused(self.check(), "zh-pinyin-1.1.10", "must not go down")
        os.remove(path)
        self.add("zh-pinyin", "1.1.10", "0.7.8")
        self.good(self.check())

    def test_the_minimum_app_of_a_coding_pack_must_not_go_down_either(self):
        self.add("c", "1.0.2", "0.8.0", coding=True)
        path = self.add("c", "1.0.3", "0.7.10", coding=True)
        self.refused(self.check(), "c-1.0.3", "must not go down")
        os.remove(path)
        self.add("c", "1.0.3", "0.8.0", coding=True)
        self.good(self.check())

    def test_a_new_version_for_an_app_before_0_7_9_is_refused_unless_it_is_1_0_or_1_1(self):
        for name, version, min_app, fine in (
                ("zh-pinyin", "1.2.0", "0.7.8", False), ("zh-pinyin", "1.2.0", "0.7.9", True),
                ("zh-pinyin", "1.10.0", "0.7.8", False), ("zh-pinyin", "2.0.0", "0.7.7", False),
                ("zh-pinyin", "2.1.0", "0.7.8", False), ("zh-pinyin", "1.2.0", "0.7.8.9", False),
                ("zh-pinyin", "1.0.7", "0.7.7", True), ("zh-pinyin", "1.1.3", "0.7.7", True),
                ("ko-hangul", "1.2.0", "0.6.2", False), ("hi-phonetic", "1.2.0", "0.7.10", True)):
            with self.subTest("%s %s for app %s" % (name, version, min_app)):
                path = self.add(name, version, min_app)
                if fine:
                    self.good(self.check())
                else:
                    self.refused(self.check(), "%s-%s" % (name, version), "0.7.9")
                os.remove(path)

    def test_a_coding_pack_for_an_app_before_0_6_7_is_refused(self):
        self.without("coding/c-1.0.1.json")
        self.add("c", "1.0.1", "0.6.6", coding=True)
        self.refused(self.check(), "c-1.0.1", "0.6.7")
        self.add("c", "1.0.1", "0.6.7", coding=True)
        self.good(self.check())

    def test_a_file_name_that_is_not_the_name_and_version_of_its_entry_is_refused(self):
        for file in ("packs/ko-hangul-1.0.2.json", "packs/ko-hangul.json", "packs/ko-hangul-1.0.1.txt", "packs/hi-phonetic-1.0.1.json"):
            with self.subTest(file):
                path = self.add("ko-hangul", "1.0.1", "0.6.2", file=file)
                self.refused(self.check(), file, "must be called ko-hangul-1.0.1.json")
                os.remove(path)

    def test_an_entry_in_the_folder_of_the_other_index_is_refused(self):
        self.add("ko-hangul", "1.0.1", "0.6.2", file="coding/ko-hangul-1.0.1.json")
        self.refused(self.check(), "belongs in packs/")

    def test_a_file_beside_the_folders_is_refused(self):
        self.add("ko-hangul", "1.0.1", "0.6.2", file="ko-hangul-1.0.1.json")
        self.refused(self.check(), "entries belong in")

    def test_two_entries_with_one_address_are_refused(self):
        first = entry("ko-hangul", "1.0.0", "0.6.2")
        self.add("ko-hangul", "1.0.1", "0.6.2", url=first["url"])
        self.refused(self.check(), "address")

    def test_an_address_that_is_not_https_is_refused(self):
        for url in ("http://copy.example/a.tar.xz", "file:///etc/hosts", "https://copy.example/a b"):
            with self.subTest(url):
                self.add("ko-hangul", "1.0.1", "0.6.2", url=url)
                self.refused(self.check(), "not https")

    def test_app_0_6_2_must_get_a_chinese_a_korean_and_a_hindi_pack(self):
        for name in ("zh-pinyin", "ko-hangul", "hi-phonetic"):
            with self.subTest(name):
                self.without("packs/%s-1.0.0.json" % name)
                self.refused(self.check(), "app 0.6.2 would get no", name)
                newer = self.add(name, "1.0.1", "0.6.3")
                self.refused(self.check(), "app 0.6.2 would get no", name)
                os.remove(newer)
                self.add(name, "1.0.0", "0.6.2")
                self.good(self.check())

    def test_app_0_6_7_must_get_a_coding_pack(self):
        self.without("coding/c-1.0.1.json")
        self.refused(self.check(), "app 0.6.7 would get no coding pack")
        self.add("c", "1.0.2", "0.6.8", coding=True)
        self.refused(self.check(), "app 0.6.7 would get no coding pack")
        self.add("go", "1.0.0", "0.6.7", coding=True)
        self.good(self.check())

    def test_a_version_that_is_published_and_withdrawn_is_refused(self):
        self.add("ko-hangul", "1.0.0", "0.6.2", file="withdrawn/ko-hangul-1.0.0.json")
        self.refused(self.check(), "withdrawn/ko-hangul-1.0.0.json", "used already")

    def test_one_number_written_in_two_ways_is_refused(self):
        self.add("ko-hangul", "1.0.0.0", "0.6.2")
        self.refused(self.check(), "used already")

    def test_a_withdrawn_entry_is_read_with_the_same_care(self):
        self.add("ko-hangul", "1.0.1", "0.7", file="withdrawn/ko-hangul-1.0.1.json")
        self.refused(self.check(), "withdrawn/ko-hangul-1.0.1.json", "minimum app")
        self.add("ko-hangul", "1.0.1", "0.7.9", file="withdrawn/ko-hangul-1.0.1.json")
        self.good(self.check(), "1 withdrawn")

    def test_a_missing_unknown_or_double_key_is_refused(self):
        made = entry("ko-hangul", "1.0.1", "0.6.2")
        path = entry_file(self.world.entries, made)
        double = json.dumps(made)[:-1] + ', "size": 5}'
        for what, text in (("missing", json.dumps({k: v for k, v in made.items() if k != "sha256"})), ("double", double),
                           ("unknown", json.dumps(dict(made, note="x"))), ("not JSON", "{"), ("a list", "[]"),
                           ("size 0", json.dumps(dict(made, size=0))), ("a checksum too short", json.dumps(dict(made, sha256="ab")))):
            with self.subTest(what):
                write(path, text)
                self.refused(self.check(), "ko-hangul-1.0.1.json")

    def test_a_link_in_place_of_an_entry_is_refused(self):
        os.symlink("ko-hangul-1.0.0.json", os.path.join(self.world.entries, "packs/ko-hangul-1.0.1.json"))
        self.refused(self.check(), "ko-hangul-1.0.1.json", "not a file")

    def test_the_last_version_and_the_offered_version_go_by_number_and_not_by_text(self):
        self.add("zh-pinyin", "1.1.9", "0.7.7")
        self.add("zh-pinyin", "1.1.10", "0.7.8")
        for arguments, wanted in ((("last", "zh-pinyin", "1.2.0"), "1.1.10"), (("last", "zh-pinyin", "1.1.10"), "1.1.9"),
                                  (("offered", "zh-pinyin", "0.7.7"), "1.1.9"), (("offered", "zh-pinyin", "0.10.0"), "1.1.10"),
                                  (("offered", "zh-pinyin", "0.7.1"), "1.0.0"), (("offered", "zh-pinyin", "0.6.1"), "")):
            with self.subTest(arguments):
                result = self.world.python("entries.py", *arguments)
                self.good(result)
                self.assertEqual((result.out.strip().split("\t") + ["", "", ""])[2 if arguments[0] == "last" else 0], wanted)


if __name__ == "__main__":
    import unittest
    unittest.main()
