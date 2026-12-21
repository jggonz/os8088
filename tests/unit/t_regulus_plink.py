#!/usr/bin/env python3
"""t_regulus_plink - THE LINK FOLLOWS THE LIST (REGULUS-SPEC 19.10.8,
2026-12-16): FLT's assembled fl_things / fl_plink / fl_slink / fl_thnew
(build/rrflt.bin) on an 8086 emulated by unicorn (host only).

SCR's requests that name an area thing by its PLACE - RRSL_PICK (a pod taken)
and RRSL_SALV's thing form (a field's load) - are applied at the END of the
next tick, after that tick's things have moved. The owner's report
(2026-12-16: "slowly moving forward. Pressed R. Debris field collected. It
had just disappeared when I collect the pod"): the field's last load ended
on the tick the pod behind it was taken; the field's drop moved the pod
down a place, the pick named the place it had left, the pod stood and SCR
took its cargo A SECOND TIME (MartyPC and 86Box: 6 of 60 pick-ups swept across that window).

Cases, each the tick's thing pass (fl_things, phase 0) then the link:
  1. thing 0 a field whose animation has ended (dropped by the empty rule),
     thing 1 the pod taken (RRSL_PICK 2): after the tick NO thing stands,
     the ring holds EVT_PICK 0 and the link is clear (RED: the pod stood);
  2. thing 0 the dropped field, thing 1 a field a load was taken from
     (RRSL_SALV 2): the field, now thing 0, has the load and its
     animation, EVT_SALVAGE 0 (RED: the load lost);
  3. thing 0 the pod taken (RRSL_PICK 1), thing 1 the dropped field: the
     pod is taken (a request BEFORE the moved place is untouched);
  4. both things standing, a pod taken (RRSL_PICK 1) and fl_thnew over the
     oldest (thing 0, the pod): the request goes with it (RRSL_PICK 0);
  5. no request at all: the link stays clear (nothing written).
The red arm (fl_lgone's call in fl_tdrop jumped over in the image) must
fail cases 1 and 2.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import rrsim as S                                           # noqa: E402

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_16
    from unicorn.x86_const import (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES,
                                   UC_X86_REG_SP, UC_X86_REG_SS, UC_X86_REG_AX,
                                   UC_X86_REG_SI)
except ImportError:
    print("t_regulus_plink: SKIP (no unicorn)")
    sys.exit(0)
import t_regulus_salv as TS                                 # noqa: E402

Q = TS.Q
FLT_BIN, FLT_LST = TS.FLT_BIN, TS.FLT_LST
SEG, STATE, SCENE, STK = 0x1000, 0x3000, 0x5000, 0x9000
RET = 0xFFF0
FAILS = []


def field(flags, tage=200):
    th = S.Rec(S.THING)
    th.tkind, th.tflags, th.tsrc, th.tage = S.TK_FIELD, flags, 1, tage
    th.trad, th.tseed = 12, 0x5A35
    th.T = [0, 0, 100 << 8]
    th.tloot = th.tmodel = 0xFF
    th.trange = 100
    return th


def pod():
    th = S.Rec(S.THING)
    th.tkind, th.tflags, th.tsrc, th.tage = S.TK_POD, S.TF_IN, 1, 30
    th.tloot, th.tmodel = 0x80 | 2, S.MDL_POD
    th.trad, th.tseed = S.POD_RAD, 0x1234
    th.T = [0, 0, 0]
    return th


def machine(img, things, pick=0, salv=0):
    st = S.new_system("WREN", 3)
    for n, th in enumerate(things):
        st.thing[n] = th
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    uc.mem_map(0, 0x100000)
    hb = struct.unpack_from("<H", img, Q["RRH_BSS"])[0]
    uc.mem_write(SEG << 4, img + bytes(hb + 64))
    ctx = struct.unpack_from("<H", img, Q["RRH_CTX"])[0]
    uc.mem_write((SEG << 4) + ctx, struct.pack("<HH", STATE, SCENE))
    uc.mem_write(STATE << 4, S.pack(st))
    uc.mem_write((STATE << 4) + Q["RRST_NAV"], bytes(st.nav))
    uc.mem_write((SCENE << 4) + Q["RRSL"] + Q["RRSL_PICK"], bytes([pick]))
    uc.mem_write((SCENE << 4) + Q["RRSL"] + Q["RRSL_SALV"], bytes([salv]))
    uc.mem_write((SEG << 4) + RET, b"\x90")
    return uc


def call(uc, name, ax=0, si=None):
    uc.mem_write((STK << 4) + 0xFFFC, struct.pack("<H", RET))
    for r, v in ((UC_X86_REG_CS, SEG), (UC_X86_REG_DS, STATE), (UC_X86_REG_ES, SEG),
                 (UC_X86_REG_SS, STK), (UC_X86_REG_SP, 0xFFFC), (UC_X86_REG_AX, ax)):
        uc.reg_write(r, v)
    if si is not None:
        uc.reg_write(UC_X86_REG_SI, si)
    uc.emu_start((SEG << 4) + TS.label(name, FLT_LST), (SEG << 4) + RET, count=400000)


def after(uc):
    seg = bytes(uc.mem_read(STATE << 4, 0x10000))
    st = S.unpack_into(S.Rec(S.STATE), S.STATE, seg)
    link = bytes(uc.mem_read((SCENE << 4) + Q["RRSL"], Q["RRSL_SALV"] + 1))
    ev = [e for es in S.ring_events(seg).values() for e in es]
    return st, link[Q["RRSL_PICK"]], link[Q["RRSL_SALV"]], ev


def tick(img, things, pick=0, salv=0):
    uc = machine(img, things, pick, salv)
    call(uc, "fl_things", ax=0)
    call(uc, "fl_plink")
    call(uc, "fl_slink")
    return after(uc)


def cases(img):
    bad = []
    done = field(0)                     # the last load's animation over
    # 1. the owner's race
    st, pk, sv, ev = tick(img, [done, pod()], pick=2)
    if any(t.tkind for t in st.thing) or pk or (S.EVT_PICK, b"\0") not in ev:
        bad.append("1. field dropped, pod (thing 1) taken: things %r, RRSL_PICK %d, events %r "
                   "(want none standing, EVT_PICK 0)" % ([t.tkind for t in st.thing], pk, ev))
    # 2. a load taken from the field behind the dropped one
    live = field(S.TF_SALV)
    st, pk, sv, ev = tick(img, [done, live], salv=2)
    t0 = st.thing[0]
    if t0.tkind != S.TK_FIELD or not t0.tflags & S.TF_ANIM or not t0.tflags & S.TF_LOADS \
            or sv or (S.EVT_SALVAGE, b"\0") not in ev:
        bad.append("2. field dropped, a load from thing 1: thing 0 kind %d flags %02X, RRSL_SALV "
                   "%d, events %r (want the load and its animation, EVT_SALVAGE 0)"
                   % (t0.tkind, t0.tflags, sv, ev))
    # 3. the request before the moved place
    st, pk, sv, ev = tick(img, [pod(), done], pick=1)
    if any(t.tkind for t in st.thing) or pk or (S.EVT_PICK, b"\0") not in ev:
        bad.append("3. pod (thing 0) taken, the field after it dropped: things %r, RRSL_PICK %d, "
                   "events %r" % ([t.tkind for t in st.thing], pk, ev))
    # 4. a thing replaced
    old = pod()
    old.tage = 250
    uc = machine(img, [old, field(S.TF_SALV, tage=10)], pick=1)
    call(uc, "fl_thnew")
    st, pk, sv, ev = after(uc)
    if pk:
        bad.append("4. fl_thnew over the oldest (the pod taken): RRSL_PICK %d (want 0)" % pk)
    # 5. nothing asked
    st, pk, sv, ev = tick(img, [done, field(S.TF_SALV)])
    if pk or sv or ev:
        bad.append("5. no request: RRSL_PICK %d, RRSL_SALV %d, events %r" % (pk, sv, ev))
    return bad


def red_image(img):
    """fl_tdrop's `call fl_lgone` (E8 rel16, after `mov ah, 1`) made NOPs."""
    at = TS.label("fl_tdrop", FLT_LST)
    b = bytearray(img)
    if b[at:at + 2] != b"\xb4\x01" or b[at + 2] != 0xE8:
        raise SystemExit("t_regulus_plink: fl_tdrop does not start mov ah, 1 / call (%s)"
                         % b[at:at + 5].hex())
    b[at + 2:at + 5] = b"\x90\x90\x90"
    return bytes(b)


def main():
    if not os.path.exists(FLT_BIN):
        print("t_regulus_plink: SKIP (no build/rrflt.bin: make regulus)")
        return
    img = open(FLT_BIN, "rb").read()
    bad = cases(img)
    for b in bad:
        FAILS.append(b)
    red = cases(red_image(img))
    if not any(b.startswith("1.") for b in red) or not any(b.startswith("2.") for b in red):
        FAILS.append("RED ARM: fl_lgone skipped in fl_tdrop and cases 1, 2 still pass (%r)" % red)
    for f in FAILS:
        print("t_regulus_plink: FAIL: " + f)
    if FAILS:
        sys.exit(1)
    print("t_regulus_plink: OK (5 cases; red arm: %d failed)" % len(red))


if __name__ == "__main__":
    main()
