"""The signed indexes: made only from entries/, and what `make check-index` finds. The indexes here are signed with a test
key; the check of the signature is the real one."""
import base64
import json
import os
import shutil
import sys
import unittest

from support import ROOT, Case, entry, entry_file, index_text, read, read_bytes, sign, write

INDEXES = {"packs": "packs.json", "coding": "coding-packs.json"}
SEED = b"a test key and never another one"
SCRIPT = os.path.join(ROOT, "Scripts/build-packs-index.swift")


class RealIndex(Case):
    """This repository's own index and entries, read from a copy."""
    def setUp(self):
        super().setUp()
        shutil.rmtree(self.world.entries)
        shutil.copytree(os.path.join(ROOT, "entries"), self.world.entries)
        for name in INDEXES.values():
            shutil.copy(os.path.join(ROOT, name), self.world.repo)
            shutil.copy(os.path.join(ROOT, name + ".sig"), self.world.repo)

    def test_made_again_from_entries_it_is_the_same_but_for_the_time(self):
        for kind, name in INDEXES.items():
            with self.subTest(name):
                listed = self.world.python("entries.py", "list", kind)
                self.good(listed)
                data = read_bytes(os.path.join(ROOT, name))
                self.assertEqual(json.loads(listed.out), json.loads(data)["packs"])
                self.assertEqual(index_text(json.loads(listed.out), json.loads(data)["generated"]), data)

    def test_it_is_signed_with_the_key_of_the_app(self):
        self.good(self.world.run("make", "check-index", "OFFLINE=1"), "both indexes are signed")
        self.assertEqual(self.world.calls(), [])

    def test_a_changed_byte_in_it_is_found(self):
        for name in INDEXES.values():
            with self.subTest(name):
                data = read_bytes(self.world.at("repo", name))
                write(self.world.at("repo", name), data.replace(b'"schema" : 1', b'"schema"  : 1'))
                self.refused(self.world.run("make", "check-index", "OFFLINE=1"), name + ": the signature is wrong")
                write(self.world.at("repo", name), data)


class CheckIndex(Case):
    def setUp(self):
        super().setUp()
        self.files = {}
        for name, version, min_app, data in (("zh-pinyin", "1.1.0", "0.7.7", b"new"), ("zh-pinyin", "1.0.0", "0.6.2", b"old"),
                                             ("ko-hangul", "1.0.0", "0.6.2", b"ko"), ("hi-phonetic", "1.0.0", "0.6.2", b"hi"),
                                             ("c", "1.0.1", "0.6.7", b"c")):
            made = entry(name, version, min_app, coding=name == "c", data=data)
            entry_file(self.world.entries, made)
            self.files[made["url"]] = data
        self.world.web(**self.files)
        self.packs = {kind: json.loads(self.world.python("entries.py", "list", kind).out) for kind in INDEXES}
        for kind in INDEXES:
            self.index(kind, self.packs[kind])

    def index(self, kind, packs, seed=SEED, **changes):
        """Writes a signed index."""
        content = dict({"schema": 1, "generated": "2026-01-02T03:04:05Z", "packs": packs}, **changes)
        data = json.dumps(content, sort_keys=True).encode()
        write(self.world.at("repo", INDEXES[kind]), data)
        write(self.world.at("repo", INDEXES[kind] + ".sig"), sign(seed, data)[1] + "\n")

    def check(self, *arguments):
        return self.world.python("check-index.py", "--public-key", sign(SEED, b"")[0], *arguments)

    def test_an_index_that_is_in_order_is_accepted_with_every_address(self):
        self.good(self.check("--fetch"), "both indexes are signed")
        self.assertEqual(sorted(call.split()[-1] for call in self.world.calls("curl")), sorted(self.files))

    def test_a_changed_byte_in_the_index_is_found(self):
        for name in INDEXES.values():
            path = self.world.at("repo", name)
            before = read(path)
            for old, new in (("1.0", "1.9"), ('"schema": 1', '"schema": 1 ')):
                with self.subTest(name, change=new):
                    write(path, before.replace(old, new, 1))
                    self.refused(self.check(), name + ": the signature is wrong")
            write(path, before)

    def test_a_wrong_missing_or_foreign_signature_is_found(self):
        for name in INDEXES.values():
            path = self.world.at("repo", name + ".sig")
            before = read(path)
            data = read_bytes(self.world.at("repo", name))
            raw = base64.b64decode(before)
            for what, text in (("one bit", base64.b64encode(bytes([raw[0] ^ 1]) + raw[1:]).decode()),
                               ("the last bit", base64.b64encode(raw[:-1] + bytes([raw[-1] ^ 1])).decode()),
                               ("empty", ""), ("not base64", "?" * 88), ("too short", base64.b64encode(raw[:63]).decode()),
                               ("another key", sign(b"x" * 32, data)[1]), ("zeros", base64.b64encode(bytes(64)).decode()),
                               ("another file", sign(SEED, data + b"\n")[1])):
                with self.subTest(name, what=what):
                    write(path, text)
                    self.refused(self.check(), name + ": the signature is wrong")
            write(path, before)
        os.remove(self.world.at("repo/packs.json.sig"))
        self.refused(self.check(), "packs.json cannot be read")

    def test_an_index_that_the_test_key_signed_is_not_accepted_for_the_real_key(self):
        self.refused(self.world.python("check-index.py"), "packs.json: the signature is wrong")

    def test_an_entry_more_or_less_in_the_index_is_found_and_named(self):
        self.index("packs", [one for one in self.packs["packs"] if one["version"] != "1.1.0"])
        self.refused(self.check(), "packs.json does not list zh-pinyin-1.1.0")
        self.index("packs", self.packs["packs"])
        self.index("coding", self.packs["coding"] + [entry("go", "1.0.0", "0.6.7", coding=True)])
        self.refused(self.check(), "coding-packs.json lists go-1.0.0")

    def test_an_entry_more_or_less_in_the_folder_is_found_and_named(self):
        path = entry_file(self.world.entries, entry("ko-hangul", "1.0.1", "0.6.2"))
        self.refused(self.check(), "packs.json does not list ko-hangul-1.0.1")
        os.remove(path)
        os.remove(os.path.join(self.world.entries, "packs/zh-pinyin-1.1.0.json"))
        self.refused(self.check(), "packs.json lists zh-pinyin-1.1.0")

    def test_each_key_that_differs_is_named(self):
        for key, value in (("minAppVersion", "0.7.8"), ("sha256", "a" * 64), ("size", 4), ("url", "https://x.example/y")):
            with self.subTest(key):
                self.index("packs", [dict(one, **{key: value}) if one["version"] == "1.1.0" else one for one in self.packs["packs"]])
                self.refused(self.check(), "zh-pinyin-1.1.0: " + key)

    def test_another_order_or_an_entry_twice_is_found(self):
        self.index("packs", self.packs["packs"][::-1])
        self.refused(self.check(), "another order")
        self.index("packs", self.packs["packs"] + self.packs["packs"][-1:])
        self.refused(self.check(), "another order, or one twice")

    def test_another_schema_time_or_key_is_found(self):
        for changes in ({"schema": 2}, {"schema": True}, {"generated": "today"}, {"more": 1}):
            with self.subTest(changes):
                self.index("packs", self.packs["packs"], **changes)
                self.refused(self.check(), "packs.json")

    def test_an_address_that_answers_with_other_bytes_is_found_and_named(self):
        url = next(url for url in self.files if "zh-pinyin-1.1.0" in url)
        for what, data in (("the same size", b"NEW"), ("shorter", b"n"), ("longer", b"new and more"), ("nothing", b"")):
            with self.subTest(what):
                self.world.web(**{url: data})
                self.refused(self.check("--fetch"), "zh-pinyin-1.1.0", url)
        self.good(self.check())

    def test_an_address_that_does_not_answer_is_found_and_named(self):
        write(self.world.at("fake/web.json"), "{}")
        result = self.check("--fetch")
        self.refused(result, "c-1.0.1", "ko-hangul-1.0.0", "404")


