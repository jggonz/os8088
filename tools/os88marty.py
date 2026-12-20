#!/usr/bin/env python3
"""os88marty: drive the MartyPC debug server (docs/MARTYPC-DEBUG.md).

    tools/martypc/build.sh
    cd build/martypc/run && MARTYPC_DEBUG_ADDR=127.0.0.1:9001 \\
        ./martypc_headless --mount fd:0:media/floppies/os8088-360.img &

    python3 tools/os88marty.py 127.0.0.1:9001 status
    python3 tools/os88marty.py 127.0.0.1:9001 run
    python3 tools/os88marty.py 127.0.0.1:9001 dump 0060:0000 71624 -o /tmp/k.dump
    python3 tools/os88marty.py 127.0.0.1:9001            # a REPL

    python3 tools/os88marty.py instances                 # what is RUNNING
    python3 tools/os88marty.py reap                      # ...and what is stray

From a script, do not hand-roll any of the above - `launch()` is below, and it
gives every instance its own port, run directory and disks, so several run at
once with nothing arranged between them:

    with os88marty.launch("build/os8088-360.img") as m:
        m.vram("cga")                                    # m.addr, m.port

THE MOUSE IS NOT IN THIS FILE, and looking for it here is how it keeps
getting rebuilt. `Marty.mouse` below is the TRANSPORT - one 3-byte packet
into the emulated UART - and there are two drivers on top of it:

  * **tools/os88mouse.py - ABSOLUTE, and the one you want.** It reads the
    kernel's published `mouse_x` (SPEC.md 9.4.3), works out the exact
    remaining delta and PROVES arrival, so a click either lands or raises.
    `dblclick` is a verb of its own there and cannot be composed out of two
    clicks.

        from os88mouse import Mouse
        mo = Mouse(marty=m); mo.dblclick(150, 90)

  * **tools/os88mouserel.py - RELATIVE.** Dead reckoning off a corner pin,
    guest-FRAME pacing for a bit-exact replay (docs/plans/completed/SNAPSHOT-PLAN.md 7), and
    proven button edges. Three cases only: the mouse itself is under test, a
    replay must be reproducible, or the motion has no destination (a paint
    stroke, a window drag). It names its own drift rather than hiding it.

And **tools/os88ui.py** is the layer above both, and where a test should
start: `boot`, `open_drive`, `open`, `raise_window`, `drag_window`,
`menu_pick` - resolved by NAME out of the guest's own tables, each one
confirming what it did by reading guest state rather than settling on the
picture. Measured: the same three-step navigation is **0.35x** the host time
and 0.35x the guest cycles of the settle-and-hope spelling, because the check
REPLACES the wait rather than following it (tests/uilayer.py).

This talks to the EMULATOR, and that is the whole of what makes it usable:
it costs the guest not one cycle, needs nothing installed, answers on a
machine that has hard-frozen, and does the things a stub running INSIDE the
guest structurally cannot - single step, breakpoints, cycle counts,
registers.

There used to be a sibling that took the other side - DEBUG.DRV and
tools/os88dbg.py, a monitor in the guest answering over a UART, which needed
an IRQ, interrupts enabled and a machine healthy enough to service them. It
is gone (SPEC.md 58). ON REAL IRON THAT LEAVES A GAP AND IT IS WORTH KNOWING
WHERE THE FLOOR IS: SPEC.md 57's registry read out of a photograph by
tools/kfzread.py, and a MartyPC dump taken by whoever has the machine
(docs/FIELD-MACHINES.md). Neither single-steps anything.

MARTYPC IS CYCLE-ACCURATE AND IT IS NOT DISK-ACCURATE. It models the 8088's
instruction timing, prefetch queue and bus contention; it models no platter,
no seek and no interleave. PERFORMANCE.md Set 11 measured a 16KB read at
0.27s against the 5150's 8.07 - 30x fast - and a boot 17x fast. So any figure
with a disk in its path is wrong here, including plenty that is not obviously
about disks: a boot time, a package launch, a module load, a SYSTEM.CFG
write. And it will not catch a disk CORRECTNESS bug either - SPEC.md 18.91's
AL bug moved 148 sectors in 34 int 13h calls on the 5150 and 34 sectors in 6
calls under QEMU, correct and silent. For anything with a disk in it the
instrument is docs/FIELD-MACHINES.md's machine and there is no substitute.

THE DUMP IS SELF-VALIDATING, and that is the point of `verify`:
docs/FIELD-MACHINES.md's rule is that linear 0x600 onward is build/kernel.bin
byte for byte apart from writable state, so a diff proves you are running the
build you think you are AND hands you every live variable at its listing
offset with no instrumentation added. `verify` is that check as one command.
"""
import argparse
import errno
import json
import os
import shutil
import re
import socket
import sys

import os88build as _build      # the $OS88_BUILD path resolver (14.2)
import threading
import time

DEFAULT_TIMEOUT = 60.0
# How long a fresh connection waits for its `ping`. Short on purpose: a server
# that has a client answers this in microseconds, and one that does NOT answer
# is the failure this deadline exists to name rather than to sit through.
HELLO_TIMEOUT = 5.0
KERNEL_SEG = 0x0060

# --- the GUEST clock, and why every wait in this file is now hung off it -----
#
# 14.31818/3 MHz is the 8088 in every machine in this tree bar `--turbo`.
# MartyPC COUNTS these rather than timing them, so the guest clock is exact
# and bit-reproducible no matter what else the host is doing - which is the
# one property a wait needs and host wall-clock has not got.
#
# THE FAILURE THIS EXISTS TO END.  A host-clock wait spends a budget the box's
# load decides.  `time.sleep(2)` after a click covers ~9.6 GUEST seconds on an
# idle container here and ~2.4 with three other emulators up, so the same line
# of the same test gives the machine four times less work to do - and the row
# fails somewhere further on, wearing a symptom that looks like the thing under
# test.  That is the mechanism, and it is why fifteen failures in the pass-2
# soak each cost somebody a classification run.
#
# Two different questions come off this clock and they want different answers:
#
#   PROGRESS - has the guest advanced at all since the last look?  A guest that
#     has stopped can never satisfy any condition, so a wait on one is dead and
#     should say so AT ONCE rather than sitting out its deadline.  This is the
#     half that makes a stuck row fail FASTER, and it is the half a longer
#     timeout can never buy.
#
#   BUDGET - how much of the guest's OWN time has this wait spent?  Stated in
#     guest seconds a deadline means the same thing on a loaded box as on an
#     idle one, so a failure that quotes it cannot be waved away as contention.
#     That is the point: not tolerance, EVIDENCE.
GUEST_HZ = 4772727.0

# How long the guest clock may stand still before a wait gives up on it.  Two
# seconds is many thousands of guest instructions at any rate a running
# emulator achieves, and a `status` round trip is milliseconds - so this fires
# on a guest that is STOPPED (a breakpoint still armed, a triple fault, an
# emulator wedged or gone), never on one that is merely slow.  It is not
# tunable per call on purpose: "the machine is not executing" is not a
# property any individual test should get to have an opinion about.
GUEST_STALL = 2.0

# The host-time backstop, as a multiple of the GUEST budget. A guest-time
# deadline is unbounded in host seconds if the emulator runs slowly enough, and
# a wait that cannot end is worse than one that ends early. 10x means the wait
# gives up once the guest falls below a TENTH of real time - four cores would
# have to be running forty emulators to reach it, so nothing legitimate is
# anywhere near, and what it catches is a box in trouble rather than a row that
# needs tuning.
HOST_BACKSTOP = 10.0

# The nominal host:guest ratio a wait is BUDGETED at when it cannot measure
# one. Every `limit=` in this file is a host-second number chosen on an idle
# container, where the guest runs several times real time; read as guest
# seconds those numbers are enormous. Converting at a deliberately LOW ratio
# keeps every existing limit generous in guest terms while making it mean the
# same thing under load. Measured on this container: 4.8x idle, and ~1.2x with
# four emulators on four cores. 3.0 is under the idle figure and above the
# contended one, so no wait gets tighter than the machine has ever needed and
# none gets looser because the box is busy.
GUEST_BUDGET_RATIO = float(os.environ.get("OS88_GUEST_RATIO", "3.0"))

# THE PACE: how many GUEST seconds a host-second pause in this harness spends.
# A pause - the gap between two `settle` captures, a click's settle, the space
# between two mouse packets - is a quantity every caller wrote in HOST seconds,
# tuned on an idle box where a host second bought 4.4-4.8 guest seconds
# (measured on this container, idle desktop, three samples). Spent as
# `time.sleep` it bought a third of that under a four-wide soak, so the same
# line handed the machine less work exactly when the box was busy and the row
# then failed looking like the feature. `pace()` spends the idle figure's worth
# of GUEST time instead, so a pause is the same amount of the machine's work on
# any box - it costs more host seconds under load, which is the honest price.
# 4.5 is the idle measurement, not a margin; OS88_GUEST_PACE=0 puts the host
# sleeps back, for an A/B and nothing else.
GUEST_PACE = float(os.environ.get("OS88_GUEST_PACE", "4.5"))
# wait_stop's longest nap between polls. Doubling straight to `poll` (20 ms)
# overshot a stop by up to the last nap - a harness-driven guest routine of a
# few ms (a breakpoint-bracketed handler, a readback stub) paid ~2x its run.
WAIT_STOP_NAP = float(os.environ.get("OS88_WAIT_STOP_NAP", "0.004"))
# `until`'s adaptive poll ceiling (it doubles from 20 ms to this). Was 0.25.
UNTIL_NAP_MAX = float(os.environ.get("OS88_UNTIL_NAP", "0.05"))

# SETTLE'S SHORT WINDOW. `settle` proves stillness over `stable` intervals of
# `quiet`, and at GUEST_PACE that is nine guest seconds of a still screen
# before it can return - sized for the case where stillness proves nothing,
# a handler mid-load or a repaint with a gap in it, and paid on every call
# including the ones where the machine finished in a millisecond. When
# `ui_idle` says the UI task is ASLEEP with nothing queued, nothing locked and
# the drive has not moved across the interval, that case is excluded by
# reading it rather than by waiting it out, and the interval is SETTLE_UI_QUIET
# guest seconds - a dozen display frames. OS88_SETTLE_UI=0 puts the full window
# back on every interval, and os88mouse's verbs back on their fixed pauses -
# one knob for the whole A/B.
SETTLE_UI = os.environ.get("OS88_SETTLE_UI", "1") != "0"
SETTLE_UI_QUIET = 0.2
# ...AND A UI THAT WAKES ON A CLOCK GETS THE SHORT WINDOW A BOUNDED NUMBER OF
# TIMES. A long window is cut the moment the UI goes idle, and a cut window
# proves nothing (run = 0) - so a UI task that sleeps and wakes every tick
# while the screen sits still (a DOS program in its window polling INT 33h
# and INT 16h: ~half the samples read T_STATE 1) re-cut every window for
# ever. Under SETTLE_DET the samples land at the same guest phase every time,
# so it was not slow but NEVER: doswmouse spent its 360 guest seconds on a
# still screen. After this many cuts the UI is taken for one that does not
# idle, and the settle spends whole windows on the screen alone, as it
# always has for an animating worker.
SETTLE_UI_CUTS = 3

# SETTLE'S WINDOW IS RUN, NOT WAITED. `pace` spends AT LEAST its guest seconds
# and polls to see that it has, so each interval overshot by however long the
# host took to look (a 10 ms nap is ~45 guest ms at 4.5x, more on a loaded
# box) - and the capture after it was taken from a guest still RUNNING while
# the screen was read. Two captures of a screen that animates on a guest
# clock (a stopwatch, a seconds field) therefore landed at host-chosen guest
# moments, and whether they matched depended on the box's load. With this on,
# settle PAUSES the machine, reads, `advance`s exactly the window, reads
# again - every capture at a guest position fixed by the guest alone - and
# resumes it at the end. OS88_SETTLE_DET=0 is the polled path, for an A/B.
SETTLE_DET = os.environ.get("OS88_SETTLE_DET", "1") != "0"


def pace(m, secs):
    """Pause for what `time.sleep(secs)` bought on an idle box, in GUEST time.

    The drop-in for a host sleep whose only job was to let the guest get on
    with something and which has no state of its own to wait on. When there IS
    a state - a word that moves, a window that appears, disk traffic that
    stops - wait on that with `until` or `quiesce` instead; a fixed pause is
    the fallback, not the tool.

    A PAUSE ENDS WHEN THE GUEST STOPS, which is what `time.sleep` did for the
    guest's purposes and what a pause is: a breakpoint the caller armed fires
    inside it (tests/uilat.py sends a packet with one armed on `evq_tail`), or
    the caller had the machine paused, and either way nothing more will happen
    until the caller acts. `guest_sleep` raises there instead, because a
    SLEEP has a duration to deliver. Under a `bp_trace` pump a stop is a
    moment the pump is about to end, so the pause keeps counting. Answers the
    guest seconds actually spent.
    """
    import time
    if GUEST_PACE <= 0 or m is None:
        time.sleep(secs)
        return 0.0
    want = secs * GUEST_PACE
    # ...EXACTLY, where the machine can stop itself after that much of its
    # own time (os88megabochs: Bochs's time breakpoint). Polled, a pause
    # ends when a reading says it has: free here, but a stop on Bochs, so
    # its readings are 50-500 host ms apart and the guest ran the gap
    exact = getattr(m, "pace_exact", None)
    if exact is not None:
        got = exact(want)
        if got is not None:
            return got
    st = m.status()
    c0 = int(st.get("cycles", 0))
    _saver_guard(m, c0)                 # launch's saver-off, when due
    t0 = time.time()
    while True:
        spent = (int(st.get("cycles", 0)) - c0) / GUEST_HZ
        if spent >= want:
            return spent
        if (st.get("state", "running") != "running"
                and not getattr(m, "_pumping", 0)):
            return spent
        if time.time() - t0 > max(5.0, want * HOST_BACKSTOP):
            raise MartyError(
                "a %.2fs pause (%.1f guest seconds) had spent %.2f of them "
                "after %.0f host seconds - the guest is running at under a "
                "tenth of real time" % (secs, want, spent, time.time() - t0))
        # the nap never outlasts what is LEFT at the idle rate (GUEST_PACE
        # guest s a host s), so a short pause - a mouse packet's 0.054 -
        # stops overshooting by up to the whole 10 ms (soak-speed-2/core.md)
        time.sleep(min(0.01, max(0.001, (want - spent) / GUEST_PACE)))
        st = m.status()

# Where a run records what its waits actually cost, in guest seconds, when
# OS88_WAITLOG names a file. Nothing reads it at run time: it is how the
# numbers above get re-derived from a real soak instead of argued about.
WAITLOG = os.environ.get("OS88_WAITLOG")


# vram's unpacking table: byte -> its eight pixels as 0/1 bytes, MSB first
_BITS8 = [bytes((b >> (7 - i)) & 1 for i in range(8)) for b in range(256)]


class MartyError(Exception):
    pass


