#!/usr/bin/env python3
"""os88soak - the STANDARD way to run the soak: parallel, in the background,
and survivable.

    python3 tools/os88soak.py check     # can this box answer? what would skip?
    python3 tools/os88soak.py start     # preflight, then run detached
    python3 tools/os88soak.py status    # cheap progress read - SAFE to poll
    python3 tools/os88soak.py stop      # end it, and take its emulators with it

WHY THIS EXISTS.  The parallel invocation lived in two handoff documents as a
line to remember (`docs/plans/completed/HANDOFF-KERNEL-SIZE-P3.md` 3), and anything a
reader has to remember is something the next reader will not - the same
sentence that put `alone=True` on a row instead of `-x` in a runbook.  This
file is that line, made into the command.

**IT IS NOT "THE PARALLEL ONE" ANY MORE, AND SAYING SO COST SOMEBODY HOURS.**
This paragraph read *"`make test-soak` runs the soak SERIALLY - `os88test.py
soak` defaults to `--marty-jobs 1`"* long after both halves stopped being
true: `_default_mj()` has been CORES-1 since the parallel work landed, and the
Makefile passes no width at all, so `make test-soak` has been running an
emulator lane of 3 on a four-core box for as long as that sentence has been
wrong.  A reader who believes it reaches for the wrong lever - and the shape
to watch for is a per-commit habit of `os88test.py soak -k '<family>'` once
PER ROW, which pays this runner's ~22 s of fixed cost (the kernel-map identity
check re-assembles the kernel) twenty-four times over.  Measured on the 24
Clear Skies rows, 1,021 s of declared row time:

    one invocation, lane of 3      353.6 s   (24 passed)
    one invocation, lane of 1     ~1,021 s
    one invocation PER ROW        ~1,549 s   = 1,021 + 24 x 22

What this file adds over `os88test.py soak` is therefore NOT parallelism.  It
is the five things below - and, since the width change, one lane per core
rather than cores-1.

It also owns the five things a soak in a container gets wrong, none of which
belong in `os88test.py` - that runs rows, and these are about the RUN:

  1. THE PREFLIGHT.  A capability the box has not got makes a row SKIP, and a
     skip is the box declining to answer rather than a pass.  The pass-3 soak
     reached zero skips only after somebody noticed, by hand, that four disks
     the suite never builds for itself were missing
     (`docs/plans/completed/HANDOFF-KERNEL-SIZE-P4.md` 9).  `check` says so BEFORE the hours
     rather than after them, and prints the command that fixes each one.

  2. THE WIDTH.  One instance per core is the measured ceiling and going past
     it is slower, not broken.  The default here is ONE PER CORE.  It was
     CORES-1, on the argument that the spare core is what the operator's own
     check-in runs on - and `status` reads a FILE, so there was never a load
     to leave room for.  What settled it is that every row width 4 was blamed
     for has since been diagnosed and none of them was a starved guest
     (`widths()` below has the four).  `os88test.py` run by HAND still leaves
     one, for the difference that matters: somebody is at that keyboard.

  3. SURVIVING.  It runs under `setsid`, so it outlives the shell that
     started it, and every completed row is journalled - so `start --resume`
     after a container is reclaimed re-runs what did not finish rather than
     the whole tier.  A 3-hour run that has to restart from zero because
     something touched the session is the failure this is for.

  4. BEING CHECKED ON.  `status` reads a file.  It starts no emulator, takes
     no lock, spends no CPU worth measuring and CANNOT perturb the run - which
     is the property that makes it safe for an agent to poll on a timer.  The
     rule the run depends on is the other half of point 2: check in with THIS,
     not by running rows beside it.

  5. BEING LEFT ALONE.  `start` runs the whole soak inside a SNAPSHOT of
     the checkout - a commit object of the working tree, checked out into a
     reused git worktree under build/soak/src/ - so the runner, the rows,
     the tools, the Makefile, the build and MartyPC are all the snapshot's.
     The session that started it may edit, commit, merge, `make` and
     `make marty` while it runs (docs/plans/SOAK-PARALLEL.md 14.4; the block
     headed THE SNAPSHOT below).  `--shared-build` is the old live-checkout
     run.

WHAT IT DOES NOT DO.  It does not decide whether a failure is real.  That is
the classification protocol - re-run alone on HEAD, then at the
base, and bisect only where those two disagree - and the first step is
`os88test.py soak -k <row>` by hand.
"""
import argparse
import errno
import json
import os
import re
import stat
import shutil
import signal
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import os88build                                            # noqa: E402

# THE CHECKOUT THE RUN BELONGS TO, which is not always the one this file is
# in. A frozen `start` (docs/plans/SOAK-PARALLEL.md 14.4) re-runs THIS SCRIPT
# out of the run's own SNAPSHOT of the source, so there ROOT is the snapshot
# and every tool, row, Makefile and build/ it reads comes from it - while the
# run's records (build/soak/<run>/, `latest`, the journal, the `finished`
# marker CLAUDE.md fork rule 4 waits on) stay in the operator's checkout,
# where `status`, `stop` and `--resume` look for them. $OS88_SOAK_HOME is set
# only by `start` for that inner copy; unset, HOME is ROOT.
HOME = os.path.abspath(os.environ.get("OS88_SOAK_HOME") or ROOT)
IN_SNAPSHOT = os.path.realpath(HOME) != os.path.realpath(ROOT)
RUNS = os.path.join(HOME, "build", "soak")

GREEN, RED, YELLOW, DIM, OFF = "\033[32m", "\033[31m", "\033[33m", "\033[2m", "\033[0m"
if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
    GREEN = RED = YELLOW = DIM = OFF = ""


# --------------------------------------------------------------------------
# The preflight.
#
# Every entry is (name, present?, why it matters, how to fix it).  The fix is
# a COMMAND, not a description, because the reader of a failed preflight is
# about to type something and the useful thing to give them is the something.
# --------------------------------------------------------------------------

def _apt(pkg):
    """The install line for this host, best effort.

    IT NAMES THE SCRIPT RATHER THAN A BARE apt LINE, and that is a
    correction rather than a preference. What this used to print was
    `apt-get install -y libudev-dev pkg-config`, which is precisely the
    command docs/MARTYPC-DEBUG.md exists to say DOES NOT WORK in a fresh
    container - it 404s against a shipped index, and the refresh that fixes
    it needs `APT::Sandbox::User=root` or it silently refreshes nothing. So
    a preflight whose whole purpose is handing the reader something to type
    was handing them the failure it was warning about.

    `make deps` (tools/setup-linux.sh, tools/setup-macos.sh) is the one
    command that is right on every host: it refreshes with the sandbox off,
    installs only what is absent, and probes rather than assuming - the
    qemu version pin that document carries is a FALLBACK there, because the
    archive has since caught up and pinning it now would install an older
    emulator for no reason.

    Named per platform where it still matters: `tools/setup-macos.sh`
    installs the Mac set and does NOT install Rust, which is the one that
    catches people out on `make marty`.
    """
    if sys.platform == "darwin":
        return ("make deps               (tools/setup-macos.sh; then "
                "`brew install %s` if it is not in it)" % pkg)
    return "make deps               (tools/setup-linux.sh - installs %s)" % pkg


