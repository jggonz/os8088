#!/usr/bin/env python3
"""Floppy Flipper: WHAT A MACHINE CAN HOLD at half refresh and at every refresh
(FLIPPER-SPEC 101). A bench and no row: it prints figures and judges nothing.

    python3 tests/flipper/ffrate.py MACHINE [--table eh|k640] [--replay N] [--no-fine] [--flips N]
    MACHINE   marty-CARD                    MartyPC, 4.77 MHz (cga, herc, vga; +sb a Sound Blaster)
              CPU-MHZ-CARD[+sb]             86Box: 8088, v20, 8086, v30, 286, 386sx at 4.77, 7.16, 8 ...
                                            cga, herc, ega, or an 86Box name of a VGA (oti037c, oti067, et4000ax)

THE FLIP is what decides (DECISIONS D17): the ball laid on a flipper, its key put
down, and the period of each of the six frames from the key on, read off the
engine's own clock, in refreshes. A frame is two refreshes at either rate; one
over by half a refresh is late. Each flipper is flipped with the ball at --flips
places along it. The test engine takes the keys from the host's script, so the
model plays the same game whatever the machine.

86Box is not cycle exact; what it is off by is in FLIPPER-SPEC 101.
"""
import argparse
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
RATE = {"vga": 140, "cga": 120, "herc": 100}
CPUS = {"8088": "8088", "v20": "necv20", "8086": "8086", "v30": "necv30", "286": "286", "386sx": "i386sx"}
HZ = {"4.77": 4772728, "7.16": 7159092, "9.54": 9545456}
BOARD = {"8088": "glabios", "v20": "glabios", "8086": "deskpro", "v30": "deskpro", "286": "mr286", "386sx": "pbl300sx"}
FRAMES = 6


