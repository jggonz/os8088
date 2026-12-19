#!/usr/bin/env python3
"""MUSIC WIRE end to end over a real card (SPEC.md 147).

    make muswiretest && python3 tests/muswire.py [--keep] [--shots DIR]

A host HTTP server on 8092 plays the proxy: it answers
`/music/v1/list?...` with MWL1 lists it packs itself (SPEC.md 147.3),
`/music/v1/info?id=N` with MWI1 records (147.4) and `/music/v1/get?id=N`
with apps/tracker/beverly.mod - 116,085 bytes, so the module crosses the
16KB piece seven times and the 64KB line once, and every piece is a PAUSE
the UI task writes out and resumes (147.7). The machine is
`make muswiretest`'s: ETHER.DRV wanted by SYSTEM.CFG, MUSWIRE.O88 in
SYSTEM/, and SYSTEM/APPDATA/WIRE.CFG naming 10.0.2.2:8092.

What is asserted, in order:

  1. Music Wire opens from the Disk window (A:\\SYSTEM\\MUSWIRE.O88) and
     fetches Top Downloads page 1 by itself: the host saw exactly
     `GET /music/v1/list?src=tophits&p=1 HTTP/1.0` with Host 10.0.2.2, the
     list holds the 40 records, and the first song's MWI1 was asked for and
     understood.
  2. Down selects the second song and its MWI1 is fetched once it rests.
  3. Next > fetches page 2 (`p=2`) and the list is page 2's.
     3b. Top Rated's page 1 is EMPTY with pages 2 and total 0 (147.3: N = 0
     is not the end of a result): the list is empty, Next stays live, and
     Next fetches `src=topscore&p=2` - two unrated (0xFF), channels-0 songs.
  4. A GENRES row (Chiptune) fetches `src=genre&p=1&q=54`.
  5. Typing in the search field and Enter fetch `src=search&p=1&q=space+debris`
     - the space encoded as '+' (147.2).
     5b. Song 2's /get answers 415 (an 8-channel .MOD, 147.2): the LCD says
     `Not a 4-channel module`, and no partial file is left on B:.
  6. Download... opens the Save chooser, which is walked to B:, and the
     module lands there BYTE-IDENTICAL under the LIST record's name,
     BEVERLY1.MOD - twelve bytes with no NUL, where the MWI1 says
     BEVERLY.MOD (147.3) - though the MWI1's size is the archive's KB times
     1,024 and not the length (147.4); read back on the host by an
     independent FAT12 reader after `quit`.
  7. Play opens it in Tracker through OSAPI_PKG_START's document arm with
     an empty program name - the .MOD association (kernel/assoc.inc) - and a
     window titled `Tracker` appears.
  8. LIBRARY > Downloaded lists the file the download wrote.
  9. A list whose length is not 16+64N is REFUSED (147.3): Chiptune is
     answered one byte long - still inside the claim, so it is the length
     rule and not the client's ceiling that refuses it - and the list stays
     empty with the LCD saying `Music Wire list not understood`.
 10. Booted with no network card, the window says `No network` and asks
     nothing (147.8): [mw_nodrv] is set, Download..., Play, Prev and Next are
     grey, and the host saw no request.

MUSWIRE_SHOTS=<dir> (or --shots) writes a screenshot per step.
MUSWIRE_BREAK=list makes the fixture's FIRST list one byte long, which
assertion 1 must then report - the deliberate failure that proves the check.
"""
import argparse
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, HERE)
os.chdir(ROOT)
import dispcp                                              # noqa: E402
import os88sym                                             # noqa: E402
import os88qemu                                            # noqa: E402
import os88geom                                            # noqa: E402
import os88build                                           # noqa: E402
import os88fixture                                         # noqa: E402
import thewire                                             # noqa: E402

S = os88sym.linear
PORT = 8092
HERCSEG = 0xB800                        # --video herc: tests/wireshort.py's
SYSIMG = "build/muswire.img"
DATIMG = os.path.join(os88qemu.RUNDIR, "muswiredata.img")
MOD = os.path.join(ROOT, "apps", "tracker", "beverly.mod")

WS_DONE, WS_FAIL = 7, 8                 # muswire.asm's WS_*, The Wire's
MWB_DL, MWB_PLAY, MWB_PREV, MWB_NEXT = 3, 4, 5, 6
ROW_CHIP, ROW_LIB = 8, 26               # mwtxt.inc's source rows
ROW_DEMO = 9                            # Demo Style, q=55: PLAY FROM MEMORY's
                                        # songs (147.11)
MEMA, MEMB, MEMBIG, MEMC, MEMD = 700001, 700002, 700003, 700004, 700005
RD_ROW, DRVR_SZ, DRVR_SEG = 3, 16, 2    # drv_tab's RAM disk row (rdup.py)
RD_MAXENT, RDE_SZ, RD_CEND = 96, 24, 0xFFFF     # rdabi.inc
DLID = 777001                           # the song the download fetches
BADID = 500300                          # ...and the one /get answers 415
ROW_RATED = 3                           # Top Rated: an EMPTY page 1 of 2
TITLE_H = 18
CH_SAVE, CH_DRIVE = 0, 2
VOL_B = 1
MWL_COMPACT = 2                         # muswire.asm's compact layout...
MW_CBARH, MW_CSTX1, MW_CSTX2 = 14, 264, 441   # ...its band and Store: chooser


_T0 = time.time()


def say(*a):
    if os.environ.get("MUSWIRE_TIME"):
        a = ("%6.1f" % (time.time() - _T0),) + a
    print(*a)
    sys.stdout.flush()


def u16(b, i=0):
    return b[i] | (b[i + 1] << 8)


# =============================================================================
# THE FIXTURE - MWL1 and MWI1 packed here, to SPEC.md 147.3 / 147.4
# =============================================================================
def pad(s, n):
    b = s.encode("ascii")[:n - 1]
    return b + b"\0" * (n - len(b))


def name83(s):
    """147.3's 8.3 field: NUL-padded only when SHORTER - 'BEVERLY1.MOD'
    fills all twelve bytes and has no NUL at all."""
    b = s.encode("ascii")[:12]
    return b + b"\0" * (12 - len(b))


