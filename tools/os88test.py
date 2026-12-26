#!/usr/bin/env python3
"""os88test - the regression suite, in two tiers with an ENFORCED BUDGET.

    python3 tools/os88test.py fast        # a commit you keep. Budget 30s.
    python3 tools/os88test.py full        # major work reaching the integration
                                          #   branch. Budget 3 min.
    python3 tools/os88test.py --list      # what is registered, and why
    python3 tools/os88test.py fast -k api # just the rows whose name matches

THIS IS THE HAND-DRIVEN RUNNER: ONE INVOCATION, IN THE FOREGROUND, THAT YOU
WAIT FOR.  For a whole tier - and for anything that is going to take more than
a few minutes - the command is `tools/os88soak.py` (`check`, then `start`),
which preflights the box, builds the on-demand artefacts, runs ONE LANE PER
CORE, detaches so it survives your shell, and journals every row so
`start --resume` picks up where a reclaimed container left off.

**AND THE ONE MISTAKE THAT COSTS REAL TIME IS INVOKING THIS ONCE PER ROW.**
An invocation has ~22 s of fixed cost before any row runs - python, the
registry, the capability probe and the kernel-map identity check, which
re-assembles the whole kernel to prove the map describes the binary under
test.  That is paid once per CALL, not once per row, and it is invisible in
the summary line because the runner reports row time.  Measured on the 24
Clear Skies rows, 1,021 s of declared row time:

    one call, `soak -k 'skies*'`          353.6 s   (lane of 3)
    one call per row, `-k <one row>`     ~1,549 s   = 1,021 + 24 x 22

A single row measured **45.0 s wall for a 23.0 s row**.  So pass a GLOB and
let one call cover the family: `soak -k 'skies*'` (or several `-k`), never a
loop over row names.  A development cycle that feels inexplicably slow is
usually this, and it took a whole session to find the first time.

THE LANE IS NOT 1, and two places in this tree said it was until somebody
measured them.  `_default_mj()` below is CORES-1, and `make test-soak` passes
no width at all - so both it and a bare `soak -k ...` already fan the emulator
rows out.  `--marty-jobs` overrides per call and `$OS88_MARTY_JOBS` for a
whole container, which is the one to set when SEVERAL AGENTS share a box:
three agents each defaulting to three lanes oversubscribe a four-core machine
without any of them knowing.

WHEN EACH TIER IS RUN is docs/TESTING.md's `When to run which tier`, and it
is the authority: none of the three is a per-commit gate.  `full` is four
minutes and the whole soak is nearly two hours, so a change is covered by the
ROWS about the thing it touched - `soak -k '<subject>*'`, one call, minutes -
far more often than by any tier.

WHY THIS EXISTS.  This tree had ninety test scripts and no way to run them.
Each one is a real gate - `tests/dockmark.py` and `tests/heapsame.py` are
better written than most of the code they check - and each one had to be
remembered, by name, by somebody who already suspected the bug it catches.
That is exactly the failure mode `tools/checkdocs.py`'s header describes one
level up: *a check nobody types has accumulated 34 findings*.  A merge does
not know which of the ninety it should have run, so it ran none.

THE BUDGET IS THE FEATURE, and it is why this is a runner rather than a
shell script that calls everything.  A suite with no ceiling grows until it
is too slow to run, and a suite too slow to run is not run - which is the
state this repo was already in with zero seconds on the clock.  So each tier
declares a budget in seconds and THE RUNNER FAILS WHEN THE TIER OVERRUNS IT,
green tests or not. The seconds are CHARGED IN CPU (see `charge`): each row's
own user+sys laid out over the runner's lanes, which is the wall clock of an
idle box, so a loaded one cannot fail the tier for being loaded.  Adding a test that does not fit is therefore a visible,
failing decision about what to take out or move down a tier, made by the
author who added it, rather than a slow drift discovered by whoever finally
gives up on the suite.

Each row also declares its OWN expected seconds, and the runner reports any
row that overran its declaration by more than `SLIP`.  Without that the tier
budget is spent by whichever test happens to run last, and the row that
actually got slower is invisible.

THE TWO TIERS ANSWER DIFFERENT QUESTIONS.

  fast   Host-side only: no emulator, no floppy, no video.  It reads what
         `make` just built - the kernel binary, the packages, the images -
         and checks the invariants that break SILENTLY.  It is cheap enough
         to hang off the default build, which is the only placement that
         makes a gate unskippable (`checkdocs` and `os88ovlchk.py` are the
         precedent).

  full   fast, plus the build matrix `all` never builds (kern_small and
         every knob), plus the emulator tests that put pixels on a screen.

WHAT A TIER MAY NOT DO.  `fast` may not build anything: it runs after `make`
and inspects its output, so a `fast` row that shells out to `make` is
measuring the build, not the tree.  `full` may build, and does.

SERIAL ROWS.  Emulator tests carry `serial=True` and share a lane behind the
host-side rows, which fan out across the others.  That used to be forced:
every emulator test drove one debug server on one fixed port, and two rows in
parallel would not fail - the second would silently drive the FIRST one's
machine.  It is not forced any more.  `os88marty.launch` gives every instance
its own port, its own run directory and its own disks (docs/MARTYPC-DEBUG.md),
so `--marty-jobs N` widens that lane to N.

QEMU ROWS SHARE IT TOO (docs/plans/SOAK-PARALLEL.md 17).  Sixty of them ran
one at a time for the MartyPC lane's old reason - one socket, build/qmp.sock,
one pidfile, build/qemu.pid, and the shared images booted in place - and the
fix is MartyPC's: tests/os88qemu.py gives every process a directory of its own
(RUNDIR, under the $OS88_QEMU_DIR this runner hands each QEMU row), and
`os88qemu.make_test(...)` is `make test` with a private socket, pidfile and
disk copies.  A timed-out row's sweep is over THAT directory, never
build/*.pid, so it cannot kill a neighbour's machine.

The one thing a QEMU row cannot make private is a fixed HOST PORT: a slirp
guest reaches the host at 10.0.2.2:<port>, the port is baked into fixtures,
and `guestfwd` is refused on the gateway.  So a row declares it -
`Row(locks=("port:8090",))` - and the lane never runs two rows holding one
name at once, picking another row meanwhile rather than parking a lane on the
wait (`_locked_lane`).  tests/os88qemu.py's `lease_port` is the cross-runner
half: another checkout's soak serving the same port is waited for.

BOCHS AND 86BOX ROWS SHARE IT LAST (docs/plans/SOAK-PARALLEL.md 18).  The
333 `mega-*`/`box-*` ports were serial and needed neither `marty` nor `qemu`,
so they fell out of the lane by its admission test alone - a full soak spent
hours running one Bochs at a time on a four-core box.  Their instances were
private already: a Bochs row is handed an X display ($OS88_BOCHS_DISPLAY) and
a run dir under build/bochs/inst/, an 86Box one a socket, a run dir and a
GDB port.  What was NOT private is the SCRIPT's own scratch - a fixed
build/<name>-run.img is private against every other script and not against
the same script's port - so the lane holds every row's script as an implicit
lock (`lane_locks`), and two rows of one script never run at once.

...AND A BOCHS ROW IS A QUARTER OF A LANE (docs/plans/SOAK-PARALLEL.md 19).
`sync=slowdown` and the clock preload cap a Bochs guest at real time, so a
Bochs row keeps ~0.1-0.25 of a core busy where a MartyPC row keeps one; the
lane is a budget of `--marty-jobs` cores, a Bochs-only row weighs
`1/--bochs-per-core` of one (BOCHS_PER_CORE, 4) after its first BOCHS_WARM
seconds and a whole one before, a fractional row waits for BOCHS_IDLE idle
cores on the box, and every other row weighs 1 as it did.

WHAT STILL RUNS ALONE, and it is no longer about the emulator.  TWO flags,
and they are different claims:

  * `builds=True` - the row shells out to `make` IN THE SHARED TREE, so it
    rewrites `build/` under any row reading it.  It cannot share the TREE, and
    `tests/unit/t_registry.py` checks this one against the script rather than
    trusting it.  A row that builds into a tree of its own
    (`tools/os88build.py`) is NOT one of these, and that gate refuses the flag
    on one: the whole point is that a knob kernel no longer needs the tree.
  * `alone=True` - the row's ANSWER needs the machine to itself.  A row whose
    assertion is a RATE cannot share four cores with two other guests; nor can
    one whose clicks are paced by a host-timed settle.  It can share the tree
    and only needs the CORES.

Both keep the row out of the shared lane whatever `--marty-jobs` says, and
both land it in the one-at-a-time lane of the SAME run - so "the whole soak
except the rate rows, then the rate rows" is one command now and not two.

WHY THE DEFAULT IS CORES-1, and it USED TO BE 1.  The old reasoning was
arithmetic rather than caution about isolation (`tests/martyconc.py` is the
gate on that): guest cycle counts are unaffected by width, being counted
rather than timed, but a row's declared `secs`, its timeout and `settle`'s
patience were all HOST seconds - so widening the lane spent slack some rows
had not got.

That is the half that changed.  Those waits are denominated in GUEST time now
(`os88marty.GUEST_HZ`), so what a row is allowed is the same on a busy box as
an idle one, and contention can no longer explain a failure.  The measurement
is `docs/plans/SOAK-PARALLEL.md` 1: twelve rows at width 3 with two extra CPU hogs
passed 12/12 and ran 1.06x slower than the same rows alone.  On the pre-merge
gate - nearly all emulator rows - the default took 402s to 227.5s.

CORES-1 rather than CORES: the missing core is what a check-in, an editor or a
small side task runs on, and a run sized to fill the box exactly is one that
anything else on the box perturbs.  `$OS88_MARTY_JOBS` and `--marty-jobs`
override.

CAPABILITIES.  A row names what it needs (`marty`, `qemu`, `cc`, `net`) and
is SKIPPED, loudly, when the machine has not got it - a container with no
MartyPC build still gets the whole host-side tier rather than a wall of red.
`--strict` turns a skip into a failure, which is what CI wants once the
capability is known to be there.
"""
import argparse
import concurrent.futures
import fnmatch
import codecs
import os
import shutil
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402

# The tier ceilings, in seconds. These are the numbers in the request that
# made this suite exist and they are not advisory - see the header.
# The tier ceilings, in seconds. `soak` has none by design - it is where a
# test goes when it is worth having and does not fit the gate.
BUDGET = {"fast": 30, "full": 180, "soak": None}

# How far a row may overrun its own declared `secs` before it is reported.
# Generous on purpose: this is here to catch a row that got 3x slower, not
# to police a loaded machine.
SLIP = 2.0

# ...and how far UNDER it may come in before that is reported instead. A row
# is declared at what it costs; one that returns in a twentieth of that did
# not do the work, whatever its exit code says. Deliberately far from 1.0 -
# this is for the row that ran nothing at all (0.1s against 60), not for one
# that got quicker.
UNDER = 0.05


