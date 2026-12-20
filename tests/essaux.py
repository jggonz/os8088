#!/usr/bin/env python3
"""An ESS AudioDrive's AuxB, and an MPU-401 left in UART mode (SPEC.md 34.15,
34.13.3), on SOUND.DRV's own routines with scripted ports.

The binary and map are checked against the shipping Makefile recipe
(tools/os88drvsym.py). Unicorn executes the real code, as tests/essdma.py
does. Two models:

  * an ESS mixer at 2x4h/2x5h. Identification is sbl_ess_setup's own E7h
    answer. mix_probe must keep kind 2 (the SB Pro stereo switch), offer
    channel 9 (AuxB, mixer 3Ah, left in the high nibble) and refuse 6..8
    without touching a port, and the unload must leave 3Ah as the user set
    it (SPEC.md 34.15: DOS mode's suspend is that unload). A non-ESS DSP 3.01
    and an SB16 must not gain the channel, and Treble's tone flag must not
    spread to channel 9.
  * the levels' memory (SPEC.md 34.15.2): OSAPI_DRV_CFG is modelled as the
    kernel's row-0 blob, the port pin and then a left/right pair a channel.
    mix_set must save a pair once (an unchanged one owes nothing), leave
    the pin alone and save nothing it refused; mix_probe must put a saved
    Aux B back on a card the power cycle reset, skip a pair the chip has no
    channel for, and do nothing against a kernel whose blob is the pin alone.
  * a REAL MPU-401: a RESET in UART mode leaves UART mode and is NOT
    acknowledged, which is what MartyPC's recording MPU (patch 09) does not
    model. mpu_probe must find a card left in UART mode, a stale input byte
    must not refuse it, mpu_detach must take it out of UART mode (so a reload
    after DOS mode's suspend, or a DOS program, finds it), and a package's
    close must not.

--break NOPs the probe's second RESET, the detach's RESET, the mixer's
check on missing channels and the probe's restore, and must fail. The row runs that arm itself.
No physical ESS, MPU or analogue output is claimed.
"""
import os
import sys
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402
import os88drvsym                                           # noqa: E402
from unicorn import (Uc, UcError, UC_ARCH_X86, UC_MODE_16,  # noqa: E402
    UC_HOOK_INSN, UC_HOOK_INTR)
from unicorn.x86_const import (UC_X86_INS_IN, UC_X86_INS_OUT,  # noqa: E402
    UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX,
    UC_X86_REG_SI, UC_X86_REG_DI, UC_X86_REG_BP, UC_X86_REG_SP,
    UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS,
    UC_X86_REG_EFLAGS, UC_X86_REG_IP)

SEG, BASE, RET = 0x1000, 0x10000, 0xFFF8
SB, MPU = 0x220, 0x330
RARE, DRV_CFG = 0x81, 0x49      # the rare door, and OSAPI_DRV_CFG's index
BLOB = 21                       # the sound row's blob: pin + MIX_LVL_SZ
CPU_INFO = 0x0060 * 16 + 0x0101
FAILS = []
CHECKS = 0
QUIET = False


def check(ok, what):
    global CHECKS
    CHECKS += 1
    if not ok:
        FAILS.append(what)
        if not QUIET:
            print("FAIL: " + what)