def mwl1(recs, page, pages, total):
    out = bytearray(b"MWL1" + bytes([1, len(recs)])
                    + struct.pack("<HHH", page, pages, total) + b"\0" * 4)
    for r in recs:
        out += struct.pack("<I", r["id"]) + pad(r["title"], 32) \
            + name83(r.get("lfile", r["file"])) \
            + bytes([r["rate"], r.get("chans", 4)]) \
            + struct.pack("<H", (r["size"] + 1023) // 1024) \
            + pad(r["artist"], 12)
    assert len(out) == 16 + 64 * len(recs)
    return bytes(out)


def mwi1(r, exact=False):
    size = r["size"] if exact else (r["size"] + 1023) // 1024 * 1024
    out = (b"MWI1" + struct.pack("<I", r["id"]) + pad(r["title"], 32)
           + pad(r["artist"], 24) + pad(r["genre"], 24) + name83(r["file"])
           + struct.pack("<II", size, r["dls"])
           + bytes([r.get("chans", 4), r["rate"], 1, 0]) + struct.pack("<I", 3) + b"\0" * 12)
    out += b"".join(("%-32s" % ("line %d of the song text" % i))
                    .encode("ascii") for i in range(4))
    assert len(out) == 256
    return out


def song(i, prefix, size=40000):
    return {"id": 500000 + i, "title": "%s song number %d" % (prefix, i),
            "file": ("%s%d.MOD" % (prefix[:4].upper(), i))[:12],
            "rate": i % 11, "size": size, "artist": "artist%d" % i,
            "genre": "Chiptune", "dls": 1000 + i}


def synth_mod(title, size, seed):
    """A 4-channel ProTracker module of exactly `size` bytes that Tracker
    loads (apps/tracker/trkplay.inc's mp_load): one sample of seeded noise,
    one pattern, one note - bytes nothing else could produce, so a copy
    that came from the wrong place cannot match."""
    import random
    nsamp = size - 1084 - 1024
    assert nsamp > 0 and nsamp % 2 == 0
    h = bytearray(title.encode("ascii")[:20].ljust(20, b"\0"))
    h += b"noise".ljust(22, b"\0") + struct.pack(">HBBHH", nsamp // 2, 0, 64,
                                                  0, 1)
    for _ in range(30):
        h += b"\0" * 22 + struct.pack(">HBBHH", 0, 0, 0, 0, 1)
    h += bytes([1, 0]) + b"\0" * 128 + b"M.K."
    assert len(h) == 1084
    pat = bytearray(1024)
    pat[0:4] = bytes([0x01, 0xAC, 0x10, 0x00])      # C-2, sample 1
    data = random.Random(seed).randbytes(nsamp)
    out = bytes(h) + bytes(pat) + data
    assert len(out) == size
    return out


def fixture():
    mod = open(MOD, "rb").read()
    top1 = [song(i, "Top") for i in range(40)]
    top2 = [song(100 + i, "Two") for i in range(40)]
    chip = [song(200 + i, "Chip") for i in range(7)]
    # THE LIST'S NAME IS THE ONE SAVED (147.3): BEVERLY1.MOD fills its twelve
    # bytes with no NUL, and the MWI1 says the bare BEVERLY.MOD; the MWI1's
    # size is the archive's KB times 1,024, an upper bound and not the length
    # (147.4) - the body is 116,085 and the record says 116,736
    srch = [{"id": DLID, "title": "Beverly Hills Cop", "file": "BEVERLY.MOD",
             "lfile": "BEVERLY1.MOD",
             "rate": 8, "size": len(mod), "artist": "Hubbard",
             "genre": "Video Game", "dls": 4242}] + \
        [song(300 + i, "Space") for i in range(2)]
    # TOP RATED: page 1 holds no MOD and is not the end (N = 0, pages 2,
    # total 0 = not known); page 2 an unrated 8-channel one (rating 0xFF,
    # channels 0 = not known)
    rated = [dict(song(400 + i, "Rated"), rate=0xFF, chans=0)
             for i in range(2)]
    lists = {"/music/v1/list?src=tophits&p=1": mwl1(top1, 1, 3, 120),
             "/music/v1/list?src=tophits&p=2": mwl1(top2, 2, 3, 120),
             "/music/v1/list?src=genre&p=1&q=54": mwl1(chip, 1, 1, 7),
             "/music/v1/list?src=search&p=1&q=space+debris":
                 mwl1(srch, 1, 1, 3),
             "/music/v1/list?src=topscore&p=1": mwl1([], 1, 2, 0),
             "/music/v1/list?src=topscore&p=2": mwl1(rated, 2, 2, 0)}
    served = dict(lists)
    for r in top1 + top2 + chip + srch + rated:
        served["/music/v1/info?id=%d" % r["id"]] = mwi1(r)
    served["/music/v1/get?id=%d" % DLID] = mod
    served["/music/v1/get?id=%d" % BADID] = 415     # an 8-channel .MOD
    # PLAY FROM MEMORY (147.11), Demo Style's page: synthetic modules whose
    # MWI1 size is EXACT. B is bigger than the store A's Play mounts, so B's
    # Play gives that store back and mounts a bigger one; BIG says 900,000
    # bytes (under MW_MAXGET, over any 640KB machine's 2 x need + MW_TRKKB)
    # and is never served; C's Play mounts a 16KB store (9 KB + 1, rounded)
    # that D - a user's Download... - then shares, so B finds it held and
    # full
    mems = {MEMA: synth_mod("MEMPLAY A", 30000, 1471), MEMB: synth_mod(
        "MEMPLAY B", 60000, 1472), MEMC: synth_mod("MEMPLAY C", 9000, 1473),
        MEMD: synth_mod("MEMPLAY D", 3000, 1474)}
    demo = [{"id": i, "title": "Memory song %s" % t, "file": "MEM%s.MOD" % t,
             "rate": 5, "size": len(mems[i]) if i in mems else 900000,
             "artist": "fixture", "genre": "Demo Style", "dls": 7}
            for i, t in ((MEMA, "A"), (MEMB, "B"), (MEMBIG, "BIG"),
                         (MEMC, "C"), (MEMD, "D"))]
    served["/music/v1/list?src=genre&p=1&q=55"] = mwl1(demo, 1, 1, 5)
    for r in demo:
        served["/music/v1/info?id=%d" % r["id"]] = mwi1(r, exact=True)
    for i, b in mems.items():
        served["/music/v1/get?id=%d" % i] = b
    return served, top1, top2, chip, srch, mod, mems


class Server(threading.Thread):
    """tests/thewire.py's server, on the Music Wire paths. A thread per
    connection; `asked` keeps every request line in order."""

    def __init__(self, files):
        threading.Thread.__init__(self, daemon=True)
        self.files = files
        self.asked = []
        self.broken = set()             # paths answered one byte long
        self.slow = set()               # ...and paths answered 2KB a tenth
        self.fuse = 0.5                 # hangup(): the edge's reset, shorter
        self.s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        os88qemu.lease_port(PORT)
        self.s.bind(("0.0.0.0", PORT))
        self.s.listen(4)

    def run(self):
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(c,),
                             daemon=True).start()

    def serve(self, c):
        c.settimeout(60)
        try:
            req = b""
            while b"\r\n\r\n" not in req and len(req) < 4096:
                b = c.recv(1024)
                if not b:
                    break
                req += b
            self.asked.append(req)
            line = req.split(b"\r\n")[0].decode("latin1", "replace")
            path = line.split(" ")[1] if " " in line else ""
            body = self.files.get(path)
            if isinstance(body, int):
                c.sendall(b"HTTP/1.0 %d Nope\r\nContent-Type: text/plain"
                          b"\r\nContent-Length: 4\r\n\r\nnope" % body)
                return
            if body is not None and path in self.broken:
                body = body + b"\0"
            if body is None:
                c.sendall(b"HTTP/1.0 404 Not Found\r\n"
                          b"Content-Length: 0\r\n\r\n")
            elif path in self.slow:         # a transfer slow enough to
                c.sendall(b"HTTP/1.0 200 OK\r\n"     # photograph
                          b"Content-Type: application/octet-stream\r\n"
                          b"Content-Length: %d\r\n\r\n" % len(body))
                for i in range(0, len(body), 2048):
                    c.sendall(body[i:i + 2048])
                    time.sleep(0.1)  # host: the server paces its own send
            else:
                c.sendall(b"HTTP/1.0 200 OK\r\n"
                          b"Content-Type: application/octet-stream\r\n"
                          b"Content-Length: %d\r\n\r\n" % len(body) + body)
            self.hangup(c, req)
        except OSError:
            pass
        finally:
            c.close()

    def hangup(self, c, req):
        """The END the live proxy gives an answer (SPEC.md 147.2): the
        Cloudflare edge in front of it sends its FIN as soon as the body is
        out, and RESETS the connection about 8.5 s later if the client has
        not closed its side - measured against os8088.com. Under QEMU's and
        86Box's libslirp that reset drops whatever slirp has not yet handed
        the guest, so a machine slower than the reset loses the module's
        tail. `Connection: keep-alive` is the answer: the edge keeps the
        socket open and the machine closes it after Content-Length. This
        does the same, on a shorter fuse so the gate's fast guest is still
        slower than it."""
        if b"\r\nconnection: keep-alive\r\n" in req.lower():
            c.settimeout(60)
            while c.recv(4096):         # the machine closes: then we do
                pass
            return
        c.shutdown(socket.SHUT_WR)
        c.settimeout(self.fuse)
        try:
            while c.recv(4096):
                pass
            return                      # it closed in time
        except socket.timeout:
            pass
        c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER,
                     struct.pack("ii", 1, 0))  # the close is a RESET

    def paths(self, since=0):
        out = []
        for r in self.asked[since:]:
            ln = r.split(b"\r\n")[0].decode("latin1", "replace").split(" ")
            out.append(ln[1] if len(ln) > 1 else "")
        return out