def requirements(rows=None):
    """What the soak needs, whether it is here, and the command that gets it.

    ORDERED BY WHAT BLOCKS WHAT.  nasm before the images, the images before
    the on-demand disks, and the emulators last - so a bare box reads the list
    top to bottom and does not install a debugger it cannot yet use.

    **SCOPED TO `rows` WHEN GIVEN**, and that is the difference between a
    preflight and a nag. Every entry but the three a box cannot work without
    is about a CAPABILITY some rows `need` or an ARTEFACT some rows `want`,
    so a run of `-k 'disp*'` was refused for want of Bochs, rgbds and a
    Weave disk none of its rows go near - on every fresh box, which is every
    first run in a container. With `rows`, an entry no selected row can be
    affected by is not listed AND NOT PROBED (the probes are lambdas), so a
    scoped preflight also costs what the scope costs: the declared-artefact
    walk over 1,400-odd rows' recipes was most of this function's ~1.9 s.
    `rows=None` is the whole-box report `check` prints with no `-k`.
    """
    B = lambda *p: os.path.join(ROOT, "build", *p)
    req = []
    needs = wants = None
    if rows is not None:
        needs = {c for r in rows for c in r.needs}
        wants = {f for r in rows for f in getattr(r, "wants", ())}

    def add(scope, entry):
        if needs is not None and scope is not None:
            kind, key = scope.split(":", 1)
            if key not in (needs if kind == "cap" else wants):
                return
        name, probe, why, fix = entry
        req.append((name, bool(probe()), why, fix))

    # **/dev/null ITSELF**, because a container can get this wrong and the
    # failures do not name it. It was a REGULAR FILE on this box for half of
    # one soak: autoconf's ./configure dies on a spliced config.status, a
    # `>/dev/null 2>&1` that a long-lived process holds O_RDWR GROWS THE FILE
    # instead of discarding (measured: 1 MB written is 1 MB on disk, and a
    # shell truncate under the holder does not reclaim it), `diff`, `cmp` and
    # `test -s` against it answer wrongly, and at mode 0644 a non-root writer
    # gets EACCES. A two-hour run is a long way to carry a question that
    # costs one stat, so it is asked with the assembler rather than found.
    add(None, ("/dev/null", lambda: os.path.exists("/dev/null")
                and stat.S_ISCHR(os.stat("/dev/null").st_mode),
                "EVERYTHING - it is not a soak dependency so much as a "
                "working box. A regular file here breaks ./configure, grows "
                "without bound where output should vanish, and makes diff "
                "and cmp against it lie.",
                "mknod /dev/null.new c 1 3 && chmod 666 /dev/null.new \\\n"
                "                     && mv -f /dev/null.new /dev/null"
                "        (as root)"))

    add(None, ("nasm", lambda: bool(shutil.which("nasm")),
                "every build. Without it nothing under build/ can be made.",
                _apt("nasm")))

    # THE SECOND ASSEMBLER, and it is not "a newer nasm" - it is the one half
    # the people who build this tree actually have. CONTRIBUTING.md's floor is
    # 2 and every box here answers 2.16, so nothing in any tier ever assembles
    # under 3.x, where constructs 2.x takes are REFUSED (`t_nasm3`'s header
    # has the incident). No distribution here packages one yet, so the fix is
    # a build or a path - which is exactly why it is a capability and the row
    # skips rather than failing.
    add('cap:nasm3', ("nasm3", lambda: bool(os88build.nasm3()),
                "the `nasm3` row - the only thing that assembles this tree "
                "with an nasm 3, which is what Homebrew installs and what "
                "half the people building it have.",
                "tools/setup-nasm3.sh\n"
                "                  (probes first, so it is instant on macOS "
                "where brew's nasm\n"
                "                   is already 3.x; on Linux it clones, "
                "builds and prints the\n"
                "                   `export OS88_NASM3=` line. The manual "
                "route has three\n"
                "                   traps that each report as something "
                "else - the script\n"
                "                   checks all three, and "
                "docs/MARTYPC-DEBUG.md has the account)"))

    # The shipped artefacts. `all` builds these and the fast tier reads them;
    # a soak against a half-built tree fails rows for the tree's reason.
    imgs = ["os8088-360.img", "apps360.img", "os8088.img", "apps.img"]
    add(None, ("shipped images", lambda: all(os.path.exists(B(i)) for i in imgs),
                "every emulator row boots one of these.",
                "make"))

    add('cap:qemu', ("qemu", lambda: bool(shutil.which("qemu-system-i386")
                             or shutil.which("qemu-system-x86_64")),
                "the seven cases MartyPC cannot host (docs/TESTING.md) - the "
                "286/386 rows, the PS/2 mouse, the RTC write half.",
                _apt("qemu-system-x86")))

    add('cap:qemu9', ("qemu9", lambda: bool(os88build.qemu9()),
                "hmahiber, the one QEMU row that RESUMES a hibernate: the "
                "resume stub's stack is in VGA memory by design (SPEC.md "
                "87.5), and QEMU 8 aborts on the first interrupt taken there.",
                "tools/setup-qemu9.sh\n"
                "                  (clones and builds 9.2 into build/qemu9 - "
                "download.qemu.org is\n"
                "                   refused by the proxy, git is not - and "
                "prints the PATH line)"))

    add('cap:qemuvt', ("qemuvt", lambda: bool(os88build.qemuvt()),
                "xtmp3rate: under -icount stock QEMU moves the Sound Blaster's "
                "DMA in HOST time, so a loaded box stops the card "
                "(os88build.qemuvt()); tools/qemu9/'s patch puts it on the "
                "guest's clock.",
                "tools/setup-qemu9.sh\n"
                "                  (applies tools/qemu9/*.patch and rebuilds "
                "build/qemu9 - a\n"
                "                   QEMU 9 built before them is rebuilt, "
                "about ten minutes)"))

    marty = B("martypc", "run", "martypc_headless")
    add('cap:marty', ("martypc", lambda: os.path.exists(marty),
                "the default instrument. Without it EVERY emulator row skips, "
                "which is most of the tier.",
                "make deps && make marty      (deps installs libudev-dev "
                "+ pkg-config, which\n"
                "                     cargo needs and fails MINUTES IN "
                "without; cargo itself is rustup's)"))

    add('cap:cc', ("cc", lambda: os.access(B("cc", "SmallerC", "smlrcc"), os.X_OK),
                "the C packages - Weave, RunCPM, the C64, cword. Eleven rows.",
                "tools/setup-cc.sh"))

    add('cap:pil', ("pil", lambda: os88build.have_pil(),
                "pxsshots, which writes PIXELSTEIN 3D's photographs through "
                "Pillow and used to FAIL on the ImportError.",
                "make deps      (installs python3-pil)"))

    add('cap:unicorn', ("unicorn", lambda: os88build.have_unicorn(),
                "picomem, pxextraemu, pxanimemu, pxsavehost and pxedithost, "
                "which run driver or PiXEL part code under it against a model "
                "(SPEC.md 34.10.1, 72.2, 106.24, 106.25).",
                "python3 -m pip install unicorn"))

    add('cap:pmhost', ("pmhost", lambda: os88build.have_pmhost(),
                "pmlib, which runs SOUND.DRV's and VIDSND's PicoMEM code against "
                "the card's OWN firmware compiled for the host, in place of "
                "picomem's model (docs/plans/completed/PICOMEM-EMU-PLAN.md).",
                "tools/picomem/build.sh      (seconds; fetches the firmware)"))

    add('cap:bochs', ("bochs", lambda: os88build.have_bochs(),
                "the kern_mega rows (megatrap0's #GP census and the other mega*): "
                "Bochs is the one emulator here that checks a 286's segment "
                "rules (docs/BOCHS.md) - and it runs under a clock preload "
                "built with the host's C compiler (tools/bochs/bxclock.c).",
                "apt-get install -y bochs bochsbios vgabios bochs-x xvfb "
                "xdotool x11-apps imagemagick gcc"))

    add('cap:86box', ("86box", lambda: os88build.have_86box(),
                "gbreplay, gbbank, gbhifreq and megacdrom, which need the "
                "automation-enabled 86Box (docs/86BOX.md).",
                "python3 tools/os88box.py build      (three minutes)"))

    add('cap:rgbds', ("rgbds", lambda: os88build.have_rgbds(),
                "gbsound, whose Game Boy ROM is ours and is assembled with "
                "rgbds at a pinned commit.",
                "python3 tools/gbclock.py --rgbds      (clones and builds it)"))

    add('cap:ffmpeg', ("ffmpeg", lambda: bool(shutil.which("ffmpeg"))
                and bool(shutil.which("ffprobe"))
                and os88build.have_numpy(),
                "videnc and vencgui, the video encoder's gates (SPEC.md 98.2.1).",
                "apt-get install -y ffmpeg python3-numpy   (and where python3 "
                "is not the system one: python3 -m pip install numpy)"))

    add('cap:mtools', ("mtools", lambda: bool(shutil.which("mcopy"))
                and bool(shutil.which("mattrib")),
                "instkeep, which plants a user's files on the fixture "
                "partition before a kept install (SPEC.md 52.10.15).",
                "apt-get install -y mtools"))

    add('cap:unshare', ("unshare", lambda: sys.platform.startswith("linux")
                and bool(shutil.which("unshare")) and os.geteuid() == 0,
                "httpmountname, which binds its own /etc/resolv.conf in a "
                "private mount namespace (SPEC.md 72.5.1).",
                "run the soak as root on Linux (the container is)"))

    add('cap:dosbox', ("dosbox", lambda: bool(shutil.which("dosbox")),
                "czdos, which runs OS88CZ.COM under a real DOS (SPEC.md "
                "20.17.4).",
                "apt-get install -y dosbox"))

    # THE DISKS `all` DELIBERATELY DOES NOT BUILD.  This is the item the
    # pass-3 soak found by hand after fifteen runs had skipped on it (SPEC.md
    # 78.9 for wire). There were four: `weave.img`, `loom.img` and
    # `c64360.img` went when NO ROW READ THEM any more - the Weave and C64
    # rows declare `weave360.img`, `loom360.img` and `c64.img` through
    # `wants=` - and a gap no row can hit refused every fresh box's first run.
    add('cap:wiredisk', ("wiredisk", lambda: os.path.exists(B("wire360.img")),
                "wireflick and uilat. ONE OF THOSE IS A RATE ROW, so without "
                "it a soak skips part of its rate lane silently.",
                "make wiredisk"))
    # Regulus Run's WATCHDOG, a build knob (REGULUS-SPEC 19.10.10): off by
    # CHOICE once the owner turns it off, and then its row skips by design
    add('cap:rrwatch', ("rrwatch", lambda: "RR_WATCH 1" in (
                    open(B("rrgen", "rrwatchsw.inc")).read()
                    if os.path.exists(B("rrgen", "rrwatchsw.inc")) else ""),
                "regulus-watchdog - which asks about a spine built WITH the "
                "watchdog; skipped by design when RRWATCH is 0.",
                "make RRWATCH=1 (only if the watchdog is meant to be on)"))
    # PageDesk's package: a C package (SPEC.md 73) `all` does not build
    add('cap:pagedesk', ("pagedesk", lambda: os.path.exists(B("pagedesk.o88")),
                "pd360, which repacks the 360KB PageDesk program disk from "
                "the current package (PAGEDESK-SPEC 20.22.2.8).",
                "tools/setup-cc.sh && make pagedesk"))
    # ...and the one that proves the list is worth keeping by hand:
    # skiesdiag's is a private -DCSDIAG TREE rather than a disk `all` chose
    # not to build, so nothing above would ever have named it. It went
    # unbuilt and unnoticed because the row reported its own absence as a
    # pass (tools/os88test.py's probe carries that account).
    add('art:build/skiesdiag/apps360.img', ("skiesdiag tree",
                lambda: os.path.exists(B("skiesdiag", "apps360.img")),
                "skiesdiag - the ONLY test of Clear Skies' freeze watchdog "
                "(SPEC.md 88.14), an instrument for a machine that has hard "
                "frozen.",
                "make skiesdiag"))

    # **AND EVERY ARTEFACT A ROW DECLARES.** The list above is hand-written
    # and names the four disks somebody noticed; `Row(wants=...)` is the
    # machine-readable version of the same claim and nothing was checking it.
    #
    # WHAT `make -q` CANNOT ANSWER is why this reads recipes instead: it
    # reports 1 for "out of date" and 2 for "no rule", and every artefact here
    # has a rule - so it answers 1 for `build/zmove360.img`, whose failure is
    # that `inform` is not installed. A dry run does not run recipes, so the
    # only thing that can find a missing TOOL is running one, or reading what
    # the rule would run. This does the second, over the target AND its
    # build-tree prerequisites, because zmove360's own recipe is
    # `python3 tools/os88disk.py` and it is `$(BUILD)/zt/ZOPS.Z5` one edge up
    # that wants Inform.
    #
    # It is a heuristic and it says so. The real protection is that
    # `os88test`'s prebuild now costs only the rows that DECLARED a failing
    # artefact: this one missing tool took a five-hour soak down at 37
    # minutes with 0 of 267 rows reported.
    # Shell reserved words and no-binary builtins. `shutil.which` cannot find
    # any of them, so without this list every recipe carrying a loop or a
    # conditional reports its keyword as a missing tool.
    _SHELL_WORDS = frozenset((
        "for", "while", "until", "do", "done", "if", "then", "elif", "else",
        "fi", "case", "esac", "in", "function", "select", "time",
        "{", "}", "!", "[[", "]]", "(", ")",
        "cd", "export", "local", "set", "shift", "source", "eval", "exec",
        "trap", "unset", "alias", "declare", "readonly", "return", "exit",
        ":", ".", "break", "continue", "wait", "umask",
    ))

    try:
        sys.path.insert(0, os.path.join(ROOT, "tests"))
        import suite as _suite
        arts = sorted(wants if wants is not None else
                      {f for r in _suite.rows() for f in getattr(r, "wants", ())})
    except Exception:                                           # noqa: BLE001
        arts = []
    if arts:
        absent = [f for f in arts if not os.path.exists(os.path.join(ROOT, f))]
        try:
            with open(os.path.join(ROOT, "Makefile")) as f:
                mk = f.read()
        except OSError:
            mk = ""
        tools = {}
        for f in absent:
            for line in _recipe_of(mk, f):
                w = line.split()
                cmd = w[0] if w else ""
                # A leading `-` is an argument that got to the front of a line
                # some other way; `/` and `$` are paths and make variables,
                # neither of which this can answer for. And a SHELL KEYWORD is
                # not a command at all - `which` cannot find one by
                # construction, so a recipe with a loop in it reported the
                # loop. `dirsw360`'s is `@for i in 01 02 ... done`, and the
                # preflight named `for` as the tool it was missing, which is
                # a fix nobody can apply.
                if (cmd and not cmd.startswith("-") and "/" not in cmd
                        and "$" not in cmd and cmd not in _SHELL_WORDS
                        and not shutil.which(cmd)):
                    if f not in tools.setdefault(cmd, []):
                        tools[cmd].append(f)
        add(None, ("declared artefacts", lambda: not tools,
                    "%d row-declared artefact(s), %d absent; the run builds "
                    "them up front. %s"
                    % (len(arts), len(absent),
                       "; ".join("%s needs `%s`" % (" ".join(v), k)
                                 for k, v in sorted(tools.items()))
                       or "every absent one's recipe names tools that are "
                          "here"),
                    "install it, or accept the skip - only the rows that "
                    "DECLARED it are affected"))
    return req


def _recipe_of(mk, target, seen=None):
    """The recipe lines of `$(BUILD)/<name>`'s rule and of its build-tree
    prerequisites, verbatim. Textual and crude: a miss yields nothing, which
    is the same answer this gave before it existed.
    """
    if seen is None:
        seen = set()
    name = target[len("build/"):] if target.startswith("build/") else target
    if name in seen:
        return []
    seen.add(name)
    i = mk.find("\n$(BUILD)/" + name + ":")
    if i < 0:
        return []
    head = mk[i + 1:].splitlines()
    prereq, k = head[0].split(":", 1)[1], 0
    while prereq.rstrip().endswith("\\") and k + 1 < len(head):
        k += 1
        prereq = prereq.rstrip()[:-1] + head[k]
    # **JOIN THE CONTINUATIONS FIRST.** A recipe line ending in `\` is one
    # shell command spread over several, and reading each physical line's
    # first word makes ARGUMENTS look like programs: `msegz.o88`'s recipe put
    # `--part` and `--part-compress` on their own lines, and the check duly
    # reported that build/msegz.img "needs `part`" - five times, because five
    # rows declare it. A false name here is worse than no check: it is a
    # capability gap that cannot be installed.
    out, cur = [], ""
    for line in head[k + 1:]:
        if not line.startswith("\t"):
            break
        cur += line.lstrip("\t").lstrip("@-").rstrip()
        if cur.endswith("\\"):
            cur = cur[:-1] + " "
            continue
        out.append(cur)
        cur = ""
    if cur:
        out.append(cur)
    for tok in prereq.split():
        if tok.startswith("$(BUILD)/"):
            out += _recipe_of(mk, tok[len("$(BUILD)/"):], seen)
    return out