class Machine:
    """An SB-compatible DSP and mixer at 220h, and an MPU-401 at 330h."""

    def __init__(self, image, syms, version=(3, 1), ident=(0x68, 0x89),
                 mixer=None, mpu=True, uart=False, stale=(), blob=None):
        self.syms = syms
        # the kernel's copy of the sound row's blob (SPEC.md 34.15.2); a
        # one-byte blob is a kernel from before the levels
        self.blob = bytearray(blob if blob is not None else BLOB)
        self.cfgw = 0                   # blob writes: SYSTEM.CFG owed
        self.ident = ident
        # The ESS answers every SB Pro register and its own 30h-3Fh
        self.mix = dict(mixer if mixer is not None else
                        {0x22: 0x99, 0x04: 0x99, 0x26: 0x99, 0x28: 0x00,
                         0x2E: 0x00, 0x0A: 0x00, 0x3A: 0x00})
        self.mixidx = 0
        self.fifo = deque()
        self.mpu, self.uart = mpu, uart
        self.rx = deque(stale)
        self.resets = 0
        self.io = []
        self.mu = Uc(UC_ARCH_X86, UC_MODE_16)
        self.mu.mem_map(0, 0x100000)
        self.mu.mem_write(BASE, image)
        self.mu.mem_write(CPU_INFO, bytes((0xB0, 3, 0xB4, 0, 0xCB)))
        self.mu.mem_write(0x0D * 4, (0x0100 | 0xF000 << 16).to_bytes(4, "little"))
        # os88_pin's door is the kernel's: answer Auto (the pin is mpupin's)
        self.mu.mem_write(BASE + syms["os88_pin"], bytes((0x30, 0xC0, 0xC3)))
        self.mu.hook_add(UC_HOOK_INTR, self.door)
        self.mu.hook_add(UC_HOOK_INSN, self.inb, None, 1, 0, UC_X86_INS_IN)
        self.mu.hook_add(UC_HOOK_INSN, self.outb, None, 1, 0, UC_X86_INS_OUT)
        self.put("sbl_base", SB, 2)
        self.put("sbl_verhi", version[0])
        self.put("sbl_verlo", version[1])

    def put(self, name, value, size=1):
        self.mu.mem_write(BASE + self.syms[name], value.to_bytes(size, "little"))

    def get(self, name, size=1):
        return int.from_bytes(self.mu.mem_read(BASE + self.syms[name], size),
                              "little")

    def door(self, mu, intno, _):
        """The rare door, OSAPI_DRV_CFG alone: kernel/driver.inc's
        osapi_drv_cfg_x on row 0's blob, ES the fence."""
        r = mu.reg_read
        if intno != RARE:               # a CPU fault (#DE from a hole's max
            check(False, "int %02Xh raised" % intno)    # of 0): stop here,
            mu.emu_stop()               # not one byte into the instruction
            return
        ip = r(UC_X86_REG_IP)
        ix = mu.mem_read(r(UC_X86_REG_CS) * 16 + ip, 1)[0]
        mu.reg_write(UC_X86_REG_IP, ip + 1)
        check(intno == RARE and ix == DRV_CFG,
              "only OSAPI_DRV_CFG is called (int %02Xh, %02Xh)" % (intno, ix))
        flags = r(UC_X86_REG_EFLAGS) & ~1
        es, si, cx = r(UC_X86_REG_ES), r(UC_X86_REG_SI), r(UC_X86_REG_CX)
        at = es * 16 + si
        if es != SEG:                   # not this driver's row
            mu.reg_write(UC_X86_REG_CX, 0)
            mu.reg_write(UC_X86_REG_EFLAGS, flags | 1)
            return
        if r(UC_X86_REG_AX) & 0xFF == 0:
            n = min(cx, len(self.blob))
            mu.mem_write(at, bytes(self.blob[:n]))
            mu.reg_write(UC_X86_REG_CX, n)
        elif cx > len(self.blob):
            mu.reg_write(UC_X86_REG_CX, 0)
            flags |= 1
        else:
            self.blob[:cx] = mu.mem_read(at, cx)
            self.cfgw += 1
        mu.reg_write(UC_X86_REG_EFLAGS, flags)

    def inb(self, mu, port, size, _):
        self.io.append(("in", port))
        if port == SB + 0x0C:
            return 0
        if port == SB + 0x0E:
            return 0x80 if self.fifo else 0
        if port == SB + 0x0A:
            return self.fifo.popleft() if self.fifo else 0xFF
        if port == SB + 5:
            return self.mix.get(self.mixidx, 0xFF)
        if self.mpu and port == MPU:
            return self.rx.popleft() if self.rx else 0xFF
        if self.mpu and port == MPU + 1:
            return 0x3F | (0 if self.rx else 0x80)     # DRR clear: ready
        return 0xFF

    def outb(self, mu, port, size, value, _):
        self.io.append(("out", port, value))
        if port == SB + 0x0C and value == 0xE7:
            self.fifo.extend(self.ident)
        elif port == SB + 6 and value == 0:
            self.fifo.clear()
            self.fifo.append(0xAA)
        elif port == SB + 4:
            self.mixidx = value
        elif port == SB + 5:
            check(not mu.reg_read(UC_X86_REG_EFLAGS) & 0x200,
                  "mixer writes are interrupt protected")
            if self.mixidx in self.mix:
                self.mix[self.mixidx] = value
        elif self.mpu and port == MPU + 1:
            if value == 0xFF:
                self.resets += 1
                was = self.uart
                self.uart = False           # a RESET always leaves UART mode
                if not was:                 # ...and is answered only outside it
                    self.rx.append(0xFE)
            elif value == 0x3F and not self.uart:
                self.uart = True
                self.rx.append(0xFE)

    def run(self, name, ax=0x1122, bx=0x3344, cx=0x5566, dx=0x7788,
            es=0x3000, keep=(), count=2_000_000):
        mu = self.mu
        seed = {UC_X86_REG_BX: bx, UC_X86_REG_CX: cx, UC_X86_REG_DX: dx,
                UC_X86_REG_SI: 0x2345, UC_X86_REG_DI: 0x3456,
                UC_X86_REG_BP: 0x4567, UC_X86_REG_DS: SEG,
                UC_X86_REG_ES: es, UC_X86_REG_SS: 0x2000}
        for reg, value in seed.items():
            mu.reg_write(reg, value)
        mu.reg_write(UC_X86_REG_AX, ax)
        mu.reg_write(UC_X86_REG_CS, SEG)
        mu.reg_write(UC_X86_REG_SP, 0xFFF0)
        mu.reg_write(UC_X86_REG_EFLAGS, 0x202)
        mu.mem_write(0x20000 + 0xFFF0, RET.to_bytes(2, "little"))
        try:
            mu.emu_start(BASE + self.syms[name], BASE + RET, count=count)
        except UcError as e:                # a #DE from a hole's max of 0
            check(False, "%s raised %s" % (name, e))
            return (0, 0, 0, 0)
        check(mu.reg_read(UC_X86_REG_SP) == 0xFFF2, name + " returns")
        for reg in keep:
            check(mu.reg_read(reg) == seed[reg], "%s preserves %d" % (name, reg))
        check(mu.reg_read(UC_X86_REG_EFLAGS) & 0x200, name + " leaves IF set")
        return (mu.reg_read(UC_X86_REG_AX), mu.reg_read(UC_X86_REG_CX),
                mu.reg_read(UC_X86_REG_DX), mu.reg_read(UC_X86_REG_EFLAGS) & 1)

    def outs(self, port):
        return [e[2] for e in self.io if e[0] == "out" and e[1] == port]