def scratch_tmpdir(environ=None):
    """Point every row's `tempfile` at `build/tmp/` unless $TMPDIR says else.

    Every `/tmp` in tests/ and tools/ goes through `tempfile.gettempdir()`
    (HANDOFF-APPS-SHARED 0.5, A5), so setting $TMPDIR keeps a row's scratch
    inside the checkout - which is the rule for agents sharing a box, and the
    end of two worktrees' rows meeting in one `/tmp`. Nothing set it, so
    every caller had to remember to. The runner is the one place every row
    passes through: rows are its subprocesses and inherit the variable, and
    os88soak and os88bisect both run rows through this file.

    WHY `build/tmp` OF THE CHECKOUT AND NOT THE SOAK'S FROZEN TREE. A soak's
    rows read their artefacts from `build/trees/<key>/` through
    `os88build.at()`, and it might look right for their scratch to live there
    too. It is not, for two reasons:

      * the path has to stay SHORT. A QMP socket is an AF_UNIX path and those
        stop at ~107 bytes; `tests/rdxms.py` makes its socket inside a
        `mkdtemp()`, and from an agent's worktree a frozen tree's tmp puts it
        at ~117. `build/tmp` is 20 bytes shorter than a tree's;
      * scratch is not an artefact. `at()` re-bases only a path SPELLED
        `build/...`, and `gettempdir()` is absolute, so a row's scratch file
        is the same file at every later step whether or not a tree is in
        play - which is the property that matters. A tree is re-used by the
        next run with the same key; scratch belongs to nobody's tree.

    `make clean` takes `build/tmp` with everything else, which is no loss:
    it takes the frozen trees too. Created here because `gettempdir()`
    silently falls back to `/tmp` when $TMPDIR names a directory that does
    not exist. An explicit $TMPDIR - even `/tmp` - is the caller's and wins.
    """
    env = os.environ if environ is None else environ
    if env.get("TMPDIR"):
        return env["TMPDIR"]
    d = os.path.join(ROOT, "build", "tmp")
    os.makedirs(d, exist_ok=True)
    env["TMPDIR"] = d
    if environ is None:
        import tempfile
        tempfile.tempdir = None     # re-read on the next call in THIS process
    return d

GREEN, RED, YELLOW, DIM, OFF = "\033[32m", "\033[31m", "\033[33m", "\033[2m", "\033[0m"
if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
    GREEN = RED = YELLOW = DIM = OFF = ""


def _default_mj():
    """How many emulator rows run at once, unless told otherwise.

    IT USED TO BE 1, and the header above still carries the reasoning: guest
    cycle counts are exact at any width, but `settle`, `until` and a row's
    timeout were HOST seconds, so widening the lane spent slack some rows had
    not got. That is the half that changed. Those waits are denominated in
    GUEST time now (os88marty.GUEST_HZ), so what a row is allowed is the same
    on a busy box as an idle one, and the measurement behind it is
    docs/plans/SOAK-PARALLEL.md 1: twelve rows at width 3 with two extra CPU hogs
    passed 12/12 and ran 1.06x slower than the same rows alone.

    CORES-1, for the reason os88soak.py's `widths()` gives at length: the
    missing core is what a check-in, an editor or a small side task runs on,
    and a run sized to fill the box exactly is one that anything else on the
    box perturbs. Measured on the `full` tier, which is the one that
    benefits most because it is nearly all emulator rows: 402s -> 227.5s.

    $OS88_MARTY_JOBS still overrides, and so does `--marty-jobs`.
    """
    env = os.environ.get("OS88_MARTY_JOBS")
    if env:
        try:
            return max(1, int(env))
        except ValueError:
            pass
    try:
        n = len(os.sched_getaffinity(0))
    except AttributeError:
        n = os.cpu_count() or 2
    return max(1, n - 1)


def capabilities():
    """What this machine can actually run.

    Probed rather than configured, because the answer differs between a
    developer's box, this container and the field machine's owner - and a
    suite that has to be configured before it runs is one more thing to be
    wrong.
    """
    caps = set()
    if shutil.which("nasm"):
        caps.add("nasm")
    # THE OTHER ASSEMBLER, and not the same capability. `nasm` above is "this
    # box can assemble at all"; this is "this box can answer whether the tree
    # still assembles under nasm 3", which CONTRIBUTING.md's 2.16 floor makes
    # a separate question rather than a stricter one. os88build.nasm3() reads
    # `-v` rather than trusting a name, so a `nasm3` that is a symlink to 2.16
    # is absence and the row SKIPS.
    if os88build.nasm3():
        caps.add("nasm3")
    if os.path.exists(os.path.join(ROOT, "build/martypc/run/martypc_headless")):
        caps.add("marty")
    if shutil.which("qemu-system-i386") or shutil.which("qemu-system-x86_64"):
        caps.add("qemu")
    # ...and one that survives an interrupt taken on a stack in VGA memory,
    # which QEMU 8 does not (os88build.qemu9() has the defect). Only a row
    # that RESUMES a hibernate under QEMU needs it.
    if os88build.qemu9():
        caps.add("qemu9")
    # ...and one whose DMA follows the GUEST's clock under -icount
    # (os88build.qemuvt(): tools/qemu9/'s patches, by its --version)
    if os88build.qemuvt():
        caps.add("qemuvt")
    # The BINARY, not the directory: build/cc exists from the moment
    # tools/setup-cc.sh starts cloning, so a half-finished or failed setup
    # would grant the capability and turn a skip into a confusing build
    # error. Every other probe here names the artifact it needs; this one
    # named its parent.
    if os.access(os.path.join(ROOT, "build/cc/SmallerC/smlrcc"), os.X_OK):
        caps.add("cc")
    # CLANG and objdump: the on-demand DOOM32.BIN's compiler (SPEC.md 141.3)
    # and what reads its objects back. Not `cc` above, which is SmallerC
    if shutil.which("clang") and shutil.which("objdump"):
        caps.add("clang")
    # Pillow, for a row that WRITES a picture through it (pxsshots). Probed
    # by import rather than by name, because a missing module reached the
    # row as a traceback and a FAIL instead of a skip.
    if os88build.have_pil():
        caps.add("pil")
    # A WINDOW for the builder (tests/vbtguiwin.py): a python whose tkinter
    # imports - not always this one, a container's newest python3 having no
    # Tk where its python3.12 does - and xvfb-run to give it a display
    if os88build.tk_python():
        caps.add("tk")
    # unicorn, for the one row that runs driver code against a MODEL of a
    # card no emulator here carries - the PicoMEM (tests/picomem.py).
    if os88build.have_unicorn():
        caps.add("unicorn")
    # ...and the PicoMEM's OWN FIRMWARE built for the host (tools/picomem,
    # docs/plans/completed/PICOMEM-EMU-PLAN.md), which the same row's fw legs run the
    # driver against in place of the model
    if os88build.have_pmhost():
        caps.add("pmhost")
    # Bochs and its X tools, for the one row that boots kern_mega there
    # (tests/megatrap0.py): QEMU checks no segment on a data access, so a
    # #GP census under it counts nothing (docs/BOCHS.md)
    if os88build.have_bochs():
        caps.add("bochs")
    if os88build.have_86box():
        caps.add("86box")
    # rgbds at tools/gbclock.py's pinned commit, for `gbsound`, whose ROM is
    # ours and assembled on the box (tools/gbours.py). Built on demand and
    # with the network, so its absence is a SKIP rather than a fetch.
    if os88build.have_rgbds():
        caps.add("rgbds")
    # ffmpeg AND numpy, the encoder front end's (tools/os88venc.py, SPEC.md
    # 98.2.1). Nothing in the build needs either, so they are a capability
    # and not a dependency, and `make deps` does not install ffmpeg's
    # hundreds of MB for one row.
    if shutil.which("ffmpeg") and shutil.which("ffprobe") and \
            os88build.have_numpy():
        caps.add("ffmpeg")
    # ...and numpy alone, for a row that builds its fixtures with the
    # encoder's picture code but never runs ffmpeg (tests/vidposter.py).
    if os88build.have_numpy():
        caps.add("numpy")
    # Node, which runs a game's own web page as the reference for what the
    # guest shows (tests/flipper/ffkpage.js). Not a build dependency.
    if shutil.which("node"):
        caps.add("node")
    # LAME, the host encoder and decoder XTMP3's fixtures were made with
    # (tools/x3fixtures.py) and the reference its integer model is compared
    # against (`x3sim.py --compare`, mpglib behind `lame --decode`). A tool,
    # never vendored and never a build dependency: the fixtures are committed,
    # so only the comparison needs it, and a box without it SKIPS that row.
    if os.environ.get("LAME") or shutil.which("lame"):
        caps.add("lame")
    # mtools, which tests/instkeep.py plants a user's files with on a copy of
    # the fixture partition (SPEC.md 52.10.15) - a HOST-side FAT writer that
    # is not os88disk.py, so the fixture is not built by the tree under test.
    if shutil.which("mcopy") and shutil.which("mattrib"):
        caps.add("mtools")
    # a private mount namespace, which `httpmountname` (tests/httpmount.py
    # --name) binds its own /etc/resolv.conf over so QEMU's slirp asks a stub
    # resolver: `unshare -m` plus `mount --bind`, so Linux and root. A Mac
    # has neither and the row died on EACCES in 1.6s instead of skipping.
    if sys.platform.startswith("linux") and shutil.which("unshare") and \
            os.geteuid() == 0:
        caps.add("unshare")
    # DOSBox, which carries a DOS of its own and runs headless: OS88CZ.COM's
    # row (tests/czdos.py, SPEC.md 20.17.4) runs the program under it. No DOS
    # is in this repository and none can be, so a DOS program's own gate
    # needs one from somewhere, and this is the one apt has.
    if shutil.which("dosbox"):
        caps.add("dosbox")
    # WIREFRAME is an instrument and does not ship (SPEC.md 78.9), so `all`
    # builds wire.o88 and NO shipped floppy carries it - the disk comes from
    # `make wiredisk` and nothing in the suite runs that. Without this, the
    # two rows that drive it (wireflick, uilat) FAIL on a tree that
    # simply has not built it, and a failure meaning "this box has no disk"
    # buries the failures that mean something. Named for the artifact, per the
    # note above.
    # THROUGH `at`, because a frozen run reads the tree and not `build/`
    # (docs/plans/SOAK-PARALLEL.md 14.2). Probing the shared directory granted the
    # capability off a disk the rows could not open: `uilat` and `wireflick`
    # (and `wirefps`, since deleted) ran and died on FileNotFoundError instead of skipping - the
    # one outcome a probed capability exists to prevent.
    if os.path.exists(os88build.at("build/wire360.img")):
        caps.add("wiredisk")
    # PageDesk's package, which `all` does not build: it is a C package
    # (SPEC.md 73) and `make pagedesk`, `pagedeskdisk`, `allapps` and `live`
    # build it on demand. `pd360` repacks the 360KB program disk from it, and
    # on a clean tree it FAILED `make` on "build/pagedesk.o88 is built" -
    # the release build of 20261111 hit it first, because every tree it had
    # run on had built the package already.
    if os.path.exists(os88build.at("build/pagedesk.o88")):
        caps.add("pagedesk")
    # Regulus Run's WATCHDOG (REGULUS-SPEC 19.10.10), a build knob (`make
    # RRWATCH=0` turns it off): `regulus-watchdog` asks about a spine that HAS
    # it, so a tree built without it SKIPS that row rather than failing it.
    try:
        with open(os88build.at("build/rrgen/rrwatchsw.inc")) as f:
            if "RR_WATCH 1" in f.read():
                caps.add("rrwatch")
    except OSError:
        pass
    # Microsoft's Windows programs, which WIN16's rows play (SPEC.md 124.15)
    # and which this tree never carries: the win16-reference skill puts them
    # in build/win16/ on a box that has them, and every other box SKIPS.
    if os.path.exists(os88build.at("build/win16/W31MINE.EXE")):
        caps.add("win16samples")
    # ...and the Open Watcom fixtures (`make win16fixtures`, on demand: it
    # fetches a compiler), whose FPX.EXE is the newest of them
    if os.path.exists(os88build.at("build/win16/FPX.EXE")):
        caps.add("win16fixtures")
    # `skiesdiag` WANTED ONE OF THESE and got `wants=` instead, which is the
    # note worth leaving. It opens a PRIVATE TREE (a -DCSDIAG build of a
    # package that ships without it), nothing in the suite built one, and the
    # row printed "SKIP" and returned 0 - so a soak scored it `ok` in 0.1s
    # against 20s declared and the watchdog went untested for its whole life.
    # A capability probed on that tree fixes the false green and NOT the
    # staleness: existence is not freshness (docs/WRITING-TESTS.md 13 row 33),
    # and an apps/skies edit then leaves a tree that exists and lies. `wants=`
    # runs make on it every time, which is both.
    return caps


