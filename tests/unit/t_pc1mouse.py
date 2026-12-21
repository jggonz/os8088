#!/usr/bin/env python3
"""PC1MOUSE.DRV must keep its sampled X delta across key-state queries.

It also drives the Amstrad PC1512/PC1640 mouse (SPEC.md 9.15.1), whose button
codes the kernel eats from a range the DRIVER names, so the Amstrad joystick's
77h-7Ch survive; the checks at the end pin that contract.

    python3 tests/unit/t_pc1mouse.py

`OSAPI_KEY_DOWN` takes the queried scancode in AL. p1_sample has the mouse's
signed X delta in AX at that point, so loading P1_LEFT/P1_RIGHT into AL without
banking AX turns each button poll into a positive mouse movement. The visible
symptom is a pointer that drifts right while the physical mouse is still.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(__file__))
from harness import check, done                                  # noqa: E402


def main():
    path = os.path.join(ROOT, "drivers", "pc1mouse", "pc1mouse.asm")
    with open(path, encoding="latin1") as f:
        src = f.read()
    kpath = os.path.join(ROOT, "kernel", "mouse.inc")
    with open(kpath, encoding="latin1") as f:
        ksrc = f.read()
    m = re.search(r"(?ms)^p1_sample:\s*(.*?)^p1_keyseq:", src)
    check(m is not None, "p1_sample exists", why="the PC1 worker needs a sample path")
    if m is None:
        done("t_pc1mouse")
    body = m.group(1)
    # The button codes are per machine since SPEC.md 9.15.1: P1_LEFT/P1_RIGHT
    # on the PC1, AM_LEFT/AM_RIGHT on an Amstrad, read out of p1_lbtn/p1_rbtn.
    left = body.find("mov al, [p1_lbtn]")
    right = body.find("mov al, [p1_rbtn]")
    calls = [x.start() for x in re.finditer(r"call OSAPI_KEY_DOWN", body)]
    push = body.rfind("push ax", 0, left) if left >= 0 else -1
    restore = body.find("pop ax", calls[-1] + 1) if len(calls) == 2 else -1
    compare = body.find("cmp cl, [p1_buttons]")
    check(left >= 0 and right > left and len(calls) == 2,
          "both PC1 buttons are queried by scancode",
          why="the left/right level must be sampled each worker pass")
    check(push >= 0 and left < calls[0] < right < calls[1] < restore < compare,
          "the X delta is saved across both OSAPI_KEY_DOWN calls",
          got=(push, left, calls, restore, compare),
          want="push AX before the first scancode load; pop AX before report compare",
          why="AL is the key query input and shares AX with the mouse's horizontal delta; "
              "without the bank, the right-button scan 79h becomes a +121 cursor step")
    x10 = body.find("mov al, P1_REG10")
    x11 = body.find("mov al, P1_REG11")
    check(x10 >= 0 and x11 > x10 and "neg ax" in body[x10:x11]
          and "mov bx, ax" in body[x11:] and "xchg ax, bx" not in body
          and "PC1_AXES_DOS" not in src,
          "the shipped driver maps the DOS reference axes: -10h is X, 11h is Y",
          why="the field PC1 confirmed the DOS mapping; the default build is what every system disk ships")
    accel = re.search(r"(?ms)^%macro P1_ACCEL 1\s*(.*?)^%endmacro", src)
    check(accel is not None and "cmp dx, 2" in accel.group(1)
          and "shl %1, 1" in accel.group(1),
          "the DOS threshold-2 acceleration is retained",
          why="the normal driver should speed up larger quadrature deltas as Simone's DOS driver does")
    check(body.count("P1_ACCEL ") == 2,
          "both axes use the DOS acceleration in the normal arm",
          got=body.count("P1_ACCEL "), want=2,
          why="accelerating only one axis makes diagonal movement skew")
    attach = src.split("p1_entry:", 1)[1].split("p1_ready:", 1)[0]
    check("mov al, P1_LEFT" in attach and "call OSAPI_KEY_DOWN" in attach,
          "PC1 attach arms the kernel scancode map before mouse button input",
          why="the PC1's first button press must be visible to the worker")
    scan = re.search(r"(?ms)^%macro KBM_SCAN 1-2\s*(.*?)^%endmacro", ksrc)
    # The filter is three compares, or (kernel size pass 21) ONE unsigned
    # range test over the three consecutive codes: AH = AL - KBM_PC1_L, then
    # `cmp ah, KBM_PC1_R - KBM_PC1_L / jbe .pc1eat` - which is only right
    # while the codes stay consecutive, so the macro must assert that.
    body = scan.group(1) if scan is not None else ""
    first = body.find("cmp al, KBM_PC1_L")
    ranged = (first < 0 and "mov ah, al" in body
              # Since SPEC.md 9.15.1 the range's first code is the driver's:
              # DS is the row's image for the one read, and bit 7 is masked
              # so a release goes with its press
              and re.search(r"push ds\b.*\n\s*mov ds, \[pc1_row\+DRVR_SEG\].*\n"
                            r"\s*mov ah, al\b.*\n\s*and ah, 0x7F\b.*\n"
                            r"\s*sub ah, \[KBM_P1EAT\].*\n\s*pop ds\b.*\n"
                            r"\s*cmp ah, KBM_PC1_R - KBM_PC1_L\b.*\n"
                            r"\s*jbe \.pc1eat", body) is not None
              and re.search(r"%if KBM_PC1_M - KBM_PC1_L != 1 \|\| KBM_PC1_R - KBM_PC1_M != 1\s*"
                            r"\n\s*%error", body) is not None)
    if ranged:
        first = body.find("sub ah, [KBM_P1EAT]")
    check(scan is not None
          and body.find("call kbd_track") < first < body.find("cmp byte [mou_ptr], 0")
          and "%ifnidn %2, mem" not in body
          and ("je .pc1eat" in body or ranged),
          "PC1 filtering runs before KBM_SCAN's chain exits in both scan forms",
          why="the XT uses the shared `mem` expansion in kern_big; neither scan form may bypass the filter")
    # The eat path from .pc1eat to .chain. A KBD_I15 kernel shares its tail
    # (.kleat) with the AT's INT 15h AH=4Fh hook, which tests kbm_ivec ONLY
    # to pick that frame (0x54) and otherwise falls through to the XT
    # acknowledge below; that arm is checked for its guard and then
    # removed, so what remains is exactly what the XT's INT 09h runs.
    # Since kernel size pass 21 the eat path is the KBM_EAT macro, expanded
    # AFTER the chain on every kernel (.pc1eat's KBD_DIAG mark just above it
    # on the OS88_DRIVERS kernels) so that .selfchain shares its EOI tail and
    # nothing falls into it: read the expansion in its place.
    kfilter = re.search(r"(?ms)^\.pc1eat:\s*(.*?^\s+KBM_EAT\b[^\n]*$)", ksrc)
    eat = re.search(r"(?ms)^%macro KBM_EAT 0\s*(.*?)^%endmacro", ksrc)
    if kfilter is not None and eat is not None and re.search(
            r"(?m)^\s+KBM_EAT\b", kfilter.group(1)):
        kfilter = re.search(r"(?ms)(.*)", re.sub(
            r"(?m)^\s+KBM_EAT\b.*$", lambda _: eat.group(1), kfilter.group(1)))
    if kfilter is not None:
        i15 = re.search(r"(?ms)^%ifdef KBD_I15\s*(.*?)^%endif",
                        kfilter.group(1).split(".kleat:", 1)[-1])
        check(i15 is None or ("cmp byte [kbm_ivec], 0x54" in i15.group(1)
                              and "jne .klxt" in i15.group(1)),
              "the AT INT 15h arm of .kleat is taken only for vector 54h",
              why="an XT INT 09h scan must reach the 8255 acknowledge, never the AT frame")
        kfilter = re.search(r"(?ms)(.*)", re.sub(
            r"(?ms)^%ifdef KBD_I15\s*.*?^%endif", "", kfilter.group(1)))
    # KBM_SCAN's keypad-5 arm ENDS BY FALLING THROUGH, and the BIOS must get
    # the key (SPEC.md 9.6.4, 9.15), so what follows the expansion in kbm_isr
    # is .chain and nothing else. From #371 until the owner's fix in kernel
    # size pass 21 the PC1 eat tail sat there on the OS88_DRIVERS kernels and
    # swallowed keypad 5 - on kern_big, kern_emu and kern_mega, not kern_small.
    isr = re.search(r"(?ms)^kbm_isr:(.*?)^kbm_i15:", ksrc)
    fall = isr and isr.group(1).rsplit("KBM_SCAN .chain", 1)[-1].split(
        "\n.chain:", 1)[0]
    check(fall is not None and "\n.chain:" in isr.group(1)
          and not re.search(r"KBM_EAT|\.pc1eat|\biret\b|\bout\b",
                            re.sub(r"(?m);.*$", "", fall)),
          "keypad 5 falls from KBM_SCAN straight into .chain",
          why="the keyboard mouse's button press is the BIOS's key too; an eat "
              "tail between KBM_SCAN and .chain acknowledges it and drops it")
    check(kfilter is not None
          and "in  al, 0x61" in kfilter.group(1)
          and "or  al, 0x80" in kfilter.group(1)
          and "out 0x61, al" in kfilter.group(1)
          and "out 0x20, al" in kfilter.group(1) and "iret" in kfilter.group(1)
          and "kbm_ivec" not in kfilter.group(1)
          and scan is not None and "[pc1_row+DRVR_SEG]" in scan.group(1)
          and all(x in scan.group(1) for x in ("KBM_PC1_L", "KBM_PC1_M", "KBM_PC1_R")),
          "the kernel consumes PC1 button scans on the XT INT 09h path",
          why="the PC1's 8255 requires a port-61h acknowledge before IRQ1's EOI; its buttons must not reach the BIOS key queue")

    # --- the Amstrad PC1512/PC1640 half (SPEC.md 9.15.1) --------------------
    def equ(text, name):
        m = re.search(r"(?m)^%s\s+equ\s+(0x[0-9A-Fa-f]+|\d+)" % name, text)
        return int(m.group(1), 0) if m else None
    check(equ(src, "P1_EATOFF") is not None
          and equ(src, "P1_EATOFF") == equ(ksrc, "KBM_P1EAT")
          and re.search(r"(?m)^p1_eatlo:\s+db P1_LEFT\b", src) is not None
          and "%if p1_eatlo - $$ != P1_EATOFF" in src,
          "the driver's eat-range byte sits where the kernel reads it",
          got=(equ(src, "P1_EATOFF"), equ(ksrc, "KBM_P1EAT")),
          why="KBM_SCAN reads [KBM_P1EAT] out of the driver's image; a moved byte "
              "makes the kernel eat whichever three keys the stray byte names")
    check((equ(src, "AM_LEFT"), equ(src, "AM_RIGHT"), equ(src, "AM_XPORT"),
           equ(src, "AM_YPORT")) == (0x7E, 0x7D, 0x78, 0x7A),
          "the Amstrad codes and ports are the documented ones",
          got=(equ(src, "AM_LEFT"), equ(src, "AM_RIGHT"),
               equ(src, "AM_XPORT"), equ(src, "AM_YPORT")),
          want="left 7Eh, right 7Dh, X 78h, Y 7Ah",
          why="PC1512 Technical Reference Manual; MAME's and 86Box's machine models agree")
    ams = attach.split(".amstrad:", 1)[-1].split(".refuse:", 1)[0]
    i15 = ams.find("int 0x15")
    first_port = min([x for x in (ams.find("out AM_XPORT"), ams.find("out AM_YPORT"),
                                  ams.find("in al, AM_")) if x >= 0] or [-1])
    check(".amstrad:" in attach and "mov ah, 0x06" in ams and 0 <= i15 < first_port
          and "xor bx, bx" in ams[:i15] and "jz .refuse" in ams
          and "mov byte [p1_eatlo], AM_RIGHT" in ams
          and "mov word [p1_lbtn], AM_LEFT | (AM_RIGHT << 8)" in ams
          and re.search(r"(?m)^p1_lbtn:.*\n^p1_rbtn:", src) is not None,
          "Amstrad attach identifies the ROS before touching a port, then retargets the eat range",
          why="78h/7Ah are not the mouse on any other machine; and a 77h-79h filter on an "
              "Amstrad eats its joystick's fire buttons and one direction")
    amss = m.group(1).split(".amstrad:", 1)[-1].split(".moved:", 1)[0]
    check(re.search(r"in al, AM_XPORT\s*\n\s*out AM_XPORT, al", amss) is not None
          and re.search(r"in al, AM_YPORT\s*\n\s*out AM_YPORT, al", amss) is not None
          and re.search(r"in al, AM_YPORT[\s\S]*?cbw\s*\n\s*neg ax\s*\n\s*mov bx, ax", amss)
          is not None,
          "the Amstrad counters are cleared after each read, and Y is negated",
          why="the counters accumulate until written; the Amstrad's Y grows upwards")
    done("t_pc1mouse")


if __name__ == "__main__":
    main()
