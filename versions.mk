# The versions of the packs, the oldest app each is for, and the pinned sources. Only values: every line is a comment or
# `NAME := value` (Scripts/versions.py checks that before make reads the file).
#
# A version with no entry in entries/ is built by `make packs`. For a new pack, change the version, the minimum app if
# the pack needs a newer one, and the pins. A published number is never used again.

# Chinese (zh-pinyin). A new version after 1.1.x needs app 0.7.9 or later.
ZH_PINYIN_VERSION := 1.1.0
ZH_PINYIN_MIN_APP := 0.7.7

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
