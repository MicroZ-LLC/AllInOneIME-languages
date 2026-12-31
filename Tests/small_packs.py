"""Small made-up packs: a Chinese one with every file of 1.2.0, a few bytes each, and what it is built from."""
import io
import os
import shutil
import tarfile
import zipfile

from support import ROOT, read, sha256, write

SCHEMA = """# made up
schema:
  schema_id: rime_ice
translator:
  dictionary: rime_ice   # the main one
  enable_user_dict: true
melt_eng:
  dictionary: melt_eng
  user_dict: melt_eng
"""
# A Shuangpin schema: the main translator and the block of the user's own phrases are like rime-ice's.
SHUANGPIN = """# made up
schema:
  schema_id: %s
translator:
  dictionary: rime_ice          # the words of rime_ice.dict.yaml
  prism: %s
  enable_word_completion: true
  spelling_hints: 8
  initial_quality: 1.2
  preedit_format:
    - xform/a/b/
custom_phrase:
  dictionary: ""
  user_dict: custom_phrase_double
  db_class: stabledb
"""


# What Scripts/merge-zhuyin-words.py reads: the spelling rules, and a word of Taiwan's list whose reading the dictionary lacks.
SPELLING = "pinyin_to_zhuyin:\n  - xform/^yi/i/\n\n"
READINGS = [("一", "yi1"), ("億", "yi4"), ("起", "qi3")]
TAIWAN = "# dc:title,made up,\n# dc:license,LGPL-2.1-or-later,\n一起,9,ㄧˋ ㄑㄧˇ\n"


def files():
    """The files of the Chinese pack 1.2.0."""
    return [line for line in read(os.path.join(ROOT, "zh-pinyin/files.txt")).splitlines() if line and line[0] != "#"]


def shuangpin():
    """The seven Shuangpin schemas."""
    return [path for path in files() if path.startswith("double_pinyin")]


def dictionary(name, words=(), imports=()):
    """A Rime dictionary: words are (text, code) pairs."""
    head = "# made up\n---\nname: %s\nversion: \"1\"\nsort: by_weight\n" % name
    if imports:
        head += "import_tables:\n" + "".join("  - %s\n" % one for one in imports)
    return head + "...\n\n" + "".join("%s\t%s\t1\n" % word for word in words)


def chinese_words(count):
    return [("词%d" % index, "ci shu") for index in range(count - 1)] + [("装", "zhuang")]


def english_words(count):
    return [("word%d" % index, "word") for index in range(count)]


def chinese(folder, words=None, english=None):
    """Writes a Chinese pack that is in order; words and english are the pairs of its two big dictionaries."""
    for path in files():
        text = "made up: %s\n" % path
        if path.endswith(".dict.yaml"):
            text = dictionary(os.path.basename(path)[:-len(".dict.yaml")])
        elif path.endswith(".lua"):
            text = "return { name = %r }\n" % path
        elif path in shuangpin():
            text = SHUANGPIN % ((path[:-len(".schema.yaml")],) * 2)
        write(os.path.join(folder, path), text)
    write(os.path.join(folder, "rime_ice.schema.yaml"), SCHEMA)
    write(os.path.join(folder, "build/rime_ice.schema.yaml"), SCHEMA)
    write(os.path.join(folder, "zhuyin.yaml"), SPELLING)
    write(os.path.join(folder, "essay.txt"), "一起\t100\n")
    write(os.path.join(folder, "terra_pinyin.dict.yaml"), "# Rime dictionary\n" + dictionary("terra_pinyin", READINGS))
    write(os.path.join(folder, "lua/lunar.db"), b"SQLite format 3\0made up")
    write(os.path.join(folder, "rime_ice.dict.yaml"), dictionary("rime_ice", imports=("cn_dicts/8105", "cn_dicts/base")))
    write(os.path.join(folder, "melt_eng.dict.yaml"), dictionary("melt_eng", imports=("en_dicts/en",)))
    write(os.path.join(folder, "cn_dicts/base.dict.yaml"), dictionary("base", words or chinese_words(100)))
    write(os.path.join(folder, "en_dicts/en.dict.yaml"), dictionary("en", english or english_words(100)))
    return folder


