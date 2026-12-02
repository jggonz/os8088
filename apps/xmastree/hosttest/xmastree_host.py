#!/usr/bin/env python3
"""XMASTREE scene lane host harness (soak row `xmastreehost` / `xmastreefiles`).

Builds the PRODUCTION apps/xmastree/xt_scene.c, xt_undo.c, xt_codec.c and
xt_files.c under -DXT_HOST (16-bit word types) with the project's host flags
and sanitizers, runs the scene/history/codec harness and the A/B transport
fault harness, then breaks the production source in several places and
requires the harness to FAIL each time (a compile error does not count).

    python3 apps/xmastree/hosttest/xmastree_host.py            # everything
    python3 apps/xmastree/hosttest/xmastree_host.py scene      # scene/undo/codec only
    python3 apps/xmastree/hosttest/xmastree_host.py files      # transport faults only
    python3 apps/xmastree/hosttest/xmastree_host.py --no-mutations
"""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "apps/xmastree"
MODULES = ["xt_scene.h", "xt_scene.c", "xt_undo.c", "xt_codec.c", "xt_files.c"]
TESTS = {"scene": "xt_scene_test.c", "files": "xt_files_test.c"}
FLAGS = ["-std=c99", "-Wall", "-Wextra", "-Werror", "-O1", "-g", "-DXT_HOST",
         "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
PLAIN = ["-std=c99", "-Wall", "-Wextra", "-Werror", "-O2", "-DXT_HOST"]

# (module, exact text, replacement, which harness must notice, label)
MUTATIONS = [
    ("xt_codec.c", "return (XTInt)(XTWord)(a - b) > 0;", "return a > b;",
     "scene", "generation compare ignores the 65,536 wrap"),
    ("xt_codec.c", "    if (xt_rd16(b + ilen - 2) != xt_fletcher16(b, (XTWord)(ilen - 2))) return XT_E_SUM;\n", "",
     "scene", "scene image checksum not checked"),
    ("xt_codec.c", "            for (j = 0; j < i; j++) if (b[32 + 8 * j] == def) return XT_E_ITEM;", "            (void)j;",
     "scene", "a second unique item is accepted from disk"),
    ("xt_scene.c", "        if (best > XT_SNAP_RANGE) return XT_R_NOTREE;\n", "",
     "scene", "ornament snapped from beyond 12 px of foliage"),
    ("xt_scene.c", "else if ((xt_pfl & XT_DF_UNIQUE) && same) pre = XT_R_UNIQUE;", "else if (0 && same) pre = XT_R_UNIQUE;",
     "scene", "unique rule dropped"),
    ("xt_undo.c", "    xt_hn = xt_hc;                                  /* a new command drops the redo tail */\n", "",
     "scene", "a new command keeps the redo tail"),
    ("xt_undo.c", "if (xt_hrec(k)[0] == HK_SNAP) last = k;", "if (xt_hrec(k)[0] == HK_SNAP) last = XT_UNDO_MAX;",
     "scene", "an overwritten snapshot's history survives"),
    ("xt_undo.c", "    if (!xt_snap_canopy()) return 0;\n", "    xt_snap_canopy();\n",
     "scene", "remap keeps an ornament that found no foliage"),
    ("xt_codec.c", "    for (i = 0; i < 9; i++) xt_renumber((XTByte)i, 0);        /* dense, unique seq per rank (a file may carry ties) */\n", "",
     "scene", "a loaded file keeps tied seq values"),
    ("xt_scene.c", "if (d < bd) { bd = d; bi = (int)i; }", "if (d < bd + 100) { bd = d; bi = (int)i; }",
     "scene", "shelf snap reach ignored"),
    ("xt_files.c", "target = w < 0 ? 0 : 1 - w;", "target = w < 0 ? 0 : w;",
     "files", "save overwrites the newest generation"),
    ("xt_files.c",
     "                ok = !fe && got == len && xt_rd16(xt_scratch + 8) == gen &&\n"
     "                     xt_rd16(xt_scratch + len - 2) == sum &&\n"
     "                     xt_fletcher16(xt_scratch, (XTWord)(len - 2)) == sum;\n",
     "                ok = 1; (void)got; (void)gen; (void)sum;\n",
     "files", "read-back verification removed"),
    ("xt_files.c", "    r = xt_fenter();\n    if (r) return r;\n    op = xt_opbegin(4);", "    r = 0; xt_data_enter();\n    op = xt_opbegin(4);",
     "files", "save skips the program-disk check"),
    ("xt_files.c", "    if (xt_readonly) return XT_F_READONLY;\n", "",
     "files", "read-only instance still saves"),
    ("xt_files.c", "        if (xt_fst[ab] == XT_FS_IOERR) return xt_fhard;\n", "",
     "files", "an unreadable file is treated as absent"),
]


def build(tree: Path, test: str, exe: Path, flags=FLAGS) -> subprocess.CompletedProcess:
    cc = os.environ.get("CC", "cc")
    return subprocess.run([cc, *flags, str(tree / "hosttest" / test), "-o", str(exe)],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def run(exe: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ, ASAN_OPTIONS="detect_leaks=0")
    return subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)


def stage(work: Path, name: str) -> Path:
    tree = work / name
    (tree / "hosttest").mkdir(parents=True)
    for m in MODULES:
        shutil.copyfile(SRC / m, tree / m)
    for p in (SRC / "hosttest").iterdir():
        if p.suffix in (".c", ".h"):
            shutil.copyfile(p, tree / "hosttest" / p.name)
    return tree


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    which = [a for a in args if a in TESTS] or list(TESTS)
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="xmastree-host-") as tmp:
        work = Path(tmp)
        for key in which:
            for label, flags in (("sanitized", FLAGS), ("plain -O2", PLAIN)):
                res = build(SRC, TESTS[key], work / f"{key}-{len(label)}", flags)
                if res.returncode:
                    raise SystemExit(res.stdout + res.stderr)
                out = run(work / f"{key}-{len(label)}")
                if out.returncode:
                    raise SystemExit(f"{key} ({label}) FAILED\n{out.stdout}{out.stderr}")
                print(f"xmastree_host: {label}: {out.stdout.strip()}")
        if "--no-mutations" in sys.argv:
            print(f"xmastree_host: PASS ({time.monotonic() - started:.1f}s)")
            return
        for index, (module, needle, repl, key, label) in enumerate(MUTATIONS):
            if key not in which:
                continue
            tree = stage(work, f"mut{index}")
            path = tree / module
            text = path.read_text()
            assert text.count(needle) == 1, f"negative control anchor moved: {label}"
            path.write_text(text.replace(needle, repl))
            res = build(tree, TESTS[key], work / f"mut{index}.bin")
            assert res.returncode == 0, f"mutation does not compile ({label}):\n{res.stderr}"
            out = run(work / f"mut{index}.bin")
            assert out.returncode != 0, f"negative control NOT detected by {key}: {label}"
            print(f"xmastree_host: negative control detected ({key}): {label}")
    print(f"xmastree_host: PASS ({time.monotonic() - started:.1f}s)")


if __name__ == "__main__":
    main()