# =============================================================================
# THE PACKAGE'S BSS, out of NASM's own map (the Makefile's STKLST writes
# build/muswire.map): every `name equ os88_image_end + N` is listed with its
# value, which IS its offset in the package's segment
# =============================================================================
def mapsyms(path="build/muswire.map", check=True):
    out = {}
    pat = re.compile(r"^\s*([0-9A-F]+)\s+([0-9A-F]+)?\s*([A-Za-z_][\w.]*)\s*$")
    for line in open(os88build.at(path)):
        mm = re.match(r"^([0-9A-F]{4,8})\s+(\S+)\s*$", line.strip())
        if mm:
            out.setdefault(mm.group(2), int(mm.group(1), 16))
            continue
        mm = pat.match(line)
        if mm:
            out.setdefault(mm.group(3), int(mm.group(1), 16))
    if not check:
        return out
    for want in ("mw_n", "mw_sel", "mw_page", "mw_lib", "mw_iok", "mw_dl",
                 "mw_nodrv", "mw_grey", "mw_rects", "mw_ox", "mw_oy",
                 "wr_state", "wr_msg", "mw_stop", "mw_have", "mw_lay",
                 "mw_hy", "mw_rp", "mw_srows", "mw_ssb"):
        if want not in out:
            sys.exit("muswire: %s is not in build/muswire.map" % want)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--shots", default=os.environ.get("MUSWIRE_SHOTS"))
    ap.add_argument("--nonet-only", action="store_true",
                    help="assertion 10 alone")
    ap.add_argument("--video", metavar="KIND",
                    help="SHOTS ONLY, on a private VIDEO=<KIND> tree "
                         "(tools/os88build.py): the face this adapter's "
                         "content box picks, a list, a song and the search")
    ap.add_argument("--live", type=int, metavar="PORT",
                    help="SHOTS ONLY, against the REAL proxy on the host's "
                         "PORT (`npx wrangler dev --port PORT --ip 0.0.0.0` "
                         "in the web tree): the gate disk with its WIRE.CFG "
                         "repointed, live lists, a live download and Play")
    a = ap.parse_args()
    global SYSIMG
    if a.video:
        knobs = ("VIDEO=" + a.video,) + (("HERCSEG=0x%X" % HERCSEG,)
                                         if a.video == "herc" else ())
        t = os88build.tree(*knobs, targets=(
            "muswire.img", "muswiredata.img", "muswire.o88")).apply()
        SYSIMG = t.img("muswire.img")
        say("tree %s" % t)
    if a.live:                          # (after --video: its tree's disk)
        img = open(os88build.at(SYSIMG), "rb").read()
        was, now = b"10.0.2.2:%d/wire/\n" % PORT, \
            b"10.0.2.2:%d/wire/\n" % a.live
        if img.count(was) != 1 or len(now) != len(was):
            sys.exit("muswire: --live wants a 4-digit port and the gate "
                     "disk's WIRE.CFG")
        SYSIMG = os.path.join(os88qemu.RUNDIR, "muswirelive.img")
        open(SYSIMG, "wb").write(img.replace(was, now))
    fails = []
    t0 = time.time()

    def no(msg):
        fails.append(msg)
        say("FAIL: " + msg)

    if not a.video and not a.live:
        os88fixture.need(SYSIMG, "build/muswiredata.img", "build/muswire.o88")
    if not a.live:                      # --video too: its Play from memory
        boot_imgs()                     # shots start with no store
    shutil.copyfile(os88build.at("build/muswiredata.img"), DATIMG)
    sym = mapsyms()
    served, top1, top2, chip, srch, mod, mems = fixture()
    srv = Server(served)
    if os.environ.get("MUSWIRE_BREAK") == "list":
        srv.broken.add("/music/v1/list?src=tophits&p=1")
    srv.start()
    say("fixture: %d paths on 10.0.2.2:%d, the module %d bytes"
        % (len(served), PORT, len(mod)))
    if a.nonet_only:
        nonet(fails, no, None, srv, sym)
        sys.exit(1 if fails else 0)

    inst = os88qemu.make_test("ETHER=1", "TESTIMG=" + (
        SYSIMG if a.live else MEMIMG), "TESTAPPS=" + DATIMG)
    thewire.SOCK = inst.sock
    m = thewire.Qemu(inst.sock)
    mo = thewire.Mouse()
    os88qemu.kernel_up(m, S)

    def shot(tag):
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
            out = os.path.join(a.shots, tag + ".png")
            if a.video == "herc":       # QEMU has no Hercules: the forced
                subprocess.run(["python3", "tools/hercshot.py", inst.sock,
                                "0x%X" % (HERCSEG << 4), out], check=True)
            else:                       # renderer at HERCSEG (wireshort's)
                subprocess.run(["python3", "tools/shot.py", inst.sock, out],
                               check=True)

    def settle(mm, card=None):
        os88qemu.ui_done(mm, S, cap=2.0)

    try:
        # --- 1: launch, and the first list --------------------------------
        win = launch(m, mo, settle)
        if win is None:
            shot("00-nolaunch")
            m.quit()
            sys.exit("muswire: MUSWIRE.O88 opened no window")
        ww = win

        def seg():
            return u16(m.read(S("wm_wins") + ww * dispcp.WIN_SIZE
                              + thewire.W_SEG, 2))

        def b(name, n=1):
            return m.readseg(seg(), sym[name], n)

        def w(name):
            return u16(b(name, 2))

        def idle():
            return b("wr_state")[0] in (0, WS_DONE, WS_FAIL)

        def lcdmsg():
            p = w("wr_msg")
            if not p:
                return ""
            return m.readseg(seg(), p, 48).split(b"\0")[0].decode("latin1")

        def rect(k):
            return [u16(b("mw_rects", 64), 8 * k + 2 * i) for i in range(4)]

        def press(k):
            r = rect(k)
            mo.click((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)

        def got_info():
            return b("mw_iok")[0] == 1 and idle()

        title = thewire.win_title(m, ww)
        say("window %d: %r, layout %d" % (ww, title, b("mw_lay")[0]))
        if title != "Music Wire":
            no("the window is titled %r" % title)
        os88qemu.acted(m, lambda: w("mw_n") and got_info(), secs=40,
                       what="the first list and its first song")
        shot("01-topdownloads")
        say("state: ready %d hired %d lseg %04X nodrv %d wr_state %d req %d "
            "wake %d grey %02X/%d rects %s"
            % (b("mw_ready")[0], b("wr_hired")[0], w("mw_lseg"),
               b("mw_nodrv")[0], b("wr_state")[0], b("mw_req")[0],
               b("wr_wake")[0], b("mw_grey")[0], b("mw_greyok")[0],
               [rect(k) for k in range(7)]))
        if os.environ.get("MUSWIRE_DEBUG"):
            return
        if a.video and a.live:
            alone(m, mo, ww, settle)
            live_look(m, a.video, shot, w, got_info, idle, lcdmsg, settle)
            return
        if a.video:
            alone(m, mo, ww, settle)
            look(m, a.video, shot, w, b, got_info, srv, settle)
            ctx = Ctx(m, mo, srv, b, w, press, got_info, idle, lcdmsg,
                      settle, shot, no, mems)
            ctx.ww = ww
            look_mem(ctx, a.video)
            return
        if a.live:
            live(m, mo, shot, w, b, got_info, idle, lcdmsg, press, settle,
                 no, ww)
            return
        p = srv.paths()
        say("host saw: %s" % p[:3])
        if not p or p[0] != "/music/v1/list?src=tophits&p=1":
            no("the first request was %r and not Top Downloads page 1"
               % (p[0] if p else None))
        elif not srv.asked[0].startswith(
                b"GET /music/v1/list?src=tophits&p=1 HTTP/1.0\r\n"
                b"Host: 10.0.2.2\r\n"):
            no("the request is not 147.2's: %r" % srv.asked[0][:80])
        elif b"\r\nConnection: keep-alive\r\n" not in srv.asked[0]:
            no("the request does not ask to be kept alive (147.2): the "
               "edge's reset would cut a slow machine's module short")
        if w("mw_n") != 40:
            no("[mw_n] is %d after Top Downloads and the list held 40 (LCD "
               "%r)" % (w("mw_n"), lcdmsg()))
        if "/music/v1/info?id=%d" % top1[0]["id"] not in p:
            no("the first song's MWI1 was never asked for")
        if not got_info():
            no("the first song's MWI1 did not land ([mw_iok] %d, LCD %r)"
               % (b("mw_iok")[0], lcdmsg()))

        # --- 2: Down, and the second song's MWI1 ---------------------------
        n0 = len(srv.asked)
        m.key("down")
        os88qemu.acted(m, lambda: w("mw_sel") == 1 and got_info()
                       and "/music/v1/info?id=%d" % top1[1]["id"]
                       in srv.paths(n0), secs=10, what="song 2")
        if w("mw_sel") != 1:
            no("Down left [mw_sel] at %d" % w("mw_sel"))
        if "/music/v1/info?id=%d" % top1[1]["id"] not in srv.paths(n0):
            no("selecting song 2 asked %s" % srv.paths(n0))
        shot("02-selected")

        # --- 3: Next > ------------------------------------------------------
        n0 = len(srv.asked)
        press(MWB_NEXT)
        os88qemu.acted(m, lambda: w("mw_page") == 2 and w("mw_n") == 40
                       and got_info(), secs=15, what="page 2")
        if "/music/v1/list?src=tophits&p=2" not in srv.paths(n0):
            no("Next > asked %s" % srv.paths(n0))
        if w("mw_page") != 2:
            no("[mw_page] is %d after Next >" % w("mw_page"))
        shot("03-page2")

        # --- 3b: an EMPTY page is not the end (147.3) ----------------------
        n0 = len(srv.asked)
        mo.click(*srcrow(m, mo, w, b, ROW_RATED))
        os88qemu.acted(m, lambda: idle() and w("mw_pages") == 2
                       and "/music/v1/list?src=topscore&p=1"
                       in srv.paths(n0), secs=15, what="Top Rated page 1")
        settle(m)
        shot("03b-emptypage")
        if w("mw_n") != 0 or w("mw_pages") != 2:
            no("Top Rated's empty page 1 of 2 left [mw_n] %d [mw_pages] %d"
               % (w("mw_n"), w("mw_pages")))
        if b("mw_grey")[0] & (1 << MWB_NEXT):
            no("Next is grey on an empty page 1 of 2 (mw_grey %02X)"
               % b("mw_grey")[0])
        n0 = len(srv.asked)
        press(MWB_NEXT)
        os88qemu.acted(m, lambda: w("mw_page") == 2 and w("mw_n") == 2
                       and got_info(), secs=15, what="Top Rated page 2")
        if "/music/v1/list?src=topscore&p=2" not in srv.paths(n0):
            no("Next > from the empty page asked %s" % srv.paths(n0))
        settle(m)
        shot("03c-unrated")

        # --- 4: a genre -----------------------------------------------------
        n0 = len(srv.asked)
        mo.click(*srcrow(m, mo, w, b, ROW_CHIP))
        os88qemu.acted(m, lambda: w("mw_n") == 7 and got_info(), secs=15,
                       what="Chiptune")
        if "/music/v1/list?src=genre&p=1&q=54" not in srv.paths(n0):
            no("Chiptune asked %s" % srv.paths(n0))
        if w("mw_n") != 7:
            no("[mw_n] is %d after Chiptune" % w("mw_n"))
        shot("04-genre")

        # --- 5: search ------------------------------------------------------
        n0 = len(srv.asked)
        m.key("tab")
        for ch in "space debris":
            m.key("spc" if ch == " " else ch)
        settle(m)
        shot("05a-typed")
        m.key("ret")
        os88qemu.acted(m, lambda: w("mw_n") == 3 and got_info(), secs=15,
                       what="the search")
        if "/music/v1/list?src=search&p=1&q=space+debris" \
                not in srv.paths(n0):
            no("the search asked %s" % srv.paths(n0))
        if w("mw_n") != 3:
            no("[mw_n] is %d after the search" % w("mw_n"))
        shot("05-search")

        # --- 5b: /get answers 415 (147.2): said plainly, nothing left -----
        m.key("down")
        os88qemu.acted(m, lambda: w("mw_sel") == 1 and got_info(), secs=10,
                       what="SPAC300")
        n0 = len(srv.asked)
        if save_to_b(m, mo, press, lambda t: None, no):
            os88qemu.acted(m, lambda: idle() and b("mw_dl")[0] == 0
                           and "/music/v1/get?id=%d" % BADID
                           in srv.paths(n0), secs=20, what="the 415")
            settle(m)
            shot("05b-not4")
            if "Not a 4-channel module" not in lcdmsg():
                no("a 415 from /get says %r" % lcdmsg())
        m.key("up")
        os88qemu.acted(m, lambda: w("mw_sel") == 0 and got_info(), secs=10,
                       what="the search's first song again")

        # --- 6: Download... to B: ------------------------------------------
        if w("mw_sel") != 0 or not got_info():
            no("the search's first song is not selected and loaded")
        n0 = len(srv.asked)
        ok = save_to_b(m, mo, press, shot, no)
        if ok:
            os88qemu.acted(m, lambda: "/music/v1/get?id=%d" % DLID
                           in srv.paths(n0), secs=10, what="the get",
)
            shot("06a-downloading")
            os88qemu.acted(m, lambda: b("mw_dl")[0] == 0 and idle(),
                           secs=120, what="the download")
            say("after the download: wr_state %d, have %d, LCD %r"
                % (b("wr_state")[0], b("mw_have")[0], lcdmsg()))
            if b("mw_have")[0] != 1:
                no("the download did not finish ([mw_have] 0, LCD %r)"
                   % lcdmsg())
            # M3: DOWNLOAD... SAVES AND DOES NOT PLAY (147.7) - no Tracker,
            # and the RAM disk was never asked for
            settle(m)
            if tracker_slot(m) is not None:
                no("Download... opened Tracker")
            if rd_seg(m):
                no("Download... brought RAMDISK.DRV up")
        shot("06-downloaded")

        # --- 7: Play opens Tracker - ON B:, the downloaded file (M3) ------
        wins = dispcp.win_list(m, S)
        n0 = len(srv.asked)
        say("7: Play pressed")
        press(MWB_PLAY)
        os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) > len(wins),
                       secs=30, what="Tracker")
        say("7: a window: launchq %d LCD %r" % (b("mw_launchq")[0], lcdmsg()))
        settle(m)
        titles = [thewire.win_title(m, s) for s in dispcp.win_list(m, S)]
        say("windows after Play: %s, the document %r" % (titles,
            bytes(b("mw_doc", 16))))
        if not any(t.startswith("Tracker") for t in titles):
            no("Play opened no Tracker window (windows: %s)" % titles)
        else:
            # ...AND THE MODULE IS IN IT: [trk_modseg] is Tracker's grant
            # for a loaded module (trk_modfree zeroes it on every failure -
            # `File not found` included, which a window title cannot see)
            trs = [sl for sl in dispcp.win_list(m, S)
                   if thewire.win_title(m, sl).startswith("Tracker")][0]
            tseg = u16(m.read(S("wm_wins") + trs * dispcp.WIN_SIZE
                              + thewire.W_SEG, 2))
            at = mapsyms("build/tracker.map", check=False)["trk_modseg"]
            loaded = lambda: u16(m.readseg(tseg, at, 2)) != 0
            os88qemu.acted(m, loaded, secs=20, what="Tracker's module")
            if not loaded():
                no("Tracker opened but loaded no module (the document %r)"
                   % bytes(b("mw_doc", 16)))
        shot("07-tracker")
        if b("mw_doc", 16)[15] != VOL_B or b("mw_doc", 16)[:12] \
                != b"BEVERLY1.MOD":
            no("Play of the downloaded song opened %r and not B:'s file"
               % bytes(b("mw_doc", 16)))
        if [p for p in srv.paths(n0) if "get?" in p]:
            no("Play of the downloaded song fetched %s" % srv.paths(n0))
        close_trackers(m, mo, settle, no)

        # --- 8: LIBRARY > Downloaded ---------------------------------------
        raise_win(m, mo, ww, w)
        mo.click(*srcrow(m, mo, w, b, ROW_LIB))
        os88qemu.acted(m, lambda: b("mw_lib")[0] == 1 and w("mw_n") >= 1,
                       secs=15, what="the library")
        if b("mw_lib")[0] != 1 or w("mw_n") < 1:
            no("LIBRARY > Downloaded listed %d files" % w("mw_n"))
        else:
            rec = m.readseg(u16(b("mw_lseg", 2)), 16 + 36, 12)
            nm = rec.split(b"\0")[0].decode("latin1")
            say("the library's first file: %r" % nm)
            if nm != "BEVERLY1.MOD":
                no("the library lists %r" % nm)
        shot("08-library")

        # --- 9: a hostile list: Chiptune's 7 records and one byte more,
        # inside the claim, so it is the LENGTH rule that refuses it --------
        srv.broken.add("/music/v1/list?src=genre&p=1&q=54")
        n0 = len(srv.asked)
        mo.click(*srcrow(m, mo, w, b, ROW_CHIP))
        os88qemu.acted(m, lambda: idle() and len(srv.asked) > n0
                       and "not understood" in lcdmsg(),
                       secs=15, what="the refusal")
        if w("mw_n") != 0 or "list not understood" not in lcdmsg():
            no("a list one byte long gave [mw_n] %d, LCD %r"
               % (w("mw_n"), lcdmsg()))
        shot("09-hostile")

        # --- 11..15: PLAY FROM MEMORY (147.11) -----------------------------
        ctx = Ctx(m, mo, srv, b, w, press, got_info, idle, lcdmsg, settle,
                  shot, no, mems)
        ctx.ww = ww
        memplay(ctx)
    finally:
        if not a.keep:
            stop(m, inst)
    if a.video or a.live or os.environ.get("MUSWIRE_DEBUG"):
        if fails:
            sys.exit(1)
        return

    # --- 6, on the host: the module, byte for byte --------------------------
    files = thewire.fat12_files(DATIMG)
    if [k for k in files if "MEM" in k.upper() and k.upper().endswith(".MOD")]:
        no("Play from memory wrote to B: (%s)" % sorted(files))
    hit = [k for k in files if k.endswith("BEVERLY1.MOD")]
    say("B: holds %s" % sorted(files))
    if [k for k in files if "SPAC" in k]:
        no("the 415'd download left a file on B: (%s)" % sorted(files))
    if not hit:
        no("BEVERLY1.MOD - the LIST's name (147.3) - is not on B:")
    elif files[hit[0]] != mod:
        got = files[hit[0]]
        at = next((i for i in range(min(len(got), len(mod)))
                   if got[i] != mod[i]), min(len(got), len(mod)))
        no("%s is %d bytes and differs from the module (%d bytes) at %d"
           % (hit[0], len(got), len(mod), at))
    else:
        say("%s: %d bytes, byte-identical" % (hit[0], len(mod)))

    # --- 10: no network -------------------------------------------------------
    if not a.keep:
        nonet(fails, no, shot, srv, sym)
    # --- 16: no RAMDISK.DRV on the system disk (147.11 step 1) -------------
    if not a.keep:
        nodrv(no, srv, sym)

    say("muswire: %.0f s" % (time.time() - t0))
    if fails:
        say("muswire: %d FAILED" % len(fails))
        sys.exit(1)
    say("muswire: all passed")


