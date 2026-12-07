#!/usr/bin/env python3
"""TELNET over a real serial port via OSAPI_SERIAL / SERIAL.DRV (SPEC.md 70.14).

Boots build/os8088.img in QEMU with NO network driver loaded: COM1 holds the
serial mouse (`msmouse`) and COM2 is attached to a Unix domain socket driven by
this script as the remote serial peer.

Verifies on the glass:
  1. Unsupported baud (`COM2:300`) is refused cleanly (`Unsupported baud`).
  2. Naming the mouse's own port (`COM1:9600`) is refused (`Mouse is on port`)
     and leaves the mouse working.
  3. The Serial menu exposes Connect COM1, Connect COM2, Baud: 9600, Local Echo.
  4. Serial > Connect COM2 fills the host box (`COM2:9600`), leases COM2
     (`ser_row == 2`), greys Connect COM1/COM2, and shows `COM2 9600 8N1`.
  5. Bidirectional raw 8-bit serial I/O: ANSI colour + literal 0xFF (proving
     RFC 854 IAC is bypassed!) renders accurately in `con_scr`, and typed keys
     (printable + Return -> bare CR + Up arrow) arrive verbatim on COM2.
  6. Local Echo toggles on/off and echoes typed keys into `con_scr` without
     peer echo.
  7. Full Screen (`^]`) works over serial (receiving bytes into text VRAM) and
     returns to the window with the serial lease intact.
  8. Clicking Close releases the SERIAL.DRV lease (`ser_row == 0xFFFF`),
     un-greys Connect COM1/COM2, and leaves the mouse working.
  9. Reconnecting via host box (`com2:2400`) opens COM2 at divisor 48 (2400
     baud) and exchanges data.
 10. A hostname beginning with `com1.` (`com1.example.com`) still routes to
     TCP (`te_ser == 0`, `No link driver`).
"""
import argparse
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import dispcp
import os88fixture
import os88qemu
from telansi import Mouse, Qemu, S, SOCK, qmp, settle, te_syms, typetext, u16, wait_desktop

CON_COLS = 80
CON_ROWS = 25
CON_SCRSZ = CON_COLS * CON_ROWS * 2

TS_IDLE, TS_OPEN, TS_WAIT, TS_UP, TS_DOWN, TS_ERR = range(6)


def say(msg):
    print("telser: " + msg, flush=True)


def pick_menu(mo, m, x, y_bar, y_item):
    """Press on the menu bar, drag onto y_item, release (press-drag-release)."""
    mo.to(x, y_bar)
    qmp("mouse_button 1")
    os88qemu.acted(m, lambda: m.read(S("menu_dropd"), 1)[0] != 0,
                   secs=4, what="menu dropdown", poll=0.05)
    mo.to(x, y_item)
    os88qemu.pace(m, 0.15)
    qmp("mouse_button 0")
    os88qemu.acted(m, lambda: m.read(S("menu_dropd"), 1)[0] == 0,
                   secs=4, what="menu close", poll=0.05)
    settle(m)


def clear_field(n=24):
    qmp("sendkey end")
    for _ in range(n):
        qmp("sendkey backspace")


