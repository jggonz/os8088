#!/usr/bin/env python3
"""MANUAL PROBE - not a gate. xmastreeqa_pageturn.py - qa3: how long a
selector page turn takes on the 4.77 MHz XT after qa1-20 (the page row is
drawn first, the pictures are read from the wake, pend P_THUMB).

The split walk's page-2 rows saw the page index move 5-8 guest s after the
click. Is that the click waiting behind the selector's own paint, or the
turn itself? Here the selector is first left to go IDLE (the repaint row
counter _xt_pf_rrows unchanged for 1.5 guest s), and only then is the page
sent (a raw PgDn/PgUp). Sampled every 50 guest ms: when the page index moves, when the
first row is painted, each FDC read, when a disk prompt opens and when the
paint goes idle again.

Cases (program disk = the apps disk in B:):
  in-1, in-2    Change Space selector, program disk in: PgDn, then PgUp
  out-turn      the content disk in, PgDn: the pictures need the
                program disk -> the prompt; Cancel
  out-after     PgUp after the Cancel: no prompt, names, reason

    python3 docs/xmastree/qa-probes/xmastreeqa_pageturn.py --set 360       # VGA XT
    python3 docs/xmastree/qa-probes/xmastreeqa_pageturn.py --set 360mono   # 5150 CGA
"""
import argparse
import os
import sys
import traceback
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from xmastreeqa_lib import (QA, M, os88ui, Mouse, symbols, guest, copy_img, dump, CAP, BUILD,  # noqa: E402
                            S_SPACE, D_NONE, D_DISK, A, TX, open_app)

HZ = 4772727.0
SETS = {"360": dict(machine="os8088_xt_vga", content="xmastree360b.img"),
        "360mono": dict(machine="os8088_5150_cga_gla", content="xmastree360b.img")}


def now(m):
    return int(m.status()["cycles"]) / HZ


def wait_idle(q, quiet=1.5, limit=90.0):
    """until _xt_pf_rrows is unchanged for `quiet` guest s; returns the wait"""
    m = q.m
    t0 = now(m)
    last, since = q.w("_xt_pf_rrows"), now(m)
    while now(m) - t0 < limit:
        m.advance(cycles=int(0.25 * HZ))
        r = q.w("_xt_pf_rrows")
        if r != last:
            last, since = r, now(m)
        elif now(m) - since >= quiet and q.w("_xu_pend") == 0:
            m.go()                      # advance leaves it paused; the mouse needs it running
            return round(now(m) - t0 - quiet, 2)
    m.go()
    return None