# =============================================================================
# PLAY FROM MEMORY (SPEC.md 147.11) - the machine, the RAM disk, the steps
# =============================================================================
MEMIMG = os.path.join(os88qemu.RUNDIR, "muswiremem.img")
NODRVIMG = os.path.join(os88qemu.RUNDIR, "muswirenodrv.img")
CFG_RD = b"DW\x01\x02\x14\x00"         # wirecfg/SYSTEM.CFG: ETHER + RAM disk
CFG_NORD = b"DW\x01\x02\x10\x00"       # ...ETHER alone


def boot_imgs():
    """The gate disk twice more, patched in RUNDIR: MEMIMG with the RAM disk
    no longer WANTED by SYSTEM.CFG, so Play's DRVU_UP is what brings
    RAMDISK.DRV up (147.11 step 1); NODRVIMG with RAMDISK.DRV's directory
    entry renamed RAMDISX.DRV as well, so there is none to bring up."""
    img = open(os88build.at(SYSIMG), "rb").read()
    if img.count(CFG_RD) != 1 or img.count(b"RAMDISK DRV") != 1:
        sys.exit("muswire: the gate disk's SYSTEM.CFG or RAMDISK.DRV entry "
                 "is not where boot_imgs patches it")
    img = img.replace(CFG_RD, CFG_NORD)
    open(MEMIMG, "wb").write(img)
    open(NODRVIMG, "wb").write(img.replace(b"RAMDISK DRV", b"RAMDISX DRV"))