class SerialPeer:
    """Connects to QEMU's COM2 Unix socket, buffers RX bytes, sends TX bytes."""

    def __init__(self, path):
        self.path = path
        self.sock = None
        self.rx = bytearray()
        self.lock = threading.Lock()
        self.stop = False
        self.th = None

    def connect(self, timeout=15.0):
        # QEMU makes this socket as it starts, before the guest runs a tick,
        # so there is no guest clock to wait on yet
        deadline = time.time() + timeout  # host: QEMU's own socket file
        while time.time() < deadline:  # host: the same wait, its test
            if os.path.exists(self.path):
                try:
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.connect(self.path)
                    s.settimeout(0.1)
                    self.sock = s
                    self.th = threading.Thread(target=self._loop, daemon=True)
                    self.th.start()
                    return
                except OSError:
                    pass
            time.sleep(0.05)
        raise RuntimeError("COM2 socket did not appear at %s" % self.path)

    def _loop(self):
        while not self.stop:
            try:
                data = self.sock.recv(256)
                if not data:
                    break
                with self.lock:
                    self.rx.extend(data)
            except socket.timeout:
                continue
            except OSError:
                break

    def send(self, data):
        self.sock.sendall(data)

    def take(self):
        with self.lock:
            out = bytes(self.rx)
            self.rx.clear()
            return out

    def wait_rx(self, m, want, secs=10.0, what=None):
        """What has arrived once `want` is in it - or once the GUEST has run
        `secs` without sending it (os88qemu.acted's budget, not the host's)."""
        def seen():
            with self.lock:
                return want in self.rx
        os88qemu.acted(m, seen, secs=secs, what=what or "%r on COM2" % want)
        with self.lock:
            return bytes(self.rx)

    def close(self):
        self.stop = True
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass


def row_text(scr, r):
    base = r * CON_COLS * 2
    return bytes(scr[base + c * 2] for c in range(CON_COLS))


def row_attrs(scr, r):
    base = r * CON_COLS * 2
    return bytes(scr[base + c * 2 + 1] for c in range(CON_COLS))


def find_menu_cell(m, name):
    """Return (x_mid, b0) for a menu bar cell by title (SPEC.md 12)."""
    MB_ENTSZ, MB_XL, MB_XR, MB_SEG, KSEG = 12, 6, 8, 10, 0x0060
    for c in range(7):
        b0 = S("menu_bar") + c * MB_ENTSZ
        t = u16(m.read(b0, 2))
        xl = u16(m.read(b0 + MB_XL, 2))
        xr = u16(m.read(b0 + MB_XR, 2))
        seg = u16(m.read(b0 + MB_SEG, 2)) or KSEG
        if t and xr > xl:
            title = m.readseg(seg, t, 16).split(b"\0")[0].decode("latin-1")
            if title.lower() == name.lower():
                return (xl + xr) // 2, b0
    return None, None


