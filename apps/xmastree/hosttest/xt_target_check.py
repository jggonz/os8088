#!/usr/bin/env python3
"""Real-toolchain check of the scene lane: smlrcc -tiny -S, the cc8086 gate
(address of an automatic, struct copies, long, frames >= 96), nasm under
cpu 8086, then the overlay cut and a size table. Not a shipped package.

    python3 apps/xmastree/hosttest/xt_target_check.py [--flat] [-n 25]

Needs build/cc (tools/setup-cc.sh). --flat builds without XT_SCENE_OVL, i.e.
every function resident, and prints the per-function and per-module sizes. Writes build/xtcheck/ only."""
from pathlib import Path
import collections
import functools
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "build/xtcheck"
SC = ROOT / "build/cc/SmallerC"
MODULES = ["xt_scene.c", "xt_undo.c", "xt_codec.c", "xt_files.c"]


def run(cmd, **kw):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=ROOT, **kw)
    if r.returncode:
        raise SystemExit(f"FAILED: {' '.join(map(str, cmd))}\n{r.stdout}")
    return r.stdout


def main():
    flat = "--flat" in sys.argv
    top = int(sys.argv[sys.argv.index("-n") + 1]) if "-n" in sys.argv else 25
    OUT.mkdir(parents=True, exist_ok=True)
    src = (ROOT / "apps/xmastree/hosttest/xt_target_check.c").read_text()
    if flat:
        src = src.replace("#define XT_SCENE_OVL\n", "")
    unit = ROOT / "apps/xmastree/hosttest/.xt_target_unit.c"
    unit.write_text(src)
    try:
        env_path = f"{SC}:{__import__('os').environ['PATH']}"
        subprocess.run([str(SC / "smlrcc"), "-tiny", "-S", "-SI", str(SC / "v0100/include"), "-I", str(SC / "v0100/include"),
                        "-I", str(ROOT / "apps/cc"), str(unit), "-o", str(OUT / "x.raw.asm")], check=True,
                       env=dict(__import__("os").environ, PATH=env_path), cwd=ROOT)
    finally:
        unit.unlink()
    gate = run(["python3", "tools/cc8086.py", OUT / "x.raw.asm", "-o", OUT / "x.gen.asm", "--max-frame", "96"])
    print("\n".join(l for l in gate.splitlines() if "frame _" not in l and "peephole" not in l))
    shim = ("%define CC_PKG_NAME 'XTCHECK'\n" + ("" if flat else "%define CC_HAS_OVL\n") +
            '%include "cc/crt0.asm"\n%include "x.gen.asm"\n    CC_IMAGE_END\n')
    (OUT / "x.asm").write_text(shim)
    run(["nasm", "-f", "bin", "-w+error", "-I", "apps/", "-I", OUT, "-l", OUT / "x.lst", "-o", OUT / "x.bin", OUT / "x.asm"])
    if flat:
        img = (OUT / "x.bin").stat().st_size
    else:
        print(run(["python3", "tools/os88ovl.py", OUT / "x.bin", "-o", OUT / "X.OVL", "--trim", OUT / "x.trim.bin"]).strip())
        img = (OUT / "x.trim.bin").stat().st_size
    pkg = run(["python3", "tools/os88pkg.py", OUT / ("x.bin" if flat else "x.trim.bin"), "-o", OUT / "x.o88"]).strip()
    print(pkg)
    print(f"image {img} bytes (of which about 250 are the runtime and the hook stubs of this check)")
    # per-function sizes from the listing, by module
    frame = {m.group(1): int(m.group(2)) for m in re.finditer(r"frame (_\w+)\s+(\d+)", gate)}
    pending, labels = [], []
    for ln in (OUT / "x.lst").read_text().split("\n"):
        m = re.match(r"\s*\d+\s+([0-9A-F]{8})\s+[0-9A-F]+\s", ln)
        if m:
            for p in pending:
                labels.append((int(m.group(1), 16), p))
            pending = []
            continue
        m = re.match(r"\s*\d+\s+(?:<\d>\s*)?([A-Za-z_.@][\w.@$#~?]*):\s*$", ln)
        if m:
            pending.append(m.group(1))
    labels = sorted(l for l in labels if l[1] in frame)
    size = {n: (labels[i + 1][0] - o if i + 1 < len(labels) else 0) for i, (o, n) in enumerate(labels)}
    owner = {}
    for mod in MODULES:
        for m in re.finditer(r"^(?:static )?(?:const )?[A-Za-z][\w \*]*?\b(xt_\w+)\(", (ROOT / "apps/xmastree" / mod).read_text(), re.M):
            owner.setdefault(m.group(1), mod)
    tot = collections.Counter()
    rows = []
    for n, s in size.items():
        base = re.sub(r"^_(ovl_)?", "", n)
        mod = owner.get(base, "stub")
        tot[(mod, "ovl" if n.startswith("_ovl_") else "res")] += s
        rows.append((s, n, mod))
    if flat:      # label distances are only meaningful inside one section: the overlay build reports exact totals above
        for s, n, mod in sorted(rows, reverse=True)[:top]:
            print(f"{s:6d} {n:30s} {mod:11s} frame {frame[n]}")
        for mod in MODULES:
            print(f"{mod:12s} {tot[(mod, 'res')]:6d} bytes")
    # deepest static call chain (frame + 4 per near call, +4 more into the overlay)
    calls, cur = {}, None
    canon = lambda n: n if n in frame else ("_ovl" + n if "_ovl" + n in frame else n)
    for l in (OUT / "x.gen.asm").read_text().split("\n"):
        m = re.match(r"^(_\w+):", l)
        if m and m.group(1) in frame:
            cur = m.group(1); calls[cur] = set(); continue
        m = re.match(r"\s*call\s+(_\w+)", l)
        if m and cur:
            calls[cur].add(canon(m.group(1)))

    @functools.lru_cache(None)
    def depth(f):
        if f not in frame:
            return 0, (f,)
        best = (0, ())
        for c in calls.get(f, ()):
            if c != f:
                d, p = depth(c)
                if d > best[0] or not best[1]:
                    best = (d, p)
        return frame[f] + 4 + (4 if f.startswith("_ovl_") else 0) + best[0], (f,) + best[1]
    d, p = max((depth(f) for f in frame), key=lambda x: x[0])
    print(f"deepest chain {d} bytes: " + " > ".join(re.sub(r"^_(ovl_)?xt_", lambda m: "O:" if m.group(1) else "", x) for x in p))
    bss = int(re.search(r"bss=(\d+)", pkg).group(1))
    print(f"bss {bss} bytes")


if __name__ == "__main__":
    main()
