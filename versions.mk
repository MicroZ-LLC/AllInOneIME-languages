# The versions of the packs, the oldest app each is for, and the pinned sources. Only values: every line is a comment or
# `NAME := value` (Scripts/versions.py checks that before make reads the file).
#
# A version with no entry in entries/ is built by `make packs`. For a new pack, change the version, the minimum app if
# the pack needs a newer one, and the pins. A published number is never used again.

# Chinese (zh-pinyin). A new version after 1.1.x needs app 0.7.9 or later.
ZH_PINYIN_VERSION := 1.2.0
ZH_PINYIN_MIN_APP := 0.7.9

# Korean (ko-hangul) and Hindi (hi-phonetic), from AllInOneIME-Core.
KO_HANGUL_VERSION := 1.0.0
KO_HANGUL_MIN_APP := 0.6.2
HI_PHONETIC_VERSION := 1.0.0
HI_PHONETIC_MIN_APP := 0.6.2

# The coding languages, from AllInOneIME-Core. The version is also in each file there; both must be the same.
CODING_C_VERSION := 1.0.1
CODING_C_MIN_APP := 0.6.7
CODING_CPP_VERSION := 1.0.1
CODING_CPP_MIN_APP := 0.6.7
CODING_GO_VERSION := 1.0.1
CODING_GO_MIN_APP := 0.6.7
CODING_JAVA_VERSION := 1.0.1
CODING_JAVA_MIN_APP := 0.6.7
CODING_JAVASCRIPT_VERSION := 1.0.2
CODING_JAVASCRIPT_MIN_APP := 0.6.7
CODING_PYTHON_VERSION := 1.0.1
CODING_PYTHON_MIN_APP := 0.6.7
CODING_TYPESCRIPT_VERSION := 1.0.1
CODING_TYPESCRIPT_MIN_APP := 0.6.7

# AllInOneIME-Core at this commit: LanguagePacks/ and CodingPacks/.
CORE_COMMIT := 095fcb6a3bcf5ccc30472fd0a4be06d780c34974

# rime-ice (GPL-3.0): its release's full.zip.
RIME_ICE_TAG := 2026.06.30
RIME_ICE_SHA256 := 675d23b070be00e1b800f9a6db033ef98f4493cd5b568ed8aa3b3541769c46ac

# librime (BSD-3-Clause), which builds the tables: the one in the oldest app a new pack is for.
LIBRIME_VERSION := 1.16.1
LIBRIME_TARBALL := rime-de4700e-macOS-universal.tar.bz2
LIBRIME_SHA256 := 147dc220d20bcf2650889c98f943f1792b3c675dbef91f42f9151a216ad2c372

# Quick: rime-quick (LGPL-3.0).
RIME_QUICK_COMMIT := 207d1efcc0dc9574510b61be861544edcf993736
RIME_QUICK_SCHEMA_SHA256 := f890706cde4776e2fdc800cf1d7ba40f24a33d33ae814fd03564dc5f773b82ed
RIME_QUICK_DICT_SHA256 := 47dee37657c75afce60b3c65e650dbcbd4df39e4a7aecba7153ab56649632cd0
RIME_QUICK_SUPPLEMENT_SHA256 := c7e38622084f4be1c64a240f64e41ec5571da22563e60ea14028945e3f76a4b7
RIME_QUICK_LICENSE_SHA256 := da7eabb7bafdf7d3ae5e9f223aa5bdc1eece45ac569dc21b3b037520b4464768
RIME_QUICK_AUTHORS_SHA256 := b6b8569734aa9f2363bfad23d4f848ca88aee2aca8e592188202eca52676f5c0

# The Cangjie table Quick reads: rime-cangjie (LGPL-3.0).
RIME_CANGJIE_COMMIT := fcb3d7dd94ac1304663d575727d24d8107f6b082
RIME_CANGJIE_BASE_SHA256 := 0b7a801720bbf04cea06c55577c159e2e67b9bbb763bf00026a8520497772799
RIME_CANGJIE_LICENSE_SHA256 := da7eabb7bafdf7d3ae5e9f223aa5bdc1eece45ac569dc21b3b037520b4464768
RIME_CANGJIE_AUTHORS_SHA256 := fdc15be409ae8776d516385da6f9e021b49f98fa58d3c610c11227f0d8ba35bb

# The Cangjie shape codes' table: rime-lua-aux-code (MIT).
AUX_CODE_COMMIT := f9780033396f8998697c2a004d40bd543c46308b
AUX_CODE_SHA256 := 863cda2fe0266af8af3d66a06ebd00a1d65f3bf6a3945ae386d29ba5cf40b762

# Zhuyin (LGPL-3.0), each repository's archive: rime-bopomofo's schema and its spelling rules, the dictionary it types from
# (rime-terra-pinyin), the one its lookup by strokes reads (rime-stroke) and the word list that weighs them (rime-essay).
RIME_BOPOMOFO_COMMIT := 6085c9a38a4a728047862b33d67eee18aa86f3b9
RIME_BOPOMOFO_SHA256 := 5fc0719e8fe9b2eb8aa05c505ffb2b39d972e637951531182dd7d745a83bda51
RIME_TERRA_PINYIN_COMMIT := 723e51bc266cf9464530c1ddedb856aa18e3da34
RIME_TERRA_PINYIN_SHA256 := 34dd53684366f2e6b6598fa019ab68171aaa738da064768fab0d4349530f5841
RIME_STROKE_COMMIT := 1e8fff9b9494ddec23b0cbc526bcfd8171a6fd48
RIME_STROKE_SHA256 := 1347a57ab4cf269be9b1c49ce50facfe60617207f2780604fe82914070da8a80
RIME_ESSAY_COMMIT := 054920de4f54c9e5994276a96a4fc2a35cb51aa3
RIME_ESSAY_SHA256 := 3339b40aae91b0216d393aeccc6a8f7daad56a1f3a5e1ffcf464c80690d1b6ce

# Taiwan's words and readings, which Scripts/merge-zhuyin-words.py adds to Zhuyin's dictionary: libchewing-data
# (LGPL-2.1-or-later). ZHUYIN_MERGE_VERSION is the day that script or its sources last changed; the dictionary's header names it.
CHEWING_DATA_COMMIT := c44e81aef24b06f1509f19e1be54c99812d0c43f
CHEWING_DATA_SHA256 := 8a3847b7f4b2d5493b0abbbffcd409c1844703e10b6a31572abc1a3ceb5017b3
ZHUYIN_MERGE_VERSION := 2026-12-30

# Wubi 86: rime-wubi (LGPL-3.0).
RIME_WUBI_COMMIT := 152a0d3f3efe40cae216d1e3b338242446848d07
RIME_WUBI_SCHEMA_SHA256 := cdb5aac1a9aa071552d5fdffdfe5a6618b429b19358b8b1e003130e835d5a166
RIME_WUBI_DICT_SHA256 := f833d86b72341fe82e069a425b6625f29ef85f1bc0f34f6fb7975fe514888b5a
RIME_WUBI_LICENSE_SHA256 := da7eabb7bafdf7d3ae5e9f223aa5bdc1eece45ac569dc21b3b037520b4464768
RIME_WUBI_AUTHORS_SHA256 := 4e4ca0e3ae6763a7cd5913f92c3b28091a7ec97d5cf4fc96c8f1a294e43f2839