def turn(q, out, tag, key="PageDown", secs=15.0):
    """a raw PgDn / PgUp (one round trip; a mouse click runs guest time while
    it is delivered, so the turn would be over before the sampling began)"""
    m = q.m
    p0, r0 = q.word("_xu_spage"), q.w("_xt_pf_rrows")
    m.disk(reset=True)
    t0 = now(m)
    m.key(key)
    ev = {"page_s": None, "first_row_s": None, "prompt_s": None, "reads_s": [], "idle_s": None}
    reads, last_r, since = 0, r0, None
    shot_at = 0.5
    while now(m) - t0 < secs:
        m.advance(cycles=int(0.05 * HZ))
        t = round(now(m) - t0, 2)
        if ev["page_s"] is None and q.word("_xu_spage") != p0:
            ev["page_s"] = t
        r = q.w("_xt_pf_rrows")
        if r != last_r:
            if ev["first_row_s"] is None:
                ev["first_row_s"] = t
            last_r, since = r, t
        if ev["prompt_s"] is None and q.word("_xu_dlg") == D_DISK:
            ev["prompt_s"] = t
        d = m.disk()
        n = d.get("reads", 0) if isinstance(d, dict) else 0
        if n != reads:
            ev["reads_s"].append(t)
            reads = n
        if shot_at is not None and t >= shot_at:
            q.shot(os.path.join(out, "%s-at-%dms.png" % (tag, int(shot_at * 1000))))
            shot_at = None
        if ev["page_s"] is not None and since is not None and t - since >= 1.5 and q.w("_xu_pend") == 0:
            ev["idle_s"] = since
            break
        if ev["prompt_s"] is not None and t - ev["prompt_s"] > 2.0:
            break
    m.go()
    lab = list(q.words("_xu_wl", q.word("_xu_nw"))) if 0 < q.word("_xu_nw") <= 96 else []
    ev.update(page=[p0, q.word("_xu_spage")], dlg=q.word("_xu_dlg"), reads=reads,
              reason=[TX[i] for i in (0x111B, 0x111C) if i in lab])
    q.shot(os.path.join(out, "%s-end.png" % tag))
    # the page buttons' disabled flag in the guest's table, and the radio:
    # compare with the glass now and 5 guest s later
    def flags():
        return {nm: (q.find(A[nm]) or {}).get("f", -1) & 1 for nm in ("PPREV", "PNEXT")}
    ev["dis_end"], ev["xa_st_end"] = flags(), q.w("_xa_st")
    guest(m, 5)
    ev["dis_late"], ev["xa_st_late"] = flags(), q.w("_xa_st")
    q.shot(os.path.join(out, "%s-late.png" % tag))
    if tag == "in-1":
        # the radio after the hold: is the music sounding while the glass
        # shows the play glyph? (port 61h bits 0+1 = the speaker gated on)
        on = 0
        for _ in range(40):
            m.advance(cycles=int(0.1 * HZ))
            on += (m.inb(0x61) & 3) == 3
        m.go()
        ev["speaker_on_samples_of_40"] = on
        guest(m, 20)
        ev["xa_st_25s"] = q.w("_xa_st")
        q.shot(os.path.join(out, "%s-radio-30s.png" % tag))
    print("  %-10s %s" % (tag, ev), flush=True)
    return ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=sorted(SETS), required=True)
    a = ap.parse_args()
    c = SETS[a.set]
    out = os.path.join(CAP, "pageturn-" + a.set)
    os.makedirs(out, exist_ok=True)
    prog = copy_img(os.path.join(BUILD, "xmastree360.img"), "pt-%s-prog" % a.set)
    content = copy_img(os.path.join(BUILD, c["content"]), "pt-%s-content" % a.set)
    rep, log = {"set": a.set}, []
    with os88ui.boot(os.path.join(BUILD, "os8088-360.img"), apps=prog, machine=c["machine"], quick=True) as ui:
        m = ui.m
        q = QA(ui, open_app(ui), symbols(), Mouse(marty=m), log)
        try:
            q.wait_scr(0, "Welcome", 120)
            M.until(m, lambda _: q.find(A["NEW"]) is not None, "New Scene", guest=60)
            q.click(A["NEW"])
            q.wait_scr(S_SPACE, "space selector")
            rep["open_idle_s"] = wait_idle(q)
            print("selector open, idle after %s guest s; cards a page %d" % (rep["open_idle_s"], q.cpp()), flush=True)
            rep["in-1"] = turn(q, out, "in-1")
            rep["in-2"] = turn(q, out, "in-2", "PageUp")
            m.mount(1, content)
            guest(m, 3.0)
            rep["out-turn"] = turn(q, out, "out-turn")
            if q.word("_xu_dlg") == D_DISK:
                rep["out-turn"]["dq"] = [q.cstr("_xu_dq", 0), q.cstr("_xu_dq", 64)]
                q.answer(1, settle=0)
                rep["after_cancel_idle_s"] = wait_idle(q)
            rep["out-after"] = turn(q, out, "out-after", "PageUp")
        except BaseException as e:
            rep["error"] = repr(e)
            print(traceback.format_exc(), flush=True)
        finally:
            dump(os.path.join(out, "report.json"), rep)
    print({k: v for k, v in rep.items()}, flush=True)


if __name__ == "__main__":
    main()
