# safe-ai-punctuation

<img src="assets/banner.jpg" alt="safe-ai-punctuation" width="770">

**Let a language model punctuate your transcript, then prove with code that it did not change a single word.**

*Python CLI and Claude Code skill*

**Language:** English only. With Turkish text it raises false alarms when the raw and the punctuated text differ in case or apostrophes: a capital `İ` is lowered to two characters, so `İstanbul` is reported as changed, and a suffix apostrophe such as `Ankara'ya` counts as a changed word unless you pass `--ignore-apostrophes`. Its sentence and syllable counts also assume English.

Give it the raw transcript and the copy a model punctuated. It compares the two word sequences and lists the words that were added, removed or changed, each with the words around it.

## See it in ten seconds

`examples/talk_punctuated_bad.txt` is a punctuated copy of a short talk in which four words were quietly edited. It reads perfectly well.

```
python scripts/punct_guard.py verify examples/talk_raw.txt examples/talk_punctuated_bad.txt
```

```
raw words: 161   punctuated words: 160   longest sentence: 19 words
REMOVED at word 3: ...hello everyone [um -> ] today i want to...
CHANGED at word 32: ...living in it it [does not -> doesn't] need much it needs...
CHANGED at word 96: ...back but it was [sulky -> sluggish] for a few days...
ADDED   at word 130: ...then flour and you [ -> simply] wait do not panic...
FAIL: 4 difference(s). Do not use this punctuated file.
```

The example talk was written for this demo, and the edits were planted by hand.

**Needs:** Python 3. Any language model to add the punctuation; the guard itself does not call one.