class Result:
    __slots__ = ("row", "ok", "skipped", "secs", "output", "reason", "cpu")

    def __init__(self, row, ok, skipped, secs, output, reason="", cpu=None):
        self.row, self.ok, self.skipped = row, ok, skipped
        self.secs, self.output, self.reason = secs, output, reason
        # CPU seconds the row and everything it waited on consumed (user +
        # sys, from wait4). None when it was never reaped here - a skip, or a
        # row that could not start. See `charge` for why it is kept.
        self.cpu = cpu


# A ROW'S TIMEOUT IS CHARGED LIKE THE BUDGET: in the CPU its process tree
# spends, with the wall clock only a backstop this many times wider. The
# timeout is there to stop a hung emulator eating the tier, and a hung emulator
# SPINS - it is caught on CPU exactly as fast as before. What the wall clock
# alone also caught was a row that was merely QUEUED: `mirror` (4.5s declared,
# 60s timeout) timed out at 60 wall seconds with seven agents and their
# emulators on four cores, having done no more work than it does in four. A
# row that hangs WITHOUT spinning - a socket nobody answers - still ends, at the
# backstop.
#
# ONLY WHERE THE CPU CAN BE SEEN. With no /proc (macOS) `_tree_cpu` answers
# None, and every QEMU launcher in tests/ runs `-daemonize`, which reparents
# the emulator to init and out of the row's tree - so a hung QEMU row is a
# Python asleep on QMP that never trips the CPU limit. Either way the declared
# timeout is the WALL limit again, as it was before any of this: a backstop
# five times wider made a wedged 470s row run for thirty-nine minutes.
WALL_BACKSTOP = 5.0


def _tree_cpu(root):
    """CPU seconds (user + sys) of `root` and every live descendant, plus what
    they have already reaped - or None where /proc cannot answer (not Linux),
    in which case the wall backstop is all that bounds the row."""
    try:
        hz = os.sysconf("SC_CLK_TCK")
        kids, stat = {}, {}
        for d in os.listdir("/proc"):
            if not d.isdigit():
                continue
            try:
                raw = open("/proc/%s/stat" % d).read()
            except OSError:
                continue
            f = raw[raw.rindex(")") + 2:].split()
            pid, ppid = int(d), int(f[1])
            kids.setdefault(ppid, []).append(pid)
            stat[pid] = sum(int(x) for x in f[11:15])   # utime stime cutime cstime
        if root not in stat:
            return None
        total, todo = 0, [root]
        while todo:
            q = todo.pop()
            total += stat.get(q, 0)
            todo.extend(kids.get(q, ()))
        return total / float(hz)
    except (OSError, ValueError, IndexError):
        return None


def _qemu_cpu(qdir, seen):
    """CPU seconds of the QEMUs a row launched, found by the pidfiles in its
    own directory (OS88_QEMU_DIR). They daemonize - reparented to init, out
    of the row's process tree - so `_tree_cpu` never sees them; and an
    instance that has EXITED is reaped by init and its time is gone, so
    `seen` keeps the last reading of every pid and the total never falls."""
    import glob
    hz = os.sysconf("SC_CLK_TCK")
    for pf in glob.glob(os.path.join(qdir, "**", "*.pid"), recursive=True):
        try:
            pid = int(open(pf).read().strip())
            raw = open("/proc/%d/stat" % pid).read()
        except (OSError, ValueError):
            continue
        f = raw[raw.rindex(")") + 2:].split()
        seen[pid] = max(seen.get(pid, 0.0),
                        sum(int(x) for x in f[11:13]) / float(hz))
    return sum(seen.values())


def _timeout_note(p, which, wall, cpu, limit, charged):
    """Say WHICH limit ended a timed-out row, on `p.os88_timeout` as (short,
    long) - so a TIMEOUT line tells "the host was slow" from "it hung".

    THE TWO ARE DIFFERENT FIXES (docs/plans/soak-speed-2/flake.md). The CPU
    limit trips only on work actually done: the row's tree spent more CPU
    than its timeout, which a loaded box cannot cause - a guest that spins
    in a hang, or a row that really costs more than declared. The WALL
    limit (WALL_BACKSTOP x wider) trips on a row that was not given the CPU
    or was blocked on something that never answered: with the box's load
    beside it, a timeout at a load past the core count with little CPU
    spent is the host's, not the row's. Advisory only - nothing here
    changes when a row is stopped."""
    if getattr(p, "os88_timeout", None):
        return                          # (the terminate's own reap: keep
    try:                                # the limit that ended the row)
        la = os.getloadavg()[0]
    except OSError:
        la = -1.0
    n = os.cpu_count() or 1
    cpu_s = "?" if cpu is None else "%.0f" % cpu
    # THE RUN QUEUE IS THE WITNESS (/proc/<pid>/schedstat: ns on a CPU, ns
    # RUNNABLE and waiting for one), over the row's live process tree: a row
    # the host starved waited on the queue; a row that hung waited on
    # nothing the scheduler knows about. Load alone cannot tell them apart -
    # a sleeping row on a box at load 30 is still a hung row.
    qwait = _tree_runq(p.pid)
    if which == "cpu":
        short = "CPU-bound (%s CPU s > %s)" % (cpu_s, limit)
        long = ("the row's process tree spent %s CPU seconds, past its %s "
                "budget, in %.0f wall s: it did that much WORK - a guest "
                "spinning in a hang, or a row slower than its declared secs. "
                "Host load does not cause this one." % (cpu_s, limit, wall))
    else:
        if qwait is not None:
            starved = qwait > 0.25 * wall
        else:
            starved = la > n and (cpu is None or limit is None or
                                  cpu < 0.5 * limit)
        short = ("wall %.0fs, %s CPU s, %s s queued for a CPU, load "
                 "%.1f/%d: %s"
                 % (wall, cpu_s, "?" if qwait is None else "%.0f" % qwait,
                    la, n, "HOST-STARVED" if starved else "blocked/hung"))
        long = ("the WALL limit ended the row after %.0f s having spent %s "
                "CPU s%s and %s s RUNNABLE waiting for a CPU (its live "
                "processes' schedstat); the box's 1-min load was %.1f on %d "
                "cpus. %s"
                % (wall, cpu_s, "" if charged else " (CPU not charged here)",
                   "?" if qwait is None else "%.0f" % qwait, la, n,
                   "A load past the core count with little CPU spent is the "
                   "HOST being slow, not the row hanging - re-run it alone "
                   "before believing it." if starved else
                   "Little CPU and a box with cores to spare: the row was "
                   "WAITING on something that never answered (a socket, a "
                   "lock, a machine that stopped)."))
    try:
        p.os88_timeout = (short, long)
    except AttributeError:
        pass


def _tree_runq(root):
    """Seconds the live process tree under ROOT has spent RUNNABLE but not
    running (/proc/<pid>/schedstat's second field, summed over every thread
    of every descendant), or None where /proc cannot say."""
    try:
        kids = {}
        for d in os.listdir("/proc"):
            if d.isdigit():
                try:
                    raw = open("/proc/%s/stat" % d).read()
                except OSError:
                    continue
                kids.setdefault(int(raw[raw.rindex(")") + 2:].split()[1]),
                                []).append(int(d))
        total, todo, seen = 0, [root], False
        while todo:
            q = todo.pop()
            todo.extend(kids.get(q, ()))
            try:
                tids = os.listdir("/proc/%d/task" % q)
            except OSError:
                continue
            for t in tids:
                try:
                    f = open("/proc/%d/task/%s/schedstat" % (q, t)).read()
                    total += int(f.split()[1])
                    seen = True
                except (OSError, ValueError, IndexError):
                    pass
        return total / 1e9 if seen else None
    except OSError:
        return None


DRAIN_SECS = 30                 # a reaped row's pipes, read to EOF at most


