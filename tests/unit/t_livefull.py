#!/usr/bin/env python3
"""t_livefull: EVERYTHING THIS PROJECT BUILDS IS ON THE LIVE MEDIA (SPEC.md 80.6).

    python3 tests/unit/t_livefull.py

The live USB image and the live CD are the one artefact whose premise is
COMPLETENESS. Every floppy in this tree is a curation - 354 clusters is the
geometry that runs out first and this project keeps making applications, so
each disk is a decision about what comes off. The live volume is 16,324
clusters of 2,048 bytes, it is on demand, and it is what a release page offers
to somebody who wants the machine rather than a floppy. A program missing from
it is missing from the release.

THAT PREMISE HAD NOTHING HOLDING IT and it had already failed four ways:

  THEWIRE.O88   absent, and not by a decision. It is a SYSAPPS package that
                the desktop zone launches BY NAME out of the BOOT volume's
                SYSTEM/ (SPEC.md 26.7), so an apps FLOPPY rightly leaves it
                off - and the live media took the floppy's answer although it
                IS the boot volume. Every live image ever cut booted to a
                desktop whose Wire zone opened nothing.
  three packages RECORDER, HELLO and SCRIBE are each built by `all` and
                carried by no floppy, every one of them on a cluster argument
                that is false at 32MB. It was four: PACMAN was on that list
                too, which is how it went on shipping here throughout the
                period it was called "off the disks", and it is RETIRED now
                (SPEC.md 89.12) - reaching EXEMPT_DIRS through
                apps/RETIRED.txt rather than through a second copy of the
                list.
  the stories   FROTZ.O88 rode APPS/ with nothing to play, because the library
                is fetched rather than committed - on a target that already
                acquires two other fetches.
  both fills    the RunCPM master disk and the CP/M software collection were
                priced in 1.44MB-floppy clusters, so the volume carried 62 of
                77 master-disk files with a LEFT-OFF.TXT naming the other
                fifteen, and no CP/M software at all.
  wallpapers    (found later, 2026-12-01) SYSTEM/WALLPAPR/ was empty: the six
                built-in designs are system-disk DATA, so no package list
                carried them and the Wallpaper gallery offered None alone.

None of the four was caught by anything, because nothing in the tree had ever
read that image. Each half below catches a different one of them, and the
halves are not interchangeable:

  PART A  reads the payload list the BUILD wrote down (build/livepayload.txt,
          which `all` emits from $(LIVEARGS) itself) and needs no image. It is
          what fails when somebody adds apps/newthing/ and does not put it on
          the live media - the case the owner asked for - so it runs in the
          FAST tier on every build, where the image does not exist. It reads an
          ARTEFACT rather than shelling out to make, and that is not a
          convenience: with a knob in the environment $(VIDSTAMP)'s rule
          deletes build/kernel.bin, so a row that ran make would rewrite build/
          under whatever is running beside it (tests/unit/t_registry refuses
          one that does, which is how this was caught).
  PART B  walks build/os8088-usb.img itself, and runs only when `make usb` has
          built one FROM THE CURRENT LIST. A list can name a file that never
          lands (a folder the recipe forgot, a --select that truncated); the
          variable is right and the image is wrong, which is PART A's blind
          spot exactly. The recipe records the list it built from beside the
          image (build/os8088-usb.img.payload); an image whose record is
          missing or differs from build/livepayload.txt is STALE, and is
          skipped with a note to run `make usb` rather than failed - its
          verdict would be about when it was built, not about the recipe. A
          plain `make` rebuilds an existing image before this row runs, so
          the skip is for the roads that do not: os88test.py run direct, a
          knob tree, an image copied in.

THE EXEMPTIONS ARE A LIST WITH A REASON EACH, and that is the shape on
purpose: `filter-out` of a name is how this tree already says "this one is
deliberate" (see $(CORE_SYSONLY) in the Makefile). A package leaves the live
media by being written down here, which cannot be done by accident, and the
rule is not weakened for anything else.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import check, done                                    # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
USBIMG = os.path.join(ROOT, "build", "os8088-usb.img")
PAYLOAD = os.path.join(ROOT, "build", "livepayload.txt")
USBLIST = USBIMG + ".payload"           # the list the image was built from

# apps/ directories that are NOT a shipping package, each with the reason it
# is not one. Anything else under apps/ must reach the live media.
# apps/cc is the only LOCAL exemption, because it is not a package at all.
# Everything else that does not ship is named in apps/RETIRED.txt and read
# from there (SPEC.md 20.16) - this list used to repeat that file's three
# `instrument` rows, which is a constant written in two places with no linker
# to notice (t_mirror's argument). The two gates are opposites and must agree:
# this one says the live volume carries EVERYTHING, t_retired.py says it
# carries no retired package, and a name in the registry is what makes both
# true at once.
LOCAL_EXEMPT = {
    "cc": "the C SDK (SPEC.md 73) - crt0, the thunks and ccsmoke, which is a "
          "gate rather than a program; the packages built WITH it are "
          "cword/, paccman/, runcpm/, c64/, apple2/, weave/ and loom/, and "
          "every one of those is checked below",
    "m6502": "the fast 6502 core's GENERATOR (APPLE2-SPEC 4.6) - a host tool "
             "whose output is a part of APPLE2.O88, which is checked below "
             "as apple2/",
    "snddiag": "the sound DEBUG disk's program (SPEC.md 127): it reads a "
               "record only the -DSNDDIAG SOUND.DRV keeps, so it ships on "
               "the debug disks with that driver and nowhere else - beside "
               "the live media's shipped SOUND.DRV it could only say it has "
               "nothing to show",
    "inputchk": "the input DEBUG disk's program (SPEC.md 127.5, 139): it "
                "decodes the kernel's 'MO' block only on the kern_big it was "
                "built against and ships on the debug-input disks alone for "
                "now; putting it on a system disk (SYSTOOLS) is the change "
                "that lifts this",
}


def _registry():
    """{package: reason} from apps/RETIRED.txt (SPEC.md 20.16)."""
    out = {}
    path = os.path.join(ROOT, "apps", "RETIRED.txt")
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8").read().splitlines():
        parts = line.split("#", 1)
        f = parts[0].split()
        if len(f) == 2:
            out[f[1]] = "%s: %s" % (f[0], parts[1].strip() if len(parts) > 1
                                    else "no reason given")
    return out


EXEMPT_DIRS = dict(LOCAL_EXEMPT)
EXEMPT_DIRS.update(_registry())

# apps/<dir> -> the 8.3 name its package lands under. The rule is mechanical -
# uppercase, first eight characters - and `solitaire` is the only directory in
# the tree that the truncation actually moves. Spelt as a function rather than
# a table so a ninth-character name cannot be added without it holding. The
# one table is for a package whose FILE is not its folder's name: a row here
# needs the Makefile rule that says so, or the gate would be checking a name
# nothing builds.
PKG_FILE = {
    "volt": "VOLTCGA.O88",           # §145, the color CGA edition
    "wirefleet": "WIREFLET.O88",  # SPEC.md 114: explicit eight-character stem
    "pixelstein": "PXSTEIN.O88",   # SPEC.md 97.9: $(BUILD)/pxstein.o88 out of
                                   # apps/pixelstein/ - the folder carries the
                                   # game's name, the file its 8.3 one
    "drmario": "DRMARCO.O88",      # SPEC.md 100: $(BUILD)/drmarco.o88 out of
                                   # apps/drmario/ - the package was renamed
                                   # and the source folder kept its name
    "wirearena": "WIRERENA.O88",   # $(BUILD)/wirerena.o88 out of apps/wirearena/
                                   # (the Makefile's WA_SHIP; docs/plans/
                                   # MULTIPLAYER-FPS-PLAN.md 17.2)
    "byteopoly": "BYTEOPLY.O88",   # SPEC.md 131: $(BUILD)/byteoply.o88 out of
                                   # apps/byteopoly/ - the 8.3 stem the brief named
}


def pkg_name(d):
    return PKG_FILE.get(d) or d[:8].upper() + ".O88"


def files(args):
    """The FILE arguments of an os88disk.py list: an option and the value
    after it are not files (`--folder SYSTEM/APPDATA` rides $(APPSARGS))."""
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a.startswith("--"):
            skip = True
        else:
            out.append(a)
    return out


def dest(arg):
    """Where os88disk.py puts one `[FOLDER:]path` argument on the volume, as
    the image walk spells it: `MEDIA/MIDI/BATTLE1.MID`."""
    folder, _, path = arg.rpartition(":")
    name = os.path.basename(path).upper()
    return (folder.upper() + "/" + name) if folder else name


_PAYLOAD = None


def mk(var):
    """One payload variable, as the BUILD wrote it into
    build/livepayload.txt - `KEY value`, one entry a line.

    NOT `make print-VAR`, although that target exists and is what a person
    types. A gate may not shell out to make: with any knob in the environment
    $(VIDSTAMP)'s rule DELETES build/kernel.bin and every boot sector, so a
    row that ran make would rewrite build/ under whatever is running beside
    it. tests/unit/t_registry refuses such a row by name. Reading the artefact
    the build already emitted is the same answer with none of that."""
    global _PAYLOAD
    if _PAYLOAD is None:
        _PAYLOAD = {}
        if os.path.exists(PAYLOAD):
            with open(PAYLOAD) as fh:
                for line in fh:
                    parts = line.split()
                    if len(parts) == 2:
                        _PAYLOAD.setdefault(parts[0], []).append(parts[1])
    return _PAYLOAD.get(var)


# --- the live image, walked from the FAT16 format ---------------------------
# Deliberately not os88disk's own reader, for tests/unit/t_image.py's reason:
# a check that reads the image through the code that wrote it agrees with
# itself whatever either of them does.
class Hdd:
    def __init__(self, blob):
        self.blob = blob
        base = struct.unpack_from("<I", blob, 446 + 8)[0] * 512
        self.base = base
        (self.byts, self.spc, rsvd, nfat, self.rootent, tot16, _,
         fatsz) = struct.unpack_from("<HBHBHHBH", blob, base + 11)
        tot32 = struct.unpack_from("<I", blob, base + 32)[0]
        self.tot = tot16 or tot32
        self.fat0 = base + rsvd * self.byts
        self.rootlba = rsvd + nfat * fatsz
        self.rootsecs = (self.rootent * 32 + self.byts - 1) // self.byts
        self.data0 = self.rootlba + self.rootsecs
        self.nclus = (self.tot - self.data0) // self.spc

    def fat(self, n):
        return struct.unpack_from("<H", self.blob, self.fat0 + n * 2)[0]

    def chain(self, c):
        out = []
        while 2 <= c < 0xFFF0 and len(out) <= self.nclus + 2:
            out.append(c)
            c = self.fat(c)
        return out

    def walk(self, lba=None, secs=None, path=""):
        """(full path, size) for every file, folders as 'PATH/'."""
        if lba is None:
            lba, secs = self.rootlba, self.rootsecs
        off = self.base + lba * self.byts
        for i in range(secs * self.byts // 32):
            e = self.blob[off + i * 32: off + i * 32 + 32]
            if not e or e[0] == 0x00:
                break
            if e[0] == 0xE5 or (e[11] & 0x0F) == 0x0F or (e[11] & 0x08):
                continue
            nm = e[0:11].decode("ascii", "replace")
            stem, ext = nm[:8].strip(), nm[8:].strip()
            name = stem + ("." + ext if ext else "")
            clus = struct.unpack_from("<H", e, 26)[0]
            size = struct.unpack_from("<I", e, 28)[0]
            if e[11] & 0x10:
                if e[0:1] == b".":
                    continue
                yield (path + name + "/", 0)
                for c in self.chain(clus):
                    for row in self.walk(self.data0 + (c - 2) * self.spc,
                                         self.spc, path + stem + "/"):
                        yield row
            else:
                yield (path + name, size)


def main():
    # ==================================================================
    # PART A - the PAYLOAD LISTS, asked of make. No image needed, so this
    # is the half that runs on every build.
    # ==================================================================
    check(os.path.exists(PAYLOAD),
          "no %s - the build did not write the live payload manifest, so "
          "PART A has nothing to check. It is in `all` and costs a printf; "
          "run `make` (SPEC.md 80.6)" % os.path.relpath(PAYLOAD, ROOT))
    live = mk("LIVEARGS")
    check(live,
          "build/livepayload.txt names no LIVEARGS - the live payload list is "
          "gone or renamed, and every check below is vacuous")
    if not live:
        return done("livefull")

    # Every argument is [FOLDER:]path; what is checked is the BASENAME, which
    # is the 8.3 name os88disk.py derives and therefore the name on the image.
    named = {os.path.basename(a.split(":")[-1]).upper() for a in live}

    appdirs = sorted(d for d in os.listdir(os.path.join(ROOT, "apps"))
                     if os.path.isdir(os.path.join(ROOT, "apps", d)))
    check(len(appdirs) > 30,
          "only %d directories under apps/ - that is not this tree, and a "
          "gate that found none would pass" % len(appdirs))

    for d in appdirs:
        if d in EXEMPT_DIRS:
            continue
        if d == "parlor":     # §153 has six packages in this directory
            for game in ("LEXIBAY", "CHECKERS", "STARHOP", "REEFLINE", "HANGMAN", "MAHJONG"):
                check(game+".O88" in named, "live media missing "+game+".O88")
            continue
        check(pkg_name(d) in named,
              "apps/%s/ builds a package and the live media does not carry "
              "it: %s is in no list that reaches $(LIVEARGS). Put it on the "
              "everything disk ($(ALLAPPSARGS)) or, if it is deliberately "
              "not a shipping program, add it to EXEMPT_DIRS in %s with the "
              "reason - SPEC.md 80.6 says the live volume is the one image "
              "whose premise is completeness"
              % (d, pkg_name(d), os.path.relpath(__file__, ROOT)))

    # ...and the guard on the guard, which is $(CORE_SYSONLY)'s arrangement:
    # an exemption for a directory that is not there any more excuses nothing
    # and is how an exception list rots.
    for d in EXEMPT_DIRS:
        check(d in appdirs,
              "EXEMPT_DIRS names apps/%s/, which does not exist - an "
              "exemption for a deleted package is a line that reads like a "
              "decision and holds nothing" % d)

    # THE WIRE by name, because its absence was a BUG and not a missing list
    # entry: $(ALLAPPSARGS) carries $(APPSYS) (the Task Manager alone, which
    # is right for a floppy) and the live volume IS the boot volume.
    check("THEWIRE.O88" in named,
          "THEWIRE.O88 is not in $(LIVEARGS). The live media is ONE VOLUME - "
          "it is the boot volume - and the desktop zone launches the Wire by "
          "name out of the boot volume's SYSTEM/ (SPEC.md 26.7), so without "
          "it the machine boots to a desktop whose Wire zone opens nothing. "
          "$(LIVESYSARGS) is what carries it")

    # The three that ride no floppy at all (SPEC.md 19.10.1). Named here rather
    # than derived because the apps/ sweep above already covers them by
    # folder - this says so a second time in the words a reader would search
    # for, and fails with the sentence that explains the cluster argument.
    #
    # IT WAS FOUR. PACMAN.O88 was on this list, and being on it is what kept
    # the package shipping on the live volume for the whole period it was
    # described as "off the disks" - a cluster argument, correctly answered
    # at 32MB, about a program that turned out not to be wanted at all. It is
    # RETIRED now (SPEC.md 89.12) and reaches EXEMPT_DIRS through
    # apps/RETIRED.txt, so this gate and t_retired.py cannot disagree about
    # it. That is the distinction the registry exists to make: "off a floppy
    # for want of room" and "not a shipping program" look identical here and
    # are not the same fact.
    for name, why in (
            ("RECORDER.O88", "SPEC.md 35.1 - off the apps disks, built by "
                             "`all`"),
            ("HELLO.O88", "SPEC.md 27.0 - the SDK's worked example, off "
                          "every floppy"),
            ("SCRIBE.O88", "SPEC.md 95 - off the apps disk because two word "
                           "processors are 49KB of one floppy")):
        check(name in named,
              "%s is on no floppy in this tree (%s) and is now not on the "
              "live media either, so it ships nowhere. Every one of those "
              "exclusions is a 354-cluster argument and the live volume has "
              "~26MB free" % (name, why))

    # SCRIBE's folder carries its own RTF welcome document beside the
    # package, which is the one file of the format Scribe saves by default
    # (SPEC.md 95.4). It used to carry SCRIBE.OVL too, resolved in the
    # launching instance's directory; that module is part 1 of SCRIBE.O88
    # now (SPEC.md 95.8.8), so there is no second program file to lose.
    for name in ("SCWELCOM.RTF",):
        check(name in named,
              "SCRIBE.O88 is on the live media and %s is not - the folder "
              "lost the document that shows off Scribe's own format" % name)
    check("SCRIBE.OVL" not in named,
          "SCRIBE.OVL is on the live media again. It is part 1 of SCRIBE.O88 "
          "(SPEC.md 95.8.8), so a loose copy is a sidecar nothing reads")

    # The documents MEDIA/ is the default File Open location for (SPEC.md
    # 38.10). $(MEDIA_EXTRA) is derived in the Makefile from the category
    # disks' own list, so this checks that the derivation still yields
    # something and that it reached the live payload.
    extra = mk("MEDIA_EXTRA")
    check(extra,
          "$(MEDIA_EXTRA) is empty in build/livepayload.txt - Sheet, Chart, ArtfulType and Paint ship "
          "on the live media with nothing in the folder their Open dialog "
          "starts on")
    for path in extra or []:
        check(os.path.basename(path).upper() in named,
              "%s is in $(MEDIA_EXTRA) and not in $(LIVEARGS)"
              % os.path.basename(path))

    # EVERYTHING THE 1.44MB APPS DISK SHIPS, IN THE FOLDER IT SHIPS IN. The
    # sweep above is per PACKAGE, so a data file could leave without anything
    # noticing - and MIDIRack's ten songs had: the player and its sound bank
    # rode the live volume with MEDIA/MIDI/ absent, so it opened on an empty
    # playlist on the live USB, the live CD and the browser demo alike. The
    # FOLDER is part of the check because it is part of the contract:
    # mrl_autoload looks in \MEDIA\MIDI\ (SPEC.md 105.3.1), and a song
    # anywhere else is a song it does not find.
    apps = mk("APPSARGS")
    check(apps,
          "build/livepayload.txt names no APPSARGS - the apps disk's payload "
          "is gone or renamed, so the live media is held to nothing")
    livedest = {dest(a) for a in files(live)}
    for a in files(apps or []):
        check(dest(a) in livedest,
              "the 1.44MB apps disk ships %s and $(LIVEARGS) does not put it "
              "there. The live volume carries everything (SPEC.md 80.6); a "
              "file the everything-floppy cannot afford belongs on "
              "$(LIVEPKGARGS)" % dest(a))

    # THE BUILT-IN WALLPAPERS, AT THE SYSTEM DISK'S OWN PATH (SPEC.md 136.3,
    # 80.6). They are system-disk DATA, so neither the apps-disk check above
    # nor the package sweep sees them, and the live volume carried WALL.DRV
    # and WALLIMP.O88 with an empty SYSTEM/WALLPAPR/: the Wallpaper page's
    # gallery offered None alone. The list is the floppies' own
    # $(SYSWALLARGS), written into the manifest beside the rest.
    walls = mk("SYSWALLARGS")
    check(walls,
          "build/livepayload.txt names no SYSWALLARGS - the system disks' "
          "built-in wallpapers (SPEC.md 136.3) are gone or renamed, so the "
          "live media is held to none of them")
    for a in files(walls or []):
        check(dest(a) in livedest,
              "the system disks ship the built-in wallpaper %s and "
              "$(LIVEARGS) does not put it there - the Control Panel's "
              "Wallpaper gallery reads SYSTEM/WALLPAPR/ on the BOOT volume "
              "(SPEC.md 136.7, 136.8), and the live volume is the boot volume"
              % dest(a))

    # ==================================================================
    # PART B - the IMAGE. Only when one has been built: `make usb` needs
    # the C toolchain and three fetches, so a plain clone has none.
    # ==================================================================
    if not os.path.exists(USBIMG):
        print("t_livefull: no %s - PART B skipped (`make usb`)"
              % os.path.relpath(USBIMG, ROOT))
        return done("livefull")

    def _read(path):
        try:
            with open(path, "rb") as fh:
                return fh.read()
        except OSError:
            return None
    built = _read(USBLIST)
    if built is None or built != _read(PAYLOAD):
        print("t_livefull: %s is STALE - %s - PART B skipped. Run `make usb` "
              "(a plain `make` does it for you)"
              % (os.path.relpath(USBIMG, ROOT),
                 "it has no record of the payload list it was built from"
                 if built is None else
                 "it was built from a different payload list than $(LIVEARGS)"
                 " computes now"))
        return done("livefull")

    with open(USBIMG, "rb") as fh:
        vol = Hdd(fh.read())
    rows = list(vol.walk())
    onimg = {p.upper() for p, _ in rows}
    bybase = {os.path.basename(p.rstrip("/")).upper() for p, _ in rows}

    check(len(rows) > 300,
          "the live image holds %d entries - it was 154 before SPEC.md 80.6 "
          "and is ~420 after; a number near the first means the payload "
          "silently shrank back" % len(rows))

    # ...and the apps disk's files landed where the apps disk puts them
    for a in files(apps or []):
        check(dest(a) in onimg,
              "the 1.44MB apps disk ships %s and build/os8088-usb.img does "
              "not have it there" % dest(a))

    # ...and the built-in wallpapers landed in SYSTEM/WALLPAPR/
    for a in files(walls or []):
        check(dest(a) in onimg,
              "the system disks ship %s and build/os8088-usb.img does not "
              "have it there" % dest(a))

    # every name the list promised actually landed
    for name in sorted(named):
        check(name in bybase,
              "$(LIVEARGS) names %s and build/os8088-usb.img does not carry "
              "it - the list is right and the image is wrong, which is the "
              "case PART A cannot see" % name)

    # THE FETCHED PAYLOADS, each against its own manifest rather than against
    # a count. These are the three that a floppy-priced --select truncates,
    # and a truncation reads exactly like a working disk.
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    try:
        import getstories                                          # noqa: E402
    except Exception as exc:                                       # pragma: no cover
        getstories = None
        check(False, "cannot import tools/getstories.py: %s" % exc)
    if getstories:
        for st in getstories.MANIFEST:
            check(("STORIES/%s/%s" % (st.folder, st.name)).upper() in onimg,
                  "%s/%s is in getstories' MANIFEST and not on the live "
                  "media. The whole library is 2,519KB - more than any floppy "
                  "holds, which is why the Makefile cuts it per geometry - "
                  "and this volume has ~26MB free, where a cut is a decision "
                  "nobody took" % (st.folder, st.name))

    try:
        import getcpmsw                                            # noqa: E402
    except Exception as exc:                                       # pragma: no cover
        getcpmsw = None
        check(False, "cannot import tools/getcpmsw.py: %s" % exc)
    if getcpmsw:
        for area, disk, what, _, _ in getcpmsw.AREAS:
            pre = ("RUNCPM/" + disk + "/").upper()
            check(any(p.upper().startswith(pre) and not p.endswith("/")
                      for p, _ in rows),
                  "the CP/M software collection's %s area (%s) lands in "
                  "RUNCPM/%s and the live media has nothing there. "
                  "getcpmsw.py's \"hdd\" policy carries every area - a "
                  "floppy's policy does not, and this volume is not a floppy"
                  % (area, what, disk))

    # ...and RunCPM's own master disk, WHOLE. The list the fetch wrote is the
    # manifest; the image must hold all of it, because the only reason a file
    # is missing from a 32MB volume is a selection priced for a floppy.
    a0list = os.path.join(ROOT, "build", "runcpm-disk", "A0.list")
    if os.path.exists(a0list):
        with open(a0list) as fh:
            want = [ln.split()[0] for ln in fh if ln.split()]
        missing = [b for b in want
                   if ("RUNCPM/A/0/" + b).upper() not in onimg]
        check(not missing,
              "the live media carries %d of RunCPM's %d master-disk files - "
              "missing %s. --select \"hdd\" carries all of them; --select "
              "1440 does not, and that is what this image was built with "
              "until SPEC.md 80.6"
              % (len(want) - len(missing), len(want), ", ".join(missing[:6])))

    # A LEFT-OFF.TXT is honest on a floppy and a lie here: on 26MB free the
    # only files left off are the three above the 65,535-byte record limit.
    note = [p for p, _ in rows if p.upper().endswith("A/0/LEFT-OFF.TXT")]
    check(len(note) == 1,
          "RUNCPM/A/0/LEFT-OFF.TXT is not on the live media - it is what "
          "tells a CP/M session which master-disk files this volume cannot "
          "open, and three of them it genuinely cannot")

    # the volume still has room to be used, which is the point of a stick
    used = sum(1 for c in range(2, vol.nclus + 2) if vol.fat(c) != 0)
    freekb = (vol.nclus - used) * vol.spc * vol.byts // 1024
    check(freekb > 8192,
          "the live volume has %dKB free. It is a WRITABLE stick (SPEC.md "
          "80.3) and a user's own documents go on it; a payload that fills "
          "it is a payload to decide about, not to discover" % freekb)
    print("t_livefull: %d entries, %d of %d clusters, %dKB free"
          % (len(rows), used, vol.nclus, freekb))

    return done("livefull")


if __name__ == "__main__":
    sys.exit(main())
