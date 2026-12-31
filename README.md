# AllInOneIME language packs

English | [中文](#中文)

[AllInOneIME](https://github.com/MicroZ-LLC/AllInOneIME) comes with English only. Every other input language is a
**language pack**, downloaded only when you add that language in Settings → Common → Input languages → Add…. This repository is where the
packs are published.

| Pack | What it is |
|---|---|
| `zh-pinyin` | Chinese (pinyin): the [rime-ice](https://github.com/iDvel/rime-ice) dictionaries, schema and Lua scripts (dates, lunar calendar, calculator) for [Rime](https://rime.im), prebuilt; Quick, and the Cangjie shape codes; since 1.2.0 Zhuyin and Wubi |
| `ko-hangul` | Korean: the 2-set (Dubeolsik) layout's keys and how jamo make syllables |
| `hi-phonetic` | Hindi: Latin letters as they sound in Devanagari, and common words as Hindi spells them |

The versions, their sizes and the oldest app for each are in [`packs.json`](packs.json).

## Coding languages

Code (AllInOneIME 0.6.7 and later) is an input beside your languages: it completes a programming language's keywords and
basic snippets as you type, so `de` offers `def`. Each language is its own small pack, downloaded only when you add it with
Settings → Common → Input languages → Add… → Code.

There are packs for Python, Java, Go, TypeScript, JavaScript, C and C++. Their versions are in
[`coding-packs.json`](coding-packs.json).

Each is one JSON file of words and snippet text (a few KB), a release asset here (`coding-<language>-<version>`), listed
in `coding-packs.json` and signed in `coding-packs.json.sig` with the same key as `packs.json`. Like every pack they hold
data only, never code. They are AllInOneIME's own, kept in the repository
[AllInOneIME-Core](https://github.com/MicroZ-LLC/AllInOneIME-Core) (`CodingPacks/`), under the app's license
(FSL-1.1-ALv2).

## How it works

- `packs.json` lists every pack version on offer: its archive's URL (on allinoneime.com, as mainland China cannot reach
  GitHub; the same file is a release asset of this repository, and `zh-pinyin` 1.0.0 is only there), SHA-256, size, and the
  oldest app version that can use it. It is served at https://languages.allinoneime.com/packs.json.
- `packs.json.sig` is its Ed25519 signature. The app has the public key built in and reads `packs.json` only when the
  signature checks out; it then checks the archive's size and SHA-256 before unpacking it.
- A pack holds data (schemas, dictionaries, prebuilt tables, its license). One pack holds scripts too: since 1.1.0 the
  Chinese pack brings rime-ice's Lua scripts, in its `lua/` folder. They run inside the input method, in Rime. The engines
  (Rime, Hangul composition, Hindi transliteration) ship inside the app. The app refuses an archive with links, programs
  or compiled Lua in it, and scripts anywhere else.
- AllInOneIME 0.7.7 and later update the Chinese pack by themselves, 0.7.9 and later the Korean and Hindi packs too, unless
  "Check for updates automatically" is off.
- These keys are separate from the [plugin library](https://github.com/MicroZ-LLC/AllInOneIME-plugins)'s.

## How a pack is made

The packs are built here. You need a Mac with Xcode, and no signing key.

1. Change `versions.mk`: the version, the pins of the new source, and the minimum app if the pack needs a newer one. The
   file holds values only. A published number is never used again.
2. `make packs` builds every version that is not in `entries/`, into `build/packs/`. It stops if something is wrong with
   the content: a program or a link, a script nobody has read, a missing file, lost syllables, or many lost words.
3. If a script of rime-ice changed, the build shows the changes. Read them, run `make lua-list`, and commit
   `zh-pinyin/lua.sha256`.

`make packs REBUILD=zh-pinyin-1.1.0` builds a published version again, to compare it. `entries/` has one file for each
published version, and the indexes are made only from it. `make check-index` compares the two and checks the signatures.

### Test

`make test` tests the scripts of this repository; it needs no network and no signing key.

Open a pull request. The workflow `packs` builds the new versions on GitHub's Mac, compares each with the last published
one (`make changes`), installs it in the app and types with it (`make type`). It does that in two releases of the app: the
pack's minimum app and the newest one. If GitHub's Mac cannot run the app's tests, run `make packs changes type` on a Mac
of your own before publishing.

Apps before 0.7.9 have no such test. Before publishing a repair for them (1.1.x), install the pack in app 0.7.7 and 0.7.8 on
a test Mac with `AllInOneIME --install-pack`, and run the Rime tests of these two releases on it.

### Publish

After the merge, wait for the run of `packs` on `main`. Then, on the owner's Mac, with a clean clone at `origin/main`:

    Scripts/publish.sh

It takes the packs from that run, makes the GitHub release, checks that allinoneime.com serves the same files, signs the
index, merges it by a pull request, and waits until the users get it. If more than words changed, it shows the changes and stops; read them and start it again with
`--approved zh-pinyin-1.2.0`. It also stops at a pack for apps before 0.7.9, until you say in the same way that you typed
with it. If it stops for another reason, start it again: it goes on where it was.

The app downloads a pack from `https://allinoneime.com/download/<file name>`. A new one is not there yet, so the script stops
after the release: put the release's file into `public/packs/` of AllInOneIME-site (its README says how), wait until that is
deployed, and start the script again.

After publishing, install the pack once from the public address, on another Mac:
`AllInOneIME --install-pack zh-pinyin --packs-dir <empty folder>`.

### Withdraw

    Scripts/publish.sh --withdraw zh-pinyin-1.2.0

New installs stop within minutes. The release stays, and people who have the version keep it. To repair it for them,
publish a higher number, with the old pins if need be.

### Who gets a new pack

- Chinese: the app updates it by itself, unless "Check for updates automatically" is off. New versions after 1.1.x go to app
  0.7.9 and later; older apps keep the newest version made for them.
- Korean and Hindi: app 0.7.9 and later update them by themselves in the same way; in older apps it is a click in Settings.
- The coding languages: a click in Settings.

## Licenses

Each pack keeps its own license: `zh-pinyin` carries rime-ice's `LICENSE` (GPL-3.0) inside the archive, and the licenses of
Quick's, Zhuyin's and Wubi's sources beside their data. `ko-hangul` and
`hi-phonetic` are AllInOneIME's own data, kept in AllInOneIME-Core (`LanguagePacks/`) under the same license as the app
(FSL-1.1-ALv2). [`NOTICES.md`](NOTICES.md) says what is in the Chinese pack and whose it is.

This repository is GPL-3.0, but `Scripts/make-language-pack.sh`, `Scripts/build-packs-index.swift` and `Scripts/merge-zhuyin-words.py` came from the app and keep its license, [FSL-1.1-ALv2](https://github.com/MicroZ-LLC/AllInOneIME/blob/HEAD/LICENSE).

---

## 中文

AllInOneIME 本身只带英文。其他输入语言都是**语言包**，只有你在「设置 → 常用 → 输入语言 → 添加…」里加上那种语言时才下载。这个仓库用来发布语言包。

| 语言包 | 内容 |
|---|---|
| `zh-pinyin` | 中文（拼音）：[雾凇拼音](https://github.com/iDvel/rime-ice)的词库、方案和 Lua 脚本（日期、农历、计算器），给 [Rime](https://rime.im) 用，预先编译好；还有速成和仓颉辅助码；从 1.2.0 起也有注音和五笔 |
| `ko-hangul` | 韩语：两套式（두벌식）键位，以及字母怎么组成音节 |
| `hi-phonetic` | 印地语：拉丁字母按发音对应的天城文，以及常用词的正确拼法 |

各个版本、大小和需要的最低 App 版本都在 [`packs.json`](packs.json) 里。

**编程语言包**：「代码」（AllInOneIME 0.6.7 起）和你的语言并列，是一种输入：在你打字时补全编程语言的关键字和基础代码片段，比如打 `de` 出 `def`。每种语言一个小包，只有在「设置 → 常用 → 输入语言 → 添加… → 代码」里加上时才下载。目前有 `python`、`java`、`go`、`typescript`、`javascript`、`c`、`cpp`。每个包是一个几 KB 的 JSON 文件（词和片段文字），放在本仓库的 Release（`coding-<语言>-<版本>`），列在 `coding-packs.json` 里，用和 `packs.json` 同一把密钥签名（`coding-packs.json.sig`）。和所有语言包一样只有数据、没有代码；它们是 AllInOneIME 自己的，放在 [AllInOneIME-Core](https://github.com/MicroZ-LLC/AllInOneIME-Core) 仓库里（`CodingPacks/`），许可证和 App 相同（FSL-1.1-ALv2）。

- `packs.json` 列出所有语言包版本：压缩包的地址（在 allinoneime.com 上，因为中国大陆打不开 GitHub；同一个文件也是本仓库的 Release 附件，`zh-pinyin` 1.0.0 只在那里）、SHA-256、大小、能用它的最低 App 版本，地址是 https://languages.allinoneime.com/packs.json 。
- `packs.json.sig` 是它的 Ed25519 签名。App 内置公钥，签名对了才读 `packs.json`，解压前再核对压缩包的大小和 SHA-256。
- 语言包里是数据（方案、词库、预编译的表、许可证）。只有一个包带脚本：中文包从 1.1.0 起带雾凇拼音的 Lua 脚本，放在 `lua/` 文件夹里，在输入法内由 Rime 运行。引擎（Rime、韩文组字、印地语转写）都在 App 里。压缩包里有链接、程序或编译过的 Lua，或者别处有脚本的，App 一律拒绝。
- AllInOneIME 0.7.7 以上会自己更新中文包，0.7.9 以上也会自己更新韩语包和印地语包，除非关掉了「自动检查更新」。
- 签名密钥和[插件库](https://github.com/MicroZ-LLC/AllInOneIME-plugins)的是分开的。
- 每个语言包保留自己的许可证：`zh-pinyin` 的压缩包里带着雾凇拼音的 `LICENSE`（GPL-3.0），以及速成、注音、五笔各来源的许可证；`ko-hangul` 和 `hi-phonetic` 是 AllInOneIME 自己的数据，放在 AllInOneIME-Core 仓库里（`LanguagePacks/`），许可证和 App 相同（FSL-1.1-ALv2）。中文包里有什么、是谁的，见 [`NOTICES.md`](NOTICES.md)。
- 本仓库用 GPL-3.0，但 `Scripts/make-language-pack.sh`、`Scripts/build-packs-index.swift` 和 `Scripts/merge-zhuyin-words.py` 来自 App，保留 App 的许可证（FSL-1.1-ALv2）。

### 怎么做一个语言包

语言包就在这里编译。需要一台装了 Xcode 的 Mac，不需要签名密钥。

1. 改 `versions.mk`：版本号、新来源的固定值，需要时改最低 App 版本。这个文件只放值。发布过的版本号不再使用。
2. `make packs` 编译所有不在 `entries/` 里的版本，放进 `build/packs/`。内容不对就停下：有程序或链接、有没人读过的脚本、少了文件、少了音节，或者少了很多词。
3. 雾凇拼音的脚本变了，编译会显示改动。读完再运行 `make lua-list`，并提交 `zh-pinyin/lua.sha256`。

`make packs REBUILD=zh-pinyin-1.1.0` 重新编译发布过的版本，用来比较。`entries/` 里每个发布过的版本一个文件，索引只由它生成。`make check-index` 比较两者并检查签名。

### 测试

`make test` 测试本仓库的脚本，不需要网络，也不需要签名密钥。

开一个 pull request。工作流 `packs` 在 GitHub 的 Mac 上编译新版本，和上一个发布的版本比较（`make changes`），装进 App 并试着打字（`make type`）。App 用两个发布版：语言包的最低 App 版本，和最新的版本。如果 GitHub 的 Mac 跑不了 App 的测试，发布前在自己的 Mac 上运行 `make packs changes type`。

0.7.9 之前的 App 没有这个测试。给它们发布修复版（1.1.x）之前，在一台测试用的 Mac 上用 `AllInOneIME --install-pack` 把语言包装进 0.7.7 和 0.7.8，并用它跑这两个版本的 Rime 测试。

### 发布

合并后，等 `main` 上的 `packs` 运行结束。然后在所有者的 Mac 上，用一个干净的、位于 `origin/main` 的克隆：

    Scripts/publish.sh

它从那次运行取出语言包，建 GitHub Release，核对 allinoneime.com 上能下载到同样的文件，给索引签名，用 pull request 合并，再等到用户能拿到为止。如果改动不只是词，它会显示改动并停下；读完后加上 `--approved zh-pinyin-1.2.0` 再运行。语言包给 0.7.9 之前的 App 用时，它也会停下；手动打字测试过后，用同样的方式再运行。因为别的原因停下时，再运行一次就会接着做。

App 从 `https://allinoneime.com/download/<文件名>` 下载语言包。新的语言包还不在那里，所以脚本建好 Release 后会停下：把 Release 里的文件放进 AllInOneIME-site 的 `public/packs/`（做法见它的 README），等部署完成，再运行一次脚本。

发布后，在另一台 Mac 上从公开地址装一次：`AllInOneIME --install-pack zh-pinyin --packs-dir <空文件夹>`。

### 撤回

    Scripts/publish.sh --withdraw zh-pinyin-1.2.0

几分钟内就不再有新的安装。Release 保留，已经装了这个版本的人继续用它。要替他们修好，就发布一个更高的版本号，需要时用回旧的固定值。

### 谁会得到新的语言包

- 中文：App 自己更新，除非关掉了「自动检查更新」。1.1.x 之后的新版本给 0.7.9 及以上的 App；更早的 App 保留适合它们的最新版本。
- 韩语和印地语：0.7.9 以上的 App 同样会自己更新；更早的 App 在设置里点一下。
- 编程语言：在设置里点一下。
