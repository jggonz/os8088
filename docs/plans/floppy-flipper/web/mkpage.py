#!/usr/bin/env python3
"""docs/flipper-page/: every table of Floppy Flipper, playable in a browser.

    python3 docs/plans/floppy-flipper/web/mkpage.py [table...]      the page and all its tables, or the page and these
    python3 docs/plans/floppy-flipper/web/mkpage.py --check         is the checked-in page what this tree builds? (nothing written)

`make flipperpage` is the first. The page is CHECKED IN, so that it can be opened from a clone and published as it is; it is
rebuilt when a table, its model or its music changes, and by hand. index.html is the page: the shell, the sound's player, the model's engine (../sim/ffsim.js, its own bytes) and the
picker with a picture of each table. <id>.js is a table: its code and its data, loaded when it is chosen. README.md
says what a table is. Then:  node webcheck.js
"""
import html
import importlib.util
import json
import os
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pagelib import SIM, TOOLS, rd  # noqa: E402

TABLES = ["event-horizon", "640k", "escapement"]              # the picker's order; the first is what the page opens with
SITE = os.path.normpath(os.path.join(HERE, "../../../flipper-page"))
DONE = {}                                       # every file built, by name: --check compares and writes nothing
CHECK = "--check" in sys.argv[1:]


def table(i):
    spec = importlib.util.spec_from_file_location("data_" + i.replace("-", "_"), os.path.join(HERE, "tables", i, "data.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def write(name, s):
    DONE[name] = s.encode()
    if CHECK:
        return len(DONE[name])
    with open(os.path.join(SITE, name), "w", encoding="utf-8") as f:
        f.write(s)
    return len(s.encode())


def font():
    """The displays' letters as the game's module has them (tools/ffdmd.py): a character's rows, seven of five dots and five of
    three, for shell/board.js."""
    sys.path.insert(0, TOOLS)
    import ffdmd
    sys.path.remove(TOOLS)
    chars = [chr(c) for c in range(32, 91)]
    return json.dumps(dict(big={c: ffdmd.glyph(c) for c in chars}, small={c: [int(r, 2) for r in ffdmd.FONT3.get(c, ffdmd.FONT3[" "]).split("/")] for c in chars}), separators=(",", ":"))


def main():
    want = [a for a in sys.argv[1:] if a != "--check"] or TABLES
    assert set(want) <= set(TABLES), want
    if not CHECK:
        os.makedirs(SITE, exist_ok=True)
    cards = ""
    for i in TABLES:
        t = table(i)
        cards += '\n<a href="#%s"><img src="%s" alt="" width="44" height="44"><b>%s</b><span></span></a>' % (i, t.card(), html.escape(t.NAME))
        if i not in want:
            continue
        t0, path, mods = time.time(), list(sys.path), set(sys.modules)
        d = t.build()
        sys.path[:] = path
        for m in set(sys.modules) - mods:            # two tables' own modules may share a name
            if not (getattr(sys.modules[m], "__file__", None) or "/lib/python").count("/lib/python"):
                del sys.modules[m]
        code = "".join(rd(os.path.join(HERE, "tables", i, c)) for c in t.CODE)
        n = write(i + ".js", "/* %s for Floppy Flipper's page. Built by web/mkpage.py; do not edit. */\n%sFlip.data(%s, %s);\n" % (t.NAME, code, json.dumps(i), json.dumps(d, separators=(",", ":"))))
        big = sorted(((len(json.dumps(v)), k) for k, v in d.items()), reverse=True)[:6]
        print("%s.js: %d bytes, %d of them code; %s (%.0f s)" % (i, n, len(code.encode()), ", ".join("%s %d" % (k, v) for v, k in big), time.time() - t0))
    s, board = rd(HERE, "shell", "page.src.html"), rd(HERE, "shell", "board.js")
    assert board.count("/*FONT*/null") == 1
    for tag, body in (("<!--TABLES-->", cards + "\n"), ("/*FFSIM*/", rd(SIM, "ffsim.js")), ("/*SOUND*/", rd(HERE, "shell", "sound.js")), ("/*KIT*/", rd(HERE, "shell", "kit.js")), ("/*BOARD*/", board.replace("/*FONT*/null", font())), ("/*SHELL*/", rd(HERE, "shell", "shell.js"))):
        assert s.count(tag) == 1, tag
        assert tag[0] == "<" or "</script" not in body, tag
        s = s.replace(tag, body)
    print("index.html: %d bytes" % write("index.html", s))
    if CHECK:
        have = set(os.listdir(SITE)) if want == TABLES else set(DONE)
        old = [n for n in sorted(set(DONE) | have) if n not in DONE or not os.path.isfile(os.path.join(SITE, n)) or open(os.path.join(SITE, n), "rb").read() != DONE[n]]
        if old:
            sys.exit("docs/flipper-page/ is not what this tree builds: %s. `make flipperpage`, and commit it" % ", ".join(old))
        print("docs/flipper-page/ is what this tree builds")


if __name__ == "__main__":
    main()