class Marty:
    """One conversation with a headless MartyPC."""

    def __init__(self, addr, timeout=DEFAULT_TIMEOUT):
        host, _, port = addr.rpartition(":")
        if not host:
            host, port = "127.0.0.1", addr
        try:
            self.s = socket.create_connection((host, int(port)), timeout=timeout)
            # SOAK-SPEED 17 on the CLIENT too: the server sets it, and a
            # request is one write - but a caller writing two (a key then a
            # read from another thread) must not wait out a delayed ACK
            self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError as e:
            raise MartyError(
                f"{addr}: {e}. Is martypc_headless running with "
                f"MARTYPC_DEBUG_ADDR set?") from None
        self.f = self.s.makefile("rwb")
        self._lock = threading.Lock()   # cmd() is a request/reply PAIR
        self._log = []          # every input, stamped with its guest cycle
        self._go = None         # the last resume's stop mark: see `go()`
        self.addr = "%s:%s" % (host, port)
        self.port = int(port)
        self.run_dir = None     # launch() fills these in; a bare attach has
        self.pid = None         # no run tree and no process of its own
        self._proc = None
        self._rec = None
        self._pumping = 0   # bp_trace blocks in flight
        self._planes_verb = None  # the server has `planes`: unknown yet
        self._pipeline = None     # ...and answers a pipelined burst (batch)
        self._greet(timeout)

    def _greet(self, timeout):
        """One `ping` on connect, and the reason is the SECOND CLIENT.

        The server takes one client. It refuses a second in words now
        (debug_server.rs), but that refusal arrives UNSOLICITED - the moment
        the connection is accepted - so something has to read it, and the only
        place that can is here. Without this the refusal sits in the socket
        buffer and is picked up as the answer to whatever the caller asks
        first, which fails somewhere else entirely with `KeyError: 'data'`.

        Against an emulator built before that change there is no refusal at
        all: the connection succeeds and the first read blocks until the
        timeout - sixty seconds of nothing, reported as a hung guest. So this
        handshake uses a SHORT deadline of its own and says what a silence
        there means.
        """
        was = self.s.gettimeout()
        self.s.settimeout(min(HELLO_TIMEOUT, timeout))
        try:
            r = self.cmd(cmd="ping")
        except MartyError as e:
            self.close()
            if "already has a client" in str(e) or "busy" in str(e).lower():
                raise MartyError(
                    "%s: %s\n  The debug server takes ONE client. Share the "
                    "connection you have (`Flush(marty=m)`, `Mouse(marty=m)`) "
                    "or launch a second emulator - os88marty.launch() gives "
                    "every instance its own port." % (self.addr, e)) from None
            raise
        except (socket.timeout, OSError) as e:
            self.close()
            raise MartyError(
                "%s: connected, then nothing came back in %.0fs (%s). A debug "
                "server that accepts and never answers ALREADY HAS A CLIENT - "
                "it takes one at a time - or is an emulator built before it "
                "learned to say so (`make marty`)."
                % (self.addr, min(HELLO_TIMEOUT, timeout),
                   type(e).__name__)) from None
        finally:
            try:
                self.s.settimeout(was)
            except OSError:
                pass
        self.pid = r.get("pid")
        # the greeting answers `batch`'s question too: one ping, not two
        self._pipeline = bool(r.get("pipeline"))
        # ...and whether `fbuf` can answer a digest (settle's stillness test)
        self.fbuf_digest = bool(r.get("fbuf_digest")) and \
            os.environ.get("OS88_FBUF_DIGEST", "1") != "0"
        # does `advance` drain MARTYPC_WAV's sinks (debug_server.rs)? settle
        # spends its windows in `advance`, so under a capture it needs this
        self.advance_drains = bool(r.get("advance_drains"))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        try:
            self.f.close()
            self.s.close()
        except OSError:
            pass
        proc = getattr(self, "_proc", None)      # launch() gave us the process
        if proc is not None:                     # to own: end it, or the next
            self._proc = None                    # session inherits a survivor
            try:                                 # holding the port
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
        rec = getattr(self, "_rec", None)        # ...and its registry entry,
        if rec is not None:                      # or `instances` grows a ghost
            self._rec = None                     # for every run of the suite
            try:
                rec["ended"] = True
                rec["ended_at"] = time.time()
                _write_record(rec)
                _drop_instance(rec, heavy_only=KEEP_MINUTES > 0)
            except Exception:
                pass

    def cmd(self, **kw):
        """One request, one reply - and ATOMICALLY, because tests thread.

        The protocol is a line out and a line back on one socket, with nothing
        matching a reply to its request. Two threads interleaving there do not
        fail cleanly: each gets the OTHER's reply, so a `read` comes back as
        the answer to a `regs` and the caller dies on `KeyError: 'data'` far
        from the cause. tests/paintcull.py has driven a click from a daemon
        thread while the main loop pumps a breakpoint since it was written -
        the two only rarely collided, and a timing change elsewhere in the
        kernel was enough to make it every run.
        """
        try:
            with self._lock:
                self.f.write((json.dumps(kw) + "\n").encode())
                self.f.flush()
                line = self.f.readline()
        except OSError as e:
            # THE EMULATOR WENT AWAY MID-SESSION, and this is where it is
            # named. A socket to a process that no longer exists raises
            # BrokenPipeError or ConnectionResetError - both OSError, neither
            # a MartyError - so without this it escapes as a traceback from
            # whatever call happened to be next, and points at the guest.
            raise MartyError(self._gone(type(e).__name__ + ": " + str(e))) from None
        if not line:
            raise MartyError(self._gone("it closed the connection"))
        r = json.loads(line)
        if not r.get("ok", False):
            raise MartyError(r.get("err", "refused"))
        return r

    def batch(self, cmds):
        """Several requests as ONE round trip: `cmds` is a list of `cmd()`
        keyword dicts, sent in one write; the replies come back in order.

        A server that says `pipeline` in its `ping` answers a pipelined burst
        with no stall, so a stopped-machine sequence (park, a dozen
        `setreg`s, `bp`, `run`) costs one round trip instead of fifteen. An
        older server is asked one request at a time - correct and as slow as
        before (pipelining to it works, but Nagle holds every reply after the
        first for ~40 ms). Every request is answered before anything is
        raised; the first refusal raises MartyError naming its index. A
        `run` in the batch records the resume mark exactly as `run()` does,
        so a `wait_stop` after the batch is right.
        """
        cmds = [dict(c) for c in cmds]
        if not cmds:
            return []
        if self._pipeline is None:
            try:
                self._pipeline = bool(self.cmd(cmd="ping").get("pipeline"))
            except MartyError:
                self._pipeline = False
        if not self._pipeline:
            out = [self._raw_cmd(c) for c in cmds]
        else:
            data = b"".join((json.dumps(c) + "\n").encode() for c in cmds)
            try:
                with self._lock:
                    self.f.write(data)
                    self.f.flush()
                    lines = [self.f.readline() for _ in cmds]
            except OSError as e:
                raise MartyError(self._gone(type(e).__name__ + ": " + str(e))) from None
            if not all(lines):
                raise MartyError(self._gone("it closed the connection"))
            out = [json.loads(l) for l in lines]
        for i, (c, r) in enumerate(zip(cmds, out)):
            if not r.get("ok", False):
                raise MartyError("batch[%d] %s: %s" % (i, c.get("cmd"),
                                                       r.get("err", "refused")))
            if c.get("cmd") == "run":
                self._go = self._mark(r, resumed=True)
        return out

    def _raw_cmd(self, c):
        try:
            return self.cmd(**c)
        except MartyError as e:
            return {"ok": False, "err": str(e)}

    def _gone(self, how):
        """One sentence for "the emulator is not there any more".

        It used to have a second, guessed cause that is now impossible and is
        deliberately not repeated: `launch()` swept every martypc_headless on
        the box, so two harnesses in one checkout took turns killing each
        other and the victim landed exactly here. Instances are isolated now,
        so the honest list is short - it crashed, the host killed it, or
        something outside this harness did.
        """
        bits = ["the debug server at %s is gone (%s)" % (self.addr, how)]
        proc = getattr(self, "_proc", None)
        if proc is not None and proc.poll() is not None:
            # OURS, and it has exited: the return code is the whole answer,
            # and -9 is the host's OOM killer or a hand.
            bits.append("the emulator we started (pid %d) exited rc=%s"
                        % (self.pid or -1, proc.returncode))
        elif self.pid is not None:
            # `_is_marty` and not `_pid_alive`: a killed child nobody has
            # waited on is a ZOMBIE, and signal 0 succeeds on one - so the
            # cheap liveness test reports a process that is already dead as
            # "still running", which is precisely the wrong thing to tell
            # somebody chasing a machine that went away.
            rec = getattr(self, "_rec", None)
            start = (rec or {}).get("pid_start")
            bits.append("emulator pid %d is %s" % (
                self.pid, "still running - so this is the SOCKET rather than "
                          "the process" if _is_marty(self.pid, start)
                          else "gone"))
        rd = getattr(self, "run_dir", None)
        if rd:
            bits.append("its log: %s" % os.path.join(rd, "martypc.log"))
        bits.append("`os88marty.py instances` lists what is still running")
        return ".\n  ".join(bits)

    # --- state ---------------------------------------------------------------

    def status(self):
        return self.cmd(cmd="status")

    def disk(self, reset=False):
        """What the FLOPPY CONTROLLER has been asked to do, from OUTSIDE.

        SPEC.md 18.94's DISKCNT block without the guest's help: no counters in
        the kernel, no knob-built binary, no test package on the floppy, so a
        SHIPPED image can be watched. That is what makes SPEC.md 18.91's class
        cheap to find - a kernel re-reading sectors it was already handed looks
        entirely correct from inside itself and shows up here as traffic
        nobody asked for. `reset=True` zeroes the counters, so a region of a
        session can be bracketed:

            m.disk(reset=True)          # ...do the thing...
            print(m.disk())             # {'reads': 6, 'read_sectors': 34, ...}

        `longest_run` near the track length is a kernel batching properly;
        `read_sectors` far above the file's own size is the 18.91 shape.
        """
        return self.cmd(cmd="disk", reset=bool(reset))

    # --- the Zip drive (SPEC.md 138.8, patches/18-zip-lpt.patch) ------------

    def zip_stats(self, reset=False):
        """What the Zip drive on the LPT card has been asked to do, from OUTSIDE.

        `commands`, `by_opcode` ({'28': READ(10) count, ...}), `sectors_read`,
        `sectors_written`, `bytes_to_host`/`bytes_from_host`, the protocol
        events (`connects`, `selects`, `resets`), `nibble_bytes` (clocked in
        through the status lines) against `ps2_bytes` (read off the data
        lines) - which is how a row proves WHICH port mode ran - and
        `violations`, the host doing something the hardware has no answer for
        (must be 0). `cdbs` is the last sixteen commands in hex. `medium`,
        `path`, `sectors` and `wp` are the drive's own state. `reset=True`
        zeroes the counters so a region of a session can be bracketed.
        """
        return self.cmd(cmd="zip_stats", reset=bool(reset))

    def zip_eject(self):
        """Take the disk out: the guest's next command is NOT READY, medium not
        present. The host file is left exactly as the guest wrote it."""
        return self.cmd(cmd="zip_eject")

    def zip_insert(self, path):
        """Put the host image `path` in the drive. The guest's next command is
        a UNIT ATTENTION - the medium may have changed - and then it reads THIS
        disk. Returns `sectors`."""
        return self.cmd(cmd="zip_insert", path=os.path.abspath(path))

    def zip_wp(self, on=True):
        """The write-protect switch. A protected disk reads, and a write
        answers DATA PROTECT."""
        return self.cmd(cmd="zip_wp", on=bool(on))

    def regs(self):
        return self.cmd(cmd="regs")

    def setreg(self, reg, value):
        return self.cmd(cmd="setreg", reg=reg, value=value)

    def cards(self):
        """Every video card this machine has, in `[[machine.video]]` order.

        The answer to "did my two-card config actually produce two cards",
        which nothing else here can ask: `video` on a machine whose second
        entry was dropped looks exactly like `video` on a machine that never
        had one. Each entry carries `idx` (what to pass as `card=`), `type`,
        `primary`, `mode`, `field_w`/`field_h` and `frames`.

        `frames` is the one to watch: a card nothing has PROGRAMMED sits at 0
        for ever, which is not the same as a card that is not there.
        """
        return self.cmd(cmd="cards")["cards"]

    def screen(self, card=None):
        """The video card's text rows, in text modes.

        **ON MARTYPC'S VGA THE SERVER ANSWERS BLANK ROWS**, in a text mode,
        with no error - so a caller waiting for a prompt to appear waits for
        ever and then reports the thing it was driving as broken. That is the
        wrong answer rather than a missing one, which is why there is a
        fallback here rather than a note somewhere: when the rows come back
        empty and the card is a VGA standing in a text mode, the text is read
        out of the framebuffer instead. Mode 3 is odd/even addressed, so
        char/attr pairs sit at 0xB8000 exactly where a CGA has them, and
        `read` resolves MMIO - the same route `vram` takes for the 1bpp
        adapters.

        PAGE 0, and a genuinely blank screen costs one extra read: both are
        deliberate. A card that answers rows keeps answering them, so nothing
        that works today changes.
        """
        rows = self.cmd(cmd="screen", card=card)["rows"]
        if any(r.strip() for r in (rows or ())):
            return rows
        try:
            v = self.video(card)
            if v.get("type") == "vga" and video_is_text(v):
                return self._vga_text(v)
        except Exception:
            pass
        return rows

    def _vga_text(self, v):
        """`screen()`'s VGA fallback: page 0's character cells, decoded."""
        mode = str(v.get("mode") or "")
        base = 0xB0000 if ("Mda" in mode or "Mono" in mode) else 0xB8000
        cols = 40 if mode.endswith("40") else 80
        data = self.read(base, cols * 25 * 2)
        out = []
        for y in range(25):
            line = bytearray(data[(y * cols + x) * 2] for x in range(cols))
            line = bytearray(b if b >= 32 else 32 for b in line)
            out.append(line.decode("cp437").rstrip())
        return out

    def video(self, card=None):
        """Which card, its raster geometry, and its display apertures.

        `graphics` IS NOT TO BE TRUSTED ON VGA: the card's `mode_graphics`
        field is initialised to false and never assigned, so it answers false
        in mode 12h exactly as it does in mode 3. `field_w`/`field_h` are the
        honest question - 800x524 is mode 12h's raster and a text mode's is
        not.
        """
        return self.cmd(cmd="video", card=card)

    def flicker(self, frames=60, aperture=0, card=None):
        """Sample the glass once per DISPLAYED FRAME and price what a person
        would have seen (PERFORMANCE.md Part 3.1).

        Call it with the machine PAUSED and the action already injected, so
        the action lands inside the capture window instead of racing it:

            m.pause(); m.key("KeyA")
            r = m.flicker(frames=40)

        Returns the per-frame `changed` and `transient` counts, the bounding
        box of the transient pixels, and `settled` - which must be true, or
        every count was measured against a moving target.
        """
        return self.cmd(cmd="flicker", frames=frames, aperture=aperture,
                        card=card)

    def pace(self, frames=300, aperture=0, ignore=None, card=None):
        """Per-frame changed-pixel counts, for FRAME PACING (PERFORMANCE.md
        Part 3.2). Keeps two frames server-side, so `frames` can be large.

        `ignore` is an inclusive [x0,y0,x1,y1] excluded from every comparison —
        for a blinking cursor, which changes pixels on a clock of its own.
        """
        kw = {"cmd": "pace", "frames": frames, "aperture": aperture,
              "card": card}
        if ignore:
            kw["ignore"] = list(ignore)
        return self.cmd(**kw)

    def fbuf(self, aperture=0, card=None):
        """The card's RENDERED framebuffer as (width, height, rgb24 bytes).

        The complement of `vram`, and the only route that works on VGA: mode
        12h is four planes behind the Graphics Controller, so there is no flat
        framebuffer in guest memory to read. This asks the CARD what it
        rasterised, which is a different assertion - `vram` says the kernel
        wrote the right bytes, this says the machine put them on a screen -
        and it works on every adapter and in every mode.
        """
        r = self.cmd(cmd="fbuf", aperture=aperture, card=card)
        return r["w"], r["h"], bytes.fromhex(r["data"])

    def planes(self, offset=0, length=38400, planes=(0, 1, 2, 3), card=None,
               stub=None, use_stub=False):
        """The VGA/EGA card's BIT PLANES as a list of bytes, one per plane in
        `planes`, each `length` bytes from PLANE offset `offset` (mode 12h and
        Mode X: the A000 offset). The default is a whole mode 12h screen.

        A `read` of A0000 is the card's side-effect-free peek and serves
        plane 0 whatever Read Map Select says, so planes 1-3 are not in guest
        memory at all. The debug server's `planes` verb reads the card's VRAM
        directly: no guest cycle, register or latch is touched, and it is
        exact while the machine RUNS as well as stopped. An OLDER server has
        no such verb; then `stub=(seg, code_off, scratch_off, scratch_size)`
        names 9 bytes of code room and an EVEN-sized scratch buffer in one
        guest segment, and the planes come through a REP MOVSW per chunk with
        Read Map Select stepped - the machine must be PAUSED (and the caller
        is expected to hold whatever lock keeps the screen still), and every
        register, both buffers and the GC registers are put back (its exec
        breakpoint REPLACES any armed set). Without a `stub` an old server
        raises. `use_stub=True` takes the stub path on any server (a row
        whose sequence turns out to depend on the guest time the copy spends;
        see tests/gorillasmenu.py)."""
        planes = list(planes)
        if self._planes_verb is not False and not use_stub:
            try:
                r = self.cmd(cmd="planes", offset=offset, len=length,
                             planes=planes, card=card)
                self._planes_verb = True
                return [bytes.fromhex(d) for d in r["data"]]
            except MartyError as e:
                if "unknown cmd" not in str(e):
                    raise
                self._planes_verb = False
        if stub is None:
            raise MartyError("this MartyPC has no `planes` verb (rebuild it: "
                             "make marty) and no guest stub was given")
        return self._planes_stub(offset, length, planes, stub)

    def _planes_stub(self, offset, length, planes, stub):
        seg, code, scratch, size = stub
        size &= ~1
        base = seg << 4
        saved = self.regs()
        old_code = self.read(base + code, 9)
        old_scr = self.read(base + scratch, size)
        # cli; mov ax,A000h; mov ds,ax; rep movsw; nop (the stop)
        self.write(base + code, bytes.fromhex("fab800a08ed8f3a590"))
        index = self.inb(0x3ce)
        self.outb(0x3ce, 5)
        mode = self.inb(0x3cf)
        self.outb(0x3cf, mode & ~8)             # read mode 0
        self.outb(0x3ce, 4)
        selected = self.inb(0x3cf)
        out = []
        try:
            for plane in planes:
                self.outb(0x3cf, plane)
                got = []
                for at in range(0, length, size):
                    n = min(size, length - at)
                    self.cmd(cmd="park", cs=seg, ip=code)
                    for reg, value in (("es", seg), ("si", offset + at),
                                       ("di", scratch), ("cx", (n + 1) // 2),
                                       ("flags", saved["flags"] & ~0x600)):
                        self.setreg(reg, value)
                    self.bp_exec(base + code + 8)
                    self.run()
                    if self.wait_stop(30) != "breakpoint":
                        raise MartyError("the VGA plane copy stub hung")
                    got.append(self.read(base + scratch, n))
                out.append(b"".join(got))
        finally:
            self.outb(0x3cf, selected)
            self.outb(0x3ce, 5)
            self.outb(0x3cf, mode)
            self.outb(0x3ce, index)
            self.write(base + code, old_code)
            self.write(base + scratch, old_scr)
            self.cmd(cmd="park", cs=saved["cs"], ip=saved["ip"])
            for reg in ("ax", "bx", "cx", "dx", "si", "di", "bp", "sp",
                        "ss", "ds", "es", "flags"):
                self.setreg(reg, saved[reg])
        return out

    def vram(self, kind=None):
        """The 1bpp framebuffer as (width, height, rows-of-bits).

        `read` resolves MMIO, so video RAM comes back like any other memory -
        no screendump, no HERCSEG relocation, and no reason to start QEMU just
        to look at the screen. `kind` is 'cga' or 'herc'; None asks the
        machine which card it has.

        VGA is deliberately absent, and that is about the LAYOUT rather than
        about MartyPC: mode 12h is four PLANES behind the Graphics
        Controller's Read Map Select, so it is not readable as flat memory at
        all. `fbuf` is the route there - it asks the card what it rasterised
        instead of asking memory what is in it.
        """
        if kind is None:
            # ASK THE CARD. Sniffing memory does not work: an unmapped
            # 0xB0000 reads as zeroes rather than erroring, so "is there
            # something at the MDA aperture" answers yes on a CGA-only
            # machine - which is exactly the wrong answer, silently.
            vt = self.cmd(cmd="video")["type"]
            if vt not in ("cga", "mda", "hercules"):
                # ...AND REFUSE A CARD THAT IS NEITHER. This used to send
                # everything that was not a CGA down the Hercules arm, so on a
                # VGA it read 0xB0000 - unmapped there, and an unmapped
                # aperture reads as zeroes rather than erroring - and handed
                # back a 720x348 screen with NOTHING lit. tests/saver.py's
                # boot gate read that as "not a desktop" on os8088_xt_vga for
                # as long as the row had a --machine flag; a caller comparing
                # two captures would have read it as "nothing changed" and
                # passed. A planar card wants `fbuf` (see above).
                raise MartyError(
                    "vram() reads a 1bpp framebuffer and this card is %r: "
                    "mode 12h is four planes behind the Graphics Controller, "
                    "so there is no flat framebuffer to read - use fbuf()"
                    % vt)
            kind = "cga" if vt == "cga" else "herc"   # MDA and Hercules share
                                                      # a layout and an aperture
        if kind == "cga":
            base, w, h, stride, banks = 0xB8000, 640, 200, 80, 2
        elif kind == "herc":
            base, w, h, stride, banks = 0xB0000, 720, 348, 90, 4
        else:
            raise MartyError("kind must be 'cga' or 'herc'")
        fb = self.read(base, banks * 0x2000)
        rows = []
        bits = _BITS8
        for y in range(h):
            # SPEC.md 39.3's banked layout, byte for byte the arithmetic in
            # tools/hercshot.py - so a picture from either route is the same
            # picture, and a shear means the KERNEL's bank arithmetic moved.
            off = (y % banks) * 0x2000 + (y // banks) * stride
            # a byte's eight pixels by TABLE, MSB first: it was a generator
            # step a pixel - 128,000 a CGA frame, ~35 host ms, paid by every
            # `settle` capture on a 1bpp card (soak-speed-2/core.md)
            rows.append(bytearray(b"".join(
                [bits[c] for c in fb[off:off + (w >> 3)]])))
        return w, h, rows

    # --- memory --------------------------------------------------------------

    def read(self, addr, length):
        """Read `length` bytes from a flat address, in one call per 64KB."""
        out = bytearray()
        while length:
            n = min(1 << 16, length)
            r = self.cmd(cmd="read", addr=addr + len(out), len=n)
            out += bytes.fromhex(r["data"])
            length -= n
        return bytes(out)

    def lin(self, seg, off=0):
        """The linear address of SEG:OFF - `seg << 4` plus OFF here. The
        kern_mega shims answer the same call for a SELECTOR too
        (os88megacommon.MegaMixin.lin), so a row spells it `m.lin(seg,
        off)` on every emulator rather than `m.lin(...) if bochs else seg
        * 16 + off` (soak-speed-2/bochs.md, parity)."""
        return (seg << 4) + off

    def readseg(self, seg, off, length):
        """`length` bytes at seg:off. A LiveSeg (what dispapps.pkg_seg,
        dosmap.instance and pkg_live answer) is read through the kernel word
        it came from, the base and the bytes in one compactor-safe snapshot
        (seg_snap) - so a row that banked one and reads through it here
        cannot be handed the bytes a compaction left at the old base."""
        if isinstance(seg, LiveSeg) and seg.m is self:
            now, out = seg_snap(self, seg.word, [(off, length)], seg.base,
                                step=False)
            if now:                     # (gone - window closed: read as an
                return out[0]           # int, which is what it always did)
        return self.read((seg << 4) + off, length)

    def sym(self, name, defines=()):
        """The flat address of a KERNEL symbol, from nasm's own map.

            m.read(m.sym("fpg_on"), 1)

        **The answer is FLAT** - `KERNEL_SEG*16 + offset`, which is what
        `read()` and an `exec` breakpoint's `addr` both take, and which is
        0x600 more than what `readseg(KERNEL_SEG, ...)` and an `execseg`
        breakpoint's `off` take. Both forms accept it without complaint and
        land 0x600 away, in real code, on an address that is simply never
        reached; `bp_exec()` exists so a breakpoint cannot get this wrong.

        Never take one out of `nasm -l`'s listing: for anything in `.bss` the
        listing prints a SECTION-RELATIVE address that is fixed up afterwards,
        so it is a plausible small number pointing into `.text` - and reading
        a byte from it succeeds and means nothing. os88sym.py has the story.
        """
        import os88sym
        addr = os88sym.linear(name, defines)
        if os88sym.segment_of(name, defines) == \
                os88sym.equates(defines).get("COLD_SEG"):
            addr -= self.cold_slide(defines)
        return addr

    def cold_slide(self, defines=()):
        """How many BYTES below its map address `.cold` runs on this machine
        right now: VGA_PARA * 16 once kmain_o has slid it, else 0.

        **Ask it AFTER the boot**, never at launch: before cfx_slide runs,
        [api_coldseg] still reads COLD_HOME on every machine, so a `.cold`
        address resolved then is the UNSLID one even where the slide is about
        to happen (tests/stikhiber.py arms both for exactly that reason). A
        tool that maps sampled CS:IPs back to names subtracts this from every
        `.cold` row of its table, or it names the routine 0x7F0 bytes away
        (tools/os88vidprof.py, tools/os88rate.py).
        """
        import os88sym
        # **`.cold` MAY HAVE SLID** (docs/plans/MOVABLE-COLD-PLAN.md 2): on a
        # machine with neither a VGA nor an EGA, kmain_o moves it down by
        # VGA_PARA at boot, and from then on a `.cold` label at COLD_SEG is
        # an address the old copy's leftovers sit at. The guest says which:
        # [api_coldseg] reads COLD_HOME - VGA_PARA exactly when it slid, and
        # nothing else ever writes that value (a ROM or the HMA write their
        # own segments, which the rows that want them name themselves)
        eq = os88sym.equates(defines)
        if "VGA_PARA" in eq:
            live = self.read(os88sym.linear("api_coldseg", defines), 2)
            if live[0] | live[1] << 8 == eq["COLD_HOME"] - eq["VGA_PARA"]:
                return eq["VGA_PARA"] * 16
        return 0

    def write(self, addr, data):
        return self.cmd(cmd="write", addr=addr, data=data.hex())["written"]

    def inb(self, port):
        return self.cmd(cmd="inb", port=port)["value"]

    def outb(self, port, value):
        return self.cmd(cmd="outb", port=port, value=value)

    # --- execution -----------------------------------------------------------

    # --- resuming, and telling ONE STOP FROM THE NEXT ------------------------
    #
    # `state` cannot do it. A stop and the SAME stop reported again both read
    # `"breakpoint"`, and so does the next entry - so a caller that resumes and
    # polls has no way, from the state alone, to tell "my resume has not landed"
    # from "it landed, went round, and stopped again". Neither the address nor
    # the registers help: a breakpoint that fires repeatedly fires at the SAME
    # IP every time, by construction. Measured on a plain desktop with an
    # `int 08h` breakpoint, 59 consecutive stops carried 59 identical
    # `flat_ip`s - so "the IP has not moved" is true of a machine that never
    # resumed and of one that did the whole lap, and a helper polling on it
    # reads the second as the first.
    #
    # The debug server answers it directly instead: `stops` is a sequence
    # number that counts every entry into a stopped state, and `run`'s reply
    # carries `resumed_from`, which is that count as the resume found it. The
    # rule is one comparison and has no cases:
    #
    #     a status is a NEW stop  <=>  it is stopped and stops > the mark
    #
    # `go()` hands back the mark and `wait_stop` defaults to the last one, so
    # the 100-odd `run(); wait_stop()` pairs in tests/ get it without saying so.

    def run(self):
        """Resume the guest. The reply is a status, plus `resumed_from`.

        The raw verb: one round trip, no confirmation. It records the resume
        MARK on this object (see `go`), so a `wait_stop` after it cannot come
        back with the stop that was already there.
        """
        st = self.cmd(cmd="run")
        self._go = self._mark(st, resumed=True)
        return st

    def go(self, limit=4.0):
        """Resume, CONFIRM the guest was released, and answer the mark.

            mark = m.go()
            if m.wait_stop(30.0, since=mark) == "breakpoint": ...

        The mark is the stop count the resume found. Any stop above it is a
        new one; the stop that was already there is not, which is the whole
        difference between this and `run()` plus a poll.

        WHAT IT CONFIRMS is that the machine is executing, or that it stopped
        again for a reason of its own - never that a resume silently did
        nothing, which is a state this server has had (docs/MARTYPC-DEBUG.md:
        a `run` that set `Running` itself skipped the breakpoint-flag clear and
        advanced zero cycles, for ever, and it did not look wedged). A resume
        that will not take is raised here, at the call that made it, instead of
        20 lines later as a breakpoint that never fires.

        It returns the mark rather than the status because the status is
        already stale by the time it is read - the guest is running.
        """
        import time
        t0, tries = time.time(), 1
        st = self.run()
        while time.time() - t0 < limit:
            if st.get("state") == "running":
                return self._go
            if self._newer(st, self._go):
                return self._go             # it stopped again on its own: the
            st, tries = self.run(), tries + 1    # caller's wait sees that stop
        raise MartyError(
            "the guest would not resume: %d attempts over %.1fs left it %r at "
            "%04X:%04X with the stop count unmoved at %s. A breakpoint the "
            "resume itself re-hits, or a wedged execution state - `status` and "
            "`read` answer either way, so nothing else here will look wrong."
            % (tries, time.time() - t0, st.get("state"), st.get("cs", 0),
               st.get("ip", 0), self._go))

    def _mark(self, st, resumed=False):
        """The stop count a later status is compared against.

        `resumed_from` on a `run` reply is the exact answer. Without it - an
        emulator built before the field - the guest CLOCK is the fallback, and
        `cycles` is the one to use: nothing executes while the machine is
        stopped, so a repeat report carries the same count and any real stop
        carries a greater one. `instructions` is NOT a clock and must not be
        used for this: `machine.run()` accumulates it once at the END of a
        batch and returns early when a breakpoint hits, so every batch a stop
        lands in is discarded from it.
        """
        if "resumed_from" in st and resumed:
            return ("stops", int(st["resumed_from"]))
        if "stops" in st:
            return ("stops", int(st["stops"]))
        return ("cycles", int(st.get("cycles", 0)))

    @staticmethod
    def _newer(st, mark):
        """Is this status a stop the caller has not been told about yet?"""
        if mark is None:
            return st.get("state", "running") != "running"
        field, at = mark
        return (st.get("state", "running") != "running"
                and int(st.get(field, 0)) > at)

    def pause(self):
        return self.cmd(cmd="pause")

    def step(self, n=1, over=False):
        st = self.cmd(cmd="step", n=n, over=over)
        self._go = self._mark(st)       # as `advance`: the step's own stop is
        return st                       # not one a later wait is waiting for

    def reset(self):
        return self.cmd(cmd="reset")

    def breakpoints(self, bps):
        """Replace the whole breakpoint set. `bps` is a list of dicts:

            {"type": "exec",    "addr": 0x600}      # flat CS<<4+IP
            {"type": "execseg", "seg": 0x60, "off": 0x1234}
            {"type": "mem",     "addr": 0x60C}      # any access
            {"type": "int",     "addr": 0x13}       # interrupt number
            {"type": "io",      "addr": 0x3F8}

        TWO WAYS TO ARM ONE AND SEE NOTHING, both of which cost a session
        here and neither of which errors:

        - **A HIT IS NOT `"paused"`.** `status()["state"]` reads
          `"breakpoint"`. Poll `stopped()` - or anything that tests
          `!= "running"`, which is what `until()` does - and never
          `== "paused"`, which is true only of an explicit `pause()` and so
          is false forever at a breakpoint that is firing perfectly.
        - **`sym()` is FLAT and `off` is an OFFSET.** `sym("wm_show")` on a
          kernel symbol answers `KERNEL_SEG*16 + offset`, so handing it
          straight to `execseg`'s `off` arms an address 0x600 past the one
          you meant - a real address, in real code, that simply is not
          reached. Use `bp_exec()` below, or subtract `KERNEL_SEG << 4`.

        And one way to see an `io` hit in the WRONG PLACE: the stop is
        reported at the START of the next step, and an interrupt pending
        when the I/O instruction ends is entered in between, so CS:IP can be
        an ISR's first instruction with the I/O instruction's return address
        only in the frame on SS:SP. The registers are still the I/O's (AL is
        what an OUT wrote); a row that finds the port by reading the
        instruction behind IP must also look through that frame, or it drops
        the hit (tests/sndplay.py's `outs`).
        """
        return self.cmd(cmd="bp", list=bps)["count"]

    def bp_exec(self, *targets):
        """Arm exec breakpoints on kernel SYMBOLS or flat addresses.

            m.bp_exec("wm_show", "wm_destroy")
            m.bp_exec(0x8133)

        The flat form is used throughout, so `sym()`'s answer goes in
        unmodified and the offset confusion above cannot happen. Replaces the
        whole set, like `breakpoints()`; call with no arguments to clear.
        """
        bps = []
        for t in targets:
            addr = self.sym(t) if isinstance(t, str) else int(t)
            bps.append({"type": "exec", "addr": addr})
        return self.breakpoints(bps)

    def stopped(self):
        """Is the guest NOT executing? True at a breakpoint and when paused.

        The test every wait on a breakpoint wants, and the one nobody writes
        the first time: `"breakpoint"` and `"paused"` are different states and
        only this covers both.
        """
        return self.status().get("state") != "running"

    def wait_stop(self, limit=20.0, poll=0.02, guest=None, since=None):
        """Run until the guest stops NEXT, and answer WHY - or None on a timeout.

            if m.wait_stop(10): ...          # a breakpoint hit (or a pause)

        Returns the state string, so a caller can tell a breakpoint from a
        machine somebody else paused.

        NEXT, and that is the fix rather than the wording. `m.run()` and this
        are two round trips, and between them the machine can still be sitting
        on the stop that was there before - so the poll saw `"breakpoint"` and
        returned AT ONCE, handing back the stop it was asked to wait past. The
        caller reads that as its breakpoint firing, which is a green test for a
        gesture that never happened. `since` is the mark to measure from and
        defaults to the last `run`/`go`/`advance`/`step` on this object, so
        every `run(); wait_stop()` pair in the tree gets the fix untouched; a
        machine this object has never resumed has no mark, and then any stop
        answers, as it always did.

        THE LIMIT IS GUEST TIME, converted at GUEST_BUDGET_RATIO.  This one
        matters more than it looks: `tests/dskwstage.py` reports *"dskw_write_x
        never returned - the machine is still running after 180s"*, and that
        180 was a HOST bound on a box whose load nobody recorded.  Read as
        guest seconds the same
        number says something about the machine instead, and says the same
        thing twice running.
        """
        import time
        # A `bp_trace` PUMP OWNS THE STOPS, so a wait for one inside a block
        # answers with whatever the pump was about to resume - a stop that
        # belongs to the trace and not to the caller, arriving almost at once
        # and meaning nothing. It is a wrong answer rather than a hang, which
        # is worse, so it is refused here and the block's own verbs are named.
        if getattr(self, "_pumping", 0) and since is None:
            raise MartyError(
                "wait_stop inside a bp_trace block: the pump is resuming every "
                "stop, so this would answer with one of ITS hits rather than "
                "with anything the caller asked for. Use `tr.wait(n, name)` to "
                "block until the trace has recorded a hit, or `tr.until(cond)` "
                "to stay in the block until the guest state says the work is "
                "done.")
        budget = (guest if guest is not None else limit * GUEST_BUDGET_RATIO)
        mark = self._go if since is None else since
        c0 = int(self.status().get("cycles", 0))
        stuck = None
        # The first look is usually answered BEFORE the batch that reaches the
        # stop has run (the server reads commands first), so a flat `poll`
        # charged every short run - a guest routine called from the harness -
        # 20 ms. Start at 1 ms and double up to `poll`.
        nap = min(poll, 0.001)
        while True:
            st = self.status()
            if self._newer(st, mark):
                return st.get("state")
            if (int(st.get("cycles", 0)) - c0) / GUEST_HZ > budget:
                return None
            # A STOPPED GUEST BURNS NO CYCLES, so the budget above cannot
            # expire on one: a wait for a stop past the one already there
            # would poll for ever. That is the failure this fix could have
            # introduced in place of the one it removes, so it is named where
            # it happens instead - `until()` refuses the same shape for the
            # same reason. The grace is host time on purpose: what is being
            # waited on here is another THREAD resuming the machine, which is
            # not measured in guest cycles because the guest is not running.
            if st.get("state", "running") != "running":
                stuck = time.time() if stuck is None else stuck
                if time.time() - stuck > max(10.0, limit):
                    raise MartyError(
                        "waited %.0fs for the guest to stop AGAIN, but it has "
                        "been sitting at the SAME stop (%r at %04X:%04X, %s) "
                        "the whole time and nothing is resuming it. A wait "
                        "measures from the last run/go/advance/step on this "
                        "object, so the stop that was already there does not "
                        "answer it - a missing `m.run()` looks exactly like "
                        "this." % (time.time() - stuck, st.get("state"),
                                   st.get("cs", 0), st.get("ip", 0), mark))
            else:
                stuck = None
            time.sleep(nap)
            nap = min(nap * 2, poll, WAIT_STOP_NAP)

    # --- input, through the REAL devices -------------------------------------
    #
    # No guest code is involved in either of these, which is the point: `key`
    # enters the emulator's keyboard buffer so the guest sees it through the
    # 8255 and int 09h, and `mouse` builds a real Microsoft 3-byte packet and
    # clocks it into the serial controller so the guest's own ISR decodes it.
    # A debug module poking [mouse_x] would skip the UART, the packet decoder
    # and SPEC.md 9.5's port contest - the code most likely to be wrong.

    # --- reproducibility: guest-time positioning (docs/plans/completed/SNAPSHOT-PLAN.md) -----

    def advance(self, frames=None, cycles=None, card=None):
        """Run a bounded amount of GUEST time and stop.

        USE THIS INSTEAD OF time.sleep FOR ANYTHING THAT MUST REPEAT. The
        emulator is bit-exact deterministic in guest time and runs at whatever
        multiple of real time the host manages, so a wall-clock wait lands at a
        different guest position every run - two instances given the same
        sleep(22) were measured 21.7 million cycles apart.

        `frames` is a question about ONE card and the two disagree on a
        two-card machine - 50Hz Hercules against 60Hz CGA - so `card` picks
        which one is counting. Absent, it is the primary, which is what it
        always was.
        """
        kw = {"cmd": "advance", "card": card}
        if frames is not None:
            kw["frames"] = frames
        if cycles is not None:
            kw["cycles"] = cycles
        st = self.cmd(**kw)
        self._go = self._mark(st)       # it ends STOPPED, and this reply is
        return st                       # how the caller was told: `go()`

    def input_log(self):
        """Every input this session delivered, with the guest cycle it landed
        at. Replaying these positions on a fresh machine reproduces the state
        exactly; replaying them by wall clock does not."""
        return list(self._log)

    def replay(self, log, settle=0):
        """Re-drive an input log on a fresh machine, positioning by CYCLES.

        The machine must start from the same image and be at a cycle count at
        or below the first entry's. `settle` frames are advanced at the end.
        """
        for e in log:
            here = self.status()["cycles"]
            if e["cycles"] > here:
                self.advance(cycles=e["cycles"] - here)
            if e["kind"] == "key":
                self.cmd(cmd="key", **e["args"])
            elif e["kind"] == "mouse":
                self.cmd(cmd="mouse", **e["args"])
            elif e["kind"] == "joy":
                self.cmd(cmd="joy", **e["args"])
        if settle:
            self.advance(frames=settle)
        return self.status()

    # --- fork snapshots (docs/plans/completed/SNAPSHOT-PLAN.md B) ----------------------------

    def snapshot(self):
        """Fork a holder process that freezes the machine exactly as it is.

        Returns {'id', 'pid', 'cycles'}. Nothing is serialized, so nothing can
        be left out - the holder is a copy-on-write image of the whole process.
        """
        return self.cmd(cmd="snapshot")

    def restore(self, snap_id, port):
        """Wake a holder onto `port` and return a Marty connected to it.

        THIS CONNECTION STAYS THE SNAPSHOT REGISTRY. The restored machine is a
        different process; keep this one to restore again. The holder re-forks
        itself first, so one snapshot can be restored any number of times.
        """
        r = self.cmd(cmd="restore", id=snap_id, port=port)
        for _ in range(1000):           # 10 ms, not 100: the holder binds
            try:                        # in about a millisecond
                return Marty("127.0.0.1:%d" % r["port"])
            except MartyError:
                import time as _t
                _t.sleep(0.01)
        raise MartyError("snapshot %d never came up on port %d" % (snap_id, port))

    def key(self, name, down=True, up=True):
        """One MartyKey by name: 'KeyA', 'Enter', 'Digit1', 'ArrowUp'."""
        return self.cmd(cmd="key", key=name, down=down, up=up)

    # The US layout's shifted characters, as (MartyKey name, needs shift).
    # MartyKey's vocabulary is the W3C KeyboardEvent.code set, so these are
    # the emulator's own names rather than a second table that has to agree
    # with an enum (debug_server.rs says why it takes names at all).
    _PUNCT = {
        ".": ("Period", 0), ",": ("Comma", 0), "/": ("Slash", 0),
        ";": ("Semicolon", 0), "'": ("Quote", 0), "[": ("BracketLeft", 0),
        "]": ("BracketRight", 0), "\\": ("Backslash", 0), "-": ("Minus", 0),
        "=": ("Equal", 0), "`": ("Backquote", 0),
        ":": ("Semicolon", 1), "?": ("Slash", 1), '"': ("Quote", 1),
        "<": ("Comma", 1), ">": ("Period", 1), "_": ("Minus", 1),
        "+": ("Equal", 1), "~": ("Backquote", 1), "{": ("BracketLeft", 1),
        "}": ("BracketRight", 1), "|": ("Backslash", 1),
        "!": ("Digit1", 1), "@": ("Digit2", 1), "#": ("Digit3", 1),
        "$": ("Digit4", 1), "%": ("Digit5", 1), "^": ("Digit6", 1),
        "&": ("Digit7", 1), "*": ("Digit8", 1), "(": ("Digit9", 1),
        ")": ("Digit0", 1),
    }

    def type_text(self, s):
        """ASCII through the keyboard, INCLUDING shifted characters.

        It was letters, digits, space and Enter, and the first thing that
        needed more was a URL: `no key mapping for ':'` ended a whole
        browser-fetch run before it had typed four characters. `:` and `/`
        are not exotic - they are what an address is made of - and an
        uppercase letter was quietly wrong rather than refused, since
        `Key` + ch.upper() with no shift held reaches the guest as lower case.

        SHIFT IS HELD ACROSS THE KEY and released after, because the debug
        server presses with `KeyboardModifiers::default()` - the modifier is a
        key that is down, exactly as it is on the real 8255, and not a flag on
        the press.
        """
        for ch in s:
            if ch == "\n":
                self.key("Enter")
            elif ch == "\t":
                self.key("Tab")
            elif ch == "\b":
                self.key("Backspace")   # ...and it was missing, which is not
                                        # exotic either: the first test to
                                        # DELETE something rather than type it
                                        # had nowhere to go
            elif ch == " ":
                self.key("Space")
            elif ch.isalpha() and ch.isascii():
                self._shifted("Key" + ch.upper(), ch.isupper())
            elif ch.isdigit():
                self.key("Digit" + ch)
            elif ch in self._PUNCT:
                name, sh = self._PUNCT[ch]
                self._shifted(name, sh)
            else:
                raise MartyError("no key mapping for %r" % ch)

    def ctrl(self, name):
        """One key with ControlLeft HELD across it - a control character.

        _shifted's shape and for its reason: the debug server presses with
        `KeyboardModifiers::default()`, so a modifier is a key that is DOWN
        exactly as it is on the real 8255, and not a flag on the press. There
        was no way to send one at all, and the first thing that wanted one was
        a terminal's escape key - which is Ctrl+] on every telnet client there
        has ever been.
        """
        self.key("ControlLeft", down=True, up=False)
        try:
            self.key(name)
        finally:
            self.key("ControlLeft", down=False, up=True)     # ...ALWAYS: a
                                                             # stuck modifier
                                                             # is a guest
                                                             # nobody can get
                                                             # back
    def alt(self, name, hold=0.0):
        """One key with AltLeft HELD across it.

        `ctrl`'s shape and for its reason: the debug server presses with
        `KeyboardModifiers::default()`, so a modifier is a key that is DOWN
        exactly as it is on the real 8255, and not a flag on the press.

        THE GUEST MAY SEE NOTHING THROUGH int 16h, and that is not this
        method's failure - a period XT ROM has no entry for Alt+Enter at all
        (SPEC.md 9.7.1) and enqueues nothing. What always reaches the guest is
        the SCANCODES, which is what the kernel's key-state map reads.

        `hold` is idle-box SECONDS THE KEY STAYS DOWN, spent as GUEST time
        (`pace`), and it is not padding: a guest
        that reads this combination off the key-state map is asking "are both
        down" on a POLL (SPEC.md 9.7), so a press and release inside one of
        its poll intervals is invisible to it - correctly, because no finger
        can produce one. The default 0.0 is the bare press an EDGE consumer
        wants; pass a human keystroke, 0.08-0.15s, for a level one.
        """
        self.key("AltLeft", down=True, up=False)
        try:
            if not hold:
                self.key(name)
            else:
                self.key(name, down=True, up=False)
                pace(self, hold)        # GUEST time: the poll it has to span
                self.key(name, down=False, up=True)
        finally:
            self.key("AltLeft", down=False, up=True)     # ...ALWAYS: a stuck
                                                         # modifier is a guest
                                                         # nobody can get back

    def _shifted(self, name, shift):
        """One key, optionally with ShiftLeft held down across it."""
        if not shift:
            return self.key(name)
        self.key("ShiftLeft", down=True, up=False)
        try:
            self.key(name)
        finally:
            self.key("ShiftLeft", down=False, up=True)  # ...ALWAYS: a stuck
                                                        # modifier is a guest
                                                        # nobody can get back

    def mouse(self, dx=0, dy=0, l=False, r=False):
        """One packet. dx/dy are RELATIVE and clamped to a signed byte.

        THE TRANSPORT, NOT A DRIVER - the socket verb, the same layer as
        `key`. Two drivers sit on top of it and this class is neither:

          * tools/os88mouse.py  - ABSOLUTE. Reads the kernel's published
            pointer and proves arrival. **What a test wants.**
          * tools/os88mouserel.py - RELATIVE. Dead reckoning, frame pacing,
            proven button edges. For when the MOUSE is what is under test, for
            a bit-exact replay, and for motion with no destination.

        Calling this directly is right for packet-level work and wrong for
        "click the thing at (x, y)": a packet carries a signed byte, the
        1200-baud UART drops one sent while the previous is in flight, and
        the kernel clamps at the screen edge - so an aimed sequence built out
        of bare packets misses silently and is reported as a broken feature
        twenty steps later.
        """
        rr = self.cmd(cmd="mouse", dx=dx, dy=dy, l=l, r=r)
        self._log.append({"cycles": rr.get("cycles", 0), "kind": "mouse",
                          "args": {"dx": dx, "dy": dy, "l": l, "r": r}})
        return rr

    def wheel(self, notches, l=False, r=False, gap=0.12):
        """Turn the WHEEL `notches`, positive TOWARD THE USER (SPEC.md 10.4).

        Needs MartyPC with patch 15 (tools/martypc/patches): each request is
        ONE Microsoft IntelliMouse packet, four bytes, its fourth byte's low
        nibble the wheel - so a turn is split into packets of at most 7, each
        followed by `gap` GUEST seconds, because a packet sent while the
        last is still on the 1200-baud line is dropped (os88mouse.py's GAP).
        l/r are the buttons HELD through it, so a turn is never a click.
        """
        left = int(notches)
        while left:
            n = max(-7, min(7, left))
            rr = self.cmd(cmd="mouse", dx=0, dy=0, l=l, r=r, wz=n)
            self._log.append({"cycles": rr.get("cycles", 0), "kind": "wheel",
                              "args": {"wz": n, "l": l, "r": r}})
            left -= n
            pace(self, gap)

    def joy(self, a=None, b=None, ohms_a=None, ohms_b=None, buttons=None):
        """Set the IBM GAME PORT (201h) and return its state. THE INSTRUMENT
        for SPEC.md 137's joystick driver: QEMU has no game port at all.

        Needs a machine with one - `os8088_5150_cga_gla_joy` or
        `os8088_xt_vga_joy` (`machine(...)`); on any other the debug server
        answers an error naming that. Every argument is optional and takes
        effect AT ONCE, in guest time, so `m.joy()` alone is the read-back.

          a, b       (x, y) of stick A / stick B, each -1.0 .. 1.0. x: -1
                     left, +1 right; y: -1 down, +1 up. LEFT and UP are the
                     LOW resistances, the FAST one-shots - their axis bit,
                     1 from the `out 201h`, FALLS to 0 soonest. None leaves
                     an axis alone: a=(0.5, None) moves only X.
          ohms_a/_b  (x, y) as a RAW resistance in ohms, 0 .. 100000, for a
                     calibration test that wants an exact time; wins over
                     a/b for the axis it names. 0 ohm = the fastest axis.
          buttons    4-bit mask, bit 0 = button 1 (stick A) ... bit 3 =
                     button 4 (stick B's second). A pressed button reads 0 on
                     201h bits 4-7, as on the card. (The machine config's
                     controller layout picks MartyPC's own GUI and gates
                     none of this: "one stick, four buttons" is stick A and
                     mask 0xF.)

        Returns a dict: a, b (the same units), ohms_a/ohms_b,
        charge_us_a/charge_us_b ([x, y] - the time from `out 201h` to that
        axis bit FALLING to 0: MartyPC's 25.2us + 0.011us/ohm, so 25.2us at 0
        ohm and 1,125us at 100K), buttons (mask), port (what `in al,201h`
        would give right now, with no side effect) and layout.

            m.joy(a=(-1, 0), buttons=0b0001)     # hard left, fire
            m.outb(0x201, 0)                     # start the one-shots
            m.joy()["charge_us_a"]               # when X should fall

        Reading 201h with `m.inb(0x201)` does NOT retrigger the one-shots, and
        the paused machine's clock does not run: to time an axis, `outb`, then
        `advance(cycles=N)` and `inb`; or let the guest's own code do it.
        """
        kw = {"cmd": "joy"}
        for k, v in (("a", a), ("b", b), ("ohms_a", ohms_a), ("ohms_b", ohms_b)):
            if v is not None:
                kw[k] = list(v)
        if buttons is not None:
            kw["buttons"] = int(buttons)
        rr = self.cmd(**kw)
        if len(kw) > 1:
            self._log.append({"cycles": self.status()["cycles"], "kind": "joy",
                              "args": {k: v for k, v in kw.items() if k != "cmd"}})
        return rr

    def history(self):
        return self.cmd(cmd="history")["history"]

    # --- floppies ------------------------------------------------------------

    def disks(self):
        """Every floppy drive: what is in it, and where it was mounted from.

        Each row: drive, present, writes, path, and cylinders/heads/format
        when a disk is in.

        `writes` IS NOT A DIRTY FLAG, however much it looks like one. It is
        fluxfox's `write_ct`, which is set to 1 at mount (so it never reads 0)
        and is never advanced for a raw sector image - the one call that would
        do it is commented out upstream. Measured: it read 1 through a Control
        Panel close that wrote three sectors. To ask whether the guest has
        written, flush and compare the bytes: `os88flush.Flush(marty=m).dirty()`.
        """
        return self.cmd(cmd="disks")["drives"]

    def flush(self, drive=0, path=None, fmt="raw"):
        """Write a drive's live image out to a file on the host.

        This is the eframe frontend's Save Floppy As, reached from the socket
        - and it is the only way the bytes ever leave: nothing in
        martypc_headless or marty_core writes an image back, so every sector
        os8088 writes lives and dies in RAM. Without it a scripted session can
        make the OS save a document and then has to ask the OS itself whether
        it worked, which cannot catch the bug where the writer and the reader
        agree on the same wrong thing.

        `path` defaults to the file the drive was mounted from, which under
        `launch()` is the session's private copy in the run tree - so a bare
        `m.flush(0)` persists the session's disk where the next tool will look
        for it. `fmt` is raw / imd / psi / pri / mfm / hfe / 86f; raw is the
        flat sector image every other tool here reads.

        PAUSE FIRST, and `os88flush.flush()` does. A flush is a read of the
        image at the instant it is asked for, so one taken in the middle of a
        multi-sector commit captures a volume that really is inconsistent -
        which afterwards reads as a corrupt disk rather than a mistimed grab.
        """
        return self.cmd(cmd="flush", drive=drive, path=path, format=fmt)

    def mount(self, drive, path):
        """Swap the floppy in `drive` for the image at `path`, while it runs.

        The guest is not told: an XT drive has no change line, so os8088
        notices a swap only once the motor has stopped (SPEC.md 18.9.1, 2.03
        seconds) - give it that long, in GUEST time, before answering a
        prompt that asked for the disk. `path` is used in place, so pass a
        copy of anything you want to keep: the guest's writes land in RAM and
        `flush` writes them back to it.
        """
        return self.cmd(cmd="mount", drive=drive, path=path)

    def quit(self):
        return self.cmd(cmd="quit")


def _png(path, w, h, raw, colour_type):
    import struct, zlib

    def chunk(tag, data):
        c = tag + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c))

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, colour_type, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        f.write(chunk(b"IEND", b""))