ALL = (UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX, UC_X86_REG_SI,
       UC_X86_REG_DI, UC_X86_REG_BP, UC_X86_REG_DS, UC_X86_REG_ES)


def mixer_cases(image, syms):
    for ident in ((0x68, 0x89), (0x68, 0x8B), (0x68, 0x86)):  # 1868/1688/688
        m = Machine(image, syms, ident=ident)
        m.run("sbl_ess_setup")
        label = "ESS %02X%02X" % ident
        check(m.get("sbl_essid") == 1, label + ": identified")
        m.run("mix_probe", keep=ALL)
        ax, cx, _, cf = m.run("mix_info")
        check(not cf and ax & 0xFF == 2, label + ": INFO keeps kind 2 (SB Pro)")
        check(cx == 0x023F, label + ": INFO's mask is 0..5 and 9 (%04X)" % cx)
        m.mix[0x3A] = 0xC4                       # what ESSVOL /A:12 left...
        _, cx, dx, cf = m.run("mix_get", ax=9)
        check(not cf and cx == 0x1B50, label + ": Aux reads 80/27%% (%04X)" % cx)
        check(dx & 0xFF == 1 and dx >> 8 == 15,
              label + ": Aux is stereo, no tone, native max 15 (%04X)" % dx)
        m.io.clear()
        _, _, _, cf = m.run("mix_set", ax=9, cx=0x3264, keep=(UC_X86_REG_CX,))
        check(not cf and m.mix[0x3A] == 0xF8,
              label + ": Aux 100/50%% writes 3Ah = F8h (%02X)" % m.mix[0x3A])
        check(m.outs(SB + 4) == [0x3A], label + ": one register written")
        for ch in (6, 7, 8, 10, 32, 255):
            m.io.clear()
            ax, _, _, cf = m.run("mix_get", ax=ch)
            check(cf and ax == 8 and not m.io,
                  label + ": GET %d refused, no port touched" % ch)
            ax, _, _, cf = m.run("mix_set", ax=ch, cx=0x3232)
            check(cf and ax == 8 and not m.io,
                  label + ": SET %d refused, no port touched" % ch)
        # the unload - DOS mode's suspend among them - leaves the user's levels
        m.put("drv_up", 1)
        m.io.clear()
        m.run("snd_detach", keep=ALL)
        check(m.mix[0x3A] == 0xF8, label + ": unload leaves Aux at the user's "
              "F8h (%02X)" % m.mix[0x3A])
        check(m.mix[0x22] == 0x99, label + ": unload leaves master as it was")
        check(not [e for e in m.io if e[0] == "out" and e[1] in (SB + 4, SB + 5)],
              label + ": unload writes no mixer port")
        check(m.get("mix_kind") == 0, label + ": unload forgets the mixer")
    # a DSP 3.01 that is no ESS (E7h unanswered): an SB Pro, six channels
    m = Machine(image, syms, ident=())
    m.run("sbl_ess_setup")
    m.run("mix_probe")
    _, cx, _, _ = m.run("mix_info")
    check(m.get("sbl_essid") == 0 and cx == 0x003F, "SB Pro: mask 3Fh (%04X)" % cx)
    ax, _, _, cf = m.run("mix_get", ax=9)
    check(cf and ax == 8, "SB Pro: no channel 9")
    # an SB16: nine channels, 7/8 tone, 9 refused
    sb16 = {r: 0x80 for r in range(0x30, 0x48)}
    m = Machine(image, syms, version=(4, 5), mixer=sb16)
    m.run("mix_probe")
    ax, cx, _, _ = m.run("mix_info")
    check(ax & 0xFF == 3 and cx == 0x01FF, "SB16: kind 3, mask 1FFh")
    for ch, tone in ((6, 0), (7, 2), (8, 2)):
        _, _, dx, cf = m.run("mix_get", ax=ch)
        check(not cf and dx & 2 == tone, "SB16: channel %d tone flag %d" % (ch, tone))
    ax, _, _, cf = m.run("mix_get", ax=9)
    check(cf and ax == 8, "SB16: no channel 9")
    check(syms["sbl_essid"] >= syms["snd_keepmix"], "the ESS flag is attach-only")
    print("essaux: ESS AuxB channel, refusals, restore and non-ESS cards checked")


