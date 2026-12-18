#!/usr/bin/env python3
"""SPEC.md 110.18: Desk CD Sticky App composer & hit-test host gate (Unicorn).

    python3 tests/deskcddraw.py [-v]

Assembles apps/deskcd/deskcd.asm whole in a scratch directory, probes
dk_compose_slab, dk_draw_lcd, dk_draw_btn, dk_draw_vol, dk_hit, dk_vol_x,
and dk_seek_x under Unicorn 8086:
  1. Slab-cut equivalence: composing in arbitrary slab heights (7, 13, 21)
     produces byte-identical pixels to composing with DK_SLAB (38).
  2. Partial/column-clipped equivalence: the exact (x1, y1, x2, y2) damage
     rects emitted by dk_draw_lcd, dk_draw_btn(0..6), and dk_draw_vol
     compose byte-identical bytes across all 3 layouts (TALL, MID, COMPACT),
     1bpp & 4bpp, Full & Compact, Green & Amber LCD, all 6 dk_state values,
     CDS_IDLE/PLAYING/PAUSED, Repeat ON/OFF, volok 0/1, and pressed buttons.
  3. Change coverage: from a composed old face, a state change (seconds
     only, with and without the progress fill moving, a seek back, a track
     change, play/pause, volume, Repeat) goes through dk_snap + dk_refresh
     (or dk_draw_btn(B_REPEAT)); every rect it hands stik_redrawr, composed
     in the new state over the old face, must give the new state's full
     compose byte for byte - so the narrow MM:SS / bar / 'R' redraws miss
     no changed pixel.
  4. Hit-testing & coordinate mapping (dk_hit, dk_vol_x, dk_seek_x) across
     Full and Compact layouts.
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX,
        UC_X86_REG_SP, UC_X86_REG_CS, UC_X86_REG_DS,
        UC_X86_REG_ES, UC_X86_REG_SS, UC_X86_REG_IP,
    )
except ImportError:
    print("deskcddraw: cannot run - unicorn is not installed")
    sys.exit(2)

NASM = os.environ.get("NASM", "nasm").split()[0]
SEG = 0x1000
BASE = SEG << 4
KSEG = 0x0060
KBASE = KSEG << 4
STUB = 0xFF00

NAMES = [
    "dk_compose_slab", "dk_draw_lcd", "dk_draw_btn", "dk_draw_vol",
    "dk_hit", "dk_vol_x", "dk_seek_x", "dk_sizeup", "dk_snap", "dk_refresh",
    "dk_ltab", "dk_lp", "dk_ch", "dk_y0", "dk_y1", "dk_cx0", "dk_cx1",
    "dk_ps", "dk_np", "dk_gnd", "dk_gpar", "dk_band",
    "dk_state", "dk_play", "dk_first", "dk_last", "dk_sel",
    "dk_vol", "dk_volok", "dk_secs", "dk_tlen", "dk_press", "dk_win",
    "KAP", "DKP_FLAGS", "DKF_COMPACT", "DKF_REPEAT", "DKF_AMBER", "DKF_INIT",
    "DK_W", "DK_STRIDE", "DK_SLAB",
    "B_PREV", "B_PLAY", "B_STOP", "B_NEXT", "B_EJECT", "B_REPEAT", "B_OPEN",
    "DK_H_PROG", "DK_H_VOL", "DK_H_NONE",
    "CPS_NODRV", "CPS_NODISC", "CPS_DATA", "CPS_AUDIO", "CPS_NOAUD", "CPS_ERR",
    "CDS_IDLE", "CDS_PLAYING", "CDS_PAUSED",
    "stik_li", "stik_fx", "stik_cy", "stik_fl", "stik_redrawr", "stik_org", "W_FLAGS",
]


def assemble(tmp):
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "os88dkart.py"),
         "--out", os.path.join(tmp, "dkart.inc")],
        capture_output=True, text=True, cwd=ROOT,
    )
    if r.returncode:
        sys.exit("deskcddraw: os88dkart.py failed: " + r.stderr[-400:])
    src = open(os.path.join(ROOT, "apps", "deskcd", "deskcd.asm")).read()
    at = src.rindex("    align 16, db 0")
    probe = "\n    db 'T_DK_PROBE'\n" + "".join("    dw %s\n" % n for n in NAMES)
    path = os.path.join(tmp, "deskcd_probe.asm")
    open(path, "w").write(src[:at] + probe + src[at:])
    out = os.path.join(tmp, "deskcd_probe.bin")
    r = subprocess.run(
        [NASM, "-f", "bin", "-w+error", "-I", "apps/", "-I", "drivers/cdrom/",
         "-I", "apps/deskcd/", "-I", tmp + "/", "-o", out, path],
        capture_output=True, text=True, cwd=ROOT,
    )
    if r.returncode:
        sys.exit("deskcddraw: nasm failed:\n" + r.stderr)
    data = open(out, "rb").read()
    i = data.index(b"T_DK_PROBE") + len("T_DK_PROBE")
    vals = struct.unpack_from("<%dH" % len(NAMES), data, i)
    return data, dict(zip(NAMES, vals))


def new_uc(image, sym):
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    uc.mem_map(0, 0x30000)
    uc.mem_write(BASE, image)
    uc.mem_write(BASE + STUB, b"\xF4")
    uc.mem_write(BASE + sym["stik_org"], bytes([
        0xA1, sym["stik_fx"] & 0xFF, sym["stik_fx"] >> 8,
        0x8B, 0x16, sym["stik_cy"] & 0xFF, sym["stik_cy"] >> 8,
        0xC3,
    ]))
    uc.mem_write(BASE + sym["stik_redrawr"], b"\xF4")
    win_off = 0x0200
    uc.mem_write(KBASE + win_off + sym["W_FLAGS"], struct.pack("<H", 2))
    uc.mem_write(BASE + sym["dk_win"], struct.pack("<H", win_off))
    uc.reg_write(UC_X86_REG_CS, SEG)
    uc.reg_write(UC_X86_REG_DS, SEG)
    uc.reg_write(UC_X86_REG_ES, SEG)
    uc.reg_write(UC_X86_REG_SS, SEG)
    return uc


def call_near(uc, addr, regs=None):
    for r, v in (regs or {}).items():
        uc.reg_write(r, v)
    sp = 0xFC00
    uc.mem_write(BASE + sp, struct.pack("<H", STUB))
    uc.reg_write(UC_X86_REG_SP, sp)
    uc.reg_write(UC_X86_REG_CS, SEG)
    uc.reg_write(UC_X86_REG_DS, SEG)
    uc.reg_write(UC_X86_REG_ES, KSEG)
    uc.emu_start(BASE + addr, BASE + STUB, count=2000000)
    ip = uc.reg_read(UC_X86_REG_IP)
    assert ip == STUB, f"call_near(0x{addr:x}) stopped at 0x{ip:x} instead of STUB"


def setup_state(uc, sym, li, np, compact, state, play, repeat, amber,
                vol=78, volok=1, press=0xFF, secs=138, tlen=240):
    uc.mem_write(BASE + sym["stik_li"], bytes([li]))
    flags = sym["DKF_INIT"]
    if compact:
        flags |= sym["DKF_COMPACT"]
    if repeat:
        flags |= sym["DKF_REPEAT"]
    if amber:
        flags |= sym["DKF_AMBER"]
    pay = bytearray(16)
    pay[0] = flags
    pay[1] = vol
    uc.mem_write(BASE + sym["KAP"], bytes(pay))
    uc.mem_write(BASE + sym["dk_np"], bytes([np]))
    uc.mem_write(BASE + sym["dk_state"], bytes([state]))
    uc.mem_write(BASE + sym["dk_play"], bytes([play]))
    uc.mem_write(BASE + sym["dk_first"], bytes([1]))
    uc.mem_write(BASE + sym["dk_last"], bytes([12]))
    uc.mem_write(BASE + sym["dk_sel"], bytes([4]))
    uc.mem_write(BASE + sym["dk_vol"], bytes([vol]))
    uc.mem_write(BASE + sym["dk_volok"], bytes([volok]))
    uc.mem_write(BASE + sym["dk_secs"], struct.pack("<H", secs))
    uc.mem_write(BASE + sym["dk_tlen"], struct.pack("<H", tlen))
    uc.mem_write(BASE + sym["dk_press"], bytes([press]))
    uc.mem_write(BASE + sym["dk_gnd"], b"\xAA\x55" * 4)
    uc.mem_write(BASE + sym["dk_gpar"], b"\x00")
    uc.mem_write(BASE + sym["stik_fx"], struct.pack("<H", 160))
    uc.mem_write(BASE + sym["stik_cy"], struct.pack("<H", 40))
    uc.mem_write(BASE + sym["stik_fl"], b"\x00")
    call_near(uc, sym["dk_sizeup"])
    return struct.unpack("<H", uc.mem_read(BASE + sym["dk_ch"], 2))[0]


def compose_canvas(uc, sym, ch, slab_h, x0=0, x1=175, r0=0, r1=None):
    if r1 is None:
        r1 = ch - 1
    np = uc.mem_read(BASE + sym["dk_np"], 1)[0]
    stride = sym["DK_STRIDE"]
    cx0 = x0 & ~7
    cx1 = min(sym["DK_W"] - 1, x1 | 7)
    b0 = cx0 >> 3
    b1 = cx1 >> 3
    uc.mem_write(BASE + sym["dk_cx0"], struct.pack("<H", cx0))
    uc.mem_write(BASE + sym["dk_cx1"], struct.pack("<H", cx1))
    canvas = [[bytearray(stride) for _ in range(ch)] for _ in range(np)]
    y = r0
    while y <= r1:
        sh = min(slab_h, r1 - y + 1)
        y1 = y + sh - 1
        ps = sh * stride
        uc.mem_write(BASE + sym["dk_y0"], struct.pack("<H", y))
        uc.mem_write(BASE + sym["dk_y1"], struct.pack("<H", y1))
        uc.mem_write(BASE + sym["dk_ps"], struct.pack("<H", ps))
        call_near(uc, sym["dk_compose_slab"])
        band = bytes(uc.mem_read(BASE + sym["dk_band"], ps * np))
        for p in range(np):
            for dy in range(sh):
                off = p * ps + dy * stride
                canvas[p][y + dy][b0:b1 + 1] = band[off + b0:off + b1 + 1]
        y += sh
    return canvas, (b0, b1, r0, r1)


def probe_redraw_rect(uc, sym, proc, arg_al):
    uc.reg_write(UC_X86_REG_AX, arg_al)
    sp = 0xFC00
    uc.mem_write(BASE + sp, struct.pack("<H", STUB))
    uc.reg_write(UC_X86_REG_SP, sp)
    uc.reg_write(UC_X86_REG_CS, SEG)
    uc.reg_write(UC_X86_REG_DS, SEG)
    uc.emu_start(BASE + sym[proc], BASE + sym["stik_redrawr"], count=50000)
    if uc.reg_read(UC_X86_REG_IP) != sym["stik_redrawr"]:
        return None
    ax = uc.reg_read(UC_X86_REG_AX)
    bx = uc.reg_read(UC_X86_REG_BX)
    cx = uc.reg_read(UC_X86_REG_CX)
    dx = uc.reg_read(UC_X86_REG_DX)
    fx = struct.unpack("<H", uc.mem_read(BASE + sym["stik_fx"], 2))[0]
    cy = struct.unpack("<H", uc.mem_read(BASE + sym["stik_cy"], 2))[0]
    return (ax - fx, bx - cy, cx - fx, dx - cy)


def collect_redraws(uc, sym, proc, regs=None):
    """Run proc to its return with stik_redrawr a plain ret; return every
    card-relative rect it was handed."""
    rects = []
    fx = struct.unpack("<H", uc.mem_read(BASE + sym["stik_fx"], 2))[0]
    cy = struct.unpack("<H", uc.mem_read(BASE + sym["stik_cy"], 2))[0]

    def hook(u, addr, size, _):
        rects.append((u.reg_read(UC_X86_REG_AX) - fx, u.reg_read(UC_X86_REG_BX) - cy,
                      u.reg_read(UC_X86_REG_CX) - fx, u.reg_read(UC_X86_REG_DX) - cy))

    at = BASE + sym["stik_redrawr"]
    uc.mem_write(at, b"\xC3")
    h = uc.hook_add(UC_HOOK_CODE, hook, begin=at, end=at)
    try:
        call_near(uc, sym[proc], regs)
    finally:
        uc.hook_del(h)
        uc.mem_write(at, b"\xF4")
    return rects


def poke(uc, sym, name, val, size=1):
    uc.mem_write(BASE + sym[name], struct.pack("<B" if size == 1 else "<H", val))


def check_change(uc, sym, ch, np, s, what, mutate, proc="dk_refresh", regs=None):
    """Compose the old face, mutate, run proc, patch its rects, compare."""
    old, _ = compose_canvas(uc, sym, ch, slab_h=sym["DK_SLAB"])
    call_near(uc, sym["dk_snap"])
    mutate()
    rects = collect_redraws(uc, sym, proc, regs)
    new, _ = compose_canvas(uc, sym, ch, slab_h=sym["DK_SLAB"])
    for x0, y0, x1, y1 in rects:
        assert 0 <= x0 <= x1 < sym["DK_W"] and 0 <= y0 <= y1 < ch, (
            f"{what} state={s}: bad redraw rect {(x0, y0, x1, y1)}")
        part, (b0, b1, r0, r1) = compose_canvas(
            uc, sym, ch, slab_h=sym["DK_SLAB"], x0=x0, x1=x1, r0=y0, r1=y1)
        for p in range(np):
            for y in range(r0, r1 + 1):
                old[p][y][b0:b1 + 1] = part[p][y][b0:b1 + 1]
    for p in range(np):
        for y in range(ch):
            assert old[p][y] == new[p][y], (
                f"{what} state={s} rects={rects} p={p} y={y}: patched "
                f"{bytes(old[p][y]).hex()} != full {bytes(new[p][y]).hex()}")
    return rects


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.parse_args()

    tmp = tempfile.mkdtemp(prefix="deskcddraw.")
    try:
        image, sym = assemble(tmp)
        uc = new_uc(image, sym)

        states = []
        for li in (0, 1, 2):
            for np in (1, 4):
                for compact in ((True,) if li == 2 else (False, True)):
                    for st in (sym["CPS_NODRV"], sym["CPS_NODISC"],
                               sym["CPS_DATA"], sym["CPS_NOAUD"], sym["CPS_ERR"]):
                        states.append((li, np, compact, st, sym["CDS_IDLE"], False, False, 78, 0, 0xFF))
                    for play in (sym["CDS_IDLE"], sym["CDS_PLAYING"], sym["CDS_PAUSED"]):
                        for rep in (False, True):
                            amber = (np == 4 and play == sym["CDS_PLAYING"])
                            states.append((li, np, compact, sym["CPS_AUDIO"], play, rep, amber, 78, 1,
                                           sym["B_PLAY"] if play == sym["CDS_PLAYING"] else 0xFF))
                            states.append((li, np, compact, sym["CPS_AUDIO"], play, rep, False, 0, 0, 0xFF))

        checks = 0
        for s in states:
            li, np, compact, state, play, rep, amber, vol, volok, press = s
            ch = setup_state(uc, sym, li, np, compact, state, play, rep, amber,
                             vol=vol, volok=volok, press=press)
            ref, _ = compose_canvas(uc, sym, ch, slab_h=sym["DK_SLAB"])
            for sh in (7, 13, 21):
                alt, _ = compose_canvas(uc, sym, ch, slab_h=sh)
                assert alt == ref, f"slab={sh} mismatch for state {s}"
                checks += 1

            partials = [("dk_draw_lcd", 0)]
            for b in range(5):
                partials.append(("dk_draw_btn", b))
            if compact or li == 2:
                partials += [("dk_draw_btn", sym["B_REPEAT"]),
                             ("dk_draw_btn", sym["B_OPEN"])]
            else:
                partials.append(("dk_draw_vol", 0))
            for proc, arg in partials:
                rect = probe_redraw_rect(uc, sym, proc, arg)
                assert rect is not None, f"{proc}({arg}) did not call stik_redrawr on {s}"
                x0, y0, x1, y1 = rect
                part, (b0, b1, r0, r1) = compose_canvas(
                    uc, sym, ch, slab_h=sym["DK_SLAB"], x0=x0, x1=x1, r0=y0, r1=y1
                )
                for p in range(np):
                    for y in range(r0, r1 + 1):
                        got_sl = part[p][y][b0:b1 + 1]
                        ref_sl = ref[p][y][b0:b1 + 1]
                        assert got_sl == ref_sl, (
                            f"{proc}({arg}) state={s} p={p} y={y} bytes {b0}..{b1}: "
                            f"got {got_sl.hex()} != ref {ref_sl.hex()}"
                        )
                checks += 1

        # Change coverage: dk_refresh's narrow rects cover every changed pixel
        A, PL, PA = sym["CPS_AUDIO"], sym["CDS_PLAYING"], sym["CDS_PAUSED"]
        for li in (0, 1, 2):
            for np in (1, 4):
                for compact in ((True,) if li == 2 else (False, True)):
                    for amber in ((False, True) if np == 4 else (False,)):
                        s = (li, np, compact, amber)

                        def fresh(secs=138, play=PL, rep=False):
                            return setup_state(uc, sym, li, np, compact, A, play, rep,
                                               amber, secs=secs, tlen=240)
                        cases = (
                            ("secs+1 bar still", 138, lambda: poke(uc, sym, "dk_secs", 139, 2), 1),
                            ("secs+1 bar moves", 139, lambda: poke(uc, sym, "dk_secs", 140, 2), 2),
                            ("seek forward", 138, lambda: poke(uc, sym, "dk_secs", 200, 2), 2),
                            ("seek back", 200, lambda: poke(uc, sym, "dk_secs", 20, 2), 2),
                            ("to zero", 1, lambda: poke(uc, sym, "dk_secs", 0, 2), 1),
                            ("track", 138, lambda: (poke(uc, sym, "dk_sel", 5),
                                                    poke(uc, sym, "dk_secs", 0, 2)), 1),
                            ("pause", 138, lambda: poke(uc, sym, "dk_play", PA), 3),
                            ("volume", 138, lambda: poke(uc, sym, "dk_vol", 40), None),
                        )
                        for what, secs, mut, want_n in cases:
                            ch = fresh(secs)
                            rects = check_change(uc, sym, ch, np, s, what, mut)
                            if compact or li == 2:
                                if what.startswith("secs") or what in ("seek forward",
                                                                       "seek back", "to zero"):
                                    want_n = 1          # Compact has no bar
                                if what == "volume":
                                    want_n = 0          # no Compact slider
                            elif what == "volume":
                                want_n = 1
                            assert len(rects) == want_n, (
                                f"{what} {s}: {len(rects)} redraws, want {want_n}: {rects}")
                            if what.startswith("secs") or what == "to zero":
                                w = (rects[0][2] | 7) - (rects[0][0] & ~7) + 1
                                assert w <= 40, f"{what} {s}: MM:SS rect {rects[0]} too wide"
                            checks += 1
                        for rep in (False, True):
                            ch = fresh(rep=rep)
                            flip = lambda: uc.mem_write(
                                BASE + sym["KAP"] + sym["DKP_FLAGS"],
                                bytes([uc.mem_read(BASE + sym["KAP"] + sym["DKP_FLAGS"], 1)[0]
                                       ^ sym["DKF_REPEAT"]]))
                            rects = check_change(uc, sym, ch, np, s, "repeat", flip,
                                                 proc="dk_draw_btn",
                                                 regs={UC_X86_REG_AX: sym["B_REPEAT"]})
                            assert len(rects) == 1, f"repeat {s}: {rects}"
                            if not (compact or li == 2):
                                assert rects[0][0] >= 72 and rects[0][2] <= 87, (
                                    f"repeat {s}: Full redraw {rects[0]} wider than the R cell")
                            checks += 1

        # Hit-testing & coordinate mapping (Full TALL)
        setup_state(uc, sym, 0, 4, False, sym["CPS_AUDIO"], sym["CDS_PLAYING"], False, False)
        for cx, dx, want in ((80, 31, sym["DK_H_PROG"]), (20, 60, sym["B_PREV"]),
                             (55, 60, sym["B_PLAY"]), (88, 60, sym["B_STOP"]),
                             (120, 60, sym["B_NEXT"]), (154, 60, sym["B_EJECT"]),
                             (84, 87, sym["DK_H_VOL"]), (2, 2, sym["DK_H_NONE"])):
            call_near(uc, sym["dk_hit"], {UC_X86_REG_CX: cx, UC_X86_REG_DX: dx})
            got = uc.reg_read(UC_X86_REG_AX) & 0xFF
            assert got == want, f"dk_hit({cx},{dx}) full got {got}, want {want}"

        for cx, want in ((0, 0), (34, 0), (84, 50), (134, 100), (170, 100)):
            call_near(uc, sym["dk_vol_x"], {UC_X86_REG_CX: cx})
            got = uc.reg_read(UC_X86_REG_AX) & 0xFF
            assert got == want, f"dk_vol_x({cx}) got {got}, want {want}"

        for cx, want in ((13, 0), (88, 120), (162, 238)):
            call_near(uc, sym["dk_seek_x"], {UC_X86_REG_CX: cx})
            got = uc.reg_read(UC_X86_REG_CX)
            assert got == want, f"dk_seek_x({cx}) got {got}, want {want}"

        # Hit-testing (Compact CGA)
        setup_state(uc, sym, 2, 1, True, sym["CPS_AUDIO"], sym["CDS_IDLE"], True, False)
        for cx, dx, want in ((135, 13, sym["B_REPEAT"]), (159, 13, sym["B_OPEN"]),
                             (20, 35, sym["B_PREV"]), (55, 35, sym["B_PLAY"]),
                             (154, 35, sym["B_EJECT"]), (40, 13, sym["DK_H_NONE"])):
            call_near(uc, sym["dk_hit"], {UC_X86_REG_CX: cx, UC_X86_REG_DX: dx})
            got = uc.reg_read(UC_X86_REG_AX) & 0xFF
            assert got == want, f"dk_hit({cx},{dx}) compact got {got}, want {want}"

        print("deskcddraw: PASS (%d states x slab/partial checks)" % checks)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
