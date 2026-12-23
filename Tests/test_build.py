"""`make packs`: which versions are built, from which downloads. The Core is a local repository, the web a fake curl, and
rime_deployer a small shell script; the real one needs a Mac."""
import json
import os
import shutil
import tarfile
import unittest

import small_packs
from support import Case, entry, entry_file, read, read_bytes, sha256, versions, write

DOWNLOAD = "https://pages.example/file"


class Fetch(Case):
    def setUp(self):
        super().setUp()
        self.file = self.world.at("downloads/file")
        self.world.web(**{DOWNLOAD: b"the right bytes"})

    def fetch(self, wanted=b"the right bytes"):
        return self.world.run("Scripts/fetch.sh", DOWNLOAD, sha256(wanted), self.file)

    def left(self):
        folder = os.path.dirname(self.file)
        return os.listdir(folder) if os.path.isdir(folder) else []

    def test_a_download_with_the_right_checksum_is_kept_and_not_loaded_again(self):
        self.good(self.fetch())
        self.good(self.fetch())
        self.assertEqual(read(self.file), "the right bytes")
        self.assertEqual(len(self.world.calls("curl")), 1)

    def test_a_download_with_a_wrong_checksum_stops_and_is_not_kept(self):
        self.refused(self.fetch(b"other bytes"), "SHA-256")
        self.assertEqual(self.left(), [])

    def test_a_file_that_was_there_already_with_a_wrong_checksum_stops(self):
        write(self.file, "planted")
        self.refused(self.fetch(), "SHA-256")
        self.assertEqual(self.world.calls("curl"), [])

    def test_a_half_loaded_file_is_not_used_the_next_time(self):
        write(self.world.at("fake/cut"))
        self.refused(self.fetch(), "cannot be downloaded")
        self.assertEqual(self.left(), [])
        self.good(self.fetch())
        self.assertEqual(read(self.file), "the right bytes")

    def test_a_half_loaded_file_of_a_killed_download_is_not_used_either(self):
        write(self.file + ".part.123", "the ri")
        self.good(self.fetch())
        self.assertEqual(read(self.file), "the right bytes")


class CoreCase(Case):
    """A small Core, and published packs whose addresses answer."""
    def setUp(self):
        super().setUp()
        self.core = self.world.at("core")
        for path, text in (("LanguagePacks/ko-hangul/hangul.json", "{}"), ("LanguagePacks/hi-phonetic/hindi.json", "{}"),
                           ("CodingPacks/c.json", '{"language": "c", "version": "1.0.2", "title": "C"}')):
            write(os.path.join(self.core, path), text)
        self.world.git("init", "-q", "--template=", self.core)
        self.world.git("-C", self.core, "add", "-A")
        self.world.git("-C", self.core, "commit", "-qm", "core")
        self.commit = self.world.git("-C", self.core, "rev-parse", "HEAD")
        # The published packs answer with small archives.
        for name in ("zh-pinyin", "ko-hangul", "hi-phonetic"):
            folder = self.world.at("published", name)
            write(os.path.join(folder, "pack.json"), "{}")
            data = small_packs.packed(folder)
            made = entry(name, "1.0.0", "0.6.2", data=data)
            entry_file(self.world.entries, made)
            self.world.web(**{made["url"]: data})
        self.before = self.entries()

    def entries(self):
        return {path: read(os.path.join(self.world.entries, path)) for path in ("packs/ko-hangul-1.0.0.json", "coding/c-1.0.1.json")}

    def make(self, *arguments, **values):
        write(self.world.at("repo/versions.mk"), versions(CORE_COMMIT=self.commit, **values))
        return self.world.run("make", "packs", *arguments, CORE_REPOSITORY=self.core)

    def built(self):
        folder = self.world.at("repo/build/packs")
        return sorted(name[:-len(".entry")] for name in os.listdir(folder) if name.endswith(".entry"))