def packed(folder):
    """The bytes of a .tar.xz of a folder."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:xz", format=tarfile.USTAR_FORMAT) as archive:
        archive.add(folder, arcname=".")
    return out.getvalue()


DEPLOYER = """#!/bin/sh
# The stand-in for librime's rime_deployer: --build DATA DATA OUT
[ "$1" = --build ] || exit 2
mkdir -p "$4"
for file in %s; do echo "table: $file" > "$2/$file"; done
cp "$2/rime_ice.schema.yaml" "$4/rime_ice.schema.yaml"
echo made > "$2/user.yaml"; echo made > "$2/installation.yaml"; mkdir -p "$2/rime_ice.userdb"; echo made > "$2/rime_ice.userdb/x"
"""


def sources(folder):
    """What `make packs` downloads for a Chinese pack like the one in folder: (values of versions.mk, pages of the web)."""
    values, pages = {"RIME_ICE_TAG": "2026.09.01", "LIBRIME_VERSION": "9.9.9", "LIBRIME_TARBALL": "rime-test.tar.bz2"}, {}

    def page(name, url, data):
        values[name + "_SHA256"], pages[url] = sha256(data), data

    def content(path):
        with open(os.path.join(folder, path), "rb") as file:
            return file.read()

    def tar(mode, members):
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode=mode) as archive:
            for name, data, bits in members:
                item = tarfile.TarInfo(name)
                item.size, item.mode = len(data), bits
                archive.addfile(item, io.BytesIO(data))
        return out.getvalue()

    own = ("quick5.", "rime-quick/", "rime-cangjie/", "cangjie5.", "aux_code/", "build/", "lua/LICENSE", "default.custom", "pack.json",
           "rime-", "libchewing-data/", "bopomofo.", "zhuyin.", "terra_pinyin.", "stroke.", "essay.", "wubi86.")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for path in files():
            if not path.startswith(own):
                archive.writestr(zipfile.ZipInfo(path, (2026, 9, 1, 12, 0, 0)), content(path))
    page("RIME_ICE", "https://github.com/iDvel/rime-ice/releases/download/2026.09.01/full.zip", out.getvalue())
    built = " ".join(path for path in files() if path.startswith("build/") and path != "build/rime_ice.schema.yaml")
    page("LIBRIME", "https://github.com/rime/librime/releases/download/9.9.9/rime-test.tar.bz2",
         tar("w:bz2", [("dist/bin/rime_deployer", (DEPLOYER % built).encode(), 0o755), ("dist/lib/librime.dylib", b"x", 0o644)]))
    for name, commit in (("RIME_QUICK", "2" * 40), ("RIME_CANGJIE", "3" * 40), ("AUX_CODE", "4" * 40)):
        values[name + "_COMMIT"] = commit
    for name, repository, commit, path in (
            ("RIME_QUICK_SCHEMA", "rime-quick", "2", "quick5.schema.yaml"), ("RIME_QUICK_DICT", "rime-quick", "2", "quick5.dict.yaml"),
            ("RIME_QUICK_SUPPLEMENT", "rime-quick", "2", "quick5.supplement.dict.yaml"),
            ("RIME_QUICK_LICENSE", "rime-quick", "2", "rime-quick/LICENSE"), ("RIME_QUICK_AUTHORS", "rime-quick", "2", "rime-quick/AUTHORS"),
            ("RIME_CANGJIE_BASE", "rime-cangjie", "3", "cangjie5.base.dict.yaml"),
            ("RIME_CANGJIE_LICENSE", "rime-cangjie", "3", "rime-cangjie/LICENSE"),
            ("RIME_CANGJIE_AUTHORS", "rime-cangjie", "3", "rime-cangjie/AUTHORS")):
        page(name, "https://raw.githubusercontent.com/rime/%s/%s/%s" % (repository, commit * 40, os.path.basename(path)), content(path))
    for name, repository, digit, paths in (
            ("RIME_BOPOMOFO", "rime-bopomofo", "5", ["bopomofo.schema.yaml", "zhuyin.yaml"]),
            ("RIME_TERRA_PINYIN", "rime-terra-pinyin", "6", ["terra_pinyin.dict.yaml"]),
            ("RIME_STROKE", "rime-stroke", "7", ["stroke.schema.yaml", "stroke.dict.yaml"]),
            ("RIME_ESSAY", "rime-essay", "8", ["essay.txt"])):
        top, values[name + "_COMMIT"] = "%s-%s/" % (repository, digit * 40), digit * 40
        page(name, "https://github.com/rime/%s/archive/%s.tar.gz" % (repository, digit * 40),
             tar("w:gz", [(top + path, content(path), 0o644) for path in paths] +
                 [(top + path, content(repository + "/" + path), 0o644) for path in ("LICENSE", "AUTHORS")]))
    values["CHEWING_DATA_COMMIT"], values["ZHUYIN_MERGE_VERSION"] = "9" * 40, "2026-09-01"
    page("CHEWING_DATA", "https://github.com/chewing/libchewing-data/archive/%s.tar.gz" % ("9" * 40),
         tar("w:gz", [("libchewing-data-%s/dict/chewing/tsi.csv" % ("9" * 40), TAIWAN.encode(), 0o644)]))
    values["RIME_WUBI_COMMIT"] = "a" * 40
    for name, path in (("SCHEMA", "wubi86.schema.yaml"), ("DICT", "wubi86.dict.yaml"), ("LICENSE", "rime-wubi/LICENSE"),
                       ("AUTHORS", "rime-wubi/AUTHORS")):
        page("RIME_WUBI_" + name, "https://raw.githubusercontent.com/rime/rime-wubi/%s/%s" % ("a" * 40, os.path.basename(path)), content(path))
    page("AUX_CODE", "https://github.com/HowcanoeWang/rime-lua-aux-code/archive/%s.tar.gz" % ("4" * 40),
         tar("w:gz", [("rime-lua-aux-code-%s/aux_code/cangjie5_quick_code.txt" % ("4" * 40),
                       content("aux_code/cangjie5_quick_code.txt"), 0o644)]))
    return values, pages


def copied(folder, other):
    shutil.copytree(folder, other, symlinks=True)
    return other