# =============================================================================
# LAUNCHING ONE - AND LAUNCHING SEVERAL. Every scripted session needs a fresh
# emulator, and until this existed every one of them hand-rolled the same
# twenty lines - which is where essentially all of this harness's lost time
# has gone. The failures do not announce themselves, so each one is gated
# here, once, with a sentence saying which it was.
#
# INSTANCES ARE ISOLATED BY CONSTRUCTION NOW, and that is the change to
# understand before reading anything below. It used to be one emulator per
# box: `launch()` killed EVERY martypc_headless before starting its own -
# right for a survivor holding the fixed port, and fatal for two people, two
# terminals or two agents in one checkout, each new launch killing the other's
# running machine. The victim saw BrokenPipeError from a socket to a process
# that no longer existed, and every symptom pointed at the emulator or the
# guest while the cause was somewhere else entirely.
#
# Three things were shared and now are not:
#
#   * THE PORT. `MARTYPC_DEBUG_ADDR=127.0.0.1:0` has the OS pick a free one
#     under the bind and `MARTYPC_DEBUG_PORTFILE=` publishes what it picked.
#     That ordering is the point: picking a quiet port from the client and
#     then launching is a RACE - the probe lets go of the port before the
#     emulator binds it, so two launchers a millisecond apart pick the same
#     one and the second dies. Nothing here probes for a port any more.
#   * THE RUN TREE. MartyPC resolves everything relative to its working
#     directory, and the staged tree held one `media/floppies/run0.img` per
#     DRIVE - so two sessions booting different images wrote over each other's
#     disk. Each instance now gets its own directory under `build/martypc/inst/`
#     with the read-only parts symlinked (the binary, `configs/`, the ROMs)
#     and everything writable real and private: floppies, hard disks, the log.
#   * THE PROCESS TABLE. Nothing sweeps by pattern any more. `launch()` reaps
#     ORPHANS - an emulator whose owning script is gone - and leaves every
#     live, owned instance alone. `kill_all()` is still here for "clear this
#     box", and it is never automatic.
#
# What has NOT changed, and cannot:
#
#   * THE SERVER TAKES ONE CLIENT. A second connection to the SAME instance is
#     now refused in words rather than left hanging in the accept backlog
#     (debug_server.rs), but it is still refused - so a script that wants both
#     the mouse driver and the framebuffer shares one Marty, and a script that
#     wants two machines launches two.
#   * EVERY INSTANCE COSTS A CORE. MartyPC runs the guest as fast as it can,
#     so N instances on an N-core box is the ceiling. Past it, GUEST CYCLE
#     COUNTS STAY EXACT - they are counted, not timed - and everything
#     measured in host seconds does not: `settle`, `until`, a row's timeout.
#     `launch()` says so once when the count goes over.
#
# The remaining traps are the ones a fixed port never caused:
#
#   * `pkill -f martypc_headless` IS NOT RELIABLE HERE, and is now also wrong:
#     the pattern matches the calling shell's own command line, so it can kill
#     the caller instead of the target - and it kills every OTHER session's
#     emulator besides. `pgrep -f <pattern>` self-matches for the same reason,
#     so the obvious `until ! pgrep -f foo; do sleep; done` never finishes.
#     Everything here kills by PID, read out of /proc, and only its own.
#   * A SURVIVOR IS NOW VISIBLE RATHER THAN INVISIBLE. `os88marty.py instances`
#     lists what is running, whose it is and whether the owner still exists;
#     `reap` clears the orphans. Before this the only evidence was a `ps` that
#     looked identical whether or not you were about to destroy someone's run.
# =============================================================================


def _pid_cmdline(pid):
    """One process's command line, or None. Linux reads /proc; Darwin `ps`.

    THIS IS NOT PORTABLE AND DARWIN HAS NO /proc. The harness ran on Linux
    only until a macOS box tried it and every marty row died in launch() with
    FileNotFoundError('/proc') before starting anything - which reads as the
    emulator being broken rather than as the process lister being Linux-only,
    and macOS is a supported dev platform here (tools/setup-macos.sh).
    """
    if os.path.isdir("/proc"):
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as f:
                return f.read().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            return None
    import subprocess
    try:
        ps = subprocess.run(["ps", "-o", "args=", "-p", str(pid)],
                            capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    line = ps.stdout.strip()
    return line or None


def _keep_pid(cmd):
    """Does this command line belong to the EMULATOR, not to a shell or a
    client that merely names it? The one rule both platforms below share."""
    if "martypc_headless" not in cmd:
        return False
    if "pgrep" in cmd or "pkill" in cmd:
        return False
    parts = cmd.split()
    return bool(parts) and parts[0].endswith("martypc_headless")


def _marty_pids():
    """Every running martypc_headless, by PID, without pgrep's self-match.

    TWO READERS, for _pid_cmdline's reason. Both apply the same `_keep_pid`
    rule, so BOTH kill by PID rather than by pattern - which is the discipline
    the banner above insists on and the whole reason this exists instead of a
    pkill.
    """
    import subprocess
    out = []
    if os.path.isdir("/proc"):
        for ent in os.listdir("/proc"):
            if not ent.isdigit():
                continue
            cmd = _pid_cmdline(int(ent))
            if cmd is not None and _keep_pid(cmd):
                out.append(int(ent))
        return out

    # Darwin (and any other /proc-less unix): `ps` is the only process table.
    # -A every process, -o with trailing `=` to suppress the headers, so each
    # line is "<pid> <argv joined>" and nothing has to be parsed around a
    # column title that localises.
    try:
        ps = subprocess.run(["ps", "-Ao", "pid=,args="],
                            capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return out
    for line in ps.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        pid, _, cmd = line.partition(" ")
        if not pid.isdigit():
            continue
        if _keep_pid(cmd.strip()):
            out.append(int(pid))
    return out


def _proc_start(pid):
    """When this PID started, as an opaque comparable token, or None.

    PIDS ARE REUSED, AND FAST. `pid_max` was 32768 on the container this bug
    was found in, so a session that launches emulators steadily wraps the
    counter in minutes - and it did: a finished row's record and a live
    instance both named pid 1666. `reap()` read the stale record, asked "is
    1666 a live martypc_headless" - it was, it was somebody ELSE's - decided
    it was an orphan and killed it. Silently: no log line, no panic, nothing
    but a socket that closed. That is precisely the failure this whole layer
    exists to remove, reintroduced one level down, and a PID alone cannot
    tell the two apart.

    (pid, start time) can. On Linux it is field 22 of /proc/<pid>/stat, in
    ticks since boot - parsed after the LAST ')' because field 2 is the comm
    and may contain both spaces and parentheses. On Darwin, `ps -o lstart=`
    is a second-resolution date, which is coarse but is a second the reused
    PID would have to land in exactly.
    """
    if not isinstance(pid, int) or pid <= 0:
        return None
    if os.path.isdir("/proc"):
        try:
            with open("/proc/%d/stat" % pid) as f:
                text = f.read()
            rest = text[text.rindex(")") + 2:].split()
            return rest[19]                 # field 22, counting from field 3
        except (OSError, ValueError, IndexError):
            return None
    import subprocess
    try:
        ps = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)],
                            capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return ps.stdout.strip() or None


def _pid_alive(pid):
    """Is this PID a live process? Signal 0, which asks and does nothing."""
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True                     # somebody else's, and alive
    except OSError:
        return False
    return True


def _is_marty(pid, start=None):
    """Is this PID a live EMULATOR - and, if `start` is given, THE SAME ONE?

    Two questions, and the second is the one that matters before a signal.
    Without `start` this answers "some martypc_headless has this PID", which
    is enough to say a machine is running and NOT enough to kill it: the
    emulator holding a recycled PID is somebody else's, and it is still an
    emulator, so the cheap test passes and the kill lands on live work. See
    `_proc_start`.
    """
    if not _pid_alive(pid):
        return False
    cmd = _pid_cmdline(pid)
    if cmd is None or not _keep_pid(cmd):
        return False
    return start is None or _proc_start(pid) == start


def _port_free(host, port, tries=60, gap=0.5):
    """True once nothing answers on the port.

    Only the EXPLICIT-address path uses this. The default path asks the OS for
    a port under the bind, which cannot race; a probe like this one can, and
    the comment in the banner says how.
    """
    import time
    for _ in range(tries):
        s = socket.socket()
        s.settimeout(0.3)
        try:
            s.connect((host, port))
            s.close()
            time.sleep(gap)
        except OSError:
            s.close()
            return True
    return False


# --- where the instances live ------------------------------------------------

def marty_root():
    """build/martypc - the staged tree, the instances and the logs."""
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(os.path.dirname(here), "build", "martypc")


def base_run_dir():
    """The tree `tools/martypc/build.sh` stages: binary, configs, ROMs.

    READ IT, NEVER RUN IN IT. An instance runs in a private directory that
    symlinks these; running in the shared one is what made two sessions
    overwrite each other's floppy.
    """
    return os.path.join(marty_root(), "run")


def _inst_root():
    return os.path.join(marty_root(), "inst")


_seq = [0]                      # a process-local counter for _tag()


def _tag(label):
    """A directory name unique across processes AND within one.

    The pid separates processes and the counter separates launches inside one:
    a timestamp alone does not, because two launches in the same millisecond
    would share a directory, and `makedirs(exist_ok=True)` would let them -
    silently, which is the exact class of failure this whole layer removes.

    **AND A NAME NEVER RECURS**, which pid-label-seq alone did not promise:
    a PID wraps in minutes on a busy box, so the same name comes round again.
    `launch` refuses a directory that EXISTS, and that was not enough - a
    `reap()` acts on the snapshot `instances()` took when it started, so when
    another reaper had already pruned an ended record's tree, the name was
    free, a new launch built its tree there, and the first reaper then got to
    that record in its snapshot and `rmtree`d the NEW instance: an emulator
    that "exited at once", its log saying `./media/hdds` does not exist
    (bootsmoke, in a scoped soak beside four other rows). Six random hex
    digits make a stale record and a live instance different directories, so
    a snapshot can be as old as it likes.
    """
    _seq[0] += 1
    return "%d-%s-%d-%s" % (os.getpid(),
                            re.sub(r"[^A-Za-z0-9_.-]", "_", label)[:24],
                            _seq[0], os.urandom(3).hex())


# How long an ENDED instance's directory is kept, in minutes. It is a few KB
# and a log, and the log is the only account of a run that has already
# finished - so it outlives the run by default and is pruned by the next
# `reap()` after this. 0 deletes on close.
KEEP_MINUTES = float(os.environ.get("OS88_MARTY_KEEP_MIN", "60"))


def instances(include_ended=False):
    """Every emulator this harness has started, with who owns it.

    One dict per instance: `port`, `pid`, `machine`, `image`, `apps`, `dir`,
    `log`, `label`, `owner_pid`, `started`, and the two questions worth asking
    of a record on disk - `alive` (the EMULATOR is a live martypc_headless,
    checked against its command line so a recycled PID cannot pass) and
    `owner_alive` (the script that started it still exists).

    An instance that is alive with a dead owner is an ORPHAN: nobody is going
    to close it, and it is what `reap()` clears.
    """
    out = []
    root = _inst_root()
    if not os.path.isdir(root):
        return out
    for name in sorted(os.listdir(root)):
        rec = os.path.join(root, name, "instance.json")
        try:
            with open(rec) as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        d["dir"] = os.path.join(root, name)
        # `pid_start` pins the record to one PROCESS rather than one number.
        # A record without it was written by an older build; it is reported
        # live on the PID alone and, deliberately, can never be killed - see
        # `_killable`.
        d["alive"] = _is_marty(d.get("pid", -1), d.get("pid_start"))
        d["owner_alive"] = _pid_alive(d.get("owner_pid", -1))
        if d.get("ended") and not include_ended and not d["alive"]:
            continue
        out.append(d)
    return out


def _killable(d):
    """May this record's process be SIGNALLED? Three things must hold.

    It is one function rather than a condition at each call site because
    every one of them is a chance to kill somebody else's work, and the
    consequence is silent - the victim sees a socket close, and nothing
    anywhere says why.

      * the record must carry `pid_start`, so the process can be identified
        rather than merely numbered. Without it, no;
      * that PID must currently be a martypc_headless STARTED AT THAT TIME;
      * and the record must not already be retired. An `ended` record has
        had its say; if its PID is live now it belongs to somebody else.
    """
    return (not d.get("ended")
            and bool(d.get("pid_start"))
            and _is_marty(d.get("pid", -1), d.get("pid_start")))


def _kill_wait(pid, start, secs=10.0):
    """SIGKILL one emulator and return once it is GONE, not once it is told.

    A signal is asynchronous: `os.kill` returns the moment the kernel has
    queued it, and a process with a framebuffer, a VHD mapping and a
    listening socket takes measurable time to finish dying - longer on a
    loaded box. Returning early is how `reap()` came to report "killed 1"
    while the emulator was still in /proc and still holding its port, which
    `tests/martyconc.py` caught with four other emulators running. So this
    polls `_is_marty(pid, start)` - the same identity test the kill was gated
    on, so a PID recycled in the meantime reads as gone rather than as a
    survivor - under a deadline. A zombie reads as gone (its cmdline is
    empty), which is right: it holds no socket and nothing of ours reaps it.

    Returns True once it is gone, False if it outlived the deadline, and None
    if the signal was never delivered (it had already exited). HOST
    time, necessarily: this is waiting on the host's process table, and
    there is no guest in it.
    """
    import time
    try:
        os.kill(pid, 9)
    except OSError:
        return None                     # not delivered: it was already gone
    end = time.monotonic() + secs
    while _is_marty(pid, start):
        if time.monotonic() >= end:
            return False
        time.sleep(0.02)
    return True


def _write_record(d):
    """Publish an instance's record. **A VANISHED DIRECTORY IS NOT AN ERROR.**

    Every `launch` reaps first, so on a busy box several reaps run at once
    over ONE registry: A lists it, B drops a finished instance's tree, and A
    then writes a record into a directory that is no longer there. Uncaught,
    that is a FileNotFoundError out of the middle of `launch` - which reads
    as the row you were starting being broken, and names a directory
    belonging to some other row. Measured at a lane of three: 2 runs in 24.

    Retiring the same instance twice is not a conflict - both writers are
    saying the same thing about a machine that has stopped - so the loser
    simply has nothing to write to, and says so by returning False. A caller
    that is REGISTERING an instance made the directory itself a moment ago,
    and for it this cannot fire.
    """
    path = os.path.join(d["dir"], "instance.json")
    tmp = path + ".tmp"
    body = dict(d)
    body.pop("dir", None)
    body.pop("alive", None)
    body.pop("owner_alive", None)
    try:
        with open(tmp, "w") as f:
            json.dump(body, f, indent=1, sort_keys=True)
        os.replace(tmp, path)
    except OSError as e:
        if e.errno != errno.ENOENT:
            raise
        return False                    # somebody else retired it first
    return True


def _drop_instance(d, heavy_only=False):
    """Remove an instance's tree, or just the bytes that are big.

    `heavy_only` is what `close()` does: the media is private and can be
    hundreds of megabytes, and the log is three kilobytes and is the only
    account of a run that has already finished. So the disks go at once and
    the record and the log stay until `reap()` prunes them.
    """
    import shutil
    # A LEDGER OF EVERY DROP, one line each, beside the records. A launch
    # once died because its own `media/hdds` was gone before MartyPC read it
    # (1942front, at the start of a scoped soak - once in 132 instances, and
    # not reproduced since), and nothing could say WHO had removed it. The
    # next time it happens this names the process, the record and the reason.
    try:
        import traceback
        why = "<".join(f.name for f in traceback.extract_stack(limit=4)[-2::-1])
        led = os.path.join(_inst_root(), "drops.log")
        big = os.path.exists(led) and os.path.getsize(led) > (1 << 20)
        with open(led, "w" if big else "a") as f:       # a MB, then restart
            f.write("%.3f pid %d %s drop %s run_dir %s heavy=%d ended=%s\n"
                    % (time.time(), os.getpid(), why,
                       os.path.basename(d.get("dir", "?")),
                       d.get("run_dir"), int(bool(heavy_only)),
                       d.get("ended_reason") or d.get("ended")))
    except OSError:
        pass
    # PRIVATE ONLY. A caller that staged its own run tree keeps it - the
    # record is ours to retire and the directory is not, and a registry that
    # deleted somebody's staging tree would be a worse bug than the one this
    # replaced.
    if d.get("private", True):
        media = os.path.join(d.get("run_dir") or d["dir"], "media")
        for sub in ("floppies", "hdds"):
            p = os.path.join(media, sub)
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p, ignore_errors=True)
    if not heavy_only:
        shutil.rmtree(d["dir"], ignore_errors=True)


def reap(kill_orphans=True, verbose=False):
    """Clean up after sessions that DIED - and after nothing else.

    Four cases, and only one of them signals anything:

      * ENDED, and older than KEEP_MINUTES -> the tree goes. The log has
        outlived its run by an hour, which is the window in which anyone was
        going to read it.
      * the emulator is GONE but the record says it was running -> the owning
        script died between starting it and closing it. The record goes; the
        log stays for KEEP_MINUTES, because that is the case somebody wants to
        read.
      * the emulator is ALIVE and its owner is ALIVE -> LEFT ALONE. This is
        the case the old sweep got wrong, and getting it wrong is what
        destroyed other people's runs.
      * the emulator is ALIVE and its OWNER IS GONE -> an ORPHAN. Nobody is
        going to close it, so it is killed - by PID, never by pattern, and
        only through `_killable`, which asks WHICH PROCESS that PID is. A
        record that cannot answer is left entirely alone, record and process
        both: retiring one whose process may still be running is how a live
        instance becomes invisible, and `kill-all --yes` is the way out.

    A DETACHED instance (`launch(detach=True)`, `os88marty.py launch`) has no
    owner ON PURPOSE and is never killed here - it is a bench somebody left
    running, and the difference between that and an orphan is the whole reason
    the flag exists. `os88marty.py kill <port>` ends one.

    Returns (killed, removed).
    """
    import time
    killed = removed = 0
    now = time.time()
    for d in instances(include_ended=True):
        age_min = (now - d.get("started", now)) / 60.0
        if d["alive"] and (d["owner_alive"] or d.get("detached")):
            continue
        if d["alive"] and not d["owner_alive"]:
            if not kill_orphans:
                continue
            if not _killable(d):
                # Cannot prove which process this PID is - a record from
                # before `pid_start`, or one already retired whose number has
                # been handed to somebody else. Say so and change NOTHING.
                if verbose:
                    print("reap: left pid %s on port %s alone - the record "
                          "cannot identify the process, and a PID is not an "
                          "identity (`kill-all --yes` is the hammer)"
                          % (d.get("pid"), d.get("port")))
                continue
            gone = _kill_wait(d["pid"], d.get("pid_start"))
            if gone is not None:
                killed += 1
            if verbose and gone is not None:
                print("reap: killed orphan pid %d on port %s (owner %s "
                      "is gone)%s" % (d["pid"], d.get("port"),
                                      d.get("owner_pid"),
                                      "" if gone else " - STILL EXITING"))
            d["ended"] = True
            d["ended_reason"] = "reaped: the owning script was gone"
            _write_record(d)
            _drop_instance(d, heavy_only=True)
            continue
        # Not alive. Keep the log for a while, then take the tree.
        if age_min >= KEEP_MINUTES:
            _drop_instance(d)
            removed += 1
            if verbose:
                print("reap: removed %s (ended %.0f min ago)"
                      % (os.path.basename(d["dir"]), age_min))
        elif not d.get("ended"):
            d["ended"] = True
            d["ended_reason"] = "the owning script died before close()"
            _write_record(d)
            _drop_instance(d, heavy_only=True)
    return killed, removed


def kill_one(which):
    """End ONE instance, named by its port or its label. The safe hammer.

    `kill_all()` is the unsafe one and always was; this is what a person with
    a bench they have finished with actually wants, and what makes `detach`
    usable - a detached instance has no owner, so nothing else will ever end
    it.
    """
    rows = [d for d in instances() if d["alive"] and (
        str(d.get("port")) == str(which) or d.get("label") == which)]
    if not rows:
        raise MartyError(
            "no running instance on port or label %r. `os88marty.py "
            "instances` lists them." % (which,))
    n = 0
    for d in rows:
        if _killable(d):                 # never a recycled PID: _proc_start
            if _kill_wait(d["pid"], d.get("pid_start")) is not None:
                n += 1
        d["ended"] = True
        d["ended_reason"] = "killed by hand"
        _write_record(d)
        _drop_instance(d, heavy_only=KEEP_MINUTES > 0)
    return n


def kill_all(verbose=True):
    """Kill EVERY martypc_headless on this box. Never automatic.

    This is the old `launch()` sweep, kept as a deliberate act and nothing
    else: it is right for "clear this machine before I start" and it destroys
    every other session's run, which is exactly the damage the instance layer
    exists to stop. `reap()` is what you want nine times in ten.
    """
    n = 0
    for pid in _marty_pids():
        try:
            os.kill(pid, 9)
            n += 1
            if verbose:
                print("killed martypc_headless pid %d" % pid)
        except OSError:
            pass
    for d in instances(include_ended=True):
        _drop_instance(d)
    return n


def _cpu_count():
    """How many cores this process may actually keep busy.

    THREE ANSWERS, narrowest wins, because each of the wider ones is wrong on
    a machine somebody actually runs this on. `os.cpu_count()` is the hardware;
    `sched_getaffinity` is what this process is pinned to; and a container with
    a CFS QUOTA has neither - it may see and be pinned to every core and still
    be throttled to two cores' worth of time, which is the normal shape of a
    CI runner and of the container an agent works in. A quota read as four
    cores when it is two puts the warning below in the wrong place, which is
    the same as not having it.
    """
    n = os.cpu_count() or 1
    try:
        n = min(n, len(os.sched_getaffinity(0)))
    except AttributeError:
        pass                                    # not Linux; affinity is moot
    for path, period in (("/sys/fs/cgroup/cpu.max", None),
                         ("/sys/fs/cgroup/cpu/cpu.cfs_quota_us",
                          "/sys/fs/cgroup/cpu/cpu.cfs_period_us")):
        try:
            with open(path) as f:
                text = f.read().split()
            if period is None:                  # cgroup v2: "<quota> <period>"
                quota, per = text[0], text[1]
            else:                               # v1: two files
                quota = text[0]
                with open(period) as f:
                    per = f.read().strip()
            if quota in ("max", "-1"):
                continue                        # no quota on this rung
            q = max(1, int(round(float(quota) / float(per))))
            return min(n, q)
        except (OSError, ValueError, IndexError):
            continue
    return n


def _warn_oversubscribed(about_to_start):
    """One line when the box is about to run more emulators than it has cores.

    NOT an error, and there is no hard cap anywhere in this file. Refusing
    here would be a new way to lose work, which is the thing this whole layer
    is for - and the honest statement is narrower than "too many": MartyPC
    COUNTS guest cycles rather than timing them, so every cycle figure, every
    `disk()` count and every pixel comparison is unchanged by contention. What
    changes is anything measured in HOST seconds - a `settle` that gives up,
    an `until` limit, a suite row's timeout - and a run that would have passed
    can fail on the clock alone.

    THE CORE COUNT IS THE CEILING, AND IT IS MEASURED. On a four-core box,
    aggregate guest speed against a real 4.77 MHz 8088: 3.4x at one instance,
    13.1x at four, 13.9x at six, 13.4x at eight. It is FLAT past the core
    count - the ninth instance does not make the machine do more work, it
    makes every other instance slower - so the warning is not caution, it is
    "you are paying and not being paid". Nothing else binds first: an instance
    is ~50-100 MB of RSS and ~1 MB of disk (the VHD is reflinked), so a box
    runs out of cores long before either.

    What it does NOT mean is that a run past the ceiling is broken. At eight
    on four cores each guest still runs at 1.66x real time - faster than the
    hardware it emulates - so what is lost is wall-clock and the slack in
    whatever is counting it.
    """
    cap = int(os.environ.get("OS88_MARTY_MAX", "0")) or _cpu_count()
    live = len([d for d in instances() if d["alive"]
                and d.get("label") != "bootcache"])  # paused cache holders
                                                    # (os88bootcache) run nothing
    if live + about_to_start > cap:
        sys.stderr.write(
            "os88marty: starting emulator %d on a %d-core box. Aggregate "
            "guest speed is FLAT past the core count (measured), so this one "
            "does not add throughput - it slows the other %d. Guest CYCLE "
            "counts stay exact either way, being counted rather than timed; "
            "host wall-clock does not, so `settle`, `until` and row timeouts "
            "have less slack. OS88_MARTY_MAX overrides this note.\n"
            % (live + about_to_start, cap, live))


# --- WHICH MACHINE, and the IBM ROM question ---------------------------------
#
# Five machine configs in `tools/martypc/configs/os8088_machines.toml` ask for
# `rom_set = "ibm5150_82_v4"`.  That ROM is IBM's, has never been licensed for
# redistribution, and CANNOT be in this tree (CONTRIBUTING.md 6) - so on any
# box without a private copy those machines DO NOT WORK AS NAMED.
#
# THE HAZARD WAS THAT NOTHING SAID SO: the MartyPC of the day resolved a
# machine naming an absent IBM romset to glabios_pc without a word (the
# pinned build now exits with `ROM set ibm5150_82_v4 not found`, so a bare
# `launch()` of one fails loudly instead).  Nine rows name a
# non-GLaBIOS machine, four of them registered, and not one had ever run on
# the ROM it asked for.  A row that quietly
# gets a different machine than it named is worth less than a row that skips.
#
# THE POLICY, and it is deliberately the strict direction: NAMING THE IBM
# MACHINE REQUIRES A REASON, and "it is the machine I was using" is not one.
# We own the machine set - a twin differing only in `rom_set` is four lines of
# TOML - so the default is the twin and the burden is on the exception.
# What actually earns the calibration machine is narrow and already written
# into the config beside `os8088_5150_cga_gla`: a DISK or BOOT number, a
# PERFORMANCE.md figure meant to be compared against the field 5150, and
# anything resting on the CGA mode set.  What does NOT earn it is a routine
# called through the debugger over memory the test zeroed itself, which is
# what most of the rows naming one actually do.
#
# `machine()` resolves the name and `assert_rom()` ends the silence: a row
# that means the IBM ROM says so and FAILS if it did not get one.

IBM_ROM_PATH = os.path.join("tools", "martypc", "roms",
                            "BIOS_IBM5150_27OCT82_1501476_U33.BIN")

# The IBM-romset machines that HAVE a GLaBIOS twin, and which one.  Eleven
# machines carry `rom_set = "ibm5150_82_v4"`; these four are the ones a row
# has ever named, and each twin differs from its IBM original in that one
# line and nothing else.
#
# The other seven have no twin and none is invented here.  Writing four lines
# of TOML is cheap, but a machine nothing boots is a machine nothing checks,
# and this file already has eleven configs whose ROM has never been present in
# CI.  `tests/unit/t_machines.py` is the gate instead: it fails when a row
# names an IBM machine WITHOUT a twin, so the twin gets written the day
# something needs it and not before.
IBM_TWIN = {
    "os8088_5150_cga":  "os8088_5150_cga_gla",
    "os8088_5150_herc": "os8088_5150_herc_gla",
    "os8088_5150_herc_sb": "os8088_5150_herc_sb_gla",
    "os8088_5150_both": "os8088_5150_both_gla",
    "os8088_5150_sb":   "os8088_5150_sb_gla",
    # ...and the two HARD-DISK machines, which were missing. `tests/dosram.py`
    # and `tests/kdnoprog.py` name `os8088_5150_cga_hdd`, so both rows exited
    # at once on `ROM set ibm5150_82_v4 not found` - and `t_machines` did not
    # complain, because it took THIS DICT as the list of IBM machines instead
    # of reading the romset out of the config. It reads the config now, so this
    # dict is a map of answers rather than the definition of the question, and
    # an IBM machine with no row here fails that gate the moment a row names
    # it. `os8088_5150_herc_hdd_gla` already existed and was simply unmapped.
    "os8088_5150_cga_hdd":  "os8088_5150_cga_hdd_gla",
    "os8088_5150_herc_hdd": "os8088_5150_herc_hdd_gla",
    "os8088_5150_herc_hdd_sb": "os8088_5150_herc_hdd_sb_gla",
    "os8088_5150_cga_4fdd": "os8088_5150_cga_4fdd_gla",
    "os8088_5150_cga_720b": "os8088_5150_cga_720b_gla",
}


def have_ibm_rom(root=None):
    """Is a copy of the 27 OCT 82 IBM 5150 BIOS present in this checkout?"""
    root = root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.exists(os.path.join(root, IBM_ROM_PATH))


def machine(name, why_ibm=None):
    """The machine to actually launch, given the one a row would like.

        m = launch(img, machine=os88marty.machine("os8088_5150_cga"))

    With no `why_ibm` an IBM-romset name resolves to its GLaBIOS twin, always
    - not "when the ROM is missing".  That is the whole point: a row must
    behave the same on the maintainer's box and on a contributor's, and a row
    whose machine depends on which files happen to be lying about is a row
    whose result cannot be compared with anybody else's.

    `why_ibm` is a SENTENCE saying what about this test needs the period ROM.
    It is required rather than a flag so that the reason lands in the source
    next to the choice, where a reviewer sees it.  Supplying one and having no
    ROM raises - a row that needs the IBM part and cannot have it must SKIP,
    which is the box declining to answer, and never quietly run on the twin.
    """
    if name not in IBM_TWIN:
        return name
    if why_ibm is None:
        return IBM_TWIN[name]
    if not have_ibm_rom():
        raise MartyError(
            "%s wants the period IBM ROM because: %s\n"
            "  ...and %s is not in this checkout, so MartyPC would SILENTLY "
            "fall back to glabios_pc and the row would report a pass about a "
            "machine it never ran on. Supply the ROM (8192 bytes, md5 "
            "f453eb2df6daf21ec644d33663d85434) or declare this row's `needs` "
            "so it skips." % (name, why_ibm, IBM_ROM_PATH))
    return name


def rom_banner(m):
    """The ROM's own copyright string, READ OUT OF THE ROM.

    0xFE001 is where a 5150-class BIOS puts it: the IBM part reads
    `501476 COPR. IBM` and GLaBIOS reads `GLaBIOS [`.  Never inferred from the
    machine name - two configs differing only in `rom_set` are one edit apart,
    and the fallback above means the name can be right while the machine is
    not.  `tests/assocglyph.py` has read it this way from the start; this is
    that function, shared.
    """
    s = m.read(0xFE001, 16).decode("latin1")
    return "".join(c if " " <= c <= "~" else "." for c in s)


def assert_rom(m, ibm):
    """Refuse to continue unless the machine's ROM is the one asked for.

    THE HAZARD E3 NAMES IS THE SILENCE - "nothing fails, and nothing in the
    output says which ROM ran" - so a row that means the IBM ROM has to check,
    and this is the check.  Returns the banner, so a row that merely wants the
    provenance in its output can print it.
    """
    b = rom_banner(m)
    is_ibm = "IBM" in b
    if bool(ibm) != is_ibm:
        raise MartyError(
            "this row asked for the %s ROM and the machine came up on %s "
            "(banner at 0xFE001: %r). A machine naming an absent romset "
            "once fell back to glabios_pc without a word, which is how "
            "four registered rows spent months reporting passes about a "
            "machine they never ran on."
            % ("IBM 5150" if ibm else "GLaBIOS", b.strip(), b))
    return b


# --- a private run tree ------------------------------------------------------

def _clone(src, dst):
    """Copy a file, cheaply where the filesystem can.

    A machine with a hard disk mounts a 32MB VHD and WRITES THROUGH TO IT, so
    every instance needs its own or two of them corrupt one disk between them.
    Measured here: 113 ms as a plain copy, 3 ms as a reflink on a filesystem
    that has them. The fallback is the plain copy, so nothing depends on the
    filesystem being clever.
    """
    import shutil
    import subprocess
    if sys.platform.startswith("linux"):
        flag = "--reflink=auto"
    elif sys.platform == "darwin":
        flag = "-c"
    else:
        flag = None
    if flag:
        try:
            if subprocess.call(["cp", flag, src, dst],
                               stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL) == 0:
                return
        except OSError:
            pass
    shutil.copyfile(src, dst)


def _sha1(path):
    import hashlib
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _stage_floppy(src, dst):
    """Copy one floppy into an instance, and answer the copy's sha1.

    A COPY TAKEN WHILE SOMEBODY WRITES THE SOURCE IS A DISK NOBODY BUILT.
    os88disk writes an image in place, so a `make` (or a QEMU row booting the
    file writable) beside this copy can hand MartyPC a half-new floppy - and
    that does not fail here, it boots into something that is not a desktop and
    is reported six guest minutes later as a machine that never booted. So the
    source is stat'ed either side of the copy and the copy is retaken while it
    moved. Measured cost: one extra stat and a hash of 360KB-1.44MB, about a
    millisecond.
    """
    for _ in range(5):
        st0 = os.stat(src)
        _clone(src, dst)
        st1 = os.stat(src)
        if (st0.st_mtime_ns, st0.st_size) == (st1.st_mtime_ns, st1.st_size) \
                and os.path.getsize(dst) == st1.st_size:
            return _sha1(dst)
        time.sleep(0.2)
    raise MartyError(
        "%s kept changing while it was being copied into the instance: "
        "something is WRITING it (a `make`, a QEMU row booting it writable). "
        "A copy of it would be a disk nobody built." % src)


def _boot_evidence(m, run_dir, staged):
    """Keep what a failed boot booted, and say whether it was what was built.

    Called before close() deletes the instance's floppies. Writes the last
    rendered frame and the exact floppies the guest had into
    `<run_dir>/bootfail/` - which close() leaves, and `reap()` prunes with the
    rest of the record - and compares each copy with its source NOW: a source
    that has moved since the copy names the cause outright.
    """
    import shutil
    ev = os.path.join(run_dir, "bootfail")
    os.makedirs(ev, exist_ok=True)
    out = []
    try:
        w, h, px = m.fbuf(0)
        write_png_rgb(os.path.join(ev, "screen.png"), w, h, px)
        out.append("its last frame is %s" % os.path.join(ev, "screen.png"))
    except Exception:
        pass
    moved = []
    for d, src, dst, h in staged:
        keep = os.path.join(ev, "fd%d.img" % d)
        if os.path.exists(dst):
            shutil.copyfile(dst, keep)
        try:
            now = _sha1(src)
        except OSError:
            now = None
        if now != h:
            moved.append("%s (fd:%d) %s since this machine copied it"
                         % (src, d, "is GONE" if now is None
                            else "has CHANGED"))
    out.append("the floppies it booted are %s/fd*.img" % ev)
    note = " Kept: " + "; ".join(out) + "."
    if moved:
        note += (" AND THE SOURCE MOVED: " + "; ".join(moved) + " - so the "
                 "machine booted a disk that is not the one there now, and "
                 "something wrote the build under this run.")
    else:
        note += (" Each source still matches the copy byte for byte, so the "
                 "disk was the one built: boot the kept fd0.img to reproduce.")
    return note