class Build(CoreCase):
    def test_nothing_to_build_is_green_and_downloads_nothing(self):
        self.good(self.make(), "Nothing to build")
        self.assertEqual(self.built(), [])
        self.assertEqual(self.world.calls("curl"), [])

    def test_only_a_version_that_is_not_published_is_built(self):
        self.good(self.make(CODING_C_VERSION="1.0.2", KO_HANGUL_VERSION="1.0.1"))
        self.assertEqual(self.built(), ["c-1.0.2.json", "ko-hangul-1.0.1.tar.xz"])
        self.assertEqual(self.entries(), self.before)

    def test_a_withdrawn_version_is_not_built(self):
        entry_file(self.world.entries, entry("c", "1.0.2", "0.6.7", coding=True), "withdrawn/c-1.0.2.json")
        self.good(self.make(CODING_C_VERSION="1.0.2"), "Nothing to build")
        self.assertEqual(self.built(), [])

    def test_a_published_version_is_built_again_only_when_it_is_asked_for(self):
        self.good(self.make("REBUILD=ko-hangul-1.0.0"))
        self.assertEqual(self.built(), ["ko-hangul-1.0.0.tar.xz"])
        self.refused(self.make("REBUILD=ko-hangul-0.9.0"), "does not name this version")

    def test_a_new_coding_language_is_built_from_its_line_in_versions_mk(self):
        write(os.path.join(self.core, "CodingPacks/objective-c.json"), '{"language": "objective-c", "version": "1.0.0", "title": "OC"}')
        self.world.git("-C", self.core, "add", "-A")
        self.world.git("-C", self.core, "commit", "-qm", "more")
        self.commit = self.world.git("-C", self.core, "rev-parse", "HEAD")
        self.good(self.make(CODING_OBJECTIVE_C_VERSION="1.0.0", CODING_OBJECTIVE_C_MIN_APP="0.8.0"))
        self.assertEqual(self.built(), ["objective-c-1.0.0.json"])

    def test_the_entry_of_a_built_pack_has_its_size_checksum_and_address(self):
        self.good(self.make(CODING_C_VERSION="1.0.2", KO_HANGUL_VERSION="1.0.1", KO_HANGUL_MIN_APP="0.7.9"))
        real = "https://github.com/MicroZ-LLC/AllInOneIME-languages/releases/download/"
        for file, tag, min_app in (("ko-hangul-1.0.1.tar.xz", "ko-hangul-1.0.1", "0.7.9"), ("c-1.0.2.json", "coding-c-1.0.2", "0.6.7")):
            with self.subTest(file):
                path = self.world.at("repo/build/packs", file)
                made = json.loads(read(path + ".entry"))
                data = read_bytes(path)
                self.assertEqual((made["size"], made["sha256"]), (len(data), sha256(data)))
                self.assertEqual((made["url"], made["minAppVersion"]), ("%s%s/%s" % (real, tag, file), min_app))

    def test_a_minimum_app_that_the_index_would_refuse_stops_before_anything_is_downloaded(self):
        self.refused(self.make(KO_HANGUL_VERSION="1.2.0"), "the index would not be signed")
        self.refused(self.make(CODING_C_VERSION="1.0.2", CODING_C_MIN_APP="0.6.6"), "the index would not be signed")
        self.assertEqual(self.world.calls("curl") + self.world.calls("git"), [])

    def test_a_coding_file_with_another_version_than_versions_mk_stops(self):
        self.refused(self.make(CODING_C_VERSION="1.0.3"), "1.0.3")
        self.assertEqual(self.built(), [])

    def test_an_archive_of_the_last_pack_with_other_bytes_stops_the_build(self):
        made = json.loads(read(os.path.join(self.world.entries, "packs/ko-hangul-1.0.0.json")))
        self.world.web(**{made["url"]: b"other bytes"})
        self.refused(self.make(KO_HANGUL_VERSION="1.0.1"), "SHA-256")
        self.assertEqual(self.built(), [])

    def test_the_zeros_of_a_core_commit_that_was_not_set_stop_the_build(self):
        write(self.world.at("repo/versions.mk"), versions(CORE_COMMIT="0" * 40, CODING_C_VERSION="1.0.2"))
        self.refused(self.world.run("make", "packs", CORE_REPOSITORY=self.core), "CORE_COMMIT")

    def test_a_program_in_the_data_of_a_pack_stops_the_build(self):
        write(os.path.join(self.core, "LanguagePacks/ko-hangul/tool"), b"\x7fELF\0\0\0\0")
        self.world.git("-C", self.core, "add", "-A")
        self.world.git("-C", self.core, "commit", "-qm", "more")
        self.commit = self.world.git("-C", self.core, "rev-parse", "HEAD")
        self.refused(self.make(KO_HANGUL_VERSION="1.0.1"), "tool is a program")
        self.assertEqual(self.built(), [])


