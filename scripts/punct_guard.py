#!/usr/bin/env python3
"""Let a language model punctuate a transcript, then prove by code that it changed no word.

  verify RAW FIXED     compare the word sequences and list every difference
  split RAW            cut a long transcript into pieces a model can handle
  measure FIXED        sentence lengths and reading ease of the punctuated text
  prompt               print the instruction to give the model

Exit codes: 0 fine, 1 words changed or punctuation missing, 2 input error.
"""
import argparse
import difflib
import json
import re
import statistics
import sys
import unicodedata
from pathlib import Path

PROMPT = """Add punctuation and capital letters to the transcript below. Rules:
- Do not add, remove, replace, reorder or correct any word, even a wrong or repeated one.
- Keep fillers such as "um" and "you know".
- Keep numbers exactly as written.
- Split paragraphs with blank lines if it helps.
Return only the punctuated transcript."""

# A number keeps its sign, currency mark, decimal separator and percent sign: 3.5 is not "3, 5".
TOKEN = re.compile(r"(?<!\w)[-+$\u20ac\u00a3\u00a5]*(?:(?<!\.)\.)?\d+(?:[.,:]\d+)*[%$\u20ac\u00a3\u00a5]?\w*|[\w']+")


class InputError(Exception):
    pass


def read(path):
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise InputError(f"cannot read {path}: {e}")
    text = unicodedata.normalize("NFC", text).replace("’", "'").replace("‘", "'")
    return re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)  # 10,000 and 10000 are the same word


def words(text, ignore_apostrophes=False):
    """Words as the reader hears them: case, punctuation and quote marks do not count."""
    out = []
    text = re.sub(r"(?<!\w)'|'(?!\w)", " ", text)  # single quotes used as quote marks
    for token in TOKEN.findall(text):
        token = token.strip("'").lower()
        if ignore_apostrophes:
            token = token.replace("'", "")
        if token:
            out.append(token)
    return out


