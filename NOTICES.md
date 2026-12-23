# Notices: what is in the Chinese pack

`zh-pinyin` is made of other people's work. This file says whose, under which license, and what each script does. The
exact release and commits are in `versions.mk`. The Korean, Hindi and coding packs hold AllInOneIME's own data only.

| Component | License | Source |
|---|---|---|
| rime-ice 雾凇拼音: schemas, dictionaries, Lua scripts and lunar database | GPL-3.0 | https://github.com/iDvel/rime-ice |
| rime-quick 速成: Quick's `quick5` schema, its dictionary `quick5.dict.yaml` and the characters it adds, `quick5.supplement.dict.yaml` | LGPL-3.0 | https://github.com/rime/rime-quick |
| rime-cangjie 倉頡: `cangjie5.base.dict.yaml`, the Cangjie table Quick's dictionary imports; its header says "License: GPL" (see below) | LGPL-3.0 (the repository's LICENSE) | https://github.com/rime/rime-cangjie |
| rime-cangjie 仓颉: `aux_code/cangjie5_quick_code.txt`, rime-lua-aux-code's table of Cangjie 5's first and last codes, made from rime-cangjie's dictionary | LGPL-3.0; rime-lua-aux-code is MIT | https://github.com/rime/rime-cangjie, https://github.com/HowcanoeWang/rime-lua-aux-code |

The tables in `build/` are built from rime-ice's dictionaries by librime (BSD-3-Clause, https://github.com/rime/librime).
librime itself is in the app, not in the pack.

## rime-ice

rime-ice is licensed under the GNU General Public License v3.0. Its files are in the pack unmodified, with tables built
from its dictionaries, and since the pack's version 1.1.0 its Lua scripts and lunar database too, in `lua/`. The full
text of the license is `LICENSE` and `lua/LICENSE` in the pack. `default.custom.yaml` and `pack.json` are AllInOneIME's.

Every script, and what else is in `lua/`. All of it is rime-ice's, GPL-3.0:

| File | What it does |
|---|---|
| `lua/autocap_filter.lua` | English words capitalized as typed (Hello, HELLO) |
| `lua/calc_translator.lua` | the calculator: `cC` then an expression |
| `lua/cn_en_spacer.lua` | a space around English in mixed words (not in rime-ice's schemas) |
| `lua/convert_ar_num_to_zh.lua` | digits as Chinese numerals, for the dates' scripts |
| `lua/corrector.lua` | the right reading or writing of a word often mistyped, in the candidate's comment |
| `lua/date_translator.lua` | the date, time, week and timestamps: `rq`, `sj`, `xq`, `dt`, `ts` |
| `lua/debuger.lua` | a debugging filter (not in rime-ice's schemas) |
| `lua/en_spacer.lua` | a space between English words (not in rime-ice's schemas) |
| `lua/force_gc.lua` | Lua's memory collected after each key |
| `lua/is_in_user_dict.lua` | a mark on words learned (not in rime-ice's schemas) |
| `lua/long_word_filter.lua` | longer words first |
| `lua/lunar.lua` | the lunar date: `nl`, and `N` then a date (20250129) |
| `lua/number_translator.lua` | numbers in Chinese capitals: `R` then a number |
| `lua/pin_cand_filter.lua` | candidates pinned first |
| `lua/reduce_english_filter.lua` | some English words lower among the candidates |
| `lua/search.lua` | the radicals' pinyin after "`" (the shape codes' own filter takes its place when one is picked) |
| `lua/select_character.lua` | a word's first or last character picked with `[` and `]` |
| `lua/t9_preedit.lua` | the nine-key layout's line (rime-ice's t9 schema, not deployed) |
| `lua/unicode.lua` | a character by its code: `U` then hex |
| `lua/uuid.lua` | a new UUID: `uuid` |
| `lua/v_filter.lua` | single characters first after `v` |
| `lua/cold_word_drop/drop_words.lua` | words hidden or lowered (rime-ice's cold_word_drop, not in its schemas) |
| `lua/cold_word_drop/filter.lua` | words hidden or lowered (rime-ice's cold_word_drop, not in its schemas) |
| `lua/cold_word_drop/hide_words.lua` | words hidden or lowered (rime-ice's cold_word_drop, not in its schemas) |
| `lua/cold_word_drop/logger.lua` | words hidden or lowered (rime-ice's cold_word_drop, not in its schemas) |
| `lua/cold_word_drop/metatable.lua` | words hidden or lowered (rime-ice's cold_word_drop, not in its schemas) |
| `lua/cold_word_drop/processor.lua` | words hidden or lowered (rime-ice's cold_word_drop, not in its schemas) |
| `lua/cold_word_drop/reduce_freq_words.lua` | words hidden or lowered (rime-ice's cold_word_drop, not in its schemas) |
| `lua/cold_word_drop/string.lua` | words hidden or lowered (rime-ice's cold_word_drop, not in its schemas) |
| `lua/lunar.db` | the lunar calendar's data, which `lunar.lua` reads (copied into the Rime user folder) |
| `lua/LICENSE` | rime-ice's license (the GPL-3.0's text), beside its scripts |

The app links two scripts of its own beside them: `aux_code.lua` and `allinoneime_removed.lua`. They are never in a pack.

## rime-quick and rime-cangjie

These files are licensed under the GNU Lesser General Public License v3.0, each repository's LICENSE, which incorporates
the GNU General Public License v3.0 (the pack has its text, rime-ice's LICENSE). They are unmodified. Each repository's
LICENSE and AUTHORS are in the pack's `rime-quick/` and `rime-cangjie/`.

Their copyright holders, as the AUTHORS files list them: the dictionaries, `quick5.dict.yaml` and rime-cangjie's, derived
from ibus-table by acevery (Yu Yuwei), based on the original work of 朱邦復 (Chu Bong-Foo, public domain); the schemas,
Gong Chen. `quick5.supplement.dict.yaml` has no header of its own: rime-quick's LICENSE covers it.

The header of `cangjie5.base.dict.yaml` says "License: GPL" (a line from rime-cangjie's `cangjie5.dict.yaml` of 2012; its
characters' codes are from 《五倉世紀》 by 倉頡之友, www.chinesecj.com, its phrase stems by 惜緣, revised by 佛振 in 2012),
while rime-cangjie's LICENSE and AUTHORS say LGPL-3.0. It is included with its source at the pinned commit, under either
reading. `cangjie5_quick_code.txt` is made from `cangjie5.dict.yaml`, whose header says the same. Because of that header
these files are in the pack and never in the app.

## rime-lua-aux-code

```
Copyright (c) 2023 浩瀚猫

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
