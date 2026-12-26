#!/usr/bin/env python3
"""Floppy Flipper, "Reload tables" (FLIPPER-SPEC 85.5): a disk of tables in the game's
place, changed in the drive while the window is up.

    python3 tests/flipper/ffe15.py [vga|cga|herc ...] [--only flow|swapped|states|damage|scores|nowrite|ready|fixed|tight]

flow     the game's disk out, a disk with no FLIPPER.O88 in: listed, played, played again,
         another such disk by one press, the game's own back; a best score made on the way
         is written to the game's disk alone, and not a byte to the others
swapped  the disk changed before the first press: any disk with the same FLIPPER.O88 is read
         by that one press; one without, or with another build's, has its tables listed and
         gives nothing, and Play runs nothing of another build's
states   what the window says, and that it stays whole: the wrong disk at the first press, a
         disk that cannot be read, one with no table, damaged and foreign ones, a table's
         disk gone when Play is pressed, no memory for a launch (listed
         all the same); no claim grows over presses, and none is left when the window has
         closed
damage   a table file with a byte wrong in its head, its code and each kind of chunk, and the
         disk changed under a load at three of its reads: refused, every claim given back
scores   a close that would lose a score is refused once; put right by the game's disk; a copy
         of the game's disk with settings of its own is not written; a file of eight records
         is read, one of twenty written, and a scored record is the last to be reused
ready    what the window reads by itself while it is looked at (FLIPPER-SPEC 93.4): the disk
         changed, with no press, under each of those reads - the engine, the video module, a
         table's code, the picture - and before each: nothing is kept of the other disk's,
         nothing is said, no claim is left, not a byte is written to it, and with the right
         disk back it plays; a table made ready is not used with another disk in; a new
         disk's table does not begin with the last one's best score
nowrite  the game's own disk with no room for the settings' file: a score is said not to be saved
         and is kept while the window is up, the window then closes at one press, and with room
         made the next one is written; and a settings' file that is there and cannot be read:
         an option changed and the window closed on it is said not to be kept, and the disk is
         not written
fixed    a hard disk: one press reads the folder again and keeps nothing
tight    a launch that fits only without what the button keeps: it plays, down to 3KB to spare;
         the window comes back, or waits for the game's disk; and Reload is good again

A disk is changed by MartyPC's `mount`, as a hand does it: the guest is told nothing. The
suite's flipper-reload-* rows.
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests" / "flipper")]
os.environ.setdefault("OS88_BOOTCACHE", "0")
import heapmap as H        # noqa: E402
import os88marty as M      # noqa: E402
import os88pkg             # noqa: E402
import os88ui              # noqa: E402
import ffe1                # noqa: E402

T = ffe1.T
A = T.A
OUT = ROOT / "build" / "flipper" / "e15"
B = ROOT / "build"


def disk(name, *files):
    out = OUT / name
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["python3", "tools/os88disk.py", "-o", str(out), "--size", "360", "--folder", "SYSTEM/APPDATA",
                    *map(str, files)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    return out


class Run:
    def __init__(self, ui, card):
        self.g = ffe1.Game(ui, card)
        self.m, self.card, self.bad, self.cur = ui.m, card, 0, None

    def sh(self, name, n=1):
        return int.from_bytes(self.m.read(self.g.at("ff_sh") + A[name], n), "little")

    def say(self, what, ok, got=""):
        self.bad += not ok
        print("     %-74s %s" % (what, "yes" if ok else "NO  <- %s" % (got,)), flush=True)

    def st(self):
        """(the status line's sentence, tables listed, whether it is another disk)"""
        names = {v: k[5:] for k, v in A.items() if k.startswith("FFSM_") and k != "FFSM_N"}
        v = self.sh("FFSB_MSG")
        return names.get(v, "-" if not v else v), self.sh("FFSB_NTAB"), self.sh("FFSB_AWAY")

    def name(self):
        i = self.sh("FFSB_TIDX")
        at = self.g.at("ff_sh") + A["FFSB_CFG"] + A["FFY_TAB"] + A["FFYT_SIZE"] * i + A["FFYT_NAME"]
        return self.m.read(at, 16).split(b"\0")[0].decode()

    def claims(self):
        m = self.m
        m.pause(); raw = m.read(m.sym("mem_tab"), H.MEM_MAX * H.MC_SIZE); m.run()
        out = []
        for i in range(H.MEM_MAX):
            r = raw[i * H.MC_SIZE:(i + 1) * H.MC_SIZE]
            seg, para, own = (struct.unpack_from("<H", r, k)[0] for k in (H.MC_SEG, H.MC_PARA, H.MC_OWN))
            if seg and own == self.g.seg:
                out.append(para * 16)
        return sorted(out)

    def pre(self):
        """What the window will make ready next (ffshell.inc FFPR_*)."""
        return self.m.read(self.g.at("ff_pre"), 1)[0]

    def ready(self):
        """Until the window has made ready all it means to: what it holds stands still then."""
        M.until(self.m, lambda _: (self.g.rebase(), self.pre())[1] >= 5, "the window to be ready", guest=90)
        M.guest_sleep(self.m, 0.5); self.g.rebase()

    def press(self, what, key="KeyR"):
        """The key, and the window's own work with it over. -> guest seconds"""
        m, t0 = self.m, self.m.status()["cycles"]
        if key == "mouse":                           # on the button itself, where the window says it is
            x0, y0, x1, y1 = struct.unpack("<4H", m.read(m.lin(self.g.word(self.g.at("ff_wds")), 0) + ffe1.syms("ffshell")["ffw_brects"] + 16, 8))
            self.g.ui.mo.click((x0 + x1) // 2, (y0 + y1) // 2)
        else:
            m.key(key)
        M.guest_sleep(m, 0.3)
        try:
            self.g.ui._ui_done(what, limit=60)
        except M.MartyError:                         # (it never came back: where it is)
            self.g.rebase()
            for _ in range(6):
                m.pause(); r = m.regs(); m.run(); M.guest_sleep(m, 0.21)
                print("       %04X:%04X ss %04X:%04X ds %04X" % tuple(r[k] for k in ("cs", "ip", "ss", "sp", "ds")))
            print("       the package at %05X, ff_err %d, claims %s" % (self.g.base, m.read(self.g.at("ff_err"), 1)[0], self.claims()))
            self.g.shot("e15-%s-stuck.png" % self.card)
            raise
        t = (m.status()["cycles"] - t0) / M.GUEST_HZ
        self.g.rebase()
        return t

    def swap(self, img, wait=3.0):
        M.guest_sleep(self.m, wait)                  # (the motor stops: SPEC.md 18.9.1)
        if self.cur:
            self.m.pause(); self.m.flush(1, str(self.cur)); self.m.run()     # (what was written goes with its disk)
        self.m.mount(1, str(img))
        self.cur = img

    def best(self, stem):
        """The best score the window has for a table, by its file's name."""
        at = self.g.at("ff_sh") + A["FFSB_CFG"]
        return record(self.m.read(at, A["FFY_SIZE"]), stem)

    def shot(self, name):
        M.guest_sleep(self.m, 0.3)
        self.g.shot("e15-%s-%s.png" % (self.card, name))


def booted(card, home, **kw):
    return os88ui.boot("build/os8088-360.img", apps=str(home), machine=ffe1.MACHINE[card], quick=True, **kw)


def fresh(card, name="home", src="event360.img"):
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / ("%s-%s-%d.img" % (name, card, os.getpid()))
    shutil.copy(B / src, p)
    return p


def cfg(img):
    """FLIPPER.CFG's bytes off a 360KB image, or None (mtools, an independent reader)."""
    r = subprocess.run(["mtype", "-i", str(img), "::SYSTEM/APPDATA/FLIPPER.CFG"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def record(c, stem):
    for i in range(A["FFY_TAB"], len(c), A["FFYT_SIZE"]):
        if c[i:i + 8] == stem.ljust(8).encode():
            return struct.unpack_from("<I", c, i + A["FFYT_BEST"])[0]
    return None


def play(r, table, score=None):
    """The selected table, to its first frame and back out. -> the launch's times"""
    ffe1.Game.TABLE = {"640K": "ffk640", "EH": "ffeh"}[table]
    r.g.e = {**ffe1.syms("ffeng"), **ffe1.syms(ffe1.Game.TABLE)}
    t = r.g.start()
    M.guest_sleep(r.m, 0.5)
    r.peak = r.claims()
    if score:
        r.m.pause(); r.m.write(r.g.eat("ffe_hs"), struct.pack("<I", score)); r.m.run()
        M.guest_sleep(r.m, 0.3)
    r.press("Esc", "Escape")
    return t


def flow(card):
    home = fresh(card)
    tabs, other = disk("tables-%s.img" % card, B / "640K.FFT"), disk("other-%s.img" % card, B / "EVENTHZN.FFT")
    was = {p: p.read_bytes() for p in (tabs, other)}
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home
        r.shot("open")
        t = r.press("first", "mouse")
        c1 = r.claims()
        r.say("the first press, on the button: change the disk (%.1f s)" % t, r.st() == ("CHANGE", 1, 0), r.st())
        eng, win = (-(-(B / f).stat().st_size // 512) * 512 for f in ("ffeng.bin", "ffshell.bin"))
        r.say("...and what is held is the window's part, the engine and under 27KB",
              len(c1) == 3 and c1[0] < 27 * 1024 and abs(c1[1] - win) <= 1024 and abs(c1[2] - eng) <= 1024, (c1, win, eng))
        r.shot("change")
        r.swap(tabs)
        t = r.press("second")
        r.say("the second: that disk's table alone is listed (%.1f s)" % t, r.st() == ("-", 1, 1) and r.name() == "640K", (r.st(), r.name()))
        r.shot("tables")
        t = play(r, "640K", 765432)
        r.say("it plays with no FLIPPER.O88 in the drive (%.1f s), 8 claims at most" % t[0], len(r.peak) <= 8, r.peak)
        print("       in the game: %.1f KB in %d claims" % (sum(r.peak) / 1024, len(r.peak)))
        r.say("back: nothing more held; its score waits for the game's disk", r.st() == ("KEPT", 1, 1) and r.claims() == c1, (r.st(), r.claims()))
        r.shot("kept")
        t = play(r, "640K")
        r.say("again (%.1f s)" % t[0], r.st() == ("KEPT", 1, 1) and r.claims() == c1, (r.st(), r.claims()))
        r.swap(other)
        r.press("another")
        r.say("another disk of tables, by one press", r.name() == "EVENT HORIZON" and r.st()[1:] == (1, 1), (r.st(), r.name()))
        play(r, "EH")
        r.say("...whose table does not take the last one's best score", r.best("EVENTHZN") == 0, r.best("EVENTHZN"))
        r.swap(home)
        t = r.press("home")
        r.say("the game's disk again, by one press (%.1f s)" % t, r.st() == ("-", 1, 0), r.st())
        r.swap(tabs)                                   # (and home's bytes are on the host)
        c = cfg(home)
        r.say("the score is in the game's FLIPPER.CFG", c and record(c, "640K") == 765432, c and record(c, "640K"))
        r.press("once more")
        r.swap(home)
        r.say("neither other disk has had a byte written", all(p.read_bytes() == b for p, b in was.items()))
    return not r.bad


def states(card):
    home = fresh(card)
    blank = OUT / ("blank-%s.img" % card); blank.write_bytes(b"\xF6" * 368640)
    empty = disk("empty-%s.img" % card, B / "flipper.o88")
    f = bytearray((B / "640K.FFT").read_bytes())
    sub = OUT / ("s" + card); sub.mkdir(exist_ok=True); old = sub / "OLD.FFT"; f[A["FFT_ABI"]] -= 1; old.write_bytes(f)
    junk = sub / "JUNK.FFT"; junk.write_bytes(b"\0" * 9000)
    bad = disk("bad-%s.img" % card, old, junk)
    tabs = disk("tables-%s.img" % card, B / "640K.FFT")
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home; m, g = r.m, r.g
        r.ready()                                      # (the engine and the video module are here by now)
        c0 = r.claims()
        m.write(g.at("ff_need"), b"\xFA" * 3)          # (a table that wants 500KB)
        t = r.press("no memory", "mouse")
        r.say("no memory for a launch: the disk's tables are listed all the same (%.1f s)" % t, r.st() == ("-", 1, 0) and r.name() == "EVENT HORIZON", r.st())
        r.ready(); r.swap(tabs)
        m.write(g.at("ff_need"), b"\xFA" * 3)
        r.press("...and another's")
        r.say("...and another disk's, with nothing kept", r.st() == ("-", 1, 1) and r.name() == "640K" and max(r.claims()) == max(c0), (r.st(), r.claims()))
        r.swap(home); r.press("home"); r.press("home, its own tables"); r.ready()
        r.say("the game's back in: kept, and by a press more its own table", r.st() == ("-", 1, 0) and r.name() == "EVENT HORIZON", (r.st(), r.name()))
        r.swap(tabs)
        r.press("Play, with the disk gone", "Enter")
        r.say("Play with the table's disk gone says so", r.sh("FFSB_ERR") == 9, r.sh("FFSB_ERR"))
        r.shot("gone")
        r.swap(home)
        r.press("the game's"); c1 = r.claims()
        r.say("the game's back in: its own table", r.st() == ("-", 1, 0), r.st())
        for what, img, want in (("a disk that cannot be read", blank, ("NODISK", 0, 1)), ("a disk with no table", empty, ("-", 0, 1)),
                                ("a table of another version, and junk", bad, ("BAD", 0, 1)), ("a disk with one", tabs, ("-", 1, 1))):
            r.swap(img)
            t = r.press(what)
            r.say("%s (%.1f s)" % (what, t), r.st() == want and r.claims() == c1, (r.st(), r.claims()))
            r.shot({"NODISK": "nodisk", "BAD": "badtable"}.get(want[0], "notable" if not want[1] else "one"))
        r.swap(empty)
        r.press("Play, the table's disk out", "Enter")
        r.say("a table listed whose disk is out", r.sh("FFSB_ERR") == 9 and r.claims() == c1, (r.sh("FFSB_ERR"), r.claims()))
        r.shot("gone2")
        r.swap(tabs)
        for i in range(4):
            r.press("again")
        r.say("four presses more: what is held is the same", r.claims() == c1, r.claims())
        r.swap(home)
        r.press("home")
        ui.close(ui.window("Floppy Flipper")); M.guest_sleep(m, 1)
        r.say("the window closed: every claim gone", r.claims() == [], r.claims())
    return not r.bad


def swapped(card):
    """The disk changed BEFORE the first press (FLIPPER-SPEC 85.5): the parts come off any
    disk with the same FLIPPER.O88, and off no other."""
    game = (B / "flipper.o88").read_bytes()
    home, like = (disk("%s-%s.img" % (n, card), B / "flipper.o88", B / t) for n, t in (("alike1", "EVENTHZN.FFT"), ("alike2", "640K.FFT")))
    six = fresh(card, "six", "640k-360.img")
    d = OUT / ("w" + card); d.mkdir(exist_ok=True)
    f = bytearray(game); f[-3000] ^= 0x41; o, z = where(game, ffe1.MODULE[card]); f[o + len(z) // 2] ^= 0x41; (d / "flipper.o88").write_bytes(f)
    wrong = disk("wrong-%s.img" % card, d / "flipper.o88", B / "640K.FFT")
    tabs = disk("tables-%s.img" % card, B / "640K.FFT")
    was = {p: p.read_bytes() for p in (wrong, tabs)}
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home; r.ready(); c0 = r.claims()
        for what, img in (("no FLIPPER.O88 on it", tabs), ("another build's, of the same size", wrong)):
            r.swap(img); r.press(what)
            r.say("%s: its tables listed, and nothing kept" % what, # (a video module that stood ready may go)
                  r.st() == ("-", 1, 1) and r.name() == "640K" and all(c in c0 for c in r.claims()), (r.st(), r.claims(), c0))
        r.press("Play off it", "Enter")                 # (the wrong build's: the last one tried)
        r.say("...and Play runs nothing of another build's", r.sh("FFSB_ERR") == 3, (r.st(), r.sh("FFSB_ERR")))
        r.shot("refused")
        r.swap(six)
        t = r.press("one press", "mouse"); c1 = r.claims()
        r.say("a disk with the same one: its table, by one press (%.1f s)" % t, r.st() == ("-", 1, 1) and r.name() == "640K", (r.st(), r.name()))
        r.shot("one press")
        t = play(r, "640K", 765432)
        r.say("it plays (%.1f s), and its score waits for the game's disk" % t[0], r.st() == ("KEPT", 1, 1) and r.claims() == c1, (r.st(), r.claims()))
        r.swap(home); r.press("home")
        r.say("the game's own again", r.st() == ("-", 1, 0) and r.name() == "EVENT HORIZON", (r.st(), r.name()))
        r.swap(tabs)
        c = cfg(home)
        r.say("...and it has the score", c and record(c, "640K") == 765432, c and record(c, "640K"))
        r.say("the refused disks have not had a byte written", all(p.read_bytes() == b for p, b in was.items()))
    home2 = disk("alike1-%s.img" % card, B / "flipper.o88", B / "EVENTHZN.FFT")
    bad = r.bad
    with booted(card, home2) as ui:
        r = Run(ui, card); r.bad = bad; r.cur = home2; r.ready(); r.swap(like)
        r.press("a disk alike")
        r.say("a disk whose FLIPPER.O88 lies where the game's does: its own table", r.name() == "640K" and r.st()[:2] == ("-", 1), (r.st(), r.name()))
    return not r.bad


def chunks(f):
    n, = struct.unpack_from("<H", f, A["FFT_NCHUNK"])
    return [struct.unpack_from("<BBBBIHH", f, A["FFT_DIR"] + A["FFD_SIZE"] * i) for i in range(n)]


def damage(card):
    home, tabs = fresh(card), disk("tables-%s.img" % card, B / "640K.FFT")
    good = (B / "640K.FFT").read_bytes()
    K = {"vga": 0, "cga": 1, "herc": 2}[card]
    mine = [c for c in chunks(good) if c[1] in (K, 255) and not c[2] & A["FFDF_INLINE"] and c[0] not in (A["FFC_HELP"], A["FFC_SHOT"])]
    at = {"the head": 100}
    for name, cid in (("the code", "FFC_CODE"), ("the map", "FFC_COLL"), ("the ball", "FFC_BALL"), ("the picture", "FFC_ART"), ("the displays", "FFC_SCENES")):
        c = [c for c in mine if c[0] == A[cid]][0]    # (the finder takes the first)
        at[name] = c[4] + c[5] // 2
    imgs = {}
    for i, (name, o) in enumerate(at.items()):
        f = bytearray(good); f[o] ^= 0x41
        p = OUT / ("x" + card); p.mkdir(exist_ok=True); q = p / "640K.FFT"; q.write_bytes(f)
        imgs[name] = disk("dam%d-%s.img" % (i, card), q)
    junk = OUT / ("noise-%s.img" % card)
    noise = bytearray(tabs.read_bytes()[:12 * 512] + bytes((i * 7 + (i >> 8)) & 255 for i in range(368640 - 12 * 512)))
    noise[39:43] = b"JUNK"                         # (a disk of its own: SPEC.md 18.8.2.1)
    junk.write_bytes(noise)
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home; m, g = r.m, r.g
        r.press("first"); c1 = r.claims()
        for name, img in imgs.items():
            r.swap(img); r.press("reload")
            r.press("play", "Enter")
            r.say("a byte wrong in %s: refused, nothing kept" % name, r.sh("FFSB_ERR") == 4 and r.claims() == c1, (r.sh("FFSB_ERR"), r.claims()))
        r.shot("damaged")
        # the load's reads: a group of chunks each, 18KB at a time (FLIPPER-SPEC 93.2, 102.2)
        runs, piece = [], 18432
        for c in sorted((c for c in mine if c[0] != A["FFC_CODE"]), key=lambda c: c[4]):
            if runs and runs[-1][1] == c[4] and not c[2] & A["FFDF_GROUP"]:
                runs[-1][1] = c[4] + c[5]
            else:
                runs.append([c[4], c[4] + c[5]])
        read = []
        for a_, z in runs:
            a_, z = a_ // 1024 * 1024, -(-z // 1024) * 1024
            read += [min(e, z) for e in range((a_ // piece + 1) * piece, z + piece, piece)]
        n = len(read)
        for k in (1, n // 2, n - 1):                   # the disk changed when the load's k-th read has been asked for
            r.swap(tabs); r.press("reload")
            r.say("the good disk in: its table is listed", r.st() == ("-", 1, 1), r.st())
            m.write(g.at("ff_next"), b"\0" * 4)
            m.key("Enter")

            def asked():
                g.rebase()
                v, = struct.unpack("<I", m.read(g.at("ff_next"), 4))
                return v != 0xFFFFFFFF and v >= read[k - 1]
            M.until(m, lambda _: asked(), "read %d" % k, poll=0.02, guest=60)
            m.pause(); m.mount(1, str(junk)); r.cur = None; m.run()
            M.guest_sleep(m, 0.5); ui._ui_done("the load to be over", limit=200); g.rebase()
            r.say("the disk changed at read %d of %d: refused, nothing kept" % (k, n), r.sh("FFSB_ERR") == 4 and r.claims() == c1, (r.sh("FFSB_ERR"), r.claims()))
        r.swap(tabs); r.press("reload")
        t = play(r, "640K")
        r.say("and the good disk plays still (%.1f s)" % t[0], r.sh("FFSB_ERR") == 0 and r.claims() == c1, r.claims())
    return not r.bad


def shut(r):
    """One press on the close box."""
    w = r.g.ui.window("Floppy Flipper")
    r.g.ui.mo.click(w.x + 12, w.y + 8)
    M.guest_sleep(r.m, 4)
    return "Floppy Flipper" not in r.g.ui.titles()


def record8(stem, size, best, name):
    return stem.ljust(8).encode() + struct.pack("<II", size, best) + name.encode().ljust(16, b"\0")


def put(img, c):
    p = OUT / ("c%d" % os.getpid()); p.mkdir(exist_ok=True); p = p / "FLIPPER.CFG"; p.write_bytes(c)
    subprocess.run(["mcopy", "-o", "-i", str(img), str(p), "::SYSTEM/APPDATA/FLIPPER.CFG"], check=True)


def scores(card):
    head = b"FFY\1" + bytes([0, 1, 2, 0]) + b"EVENTHZN"
    eh, k6 = (B / "EVENTHZN.FFT").stat().st_size, (B / "640K.FFT").stat().st_size
    tabs = disk("tables-%s.img" % card, B / "640K.FFT")
    # --- a file of eight records, as it was; a close with a score that has nowhere to go
    home = fresh(card, "old8")
    put(home, head + record8("EVENTHZN", eh, 4242, "EVENT HORIZON") + b"".join(record8("OLD%d" % i, 9, 100 + i, "OLD") for i in range(7)))
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home; m = r.m
        r.say("a file of eight records is read", int.from_bytes(m.read(r.g.at("ff_sh") + A["FFSB_CFG"] + A["FFY_TAB"] + A["FFYT_BEST"], 4), "little") == 4242)
        r.press("first"); r.swap(tabs); r.press("second")
        play(r, "640K", 888888)
        gone = shut(r)
        r.say("closing with a score unsaved: refused once, and why", not gone and r.st()[0] == "CLOSE", (gone, r.st()))
        r.shot("close")
        r.swap(home)
        r.say("the game's disk in, and closed again: it goes", shut(r))
        m.pause(); m.flush(1, str(home)); m.run()
        c = cfg(home)
        r.say("...the score written, twenty records, the old ones kept", len(c) == A["FFY_SIZE"] and record(c, "640K") == 888888 and record(c, "EVENTHZN") == 4242
              and all(record(c, "OLD%d" % i) == 100 + i for i in range(7)), (len(c), record(c, "640K")))
    bad = r.bad
    # --- the second close lets go; a copy of the game's disk is not the game's; a full file
    home = fresh(card, "full")
    recs = [record8("EVENTHZN", eh, 4242, "EVENT HORIZON")] + [record8("T%d" % i, 9, 0 if i == 13 else 100 + i, "T") for i in range(19)]
    put(home, head + b"".join(recs))
    copy = fresh(card, "copy"); put(copy, head + record8("EVENTHZN", eh, 5, "EVENT HORIZON") + bytes(19 * 32)); was = copy.read_bytes()
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home; m = r.m
        r.press("first"); r.swap(tabs); r.press("second")
        play(r, "640K", 999999)
        r.swap(copy); r.press("a copy")
        r.say("a copy of the game's disk is another disk", r.st() == ("KEPT", 1, 1), r.st())
        r.swap(tabs)
        r.say("...and is not written", copy.read_bytes() == was)
        ok = shut(r), shut(r)
        r.say("closed twice with the tables' disk in: it goes the second time", ok == (False, True), ok)
    bad += r.bad
    c = cfg(home)
    print("       (the score is lost, as the window said: %s)" % (record(c, "640K"),))
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home; m = r.m
        r.press("first"); r.swap(tabs); r.press("second")
        play(r, "640K", 777777)
        r.swap(home); r.press("home"); r.swap(tabs)
        c = cfg(home)
        r.say("a full file: the record with no score is the one taken", record(c, "640K") == 777777 and record(c, "T13") is None
              and all(record(c, "T%d" % i) == 100 + i for i in range(19) if i != 13), c and [c[i:i + 8] for i in range(16, len(c), 32)])
    return not (bad + r.bad)


def nowrite(card):
    """The game's own disk, and not a cluster free on it: a score is not lost without a word."""
    home = fresh(card, "nofree")
    free = 0
    pad = OUT / ("pad%d" % os.getpid())
    for n in (64, 8, 1):                             # (until the disk has no cluster left)
        while True:
            pad.write_bytes(b"x" * 1024 * n)
            if subprocess.run(["mcopy", "-i", str(home), str(pad), "::PAD%d" % free], capture_output=True).returncode:
                break
            free += 1
    pad.unlink()
    subprocess.run(["mdel", "-i", str(home), "::PAD%d" % free], capture_output=True)    # (what the last one left of itself)
    pad.write_bytes(b"x")
    while not subprocess.run(["mcopy", "-i", str(home), str(pad), "::PAE%d" % free], capture_output=True).returncode:
        free += 1
    pad.unlink()
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home; m = r.m
        r.say("a disk with no room: the window opens and says nothing of it", r.st()[0] == "-", r.st())
        play(r, "EH", 888888)
        M.guest_sleep(m, 4); r.g.rebase()
        r.say("a score it will not take: the window says so, and keeps it", r.st()[0] == "NOWR" and r.best("EVENTHZN") == 888888, (r.st(), r.best("EVENTHZN")))
        r.shot("nowrite")
        play(r, "EH")
        M.guest_sleep(m, 4); r.g.rebase()
        r.say("...and says it again after the next game", r.st()[0] == "NOWR", r.st())
        r.say("...and does not hold the window for what it has said", shut(r))
    bad = r.bad
    r2 = subprocess.run(["mdel", "-i", str(home), "::PAD0"], capture_output=True)
    assert r2.returncode == 0, r2.stderr
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home; m = r.m
        play(r, "EH", 777777)
        M.guest_sleep(m, 4); r.g.rebase()
        r.say("with room made it is written, and nothing said", r.st()[0] == "-", r.st())
        m.pause(); m.flush(1, str(home)); m.run()
        r.say("...into the file", (c := cfg(home)) is not None and record(c, "EVENTHZN") == 777777, c and len(c))
    bad += r.bad
    b = bytearray(home.read_bytes())
    struct.pack_into("<H", b, b.index(b"FLIPPER CFG") + 26, 0xF00)    # (its first cluster: past the disk's last)
    home.write_bytes(b)
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home; m = r.m
        r.ready()
        r.press("the options", "KeyO"); r.press("five balls", "KeyG")
        gone = shut(r)
        r.say("a file that cannot be read: closed from the options, held once and said", not gone and r.st()[0] == "NOWR" and not r.sh("FFSB_PAGE"),
              (gone, r.st(), r.sh("FFSB_PAGE")))
        r.say("...and let go the next time", shut(r))
        m.pause(); m.flush(1, str(home)); m.run()
        r.say("...and not a byte was written over it", home.read_bytes() == bytes(b))
    return not (bad + r.bad)


def fixed(card):
    OUT.mkdir(parents=True, exist_ok=True)
    vhd = OUT / ("c-%s.vhd" % card)
    subprocess.run(["python3", "tools/os88hdd.py", "--template", "build/martypc/run/media/hdds/default_xtide.vhd", "--out", str(vhd),
                    "--kernel", "build/kernel.sys", "--vbr", "build/boothd.bin", "--mbr", "build/mbr.bin"]
                   + [x for n, f in (("HDD.DRV", "hdd.drv"), ("FLIPPER.O88", "flipper.o88"), ("EVENTHZN.FFT", "EVENTHZN.FFT"), ("640K.FFT", "640K.FFT"))
                      for x in ("--file", "%s=build/%s" % (n, f))], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    m = M.launch(None, machine="os8088_xt_hdd", extra=["--mount", "hd:0:" + str(vhd)], boot=False)
    try:
        m.run()
        ui = os88ui.UI(m); ui.up(limit=300); M.no_saver(m)
        ffe1.Game.__init__.__defaults__ = ("C",)
        r = Run(ui, card)
        ffe1.Game.__init__.__defaults__ = ("B",)
        r.ready(); c0 = r.claims()
        r.say("off a hard disk: both tables", r.st() == ("-", 2, 0), r.st())
        t = r.press("reload"); r.ready()
        r.say("one press reads the folder again (%.1f s) and holds nothing" % t, r.st() == ("-", 2, 0) and r.claims() == c0, (r.st(), r.claims()))
        r.shot("fixed")
        t = play(r, "EH")
        r.say("and it plays (%.1f s)" % t[0], r.sh("FFSB_ERR") == 0)
    finally:
        m.quit()
    return not r.bad


def noise(name, like):
    """A disk that mounts and is nothing: every sector behind its folders wrong, a serial of its own."""
    p = OUT / name
    b = bytearray(like.read_bytes()[:12 * 512] + bytes((i * 7 + (i >> 8)) & 255 for i in range(368640 - 12 * 512)))
    b[39:43] = b"JUNK"
    p.write_bytes(b)
    return p


def where(f, part):
    """A part's stream in FLIPPER.O88, or the code chunk's in a table's file: (offset, bytes)."""
    if part is None:
        c = next(c for c in chunks(f) if c[0] == A["FFC_CODE"])
        return c[4], bytes(f[c[4]:c[4] + c[5]])
    img, row = os88pkg.image_unwrap(bytes(f)), ["ffeng", "ffvga", "ffcga", "ffherc", "ffshell"].index(part)
    at = ffe1.syms("flipper")["op_table"] + 10 + 8 * row          # (apps/os88parts.inc: OP_T_ROWS, OP_R_OFF, OP_R_ZKB)
    off, _, n = struct.unpack_from("<HHH", img, at + 2)
    return off * 16, bytes(f[off * 16:off * 16 + n])


def ready(card):
    """A hand at the drive while the window reads by itself. Each step is met at the first
    int 13h call of the read itself, and once more a moment before the step."""
    tabs = disk("r-tables-%s.img" % card, B / "640K.FFT")
    home0 = fresh(card)
    # another disk with the same names and sizes and other bytes; and one with no name of ours
    twin, none = noise("r-twin-%s.img" % card, home0), disk("r-other-%s.img" % card, B / "640K.FFT")
    labels = {"the engine": "ff_engine", "the video module": "ff_video", "the table's code": "ff_table.read"}
    for what, lab in labels.items():
        for how, img in (("another disk with the same names", twin), ("a disk with none of them", none)):
            home = fresh(card); was = img.read_bytes()
            with booted(card, home) as ui:
                r = Run(ui, card); r.cur = home; m, g = r.m, r.g
                step = {"the engine": 1, "the video module": 2, "the table's code": 3}[what]
                M.until(m, lambda _: (g.rebase(), r.pre())[1] >= step, "the step before", guest=60)
                g.rebase(); m.pause()
                hit = g.stop(g.at(lab), 60); m.bp_exec()
                iv = struct.unpack("<HH", m.read(0x4C, 4)); g.stop((iv[1] << 4) + iv[0], 60); m.bp_exec()
                m.mount(1, str(img)); r.cur = None; m.run()
                r.ready()
                eng, vid, tab = (m.read(g.at(n), 1)[0] for n in ("ff_eng", "ff_fetched", "ff_tabin"))
                got = {"the engine": eng, "the video module": vid, "the table's code": tab}[what]
                cl = r.claims()
                r.say("%s: %s in as it is read: nothing of it kept, and no more read" % (what, how), not got and not tab and
                      len(cl) == 1 + eng + vid, (eng, vid, tab, cl))
                r.say("...nothing is said, and the window stands", r.sh("FFSB_ERR") == 0 and r.st() == ("-", 1, 0), (r.sh("FFSB_ERR"), r.st()))
                m.pause(); m.flush(1, str(OUT / ("r-back-%s.img" % card))); m.run()
                r.say("...and not a byte was written to it", (OUT / ("r-back-%s.img" % card)).read_bytes() == was)
                m.mount(1, str(home)); M.guest_sleep(m, 3)
                t = play(r, "EH")
                r.say("with the game's disk back it plays (%.1f s)" % t[0], r.sh("FFSB_ERR") == 0, r.sh("FFSB_ERR"))
            if r.bad:
                return False
    # a byte wrong in what each step reads, which unpacks all the same: only its sum knows
    packed = (B / "flipper.o88").read_bytes()
    for what, part, flag in (("the engine", "ffeng", "ff_eng"), ("the video module", ffe1.MODULE[card], "ff_fetched"), ("the table's code", None, "ff_tabin")):
        f = bytearray(packed if part else (B / "EVENTHZN.FFT").read_bytes())
        lo, z = where(f, part)
        o = lo + len(z) - 1                            # (its last byte is the output's last, as it is: tools/ffpack.py)
        f[o] ^= 0x10
        p = OUT / ("y" + card); p.mkdir(exist_ok=True)
        q = p / ("FLIPPER.O88" if part else "EVENTHZN.FFT"); q.write_bytes(f)
        img = disk("r-byte-%s-%s.img" % (part or "code", card), B / "EVENTHZN.FFT" if part else q, q if part else B / "flipper.o88")
        with booted(card, img) as ui:
            r = Run(ui, card); r.cur = img; r.ready()
            r.say("%s with one byte wrong on the disk: not kept" % what, r.m.read(r.g.at(flag), 1) == b"\0", r.m.read(r.g.at(flag), 1))
        if r.bad:
            return False
    # changed after all was ready, and nobody pressed: the ready table is not used with another disk
    home = fresh(card)
    with booted(card, home) as ui:
        r = Run(ui, card); r.cur = home; m, g = r.m, r.g
        r.ready(); r.say("all three are ready, unpressed", (m.read(g.at("ff_eng"), 1), m.read(g.at("ff_fetched"), 1), m.read(g.at("ff_tabin"), 1)) == (b"\1", b"\1", b"\1"))
        r.swap(none); r.press("Play, unpressed, the table gone", "Enter")
        r.say("Play with another disk in, no press made: refused as a file that is not there", r.sh("FFSB_ERR") == 4 and m.read(g.at("ff_tabin"), 1) == b"\0", (r.sh("FFSB_ERR"), m.read(g.at("ff_tabin"), 1)))
        r.swap(home); M.guest_sleep(m, 1)
        t = play(r, "EH"); r.say("and the game's back in: it plays (%.1f s)" % t[0], r.sh("FFSB_ERR") == 0)
        # another build of the same table, its file's name and size the same: it is that one that plays
        f = bytearray((B / "EVENTHZN.FFT").read_bytes())
        f[A["FFT_NAME"]:A["FFT_NAME"] + 13] = b"EVENT HORIZOM"
        head = f[:A["FFT_DIR"] + A["FFD_SIZE"] * struct.unpack_from("<H", f, A["FFT_NCHUNK"])[0]]
        struct.pack_into("<H", head, A["FFT_SUM"], 0)
        f[:len(head)] = head; struct.pack_into("<H", f, A["FFT_SUM"], -T.words(head) & 0xFFFF)
        p = OUT / ("z" + card); p.mkdir(exist_ok=True); q = p / "EVENTHZN.FFT"; q.write_bytes(f)
        two = disk("r-two-%s.img" % card, q, B / "flipper.o88")
        r.ready(); m.mount(1, str(two)); r.cur = None         # (at once: the motor may be turning)
        g.TABLE = "ffeh"; t = g.start()
        nm = m.read(g.ebase + g.word(g.at("ff_ehead")) + A["FFT_NAME"], 13)
        r.say("ready, and changed at once for another build of it: that one plays, by its own head", nm == b"EVENT HORIZOM", nm)
        r.press("Esc", "Escape"); r.swap(home)
        # after a press: a tables' disk changed as its code, and its picture, are read by themselves
        r.press("first"); c1 = r.claims()
        twin2 = noise("r-twin2-%s.img" % card, tabs)
        for lab, what in (("ff_table.read", "code"), ("ff_shpic.got", "picture")):
            r.swap(tabs)
            m.key("KeyR"); g.rebase(); g.stop(g.at(lab), 60); m.bp_exec()
            iv = struct.unpack("<HH", m.read(0x4C, 4)); g.stop((iv[1] << 4) + iv[0], 60); m.bp_exec()
            m.mount(1, str(twin2)); r.cur = None; m.run(); r.ready()
            r.say("a tables' disk changed as its %s is read: nothing of it kept or shown" % what,
                  m.read(g.at("ff_tabin"), 1) == b"\0" and (what == "code" or r.sh("FFSB_PICH", 2) == 0) and r.claims() == c1,
                  (m.read(g.at("ff_tabin"), 1), r.sh("FFSB_PICH", 2), r.claims()))
            r.press("Play", "Enter")
            r.say("...and Play refuses what is in the drive", r.sh("FFSB_ERR") in (4, 9) and r.claims() == c1, (r.sh("FFSB_ERR"), r.claims()))
        r.swap(tabs); r.press("reload"); r.ready()
        r.say("the disk back, one press: its code is ready", m.read(g.at("ff_tabin"), 1) != b"\0" and r.claims() == c1)
        r.swap(twin2); r.press("Play", "Enter")
        r.say("ready, and the disk changed for one with its names: not used", r.sh("FFSB_ERR") in (4, 9) and r.claims() == c1, r.sh("FFSB_ERR"))
        r.swap(tabs); r.press("reload"); t = play(r, "640K")
        r.say("and it plays (%.1f s)" % t[0], r.sh("FFSB_ERR") == 0 and r.claims() == c1, r.claims())
    return not r.bad


def squeeze(r, over):
    """Memory taken by a pinned claim of somebody else's, until a launch has `over` KB more than it
    wants. What it has and wants are the package's own figures, read as ff_memory answers."""
    m, g = r.m, r.g
    g.rebase(); m.pause(); m.bp_exec(g.at("ff_memory")); m.run()
    m.key("Enter"); assert m.wait_stop(60) == "breakpoint", "Enter asked for no memory"
    q = m.regs(); back = struct.unpack("<H", m.read(m.lin(q["ss"], q["sp"]), 2))[0]
    m.bp_exec(m.lin(q["cs"], back)); m.run(); assert m.wait_stop(60) == "breakpoint"
    q = m.regs(); has, needs = q["bx"], q["ax"]
    take = (has - needs - over) * 64
    assert take > 0, "it is short already: has %d, needs %d" % (has, needs)
    raw = m.read(m.sym("mem_tab"), H.MEM_MAX * H.MC_SIZE)
    rec = [struct.unpack_from("<5H", raw, i * H.MC_SIZE) for i in range(H.MEM_MAX)]
    used = sorted((c[0], c[0] + c[1]) for c in rec if c[0])
    gap = max((b[0] - a[1], a[1]) for a, b in zip(used, used[1:] + [(0xA000, 0)]))
    n = min(take, gap[0]) & ~31
    slot = next(i for i, c in enumerate(rec) if not c[0])
    m.write(m.sym("mem_tab") + slot * H.MC_SIZE, struct.pack("<5H", gap[1] + gap[0] - n, n, 0xFF13, 0, 0))
    m.bp_exec(); m.run()
    print("       a launch had %d KB for the %d it wants: %d taken, %d over" % (has, needs, n // 64, has - needs - n // 64))
    return slot


def tight(card):
    """A launch that fits only without what "Reload tables" keeps (FLIPPER-SPEC 85.6)."""
    home, tabs = fresh(card), disk("tables-%s.img" % card, B / "640K.FFT")
    bad = 0
    for over, left in ((20, "the window's part"), (3, "nothing")):
        with booted(card, home) as ui:
            r = Run(ui, card); r.bad, r.cur = bad, home; m, g = r.m, r.g
            r.press("first"); r.swap(tabs); r.press("second"); r.ready()
            ffe1.Game.TABLE = "ffk640"
            rows = lambda: (g.rebase(), m.read(g.at("ff_krow"), 1)[0], m.read(g.at("ff_krow") + 8, 1)[0])[1:]
            print("     -- %d KB over: %s kept" % (over, left))
            r.say("both are kept", all(rows()), rows())
            squeeze(r, over)
            M.until(m, lambda _: (g.rebase(), m.read(g.at("ff_link") + A["FFL_VSEG"], 2) != b"\0\0" and m.read(g.at("ff_err"), 1) == b"\0")[1], "the game", guest=90)
            M.guest_sleep(m, 4)
            r.say("it plays, with less kept", m.read(g.at("ff_err"), 1) == b"\0" and not all(rows()), (m.read(g.at("ff_err"), 1), rows()))
            r.press("Esc", "Escape"); M.guest_sleep(m, 4)
            on = lambda: (g.rebase(), m.read(g.at("ff_shon"), 1)[0])[1]
            if rows()[1]:
                r.say("the window is back by itself", on() == 1, on())
            else:
                if not on():
                    r.shot("bare")
                    r.press("a key, the wrong disk in", "Space"); M.guest_sleep(m, 3)
                    r.say("the window waits for the game's disk", on() == 0, on())
                    r.swap(home); r.press("a key", "Space"); M.guest_sleep(m, 6)
                    r.say("...and is back with it in, by a key", on() == 1, on())
                    r.ready(); r.swap(tabs)             # (it reads what a launch wants while it is in)
                    t = play(r, "640K"); M.guest_sleep(m, 4)
                    r.say("the table's disk in again: it plays (%.1f s)" % t[0], r.sh("FFSB_ERR") == 0, r.sh("FFSB_ERR"))
                    if not on():
                        r.swap(home); r.press("a key", "Space"); M.guest_sleep(m, 6); r.swap(tabs)
                else:
                    r.say("the window never went", True)
            if not m.read(g.at("ff_fetched"), 1)[0]:
                r.press("Play", "Enter"); M.guest_sleep(m, 2)
                r.say("Play asks for the game's own disk", r.st()[0] == "GAME", (r.st(), r.sh("FFSB_ERR")))
            r.shot("tight-%d" % over)
            r.swap(home); r.press("the game's")
            r.say("Reload with it in: change the disk", r.st()[0] == "CHANGE" and all(rows()), (r.st(), rows()))
            r.swap(tabs); r.press("the table's")
            r.say("...and the table's: listed", r.st()[1:] == (1, 1) and r.name() == "640K", (r.st(), r.name()))
            bad = r.bad
    return not bad


LEGS = dict(flow=flow, swapped=swapped, states=states, damage=damage, scores=scores, nowrite=nowrite, ready=ready, fixed=fixed, tight=tight)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--only", default="flow,states")
    a = ap.parse_args()
    ffe1.B = B
    ok = True
    for c in a.cards:
        for leg in a.only.split(","):
            print("==== %s: %s" % (c, leg), flush=True)
            ok = LEGS[leg](c) and ok
    sys.exit(0 if ok else 1)