def differences(raw, fixed):
    """Every place where the two word sequences disagree."""
    out = []
    matcher = difflib.SequenceMatcher(a=raw, b=fixed, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        kind = {"insert": "ADDED", "delete": "REMOVED", "replace": "CHANGED"}[tag]
        out.append({"kind": kind, "raw_word": i1 + 1, "raw": " ".join(raw[i1:i2]),
                    "fixed": " ".join(fixed[j1:j2]), "before": " ".join(raw[max(0, i1 - 4):i1]),
                    "after": " ".join(raw[i2:i2 + 4])})
    return out


def sentences(text):
    parts = re.split(r"(?<=[.!?])[\"')\]”]*\s+", text.strip())
    return [p for p in parts if words(p)]


def longest_run(text):
    """The longest stretch of words with no sentence-ending mark: (words, first few words)."""
    best, start = 0, ""
    for part in sentences(text):
        w = words(part)
        if len(w) > best:
            best, start = len(w), " ".join(w[:8])
    return best, start


def cmd_verify(a):
    raw_text, fixed_text = read(a.raw), read(a.fixed)
    raw, fixed = words(raw_text, a.ignore_apostrophes), words(fixed_text, a.ignore_apostrophes)
    if not raw or not fixed:
        raise InputError("a file has no words")
    diffs = differences(raw, fixed)
    run, start = longest_run(fixed_text)
    lazy = run > a.max_run
    if a.json:
        print(json.dumps({"raw_words": len(raw), "fixed_words": len(fixed), "differences": diffs,
                          "longest_unpunctuated_words": run, "ok": not diffs and not lazy},
                         indent=2, ensure_ascii=False))
    else:
        print(f"raw words: {len(raw)}   punctuated words: {len(fixed)}   longest sentence: {run} words")
        for d in diffs[:a.show]:
            print(f"{d['kind']:<7} at word {d['raw_word']}: ...{d['before']} [{d['raw']} -> {d['fixed']}] {d['after']}...")
        if len(diffs) > a.show:
            print(f"... and {len(diffs) - a.show} more differences (use --show)")
        if lazy:
            print(f"UNPUNCTUATED stretch of {run} words (limit {a.max_run}), starting: {start}...")
        if diffs:
            print(f"FAIL: {len(diffs)} difference(s). Do not use this punctuated file.")
        elif lazy:
            print("FAIL: the words are identical, but part of the text was not punctuated.")
        else:
            print("OK: the word sequence is identical.")
    return 1 if diffs or lazy else 0


def cmd_split(a):
    text = read(a.raw)
    tokens = text.split()
    if not tokens:
        raise InputError("the file has no words")
    if a.words < 1:
        raise InputError("--words must be at least 1")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if list(out.glob("part_*.txt")):
        raise InputError(f"{out} already holds part_*.txt files; choose an empty folder")
    parts = [tokens[i:i + a.words] for i in range(0, len(tokens), a.words)]
    for n, part in enumerate(parts, 1):
        (out / f"part_{n:03}.txt").write_text(" ".join(part) + "\n", encoding="utf-8")
    print(f"wrote {len(parts)} part(s) of up to {a.words} words to {out}")
    return 0


def syllables(word):
    """English estimate from vowel groups."""
    n = len(re.findall(r"[aeiouy]+", word))
    if word.endswith("e") and not word.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


def measure(text):
    lengths = [len(words(s)) for s in sentences(text)]
    if len(lengths) < 5:
        raise InputError("fewer than 5 sentences: punctuate the text first")
    all_words = words(text)
    n, average = len(all_words), statistics.mean(lengths)

    def share(low, high):
        return round(100 * sum(low <= x <= high for x in lengths) / len(lengths), 1)

    return {
        "words": n,
        "sentences": len(lengths),
        "average_sentence_words": round(average, 1),
        "longest_sentence_words": max(lengths),
        "short_up_to_12_pct": share(0, 12),
        "medium_13_to_24_pct": share(13, 24),
        "long_25_plus_pct": share(25, 10 ** 9),
        "average_word_letters": round(sum(map(len, all_words)) / n, 2),
        "unique_word_pct": round(100 * len(set(all_words)) / n, 1),
        "flesch_reading_ease_estimate": round(
            206.835 - 1.015 * average - 84.6 * sum(map(syllables, all_words)) / n, 1),
    }


def cmd_measure(a):
    results = [(Path(p).name, measure(read(p))) for p in a.files]
    if a.json:
        print(json.dumps(dict(results), indent=2))
        return 0
    names = [name for name, _ in results]
    width = [max(14, len(n)) for n in names]
    print(f"{'measure':<30}" + "".join(f"  {n:>{w}}" for n, w in zip(names, width)))
    for key in results[0][1]:
        print(f"{key:<30}" + "".join(f"  {r[key]:>{w}}" for (_, r), w in zip(results, width)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="punct_guard.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    v = sub.add_parser("verify", help="prove that no word changed")
    v.add_argument("raw")
    v.add_argument("fixed")
    v.add_argument("--max-run", type=int, default=60,
                   help="longest allowed stretch without . ! ? in words (default 60)")
    v.add_argument("--ignore-apostrophes", action="store_true", help="treat dont and don't as the same word")
    v.add_argument("--show", type=int, default=10, help="how many differences to print (default 10)")
    v.add_argument("--json", action="store_true")
    v.set_defaults(func=cmd_verify)
    s = sub.add_parser("split", help="cut a long transcript into pieces")
    s.add_argument("raw")
    s.add_argument("--words", type=int, default=800, help="words per piece (default 800)")
    s.add_argument("--out", default="parts", help="output folder (default parts)")
    s.set_defaults(func=cmd_split)
    m = sub.add_parser("measure", help="sentence and reading numbers; several files give columns")
    m.add_argument("files", nargs="+")
    m.add_argument("--json", action="store_true")
    m.set_defaults(func=cmd_measure)
    p = sub.add_parser("prompt", help="print the instruction for the model")
    p.set_defaults(func=lambda a: print(PROMPT) or 0)
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        return a.func(a)
    except (InputError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
