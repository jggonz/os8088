#!/usr/bin/env python3
"""rrprobe.py - the host side of Regulus Run's DEBUG BLOCK (MartyPC).

docs/REGULUS-SPEC.md 9 is the contract and apps/regulus/rrabi.inc its
constants, which this file READS rather than repeats. The block is RRDB_SIZE
bytes at RR_DBG_OFF in the spine's segment: found through the package's window, so
no symbol map of the package is needed (the kernel's, for the window table,
is tools/os88sym.py's as for every MartyPC tool).

As a library, over a Marty you already hold (tools/os88ui.py's `ui.m`):

    import rrprobe
    p = rrprobe.Probe(ui.m)             # finds the 'Regulus Run' window
    b = p.block()                       # a dict: ticks, frames, slots, ...
    p.wait_ticks(36)                    # the GUEST's own tick counter
    r = p.command("ping", 41)           # mailbox: write, wait for RRMB_SEQ
    p.command("load", rrprobe.K["RRM_DBG"]); p.command("unload", 5)
    p.command("fuzz", 0x1234, 2000)     # DBG's (REGULUS-SPEC 16.3)
    c = p.cache()                       # the modules: directory, residency,
    print(p.cache_text(c))              #   reads, misses, evictions, doors
    p.command("evict", rrprobe.K["RRM_STN"])    # a KEEP image forgotten: a miss
    p.mode("SYSTEM")                    # a mode row - through the RETURN
                                        #   DOOR when its module is not resident

From a shell, against a free instance (`os88marty.py launch` prints its addr;
an instance takes ONE client at a time, docs/MARTYPC-DEBUG.md):

    python3 tools/rrprobe.py 127.0.0.1:9001              # print the block
    python3 tools/rrprobe.py 127.0.0.1:9001 watch 3      # ...three times
    python3 tools/rrprobe.py 127.0.0.1:9001 ping 41
    python3 tools/rrprobe.py 127.0.0.1:9001 load 6       # DBG, as F10 does
    python3 tools/rrprobe.py 127.0.0.1:9001 unload 5
    python3 tools/rrprobe.py 127.0.0.1:9001 cache        # the modules' residency
    python3 tools/rrprobe.py 127.0.0.1:9001 mode 5       # SYSTEM (RRMO_*)
    python3 tools/rrprobe.py 127.0.0.1:9001 evict 10     # STN's image forgotten
    python3 tools/rrprobe.py 127.0.0.1:9001 quit

The mailbox answers only INSIDE the bracket (the frame loop runs it), and
every wait is on the guest's RRDB_TICKS, never the host's clock.

ON kern_mega (OS88_MEGA=1, either backend) a REAL-MODE bracket runs the
spine in a COPY of its region, at the paragraph the kernel's [fsx_rseg]
names while [fsx_rmode] is 1 (SPEC.md 53.2.3), and the window's region is
not written until the bracket returns - so while one runs the block is read
and the mailbox written THERE. Every other kernel has no fsx_rmode.
"""
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import os88marty                                            # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TITLE = "Regulus Run"


def _equs():
    """rrabi.inc's `NAME equ value` lines, the simple sums included - and
    rrkeys.inc's, the typed keys' scancodes (RRKY_*, REGULUS-SPEC 19.12.2)."""
    out = {}
    for f in ("rrabi.inc", "rrkeys.inc"):
        for line in open(os.path.join(ROOT, "apps", "regulus", f), encoding="utf-8"):
            m = re.match(r"^(\w+)\s+equ\s+([^;]+?)\s*(;.*)?$", line)
            if not m:
                continue
            v = re.sub(r"\b([0-9][0-9A-Fa-f]*)h\b", r"0x\1", m.group(2))
            try:
                out[m.group(1)] = int(eval(v, {"__builtins__": {}}, out))
            except Exception:                               # noqa: BLE001
                pass
    return out


K = _equs()