def rd_seg(m):
    """RAMDISK.DRV's segment out of drv_tab, 0 when it is not loaded"""
    return u16(m.read(S("drv_tab") + RD_ROW * DRVR_SZ + DRVR_SEG, 2))


_RDSYM = {}


def store_files(m):
    """The LIVE store's files as {name: bytes}, read out of the driver's own
    tables (rdabi.inc's directory rows and chain cells, a conventional
    store's arena) - None when RAMDISK.DRV is not up or mounts no store.
    Read here rather than asked of the driver, which is under test."""
    if not _RDSYM:
        import rdpreserve
        _RDSYM.update(rdpreserve.drv_syms(ROOT))
    R = _RDSYM
    sg = rd_seg(m)
    if not sg:
        return None

    def rb(n, k=1):
        return m.readseg(sg, R[n], k)
    if not rb("rd_have")[0] or rb("rd_vol")[0] == 0xFF:
        return None
    dtab, arena = u16(rb("rd_dtab", 2)), u16(rb("rd_arena", 2))
    extb, kb = u16(rb("rd_extb", 2)), u16(rb("rd_kb", 2))
    next_ = kb * 1024 // extb
    tab = m.readseg(dtab, 0, RD_MAXENT * RDE_SZ + 2 * next_)
    ar = m.readseg(arena, 0, kb * 1024)
    out = {}
    for i in range(RD_MAXENT):
        r = tab[i * RDE_SZ:(i + 1) * RDE_SZ]
        if r[1] == 0xFF:
            continue
        name = r[8:24].split(b"\0")[0].decode("latin1")
        size = struct.unpack_from("<I", r, 4)[0]
        ext, data, hops = u16(r, 2), bytearray(), 0
        while ext != 0xFFFF and ext < next_ and len(data) < size \
                and hops <= next_:
            data += ar[ext * extb:(ext + 1) * extb]
            hops += 1
            nxt = u16(tab, RD_MAXENT * RDE_SZ + 2 * ext)
            if nxt == RD_CEND:
                break
            ext = nxt - 1
        out[name] = bytes(data[:size])
    return out


def store_kb(m):
    sg = rd_seg(m)
    if not sg:
        return 0
    if not _RDSYM:
        store_files(m)
    return u16(m.readseg(sg, _RDSYM["rd_kb"], 2))


def tracker_slot(m):
    for sl in dispcp.win_list(m, S):
        if thewire.win_title(m, sl).startswith("Tracker"):
            return sl
    return None