def stage_run_dir(tag, fresh=True):
    """A run tree the CALLER owns, for two instances that must share a DISK.

    `launch(run_dir=...)` keeps a caller-staged tree - `_drop_instance` deletes
    `media/` only for the private ones - so a tree made here survives an
    instance being closed, and the next `launch` on it mounts the same VHD.

    THAT IS THE ONE WORKFLOW PER-INSTANCE ISOLATION BROKE, and it broke it
    without anybody noticing.
    tests/hdboot.py and tests/knobhd.py INSTALL to a hard disk in one machine
    and then BOOT it in another; before the isolation work both used the shared
    master VHD, and after it the install landed in a private clone that
    `close()` deleted while the boot opened a fresh clone of the pristine
    master. The boot found an empty disk and said "no desktop from drive C:",
    which reads as a broken boot loader and cost a bisect to place.

    `launch` still re-clones the FLOPPIES into the tree on every call, so the
    same directory can be booted with a different disk in fd:0 - which is what
    those two rows need, the install running off the system floppy and the boot
    off a blank one so the BIOS offers the hard disk.

    The caller owns it: nothing here removes it, and `reap` does not either.
    """
    # FRESH BY DEFAULT, and it did not used to be. The tree is keyed on the
    # TAG, so a second run of the same row found the FIRST run's disk still in
    # it - already installed - and `tests/instdeep.py` refused, saying the
    # SHARED MASTER had been written through. That diagnosis is wrong and
    # expensively so: it sends the reader to restore a file that is pristine
    # (measured - the master's mtime was `make marty`'s and the staged clone's
    # was the previous run's). What persists has to persist WITHIN a run, so
    # that an install in one machine is there for a boot in another; across
    # runs it is a stale disk wearing the name of a fresh one.
    import shutil
    if fresh:
        shutil.rmtree(os.path.join(_inst_root(), tag), ignore_errors=True)
    return _private_run_dir(base_run_dir(), tag)


def _private_run_dir(base, tag):
    """One instance's working directory: shared what is read, private what is
    written.

    MartyPC resolves every path against its working directory, so this IS the
    isolation - there is no per-instance option to pass it. Symlinked: the
    binary, `configs/`, `media/roms/`, and the loose files at the top. Real
    and private: `media/floppies` (the images the guest writes to), and
    `media/hdds` (a VHD is written through).
    """
    inst = os.path.join(_inst_root(), tag)
    os.makedirs(inst, exist_ok=True)
    for name in sorted(os.listdir(base)):
        if name == "media":
            continue
        dst = os.path.join(inst, name)
        if os.path.lexists(dst):
            continue
        os.symlink(os.path.join(base, name), dst)
    media = os.path.join(inst, "media")
    os.makedirs(media, exist_ok=True)
    bmedia = os.path.join(base, "media")
    for name in sorted(os.listdir(bmedia)) if os.path.isdir(bmedia) else []:
        src, dst = os.path.join(bmedia, name), os.path.join(media, name)
        if os.path.lexists(dst):
            continue
        if name in ("floppies", "hdds"):
            os.makedirs(dst, exist_ok=True)
            if name == "hdds" and os.path.isdir(src):
                for f in sorted(os.listdir(src)):
                    if f.lower().endswith(".vhd"):
                        _clone(os.path.join(src, f), os.path.join(dst, f))
        else:
            os.symlink(src, dst)
    return inst



ROM_AT = 0xF4000                # docs/plans/ROM-PLAN.md 1.3: U28-U32


def _stage_rom(inst, base, rom):
    """Give ONE instance a ROM in the 5150's spare sockets (ROM-PLAN 1.3).

    MartyPC adds an optional "custom" ROM feature to every machine type and
    loads it when martypc.toml's `custom_roms` is on - which the shared tree's
    is. So a romset providing "custom" in the SHARED configs would land on
    every test machine; it goes in this instance's instead. `configs/` and
    `media/roms/` stop being symlinks here and become real directories of
    symlinks, plus one rom definition and one ROM file - the rest of the tree
    is still shared and still read-only. Matched by FILENAME, which MartyPC's
    manifest allows, so a ROM rebuilt per run needs no md5 written down.
    """
    if not os.path.isfile(rom):
        raise MartyError("no ROM image at %s - `python3 tools/os88rom.py`" % rom)

    def unshare(rel):
        dst = os.path.join(inst, rel)
        src = os.path.join(base, rel)
        if os.path.islink(dst):
            os.remove(dst)
        os.makedirs(dst, exist_ok=True)
        for name in sorted(os.listdir(src)) if os.path.isdir(src) else []:
            if not os.path.lexists(os.path.join(dst, name)):
                os.symlink(os.path.join(src, name), os.path.join(dst, name))
        return dst

    unshare("configs")
    os.remove(os.path.join(inst, "configs", "rom_definitions"))
    defs = unshare(os.path.join("configs", "rom_definitions"))
    roms = unshare(os.path.join("media", "roms"))
    name = "os8088_user_rom.bin"
    shutil.copyfile(rom, os.path.join(roms, name))
    with open(os.path.join(defs, "os8088_user_rom.toml"), "w") as f:
        f.write('[[romset]]\nalias = "os8088_user_rom"\npriority = 100\n'
                'provides = ["custom"]\nrom = [\n'
                '    { filename = "%s", addr = 0x%05X, size = %d },\n]\n'
                % (name, ROM_AT, os.path.getsize(rom)))

MBAR_H = 20                     # SPEC.md 12: the same on every adapter


DOCK_H = 24                     # SPEC.md 30: the strip, on every adapter


class _Screen(object):
    """One reading of the screen: comparable bytes, and the three bands the
    boot gate asks about, all taken from THE SAME FRAME.

    That last part is the point of the class. The gate and the stillness test
    used to read the screen independently, a round trip apart - and this
    emulator runs the guest several times faster than real time, so "a round
    trip apart" is tens of milliseconds of GUEST time, which is most of a
    desktop paint on a 4.77MHz machine. Two reads can therefore report a state
    that never existed: measured, a probe built that way reported the menu bar
    up while the same screen was 26% lit, on a machine whose desktop is 56%
    and whose bar goes up last. One read, two questions - and one `video` call
    rather than three, which is the same economy.

    `card` picks one on a two-card machine, and it is not optional there:
    os8088 need not be driving MartyPC's PRIMARY. A `make VIDEO=herc` kernel
    on `os8088_5150_both_gla` draws on the Hercules while the config's first
    `[[machine.video]]` is the CGA, so a gate that asks the primary watches a
    card nothing is drawing on and times out - which reads exactly like a
    machine that never booted.

    `vram` on the 1bpp cards and `fbuf` on VGA, which is where the two
    functions already split: mode 12h is four planes behind the Graphics
    Controller and not readable as flat memory, and everything else is.

    ON THE 1bpp CARDS IT IS A CHOICE RATHER THAN A NECESSITY, and the reason
    given here used to be wrong. `fbuf` is NOT dead on Hercules - measured, a
    live desktop is 54.2% lit through it against 55.7% through `vram`
    (docs/MARTYPC-DEBUG.md). `vram` is still the right one for a boot gate
    because it is EXACT: the card's rendered frame is not in the GUEST's
    coordinate system - 720x350 over a 720x348 framebuffer, at dx = -16,
    dy = +2 - and a gate that counts pixels in a named band wants the band it
    named.

    THE THREE BANDS ARE LAZY, and that is worth a paragraph because it is most
    of what a `settle` used to spend outside its own sleeps. Only the boot
    GATE reads `field`/`rule`/`dock`; a plain `settle(m)` has no gate, and it
    was computing them anyway - on VGA that is a Python generator over
    640x480 with index arithmetic per pixel, three times per settle, and the
    answer thrown away every time. The comparison a settle actually makes is
    `bytes == bytes`, which is one memcmp.
    """

    __slots__ = ("bytes", "w", "h", "_rows", "_d", "_lit", "_m", "_card")

    def __init__(self, m, card=None, digest=False):
        vt = m.video(card=card)["type"]
        self._rows = self._d = self._lit = None
        self._m, self._card = m, card
        if vt in ("cga", "mda", "hercules"):
            w, h, rows = m.vram("cga" if vt == "cga" else "herc")
            self._rows = rows
            self.bytes = b"".join(bytes(r) for r in rows)
        elif digest and getattr(m, "fbuf_digest", False):
            # STILLNESS ONLY (no gate asks for bands): the frame's FNV-1a
            # from the server, 16 hex digits where the frame was 1.8 MB of
            # hex on VGA (debug_server.rs `fbuf` `digest`;
            # soak-speed-2/core.md). Equal digests are equal frames for
            # settle's purpose; the bands, if a diagnostic asks, are read
            # from a fresh frame.
            r = m.cmd(cmd="fbuf", aperture=0, card=card, digest=True)
            w, h = r["w"], r["h"]
            self.bytes = ("%s:%s" % (r.get("len"), r["digest"])).encode()
        else:
            w, h, d = m.fbuf(card=card)
            self.bytes = self._d = d
        self.w, self.h = w, h

    def _band(self):
        if self._lit is None:
            if self._rows is None and self._d is None:
                w, h, self._d = self._m.fbuf(card=self._card)
            if self._rows is not None:
                self._lit = [sum(r) for r in self._rows]
            else:
                w, h, d = self.w, self.h, self._d
                # each row's RED bytes by slice, counted by `count` (was a
                # generator step a pixel: 307,200 a VGA capture)
                self._lit = [w - d[y * w * 3:(y + 1) * w * 3:3].count(0)
                             for y in range(h)]
        return self._lit

    @property
    def field(self):
        lit = self._band()
        return sum(lit[0:MBAR_H - 1]) / float(self.w * (MBAR_H - 1))

    @property
    def rule(self):
        return self._band()[MBAR_H - 1] / float(self.w)

    @property
    def dock(self):
        lit = self._band()
        return sum(lit[self.h - DOCK_H:]) / float(self.w * DOCK_H)

    @property
    def hidden_cga_dock(self):
        # On the 200-line desktop, the closed dock is one black scan line.
        # The three rows above show desktop dither (half their pixels lit).
        if (self.w, self.h) != (640, 200):
            return False
        lit = self._band()
        if lit[-1] >= self.w * 0.1:
            return False
        if all(self.w * 0.4 < row < self.w * 0.6 for row in lit[-4:-1]):
            return True
        # An autostarted window or wallpaper can cover the dither. Keep the
        # on-glass menu and last-row tests, and confirm the actual band edge
        # and bottom auto-hide setting on the running kernel in that case.
        try:
            m = self._m
            return (m.read(m.sym("vid_dock_y0"), 2) == b"\xc7\x00" and
                    m.read(m.sym("dock_cfg"), 1) == b"\x04")
        except (AttributeError, KeyError, OSError, RuntimeError, MartyError):
            return False

    def __repr__(self):
        return ("menu field %.0f%% lit, its rule %.0f%%, dock strip %.0f%%"
                % (100 * self.field, 100 * self.rule, 100 * self.dock))


def saver_running(m):
    """Is SPEC.md 79's idle screen saver on the glass right now?

    One byte, and it is the difference between "this gate found a bug" and
    "this gate waited out its limit for five minutes of guest idle". The
    saver DRAWS - a starfield, shapes, fish - so a screen with it up never
    settles and never will.
    """
    try:
        return bool(m.read(_syms().linear("blk_on"), 1)[0])
    except Exception:
        return False            # kern_small, a knob kernel, a stale map: the
                                # diagnostic is worth nothing if it can raise


def no_saver(m):
    """Turn the screen saver OFF for the rest of this session, and say so.

    [ss_idle] == 0 is the setting's own OFF (blank.inc's `zero minutes: OFF,
    and that is a setting and not a degenerate period`), so this is what the
    Control Panel writes for Never rather than a poke around the feature.
    Both halves, because ss_mins2idle would put the period back the moment
    anything touched a setting.

    CALL IT IN ANY GATE THAT DRIVES FOR MORE THAN ~5 GUEST MINUTES, which on
    a host running the guest at 4x is a bit over a minute of navigation with
    no input. tests/blitplane.py is the worked example, and the reason this
    exists: the saver came up in the middle of its run, `settle` could never
    return because the saver animates, and the gfx_blit4 breakpoint it had
    armed caught a SAVER shape instead of Paint's canvas. Neither symptom
    named the saver.

    `launch` now does this by default, through `_saver_guard` (the block
    above `kernel_up`), unless the row passes `saver=True` - which
    tests/saver.py and every other row ABOUT the saver does, since a harness
    that silently disabled the feature under test would be worse than the
    failure this prevents. Calling it by hand as well is harmless.
    """
    S = _syms().linear
    # NOT BEFORE THE BOOT HAS APPLIED ITS SETTINGS. `drv_boot_x` loads
    # SYSTEM.CFG and runs `ss_mins2idle` late in kmain_o, and that REWRITES
    # [ss_idle] - so a write that lands earlier is undone and the saver comes
    # back five guest minutes later, inside whatever the row was waiting on
    # (skiesfleet in the whole soak of 2026-09-27: "the screen was still
    # changing after 542 GUEST seconds because ... [blk_on] is set"). Where
    # it landed was host polling against guest progress, which is why a
    # loaded box found it: the guest runs slower per poll, so an early gate is
    # seen earlier in guest time. `spl_finish` is kmain_o's last act, so the
    # desktop's own word live and the splash done IS the end of the boot. A
    # caller past the boot - nearly all of them - finds it true at once.
    def booted(_):
        return m.read(S("desk_rows"), 2) != b"\0\0" and \
            m.read(S("spl_live"), 1)[0] == 0
    if not booted(m):
        until(m, booted, "the boot to apply its settings before the saver "
              "is turned off", poll=0.05, guest=300.0)
    m.write(S("ss_idle"), b"\0\0")
    # [ss_mins] is kern_big's alone since kernel size pass 13: kern_small reads
    # no SYSTEM.CFG and carries no ss_mins2idle, so nothing there can put the
    # period back and [ss_idle] is the whole of the setting
    try:
        mins = S("ss_mins")
    except KeyError:
        mins = None
    if mins is not None:
        m.write(mins, b"\0")


# --- THE SAVER IS OFF BY DEFAULT, at launch --------------------------------
#
# SPEC.md 79's saver comes up after five GUEST minutes with no input, and a
# row that gets there compares a starfield. os88ui.boot always turned it off;
# a raw `launch` did not, and about a hundred rows start with one (81 in
# tests/megaport.txt alone). Whether they reached five idle guest minutes was
# a matter of how long their own waits ran - so `launch` now arms this guard
# unless the row passes `saver=True`, which the rows ABOUT the saver do.
#
# A GUARD, not a write at launch, because there is nothing to write until the
# kernel has applied SYSTEM.CFG (no_saver's own note: `ss_mins2idle` runs late
# in kmain_o and rewrites [ss_idle]) and a `boot=False` row runs its own boot.
# So every guest-time wait (`_Progress.check`: until, settle, ui_done,
# quiesce, wait_stop...) and every `pace` looks - at every poll until it has
# written, then every SAVER_LOOK guest seconds: once the boot is over - desk_rows written, [spl_live] = 0,
# the same test no_saver makes - it writes no_saver's two bytes, ONCE PER
# BOOT. It does not keep them at zero: a row that turns the saver on later
# (dotdelpen's last leg) is left alone. A boot that is seen not finished
# re-arms it, so a reboot inside a row gets the saver off again too.
#
# AND ONLY ON THE KERNEL THE MAP DESCRIBES. A raw launch can boot kern_small,
# a knob kernel, DOS - a machine whose [ss_idle] is not where os88sym says. So
# before writing, the 32 code bytes at `blk_pass` (which address [ss_idle] in
# their own encoding) are read off the guest and compared with kernel.bin's;
# a machine that does not match is not written to. Anything that cannot be
# resolved disarms the guard quietly: it is a convenience, and a convenience
# that raises would be a new way for a row to fail.
SAVER_LOOK = 2.0


class _SaverGuard(object):
    __slots__ = ("next", "done", "a", "ident")

    def __init__(self):
        self.next, self.done, self.a, self.ident = 0, False, None, None


def _saver_arm(m, on=True):
    """Arm (or disarm) launch's saver guard on `m`."""
    m._saver_g = _SaverGuard() if on else None


def _saver_guard(m, c=None, force=False):
    """The saver guard's look: see the block above. `c` is the guest clock
    the caller already read (cycles), so a look costs no extra round trip
    until it is due; `force` looks now."""
    g = getattr(m, "_saver_g", None)
    if g is None:
        return
    if not force:
        if c is None or c < g.next:
            return
    # UNTIL IT HAS WRITTEN, IT LOOKS AT EVERY WAIT'S EVERY POLL (two reads):
    # the boot's end is a moment, and a row that pokes [ss_idle] itself just
    # after its own boot wait must find the guard already done, not arriving
    # a look later to undo it. Once done (or on a kernel that is not the
    # map's) it looks every SAVER_LOOK guest seconds, for a reboot.
    later = (c + int(SAVER_LOOK * GUEST_HZ)) if c is not None else 0
    g.next = 0
    try:
        if g.a is None:
            S = _syms().linear
            try:
                mins = S("ss_mins")
            except KeyError:
                mins = None
            g.a = (S("desk_rows"), S("spl_live"), S("ss_idle"), mins)
        desk, spl, idle, mins = g.a
        if m.read(desk, 2) == b"\0\0" or m.read(spl, 1)[0] != 0:
            g.done = False                  # not up yet, or rebooting
            return
        if g.done:
            g.next = later
            return
        if not _saver_ident(m, g):
            g.next = later
            return                          # not the kernel the map is of
        m.write(idle, b"\0\0")
        if mins is not None:
            m.write(mins, b"\0")
        g.done = True
        g.next = later
    except Exception:
        m._saver_g = None


def _saver_ident(m, g):
    """Is the RUNNING kernel the one os88sym's map describes? `blk_pass`'s
    first 32 bytes, guest against image. kern_mega's map is its own build's
    (os88sym._mega_map) and its machine always runs that build, so it is
    taken as read there."""
    if os.environ.get("OS88_MEGA"):
        return True
    if g.ident is None:
        import os88sym
        with open(os88sym.kernel_image(), "rb") as f:
            f.seek(os88sym.file_offset("blk_pass"))
            want = f.read(32)
        if len(want) != 32:
            raise MartyError("kernel.bin is shorter than blk_pass")
        g.ident = (m.sym("blk_pass"), want)
    at, want = g.ident
    return bytes(m.read(at, 32)) == want


def kernel_up(m, guest=120.0, what="the kernel to reach the desktop"):
    """A BOOT GATE ON STATE, for a `launch(boot=False)` + `m.run()` caller
    whose next act is a click or a guest read - os88ui.UI.up's test without
    the UI object: `desk_rows` and `menu_nbar` written and `[spl_live]` = 0
    (kmain_o's last act), then `ui_done` so the first paint is finished in the
    framebuffer too. No picture settle: ~15 guest s where `settle(gate=
    desktop_up)` pays the boot plus a still-screen proof. Keep the settle when
    the next read is the rendered glass."""
    a = (m.sym("desk_rows"), m.sym("menu_nbar"), m.sym("spl_live"))
    seen = [None]

    def up(_):              # (and [ticks] MOVING across it: os88ui.UI.up)
        w = m.read(a[0], 2), m.read(a[1], 2)
        if not (any(w[0]) and any(w[1]) and not m.read(a[2], 1)[0]):
            seen[0] = None
            return False
        t = _ktick(m)
        if seen[0] is None:
            seen[0] = t
            return False
        return t != seen[0]
    until(m, up, what, poll=0.05, guest=guest)
    if getattr(m, "boot_toast", None):  # kern_mega under Bochs: its boot
        m.boot_toast()                  # toast, out of the row's way
    return ui_done(m, what)


def _syms():
    import os88sym
    return os88sym


def desktop_up(s):
    """Is the os8088 DESKTOP on screen? - the boot gate, and the only one that
    works on all three adapters.

    Not "has the card left text mode": MartyPC's MDA answers text forever, in
    graphics mode as in any other, so that gate hangs the whole 120 s on the
    Hercules machine. Not stillness on its own either: the BIOS POST sits
    PERFECTLY still for seconds before the floppy is touched, and a settle
    that accepted it returned an 8.3s "boot" showing a quarter of the
    desktop's lit pixels.

    THREE FACTS, because one band is a thing another screen can imitate and
    the whole desktop is not. It used to be the menu bar's white field alone,
    which is *nearly* enough - `wm_paint_all` draws the dither, the drive
    zones and the dock BEFORE the bar, so the bar going up means the rest is
    already there - but "nearly" is carrying the argument, and the failure
    mode of a boot gate is that everything after it is measuring a machine
    that was not ready. So the bar is now tested as SPEC.md 12 defines it,
    white field AND the 1px black rule under it, and the dock strip is tested
    too: the first thing on the screen and the last.

    Measured from reset at 8 Hz, field / rule / dock:

        POST text     0.26  0.25  0.25      (the rule is what rejects this)
        splash        0.00  0.00  0.00
        CGA, dock up  0.93  0.00  0.96
        CGA, hidden   0.93  0.00  0.48  (last row black, desktop above)
        Herc desktop  0.94  0.00  0.96
        VGA desktop   1.00  0.00  0.96
    """
    return s.field > 0.8 and s.rule < 0.1 and (s.dock > 0.8 or s.hidden_cga_dock)


# `desktop_up` IS the public name - it was `bar_up`, and it is a predicate
# over a _Screen now rather than over a Marty, because the gate and the
# stillness test have to be two questions about ONE reading (see _Screen).
# A caller running `settle` itself - on a two-card machine, anything that must
# ask `cards()` before it knows which card to watch, and so cannot use
# `launch(card=...)` - passes `gate=desktop_up, card=<idx>`; the card belongs
# to `settle` now, so there is no lambda to close over it.


# Wait for a machine that is going to CHANGE THE SCREEN and then stop: a boot,
# a click, a repaint. Its twin below, `until`, is for work that changes no
# pixels while it runs - pick by whether the screen is the evidence.
def _caller(skip=("os88marty.py", "os88mouse.py", "os88ui.py")):
    """`file:line` of the first frame outside this harness - who WAITED.

    A wait's cost belongs to the line that asked for it, and a log that says
    only "dispnp.py" cannot tell one settle from the eight beside it. Under
    OS88_WAITLOG only, so the frame walk is never on a normal path.
    """
    try:
        f = sys._getframe(1)
        while f is not None:
            name = os.path.basename(f.f_code.co_filename)
            if name not in skip:
                return "%s:%d" % (name, f.f_lineno)
            f = f.f_back
    except Exception:
        pass
    return os.path.basename(sys.argv[0] or "?")


class _Progress:
    """The guest's own clock, watched for the two things a wait can hit.

    One object per wait.  `check()` is called each round and either returns
    quietly, or raises the RIGHT ONE of two very different failures:

      * THE GUEST STOPPED.  It has not advanced a cycle for GUEST_STALL host
        seconds.  Nothing this wait is watching for can ever happen now, so it
        says so immediately instead of spending the rest of the deadline - the
        difference between a two-second answer and a two-minute one, and
        between a message naming the machine and a timeout blaming the
        condition.

      * THE BUDGET IS SPENT.  The guest has had `guest` seconds of its OWN
        time and the thing never happened.  That sentence is true on an idle
        box and a loaded one alike, which is what takes contention off the
        table as an explanation.

    It also carries the running total, so a wait that SUCCEEDS can report what
    it cost.  That is what `OS88_WAITLOG` collects, and it is the only honest
    way to set the budgets: from what the suite actually spends, not from what
    a host-clock number happened to allow on the box it was written on.
    """

    __slots__ = ("m", "what", "guest", "c0", "last_c", "last_move", "t0",
                 "host")

    def __init__(self, m, what, guest):
        self.m, self.what, self.guest = m, what, guest
        # A MACHINE WITH NO GUEST CLOCK COUNTS HOST TIME. QEMU (the `Q` that
        # tools/os88ui.py drives through the same verbs) has no `status` and
        # no cycle counter, and since os88ui's menu reads began waiting in
        # guest time on every emulator (4e2b007) every QEMU row that picked a
        # menu died here on AttributeError - hmacold, hmahiber, hdhiber,
        # p2hiber, hmadrv, cpwide, mixersb16, mixervesa (kernel size pass 21's
        # union). QEMU runs its guest far faster than 4.77 MHz, so a host
        # second is a generous guest second; the stall test cannot fire,
        # since this clock always moves, and the budget still ends the wait.
        self.host = not hasattr(m, "status")
        self.last_move = self.t0 = time.time()
        # The FIRST read is not defended. A Marty that cannot answer `status`
        # at all is not a wait that should start: taking 0 as the baseline
        # would make `spent()` the guest's whole uptime on the next successful
        # read, and the wait would fail on its budget with a number that is
        # not about this wait at all.
        self.last_c = 0
        self.c0 = self.last_c = (self._cycles() if self.host
                                 else int(m.status().get("cycles", 0)))

    def _cycles(self):
        if self.host:
            return int((time.time() - self.t0) * GUEST_HZ)
        try:
            return int(self.m.status().get("cycles", 0))
        except (MartyError, OSError):
            # A status that will not answer is itself the stop this class is
            # for; let the caller's next round see the clock standing still
            # rather than turning a transport hiccup into a different error.
            return self.last_c

    def spent(self):
        """Guest seconds this wait has consumed."""
        return (self.last_c - self.c0) / GUEST_HZ

    def rate(self):
        """How fast the guest is running against its own 4.77 MHz, so far."""
        el = time.time() - self.t0
        return (self.spent() / el) if el > 0.01 else 0.0

    def check(self, c=None):
        """`c`: the cycle count from a `status` the caller has just read,
        which saves this its own round trip."""
        now = time.time()
        c = self._cycles() if c is None else int(c)
        _saver_guard(self.m, c)             # launch's saver-off, when due
        if c != self.last_c:
            self.last_c, self.last_move = c, now
        elif now - self.last_move > GUEST_STALL:
            st = {}
            try:
                st = self.m.status()
            except (MartyError, OSError):
                pass
            raise MartyError(
                "the GUEST CLOCK HAS NOT MOVED for %.1fs while waiting for %s "
                "- it is %r at %04X:%04X. A machine that is not executing can "
                "never make a condition true, so this is reported now rather "
                "than at the end of the %.0f guest-second budget. A breakpoint "
                "still armed, `run` never called, a triple fault, or the "
                "emulator gone."
                % (now - self.last_move, self.what, st.get("state", "?"),
                   st.get("cs", 0), st.get("ip", 0), self.guest))
        if self.spent() > self.guest:
            raise MartyError(
                "%s did not happen in %.0f GUEST seconds (%.0fs of host time "
                "at %.2fx real). THE BUDGET IS THE GUEST'S OWN CLOCK, so a "
                "loaded box does not shorten it and contention does not "
                "explain this: the machine really did run that long without "
                "it happening. Raise the wait's `guest=` only with a reason "
                "for why the machine needs more of its own time."
                % (self.what, self.guest, time.time() - self.t0, self.rate()))
        # THE HOST BACKSTOP, and it is deliberately far out.  A guest budget
        # is unbounded in host time if the emulator is running slowly enough,
        # and a wait that cannot end is worse than one that ends early.  Under
        # `os88test.py` the row's own timeout catches that a level up; a
        # script run by hand has nothing, which is where this is for.  It is
        # not a deadline anyone should meet: reaching it means the guest ran
        # below a tenth of the 4.77 MHz it is emulating, which is a fact about
        # the box worth being told rather than a wait to be tuned.
        host = time.time() - self.t0
        if host > self.guest * HOST_BACKSTOP:
            raise MartyError(
                "%s has waited %.0f HOST seconds for a %.0f guest-second "
                "budget - the guest is running at %.2fx real time, under a "
                "tenth of the 4.77 MHz it is emulating. That is the BOX, not "
                "this wait: something is oversubscribing it far past the core "
                "count, or the emulator is thrashing. Nothing here will be "
                "measuring what it thinks it is."
                % (self.what, host, self.guest, self.rate()))

    def done(self, kind):
        """Record what a SUCCESSFUL wait cost, for OS88_WAITLOG.

        It names the CALL SITE, not just the script, and that is what turns
        the log from a total into a work list: the four-row profile said
        `settle` was 48% of a row, and the only useful next question is WHICH
        LINES. The frame walk costs a traceback and happens only when the env
        var is set.
        """
        if not WAITLOG:
            return
        try:
            now = time.time()
            site = _caller()
            with open(WAITLOG, "a") as f:
                # THE GAP BEFORE THIS WAIT (soak-speed-2/core.md): host and
                # guest seconds from the end of the last logged wait on this
                # Marty to the start of this one - the row's and harness's
                # OWN work between waits (reads, clicks, host-side Python).
                # Host >> guest there is host overhead; guest >> 0 is the
                # machine running unwatched. `tools/os88marty.py waitlog
                # FILE` sums both per call site.
                prev = getattr(self.m, "_wl_end", None)
                if prev is not None:
                    f.write("between\t%s\t%.2f\t%.2f\t%.3f\tbefore %s\n"
                            % (site, (self.c0 - prev[1]) / GUEST_HZ,
                               self.t0 - prev[0], 0.0,
                               self.what.replace("\t", " ")[:52]))
                f.write("%s\t%s\t%.2f\t%.2f\t%.3f\t%s\n"
                        % (kind, site, self.spent(),
                           now - self.t0, self.rate(),
                           self.what.replace("\t", " ")[:60]))
            try:
                self.m._wl_end = (now, self.last_c)
            except AttributeError:
                pass
        except OSError:
            pass


def keystroke(m, name, hold=0.2):
    """One key held EXACTLY `hold` GUEST seconds: paused, the press, `advance`
    by the cycles, the release, resumed (`go`). Answers nothing.

    THE RELEASE OF A HELD KEY MUST NOT BE SENT ON THE HOST'S CLOCK. The
    spelling this replaces - `key(up=False)`, `pace(hold)`, `key(down=False)`
    - lets the guest run free between the two commands, so the hold is
    whatever the client's polling and scheduling make it. On an idle box that
    is a "0.05" pace landing at 0.27-0.32 guest seconds; a client that is
    descheduled for 60 ms of host time while the emulator keeps its core adds
    another quarter of a guest second at 4.5x real time, and **0.5 guest
    seconds is the keyboard's typematic delay** (MartyPC's 83-key model,
    `keyboard_common.rs`). Past it the key REPEATS, and a menu where the key
    TOGGLES something reads the repeat as a second press: Excitebike's mode
    screen failed `Up flips the mode` under load exactly so
    (docs/plans/SOAK-PARALLEL.md 17.12). Here the machine is stopped while the
    host decides anything, so no host stall reaches the hold at all, and the
    hold is the same number of cycles on any box.

    Use it for a key whose LENGTH matters - anything with a typematic delay
    behind it, which is any key held on purpose. Not inside a `bp_trace`
    pump: a pause from this thread can land on a stop the pump has not
    recorded (tests/isotronlive.py's `tap_exact`, the same shape, says why).
    """
    m.pause()
    try:
        m.key(name, down=True, up=False)
        try:
            m.advance(cycles=max(1, int(hold * GUEST_HZ)))
        finally:
            m.key(name, down=False, up=True)    # ...ALWAYS: a stuck key is a
    finally:                                    # guest nobody can get back
        m.go()


def guest_sleep(m, secs, poll=0.02):
    """Sleep `secs` of the GUEST's time. The standard replacement for
    `time.sleep` in anything holding a Marty.

    `time.sleep(2)` means "give the guest whatever two seconds of this box
    buys today", which on this container is 9.6 guest seconds idle and 2.4
    with the box full - so the same test hands the machine four times less
    work under load and fails further on, looking like the thing under test.
    There are 465 such calls across 99 files in `tests/`, and they are the
    largest single reason a row that passes alone fails in a wide lane.

    This spends a fixed amount of the guest's own time instead, so the work
    the machine gets is the same on an idle box and a busy one.  It is not
    free - it costs more HOST seconds under load, which is the honest price
    of asking for the same thing - and it fails fast if the guest stops
    rather than sleeping through a dead machine.
    """
    p = _Progress(m, "guest_sleep(%g)" % secs, secs + 30.0)
    while p.spent() < secs:
        p.check()
        if p.spent() >= secs:
            break
        # never nap past what is left at the idle rate: still()'s three
        # frames are ~11 host ms idle and paid a whole 20 ms poll
        # (soak-speed-2/core.md)
        time.sleep(min(poll, max(0.001, (secs - p.spent())
                                 / (GUEST_PACE or 4.5))))
    p.done("guest_sleep")
    return p.spent()


def _gaplog(m, since, quiet, run):
    """A `settle` round in which the screen CHANGED - and how much stillness
    that change INTERRUPTED.

    Under OS88_WAITLOG only, and `run` is the number that decides `stable`.
    `stable` consecutive identical captures `quiet` apart is the signal, so
    the question "is stable=2 earning its keep, or is it pure floor?" is
    exactly "does a change ever arrive after run >= 1?" - after the screen
    has already held still for one whole `quiet`. If it never does, the
    second round is 100% margin on every settle in the suite; if it does,
    cutting it would end settles mid-repaint. Nothing here had ever measured
    it; the pair was chosen.
    """
    try:
        with open(WAITLOG, "a") as f:
            f.write("gap\t%s\t%.2f\t%.2f\t%.3f\tchange after run=%d "
                    "(quiet=%g)\n"
                    % (_caller(), 0.0, time.time() - since, 0.0, run, quiet))
    except OSError:
        pass


def _vga_paused(m, fn):
    """Run `fn()` with the machine paused, resuming only if it was running."""
    run = m.cmd(cmd="status").get("state") == "running"
    m.pause()
    try:
        return fn()
    finally:
        if run:
            m.run()


def vga_lines(m):
    """The scan lines MartyPC's VGA is PROGRAMMED to display, off the card's
    registers: (Misc Output's sync-polarity lines, the CRTC's Vertical
    Display End + 1).  Mode 11h or 12h answers (480, 480), mode 6 or 13h
    (400, 400).  Paused across the reads, every index register put back, so a
    guest caught between an index write and its data write sees nothing."""
    def rd():
        misc = m.inb(0x3CC)
        ci = m.inb(0x3D4)
        m.outb(0x3D4, 0x07)
        ovf = m.inb(0x3D5)
        m.outb(0x3D4, 0x12)
        vde = m.inb(0x3D5) | (ovf & 2) << 7 | (ovf & 0x40) << 3
        m.outb(0x3D4, ci)
        return misc, vde
    misc, vde = _vga_paused(m, rd)
    return {0xC0: 480, 0x40: 400, 0x80: 350}.get(misc & 0xC0, 768), vde + 1


def vga_relatch(m):
    """MARTYPC'S VGA APERTURE RATCHET, and the host-side cure for it.

    marty_core's `update_clock` (devices/vga/mod.rs), run at every vsync,
    CLAMPS each display aperture's height to the lines the Misc Output sync
    polarity names and never raises it again: the apertures are reset to full
    height only when a CLOCK change is pending - a Sequencer Clocking Mode
    write, or a Misc Output write that changes the clock select.  A mode set
    from mode 6 or 13h (400-line sync) to 11h or 12h (480) keeps the 25MHz
    clock, so the Misc write that brings the 480-line polarity pends nothing,
    and the VGA BIOS writes the Sequencer FIRST and Misc Output LAST (after
    the Graphics Controller and the CRTC).  A vsync between the two - about
    a third of the phases on the 4.77MHz XT, interrupts on or off - resets
    the apertures and clamps them with the OLD polarity, and the raster stays
    640x400 for good while every register says 480.  A real VGA has no
    aperture: the monitor follows the sync.  SPEC.md 39.35 *Testing* records
    it (a boot sector doing only `int 10h` 6 -> 11h reproduces it, and a
    stuck set and a good one read register for register the same).

    So: when the card is PROGRAMMED for more lines than the raster shows
    (`vga_lines` agreeing with itself), rewrite Sequencer register 1 with its
    own value - nothing on the card changes, and the emulator re-derives its
    apertures at the next vsync.  Returns None when there was nothing to do,
    else (the programmed lines, the stuck raster height).  MartyPC only."""
    h = m.fbuf()[1]
    sync, vde = vga_lines(m)
    if not (sync == vde and h < vde):
        return None

    def poke():
        si = m.inb(0x3C4)
        m.outb(0x3C4, 1)
        m.outb(0x3C5, m.inb(0x3C5))
        m.outb(0x3C4, si)
    _vga_paused(m, poke)
    return vde, h


