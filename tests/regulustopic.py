#!/usr/bin/env python3
"""regulustopic.py - REGULUS RUN's TEXT TOPICS read at a door (REGULUS-SPEC
19.11, Wave H3; the row `regulus-topic`).

    python3 tests/regulustopic.py

On the CGA 5150 (the read is the adapter's no business): boot, open REGULUS,
Enter.

  1. THE FIRST DOOR reads every topic into THE TOPIC STORE (19.11.2; a read
     a topic and RRI_TOK a bit a topic - rrtext.TOPICS: six since RR_ABI 98,
     HAILS and PARLEY, REGULUS-SPEC 21.3/21.7), each byte for byte what
     rrtext.py stores at its RRK_T<n>_OFF - an 'RRZ' record, the topic
     LZB-packed, SHIPS whole (19.11.5, RR_ABI 119) - and enters the TITLE, whose row names SHIPS: the window
     (RRI_TOPIC 3) is the SHIPS pack, a COPY out of the store;
  2. a Skirmish's flight (Down, Enter, Enter) is a CLOB row (SCR's
     save-under may write the window): the window holds none. Since
     GENVER 9 (REGULUS-SPEC 18.26.5) SETUP's Enter flies a SYSTEM - REGULUS
     by default - never a fight's FLIGHT: SYSTEM is CLOB as FLIGHT is
     (19.11.1's table);
  3. Esc, Esc to the TITLE inside the same bracket: SHIPS again by a copy -
     no read, no miss counted, no door entered;
  4. Esc out of the window and Enter again (a LATER door): nothing read
     (the store holds them all), the window SHIPS.

Red (by hand): rr_tpset's CLOB arm skipped leaves topic 3 after the flight
(2 fails); rr_tpset's store copy skipped leaves the soft title with none
(3 fails).
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, HERE)
os.chdir(REPO)
import os88ui            # noqa: E402
import os88marty as M    # noqa: E402
import rrprobe           # noqa: E402
import rrtext as X       # noqa: E402

K = rrprobe.K
FAILS = []
# THE STORE'S TOPICS, from rrtext (the reference): a read each at the first
# door, RRI_TOK bit id-1 each. Four (TOK 0Fh) until RR_ABI 98 added HAILS and
# PARLEY (REGULUS-SPEC 21.3); this row hard-coded 4 / 0Fh and went red then
NTOPIC = len(X.TOPIC_ORDER)
TOKALL = sum(1 << (X.TOPICS[t][0] - 1) for t in X.TOPIC_ORDER)


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)
    return ok


def info(p):
    d = p.block()
    inf = p.spine_read(d["info"], K["RRI_SIZE"])
    return dict(topic=inf[K["RRI_TOPIC"]], tread=inf[K["RRI_TREAD"]],
                tok=inf[K["RRI_TOK"]], tcopy=inf[K["RRI_TCOPY"]],
                tsseg=struct.unpack_from("<H", inf, K["RRI_TSSEG"])[0],
                miss=struct.unpack_from("<H", inf, K["RRI_CMISS"])[0],
                doors=struct.unpack_from("<H", inf, K["RRI_DOORS"])[0])


def window(p, n):
    def rd(mm):
        seg = p.block()["segs"]["MODELS"]
        return bytes(mm.read((seg << 4) + X.TOPIC_WIN, n))
    return M.heap_read(p.m, rd, "the topic window")


def store(p, seg, n):
    """THE TOPIC STORE's first n bytes (RRI_TSSEG)"""
    return M.heap_read(p.m, lambda mm: bytes(mm.read(seg << 4, n)), "the topic store")


def key(p, k, ticks=8):
    M.keystroke(p.m, k)
    p.wait_ticks(ticks)


def main():
    want = X.window_bytes("SHIPS")      # (less its SCANs, the entry table's: 19.11.5.2)
    with os88ui.boot("build/os8088-360.img", apps="build/regulus360.img",
                     machine="os8088_5150_cga_gla", quick=True, verbose=False) as ui:
        m = ui.m
        w = ui.path("B:/REGULUS.O88")
        p = rrprobe.Probe(m, w)
        ui.still()
        ui.press("Enter", done=False)
        p.wait(lambda d: d["bracket"] and d["mode"] == K["RRMO_TITLE"], "TITLE", 60.0)
        p.wait_ticks(4)
        i = info(p)
        check(i["topic"] == X.TOPICS["SHIPS"][0] and i["tread"] == NTOPIC and i["tok"] == TOKALL,
              "the first door read the %d topics into the store (TOK %02X, %d reads; want %02X, "
              "%d) and the window holds SHIPS (%d)"
              % (NTOPIC, i["tok"], i["tread"], TOKALL, NTOPIC, i["topic"]))
        offs = X.store_offsets()
        st = store(p, i["tsseg"], offs["_end"])
        for name in X.TOPIC_ORDER:
            b = X.stored_bytes(name)
            o = offs[X.TOPICS[name][0]]
            check(st[o:o + len(b)] == b, "the store's %s at %d is rrtext.py's %s" % (
                name, o, "pack" if name in X.UNPACKED else "packed record"))
        check(window(p, len(want)) == want,
              "MODELS' window is rrtext.py's SHIPS pack (%d bytes)" % len(want))
        key(p, "ArrowDown")
        key(p, "Enter")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        import regulusnavkeys as NK     # (SETUP's Enter is a skirmish, 18.26.5:
        NK.station_flight(p.m, p)       # the station flight poked)
        p.wait_ticks(20)
        i2 = info(p)
        check(i2["topic"] == 0, "a SYSTEM flight (a CLOB row) holds no topic (%d)" % i2["topic"])
        for k in range(3):              # (regulusgen.to_setup's: a key the
            key(p, "Escape", 12)        # flight's first frames miss)
            try:
                p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP again", 8.0)
                break
            except M.MartyError:
                if k == 2:
                    raise
        key(p, "Escape", 12)
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"] and d["bracket"], "TITLE again", 20.0)
        p.wait_ticks(8)
        i3 = info(p)
        check(i3["topic"] == X.TOPICS["SHIPS"][0] and i3["tread"] == NTOPIC
              and i3["tcopy"] != i["tcopy"] and i3["miss"] == i["miss"] and i3["doors"] == i["doors"],
              "the TITLE inside the bracket: SHIPS by a copy, nothing read, no miss, no door "
              "(topic %d, reads %d, copies %d -> %d, misses %d -> %d, doors %d -> %d)"
              % (i3["topic"], i3["tread"], i["tcopy"], i3["tcopy"], i["miss"], i3["miss"],
                 i["doors"], i3["doors"]))
        check(window(p, len(want)) == want, "...the window the SHIPS pack again")
        M.keystroke(m, "Escape")             # out of the bracket...
        p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        ui.press("Enter", done=False)        # ...and a later door
        p.wait(lambda d: d["bracket"] and d["mode"] == K["RRMO_TITLE"]
               and info(p)["doors"] > i3["doors"], "the later door's TITLE", 60.0)
        p.wait_ticks(4)
        i4 = info(p)
        check(i4["topic"] == X.TOPICS["SHIPS"][0] and i4["tread"] == NTOPIC,
              "the later door read nothing (the store holds all %d): topic %d, %d reads"
              % (NTOPIC, i4["topic"], i4["tread"]))
        check(window(p, len(want)) == want, "...the window the pack again")
        M.keystroke(m, "Escape")
    print("regulustopic: %s" % ("OK" if not FAILS else "%d FAILED" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
