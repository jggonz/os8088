#!/usr/bin/env python3
"""Run the same transient through RunCPM's two .COM loaders on a V20."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from arcimport import fat_cat
from cmemmove import pkg_seg, pkg_syms, u16
import os88marty
import os88ui

# ADI 1 gives A=3, even parity on the 8080 and no Z80 signed overflow.
# The subsequent code modifies its own next MVI, round-trips PSW, uses a
# conditional call/return and blocks in BDOS 1 before returning to the CCP.
SOURCE = """
org 100h
db 00eh,248,0cdh,5,0, 022h,0,80h        ; BDOS uptime, SHLD 8000h
db 00eh,32, 0afh                         ; 32 passes, A=0
outer: db 006h,0                         ; B=0 means 256 iterations
inner: db 080h,007h,005h,0c2h            ; ADD B / RLC / DCR B / JNZ
dw inner
db 00dh,0c2h                             ; DCR C / JNZ
dw outer
db 032h,4,80h, 00eh,248,0cdh,5,0, 022h,2,80h
db 03eh,2, 0c6h,1, 0e2h
dw z80                       ; JPO z80
db 03eh,42h, 032h
dw immediate
db 03eh                      ; MVI A, self-modified operand
immediate: db 0
db 0feh,42h, 0c2h
dw fail
db 0f5h, 0afh, 0f1h, 0cch    ; PUSH PSW, XRA A, POP PSW, CZ subroutine
dw subroutine
db 0feh,66h,0c2h             ; CPI 66h / JNZ fail
dw fail
db 011h
dw native
db 0c3h
dw print
subroutine: db 03eh,66h,0c8h ; MVI A,66h / RZ
fail: db 011h
dw wrong
db 0c3h
dw print
z80: db 011h
dw interpreted
print: db 00eh,9,0cdh,5,0, 00eh,1,0cdh,5,0, 0c9h
native: db '8080 result$'
interpreted: db 'Z80 result$'
wrong: db 'wrong result$'
"""


def check(disk, machine, native, syms):
    with os88ui.boot("build/os8088-360.img", apps=str(disk), machine=machine,
                     quick=True) as ui:
        m = ui.m
        tier, feat = m.read(ui.sym("cpu_tier"), 2)
        assert tier == 0 and bool(feat & 0x20) == native, (tier, feat)
        ui.path("B:/RUNCPM.O88")
        seg = pkg_seg(m, ui.sym, "RunCPM")[0]

        def field(name):
            return u16(m.read(seg * 16 + syms[name], 2))

        def screen():
            return bytes(m.read(seg * 16 + syms["_rc_ch"], 80 * 25))

        def wait_for(pred, what):
            os88marty.until(m, lambda _: pred(), what, poll=0.1, guest=100)

        def alt(key):
            m.key("AltLeft", down=True, up=False)
            try:
                m.key("Key" + key)
            finally:
                m.key("AltLeft", down=False, up=True)

        wait_for(lambda: field("_rc_mode") == 3, "blocked CCP")
        banner = b"NEC V20/V30 (Alt-N: native 8080)" if native else b"CPU is 8086 native"
        assert banner in screen(), banner
        def vectors():
            return tuple(bytes(m.read(n * 4, 4)) for n in (6, 0x60, 0x61, 0x90))

        original_vectors = vectors()
        if native:
            # A NEC signature alone cannot establish that BRKEM works.
            # Make the optional instruction a NOP just in this disposable
            # instance. The loader must refuse, then work with it restored.
            site = seg * 16 + syms["_rc_has8080.resume"] - 3
            opcode = bytes(m.read(site, 3))
            assert opcode == bytes.fromhex("0f ff 90")
            m.write(site, b"\x90" * 3)
            alt("N")
            ui.wait_toast(says="Needs NEC V20/V30")
            assert field("_rc_ldmode") == 0 and vectors() == original_vectors
            m.write(site, opcode)

        expected = 0
        for _ in range(32):
            for b in range(0, -256, -1):
                expected = (expected + b) & 255
                expected = ((expected << 1) | (expected >> 7)) & 255
        for key, result in [("N", b"8080 result"), ("L", b"Z80 result")]:
            alt(key)
            if key == "N" and not native:
                ui.wait_toast(says="Needs NEC V20/V30")
                assert field("_rc_ldmode") == 0
                continue
            wait_for(lambda: field("_rc_ldmode") == 1, "load prompt")
            m.type_text("probe\n")
            wait_for(lambda: result in screen() and field("_rc_mode") == 3,
                     "parity branch and blocked BDOS read: " + result.decode())
            timing = m.read(field("_rc_zseg") * 16 + 0x8000, 5)
            assert timing[4] == expected, (timing[4], expected)
            print(machine, result.decode(), "8192 iterations:",
                  (u16(timing, 2) - u16(timing)) & 65535, "guest ms", flush=True)
            assert field("_rc_native") == (key == "N")
            assert vectors() == original_vectors
            m.type_text("x")
            wait_for(lambda: field("_rc_native") == 0 and
                     screen().count(b"A>") >= (3 if native and key == "L" else 2)
                     and field("_rc_mode") == 3, "warm boot")
        if native:
            alt("N")
            wait_for(lambda: field("_rc_ldmode") == 1, "second native launch")
            m.type_text("bad\n")
            wait_for(lambda: b"Unsupported 8080 opcode" in screen() and
                     field("_rc_mode") == 3, "rejected opcode and warm boot")
            assert vectors() == original_vectors

            alt("N")
            wait_for(lambda: field("_rc_ldmode") == 1, "PIP load prompt")
            m.type_text("pip\n")
            wait_for(lambda: field("_rc_native") and field("_rc_mode") == 3,
                     "Digital Research PIP command prompt")
            m.type_text("copy.com=probe.com[o]\n")
            wait_for(lambda: screen().count(b"*") >= 2 and field("_rc_mode") == 3,
                     "PIP completes the binary file copy")
            m.type_text("\n")
            wait_for(lambda: not field("_rc_native") and field("_rc_mode") == 3,
                     "PIP returns to CCP")
            back = disk.with_name("written.img")
            m.flush(1, str(back))
            saved = fat_cat(back, "A/0/COPY.COM")
            original = fat_cat(disk, "A/0/PROBE.COM")
            assert saved == original + b"\x1a" * (-len(original) % 128)
        print(machine, "passed", flush=True)


def main():
    os.chdir(ROOT)
    syms = pkg_syms("apps/runcpm/runcpm.asm")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)
        (path / "probe.asm").write_text(SOURCE)
        subprocess.run(["nasm", "-f", "bin", "-o", path / "PROBE.COM",
                        path / "probe.asm"], check=True)
        (path / "BAD.COM").write_bytes(bytes.fromhex("ed fd"))
        disk = path / "apps.img"
        subprocess.run([sys.executable, "tools/os88disk.py", "-o", disk,
                        "--size", "360", "--deep-folders", "build/runcpm.o88",
                        "A/0:" + str(path / "PROBE.COM"),
                        "A/0:" + str(path / "BAD.COM"),
                        "A/0:build/runcpm-disk/A/0/PIP.COM"], check=True)
        check(disk, "os8088_5150_herc_hdd_v20_gla", True, syms)
        check(disk, "os8088_5150_cga_gla", False, syms)


if __name__ == "__main__":
    main()