class SigningOrder(Case):
    def test_the_signing_script_reads_the_entries_before_any_key_as_its_text_says(self):
        """Only the order of the text; the next class runs the script itself, which needs a Mac."""
        text = read(SCRIPT)
        gate = text.index('else { stop("✗ the entries are not in order')
        self.assertLess(text.index('python("entries.py", ["list"'), gate)
        for key in ("contentsOfFile: testKeyFile", "Curve25519.Signing.PrivateKey()", "find-generic-password", "/usr/bin/security",
                    "rawRepresentation: raw", "try security.run()", "try! security.run()"):
            for place in [at for at in range(len(text)) if text.startswith(key, at)]:
                self.assertGreater(place, gate, key)
        self.assertIn("find-generic-password", text)

    def test_the_signing_script_takes_other_entries_only_with_a_test_key(self):
        text = read(SCRIPT)
        self.assertLess(text.index("guard testKeyFile != nil else"), text.index("entries = arguments[1]"))


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("swift"), "Scripts/build-packs-index.swift needs CryptoKit: a Mac with Xcode")
class SigningOnAMac(Case):
    """Runs the signing script itself with a test key. The name of the real key is taken out of the copy first."""
    def setUp(self):
        super().setUp()
        os.remove(self.world.at("fake/bin/swift"))
        self.script = self.world.at("repo/Scripts/build-packs-index.swift")
        text = read(self.script)
        self.assertEqual(text.count('"allinoneime-languages-signing"'), 1)
        write(self.script, text.replace('"allinoneime-languages-signing"', '"allinoneime-test-there-is-no-such-key"'))
        self.key, self.out = self.world.at("test.key"), self.world.at("out")

    def swift(self, *arguments):
        return self.world.run("swift", self.script, *arguments)

    def test_wrong_entries_stop_it_before_it_reads_or_makes_a_key(self):
        entry_file(self.world.entries, entry("ko-hangul", "1.0.1", "0.7"))
        for coding in ([], ["--coding"]):
            self.refused(self.swift("--test-key", self.key, *coding, self.out), "the entries are not in order")
            result = self.swift(*coding, self.out)
            self.refused(result, "the entries are not in order")
            self.assertNotIn("keychain", result.all)
        self.assertFalse(os.path.exists(self.key) or os.path.exists(self.out))

    def test_what_it_signs_is_the_index_of_this_repository_but_for_the_time(self):
        shutil.rmtree(self.world.entries)
        shutil.copytree(os.path.join(ROOT, "entries"), self.world.entries)
        first = self.swift("--test-key", self.key, self.out)
        self.good(first)
        self.good(self.swift("--test-key", self.key, "--coding", self.out))
        for name in INDEXES.values():
            made, real = read_bytes(os.path.join(self.out, name)), read_bytes(os.path.join(ROOT, name))
            times = [json.loads(data)["generated"].encode() for data in (made, real)]
            self.assertEqual(made.replace(times[0], times[1]), real)
        public = first.out.split("test public key: ")[1].splitlines()[0]
        self.good(self.world.python("check-index.py", "--dir", self.out, "--public-key", public))

    def test_other_entries_without_a_test_key_are_refused(self):
        self.refused(self.swift("--entries", self.world.entries, self.out), "only for a test key")


if __name__ == "__main__":
    unittest.main()