def screendump(sock, path):
    """Capture QEMU's framebuffer to PNG via tools/shot.py."""
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "shot.py"),
                    sock, os.path.abspath(path)], check=True, cwd=ROOT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", default=None,
                    help="save a PNG of the connected serial session")
    ap.add_argument("--menu-shot", default=None,
                    help="save a PNG with the Serial menu open")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()

    os88fixture.need("build/os8088.img", "build/apps.img")
    sy = te_syms()
    for n in ("con_scr", "te_state", "te_ser", "te_ser_open", "te_ser_div",
              "te_ser_req", "te_serstat", "te_msg", "te_hbuf", "te_btn",
              "te_line", "te_echo", "te_txm", "con_tseg", "te_i_ser",
              "te_it_baud"):
        if n not in sy:
            sys.exit("telser: missing symbol %s" % n)

    ser_dir = tempfile.mkdtemp(dir="/tmp", prefix="telser-com2-")
    ser_sock = os.path.join(ser_dir, "com2.sock")
    peer = SerialPeer(ser_sock)

    inst = os88qemu.make_test(
        "TESTIMG=build/os8088.img",
        "TESTAPPS=build/apps.img",
        extra=("-chardev", "socket,id=s1,path=%s,server=on,wait=off" % ser_sock,
               "-serial", "chardev:s1"),
    )
    m = Qemu(inst.sock)
    mo = Mouse()
    fails = []

    def check(ok, msg):
        if not ok:
            fails.append(msg)
            say("FAIL: " + msg)
        else:
            say("ok: " + msg)

    try:
        peer.connect()
        wait_desktop(m, "A")
        dispcp.open_drive(m, mo, S, settle, "A")
        wins = dispcp.win_list(m, S)
        wx, wy = dispcp.win_rect(m, S, wins[-1])[:2]
        dispcp.open_named(m, mo, S, settle, wx, wy, "APPS")
        dispcp.open_named(m, mo, S, settle, wx, wy, "TELNET.O88")
        wins2 = dispcp.win_list(m, S)
        if len(wins2) <= len(wins):
            sys.exit("telser: TELNET.O88 did not open a window")
        tw = wins2[-1]
        rec = m.read(S("wm_wins") + tw * dispcp.WIN_SIZE, dispcp.WIN_SIZE)
        pseg = u16(rec, dispcp.W_SEG)
        say("telnet at %04X" % pseg)

        def rb(n):
            return m.readseg(pseg, sy[n], 1)[0]

        def rw(n):
            return u16(m.readseg(pseg, sy[n], 2))

        def rstr(off, n=32):
            return m.readseg(pseg, off, n).split(b"\0")[0].decode("latin-1")

        def ser_row():
            return u16(m.read(S("ser_row"), 2))

        def rect(name):
            d = m.readseg(pseg, sy[name], 8)
            return u16(d, 0), u16(d, 2), u16(d, 4), u16(d, 6)

        def scr():
            return m.readseg(pseg, sy["con_scr"], CON_SCRSZ)

        def set_host_and_connect(text):
            lx1, ly1, lx2, ly2 = rect("te_line")
            mo.click((lx1 + lx2) // 2, (ly1 + ly2) // 2)
            clear_field(30)
            typetext(text)
            os88qemu.acted(m, lambda: rstr(sy["te_hbuf"], 40) == text,
                           secs=5, what="host box %r" % text)
            qmp("sendkey ret")

        # 1. Unsupported baud refused cleanly
        set_host_and_connect("COM2:300")
        os88qemu.acted(m, lambda: rb("te_state") == TS_ERR, secs=5,
                       what="TS_ERR on COM2:300")
        msg = rstr(rw("te_msg")) if rw("te_msg") else ""
        check(rb("te_state") == TS_ERR and msg == "Unsupported baud"
              and ser_row() == 0xFFFF,
              "1. COM2:300 refused (%r, ser_row=%04X)" % (msg, ser_row()))

        # 2. Mouse port (COM1) refused cleanly and mouse stays alive
        set_host_and_connect("COM1:9600")
        os88qemu.acted(m, lambda: rb("te_state") == TS_ERR
                       and rb("te_ser_req") == 0, secs=8,
                       what="TS_ERR on COM1")
        msg = rstr(rw("te_msg")) if rw("te_msg") else ""
        check(rb("te_state") == TS_ERR and msg == "Mouse is on port"
              and ser_row() == 0xFFFF and rb("te_ser_open") == 0,
              "2. COM1 mouse port refused (%r, ser_row=%04X)" % (msg, ser_row()))

        # 3. Serial menu present and has expected items
        sx, _ = find_menu_cell(m, "Serial")
        check(sx is not None, "3. Serial menu cell found (x=%s)" % sx)
        if sx is None:
            sys.exit("telser: no Serial menu cell")
        baud_lbl = rstr(sy["te_it_baud"], 16)
        check(baud_lbl == "Baud: 9600", "3b. default baud menu label %r" % baud_lbl)

        if a.menu_shot:
            # Open Serial menu and dump screenshot before releasing
            mo.to(sx, 6)
            qmp("mouse_button 1")
            os88qemu.acted(m, lambda: m.read(S("menu_dropd"), 1)[0] != 0,
                           secs=3, what="Serial menu dropdown", poll=0.05)
            screendump(inst.sock, a.menu_shot)
            qmp("mouse_button 0")
            os88qemu.acted(m, lambda: m.read(S("menu_dropd"), 1)[0] == 0,
                           secs=3, what="Serial menu close", poll=0.05)

        # 4. Serial > Connect COM2 (item 1 -> y ~ 20 + 1*16 + 8 = 44)
        pick_menu(mo, m, sx, 6, 44)
        os88qemu.acted(m, lambda: rb("te_state") == TS_UP, secs=10,
                       what="TS_UP via Serial > Connect COM2")
        hbuf = rstr(sy["te_hbuf"], 32)
        stat = rstr(sy["te_serstat"], 16)
        # Check Connect COM1/COM2 menu pointers now point at MENU_DIS (0x01)
        c1_ptr = u16(m.readseg(pseg, sy["te_i_ser"], 2))
        c2_ptr = u16(m.readseg(pseg, sy["te_i_ser"] + 2, 2))
        c1_b0 = m.readseg(pseg, c1_ptr, 1)[0]
        c2_b0 = m.readseg(pseg, c2_ptr, 1)[0]
        check(rb("te_state") == TS_UP and rb("te_ser") == 1
              and rb("te_ser_open") == 1 and ser_row() == 2
              and hbuf == "COM2:9600" and stat == "COM2 9600 8N1"
              and c1_b0 == 1 and c2_b0 == 1,
              "4. Serial > Connect COM2 up (box=%r stat=%r ser_row=%d grey=%d/%d)"
              % (hbuf, stat, ser_row(), c1_b0, c2_b0))

        # 5. Bidirectional raw 8-bit serial I/O (ANSI colour + literal 0xFF)
        peer.take()
        payload = b"HELLO SERIAL\r\n\x1b[1;32mGREEN\x1b[0m\xffEND\r\n"
        peer.send(payload)
        os88qemu.acted(m, lambda: b"END" in row_text(scr(), 1),
                       secs=10, what="serial payload in con_scr")
        s0 = scr()
        r0 = row_text(s0, 0)
        r1 = row_text(s0, 1)
        a1 = row_attrs(s0, 1)
        check(r0.startswith(b"HELLO SERIAL"),
              "5a. row 0 received %r" % r0[:16])
        check(r1[:9] == b"GREEN\xffEND" and all(b == 0x0A for b in a1[:5]),
              "5b. row 1 ANSI green + literal 0xFF (%r attrs=%s)"
              % (r1[:10], a1[:5].hex()))

        if a.shot:
            # Put a nice interactive line on screen for the PR screenshot
            peer.send(b"\x1b[1;36mos8088>\x1b[0m Serial console ready\r\n")
            os88qemu.acted(m, lambda: b"Serial console ready" in row_text(scr(), 2),
                           secs=5, what="prompt line")
            os88qemu.pace(m, 0.4)
            screendump(inst.sock, a.shot)

        # Send keys from guest -> peer: "AT" + Enter (bare CR!) + Up arrow
        typetext("AT")
        qmp("sendkey ret")
        qmp("sendkey up")
        got = peer.wait_rx(m, b"AT\r\x1b[A", secs=8.0)
        check(got == b"AT\r\x1b[A",
              "5c. guest TX verbatim (bare CR + ANSI Up): got %r" % got)

        # 6. Local Echo toggle (item 3 -> y ~ 20 + 3*16 + 8 = 76)
        peer.take()
        pick_menu(mo, m, sx, 6, 76)
        os88qemu.acted(m, lambda: rb("te_echo") == 1, secs=5,
                       what="Local Echo on")
        typetext("XY")
        os88qemu.acted(m, lambda: b"XY" in row_text(scr(), 3)
                       or b"XY" in row_text(scr(), 2),
                       secs=5, what="Local Echo XY in con_scr")
        got_xy = peer.wait_rx(m, b"XY", secs=5.0)
        s_ec = scr()
        check(rb("te_echo") == 1 and got_xy == b"XY"
              and (b"XY" in row_text(s_ec, 2) or b"XY" in row_text(s_ec, 3)),
              "6. Local Echo displayed locally and sent on COM2 (rx=%r)" % got_xy)
        # Toggle Local Echo back off
        pick_menu(mo, m, sx, 6, 76)
        os88qemu.acted(m, lambda: rb("te_echo") == 0, secs=5,
                       what="Local Echo off")

        # 7. Full Screen (^]) works over serial
        qmp("sendkey ctrl-bracket_right")
        os88qemu.acted(m, lambda: rb("te_txm") == 1, secs=5,
                       what="FSX enter")
        peer.send(b"\r\nFSX_OK")
        os88qemu.acted(m, lambda: b"FSX_OK" in scr()[0::2], secs=8,
                       what="FSX serial RX")
        tseg = rw("con_tseg")
        vram = m.readseg(tseg, 0, CON_SCRSZ)
        check(rb("te_txm") == 1 and b"FSX_OK" in vram[0::2],
              "7a. Full Screen received serial data into text VRAM (%04X)" % tseg)
        qmp("sendkey ctrl-bracket_right")
        os88qemu.acted(m, lambda: rb("te_txm") == 0, secs=5,
                       what="FSX leave")
        check(rb("te_txm") == 0 and rb("te_state") == TS_UP and ser_row() == 2,
              "7b. Returned from Full Screen with COM2 lease intact")

        # 8. Close releases SERIAL.DRV lease
        bx1, by1, bx2, by2 = rect("te_btn")
        mo.click((bx1 + bx2) // 2, (by1 + by2) // 2)
        os88qemu.acted(m, lambda: rb("te_state") == TS_DOWN
                       and rb("te_ser_open") == 0 and ser_row() == 0xFFFF,
                       secs=8, what="serial lease closed")
        c1_ptr = u16(m.readseg(pseg, sy["te_i_ser"], 2))
        c1_b0 = m.readseg(pseg, c1_ptr, 1)[0]
        check(rb("te_state") == TS_DOWN and rb("te_ser") == 0
              and rb("te_ser_open") == 0 and ser_row() == 0xFFFF
              and c1_b0 != 1,
              "8. Close released SERIAL.DRV lease (ser_row=%04X, c1_b0=%02X)"
              % (ser_row(), c1_b0))

        # 9. Reconnect via typed lowercase `com2:2400`
        peer.take()
        set_host_and_connect("com2:2400")
        os88qemu.acted(m, lambda: rb("te_state") == TS_UP, secs=10,
                       what="TS_UP on com2:2400")
        stat2 = rstr(sy["te_serstat"], 16)
        div2 = rb("te_ser_div")
        peer.send(b"OK2400")
        os88qemu.acted(m, lambda: b"OK2400" in row_text(scr(), 0),
                       secs=8, what="OK2400 on row 0")
        check(rb("te_state") == TS_UP and div2 == 48 and stat2 == "COM2 2400 8N1"
              and b"OK2400" in row_text(scr(), 0),
              "9. Reconnected at com2:2400 (div=%d stat=%r)" % (div2, stat2))

        # Disconnect again
        bx1, by1, bx2, by2 = rect("te_btn")
        mo.click((bx1 + bx2) // 2, (by1 + by2) // 2)
        os88qemu.acted(m, lambda: rb("te_state") == TS_DOWN
                       and ser_row() == 0xFFFF,
                       secs=8, what="second close")

        # 10. Hostname starting with `com1.` still routes to TCP
        set_host_and_connect("com1.example.com")
        os88qemu.acted(m, lambda: rb("te_state") == TS_ERR, secs=8,
                       what="TS_ERR on TCP com1.example.com")
        msg = rstr(rw("te_msg")) if rw("te_msg") else ""
        check(rb("te_ser") == 0 and msg == "No link driver",
              "10. com1.example.com routed to TCP (%r)" % msg)

    finally:
        peer.close()
        if not a.keep:
            inst.close()
        shutil.rmtree(ser_dir, ignore_errors=True)

    if fails:
        sys.exit("telser: %d failure(s):\n  %s" % (len(fails), "\n  ".join(fails)))
    say("ALL PASSED")


if __name__ == "__main__":
    main()