def level_cases(image, syms):
    """SPEC.md 34.15.2: the levels survive a power cycle."""
    m = Machine(image, syms)
    m.blob[0] = 0x98                            # a pinned MPU (330h)
    m.run("sbl_ess_setup")
    m.io.clear()
    m.run("mix_probe", keep=ALL)
    check(m.cfgw == 0, "levels: a probe owes SYSTEM.CFG nothing")
    check(set(m.outs(SB + 4)) == {0x22},
          "levels: nothing saved, nothing restored - the probe's master "
          "alone (%s)" % m.outs(SB + 4))
    # ...the Ports view moves the pin, and something else writes a pair,
    # after the probe staged the blob: a SET must write back the KERNEL's
    m.blob[0] = 0x99
    m.blob[5:7] = bytes((20, 20))               # channel 2, not marked saved
    _, _, _, cf = m.run("mix_set", ax=9, cx=0x3264, keep=(UC_X86_REG_CX,
                                                         UC_X86_REG_SI))
    check(not cf and m.cfgw == 1, "levels: Aux 100/50%% saved once (%d)" % m.cfgw)
    check(m.blob[19:21] == bytes((0x80 | 100, 50)),
          "levels: Aux's pair is blob 19..20 (%s)" % m.blob[19:21].hex())
    check(m.blob[0] == 0x99 and m.blob[5:7] == bytes((20, 20))
          and not any(m.blob[1:5]) and not any(m.blob[7:19]),
          "levels: the pin and the other pairs are the kernel's, untouched "
          "(%s)" % m.blob.hex())
    m.run("mix_set", ax=9, cx=0x3264)
    check(m.cfgw == 1, "levels: the same pair again owes nothing")
    m.run("mix_set", ax=0, cx=0x4B4B)
    check(m.cfgw == 2 and m.blob[1:3] == bytes((0x80 | 75, 75)),
          "levels: master 75%% saved (%s)" % m.blob[1:3].hex())
    ax, _, _, cf = m.run("mix_set", ax=7, cx=0x3232)
    check(cf and ax == 8 and m.cfgw == 2, "levels: a refused SET saves nothing")
    # ...a power cycle: the card's defaults, the file's blob, a saved Bass
    # this chip has no channel for
    saved = bytearray(m.blob)
    saved[15:17] = bytes((0x80 | 40, 40))
    p = Machine(image, syms, blob=saved,
                mixer={0x22: 0x99, 0x04: 0x99, 0x26: 0x99, 0x28: 0x00,
                       0x2E: 0x00, 0x0A: 0x00, 0x3A: 0x00})
    p.run("sbl_ess_setup")
    p.io.clear()
    p.run("mix_probe", keep=ALL)
    check(p.outs(SB + 4).count(0x3A) == 1,
          "levels: the saved Bass (3Ah's other name on an ESS) is skipped, "
          "only Aux B selects 3Ah (%s)" % p.outs(SB + 4))
    check(p.mix[0x3A] == 0xF8, "levels: Aux B back at F8h after the power "
          "cycle (%02X)" % p.mix[0x3A])
    check(p.mix[0x22] == 0xAA, "levels: master back at 75%%, step 5 of 7 (%02X)" % p.mix[0x22])
    check(p.mix[0x04] == 0x99 and p.mix[0x28] == 0x00,
          "levels: a channel never saved keeps the card's level")
    check(p.cfgw == 0 and p.blob == saved, "levels: the restore saves nothing")
    # a kernel from before the levels: the blob is the pin alone
    o = Machine(image, syms, blob=b"\x98")
    o.run("sbl_ess_setup")
    o.mu.mem_write(BASE + syms["mix_lvbuf"] + 19, bytes((0x80 | 100, 50)))
    o.run("mix_probe", keep=ALL)                # (a stale saved Aux B above)
    check(o.mix[0x3A] == 0x00, "levels: an older kernel's short read "
          "restores nothing, whatever the buffer held (%02X)" % o.mix[0x3A])
    _, _, _, cf = o.run("mix_set", ax=9, cx=0x3264)
    check(not cf and o.mix[0x3A] == 0xF8 and o.cfgw == 0 and o.blob == b"\x98",
          "levels: an older kernel - the SET is made, nothing is saved")
    check(syms["mix_restore"] >= syms["snd_keepmix"], "mix_restore is attach-only")
    check(syms["snd_keepmpu"] <= syms["mix_keep"] < syms["snd_keepmix"],
          "mix_keep is in the mixer's run")
    print("essaux: levels saved once, restored after a power cycle, older kernel")