def _communicate(p, timeout, cpus=1, cpu_seen=True, qdir=None):
    """Popen.communicate, but REAPED WITH wait4 so the row's CPU is kept.

    communicate() waits for the child itself and the kernel's rusage for it
    is thrown away with the status. The pipes are drained on two threads -
    one blocked reader would deadlock the other - and the child is reaped
    here, which answers (stdout, stderr, cpu seconds, timed out).

    A TIMEOUT IS SIGTERM FIRST, NOT SIGKILL. A killed Python runs no atexit -
    which is where every QEMU launcher's teardown lives (tests/os88qemu.py) -
    so a row killed outright left its emulator running, holding
    build/qmp.sock, and the next row drove THAT machine. terminate() lets the
    row exit normally and take its guest with it; only a row that will not go
    inside ten seconds is killed.

    `cpu_seen` False - a QEMU row, whose emulator daemonizes out of the tree -
    bounds the row by `timeout` in wall seconds alone (see WALL_BACKSTOP).
    UNLESS `qdir` names the row's own QEMU directory (docs/plans/
    SOAK-PARALLEL.md 17.2): then its emulators' CPU is found by their
    pidfiles and charged with the row's, so a QEMU row in a wide lane is
    bounded by the work it did like every other row - it used to time out at
    150 wall seconds having done 40 seconds of work, on a box running
    eight emulators on four cores.
    """
    qseen = {}

    def spent_cpu():
        t = _tree_cpu(p.pid)
        if t is None or qdir is None:
            return t
        return t + _qemu_cpu(qdir, qseen)
    if qdir is not None and _tree_cpu(p.pid) is not None:
        cpu_seen = True
    import threading
    bufs = {"o": [], "e": []}

    def drain(f, key):
        # os.read, which answers whatever has ARRIVED: a text file's
        # read(8192) waits for 8192 characters or EOF, so a pipe held open
        # past the row (see DRAIN_SECS) kept the row's last words inside the
        # call and they were never reported
        dec = codecs.getincrementaldecoder(f.encoding or "utf-8")(
            errors="replace")
        fd = f.fileno()
        while True:
            b = os.read(fd, 8192)
            if not b:
                break
            bufs[key].append(dec.decode(b).replace("\r\n", "\n"))
        bufs[key].append(dec.decode(b"", final=True))

    ts = [threading.Thread(target=drain, args=(p.stdout, "o"), daemon=True),
          threading.Thread(target=drain, args=(p.stderr, "e"), daemon=True)]
    for t in ts:
        t.start()

    def reap(limit, cpu=False, wall=None, blind=None):
        """Reap the row, or None once `limit` is spent. With `cpu`, `limit`
        is charged in the row's CPU (see `_tree_cpu`), with the wall clock
        only a backstop WALL_BACKSTOP times wider - or `blind`, the declared
        timeout, from the first time the tree's CPU cannot be read."""
        t0 = time.time()
        if wall is None:
            wall = None if limit is None else \
                limit * (WALL_BACKSTOP if cpu else 1)
        n = 0
        while True:
            pid, status, ru = os.wait4(p.pid, os.WNOHANG)
            if pid:
                return status, ru
            # A QEMU row EARNS the wider backstop: until one of its own
            # pidfiles has been read, its emulator's CPU is not being
            # charged (a launcher that still writes under build/ never
            # gets there), so the declared timeout is the wall limit.
            lim = wall if (not cpu or qdir is None or qseen) else blind
            if lim is not None and time.time() - t0 > lim:
                _timeout_note(p, "wall", time.time() - t0, spent_cpu(),
                              limit, cpu)
                return None
            n += 1
            if cpu and limit is not None and n % 50 == 0:
                spent = spent_cpu()
                if spent is None:
                    cpu, wall = False, blind    # unmeasurable: wall it is
                elif spent > limit:
                    _timeout_note(p, "cpu", time.time() - t0, spent, limit,
                                  cpu)
                    return None
            time.sleep(0.02)

    timed_out = False
    # A row that is parallel BY DESIGN (Row.cpus) spends CPU that many
    # times faster than wall, so its CPU limit is scaled by it; the wall
    # backstop stays the declared timeout's.
    if timeout is not None and not cpu_seen:
        got = reap(timeout)
    else:
        got = reap(timeout if timeout is None else timeout * cpus, cpu=True,
                   wall=None if timeout is None else timeout * WALL_BACKSTOP,
                   blind=timeout)
    if got is None:
        timed_out = True
        p.terminate()
        got = reap(10)
        if got is None:
            p.kill()
            got = reap(None)
    status, ru = got
    p.returncode = os.waitstatus_to_exitcode(status)
    qcpu = _qemu_cpu(qdir, qseen) if qdir is not None else 0.0
    # THE ROW IS REAPED, so its output ends when its LAST WRITER closes - and
    # a process the row left running holds the pipe for as long as it lives.
    # Waited on without a bound, one orphan stalled a whole-tier soak for
    # 2 h 7 min after the row itself had ended (os88bochs's fifo holder,
    # `sleep 86400`, which had inherited the row's stderr). So the drains
    # get DRAIN_SECS, and a pipe still open after them is SAID and left.
    end = time.time() + DRAIN_SECS
    for t in ts:
        t.join(max(0.0, end - time.time()))
    held = [k for t, k in zip(ts, ("stdout", "stderr")) if t.is_alive()]
    if held:
        bufs["e"].append("\nos88test: the row was reaped but its %s was "
                         "still held open %ds later - a process it started "
                         "outlived it; read what had arrived\n"
                         % (" and ".join(held), DRAIN_SECS))
    else:
        p.stdout.close()
        p.stderr.close()
    return ("".join(bufs["o"]), "".join(bufs["e"]),
            ru.ru_utime + ru.ru_stime + qcpu, timed_out)


def charge(results, par, ser, conc, j, mj):
    """What the tier COST, in the seconds an idle box would have taken.

    THE BUDGET IS CHARGED IN CPU AND NOT IN WALL, because wall is a property
    of the box and the budget is a property of the suite. It used to compare
    the tier's wall clock with the ceiling, so a `make` on a machine that was
    also running a soak failed with every row green - 46 passed, OVER BUDGET
    by 2.6s, on a tier that takes 18s on the same box idle. Contention does
    not make a row do more work; it makes the work take longer to be
    scheduled, and a gate that fails for that teaches everyone to ignore it.

    Each row's cost is its own CPU - user + sys, from wait4, which includes
    every descendant it reaped (an emulator a row launches and tears down is
    in it) - or its wall where none was recorded. The tier is then laid out
    over the runner's own lanes exactly as the runner lays it out: the
    host-side rows greedily across `j`, the one-at-a-time rows end to end, the
    emulator lane across `mj`. On an idle box that IS the wall, near enough,
    and a row that really got more expensive moves it on any box.
    """
    by = dict((id(r.row), r) for r in results)

    def cost(row):
        res = by.get(id(row))
        if res is None or res.skipped:
            return 0.0
        if res.cpu is None:
            return res.secs
        return res.cpu / max(1, getattr(row, "cpus", 1))

    def lanes(rows, n):
        free = [0.0] * n
        for row in rows:
            i = free.index(min(free))
            free[i] += cost(row)
        return max(free) if rows else 0.0

    return lanes(par, j) + sum(cost(r) for r in ser) + lanes(conc, mj)


# **A BOCHS ROW GETS AN X DISPLAY OF ITS OWN.** tools/os88bochs.py drives
# Bochs through xdotool on one Xvfb display and refuses a second machine on
# it, so two Bochs rows in parallel lanes on one display failed each other -
# `soak -k megarehome -k megaflt` went 0/2 together and 2/2 apart. Each row
# takes a free display from this pool for its life ($OS88_BOCHS_DISPLAY,
# which os88bochs.py and os88bochsui.py read), and the pool starts above
# the default :99 and the numbers agents pick by hand.
_BOCHS_LOCK = threading.Lock()
_BOCHS_FREE = list(range(110, 118))
# ...and ACROSS RUNNERS: two os88test processes each started their pool at
# :110, so a second `soak -k megaflt` beside a running Bochs row booted onto
# the first one's display. A display is taken only with an flock on
# $TMPDIR-independent /tmp/.os88bochs-<n>.lock, held for the row's life, and
# a display somebody else holds is skipped (the pool runs on to :149).
_BOCHS_HELD = {}


def _bochs_take(n):
    import fcntl
    fd = os.open("/tmp/.os88bochs-%d.lock" % n, os.O_RDWR | os.O_CREAT, 0o666)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return False
    _BOCHS_HELD[n] = fd
    return True


def _bochs_display():
    while True:
        with _BOCHS_LOCK:
            for i, n in enumerate(_BOCHS_FREE):   # (an Xvfb a previous row
                if _bochs_take(n):                # left on it is reused,
                    return _BOCHS_FREE.pop(i)     # not a clash)
            if len(_BOCHS_FREE) < 8 or _BOCHS_FREE[-1] < 149:
                nxt = max(_BOCHS_FREE + list(_BOCHS_HELD) + [117]) + 1
                if nxt <= 149:
                    _BOCHS_FREE.append(nxt)
                    continue
        time.sleep(1)


def _bochs_free(n):
    with _BOCHS_LOCK:
        fd = _BOCHS_HELD.pop(n, None)
        if fd is not None:
            os.close(fd)
        _BOCHS_FREE.append(n)


def run_row(row, caps, strict, verbose, unbuilt=(), shared=False):
    missing = set(row.needs) - caps
    if missing and not strict:
        return Result(row, True, True, 0.0, "", "needs " + ",".join(sorted(missing)))
    # **AN ARTEFACT THAT WOULD NOT BUILD IS A CAPABILITY GAP, and it costs the
    # rows that named it and nothing else.** `prebuild` used to abort the whole
    # run on the first failure, which is how one missing host tool cancelled a
    # five-hour soak before a single row had reported: `build/zmove360.img`
    # needs the Inform compiler, `editmove` is the only row that wants it, and
    # 266 rows that needed nothing of the sort were not run. A row whose input
    # does not exist cannot answer, and a skip is the box declining to answer -
    # which is exactly what this is.
    want = [f for f in getattr(row, "wants", ()) if f in unbuilt]
    if want and not strict:
        return Result(row, True, True, 0.0, "",
                      "needs " + ",".join(want) + ", which would not build")

    t0 = time.time()
    disp = _bochs_display() if "bochs" in row.needs else None
    env = None
    if disp is not None:
        env = dict(os.environ, OS88_BOCHS_DISPLAY=":%d" % disp)
    # **A QEMU ROW GETS A DIRECTORY OF ITS OWN** (docs/plans/SOAK-PARALLEL.md
    # 17), which tests/os88qemu.py puts every socket, pidfile and disk copy
    # the row's emulators use inside - so a timeout below sweeps exactly this
    # row's machines and nobody else's, which matters the moment rows share a
    # lane. In the system temp dir and short, because a Unix socket path is
    # capped at 108 bytes.
    qdir = None
    if "qemu" in row.needs:
        import tempfile
        # (/tmp by name: the row's own $TMPDIR is build/tmp/, set above,
        # and a worktree's spends most of the 108 bytes on its own)
        qdir = tempfile.mkdtemp(prefix="os88q-%s-" % row.name[:16],
                                dir="/tmp")
        env = dict(env or os.environ, OS88_QEMU_DIR=qdir)
    q9 = (os88build.qemuvt() if "qemuvt" in row.needs else
          os88build.qemu9() if "qemu9" in row.needs else None)
    if q9:                              # the rows launch QEMU BY NAME
        env = dict(env or os.environ)
        env["PATH"] = os.path.dirname(q9) + os.pathsep + env.get("PATH", "")
    try:
        try:
            p = subprocess.Popen(row.cmd, cwd=ROOT, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, env=env)
        except OSError as e:
            return Result(row, False, False, time.time() - t0, str(e),
                          "could not run")
        so, se, cpu, timed_out = _communicate(p, row.timeout,
                                              getattr(row, "cpus", 1),
                                              "qemu" not in row.needs,
                                              qdir=qdir)
    finally:
        if disp is not None:
            _bochs_free(disp)
    out = so + se
    ok = p.returncode == 0 and not timed_out
    reason = "" if ok else "exit %d" % p.returncode
    if timed_out:
        ok, reason = False, "TIMEOUT after %ds" % row.timeout
        why = getattr(p, "os88_timeout", None)
        if why:
            reason += " - " + why[0]
            out += "\nos88test: " + why[1] + "\n"
        if "qemu" in row.needs:
            out += _sweep_qemu(qdir, legacy=not shared)
    if qdir:
        _sweep_qemu(qdir, legacy=False)     # (a clean exit left none: cheap)
        shutil.rmtree(qdir, ignore_errors=True)
    return Result(row, ok, False, time.time() - t0, out, reason, cpu)


