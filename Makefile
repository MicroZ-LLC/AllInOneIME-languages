# Builds, checks and tries the language packs. `make` alone says what there is. The values are in versions.mk; the work
# is done by the scripts in Scripts/. Publishing is not make's: Scripts/publish.sh.

.PHONY: help packs changes type check-index lua-list test
.NOTPARALLEL:

help:
	@echo "make packs        builds every version in versions.mk that is not published, into build/packs"
	@echo "make changes      compares each new pack with the last published one"
	@echo "make type         installs each new pack in the app and types with it (a Mac with Xcode)"
	@echo "make check-index  checks the signed indexes, entries/ and every address"
	@echo "make lua-list     lists the scripts of the pinned rime-ice as read (zh-pinyin/lua.sha256)"
	@echo "make test         tests the scripts; it needs no network and no key"

# versions.mk holds values only. It is checked before make reads it, so that no line of it can run anything.
VERSIONS := versions.mk
VERSIONS_CHECK := $(shell python3 -B Scripts/versions.py "$(VERSIONS)" 2>&1)
ifneq ($(VERSIONS_CHECK),ok)
$(error $(if $(VERSIONS_CHECK),$(VERSIONS_CHECK),python3 is needed to check $(VERSIONS)))
endif
include $(VERSIONS)
VERSION_NAMES := $(shell python3 -B Scripts/versions.py --names "$(VERSIONS)")

# Where everything is built, and where downloads are kept (a folder that has the files already can be given: the names
# are the ones of the app's ThirdParty). Each download is checked by its SHA-256, also when it was there.
BUILD := build
DOWNLOADS ?= $(BUILD)/downloads
ENTRIES := entries
# A published version to build again, to compare it: make packs REBUILD=zh-pinyin-1.1.0
REBUILD :=
RUN = BUILD="$(abspath $(BUILD))" DOWNLOADS="$(abspath $(DOWNLOADS))" ENTRIES="$(abspath $(ENTRIES))" REBUILD="$(REBUILD)"
export VERSION_NAMES $(VERSION_NAMES)

packs:
	@$(RUN) Scripts/build-packs.sh

changes:
	@$(RUN) Scripts/changes.sh

type:
	@$(RUN) Scripts/type.sh

# OFFLINE=1 leaves the addresses out.
check-index:
	@python3 -B Scripts/check-index.py $(if $(OFFLINE),,--fetch)

lua-list:
	@$(RUN) Scripts/build-packs.sh --lua-list

test:
	@python3 -B -m unittest discover -s Tests