def mpu_cases(image, syms):
    for uart, stale, label in ((False, (), "fresh"), (True, (), "left in UART"),
                               (False, (0x90, 0x3C), "stale input"),
                               (True, (0xF8,), "UART, MIDI clock in")):
        m = Machine(image, syms, uart=uart, stale=stale)
        _, _, _, cf = m.run("mpu_probe", keep=ALL)
        check(not cf and m.get("mpu_base", 2) == MPU,
              "MPU %s: found at 330h" % label)
        check(m.uart, "MPU %s: left in UART mode" % label)
    # DOS mode: detach, the suspend's unload, then the resume's reload
    m = Machine(image, syms)
    m.run("mpu_probe")
    m.put("mpu_own", 0x3000, 2)                # a package playing (ES)
    m.run("mpu_v_close", es=0x3000)
    check(m.uart and m.get("mpu_own", 2) == 0,
          "MPU close: released, still in UART mode for the next open")
    m.put("mpu_own", 0x3000, 2)
    m.io.clear()
    m.run("mpu_detach", keep=ALL)
    check(not m.uart, "MPU detach: out of UART mode")
    check(m.get("mpu_own", 2) == 0, "MPU detach: released")
    check(m.outs(MPU).count(0xB0) == 1, "MPU detach: the module hushed first")
    m.put("mpu_base", 0, 2)
    m.uart = True                               # the next probe sees it as
    m.rx.clear()                                # a reload would, worst case
    _, _, _, cf = m.run("mpu_probe")
    check(not cf and m.get("mpu_base", 2) == MPU, "MPU reload: found again")
    # no interface: detach touches no port
    m = Machine(image, syms, mpu=False)
    _, _, _, cf = m.run("mpu_probe")
    check(cf and m.get("mpu_base", 2) == 0, "no MPU: none found")
    check(not [e for e in m.io if e[0] == "out"], "no MPU: nothing written")
    m.io.clear()
    m.run("mpu_detach")
    check(not m.io, "no MPU: detach touches no port")
    check(syms["mpu_leave"] < syms["snd_keepmpu"] and
          syms["mpu_leave"] >= syms["snd_keeppm"],
          "mpu_leave is in the MPU's run")
    print("essaux: MPU-401 UART-mode probe, stale input, close, detach and reload checked")