# THE EMULATORS whose rows share the concurrent lane (main's `conc`). A row
# needing one of these runs a machine that is private by construction -
# os88marty.launch's port and run dir, tests/os88qemu.py's RUNDIR, a Bochs
# display from `_bochs_display` and os88megabochs's run dir, os88box.py's
# socket, run dir and GDB port - so two of them never meet in the emulator.
EMULATORS = ("marty", "qemu", "bochs", "86box")


def lane_locks(row):
    """The names `_locked_lane` holds for ROW: its own `Row.locks`, and the
    SCRIPT it runs.

    THE SCRIPT IS A LOCK because a test's scratch is private against every
    OTHER test and against nothing else. 120 of the 296 scripts that
    tests/megaport.txt ports write a FIXED path under build/ - `dosfix`'s
    build/dosfix-run.img, `chartgal`'s build/chartgal.img, `dosram`'s
    build/dosram.vhd, which a kern_mega port then mounts IN PLACE - and that
    was safe while every port ran in the one-at-a-time lane, which never
    overlaps the shared one. Once `mega-dosfix` shares a lane with `dosfix`
    (and `mega-tmselfsu` with `mega-tmselfsu-16m`, and `box-X` with
    `mega-X`), the two would write one file at once. One name per script
    makes every such pair run end to end, whatever the script writes, with
    nothing for the next row's author to remember; the rows of one script
    are a lock group, so `_locked_lane` starts them early rather than as a
    tail."""
    script = next((c for c in row.cmd
                   if c.startswith("tests/") and c.endswith(".py")), None)
    own = tuple(getattr(row, "locks", ()))
    # `locks=("script:private",)` OPTS OUT: a script whose every scratch is
    # private (tempfile.mkdtemp, os88marty.launch's run dir) and which is
    # split into one row a leg so the lane can run the legs AT ONCE - the
    # lock would otherwise put them end to end again (waverackrec*,
    # docs/plans/soak-speed-2/games.md). Say so only after checking the
    # script writes no fixed path
    if "script:private" in own:
        return tuple(k for k in own if k != "script:private")
    return own + (("script:" + script,) if script else ())


# **A BOCHS ROW IS A FRACTION OF A CORE** (docs/plans/SOAK-PARALLEL.md 19).
# Under `clock: sync=slowdown` and tools/bochs/bxclock.c a Bochs guest is
# CAPPED at real time - 4M instructions a guest second, never more - so a
# Bochs row spends most of its life with bochs-bin asleep in the slowdown
# timer, and one costs ~0.15 of a core (bochs-bin, Xvfb, xdotool and the
# harness together) where a MartyPC or a QEMU guest runs flat out and costs
# a whole one. Counting it as a whole lane sat a four-core box at a load
# average of ~1 for a four-hour kern_mega pass.
#
# So the emulator lane is a BUDGET of `--marty-jobs` cores rather than a
# count of rows: a row needing Bochs and no other emulator weighs
# `cpus / BOCHS_PER_CORE`, every other row weighs 1 as it always did, and the
# lane admits rows while the weights fit. MartyPC, QEMU and 86Box rows are
# scheduled exactly as before (a lane of nothing but them is the old lane).
#
# THE DEFAULT IS MEASURED, and the line it must not cross is the one where a
# guest can no longer KEEP real time: below it nothing a guest does depends
# on how many run beside it, because a capped guest at 4M IPS is the same
# machine on any box; past it every guest runs slower than real time, which
# the guest-clock waits absorb (docs/BOCHS.md, *The clock*) but the host-second
# budgets of os88bochs.Box.until/up do not. `$OS88_BOCHS_PER_CORE` and
# `--bochs-per-core` override; 1 is the old lane.
BOCHS_PER_CORE = 4
# ...BUT NOT WHILE IT STARTS. A row's first seconds are its dearest - the
# script's imports, a map, disks built and copied, an Xvfb, Bochs's own
# start - and a lane of sixteen admitted at once spends them all at once:
# the first measured pass at 4 a core held the box at 4.0 of 4 cores for a
# minute as the lane filled (docs/plans/SOAK-PARALLEL.md 19.2). So a
# fractional row weighs a WHOLE lane for its first BOCHS_WARM host seconds
# and its fraction after,
# which fills a lane of 16 in four waves instead of one. It is a host-timed
# number and it can only be: it decides WHEN a row starts, never what it
# does. `$OS88_BOCHS_WARM` overrides; 0 admits a lane at once.
BOCHS_WARM = 15.0
# ...AND NOT ONTO A BOX WITH NO CORE TO SPARE. Weights are what OUR rows cost;
# the box also runs whatever else is on it (another soak, a `make`, an
# agent), and a Bochs guest keeps real time only while it can get its share
# of a core - sixteen flat-out guests kept it beside another soak, twenty-four
# fell to 0.63-0.73 of it. Past that every guest runs slow, and the waits
# still spent in HOST seconds - os88bochs.Box.until's and up's budgets,
# GLASS, ui_done's hold, _run_exact's backstop, the Bochs serial mouse's
# host-timed fallback chain - stop meaning what they say. So a fractional row is
# admitted only while the box has BOCHS_IDLE cores idle over the last
# BOCHS_IDLE_SECS, read off /proc/stat so it counts everybody's load, and a
# lane with none of our rows running always admits one. Like BOCHS_WARM it
# decides WHEN a row starts and never what it does. `$OS88_BOCHS_IDLE`
# overrides; 0 turns the gate off.
BOCHS_IDLE = 0.75
BOCHS_IDLE_SECS = 3.0


class _Idle(object):
    """Idle cores on the box over the last `secs`, off /proc/stat; None where
    there is no /proc/stat (the gate is then open)."""

    def __init__(self, secs=BOCHS_IDLE_SECS):
        self.secs, self.hist = secs, []

    @staticmethod
    def _read():
        try:
            with open("/proc/stat") as f:
                v = [int(x) for x in f.readline().split()[1:]]
        except (OSError, ValueError):
            return None
        return sum(v), v[3] + (v[4] if len(v) > 4 else 0)

    def cores(self):
        now, got = time.time(), self._read()
        if got is None:
            return None
        self.hist.append((now,) + got)
        while len(self.hist) > 2 and now - self.hist[1][0] >= self.secs:
            self.hist.pop(0)
        t0, tot0, idle0 = self.hist[0]
        if now - t0 < 0.5:
            return None                 # no window yet: do not hold anyone
        _, tot, idle = self.hist[-1]
        n = os.cpu_count() or 1
        return n * (idle - idle0) / float(max(1, tot - tot0))


def _env_float(name, dflt):
    try:
        return max(0.0, float(os.environ.get(name, dflt)))
    except ValueError:
        return dflt


def _default_bpc():
    env = os.environ.get("OS88_BOCHS_PER_CORE")
    if env:
        try:
            return max(1, int(env))
        except ValueError:
            pass
    # ...divided by the square root of the cap's RATE (os88bochs.ROW_RATE,
    # $OS88_BOCHS_RATE): a guest allowed RATE x real time keeps more of a
    # core busy, but not RATE x - the row's harness work is a fixed amount,
    # not a rate. Measured at 4: 0.12-0.19 of a core a wall second against
    # 0.08-0.12 at 1, so 2 a core (docs/plans/soak-speed-2/bochs.md)
    try:
        import os88bochs
        rate = max(1.0, float(os88bochs.ROW_RATE))
    except Exception:           # (no tools/ on the path: the old weight)
        rate = 1.0
    return max(1, int(round(BOCHS_PER_CORE / rate ** 0.5)))


def lane_weight(row, bpc):
    """What ROW costs the emulator lane's core budget: `cpus / bpc` for a row
    whose only emulator is Bochs, 1 for everything else (see BOCHS_PER_CORE).
    A row that also needs MartyPC, QEMU or 86Box weighs what that one does."""
    others = [e for e in EMULATORS if e != "bochs"]
    if "bochs" in row.needs and not any(e in row.needs for e in others):
        return min(1.0, max(1, getattr(row, "cpus", 1)) / float(max(1, bpc)))
    return 1.0


def _locked_lane(rows, width, run, weight=None):
    """Run `rows` `width` at a time, never two holding one `lane_locks` name.

    `weight(row)` is what a row costs out of `width` (lane_weight; 1 when it
    is not given, which is a count of rows). Rows are admitted while their
    weights fit, and one always runs on an empty lane. THE PICK IS NEVER
    PASSED OVER FOR SIZE: when the row the order below chooses does not fit,
    the lane waits for room rather than filling it with lighter rows behind
    it - otherwise a stream of Bochs rows would hold a MartyPC row out until
    the last of them, which is a tail as long as that row.

    A ThreadPoolExecutor with every row submitted would hand a lane to a row
    whose port is held and leave it parked on the lease for the length of the
    other row - so the pick is made HERE, from the rows whose locks are free,
    in registry order. A row with no locks is never held back, so a lane with
    none of them behaves exactly as the pool did. Yields results as they
    finish, on the caller's thread.
    """
    import queue
    cond = threading.Condition()
    pending = list(rows)
    held = set()
    out = queue.Queue()
    wt = weight or (lambda r: 1.0)
    warm = _env_float("OS88_BOCHS_WARM", BOCHS_WARM)
    spare = _env_float("OS88_BOCHS_IDLE", BOCHS_IDLE)
    idle = _Idle()
    idle.cores()                        # start the window now
    running = {}                    # id(row) -> (row, host start)

    def used(now):
        # a fractional row weighs a whole lane until it is `warm` seconds old
        return sum(1.0 if (wt(r) < 1.0 and now - t < warm) else wt(r)
                   for r, t in running.values())

    def worker():
        while True:
            with cond:
                while True:
                    if not pending:
                        return
                    free = [r for r in pending
                            if not held & set(lane_locks(r))]
                    # LONGEST FIRST, and a LOCK GROUP by what it has left:
                    # the rows sharing a port run end to end whatever this
                    # does, so the group is the lane's critical path and
                    # wants to start first, and among the rest the longest
                    # declaration first is the classic makespan rule (a
                    # 1,200 s row picked last is a 1,200 s tail)
                    left = {}
                    for p in pending:
                        for lk in lane_locks(p):
                            left[lk] = left.get(lk, 0.0) + p.secs
                    pick = max(free, key=lambda r: (
                        max([left[lk] for lk in lane_locks(r)]
                            or [0.0]), r.secs), default=None)
                    now = time.time()
                    gate = True
                    if pick is not None and running and spare \
                            and wt(pick) < 1.0:
                        c = idle.cores()
                        gate = c is None or c >= spare
                    if pick is not None and (
                            not running
                            or gate and used(now)
                            + max(wt(pick), 1.0 if warm else 0.0)
                            <= width + 1e-9):
                        pending.remove(pick)
                        held.update(lane_locks(pick))
                        running[id(pick)] = (pick, now)
                        break
                    # a WARMING row frees room by growing older, which no
                    # notify announces, so a waiter re-checks once a second
                    cond.wait(1.0 if running else None)
            try:
                res = run(pick)
            except Exception as e:                      # noqa: BLE001
                res = Result(pick, False, False, 0.0, repr(e), "runner error")
            with cond:
                held.difference_update(lane_locks(pick))
                running.pop(id(pick), None)
                cond.notify_all()
            out.put(res)

    # As many threads as the lightest row lets in at once: `width` for a lane
    # of whole rows, `width * bpc` for one of Bochs rows. A spare thread just
    # waits on the condition.
    least = min([wt(r) for r in rows] or [1.0])
    nthreads = max(1, int(width / max(least, 1e-3) + 1e-6))
    ts = [threading.Thread(target=worker, daemon=True)
          for _ in range(min(nthreads, max(1, len(rows))))]
    for t in ts:
        t.start()
    for _ in rows:
        yield out.get()
    for t in ts:
        t.join()


