#!/usr/bin/env python3
"""site/: the page that plays the surf designs' storyboards (index.html), and a script and a picture a table.
    python3 mkpage.py        after the painters' scripts have written out/<name>.json"""
import html
import json
import os
import re

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(HERE, *a)                                             # noqa: E731


def verdict():
    s = open(P("..", "..", "FLOPPY-FLIPPER-SURF.md")).read()
    s = s[s.index("## 10. "):]
    s = s[:s.index("\n## 11")]
    b = lambda t: re.sub(r"\*+(.+?)\*+", r"<b>\1</b>", html.escape(t.strip()))   # noqa: E731
    rows = [[b(c) for c in ln.strip("|").split("|")] for ln in s.splitlines() if ln.startswith("|") and "---" not in ln]
    out = "<div class=\"scroll\"><table><thead><tr>" + "".join("<th>%s</th>" % c.title().replace("The Back", "the Back") for c in rows[0])
    out += "</tr></thead><tbody>" + "".join("<tr><th>%s</th>%s</tr>" % (r[0], "".join("<td>%s</td>" % c for c in r[1:])) for r in rows[1:])
    out += "</tbody></table></div>"
    for para in re.split(r"\n\n+", s):
        if para and para[0] not in "|#" and not para.startswith("## "):
            out += "<p>%s</p>" % b(re.sub(r" \(section \d+\)", "", para.replace("\n", " ")))
    return out


def main():
    os.makedirs(P("site", "tables"), exist_ok=True)
    words = [w for w in json.load(open(P("words.json"))) if os.path.exists(P("out", w["id"] + ".json"))]
    for w in words:
        doc = open(P("out", w["id"] + ".json")).read()
        open(P("site", "tables", w["id"] + ".js"), "w").write("SURF.add(" + doc + ");\n")
        Image.open(P("out", w["id"] + "-thumb.png")).save(P("site", "tables", w["id"] + ".png"), optimize=True)
        print(w["id"], len(doc) // 1024, "KB")
    s = open(P("page.src.html")).read().replace("/*WORDS*/[]", json.dumps(words)).replace("<!--VERDICT-->", verdict())
    open(P("site", "index.html"), "w").write(s)


if __name__ == "__main__":
    main()