# --- the model's half: a process of its own (its fftable is not tools/fftable) ----
def states(table, card, flips, plain=False):
    """-> {"fields", "flips": [[flipper, state, key]]}: a ball lying on a flipper
    at rest, at places along it, and the key that flips it; every one a strike"""
    import math
    import ffgaps as F
    mod = F.load(table, plain=True)
    D = F.Director(table, card, mod)
    out = []
    # 640K dressed: every card in, Turbo on - five steps a frame (D17)
    more = dict(cards=[2, 2, 2, 2, 2], turbo=1) if table == "k640" and not plain else {}
    for i, f in enumerate(D.base.FL):
        a = f["rest"] * math.pi / 512
        got = 0
        for u in [0.30 + 0.6 * k / 47 for k in range(48)]:
            D.stage("flip")
            S = D.put(**more)
            L = f["len"] * u
            S.x = int(f["px"] + L * math.cos(a))
            S.y = int(f["py"] + L * math.sin(a)) - 16 * 256
            S.vx = S.vy = 0
            if S.cell(0, S.x, S.y):
                continue
            S.reg = S.region(S.x, S.y)
            for n in range(60):                         # (down onto it)
                S.step(0)
                if S.state != mod.ST_PLAY or any(e >> 8 == D.ev["FLIP"] for e in S.ev):
                    break
            if S.state != mod.ST_PLAY or not S.fside[i]:
                continue
            S.vx = S.vy = 0
            at = D.clone(S)
            key = f["key"]
            for n in range(20):                         # does the key strike it?
                S.step(key)
            if S.vy > -250 or S.state != mod.ST_PLAY:
                continue
            out.append([i, F.flat(at, D.names), key, round(u, 2)])
            got += 1
        mine = [o for o in out if o[0] == i]
        keep = [mine[j * len(mine) // flips] for j in range(min(flips, len(mine)))]
        out = [o for o in out if o[0] != i] + keep
    base = D.put(**more)
    sizes = [[n, len(getattr(base, n)) if isinstance(getattr(base, n), list) else 0] for n in D.names]
    return dict(fields=sizes, flips=out)


def host(table, card, flips, plain):
    r = subprocess.run([sys.executable, __file__, "--states", table, card, "--flips", str(flips)] + ["--plain"] * plain, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout.splitlines()[-1])


# --- the machine -------------------------------------------------------------------
def machine(name):
    """-> (the picture's card, the machine's name)"""
    import ffe1
    name, sb = (name[:-3], "_sb") if name.endswith("+sb") else (name, "")
    t = name.split("-")
    if t[0] == "marty":
        m = {"vga": "os8088_xt_vga" + sb, "cga": "os8088_5150_cga_gla", "herc": "os8088_5150_herc%s_gla" % sb}[t[1]]
        return t[1], m
    cpu, mhz, vid = t
    hz = HZ.get(mhz) or int(float(mhz) * 1e6)
    card = vid if vid in ("cga", "herc") else "cga" if vid == "ega" else "vga"
    d = Path(os.environ.get("FF_VMDIR", ROOT / "build/ffrate-vm")) / ("%s-%s" % (cpu, mhz))
    d.mkdir(parents=True, exist_ok=True)
    at = cpu in ("286", "386sx")
    if at:                                        # the port's own AT, at another clock
        prof = {"286": "at286-port", "386sx": "386-ps2"}[cpu]
        src = (ROOT / "vm" / prof / "86box.cfg").read_text().splitlines()
        src = ["cpu_speed = %d" % hz if s.startswith("cpu_speed") else s for s in src]
        (d / "86box.cfg").write_text("\n".join(src) + "\n")
        seed = ROOT / "vm" / prof / "nvr-seed"
        if seed.is_dir() and not (d / "nvr-seed").exists():
            (d / "nvr-seed").symlink_to(seed)
    else:
        src = (ROOT / "vm/xt640/86box.cfg").read_text()
        for a, b in (("cpu_family = 8088", "cpu_family = " + CPUS[cpu]), ("cpu_speed = 4772728", "cpu_speed = %d" % hz),
                     ("machine = ibmxt86", "machine = " + os.environ.get("FF_BOARD", BOARD[cpu]))):
            assert a in src, a
            src = src.replace(a, b)
        (d / "86box.cfg").write_text(src)
    os.environ["OS88_EMU"] = "86box"
    os.environ["OS88_86BOX_VM"] = str(d)
    import os88box86api as api
    if vid not in ("cga", "herc", "ega"):
        api._CARDS[vid] = ("vga", None)
        old = api._cards_of
        api._cards_of = lambda n: [vid] if n.startswith("bench_vga") else old(n)
    ffe1.Game.start = box_start
    api._XT_CPUS = tuple(api._XT_CPUS) + ("necv20", "necv30")
    return card, "bench_%s%s" % (vid if vid in ("cga", "herc", "ega") else "vga", sb)


def box_start(g):
    """ffe1.Game.start with no breakpoint: until the engine's count of frames goes
    up. (ffe1's trace pumps from a thread of its own, which the debugger's stub in
    86Box loses its place under; and on a V20 that stub stops in the middle of the
    RET before the place asked for, which read as a launch that had failed.)"""
    m = g.m
    m.run()
    m.key("Enter")
    was, up = None, 0
    for _ in range(400):
        m.advance(frames=30)   # host: guest frames, counted
        eds = g.word(g.at("ff_eds"))
        now = g.word(m.lin(eds, g.e["ffe_frames"])) if eds else None
        up = up + 1 if None not in (now, was) and 9 <= (now - was & 0xFFFF) <= 20 else 0
        was = now
        if up == 4:
            break
    else:
        raise AssertionError("the launch gave no frame: error %d" % m.read(g.at("ff_err"), 1)[0])
    g.ebase, g.vbase = (m.lin(g.word(g.at(k)), 0) for k in ("ff_eds", "ff_vds"))
    m.run()
    return 0, 0, 0, 0


class Bench:
    def __init__(self, ui, table, card, mach):
        import ffe1
        import ffstage
        self.A = ffe1.T.A
        self.table, self.card, self.mach = table, card, mach
        if table == "esc":
            import ffs2
            G = ffs2.Game
        elif table == "eh":
            G = ffe1.Game
        else:
            import ffk2
            G = ffk2.Game
        self.g = g = G(ui, card)
        g.start()
        self.m = m = g.m
        # (ffe2.normals, with an end: every face's normal is made)
        n = {"eh": 6, "k640": 8, "esc": 8}[table]
        for _ in range(60):
            m.advance(frames=60)   # host: guest frames, counted
            if n <= g.word(g.eat("ffp_nfi")) < 100:
                break
        else:
            self.where("the normals were never made: %d" % g.word(g.eat("ffp_nfi")))
        self.ref = g.word(g.eat("ffe_k") + self.A["FFK_REFP"])
        if os.environ.get("FF_HMAX"):                # (every step may be halved at half refresh: 101.5)
            m.write(g.eat("ffe_k") + self.A["FFK_HMAX"], struct.pack("<H", 0x7FFF))
        self.st = ffstage.Stage(g, table)
        self.st._batch = self.batch
        # THE LOG: ffe_tlogcam's last word is a clip's line; it is made the frame's
        # period here, in the running guest, so no frame is stopped for its time
        self.tcam = 10
        a, old = g.eat("ffe_tlogcam"), struct.pack("<BH", 0xA1, g.e["ffe_tct"])
        code = m.read(a, 200)
        assert code.count(old) == 1, "ffe_tlogcam is not what it was"
        m.write(a + code.index(old), struct.pack("<BH", 0xA1, g.e["ffe_per"]))

    def where(self, what):
        """What the guest is doing, and the run is over"""
        g, m = self.g, self.m
        near = lambda e, a: max([(0, "?")] + [(v, k) for k, v in e.items() if v <= a]) if 0 <= a < 65536 else None     # noqa: E731
        for _ in range(8):
            m.advance(frames=1)   # host: guest frames, counted
            r = m.regs()
            ip = r["cs"] * 16 + r["ip"]
            print("     %04x:%04x frames %d tgo %d; the engine %s, the module %s, the spine %s" % (
                r["cs"], r["ip"], g.word(g.eat("ffe_frames")), m.read(g.eat("ffe_tgo"), 1)[0],
                near(g.e, ip - g.ebase), near(g.v, ip - g.vbase), near(g.s, ip - g.base)))
        r = m.regs()
        print("     registers", {k: "%04x" % v for k, v in r.items() if isinstance(v, int) and k != "ok"}, "the bases %05x %05x %05x" % (g.ebase, g.vbase, g.base))
        print("     the stack", m.read(r["ss"] * 16 + r["sp"], 192).hex(" ", 2))
        print("     the vectors", m.read(0, 0x130).hex(" ", 4))
        try:
            print("     faults:", m.faults()[-5:])
        except Exception as e:                      # noqa: BLE001
            print("     faults:", e)
        g.shot("ffrate-stuck.png")
        raise AssertionError(what)

    def clear(self):
        """The machine held where [ffe_tgo] may be written: NOT between the engine's three
        compares of it. A 3 written after the second is taken for a batch by the third, and
        a batch of 64 steps logs 14KB into a log of 5KB: the engine is written over, and
        the CPU ends in the vectors (seen twice in some 110 runs before this was here)"""
        g, m = self.g, self.m
        top = g.eat("..@ffe_t_keys")
        for _ in range(50):
            m.pause()
            r = m.regs()
            if not 0 <= r["cs"] * 16 + r["ip"] - top < 48:
                return
            m.advance(cycles=300)
        raise AssertionError("the guest never leaves the frame's top")

    def batch(self, keys, go):
        """Stage's, by the engine's own word: 86Box's least step is 1 ms, longer
        than the batch the breakpoint was to be armed in"""
        g, m = self.g, self.m
        m.bp_exec(); self.clear()
        m.write(g.eat("ffe_tin"), bytes(keys) or b"\0")
        self.st.poke("ffe_tn", len(keys))
        m.write(g.eat("ffe_tgo"), bytes([go]))
        for _ in range(500):
            m.advance(frames=2)   # host: guest frames, counted
            if m.read(g.eat("ffe_tgo"), 1)[0] == 4:
                return
        raise AssertionError("the batch never ended")

    def still(self, on):
        a = self.g.eat("ffe_set")
        self.m.write(a, bytes([self.m.read(a, 1)[0] & ~self.A["FFS_STILL"] | (self.A["FFS_STILL"] if on else 0)]))

    def set(self, every, fine):
        a, A = self.g.eat("ffe_set"), self.A
        v = self.m.read(a, 1)[0] & ~(A["FFS_RATE2"] | A["FFS_FINE"])
        self.m.write(a, bytes([v | (A["FFS_RATE2"] if every else 0) | (A["FFS_FINE"] if fine else 0)]))

    def frames(self, keys):
        """The script through the real frame, not stopped. -> [each frame's period,
        in refreshes]: the word of the camera's log that held a clip's line"""
        g, m = self.g, self.m
        self.clear()
        m.write(g.eat("ffe_tin"), bytes(keys))
        self.st.poke("ffe_tn", len(keys)); self.st.poke("ffe_ti", 0)
        m.write(g.eat("ffe_tgo"), b"\3")
        for _ in range(60):
            m.advance(frames=max(4, len(keys)))   # host: guest frames, counted
            if m.read(g.eat("ffe_tgo"), 1)[0] == 4:
                break
        else:
            self.where("the script never ended: frame %d of %d" % (g.word(g.eat("ffe_ti")), len(keys)))
        n = self.tcam
        log = m.read(g.eat("ffe_tlog"), n * len(keys))
        out = [struct.unpack_from("<H", log, n * i + 8)[0] for i in range(len(keys))]
        return [(v if v > 1.9 * self.ref else v + 65536) / self.ref for v in out]

    def flips(self, rec, every, fine):
        """-> {flipper: [the frames' periods a flip]}"""
        st, out = self.st, {}
        st.hold()
        self.set(every, fine)
        for i, state, key, u in rec["flips"]:
            it, f = iter(state), {}
            for n, k in rec["fields"]:
                f[n] = [next(it) for _ in range(k)] if k else next(it)
            st.put(f)
            self.still(True)                            # (the view comes, the ball kept where it lies)
            self.frames([0] * 40)
            self.still(False)
            p = self.frames([0] * 2 + [key] * FRAMES + [0] * 2)
            vy = struct.unpack("<h", self.m.read(self.g.eat("ffs_vy"), 2))[0]
            out.setdefault(i, []).append(p[2:2 + FRAMES] + [u, vy])
        return out


def late(p):
    return [x > 2.5 for x in p]


def show(rec, fl):
    tot, n = 0, 0
    for i in sorted(fl):
        l = [sum(late(p[:FRAMES])) for p in fl[i]]
        by = [sum(late(p[:FRAMES])[k] for p in fl[i]) for k in range(FRAMES)]
        worst = max(max(p[:FRAMES]) for p in fl[i])
        tot, n = tot + sum(l), n + FRAMES * len(l)
        print("       flipper %d: %2d of %2d late; by the frame from the key %s; the longest %.2f refreshes"
              % (i, sum(l), FRAMES * len(l), by, worst))
    return tot, n


def replay(b, images, every, fine):
    """The replayed game of ffe2.py --frames, each frame's period"""
    import ffe2
    if b.table == "esc":
        import ffs2
        out = subprocess.run([sys.executable, "-c", ffs2.RECORD2, str(ffs2.EDIR), str(RATE[b.card]), str(images), "4"],
                             check=True, capture_output=True, text=True).stdout
        inputs = json.loads(out)[0]
    elif b.table == "eh":
        out = subprocess.run([sys.executable, "-c", ffe2.RECORD2, str(ffe2.SIM), str(RATE[b.card]), str(images), "4"],
                             check=True, capture_output=True, text=True).stdout
        inputs = json.loads(out)[0]
    else:
        inputs = k640_inputs(b.card, images)
    b.st.hold()
    b.set(every, fine)
    p = []
    for i in range(0, len(inputs), 64):
        p += b.frames(inputs[i:i + 64])[1:]        # (the first is reckoned from the hold)
    return p


def k640_inputs(card, images):
    import ffk2
    r = subprocess.run([sys.executable, "-c", ffk2.RECORD2, str(ffk2.KDIR),
                        str(RATE[card]), str(images), "4"], check=True, capture_output=True, text=True).stdout
    return json.loads(r)[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("machine", nargs="*")
    ap.add_argument("--states", nargs=2)
    ap.add_argument("--table", choices=("eh", "k640", "both", "esc"), default="both", help="esc: ESCAPEMENT's replay, no flips")
    ap.add_argument("--flips", type=int, default=8)
    ap.add_argument("--replay", type=int, default=0)
    ap.add_argument("--no-fine", action="store_true")
    ap.add_argument("--plain", action="store_true", help="640K as a game begins: no card fitted, no Turbo")
    ap.add_argument("--rates", default="half,every")
    a = ap.parse_args()
    if a.states:
        print(json.dumps(states(*a.states, a.flips, a.plain)))
        return
    import ffe1
    import os88ui
    ffe1.B = ROOT / "build/fftest"
    for name in a.machine:
        for table in ("eh", "k640") if a.table == "both" else (a.table,):
            card, mach = machine(name)
            rec = host(table, card, a.flips, a.plain) if table != "esc" else None
            img = {"eh": "flipper360.img", "k640": "640k-360.img", "esc": "escape-t360.img"}[table]
            with os88ui.boot("build/os8088-360.img", apps=str(ffe1.B / img), machine=mach, quick=True) as ui:
                b = Bench(ui, table, card, name)
                print("==== %s, %s: the card's %s; a refresh %d counts" % (
                    name, table, "/".join("%d" % b.g.word(b.g.eat("ffe_wT") + 2 * i) for i in range(3)), b.ref), flush=True)
                for r in a.rates.split(","):
                    every = r == "every"
                    if rec:
                        fl = b.flips(rec, every, not a.no_fine)
                        print("     %s refresh:" % r)
                        print("     %s refresh, the flips: %d of %d frames late" % ((r,) + show(rec, fl)), flush=True)
                    if a.replay:
                        p = replay(b, a.replay, every, not a.no_fine)
                        l = late(p)
                        run = best = 0
                        for x in l:
                            run = run + 1 if x else 0
                            best = max(best, run)
                        print("     %s refresh, the replay: %d of %d frames late, the longest run %d" % (
                            r, sum(l), len(l), best), flush=True)


if __name__ == "__main__":
    main()