class Ctx(object):
    """The live Music Wire window, by slot - which a relaunch changes"""

    def __init__(self, m, mo, srv, b, w, press, got_info, idle, lcdmsg,
                 settle, shot, no, mems):
        self.m, self.mo, self.srv, self.settle = m, mo, srv, settle
        self.shot, self.no, self.mems = shot, no, mems
        self.sym = mapsyms()
        self.trk = mapsyms("build/tracker.map", check=False)
        self.ww = None

    def seg(self):
        return u16(self.m.read(S("wm_wins") + self.ww * dispcp.WIN_SIZE
                               + thewire.W_SEG, 2))

    def b(self, name, n=1):
        return self.m.readseg(self.seg(), self.sym[name], n)

    def w(self, name):
        return u16(self.b(name, 2))

    def idle(self):
        return self.b("wr_state")[0] in (0, WS_DONE, WS_FAIL)

    def got_info(self):
        return self.b("mw_iok")[0] == 1 and self.idle()

    def lcdmsg(self):
        p = self.w("wr_msg")
        if not p:
            return ""
        return self.m.readseg(self.seg(), p, 48).split(b"\0")[0] \
            .decode("latin1")

    def press(self, k):
        r = [u16(self.b("mw_rects", 64), 8 * k + 2 * i) for i in range(4)]
        self.mo.click((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)

    def demo(self):
        """Demo Style: the five Play-from-memory songs - its source row, or
        on the compact face (CGA, Hercules) the Store: chooser clicked
        round to it (mw_cycle, one source a click)"""
        m = self.m
        if self.b("mw_lay")[0] == MWL_COMPACT:
            for _ in range(40):
                if self.b("mw_src")[0] == ROW_DEMO:
                    break
                was = self.b("mw_src")[0]
                self.mo.click(self.w("mw_ox") + (MW_CSTX1 + MW_CSTX2) // 2,
                              self.w("mw_oy") + MW_CBARH // 2)
                os88qemu.acted(m, lambda: self.b("mw_src")[0] != was,
                               secs=5, what="the Store: chooser")
        else:
            self.mo.click(*srcrow(m, self.mo, self.w, self.b, ROW_DEMO))
        os88qemu.acted(m, lambda: self.w("mw_n") == 5 and self.got_info(),
                       secs=15, what="Demo Style")
        if self.w("mw_n") != 5:
            self.no("Demo Style listed %d songs" % self.w("mw_n"))

    def select(self, i):
        w = self.w
        rp = w("mw_rp")
        self.mo.click(w("mw_ox") + w("mw_lx") + 40,
                      w("mw_oy") + w("mw_ly") + (i - w("mw_top")) * rp
                      + rp // 2)
        os88qemu.acted(self.m, lambda: w("mw_sel") == i and self.got_info(),
                       secs=15, what="song %d" % i)

    def gets(self, n0, ident=None):
        return [p for p in self.srv.paths(n0) if "/get?" in p
                and (ident is None or p.endswith("id=%d" % ident))]

    def play(self):
        """Play, with no Tracker open before it - so the one that appears
        is THIS Play's"""
        close_trackers(self.m, self.mo, self.settle, self.no)
        raise_win(self.m, self.mo, self.ww, self.w)
        self.press(MWB_PLAY)

    def tracker(self, title):
        """Wait for the transfer and the launch, then Tracker's window and
        its module; say whether the module Tracker LOADED is `title`
        (mp_title, out of Tracker's own segment)"""
        m = self.m
        os88qemu.acted(m, lambda: self.b("mw_dl")[0] == 0
                       and self.b("mw_launchq")[0] == 0, secs=90,
                       what="the fetch and the launch")
        os88qemu.acted(m, lambda: tracker_slot(m) is not None, secs=60,
                       what="Tracker")
        sl = tracker_slot(m)
        if sl is None:
            self.no("Play opened no Tracker for %s (LCD %r)"
                    % (title, self.lcdmsg()))
            return False
        tseg = u16(m.read(S("wm_wins") + sl * dispcp.WIN_SIZE
                          + thewire.W_SEG, 2))
        def title_now():
            return m.readseg(tseg, self.trk["mp_title"], 21) \
                .split(b"\0")[0].decode("latin1")
        loaded = lambda: u16(m.readseg(tseg, self.trk["trk_modseg"], 2)) != 0
        os88qemu.acted(m, lambda: loaded() and title_now(), secs=30,
                       what="Tracker's module")       # (mp_load fills the
        got = title_now()                             # title after the seg)
        say("Tracker: module loaded %s, title %r" % (loaded(), got))
        if not loaded() or got != title:
            self.no("Tracker did not load %s (loaded %s, title %r, doc %r)"
                    % (title, loaded(), got, bytes(self.b("mw_doc", 16))))
            return False
        return tseg

    def close_mw(self):
        """Tracker first, then Music Wire - raised, closed, and CONFIRMED"""
        close_trackers(self.m, self.mo, self.settle, self.no)
        raise_win(self.m, self.mo, self.ww, self.w)
        close_win(self.m, self.mo, self.ww, self.settle)
        if any(thewire.win_title(self.m, sl) == "Music Wire"
               for sl in dispcp.win_list(self.m, S)):
            self.no("Music Wire's window would not close")

    def close_tracker(self):
        close_trackers(self.m, self.mo, self.settle, self.no)
        raise_win(self.m, self.mo, self.ww, self.w)


def close_trackers(m, mo, settle, no):
    """Every Tracker window closed, CONFIRMED: a close box clicked while
    Tracker is starting its playback can be eaten, and a Tracker left open
    answers the next Play's title check with the last module"""
    for _ in range(6):
        sl = tracker_slot(m)
        if sl is None:
            return
        m.hmp("sendkey esc")
        os88qemu.ui_done(m, S, cap=1.0)
        try:
            close_win(m, mo, sl, settle)
        except Exception as e:
            say("close_trackers: %s" % e)
    if tracker_slot(m) is not None:
        no("a Tracker window would not close")


def tracker_kb(m, tseg):
    """Tracker's claims in KB, out of mem_tab: its region (the claim AT its
    segment) and every claim it owns - and the module's, the largest of
    those, apart (MW_TRKKB is the rest, 147.11 step 3)"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(     # tools/heapmap.py, not
        "toolheapmap", os.path.join(ROOT, "tools", "heapmap.py"))  # tests/'s
    heapmap = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(heapmap)
    hm = heapmap.Map(m, {n: S(n) for n in ("mem_base", "mem_top", "spl_live",
                                           "mem_tab")})
    mine = [c for c in hm.claims if c.seg == tseg or c.own == tseg]
    for c in mine:
        say("  Tracker claim %r" % c)
    own = [c for c in mine if c.seg != tseg]
    mod = max(own, key=lambda c: c.para) if own else None
    tot = sum(c.para for c in mine) / 64.0
    return tot, (mod.para / 64.0 if mod else 0)


def memplay(c):
    """SPEC.md 147.11, M1..M5 of docs/plans/MUSWIRE-MEMPLAY-PLAN.md"""
    m, srv, no, mems = c.m, c.srv, c.no, c.mems
    if os.environ.get("MUSWIRE_BREAK") == "mem":
        mems[MEMA] = mems[MEMA][:-1] + b"!"     # the expected copy, not the
                                                # served one: M1 must say so
    # --- 11 (M1): Play plays from memory ----------------------------------
    c.demo()
    if rd_seg(m):
        no("RAMDISK.DRV is up before any Play - MEMIMG's SYSTEM.CFG wants it")
    if store_files(m) is not None:
        no("a RAM disk store is mounted before any Play")
    c.select(0)
    n0 = len(srv.asked)
    c.play()
    tseg = c.tracker("MEMPLAY A")
    st = store_files(m)
    say("11: store %s, %d KB, LCD %r, gets %s"
        % (sorted(st) if st is not None else None, store_kb(m), c.lcdmsg(),
           c.gets(n0)))
    if not rd_seg(m):
        no("Play did not bring RAMDISK.DRV up")
    if c.gets(n0) != ["/music/v1/get?id=%d" % MEMA]:
        no("Play from memory asked %s" % c.gets(n0))
    if st is None or st.get("MEMA.MOD") != mems[MEMA]:
        no("the store does not hold MEMA.MOD byte-identical (%s)"
           % ({k: len(v) for k, v in st.items()} if st else st))
    if c.b("mw_mown")[0] != 1:
        no("[mw_mown] is not set after Music Wire mounted the store")
    if tseg:
        tot, mod = tracker_kb(m, tseg)
        say("MW_TRKKB: Tracker holds %.1f KB, %.1f KB of it the module's "
            "claim - %.1f KB its own" % (tot, mod, tot - mod))
    c.shot("mem-2-playing")
    c.close_tracker()

    # --- 12 (M2): one song at a time; the same one again fetches nothing --
    srv.slow.add("/music/v1/get?id=%d" % MEMB)
    c.select(1)
    n0 = len(srv.asked)
    c.play()
    os88qemu.acted(m, lambda: c.b("mw_mem")[0] == 1 and int.from_bytes(
        c.b("wr_got", 4), "little") >= 24000, secs=30, what="B loading")
    c.settle(m)
    c.shot("mem-1-loading")
    say("12: loading, LCD mem %d dl %d" % (c.b("mw_mem")[0], c.b("mw_dl")[0]))
    c.tracker("MEMPLAY B")
    st = store_files(m)
    say("12: store %s, %d KB" % (sorted(st) if st else st, store_kb(m)))
    if st is None or sorted(st) != ["MEMB.MOD"] \
            or st["MEMB.MOD"] != mems[MEMB]:
        no("after B the store is not B alone and byte-identical (%s)"
           % ({k: len(v) for k, v in st.items()} if st else st))
    if store_kb(m) < 64:
        no("B's 60,000 bytes went to a store of %d KB" % store_kb(m))
    c.close_tracker()
    n0 = len(srv.asked)
    c.play()
    c.tracker("MEMPLAY B")
    if c.gets(n0):
        no("playing B again fetched %s" % c.gets(n0))
    c.close_tracker()

    # --- 13 (M5): close gives the memory back ------------------------------
    c.close_mw()
    os88qemu.acted(m, lambda: store_files(m) is None, secs=10,
                   what="the store going")
    say("13: after the close: RAMDISK.DRV at %04X, store %s, volumes %s"
        % (rd_seg(m), store_files(m), thewire.live_vols(m)))
    if store_files(m) is not None:
        no("closing Music Wire left its store mounted")
    if [v for v, _ in thewire.live_vols(m) if v >= 2]:
        no("a third volume is live after the close: %s"
           % thewire.live_vols(m))
    c.ww = launch(m, c.mo, c.settle)
    if c.ww is None:
        no("Music Wire would not open a second time")
        return
    os88qemu.acted(m, lambda: c.w("mw_n") and c.got_info(), secs=40,
                   what="the first list, again")

    # --- 14 (M4): too big for memory --------------------------------------
    c.demo()
    c.select(2)
    n0 = len(srv.asked)
    c.play()
    os88qemu.acted(m, lambda: "memory" in c.lcdmsg(), secs=30,
                   what="the refusal")
    c.settle(m)
    c.shot("14-toobig")
    say("14: LCD %r, store %s" % (c.lcdmsg(), store_files(m)))
    if c.lcdmsg() != "Too big to play from memory":
        no("a 900,000-byte song says %r" % c.lcdmsg())
    if c.gets(n0) or store_files(m) is not None:
        st = store_files(m)
        no("the too-big Play fetched %s or left a store %s"
           % (c.gets(n0), sorted(st) if st is not None else st))
    if tracker_slot(m) is not None:
        no("the too-big Play opened Tracker")

    # --- 15 (M4, M5): the store is full; a user's file survives the close -
    c.select(3)                         # C: a 16KB store of ours, C in it
    c.play()
    c.tracker("MEMPLAY C")
    c.close_tracker()
    vol = [v for v, _ in thewire.live_vols(m) if v >= 2]
    c.select(4)                         # D: Download... to that store - a
    if vol and save_to(m, c.mo, c.press, c.shot, no, vol[0]):   # USER'S
        os88qemu.acted(m, lambda: c.b("mw_dl")[0] == 0 and c.idle()  # file
                       and c.b("mw_have")[0] == 1, secs=60,
                       what="D downloaded to the RAM disk")
        c.settle(m)
    st = store_files(m) or {}
    say("15: D saved to volume %s: store %s, LCD %r" % (vol, sorted(st),
                                                          c.lcdmsg()))
    if st.get("MEMD.MOD") != mems[MEMD] or "MEMC.MOD" not in st:
        no("Download... of D to the RAM disk left %s (LCD %r)"
           % (sorted(st), c.lcdmsg()))
    if tracker_slot(m) is not None:
        no("Download... to the RAM disk opened Tracker")
    c.select(1)                         # B: C goes, D stays, 13KB < 61KB
    n0 = len(srv.asked)
    c.play()
    os88qemu.acted(m, lambda: "full" in c.lcdmsg(), secs=30,
                   what="the full refusal")
    c.settle(m)
    c.shot("15-full")
    st = store_files(m)
    say("15: LCD %r, store %s, gets %s" % (c.lcdmsg(), sorted(st or {}),
                                           c.gets(n0)))
    if c.lcdmsg() != "The RAM disk is full":
        no("B on a store holding D says %r" % c.lcdmsg())
    if c.gets(n0, MEMB) or tracker_slot(m) is not None:
        no("the full Play fetched %s or opened Tracker" % c.gets(n0))
    if st is None or sorted(st) != ["MEMD.MOD"]:
        no("after the full refusal the store holds %s and not D alone"
           % (sorted(st) if st is not None else st))
    c.close_mw()
    st = store_files(m)
    say("15: after the close: store %s" % (sorted(st) if st is not None
                                           else st))
    if st is None or sorted(st) != ["MEMD.MOD"]:
        no("closing Music Wire did not leave the store holding D (%s)"
           % (sorted(st) if st is not None else st))


def nodrv(no, srv, sym):
    """16 (M4): no RAMDISK.DRV on the system disk - Play says so, fetches
    nothing, opens nothing"""
    inst = os88qemu.make_test("ETHER=1", "TESTIMG=" + NODRVIMG,
                              "TESTAPPS=" + DATIMG)
    thewire.SOCK = inst.sock
    m = thewire.Qemu(inst.sock)
    mo = thewire.Mouse()
    os88qemu.kernel_up(m, S)

    def settle(mm, card=None):
        os88qemu.ui_done(mm, S, cap=2.0)
    try:
        ww = launch(m, mo, settle)
        if ww is None:
            no("the no-RAMDISK machine opened no Music Wire")
            return
        c = Ctx(m, mo, srv, None, None, None, None, None, None, settle,
                lambda t: None, no, None)
        c.ww = ww
        os88qemu.acted(m, lambda: c.w("mw_n") and c.got_info(), secs=40,
                       what="the first list")
        n0 = len(srv.asked)
        c.press(MWB_PLAY)
        os88qemu.acted(m, lambda: "RAMDISK" in c.lcdmsg(), secs=30,
                       what="the refusal")
        settle(m)
        if a_shots():
            subprocess.run(["python3", "tools/shot.py", inst.sock,
                            os.path.join(a_shots(), "16-nodrv.png")])
        say("16: no RAMDISK.DRV: LCD %r, gets %s, RAMDISK at %04X"
            % (c.lcdmsg(), c.gets(n0), rd_seg(m)))
        if c.lcdmsg() != "Play needs RAMDISK.DRV":
            no("with no RAMDISK.DRV Play says %r" % c.lcdmsg())
        if c.gets(n0) or rd_seg(m) or tracker_slot(m) is not None:
            no("with no RAMDISK.DRV Play fetched %s, loaded a driver or "
               "opened Tracker" % c.gets(n0))
    finally:
        stop(m, inst)


def srcrow(m, mo, w, b, row):
    """Where to click source row `row` - scrolled into view first with the
    source list's own bar when it has one (16-pixel rows on VGA leave 17
    of the 27 visible)."""
    for _ in range(40):
        stop, n = w("mw_stop"), w("mw_srows")
        if stop <= row < stop + n:
            break
        sb = [u16(b("mw_ssb", 8), 2 * i) for i in range(4)]
        y = sb[3] - 4 if row >= stop + n else sb[1] + 4
        mo.click((sb[0] + sb[2]) // 2, y)
        os88qemu.acted(m, lambda: w("mw_stop") != stop, secs=5,
                       what="the source list scrolling")
    rp = w("mw_rp")
    return (w("mw_ox") + 40,
            w("mw_oy") + w("mw_hy") + (row - w("mw_stop")) * rp + rp // 2)


def look(m, kind, shot, w, b, got_info, srv, settle):
    """--video: the faces, for docs/muswire/shots/. No assertion is made
    here that the full run does not make; this only photographs."""
    shot("%s-1-list" % kind)
    m.key("down")
    os88qemu.acted(m, lambda: w("mw_sel") == 1 and got_info(), secs=10,
                   what="song 2")
    settle(m)
    shot("%s-2-song" % kind)
    n0 = len(srv.asked)
    m.key("tab")
    for ch in "space debris":
        m.key("spc" if ch == " " else ch)
    m.key("ret")
    os88qemu.acted(m, lambda: w("mw_n") == 3 and got_info()
                   and len(srv.asked) > n0, secs=15, what="the search")
    settle(m)
    shot("%s-3-search" % kind)


def look_mem(c, kind):
    """--video: Play from memory's two faces (147.11) - the song loading
    into the RAM disk, and Tracker playing it from there"""
    m = c.m
    c.demo()
    c.srv.slow.add("/music/v1/get?id=%d" % MEMB)
    c.select(1)
    c.play()
    os88qemu.acted(m, lambda: c.b("mw_mem")[0] == 1 and int.from_bytes(
        c.b("wr_got", 4), "little") >= 24000, secs=30, what="B loading")
    c.settle(m)
    c.shot("%s-mem-1-loading" % kind)
    if c.tracker("MEMPLAY B"):
        c.settle(m)
        c.shot("%s-mem-2-playing" % kind)


def live_fetched(m, w, got_info, idle, lcdmsg, settle, what, secs=60):
    """Wait out a live fetch: started, then settled with its first song's
    MWI1 (or an empty page)."""
    os88qemu.acted(m, lambda: w("mw_pages") == 0 or not idle(), secs=5,
                   what=what + " starting")
    ok = os88qemu.acted(m, lambda: idle() and w("mw_pages") != 0
                        and (w("mw_n") == 0 or got_info()), secs=secs,
                        what=what)
    settle(m)
    say("%s: %d songs, page %d of %d, LCD %r" % (what, w("mw_n"),
        w("mw_page"), w("mw_pages"), lcdmsg()))
    return ok


def live_look(m, kind, shot, w, got_info, idle, lcdmsg, settle):
    """--video KIND --live PORT: the adapter's face on the REAL proxy's
    answers - the first list, a song, and a search."""
    shot("%s-1-list" % kind)
    m.key("down")
    os88qemu.acted(m, lambda: w("mw_sel") == 1 and got_info(), secs=30,
                   what="song 2")
    settle(m)
    shot("%s-2-song" % kind)
    m.key("tab")
    for ch in "space":
        m.key(ch)
    m.key("ret")
    live_fetched(m, w, got_info, idle, lcdmsg, settle, "the search")
    shot("%s-3-search" % kind)


def live(m, mo, shot, w, b, got_info, idle, lcdmsg, press, settle, no, ww):
    """--live: the real proxy's answers, photographed - and one real
    download, whose MWI1 size is the archive's rounded figure (147.4)."""
    def fetched(what, secs=60):
        return live_fetched(m, w, got_info, idle, lcdmsg, settle, what, secs)
    say("live Top Downloads: %d songs, page %d of %d"
        % (w("mw_n"), w("mw_page"), w("mw_pages")))
    shot("live-1-tophits")
    m.key("down")
    os88qemu.acted(m, lambda: w("mw_sel") == 1 and got_info(), secs=30,
                   what="song 2")
    settle(m)
    shot("live-2-song")
    mo.click(*srcrow(m, mo, w, b, ROW_CHIP))
    fetched("Chiptune")
    shot("live-3-chiptune")
    m.key("tab")
    for ch in "space debris":
        m.key("spc" if ch == " " else ch)
    m.key("ret")
    fetched("the search")
    shot("live-4-search")
    if not w("mw_n"):
        no("the live search found nothing to download")
        return
    if not save_to_b(m, mo, press, shot, no):
        return
    os88qemu.acted(m, lambda: b("mw_dl")[0] == 1, secs=10, what="the get")
    os88qemu.acted(m, lambda: b("mw_dl")[0] == 0
                   or int.from_bytes(b("wr_got", 4), "little") >= 0x8000,
                   secs=60,
                   what="the download under way")
    shot("live-5a-downloading")
    os88qemu.acted(m, lambda: b("mw_dl")[0] == 0 and idle(), secs=240,
                   what="the live download")
    settle(m)
    say("live download: have %d, LCD %r" % (b("mw_have")[0], lcdmsg()))
    shot("live-5-saved")
    if b("mw_have")[0] != 1:
        no("the live download did not land (LCD %r)" % lcdmsg())
        return
    wins = dispcp.win_list(m, S)
    press(MWB_PLAY)
    os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) > len(wins),
                   secs=30, what="Tracker")
    settle(m)
    shot("live-6-tracker")
    trs = [s for s in dispcp.win_list(m, S)
           if thewire.win_title(m, s).startswith("Tracker")]
    if trs:
        m.hmp("sendkey esc")
        close_win(m, mo, trs[0], settle)
    raise_win(m, mo, ww, w)
    mo.click(*srcrow(m, mo, w, b, ROW_LIB))
    os88qemu.acted(m, lambda: b("mw_lib")[0] == 1 and w("mw_n") >= 1,
                   secs=15, what="the library")
    settle(m)
    shot("live-7-library")


