"""What the game draws on a display round its scores (FLIPPER-SPEC 95), for webcheck.js to hold shell/board.js to.

    python3 boardref.py LINES.JSON OUT.JSON

LINES is a list of [big, a, b, top]: the big line (or null, with `top` in small letters there) and the two lines under the rule.
OUT is each one's 64 x 24 levels as a string of figures. The drawing is canvas() of tests/flipper/ffhs.py, which holds the
game's own display to it on every card: its text is taken from there, since that file wants a built tree and an emulator.
"""
import ast
import json
import re
import sys

from pagelib import ROOT, TOOLS, rd

sys.dont_write_bytecode = True
sys.path.insert(0, TOOLS)
import ffdmd  # noqa: E402

abi = rd(ROOT, "apps", "flipper", "ffabi.inc")
A = {n: int(re.search(r"^%s\s+equ\s+(\d+)" % n, abi, re.M).group(1)) for n in ("FFW_COLS", "FFW_LINE", "FFW_BAR")}
src = rd(ROOT, "tests", "flipper", "ffhs.py")
fns = [f for f in ast.parse(src).body if isinstance(f, ast.FunctionDef) and f.name == "canvas"]
assert len(fns) == 1, "ffhs.py has no canvas() now"
env = dict(ffdmd=ffdmd, A=A, W=A["FFW_COLS"], L=A["FFW_LINE"])
exec(compile(ast.Module(fns, []), "ffhs.py", "exec"), env)
with open(sys.argv[1]) as f:
    lines = json.load(f)
with open(sys.argv[2], "w") as f:
    json.dump(["".join(map(str, ffdmd.unpack(env["canvas"](big or "", a, b, top)))) for big, a, b, top in lines], f)