def _sweep_qemu(qdir=None, legacy=True):
    """Stop every QEMU a timed-out row can have left, by PIDFILE.

    `qdir` is the row's own directory (OS88_QEMU_DIR): every pidfile under it
    is that row's. `legacy` adds build/*.pid, the launchers that still spell
    their pidfile into the shared tree - and it is OFF for a row in the shared
    lane, where build/*.pid could be any row's.

    The belt under the braces above: a row killed after ignoring SIGTERM ran
    no atexit either. Every launcher in tests/ daemonizes with `-pidfile
    build/<x>.pid` - qemu.pid for most, ps2.pid for the PS/2 row - so the
    sweep is over build/*.pid, through os88qemu.kill, which is by pidfile and
    never by `pkill -f` (its docstring says why). The default pidfile's
    socket is cleared with it; a private one's socket is that row's own.
    """
    import glob
    import os88qemu
    swept = []
    pids = []
    if qdir:
        pids += sorted(glob.glob(os.path.join(qdir, "**", "*.pid"),
                                 recursive=True))
    if legacy:
        pids += sorted(glob.glob(os.path.join(ROOT, "build", "*.pid")))
    for pf in pids:
        # (the one legacy pair: `make test`'s, whose socket is beside it)
        sock = os.path.join(ROOT, "build", "qmp.sock") \
            if pf == os.path.join(ROOT, "build", "qemu.pid") else ""
        os88qemu.kill(pf, sock)
        swept.append(os.path.basename(pf))
    return ("\nos88test: swept %s after the timeout\n" % ", ".join(swept)
            if swept else "")


def prebuild(rows):
    """Build every artefact the selected rows DECLARE, before any of them run.

    `Row(wants=...)` names build artefacts a row opens that `make all` does not
    produce, as paths - and every one of them is a `$(BUILD)/x` rule, so
    `make <path>` builds it.

    **THE POINT IS THE MOMENT, not the convenience.** A row that builds its own
    artefact does it while the other rows are running, and a `make` rewrites
    build/ under everything reading it: the first full soak of this work lost
    nine rows to a four-minute window opened by one row's `make`
    (docs/plans/SOAK-PARALLEL.md 12). Doing it here does it when nothing else is
    running.

    And it ends the other failure, which reads as a broken feature rather than
    a missing file: eleven images under tests/ have a Makefile rule and no
    builder, so a row that names one dies on `FileNotFoundError` several
    frames from the cause. `mseg360`, `pkgbig` and `pkgfence` did exactly that.

    Serially and never under `-j`: parallel makes race on shared intermediates
    (os88soak's prewarm carries the same note and the same reason).
    """
    import subprocess
    # **EVERY DECLARED ARTEFACT, NOT JUST THE ABSENT ONES.** This used to skip
    # anything that already existed, which was safe only while each row still
    # ran `make <art>` for itself: make is the dependency graph and an
    # existing file says nothing about whether it is CURRENT. The moment the
    # rows stopped building their own, a stale artefact stopped being
    # refreshed by anything at all - measured, `build/c64.bin` from an earlier
    # tree survived a cherry-pick and `c64part` failed with "the re-assembly
    # of apps/c64/c64.asm is not byte-identical", which reads as a broken
    # package and is a file nobody rebuilt.
    #
    # An up-to-date target costs a parse, and the parse is why they go in ONE
    # make below rather than one each.
    want = []
    for r in rows:
        for art in getattr(r, "wants", ()):
            if art not in want:
                want.append(art)
    if not want:
        return []
    # **A PLAIN `make` FIRST, and then the declared ones.** A targeted
    # `make build/x.img` builds x.img and whatever it depends on - which can
    # restamp a driver or a package shared with the SHIPPED images, leaving
    # build/*.img holding an artefact this tree no longer builds. The `image`
    # and `pkg` gates catch that, correctly, and it reads as a stale image.
    # Bringing the whole tree current first costs about two seconds when it
    # already is, and it is the same reason os88soak's prewarm opens with one.
    # **A FROZEN RUN BUILDS NOTHING HERE.** With $OS88_TREE set the tree was
    # made before any of this started (os88soak's start, 14.2) and already
    # contains every declared artefact - it is built from the same union. So
    # the job is to CONFIRM, not to build: a `make` in the shared build/ would
    # be the one thing the freeze exists to make unnecessary, and under an
    # agent working in that directory it would also fail for reasons that have
    # nothing to do with this run. Measured: with a knob build looping in
    # build/, this printed "`make` failed before the declared artefacts"
    # while every row went on to pass against the tree.
    if os88build.tree_root():
        gone = [a for a in want if not os.path.exists(os88build.at(a))]
        if gone:
            print("%s  %d declared artefact(s) are not in the run's tree: %s%s"
                  % (YELLOW, len(gone), " ".join(gone), OFF))
        return gone

    # **AND NOTHING BUILDS ANYTHING WHEN WE ARE ALREADY INSIDE A `make`.**
    # The FAST tier runs as part of `make all`, so a fast row that declares
    # `wants=` puts this routine inside make - and the plain `make` below then
    # re-enters `all`, which runs the fast tier, which reaches here again.
    # That is not a slow build, it is a fork bomb: measured, one `wants=` on a
    # fast row took a container to hundreds of nested makes in about a minute.
    # MAKELEVEL is make's own answer to "am I a sub-make", and a tree make is
    # already bringing current is by definition current.
    if os.environ.get("MAKELEVEL"):
        gone = [a for a in want if not os.path.exists(os.path.join(ROOT, a))]
        if gone:
            print("%s  %d declared artefact(s) are missing inside a make: %s%s"
                  % (YELLOW, len(gone), " ".join(gone), OFF))
        return gone

    print("os88test: building %d declared artefact(s): %s"
          % (len(want), " ".join(want)))
    r = subprocess.run(["make", "-s"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        print("%s  `make` failed before the declared artefacts:%s %s"
              % (YELLOW, OFF, (r.stderr or r.stdout)[-300:]))
    # ONE MAKE FOR THE LOT, then one each only if that fails. The Makefile's
    # parse is most of the cost of an up-to-date target, and paying it thirty
    # times to be told thirty times that nothing needs doing is the kind of
    # fixed cost a soak notices. A failure then re-runs them singly, because
    # "one of these thirty did not build" is not a usable message.
    r = subprocess.run(["make", "-s"] + want, cwd=ROOT,
                       capture_output=True, text=True)
    missing = [a for a in want if not os.path.exists(os.path.join(ROOT, a))]
    if not r.returncode and not missing:
        return []
    bad = []
    for art in want:
        r = subprocess.run(["make", "-s", art], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode or not os.path.exists(os.path.join(ROOT, art)):
            bad.append(art)
            print("%s  `make %s` failed:%s %s"
                  % (YELLOW, art, OFF, (r.stderr or r.stdout)[-300:]))
    return bad


def publish(rows, unbuilt):
    """Tell the rows which artefacts are already built ($OS88_PREBUILT).

    `tools/os88fixture.need()` reads it and does nothing for a target that is
    in it - which is what lets a row drop `builds=True` and share the emulator
    lane, because the flag is only ever about a `make` in the SHARED tree.
    And a target NOT in it is an error there rather than a build, which is the
    check no reader of a script can make: `need(DISK)` and `need(a.apps)` are
    as common as a literal path, so whether `wants=` covers them is a question
    only the call itself can answer.

    EVERY SELECTED ROW'S wants, not just the ones this run had to build: a
    declared artefact that was already present is equally not to be rebuilt.
    """
    done = sorted({f for r in rows for f in getattr(r, "wants", ())
                   if f not in unbuilt})
    os.environ["OS88_PREBUILT"] = " ".join(done)
    return done


def kernel_is_stale(rows):
    """Is build/kernel.bin still what this source assembles to?

    THE TRAP THIS CLOSES, which cost three runs in one session. Every emulator
    gate resolves kernel symbols through tools/os88sym.py, which re-assembles
    kernel.asm and refuses to hand back an address unless the result is
    byte-identical to build/kernel.bin. The About box's build number is the
    COMMIT COUNT (SPEC.md 14.2), so **making a commit is enough to invalidate
    it** - three bytes of .text move and nothing else does. Run the suite
    after committing, or commit while it is running, and every marty row dies
    in a traceback saying "the map describes a DIFFERENT kernel", which points
    at the kernel and not at you: five green gates went red mid-run that way,
    and the same message is what a genuinely stale tree gives.

    So it is asked ONCE, here, and named. It is not rebuilt: a `VIDEO=`, `RTC=`
    or any other knob kernel in build/ differs from the plain assembly on
    purpose (the Makefile's VIDSTAMP exists for exactly that), and a preflight
    `make` would silently overwrite the build somebody is testing. os88sym
    takes the knob's --define for the same reason.

    Only rows that read a symbol are worth stopping for, which is also what
    keeps this from firing inside the `make` that `all` runs: the fast tier
    needs nothing but nasm.
    """
    if not any({"marty", "qemu"} & set(r.needs) for r in rows):
        return None
    try:
        import os88sym
        os88sym.syms(())
    except Exception as e:                       # noqa: BLE001 - any refusal
        if "DIFFERENT kernel" in str(e):
            return ("build/kernel.bin is not what kernel.asm assembles to, so "
                    "every symbol every emulator row reads would be wrong.\n"
                    "         Run `make`. If you committed since the last one, "
                    "that is the whole cause - the\n"
                    "         About box's build number is the commit count "
                    "(SPEC.md 14.2), so a commit moves\n"
                    "         three bytes of .text. For a knob build, pass its "
                    "--define instead.")
        return "tools/os88sym.py could not read the kernel: %s" % e
    return None


def _whole_tier_refusal(rows):
    """Why an unscoped `soak` does not start, and what to do instead.

    THE WHOLE TIER IS THE OWNER'S CALL AND NOBODY ELSE'S.  Two wordings of
    that rule were tried and both were reasoned past inside a day: "at the end
    of extensive kernel surgery" was read as "I edited kernel/", and the reach
    test that replaced it ("run it when you cannot name what the change
    misses") was read as "my change moves kern_big, so I cannot bound it".
    Every wording that leaves a JUDGEMENT gets exercised in favour of running
    it, and the run is one to three hours of somebody else's machine.

    So this is not a judgement any more, it is a PERMISSION, and the flag that
    carries it is a claim about the conversation rather than about the change:
    passing --user-asked when the owner did not ask is a false statement, which
    is a far higher bar than deciding that a diff felt significant.

    Nothing is lost by stopping here - the tier has not started, and the two
    ways forward are both in the message.
    """
    total = len(rows)
    hours = sum(r.secs for r in rows) / 3600.0
    return (
        "\nos88test: REFUSING the whole soak tier - %d rows, %.1f declared "
        "hours.\n"
        "  The whole tier runs ONLY when the owner asks for it in as many "
        "words.\n"
        "  Nothing else licenses it: not kernel surgery, not a merge, not a "
        "change\n"
        "  whose reach you cannot bound, not a hunch that this one is worth "
        "it.\n"
        "\n"
        "  RUN THE ROWS YOUR CHANGE CAN REACH instead - minutes, and it is "
        "what\n"
        "  answers the question you actually have:\n"
        "      python3 tools/os88test.py --list | grep -i <subject>\n"
        "      python3 tools/os88test.py soak -k '<glob>' [-k '<glob>' ...]\n"
        "  Past a few minutes use tools/os88soak.py, which takes the same -k.\n"
        "\n"
        "  If you believe the whole tier is warranted, SAY SO AND ASK, then\n"
        "  carry on without it.  When the owner has asked, pass --user-asked.\n"
        "  docs/TESTING.md, \"When to run which tier\".\n\n"
        % (total, hours))


# THE INPUT-HASH CACHE (`fast` only). A row that declares `inputs=` in
# tests/suite.py is skipped as "cached ok" when it last PASSED against a key
# that still matches: the row's own command, needs and declarations, the
# CONTENTS (never mtimes) of its script, of every repo-local module the script
# imports (transitively), of every `*.txt` registry its sources name, of every
# file its `inputs=` globs match, and the version of each tool it uses (Python
# always, nasm when it needs or names it). `full` and `soak` ignore the cache
# and run everything; a row with no `inputs=` always runs; `--no-cache` (or
# OS88_TESTCACHE=0) reruns every row. The record lives in build/testcache/,
# so `make clean` drops it, and a failure deletes the row's entry.
#
# THE RISK IS A STALE PASS: a row that reads a file its declaration does not
# name is not rerun when that file changes. So a declaration is WIDE (all of
# apps/**/*.inc, not the three files the row happens to care about today),
# and a row that reads build/ artefacts or `git ls-files` is not declared.
CACHE_DIR = os.path.join(ROOT, "build", "testcache")
CACHE_FILE = os.path.join(CACHE_DIR, "fast.json")
_HASHES = {}
_HASH_LOCK = threading.Lock()
_TOOLVER = {}


def _file_digest(path):
    import hashlib
    with _HASH_LOCK:
        got = _HASHES.get(path)
    if got is None:
        try:
            with open(path, "rb") as f:
                got = hashlib.sha256(f.read()).hexdigest()
        except OSError:
            got = "-"
        with _HASH_LOCK:
            _HASHES[path] = got
    return got


def _tool_version(name):
    if name not in _TOOLVER:
        try:
            r = subprocess.run([name, "-v"], capture_output=True, text=True,
                               timeout=30)
            _TOOLVER[name] = (r.stdout + r.stderr).strip()
        except (OSError, subprocess.SubprocessError):
            _TOOLVER[name] = None
    return _TOOLVER[name]


_IMPORT = None
_TXT = None


def _local_closure(scripts):
    """The scripts plus every repo-local .py they import, transitively, plus
    every `*.txt` file their text names that exists under tests/ or at that
    repo-relative path. Repo-local means tools/, tests/ or tests/unit/."""
    import re
    global _IMPORT, _TXT
    if _IMPORT is None:
        _IMPORT = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w., ]+))",
                             re.M)
        _TXT = re.compile(r"\.txt\b")
    dirs = [os.path.join(ROOT, d) for d in ("tools", "tests",
                                             os.path.join("tests", "unit"))]
    seen, todo, txts = set(), list(scripts), set()
    while todo:
        f = todo.pop()
        if f in seen or not os.path.isfile(f):
            continue
        seen.add(f)
        try:
            src = open(f, errors="replace").read()
        except OSError:
            continue
        for m in _TXT.finditer(src):
            k = m.start()
            while k > 0 and (src[k - 1].isalnum() or src[k - 1] in "_./-"):
                k -= 1
            name = src[k:m.end()]
            for c in (os.path.join(ROOT, name),
                      os.path.join(ROOT, "tests", os.path.basename(name))):
                if os.path.isfile(c):
                    txts.add(c)
        if not f.endswith(".py"):
            continue
        for m in _IMPORT.finditer(src):
            for mod in (m.group(1) or m.group(2)).split(","):
                mod = mod.strip().split(" as ")[0].strip().split(".")[0]
                for d in dirs:
                    c = os.path.join(d, mod + ".py")
                    if os.path.isfile(c):
                        todo.append(c)
    return sorted(seen | txts)