def quiesce(m, read, guest=0.5, stable=2, budget=30.0,
            what="the guest state to stop changing"):
    """`settle`, but on a FEW BYTES OF THE GUEST instead of the whole screen.

        os88marty.quiesce(m, lambda: dispcalc.shown(m, seg, cal))

    Same signal - `stable` identical readings a fixed interval apart - and
    the same guarantee, applied to the thing the caller is actually about to
    read. What changes is the price, and it changes by an order of magnitude:

      * a screen settle transfers a framebuffer per sample and must prove
        stillness over `stable * quiet` = **2.0 HOST seconds** before it can
        return (docs/plans/SOAK-PARALLEL.md 11.2, where the gap log says that pair
        cannot come down);
      * this reads a handful of bytes and proves it over `stable * guest`
        GUEST seconds - 1.0 by default, which on a box running the guest at
        3.5x is 0.3 host seconds, and the SAME amount of the machine's own
        work whatever else the box is doing.

    It is also STRICTER about the thing that matters. A screen settle can be
    satisfied by a screen that happens to be still and can be defeated by an
    animation somewhere else on it; a settle on the composition buffer a test
    is about to read cannot be either.

    **Do not reach for it when the next thing is a PIXEL comparison** - there
    it is the screen that has to be still, and `settle` is the right tool.
    Reach for it when the next line reads guest memory, which in this suite
    is most of them.

    `read` may answer anything comparable with `==` and must not raise; a read
    that can fail mid-navigation should catch and answer a sentinel of its
    own, because an exception here is the caller's, not a "still changing".
    """
    prog = _Progress(m, what, budget)
    last, run = object(), 0
    if _settle_det_ok(m):
        # AS SETTLE (SETTLE_DET): read a PAUSED guest, then run exactly
        # `guest` of its time, so two readings are a fixed guest interval
        # apart and a value that moves on a guest clock is sampled at the
        # same guest moments on any box. Resumed at the end.
        m.pause()
        resume = True
        try:
            while True:
                prog.check()
                cur = read()
                run = run + 1 if cur == last else 0
                if run >= stable:
                    prog.done("quiesce")
                    return cur
                last = cur
                _gadvance(m, guest)
        except _SettleStopped:
            resume = False
            raise
        finally:
            if resume:
                m.run()
    while True:
        cur = read()
        run = run + 1 if cur == last else 0
        if run >= stable:
            prog.done("quiesce")
            return cur
        last = cur
        c0 = prog._cycles()
        while (prog._cycles() - c0) / GUEST_HZ < guest:
            prog.check()
            time.sleep(0.01)
        prog.check()


HEAP_STEP = 20000               # cycles an advance while a compaction runs
HEAP_MOST = 2000                # ...and how many: ~8.4 guest seconds


def heap_read(m, read, what="a heap snapshot"):
    """Answer `read(m)` off a guest that is PAUSED and NOT COMPACTING.

        base, val = os88marty.heap_read(m, lambda mm: (seg(mm), byte(mm)))

    **A HEAP ADDRESS AND THE BYTES IT NAMES ARE TWO READS**, and the guest
    runs between them. A region, a driver image and every movable claim MOVE
    under the compactor (SPEC.md 66) at any arena claim, so a row that takes
    a segment out of one table and then reads through it can be told the old
    base and handed whatever the move left there - a heap block copied down
    is not scrubbed, so the stale read decodes as plausible rubbish rather
    than as an error. How often that window is hit is a property of the BOX:
    every debug round trip is longer on a loaded host and the guest runs on
    across it, so a row that passed alone read a torn pair in a four-lane
    soak (call5's `[dos_exit]` read 161 through a base the move had just
    retired; dosest found SOUND.DRV's claim "nowhere").

    So the guest is stopped for the whole of `read`, and `[mem_cp_busy]` -
    up for the entire pass, copies and relocation procs alike - must be clear
    first: a stop that lands mid-pass is stepped on in HEAP_STEP-cycle
    advances until the pass is over. A kernel with no compactor has no such
    word and is read at once. The guest resumes only if it was running.

    Inside a bp_trace block the pump owns the stops and a pause from here
    would take them from it, so there the snapshot is taken running and
    repeated until two agree with the compactor idle either side - weaker,
    but never a torn pair the caller is told is consistent.
    """
    if _is_qemu(m):
        import os88qemu
        return os88qemu.heap_read(m, read, what)
    busy = _busy_addr(m)

    def idle():
        return busy is None or not m.read(busy, 1)[0]

    if getattr(m, "_pumping", 0):
        prog = _Progress(m, what, 30.0)
        last = object()
        while True:
            if idle():
                cur = read(m)
                if idle() and cur == last:
                    return cur
                last = cur
            prog.check()
            time.sleep(0.01)
    was = m.status().get("state") == "running"
    m.pause()
    try:
        for _ in range(HEAP_MOST):
            if idle():
                return read(m)
            m.advance(cycles=HEAP_STEP)
        raise MartyError("%s: the heap compactor was still running after %d "
                         "guest cycles ([mem_cp_busy] never cleared)"
                         % (what, HEAP_MOST * HEAP_STEP))
    finally:
        if was:
            m.run()


def _busy_addr(m, sym=None):
    """The flat address of [mem_cp_busy], or None on a kernel that has no
    compactor (kern_small: OS88_COMPACT is KERN_BIG only), cached on `m`."""
    busy = getattr(m, "_heap_busy_sym", False)
    if busy is False:
        try:
            busy = (sym or m.sym)("mem_cp_busy")
        except (Exception, SystemExit):                     # noqa: BLE001
            busy = None
        try:
            m._heap_busy_sym = busy
        except AttributeError:
            pass
    return busy


def _is_qemu(m):
    """A QEMU driver object (an `hmp` and a `read`, no cycle clock) rather
    than a Marty - tests/os88qemu.py carries the twin of everything below."""
    return hasattr(m, "hmp") and not hasattr(m, "advance")


# =============================================================================
# READING A PACKAGE'S (OR A DRIVER'S) MEMORY BY ITS BASE - ONE SNAPSHOT
# =============================================================================
#
# **THE BASE AND THE BYTES IT NAMES ARE ONE READ, OR THEY ARE A TORN PAIR.**
# A package's region, a driver image and every movable claim MOVE under the
# compactor (SPEC.md 66), and the order inside a pass is fixed: `mem_bcopy`
# copies the bytes FIRST, and only `mem_reloc_call` after it rewrites the
# records that name the block - W_SEG in a window record, DRVR_SEG in drv_tab,
# MC_BASE in mem_tab. In between (call5 measured ~400k cycles, dirwshed 686k,
# ~144 ms of guest) the record still names the OLD base and the old bytes are
# already somebody's shifted copy. A row that reads the record and then reads
# through it as a second round trip, with the guest running in between, lands
# there now and then - more often on a loaded box, where every round trip is
# longer - and is handed plausible rubbish: call5's exit code 161, dirwshed's
# 29,888 KB arena, dosest's driver claim "nowhere".
#
# seg_snap() is the one place that is solved. It reads the base word, the
# spans through it, then [mem_cp_busy] and the base word AGAIN - in that
# order, and the order is the proof: if the compactor is idle at the second
# look and the base has not changed, no pass that moved this block overlapped
# the span reads (one still mid-copy reads busy; one that finished has
# rewritten the record). The spans and the two checks go as ONE pipelined
# round trip (`batch`), and the first base read is the base the word was last
# verified at, so an unloaded read is ONE round trip once the block has been
# seen (two the first time - the naive pair's cost) and the guest is never
# paused. Only a read that saw the
# compactor busy, or the base move under it, falls back to heap_read's
# paused, stepped-until-idle snapshot. Reading [mem_cp_busy] FIRST instead, as
# the obvious version would, is NOT sound: idle, base, then a pass copies,
# then the bytes - and a second base read still names the old block.
#
# WRITES ARE ALWAYS PAUSED. A torn write is not a wrong answer, it is a byte
# stored into whatever now occupies the old base - so pkg_write/drv_write go
# straight to heap_read's stopped, compactor-idle guest.

SNAP_TRIES = 2                  # optimistic attempts before pausing


def _u16(b, i=0):
    return b[i] | (b[i + 1] << 8)


def _flat(seg):
    return seg << 4


def _linf(m, base):
    """The segment -> flat function for `m`: `base` (or `seg << 4`), except
    on a kern_mega machine (tools/os88megacommon.py's MegaMixin), where a
    kernel word names an LDT SELECTOR and its descriptor's base is the
    answer - drv_base's HMA sum included, the descriptor already holding
    it. A value that is no selector falls back to `base`."""
    b = base or _flat
    sel = getattr(m, "selector", None)
    if sel is None:
        return b

    def f(s):
        d = sel(s)
        return d[0] if d else b(s)
    return f


def seg_snap(m, word, spans, base=None, what="a read through a heap base",
             sym=None, step=True):
    """(seg, [bytes, ...]) - the segment the kernel word at flat `word` names
    and the `spans` [(off, n), ...] read through it, as ONE consistent
    snapshot: never bytes from a base the compactor has already retired.

        seg, (a, b) = os88marty.seg_snap(m, rec + W_SEG, [(0x120, 2), (8, 2)])

    `base(seg)` turns the segment into the flat address the offsets are
    relative to - `seg << 4` by default, os88geom.drv_base for a driver row
    (an HMA image's offsets start at SEG:DRV_HMA_ORG). A word reading 0 (the
    window closed, the driver unloaded) answers (0, None).

    `step=False` is for the IMPLICIT readers (Marty.readseg on a LiveSeg,
    os88geom.windows, os88ui's listings): a guest the CALLER has stopped
    inside a pass - a row holding a breakpoint in the compactor - is not
    stepped out of it behind the caller's back; the read is answered as the
    machine stands, which is all a stopped machine can say. An explicit
    pkg_read/seg_snap steps the pass out, as heap_read does.

    Costs one round trip when nothing is moving (two the first time a word is
    read: the naive pair's cost), and pauses
    the guest only when a compaction was caught in flight. A QEMU driver
    object takes tests/os88qemu.py's twin.
    """
    if _is_qemu(m):
        import os88qemu
        return os88qemu.seg_snap(m, word, spans, base, what, step)
    lin = _linf(m, base)
    spans = [(int(o), int(n)) for o, n in spans]
    busy = _busy_addr(m, sym)
    piped = hasattr(m, "batch") and all(n <= 0x10000 for _, n in spans)
    # THE LAST BASE THIS WORD WAS VERIFIED AT stands in for the first read:
    # the after-check compares against it exactly as against a fresh one (a
    # pass that moved the block since reads a different word; one in flight
    # reads busy), so a steady-state read is ONE round trip - cheaper than
    # the naive pair. A wrong guess costs one retry with a fresh read.
    guess = getattr(m, "_snap_guess", None)
    if guess is None and piped:
        guess = {}
        try:
            m._snap_guess = guess
        except AttributeError:
            guess = None
    for k in range(SNAP_TRIES + 1):
        seg = (guess or {}).pop(word, 0) if k == 0 and busy is not None \
            and piped else 0
        if not seg:
            seg = _u16(m.read(word, 2))
        if not seg:
            return 0, None
        if busy is None:                    # no compactor: nothing moves
            return seg, [m.read(lin(seg) + o, n) for o, n in spans]
        if piped:
            r = m.batch([{"cmd": "read", "addr": lin(seg) + o, "len": n}
                         for o, n in spans]
                        + [{"cmd": "read", "addr": busy, "len": 1},
                           {"cmd": "read", "addr": word, "len": 2}])
            got = [bytes.fromhex(x["data"]) for x in r]
            out, b, s1 = got[:-2], got[-2][0], _u16(got[-1])
        else:
            out = [m.read(lin(seg) + o, n) for o, n in spans]
            b = m.read(busy, 1)[0]
            s1 = _u16(m.read(word, 2))
        if not b and s1 == seg:
            if guess is not None:
                guess[word] = seg
            return seg, out
        if b:                               # a pass in flight: stop it out
            break
    if not step and _held(m):
        return seg, out

    def snap(mm):
        s = _u16(mm.read(word, 2))
        return (s, [mm.read(lin(s) + o, n) for o, n in spans] if s else None)
    return heap_read(m, snap, what)


def _held(m):
    """Is the CALLER holding this machine stopped (not a bp_trace pump)?"""
    if _is_qemu(m):
        return "running" not in m.hmp("info status")
    if getattr(m, "_pumping", 0):
        return False
    return m.status().get("state", "running") != "running"


def table_snap(m, at, n, take, segs=None, what="a read through a kernel table",
               first=None, sym=None, step=True):
    """seg_snap for a whole kernel TABLE whose rows name segments: answers
    `take(m, raw)` - which may read through any segment in `raw`, the `n`
    bytes at flat `at` - with the same after-check: [mem_cp_busy] and the
    table again in one round trip, and `segs(raw)` (default: all of it)
    unchanged. Otherwise taken off a paused, compactor-idle guest. `first`
    is the table already read, which saves its round trip; `step` is
    seg_snap's.

        titles = os88marty.table_snap(m, S("wm_wins"), MAX_WIN * WIN_SIZE,
                                      lambda mm, raw: [...], segs=W_SEGs)
    """
    key = segs or (lambda raw: raw)
    if _is_qemu(m):
        import os88qemu
        busy = os88qemu._busy(m)
    else:
        busy = _busy_addr(m, sym)
    for _ in range(SNAP_TRIES):
        raw = first if first is not None else m.read(at, n)
        first = None
        val = take(m, raw)
        if busy is None:
            return val
        if hasattr(m, "batch") and n <= 0x10000:
            r = m.batch([{"cmd": "read", "addr": busy, "len": 1},
                         {"cmd": "read", "addr": at, "len": n}])
            b, raw1 = bytes.fromhex(r[0]["data"])[0], bytes.fromhex(
                r[1]["data"])
        else:
            b, raw1 = m.read(busy, 1)[0], m.read(at, n)
        if not b and key(raw1) == key(raw):
            return val
        if b:
            break
    if not step and _held(m):
        return val                      # the caller holds it mid-pass
    return heap_read(m, lambda mm: take(mm, mm.read(at, n)), what)


def seg_write(m, word, off, data, base=None,
              what="a write through a heap base"):
    """Write `data` at offset `off` of the block the kernel word at `word`
    names, on a PAUSED guest with the compactor idle (a torn write corrupts
    whoever holds the old base). Answers the segment written, 0 for none."""
    lin = _linf(m, base)

    def put(mm):
        s = _u16(mm.read(word, 2))
        if s:
            mm.write(lin(s) + off, bytes(data))
        return s
    return heap_read(m, put, what)


def _S(m, sym=None):
    """The symbol resolver: the caller's, the Marty's own, or os88sym's for
    a QEMU object that carries none."""
    if sym is not None:
        return sym
    if hasattr(m, "sym"):
        return m.sym
    import os88sym
    return os88sym.linear


def _winword(m, win, sym=None):
    """The flat address of window `win`'s W_SEG - `win` an os88geom.Win, an
    os88ui window (anything with `.i`) or a slot number."""
    import os88geom
    i = win.i if hasattr(win, "i") else int(win)
    return _S(m, sym)("wm_wins") + i * os88geom.WIN_SIZE + os88geom.W_SEG


def _drvword(m, row, sym=None):
    import os88geom
    return (_S(m, sym)("drv_tab") + int(row) * os88geom.DRVR_SIZE
            + os88geom.DRVR_SEG)


def _wname(win):
    return getattr(win, "i", win)


def pkg_seg(m, win, sym=None):
    """The segment window `win`'s package runs in, NOW. For printing, or a
    breakpoint on its code - never to read through as a second step: that is
    exactly the torn pair. Read with pkg_read/Pkg instead."""
    return _u16(m.read(_winword(m, win, sym), 2))


def pkg_reads(m, win, spans, sym=None):
    """[bytes, ...] - each (off, n) of `spans` in window `win`'s package
    segment, all from one snapshot (seg_snap). Raises if the window has no
    package segment (closed, or a kernel window)."""
    seg, out = seg_snap(m, _winword(m, win, sym), spans,
                        what="window %s's package" % _wname(win), sym=sym)
    if not seg:
        raise MartyError("window %s has no package segment (W_SEG = 0): it "
                         "closed, or it is a kernel window" % _wname(win))
    return out


def pkg_read(m, win, off, n, sym=None):
    """`n` bytes at offset `off` of window `win`'s package segment - the base
    and the bytes in one compactor-safe snapshot. Offsets are the package's
    own (org 0): a bss variable is the image size plus its bss offset."""
    return pkg_reads(m, win, [(off, n)], sym)[0]


def pkg_write(m, win, off, data, sym=None):
    """Write into window `win`'s package segment on a paused, compactor-idle
    guest. Raises if the window has no package segment."""
    s = seg_write(m, _winword(m, win, sym), off, data,
                  what="window %s's package" % _wname(win))
    if not s:
        raise MartyError("window %s has no package segment to write"
                         % _wname(win))
    return s


def drv_reads(m, row, spans, sym=None):
    """[bytes, ...] through drv_tab row `row`'s segment, in one snapshot, at
    the driver's own (org 0) offsets - os88geom.drv_base resolves an HMA
    image. Raises if the row is not loaded."""
    import os88geom
    seg, out = seg_snap(m, _drvword(m, row, sym), spans,
                        base=os88geom.drv_base, what="driver row %d" % row,
                        sym=sym)
    if not seg:
        raise MartyError("drv_tab row %d is not loaded (DRVR_SEG = 0)" % row)
    return out


def drv_read(m, row, off, n, sym=None):
    """`n` bytes at offset `off` of the driver drv_tab row `row` names."""
    return drv_reads(m, row, [(off, n)], sym)[0]


def drv_write(m, row, off, data, sym=None):
    """drv_read's write, on a paused, compactor-idle guest."""
    import os88geom
    s = seg_write(m, _drvword(m, row, sym), off, data, base=os88geom.drv_base,
                  what="driver row %d" % row)
    if not s:
        raise MartyError("drv_tab row %d is not loaded to write" % row)
    return s


class Pkg(object):
    """A LIVE view of one package's memory, re-resolved on every access.

        p = os88marty.Pkg(m, w, image=img)      # w: a window, or its slot
        p.word(off); p.byte(off); p.read(off, n); p.write(off, data)
        a, b = p.reads([(off_a, 2), (off_b, 8)])  # one snapshot for both

    Every read is pkg_reads' one compactor-safe snapshot and nothing is
    banked: a row that holds a Pkg across a compaction reads the region where
    it IS, which a `base = W_SEG << 4` taken at the top of a session does not.
    `image` is added to every offset, so a view built with the image size
    takes bss offsets straight from the package's map.
    """

    def __init__(self, m, win, image=0, sym=None):
        self.m, self.win, self.image, self.sym = m, win, int(image), sym

    @property
    def seg(self):
        """The segment now - see pkg_seg for what it must not be used for."""
        return pkg_seg(self.m, self.win, self.sym)

    def reads(self, spans):
        return pkg_reads(self.m, self.win,
                         [(self.image + o, n) for o, n in spans], self.sym)

    def read(self, off, n):
        return self.reads([(off, n)])[0]

    def byte(self, off):
        return self.read(off, 1)[0]

    def word(self, off):
        return _u16(self.read(off, 2))

    def write(self, off, data):
        return pkg_write(self.m, self.win, self.image + off, data, self.sym)


class LiveSeg(int):
    """A segment that is still an int - and also knows the kernel WORD it
    came from, so a helper handed one can re-resolve it per read.

    dispapps.pkg_seg and dosmap.instance answer these. Every existing caller
    that does `seg << 4` or `m.readseg(seg, ...)` keeps exactly the behaviour
    it had (a snapshot of the value); a helper that knows - dosmap.rect,
    dispapps.words, live_reads below - reads through `.word` instead, so a
    segment a row BANKED across a compaction still reads the block where it
    is now, in one snapshot.
    """

    def __new__(cls, seg, m, word, base=None):
        o = int.__new__(cls, seg)
        o.m, o.word, o.base = m, word, base
        return o

    def reads(self, spans):
        seg, out = seg_snap(self.m, self.word, spans, self.base, step=False)
        if not seg:
            raise MartyError("the block named by kernel word %05X is gone (it "
                             "reads 0): its window closed or its driver "
                             "unloaded" % self.word)
        return out

    def read(self, off, n):
        return self.reads([(off, n)])[0]

    def write(self, off, data):
        """`data` at `off` of the block where it is NOW, paused and idle."""
        if not seg_write(self.m, self.word, off, data, self.base):
            raise MartyError("the block named by kernel word %05X is gone - "
                             "nothing to write" % self.word)


def pkg_live(m, win, sym=None):
    """Window `win`'s package segment as a LiveSeg: an int (the segment now)
    whose .read/.reads/.write go through the window record each time, in one
    compactor-safe snapshot. The drop-in for `seg = W_SEG` in a row that then
    does `m.readseg(seg, ...)`: make that `seg.read(...)`."""
    word = _winword(m, win, sym)
    return LiveSeg(_u16(m.read(word, 2)), m, word)


def live_reads(m, seg, spans):
    """`spans` through `seg`: one snapshot when `seg` is a LiveSeg, plain
    reads otherwise (an int carries no word to re-check against)."""
    if isinstance(seg, LiveSeg):
        return seg.reads(spans)
    lin = _linf(m, None)
    return [m.read(lin(int(seg)) + o, n) for o, n in spans]


BIOS_KBUF = 0x41A              # 0040:001A/001C - the BIOS key ring's head, tail
UI_T_STATE = 0                  # kernel/sched.inc: T_STATE, and task 0 IS ui_task
UI_ASLEEP = 2                   # ...whose value 2 means "sleeping"


def _ktick(m):
    """The kernel's own tick word, [ticks] - which only moves while THIS
    kernel's IRQ0 handler is running."""
    a = getattr(m, "_ktick_sym", None)
    if a is None:
        a = m._ktick_sym = m.sym("ticks")
    b = m.read(a, 2)
    return b[0] | (b[1] << 8)


def _ui_lastt(m):
    """[ui_lastt]: the [ticks] value ui_task's last pass saw (kernel/ui.inc's
    .posted_done). Asleep with this equal to [ticks] is that tick's pass
    FINISHED - ui_task sleeps only at .idle, after the whole pass."""
    a = getattr(m, "_ui_lastt_sym", None)
    if a is None:
        a = m._ui_lastt_sym = m.sym("ui_lastt")
    b = m.read(a, 2)
    return b[0] | (b[1] << 8)


def _ui_mark(m):
    """settle's short-window test: (drive reads, kernel tick) if `ui_idle`
    holds, else None. Anything that cannot be read - a map that does not
    describe the running kernel, a kern_dos that has overwritten it - is None,
    which is the full window and the old behaviour.

    THE TICK IS THE LIVENESS PROOF. A warm reboot does not clear RAM, so
    through the POST that follows one the previous kernel's bytes are still
    there and still read "asleep, nothing queued" - and the screen is still,
    too. What is NOT there is the kernel's IRQ0 moving [ticks], so an
    interval only counts as a short one if the tick moved across it
    (`_ui_same`)."""
    if not SETTLE_UI:
        return None
    try:
        if not ui_idle(m):
            return None
        return (m.disk().get("reads"), _ktick(m))
    except Exception:
        return None


def _ui_same(a, b):
    """Two `_ui_mark`s an interval apart: the drive did not move and the
    kernel's clock did."""
    return (a is not None and b is not None and a[0] == b[0]
            and a[1] != b[1])


def ui_idle(m, lock=True):
    """True when the UI TASK HAS FINISHED WITH EVERYTHING IT WAS GIVEN.

    `lock=False` skips the gfx lock: for a package whose WORKER draws all the
    time (a game), where the lock is almost never free but ui_task's own
    pass - the drag, the click - is finished all the same.

    Five bytes, and each one names a thing that could still be pending:

      * task 0's T_STATE is 2, SLEEPING - ui_task only sleeps at its `.idle`,
        after a whole pass has dispatched, drawn and done its deferred work
        (kernel/ui.inc). A wake sets it back to 1 FROM THE ISR, in the same
        routine that posts the event (sch_wake_ui), so there is no window in
        which an input has arrived and this still reads 2;
      * `evq_count` is 0 - no event is queued behind the one just handled;
      * `sch_uiwake` is 0 - no wake is waiting to be spent;
      * `gfx_lock_flag` is 0 - nobody, worker or UI, is mid-draw;
      * the BIOS key ring is empty.

    The reads are separate, and that is safe in the one direction that
    matters: anything arriving between two of them makes a LATER read answer
    busy, so a race can only make this say "not yet", never "done" early.

    Under `make NOUIBLOCK=1` ui_task spins instead of sleeping, T_STATE never
    reads 2 and this never answers True - use `settle` there.
    """
    a = getattr(m, "_ui_idle_syms", None)
    if a is None:
        a = m._ui_idle_syms = (m.sym("sch_tasks") + UI_T_STATE,
                               m.sym("evq_count"), m.sym("sch_uiwake"),
                               m.sym("gfx_lock_flag"))
    got = _reads1(m, ((a[0], 1), (a[1], 1), (a[2], 1), (a[3], 1),
                      (BIOS_KBUF, 4)))
    if got is not None:                 # one pipelined round trip, not five
        st, q, wk, lk, kb = got
        return (st[0] == UI_ASLEEP and not q[0] and not wk[0]
                and not (lock and lk[0]) and kb[0:2] == kb[2:4])
    if m.read(a[0], 1)[0] != UI_ASLEEP:
        return False
    if (m.read(a[1], 1)[0] or m.read(a[2], 1)[0]
            or (lock and m.read(a[3], 1)[0])):
        return False
    kb = m.read(BIOS_KBUF, 4)
    return kb[0:2] == kb[2:4]


def _reads1(m, spans):
    """Several short guest reads in ONE pipelined round trip (`Marty.batch`),
    or None where that is not on offer - another backend's object, or a
    server too old to pipeline - and the caller reads them one at a time.
    Each span stays under 64KB. soak-speed-2/core.md: ui_done's poll was
    five to ten serial round trips a look."""
    if not isinstance(m, Marty):
        return None
    if m._pipeline is False:
        return None
    try:
        out = m.batch([{"cmd": "read", "addr": a, "len": n} for a, n in spans])
    except MartyError:
        return None
    return [bytes.fromhex(r["data"]) for r in out]


def ui_done(m, what="the UI to finish with that input", hold=0.06,
            limit=60.0, cap=None, lock=True):
    """Run until `ui_idle` is true, at least `hold` guest seconds and one kernel
    tick after it was first seen true, with no disk read in between and
    ui_task's pass for the CURRENT tick finished ([ui_lastt] = [ticks]) - and
    answer the guest seconds that took. ui_task may be busy inside that
    window: its own tick wake makes it ready every tick, and beside a worker
    that draws all the time it waits out the worker's frame before it runs.

    This is what a fixed pause after a click or a key was standing in for.
    `pace(m, 2.5)` spends eleven guest seconds whether the handler took two
    milliseconds or two seconds; this ends when the machine says the input is
    dealt with - which after a window raise is a few hundred guest
    milliseconds, and after a folder open is however long the drive takes.

    The HOLD is about one tick, which is long enough for ui_task's per-tick
    wake to have come and gone at least once: a handler that armed a
    one-tick follow-up is seen, and a disk read in flight (the drive, not
    the lock, is what a load is) is caught by the read count. A deferred
    action scheduled SECONDS out - a package's own one-shot timer - is not,
    and a caller expecting one waits on the state it produces instead.

    Pixels are finished too, for the framebuffer: every repaint happens
    inside a pass, under the lock. What is NOT promised is the rendered glass
    of the emulator's display, which lags the framebuffer by up to a frame -
    `settle` is still the tool when the next read is `display_buf()`.

    `cap` makes it a BOUNDED pause instead of a wait: after `cap` guest
    seconds it returns quietly whether or not the UI went idle. That is
    os88mouse's default click, which used to pace a fixed `cap` and now ends
    early whenever the machine says it can - so no caller ever waits longer
    than it did, and a game whose worker keeps the lock busy gets exactly the
    old pause.

    `lock=False` (ui_idle's) is for a worker that draws ALL the time: the
    pass is over without the lock ever being seen free, and the framebuffer
    is then NOT promised finished - settle before a capture.
    """
    idle = (lambda mm: ui_idle(mm, False)) if not lock else ui_idle
    if not lock:
        idle._ui_lock = False           # (for _ui_settled1's batched look)
    prog = _Progress(m, what, limit * GUEST_BUDGET_RATIO)
    c0 = r0 = k0 = None
    while True:
        # THE CLOCK IS READ HERE, EVERY PASS. `spent()` is only as fresh as the
        # last `check()`, and the commonest way round this loop calls none: a
        # busy blip breaks the hold on its first poll, the next poll finds the
        # UI idle again so the busy loop is skipped, and the hold breaks again.
        # Without this the cap AND the budget were tested against the clock as
        # it stood when the wait began - a Gorillas key capped at 0.5 guest
        # seconds ran 67, ending only when a hold survived the host's polls by
        # luck, which is host timing deciding a guest wait.
        prog.check()
        if cap is not None and prog.spent() >= cap:
            return prog.spent()
        while not idle(m):
            if cap is not None and prog.spent() >= cap:
                return prog.spent()
            st = m.status()
            if st["state"] != "running" and not getattr(m, "_pumping", 0):
                raise MartyError(
                    "waited %.1f guest seconds for %s, but the guest is %r at "
                    "%04X:%04X and is not executing"
                    % (prog.spent(), what, st["state"], st["cs"], st["ip"]))
            prog.check()
            time.sleep(0.005)
        # THE HOLD IS A STATE, NOT A STREAK. It used to need ui_idle to read
        # true at EVERY host poll from its first sighting until a tick had
        # passed - and ui_task's own tick wake makes it READY at every tick
        # whether or not anything is owed. On a bare desktop it runs at once
        # and sleeps again inside a millisecond, so no poll ever saw it. Beside
        # a worker that draws every frame (Missile, on dispmcfs) the round
        # robin hands the CPU to the WORKER first and ui_task waits out its
        # frame - MEASURED at ~25 ms of every 55, ready and not running, with
        # no event queued and no wake owed. Any poll inside that window broke
        # the streak and the next tick broke the next one, so whether the
        # wait ended at all was decided by where the host's polls happened to
        # land: 3,000 tries in 180 guest seconds without one, on a loaded box.
        #
        # What the streak was standing in for is now READ: ui_task stamps
        # [ui_lastt] with [ticks] on the first pass after each tick, and
        # sleeps only at .idle, after a whole pass - so asleep with
        # [ui_lastt] = [ticks] is "the pass for the current tick is FINISHED",
        # exactly, at whatever moment it is read. The window opens at the
        # first idle sighting and is NOT reset by ui_task being busy inside
        # it - only by a disk read, which is a load still moving.
        if c0 is None or m.disk().get("reads") != r0:
            c0 = prog._cycles()
            r0, k0 = m.disk().get("reads"), _ktick(m)
        # At least `hold` guest seconds AND one kernel tick: the tick is
        # ui_task's own periodic wake having come and gone, and the proof
        # that it is THIS kernel's bytes being read (see `_ui_mark`).
        prog.check()                    # (its status IS the clock read:
        if (prog.last_c - c0) / GUEST_HZ < hold:    # one round trip, not 2)
            time.sleep(0.005)
            continue
        got = _ui_settled(m, idle, k0, r0)
        if got:
            prog.done("ui_done")
            return prog.spent()
        if got is None:                 # a disk read: the window starts again
            c0 = None
        time.sleep(0.005)


# THE CONFIRMATION IS READ ON A STOPPED GUEST, AND STEPPED IN GUEST TIME.
# Five reads taken on a running machine are five instants, and MartyPC serves a
# request at its own cadence - so a poll loop falls into step with anything
# periodic in the guest and stays there. MEASURED beside Missile (dispmcfs):
# the tick read and [ui_lastt] came back from the idle half of the tick and the
# T_STATE read after them from the busy half, sixty polls running, every one -
# a check that could have passed at half of all instants passed at none,
# because it was never asked at the other half. Stopped, the bytes are one
# instant; stepped, the instants are the GUEST's and an eighth of a tick apart,
# so three ticks of them cannot all land in a window that is ~25 ms of 55.
_UI_STEP = 65536 * 4 // 8              # cycles: an eighth of a tick (65,536
_UI_STEPS = 24                          # PIT counts, 4 CPU clocks each) - and
                                        # 24 of them are three ticks


_SLOW = object()


def _ui_settled1(m, idle, k0, r0):
    """`_ui_settled`'s look as ONE pipelined round trip - the drive's read
    count, [ticks], [ui_lastt] and ui_idle's five spans in one `batch` (eight
    serial round trips before; soak-speed-2/core.md). The guest is PAUSED
    around every look but the pump's, so the values are the same ones the
    serial reads saw. `_SLOW` where it is not on offer: not a Marty, a
    server that does not pipeline, an `idle` that is not one of ui_done's
    two, or a symbol not resolved yet - the caller then reads serially."""
    if not isinstance(m, Marty) or not m._pipeline:
        return _SLOW
    lock = getattr(idle, "_ui_lock", None)
    if idle is ui_idle:
        lock = True
    a = getattr(m, "_ui_idle_syms", None)
    kt = getattr(m, "_ktick_sym", None)
    lt = getattr(m, "_ui_lastt_sym", None)
    if lock is None or a is None or kt is None:
        return _SLOW
    if lt is None:
        lt = m._ui_lastt_sym = m.sym("ui_lastt")
    rd = [(kt, 2), (lt, 2), (a[0], 1), (a[1], 1), (a[2], 1), (a[3], 1),
          (BIOS_KBUF, 4)]
    try:
        out = m.batch([{"cmd": "disk"}] +
                      [{"cmd": "read", "addr": x, "len": n} for x, n in rd])
    except MartyError:
        return _SLOW
    if out[0].get("reads") != r0:
        return None
    b = [bytes.fromhex(r["data"]) for r in out[1:]]
    k = b[0][0] | (b[0][1] << 8)
    if k == k0 or (b[1][0] | (b[1][1] << 8)) != k:
        return False
    st, q, wk, lk, kb = b[2:]
    return (st[0] == UI_ASLEEP and not q[0] and not wk[0]
            and not (lock and lk[0]) and kb[0:2] == kb[2:4])


