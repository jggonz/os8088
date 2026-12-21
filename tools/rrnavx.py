#!/usr/bin/env python3
"""rrnavx.py - the host's half of NAV'S EXPORTS (REGULUS-SPEC 17.21.1,
apps/regulus/rrnavx.inc): SCR far-calls NAV's arithmetic, so a row that runs
SCR's code under an emulator lays NAV beside it and binds SCR to it, as the
spine's rr_bindall and SCR's nvx_bind do on the machine.

    import rrnavx
    rrnavx.link(write, scr_img, scr_seg, nav_seg, build)   # write(addr, bytes)

`write` is the emulator's memory write (unicorn's mem_write). NAV's image and
its bss (zeros) go at nav_seg:0; SCR's context block's RRC_LNAV gets NAV's
verb 6 word (the jump table) and nav_seg twice (real mode: code = data); and
SCR's far pointers, nvx_fp, are made as nvx_bind makes them. `exports(lst)`
names the routines in the jump table's order, read out of rrnavx.inc.
"""
import os
import re
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
INC = os.path.join(ROOT, "apps", "regulus", "rrnavx.inc")


def _equ(name):
    for ln in open(os.path.join(ROOT, "apps", "regulus", "rrabi.inc")):
        m = re.match(r"^%s\s+equ\s+(.+?)\s*(;|$)" % name, ln)
        if m:
            return m.group(1)
    raise KeyError(name)


def exports():
    """the exports, in the jump table's order"""
    m = re.search(r"^%define NVX_LIST (.+)$", open(INC).read(), re.M)
    return [x.strip() for x in m.group(1).split(",")]


def row():
    return int(re.search(r"^NVX_ROW\s+equ (\d+)", open(INC).read(), re.M).group(1))


def sexports():
    """the state rows' routines, after the jump table's rows (size pass)"""
    m = re.search(r"^%define NVX_SLIST (.+)$", open(INC).read(), re.M)
    return [x.strip() for x in m.group(1).split(",")]


def srow():
    return int(re.search(r"^NVX_SROW\s+equ (\d+)", open(INC).read(), re.M).group(1))


def nvx_fp(scr_lst):
    """nvx_fp's offset in SCR: the first thunk's operand (26 FF 1E lo hi)"""
    for ln in open(scr_lst, errors="replace"):
        m = re.match(r"\s*\d+ [0-9A-F]{8} 26FF1E\[([0-9A-F]{4})\]", ln)
        if m and "nvx_fp" in ln:
            v = m.group(1)
            return int(v[2:] + v[:2], 16)
    raise KeyError("nvx_fp: no thunk in %s" % scr_lst)


def link(write, scr_img, scr_seg, nav_seg, build, scr_lst=None, nav=None,
         peer=False, navctx=None):
    """NAV at nav_seg (`nav`, a red arm's image, or build's rrnav.bin), SCR
    at scr_seg bound to it (see the module's doc). peer: the caller is a
    module that builds each far pointer at the call (STN: NAV's state and
    peer rows, size pass) - its RRC_LNAV alone is written, no nvx_fp.
    navctx: bytes for the head of NAV's own context block (STATE, SCENE,
    ...: a peer MODULE row, ms_end, runs on NAV's DS and reads its SCENE
    there, as on the machine where NAV is loaded)"""
    if nav is None:
        nav = open(os.path.join(build, "rrnav.bin"), "rb").read()
    bss = struct.unpack_from("<H", nav, 10)[0]
    write(nav_seg << 4, nav + bytes(bss))
    jt = struct.unpack_from("<H", nav, 16 + 2 * 6)[0]       # (RRV_NAV_XJT)
    ctx = struct.unpack_from("<H", scr_img, 14)[0]          # (RRH_CTX)
    lnav = 16 + 32                      # RRC_GEOM + RRG_SIZE (RRC_STC's dd
    # before it gone with the station core into STN, REGULUS-SPEC 19.13.4)
    assert _equ("RRC_LNAV") == "RRC_GEOM + RRG_SIZE", "rrnavx.py: RRC_LNAV moved"
    write((scr_seg << 4) + ctx + lnav, struct.pack("<HHH", jt, nav_seg, nav_seg))
    if navctx is not None:
        write((nav_seg << 4) + struct.unpack_from("<H", nav, 14)[0], navctx)
    if peer:
        return jt
    fp = nvx_fp(scr_lst or os.path.join(build, "rrscr.lst"))
    n, r = len(exports()), row()
    ofs = [jt + r * i for i in range(n)]
    ofs += [jt + r * n + srow() * i for i in range(len(sexports()))]
    write((scr_seg << 4) + fp, b"".join(struct.pack("<HH", o, nav_seg)
                                       for o in ofs))
    return jt
