#!/usr/bin/env python3
"""regulustopic.py - REGULUS RUN's TEXT TOPICS read at a door (REGULUS-SPEC
19.11, Wave H3; the row `regulus-topic`).

    python3 tests/regulustopic.py

On the CGA 5150 (the read is the adapter's no business): boot, open REGULUS,
Enter.

  1. THE FIRST DOOR enters the TITLE, whose row names SHIPS soft: the INFO
     record says the window holds topic 3 (RRI_TOPIC) after ONE topic read
     (RRI_TREAD), and MODELS' window [RRK_WIN, +size) equals
     tools/rrtext.py's pack of the SHIPS topic byte for byte;
  2. a Skirmish's FLIGHT (Down, Enter, Enter) is a CLOB row (SCR's
     save-under may write the window): the window holds none;
  3. Esc, Esc to the TITLE inside the same bracket: a SOFT row reads
     nothing there - still none, no miss counted, no door entered;
  4. Esc out of the window and Enter again (a LATER door): the door reads
     SHIPS again - topic 3, two reads, the window the pack again.

Red (by hand): rr_tpset's CLOB arm skipped leaves topic 3 after the flight
(2 fails); RRTP_SOFT taken off the title's row makes 3 a miss - a return
door (the door count moves, 3 fails); the topic parts in another order
(rrtext.py TOPIC_ORDER reversed) puts TUTOR in the window (1 fails).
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


def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)
    return ok


def info(p):
    d = p.block()
    inf = p.spine_read(d["info"], K["RRI_SIZE"])
    return dict(topic=inf[K["RRI_TOPIC"]], tread=inf[K["RRI_TREAD"]],
                miss=struct.unpack_from("<H", inf, K["RRI_CMISS"])[0],
                doors=struct.unpack_from("<H", inf, K["RRI_DOORS"])[0])


def window(p, n):
    def rd(mm):
        seg = p.block()["segs"]["MODELS"]
        return bytes(mm.read((seg << 4) + X.TOPIC_WIN, n))
    return M.heap_read(p.m, rd, "the topic window")


def key(p, k, ticks=8):
    M.keystroke(p.m, k)
    p.wait_ticks(ticks)


def main():
    want = X.topic_bytes("SHIPS")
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
        check(i["topic"] == X.TOPICS["SHIPS"][0] and i["tread"] == 1,
              "the first door read SHIPS: topic %d, %d read(s)" % (i["topic"], i["tread"]))
        check(window(p, len(want)) == want,
              "MODELS' window is rrtext.py's SHIPS pack (%d bytes)" % len(want))
        key(p, "ArrowDown")
        key(p, "Enter")
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP", 20.0)
        key(p, "Enter")
        p.wait(lambda d: d["mode"] == K["RRMO_FLIGHT"], "FLIGHT", 30.0)
        p.wait_ticks(20)
        i2 = info(p)
        check(i2["topic"] == 0, "a FLIGHT (a CLOB row) holds no topic (%d)" % i2["topic"])
        key(p, "Escape", 12)
        p.wait(lambda d: d["mode"] == K["RRMO_SETUP"], "SETUP again", 20.0)
        key(p, "Escape", 12)
        p.wait(lambda d: d["mode"] == K["RRMO_TITLE"] and d["bracket"], "TITLE again", 20.0)
        p.wait_ticks(8)
        i3 = info(p)
        check(i3["topic"] == 0 and i3["tread"] == 1 and i3["miss"] == i["miss"]
              and i3["doors"] == i["doors"],
              "the TITLE inside the bracket (SOFT): nothing read, no miss, no door "
              "(topic %d, reads %d, misses %d -> %d, doors %d -> %d)"
              % (i3["topic"], i3["tread"], i["miss"], i3["miss"], i["doors"], i3["doors"]))
        M.keystroke(m, "Escape")             # out of the bracket...
        p.wait(lambda d: not d["bracket"], "out of the bracket", 30.0)
        ui.press("Enter", done=False)        # ...and a later door
        p.wait(lambda d: d["bracket"] and d["mode"] == K["RRMO_TITLE"]
               and info(p)["doors"] > i3["doors"], "the later door's TITLE", 60.0)
        p.wait_ticks(4)
        i4 = info(p)
        check(i4["topic"] == X.TOPICS["SHIPS"][0] and i4["tread"] == 2,
              "the later door read SHIPS again: topic %d, %d reads" % (i4["topic"], i4["tread"]))
        check(window(p, len(want)) == want, "...the window the pack again")
        M.keystroke(m, "Escape")
    print("regulustopic: %s" % ("OK" if not FAILS else "%d FAILED" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