def _ui_settled(m, idle, k0, r0):
    """True when ui_task's pass for the current tick is FINISHED, a tick later
    than `k0`, with no read since `r0`; False when three ticks of guest time
    stepped on a stopped machine never showed it; None when a disk read moved.
    Under a breakpoint pump the guest is not ours to stop, so it is one
    snapshot taken running."""
    def ok():
        got = _ui_settled1(m, idle, k0, r0)
        if got is not _SLOW:
            return got
        if m.disk().get("reads") != r0:
            return None
        k = _ktick(m)
        return k != k0 and _ui_lastt(m) == k and idle(m)
    if getattr(m, "_pumping", 0):
        return ok()
    m.pause()
    try:
        for _ in range(_UI_STEPS):
            got = ok()
            if got or got is None:
                return got
            m.advance(cycles=_UI_STEP)
        return ok()
    finally:
        m.run()


def _ui_asleep(m):
    """ui_task asleep at `.idle` with no event queued and no wake pending -
    `ui_idle` WITHOUT the gfx lock and the key ring."""
    a = getattr(m, "_ui_idle_syms", None)
    if a is None:
        a = m._ui_idle_syms = (m.sym("sch_tasks") + UI_T_STATE,
                               m.sym("evq_count"), m.sym("sch_uiwake"),
                               m.sym("gfx_lock_flag"))
    got = _reads1(m, ((a[0], 1), (a[1], 1), (a[2], 1)))
    if got is not None:                 # one round trip (soak-speed-2/core)
        return got[0][0] == UI_ASLEEP and not got[1][0] and not got[2][0]
    return (m.read(a[0], 1)[0] == UI_ASLEEP and not m.read(a[1], 1)[0]
            and not m.read(a[2], 1)[0])


def ui_passed(m, cap=0.5, what="ui_task to finish its pass"):
    """Run until ui_task has finished the pass it is in (`_ui_asleep`), at most
    `cap` guest seconds, and answer the guest seconds spent. `ui_done` for a
    package that draws on every tick, whose lock is never idle for a whole
    tick: the pass that handled an input is over, which is what a following
    breakpoint-armed input or a state read needs."""
    prog = _Progress(m, what, 60.0 * GUEST_BUDGET_RATIO)
    while not _ui_asleep(m):
        prog.check()
        if prog.spent() >= cap:
            return prog.spent()
        time.sleep(0.002)
    prog.done("ui_passed")
    return prog.spent()


def key_taken(m, name, ui=True, cap=0.675, tail=0.0,
              what="the guest to take that key"):
    """Press `name` (`Marty.key`) and return once the guest has TAKEN it, in
    guest seconds - the replacement for `m.key(name); pace(m, .15)`.

    Taken is three facts read off the machine: the BIOS key ring's TAIL moved
    (the keyboard ISR stored the key - MartyPC's keyboard model delivers a
    press some milliseconds after the request), its HEAD caught up (whoever
    reads keys has read it), and, with `ui`, ui_task is asleep with nothing
    queued and no wake pending - the pass that dispatched the key is over.
    The gfx lock is NOT asked, unlike `ui_done`, so a package whose worker
    or tick draws all the time still ends here as soon as its key handler
    has run. `ui=False` is for a consumer that is not ui_task (a fullscreen
    bracket's own loop); `tail` guest seconds are then run after the read so
    the loop gets to act on what it read.

    BOUNDED: after `cap` guest seconds it returns quietly, so a key that never
    reaches the ring (a modifier, a key the kernel's own ISR swallows) costs
    exactly the old pace and never more."""
    t0 = m.read(BIOS_KBUF + 2, 2)
    m.key(name)
    prog = _Progress(m, what, 60.0 * GUEST_BUDGET_RATIO)
    stage = 0
    while True:
        prog.check()
        if prog.spent() >= cap:
            return prog.spent()
        kb = m.read(BIOS_KBUF, 4)
        if stage == 0 and kb[2:4] != t0:
            stage = 1
        if stage == 1 and kb[0:2] == kb[2:4]:
            if not ui:
                break
            stage = 2
        if stage == 2 and _ui_asleep(m):
            break
        time.sleep(0.002)
    if tail > 0:
        c0 = prog._cycles()
        while (prog._cycles() - c0) / GUEST_HZ < tail:
            prog.check()
            time.sleep(0.002)
    prog.done("key_taken")
    return prog.spent()


def text_taken(m, text, ui=True, cap=0.675, what="the guest to take that text"):
    """`m.type_text(text)` and return once the guest has TAKEN every key, in
    guest seconds - `key_taken` for a string, the replacement for
    `m.type_text(t); settle(m)` when what follows is a guest read or a click.

    Typed with the machine PAUSED, so MartyPC's keyboard model queues the
    whole string and none of it is stored before the count starts; then the
    BIOS ring's tail is followed (modulo the ring, 0040:0080/0082) until it
    has moved one entry per character (`type_text` stores one per character:
    a shift is a modifier, not an entry), its head has caught up and, with
    `ui`, `ui_done` - the passes that handled them are over. BOUNDED like
    `key_taken`: `cap` guest seconds a character, then it returns quietly, so
    a key the consumer never reads costs the old pace and never more."""
    def w(a):
        b = m.read(a, 2)
        return b[0] | (b[1] << 8)
    lo, hi = w(0x480), w(0x482)
    size = (hi - lo) if hi > lo else 32
    was = m.status().get("state") == "running"
    m.pause()
    last = w(BIOS_KBUF + 2)
    m.type_text(text)
    m.run()
    n = len(text)
    prog = _Progress(m, what, 60.0 * GUEST_BUDGET_RATIO)
    adv = 0
    while True:
        prog.check()
        if prog.spent() >= cap * max(n, 1):
            return prog.spent()
        kb = m.read(BIOS_KBUF, 4)
        t = kb[2] | (kb[3] << 8)
        if t != last:
            adv += ((t - last) % size) // 2
            last = t
        if adv >= n and kb[0:2] == kb[2:4]:
            break
        time.sleep(0.002)
    if ui:
        ui_done(m, what)
    else:
        prog.done("text_taken")
    if not was:
        m.pause()
    return prog.spent()

def _settle_spent(m, prog, budget, gate, seen, t0):
    """settle's answer to a `_Progress.check` that raised: re-raise a STOPPED
    guest as it is, and say which of three things a SPENT budget was."""
    if prog.spent() <= budget:
        raise                                # the guest stopped: its own
    spent, host = prog.spent(), time.time() - t0
    if gate is not None and seen is not None and not gate(seen):
        raise MartyError(
            "the os8088 desktop never appeared in %.0f GUEST seconds "
            "(%.0fs of host time) - the last screen was %s, against a "
            "desktop's lit menu field, dark rule and visible or auto-hidden dock. "
            "The budget is "
            "the guest's own clock, so this is not the box being busy. "
            "See the MartyPC log." % (spent, host, seen)) from None
    if saver_running(m):
        raise MartyError(
            "the screen was still changing after %.0f GUEST seconds "
            "because SPEC.md 79's SCREEN SAVER IS RUNNING - [blk_on] "
            "is set. It draws, so this can never settle, and anything "
            "else this gate armed is now watching the saver rather "
            "than the machine. launch() turns it off unless the row "
            "passed saver=True; os88marty.no_saver(m) turns it off "
            "by hand." % spent) from None
    raise MartyError(
        "the screen was still changing after %.0f GUEST seconds "
        "(%.0fs of host time at %.2fx real): the machine never "
        "finished booting, or something on it is animating - in which "
        "case pass boot=<seconds> instead. The budget is the guest's "
        "own clock, so a loaded box does not shorten it."
        % (spent, host, prog.rate())) from None


def _settle_det_ok(m):
    """May this settle run its windows as `advance`s (SETTLE_DET)?

    Not under a `bp_trace` pump, which owns the resumes; not on a guest that
    is not RUNNING at entry - the polled path's stall report is the answer
    there, as it always was; and not on a MartyPC recording MARTYPC_WAV whose
    server predates `advance_drains` (an `advance` there drops the capture's
    samples - docs/MARTYPC-DEBUG.md, Audio capture), where the polled path is
    the one that keeps the file whole."""
    if not SETTLE_DET or getattr(m, "_pumping", 0):
        return False
    if getattr(m, "_wav", False) and not getattr(m, "advance_drains", False):
        return False
    try:
        return m.status().get("state", "running") == "running"
    except (MartyError, OSError):
        return False


def _gadvance(m, secs):
    """Run a PAUSED guest exactly `secs` of its own time and leave it paused.
    A breakpoint (or a halt) that ends it early is raised: nothing a settle
    watches can change on a stopped machine, which is what the polled path's
    stall arm said two host seconds later."""
    st = m.advance(cycles=max(1, int(round(secs * GUEST_HZ))))
    state = st.get("state", "paused")
    if state != "paused":
        raise _SettleStopped(
            "the guest STOPPED while a settle/quiesce window was running - it is "
            "%r at %04X:%04X. A breakpoint still armed, or a halted CPU: a "
            "stopped machine can never show a settled screen."
            % (state, st.get("cs", 0), st.get("ip", 0)))
    return st


class _SettleStopped(MartyError):
    pass


def _settle_det(m, quiet, stable, gate, card, prog, budget, t0):
    """`settle`'s loop with every window RUN rather than waited: see
    SETTLE_DET. The guest is paused for the reads, so a capture, the
    `_ui_mark` beside it and the gate all describe ONE guest instant, and the
    window between two captures is exactly the guest time asked for - on an
    idle box, a loaded one, MartyPC, Bochs or 86Box alike. The decision
    (settled or not) is therefore a function of the guest alone. The guest is
    RESUMED at the end, as the polled path leaves it, unless something
    stopped it."""
    per = GUEST_PACE if GUEST_PACE > 0 else 4.5
    m.pause()
    resume = True
    try:
        last, run, seen = None, 0, None
        fast, lastmark, cuts = False, None, 0
        while True:
            try:
                prog.check()
            except MartyError:
                _settle_spent(m, prog, budget, gate, seen, t0)
            try:
                cur = _Screen(m, card, digest=gate is None)
            except MartyError:
                cur = None
            if cur is not None and gate is not None and not gate(cur):
                seen, last, run = cur, None, 0   # not up yet: stillness before
                fast = False                     # the gate means nothing
                _gadvance(m, quiet * per)
                continue
            mark = _ui_mark(m)
            same = (cur is not None and last is not None
                    and cur.bytes == last.bytes
                    and (not fast or _ui_same(lastmark, mark)))
            run = run + 1 if same else 0
            if run >= stable:
                prog.done("settle")
                return time.time() - t0
            last, lastmark = cur, mark
            # the same three windows as the polled path, below
            fast = mark is not None and cuts < SETTLE_UI_CUTS
            if fast:
                _gadvance(m, SETTLE_UI_QUIET)
            elif not SETTLE_UI:
                _gadvance(m, quiet * per)
            else:
                want, spent = quiet * per, 0.0
                while spent < want:
                    step = min(SETTLE_UI_QUIET, want - spent)
                    _gadvance(m, step)
                    spent += step
                    if cuts < SETTLE_UI_CUTS and _ui_mark(m) is not None:
                        cuts += 1
                        last, run = None, 0
                        break
    except _SettleStopped:
        resume = False
        raise
    finally:
        if resume:
            m.run()


def settle(m, quiet=1.0, stable=2, gate=None, limit=120.0, card=None,
           guest=None):
    """Run until the SCREEN STOPS CHANGING, and answer how long that took.

    A fixed sleep is either waste or a lie. A 360KB CGA boot is ~25 s on this
    container and a driver-loading or Hercules one is longer, so the number
    that works today is the number that silently truncates the next machine's
    boot - and a truncated boot does not look like a truncated boot, it looks
    like the thing under test not working.

    `stable` consecutive rendered frames `quiet` apart being identical is the
    signal, because an os8088 screen is genuinely static between events: the
    splash bar moves while the kernel loads, and after that nothing does until
    something is clicked. The clock is the one exception and it changes once a
    MINUTE, so at worst it costs one more round.

    `gate` is a predicate over a `_Screen` that must answer True BEFORE
    stillness is believed - `desktop_up` for a boot, nothing for an action.
    Without one this returns during the BIOS's own POST, which sits perfectly
    still for seconds before the floppy is touched: measured, and it looked
    exactly like a booted machine (an 8.3s "boot" showing a quarter of the
    desktop's lit pixels).

    ONE READ SERVES BOTH QUESTIONS. The gate and the stillness test used to
    read the screen separately, which on an emulator running the guest faster
    than real time means they can see different frames and answer about a
    state that never existed - see `_Screen`.

    It is equally the right wait AFTER an action: `settle(m)` in place of the
    `time.sleep(4)` every script in this tree has after a click, which is the
    same guess in the same two directions.

    **KEEP `limit` UNDER 90 SECONDS unless there is a very good reason, and
    write the reason down.** MartyPC runs the guest FASTER than real time -
    **measured 4.87x and 4.81x** on this container, two 10-second samples of
    the cycle counter against the 8088's own 4.772727 MHz (14.31818/3), which
    is the only honest way to ask:

        c0 = m.status()["cycles"]; time.sleep(10)
        (m.status()["cycles"] - c0) / 10 / 4772727.0

    So guest seconds arrive sooner than wall seconds, and a generous limit is
    not insurance - it is how long you wait to be told something went wrong.
    The whole of `tests/sysbench`, which is a minute and a half of guest time
    including its floppy rows, is up in well under 90 s here. The default 120
    already covers a 360KB Hercules boot (16.1 s) several times over.

    The ratio is a property of THIS HOST and will move with its load, so
    re-measure rather than quoting 4.8x; what does not move is that it is
    above 1, and no `limit` should be sized as though it were below.

    The failure this guards against is not a truncated wait, it is a
    MISDIAGNOSIS. A session that sets `limit=1800` because "the emulator might
    be slow" and then sees the run take half an hour concludes the GUEST is
    slow and goes looking for a performance bug in os8088; it was the harness
    waiting. Sitting on a 700-second blind `time.sleep` before a `settle` is
    the same mistake with the evidence thrown away - if a run really needs
    that long, something is wrong and the way to find out is to sample the
    screen every few seconds, not to sleep through it.
    """
    import time
    # A STILLNESS WINDOW WIDER THAN THE CLOCK'S OWN PERIOD CAN NEVER CLOSE,
    # and that is the paragraph above happening rather than being warned
    # about. `stable` identical samples `quiet` apart is (stable * quiet) HOST
    # seconds of unchanged screen; the menu bar's clock changes once a GUEST
    # minute, and the guest runs FASTER than real time - so at 3.3x a
    # 60-host-second window spans three clock ticks and every pair of samples
    # differs, for ever. `settle(m, quiet=30, limit=2400)` after a hard-disk
    # install sat out its full 40 minutes with the install long finished, and
    # was duly reported as the GUEST being slow: the install was 64 guest
    # seconds. Measured rather than assumed, because the ratio is a property
    # of this host, and only when the window is wide enough to be at risk.
    if quiet * stable > 4.0:
        if GUEST_PACE > 0:
            rate = GUEST_PACE           # the window IS guest time (pace())
        else:
            c0 = m.status()["cycles"]
            time.sleep(0.5)
            # 4.772727 MHz is every machine in this tree bar --turbo, which
            # only makes this over-estimate and so err towards raising.
            rate = (m.status()["cycles"] - c0) / 0.5 / 4772727.0
        if rate > 0.0 and quiet * stable * rate >= 55.0:
            raise MartyError(
                "settle(quiet=%g, stable=%d) asks for %.0f GUEST seconds of "
                "unchanged screen (%.1f guest seconds a quiet second), and the "
                "menu bar's clock changes every 60 - so this can never return "
                "and would wait out the whole %.0fs limit. Use a smaller "
                "`quiet`; and if you are waiting on something that holds the "
                "gfx lock while it works - a hard-disk install, a big copy - "
                "`settle` is the wrong tool anyway, because the screen is "
                "MORE still while it is busy. Use `until(m, cond)`."
                % (quiet, stable, quiet * stable * rate, rate, limit))
    t0 = time.time()
    # THE DEADLINE IS THE GUEST'S CLOCK, not this box's. `limit` stays a host
    # number because 194 files pass one, and it is converted here at a ratio
    # deliberately BELOW the idle rate (see GUEST_BUDGET_RATIO) - so every
    # existing call keeps more guest time than it has ever used, and gets the
    # same amount of it whatever else the box is doing. The host clock is out
    # of the loop condition entirely; what bounds a wedged machine now is
    # `_Progress.check`, which answers in GUEST_STALL seconds rather than at
    # the end of the deadline.
    budget = guest if guest is not None else limit * GUEST_BUDGET_RATIO
    prog = _Progress(m, "the screen to stop changing", budget)
    if _settle_det_ok(m):
        return _settle_det(m, quiet, stable, gate, card, prog, budget, t0)
    last, run, seen = None, 0, None
    fast, lastmark, cuts = False, None, 0
    chg = t0
    while True:
        # A STOPPED guest is reported by `check` at once; a SPENT budget is
        # caught here, because settle has three much better things to say
        # about it than "it did not happen" and all three are diagnoses
        # somebody had to make by hand first.
        try:
            prog.check()
        except MartyError:
            _settle_spent(m, prog, budget, gate, seen, t0)
        try:
            cur = _Screen(m, card, digest=gate is None)
        except MartyError:
            cur = None
        if cur is not None and gate is not None and not gate(cur):
            seen, last, run = cur, None, 0       # not up yet: stillness before
            fast = False
            pace(m, quiet)                       # the gate means nothing
            continue
        mark = _ui_mark(m)
        same = (cur is not None and last is not None
                and cur.bytes == last.bytes
                and (not fast or _ui_same(lastmark, mark)))
        if WAITLOG and last is not None and not same:
            # THE GAP BETWEEN TWO CHANGES, which is the only measurement that
            # can size `quiet`. A settle that ends took `stable * quiet` of
            # stillness to prove it, so its total says nothing about how long
            # the screen was ACTUALLY quiet mid-repaint - and `quiet` has to
            # be wider than the longest gap a live repaint leaves, or the
            # settle ends in the middle of one. Logged only under the profile
            # env, and it is what the numbers in docs/plans/SOAK-PARALLEL.md 11 are.
            _gaplog(m, chg, quiet, run)
            chg = time.time()
        run = run + 1 if same else 0
        if run >= stable:
            prog.done("settle")
            return time.time() - t0
        last, lastmark = cur, mark
        # THE WINDOW IS GUEST TIME (see GUEST_PACE). Two identical captures
        # `quiet` HOST seconds apart covered a third as much of the machine's
        # time under a soak as on an idle box, so a repaint with a long gap
        # could read as settled exactly when the box was busy.
        #
        # ...and it is SHORT when the UI task says there is nothing left to
        # draw (SETTLE_UI above). The next capture only counts as "the same"
        # if the UI was still idle and the drive still unmoved at its end, so
        # a short interval can never be the one that hides a load.
        fast = mark is not None and cuts < SETTLE_UI_CUTS
        if fast:
            pace(m, SETTLE_UI_QUIET / (GUEST_PACE or 4.5))
        elif not SETTLE_UI or GUEST_PACE <= 0:
            pace(m, quiet)
        else:
            # THE LONG WINDOW ENDS WHEN THE UI TASK GOES IDLE. A settle called
            # straight after a click almost always takes its first sample
            # with the handler still running, and then sat out the whole
            # `quiet` (4.5 guest seconds) even when the repaint was done in
            # one. So the window is spent in short slices and cut the moment
            # `_ui_mark` says the UI is idle - and a cut window PROVES
            # NOTHING: the next capture is a fresh `last` (run = 0), so the
            # stillness that ends the settle is always the short-window proof
            # an idle start would have had. A UI that never idles (an
            # animating worker, NOUIBLOCK) spends the full window as before.
            # dispprefer: 5.4 guest seconds a settle after an adapter switch.
            want = quiet * GUEST_PACE
            c0 = prog._cycles()
            while (prog._cycles() - c0) / GUEST_HZ < want:
                if pace(m, SETTLE_UI_QUIET / GUEST_PACE) < SETTLE_UI_QUIET / 2:
                    break                   # the guest stopped: pace's rule
                if cuts < SETTLE_UI_CUTS and _ui_mark(m) is not None:
                    cuts += 1               # (SETTLE_UI_CUTS: a UI on a clock)
                    last, run = None, 0
                    break


# HOW MANY TIMES DID ONE GESTURE REACH A ROUTINE? Two tests wrote this loop by
# hand and BOTH of them counted stops that never happened. It is here now, so
# the next one inherits the two fixes rather than the bug.
def bp_count(m, target, act, arm=0.6, quiet=3.0, first=14.0, limit=120.0):
    """Run `act()` and count the DISTINCT breakpoint stops at `target`.

        n = os88marty.bp_count(m, "wm_anim", lambda: (mo.click(x, y),
                                                      m.advance(frames=400),
                                                      m.run()))

    `target` is anything `bp_exec` takes - a kernel symbol or a flat address.
    The breakpoint stops the guest, so `act` cannot be the thing pumping it:
    it runs on a daemon thread `arm` seconds in, and this loop resumes the
    guest and counts until the gesture is done AND nothing has stopped for
    `quiet` seconds (`first` seconds if nothing ever stopped). The breakpoints
    are cleared and the guest is left RUNNING. `cmd()` is atomic, so the two
    threads on one socket cannot cross replies (see its docstring).

    **IT COUNTS `breakpoint` AND NOT "anything but running".** The driving
    thread's own `advance(frames=)` PAUSES the guest, and a poll landing in
    that window reads a state that is not "running": counted, it is an entry
    that never happened, and resumed, it is the gesture's own `advance` cut
    short from another thread. `stopped()` above deliberately covers both
    states and is the wrong test here for exactly that reason - a wait wants
    either, a COUNT wants one.

    **AND IT COUNTS THE SERVER'S OWN STOP SEQUENCE.** `run()` and the
    `status()` after it are two round trips and the resume has not always
    landed by the second, so one stop is reported twice. `stops` is what tells
    a repeat report from a second entry: the server increments it on every
    ENTRY into a stopped state, so two reports of one stop carry one number and
    nothing real is hidden. It used to dedupe on `instructions`, which worked
    by luck and not by clock - `machine.run()` accumulates that count once at
    the end of a batch and returns EARLY at a breakpoint, so the batch a stop
    lands in never reaches it, and what made consecutive stops differ at all
    was the single instruction the resume itself steps. `_mark`/`_newer` above
    carry the rule, and `cycles` is the fallback for an emulator built before
    the field.

    Both defects put their spare stop in whichever gesture was running, which
    in an A/B is a false failure of whichever half is meant to answer zero.
    tests/alertanim.py is where they were found and measured; tests/alertbtn.py
    had carried both since it was written, asserting an EXACT count of 1.
    """
    seen, done = set(), []
    m.bp_exec(target)
    # AND IT DOES NOT COUNT THE STOP IT WAS HANDED. A caller whose machine is
    # already sitting at a breakpoint - the previous measurement's last one,
    # say - used to have that stop counted as an entry this gesture made,
    # before the gesture had even been armed. It is the same defect as the two
    # above at the other end of the loop, and the same mark answers it: every
    # stop this gesture makes is NEWER than the one the machine was found at.
    mark = m._mark(m.status())
    # ALL FOUR WINDOWS ARE GUEST TIME. `arm`, `quiet`, `first` and `limit` are
    # idle-box seconds as every caller wrote them, spent as GUEST_PACE guest
    # seconds each: measured on the host clock, `quiet` covered a third as
    # much of the machine under a soak, so a gesture whose second entry came
    # late in guest terms was cut off and counted short - the half of an A/B
    # meant to answer TWO then answered ONE.
    threading.Thread(target=lambda: (pace(m, arm), act(), done.append(1)),
                     daemon=True).start()
    per = GUEST_HZ * (GUEST_PACE if GUEST_PACE > 0 else GUEST_BUDGET_RATIO)
    c0 = int(m.status().get("cycles", 0))
    last = None
    while True:
        st = m.status()                 # ONE call: the guest is stopped, so a
        now = int(st.get("cycles", 0))  # second would be a round trip for the
        if (now - c0) / per >= limit:   # same answer
            break
        if st.get("state", "running") == "breakpoint":
            if m._newer(st, mark):
                seen.add(st.get("stops", st.get("cycles")))
                last = now
            m.run()
            continue
        if done and last is not None and (now - last) / per > quiet:
            break
        if done and last is None and (now - c0) / per > first:
            break
        time.sleep(0.05)
    m.breakpoints([])
    m.run()
    return len(seen)


# DRIVE THE UI WITH BREAKPOINTS ARMED. Until this existed the two were
# mutually exclusive in practice, and the reason is worth stating because it
# is not obvious: every verb in os88mouse and os88ui CONFIRMS what it did by
# reading guest state - `to` polls the published `mouse_x` until it agrees,
# `_edge` polls `mouse_btn`, `settle` watches pixels move - and a guest
# stopped at a breakpoint publishes nothing new. So an armed breakpoint does
# not make a click land in the wrong place, it makes the click's own PROOF
# unobtainable, and the verb reports a machine that refused to go where it was
# sent. `os88span.py` says the same thing from the other side: *"os88mouse
# converges by reading [mouse_x] and re-sending, so it cannot drive a machine
# that keeps stopping at a breakpoint."*
#
# The fix is a PUMP - something that resumes the guest at every hit while
# recording it - and the only question was which side of it runs on the main
# thread. `bp_count` below puts the pump there and the driving on a daemon,
# which works and costs the caller its control flow: a gesture becomes a
# lambda, and anything that wants to look at the screen between two clicks
# cannot. Seventy-eight files in tests/ arm breakpoints and NONE of them can
# use os88ui, which is the price of that shape.
#
# So this one is the other way round: the pump is the daemon and the `with`
# body is ordinary code.
#
#     with os88marty.bp_trace(m, "wm_su_try", "gfx_restore") as tr:
#         ui.raise_window(w)                  # os88ui verbs, unmodified
#     print(tr.count("wm_su_try"), tr.ms("wm_su_try", "gfx_restore"))
#
# THREE THINGS MAKE IT WORK AND EACH ONE COST SOMEBODY A RUN:
#
#   `cmd()` IS ATOMIC. Two threads on one socket without its lock get each
#     OTHER's replies - a `read` answered by a `regs` - and die on `KeyError`
#     far from the cause. That lock has been there since tests/paintcull.py
#     needed it; see cmd()'s own docstring.
#
#   IT RESUMES `breakpoint` AND NOTHING ELSE. `advance()` and `pause()` leave
#     the guest `paused`, and a pump that treats "not running" as its business
#     resumes a machine the main thread deliberately stopped - which is the
#     main thread's own `advance` cut short from underneath it. bp_count
#     learned this as a COUNTING error; here it would be a control one, which
#     is worse.
#
#   IT DEDUPES ON THE SERVER'S `stops` SEQUENCE. `status` and the `run` after
#     it are two round trips and the resume has not always landed by the next
#     poll, so one stop reports twice and reads `"breakpoint"` both times.
#     `_mark`/`_newer` above are the rule; this was written to dedupe on
#     `instructions`, which is not a clock - `machine.run()` accumulates that
#     count at the END of a batch and returns early when a breakpoint hits, so
#     the batch a stop lands in never reaches it.
#
# WHAT IT CANNOT DO, said here rather than discovered: a hit costs two or
# three round trips plus up to `poll` seconds of stopped guest, so a
# breakpoint on a hot symbol - `gfx_hline` inside a repaint - runs the guest
# at a small fraction of its speed and the wait around it fails on its host
# backstop. That is a real ceiling and not a bug to be tuned away: arm the
# narrowest symbol that answers the question, and reach for os88span.py's
# arm-late pattern when one trigger packet is all the gesture needs.
class BpTrace:
    """The record a `bp_trace` block collects. See `bp_trace` below."""

    def __init__(self, m, targets, regs=False, poll=0.005, cap=20000,
                 on_hit=None, log=None):
        self.m, self.regs_wanted, self.poll, self.cap = m, regs, poll, cap
        # WHAT THE HAND-ROLLED PUMPS ACTUALLY DID, and the reason a count and
        # a register set are not enough to replace them. tests/paintanchor.py
        # reads four .bss words at every stop to collect the damage rect
        # Paint armed; tests/paintcull.py reads six to answer WHY a path was
        # not taken. Those reads are only valid WHILE THE GUEST IS STOPPED -
        # the values are gone a microsecond after the resume - so they cannot
        # be done from the body, and a trace without this is a trace those
        # rows cannot use.
        #
        # It is called with (marty, record) on the PUMP's thread, before the
        # resume, and whatever it returns is stored as the record's `hit` -
        # so the guest read and the stop it belongs to arrive together rather
        # than being paired up afterwards by index. It costs guest time,
        # because the machine is stopped for the whole of it: keep it to the
        # reads that must happen here.
        #
        # An exception in it is the trace's own, and is re-raised at the end
        # of the block. Swallowing it would leave a row asserting over records
        # that silently stopped being collected half way through.
        #
        # IT MAY ALSO CHANGE THE BREAKPOINT SET, and two converted rows do:
        #
        #   DISARM when the answer has arrived. `mm.breakpoints([])` from
        #     inside the callback ends the stopping and lets the rest of the
        #     gesture run at the guest's own speed - tests/blitcut.py wants
        #     ONE matched entry/return pair out of a drag that would otherwise
        #     stop on `kret_ret`, the shared epilogue ladder every routine
        #     returns through, for the whole of it.
        #   RE-ARM on something only this stop can name. tests/paintsu.py
        #     stops at `wm_su_kb`, reads the RETURN ADDRESS off the guest's own
        #     stack, and arms that - an address no caller could have known
        #     before the call was made. The pump resumes into the new set with
        #     nothing else to arrange.
        #
        # Both are ordinary commands through the atomic `cmd()`, and both take
        # effect on the resume this callback is about to return into.
        self.on_hit = on_hit
        self._hits = []         # the kept STOP records, at most `cap` of them
        self._logs = []         # ...and the LOGGED ones (see `log` below)
        self.n = 0              # ...and how many there REALLY were
        self.error = None       # what the pump died of, re-raised at exit
        self._by_addr = {}
        self._bps = []
        # 20 bits on an 8088 (a flat address wraps there); kern_mega under
        # Bochs (os88megabochs) runs `.cold` and `.mega` above 1MB, and a
        # stop there is a 24-bit linear address that must not alias
        self._mask = 0xFFFFFFFF if getattr(m, "bochs", False) else 0xFFFFF
        mask = self._mask
        # LOGGED TARGETS ARE NOT STOPS. `log=True` (every exec target) or
        # `log=[some of them]` arms those as the debug server's logging
        # breakpoints: it notes (address, cycles) and resumes the guest
        # itself, so the hit costs no round trip and no pump poll. A pumped
        # stop is two round trips plus the poll, which is what made a
        # frame-rate trace with seven marks a frame run at half the guest's
        # free speed. A logged hit has no registers and no `on_hit` - those
        # need the guest STOPPED - and its record carries "log": True. On a
        # server too old to log, the same targets are ordinary stops and the
        # trace is what it always was, only slower.
        logset = set()
        # A FLAT address is 20 bits on an 8088 - and 32 on kern_mega under
        # Bochs (tools/os88megabochs.py), where a package region is above
        # 1MB and CS is a selector, so a stop is named by the linear address
        # the debugger reports (`flat_ip`) rather than by CS << 4 + IP
        self._amask = amask = (0xFFFFFFFF if getattr(m, "bochs", False)
                               else 0xFFFFF)
        if log and log is not True:
            for t in log:
                logset.add((m.sym(t) if isinstance(t, str) else int(t)) & amask)
        self._logaddrs = set()
        for t in targets:
            if isinstance(t, dict):             # a raw breakpoint dict
                self._bps.append(t)
                continue
            addr = m.sym(t) if isinstance(t, str) else int(t)
            self._by_addr.setdefault(addr & amask, t if isinstance(t, str)
                                     else "%05X" % addr)
            if log is True or (addr & amask) in logset:
                self._logaddrs.add(addr & amask)
                self._bps.append({"type": "exec", "addr": addr, "log": True})
            else:
                self._bps.append({"type": "exec", "addr": addr})
        self._logging = bool(self._logaddrs)
        self._dropped = 0
        self._fetched = 0.0
        self._mark0 = None      # the mark __enter__'s resume found
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()
        self._held = threading.Lock()   # one pump pass, or a holder (`hold`)

    # --- the pump ------------------------------------------------------------

    def _pump(self):
        mark = self._mark0                  # what `__enter__`'s resume found
        while not self._stop.is_set():
            # ONE PASS AT A TIME UNDER `_held`, so a gesture that has to own
            # the guest's clock (os88mouse's stepped double-click) can take it
            # from the pump between passes - see `hold` below. The wait is
            # OUTSIDE the lock: a holder is never kept waiting on a nap.
            with self._held:
                nap = self._pass(mark)
            if nap is None:
                return                      # the pump died: `error` says why
            if nap is True:
                self._stop.wait(self.poll)
                continue
            mark = nap

    def _pass(self, mark):
        """One look at the guest: True to nap, the new mark after a resume,
        or None when the pump has died (`error` set)."""
        try:
            st = self.m.status()
            # TWO TESTS, AND THEY ARE NOT THE SAME ONE.
            #
            # `_newer` asks whether this is a stop the trace has not been
            # told about. It has to, because a stop and the SAME stop
            # polled again both read `"breakpoint"` - the resume is two
            # round trips and has not always landed by the next poll.
            # This deduped on `instructions` and that was WRONG, not
            # merely redundant: `machine.run()` accumulates that count at
            # the END of a batch and returns early when a breakpoint hits,
            # so every batch a stop lands in is discarded from it, and what
            # separated two stops was the single instruction the resume
            # itself steps. `stops` is the server's own sequence number
            # and is exact (`_mark`/`_newer` above).
            #
            # `== "breakpoint"` then asks whether it is OURS. `advance()`
            # and `pause()` from the body leave the guest `"paused"`, which
            # is a new stop by the first test and is not this pump's to
            # resume: resuming it would cut the body's own `advance` short
            # from another thread.
            if self._logging and time.time() - self._fetched > 0.05:
                self._fetch()               # keep the server's record short
            if not self.m._newer(st, mark):
                return True
            if st.get("state") != "breakpoint":
                return True
            self._record(st)
            return self.m._mark(self.m.run(), resumed=True)
        except Exception as e:                  # the emulator went away,
            self.error = e                      # or a symbol is wrong:
            return None                         # exit re-raises it

    def hold(self):
        """Take the guest's clock from the pump: `with tr.hold(): ...`.

        For a gesture that must step the guest itself. A double-click's two
        presses have to land inside the kernel's 9-tick window, and with the
        pump resuming stops from its own thread while the host polls, the gap
        between them was a quantity of the BOX: 212b6e42's one extra status
        round trip per poll moved int0sweep's spans from a mode of 3 ticks to
        one of 4-5 with a tail at 8 and 9, and the guest saw two first clicks
        (os88mouse.dblclick). While held the pump makes no pass, so it can
        neither resume the holder's `advance` nor race it; every breakpoint
        stop the holder meets goes to `service`, which records it exactly as
        the pump would have, and the holder's next `advance` steps past it.
        The holder must leave the guest RUNNING when it lets go - the pump
        resumes only `"breakpoint"` stops, so one left `"paused"` stays so.
        """
        return self._held

    def service(self, st):
        """Record a breakpoint stop a holder met (see `hold`)."""
        if self.error is not None:
            raise self.error
        self._record(st)

    def _record(self, st):
        if self._amask != 0xFFFFF and "flat_ip" in st:
            flat = st["flat_ip"]                # kern_mega: see __init__
        else:
            flat = ((st.get("cs", 0) << 4) + st.get("ip", 0)) & 0xFFFFF
        rec = {"name": self._by_addr.get(flat, "?%05X" % flat),
               "addr": flat, "cycles": int(st.get("cycles", 0)),
               "stops": st.get("stops"), "instructions": st.get("instructions"),
               "cs": st.get("cs"), "ip": st.get("ip")}
        if self.regs_wanted:
            # ONE extra round trip, and only when asked. A register is what
            # attributes a hit to a window (os88span.py's di=/bx= columns), so
            # a trace that does not need one should not pay for it at every
            # stop on a hot symbol. It is read BEFORE `on_hit` so a callback
            # deciding what to look at can look at `rec["regs"]` to decide.
            try:
                rec["regs"] = self.m.regs()
            except MartyError:
                pass
        if self.on_hit is not None:
            rec["hit"] = self.on_hit(self.m, rec)
        with self._lock:
            self.n += 1
            if len(self._hits) + len(self._logs) < self.cap:
                self._hits.append(rec)

    def _fetch(self):
        """Collect what the server LOGGED since the last call (one round trip)."""
        if not self._logging:
            return
        r = self.m.cmd(cmd="bplog")
        with self._lock:
            self._fetched = time.time()
            for a, c in r.get("hits", ()):
                self.n += 1
                if len(self._hits) + len(self._logs) < self.cap:
                    self._logs.append({"name": self._by_addr.get(a, "?%05X" % a),
                                       "addr": a, "cycles": int(c), "log": True})
            self._dropped = int(r.get("dropped", 0))

    def _sync(self):
        """Bring a logging trace up to date before it is asked anything -
        from the body, mid-block, as `until`'s conditions do."""
        if self._logging and self._thread is not None and not self._stop.is_set():
            self._fetch()

    @property
    def hits(self):
        """Every kept record, in the order the guest reached them."""
        self._sync()
        if not self._logs:
            return self._hits
        with self._lock:
            return sorted(self._hits + self._logs, key=lambda h: h["cycles"])

    # --- what a caller asks it -----------------------------------------------

    @property
    def overflowed(self):
        """Did the trace stop KEEPING hits? `n` is still the true count."""
        self._sync()
        return (self.n + self._dropped) > len(self._hits) + len(self._logs)

    def count(self, name=None):
        """How many stops, in total or at one symbol."""
        self._sync()
        if name is None:
            return self.n
        return sum(1 for h in self.hits if h["name"] == name)

    def names(self):
        """Every symbol that was reached, in the order first reached."""
        out = []
        for h in self.hits:
            if h["name"] not in out:
                out.append(h["name"])
        return out

    def first(self, name):
        return next((h for h in self.hits if h["name"] == name), None)

    def last(self, name):
        return next((h for h in reversed(self.hits) if h["name"] == name), None)

    def span(self, a, b):
        """Guest cycles from the FIRST `a` to the LAST `b`, or None.

        os88span.py's own shape: a repaint reaches its last mark several times
        and the span being priced runs to the end of them.
        """
        i, j = self.first(a), self.last(b)
        if i is None or j is None or j["cycles"] <= i["cycles"]:
            return None
        return j["cycles"] - i["cycles"]

    def ms(self, a, b):
        """...the same span in milliseconds on a 4.77MHz 8088."""
        c = self.span(a, b)
        return None if c is None else 1000.0 * c / GUEST_HZ

    def until(self, cond, what="the answer", limit=60.0, required=True):
        """Stay in the block until `cond()` is true. THE COMMON MISTAKE.

            with os88marty.bp_trace(m, entry, ret, regs=True, on_hit=f) as tr:
                mo.drag(x0, y0, x1, y1)
                tr.until(lambda: bool(got), "a straddling canvas blit", 240)

        A `with` block ends when its BODY ends, and a gesture returns when the
        gesture is decoded - not when the work it triggers has run. On a
        4.77 MHz 8088 those are seconds apart: a drag's mouse-up is confirmed
        the moment `mouse_btn` agrees, and the repaint it started has not
        begun. Exiting there clears the breakpoints before the thing being
        traced ever executes, and the row then reports the KERNEL never doing
        what it was watched for.

        It cost both of the conversions this was factored out of, in the same
        run and wearing the two symptoms you would expect: `blitcut` said "no
        straddling canvas blit arrived in 240s" having recorded exactly one
        entry and no return, and `paintsu` said the raise cache asks for
        `None` KB. Neither sentence is about the harness.

        `required=False` answers True/False instead of raising, for the case
        where the work legitimately may not happen - `paintsu`'s uncover, whose
        whole finding is that a canvas-sized blit does NOT run when the cache
        put the picture back.
        """
        try:
            until(self.m, lambda _: cond(), what, poll=0.1, limit=limit)
            return True
        except MartyError:
            if self.error is not None:      # the pump died: THAT is the
                raise self.error            # failure, not the timeout
            if required:
                raise
            return False

    def wait(self, n=1, name=None, limit=60.0):
        """Block until `n` stops have been recorded (at `name`, if given).

        For the gesture whose work happens AFTER the verb that started it has
        already confirmed - a repaint that outlives the click's own proof.
        Returns True, or False on the deadline.
        """
        # A GUEST budget, like every other wait here: `limit` idle-box
        # seconds converted at GUEST_BUDGET_RATIO, so a loaded box cannot cut
        # it short. The pump keeps resuming, so the clock keeps moving.
        c0 = int(self.m.status().get("cycles", 0))
        budget = limit * GUEST_BUDGET_RATIO
        while (int(self.m.status().get("cycles", 0)) - c0) / GUEST_HZ < budget:
            if self.error is not None:
                raise self.error
            if self.count(name) >= n:
                return True
            time.sleep(0.02)
        return self.count(name) >= n

    # --- the block -----------------------------------------------------------

    def __enter__(self):
        self.m.breakpoints(self._bps)
        if self._logging:
            try:
                self.m.cmd(cmd="bplog")         # an old server: no such verb,
            except MartyError:                  # and the "log" key was ignored,
                self._logging = False           # so they are ordinary stops
        # `until()` raises on a guest that is not running, and it is RIGHT to:
        # a stopped machine can never make a condition true, and saying so in
        # two seconds beats timing out in sixty. Under a pump the same reading
        # is a poll landing in a stop window that is about to end, so the
        # counter tells the two apart. The stall check in `_Progress` is left
        # alone and needs no help - it watches the CLOCK, and a pumped guest's
        # clock keeps moving.
        self.m._pumping += 1
        self.m._traces = getattr(self.m, "_traces", []) + [self]
        # `go` and not `run`: it CONFIRMS the release and hands back the mark
        # the pump compares against, so the stop the machine may already have
        # been sitting at when the block opened is not charged to this trace -
        # the third thing `bp_count` was found to be counting. It also raises
        # here, at the call that made the resume, if the guest will not take
        # one, instead of twenty lines later as a breakpoint that never fires.
        self._mark0 = self.m.go()
        self._thread = threading.Thread(target=self._pump, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=10.0)
        self.m._pumping = max(0, self.m._pumping - 1)
        self.m._traces = [t for t in getattr(self.m, "_traces", [])
                          if t is not self]
        try:
            if self._logging and self.error is None:
                self._fetch()                   # BEFORE the clear, which empties it
            self.m.breakpoints([])
            self.m.run()
        except MartyError:
            if exc_type is None:
                raise
        # The pump's own death is invisible from the body - the verbs simply
        # stop being able to confirm anything and fail wearing somebody else's
        # symptom - so it is re-raised HERE, and only when the body did not
        # already fail with something of its own.
        if exc_type is None and self.error is not None:
            raise self.error
        return False


