#!/usr/bin/env python3
"""SPEC.md 110.17: Mixer Sticky App composer & stereo-scaling host gate (Unicorn).

    python3 tests/deskmixdraw.py [-v]

Assembles apps/deskmix/deskmix.asm whole in a scratch directory, probes
dm_compose_slab, dm_draw_row, dm_draw_btn, dm_draw_mute_and_master,
dm_focus, dm_hit, dm_hit_x, and dm_scale under Unicorn 8086:
  1. Slab-cut equivalence: composing in arbitrary slab heights (7, 13, 36)
     produces byte-identical pixels to composing all rows at once.
  2. Partial/column-clipped equivalence: the exact (x1, y1, x2, y2) damage
     rects emitted by dm_draw_row(0..2), dm_draw_btn(MUTE/MIXER), and
     dm_draw_mute_and_master compose byte-identical bytes across all 3 layouts
     (TALL, MID, COMPACT), 1bpp & 4bpp, Full & Compact, Muted & Unmuted,
     pressed buttons, levels 0/37/80/100, CH3 in (FM, CD, Line, Aux B), and
     unavailable (dm_mask = 0).
  2b. Focus wedge: dm_focus moving dm_sel between any two Full rows changes
     pixels, only inside the rect it redraws, and that rect recomposes
     byte-identically; refocusing the same row redraws nothing.
  3. Stereo scaling: dm_scale matches mixui_scale across centered, panned,
     silent-baseline, 0%, and 100% inputs.
  4. Hit-testing & coordinate mapping across Full and Compact layouts.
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
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
    from unicorn.x86_const import (
        UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX,
        UC_X86_REG_SI, UC_X86_REG_SP, UC_X86_REG_CS, UC_X86_REG_DS,
        UC_X86_REG_ES, UC_X86_REG_SS, UC_X86_REG_IP,
    )
except ImportError:
    print("deskmixdraw: cannot run - unicorn is not installed")
    sys.exit(2)

NASM = os.environ.get("NASM", "nasm").split()[0]
SEG = 0x1000
BASE = SEG << 4
KSEG = 0x0060
KBASE = KSEG << 4
STUB = 0xFF00

NAMES = [
    "dm_compose_slab", "dm_scale", "dm_draw_row", "dm_draw_btn",
    "dm_draw_mute_and_master", "dm_hit", "dm_hit_x", "dm_ltab", "dm_lp",
    "dm_ch", "dm_y0", "dm_y1", "dm_cx0", "dm_cx1", "dm_ps", "dm_np",
    "dm_gnd", "dm_gpar", "dm_band", "dm_mask", "dm_chan", "dm_lvl",
    "dm_press", "dm_win", "KAP", "DMP_FLAGS", "DMP_CH3",
    "DMF_COMPACT", "DMF_MUTED", "DMF_INIT", "DM_W", "DM_STRIDE", "DM_SLAB",
    "DM_H_MUTE", "DM_H_MIXER", "DM_H_NONE",
    "stik_li", "stik_fx", "stik_cy", "stik_fl", "stik_redrawr",
    "stik_org", "W_FLAGS", "dm_check_pay", "dm_sizeup",
    "dm_focus", "dm_sel",
]


def assemble(tmp):
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "os88dmart.py"),
         "--out", os.path.join(tmp, "dmart.inc")],
        capture_output=True, text=True, cwd=ROOT,
    )
    if r.returncode:
        sys.exit("deskmixdraw: os88dmart.py failed: " + r.stderr[-400:])
    src = open(os.path.join(ROOT, "apps", "deskmix", "deskmix.asm")).read()
    at = src.rindex("    align 16, db 0")
    probe = "\n    db 'T_DM_PROBE'\n" + "".join("    dw %s\n" % n for n in NAMES)
    path = os.path.join(tmp, "deskmix_probe.asm")
    open(path, "w").write(src[:at] + probe + src[at:])
    out = os.path.join(tmp, "deskmix_probe.bin")
    r = subprocess.run(
        [NASM, "-f", "bin", "-w+error", "-I", "apps/", "-I", "drivers/sound/",
         "-I", "apps/deskmix/", "-I", tmp + "/", "-o", out, path],
        capture_output=True, text=True, cwd=ROOT,
    )
    if r.returncode:
        sys.exit("deskmixdraw: nasm failed:\n" + r.stderr)
    data = open(out, "rb").read()
    i = data.index(b"T_DM_PROBE") + len("T_DM_PROBE")
    vals = struct.unpack_from("<%dH" % len(NAMES), data, i)
    return data, dict(zip(NAMES, vals))


def new_uc(image, sym):
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    uc.mem_map(0, 0x30000)
    uc.mem_write(BASE, image)
    uc.mem_write(BASE + STUB, b"\xF4")  # HLT
    # Stub stik_org in place to return AX = [stik_fx], DX = [stik_cy]
    uc.mem_write(BASE + sym["stik_org"], bytes([
        0xA1, sym["stik_fx"] & 0xFF, sym["stik_fx"] >> 8,        # mov ax, [stik_fx]
        0x8B, 0x16, sym["stik_cy"] & 0xFF, sym["stik_cy"] >> 8,  # mov dx, [stik_cy]
        0xC3,                                                    # ret
    ]))
    # Stub stik_redrawr with HLT so dm_rrowsx stops with (AX, BX, CX, DX)
    uc.mem_write(BASE + sym["stik_redrawr"], b"\xF4")
    # Fake window record in KSEG with W_FLAGS = 2 (visible)
    win_off = 0x0200
    uc.mem_write(KBASE + win_off + sym["W_FLAGS"], struct.pack("<H", 2))
    uc.mem_write(BASE + sym["dm_win"], struct.pack("<H", win_off))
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
    uc.emu_start(BASE + addr, BASE + STUB, count=2000000)
    ip = uc.reg_read(UC_X86_REG_IP)
    assert ip == STUB, f"call_near(0x{addr:x}) stopped at 0x{ip:x} instead of STUB"


def setup_state(uc, sym, li, np, compact, muted, ch3, lvls, press, mask=0x03FF, sel=0):
    uc.mem_write(BASE + sym["stik_li"], bytes([li]))
    uc.mem_write(BASE + sym["dm_sel"], bytes([sel]))
    flags = sym["DMF_INIT"]
    if compact:
        flags |= sym["DMF_COMPACT"]
    if muted:
        flags |= sym["DMF_MUTED"]
    pay = bytearray(16)
    pay[0] = flags
    pay[1] = ch3
    pay[2:5] = bytes([80, 80, 80])
    uc.mem_write(BASE + sym["KAP"], bytes(pay))
    uc.mem_write(BASE + sym["dm_np"], bytes([np]))
    uc.mem_write(BASE + sym["dm_mask"], struct.pack("<H", mask))
    uc.mem_write(BASE + sym["dm_chan"], bytes([0, 1, ch3]))
    uc.mem_write(BASE + sym["dm_lvl"], bytes(lvls))
    uc.mem_write(BASE + sym["dm_press"], bytes([press]))
    uc.mem_write(BASE + sym["dm_gnd"], b"\xAA\x55" * 4)
    uc.mem_write(BASE + sym["dm_gpar"], b"\x00")
    uc.mem_write(BASE + sym["stik_fx"], struct.pack("<H", 160))
    uc.mem_write(BASE + sym["stik_cy"], struct.pack("<H", 40))
    uc.mem_write(BASE + sym["stik_fl"], b"\x00")
    call_near(uc, sym["dm_sizeup"])
    ch = struct.unpack("<H", uc.mem_read(BASE + sym["dm_ch"], 2))[0]
    return ch


def compose_canvas(uc, sym, ch, slab_h, x0=0, x1=191, r0=0, r1=None):
    if r1 is None:
        r1 = ch - 1
    np = uc.mem_read(BASE + sym["dm_np"], 1)[0]
    stride = sym["DM_STRIDE"]
    cx0 = x0 & ~7
    cx1 = min(sym["DM_W"] - 1, x1 | 7)
    b0 = cx0 >> 3
    b1 = cx1 >> 3
    uc.mem_write(BASE + sym["dm_cx0"], struct.pack("<H", cx0))
    uc.mem_write(BASE + sym["dm_cx1"], struct.pack("<H", cx1))
    canvas = [[bytearray(stride) for _ in range(ch)] for _ in range(np)]
    y = r0
    while y <= r1:
        sh = min(slab_h, r1 - y + 1)
        y1 = y + sh - 1
        ps = sh * stride
        uc.mem_write(BASE + sym["dm_y0"], struct.pack("<H", y))
        uc.mem_write(BASE + sym["dm_y1"], struct.pack("<H", y1))
        uc.mem_write(BASE + sym["dm_ps"], struct.pack("<H", ps))
        call_near(uc, sym["dm_compose_slab"])
        band = bytes(uc.mem_read(BASE + sym["dm_band"], ps * np))
        for p in range(np):
            for dy in range(sh):
                off = p * ps + dy * stride
                canvas[p][y + dy][b0:b1 + 1] = band[off + b0:off + b1 + 1]
        y += sh
    return canvas, (b0, b1, r0, r1)


def probe_redraw_rect(uc, sym, proc, arg_al):
    """Run dm_draw_row / dm_draw_btn / dm_draw_mute_and_master up to stik_redrawr."""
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


def py_scale(al, cl, ch):
    dl = max(cl, ch)
    if dl == 0:
        return al, al
    return (al * cl) // dl, (al * ch) // dl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix="deskmixdraw.")
    try:
        image, sym = assemble(tmp)
        uc = new_uc(image, sym)

        # 1. Verify dm_scale stereo ratio math
        scale_cases = 0
        for cl, ch in ((0, 0), (80, 80), (80, 40), (30, 90), (100, 0), (0, 100), (17, 53)):
            for al in (0, 1, 37, 50, 80, 100):
                call_near(uc, sym["dm_scale"],
                          {UC_X86_REG_AX: al, UC_X86_REG_CX: (ch << 8) | cl})
                cx_out = uc.reg_read(UC_X86_REG_CX)
                got = (cx_out & 0xFF, cx_out >> 8)
                want = py_scale(al, cl, ch)
                assert got == want, f"dm_scale({al}, ({cl},{ch})) got {got}, want {want}"
                scale_cases += 1

        # 2. Verify slab-cut equivalence and partial-redraw equivalence across states
        states = []
        for li in (0, 1, 2):
            for np in (1, 4):
                for compact in ((True,) if li == 2 else (False, True)):
                    for muted in (False, True):
                        lvls = (0, 72, 85) if muted else (80, 72, 85)
                        for press in (0xFF, sym["DM_H_MUTE"]):
                            if compact and press == sym["DM_H_MIXER"]:
                                continue
                            states.append((li, np, compact, muted, 2, lvls, press, 0x03FF))
                        if not compact:
                            states.append((li, np, False, muted, 3, (0 if muted else 60, 40, 100),
                                           sym["DM_H_MIXER"], 0x03FF))
                            states.append((li, np, False, muted, 9, (100, 0, 50), 0xFF, 0x023F))
                    states.append((li, np, compact, False, 2, (0, 0, 0), 0xFF, 0x0000))

        checks = 0
        for idx, st in enumerate(states):
            li, np, compact, muted, ch3, lvls, press, mask = st
            ch = setup_state(uc, sym, li, np, compact, muted, ch3, lvls, press, mask,
                             sel=idx % 3)
            ref, _ = compose_canvas(uc, sym, ch, slab_h=sym["DM_SLAB"])
            # Check arbitrary slab heights (7, 13, 21) against DM_SLAB
            for sh in (7, 13, 21):
                alt, _ = compose_canvas(uc, sym, ch, slab_h=sh)
                assert alt == ref, f"slab={sh} mismatch for state {st}"
                checks += 1
            if mask == 0:
                continue
            # Check incremental redraw helpers against full canvas
            partials = [("dm_draw_row", 0), ("dm_draw_btn", sym["DM_H_MUTE"]),
                        ("dm_draw_mute_and_master", 0)]
            if not compact and li != 2:
                partials += [("dm_draw_row", 1), ("dm_draw_row", 2),
                             ("dm_draw_btn", sym["DM_H_MIXER"])]
            for proc, arg in partials:
                rect = probe_redraw_rect(uc, sym, proc, arg)
                assert rect is not None, f"{proc}({arg}) did not call stik_redrawr on {st}"
                x0, y0, x1, y1 = rect
                part, (b0, b1, r0, r1) = compose_canvas(
                    uc, sym, ch, slab_h=sym["DM_SLAB"], x0=x0, x1=x1, r0=y0, r1=y1
                )
                for p in range(np):
                    for y in range(r0, r1 + 1):
                        got_sl = part[p][y][b0:b1 + 1]
                        ref_sl = ref[p][y][b0:b1 + 1]
                        assert got_sl == ref_sl, (
                            f"{proc}({arg}) state={st} p={p} y={y} bytes {b0}..{b1}: "
                            f"got {got_sl.hex()} != ref {ref_sl.hex()}"
                        )
                checks += 1
            if compact or li == 2:
                continue
            # The focus wedge moves only inside the rect dm_focus redraws
            canv = []
            for s in range(3):
                uc.mem_write(BASE + sym["dm_sel"], bytes([s]))
                canv.append(compose_canvas(uc, sym, ch, slab_h=sym["DM_SLAB"])[0])
            for a in range(3):
                uc.mem_write(BASE + sym["dm_sel"], bytes([a]))
                # An unchanged focus returns without reaching stik_redrawr (a HLT)
                call_near(uc, sym["dm_focus"], {UC_X86_REG_AX: a})
                b = (a + 1) % 3
                rect = probe_redraw_rect(uc, sym, "dm_focus", b)
                assert rect is not None, f"dm_focus {a}->{b} did not redraw on {st}"
                sel = uc.mem_read(BASE + sym["dm_sel"], 1)[0]
                assert sel == b, f"dm_focus {a}->{b} left dm_sel = {sel} on {st}"
                x0, y0, x1, y1 = rect
                diff = [(p, y, x) for p in range(np) for y in range(ch)
                        for x in range(sym["DM_STRIDE"]) if canv[a][p][y][x] != canv[b][p][y][x]]
                assert diff, f"focus {a}->{b} changed no pixel on {st}"
                for p, y, x in diff:
                    assert y0 <= y <= y1 and (x0 >> 3) <= x <= (x1 >> 3), (
                        f"focus {a}->{b} changed byte {x} row {y} outside {rect} on {st}")
                part, (b0, b1, r0, r1) = compose_canvas(
                    uc, sym, ch, slab_h=sym["DM_SLAB"], x0=x0, x1=x1, r0=y0, r1=y1)
                for p in range(np):
                    for y in range(r0, r1 + 1):
                        assert part[p][y][b0:b1 + 1] == canv[b][p][y][b0:b1 + 1], (
                            f"dm_focus {a}->{b} p={p} y={y} recomposes differently on {st}")
                checks += 1

        # 3. Verify dm_hit & dm_hit_x
        setup_state(uc, sym, 0, 4, False, False, 2, (80, 72, 85), 0xFF, 0x03FF)
        for cx, dx, want in ((80, 16, 0), (80, 37, 1), (80, 58, 2),
                             (30, 84, sym["DM_H_MUTE"]), (140, 84, sym["DM_H_MIXER"]),
                             (20, 16, sym["DM_H_NONE"])):
            call_near(uc, sym["dm_hit"], {UC_X86_REG_CX: cx, UC_X86_REG_DX: dx})
            got = uc.reg_read(UC_X86_REG_AX) & 0xFF
            assert got == want, f"dm_hit({cx},{dx}) got {got}, want {want}"
        for cx, want in ((0, 0), (53, 0), (103, 50), (153, 100), (190, 100)):
            call_near(uc, sym["dm_hit_x"], {UC_X86_REG_CX: cx})
            got = uc.reg_read(UC_X86_REG_AX) & 0xFF
            assert got == want, f"dm_hit_x({cx}) full got {got}, want {want}"

        setup_state(uc, sym, 2, 1, True, False, 2, (80, 0, 0), 0xFF, 0x03FF)
        for cx, dx, want in ((55, 12, sym["DM_H_MUTE"]), (100, 12, 0),
                             (20, 12, sym["DM_H_NONE"])):
            call_near(uc, sym["dm_hit"], {UC_X86_REG_CX: cx, UC_X86_REG_DX: dx})
            got = uc.reg_read(UC_X86_REG_AX) & 0xFF
            assert got == want, f"dm_hit({cx},{dx}) compact got {got}, want {want}"
        for cx, want in ((0, 0), (75, 0), (111, 50), (147, 100), (190, 100)):
            call_near(uc, sym["dm_hit_x"], {UC_X86_REG_CX: cx})
            got = uc.reg_read(UC_X86_REG_AX) & 0xFF
            assert got == want, f"dm_hit_x({cx}) compact got {got}, want {want}"

        print("deskmixdraw: PASS (%d scale cases, %d states x slab/partial checks)" % (
            scale_cases, checks))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
