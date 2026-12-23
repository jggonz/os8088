#!/usr/bin/env python3
"""Floppy Flipper: STAGED STATES, the guest and the model put in the same one and
played on from there, step for step (FLIPPER-SPEC 97).

    python3 tests/flipper/ffstage.py [vga|cga|herc ...] [--table eh|k640] [--only TEXT]
    python3 tests/flipper/ffstage.py cga --breaks     # each rule broken in the guest: every one must be seen

Suite rows flipper-staged-<card>, flipper-k640-staged-<card> (soak). The step
traces (ffe2.py, ffk2.py) play whole games and meet what those games meet; this
puts a lock lit with two held, a mode with 15 s left, five multipliers, a tilt's
meter one nudge short - whatever ffgaps.py's stages say - and compares, after
EVERY step, EVERY word of the model's state and every event of the step.
ffgaps.py says what the two together leave out.

STAGING (class Stage; for any check that wants it):
    st = Stage(g, "eh")                  g: an ffe1.Game that has started (the TEST engine)
    st.hold()                            the engine stopped between two steps, a new game
    st.put({"lock_lit": 1, "locks": 2, ...})   fields by the model's own names (some or all)
    st.steps([...])  -> [state], [events] a step      or st.go(): the frame runs on
NO GAME CODE IS IN IT. The guest's words are the model's fields by name (ffs_*),
found in the maps; what the physics REMEMBERS between steps beside them is made
to know nothing (Stage.forget), which is what a serve and a new game do. A field
a model gains is staged and compared from then on; one the guest has no word for
stops this with its name.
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
import ffe1                # noqa: E402
import ffe2                # noqa: E402

A = ffe1.T.A
LOGSIZE = 64 * 128                         # ffeng.asm: FFE_TBATCH x FFE_TSNAPM
# What a model has and the guest has not, a table: `hitdrop` is written by the
# guest's cell test alone, so between steps it says nothing; `fup` and `band` are
# the model's own way of skipping
SKIP = {"eh": {"hitdrop"}, "k640": {"hitdrop", "fup", "band", "level"}}
CODE = {"eh": "ffeh", "k640": "ffk640"}


class Stage:
    def __init__(self, g, table="eh"):
        self.g, self.m, self.table, self.e = g, g.m, table, g.e
        at = sorted(set(v for k, v in g.e.items() if "." not in k))
        self.gap = lambda a: next((b for b in at if b > a), a + 2) - a
        self.blocks = [(g.e["ffs_z0"], g.e["ffs_z1"] - g.e["ffs_z0"]), (g.e["ffx_z0"], g.e["ffx_z1"] - g.e["ffx_z0"])]
        if table == "eh":                  # (the rules' clocks are owed: ffrules.inc)
            assert g.e["ffp_tdue0"] == g.e["ffp_tleft"] + 2
            self.blocks.append((g.e["ffp_tleft"], 4))
        self.size = sum(n for _, n in self.blocks)
        self.batch = min(64, LOGSIZE // self.size)
        self.owed = {"mode_t", "save_t", "skill_t", "tilt_m"} if table == "eh" else set()

    def w(self, name):
        return self.g.word(self.g.eat(name))

    def poke(self, name, *words, size="H"):
        self.m.write(self.g.eat(name), struct.pack("<%d%s" % (len(words), size), *words))

    # --- the model's fields in the guest -----------------------------------------
    def where(self, f, n):
        """field f (n values in a list, 0 a plain one) -> (its place, bytes a value)"""
        a = self.e.get("ffs_" + f)
        assert a is not None, "the model has a field %r and the guest no word ffs_%s: ffstage.py's SKIP, or a word" % (f, f)
        assert any(b <= a < b + z for b, z in self.blocks), "ffs_%s is outside the model's state (ffx_z0 to ffx_z1)" % f
        return a, 2 if n else {2: 2, 4: 4}[self.gap(a)]

    def layout(self, fields):
        """[[name, n]] -> [(name, index, offset in a step's log, bytes)] a value"""
        out = []
        for f, n in fields:
            if f in SKIP[self.table]:
                out += [None] * max(1, n)
                continue
            a, z = self.where(f, n)
            o = 0
            for b, size in self.blocks:
                if b <= a < b + size:
                    o += a - b
                    break
                o += size
            out += [(f, i, o + i * z, z) for i in range(max(1, n))]
        return out

    def hold(self):
        """The engine stopped at a step's boundary, a new game begun: its test
        batch, with no step in it."""
        m, g = self.m, self.g
        m.pause()
        # what a batch logs: these blocks and not the table's list (behind the
        # inputs, which are self.batch bytes)
        lst = [v for b in self.blocks for v in b] + [0, 0]
        assert self.batch <= 64
        m.write(g.eat("ffe_tin") + 64, struct.pack("<%dH" % len(lst), *lst))
        self.list0 = m.read(g.eat("ffe_tlist"), 2)
        self.poke("ffe_tlist", self.e["ffe_tin"] + 64)
        self._batch([], 2)

    def _batch(self, keys, go):
        m, g = self.m, self.g
        m.pause()
        if keys:
            m.write(g.eat("ffe_tin"), bytes(keys))
        self.poke("ffe_tn", len(keys))
        m.write(g.eat("ffe_tgo"), bytes([go]))
        m.bp_exec()                               # (off the stop it stands on, first)
        m.advance(cycles=60)
        m.bp_exec(g.eat("..@ffe_t_tbatch"))
        m.run()
        assert m.wait_stop(120) == "breakpoint", "the batch never ended"

    def put(self, state):
        """The guest's model in this state: {field: value or list}, by the
        model's names. At a step's boundary (after hold(), or at a frame's end)."""
        for f, v in state.items():
            if f in SKIP[self.table]:
                continue
            v = list(v) if isinstance(v, (list, tuple)) else [v]
            a, z = self.where(f, len(v) if isinstance(state[f], (list, tuple)) else 0)
            self.m.write(self.g.ebase + a, b"".join((x & (1 << 8 * z) - 1).to_bytes(z, "little") for x in v))
        self.forget()

    def forget(self):
        """What the physics remembers between two steps, made to fit the state as
        it stands, or to know nothing: the next step looks for itself. EVERY word
        of it is here; a new one wants a line (FLIPPER-SPEC 97.2)."""
        g, m, w, p = self.g, self.m, self.w, self.poke
        n = A["FFE_NFLMAX"] if "FFE_NFLMAX" in A else 4
        p("ffs_nev", 0)
        p("ffp_rkey", 0xFFFE)                     # no cell is remembered
        p("ffp_fst", *[0] * n)                    # no flipper is known to have stopped,
        p("ffp_frest", 0, size="B")               # ...nor all of them
        p("ffp_fkeys", 0, size="B")
        p("ffp_fsz", 0, size="B")                 # the sides are not known to be 0
        for i in range(n):                        # a capped stroke's rate, made where its cap is
            cap = g.word(g.eat("ffs_fcap") + 2 * i)
            q = lambda k: g.word(g.eat("ffq") + A["FFQ_" + k])                         # noqa: E731
            m.write(g.eat("ffp_wcl") + 2 * i, struct.pack("<H", max(q("WCAP_MIN"), cap * q("WCAP_K") >> 10)))
        ffo = g.eat("ffo")
        gate, bank = (ffo + A[k] for k in ("FFO_GATE", "FFO_BANK"))
        if self.table == "eh":
            reg = w("ffs_reg") & 0xFF
            p("ffp_rc", 0x80 if w("ffs_level") else m.read(g.eat("ffp_rcl") + reg, 1)[0], size="B")
            p("ffp_busy", 1, size="B")            # (a step finds out)
            t = w("ffs_mode_t") or 0xFFFF         # the clocks: paid to here, none owed
            p("ffp_tleft", t); p("ffp_tdue0", t)
            p("ffp_sg0", 0xFFFF if w("ffs_gate") else g.word(gate + A["FFH_CX0"]))
        else:
            y = struct.unpack("<i", m.read(g.eat("ffs_y"), 4))[0] >> 8
            up = [struct.unpack("<2H", m.read(g.eat("ffp_fband") + 8 * i, 4)) for i in range(4)]
            band = 3 if w("ffk_bl") <= y <= w("ffk_bh") else 1 if up[2][0] <= y <= up[2][1] else 2 if up[3][0] <= y <= up[3][1] else 0
            p("ffk_band", band if any(struct.unpack("<4H", m.read(g.eat("ffs_fside"), 8))) else 0, size="B")
            p("ffp_sg1", 0 if w("ffs_gate") else g.word(gate + A["FFH_CX0"]) + g.word(gate + A["FFH_CW"]))
            p("ffp_sb1", g.word(bank + 4) if any(m.read(g.eat("ffs_drops"), 4)) else 0)
            m.write(g.eat("ffq") + A["FFQ_STEPS"], struct.pack("<H", 5 if w("ffs_turbo") else 4))

    def steps(self, keys, lay):
        """Play them. -> [[a value or None, by lay]], [[events]] a step"""
        vals, evs = [], []
        eo = self.e["ffs_nev"] - self.e["ffs_z0"]
        assert self.e["ffs_ev"] == self.e["ffs_nev"] + 2
        to = self.size - 4
        for i in range(0, len(keys), self.batch):
            chunk = keys[i:i + self.batch]
            self._batch(chunk, 1)
            log = self.m.read(self.g.eat("ffe_tlog"), len(chunk) * self.size)
            for j in range(len(chunk)):
                b = log[j * self.size:(j + 1) * self.size]
                row = [None if v is None else int.from_bytes(b[v[2]:v[2] + v[3]], "little") for v in lay]
                if self.owed:                     # a clock is what is stored less the steps owed
                    left, due = struct.unpack_from("<2H", b, to)
                    row = [max(0, x - (due - left)) if v and v[0] in self.owed else x for v, x in zip(lay, row)]
                vals.append(row)
                n = struct.unpack_from("<H", b, eo)[0]
                evs.append(list(struct.unpack_from("<%dH" % (n // 2), b, eo + 2)))
        return vals, evs

    def go(self):
        """The game goes on by itself from the state as it stands."""
        m, g = self.m, self.g
        m.pause()
        m.write(g.eat("ffe_tlist"), self.list0)
        m.write(g.eat("ffe_tgo"), b"\0")
        m.bp_exec()
        m.run()


def record(table, card):
    out = subprocess.run([sys.executable, str(Path(__file__).with_name("ffgaps.py")), "--record", table, card],
                         check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def compare(st, fields, lay, seg):
    """One segment through the guest. -> steps, None or what differed first"""
    it, state = iter(seg["state"]), {}
    for f, n in fields:
        state[f] = [next(it) for _ in range(n)] if n else next(it)
    st.put(state)
    vals, evs = st.steps(seg["keys"], lay)
    for i, (got, ev, want, we) in enumerate(zip(vals, evs, seg["snaps"], seg["events"])):
        bad = [("%s%s" % (v[0], "[%d]" % v[1] if v[1] else ""), w, x) for v, w, x in zip(lay, want, got)
               if v and w & (1 << 8 * v[3]) - 1 != x]
        if ev != we:
            bad.append(("events", ["%d:%d" % (e >> 8, e & 255) for e in we], ["%d:%d" % (e >> 8, e & 255) for e in ev]))
        if bad:
            return i, dict(step=i, key=seg["keys"][i], fields=bad)
    return len(vals), None


def boot(table, card):
    """-> the machine (a context: its ui), the class of its game"""
    if table == "eh":
        ui, G = ffe2.boot(card), ffe1.Game
    else:
        import ffk2
        ui, G = ffk2.boot(card), ffk2.Game
    return ui, G


def build(table):
    if table == "eh":
        ffe2.build()
    else:
        import ffk2
        ffk2.build()


def run(table, card, only=None):
    rec = record(table, card)
    b, G = boot(table, card)
    with b as ui:
        g = G(ui, card)
        g.start()
        st = Stage(g, table)
        st.hold()
        lay = st.layout(rec["fields"])
        steps, ok, n = 0, True, 0
        for s in rec["stages"]:
            if only and only not in s["name"]:
                continue
            here = 0
            for i, seg in enumerate(s["segs"]):
                k, bad = compare(st, rec["fields"], lay, seg)
                here += k
                n += 1
                if bad:
                    ok = False
                    print("  MISMATCH in %r, its start %d, step %d (input %02x): %s" % (s["name"], i, bad["step"], bad["key"], "; ".join(
                        "%s model %s guest %s" % f for f in bad["fields"][:8])))
                    break
            steps += here
            print("     %-66s %2d start(s) %6d steps" % (s["name"][:66], len(s["segs"]), here), flush=True)
        print("==== %s, %s: %d states staged, %d steps, every one of %d values and the events%s"
              % (table, card, n, steps, sum(v is not None for v in lay), " THE SAME" if ok else ": NOT the model's"))
        st.go()
        g.m.key("Escape"); g.m.advance(frames=30)
    return ok and n > 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cards", nargs="*", default=["vga", "cga", "herc"])
    ap.add_argument("--table", choices=("eh", "k640"), default="eh")
    ap.add_argument("--only", help="the stages with this in their name")
    a = ap.parse_args()
    build(a.table)
    ok = True
    for c in a.cards:
        ok = run(a.table, c, a.only) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