def bp_trace(m, *targets, **kw):
    """Arm breakpoints, PUMP them from a daemon, and record every stop.

        with os88marty.bp_trace(m, "wm_su_try", "gfx_restore") as tr:
            ui.raise_window(w)              # ordinary os88ui / os88mouse verbs
        assert tr.count("wm_su_try") == 1

    `targets` are anything `bp_exec` takes - kernel symbols or flat addresses
    - plus raw `breakpoints()` dicts for the `mem`, `int` and `io` types. The
    whole set is REPLACED on entry and CLEARED on exit, and the guest is left
    running either way.

    Keywords: `regs=True` records a full register set at every stop (one more
    round trip each - it is what attributes a hit to a window); `on_hit` is
    called `(m, record)` WHILE THE GUEST IS STOPPED and its answer kept as the
    record's `hit`, which is how a row reads the .bss a stop was armed to look
    at; `poll` is the pump's interval and so the mean latency of a resume,
    default 5 ms; `cap` bounds what is KEPT, `tr.n` staying the true count and
    `tr.overflowed` saying the two have parted.

    Read the block comment above this class before arming anything hot.
    """
    return BpTrace(m, targets, **kw)


# Wait for a machine that is BUSY WITHOUT DRAWING: anything holding the gfx
# lock for its whole run. `settle` cannot see that work at all - it watches
# pixels, and there are none - so ask about the thing being waited for.
def until(m, cond, what="that condition", poll=None, limit=600.0, guest=None):
    """Run until CONDITION IS TRUE, and answer how long that took.

    The twin of `settle`, for the case it silently gets wrong. An operation
    that holds the gfx lock while it works freezes the UI for its whole run,
    so the screen is *more* still while it is busy than when it is finished:
    `settle` sees stillness about five seconds into a hard-disk install and
    returns, and a `with launch(...)` block then kills the emulator mid-copy.
    Nothing about that failure looks like a wait ending early - it looks like
    the install stopping halfway, which is a bug in the installer.

    `cond` is called with the Marty each round and may look wherever the
    answer actually is. Guest memory is one place; the HOST side of a mounted
    image is often the better one, because a commit is usually a single write
    you can watch for - SPEC.md 52.10 writes the partition table LAST, so our
    boot stub appearing in sector 0 of the VHD *is* the install finishing.

        os88marty.until(m, lambda _: open(vhd, "rb").read(12) == STUB,
                        "the installer to commit the MBR")

    It separates the two ways this wait fails, because they want different
    fixes. A guest that has STOPPED EXECUTING can never satisfy any condition,
    and "the machine is paused at 0060:3C19" is worth more than a timeout that
    blames the condition - that is the shape a still-armed breakpoint takes,
    and it cost a session an afternoon (docs/MARTYPC-DEBUG.md). Everything
    else is an honest timeout.
    """
    import time
    t0 = time.time()
    # As `settle`: the deadline is the GUEST's clock, so what this wait allows
    # is the same on a loaded box as an idle one, and a stopped guest is
    # reported in GUEST_STALL seconds instead of at the end of it.
    prog = _Progress(m, what, guest if guest is not None
                     else limit * GUEST_BUDGET_RATIO)
    # THE DEFAULT POLL IS ADAPTIVE: 20 ms, doubling to 250 ms. It was a flat
    # host second, which is up to a second of latency on EVERY wait - and a
    # row that waits a few hundred times (a chunked trace, a key per field)
    # spent minutes of it after the condition was already true. A look is a
    # guest read or two, answered between the emulator's batches, so looking
    # four times a second costs the guest nothing measurable. An explicit
    # `poll` keeps the old fixed interval.
    nap = poll if poll is not None else 0.02
    while True:
        if cond(m):
            prog.done("until")
            return time.time() - t0
        st = m.status()
        # ...unless a `bp_trace` block is pumping, in which case a stop is a
        # poll that landed in a breakpoint window about to end, and this is a
        # SPURIOUS raise rather than a diagnosis. The stall arm below stays
        # armed either way and is the one that catches a pump that has died:
        # it watches the CLOCK, and a machine nobody is resuming stops
        # advancing it. Without this the same wait raises at random under a
        # trace, which is the intermittent this harness spends its sessions on.
        if st["state"] != "running" and not getattr(m, "_pumping", 0):
            # ONE MORE LOOK FIRST, because the stop can be the ANSWER. `cond`
            # and the `status` above are two round trips, and a guest running
            # between them can stop exactly where the caller wanted it - a
            # breakpoint armed at the very place `cond` waits for, or a store
            # the guest made just before a stop. The first look saw it running
            # and the second saw it stopped, and raising here reported a
            # machine "not executing" that had done precisely what was asked
            # (pxfsx, at `px_fsmain`, after every assertion had passed). A
            # stopped guest cannot change what it reads any further, so this
            # second look is final and is not a retry.
            if cond(m):
                prog.done("until")
                return time.time() - t0
            raise MartyError(
                "waited %.0f guest seconds for %s, but the guest is %r at "
                "%04X:%04X and is not executing - a stopped machine can never "
                "make a condition true. A breakpoint still armed, or `run` "
                "never called?"
                % (prog.spent(), what, st["state"], st["cs"], st["ip"]))
        prog.check(st.get("cycles"))    # (the status above: one round trip)
        time.sleep(nap)
        # ...doubling to 50 ms, not 250 (SOAK-SPEED 8: "0.05 is a ~1 ms
        # read; never coarser"): at 250 a long wait ended on average 125 ms
        # after its condition was already true (soak-speed-2/core.md)
        if poll is None:
            nap = min(nap * 2, UNTIL_NAP_MAX)


def faces(folder="SYSTEM/FONTS"):
    """The typefaces as os88disk arguments, for a row's own scratch disk.

    The 360KB system disk carries no SYSTEM/FONTS since SPEC.md 24.3.1.5 -
    they went to office360.img - and a program that sets type (Word, Scribe,
    ArtfulType, PiXEL) looks on its OWN volume when the system disk has none
    (apps/os88type.inc's ty_gofonts). So a row that boots os8088-360.img with
    its program on a scratch B: puts the faces there, or its Font list is the
    one built-in face and every leg about a chosen face is vacuous.
    """
    import glob
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    return ["%s:%s" % (folder, f) for f in
            sorted(glob.glob(os.path.join(here, "..", "build", "faces",
                                          "*.f88")))]


def scratch_disk(path, *files, **kw):
    """Build a row's scratch floppy, and REBUILD it when an input has moved.

    Every row needing a disk `make all` does not build makes one in /tmp and
    keeps it: os88disk is deterministic, so the image is a pure function of
    its inputs and rebuilding it forty times buys nothing. The keeping was
    written as `if not os.path.exists(path)`, and THAT is the trap - the
    image is built once, out of whatever build/ happened to hold that
    minute, and every run after it boots that. A fix then reads as having
    changed nothing and the defect it fixed reads as pre-existing, which is
    the same failure mode as a stale build/kernel.bin and just as quiet.

    It has already cost this project a wrong answer: paintsu was read as
    0 differing pixels against a fixture that predated the paint.o88 under
    test, and paintbig blamed pt_resize for a refusal measured on a Paint
    without the fix in it.

    An mtime compare is the whole answer, because every input is a build
    product of a `make` that has already run. `files` are os88disk's own
    positional arguments, prefix and all ("APPS:build/paint.o88"), so the
    inputs cannot drift out of step with the contents the way a second list
    passed alongside them would.
    """
    import os
    import subprocess

    here = os.path.dirname(os.path.abspath(__file__))
    disk = os.path.join(here, "os88disk.py")
    # **THE OUTPUT IS RESOLVED TOO, and the first version was not.** A row
    # spells the same `build/x.img` twice - once here and once to `launch` -
    # and `launch` resolves it. Resolving only the inputs therefore WROTE the
    # disk into the shared tree and READ it out of the run's own, which is a
    # FileNotFoundError in `_clone` with the image sitting right there: ten
    # rows of one soak, and three more where os88disk could not open an input
    # it had been handed from the tree while writing to a directory that did
    # not exist. A tree is the run's own directory and its scratch disks
    # belong in it. The resolved path is returned, so a caller that keeps the
    # answer and one that re-spells the literal both land on one file.
    path = _build.at(path)
    # ...AND THE INPUTS, for the same section's reason (14.2): a scratch disk
    # is built OUT OF build/ artefacts, so a run pointed at a frozen tree has
    # to read them from there or it bakes the shared tree's bytes into its own
    # image and the freeze buys nothing. `files` carries os88disk's own
    # "PREFIX:path" spelling, so the prefix is put back after resolving.
    files = tuple(
        (f.split(":", 1)[0] + ":" + _build.at(f.split(":", 1)[1])
         if ":" in f and not f.startswith("/") else _build.at(f))
        for f in files)
    srcs = [f.split(":")[-1] for f in files]
    # THE ARGUMENT LIST IS PART OF THE FRESHNESS TEST, and the mtimes alone
    # are not. A row that starts passing a DIFFERENT file - the same folder,
    # the same size, another name - moves no input's mtime, so an mtime-only
    # test keeps the cached image and the row runs against a picture it did
    # not ask for. It cost a run: three paint rows were pointed at a colour
    # derivation of OS8088.GIF and read `'OS88COL.GIF' is not in this folder`
    # out of a disk still holding the old one. The sidecar is the same
    # self-maintaining shape as the mtime test - nothing enumerates what
    # matters, the whole invocation is compared.
    want = "\n".join([str(kw.get("size", 360))] + list(files))
    side = path + ".args"
    _sweep_sidecars(os.path.dirname(path))
    try:
        have = os.path.getmtime(path)
        fresh = all(os.path.getmtime(s) <= have for s in srcs)
        fresh = fresh and open(side).read() == want
    except OSError:
        fresh = False                       # missing image, missing sidecar,
                                            # or a missing input: rebuild and
                                            # let os88disk say which
    if not fresh:
        subprocess.check_call(
            [sys.executable, disk, "-o", path,
             "--size", str(kw.get("size", 360))] + list(files))
        open(side, "w").write(want)
    return path


def scratch_drop(*paths):
    """Remove scratch disks `scratch_disk` built, AND their `.args` sidecars.

    A per-run image (`czjoin-<pid>.img`, `lzcomp360-<pid>.img`) is removed
    on the way out so nothing inherits it - and the sidecar `scratch_disk`
    wrote beside it was left behind, one file per run, for ever: a pid is
    never re-used soon enough for the next run to overwrite it. Call this
    rather than `os.remove(img)`. Missing files are not an error.
    """
    import os
    for p in paths:
        for f in (p, p + ".args"):
            try:
                os.remove(f)
            except OSError:
                pass


def _sweep_sidecars(d):
    """Delete `<img>.args` files whose image is gone, in directory `d`.

    The belt under `scratch_drop`: a row that removed its image by hand, or
    one written before the helper existed, left the sidecar - and one that was
    KILLED left both, so the image goes with its sidecar the next time anybody
    removes it. A sidecar describes an image, and without the image it says
    nothing: the freshness test above already treats a missing image as
    stale, so removing an orphan can never make a cached disk be believed.
    One `listdir` of the directory a scratch disk is being made in.
    """
    import os
    try:
        names = os.listdir(d or ".")
    except OSError:
        return
    have = set(names)
    for n in names:
        if n.endswith(".img.args") and n[:-len(".args")] not in have:
            try:
                os.remove(os.path.join(d, n))
            except OSError:
                pass


class Forks(object):
    """ONE BOOT, SEVERAL LEGS: a fork snapshot of `m`, restored per leg.

        with os88marty.Forks(ui.m) as fk:          # m PAUSED and frozen here
            for leg in legs:
                with fk.restore() as r:            # a fresh copy, running
                    run_leg(os88ui.UI(r))

    A row that boots the same machine N times to start N legs from the same
    desktop pays N boots (15-25 guest seconds each, plus a launch); this pays
    one, and each leg starts from the SAME bytes rather than a similar boot
    (docs/plans/completed/SNAPSHOT-PLAN.md B: cycles and memory hash
    identical across restores). The original is paused for the snapshot's
    life and is the registry - keep it open; its holders exit with it.

    `restore()` answers a Marty on a free port, already running; leaving its
    `with` (or `drop`) quits that process. Disk images are SHARED, not
    rolled back, so a leg that writes a floppy changes what the next one
    mounts - use it for legs that only read the disks.
    """

    def __init__(self, m):
        self.m = m
        m.pause()
        self.id = m.snapshot()["id"]
        self.live = []

    def restore(self, tries=3):
        last = None
        for _ in range(tries):
            s = socket.socket()
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
            s.close()
            try:
                r = self.m.restore(self.id, port)
            except MartyError as e:     # the port was taken in between
                last = e
                continue
            self.live.append(r)
            r.run()
            return _Leg(self, r)
        raise last

    def drop(self, r):
        r = getattr(r, "_r", r)
        if r in self.live:
            self.live.remove(r)
        pid = r.pid
        try:
            r.quit()
        except Exception:
            pass
        r.close()
        if pid:
            try:
                os.kill(pid, 9)
            except OSError:
                pass

    def close(self):
        for r in list(self.live):
            self.drop(r)

    def __enter__(self):
        return self

    def __exit__(self, *e):
        self.close()


class _Leg(object):
    """`Forks.restore()`'s answer: the restored Marty, usable directly
    (attribute access passes through) or as a `with` that drops it."""

    def __init__(self, fk, r):
        self._fk, self._r = fk, r

    def __getattr__(self, name):
        return getattr(self._r, name)

    def __enter__(self):
        return self._r

    def __exit__(self, *e):
        self._fk.drop(self._r)


def system_disk(path):
    """The system floppy a row COPIES to put its own files on (a scratch
    A: built with mtools): PATH itself, and under $OS88_MEGA build/mega.img
    beside it ($OS88_MEGA_BUILD's when set) - os88megabochs swaps only the
    shipped images in build/, so a copy of os8088-360.img would boot
    kern_big under Bochs and the row would test the wrong kernel. mega.img
    is 1.44MB with the same tree, so what a row writes onto it lands as it
    would on the 360KB disk (docs/BOCHS.md, "Rows ported from MartyPC")."""
    if not os.environ.get("OS88_MEGA"):
        return path
    return os.path.join(os.environ.get("OS88_MEGA_BUILD")
                        or os.path.dirname(os.path.abspath(path)), "mega.img")