def launch(m, mo, settle):
    """A:\\SYSTEM\\MUSWIRE.O88, double-clicked in a Disk window. Answers the
    new window's slot, or None."""
    def lists(name):
        return any(n.upper() == name for n, _ in dispcp.listing(m, S))
    def front():                        # THE FRONT window, not the last
        return (os88geom.top(m, S) - S("wm_wins")) // dispcp.WIN_SIZE
    dispcp.open_drive(m, mo, S, settle, "A")     # slot: a second launch has
    os88qemu.acted(m, lambda: lists("SYSTEM"), secs=20,     # the first's
                   what="A:'s listing")                     # Disk window
    wx, wy = dispcp.win_rect(m, S, front())[:2]             # still open
    dispcp.open_named(m, mo, S, settle, wx, wy, "SYSTEM")
    os88qemu.acted(m, lambda: lists("MUSWIRE.O88"), secs=20,
                   what="SYSTEM's listing")
    wins = dispcp.win_list(m, S)
    wx, wy = dispcp.win_rect(m, S, front())[:2]
    dispcp.open_named(m, mo, S, settle, wx, wy, "MUSWIRE.O88")
    os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) > len(wins),
                   secs=20, what="the Music Wire window")
    for s in dispcp.win_list(m, S):
        if thewire.win_title(m, s) == "Music Wire":
            return s
    return None