# A set-1 SCANCODE -> the emulator's key name (os88marty's m.key, the
# browser's KeyboardEvent.code): how a row presses a typed key OUT OF
# rrkeys.inc, so a rebinding there moves the rows too -
#   m.key(rrprobe.keyname(K["RRKY_SCAN"]))      # "KeyX"
_KN = {0x01: "Escape", 0x0F: "Tab", 0x1C: "Enter", 0x39: "Space", 0x1D: "ControlLeft",
       0x48: "ArrowUp", 0x50: "ArrowDown", 0x4B: "ArrowLeft", 0x4D: "ArrowRight"}
_KN.update({0x10 + i: "Key" + c for i, c in enumerate("QWERTYUIOP")})
_KN.update({0x1E + i: "Key" + c for i, c in enumerate("ASDFGHJKL")})
_KN.update({0x2C + i: "Key" + c for i, c in enumerate("ZXCVBNM")})
_KN.update({0x02 + i: "Digit" + c for i, c in enumerate("1234567890")})
_KN.update({0x3B + i: "F%d" % (i + 1) for i in range(10)})


def keyname(sc):
    """A set-1 scancode (rrkeys.inc's RRKY_*) -> the emulator's key name"""
    return _KN[sc]


def layout():
    """The DERIVED layout the spine was assembled with (REGULUS-SPEC 2.1):
    build/rrgen/rrlayout.inc's RRS_*_KB, read from the run's own tree."""
    try:
        import os88build
        path = os88build.at("build/rrgen/rrlayout.inc")
    except ImportError:
        path = os.path.join(ROOT, "build", "rrgen", "rrlayout.inc")
    out = {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^(\w+)\s+equ\s+(\d+)", line)
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


def debug_package():
    """THE DEBUG PACKAGE (REGULUS-SPEC 16; the owner, 2026-12-07: DBG is not a
    release feature): `make RRDEBUG=1` into a private tree, and every
    `build/...` the tree has - REGULUS.O88's disks, the spine's and the
    modules' listings and binaries, rrlayout.inc - answered from it through
    os88build.at() from now on in this process. Only at(): the kernel, its
    symbols and the system disk stay the run's (this tree builds no kernel,
    and Tree.apply() would point the symbol reader at one it does not have).
    -> the tree's directory."""
    import os88build
    t = os88build.tree("RRDEBUG=1", targets=("regulus360.img",))
    os88build._LOCAL = t.dir
    return t.dir


MODS = {v: n[4:] for n, v in K.items() if n.startswith("RRM_")}
ERRS = {v: n[4:] for n, v in K.items() if n.startswith("RRE_")}
SLOTS = ("V", "W1", "W2", "M1", "S", "X1", "M2", "M3", "M4")
MODES = {v: n[5:] for n, v in K.items() if n.startswith("RRMO_")}
SEGS = ("STATE", "SCENE", "COMPOSE", "TABLES", "MODELS")
CMDS = {"ping": K["RRMB_PING"], "quit": K["RRMB_QUIT"], "load": K["RRMB_LOAD"],
        "unload": K["RRMB_UNLOAD"], "mode": K["RRMB_MODE"],
        "host": K["RRMB_HOST"], "step": K["RRMB_STEP"], "opt": K["RRMB_OPT"],
        "evict": K["RRMB_EVICT"],
        "dbg": K["RRMB_DBG0"], "dbginfo": K["RRMB_DBG_INFO"],
        "fuzz": K["RRMB_DBG_FUZZ"]}


class ProbeError(Exception):
    pass


class WatchdogFired(ProbeError):
    """THE WATCHDOG FIRED (REGULUS-SPEC 19.10.10): the spine's rate hook saw
    the foreground stop for 3 s. Raised by every block() read unless the
    probe was told to expect it (`wd_ok`), so every row that drives Regulus
    through a Probe fails on a watchdog that fires where it must not - a
    save, a load, a long talk, a pause, the title's demo."""


class Probe(object):
    def __init__(self, m, win=None):
        self.m = m
        self.wd_ok = False      # True: a row that stops the foreground on purpose
        if win is None:
            import os88ui
            win = os88ui.UI(m, verbose=False).window(TITLE)
        self.win = win

    # --- the block ----------------------------------------------------------
    def _rcopy(self):
        """The linear base of kern_mega's real-mode copy of the region while
        a real-mode bracket runs, else None (the module docstring)."""
        if not hasattr(self, "_rsym"):
            try:
                self._rsym = (self.m.sym("fsx_rmode"), self.m.sym("fsx_rseg"))
            except Exception:                               # noqa: BLE001
                self._rsym = None               # not kern_mega
        if not self._rsym:
            return None
        if not self.m.read(self._rsym[0], 1)[0]:
            return None
        return struct.unpack("<H", bytes(self.m.read(self._rsym[1], 2)))[0] << 4

    def _write(self, off, data):
        base = self._rcopy()
        if base is None:
            os88marty.pkg_write(self.m, self.win, off, data)
            return
        self.m.pause()
        try:
            self.m.write(base + off, data)
        finally:
            self.m.run()

    def raw(self):
        base = self._rcopy()
        if base is not None:
            b = bytes(self.m.read(base + K["RR_DBG_OFF"], K["RRDB_SIZE"]))
        else:
            b = bytes(os88marty.pkg_read(self.m, self.win, K["RR_DBG_OFF"],
                                         K["RRDB_SIZE"]))
        if b[:4] != b"RRDB":
            raise ProbeError("no 'RRDB' at offset %d of that window's "
                             "package: %r" % (K["RR_DBG_OFF"], b[:8]))
        return b

    def block(self):
        b = self.raw()
        u16 = lambda o: struct.unpack_from("<H", b, o)[0]   # noqa: E731
        u32 = lambda o: struct.unpack_from("<I", b, o)[0]   # noqa: E731
        fl = b[K["RRDB_FLAGS"]]
        d = {
            "abi": b[K["RRDB_ABI"]], "mode": b[K["RRDB_MODE"]],
            "flags": fl,
            "bracket": bool(fl & K["RRDF_BRACKET"]),
            "dbg": bool(fl & K["RRDF_DBG"]),
            "pm": bool(fl & K["RRDF_PM"]),
            "resume": bool(fl & K["RRDF_RESUME"]),
            "paused": bool(fl & K["RRDF_PAUSE"]),     # (REGULUS-SPEC 19.12.2)
            "err": b[K["RRDB_ERR"]],
            "ticks": u32(K["RRDB_TICKS"]), "frames": u32(K["RRDB_FRAMES"]),
            "spine": u16(K["RRDB_SPINE"]),
            "segs": {n: u16(K["RRDB_SEGS"] + 2 * i)
                     for i, n in enumerate(SEGS)},
            "slots": {n: (u16(K["RRDB_SLOTSEG"] + 2 * i),
                          b[K["RRDB_SLOTID"] + i])
                      for i, n in enumerate(SLOTS)},
            "fsxm": b[K["RRDB_FSXM"]], "cross": b[K["RRDB_CROSS"]],
            "nticks": b[K["RRDB_NTICK"]],
            "cmd": b[K["RRMB_CMD"]], "seq": b[K["RRMB_SEQ"]],
            "arg0": u16(K["RRMB_ARG0"]), "arg1": u16(K["RRMB_ARG1"]),
            "res0": u16(K["RRMB_RES0"]), "res1": u16(K["RRMB_RES1"]),
            "trace": u16(K["RRDB_TRACE"]),
            "nmod": b[K["RRDB_NMOD"]],
            "info": u16(K["RRDB_INFO"]), "sres": u16(K["RRDB_SRES"]),
            "mdir": u16(K["RRDB_MDIR"]),
            "wdog": b[K["RRDB_WDOG"]], "wbc": u16(K["RRDB_WBC"]),
            "wsv": b[K["RRDB_WSV"]], "wdc": u16(K["RRDB_WDC"]),
        }
        if d["wdog"] and not self.wd_ok:
            raise WatchdogFired(
                "THE WATCHDOG FIRED (REGULUS-SPEC 19.10.10): the foreground stopped "
                "3 s - mode %d, last verb slot %d verb %d%s, last service %d%s"
                % (d["mode"], d["wbc"] & 0x7F, d["wbc"] >> 8,
                   " (returned)" if d["wbc"] & 0x80 else " (INSIDE it)",
                   d["wsv"] & 0x7F, " (returned)" if d["wsv"] & 0x80 else " (INSIDE it)"))
        return d

    def spine_read(self, off, n):
        """n bytes at `off` of the spine's segment (the real-mode copy while
        a real-mode bracket runs on kern_mega)."""
        base = self._rcopy()
        if base is not None:
            return bytes(self.m.read(base + off, n))
        return bytes(os88marty.pkg_read(self.m, self.win, off, n))

    # --- the resident modules (REGULUS-SPEC 7.4) ------------------------------
    def cache(self, d=None):
        """The modules as the spine holds them (the name is the module
        cache's, gone since RR_ABI 70): the directory - each row's class and
        whether its slot holds its image RESIDENT (rr_sres, "held") - and
        the INFO record's counters."""
        d = d or self.block()
        inf = self.spine_read(d["info"], K["RRI_SIZE"])
        u = lambda o: struct.unpack_from("<H", inf, o)[0]   # noqa: E731
        sres = self.spine_read(d["sres"], len(SLOTS))
        md = self.spine_read(d["mdir"], d["nmod"] * 4)
        ents = []
        for i in range(d["nmod"]):
            mid, slot, cls = md[4 * i], md[4 * i + 1], md[4 * i + 3]
            ents.append({"id": mid, "slot": slot,
                         "grp": bool(cls & K["RRMC_GRP"]),
                         "pin": True,
                         "alt": bool(cls & K["RRMC_ALT"]),
                         "held": slot < len(SLOTS) and sres[slot] == mid})
        return {"sres": {SLOTS[i]: sres[i] for i in range(len(SLOTS))},
                "reads": u(K["RRI_CREAD"]), "misses": u(K["RRI_CMISS"]),
                "evicts": u(K["RRI_CEVICT"]), "doors": u(K["RRI_DOORS"]),
                "resident": u(K["RRI_CRES"]),
                "free_kb": u(K["RRI_FREE"]) / 64.0,
                "large_kb": u(K["RRI_LARGE"]) / 64.0,
                "dir": ents}

    def cache_text(self, c=None):
        c = c or self.cache()
        out = ["  modules: doors %d  parts read %d  resident loads %d  "
               "misses %d  evictions %d"
               % (c["doors"], c["reads"], c["resident"], c["misses"],
                  c["evicts"])]
        out.append("  resident: %s" % "  ".join(
            "%s %s" % (s, MODS.get(i, "?") if i else "-")
            for s, i in c["sres"].items()))
        return "\n".join(out)

    def mode(self, row, guest=40.0):
        """RRMB_MODE and wait until the game IS in that mode inside a
        bracket - through the return door (the bracket left and entered
        again) when the mode's module was not resident. -> the RES0 the
        mailbox gave (RRE_AGAIN: it went by the door)."""
        if isinstance(row, str):
            row = K["RRMO_" + row]
        doors = self.cache()["doors"]
        r = self.command("mode", row, guest=guest)
        if r[0] == K["RRE_AGAIN"]:
            self.wait(lambda b: b["bracket"] and b["mode"] == row
                      and self.cache(b)["doors"] > doors,
                      "the return door into mode %d" % row, guest)
        return r[0]

    def text(self, d=None):
        d = d or self.block()
        out = ["RRDB abi %d  mode %d (%s)  %s%s%s  err %d%s"
               % (d["abi"], d["mode"], MODES.get(d["mode"], "?"),
                  "in the bracket" if d["bracket"] else "at the window",
                  " (protected mode)" if d["pm"] else "",
                  "  taps live" if d["dbg"] else "",
                  d["err"], " (%s)" % ERRS.get(d["err"], "?")
                  if d["err"] else ""),
               "  ticks %d  frames %d  last frame: %d tick(s), %d crossing(s)"
               % (d["ticks"], d["frames"], d["nticks"], d["cross"]),
               "  fsx mode %s  spine %04X  trace %04X"
               % ("-" if d["fsxm"] == K["RRG_NOMODE"] else d["fsxm"],
                  d["spine"], d["trace"]),
               "  " + "  ".join("%s %04X" % (n, s)
                                for n, s in d["segs"].items())]
        for n, (seg, mid) in d["slots"].items():
            out.append("  slot %-2s %s" % (n, "empty" if not mid else
                                           "%04X  %s (0x%02X)"
                                           % (seg, MODS.get(mid, "?"), mid)))
        out.append("  mailbox cmd %d seq %d  arg %04X %04X  res %04X %04X"
                   % (d["cmd"], d["seq"], d["arg0"], d["arg1"], d["res0"],
                      d["res1"]))
        return "\n".join(out)

    # --- waiting, on the guest's clock --------------------------------------
    def ticks(self):
        return struct.unpack_from("<I", self.raw(), K["RRDB_TICKS"])[0]

    def wait(self, cond, what, guest=20.0):
        """Run until cond(block) holds; `guest` seconds of GUEST time."""
        box = {}

        def ok(_m):
            box["d"] = self.block()
            return cond(box["d"])

        os88marty.until(self.m, ok, what, guest=guest, poll=0.05)
        return box["d"]

    def wait_ticks(self, n, guest=30.0):
        # RRDB_TICKS counts from the BRACKET's start (REGULUS-SPEC 9), so a
        # RETURN DOOR in the wait - the composer asked back into M4 after a
        # run's STN took it (rr_ckpose, 7.4), a mode's module not resident -
        # starts it again at 0: the ticks then count from there, never as a
        # negative difference that waits forever
        t0 = self.ticks()
        box = {"base": t0, "last": t0}

        def passed(d):
            if d["ticks"] < box["last"]:
                box["base"] = 0         # (a new bracket: counted from 0)
            box["last"] = d["ticks"]
            return d["ticks"] - box["base"] >= n
        try:
            return self.wait(passed, "%d Regulus ticks to pass (at %d)" % (n, t0), guest)
        except os88marty.MartyError as e:   # (the clock stopped: say where)
            try:
                where = self.text() + "\n" + self.cache_text()
            except Exception as e2:     # noqa: BLE001 - the report only
                where = "(the block unreadable: %s)" % e2
            raise os88marty.MartyError("%s\n%s" % (e, where))

    # --- the mailbox --------------------------------------------------------
    def command(self, cmd, arg0=0, arg1=0, guest=20.0):
        """Write a command and wait for its reply: (res0, res1)."""
        code = CMDS[cmd] if isinstance(cmd, str) else int(cmd)
        d = self.block()
        if not d["bracket"]:
            raise ProbeError("the mailbox answers inside the bracket only "
                             "(the frame loop runs it), and the game is at "
                             "its window")
        if d["cmd"]:
            raise ProbeError("command %d is still pending" % d["cmd"])
        seq = d["seq"]
        # the arguments first, the command byte LAST: the guest acts on the
        # byte, and a write lands on a paused, idle guest (pkg_write)
        self._write(K["RR_DBG_OFF"] + K["RRMB_ARG0"],
                    struct.pack("<HH", arg0 & 0xFFFF, arg1 & 0xFFFF))
        self._write(K["RR_DBG_OFF"] + K["RRMB_CMD"], bytes([code]))
        if code == K["RRMB_QUIT"]:
            d = self.wait(lambda b: not b["bracket"],
                          "the game to leave the bracket", guest)
        else:
            d = self.wait(lambda b: b["seq"] != seq and not b["cmd"],
                          "mailbox command %d to be answered" % code, guest)
        # (an answer of RRE_AGAIN - a load or a mode whose module is not in
        # the cache - is followed by the bracket leaving and the RETURN DOOR
        # entering it again: Probe.mode waits for that)
        return d["res0"], d["res1"]


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    m = os88marty.Marty(argv[1])
    p = Probe(m)
    verb = argv[2] if len(argv) > 2 else "show"
    args = [int(a, 0) for a in argv[3:]]
    if verb == "show":
        print(p.text())
    elif verb == "cache":
        print(p.cache_text())
    elif verb == "watch":
        for _ in range(args[0] if args else 3):
            print(p.text(p.wait_ticks(18) if p.block()["bracket"]
                         else p.block()))
    elif verb in CMDS:
        r = p.command(verb, *args)
        print("rrprobe: %s -> res %04X %04X" % (verb, r[0], r[1]))
        if verb != "quit":
            print(p.text())
    else:
        print("rrprobe: no verb %r (show, watch, cache, %s)"
              % (verb, ", ".join(sorted(CMDS))), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
