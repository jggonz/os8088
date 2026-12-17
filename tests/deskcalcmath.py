#!/usr/bin/env python3
"""Desk Calculator's key engine (apps/deskcalc/kamath.inc, SPEC.md 110.16.3)
run on the host under Unicorn, against the answers a desk calculator gives.

    python3 tests/deskcalcmath.py [-v]

deskcalc.asm is assembled whole (its art include generated into a scratch
folder by tools/os88dcart.py), a probe table of addresses spliced in where
tests/unit/t_stik.py splices its own, and each case is a fresh machine: the
keys go through ka_act exactly as the keypad and keyboard send them, and the
entry is read back through ka_fmt_val - the string the LCD shows. Each case
names the defect it pins: HEX multiply losing its high word, double
rounding, `%` overflowing on its nine-digit intermediate, a %/NOT/shift/tape
result dropped by the next operator, and ka_vnorm keeping trailing zeros.
The key map is checked the same way (KEYS): ka_onkey run with ka_flash_act
as RET and ka_run_act as HLT, so the action it decodes is read out of AL.
Milliseconds, where the same cases in the guest would be minutes.
"""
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
    from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_SI,
                                   UC_X86_REG_DI, UC_X86_REG_SP,
                                   UC_X86_REG_CS, UC_X86_REG_DS,
                                   UC_X86_REG_ES, UC_X86_REG_SS,
                                   UC_X86_REG_FLAGS, UC_X86_REG_IP)
except ImportError:                     # pragma: no cover
    print("deskcalcmath: cannot run - unicorn is not installed (pip install unicorn)")
    sys.exit(2)

NASM = os.environ.get("NASM", "nasm").split()[0]
SEG = 0x1000
BASE = SEG << 4
STUB = 0xFF00                           # HLT: where every call returns
OUT = 0xF000                            # ka_fmt_val's output
NAMES = ["ka_act", "ka_fmt_val", "ka_cur", "ka_err", "KAP", "ka_reset",
         "KK_DOT", "KK_ADD", "KK_SUB", "KK_MUL", "KK_DIV", "KK_AND", "KK_OR",
         "KK_XOR", "KK_EQ", "KK_CLR", "KK_CE", "KK_NEG", "KK_PCT", "KK_NOT",
         "KK_SHL", "KK_SHR", "KAF_HEX", "KAF_INIT", "KAP_FLAGS",
         "ka_onkey", "ka_flash_act", "ka_run_act"]
SYM = {".": "KK_DOT", "+": "KK_ADD", "-": "KK_SUB", "*": "KK_MUL",
       "/": "KK_DIV", "&": "KK_AND", "|": "KK_OR", "^": "KK_XOR", "=": "KK_EQ",
       "%": "KK_PCT", "~": "KK_NOT", "<": "KK_SHL", ">": "KK_SHR",
       "_": "KK_NEG", "!": "KK_CLR", "@": "KK_CE"}