def cache_key(row):
    """The row's cache key, or None when it declares no inputs."""
    import glob
    import hashlib
    inputs = getattr(row, "inputs", ())
    if not inputs:
        return None
    h = hashlib.sha256(repr((row.cmd, row.needs, inputs,
                             sys.version_info[:3])).encode())
    cmd = [row.cmd] if isinstance(row.cmd, str) else list(row.cmd)
    scripts = [os.path.join(ROOT, a) for a in cmd
               if a.endswith(".py") and os.path.isfile(os.path.join(ROOT, a))]
    files = set(_local_closure(scripts))
    for g in inputs:
        for f in glob.glob(os.path.join(ROOT, g), recursive=True):
            if os.path.isfile(f):
                files.add(f)
    py = [f for f in files if f.endswith(".py")]
    files |= set(_local_closure(py))
    names_nasm = "nasm" in row.needs
    for f in sorted(files):
        d = _file_digest(f)
        h.update(os.path.relpath(f, ROOT).encode() + b"\0" + d.encode())
        if f.endswith(".py") and not names_nasm and f in scripts:
            try:
                names_nasm = "nasm" in open(f, errors="replace").read()
            except OSError:
                pass
    if names_nasm:
        h.update(repr(_tool_version("nasm")).encode())
    return h.hexdigest()


