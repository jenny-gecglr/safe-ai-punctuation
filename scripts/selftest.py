#!/usr/bin/env python3
"""Self test: builds its own transcripts and breaks every check once on purpose."""
import contextlib
import importlib.util
import io
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("punct_guard", Path(__file__).with_name("punct_guard.py"))
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

RAW = ("so today we look at bread um you only need flour water salt and time i don't knead it "
       "you wait about 10000 seconds then you bake it the crust tells you when it is done "
       "after that let it cool do not cut it hot")
GOOD = ("So today we look at bread. Um, you only need flour, water, salt and time. I don’t knead it. "
        "You wait about 10,000 seconds, then you bake it. The crust tells you when it is “done.” "
        "After that, let it cool. Do not cut it hot.")


def main():
    total = passed = 0
    tmp = Path(tempfile.mkdtemp())

    def write(name, text):
        p = tmp / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    def run(*args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = G.main(list(args))
        return code, out.getvalue()

    def check(name, condition):
        nonlocal total, passed
        total += 1
        passed += bool(condition)
        if not condition:
            print(f"FAILED: {name}")

    raw = write("raw.txt", RAW)
    check("punctuation, case, curly quotes and 10,000 are allowed", run("verify", raw, write("good.txt", GOOD))[0] == 0)

    for name, text, kind in (
        ("added word", GOOD.replace("only need", "really only need"), "ADDED"),
        ("removed filler", GOOD.replace("Um, you", "You"), "REMOVED"),
        ("replaced word", GOOD.replace("crust", "colour"), "CHANGED"),
        ("reordered words", GOOD.replace("flour, water", "water, flour"), "ADDED"),
        ("cut ending", GOOD.replace(" Do not cut it hot.", ""), "REMOVED"),
        ("joined words", GOOD.replace("Do not", "Don't"), "CHANGED"),
    ):
        code, out = run("verify", raw, write("bad.txt", text))
        check(name, code == 1 and kind in out)

    code, out = run("verify", raw, write("lazy.txt", GOOD), "--max-run", "8")
    check("unpunctuated stretch fails", code == 1 and "UNPUNCTUATED" in out)
    code, out = run("verify", raw, raw, "--max-run", "30")
    check("returning the raw text unchanged fails", code == 1 and "UNPUNCTUATED" in out)

    no_apostrophe = write("noap.txt", RAW.replace("don't", "dont"))
    check("added apostrophe is reported", run("verify", no_apostrophe, write("g2.txt", GOOD))[0] == 1)
    check("--ignore-apostrophes accepts it", run("verify", no_apostrophe, str(tmp / "g2.txt"), "--ignore-apostrophes")[0] == 0)

    out_dir = tmp / "parts"
    code, _ = run("split", raw, "--words", "10", "--out", str(out_dir))
    joined = " ".join(p.read_text(encoding="utf-8") for p in sorted(out_dir.glob("part_*.txt")))
    check("split keeps every word in order", code == 0 and G.words(joined) == G.words(G.read(raw)))
    check("split refuses a used folder", run("split", raw, "--out", str(out_dir))[0] == 2)

    m = G.measure("One two three. Four five. Six seven eight nine. Ten. Eleven twelve thirteen.")
    check("measure counts sentences and words", m["sentences"] == 5 and m["words"] == 13)
    check("measure reports the longest sentence", m["longest_sentence_words"] == 4)
    check("measure refuses unpunctuated text", run("measure", raw)[0] == 2)
    code, out = run("measure", str(tmp / "good.txt"), str(tmp / "good.txt"))
    check("measure prints two columns", code == 0 and out.count("good.txt") == 2)
    check("missing file is exit 2", run("verify", raw, str(tmp / "nope.txt"))[0] == 2)
    check("empty file is exit 2", run("verify", raw, write("empty.txt", ""))[0] == 2)
    check("prompt forbids changing words", "Do not add, remove" in run("prompt")[1])

    print(f"SELFTEST {'OK' if passed == total else 'FAILED'} {passed}/{total}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