# (mode, keys, what the LCD shows, why). Keys: digits, hex digits, SYM.
CASES = [
    ("DEC", "12.5+7.5=", "20", "the PR's own sum"),
    ("DEC", "1/3=", "0.33333333", "eight places, rounded"),
    ("DEC", "2/3=", "0.66666667", "half-up on the last place"),
    ("DEC", "0.1+0.2=", "0.3", "decimal, not binary"),
    ("DEC", "999999999+1=", "Err", "nine digits"),
    ("DEC", "1/0=", "Err", "divide by zero"),
    ("DEC", "2+3===", "11", "repeat ="),
    ("DEC", ".00000449/100=", "0.00000004", "rounded ONCE (was ...49 -> ...5 -> up)"),
    ("DEC", ".00000089*.05=", "0.00000004", "rounded once in a product"),
    ("DEC", "1/22240000=", "0.00000004", "rounded once in a quotient"),
    ("DEC", ".00000449%", "0.00000004", "rounded once in a percent"),
    ("DEC", "100000000+10%", "10000000", "% is one product, not a 9-digit a*b"),
    ("DEC", "50000000+25%", "12500000", "% is one product, not a 9-digit a*b"),
    ("DEC", "50+10%+1=", "56", "a % result is an operand for the next operator"),
    ("DEC", "50+10%=", "55", "and is normalised"),
    ("DEC", "10/4=", "2.5", "ka_vnorm strips trailing zeros past 65,535"),
    ("DEC", "7/8=", "0.875", "ka_vnorm strips trailing zeros past 65,535"),
    ("DEC", "200*5%", "0.05", "ka_vnorm strips trailing zeros past 65,535"),
    ("DEC", "999999999.5*1=", "999999999", "a tenth digit is not entered"),
    ("HEX", "FF&0F=", "F", "the PR's own AND"),
    ("HEX", "DEAD+BEEF=", "19D9C", "the PR's own sum"),
    ("HEX", "FFFFFFFF+1=", "0", "32-bit wrap"),
    ("HEX", "~", "FFFFFFFF", "NOT 0"),
    ("HEX", "100*100=", "10000", "multiply keeps its high word (was 0)"),
    ("HEX", "FFFF*FFFF=", "FFFE0001", "multiply keeps its high word (was 1)"),
    ("HEX", "1234*5678=", "6260060", "multiply keeps its high word"),
    ("HEX", "12345678*10=", "23456780", "low 32 bits of the product"),
    ("HEX", "5+3~+1=", "2", "a NOT result is an operand"),
    ("HEX", "8+1<+2=", "C", "a shift result is an operand"),
]


# (mode, AX as W_ONKEY gets it, the action ka_onkey hands ka_run_act, why).
# None: no action. The key map, not the arithmetic: ka_flash_act is patched
# to RET and ka_run_act to HLT, so the run stops holding the action in AL.
KEYS = [
    ("DEC", 0x532E, "KK_DOT", "keypad '.' with NumLock is '.', not Clear Entry"),
    ("DEC", 0x5300, "KK_CE", "Delete is Clear Entry"),
    ("DEC", 0x53E0, "KK_CE", "grey Delete is Clear Entry"),
    ("DEC", 0x342E, "KK_DOT", "main-row '.'"),
    ("DEC", 0x2B7C, "KK_OR", "'|' reaches the symbol table"),
    ("DEC", 0x075E, "KK_XOR", "'^' reaches the symbol table"),
    ("DEC", 0x297E, "KK_NOT", "'~' reaches the symbol table"),
    ("DEC", 0x0C2D, "KK_SUB", "'-'"),
    ("DEC", 0x2E63, "KK_CLR", "'c' is Clear in DEC"),
    ("HEX", 0x2E63, 12, "'c' is the digit C in HEX"),
    ("DEC", 0x316E, "KK_NEG", "'n' is negate"),
    ("DEC", 0x2267, None, "'g' does nothing"),
]