def alone(m, mo, ww, settle):
    """Close every window but Music Wire before a face is photographed: the
    Disk windows it was launched from peek out past its right edge on CGA,
    where SPEC.md 11.95 opens them as wide as the display. A click on a
    title bar where Music Wire does not cover it raises WHATEVER window is
    topmost there, so the one closed is wm_top's answer after the click, not
    the window aimed at; a window with no such point is left, and said."""
    mx, my, mw, mh = dispcp.win_rect(m, S, ww)
    for _ in range(dispcp.MAX_WIN):
        pt = None
        for slot in dispcp.win_list(m, S):
            if slot == ww:
                continue
            x, y, wd, h = dispcp.win_rect(m, S, slot)
            covered = my <= y + 5 < my + mh
            lo = max(x + 20, mx + mw + 4) if covered else x + 20
            if lo <= x + wd - 20:
                pt = ((lo + x + wd - 20) // 2, y + 5)
                break
            say("window %d stays: no title-bar point clear of Music Wire"
                % slot)
        if pt is None:
            break
        mo.click(*pt)
        os88qemu.ui_done(m, S, cap=1.0)
        top = (os88geom.top(m, S) - S("wm_wins")) // dispcp.WIN_SIZE
        if top == ww:
            say("the click at %r raised Music Wire" % (pt,))
            break
        say("alone: window %d raised at %r, closing it" % (top, pt))
        close_win(m, mo, top, settle)
    say("alone: windows now %r" % (dispcp.win_list(m, S),))
    mo.run("to", str(mx + 40), str(my + mh + 10))   # the pointer off the face
    settle(m)


def raise_win(m, mo, slot, w):
    """Click Music Wire's metal bar left of the transport: a raise and
    nothing else"""
    mo.click(w("mw_ox") + 2, w("mw_oy") + 2)
    os88qemu.ui_done(m, S, cap=1.0)


def close_win(m, mo, slot, settle):
    x, y, wd = dispcp.win_rect(m, S, slot)[:3]
    n = len(dispcp.win_list(m, S))
    mo.click(*os88geom.close_xy(x, y))  # the close box's centre
    os88qemu.acted(m, lambda: len(dispcp.win_list(m, S)) < n, secs=8,
                   what="the window closing")
    settle(m)


def chooser_slot(m):
    ptr = u16(m.read(S("fdlg_win"), 2))
    if ptr in (0, 0xFFFF):
        return None
    return (ptr + (os88geom.KERNEL_SEG << 4) - S("wm_wins")) \
        // dispcp.WIN_SIZE


def chooser_drv(m):
    blk = u16(m.read(S("fdlg_blk"), 2))
    return m.read((os88geom.KERNEL_SEG << 4) + blk + os88geom.FS_DRV, 1)[0]


def chooser_btn(m, slot, k):
    x, y, wd = dispcp.win_rect(m, S, slot)[:3]
    cx, cy = x + 1, y + TITLE_H + 1
    rgt = cx + (wd - 2 - os88geom.FM_CHCOLW) - 1
    return (rgt + 5 + os88geom.FM_BTN_W // 2,
            cy + 2 + 20 * k + os88geom.FM_BTN_H // 2)


def save_to_b(m, mo, press, shot, no):
    return save_to(m, mo, press, shot, no, VOL_B)


def save_to(m, mo, press, shot, no, vol):
    """Download..., the Save chooser walked to volume `vol`, and Save -
    tests/thewire.py's walk (SPEC.md 38.10, 38.11)"""
    press(MWB_DL)
    if os88qemu.acted(m, lambda: chooser_slot(m) is not None, secs=10,
                      what="the Save chooser"):
        os88qemu.ui_done(m, S, cap=1.0)
    shot("06-savedlg")
    slot = chooser_slot(m)
    if slot is None:
        no("Download... put up no Save chooser")
        return False
    for _ in range(dispcp.DVOL_MAX):
        was = chooser_drv(m)
        if was == vol:
            break
        mo.click(*chooser_btn(m, slot, CH_DRIVE))
        if os88qemu.acted(m, lambda: chooser_drv(m) != was, secs=6,
                          what="the chooser's FS_DRV"):
            os88qemu.ui_done(m, S, cap=0.5)
    if chooser_drv(m) != vol:
        no("the Save chooser would not walk to volume %d" % vol)
        return False
    mo.click(*chooser_btn(m, slot, CH_SAVE))
    os88qemu.acted(m, lambda: chooser_slot(m) is None
                   and u16(m.read(S("fdlg_win"), 2)) == 0, secs=10,
                   what="the Save chooser closing")
    return True


def nonet(fails, no, shot, srv, sym):
    """Assertion 10: no card, no driver - and no alert, no request."""
    n0 = len(srv.asked)
    inst = os88qemu.make_test("TESTIMG=" + SYSIMG, "TESTAPPS=" + DATIMG)
    thewire.SOCK = inst.sock
    m = thewire.Qemu(inst.sock)
    mo = thewire.Mouse()
    os88qemu.kernel_up(m, S)

    def settle(mm, card=None):
        os88qemu.ui_done(mm, S, cap=2.0)
    try:
        # NO CARD, AND ETHER.DRV WANTED: the kernel opens the Control Panel
        # on Drivers at boot to say so (Ethernet: No hardware). That is the
        # machine's message, not Music Wire's - it is closed, and what is
        # asked is that MUSIC WIRE adds no alert of its own.
        os88qemu.acted(m, lambda: dispcp._cp_win(m, S) is not None,
                       secs=15, what="the boot's Control Panel")
        settle(m)
        cp = dispcp._cp_win(m, S)
        if cp is not None:              # dispcp.close_panel's close box
            mo.click(cp[0] + 10, cp[1] + TITLE_H // 2)
            os88qemu.acted(m, lambda: dispcp._cp_win(m, S) is None, secs=10,
                           what="the Control Panel closing")
        settle(m)
        try:
            ww = launch(m, mo, settle)
        except RuntimeError as e:
            ww = None
            say("launch: %s" % e)
        if ww is None:
            if a_shots():
                subprocess.run(["python3", "tools/shot.py", inst.sock,
                                os.path.join(a_shots(), "10-nolaunch.png")])
            no("with no network MUSWIRE.O88 opened no window")
            return

        def b(name, n=1):
            seg = u16(m.read(S("wm_wins") + ww * dispcp.WIN_SIZE
                             + thewire.W_SEG, 2))
            return m.readseg(seg, sym[name], n)
        os88qemu.acted(m, lambda: b("mw_ready")[0] == 1
                       and b("mw_greyok")[0] == 1, secs=10,
                       what="the first wake")
        os88qemu.ui_done(m, S, cap=2.0)
        if a_shots():
            subprocess.run(["python3", "tools/shot.py", inst.sock,
                            os.path.join(a_shots(), "10-nonet.png")],
                           check=True)
        grey = b("mw_grey")[0]
        say("no network: mw_nodrv %d, mw_grey %02X, %d requests"
            % (b("mw_nodrv")[0], grey, len(srv.asked) - n0))
        if b("mw_nodrv")[0] != 1:
            no("with no card [mw_nodrv] is %d" % b("mw_nodrv")[0])
        want = (1 << MWB_DL) | (1 << MWB_PLAY) | (1 << MWB_PREV) \
            | (1 << MWB_NEXT)
        if grey & want != want:
            no("with no network the buttons greyed are %02X, and Download.."
               "., Play, Prev and Next (%02X) must all be" % (grey, want))
        if len(srv.asked) != n0:
            no("with no network the host was asked %s" % srv.paths(n0))
        titles = [thewire.win_title(m, s) for s in dispcp.win_list(m, S)]
        if len(titles) != len(set(titles)) and "Alert" in titles:
            no("an alert came up: %s" % titles)
    finally:
        stop(m, inst)


def stop(m, inst):
    """`quit`, then wait for the process to go - B: is read on the host
    after this, and QEMU flushes the image as it exits"""
    m.quit()
    for _ in range(100):
        try:
            os.kill(inst.pid, 0)
        except (OSError, TypeError):
            break
        time.sleep(0.1)
    inst.close()


def a_shots():
    return os.environ.get("MUSWIRE_SHOTS") or (
        sys.argv[sys.argv.index("--shots") + 1]
        if "--shots" in sys.argv else None)


if __name__ == "__main__":
    main()