def broken_restore(b, syms):
    p, r = syms["mix_probe"], syms["mix_restore"]
    at = next(i for i in range(p, syms["mix_probe.bad"])
              if b[i] == 0xE8 and (i + 3 + int.from_bytes(b[i + 1:i + 3],
                                   "little")) & 0xFFFF == r)
    b[at:at + 3] = b"\x90\x90\x90"           # the probe's restore
    return b


def broken(image, syms):
    """The three fixes taken out again, byte by byte, at their own labels."""
    b = bytearray(image)
    p = syms["mpu_probe.rst"]                   # mov ah, 2 / .rst: - two RESETs
    assert b[p - 2:p] == b"\xB4\x02", "the probe's two-RESET count moved"
    b[p - 1] = 1                                # ...one RESET: the old defect
    at = syms["mpu_leave.out"] - 1              # the detach's out dx, al
    assert b[at] == 0xEE, "the detach's RESET moved"
    b[at] = 0x90
    d = syms["mix_desc"]
    at = bytes(b[d:syms["mix_get"]]).index(bytes((0x80, 0x7C, 0x03, 0x00))) + d + 4
    assert b[at] == 0x74, "mix_desc's missing-channel test moved"
    b[at:at + 2] = b"\x90\x90"
    return bytes(broken_restore(b, syms))


def main():
    syms = os88drvsym.symbols("sound.bin")
    with open(os88build.at("build/sound.bin"), "rb") as f:
        image = f.read()
    if "--break" in sys.argv:
        image = broken(image, syms)
    mixer_cases(image, syms)
    level_cases(image, syms)
    mpu_cases(image, syms)
    if "--break" not in sys.argv:
        global QUIET
        kept, QUIET = list(FAILS), True
        bad = broken(image, syms)
        mixer_cases(bad, syms)
        level_cases(bad, syms)
        mpu_cases(bad, syms)
        n = len(FAILS) - len(kept)
        # ...and the restore's NOP ALONE, which the other three would hide
        level_cases(bytes(broken_restore(bytearray(image), syms)), syms)
        nr = len(FAILS) - len(kept) - n
        QUIET = False
        FAILS[:] = kept
        check(n > 0, "--break's driver fails")
        check(nr > 0, "--break's restore NOP alone fails the levels")
        print("essaux: the broken arm failed %d assertions, the restore's "
              "NOP alone %d, as they must" % (n, nr))
    print("essaux: %d checks, %d failed (scripted ports; no physical card)"
          % (CHECKS, len(FAILS)))
    return bool(FAILS)


if __name__ == "__main__":
    sys.exit(main())
