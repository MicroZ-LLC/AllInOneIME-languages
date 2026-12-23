"""The content of a pack: what Scripts/check-pack.py refuses, and what it accepts."""
import io
import os
import stat
import tempfile
import zipfile

import small_packs
from support import Case, read, sha256, write


def big_and_small_letters_are_one_name():
    with tempfile.TemporaryDirectory() as folder:
        write(os.path.join(folder, "a"))
        return os.path.exists(os.path.join(folder, "A"))


class Content(Case):
    def setUp(self):
        super().setUp()
        self.pack, self.last, self.accepted = self.world.at("pack"), "", False
        small_packs.chinese(self.pack)
        self.read_scripts()

    def read_scripts(self):
        """Somebody has read the scripts the pack has now."""
        listed = self.world.python("check-pack.py", "--lua-list", self.pack)
        write(self.world.at("repo/zh-pinyin/lua.sha256"), "# read\n" + listed.out)

    def file(self, path, data, mode=None):
        write(os.path.join(self.pack, path), data, mode)

    def check(self, name="zh-pinyin", version="1.2.0", min_app="0.7.9", folder=None):
        return self.world.python("check-pack.py", folder or self.pack, name, version, min_app, *([self.last] if self.last else []))

    def refused_file(self, path, data=b"x\n", said=None, mode=None):
        """The file is refused while it is there; the pack is accepted without it (looked at once in each test)."""
        full = os.path.join(self.pack, path)
        before = None
        if os.path.exists(full):
            with open(full, "rb") as file:
                before = file.read()
        self.file(path, data, mode)
        try:
            self.refused(self.check(), said or path)
        finally:
            os.remove(full)
            if before is not None:
                self.file(path, before)
        if not self.accepted:
            self.good(self.check())
            self.accepted = True