def _buildnum_current():
    """Does build/buildnum.inc hold THIS commit's number?

    **THE RE-ASSEMBLY CHECK BELOW CANNOT SEE THIS, and that is why it is a
    separate question.** `BUILD_NUM` reaches the kernel through a GENERATED
    include (tools/buildnum.py -> build/buildnum.inc), and os88sym re-assembles
    kernel.asm with `-I build/` - so after a commit with no `make`, the stale
    include and the stale kernel.bin agree with each other perfectly and the
    check passes.

    What then happens is the worst version of this failure. `BUILDNUM :=
    $(shell python3 tools/buildnum.py -o $(BUILDINC))` runs at make PARSE
    time, so the FIRST `make` of the run - any target, from any row - rewrites
    the include in milliseconds, while `build/kernel.bin` is relinked seconds
    or minutes later. Between those two moments every symbol read in the tree
    re-assembles with the new number and compares against a kernel built with
    the old one, and EVERY EMULATOR ROW IN FLIGHT FAILS with "the map
    describes a DIFFERENT kernel".

    Measured, on the run that found it: `buildnum.inc` rewritten at 14:59:14
    and `kernel.bin` at 15:04:08 - a **4m54s window**, nine rows lost in it,
    and every one of them reported as a broken feature.
    """
    inc = os.path.join(ROOT, "build", "buildnum.inc")
    try:
        with open(inc) as f:
            have = re.search(r"BUILD_NUM\s+(\d+)", f.read())
    except OSError:
        return True, ""                          # no include yet: the
                                                 # re-assembly check owns it
    if not have:
        return True, ""
    # THE NUMBER `make` WOULD WRITE, asked of tools/buildnum.py itself - not
    # a second `git rev-list --count`. On a SHALLOW clone buildnum.py writes 0
    # on purpose (its docstring: a truncated count is a wrong number), so the
    # raw count here disagreed with every fresh `make` and refused every run
    # in a shallow checkout as "make has not run since the last commit".
    # (Folded from soak-speed-office 10b460b.) It also honours
    # $OS88_BUILDNUM, which is what a frozen run's snapshot needs: a dirty
    # snapshot is a commit one AHEAD of the operator's HEAD, and its tree was
    # built at the operator's pinned number (docs/plans/SOAK-PARALLEL.md 14.4).
    try:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import buildnum
        n, _why = buildnum.build_number()
    except Exception:                            # noqa: BLE001 - as before:
        return True, ""                          # not our question to answer
    if int(have.group(1)) == n:
        return True, ""
    return False, ("build/buildnum.inc says BUILD_NUM %s and this checkout is "
                   "at %d commits - so `make` has not run since the last "
                   "commit. The re-assembly check below CANNOT see this (both "
                   "sides are stale together); what it costs is a window, "
                   "minutes wide, in which every emulator row fails on a "
                   "symbol lookup, opened by the first `make` any row runs."
                   % (have.group(1), n))


def _kernel_matches():
    """Is build/kernel.bin still what kernel.asm assembles to?

    `os88test.py` asks this too, and asks it once before any row runs - but it
    asks at the START OF THE RUN, which for a detached soak is after the
    operator has walked away.  Asking here is asking while somebody is still
    looking at the terminal.

    The cause is almost always a commit: the About box's build number is the
    commit count (SPEC.md 14.2), so committing moves three bytes of .text and
    every symbol every emulator row reads goes wrong at once.

    IT IS NOT THE WHOLE CHECK - see `_buildnum_current` above for the case
    this one is structurally blind to.
    """
    ok, why = _buildnum_current()
    if not ok:
        return False, why
    try:
        import os88sym
        os88sym.syms(())
        return True, ""
    except Exception as e:                       # noqa: BLE001 - any refusal
        if "DIFFERENT kernel" in str(e):
            return False, ("build/kernel.bin is not what kernel.asm assembles "
                           "to. If you have committed since the last `make`, "
                           "that is the whole cause.")
        return False, "tools/os88sym.py could not read the kernel: %s" % e


def _stale_emulators():
    """Emulators already up that nobody in this run owns.

    A stale QEMU from an earlier row holds build/os8088.img for hours and the
    next row fails wearing a message about the wrong subject; a MartyPC
    orphan is cheaper but still
    eats a core the width arithmetic below has already promised to somebody.

    Reported, never killed from here.  `os88marty.py reap` kills ORPHANS only
    and leaves live work alone, which is a distinction this function has no
    way to make - another session in another checkout is not stale.
    """
    out = []
    try:
        import os88marty
        live = [d for d in os88marty.instances() if d["alive"]]
        orph = [d for d in live if not d["owner_alive"]]
        if live:
            out.append("%d MartyPC instance(s) already running, %d of them "
                       "ORPHANED (`python3 tools/os88marty.py instances`; "
                       "`reap` clears orphans and leaves live work alone)"
                       % (len(live), len(orph)))
    except Exception:                            # noqa: BLE001
        pass
    try:
        n = subprocess.run(["pgrep", "-cf", "qemu-system-i386"],
                           capture_output=True, text=True).stdout.strip()
        if n and int(n) > 0:
            out.append("%s qemu-system-i386 process(es) already running - "
                       "check `ps -o pid,etime -C qemu-system-i386` and kill "
                       "BY PID (`pkill -f` matches its own shell)" % n)
    except (OSError, ValueError):
        pass
    return out


def preflight(verbose=True, rows=None):
    """Everything that would make this run answer less than it claims to.

    Returns (blocking, advisory).  BLOCKING is what stops rows running at all;
    ADVISORY is what makes them skip, which is quieter and worse. With `rows`,
    only what can reach one of them (requirements()).
    """
    blocking, advisory = [], []
    req = requirements(rows)
    for name, ok, why, fix in req:
        if ok:
            continue
        (blocking if name in ("nasm", "shipped images") else advisory).append(
            (name, why, fix))

    ok, msg = _kernel_matches()
    if not ok:
        blocking.append(("kernel map", msg, "make"))

    # THERE IS NO GLOBAL BUILD LOCK ANY MORE, and its absence is the feature.
    # `tools/martylock.py` used to be checked here: one mutex over MartyPC and
    # over build/kernel.bin's identity, because a row that wanted a knob
    # kernel had nowhere to put it but `build/`. Rows build into private trees
    # now (tools/os88build.py), so two agents in one checkout do not collide
    # and there is nothing here to refuse a run over.

    free = shutil.disk_usage(ROOT).free // (1 << 20)
    if free < 4096:
        advisory.append(("disk", "%d MB free. Each MartyPC instance is ~1 MB "
                         "of run tree, but the knob builds under `builds=True` "
                         "rewrite build/ repeatedly." % free,
                         "delete build artefacts you do not need"))
    return blocking, advisory


def would_skip(rows=None):
    """Which registered soak rows this box cannot answer, and for what.

    The point of printing it BEFORE the run is that a skip is invisible
    afterwards unless somebody counts: 196 ok out of 200 reads like a good run
    whether the other rows skipped or never existed. With `rows`, only those.
    """
    import suite
    import os88test
    caps = os88test.capabilities()
    out = {}
    for r in (suite.rows() if rows is None else rows):
        missing = set(r.needs) - caps
        if missing:
            out.setdefault(",".join(sorted(missing)), []).append(r.name)
    return out


# --------------------------------------------------------------------------
# The run.
# --------------------------------------------------------------------------

# The artefacts `all` deliberately does not build, and the make target for
# each. PREWARMED before the run rather than left to whichever row gets there
# first, for two reasons that are different sizes:
#
#   * a missing one makes a row SKIP or FAIL, and a skip is the box declining
#     to answer. `check` reports these; `start` now builds them.
#   * `build/muptest.img` is built by ANOTHER ROW OF THE SAME SUITE, so
#     whether `fdlggrey` passes depends on the ORDER rows ran in - and with
#     `--marty-jobs` that order is not fixed. The pass-2 soak
#     records that as unfixed and says "either the artefact gets its own build
#     step, or the dependency gets stated". This is the build step.
#
# Building them here also makes every fixture row's own `need()` a NO-OP, so
# the `make` it runs finds an up-to-date tree and writes nothing.
#
# **ONLY FOR THE ROWS ASKED FOR** when `start` names them (prewarm()'s `a`):
# every artefact here is also some row's `wants=`, so a `-k 'disp*'` run has
# no business building the wire disk, and on a box without the C toolchain
# the three on-demand disks this list used to carry (`weave.img`, `loom.img`,
# `c64360.img` - which no row reads any more) were failed builds in front of
# a run that never needed them.
PREWARM = [
    ("build/wire360.img", "wiredisk"),
    ("build/skiesdiag/apps360.img", "skiesdiag"),      # ...a PRIVATE tree, and
                                                       # the case the old guard
                                                       # got wrong every time
    ("build/muptest.img", "build/muptest.img"),
    ("build/spantest.img", "spantest"),
]


# **EXISTENCE IS NOT FRESHNESS** (docs/WRITING-TESTS.md 13 row 33), and this
# used to be an EXCEPTION LIST of one name against a guard that skipped any
# target whose file was already there. The guard is gone: `make` is the tool
# that knows whether a target is out of date, and an `os.path.exists` in front
# of it is an optimisation that defeats the only thing being asked for.
#
# IT COST TWO WRONG DIAGNOSES IN ONE RUN. `ddsmall` FAILED with *"the map
# describes a DIFFERENT kernel from build/smallk/kernel.bin ... the file was
# written 7442.3 s ago"* - build/small360.img existed, so its `wants=` was
# skipped, so the kern_small tree behind it stayed two hours old against a
# kernel that had moved. The message says *"run make"* about a build that WAS
# current, which is the sharpest shape this failure has: only the private tree
# was stale. `fcpapi` was the same thing four days deep. Both passed at once
# when the artefact was deleted and rebuilt by hand.
#
# WHAT IT COSTS IS ONE SECOND, measured, and the first measurement was the fix
# WORKING rather than its price. The pass taken straight after the guard came
# out ran **50.4s for seven targets** - every one of them EXISTED and was out
# of date, which is exactly what the old code skipped and exactly what a run
# would otherwise have tested against. On a tree nothing has moved under, the
# same seven are **1.0s** (0.1-0.2s each) against an emulator row's 30 to 100.
#
# Read that against what prewarm already spent: the plain `make -s` above is
# **21.3s** on a current tree, most of it the fast tier. So always asking is
# under 5% of a cost this function was already paying, and 2% of one row.