def assemble(tmp):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "os88dcart.py"),
                        "--out", os.path.join(tmp, "dcart.inc")],
                       capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        sys.exit("deskcalcmath: os88dcart.py failed: " + r.stderr[-400:])
    src = open(os.path.join(ROOT, "apps", "deskcalc", "deskcalc.asm")).read()
    at = src.rindex("    align 16, db 0")
    probe = "\n    db 'T_KA_PROBE'\n" + "".join("    dw %s\n" % n for n in NAMES)
    path = os.path.join(tmp, "deskcalc_probe.asm")
    open(path, "w").write(src[:at] + probe + src[at:])
    out = os.path.join(tmp, "deskcalc_probe.bin")
    r = subprocess.run([NASM, "-f", "bin", "-w+error", "-I", "apps/",
                        "-I", "apps/deskcalc/", "-I", tmp + "/", "-o", out, path],
                       capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        sys.exit("deskcalcmath: deskcalc.asm will not assemble: " + r.stderr[-400:])
    img = open(out, "rb").read()
    i = img.index(b"T_KA_PROBE") + len("T_KA_PROBE")
    return img, dict(zip(NAMES, struct.unpack_from("<%dH" % len(NAMES), img, i)))


def onkey(img, a, hexmode, ax):
    """The action ka_onkey hands ka_run_act for the key AX, or None."""
    img = bytearray(img)
    img[a["ka_flash_act"]] = 0xC3           # RET: no drawing
    img[a["ka_run_act"]] = 0xF4             # HLT: stop with the action in AL
    k = Calc(bytes(img), a, hexmode)
    k.call("ka_onkey", ax=ax)
    ip = k.u.reg_read(UC_X86_REG_IP)
    if ip not in (a["ka_run_act"], a["ka_run_act"] + 1):
        return None
    return k.u.reg_read(UC_X86_REG_AX) & 0xFF


class Calc:
    def __init__(self, img, a, hexmode):
        self.a = a
        self.hexmode = hexmode
        self.u = Uc(UC_ARCH_X86, UC_MODE_16)
        self.u.mem_map(0, 0x30000)
        self.u.mem_write(BASE, img)
        self.u.mem_write(BASE + STUB, b"\xf4")
        for r in (UC_X86_REG_CS, UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
            self.u.reg_write(r, SEG)
        self.call("ka_reset")
        self.u.mem_write(BASE + a["KAP"] + a["KAP_FLAGS"],
                         bytes([a["KAF_INIT"] | (a["KAF_HEX"] if hexmode else 0)]))

    def call(self, name, ax=0, si=0, di=0):
        u = self.u
        u.mem_write(BASE + 0xFE00 - 2, struct.pack("<H", STUB))
        u.reg_write(UC_X86_REG_SP, 0xFE00 - 2)
        u.reg_write(UC_X86_REG_AX, ax)
        u.reg_write(UC_X86_REG_SI, si)
        u.reg_write(UC_X86_REG_DI, di)
        u.reg_write(UC_X86_REG_FLAGS, 0x0002)    # DF = 0, as the kernel enters
        u.emu_start(BASE + self.a[name], BASE + STUB, count=5_000_000)
        u.reg_write(UC_X86_REG_CS, SEG)

    def keys(self, s):
        for ch in s:
            self.call("ka_act", ax=self.a[SYM[ch]] if ch in SYM else int(ch, 16))

    def lcd(self):
        if self.u.mem_read(BASE + self.a["ka_err"], 1)[0]:
            return "Err"
        self.call("ka_fmt_val", ax=1 if self.hexmode else 0,
                  si=self.a["ka_cur"], di=OUT)
        return bytes(self.u.mem_read(BASE + OUT, 40)).split(b"\0")[0].decode("latin-1")


def main():
    verbose = "-v" in sys.argv[1:]
    tmp = tempfile.mkdtemp(prefix="deskcalcmath.")
    try:
        img, a = assemble(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    fails = 0
    for mode, keys, want, why in CASES:
        k = Calc(img, a, mode == "HEX")
        k.keys(keys)
        got = k.lcd()
        ok = got == want
        fails += not ok
        if verbose or not ok:
            print("  %s %s %-16s -> %-12s %s  (%s)" % ("ok  " if ok else "FAIL", mode,
                                                     keys, got, "" if ok else "want " + want, why))
    for mode, ax, act, why in KEYS:
        want = a[act] if isinstance(act, str) else act
        got = onkey(img, a, mode == "HEX", ax)
        ok = got == want
        fails += not ok
        if verbose or not ok:
            print("  %s %s key %04Xh -> %-5s %s  (%s)" % ("ok  " if ok else "FAIL", mode, ax,
                                                        got, "" if ok else "want %s" % want, why))
    print("deskcalcmath: %d cases and %d keys, %s" % (len(CASES), len(KEYS),
          "all pass" if not fails else "%d FAILED" % fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