![License: MIT](https://img.shields.io/badge/License-MIT-green) ![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-8A2BE2) ![Language: Python](https://img.shields.io/badge/language-Python-blue) ![Self-test](https://github.com/jenny-gecglr/safe-ai-punctuation/actions/workflows/selftest.yml/badge.svg)

## Try it

```bash
git clone https://github.com/jenny-gecglr/safe-ai-punctuation
cd safe-ai-punctuation
python scripts/punct_guard.py verify examples/talk_raw.txt examples/talk_punctuated_good.txt
```

```
raw words: 161   punctuated words: 161   longest sentence: 19 words
OK: the word sequence is identical.
```

Swap in `examples/talk_punctuated_bad.txt` to get the FAIL shown above. After an OK, measure the punctuated copy:

```bash
python scripts/punct_guard.py measure examples/talk_punctuated_good.txt
```

```
measure                         talk_punctuated_good.txt
words                                                161
sentences                                             15
average_sentence_words                              10.7
longest_sentence_words                                19
short_up_to_12_pct                                  66.7
medium_13_to_24_pct                                 33.3
long_25_plus_pct                                     0.0
average_word_letters                                3.84
unique_word_pct                                     63.4
flesch_reading_ease_estimate                        88.7
```

Give `measure` several files to get them side by side in columns.

## Options

| Command | Option | Meaning |
|---|---|---|
| `verify RAW FIXED` | `--max-run N` | Longest stretch without `.` `!` `?`, default 60 words |
| | `--ignore-apostrophes` | `dont` and `don't` count as the same |
| | `--show N` | How many differences to print, default 10 |
| | `--json` | All differences as JSON |
| `split RAW` | `--words N` | Words per piece, default 800 |
| | `--out DIR` | Output folder, default `parts`; refuses a folder that already holds pieces |
| `measure FILE...` | `--json` | Numbers as JSON |
| `prompt` | | The instruction to paste into the model |

Exit codes: 0 fine, 1 words changed or punctuation missing, 2 input error.

## Use it as a Claude Code skill

```
git clone https://github.com/jenny-gecglr/safe-ai-punctuation ~/.claude/skills/safe-ai-punctuation
```

Then ask Claude Code to punctuate a transcript. `SKILL.md` makes it ask before text leaves your machine for another model, verify the result, and measure only after an OK.

## Why this exists

Automatic transcripts often come without punctuation, so you cannot measure sentence length on them. A language model can add the punctuation. It can also drop a filler, smooth a contraction or swap a word for a nicer one, and the result looks clean, so nobody notices. Every number you take from that file then describes the model's text, not the speaker's. Comparing the word sequences is exact and cheap, so there is no reason to take the model's word for it.

## How it works

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart TD
    A["Raw transcript"]:::cBase --> S["punct_guard.py split"]:::cTool
    S --> G{"May this text go to a model?"}:::cGate
    G -->|"yes"| M["Model adds punctuation only"]:::cBase
    M --> V["punct_guard.py verify"]:::cTool
    A --> V
    V -->|"words differ or a stretch is unpunctuated"| F["Differences listed with context"]:::cOut
    F --> M
    V -->|"OK"| R["punct_guard.py measure"]:::cTool
    R --> N["Sentence and reading numbers"]:::cOut
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#582377,stroke:#A3787B,color:#E6D9CC,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
```

**What counts as the same word.** Capital letters, punctuation, quote marks, curly apostrophes, hyphens between words and thousands separators (`10,000` and `10000`) are ignored. Numbers keep a leading sign or `$ € £ ¥` mark, their decimal separator, and a percent or currency sign written against them. Everything else must match in the same order. Adding an apostrophe (`dont` to `don't`) is reported unless you pass `--ignore-apostrophes`.

**The second check.** A model that gets tired halfway can return the rest untouched. The words would still match, so `verify` also fails when any stretch longer than 60 words has no sentence-ending mark.

## What makes it different

- The check is deterministic. No model is asked whether a model behaved.
- It reports every difference with the surrounding words (`--show` or `--json` for the full list), not only the first one.
- It catches the half-punctuated reply that a word comparison alone would pass.
- Works with any model, because it only reads two text files.
- Standard library only, no network.

## How it compares

| Alternative | Where it is stronger | What this adds |
|---|---|---|
| `git diff --word-diff` | Already installed for many people, coloured output | Punctuation and capitals do not show up as changes |
| Punctuation restoration models run locally | They only insert marks, so the words cannot drift, and they need no prompt | Lets you keep using a chat model and still trust the words |
| Readability libraries such as textstat | Many more formulas | The word check before the measurement |

The author's [youtube-automation-competitor-analysis](https://github.com/jenny-gecglr/youtube-automation-competitor-analysis) repository has a smaller verify script and a measure script as two steps of a larger workflow. This skill is the standalone version, with every difference reported, the unpunctuated-stretch check and the splitter.

## Requirements

| Tool | Needed for | How to get it |
|---|---|---|
| Python 3 | Everything | python.org |
| Any language model | Adding the punctuation | Your choice; the guard itself does not call one |
| Claude Code | Only the skill use | Anthropic |

## Test it yourself

```
python scripts/selftest.py
```

It builds its own transcripts, adds, removes, replaces, reorders and joins words on purpose, and ends with `SELFTEST OK 20/20`.

## FAQ

**Does OK mean the punctuation is right?**
No. A full stop in the wrong place still passes and will change your sentence numbers. Read a sample.

**Can the model fix transcription errors at the same time?**
Not under this check. Do that as a separate, reviewed step.

**Why is my reordering shown as added and removed?**
The comparison finds the longest matching runs, so a swap appears as one word added in one place and removed in another.

## Limitations

- Built for English text.
- It assumes words are separated by spaces and sentences end in `.` `!` `?`. It will not work for Chinese or Japanese.
- Syllables are estimated from vowel groups, so the reading ease number is approximate. Use it to compare texts, not as an exact grade.
- Converting `10` to `ten` is reported as a change, on purpose.
- The good and bad example files were written by hand.

## Related repositories

This skill is also part of the [check-ai-writing-kit](https://github.com/jenny-gecglr/check-ai-writing-kit) kit. It works on its own; the kit is not needed.

## License

MIT. See [LICENSE](LICENSE).