def with_deskcal(img, pkg=None):
    """Put the Desk Calendar on a row's SCRATCH copy of the 360KB system disk
    and answer IMG. The shipped os8088-360.img leaves STIKAPPS\\DESKCAL.O88
    off (SPEC.md 24.3.1.8), so a row that boots that disk and drives the
    calendar carries it itself - mtools, as the rows' fixtures already are.
    PKG defaults to $OS88_BUILD's deskcal.o88. Under $OS88_MEGA the copy is
    mega.img (system_disk), which carries the calendar already, and is left
    alone. Never hand it a shipped image: it writes the file it is given."""
    import subprocess
    if os.environ.get("OS88_MEGA"):
        return img
    if pkg is None:
        pkg = _build.at("build/deskcal.o88")
    env = dict(os.environ, MTOOLS_SKIP_CHECK="1")
    subprocess.run(["mmd", "-D", "s", "-i", img, "::/STIKAPPS"],
                   env=env, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    subprocess.run(["mcopy", "-o", "-i", img, pkg, "::/STIKAPPS/DESKCAL.O88"],
                   env=env, check=True)
    return img


def apps_disk(path):
    """system_disk's twin for a row that copies a shipped APPS floppy:
    build/megaapps.img under $OS88_MEGA - the apps disk with kern_mega's
    package arms (KERN-MEGA-PLAN 14.66)."""
    if not os.environ.get("OS88_MEGA"):
        return path
    return os.path.join(os.environ.get("OS88_MEGA_BUILD")
                        or os.path.dirname(os.path.abspath(path)),
                        "megaapps.img")


def emulator():
    """THE EMULATOR `launch` answers with: "86box" under $OS88_EMU=86box (or,
    for kern_mega, $OS88_MEGA_EMU=86box), "bochs" under $OS88_MEGA otherwise
    (kern_mega's first shim), else "marty". A row that must know which
    machine it is on asks this rather than reading the variables itself."""
    e = (os.environ.get("OS88_EMU") or "").lower()
    if e not in ("", "marty", "martypc", "86box", "qemu"):
        raise MartyError("$OS88_EMU=%s: the emulators a row can be handed to "
                         "are martypc (the default), 86box and qemu" % e)
    if e == "qemu" and not os.environ.get("OS88_MEGA"):
        return "qemu"               # (tools/os88qemuapi.py)
    if e == "86box" or (os.environ.get("OS88_MEGA") and (os.environ.get(
            "OS88_MEGA_EMU") or "").lower() == "86box"):
        return "86box"
    return "bochs" if os.environ.get("OS88_MEGA") else "marty"


def launch(image, apps=None, machine="os8088_5150_cga", addr=None,
           run_dir=None, boot=True, timeout=DEFAULT_TIMEOUT, extra=(),
           card=None, label=None, detach=False, rom=None, saver=False,
           zip=None, zip_wp=False):
    """Start a FRESH martypc_headless on `image` and return a booted Marty.

    **THE SCREEN SAVER IS TURNED OFF** unless `saver=True` - the rows whose
    subject is the saver pass that, and nothing else should. It is off the
    way os88ui.boot turns it off (no_saver's two bytes), applied by a guard
    the row's own waits run once the boot is over, once per boot and only on
    the kernel os88sym describes: see `_saver_guard`. That holds on every
    backend - MartyPC, Bochs and 86Box alike.

    `image` and `apps` are paths to floppy images (fd:0 and fd:1). `boot` is
    True to run until the screen settles (`settle`, the right answer on any
    machine), a NUMBER of seconds to run blind for that long, 0/False to
    return the machine PAUSED, or "up": run, and `kernel_up` - the desktop's
    STATE up, no picture settle - which the boot cache (on unless
    OS88_BOOTCACHE=0) can serve from a
    warm boot (tools/os88bootcache.py). The returned Marty owns the process: close() -
    or the `with` block - kills it, so a session cannot leak a survivor onto
    the next one.

        with os88marty.launch("build/os8088-360.img",
                              apps="build/apps360.img") as m:
            m.vram("cga")

    CONCURRENT INSTANCES ARE THE DEFAULT AND NEED NO ARGUMENT. `addr=None`
    asks the OS for a free port under the emulator's own bind and reads back
    what it picked, and the machine runs in a private directory under
    `build/martypc/inst/`. Two of these in one checkout - two terminals, two
    agents, two rows of the suite - do not see each other at all. The address
    is on the object afterwards (`m.addr`, `m.port`), which is what to hand to
    `tools/os88mouse.py` or anything else that takes one.

        with os88marty.launch(IMG) as a, os88marty.launch(IMG) as b:
            ...                                 # two machines, no arrangement

    Pass `addr` only to pin a port on purpose - a REPL you want to reattach to
    by hand, say. It is then yours to keep free, and a port already held is an
    error naming what holds it rather than a silent attach to the wrong
    machine.

    `card` is which video card the BOOT GATE watches, and it is needed only
    where os8088 is not driving MartyPC's primary - a two-card machine plus a
    `VIDEO=` kernel. Otherwise leave it: the primary is what os8088 picked.

    `label` is a word for `os88marty.py instances` to show, so a person
    looking at four running machines can tell which is whose. It defaults to
    the name of the script that called.

    `detach` leaves the machine RUNNING when this process ends - a lab bench
    rather than a session. `close()` then drops the connection and not the
    emulator, and `reap()` will never take it: an instance with no owner is
    normally an orphan, and one that says so on purpose is not. It is what
    `os88marty.py launch` uses, and what a workflow that boots once and then
    pokes at the machine from several commands wants; ending it is
    `os88marty.py kill <port>`.

    Raises rather than limping: a port that will not go quiet, an emulator
    that never answers, one that answered from a DIFFERENT process than the
    one just started, and a machine already part-way through its boot are all
    errors with a sentence each.
    """
    if boot == "up":
        # BOOT ON STATE, and the one spelling the boot cache can serve:
        # `launch(boot=False)` + `m.run()` + `kernel_up(m)` as one call
        # (soak-speed-2/core.md). A RUNNING machine at the end of its boot,
        # saver off unless `saver=True`. Under the boot cache a restore of
        # a boot another row paid for (tools/os88bootcache.py), when nothing
        # here is a keyword the cache cannot key on.
        import os88bootcache
        why = os88bootcache.eligible(machine, dict(
            label=label, timeout=timeout, **{k: v for k, v in (
                ("addr", addr), ("run_dir", run_dir), ("rom", rom),
                ("detach", detach or None), ("extra", list(extra) or None),
                ("zip", zip), ("zip_wp", zip_wp or None))
                if v is not None}))
        if why is None:
            m = os88bootcache.launch(image, apps=apps, machine=machine,
                                     card=card, saver=saver, label=label)
        else:
            m = launch(image, apps=apps, machine=machine, addr=addr,
                       run_dir=run_dir, boot=False, timeout=timeout,
                       extra=extra, card=card, label=label, detach=detach,
                       rom=rom, saver=saver, zip=zip, zip_wp=zip_wp)
            try:
                m.run()
            except BaseException:
                m.close()
                raise
        try:
            kernel_up(m)
        except BaseException:
            m.close()
            raise
        return m
    m = _launch(image, apps=apps, machine=machine, addr=addr,
                run_dir=run_dir, boot=boot, timeout=timeout, extra=extra,
                card=card, label=label, detach=detach, rom=rom,
                zip=zip, zip_wp=zip_wp)
    _saver_arm(m, not saver)
    if boot is True:                    # up and settled: no wait need come
        _saver_guard(m, force=True)     # first
    return m


def _launch(image, apps=None, machine="os8088_5150_cga", addr=None,
            run_dir=None, boot=True, timeout=DEFAULT_TIMEOUT, extra=(),
            card=None, label=None, detach=False, rom=None, zip=None,
            zip_wp=False):
    """`launch` less the saver: the backend chosen, the machine started."""
    import subprocess
    import time

    # $OS88_MEGA: the same row on kern_mega, under Bochs - every request
    # this module makes is answered by tools/os88megabochs.py instead
    # ...or under 86Box, with $OS88_MEGA_EMU=86box (or $OS88_EMU=86box): the
    # hardware Bochs has not got - a CGA, a Hercules, two cards, a real-time
    # Sound Blaster (tools/os88mega86box.py, docs/86BOX.md)
    emu = emulator()
    if os.environ.get("OS88_MEGA") and emu == "86box":
        import os88mega86box
        return os88mega86box.launch(image, apps=apps, machine=machine,
                                   boot=boot, label=label, extra=extra,
                                   run_dir=run_dir)
    # $OS88_EMU=86box without $OS88_MEGA: the SAME row, its own kernel and its
    # own disks, on 86Box - the machines MartyPC has not got: a 286 or a 386,
    # an AT's clock chip, a PS/2 mouse, a network card (tools/os88box86api.py,
    # docs/86BOX.md "kern_big rows on 86Box")
    if emu == "86box" and not os.environ.get("OS88_MEGA"):
        import os88box86api
        return os88box86api.launch(image, apps=apps, machine=machine,
                                   boot=boot, label=label, extra=extra,
                                   run_dir=run_dir)
    # $OS88_EMU=qemu: the SAME row on a private QEMU (tools/os88qemuapi.py,
    # docs/plans/soak-speed-2/qemubox.md) - the closed list's machines
    # (docs/TESTING.md) driven through os88ui rather than QMP by hand
    if emu == "qemu":
        import os88qemuapi
        return os88qemuapi.launch(image, apps=apps, machine=machine,
                                  boot=boot, label=label, extra=extra,
                                  run_dir=run_dir)
    if os.environ.get("OS88_MEGA"):
        import os88megabochs
        return os88megabochs.launch(image, apps=apps, machine=machine,
                                     boot=boot, label=label, extra=extra,
                                     run_dir=run_dir)

    base = base_run_dir()
    if not os.path.isdir(base):
        raise MartyError("no MartyPC run directory at %s - `make marty` first"
                         % base)

    # Clear up after sessions that DIED. This kills an orphan - an emulator
    # whose owning script is gone - and never a live, owned instance: the
    # blanket sweep that used to be here is `kill_all()` now, and is never
    # automatic. See the banner above.
    reap()
    _warn_oversubscribed(1)

    # $OS88_ROM puts a ROM in U28-U32 for EVERY launch that did not name one
    # (docs/plans/ROM-PLAN.md 5, SPEC.md 2.10): any row then runs as the
    # with-ROM arm of an A/B it never had to be written for. A ROM is cut
    # against one kernel and refuses every other, so a row booting the other
    # kernel simply runs without one - it is the operator's to point the
    # right ROM at the right rows. `rom=False` opts a row OUT (a row whose
    # no-ROM arm is the point: tests/romnodisk.py's control).
    if rom is None and os.environ.get("OS88_ROM"):
        rom = os.environ["OS88_ROM"]
    if rom is False:
        rom = None

    if label is None:
        label = os.path.basename(getattr(sys.modules.get("__main__"),
                                         "__file__", "") or "os88marty")
    # A FRESH home, and not merely a unique tag. The tag is pid-label-seq, and
    # a PID wraps in minutes on a busy box (pid_max 32,768), so a launcher can
    # land on the number a DETACHED bench's launcher had - the bench outlives
    # its launcher by design - and inherit its directory: makedirs(exist_ok)
    # let it, and _clone then overwrote the floppy the live bench had
    # mounted. Any existing directory is refused, live or ended, and _seq is
    # bumped until the name is one nobody has used.
    while True:
        tag = _tag(label)
        home = os.path.join(_inst_root(), tag)  # where the RECORD lives
        if not os.path.lexists(home):
            break
    if run_dir is None:
        run_dir = _private_run_dir(base, tag)   # ...which is also the run tree
        private = True
        if rom is not None:
            _stage_rom(run_dir, base, _build.at(rom))
    else:
        if rom is not None:
            raise MartyError("rom= needs a private run tree: it rewrites "
                             "that tree's configs/ and media/roms/, and a "
                             "caller-staged run_dir is shared")
        # A caller staging its own tree keeps its own isolation. Nothing here
        # can give it any: two runs in one directory share one media/floppies.
        # It is still REGISTERED, because `instances` and `reap` are about
        # processes rather than directories, and an emulator nobody can see is
        # the survivor this layer exists to make visible.
        if not os.path.isdir(run_dir):
            raise MartyError("no MartyPC run directory at %s" % run_dir)
        os.makedirs(home, exist_ok=True)
        private = False

    logpath = os.path.join(run_dir, "martypc.log")
    portfile = os.path.join(run_dir, "debug.port")
    # ALWAYS, not only on the auto path. A private tree is fresh and has none,
    # but a caller-staged one can carry the last run's, and reading a stale
    # port file is the stale-machine failure with a new cause: the number
    # parses, the connection succeeds, and it is somebody else's emulator.
    try:
        os.remove(portfile)
    except OSError:
        pass

    host = "127.0.0.1"
    if addr is None:
        # PORT 0: the kernel picks one under the emulator's bind, which is the
        # only allocation that cannot race. Probing for a quiet port from here
        # and then launching does race - the probe has let the port go by the
        # time the emulator asks for it.
        want = "%s:0" % host
    else:
        host, _, port = addr.rpartition(":")      # NOT parse_addr, which is
        if not host:                              # for seg:off memory addresses
            host, port = "127.0.0.1", addr
        port = int(port)
        held = [d for d in instances()
                if d["alive"] and d.get("port") == port]
        if held:
            d = held[0]
            raise MartyError(
                "port %d is already held by a running instance: pid %s, "
                "machine %s, started by pid %s%s. Launching there would "
                "either fail to bind or silently drive THAT machine. Leave "
                "`addr` unset and one will be allocated, or `os88marty.py "
                "reap` if its owner is gone."
                % (port, d.get("pid"), d.get("machine"), d.get("owner_pid"),
                   " [%s]" % d.get("label") if d.get("label") else ""))
        if not _port_free(host, port):
            raise MartyError(
                "%s:%d never went quiet: something is still holding the port, "
                "so a new emulator cannot bind it and this would silently "
                "drive the OLD one. `os88marty.py instances` says whether it "
                "is one of ours." % (host, port))
        want = "%s:%d" % (host, port)

    media = os.path.join(run_dir, "media", "floppies")
    os.makedirs(media, exist_ok=True)
    mounts = []
    staged = []                         # (drive, resolved source, copy, sha1)
    for i, src in enumerate((image, apps)):
        if src is None:
            continue
        # **RESOLVED AGAINST $OS88_BUILD** (tools/os88build.at). This is the
        # choke point the whole of docs/plans/SOAK-PARALLEL.md 14.2 turns on: 85
        # call sites hand this function a literal `build/...` string, and one
        # line here points every one of them at a frozen tree instead - so a
        # `make` in the shared build/ cannot be copied half-written into a
        # running instance. Unset, it is the identity function.
        src = _build.at(src)
        dst = os.path.join(media, "run%d.img" % i)   # a copy per DRIVE, inside
        staged.append((i, src, dst, _stage_floppy(src, dst)))  # an INSTANCE
        mounts += ["--mount", "fd:%d:media/floppies/run%d.img" % (i, i)]

    # OS88_MARTY_BIN runs another build of the emulator in this instance's
    # directory - how a debug_server.rs change is tried before it is staged.
    cmd = [os.environ.get("OS88_MARTY_BIN") or "./martypc_headless",
           "--machine-config-name", machine] + mounts + list(extra)
    env = dict(os.environ, MARTYPC_DEBUG_ADDR=want,
               MARTYPC_DEBUG_PORTFILE=portfile)
    # A PICOMEM (`_pm1`/`_pm2`, tools/martypc/patches/17-picomem.patch): its
    # firmware is libpmhost for that board, and its microSD a copy in this
    # instance's directory, because the card writes its config back to it.
    # $OS88_PMHOST and $OS88_PMSD, when the caller set them, win.
    pm = re.search(r"_pm([12])(?:_|$)", machine or "")
    if pm:
        ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        b = "v" + pm.group(1)
        env.setdefault("OS88_PMHOST", os.path.join(
            ROOT, "build", "picomem", b, "libpmhost-%s.so" % b))
        sd = os.environ.get("OS88_PMSD") or os.path.join(
            ROOT, "build", "picomem", "sd.img")
        env["OS88_PMSD"] = os.path.join(run_dir, "picomem-sd.img")
        shutil.copyfile(sd, env["OS88_PMSD"])
    # A ZIP DRIVE (`_zip*`, tools/martypc/patches/18-zip-lpt.patch): `zip` is
    # the HOST image it reads and writes IN PLACE - it is not copied, because
    # a Zip image is 100 MB of mostly nothing and the row wants to read what
    # the guest wrote straight back off the file (tools/os88zip.py). So the
    # row owns the path and builds it fresh. None leaves the drive empty (NOT
    # READY) until `m.zip_insert(path)`. `zip_wp=True` starts it protected.
    if zip is not None:
        env["OS88_ZIPIMG"] = os.path.abspath(zip)
    if zip_wp:
        env["OS88_ZIPWP"] = "1"
    log = open(logpath, "wb")
    proc = subprocess.Popen(cmd, cwd=run_dir, env=env, stdout=log, stderr=log)

    rec = {"pid": proc.pid, "pid_start": _proc_start(proc.pid),
           "port": None, "machine": machine,
           # THE FILE THAT WAS COPIED, not the string the caller passed: under
           # a frozen run `build/os8088-360.img` is the tree's image, and a
           # record naming the shared build/ sent a post-mortem (sheetsort,
           # 2026-11-06) to a file this machine never read.
           "image": next((os.path.abspath(s) for d, s, _, _ in staged
                          if d == 0), None),
           "apps": next((os.path.abspath(s) for d, s, _, _ in staged
                         if d == 1), None),
           "sha1": {str(d): h for d, _, _, h in staged},
           "run_dir": run_dir, "log": logpath, "label": label,
           "owner_pid": None if detach else os.getpid(),
           "detached": bool(detach), "started": time.time(),
           "private": private, "ended": False, "dir": home}
    _write_record(rec)

    def _die(msg):
        try:
            proc.kill()
            proc.wait(timeout=5)
        except Exception:
            pass
        rec["ended"] = True
        rec["ended_reason"] = msg[:200]
        _write_record(rec)
        _drop_instance(rec, heavy_only=True)   # the log stays: it is the
        raise MartyError("%s\n  log: %s" % (msg, logpath))   # whole answer

    # The emulator publishes the port it actually bound. Waiting for the FILE
    # rather than for a connection is what makes this exact: a port we merely
    # guessed could be answered by somebody else's emulator, and that is the
    # stale-machine failure in a new hat.
    port = None
    # A 20 ms poll on a 60 s deadline (was 240 x 0.25 s): the emulator
    # publishes its port ~0.3-1 s in, and the quarter-second floor was paid on
    # every launch of every row (docs/plans/soak-speed-2/core.md).
    end = time.time() + 60.0
    while time.time() < end:
        if proc.poll() is not None:
            try:                        # what the emulator found, BEFORE _die
                had = sorted(os.listdir(os.path.join(run_dir, "media")))
            except OSError as e:        # drops the private half of it
                had = "unreadable (%s)" % e
            _die("martypc_headless exited at once (rc=%s). The last lines of "
                 "the log say why - a missing ROM set and a port already held "
                 "are the two usual answers. media/ held %s at exit; "
                 "build/martypc/inst/drops.log says who removed what."
                 % (proc.returncode, had))
        try:
            with open(portfile) as f:
                text = f.read().split()
            if text:
                port = int(text[0])
                break
        except (OSError, ValueError):
            pass
        time.sleep(0.02)
    if port is None:
        _die("martypc_headless never published a debug port (%s). It is "
             "either still starting - a cold ROM load on a loaded box - or it "
             "failed before binding." % portfile)
    rec["port"] = port
    _write_record(rec)
    addr = "%s:%d" % (host, port)

    m = None
    end = time.time() + 40.0                     # wait for it to ANSWER
    while time.time() < end:                     # (was 80 x 0.5 s)
        if proc.poll() is not None:
            _die("martypc_headless exited while starting (rc=%s)"
                 % proc.returncode)
        try:
            m = Marty(addr, timeout=timeout)
            break
        except MartyError:
            time.sleep(0.05)
    if m is None:
        _die("martypc_headless never answered on %s" % addr)

    # IDENTITY, not a heuristic. `cycles == 0` says the machine has not run
    # yet, which a stale emulator paused at the start of its own boot also
    # says; the pid says it is THE PROCESS THIS FUNCTION STARTED and nothing
    # else can.
    who = m.cmd(cmd="ping")
    if who.get("pid") not in (None, proc.pid):
        m.close()
        _die("the debug server on %s answers as pid %s, and the emulator just "
             "started here is pid %d. That is somebody else's machine - "
             "nothing below would mean what it says."
             % (addr, who.get("pid"), proc.pid))
    if m.status()["cycles"] != 0:
        m.close()
        _die("attached to a machine that is already running: this is a STALE "
             "emulator, not the one just started. Nothing below would mean "
             "what it says.")

    # A DETACHED instance is not owned by this process, so close() must not
    # end it and must not retire its record: the whole point is that it
    # outlives the command that started it.
    m._proc = None if detach else proc            # so close() can end it
    m._rec = None if detach else rec
    m._detached = bool(detach)
    m.pid = proc.pid
    m.addr = addr
    m.port = port
    m.run_dir = run_dir
    m.pid = proc.pid
    # a MARTYPC_WAV capture: settle's windows need `advance_drains` then
    m._wav = bool(env.get("MARTYPC_WAV"))
    if boot:
        try:
            m.run()
            if boot is True:
                settle(m, gate=desktop_up, card=card)
            else:
                pace(m, boot)           # idle-box seconds, as guest time
        except MartyError as e:
            # A BOOT THAT FAILED KEEPS ITS EVIDENCE: close() deletes the
            # floppies at once, and a post-mortem of excitebikeflow and
            # sheetsort (both "the desktop never appeared", three minutes
            # apart, neither reproducible) had nothing left to look at.
            try:
                note = _boot_evidence(m, run_dir, staged)
            except Exception as why:             # never mask the real error
                note = " (keeping the evidence failed: %s)" % why
            m.close()
            raise MartyError(str(e) + note) from None
        except BaseException:                    # ...or the caller never gets
            m.close()                            # the object that owns the
            raise                                # process, and it survives
    return m


def write_png(path, w, h, rows):
    """1bpp rows out as a greyscale PNG, no dependencies (hercshot.py's)."""
    raw = b"".join(b"\x00" + bytes(255 if b else 0 for b in row) for row in rows)
    _png(path, w, h, raw, 0)


def write_png_rgb(path, w, h, data):
    """Packed rgb24 out as a truecolour PNG."""
    raw = b"".join(b"\x00" + data[y * w * 3:(y + 1) * w * 3] for y in range(h))
    _png(path, w, h, raw, 2)


def crop_rgb(m, x, y, w, h):
    """A rectangle of the card's RENDERED framebuffer, packed rgb24.

    THE CROP IS WHY, and it is the same reason in three tests: a claim like
    "only the number of draws changed" cannot be checked by a capture of ONE
    build, so the window's pixels are captured and diffed against the other
    build's.  Cropping to the WINDOW rather than to a band around the thing
    under test is deliberate - MartyPC's framebuffer is the CARD's, and on
    Hercules that is 720x350 against a 720x348 screen, so a band computed from
    guest coordinates lands beside its subject there.

    Clamped at the bottom edge and not at the right: a row is sliced, so a
    width past the edge silently wraps onto the next row rather than raising,
    which is a diff that fails for the wrong reason.
    """
    fw, fh, data = m.fbuf()
    x = max(0, min(x, fw))
    w = max(0, min(w, fw - x))
    out = bytearray()
    for row in range(max(0, y), min(y + h, fh)):
        o = (row * fw + x) * 3
        out += data[o:o + w * 3]
    return bytes(out)


# SPEC.md 7.1's arrow: 8 wide, 12 high. A drawn mouse cursor is the one thing
# guaranteed to be changing pixels in a graphics-mode capture that has nothing
# to do with what is being measured.
CUR_GW, CUR_GH = 8, 12


def strip_cursor(r):
    """Drop the update events that are ENTIRELY the mouse arrow.

    `gfx_lock` erases the arrow and `gfx_unlock` puts it back, so every locked
    draw can produce a second changed-frame a frame or two later, at the
    pointer and nowhere else. Those are not updates of the thing being
    measured, and they do not merely add noise - they SUBDIVIDE genuine stalls,
    so the interval histogram and the max-gap both come out flattering.

    Detected from the data rather than from the kernel: the arrow is a small
    fixed cell, so the most frequent bbox no bigger than CUR_GW x CUR_GH is it.
    That needs no listing offsets and survives a rebuild. Returns
    (changed, bbox, cell) with the cursor-only events zeroed.
    """
    ch = list(r["changed"])                 # two statements, not one tuple
    bb = r.get("bbox") or [None] * len(ch)  # assignment: the len(ch) in the
                                            # fallback reads ch BEFORE the
                                            # tuple binds it, so a server
                                            # older than bbox - which is any
                                            # martypc_headless built before
                                            # the pin moved - crashed here
                                            # with an UnboundLocalError
                                            # instead of degrading
    small = {}
    for c, b in zip(ch, bb):
        if c and b and (b[2] - b[0]) < CUR_GW and (b[3] - b[1]) < CUR_GH:
            small[tuple(b)] = small.get(tuple(b), 0) + 1
    if not small:
        return ch, bb, None
    cell = max(small, key=small.get)
    for i, (c, b) in enumerate(zip(ch, bb)):
        if c and b and tuple(b) == cell:
            ch[i] = 0
    return ch, bb, cell


def report_pace(r, minpx=1, nocursor=False):
    """Turn a per-frame changed series into a pacing verdict.

    SMOOTH IS LOW VARIANCE, not a high rate. The gaps between frames that
    actually changed are the update intervals; their spread is the jitter, and
    the jitter is what the eye calls judder. A 3,3,3,3 series and a 2,7,1,5
    series can have the identical mean and look completely different.
    """
    ch, cyc = r["changed"], r["cycles"]
    if nocursor:
        ch, _, cell = strip_cursor(r)
        if cell:
            print("  (excluding %d update(s) that were entirely the mouse arrow at %s)"
                  % (sum(1 for c, c2 in zip(r["changed"], ch) if c and not c2), list(cell)))
        else:
            print("  (--no-cursor: no arrow-sized recurring bbox found; nothing excluded)")
    per = (cyc[-1] - cyc[0]) / max(1, len(cyc) - 1) / (r["cpu_mhz"] * 1000.0)
    hits = [i for i, c in enumerate(ch) if c >= minpx]
    print("%dx%d, %d frames, %.2f ms/frame (%.1f Hz)"
          % (r["w"], r["h"], r["frames"], per, 1000.0 / per))
    if len(hits) < 2:
        print("  %d frames changed - nothing is animating." % len(hits))
        return
    gaps = [hits[i + 1] - hits[i] for i in range(len(hits) - 1)]
    mean = sum(gaps) / len(gaps)
    var = sum((g - mean) ** 2 for g in gaps) / len(gaps)
    sd = var ** 0.5
    hist = {}
    for g in gaps:
        hist[g] = hist.get(g, 0) + 1
    moved = [c for c in ch if c >= minpx]
    print("  updates      : %d in %d frames (%.1f%% of frames move)"
          % (len(hits), len(ch), 100.0 * len(hits) / len(ch)))
    print("  interval     : mean %.2f fr (%.1f ms) -> %.1f updates/s"
          % (mean, mean * per, 1000.0 / (mean * per)))
    print("  JITTER       : sd %.2f fr (%.1f ms), min %d, max %d fr (%.0f ms)"
          % (sd, sd * per, min(gaps), max(gaps), max(gaps) * per))
    print("  evenness     : %.2f  (sd/mean; 0.00 is perfect, >0.5 is visible judder)"
          % (sd / mean if mean else 0))
    print("  pixels/update: mean %d, max %d" % (sum(moved) // len(moved), max(moved)))
    print("  intervals    : " + "  ".join(
        "%dfr x%d" % (g, hist[g]) for g in sorted(hist)[:10]))

    # SPLIT BY SIZE, because a bimodal interval histogram almost always means
    # TWO THINGS are updating on two different rhythms and the summary above is
    # their interleaving rather than either one. Tracker's fullscreen is the
    # worked example: a small element ticking every frame and a big grid blit
    # every music row read together as "mean 3.8 frames", which is a number
    # describing nothing that is actually on screen.
    big = max(moved) // 4
    if len(set(moved)) > 1 and min(moved) < big:
        for name, keep in (("BIG   >=%d px" % big, lambda c: c >= big),
                           ("small < %d px" % big, lambda c: c < big)):
            idx = [i for i in hits if keep(ch[i])]
            if len(idx) < 3:
                continue
            g = [idx[k + 1] - idx[k] for k in range(len(idx) - 1)]
            mu = sum(g) / len(g)
            s = (sum((x - mu) ** 2 for x in g) / len(g)) ** 0.5
            hh = {}
            for x in g:
                hh[x] = hh.get(x, 0) + 1
            print("  %-14s n=%3d  mean %5.2f fr (%6.1f ms)  sd %5.2f  evenness %.2f  %s"
                  % (name, len(idx), mu, mu * per, s, s / mu if mu else 0,
                     "  ".join("%dfr x%d" % (k, hh[k]) for k in sorted(hh)[:6])))


def video_is_text(v):
    """Is the card in a TEXT mode? Ask the field that is LIVE on that card.

    `video` reports both `graphics` and `mode`/`text`, and on any given card
    one of them is a dead field left at its initial value:

      - on the **VGA**, `graphics` is dead - it answers false in mode 12h
        exactly as it does in mode 3 - so `mode`/`text` is the discriminator;
      - on the **MDA/Hercules**, `mode`/`text` is dead. os8088 puts the card
        into HGC graphics through 3BF/3B8 rather than through int 10h, so
        `display_mode()` still says `Mode0TextBw40` while `graphics` correctly
        says true. Trusting `text` there sends every Hercules capture down the
        rendered route and REFUSES `--kind herc` - and the VRAM route is the
        one whose output is byte-comparable with tools/hercshot.py, so every
        "0 differing pixels" check in this tree goes through it.

    The tell that one of them is dead is that they contradict each other:
    `graphics: true` with `text: true` cannot both be so.
    """
    if v.get("type") == "vga":
        return bool(v.get("text"))
    return not v.get("graphics", True)


def parse_addr(text):
    """`0060:0000`, `0x600` or `600` -> a flat address."""
    text = text.strip()
    if ":" in text:
        seg, _, off = text.partition(":")
        return (int(seg, 16) << 4) + int(off, 16)
    return int(text, 0)


def cmd_verify(m, args):
    """Dump the kernel and diff it against the build it should be."""
    img = open(args.image, "rb").read()
    ram = m.read(KERNEL_SEG << 4, len(img))
    diff = [i for i in range(len(img)) if ram[i] != img[i]]
    print(f"{args.image}: {len(img)} bytes")
    print(f"differing:  {len(diff)} ({100.0 * len(diff) / len(img):.2f}%)")
    bt = int.from_bytes(ram[0x0C:0x0E], "little")
    print(f"boot_ticks: {bt} live, 0x{int.from_bytes(img[0x0C:0x0E], 'little'):04x} in the file")
    if bt == 0xFFFF:
        print("  ...unstamped: this machine has not finished booting.")
    # Runs, not individual bytes: live state is contiguous variables, and a
    # list of 1,350 offsets tells you nothing a list of 60 runs does not.
    runs, start = [], None
    for i in range(len(img) + 1):
        d = i < len(img) and ram[i] != img[i]
        if d and start is None:
            start = i
        if not d and start is not None:
            runs.append((start, i - start))
            start = None
    print(f"in {len(runs)} run(s); the largest:")
    for off, ln in sorted(runs, key=lambda r: -r[1])[:8]:
        print(f"  +0x{off:04x} {ln:4d} bytes")
    return 0


# The verbs that are about the INSTANCES rather than about one machine, and so
# take no address. They are pre-dispatched below, before argparse sees a
# positional it would read as a host:port.
NOADDR_OPS = ("instances", "ps", "reap", "kill", "kill-all", "launch",
              "waitlog")


def waitlog_summary(path, top=25):
    """`os88marty.py waitlog FILE`: an OS88_WAITLOG summed per (kind, call
    site) - count, guest s, host s - heaviest host first, with the totals of
    the waits against the `between` gaps (the row's and the harness's own
    time between waits: soak-speed-2/core.md). Answers lines to print."""
    agg = {}
    tot = {}
    with open(path) as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) < 4:
                continue
            try:
                g, h = float(p[2]), float(p[3])
            except ValueError:
                continue
            k = (p[0], p[1])
            a = agg.setdefault(k, [0, 0.0, 0.0])
            a[0] += 1
            a[1] += g
            a[2] += h
            t = tot.setdefault("between" if p[0] == "between" else
                               "gap" if p[0] == "gap" else "wait",
                               [0, 0.0, 0.0])
            t[0] += 1
            t[1] += g
            t[2] += h
    out = ["%-8s %6s %9s %9s" % ("", "n", "guest s", "host s")]
    for k in ("wait", "between"):
        if k in tot:
            out.append("%-8s %6d %9.1f %9.1f" % (k, tot[k][0], tot[k][1],
                                                 tot[k][2]))
    out.append("")
    out.append("%6s %9s %9s  %-10s %s" % ("n", "guest s", "host s", "kind",
                                          "call site"))
    for (kind, site), (n, g, h) in sorted(agg.items(),
                                          key=lambda kv: -kv[1][2])[:top]:
        if kind == "gap":
            continue
        out.append("%6d %9.1f %9.1f  %-10s %s" % (n, g, h, kind, site))
    return out


def _fmt_age(secs):
    if secs < 90:
        return "%ds" % int(secs)
    if secs < 5400:
        return "%dm" % int(secs / 60)
    return "%.1fh" % (secs / 3600.0)


def main_instances(argv):
    """`instances` / `reap` / `kill-all` - the answer to "what is running?".

    THIS IS THE FIRST THING TO TYPE when a session is behaving as though
    something else is driving the machine. Before the instance layer there was
    no such question: one port, one emulator, and a `ps` that looked identical
    whether or not you were about to destroy somebody's run.
    """
    op = argv[0]
    args = argv[1:]
    if op == "waitlog":
        if not args:
            print("usage: os88marty.py waitlog OS88_WAITLOG-FILE [TOP]")
            return 2
        for line in waitlog_summary(args[0],
                                    int(args[1]) if len(args) > 1 else 25):
            print(line)
        return 0
    if op in ("instances", "ps"):
        rows = instances(include_ended="--all" in args)
        if not rows:
            print("no MartyPC instances (none started through "
                  "os88marty.launch, at least)")
            return 0
        print("%-6s %-7s %-22s %-10s %-7s %s"
              % ("PORT", "PID", "MACHINE", "OWNER", "AGE", "LABEL"))
        for d in rows:
            state = ("detached" if d["alive"] and d.get("detached") else
                     "running" if d["alive"] and d["owner_alive"] else
                     "ORPHAN" if d["alive"] else
                     "ended" if d.get("ended") else "gone")
            print("%-6s %-7s %-22s %-10s %-7s %s"
                  % (d.get("port") or "-", d.get("pid") or "-",
                     (d.get("machine") or "-")[:22],
                     "%s %s" % (d.get("owner_pid") or "-", state),
                     _fmt_age(time.time() - d.get("started", time.time())),
                     d.get("label") or ""))
        det = [d for d in rows if d["alive"] and d.get("detached")]
        if det:
            print("\n%d DETACHED: started to outlive their command and owned "
                  "by nobody, so `reap` will not touch them. End one with "
                  "`os88marty.py kill <port>`." % len(det))
        orph = [d for d in rows if d["alive"] and not d["owner_alive"]
                and not d.get("detached")]
        if orph:
            print("\n%d ORPHAN(s): alive, but the script that started them is "
                  "gone and nothing will close them. `os88marty.py reap` "
                  "clears those and touches nothing else." % len(orph))
        return 0
    if op == "launch":
        import argparse as _ap
        q = _ap.ArgumentParser(prog="os88marty.py launch",
                               description="Boot a machine and LEAVE IT "
                                           "RUNNING. Prints its address.")
        q.add_argument("image", help="the system floppy (fd:0)")
        q.add_argument("--apps", help="a second floppy (fd:1)")
        q.add_argument("--machine", default="os8088_5150_cga")
        q.add_argument("--label", default="bench")
        q.add_argument("--no-boot", action="store_true",
                       help="return the machine PAUSED at cycle 0")
        q.add_argument("--card", type=int, default=None,
                       help="which video card the boot gate watches, on a "
                            "two-card machine")
        b = q.parse_args(args)
        m = launch(b.image, apps=b.apps, machine=b.machine, label=b.label,
                   boot=(not b.no_boot), card=b.card, detach=True)
        print(m.addr)
        print("  pid %d, %s, log %s"
              % (m.pid, b.machine, os.path.join(m.run_dir, "martypc.log")),
              file=sys.stderr)
        print("  it OUTLIVES this command. `os88marty.py instances` lists it, "
              "`os88marty.py kill %d` ends it." % m.port, file=sys.stderr)
        m.close()                       # the connection, not the machine
        return 0
    if op == "kill":
        if not args:
            print("kill needs a port or a label - `os88marty.py instances`",
                  file=sys.stderr)
            return 2
        try:
            n = kill_one(args[0])
        except MartyError as e:
            print(e, file=sys.stderr)
            return 1
        print("killed %d instance(s)" % n)
        return 0
    if op == "reap":
        killed, removed = reap(verbose=True)
        print("reap: %d orphan(s) killed, %d finished instance(s) removed. "
              "Live instances with live owners were left alone."
              % (killed, removed))
        return 0
    if op == "kill-all":
        if "--yes" not in args:
            print("kill-all ends EVERY martypc_headless on this box, "
                  "including other sessions' - which is the damage the "
                  "instance layer exists to prevent. `reap` is almost always "
                  "what you want. Add --yes if you mean it.")
            return 2
        print("kill-all: %d process(es) ended" % kill_all())
        return 0
    return 2


def main():
    if len(sys.argv) > 1 and sys.argv[1] in NOADDR_OPS:
        return main_instances(sys.argv[1:])
    ap = argparse.ArgumentParser(
        description="Drive a headless MartyPC debug server.",
        epilog="Instance verbs take no address: instances | reap | kill <port> | kill-all | launch <image>")
    ap.add_argument("addr", help="host:port of the debug server. "
                                 "`os88marty.py instances` lists what is running.")
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    sub = ap.add_subparsers(dest="op")

    for name in ("status", "regs", "run", "pause", "reset", "screen", "history", "quit"):
        sub.add_parser(name)

    p = sub.add_parser("key"); p.add_argument("name")
    p = sub.add_parser("type"); p.add_argument("text")
    p = sub.add_parser("mouse", help="RELATIVE packets - to click something "
                                     "use tools/os88mouse.py")
    p.add_argument("dx", type=int); p.add_argument("dy", type=int)
    p.add_argument("--click", action="store_true")

    p = sub.add_parser("shot", help="the framebuffer as a PNG - no QEMU needed")
    p.add_argument("out")
    p.add_argument("--kind", choices=("cga", "herc"), default=None)
    p.add_argument("--rendered", action="store_true",
                   help="ask the CARD what it rasterised (rgb24) instead of "
                        "decoding guest VRAM. Automatic on VGA, where there "
                        "is no flat framebuffer to decode.")
    p.add_argument("--aperture", type=int, default=0)

    p = sub.add_parser("flicker", help="price a visible drawing defect in frames")
    p.add_argument("-n", "--frames", type=int, default=60)
    p.add_argument("--aperture", type=int, default=0)
    p.add_argument("--key", help="inject this MartyKey before capturing")
    p.add_argument("--click", action="store_true", help="inject a click before capturing")

    p = sub.add_parser("pace", help="frame pacing / smoothness over time")
    p.add_argument("-n", "--frames", type=int, default=300)
    p.add_argument("--aperture", type=int, default=0)
    p.add_argument("--min", type=int, default=1,
                   help="pixels that count as an update (default 1)")
    p.add_argument("--no-cursor", action="store_true", dest="nocursor",
                   help="drop update events that are entirely the mouse arrow")
    p.add_argument("--ignore", help="exclude a rect: x0,y0,x1,y1 (inclusive)")

    p = sub.add_parser("read"); p.add_argument("where"); p.add_argument("len", type=lambda x: int(x, 0))
    p = sub.add_parser("dump"); p.add_argument("where"); p.add_argument("len", type=lambda x: int(x, 0))
    p.add_argument("-o", "--out", required=True)
    p = sub.add_parser("write"); p.add_argument("where"); p.add_argument("hex")
    p = sub.add_parser("step"); p.add_argument("n", nargs="?", type=int, default=1)
    p = sub.add_parser("verify"); p.add_argument("--image", default="build/kernel.bin")
    p = sub.add_parser("zip-stats", help="the Zip drive's counters (SPEC.md 138.8)")
    p.add_argument("--reset", action="store_true")
    sub.add_parser("zip-eject", help="take the Zip disk out")
    p = sub.add_parser("zip-insert", help="put a host image in the Zip drive")
    p.add_argument("path")
    p = sub.add_parser("zip-wp", help="the Zip disk's write-protect switch")
    p.add_argument("on", choices=("0", "1"))

    a = ap.parse_args()

    try:
        with Marty(a.addr, timeout=a.timeout) as m:
            if a.op in (None, ""):
                print("os88marty:", json.dumps(m.status()))
                print("commands: status regs run pause reset step screen history "
                      "read dump write verify quit.  ^D to leave.")
                while True:
                    try:
                        line = input("marty> ").strip()
                    except EOFError:
                        print()
                        return 0
                    if not line:
                        continue
                    if line in ("q", "quit", "exit"):
                        return 0
                    parts = line.split()
                    try:
                        if parts[0] == "read":
                            print(m.read(parse_addr(parts[1]), int(parts[2], 0)).hex(" "))
                        elif parts[0] == "screen":
                            for row in m.screen():
                                print(" |", row.rstrip())
                        elif parts[0] == "step":
                            print(json.dumps(m.step(int(parts[1]) if len(parts) > 1 else 1)))
                        else:
                            print(json.dumps(m.cmd(cmd=parts[0])))
                    except (MartyError, IndexError, ValueError) as e:
                        print("error:", e)
            elif a.op == "read":
                print(m.read(parse_addr(a.where), a.len).hex(" "))
            elif a.op == "dump":
                data = m.read(parse_addr(a.where), a.len)
                open(a.out, "wb").write(data)
                print(f"{len(data)} bytes -> {a.out}")
            elif a.op == "write":
                print(m.write(parse_addr(a.where), bytes.fromhex(a.hex)), "bytes written")
            elif a.op == "step":
                print(json.dumps(m.step(a.n)))
            elif a.op == "zip-stats":
                print(json.dumps(m.zip_stats(reset=a.reset), indent=1))
            elif a.op == "zip-eject":
                print(json.dumps(m.zip_eject()))
            elif a.op == "zip-insert":
                print(json.dumps(m.zip_insert(a.path)))
            elif a.op == "zip-wp":
                print(json.dumps(m.zip_wp(a.on == "1")))
            elif a.op == "key":
                m.key(a.name); print("ok")
            elif a.op == "type":
                m.type_text(a.text); print("ok")
            elif a.op == "mouse":
                from os88mouserel import Rel      # the RELATIVE driver, and
                r = Rel(m, pace="wall")           # this verb is relative
                r.move(a.dx, a.dy)
                if a.click:
                    r.press(); r.release()
                print("ok")
            elif a.op == "shot":
                # VGA has no flat framebuffer to decode - mode 12h is four
                # planes behind the Graphics Controller - so it takes the
                # rendered route whether or not it was asked for. The 1bpp
                # adapters keep the VRAM route by default, because that is the
                # one whose output is byte-comparable with tools/hercshot.py
                # and so with every "0 differing pixels" check in this tree.
                # THE CAPTURE ROUTE IS CHOSEN FROM THE CARD'S MODE, never
                # guessed. `vram` decodes SPEC.md 39.3's banked GRAPHICS
                # layout; point it at a text screen and it reads
                # character/attribute pairs as pixel bits and produces a
                # plausible picture of nothing, with no error - which is
                # exactly what happened to a fullscreen text-mode app
                # (SPEC.md 53.4's FSXM_TEXT80). In text mode the rendered
                # route is the only one that means anything, and `screen`
                # is usually what you actually wanted.
                v = m.video()
                is_text = video_is_text(v)
                if is_text and not a.rendered and a.kind is None:
                    print("%s: card is in %s (a TEXT mode) - capturing the "
                          "RENDERED framebuffer.\n"
                          "  The VRAM route would decode character cells as a "
                          "bitmap and show you nothing real.\n"
                          "  For the characters themselves: os88marty.py <addr> screen"
                          % (a.out, v.get("mode")), file=sys.stderr)
                if a.kind is not None and is_text:
                    raise MartyError(
                        "--kind %s decodes a GRAPHICS framebuffer and the card is in "
                        "%s, a text mode. Drop --kind (the rendered route works in "
                        "every mode), or use `screen` for the characters."
                        % (a.kind, v.get("mode")))
                rendered = a.rendered or is_text or (a.kind is None and v["type"] == "vga")
                if rendered:
                    w, h, data = m.fbuf(a.aperture)
                    write_png_rgb(a.out, w, h, data)
                    lit = sum(1 for i in range(0, len(data), 3)
                              if data[i:i + 3] != b"\x00\x00\x00")
                    print("%s: %dx%d rendered, %d non-black of %d (%.1f%%)"
                          % (a.out, w, h, lit, w * h, 100.0 * lit / (w * h)))
                else:
                    w, h, rows = m.vram(a.kind)
                    write_png(a.out, w, h, rows)
                    lit = sum(sum(r) for r in rows)
                    print("%s: %dx%d, %d lit of %d (%.1f%%)"
                          % (a.out, w, h, lit, w * h, 100.0 * lit / (w * h)))
            elif a.op == "flicker":
                m.pause()
                if a.key:
                    m.key(a.key)
                if a.click:
                    m.mouse(0, 0, l=True)
                    m.mouse(0, 0)
                r = m.flicker(a.frames, a.aperture)
                per = r["cycles"] / r["frames"] / (r["cpu_mhz"] * 1000.0)
                print("%dx%d, %d frames, %.1f ms/frame, settled=%s"
                      % (r["w"], r["h"], r["frames"], per, r["settled"]))
                print("  VISIBLE REDRAW : %2d frames changed = %6.0f ms"
                      % (r["moved_frames"], r["moved_frames"] * per))
                print("  FLASH          : %2d frames with transient pixels = %6.0f ms, worst %d px"
                      % (r["flash_frames"], r["flash_frames"] * per, r["worst_transient"]))
                if not r["settled"]:
                    print("  ...NOT SETTLED: ask for more frames; every count above is "
                          "measured against a moving target.")
                for f in r["per_frame"]:
                    if f["changed"] or f["transient"]:
                        print("   frame %3d  changed %6d  transient %6d  %s"
                              % (f["frame"], f["changed"], f["transient"], f["bbox"] or ""))
            elif a.op == "pace":
                ig = [int(v) for v in a.ignore.split(",")] if a.ignore else None
                r = m.pace(a.frames, a.aperture, ig)
                report_pace(r, a.min, a.nocursor)
            elif a.op == "screen":
                for row in m.screen():
                    print(row.rstrip())
            elif a.op == "history":
                print(m.history())
            elif a.op == "verify":
                return cmd_verify(m, a)
            else:
                print(json.dumps(m.cmd(cmd=a.op)))
        return 0
    except MartyError as e:
        print(f"os88marty: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