def prewarm(verbose=True, a=None):
    """Build the on-demand artefacts, once, before any row runs.

    Serially and never under `-j`: `make -j4 weavedisk loomdisk c64disk` races
    on build/WEAVE.OVL and dies with "No rule to make target", which is a
    Makefile bug this is not the place to fix and a five-second cost to avoid.

    **AND THE SELECTED ROWS' OWN `wants=` TOO**, which is what `a` is for.
    `PREWARM` is a hand-kept list and `wants` is the machine-readable one, and
    a row whose fixture is in the second and not the first FAILS HERE while
    passing under `os88test soak` - which builds every declared artefact of
    the rows it was given. The FROZEN path already takes that union
    (`_tree_targets`), so this is the same union in the case where no
    `builds=True` row forced a tree; without it the two runners disagree about
    a row, and the disagreement reads as a defect in the row.

    Measured: `dosmcb` and `dosvec` reported `build/dosmcb360.img is missing`
    0.1s into a 45-row run and passed at once under `os88test soak`. That is
    the `FAIL where it means SKIP` failure with a
    cause, and the cause is here.
    """
    # **A PLAIN `make` FIRST, ALWAYS, AND BEFORE ANY ROW RUNS.** Not for the
    # artefacts - for `build/buildnum.inc`. Every `make` in the tree rewrites
    # it at PARSE time while `build/kernel.bin` is relinked much later, so the
    # first make of a run opens a window, minutes wide, in which every symbol
    # lookup in the suite fails. Doing it here closes the window before the
    # first row exists, and it costs nothing when the tree is already current.
    # See `_buildnum_current`.
    r = subprocess.run(["make", "-s"], cwd=ROOT, capture_output=True,
                       text=True)
    if r.returncode and verbose:
        print("%sos88soak: `make` failed - rows will run against whatever "
              "build/ holds:%s %s" % (YELLOW, OFF, (r.stderr or r.stdout)[-400:]))
    elif verbose:
        print("os88soak: build/ is current")

    todo = list(PREWARM)
    if a is not None:                   # every PREWARM artefact is some row's
        todo = [(art, art) for art in _declared(a)]     # `wants=` too, so the
                                                        # selection's union is
                                                        # the whole list: the
                                                        # path IS the target,
                                                        # every one a build/
                                                        # artefact with a rule     # the path IS the
                                                        # target: every one is
                                                        # a build/ artefact
                                                        # with a rule
    made, failed = [], []
    seen = set()
    for art, target in todo:
        if target in seen:              # `wants=` repeats across rows, and a
            continue                    # second `make` of one target is pure
        seen.add(target)                # cost now that none of them is skipped
        r = subprocess.run(["make", "-s", target], cwd=ROOT,
                           capture_output=True, text=True)
        (made if r.returncode == 0 else failed).append(target)
        if r.returncode and verbose:
            print("%sos88soak: `make %s` failed:%s %s"
                  % (YELLOW, target, OFF, (r.stderr or r.stdout)[-300:]))
    if verbose and (made or failed):
        print("os88soak: prewarmed %d artefact(s)%s"
              % (len(made), (", %d FAILED" % len(failed)) if failed else ""))
    return made, failed


def _cores():
    """Cores this process may actually use.

    `os.cpu_count()` is the hardware; a container is usually smaller than the
    hardware, and sizing the width off the wrong one is what turns "three
    emulators" into eight.  `sched_getaffinity` is the honest answer where it
    exists.
    """
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except AttributeError:
        return max(1, os.cpu_count() or 1)


def widths(cores, mj=None, hj=None):
    """How wide to run: THE CORE COUNT, and why it used to be one less.

    Measured aggregate guest speed against a real 4.77 MHz 8088, four-core
    box: 3.4x at one instance, 13.1x at four, 13.9x at six, 13.4x at eight.
    It is FLAT past the core count - four to six buys 6% and six to eight
    LOSES 4% - so the core count is the ceiling and nothing above it is worth
    paying for.  That series has never been in dispute.  What was in dispute
    is the last core, and it is settled now.

    **IT WAS CORES-1, AND THE ARGUMENT FOR THAT DID NOT SURVIVE ITS OWN
    EVIDENCE.**  The reasoning was that a run sized to fill the box exactly is
    one anything else perturbs, so the spare core is what a `status` poll, an
    editor or a small side task runs on.  Two things retired it:

      * `status` READS A FILE.  It was never the load the argument feared, and
        nothing else in the workflow is either - `start` is detached and the
        run is polled, not watched.
      * the four rows that made docs/plans/SOAK-PARALLEL.md 15.2 conclude *"the
        pass rate does NOT hold at width 4"* have every one been diagnosed
        since, and **not one of them was a guest starved of CPU**.  Three were
        the private-tree rebuild race (8.9) - a row's kernel being rewritten
        underneath it, which width only made more likely to overlap - and the
        fourth was an `EVT_MDOWN` dropped from a full ring behind a confirmed
        button level (15.4).  Both are fixed at the cause.  Width was the
        thing that exposed them and never the thing that broke them.

    Since then this box has run the full soak at width 4 repeatedly and clean,
    with no niced lane (15.1's proposal, which the same evidence retires: it
    exists to buy the fourth core back, and the fourth core was never the
    problem).  So the default fills the box, and 15.2's 16.8% off the wall
    comes with it.

    A row that genuinely cannot share the cores still says so - `alone=True`
    is what that flag is for, and it is unaffected by this.  `--marty-jobs`
    overrides for anyone who wants the old width back on a busy machine.
    """
    return (mj if mj else max(1, cores),
            hj if hj else max(2, cores))


def _bpc(a):
    """Bochs rows per emulator-lane core (docs/plans/SOAK-PARALLEL.md 19).

    A Bochs guest is capped at real time by `sync=slowdown` and the clock
    preload, so a Bochs row spends ~0.15 of a core where a MartyPC row spends
    one; tools/os88test.py's lane weighs it `1/bpc` of a lane. The number is
    os88test's BOCHS_PER_CORE unless `--bochs-per-core` or
    `$OS88_BOCHS_PER_CORE` says otherwise, and it is passed through
    explicitly so the run's meta.json records what it ran at."""
    if getattr(a, "bpc", None):
        return max(1, a.bpc)
    env = os.environ.get("OS88_BOCHS_PER_CORE")
    if env:
        try:
            return max(1, int(env))
        except ValueError:
            pass
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import importlib
    return importlib.import_module("os88test")._default_bpc()   # (RATE)


def _declared(a):
    """Every `wants=` artefact of the rows THIS invocation selected.

    The same union `_tree_targets` takes for a frozen run and `os88test`'s
    prebuild takes for a plain one - computed here so the non-frozen path
    does not quietly have a shorter list than either.
    """
    try:
        sys.path.insert(0, os.path.join(ROOT, "tests"))
        import suite
        names = set(_selected(a))
        return sorted({f for r in suite.rows() if r.name in names
                       for f in getattr(r, "wants", ())
                       if f.startswith("build/")})
    except Exception:                                       # noqa: BLE001
        return []


def _selected_rows(a):
    """The Row objects `_selected` names - what the preflight is scoped to."""
    import suite
    names = set(_selected(a))
    return [r for r in suite.rows() if r.name in names]


def _selected(a):
    """The row names this invocation asks for, before any --resume exclusion.

    Computed HERE rather than read back out of the runner's output, because
    the denominator has to survive a resume: a resumed attempt's own header
    counts only what is left, and an attempt with nothing left prints no
    header at all. Reported 3 of 6 on a three-row run is how that looks.
    """
    import fnmatch
    import suite
    order = {"fast": 0, "full": 1, "soak": 2}
    return [r.name for r in suite.rows()
            if order[r.tier] <= order[a.tier]
            and (not a.k or any(fnmatch.fnmatch(r.name, g) for g in a.k))
            and not any(fnmatch.fnmatch(r.name, g) for g in a.exclude)]


def _run_dir(new=False):
    if new:
        d = os.path.join(RUNS, time.strftime("%Y%m%d-%H%M%S"))
        os.makedirs(d, exist_ok=True)
        latest = os.path.join(RUNS, "latest")
        try:
            if os.path.islink(latest) or os.path.exists(latest):
                os.remove(latest)
            os.symlink(os.path.basename(d), latest)
        except OSError:
            pass
        return d
    d = os.path.join(RUNS, "latest")
    return d if os.path.exists(d) else None


def _journal_path(d):
    return os.path.join(d, "done.txt")


def _done_rows(d):
    """Rows this run has already reported on, from the journal.

    The journal is appended by the reader below as each row reports, so a run
    that dies with the container has recorded everything up to the moment it
    went.  That is what makes `--resume` cheaper than a restart: the floor of
    a soak is its `builds=True` lane, and re-running that lane because a
    session went idle is over an hour thrown away.
    """
    p = _journal_path(d)
    if not os.path.exists(p):
        return {}
    out = {}
    for line in open(p):
        parts = line.split(None, 2)
        if len(parts) >= 2:
            out[parts[1]] = parts[0]
    return out


# --------------------------------------------------------------------------
# THE SNAPSHOT - docs/plans/SOAK-PARALLEL.md 14.4.
#
# A frozen run used to freeze the BUILD (a tree under build/trees/) and the
# KERNEL SOURCE os88sym re-assembles (a copy of kernel/ boot/ drivers/ and
# apps/*.inc) - and nothing else. Every row still ran tools/os88test.py,
# tests/suite.py, its own tests/<row>.py, every tools/*.py module, the Makefile
# and the package sources out of the LIVE checkout, and read MartyPC through
# build/martypc, which is a symlink every worktree on the box shares. So the
# session that started the soak could not fix anything while it ran: an edit
# to a test, a commit, a checkout, a merge or a `make marty` broke the rows
# that had not started yet, and the soak was red for a reason nobody tested.
#
# Now the run gets a SNAPSHOT of the whole source tree as the session would
# build it - tracked files, uncommitted changes and untracked files that are
# not ignored - and the runner, every row, every tool and every `make` a row
# runs execute INSIDE it (cwd = the snapshot, so ROOT = the snapshot for
# every module that computes one). Its build/ is the run's tree. Nothing of
# the operator's checkout is read after `start` returns except three
# instruments that `make` never rewrites (the C compiler, Watcom, QEMU 9 -
# see PIN_LINK), and the run's records, which stay in the operator's
# build/soak/ for `status`, `stop` and `--resume`.
#
# HOW, AND WHY IT IS CHEAP ON THE SECOND RUN. The snapshot is a COMMIT OBJECT
# made with a throw-away index (`git add -A` into a copy of the session's
# index, `write-tree`, `commit-tree`) - no ref, no index, no stash and no file
# of the operator's is touched - checked out into a SLOT: a detached git
# worktree under build/soak/src/. A slot is reused: re-pointing it at the
# next snapshot is `git checkout --detach -f`, which rewrites ONLY the files
# that differ and gives each a fresh mtime, so the slot's build/ stays warm
# and its `make` rebuilds exactly what an in-place edit would have rebuilt.
# A slot a live or resumable run holds is never re-pointed; the next run
# takes another (KEEP_SLOTS).
# --------------------------------------------------------------------------

SLOTS = os.path.join(RUNS, "src")
KEEP_SLOTS = 2
try:
    KEEP_SLOTS = max(1, int(os.environ.get("OS88_SOAK_SLOTS", "2")))
except ValueError:
    pass

# INSTRUMENTS. The run must not see one swapped under it, and `make marty` is
# the one a working session actually rebuilds - build/martypc is one directory
# shared by symlink across every worktree here, so another session's rebuild
# reaches this run too. So MartyPC's staged run/ (12 MB: the binary, configs,
# ROMs) is COPIED into the slot, and its instance REGISTRY (inst/) is linked
# back to the shared one: `os88marty.py instances`, `reap` and `status`'s
# "in flight" line must see the run's emulators, and the run's reaper must see
# everybody else's - an orphan is an orphan whoever made it. 86Box's binary
# is copied the same way (a `tools/86box/build.sh` rewrites it); its ROMs are
# linked and its run/ is the slot's own.
#
# PIN_LINK is everything else `make clean` spares - pinned upstream tools
# that only their own setup script rebuilds, never `make` - linked as
# os88build.SHARED links them into a knob tree. Copying build/cc or a QEMU
# install would be hundreds of MB per slot to guard against a rebuild nobody
# does mid-soak; if that changes, move the name into the copied set.
PIN_LINK = ("cc", "watcom", "apple2-rom", "nasm3", "gbtest", "rgbds",
            "picomem", "qemu9")

# CONTENT-ADDRESSED CACHES, linked so a slot starts warm: an entry is keyed
# on the bytes of everything that made it (os88fixture.cached), so a source
# that differs between the slot and the checkout is a different key, never
# a stale hit - sharing one cannot unfreeze anything.
CACHE_LINK = ("fixcache",)

# IGNORED INPUTS outside build/ that rows read: the IBM ROM a box may have
# dropped in (os88marty.IBM_ROM_PATH) and the WIN16 reference machines
# (win16ref.py). `git add -A` leaves both out, correctly, so they are linked.
CARRY_IGNORED = ("tools/martypc/roms", "win16ref")