def cache_load():
    import json
    try:
        with open(CACHE_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def cache_save(store):
    import json
    import tempfile
    os.makedirs(CACHE_DIR, exist_ok=True)
    fd, t = tempfile.mkstemp(dir=CACHE_DIR)
    with os.fdopen(fd, "w") as f:
        json.dump(store, f, indent=1, sort_keys=True)
    os.replace(t, CACHE_FILE)


def _run_frozen(a):
    """`--frozen`: freeze the checkout with os88soak's helper and re-run this
    command, minus the flag, from inside the snapshot - in the FOREGROUND,
    so it is `os88test.py` as ever, reading a tree nobody else can write."""
    import argparse
    import os88soak
    try:
        slot, info = os88soak.freeze(argparse.Namespace(
            tier=a.tier, k=a.k, exclude=a.exclude))
    except RuntimeError as e:
        sys.stderr.write("os88test: --frozen: %s\n" % e)
        return 1
    env = os88soak.frozen_env(slot, info)
    env.pop("OS88_SOAK_HOME", None)     # the rows' own HOME is theirs
    env.pop("OS88_SOAK_INFO", None)
    argv = [x for x in sys.argv[1:] if x != "--frozen"]
    sys.stdout.flush()
    return subprocess.call([sys.executable,
                            os.path.join(slot, "tools", "os88test.py")] + argv,
                           cwd=slot, env=env)


def main():
    ap = argparse.ArgumentParser(
        description="Run the os8088 regression suite.",
        epilog="Rows are declared in tests/suite.py; add one there.")
    ap.add_argument("tier", nargs="?", default="fast",
                    choices=["fast", "full", "soak"],
                    help="fast (every build), full (pre-merge), soak (everything)")
    ap.add_argument("-k", metavar="GLOB", action="append", default=[],
                    help="only rows whose name matches (repeatable). PASS A "
                         "GLOB and cover the family in ONE call - `-k "
                         "'skies*'` is 353s where a loop of 24 single-row "
                         "calls is ~1,549s, because each call pays ~22s of "
                         "fixed cost before any row runs. See the header.")
    ap.add_argument("-x", "--exclude", metavar="GLOB", action="append",
                    default=[],
                    help="drop rows whose name matches, AFTER -k (repeatable). "
                         "It was written for one shape - a row whose assertion "
                         "is a RATE, excluded from a wide run and taken in a "
                         "second serial one - and that shape is alone=True on "
                         "the row now, in ONE run. What is left is the ordinary "
                         "use: dropping a row on purpose. Excluding one is a "
                         "decision, so the run prints which it dropped and a "
                         "green result cannot quietly be a green result over "
                         "less.")
    ap.add_argument("-j", type=int, default=min(4, (os.cpu_count() or 2)),
                    help="parallel lanes for the host-side rows")
    ap.add_argument("--marty-jobs", type=int, dest="mj",
                    default=_default_mj(),
                    help="how many EMULATOR rows may run at once (default: "
                         "cores-1). Instances are isolated, so this is a "
                         "question about how many cores the box has, not about "
                         "safety - see the header. Rows marked builds=True "
                         "(cannot share the TREE) or alone=True (cannot share "
                         "the CORES) run alone whatever this says.")
    ap.add_argument("--bochs-per-core", type=int, dest="bpc",
                    default=_default_bpc(),
                    help="how many Bochs-only rows share ONE of the emulator "
                         "lane's --marty-jobs cores (default %d, or "
                         "$OS88_BOCHS_PER_CORE). A Bochs guest is capped at "
                         "real time and uses a fraction of a core; 1 is the "
                         "old one-row-per-lane. See BOCHS_PER_CORE."
                         % BOCHS_PER_CORE)
    ap.add_argument("--user-asked", action="store_true", dest="user_asked",
                    help="the OWNER asked, in as many words, for the WHOLE "
                         "soak tier. Required to run `soak` with no -k: "
                         "nothing else licenses it, and no reasoning about "
                         "the change reaches it. See _whole_tier_refusal().")
    ap.add_argument("--list", action="store_true", help="print the registry and exit")
    ap.add_argument("--strict", action="store_true",
                    help="a missing capability is a FAILURE, not a skip")
    ap.add_argument("--no-budget", action="store_true",
                    help="report the tier budget but do not fail on it")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="print every row's output, not just the failures")
    ap.add_argument("--no-cache", action="store_true", dest="no_cache",
                    help="rerun every row. Without it, `fast` skips a row "
                         "that declares `inputs=` as 'cached ok' when it last "
                         "PASSED and its script, imports, registries, "
                         "declared inputs and tool versions hash identical "
                         "(contents, not mtimes; kept in build/testcache/). "
                         "`full` and `soak` never use the cache. "
                         "OS88_TESTCACHE=0 does the same as this flag.")
    ap.add_argument("--frozen", action="store_true",
                    help="run in a SNAPSHOT of this checkout, as "
                         "`os88soak.py start` does (docs/plans/"
                         "SOAK-PARALLEL.md 14.4): edits, commits and `make` "
                         "here cannot reach the rows while they run")
    a = ap.parse_args()
    if a.frozen and not (a.tier == "soak" and not a.k and not a.list
                         and not a.user_asked):
        return _run_frozen(a)
    scratch_tmpdir()

    import suite
    rows = suite.rows()

    if a.tier == "soak" and not a.k and not a.list and not a.user_asked:
        sys.stderr.write(_whole_tier_refusal(rows))
        return 2

    if a.list:
        w = max(len(r.name) for r in rows)
        for r in rows:
            print("%-*s  %-5s %5.1fs  %-12s %s"
                  % (w, r.name, r.tier, r.secs, ",".join(r.needs) or "-", r.why))
        print("\n%d rows. Budgets: %s" % (len(rows), "  ".join(
            "%s=%s" % (k, ("%ds" % v) if v else "none") for k, v in BUDGET.items())))
        return 0

    # The tiers are CUMULATIVE - fast < full < soak - because a row worth
    # running on every build is worth running before a merge too. Keeping
    # them in one order means the cheap checks report first.
    order = {"fast": 0, "full": 1, "soak": 2}
    want = [r for r in rows if order[r.tier] <= order[a.tier]]
    if a.k:
        want = [r for r in want if any(fnmatch.fnmatch(r.name, g) for g in a.k)]
    if a.exclude:
        dropped = [r.name for r in want
                   if any(fnmatch.fnmatch(r.name, g) for g in a.exclude)]
        want = [r for r in want if r.name not in dropped]
        print("os88test: -x dropped %d row(s): %s"
              % (len(dropped), " ".join(sorted(dropped)) or "(none matched)"))
    if not want:
        print("os88test: no rows matched", file=sys.stderr)
        return 1

    stale = kernel_is_stale(want)
    if stale:
        print("%sos88test: %s%s" % (RED, stale, OFF))
        return 1

    # AND THE ROWS THAT WANTED THEM SKIP - see run_row. A missing artefact is
    # one row's problem, not the run's; aborting here cancelled a whole soak
    # over one host tool nobody had installed.
    unbuilt = set(prebuild(want))
    publish(want, unbuilt)
    if unbuilt:
        hit = sorted(r.name for r in want
                     if set(getattr(r, "wants", ())) & unbuilt)
        print("%sos88test: %d artefact(s) would not build: %s%s"
              % (YELLOW, len(unbuilt), " ".join(sorted(unbuilt)), OFF))
        print("%s  %d row(s) will SKIP for it: %s%s"
              % (YELLOW, len(hit), " ".join(hit), OFF))

    caps = capabilities()
    declared = sum(r.secs for r in want)
    cap = BUDGET[a.tier]
    print("os88test: %s tier - %d rows, %.0fs declared, budget %s  (caps: %s)"
          % (a.tier, len(want), declared, ("%ds" % cap) if cap else "none",
             ",".join(sorted(caps)) or "none"))
    print()

    t0 = time.time()
    results = []
    # THE CACHE (see cache_key): fast only, and only for declared rows. Keys
    # are taken BEFORE anything runs, so an edit made while the tier runs is
    # a miss next time rather than a pass recorded against the new bytes.
    use_cache = (a.tier == "fast" and not a.no_cache
                 and os.environ.get("OS88_TESTCACHE", "1") != "0")
    store = cache_load() if use_cache else {}
    keys, hits = {}, []
    if use_cache:
        for r in want:
            k = cache_key(r)
            if k is None:
                continue
            keys[r.name] = k
            if store.get(r.name) == k and not (set(r.needs) - caps):
                hits.append(r)
        if hits:
            names = set(r.name for r in hits)
            want = [r for r in want if r.name not in names]
            for r in hits:
                results.append(Result(r, True, False, 0.0, "", "cached", 0.0))
    par = [r for r in want if not r.serial and not r.builds]
    ser = [r for r in want if r.serial or r.builds]
    # ...`builds` keeps a row OUT of the shared lane whatever the row says
    # about serial: buildmatrix and bmshare both drive make against build/,
    # and the 47 par rows read build/kernel.bin and build/*.img meanwhile
    # THREE LANES, not two. A row that builds keeps the tree to itself; an
    # emulator row that does not build can share the machine with another,
    # because every instance has its own port, directory and disks now.
    mj = max(1, a.mj)
    # QEMU ROWS SHARE THE LANE NOW (docs/plans/SOAK-PARALLEL.md 17): every
    # launcher in tests/ takes a socket, pidfile and disk copies of its own
    # (tests/os88qemu.py RUNDIR), so the one thing that kept 60 of them in
    # the one-at-a-time lane - build/qmp.sock - is gone. A row that serves a
    # fixed host port declares it in `locks=`, and the lane never runs two
    # rows holding one name at once.
    #
    # ...AND BOCHS AND 86BOX ROWS, the last emulators to join it (docs/plans/
    # SOAK-PARALLEL.md 18). The 333 `mega-*`/`box-*` ports were `serial` for
    # the lane and needed neither `marty` nor `qemu` - `_ports` drops both -
    # so they fell through this test into the one-at-a-time lane, and a full
    # soak spent hours there at a load average under one. Their instances
    # were private already (a Bochs takes an X display from the runner and a
    # run dir of its own, an 86Box a socket, a run dir and a GDB port); what
    # was NOT private is a row's own scratch, which `lane_locks` covers.
    conc = [r for r in ser
            if mj > 1 and any(e in r.needs for e in EMULATORS)
            and not r.builds and not r.alone]
    ser = [r for r in ser if r not in conc]
    bpc = max(1, a.bpc)
    if conc:
        nb = sum(1 for r in conc if lane_weight(r, bpc) < 1.0)
        print("os88test: %d emulator row(s) in a lane of %d; %d run alone"
              % (len(conc), mj, len(ser))
              + ("; %d Bochs row(s) at %d a core" % (nb, bpc)
                 if nb and bpc > 1 else ""))

    def report(res):
        if res.reason == "cached" and res.ok:
            print("%s ok %s %-28s %scached%s" % (GREEN, OFF, res.row.name,
                                                 DIM, OFF))
            return
        if res.skipped:
            print("%sSKIP%s %-28s %s(%s)%s" % (YELLOW, OFF, res.row.name, DIM, res.reason, OFF))
        elif res.ok:
            # CHARGED LIKE THE BUDGET (see `charge`): a row that overran its
            # declaration on the CPU did more work, and one that overran it
            # only on the wall clock was queued behind somebody else's.
            spent = (res.secs if res.cpu is None else
                     res.cpu / max(1, getattr(res.row, "cpus", 1)))
            slip = "" if spent <= res.row.secs * SLIP + 1 else \
                "  %s(declared %.0fs)%s" % (YELLOW, res.row.secs, OFF)
            # ...and the OTHER direction, which had no report at all and is
            # the worse one. A row finishing in a few percent of its
            # declaration did not do what it says: it is an ABSENT gate, not a
            # fast one. The pass-2 soak recorded three rows
            # that FAILED in 0.1s where they meant to skip, and those got
            # investigated because they were red - `dispcp` was a LIBRARY
            # registered as a row, reporting `ok` in 0.1s against 60 declared,
            # and nobody investigates a pass. Only worth saying for a row that
            # claims real time: a 0.1s declaration cannot underrun.
            if not slip and res.row.secs >= 5.0 and res.secs < res.row.secs * UNDER:
                slip = ("  %sUNDERRAN %.0f%% of its declared %.0fs - it ran "
                        "nothing, or the declaration is wrong%s"
                        % (YELLOW, 100.0 * res.secs / res.row.secs,
                           res.row.secs, OFF))
            print("%s ok %s %-28s %5.1fs%s" % (GREEN, OFF, res.row.name, res.secs, slip))
            # A row may pass and still have something to say: a line it
            # starts with "warn:" is shown even when the row is ok, so a gate
            # the fast tier only REPORTS (the guide lock) is heard on every
            # `make` without holding one up.
            if res.output and not a.verbose:
                for line in res.output.splitlines():
                    if line.startswith("warn:"):
                        print("%s       | %s%s" % (YELLOW, line, OFF))
        else:
            print("%sFAIL%s %-28s %5.1fs  %s" % (RED, OFF, res.row.name, res.secs, res.reason))
        if res.output and (a.verbose or not (res.ok or res.skipped)):
            for line in res.output.rstrip().splitlines():
                print("       | " + line)

    for res in list(results):           # the cache hits, reported first
        report(res)
    # The host-side rows fan out; the emulator rows share one lane behind
    # them, for the port reason in the header.
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.j)) as ex:
        futs = {ex.submit(run_row, r, caps, a.strict, a.verbose, unbuilt): r
                for r in par}
        for f in concurrent.futures.as_completed(futs):
            res = f.result()
            results.append(res)
            report(res)
    for r in ser:
        res = run_row(r, caps, a.strict, a.verbose, unbuilt)
        results.append(res)
        report(res)
    # ...and the emulator lane LAST, never beside the builders above: a `make`
    # halfway through rewriting build/kernel.bin is exactly what an emulator
    # row must not be reading.
    if conc:
        for res in _locked_lane(conc, mj, lambda r: run_row(
                r, caps, a.strict, a.verbose, unbuilt, shared=True),
                weight=lambda r: lane_weight(r, bpc)):
            results.append(res)
            report(res)

    wall = time.time() - t0
    if use_cache:
        store = cache_load()            # (another runner may have written)
        for res in results:
            n = res.row.name
            if n not in keys or res.skipped:
                continue
            if res.ok:
                store[n] = keys[n]
            else:
                store.pop(n, None)
        try:
            cache_save(store)
        except OSError:
            pass
    ncached = sum(1 for r in results if r.ok and r.reason == "cached")
    failed = [r for r in results if not r.ok]
    skipped = [r for r in results if r.skipped]
    cost = charge(results, par, ser, conc, max(1, a.j), mj)
    print()
    print("os88test: %d passed%s, %d failed, %d skipped in %.1fs, %.1fs charged "
          "(budget %s)"
          % (len(results) - len(failed) - len(skipped),
             (" (%d cached)" % ncached) if ncached else "",
             len(failed), len(skipped),
             wall, cost, ("%ds" % cap) if cap else "none"))

    over = cap is not None and cost > cap
    if over:
        print("%sos88test: OVER BUDGET by %.1fs.%s The tier ceiling is not advisory - "
              "move a row down a tier or make it cheaper before adding another."
              % (RED, cost - cap, OFF))
    if failed:
        print("%sfailed:%s %s" % (RED, OFF, " ".join(r.row.name for r in failed)))
    return 1 if failed or (over and not a.no_budget) else 0


if __name__ == "__main__":
    sys.exit(main())