class Files(Content):
    def test_a_pack_with_the_listed_scripts_the_lunar_calendar_and_the_licences_is_accepted(self):
        for path in ("lua/lunar.lua", "lua/cold_word_drop/filter.lua", "lua/lunar.db", "LICENSE", "lua/LICENSE",
                     "rime-quick/LICENSE", "rime-quick/AUTHORS", "rime-cangjie/LICENSE", "rime-cangjie/AUTHORS"):
            self.assertTrue(os.path.isfile(os.path.join(self.pack, path)), path)
        self.good(self.check())

    def test_a_link_is_refused_to_a_file_to_a_folder_and_to_nothing(self):
        for target in ("default.yaml", "cn_dicts", "/etc/hosts", "nowhere"):
            with self.subTest(target):
                link = os.path.join(self.pack, "opencc/link")
                os.symlink(target, link)
                self.refused(self.check(), "opencc/link is a link")
                os.remove(link)

    def test_a_file_with_any_executable_bit_is_refused(self):
        for bit in (stat.S_IXUSR, stat.S_IXGRP, stat.S_IXOTH):
            with self.subTest(oct(bit)):
                self.file("opencc/tool", "words\n", 0o644 | bit)
                self.refused(self.check(), "opencc/tool")

    def test_a_program_without_an_executable_bit_is_refused(self):
        for what, start in (("ELF", b"\x7fELF"), ("Mach-O 64", b"\xcf\xfa\xed\xfe"), ("Mach-O 32", b"\xce\xfa\xed\xfe"),
                            ("Mach-O, other byte order", b"\xfe\xed\xfa\xcf"), ("universal", b"\xca\xfe\xba\xbe"),
                            ("universal 64", b"\xca\xfe\xba\xbf"), ("a script", b"#!/bin/sh\n")):
            for path in ("opencc/data.txt", "lua/lunar.db"):
                with self.subTest(what, path=path):
                    self.refused_file(path, start + b"\0" * 20, path + " is a program")

    def test_a_file_whose_name_is_code_is_refused(self):
        for path in ("opencc/a.dylib", "opencc/a.sh", "opencc/a.PY", "a.lua", "opencc/a.lua", "lua/a.so", "lua/a.luac", "lua/a.txt"):
            with self.subTest(path):
                self.refused_file(path)

    def test_a_pipe_is_refused(self):
        os.mkfifo(os.path.join(self.pack, "opencc/pipe"))
        self.refused(self.check(), "opencc/pipe is not an ordinary file")

    def test_compiled_lua_in_the_place_of_a_script_is_refused_even_if_it_is_on_the_list(self):
        self.file("lua/lunar.lua", b"\x1bLua\x54\0")
        self.read_scripts()
        self.refused(self.check(), "lua/lunar.lua is compiled Lua")

    def test_compiled_lua_under_another_name_is_refused(self):
        for path in ("lua/lunar.db", "opencc/others.txt"):
            with self.subTest(path):
                self.refused_file(path, b"\x1bLua\x54\0")

    def test_a_script_that_is_not_on_the_list_is_refused_and_shown(self):
        self.refused_file("lua/new.lua", "os.execute('x')\n", "| +os.execute('x')")
        self.refused_file("lua/cold_word_drop/new.lua", "return 1\n")

    def test_a_script_whose_text_changed_is_refused_and_its_change_is_shown(self):
        self.last = small_packs.copied(self.pack, self.world.at("last"))
        old = read(os.path.join(self.pack, "lua/lunar.lua"))
        self.refused_file("lua/lunar.lua", old + "-- more\n", "| +-- more")

    def test_a_listed_script_in_another_place_is_refused(self):
        self.refused_file("lua/date_translator.lua", read(os.path.join(self.pack, "lua/lunar.lua")))

    def test_scripts_in_another_pack_than_the_chinese_one_are_refused(self):
        folder = self.world.at("korean")
        write(os.path.join(folder, "hangul.json"), "{}")
        self.good(self.check("ko-hangul", "1.0.1", "0.6.2", folder))
        os.mkdir(os.path.join(folder, "lua"))
        self.refused(self.check("ko-hangul", "1.0.1", "0.6.2", folder), "only the Chinese pack")
        write(os.path.join(folder, "lua/lunar.lua"), read(os.path.join(self.pack, "lua/lunar.lua")))
        self.refused(self.check("ko-hangul", "1.0.1", "0.6.2", folder), "only the Chinese pack")

    def test_scripts_for_an_app_that_refuses_them_are_refused(self):
        self.refused(self.check(version="1.1.1", min_app="0.7.6"), "0.7.7")
        self.good(self.check(version="1.1.1", min_app="0.7.7"))

    def test_a_file_with_a_name_the_app_owns_is_refused(self):
        for path in ("lua/aux_code.lua", "lua/allinoneime_removed.lua", "lua/Aux_Code.lua", "bopomofo.schema.yaml", "zhuyin.yaml",
                     "terra_pinyin.dict.yaml", "stroke.schema.yaml", "stroke.dict.yaml", "essay.txt", "wubi86.schema.yaml",
                     "wubi86.dict.yaml", "WUBI86.dict.yaml"):
            with self.subTest(path):
                self.file(path, "return {}\n")
                self.read_scripts()
                self.refused(self.check(), path + ": the app brings this file")
                os.remove(os.path.join(self.pack, path))
                self.read_scripts()
        self.good(self.check())

    def test_each_missing_file_of_1_1_0_is_refused(self):
        for path in ("LICENSE", "custom_phrase.txt", "lua/lunar.db", "lua/search.lua", "opencc/emoji.txt", "symbols_v.yaml",
                     "build/melt_eng.table.bin", "rime-quick/LICENSE", "en_dicts/cn_en.txt"):
            with self.subTest(path):
                self.missing(path)

    def missing(self, path):
        away = self.world.at("away")
        os.rename(os.path.join(self.pack, path), away)
        self.refused(self.check(), path + " is missing")
        os.rename(away, os.path.join(self.pack, path))

    def test_a_missing_quick_file_or_shuangpin_schema_is_refused_even_if_the_list_does_not_name_it(self):
        write(self.world.at("repo/zh-pinyin/files.txt"), "# none\nLICENSE\n")
        for path in ["quick5.schema.yaml", "quick5.dict.yaml", "quick5.supplement.dict.yaml", "cangjie5.base.dict.yaml",
                     "aux_code/cangjie5_quick_code.txt"] + [name for name in small_packs.files() if name.startswith("double_pinyin")]:
            with self.subTest(path):
                self.missing(path)
        self.good(self.check())