def _git(args, cwd, env=None, check=True):
    r = subprocess.run(["git"] + list(args), cwd=cwd, env=env,
                       capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError("git %s failed in %s: %s"
                           % (" ".join(args), cwd,
                              (r.stderr or r.stdout).strip()[-600:]))
    return r.stdout.strip() if r.returncode == 0 else None


def snapshot_commit(home=None):
    """A commit object holding the checkout AS IT WOULD BUILD NOW.

    Returns {"commit", "head", "dirty"}: `dirty` is the number of paths that
    differ from HEAD (modified, added, deleted, untracked-not-ignored), and
    with none the snapshot IS HEAD and no object is written. The session's
    index, refs and files are not touched: `git add -A` runs against a COPY of
    its index (copied so the stat cache makes it a rescan, not a rehash of
    638 MB), and the commit is reachable only from the slot that checks it out.
    """
    import tempfile
    home = home or HOME
    head = _git(["rev-parse", "HEAD"], home)
    idx = _git(["rev-parse", "--git-path", "index"], home)
    if not os.path.isabs(idx):
        idx = os.path.join(home, idx)
    fd, tmp = tempfile.mkstemp(prefix="os88soak-index-")
    os.close(fd)
    try:
        if os.path.exists(idx):
            shutil.copyfile(idx, tmp)
        else:
            os.remove(tmp)
        env = dict(os.environ, GIT_INDEX_FILE=tmp)
        _git(["add", "-A"], home, env=env)
        tree = _git(["write-tree"], home, env=env)
        changed = _git(["diff", "--cached", "--name-only", "--no-renames",
                        "HEAD"], home, env=env)
    finally:
        for p in (tmp, tmp + ".lock"):
            try:
                os.remove(p)
            except OSError:
                pass
    dirty = len([n for n in (changed or "").splitlines() if n])
    if tree == _git(["rev-parse", "HEAD^{tree}"], home):
        return {"commit": head, "head": head, "dirty": 0}
    who = dict(os.environ, GIT_AUTHOR_NAME="os88soak",
               GIT_AUTHOR_EMAIL="os88soak@localhost",
               GIT_COMMITTER_NAME="os88soak",
               GIT_COMMITTER_EMAIL="os88soak@localhost")
    commit = _git(["commit-tree", tree, "-p", head, "-m",
                   "os88soak snapshot: HEAD plus %d uncommitted path(s)"
                   % dirty], home, env=who)
    return {"commit": commit, "head": head, "dirty": dirty}


def _slots():
    try:
        names = os.listdir(SLOTS)
    except OSError:
        return []
    return sorted(os.path.join(SLOTS, n) for n in names
                  if re.match(r"s\d+$", n)
                  and os.path.isdir(os.path.join(SLOTS, n)))


def _pid_alive(pid):
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
        return True
    except OSError as e:
        return e.errno == errno.EPERM
    except (TypeError, ValueError):
        return False


def _reserved():
    """Slots that may not be re-pointed: a LIVE run's, the LATEST run's when
    it can still be resumed (it never wrote `exit` - stopped, killed or
    reclaimed), and one a `start` has CLAIMED and not yet handed a pid."""
    out = set()
    try:
        latest = os.path.realpath(os.path.join(RUNS, "latest"))
        names = os.listdir(RUNS)
    except OSError:
        return out
    for n in names:
        d = os.path.join(RUNS, n)
        try:
            meta = json.load(open(os.path.join(d, "meta.json")))
        except (OSError, ValueError):
            continue
        snap = meta.get("snapshot")
        if not snap:
            continue
        resumable = (os.path.realpath(d) == latest
                     and not os.path.exists(os.path.join(d, "exit")))
        if _pid_alive(meta.get("pid")) or resumable:
            out.add(os.path.realpath(snap))
    for s in _slots():
        try:
            pid = int(open(s + ".claim").read().split()[0])
        except (OSError, ValueError, IndexError):
            continue
        if pid != os.getpid() and _pid_alive(pid):
            out.add(os.path.realpath(s))
    return out


class _SlotLock(object):
    """A short flock over choosing and claiming a slot, so two `start`s in one
    checkout cannot pick the same one. Held for milliseconds, not the build:
    the claim file is what reserves the slot after it is released."""
    def __enter__(self):
        os.makedirs(SLOTS, exist_ok=True)
        self.f = open(os.path.join(SLOTS, ".lock"), "a")
        try:
            import fcntl
            fcntl.flock(self.f, fcntl.LOCK_EX)
        except ImportError:
            pass
        return self

    def __exit__(self, *exc):
        self.f.close()


def _claim(slot):
    with open(slot + ".claim", "w") as f:
        f.write("%d %f\n" % (os.getpid(), time.time()))


def pick_slot():
    """The slot this run will use, claimed: the most recently used FREE one
    (its build/ is the warmest and its checkout the fewest files behind), else
    a new one."""
    with _SlotLock():
        res = _reserved()
        free = [s for s in _slots() if os.path.realpath(s) not in res]

        def used(s):
            try:
                return os.path.getmtime(s + ".claim")
            except OSError:
                return 0.0
        if free:
            slot = max(free, key=used)
        else:
            have = {int(os.path.basename(s)[1:]) for s in _slots()}
            n = 0
            while n in have:
                n += 1
            slot = os.path.join(SLOTS, "s%d" % n)
        _claim(slot)
    return slot


def _is_slot(slot, home=None):
    """Is `slot` a working git worktree of this checkout's repository?"""
    home = home or HOME
    if not os.path.isfile(os.path.join(slot, ".git")):
        return False
    mine = _git(["rev-parse", "--git-common-dir"], slot, check=False)
    ours = _git(["rev-parse", "--git-common-dir"], home, check=False)
    if not mine or not ours:
        return False
    ab = lambda p, c: os.path.realpath(p if os.path.isabs(p)
                                       else os.path.join(c, p))
    return ab(mine, slot) == ab(ours, home)


def remove_slot(slot, home=None):
    """Delete a slot and forget its worktree. shutil.rmtree FIRST, because it
    never follows a symlink - build/martypc/inst in a slot IS the shared
    registry - and then `git worktree prune` drops the record of a worktree
    whose directory is gone."""
    home = home or HOME
    if os.path.islink(slot):
        os.remove(slot)
    elif os.path.lexists(slot):
        shutil.rmtree(slot, ignore_errors=True)
    _git(["worktree", "prune"], home, check=False)
    for ext in (".claim",):
        try:
            os.remove(slot + ext)
        except OSError:
            pass


def sync_slot(slot, commit, home=None):
    """Point `slot` at `commit`: a new detached worktree, or an existing one
    re-checked-out, which rewrites only the files that differ (fresh mtimes,
    so make sees them) and deletes untracked non-ignored debris a row left.
    Its build/ is ignored by the snapshot's own .gitignore and survives."""
    home = home or HOME
    if os.path.isdir(slot) and _is_slot(slot, home):
        _git(["checkout", "-q", "--detach", "-f", commit], slot)
        _git(["clean", "-fdq"], slot)
        return "reused"
    if os.path.lexists(slot):
        remove_slot(slot, home)
    os.makedirs(os.path.dirname(slot), exist_ok=True)
    _git(["worktree", "prune"], home, check=False)
    _git(["worktree", "add", "-q", "--detach", "-f", slot, commit], home)
    return "created"


def _relink(src, dst):
    if os.path.islink(dst):
        if os.readlink(dst) == src:
            return
        os.remove(dst)
    elif os.path.exists(dst):
        return                          # something real is there: the slot's
    os.symlink(src, dst)                # own, leave it


def pin_instruments(slot, home=None):
    """Copy or link the instruments into the slot's build/ - see PIN_LINK."""
    home = home or HOME
    B, D = os.path.join(home, "build"), os.path.join(slot, "build")
    os.makedirs(D, exist_ok=True)
    pinned = []
    for name, keep in (("martypc", ("run",)), ("86box", ("86Box",))):
        src = os.path.realpath(os.path.join(B, name))
        if not os.path.isdir(src):
            continue
        dst = os.path.join(D, name)
        if os.path.islink(dst):
            os.remove(dst)
        os.makedirs(dst, exist_ok=True)
        for k in keep:
            s, t = os.path.join(src, k), os.path.join(dst, k)
            if not os.path.exists(s):
                continue
            if os.path.isdir(t) and not os.path.islink(t):
                shutil.rmtree(t)
            elif os.path.lexists(t):
                os.remove(t)
            (shutil.copytree(s, t, symlinks=True) if os.path.isdir(s)
             else shutil.copy2(s, t))
            pinned.append("%s/%s" % (name, k))
        if name == "martypc":
            reg = os.path.join(src, "inst")
            os.makedirs(reg, exist_ok=True)
            _relink(reg, os.path.join(dst, "inst"))
        else:
            for n in os.listdir(src):
                if n not in keep and n != "run":
                    _relink(os.path.join(src, n), os.path.join(dst, n))
            os.makedirs(os.path.join(dst, "run"), exist_ok=True)
    for name in PIN_LINK:
        src = os.path.join(B, name)
        if os.path.exists(src):
            _relink(os.path.realpath(src), os.path.join(D, name))
    for name in CACHE_LINK:
        src = os.path.join(B, name)
        os.makedirs(src, exist_ok=True)
        _relink(os.path.realpath(src), os.path.join(D, name))
    for rel in CARRY_IGNORED:
        src = os.path.join(home, rel)
        if os.path.exists(src):
            dst = os.path.join(slot, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            _relink(os.path.realpath(src), dst)
    return pinned


def build_slot(slot, targets, num):
    """Build the run's artefacts into the slot's own build/, from the slot's
    own source and Makefile, at the pinned build number. The same goals and
    carries os88build.tree() gives a tree, with BUILD left at its default."""
    D = os.path.join(slot, "build")
    os88build._sweep_truncated(D)
    os88build._carry_fetched(D)         # module ROOT is HOME: copies FROM it
    env = dict(os.environ, OS88_BUILDNUM=str(num))
    for k in ("OS88_TREE", "OS88_BUILD", "OS88_DEFINES", "OS88_SRC",
              "OS88_PREBUILT", "MAKEFLAGS", "MAKELEVEL", "MFLAGS"):
        env.pop(k, None)
    # A DECLARED INPUT NO RULE MAKES (a ROM or archive the box has not
    # fetched - arcimport's `build/arcade-rom/gunfight.zip`) is DROPPED, not
    # fatal: the rows that want it find it missing in the tree and SKIP,
    # which is what os88test's own prebuild does with it outside a freeze.
    # One `make` for the union stops at the first such goal, so each one is
    # named and dropped in turn; any other failure still fails the freeze.
    targets = list(targets)
    dropped = []
    norule = re.compile(r"No rule to make target '([^']+)'"
                        r"(?:, needed by '([^']+)')?")
    while True:
        cmd = (["make"] + os88build.NO_GATES
               + os88build._goals("build", targets))
        r = subprocess.run(cmd, cwd=slot, env=env, capture_output=True,
                           text=True)
        if not r.returncode:
            break
        m = norule.search(r.stderr or "")
        hit = None
        if m:
            for name in (m.group(1), m.group(2)):
                if name and name.startswith("build/") and \
                        name[len("build/"):] in targets:
                    hit = name[len("build/"):]
                    break
        if hit is None or len(dropped) >= 32:
            raise RuntimeError("`%s` failed in %s:\n%s"
                               % (" ".join(cmd), slot,
                                  os88build._why(r.stdout, r.stderr)))
        targets.remove(hit)
        dropped.append(hit)
    if dropped:
        print("%sos88soak: %d declared artefact(s) have no rule here and were "
              "left out - the rows wanting them will SKIP: %s%s"
              % (YELLOW, len(dropped), " ".join(dropped), OFF))
    os88build._carry_inputs(D)


def prune_slots(keep_also=(), home=None):
    """Remove the least recently used FREE slots past KEEP_SLOTS. A reserved
    slot is never removed, so the count can exceed KEEP_SLOTS while runs
    hold them."""
    res = _reserved() | {os.path.realpath(s) for s in keep_also}
    slots = _slots()
    free = [s for s in slots if os.path.realpath(s) not in res]
    excess = len(slots) - KEEP_SLOTS
    if excess <= 0:
        return []

    def used(s):
        try:
            return os.path.getmtime(s + ".claim")
        except OSError:
            return 0.0
    gone = sorted(free, key=used)[:excess]
    for s in gone:
        remove_slot(s, home)
    return gone


def _du(path):
    tot = 0
    for dp, dn, fn in os.walk(path):
        for n in fn:
            try:
                st = os.lstat(os.path.join(dp, n))
                tot += st.st_blocks * 512
            except OSError:
                pass
    return tot


def freeze(a, verbose=True):
    """Snapshot the checkout into a slot, pin its instruments and build it.

    Returns (slot, info) - info is what meta.json records. The single entry
    point `start` uses and `os88test.py --frozen` can use."""
    import buildnum
    t0 = time.time()
    # THE NUMBER AND THE SNAPSHOT MUST DESCRIBE ONE HEAD: a commit landing
    # between the two would pin N against a snapshot of N+1. Asked on both
    # sides, and taken again in the rare case they disagree.
    for _ in range(3):
        num, why = buildnum.build_number()
        snap = snapshot_commit()
        if buildnum.build_number()[0] == num:
            break
    if not num and verbose:             # 0 on a shallow clone, pinned as 0:
        print("%sos88soak: build number 0 - %s%s"   # the images then say
              % (YELLOW, why, OFF))                 # "no number", as make's
    slot = pick_slot()
    how = sync_slot(slot, snap["commit"])
    t1 = time.time()
    pinned = pin_instruments(slot)
    targets = _frozen_targets(a)
    build_slot(slot, targets, num)
    t2 = time.time()
    gone = prune_slots(keep_also=(slot,))
    info = {"snapshot": slot, "commit": snap["commit"], "head": snap["head"],
            "dirty": snap["dirty"], "buildnum": num, "slot_was": how,
            "pinned": pinned, "snap_secs": round(t1 - t0, 2),
            "build_secs": round(t2 - t1, 2)}
    if verbose:
        print("os88soak: snapshot %s (HEAD %s%s) -> %s, %s in %.1fs; "
              "built in %.1fs"
              % (snap["commit"][:10], snap["head"][:10],
                 (" + %d uncommitted path(s)" % snap["dirty"])
                 if snap["dirty"] else "", os.path.relpath(slot, HOME), how,
                 t1 - t0, t2 - t1))
        if gone:
            print("os88soak: pruned %d old snapshot(s): %s"
                  % (len(gone), " ".join(os.path.basename(g) for g in gone)))
    return slot, info


def frozen_env(slot, info, base=None):
    """The environment a process running inside the snapshot gets."""
    env = dict(base if base is not None else os.environ)
    D = os.path.join(slot, "build")
    for k in ("OS88_SRC", "OS88_DEFINES", "OS88_PREBUILT"):
        env.pop(k, None)
    env.update(OS88_SOAK_HOME=HOME, OS88_BUILDNUM=str(info["buildnum"]),
               OS88_TREE=D, OS88_BUILD=D,
               OS88_SOAK_INFO=json.dumps(info))
    return env


def _frozen_targets(a):
    """What the run's own tree has to contain: the shipped set, plus every
    artefact the selected rows DECLARE.

    The declarations are already the machine-readable list of what `all` does
    not build (14.1), so this is the same union os88test's prebuild takes -
    computed once, up front, into the tree rather than into build/.
    """
    try:
        sys.path.insert(0, os.path.join(ROOT, "tests"))
        import suite
        names = set(_selected(a))
        arts = sorted({f for r in suite.rows() if r.name in names
                       for f in getattr(r, "wants", ())})
        fix = any("win16fixtures" in r.needs for r in suite.rows()
                  if r.name in names)
    except Exception:                                       # noqa: BLE001
        arts, fix = [], False
    # THE SHIPPED SET IS NAMED rather than asked for as `all`, because `all`
    # ends in `checkdocs` and `test-fast` - gates, not artefacts, and ones
    # that would run against the tree for no reason and fail it for somebody
    # else's. It is the Makefile's own $(SHIPIMGS), which is every kernel,
    # package and driver the rows read, since each image names them as
    # prerequisites - READ OUT OF THE MAKEFILE by t_volsig's reader and not
    # restated. A restated copy went stale here: it stopped at media360.img
    # when the three category disks (SPEC.md 24.6) joined $(SHIPIMGS), so a
    # scoped `start -k pxsstate` built a tree with no games360.img and the
    # row died in launch() on a FileNotFoundError naming the tree - a full
    # soak never saw it, because some OTHER selected row happened to declare
    # the disk. The tuple below is the fallback for a Makefile that cannot
    # be read, not a second authority.
    try:
        sys.path.insert(0, os.path.join(ROOT, "tests", "unit"))
        from t_volsig import ship_images
        imgs = tuple(ship_images())
    except Exception:                                       # noqa: BLE001
        imgs = ()
    if len(imgs) < 8:
        imgs = ("os8088.img", "os8088-120.img", "os8088-720.img",
                "os8088-360.img", "apps.img", "apps120.img", "apps720.img",
                "apps360.img", "media360.img", "office360.img",
                "network360.img", "games360.img", "games2-360.img",
                "emu360.img", "util360.img",
                "more720.img", "small360.img", "small720.img",
                "win16.img", "win16-120.img", "win16-720.img",
                "win16-360.img", "arcrel.img", "arcrel120.img", "arcrel720.img",
                "arcrel360.img", "regulus.img", "regulus120.img",
                "regulus720.img", "regulus360.img")
    shipped = imgs + ("wire.o88",)
    # THE WIN16 FIXTURES, where this box has opted in. `win16fixtures` is a
    # CAPABILITY and not a `wants=`, because building it fetches a compiler
    # (tools/setup-watcom.sh) and a box that never asked must SKIP rather than
    # reach the network. So the tree builds them exactly when the shared
    # build/ already has - the stamp `make win16fixtures` leaves - and Watcom
    # itself is shared into the tree (os88build.SHARED), so this is a
    # compile and never a fetch. Without it `check` granted the capability
    # off build/ and the rows SKIPPED off the tree.
    if fix and os.path.exists(os.path.join(ROOT, "build", "win16", ".watcom")):
        shipped += ("win16fixtures",)
    return shipped + tuple(a[len("build/"):] for a in arts
                           if a.startswith("build/"))


def _whole_tier_refusal(a):
    """Why an unscoped `start` does not start, and what to do instead.

    THE WHOLE TIER IS THE OWNER'S CALL AND NOBODY ELSE'S, and this is the
    second gate rather than the first - `os88test.py` refuses the same run for
    the same reason, so neither the runner nor the tier under it can be
    reached by an agent that has decided for itself that today is the day.

    TWO WORDINGS WERE TRIED AND BOTH WERE REASONED PAST WITHIN A DAY.  "At the
    end of extensive kernel surgery" was read as "I edited kernel/": a gate of
    1,659 bytes out of kern_small, whose own commit message said kern_big
    assembles BYTE-IDENTICAL, took the whole 377-row tier, of which seven rows
    touch kern_small at all.  The reach test that replaced it - run it when you
    cannot NAME what the change misses - was read the very next run as "my
    change moves kern_big, so I cannot bound it", which is the same door from
    the other side.  Every wording that leaves a JUDGEMENT is exercised in
    favour of running it, and the run is one to three hours of somebody else's
    machine.

    So it is a PERMISSION now.  --user-asked is a claim about the CONVERSATION
    and not about the change: passing it when the owner did not ask is a false
    statement, which is a much higher bar than deciding that a diff felt
    significant.  Nothing is lost by stopping here - nothing has started, and
    both ways forward are in the message.
    """
    try:
        import suite
        rows = _selected(a)
        secs = {r.name: r.secs for r in suite.rows()}
        hours = sum(secs.get(n, 0.0) for n in rows) / 3600.0
        size = "%d rows, %.1f declared hours" % (len(rows), hours)
    except Exception:
        size = "the whole tier"
    return (
        "%sos88soak: REFUSING the whole %s tier - %s.%s\n"
        "  It runs ONLY when the owner asks for it in as many words.  Nothing\n"
        "  else licenses it: not kernel surgery, not a merge, not a change "
        "whose\n"
        "  reach you cannot bound, not a hunch that this one is worth it.\n"
        "\n"
        "  RUN THE ROWS YOUR CHANGE CAN REACH instead - this runner takes -k, "
        "so\n"
        "  the preflight, frozen tree, one lane per core, journal, --resume "
        "and\n"
        "  pollable status are all there for ten rows as they are for 377:\n"
        "      python3 tools/os88test.py --list | grep -i <subject>\n"
        "      python3 tools/os88soak.py start -k '<glob>' [-k '<glob>' ...]\n"
        "\n"
        "  If you believe the whole tier is warranted, SAY SO AND ASK, then "
        "carry\n"
        "  on without it.  When the owner has asked, pass --user-asked.\n"
        "  docs/TESTING.md, \"When to run which tier\".\n"
        % (RED, a.tier, size, OFF))


def _argv(a):
    """`a` back as a `start` command line, for the copy inside the snapshot."""
    out = ["start", "--tier", a.tier]
    for g in a.k:
        out += ["-k", g]
    for g in a.exclude:
        out += ["-x", g]
    for flag, val in (("--marty-jobs", a.marty_jobs),
                      ("--bochs-per-core", getattr(a, "bpc", None)),
                      ("-j", a.j)):
        if val:
            out += [flag, str(val)]
    for flag, on in (("--resume", a.resume), ("--anyway", a.anyway),
                     ("--no-prewarm", a.no_prewarm),
                     ("--user-asked", a.user_asked), ("--strict", a.strict)):
        if on:
            out.append(flag)
    return out


def _start_frozen(a):
    """Freeze, then run `start` again INSIDE the snapshot (14.4).

    The copy in the snapshot is this file as it stood at the snapshot, and it
    does everything `start` always did - preflight, run directory, journal,
    the detached runner - with ROOT the snapshot and the records in HOME. So
    from here on nothing the run executes is read out of the operator's
    checkout.

    **--resume REUSES THE RUN'S OWN SNAPSHOT**, unrebuilt: the rows that
    already reported were answered by that source and that build, and the
    rest must be too, or one run's verdicts describe two trees. A slot a
    resumable run holds is never re-pointed (`_reserved`), so it is there
    unless somebody deleted it; then the refusal says so, and
    `--resume --resnapshot` resumes the journal onto a fresh snapshot of the
    checkout as it is now - an explicit choice to mix two trees in one run.
    """
    info = None
    if a.resume:
        d = _run_dir()
        meta = {}
        if d:
            try:
                meta = json.load(open(os.path.join(d, "meta.json")))
            except (OSError, ValueError):
                meta = {}
        snap = meta.get("snapshot")
        if snap and not a.resnapshot:
            have = (_git(["rev-parse", "HEAD"], snap, check=False)
                    if os.path.isdir(snap) and _is_slot(snap) else None)
            if not have or (meta.get("commit") and have != meta["commit"]):
                print("%sos88soak: --resume: the snapshot %s run %s was frozen "
                      "at is %s.%s\n  Its rows were answered by THAT tree. "
                      "Re-run with --resume --resnapshot to resume the\n"
                      "  journal onto a fresh snapshot of the checkout as it "
                      "is now, or drop --resume\n  to start over."
                      % (RED, os.path.relpath(snap, HOME),
                         os.path.basename(d),
                         "gone" if not have else "no longer at %s"
                         % meta["commit"][:10], OFF), file=sys.stderr)
                return 1
            info = {k: meta[k] for k in ("snapshot", "commit", "head",
                                         "dirty", "buildnum", "pinned")
                    if k in meta}
            info.update(slot_was="resumed", snap_secs=0.0, build_secs=0.0)
            slot = snap
            with _SlotLock():
                _claim(slot)
            print("os88soak: --resume reuses the run's own snapshot %s (%s), "
                  "unrebuilt" % (os.path.relpath(slot, HOME),
                                 info.get("commit", "?")[:10]))
        elif not snap:
            print("os88soak: --resume: run %s was not frozen at a snapshot; "
                  "taking one now" % (os.path.basename(d) if d else "-"))
    if info is None:
        try:
            slot, info = freeze(a)
        except RuntimeError as e:
            print("%sos88soak: could not freeze the run's snapshot:%s\n%s\n"
                  "  --shared-build runs against the live checkout instead."
                  % (RED, OFF, str(e)[-1200:]), file=sys.stderr)
            return 1
    cmd = ([sys.executable, os.path.join(slot, "tools", "os88soak.py")]
           + _argv(a))
    return subprocess.call(cmd, cwd=slot, env=frozen_env(slot, info))


def start(a):
    if a.tier == "soak" and not a.k and not a.user_asked:
        print(_whole_tier_refusal(a), file=sys.stderr)
        return 2
    if not a.shared_build and not IN_SNAPSHOT:
        return _start_frozen(a)
    cores = _cores()
    mj, hj = widths(cores, a.marty_jobs, a.j)

    bpc = _bpc(a)
    print("os88soak: %d core(s); emulator lane %d (Bochs rows %d a core), "
          "host lane %d" % (cores, mj, bpc, hj))

    # **PREWARM BEFORE THE PREFLIGHT, AND THE PREFLIGHT ONLY ABOUT THE ROWS
    # ASKED FOR.** Both orders used to be the other way, and between them a
    # fresh box's first scoped run was refused every time for reasons that
    # did not apply to it: the gap list was the WHOLE suite's (Bochs, rgbds,
    # 86Box, a Weave disk - for a `-k 'disp*'`), and the artefact gaps were
    # read BEFORE prewarm built the artefacts, so a disk prewarm had just made
    # still demanded --anyway. Prewarm's plain `make` is also what cures the
    # two make-shaped blockers, `shipped images` and `kernel map`, so asking
    # first refused a run over the thing the run was about to fix. Prewarm
    # needs only nasm; without it the preflight below says so as it always
    # did.
    rows = _selected_rows(a)
    if not a.no_prewarm and not IN_SNAPSHOT and shutil.which("nasm"):
        prewarm(a=a)                    # a snapshot was built by freeze()
    blocking, advisory = preflight(rows=rows)
    if advisory:
        skips = would_skip(rows)
        print()
        print("%sos88soak: %d capability gap(s) - selected rows WILL SKIP, "
              "and a skip is not a pass:%s" % (YELLOW, len(advisory), OFF))
        for name, why, fix in advisory:
            print("  %-14s %s" % (name, why))
            print("  %-14s %sfix:%s %s" % ("", DIM, OFF, fix))
        if skips:
            print()
            for miss, names in sorted(skips.items()):
                print("  %sskips for %-10s %d row(s): %s%s"
                      % (DIM, miss, len(names), " ".join(names[:8])
                         + (" ..." if len(names) > 8 else ""), OFF))
    if blocking:
        print()
        print("%sos88soak: %d blocking problem(s) - not starting:%s"
              % (RED, len(blocking), OFF))
        for name, why, fix in blocking:
            print("  %-14s %s" % (name, why))
            print("  %-14s %sfix:%s %s" % ("", DIM, OFF, fix))
        return 1
    for w in _stale_emulators():
        print("%sos88soak: %s%s" % (YELLOW, w, OFF))
    if advisory and not a.anyway:
        print()
        print("Re-run with --anyway to soak with those gaps, or fix them "
              "first. A run with gaps is worth having; one that does not say "
              "so is not.")
        return 1

    d = _run_dir(new=not a.resume) or _run_dir(new=True)
    skip = _done_rows(d) if a.resume else {}
    if a.resume and skip:
        print("os88soak: resuming in %s - %d row(s) already reported"
              % (os.path.relpath(d, HOME), len(skip)))
        # NOTHING LEFT is a finished run, not a failure. Without this the
        # resume hands os88test an empty selection, which it correctly refuses
        # with "no rows matched" and exit 1 - so the one case a resume is most
        # likely to hit, being asked twice, would report the run as broken.
        left = [n for n in _selected(a) if n not in skip]
        if not left:
            print("os88soak: nothing left to run - every selected row is "
                  "already in %s/done.txt. `status` has the result; drop "
                  "--resume to start over."
                  % os.path.relpath(d, HOME))
            return 0

    # **THE RUN READS ITS OWN SNAPSHOT** (docs/plans/SOAK-PARALLEL.md 14.4),
    # unless --shared-build says otherwise. 14.2 froze only the build tree and
    # the kernel source; the runner, the rows, the tools and the Makefile
    # still came out of the live checkout, so a session could not fix
    # anything while its own soak ran. `_start_frozen` has frozen all of it
    # by the time this runs: ROOT is the snapshot, and $OS88_TREE /
    # $OS88_BUILD already name its build/ (os88build.at, tree_root), which
    # keeps every row on the frozen-run paths 14.2 proved out - os88test's
    # prebuild CONFIRMS the tree rather than running `make` in it, `plain()`
    # answers the tree, and `use_build` can tell the runner's default from a
    # row's choice. $OS88_BUILDNUM is the operator's commit count: a dirty
    # snapshot is one commit AHEAD of HEAD, and the images say HEAD's number.
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    info = {}
    # NOT handed to the rows: a row that imports this module (a unit gate of
    # it, say) must get ITS checkout's HOME, not the operator's.
    env.pop("OS88_SOAK_HOME", None)
    env.pop("OS88_SOAK_INFO", None)
    if IN_SNAPSHOT:
        try:
            info = json.loads(os.environ.get("OS88_SOAK_INFO") or "{}")
        except ValueError:
            info = {}
        print("os88soak: the run reads its snapshot %s - edit, commit, `make` "
              "or `make marty` in %s as you like while it runs"
              % (os.path.relpath(ROOT, HOME), HOME))
    else:
        print("%sos88soak: --shared-build: the run reads build/ and the live "
              "checkout, so a `make`, an edit or a commit while it runs will "
              "break rows%s" % (YELLOW, OFF))

    cmd = ["python3", os.path.join("tools", "os88test.py"), a.tier,
           "--marty-jobs", str(mj), "-j", str(hj),
           "--bochs-per-core", str(bpc)]
    if a.user_asked:
        cmd.append("--user-asked")
    for g in a.k:
        cmd += ["-k", g]
    for g in a.exclude:
        cmd += ["-x", g]
    for n in sorted(skip):
        cmd += ["-x", n]
    if a.strict:
        cmd.append("--strict")

    log = os.path.join(d, "run.log")
    meta = {"started": time.time(), "cmd": cmd, "cores": cores,
            "marty_jobs": mj, "host_jobs": hj, "tier": a.tier,
            "bochs_per_core": bpc,
            "resumed": len(skip), "root": ROOT, "home": HOME,
            # The denominator, fixed at the first start and carried through
            # every resume - see _selected().
            "total": len(_selected(a))}
    meta.update(info)                   # snapshot, commit, buildnum, costs
    with open(os.path.join(d, "meta.json"), "w") as f:
        json.dump(meta, f, indent=1)

    # setsid, so the run outlives the shell - and the container's idle
    # reclaim is the one thing it cannot outlive, which is what the journal
    # and --resume are for.
    #
    # THE RUN WRITES ITS OWN `finished`, through a shell wrapper, and that is
    # not tidiness: the documented way to hold a session open is a background
    # task that ends when the run does -
    #
    #     until [ -f build/soak/latest/finished ]; do sleep 30; done
    #
    # - and if the marker were only written by `status`, that loop would wait
    # for a poll that may never come. A waiter must be able to see the end
    # without anybody's help.
    inner = " ".join("'%s'" % c.replace("'", "'\\''") for c in cmd)
    # ...AND IT DROPS ITS BOOT CACHE (tools/os88bootcache.py) before the
    # marker: entries are swept only by the NEXT row that uses the cache, so
    # a finished run left its paused registries (~40 MB each) alive for as
    # long as nothing used that tree again - the first soak with the cache on
    # ended holding them. The row's exit code is kept across the drop.
    drop = "'%s' '%s' drop >/dev/null 2>&1" % (
        sys.executable.replace("'", "'\\''"),
        os.path.join(ROOT, "tools", "os88bootcache.py").replace("'", "'\\''"))
    wrapper = ("%s; rc=$?; %s; echo $rc > '%s'; touch '%s'"
               % (inner, drop, os.path.join(d, "exit"),
                  os.path.join(d, "finished")))
    # APPENDED, not truncated: a --resume reuses this directory, and the log
    # of the attempt that died is the only account of how it died.
    try:
        os.remove(os.path.join(d, "finished"))
    except OSError:
        pass
    with open(log, "ab") as out:
        p = subprocess.Popen(["sh", "-c", wrapper], cwd=ROOT, stdout=out,
                             stderr=subprocess.STDOUT, start_new_session=True,
                             env=env)
    meta["pid"] = p.pid
    with open(os.path.join(d, "meta.json"), "w") as f:
        json.dump(meta, f, indent=1)

    print()
    print("os88soak: started pid %d in %s" % (p.pid, os.path.relpath(d, HOME)))
    print()
    _protocol(d)
    return 0


def _protocol(d):
    rel = os.path.relpath(d, HOME)
    print("HOW TO CHECK ON IT - and the rule that keeps the run honest:")
    print()
    print("    python3 tools/os88soak.py status")
    print()
    print("  That reads a file.  It starts no emulator, takes no lock and")
    print("  spends no measurable CPU, so polling it CANNOT perturb the run.")
    if IN_SNAPSHOT:
        print("  The run executes inside its own snapshot, so editing,")
        print("  committing or running `make` / `make marty` in this checkout")
        print("  cannot reach it. What still competes is running emulator rows")
        print("  beside it: they share the cores the lane was sized to.")
    else:
        print("  What DOES perturb this --shared-build run is a `make`, an edit")
        print("  or a commit in this checkout: the rows read it live.")
    print()
    print("  IN A CONTAINER, HOLD A WAITING TASK FOR THE WHOLE RUN. This is")
    print("  the part that is not optional and not obvious. Observed on the")
    print("  pass-3 soak: an agent that finished its turn with only the")
    print("  background soak running had the soak DIE ABOUT FIVE MINUTES")
    print("  LATER; the same soak under an agent that was WAITING on it ran")
    print("  to the end. `setsid` is not enough - the run outlives the shell")
    print("  that started it and it cannot outlive the container.")
    print()
    print("    until [ -f %s/finished ]; do sleep 30; done" % rel)
    print()
    print("  Run THAT as your background task and do not end the turn until")
    print("  it returns. The run writes the marker itself, so the loop ends")
    print("  on its own when the soak does and nothing has to poll for it to")
    print("  work. A periodic check-in is NOT a substitute: between two of")
    print("  them the session is idle, which is the state that kills the run.")
    print("  Poll `status` as often as you like ON TOP of the held task -")
    print("  it reads a file and cannot perturb anything.")
    print()
    print("  If it dies anyway, nothing is lost but the rows in flight:")
    print()
    print("    python3 tools/os88soak.py start --resume")
    print()
    print("  Every row that reported is journalled in %s/done.txt, and"
          % rel)
    print("  --resume excludes them.  The floor of a soak is its builds=True")
    print("  lane - over an hour that no width helps - so a restart from zero")
    print("  is the expensive way to recover from an idle session.")


_ROW = None


def _parse(log):
    """Rows reported so far, from the runner's own output.

    Parsed rather than journalled by the runner, so that `os88test.py` stays
    the thing that runs rows and knows nothing about this file.  The format is
    its `report()`: a four-character verdict, the row name, then the seconds.
    """
    import re
    global _ROW
    if _ROW is None:
        _ROW = re.compile(r"^\s*(ok|FAIL|SKIP)\s+(\S+)\s+(?:([\d.]+)s)?")
    out = []
    if not os.path.exists(log):
        return out
    for line in open(log, errors="replace"):
        line = line.replace("\033[32m", "").replace("\033[31m", "")
        line = line.replace("\033[33m", "").replace("\033[0m", "")
        line = line.replace("\033[2m", "")
        m = _ROW.match(line)
        if m:
            out.append((m.group(1), m.group(2), float(m.group(3) or 0)))
    return out


def status(a):
    d = _run_dir()
    if not d:
        print("os88soak: no run recorded under build/soak/")
        return 1
    try:
        meta = json.load(open(os.path.join(d, "meta.json")))
    except (OSError, ValueError):
        print("os88soak: %s has no readable meta.json" % d)
        return 1

    log = os.path.join(d, "run.log")
    # DEDUPED BY ROW NAME. The log is appended across --resume attempts, so a
    # row reported by two of them is in it twice; the journal is the set of
    # rows that have an answer, and that is what a count should be over.
    done = _done_rows(d)
    seen, first = [], set()
    with open(_journal_path(d), "a") as j:
        for verdict, name, secs in _parse(log):
            if name in first:
                continue
            first.add(name)
            seen.append((verdict, name, secs))
            if name not in done:
                j.write("%s %s %.1f\n" % (verdict, name, secs))
                done[name] = verdict

    alive = False
    pid = meta.get("pid")
    if pid:
        try:
            os.kill(pid, 0)
            alive = True
        except OSError as e:
            alive = e.errno == errno.EPERM

    # The denominator: what the run was asked for, not what it has done.
    # THE LAST header, not the first, plus whatever a --resume carried in.
    # A resumed attempt excludes the rows already answered, so its own header
    # is the REMAINDER - and reading the first header on a run that has been
    # resumed twice gives a total for an attempt that no longer describes it.
    total = meta.get("total")
    if total is None:                      # a run started before `total` was
        for line in open(log, errors="replace"):   # recorded; fall back to
            if line.startswith("os88test:") and " rows," in line:  # the log
                try:
                    total = int(line.split(" tier - ")[1].split(" rows")[0])
                except (IndexError, ValueError):
                    pass
    ok = [n for v, n, _ in seen if v == "ok"]
    bad = [n for v, n, _ in seen if v == "FAIL"]
    skp = [n for v, n, _ in seen if v == "SKIP"]
    el = time.time() - meta["started"]

    print("os88soak: %s  %s  (%s, lane %d, Bochs %d a core)"
          % (os.path.basename(d),
             "%sRUNNING%s" % (GREEN, OFF) if alive else "%sfinished%s" % (DIM, OFF),
             meta.get("tier", "soak"), meta.get("marty_jobs", 1),
             meta.get("bochs_per_core", 1)))
    print("  elapsed  %s" % _hms(el))
    if meta.get("snapshot"):
        print("  snapshot %s at %s%s" % (
            os.path.relpath(meta["snapshot"], HOME),
            (meta.get("commit") or "?")[:10],
            (" (HEAD %s + %d uncommitted path(s))"
             % ((meta.get("head") or "?")[:10], meta["dirty"]))
            if meta.get("dirty") else ""))
    print("  reported %d%s   ok %d   FAIL %d   SKIP %d"
          % (len(seen), "/%d" % total if total else "", len(ok), len(bad), len(skp)))
    if total and len(seen) and alive:
        rate = el / len(seen)
        print("  eta      ~%s at the rate so far" % _hms(rate * (total - len(seen))))
    if bad:
        print("  %sfailed:%s %s" % (RED, OFF, " ".join(bad)))
    if skp and a.verbose:
        print("  %sskipped:%s %s" % (YELLOW, OFF, " ".join(skp)))

    # WHAT IS RUNNING NOW.  Read off the emulator registry rather than the
    # log, because the log only speaks when a row FINISHES - which is exactly
    # the information a check-in on a stuck run has not got.
    if alive:
        try:
            import os88marty
            live = [x for x in os88marty.instances() if x["alive"]]
            if live:
                now = time.time()
                print("  in flight %d emulator(s): %s"
                      % (len(live), "  ".join(
                          "%s %s" % (x.get("label") or "?",
                                     _hms(now - x.get("started", now)))
                          for x in sorted(live, key=lambda y: y.get("started", 0)))))
        except Exception:                        # noqa: BLE001
            pass
    if not alive and not os.path.exists(os.path.join(d, "finished")):
        open(os.path.join(d, "finished"), "w").close()
    if not alive:
        print()
        print("  tail:")
        lines = open(log, errors="replace").read().rstrip().splitlines()
        for line in lines[-4:]:
            print("    " + line)
    return 0


def _hms(s):
    s = int(s)
    return "%d:%02d:%02d" % (s // 3600, (s % 3600) // 60, s % 60) if s >= 3600 \
        else "%d:%02d" % (s // 60, s % 60)


def stop(a):
    d = _run_dir()
    if not d:
        print("os88soak: no run recorded")
        return 1
    meta = json.load(open(os.path.join(d, "meta.json")))
    pid = meta.get("pid")
    if not pid:
        print("os88soak: that run has no pid")
        return 1
    try:
        # The process GROUP: start_new_session put the runner and every row it
        # spawned in one, so this reaches the rows too.
        os.killpg(os.getpgid(pid), signal.SIGTERM)
        print("os88soak: SIGTERM to process group %d" % pid)
    except OSError as e:
        print("os88soak: could not signal %d: %s" % (pid, e))
        return 1

    # ...AND THEN REAP. Nothing in this tree installs a SIGTERM handler, so a
    # signalled row dies without running atexit and never closes its emulator
    # itself. What saves it is the process GROUP: `start_new_session` put the
    # emulator in it too, so the signal above usually takes the guest as well
    # and what is left is a stale RECORD - measured on a stopped tmowner: "0
    # orphaned emulator(s), 1 stale record(s)". Usually is not always, and a
    # row that spawns differently, or an emulator mid-start, leaves the
    # process.
    #
    # Either way `reap` is the right tool and it is safe unconditionally: it
    # kills ORPHANS and only orphans - an instance whose owner is gone - so it
    # cannot reach another session's live work. That is what makes this worth
    # doing here rather than printing advice about it
    # (is the same leak from the QEMU side,
    # where the bill landed on an unrelated row five hours later).
    time.sleep(2.0)                      # let the rows go before judging them
    try:
        import os88marty
        killed, removed = os88marty.reap()
        print("os88soak: reaped %s orphaned emulator(s), %s stale record(s)"
              % (killed, removed))
    except Exception as e:               # noqa: BLE001 - never fail the stop
        print("os88soak: could not reap (%s) - `python3 tools/os88marty.py "
              "reap` clears anything left" % e)
    return 0


def check(a):
    # WITH -k, ABOUT THOSE ROWS; without, about the whole box. One
    # requirements() pass either way - this used to take two (preflight's
    # and the listing's), and the kernel map twice.
    rows = _selected_rows(a) if (a.k or a.exclude) else None
    req = requirements(rows)
    cores = _cores()
    mj, hj = widths(cores, a.marty_jobs, a.j)
    print("os88soak: %d core(s) -> emulator lane %d (Bochs rows %d a core), "
          "host lane %d" % (cores, mj, _bpc(a), hj))
    print()
    if rows is not None:
        print("os88soak: scoped to %d selected row(s) - entries no selected "
              "row needs or wants are not probed" % len(rows))
    for name, ok, why, fix in req:
        print("%s %-14s %s" % ("%s ok %s" % (GREEN, OFF) if ok
                               else "%sMISS%s" % (RED, OFF), name,
                               why if not ok else ""))
        if not ok:
            print("       %-14s %sfix:%s %s" % ("", DIM, OFF, fix))
    ok, msg = _kernel_matches()
    print("%s %-14s %s" % ("%s ok %s" % (GREEN, OFF) if ok
                           else "%sMISS%s" % (RED, OFF), "kernel map",
                           "" if ok else msg))
    blocking = not ok or any(not k for n, k, _w, _f in req
                             if n in ("nasm", "shipped images"))
    for w in _stale_emulators():
        print("%sWARN%s %s" % (YELLOW, OFF, w))
    if rows is None:
        miss = [t for art, t in PREWARM
                if not os.path.exists(os.path.join(ROOT, art))]
    else:
        miss = [art for art in _declared(a)
                if not os.path.exists(os.path.join(ROOT, art))]
    if miss:
        print("%sWARN%s %d on-demand artefact(s) absent; `start` builds them: "
              "make %s" % (YELLOW, OFF, len(miss), " ".join(miss)))
    skips = would_skip(rows)
    if skips:
        print()
        n = sum(len(v) for v in skips.values())
        print("%d row(s) would SKIP - and a skip is the box declining to "
              "answer, not a pass:" % n)
        for miss, names in sorted(skips.items()):
            print("  %-12s %d: %s" % (miss, len(names), " ".join(names)))
    else:
        print()
        print("%sNo %srow would skip on this box.%s"
              % (GREEN, "selected " if rows is not None else "", OFF))
    return 0 if not blocking else 1


def main():
    ap = argparse.ArgumentParser(
        description="Run the os8088 soak in parallel, detached and resumable.",
        epilog="Rows live in tests/suite.py; os88test.py runs them.")
    ap.add_argument("verb", nargs="?", default="status",
                    choices=["check", "start", "status", "stop"])
    ap.add_argument("--tier", default="soak", choices=["fast", "full", "soak"])
    ap.add_argument("-k", metavar="GLOB", action="append", default=[],
                    help="only rows matching (passed through)")
    ap.add_argument("-x", "--exclude", metavar="GLOB", action="append",
                    default=[], help="drop rows matching (passed through)")
    ap.add_argument("--marty-jobs", type=int, default=None, dest="marty_jobs",
                    help="emulator lane width (default: one per core, "
                         "see widths())")
    ap.add_argument("--bochs-per-core", type=int, default=None, dest="bpc",
                    help="Bochs-only rows per emulator-lane core (default: "
                         "$OS88_BOCHS_PER_CORE, else os88test.BOCHS_PER_CORE; "
                         "1 is the old one-row-a-lane). See _bpc()")
    ap.add_argument("-j", type=int, default=None, help="host-side lane width")
    ap.add_argument("--resume", action="store_true",
                    help="continue the last run, excluding rows it reported")
    ap.add_argument("--anyway", action="store_true",
                    help="start even though rows will skip")
    ap.add_argument("--no-prewarm", action="store_true", dest="no_prewarm",
                    help="do not build the on-demand artefacts first. They "
                         "are what four rows SKIP without and what makes "
                         "`build/muptest.img` exist before the row that reads "
                         "it rather than after")
    ap.add_argument("--shared-build", action="store_true",
                    dest="shared_build",
                    help="run in the live checkout against build/ instead of "
                         "a snapshot of the run's own - faster to start, and "
                         "an edit, commit or `make` while it runs breaks rows "
                         "(docs/plans/SOAK-PARALLEL.md 14.4)")
    ap.add_argument("--resnapshot", action="store_true",
                    help="with --resume: resume the journal onto a FRESH "
                         "snapshot when the run's own is gone (14.4)")
    ap.add_argument("--user-asked", action="store_true", dest="user_asked",
                    help="the OWNER asked, in as many words, for the WHOLE "
                         "soak tier. Required by `start` with no -k - see "
                         "_whole_tier_refusal(). It is a claim about the "
                         "conversation, not a judgement about the change.")
    ap.add_argument("--strict", action="store_true",
                    help="a missing capability is a FAILURE, not a skip")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    # `os88soak.py status | head` is the normal way to read this, and Python's
    # default SIGPIPE handling turns the closed pipe into a traceback on the
    # way out - which looks exactly like the tool failing rather than `head`
    # having seen enough.
    try:
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    except (AttributeError, ValueError):         # not POSIX, or not main thread
        pass
    return {"check": check, "start": start, "status": status, "stop": stop}[a.verb](a)


if __name__ == "__main__":
    sys.exit(main())