class Chinese(CoreCase):
    """The whole way of the Chinese pack, with small sources."""
    def setUp(self):
        super().setUp()
        if not shutil.which("bzip2", path="/usr/bin:/bin"):
            write(self.world.at("fake/bin/bzip2"), "#!/bin/sh\nexec \"$REAL_PYTHON\" -c 'import bz2, sys; "
                  "sys.stdout.buffer.write(bz2.decompress(sys.stdin.buffer.read()))'\n", 0o755)
        self.source = small_packs.chinese(self.world.at("source"))
        self.values, pages = small_packs.sources(self.source)
        self.world.web(**pages)
        shutil.copy(self.world.at("repo/zh-pinyin/default.custom.yaml"), self.source)
        listed = self.world.python("check-pack.py", "--lua-list", self.source)
        write(self.world.at("repo/zh-pinyin/lua.sha256"), "# read\n" + listed.out)
        last = small_packs.packed(self.source)
        made = entry("zh-pinyin", "1.0.0", "0.6.2", data=last)
        entry_file(self.world.entries, made)
        self.world.web(**{made["url"]: last})
        self.values.update(ZH_PINYIN_VERSION="1.2.0", ZH_PINYIN_MIN_APP="0.7.9")

    def test_the_pack_has_every_file_and_two_builds_are_equal(self):
        self.good(self.make(**self.values), "100 of the last pack's 100")
        self.assertEqual(self.built(), ["zh-pinyin-1.2.0.tar.xz"])
        path = self.world.at("repo/build/packs/zh-pinyin-1.2.0.tar.xz")
        with tarfile.open(path) as archive:
            members = archive.getmembers()
        names = sorted(os.path.normpath(item.name) for item in members if item.isfile())
        self.assertEqual(names, sorted(small_packs.files()))
        self.assertEqual({oct(item.mode) for item in members if item.isfile()}, {"0o644"})
        first = read_bytes(path)
        self.good(self.make(**self.values))
        self.assertEqual(read_bytes(path), first)

    def test_a_pin_that_does_not_fit_its_download_stops_the_build(self):
        for name in ("RIME_ICE_SHA256", "LIBRIME_SHA256", "RIME_QUICK_DICT_SHA256", "AUX_CODE_SHA256"):
            with self.subTest(name):
                self.refused(self.make(**dict(self.values, **{name: "5" * 64})), "SHA-256", "5" * 64)
                self.assertEqual(self.built(), [])
                shutil.rmtree(self.world.at("repo/build"))

    def test_a_script_nobody_has_read_stops_the_build_until_the_list_has_it(self):
        write(self.world.at("repo/zh-pinyin/lua.sha256"), "# read\n")
        self.refused(self.make(**self.values), "lua/lunar.lua is not in zh-pinyin/lua.sha256")
        self.good(self.world.run("make", "lua-list"))
        self.good(self.make(**self.values))

    def test_lost_words_since_the_last_pack_stop_the_build(self):
        words = small_packs.chinese_words(100)
        self.values.update(small_packs.sources(small_packs.chinese(self.world.at("less"), words[6:]))[0])
        self.world.web(**small_packs.sources(self.world.at("less"))[1])
        self.refused(self.make(**self.values), "rime_ice has only 94")


if __name__ == "__main__":
    unittest.main()