class Names(Content):
    def test_a_space_in_a_name_is_refused(self):
        self.refused_file("opencc/two words.txt")

    def test_a_control_character_or_another_script_in_a_name_is_refused(self):
        for path in ("opencc/a\nb.txt", "opencc/a\x1b[31m.txt", "opencc/a\tb.txt", "opencc/词.txt", "opencc/a\\b.txt", "opencc/a:b"):
            with self.subTest(repr(path)):
                self.refused_file(path, said="unusual characters")

    def test_two_names_that_differ_only_in_big_and_small_letters_are_refused(self):
        if big_and_small_letters_are_one_name():
            self.skipTest("this disk cannot hold two names that differ only in big and small letters")
        self.refused_file("opencc/Emoji.txt")

    def unpack(self, name):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr("good.txt", "x")
            archive.writestr(name, "planted")
        write(self.world.at("a.zip"), data.getvalue())
        return self.world.python("unpack-zip.py", self.world.at("a.zip"), self.world.at("deep/out"))

    def test_an_archive_writes_nothing_outside_its_folder(self):
        for name in ("../planted", "../../planted", self.world.at("planted"), "a/../../planted"):
            with self.subTest(name):
                self.unpack(name)
                self.assertFalse(os.path.exists(self.world.at("deep/planted")) or os.path.exists(self.world.at("planted")))

    def test_an_archive_with_a_name_that_leaves_its_folder_is_refused(self):
        for name in ("../planted", "a/../planted", "/planted"):
            with self.subTest(name):
                self.refused(self.unpack(name))

    def test_an_archive_with_a_link_is_refused(self):
        link = zipfile.ZipInfo("link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.refused(self.unpack(link), "link")


class LearnedWords(Content):
    def schema(self, text):
        for path in ("rime_ice.schema.yaml", "build/rime_ice.schema.yaml"):
            with self.subTest(path):
                self.refused_file(path, text, path)

    def test_a_main_translator_with_another_dictionary_or_none_is_refused(self):
        self.schema(small_packs.SCHEMA.replace("dictionary: rime_ice", "dictionary: rime_new"))
        self.schema(small_packs.SCHEMA.replace("  dictionary: rime_ice", "  # dictionary: rime_ice"))
        self.schema(small_packs.SCHEMA.replace("translator:", "other_translator:"))

    def test_a_main_translator_with_a_new_user_dict_or_db_class_is_refused(self):
        for line in ("user_dict: rime_new", "db_class: tabledb", '"user_dict": rime_new'):
            self.schema(small_packs.SCHEMA.replace("  enable_user_dict: true", "  enable_user_dict: true\n  " + line))

    def test_a_main_translator_in_another_form_is_refused(self):
        start = small_packs.SCHEMA.split("translator:")[0]
        self.schema(start + "translator: {dictionary: rime_ice, user_dict: rime_new}\n")
        self.schema(small_packs.SCHEMA + "translator:\n  dictionary: rime_ice\n  user_dict: rime_new\n")

    def test_a_shuangpin_schema_with_another_dictionary_a_user_dict_or_a_db_class_is_refused(self):
        paths = small_packs.shuangpin()
        self.assertEqual(len(paths), 7)
        for path in paths:
            text = read(os.path.join(self.pack, path))
            for old, new, said in (("  dictionary: rime_ice", "  dictionary: rime_new", "`dictionary: rime_new`"),
                                   ("  spelling_hints: 8", "  user_dict: rime_new", "`user_dict: rime_new`"),
                                   ("  spelling_hints: 8", "  db_class: tabledb", "`db_class: tabledb`")):
                with self.subTest(path, said=said):
                    changed = text.replace(old, new)
                    self.assertNotEqual(changed, text)
                    self.file(path, changed)
                    result = self.check()
                    self.refused(result, path + ": the main translator", said)
                    self.assertEqual(len(result.err.splitlines()), 1, str(result))
            self.file(path, text)
        self.good(self.check())

    def test_user_dict_and_db_class_are_no_fault_in_another_block_of_a_shuangpin_schema(self):
        path, lines = "double_pinyin_flypy.schema.yaml", "  user_dict: other\n  db_class: tabledb\n"
        text = read(os.path.join(self.pack, path))
        before, after = "melt_eng:\n  dictionary: melt_eng\n" + lines, "cn_en:\n  dictionary: \"\"\n" + lines
        self.file(path, text.replace("translator:\n", before + "translator:\n") + after)
        self.good(self.check())
        self.file(path, text.replace("translator:\n", before + "translator:\n" + lines) + after)
        self.refused(self.check(), path + ": the main translator has a new `user_dict: other`", "`db_class: tabledb`")

    def test_a_missing_shuangpin_schema_is_named_once_and_the_others_are_still_looked_at(self):
        paths = small_packs.shuangpin()
        self.file(paths[-1], small_packs.SHUANGPIN.replace("rime_ice ", "rime_new ") % ("x", "x"))
        for path in paths[:-1]:
            with self.subTest(path):
                away = self.world.at("away")
                os.rename(os.path.join(self.pack, path), away)
                result = self.check()
                os.rename(away, os.path.join(self.pack, path))
                self.refused(result, path + " is missing", paths[-1] + ": the main translator")
                self.assertEqual(result.all.count(path), 1, str(result))

    def test_a_folder_in_the_place_of_a_shuangpin_schema_is_a_missing_file(self):
        path = os.path.join(self.pack, "double_pinyin.schema.yaml")
        os.remove(path)
        os.mkdir(path)
        self.refused(self.check(), "double_pinyin.schema.yaml is missing")

    def dictionaries(self, words=None, english=None):
        """A pack with other words than the last one."""
        self.last = small_packs.chinese(self.world.at("last"))
        small_packs.chinese(self.pack, words, english)
        return self.check()

    def test_a_lost_syllable_is_refused_even_if_every_word_is_there(self):
        self.good(self.dictionaries())
        words = small_packs.chinese_words(100)
        words[-1] = (words[-1][0], "ci")
        self.refused(self.dictionaries(words), "lost 1 syllables", "zhuang")

    def test_exactly_95_percent_of_the_chinese_words_is_enough_and_94_is_not(self):
        words = small_packs.chinese_words(100)
        self.good(self.dictionaries(words[5:]), "95 of the last pack's 100")
        self.refused(self.dictionaries(words[6:]), "rime_ice has only 94")

    def test_exactly_95_percent_of_the_english_words_is_enough_and_94_is_not(self):
        words = small_packs.english_words(100)
        self.good(self.dictionaries(None, words[5:]))
        self.refused(self.dictionaries(None, words[6:]), "melt_eng has only 94")

    def test_new_words_do_not_make_up_for_lost_ones(self):
        new = [("新%d" % index, "ci") for index in range(500)]
        self.refused(self.dictionaries(new + small_packs.chinese_words(100)[6:]), "rime_ice has only 94")

    def test_words_behind_a_comment_do_not_count(self):
        words = small_packs.chinese_words(100)
        self.refused(self.dictionaries([("# " + text, code) for text, code in words[:6]] + words[6:]), "rime_ice has only 94")

    def test_a_dictionary_that_a_big_one_reads_must_be_there(self):
        self.file("rime_ice.dict.yaml", small_packs.dictionary("rime_ice", imports=("cn_dicts/none", "cn_dicts/base")))
        self.refused(self.check(), "cn_dicts/none.dict.yaml is missing")


class Coding(Case):
    def test_a_coding_file_must_have_the_language_and_version_of_versions_mk(self):
        path = self.world.at("c.json")
        write(path, '{"language": "c", "version": "1.0.2", "title": "C"}')
        self.good(self.world.python("check-pack.py", "--coding", path, "c", "1.0.2"), "C")
        self.refused(self.world.python("check-pack.py", "--coding", path, "c", "1.0.3"), "1.0.3")
        self.refused(self.world.python("check-pack.py", "--coding", path, "cpp", "1.0.2"), "cpp")
        write(path, '{"language": "c", "version": "1.0.2"}')
        self.refused(self.world.python("check-pack.py", "--coding", path, "c", "1.0.2"), "title")


class List(Content):
    def test_the_list_of_scripts_has_each_script_and_its_checksum(self):
        lines = self.world.python("check-pack.py", "--lua-list", self.pack).out.splitlines()
        with open(os.path.join(self.pack, "lua/lunar.lua"), "rb") as file:
            self.assertIn("%s  lua/lunar.lua" % sha256(file.read()), lines)
        self.assertEqual(len(lines), len([path for path in small_packs.files() if path.endswith(".lua")]))


if __name__ == "__main__":
    import unittest
    unittest.main()
