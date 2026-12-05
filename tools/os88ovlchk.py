#!/usr/bin/env python3
"""Prove no call crosses a segment boundary inside the kernel as a NEAR call.

`.boot2` and `.cold` each have their own `vstart`, so a near call between one
of them and `.text` assembles
without complaint and emits a displacement computed between two different
address spaces.  Nothing catches that: not NASM, not the linker (there isn't
one), and not a boot on the one machine whose rung QEMU can emulate.  This
walks every `section` block in kernel/ and refuses any near control transfer
whose target label lives in a different address space: call, jmp (near and
short spellings included - `short` was once swallowed by the regex as if it
were the label, which silently exempted every `jmp short`), and the
conditional branches and loops.  Local labels (.foo) bind to their parent
and cannot cross, so they fall out of the label map untested, which is
correct.

It also knows the `OSAPI_*` cell macros, whose argument IS a call site: the
`call` lives in the macro body as `call %1`, so a plain scan of the source
sees `OSAPI_SLOT dskw_dfree` as no call at all.  Six of those pointed into
the file modules the day they went cold and not one would have been
reported.  A new cell macro that near-calls its argument belongs in CELL
below.

What it CANNOT see, by construction: an indirect transfer (`call bx`,
`jmp [table]`) and a code pointer stored in data.  Those stay a review rule:
a table of `.cold` pointers may live in `.text` only if cold code alone
dispatches through it.  There are four - ctrl.inc's page table, and
files.inc's `fm_jmp` plus the two `fm_ctx_*` descriptor sets, all three
reached only from `fm_docmd` / `fm_rclick`, which are themselves cold.  The
mirror of that rule is what a build cannot catch either: a table in `.text`
that `.text` DOES dispatch through must name the resident thunk and not the
`_x` body, which is how `fm_tpl` and `fm_menus` are written.

Run it from `make`; it is worth more than any amount of reading.
"""
import os, re, sys, glob

CALL = re.compile(r'\b(?:call|jmp|j[a-z]{1,3}|loop[a-z]{0,2})\s+'
                  r'(?:(?:near|short)\s+)?(?:(\w+):)?([A-Za-z_]\w*)\b')
# an API cell macro whose body near-calls its LAST argument
CELL = re.compile(r'^\s*(?:OSAPI_(?:SLOT|JSLOT|NSTUB|XSTUB|XCELL|JCELL)'
                  r'\s+(?:\w+\s*,\s*)?'
                  r'([A-Za-z_]\w*)\s*(?:,\s*\d+\s*)?'
                  # ...and THE DOOR's near kinds (SPEC.md 20.3.4): rd_tab's
                  # RS and RX words name a `.text` routine `call bp` reaches
                  r'|RD(?:ENT|PUB)\s+RDK_R[SX]\s*,\s*([A-Za-z_]\w*)\s*(?:,\s*\w+\s*)?(?:;.*)?)$')
# ...and the cells whose argument is a `.cold` BODY (SPEC.md 20.3.2): the rare
# cold shapes reach it through api_far as COLD_SEG:target, and OSAPI_FCELL
# far-calls it, so the target must live in `.cold` whatever section the table
# sits in. The hit is checked as if made FROM `.cold`, which reports a target
# left in `.text` - a far call into the cold segment at a resident offset.
CCELL = re.compile(r'^\s*(?:OSAPI_(?:NCELL|FCELL)\s+'
                   r'([A-Za-z_]\w*)\s*'
                   # ...and the door's far kinds: RCS, RCX and RN reach a
                   # `.cold` body through api_far as COLD_SEG:word
                   r'|RD(?:ENT|PUB)\s+RDK_R(?:CS|CX|N)\s*,\s*([A-Za-z_]\w*)\s*(?:,\s*\w+\s*)?(?:;.*)?)$')
# ...and the two-or-three-argument cells DEFINE their first argument, as `%1:`
# inside the macro body.  A `name:` scan cannot see that, so the 45 OSAPI_JSLOT
# targets were not merely untested above - they were not in the label map at
# all, which is how adding JSLOT alone would have bought nothing.
CELLDEF = re.compile(r'^\s*OSAPI_(?:NSTUB|XSTUB)\s+([A-Za-z_]\w*)\s*,')
MODS = ('.modc', '.modu', '.modf', '.modl', '.modh', '.modp', '.modd',
        '.modk', '.modx', '.modw', '.modj', '.modn', '.mods', '.modq',
        '.modv',    # CPWIDE.DRV, the wide Control Panel (SPEC.md 135)
        '.modg',    # WALL.DRV, the desktop wallpaper (SPEC.md 136)
        '.boot3m')  # module images (2.8).
# `.boot3m` is the keyboard mouse's pointer half (SPEC.md 2.8.8, 9.6.7), a
# module image with no FILE: it rides KERNEL.SYS's `.boot3` tail and is
# adopted from memory into a heap claim, then run with DS = KERNEL_SEG and
# CS = the claim - a module's contract, so every module-data rule below is
# its too (BOOT3-PLAN wave 5, verifier round 1: before this it was in FAR
# alone, and `mov al, [kbm_tab]` inside it - KERNEL_SEG's bytes at the
# table's offset - passed every check here).
# `.modw` is winmod.inc's WIN95.DRV (SPEC.md 76.14), kern_big's alone, and
# `.modj` deskmod.inc's DESK.DRV (SPEC.md 11.103.10), kern_big's alone too, and
# `.modn` stikmenu.inc's STIKMENU.DRV (SPEC.md 110.12), kern_big's alone.
# `.modp` is Cut/Copy/Paste and kern_small's ALONE (SPEC.md 22.3,
# docs/plans/completed/KERN-SMALL-MODULE-SPLIT.md 9.2): filecp.inc emits its bodies there on
# that build and into `.cold` on kern_big, which is the first conditional
# `section` in the tree. This scanner reads SOURCE and cannot evaluate the
# %ifdef, so it files those bodies as `.modp` on both - which is why filecp.inc
# now carries exactly ONE such switch and every call that leaves the image goes
# through its FCPX/FCPXJ macros. A near call inside the body is then
# `.modp -> .modp` and true on either build. `.modd` is fdlg.inc on the same
# terms (SPEC.md 38.0) and obeys the same three rules.
# `.modx` is extmod.inc's EXTD.DRV (SPEC.md 39.19.6), kern_big's alone, and
# the check below is the whole of what stops a resident caller near-calling a
# routine that moved into it: nasm assembles that call happily (both sections
# have vstart=0) and it runs into the wrong segment.
# `.modh` is hiber.inc's HIBER.DRV (SPEC.md 87) - a stub on kern_small - and
# was missing from this list when it shipped, so every label in it filed as
# `.text` and a near call from the module into the kernel passed in silence.
# **A section added here and nowhere else is a section NOTHING below checks**,
# which is how `.modl` shipped once with the near-call check blind to it - the
# clone module's every `call COLD_SEG:` was correct, and would not have been
# reported had one been near.
FAR = ('.boot2', '.blob', '.ovl', '.cold', '.mega', '.boot3') + MODS  # with a vstart
# `.boot3` is the third boot-only home (SPEC.md 2.9.15), vstart 0 at B3_SEG,
# and `.boot3m` the image after it (BOOT3-PLAN wave 5); rules B1-B9 below are
# their own, and the near-call check here is B4's first half.
# `.mega` is kern_mega's own segment (docs/plans/completed/KERN-MEGA-SEGMENTS-PLAN.md):
# protected-mode code under MEGA_SEL_CODE, vstart 0 like `.text`, so a near
# call between the two assembles and lands in the other one's bytes.
# `.blob` IS NOT A NASM SECTION. It is this scanner's name for the boot
# overlay's blob half - every `section .boot2` block OUTSIDE the loader and the
# splash (LOADER below). SPEC.md 2.9.14 put those bodies in `.boot2` with the
# loader: one segment, one section, one ceiling. The rules below still have to
# ask the overlay's questions of them (registered, called in time, through the
# right macro, never storing CS) and must NOT ask them of stage 2 and the
# splash, which kernel.asm's own SPLCALLs reach by design and which store CS
# into the pointer they publish. The near-call check treats the two as the
# one address space they are.
# `.ovl` is the boot overlay's OTHER half (SPEC.md 2.5.3): the bodies that are
# dead at the first mount rather than at spl_finish, landing on FAT_SEG off the
# kernel's own read.  It has a vstart of its own for `.boot2`'s reason and every
# rule below that names one names both.


# The files whose `.boot2` IS `.boot2`: stage 2 and the loading screen. Every
# other `.boot2` block is the overlay's blob half and walks as `.blob`.
LOADER = ('boot/boot2.asm', 'kernel/splash.inc')


# A file the kernel %includes from OUTSIDE kernel/, and the section its
# contents therefore land in.  apps/os88ui.inc is the shared button and glyph
# (SPEC.md 20.5.1): one source for two worlds, %included by fdlg.inc from
# inside a `.cold` block, so every label in it is cold - and a NEAR call to
# one from another address space is the exact bug this file exists to refuse.
#
# It was not scanned at all until an on-demand module (SPEC.md 2.8) near-called
# os88ui_glyph from `.modc`.  The label was not in the map, so the call was
# untested rather than reported, and the Control Panel painted itself and then
# ran off the end of its own image into whatever was above it.  A file that
# emits code into the kernel belongs here whatever directory it is in.
EXTRA = {'apps/os88ui.inc': '.cold',
         # ...and SPEC.md 2.9's stage 2, which is %included into `.boot2` from
         # kernel.asm and lives in boot/. It carries no `section` of its own -
         # one would displace it from file offset 0 - so without this line
         # every label in it would be filed as `.text` and a near call out of
         # it would go unreported, which is the exact bug this file exists for.
         'boot/boot2.asm': '.boot2',
         # ...and the loading screen, which joined it (SPEC.md 2.9.4). Like
         # clockw.inc below it carries no `section` of its own - kernel.asm
         # wraps the %include - so without this line every label in it files
         # as `.text` and stage 2's own near calls into it are reported as
         # crossings that are not, while a real crossing OUT of it would not
         # be reported at all.
         'kernel/splash.inc': '.boot2',
         # ...and one that IS under kernel/, so the glob below finds it too:
         # clockw.inc is SPEC.md 37.94's RTC write half, %included from
         # ctrl.inc's `.modc`. It carries no `section` of its own (one would
         # push modc_hdr off offset 0), so without this line every label in it
         # would be filed as `.text` and every far call out of it reported as
         # a crossing that is not one - and, worse, a NEAR call out of it
         # would not be reported at all.
         'kernel/clockw.inc': '.modu'}


# THE SECTION WALK, DONE ONCE PER FILE AND KEPT.  Every check below wants the
# same (section, line) sequence, and there are eighteen loops over it: walking
# the file per check is the same parse eighteen times, which measured as 1.86M
# line-parses over 110,920 lines of kernel and 78% of this tool's run time
# (2.16s -> 1.00s, and every `make` pays it once).
# The cache is keyed on the path and never invalidated, which is correct for a
# process that reads each file and exits; a caller that edits kernel/ and asks
# again inside one process would get the old answer, and there is none.
#
# `section` as a SUBSTRING before the regex is the second half of it: a line
# matching SECT must contain the word, and almost none of them do, so the
# test that costs a byte scan replaces one that costs a regex.
SECT = re.compile(r'^\s*section\s+(\.\w+)')
B3SECT_RE = re.compile(r'^\s*B3SECT\b')
_WALK = {}

# ...and the rest of the per-line patterns, compiled once for the same reason.
# `re.match(r'...')` is not free: it is a cache lookup and two function calls
# per line per check, and there are 564k of them left after the walk above.
# The ones built with `%` interpolation further down are deliberately NOT
# here - re's own cache is what serves a pattern whose text is not a constant.
class _Pct(object):
    """A `%`-directive pattern with the byte test in front: the eighteen
    loops below ask every line whether it opens or closes a macro, which was
    3.6M regex matches a run, and a line with no `%` in it can be neither."""
    __slots__ = ('_p',)

    def __init__(self, pat):
        self._p = re.compile(pat)

    def match(self, line):
        return '%' in line and self._p.match(line)


MACRO_D = _Pct(r'^\s*%macro\s+(\w+)')
MACRO_B = _Pct(r'^\s*%macro\b')
ENDMACRO = _Pct(r'^\s*%endmacro')
ENDMACRO_B = _Pct(r'^\s*%endmacro\b')
LABEL = re.compile(r'^([A-Za-z_]\w*):')
LABEL_DOT = re.compile(r'^[A-Za-z_.]\w*:')
DRVBOOT = re.compile(r'^\s*(?:SPL(?:GATE1?|CALLC?)|BLOBCALL|B3CALL)\s+(?:drv_boot_x|hb_probe_x)\b')
# (B3CALL since BOOT3-PLAN wave 2: drv_boot_x is `.boot3`'s on every kernel
# with drivers, and kern_small's one-byte rung is still the blob's BLOBCALL)
# ...AND hb_probe_x, whichever comes FIRST (SPEC.md 87.5, HIBER-RESUME-PLAN
# B2): kern_big and kern_emu probe for a hibernation BEFORE drv_boot, and the
# probe mounts the root it looks in - so on those kernels the first mount is
# the probe's, and every `.ovl` call has to be above it. On kern_mega the probe
# is after drv_boot and drv_boot_x is the first; the source carries both arms
# and the earlier line is the stricter model, which is the safe direction
OVLCALL = re.compile(r'\b(?:OVLCALL|OVBCALL|OVSCALL)\s+(\w+)')
# ...and OVSCALL, OVBCALL's mirror (SPEC.md 2.5.3.2): it IS an OVLCALL on
# kern_small, the model's build, since BOOT3-PLAN wave 3 gave it the clock
# ladder and sch_idle_start - so it is asked rule 2e's question too.
# ...and OVBCALL with it (SPEC.md 2.5.3.2): on kern_big it IS an OVLCALL,
# so rule 2e's question - is this body still there when the call is made -
# is exactly as live for it as for the plain form. On kern_small the body
# is in `.boot3` (the blob until BOOT3-PLAN wave 1) and outlives the mount,
# so the rule is merely stricter there than it needs to be, which is the
# safe direction.
# `[CSEG x]` is the same thing spelled for kern_mega (kernel/kernel.asm's
# CSDO): `cs:` on every other build, and under CSDO on kern_mega the image's
# own data segment - the image's data either way
CSMEM = re.compile(r'\[[^]]*(?:\bcs\s*:|\bCSEG\b)')
RESERVE = re.compile(r'^\s*([A-Za-z_]\w*)\s*:?\s*(?:res[bwdqt])\b')
WORD = re.compile(r'\b\w+\b')
# A label a MACRO PASTES TOGETHER - `%1 %+ _pack:` in driver.inc's CFG_DATA,
# CFG_SHARED, CFG_BOOT and CFG_SAVE - is `ovc_pack` or `cpc_pack` once
# expanded, and a `name:` scan never sees it: it entered no map (where, half,
# mdata, rets), so a near call into `ovc_load` from `.text` was reported by
# NOTHING. driver.inc's own comment above ovl_cfg_load says as much and routes
# the one crossing through a plain label to give the gate something to look
# at. So a macro body is read as a TEMPLATE - which suffixes it defines,
# whether each is data, what each returns - and every expansion line
# (`CFG_SHARED ovc`) adds the pasted names to the maps, in the section the
# EXPANSION is in, which is the only section that means anything for them.
TLABEL = re.compile(r'^\s*%1\s*%\+\s*(\w+):(.*)$')
TDATA = re.compile(r'^\s*(?:times\s+\S+\s+)?(?:d[bwdq]|res[bwdqt])\b', re.I)
TRET = re.compile(r'^\s*(ret|retf|retn|iret)\b', re.I)
TLADJ = re.compile(r'^\s*jmp\s+(kretf?c?_[a-z]{2})\s*$', re.I)
TEXP = re.compile(r'^\s*(\w+)\s+([A-Za-z_]\w*)\s*(?:,.*)?$')
# ...AND AN EXPANSION WITH MORE THAN ONE ARGUMENT PASTES ITS FIRST (`VSW_SWITCH
# bvs, BSWK, bvw` is `bvs_switch` and `bvs_blank`, in `.boot3` since BOOT3-PLAN
# wave 4 and in the blob before it). The pattern
# took one argument only until SPEC.md 120.4 put the first reference into
# bvs_switch from OUTSIDE the blob, and the registry could not name a label
# this walk had never seen.


_TOASTSTR = re.compile(r'^(\s*)TOASTSTR\s+([A-Za-z_.][\w.]*)\s*(?:,(.*))?$')
_TOASTRUN = re.compile(r'^(\s*)TOASTRUN\s+([A-Za-z_.][\w.]*)\s*$')


TOASTLABELS = set()


def _toastline(line):
    """A toast macro line read as the bytes it emits (SPEC.md 59.10):
    `TOASTSTR x, 'a'` IS `x: db 'a', 0`, `TOASTRUN x` IS `x:`, and TOASTEND
    emits nothing - so every rule here about a label and its section sees a
    toast string as the `db` it is. The label is remembered: see the staging
    rule, which a toast's ARGUMENT is not the question of."""
    m = _TOASTSTR.match(line) or _TOASTRUN.match(line)
    if m:
        TOASTLABELS.add(m.group(2))
    m = _TOASTSTR.match(line)
    if m:
        rest = (m.group(3) or '').strip().rstrip()
        return '%s: db %s' % (m.group(2), rest + ', 0' if rest else '0')
    m = _TOASTRUN.match(line)
    if m:
        return '%s:' % m.group(2)
    if line.strip() == 'TOASTEND':
        return ''
    return line


_KSIF = re.compile(r'^\s*%if(n?)def\s+KERN_SMALL\s*$')
_ANYIF = re.compile(r'^\s*%if')
_ELSE = re.compile(r'^\s*%el')
_ENDIF = re.compile(r'^\s*%endif\b')


def _walk_alt(path):
    """{line-number: section} for the lines a `%if(n)def KERN_SMALL` block's
    OTHER arm placed - the non-kern_small kernels' section, where it differs
    from the one model (kern_small's) that _walk files the line under. A
    block whose non-small arm switches nothing, and every line after an
    unconditional switch, has no entry. Only OVSCALL's check reads it
    (rule B8): its non-small arm is B3CALL, so its target must be placed by a
    B3SECT in that arm (BOOT3-PLAN wave 3, SPEC.md 2.5.3.2)."""
    _walk(path)
    return _WALK[(path, 'alt')]


def _walk_big(path):
    """{line-number} for the lines inside the NON-kern_small arm of a
    `%if(n)def KERN_SMALL` block - assembled on every kernel but the model.
    Only B2CALL's check reads it (rule B8): font_init is `.boot2` on kern_big,
    kern_emu and kern_mega and `.boot3` on kern_small (BOOT3-PLAN 16.17), so
    its B2CALL is legal exactly where that arm is the one assembled."""
    _walk(path)
    return _WALK[(path, 'big')]


def _walk(path):
    """[(section, line-number, stripped-line, raw-line)] for the whole file."""
    got = _WALK.get(path)
    if got is None:
        got = []
        alt = {}                        # line -> the non-small arm's section
        big = set()                     # lines inside a KERN_SMALL big arm
        altcur = None
        frames = []                     # per %if: [ks?, in-the-big-arm?, sect]
        cur = EXTRA.get(path, '.text')
        inmac = False
        for n, raw in enumerate(open(path), 1):
            line = raw.split(';')[0]
            if '%' in line:
                if MACRO_B.match(line):
                    inmac = True
                elif ENDMACRO_B.match(line):
                    inmac = False
                elif not inmac:
                    mk = _KSIF.match(line)
                    if mk:              # %ifndef: the big arm is the first
                        frames.append([True, mk.group(1) == 'n', None])
                    elif _ANYIF.match(line):
                        frames.append([False, False, None])
                    elif _ELSE.match(line) and frames:
                        frames[-1][1] = not frames[-1][1]
                    elif _ENDIF.match(line) and frames:
                        fr = frames.pop()
                        if fr[0] and fr[2] is not None:
                            altcur = fr[2]
            # A `section` line INSIDE a %macro body is the EXPANSION's switch,
            # not the definition's: B3SECT (kernel.asm) holds four of them, one
            # per arm, and read as the definition's they filed everything
            # written after it in whatever the last arm named. The expansion
            # is what moves the section, and B3SECT's is modelled below.
            if 'section' in line and not inmac:
                m = SECT.match(line)
                if m:
                    sw = m.group(1)
                    if sw == '.boot2' and path not in LOADER:
                        sw = '.blob'        # the overlay's half (SPEC.md 2.9.14)
                    if frames and frames[-1][0] and frames[-1][1]:
                        frames[-1][2] = sw  # the big arm's: not the model's
                    elif not (frames and frames[-1][0]):
                        altcur = None
                    cur = sw
                    continue
            # B3SECT is `section .boot3` on every kernel since BOOT3-PLAN wave
            # 1 (SPEC.md 2.9.15.2), when its fallback arms went
            if 'B3SECT' in line and not inmac and B3SECT_RE.match(line):
                if frames and frames[-1][0] and frames[-1][1]:
                    frames[-1][2] = '.boot3'
                elif not (frames and frames[-1][0]):
                    altcur = None
                cur = '.boot3'
                continue
            if altcur is not None:
                alt[n] = altcur
            if any(fr[0] and fr[1] for fr in frames):
                big.add(n)              # assembled on every kernel BUT the model
            got.append((cur, n, _toastline(line), raw))
        _WALK[path] = got
        _WALK[(path, 'alt')] = alt
        _WALK[(path, 'big')] = big
    return got


def sections(path):
    """yield (section, line-number, source-line) with comments stripped"""
    for cur, n, line, _raw in _walk(path):
        yield cur, n, line


def sections_raw(path):
    """...and the same walk with the RAW line beside the stripped one.

    The `; ovlchk: DS = ...` markers below live in COMMENTS, which sections()
    throws away before anything can see them - so the one check that needs
    both halves takes the raw line as a fourth field rather than being given a
    flag.  It is the SAME walk underneath: _walk keeps both, and which fields
    a caller unpacks is the whole of the difference between these two.
    """
    return iter(_walk(path))


def main():
    # glob yields the pattern's own separator, which is a backslash on
    # Windows - and then the forward-slash keys in EXTRA never match, so
    # clockw.inc / splash.inc file as .text and 42 far calls out of them read
    # as near crossings that are not. Normalise to '/'; open() takes it fine.
    kfiles = sorted(p.replace('\\', '/')
                    for p in glob.glob('kernel/*.inc')) + ['kernel/kernel.asm']
    # dedup: an EXTRA under kernel/ is already in the glob, and scanning it
    # twice reports every finding in it twice.
    files = kfiles + [f for f in sorted(EXTRA) if f not in kfiles]
    where = {}                       # label -> section it is defined in
    mbody = {}                       # %macro -> the labels its body near-calls
    tmpl = {}                        # %macro -> [(suffix, is_data, ret kinds)]
    for f in files:
        macro = None
        tcur = None                  # the `%1 %+ _x:` template label open now
        tdecl = False                # ...and declared: FRAMEB below
        for sect, n, line, raw in sections_raw(f):
            m = MACRO_D.match(line)
            if m:
                macro = m.group(1)
                mbody.setdefault(macro, set())
                tmpl.setdefault(macro, [])
                tcur = None
                continue
            if ENDMACRO.match(line):
                macro = None
                tcur = None
            elif macro:
                for mm in CALL.finditer(line):
                    if mm.group(1) is None:
                        mbody[macro].add(mm.group(2))
                t = TLABEL.match(line)
                if t:
                    # [suffix, is_data, ret kinds, undecided]: a label with
                    # its data on the SAME line (`%1 %+ _sig: db ...`) is
                    # decided here; a bare one (`%1 %+ _keys:` then `db`) by
                    # the first line under it.
                    rest = t.group(2).strip()
                    tcur = [t.group(1), bool(TDATA.match(rest)), set(),
                            not rest]
                    tmpl[macro].append(tcur)
                    # a TEMPLATE label can carry the return-kind rule's
                    # declaration too (FRAMEB, below): kernel.asm's KGO_PAIR,
                    # CTRL.DRV's and `.boot3`'s cp_kgo/b3_kgo, is
                    # exk_go's shape written once for two images. Its kinds
                    # stay empty, which is "unjudged" - exactly a raw one's
                    tdecl = 'ovlchk: builds its own far frame' in raw
                elif tcur is not None:
                    if tcur[3] and line.strip():
                        tcur[1], tcur[3] = bool(TDATA.match(line)), False
                    r = TRET.match(line)
                    if r and not tdecl:
                        tcur[2].add(r.group(1).lower())
                    l = TLADJ.match(line)
                    if l and not tdecl:
                        tcur[2].add('retf' if l.group(1).lower()
                                    .startswith('kretfc_') else 'ret')
            m = LABEL.match(line)
            if m:
                where[m.group(1)] = sect
            m = CELLDEF.match(line)
            if m:
                where[m.group(1)] = sect
    # ...and a %macro whose BODY holds a near transfer to a fixed label makes
    # every expansion site a call site that no textual scan can see.  `MARK 42`
    # is not a call; `call mark_here` is, three thousand lines away in the
    # macro.  Eight MARK sites sit inside mouse_init, so a section move that
    # takes mouse_init cold takes eight invisible near calls with it - and
    # `bootmark` being in the build matrix does NOT cover it, because a near
    # call between two vstart=0 sections assembles perfectly.  Collected from
    # the source above rather than hand-listed, so a new macro is covered the
    # day it is written; %%local labels start with `%` and fall out by
    # themselves, and anything that is not a known label is dropped here.
    mbody = {k: (v & set(where)) for k, v in mbody.items()}
    mbody = {k: v for k, v in mbody.items() if v}
    MEXP = re.compile(r'^\s*(\w+)\b')

    # ...and the PASTED labels (TLABEL above): every expansion of a macro that
    # defines `%1 %+ _x:` puts `<arg>_x` in the expansion's section. `where`
    # takes them now; `half`, `mdata` and `rets` take theirs where each is
    # built. A definition seen twice (CFG_DATA ovc, CFG_DATA cpc) is two
    # different names, which is the whole point of the paste.
    tmpl = {k: v for k, v in tmpl.items() if v}
    pasted = {}                      # 'ovc_pack' -> (section, is_data, kinds)
    for f in files:
        inmacro = False
        for sect, n, line in sections(f):
            if MACRO_B.match(line):
                inmacro = True
                continue
            if ENDMACRO_B.match(line):
                inmacro = False
                continue
            if inmacro:
                continue
            m = TEXP.match(line)
            if m and m.group(1) in tmpl:
                for suffix, is_data, kinds, _u in tmpl[m.group(1)]:
                    # the suffix carries its own underscore: `%1 %+ _load`
                    pasted[m.group(2) + suffix] = (sect, is_data, kinds)
    for lab, (sect, _d, _k) in pasted.items():
        where[lab] = sect

    # ...AND WHAT A MACRO EXPANDS TO. The loop below skips every %macro body,
    # for the reason the near-call scan above gives - a body's own section is
    # wherever the macro happens to be WRITTEN - and so a body expanded INTO
    # the core was read by nothing: `call cp_fdbs` inside CFG_SAVE, expanded
    # as `CFG_SAVE cpc` in `.modc`, named a `.modu` routine and passed (SPEC.md
    # 31.14's first cut). So every macro's body is kept, and at each expansion
    # line it is expanded - `%1 %+ _x` pasted, `%n` substituted, `%%local`s
    # dropped, nested expansions followed - and judged exactly as lines
    # written there would be: by the near-call scan below for a pasted call
    # target (`call %1 %+ _fdbs`), which mbody cannot hold because the name
    # does not exist until the expansion, and by the core check after it for
    # any word at all.
    mlines = {}                      # %macro -> its body, comments stripped
    for f in files:
        macro = None
        for _sect, _n, line in sections(f):
            m = MACRO_D.match(line)
            if m:
                macro = m.group(1)
                mlines[macro] = []
                continue
            if ENDMACRO_B.match(line):
                macro = None
                continue
            if macro:
                mlines[macro].append(line)
    PASTE = re.compile(r'%(\d+)\s*%\+\s*(\w+)')
    PARAM = re.compile(r'%(\d+)')

    def mexpand(name, args, depth=0):
        """The lines `name args` expands to, nested macros expanded too."""
        out = []
        if depth > 8:
            return out

        def arg(i):
            i = int(i)
            return args[i - 1] if 0 < i <= len(args) else ''
        # `%ifidn %1, bvs` is decided on the known arguments, as rules B1-B9's
        # expander decides it (_b3_expander): BOOT3-PLAN wave 4's VSW_SWITCH
        # and VSW_DISP far-call the blob's bvs_apply from `.boot3` in the bvs
        # arm and near-call their own %1_apply in every other, and keeping
        # both arms here read the near one as a `.boot3` -> `.boot2` call.
        # Every other condition keeps all its arms, the safe direction
        stack = []                      # per %if: [this arm live, any taken]
        for body in mlines.get(name, ()):
            body = PASTE.sub(lambda mm: arg(mm.group(1)) + mm.group(2), body)
            body = re.sub(r'%%\w+', ' ', body)
            body = PARAM.sub(lambda mm: arg(mm.group(1)), body)
            st = body.strip()
            mi = IFIDN.match(body)
            if mi:
                hit = (mi.group(3).strip() == mi.group(4).strip()) \
                    != (mi.group(2) == 'n')
                if mi.group(1):
                    if stack and stack[-1] is not None:
                        stack[-1] = [hit and not stack[-1][1],
                                     stack[-1][1] or hit]
                else:
                    stack.append([hit, hit])
                continue
            if re.match(r'%(?:el)?if', st):
                if st.startswith('%if'):
                    stack.append(None)  # undecidable: every arm kept
                continue
            if st.startswith('%else'):
                if stack and stack[-1] is not None:
                    stack[-1] = [not stack[-1][1], True]
                continue
            if st.startswith('%endif'):
                if stack:
                    stack.pop()
                continue
            if any(x is not None and not x[0] for x in stack):
                continue
            if body.lstrip().startswith('%'):
                continue             # a preprocessor line: %if, %error, ...
            mm = re.match(r'^\s*(\w+)\b(.*)$', body)
            if mm and mm.group(1) in mlines:
                sub = [x.strip() for x in mm.group(2).split(',') if x.strip()]
                out += mexpand(mm.group(1), sub, depth + 1)
                continue
            out.append(body)
        return out

    def mexp_at(code):
        """A line that IS a macro expansion: its expanded lines, else []."""
        mm = re.match(r'^\s*(\w+)\b(.*)$', code)
        if not mm or mm.group(1) not in mlines:
            return mm and mm.group(1), []
        args = [x.strip() for x in mm.group(2).split(',') if x.strip()]
        return mm.group(1), mexpand(mm.group(1), args)

    bad = []
    for f in files:
        inmacro = False
        for sect, n, line in sections(f):
            # A %macro BODY is not a call site; its EXPANSIONS are, and mbody
            # above is what makes each of those visible. Scanning the body
            # itself reports the DEFINITION's section, which is wherever the
            # macro happens to be written - so a macro defined beside a file's
            # constants and expanded only inside a module image was reported as
            # a `.text -> .modc` crossing that does not exist, and the only way
            # to silence it was to write the definition inside a `section` it
            # emits nothing into. That is a false positive with a workaround
            # attached, which is the worst kind.
            if MACRO_B.match(line):
                inmacro = True
                continue
            if ENDMACRO_B.match(line):
                inmacro = False
                continue
            if inmacro:
                continue
            hits = [(m.group(1), m.group(2)) for m in CALL.finditer(line)]
            m = MEXP.match(line)
            if m and m.group(1) in mbody:
                hits += [(None, t) for t in mbody[m.group(1)]]
            if m and m.group(1) in mlines:
                for body in mexp_at(line)[1]:
                    hits += [(c.group(1), c.group(2)) for c in CALL.finditer(body)
                             if c.group(2) in pasted]
            m = CELL.match(line)
            if m:
                hits.append((None, m.group(1) or m.group(2)))
            m = CCELL.match(line)
            if m:
                hits.append(('.cold', m.group(1) or m.group(2)))
            for seg, tgt in hits:
                tsect = where.get(tgt)
                if tsect is None:
                    continue
                if seg == '.cold':      # a CCELL: judged from `.cold`
                    b = tsect if tsect in FAR else '.text'
                    if b != '.cold':
                        bad.append((f, n, 'cold cell -> %s' % b, tgt))
                    continue
                a = sect if sect in FAR else '.text'
                b = tsect if tsect in FAR else '.text'
                # `.modu` is CTRL.DRV's second half, the SAME address space
                # as `.modc` (vfollows, SPEC.md 2.8.7): a near call across is
                # one image calling itself. Which way it goes is the
                # one-directional check below, not this one.
                a = '.modc' if a == '.modu' else a
                b = '.modc' if b == '.modu' else b
                # ...and `.blob` IS `.boot2` (SPEC.md 2.9.14): the overlay's
                # blob half and the loader are one section, one segment.
                a = '.boot2' if a == '.blob' else a
                b = '.boot2' if b == '.blob' else b
                if a != b and seg is None:
                    bad.append((f, n, '%s -> %s, near' % (a, b), tgt))
    # --- ...and the core may not name the panel (SPEC.md 2.8.7) -------------
    # MOD_SETS loads CTRL.DRV's `.modc` ALONE, so on that load nothing of
    # `.modu` is in memory: a call, a jump or an address taken from the core
    # into the panel runs off the end of the claim into whatever the heap put
    # there, and does not fault. Any identifier at all, not only a call
    # target, because a string or a table named from the core is the same
    # read past the end.
    # ONE EXEMPTION, and it is a table of offsets rather than a reference:
    # `modc_hdr` lists every entry of the WHOLE image, because MOD_CTRL arms
    # all of them from it - and MOD_SETS arms only the first, CPE_SC, which
    # mod_check bounds against the bytes that arrived (mod.inc).
    WORD = re.compile(r'[A-Za-z_]\w*')
    for f in files:
        inmacro = False
        owner = None                 # the non-local label this line is under
        for sect, n, line in sections(f):
            if MACRO_B.match(line):
                inmacro = True
                continue
            if ENDMACRO_B.match(line):
                inmacro = False
                continue
            if inmacro or sect != '.modc':
                continue
            code = line.split(';', 1)[0]
            m = LABEL.match(code)
            if m:
                owner = m.group(1)
                code = code[m.end():]
            if owner == 'modc_hdr':
                continue
            for w in WORD.findall(code):
                if where.get(w) == '.modu':
                    bad.append((f, n, 'settings core -> panel (.modc -> '
                                '.modu)', w))
            name, lines = mexp_at(code)
            for w in [w for body in lines for w in WORD.findall(body)]:
                if where.get(w) == '.modu':
                    bad.append((f, n, 'settings core -> panel (.modc -> '
                                '.modu), in the expansion of %s' % name, w))
    for f, n, why, tgt in bad:
        print("%s:%d: %s: %s" % (f, n, why, tgt), file=sys.stderr)
    if bad:
        sys.exit("os88ovlchk: %d call(s) cross a segment boundary near" % len(bad))
    print("os88ovlchk: no near call crosses a segment boundary")

    # --- ...and a FAR transfer names the segment its target lives in ---------
    # `call KERNEL_SEG:x` with x in `.mega` assembles exactly as well as the
    # near crossing above, and lands at x's offset in the wrong segment. It
    # stayed unasked while every far target was `.cold` or `.text` and their
    # segment names were spelled at the site; moving kern_mega's code out of
    # `.text` (KERN-MEGA-SEGMENTS-PLAN 3.6) retargets dozens of far calls at
    # once, and one missed is a jump into the kernel's own bytes at a
    # `.mega` offset. Only the three names with one fixed section are judged.
    FARSEG = {'KERNEL_SEG': '.text', 'COLD_SEG': '.cold',
              'MEGA_SEL_CODE': '.mega', 'B3_SEG': '.boot3'}
    fbad = []
    for f in files:
        inmacro = False
        for sect, n, line in sections(f):
            if MACRO_B.match(line):
                inmacro = True
                continue
            if ENDMACRO_B.match(line):
                inmacro = False
                continue
            if inmacro:
                continue
            for mm in CALL.finditer(line):
                seg, tgt = mm.group(1), mm.group(2)
                if seg not in FARSEG:
                    continue
                tsect = where.get(tgt)
                if tsect is None:
                    continue
                b = tsect if tsect in FAR else '.text'
                if b != FARSEG[seg]:
                    fbad.append((f, n, '%s:%s is in %s' % (seg, tgt, b)))
    for f, n, why in fbad:
        print("%s:%d: far transfer to the wrong segment: %s" % (f, n, why),
              file=sys.stderr)
    if fbad:
        sys.exit("os88ovlchk: %d far transfer(s) name a segment their target "
                 "is not in" % len(fbad))
    print("os88ovlchk: every far transfer names its target's segment")

    # --- and the OTHER half of SPEC.md 2.6: nothing may assume CS ------------
    # Rule 1 puts cold code's DATA in .text, so cold code has no data of its
    # own to reach - which makes "CS is mentioned in .cold" a clean invariant
    # rather than a heuristic, and the whole kernel satisfies it.
    #
    # It is worth a refusal because the failure is silent in a way the check
    # above is not: `mov ax, cs` meaning "the kernel segment" assembles, and
    # the loop that breaks it is a segment LOAD rather than a control
    # transfer, so nothing here saw it. Cold, CS is COLD_SEG - dsk_copy_in
    # staged a boot sector into the middle of the cold segment and every BPB
    # field stayed 0, which surfaced as "No os8088 disk (A:)" on a good
    # floppy. Name the segment (`mov ax, KERNEL_SEG`) and this stays quiet.
    #
    # .boot2 is deliberately NOT checked: the overlay's data rides WITH it, so
    # reaching it through CS is the correct idiom there and two places use it
    # (font.inc's glyph copy does `push cs / pop ds`, drv_sniff uses
    # `cs lodsw`).
    #
    # **AND NEITHER ARE THE MODULE SECTIONS, SINCE SPEC.md 2.8.6.** They used
    # to be, on rule 1's premise that a module carries no data - and when that
    # premise was true the check was exact. A module may now carry its own
    # STRINGS and read them through CS, which is what took the cloner's and
    # the formatter's prompts out of the kernel entirely, so `[cs:si]` in a
    # `.mod*` section is the correct idiom exactly as it is in `.boot2`. What is
    # lost with it is the guard against `mov ax, cs` meaning KERNEL_SEG inside
    # a module; that is now a review rule, and the cheap half of it is the
    # `lods` refusal further down.
    CS = re.compile(r'\b(?:push\s+cs'
                    r'|mov\s+(?:\w+|(?:(?:byte|word|dword)\s+)?\[[^\]]*\])'
                    r'\s*,\s*cs'
                    r'|cs\s*:'
                    r'|cs\s+(?:lods|movs|stos|scas))', re.I)
    # SCOPED TO kernel/, and EXTRA's files are deliberately left out. A
    # one-source-two-worlds include (apps/os88ui.inc, SPEC.md 20.5.1) is half
    # package and half kernel behind `%ifdef OS88UI_KERNEL`, and this scanner
    # does not evaluate the preprocessor - so the PACKAGE half's `os88ui_armw:
    # dw 0`, which never reaches the kernel at all, reads here as data in
    # .cold. The near-call check above still needs the file, and needs it
    # badly: it is where eleven real crossings hid (SPEC.md 2.8). What these
    # two checks ask - where does THIS file's code land - is the question a
    # dual-world include does not have one answer to.
    cs_bad = []
    for f in kfiles:
        for sect, n, line in sections(f):
            if sect == '.cold' and CS.search(line):
                cs_bad.append((f, n, line.strip()[:60]))
    for f, n, src in cs_bad:
        print("%s:%d: .cold assumes CS: %s" % (f, n, src), file=sys.stderr)
    if cs_bad:
        sys.exit("os88ovlchk: %d CS assumption(s) in .cold - SPEC.md 2.6 "
                 "rule 2 (name the segment)" % len(cs_bad))
    print("os88ovlchk: no .cold code assumes CS")

    # --- `.mega` may READ through CS and nothing else (KERN-MEGA-SEGMENTS-PLAN)
    # It runs only in protected mode, where its CS is MEGA_SEL_CODE: a code
    # selector, readable and never writable. So `[cs:x]` READS its own tables
    # and strings, which is how they ride with the code, while `push cs` or
    # `mov ax, cs` meaning "the kernel" is `.cold`'s bug again, and a store
    # through CS is a #GP that mega_gpw would complete - correctly, and once
    # per instruction, slowly.
    MCS = re.compile(r'\b(?:push\s+cs\b|mov\s+\w+\s*,\s*cs\b'
                     r'|(?:mov|add|sub|or|and|xor|inc|dec|adc|sbb|not|neg'
                     r'|xchg|shl|shr|rol|ror)\s+(?:(?:byte|word|dword)\s+)?'
                     r'\[\s*cs\s*:)', re.I)
    #
    # ...EXCEPT CODE `.mega` CARRIES FOR REAL MODE (SPEC.md 53.2.3, the
    # real-mode bracket's twins): assembled there and never run there - it is
    # COPIED below 1MB and run in real mode at a paragraph of its own, where
    # `push cs` is just its own segment. Bracketed by `; ovlchk: real mode` and
    # `; ovlchk: end real mode` comments, and nothing else is exempt
    m_bad = []
    for f in kfiles:
        rm = False
        for sect, n, line, raw in sections_raw(f):
            if 'ovlchk: end real mode' in raw:
                rm = False
            elif 'ovlchk: real mode' in raw:
                rm = True
            if sect == '.mega' and not rm and MCS.search(line):
                m_bad.append((f, n, line.strip()[:60]))
    for f, n, src in m_bad:
        print("%s:%d: .mega names CS as more than a read: %s" % (f, n, src),
              file=sys.stderr)
    if m_bad:
        sys.exit("os88ovlchk: %d .mega line(s) use CS for more than a read"
                 % len(m_bad))
    print("os88ovlchk: .mega reads through CS and does nothing else with it")

    # --- rule 2b: `.boot2` code may not STORE CS ------------------------------
    # `.boot2` rides inside the boot blob and is GIVEN BACK TO THE HEAP at
    # spl_finish (kernel.asm, "It costs no RAM after that at all"). That is the
    # whole reason boot-only code is worth putting there - it stops costing
    # anything the moment the desktop is up - and it is also the trap.
    #
    # READING through CS in `.boot2` is correct and stays allowed, for the reason
    # the block above gives: the overlay's data rides with it. What can never be
    # right is WRITING CS somewhere - an interrupt vector, a far pointer, a saved
    # segment word. The value stored is the blob's segment, and the blob is
    # about to be handed to the heap and written over by the first claim. The
    # store succeeds, the boot finishes, and the machine dies later at a vector
    # that now points into somebody's buffer.
    #
    # This is not hypothetical. mouse_init installs the mouse and int 09h
    # vectors with `mov [es:si+2], cs`, and moving its boot half into `.boot2` is
    # exactly what SPEC.md 9.4's overlay move does. Three such sites are inside
    # the moved range. Before this rule they were guarded by NOTHING: the CS
    # check above is scoped to `.cold`, `.boot2` was deliberately exempt from it,
    # and nasm is happy - so the reviewer's own note that "the gate refuses it"
    # was false, and was demonstrated false by reverting the fix and watching
    # both the stock and the patched gate pass in silence.
    #
    # WHAT THIS CANNOT SEE, stated so nobody trusts it further than it goes: a
    # store laundered through a register (`mov ax, cs` ... `mov [foo], ax`) is
    # invisible here, and so is a `push cs` whose value is popped into a far
    # frame. Those stay a review rule. What is caught is the direct form, which
    # is the one that is written by hand and the one that has actually shipped.
    OVLCS = re.compile(r'\bmov\s+(?:(?:byte|word|dword)\s+)?\[[^\]]*\]'
                       r'\s*,\s*cs\b', re.I)
    ovlcs_bad = []
    for f in kfiles:
        for sect, n, line in sections(f):
            if sect in ('.blob', '.ovl') and OVLCS.search(line):
                ovlcs_bad.append((f, n, sect, line.strip()[:60]))
    for f, n, sect, src_ in ovlcs_bad:
        print("%s:%d: %s stores CS: %s" % (f, n, sect, src_), file=sys.stderr)
    if ovlcs_bad:
        sys.exit("os88ovlchk: %d CS store(s) in the boot overlay - both halves "
                 "are given back (.boot2 at spl_finish, .ovl at the first "
                 "mount), so the stored segment becomes somebody else's memory "
                 "(name the segment instead)" % len(ovlcs_bad))
    print("os88ovlchk: no boot-overlay code stores CS")

    # --- rule 2c: every reference INTO `.boot2` is registered ------------------
    # The rule above stops `.boot2` publishing its own segment. This one stops the
    # opposite mistake, which is quieter and which nothing in this tree caught
    # before: somebody adds a call to a body that lives in the overlay, from
    # code that runs AFTER the overlay is gone.
    #
    # `.boot2` is released at spl_finish. A body there is correct exactly as long
    # as every path that reaches it runs during boot. That is not a property the
    # assembler can check, it is not a property a screenshot shows, and the
    # failure is silent: the call lands in whatever the heap handed out, so the
    # routine "works" until the machine is busy enough for the claim underneath
    # it to be something else.
    #
    # `dispcold` byte-compares `.cold` and has no `.boot2` counterpart. This is it,
    # in the only form that is cheap and exact: a REGISTRY, the way SPEC.md
    # 6.6's transparent-text sites are a registry. Every reference into `.boot2`
    # from outside it is listed in tests/ovlrefs.txt with the reason it is
    # boot-only. A new one fails the build until somebody writes that reason
    # down, and the list can be read in one sitting to audit the whole surface.
    #
    # The list may shrink freely. It grows only by a deliberate edit, and the
    # question that edit has to answer is the only question that matters here:
    # WHAT GUARANTEES THIS RUNS BEFORE spl_finish?
    #
    # ...OR BEFORE THE FIRST MOUNT, which is the other half of it since SPEC.md
    # 2.5.3 split the overlay by lifetime. `.boot2` rides in the blob and lives to
    # spl_finish; `.ovl` lands on FAT_SEG and is forfeit the moment drv_boot
    # mounts a volume, which is EARLIER. So a symbol's deadline depends on which
    # half it is in, and the error below says which - "it looks like boot code"
    # was never an answer and is now not even a well-formed one.
    #
    # THE DIRECTION MATTERS, and it is the new way to get this wrong.
    #
    #   .ovl -> .boot2    always safe: the callee outlives the caller.
    #   .boot2  -> .ovl   NOT safe by construction. The blob half is still there
    #                    after the mount and the window half is not, so a call
    #                    the other way is exactly the silent failure this rule
    #                    exists for - and it is INSIDE the overlay, which is
    #                    where the old rule stopped looking.
    #
    # So `.ovl` is exempt as a SOURCE only when the target is `.boot2`, and every
    # other crossing is registered.
    OVLREG = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), 'tests', 'ovlrefs.txt')
    registered = set()
    if os.path.exists(OVLREG):
        for line in open(OVLREG):
            line = line.split('#', 1)[0].strip()
            if line:
                registered.add(line.split()[0])

    half = {}                       # label -> '.blob' | '.ovl'
    for f in kfiles:
        for sect, n, line in sections(f):
            if sect in ('.blob', '.ovl'):
                m = LABEL.match(line)
                if m:
                    half[m.group(1)] = sect
    for lab, (sect, _d, _k) in pasted.items():
        if sect in ('.blob', '.ovl'):
            half[lab] = sect         # the ovc_ family, pasted into .boot2

    DEADLINE = {'.blob': 'spl_finish', '.ovl': "drv_boot's FIRST MOUNT"}
    ovl_refs, unregistered = set(), []
    if half:
        pat = re.compile(r'\b(' + '|'.join(sorted(map(re.escape, half))) + r')\b')
        for f in kfiles:
            for sect, n, line in sections(f):
                code = line.split(';', 1)[0]
                for m in pat.finditer(code):
                    sym = m.group(1)
                    tgt = half[sym]
                    if sect == tgt:
                        continue            # within one half: near, and fine
                    if sect == '.ovl' and tgt == '.blob':
                        continue            # the callee outlives the caller
                    ovl_refs.add(sym)
                    if sym not in registered:
                        unregistered.append((f, n, sect, sym, tgt,
                                             code.strip()[:52]))
    for f, n, sect, sym, tgt, src_ in unregistered:
        print("%s:%d: unregistered reference from %s into %s: %s   %s"
              % (f, n, sect or '(resident)', tgt, sym, src_), file=sys.stderr)
    if unregistered:
        deadlines = sorted({DEADLINE[t] for _, _, _, _, t, _ in unregistered})
        sys.exit("os88ovlchk: %d reference(s) into the boot overlay are not in "
                 "tests/ovlrefs.txt - each one must say what guarantees it runs "
                 "before %s" % (len(unregistered), ' / '.join(deadlines)))
    # (a row naming a `.boot3` label is rule B1's, which asks the same
    # question of that section: it is not this rule's to call stale)
    stale = sorted(registered - ovl_refs
                   - {l for l, sct in where.items() if sct == '.boot3'})
    if stale:
        sys.exit("os88ovlchk: tests/ovlrefs.txt lists %d reference(s) that no "
                 "longer exist (%s) - the registry may only shrink by deleting "
                 "the row with the code" % (len(stale), ', '.join(stale[:4])))
    nw = sum(1 for v in half.values() if v == '.ovl')
    print("os88ovlchk: every reference into the boot overlay is registered "
          "(%d of %d labels; %d in .boot2 to spl_finish, %d in .ovl to the "
          "first mount)" % (len(ovl_refs), len(half), len(half) - nw, nw))

    # --- rule 2f: every way INTO THE VGA RUNG is registered -----------------
    # docs/plans/MOVABLE-COLD-PLAN.md 2. `.vga` is code only a VGA or an EGA
    # runs, and on a machine with neither the kernel slides `.cold` down over
    # it at boot - so a call into it from code a mono machine can reach runs
    # `.cold`'s bytes as whatever they decode to. Nothing faults: the near
    # call assembles (`.vga` is KERNEL_SEG's address space, which is the
    # point), the VGA rows pass, and a Hercules machine goes wrong somewhere
    # later. ovlrefs' shape, one rung along: every reference from outside the
    # rung into it is listed in tests/vgarefs.txt with the test that keeps a
    # machine with neither card away from it, and the list only shrinks with
    # the code. A reference INSIDE the rung needs nothing: it runs only once
    # something has already been let in.
    VGAREG = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), 'tests', 'vgarefs.txt')
    vreg = set()
    if os.path.exists(VGAREG):
        for line in open(VGAREG):
            line = line.split('#', 1)[0].strip()
            if line:
                vreg.add(line.split()[0])
    vlabs = {lab for lab, sect in where.items() if sect == '.vga'}
    vrefs, vbad = set(), []
    if vlabs:
        vpat = re.compile(r'\b(' + '|'.join(sorted(map(re.escape, vlabs)))
                          + r')\b')
        for f in kfiles:
            inmacro = False
            for sect, n, line in sections(f):
                if MACRO_B.match(line):
                    inmacro = True
                    continue
                if ENDMACRO_B.match(line):
                    inmacro = False
                    continue
                if inmacro or sect == '.vga':
                    continue
                code = line.split(';', 1)[0]
                if code.lstrip().startswith('%'):
                    continue            # an assembly-time check, not a way in
                if LABEL.match(code) and LABEL.match(code).group(1) in vlabs:
                    code = code[LABEL.match(code).end():]
                for m in vpat.finditer(code):
                    vrefs.add(m.group(1))
                    if m.group(1) not in vreg:
                        vbad.append((f, n, sect or '.text', m.group(1),
                                     code.strip()[:52]))
    for f, n, sect, sym, src_ in vbad:
        print("%s:%d: unregistered reference from %s into the VGA rung: %s   %s"
              % (f, n, sect, sym, src_), file=sys.stderr)
    if vbad:
        sys.exit("os88ovlchk: %d reference(s) into the VGA rung are not in "
                 "tests/vgarefs.txt - each one must name the test that keeps "
                 "a machine with neither a VGA nor an EGA out of it "
                 "(MOVABLE-COLD-PLAN 2)" % len(vbad))
    vstale = sorted(vreg - vrefs)
    if vstale:
        sys.exit("os88ovlchk: tests/vgarefs.txt lists %d reference(s) that no "
                 "longer exist (%s) - the registry may only shrink by deleting "
                 "the row with the code" % (len(vstale), ', '.join(vstale[:4])))
    print("os88ovlchk: every reference into the VGA rung is registered "
          "(%d of %d labels)" % (len(vrefs), len(vlabs)))

    # --- rule 2d: the CALL MACRO has to match the HALF ----------------------
    # Rule 2c asks whether a reference is registered. It does not ask whether
    # the call will ARRIVE, and after SPEC.md 2.5.3 those are different
    # questions: the blob half is reached through [spl_fseg], the window half
    # by `call FAT_SEG:`, and a body registered perfectly well can still be
    # called through the wrong one.
    #
    # What that does is not a refusal, it is a far call to the BLOB's segment
    # carrying a WINDOW offset - so the machine lands wherever that offset
    # falls inside the loading screen, executes it, and returns through a
    # stack it has already ruined. Measured, the first time it happened: a
    # spin at HEAP_SEG:36D2 with SP 53,482 bytes past task 0's stack, a screen
    # of garbage, and no message from anything.
    #
    # It is a one-line mistake to make - `dsk_flop_add: SPLGATE1 dsk_flop_add_x`
    # survived the sweep that converted the other twenty-three sites because
    # the macro shared its line with a label - so it is checked rather than
    # reviewed.
    # OVBCALL is the BUILD-CONDITIONAL entry (SPEC.md 2.5.3.2): it expands to
    # B3CALL on kern_small and to OVLCALL on kern_big, because the body it
    # names is in `.boot3` on the first and `.ovl` on the second. It is held to
    # `.boot3` here for the same reason the conditional `section` blocks write
    # their kern_small arm (`B3SECT`) LAST - this scanner has ONE model and that model is
    # kern_small, which is the build the split exists to protect. What the row
    # buys is both directions: an OVBCALL aimed at a body that did NOT move
    # fails (it would be a blob segment carrying a window offset on the small
    # build), and an OVLCALL aimed at one that DID fails the other way.
    # ...AND SINCE BOOT3-PLAN WAVE 1 ITS kern_small ARM IS `.boot3` (B3CALL),
    # not the blob: kern_small's OVBCALL bodies moved there, so the model
    # holds OVBCALL to `.boot3` and this map knows `.boot3`'s labels as well
    MACHALF = {'SPLCALL': '.blob', 'SPLCALLC': '.blob',
               'SPLGATE': '.blob', 'SPLGATE1': '.blob', 'SPLSTUB': '.blob',
               'OVLCALL': '.ovl', 'OVBCALL': '.boot3', 'BLOBCALL': '.blob',
               'OVSCALL': '.ovl'}   # OVBCALL's mirror: `.ovl` on kern_small
    MACPAT = re.compile(r'\b(' + '|'.join(MACHALF) + r')\s+(\w+)')
    REACH = {'.blob': 'the blob (.boot2), through [spl_fseg]',
             '.ovl': 'the FAT window, by `call FAT_SEG:`',
             '.boot3': '`.boot3`, by `call B3_SEG:` (B3CALL)'}
    half3 = dict(half)
    for lab, sect in where.items():
        if sect == '.boot3':
            half3[lab] = sect
    macbad = []
    for f in kfiles:
        for sect, n, line in sections(f):
            m = MACPAT.search(line.split(';', 1)[0])
            if not m:
                continue
            macro, tgt = m.group(1), m.group(2)
            want, got = MACHALF[macro], half3.get(tgt)
            if got and got != want:
                macbad.append((f, n, macro, tgt, want, got))
    for f, n, macro, tgt, want, got in macbad:
        print("%s:%d: %s reaches %s, but %s is in %s"
              % (f, n, macro, REACH[want], tgt, got), file=sys.stderr)
    if macbad:
        sys.exit("os88ovlchk: %d call(s) into the boot overlay use the wrong "
                 "half's entry - the segment and the offset would come from "
                 "different sections (SPEC.md 2.5.3)" % len(macbad))
    print("os88ovlchk: every overlay call matches its target's half")

    # --- rule 2e: nothing in the WINDOW half is called after the mount ------
    # Rule 2d asks whether a call arrives. This asks whether it arrives IN
    # TIME, for the one ordering the tree actually writes down: `kmain` calls
    # `drv_boot_x`, which mounts a volume, and the mount takes the FAT window
    # and the buffers above it - so every `.ovl` byte is gone from that line
    # onward. Any OVLCALL below it is a call into a FAT table.
    #
    # THIS IS THE ONE THAT COST A BOOT. `xm_boot_x` is boot-only and was
    # registered as such, correctly, for the deadline the registry used to
    # have: it runs before spl_finish. It runs AFTER drv_boot, though - kmain
    # calls it on the next line - so the split put it in the half that is
    # already overwritten, and the machine mounted A:, far-called into the FAT
    # table, executed it, and unwound its own stack until sch_switch's canary
    # caught the wreckage several thousand instructions later. Nothing named
    # the overlay.
    #
    # Only kmain is scanned, and that is deliberate rather than a shortcut:
    # kmain is where the boot's ORDER is written, one call per line, and a
    # reachability answer for anything else is what tests/ovlrefs.txt's reason
    # column is for. A body reached from a runtime path is rule 2c's business.
    kfile = [f for f in kfiles if f.endswith('kernel.asm')]
    late = []
    # ...AND A BLOB BODY THAT ITSELF REACHES THE WINDOW is a window call by
    # proxy (size pass 4: kmain's pre-mount half is `kmain_o`, in `.boot2`, and
    # its OVLCALLs are not on kmain's own lines any more). A call to one after
    # the mount is the same defect one level down, so it is refused the same way.
    WINREF = re.compile(r'\b(?:OVLCALL|OVBCALL|OVSCALL)\s+\w+|\bcall\s+FAT_SEG:')
    BLOBC = re.compile(r'\b(?:SPLGATE1?|SPLCALLC?|BLOBCALL)\s+(\w+)')
    winbody = set()
    for f in kfiles:
        cur = None
        for sect, n, line in sections(f):
            m = LABEL.match(line)
            if m:
                cur = m.group(1) if sect == '.blob' else None
                continue
            if cur and WINREF.search(line.split(';', 1)[0]):
                winbody.add(cur)
    # THE ORDER LIVES IN TWO BODIES NOW: kmain's prologue far-calls kmain_o,
    # the blob half (SPEC.md 2.5.3.3), and it is kmain_o that calls drv_boot_x.
    # So the mount is looked for in EITHER, and a tree where it is in neither
    # is a refusal rather than a skip - the rule used to `continue` past a
    # kmain it could not parse, which would have passed silently the day the
    # line left kmain.
    found = False
    for f in kfile:
        lines = open(f, errors='replace').read().split('\n')
        for head in ('kmain:', 'kmain_o:'):
            try:
                kstart = next(i for i, l in enumerate(lines) if l.startswith(head))
            except StopIteration:
                continue
            mount = None
            for i in range(kstart + 1, len(lines)):
                if LABEL.match(lines[i]):
                    break
                if DRVBOOT.search(lines[i]):
                    mount = i
                    break
            if mount is None:
                continue
            found = True
            # ...and STOP at the body's own end, which is the next label in
            # column 0. Scanning to the end of the file instead reads the
            # resident trampolines below it - `dsk_flop_add: OVLCALL
            # dsk_flop_add_x` was one (called from desk_init at MARK 20, long
            # before the mount; desk_init far-calls the body itself now). A rule about ORDER has to stop where
            # the ordered code does.
            for i in range(mount + 1, len(lines)):
                if LABEL_DOT.match(lines[i]):
                    break
                m = OVLCALL.search(lines[i].split(';', 1)[0])
                if m:
                    late.append((f, i + 1, m.group(1)))
                m = BLOBC.search(lines[i].split(';', 1)[0])
                if m and m.group(1) in winbody:
                    late.append((f, i + 1, m.group(1) + ' (a blob body that reaches .ovl)'))
    if not found:
        sys.exit("os88ovlchk: no `drv_boot_x` call found in kmain or kmain_o - "
                 "rule 2e cannot say what runs after the first mount, so it "
                 "refuses rather than passing (SPEC.md 2.5.3)")
    for f, n, sym in late:
        print("%s:%d: OVLCALL %s is AFTER the first mount (drv_boot_x, or "
              "hb_probe_x where it comes first) - the mount has "
              "already taken the FAT window those bytes are in"
              % (f, n, sym), file=sys.stderr)
    if late:
        sys.exit("os88ovlchk: %d call(s) into .ovl run after the mount - move "
                 "the body to .boot2, which lives until spl_finish (SPEC.md "
                 "2.5.3)" % len(late))
    print("os88ovlchk: no .ovl body is called after the first mount")

    # --- rule 1: cold code's DATA lives in .text ----------------------------
    # Same argument as the CS check and the same kind of invariant: DS still
    # names KERNEL_SEG in cold code, so a `db`/`dw` inside .cold is addressed
    # at the wrong segment by every reader of it.  The whole kernel satisfies
    # this (0 across seven cold modules), which is what makes it a refusal.
    #
    # It is worth checking mechanically because the tell is easy to miss BY
    # EYE: NASM does not require a colon on a label, so `desk_pdisk dw
    # ico_disk32` does not look like a label at a glance and a scan keyed on
    # `name:` walks straight past it.  Moving desk.inc cold took seven such
    # lines with it; DS then read the icon pointers out of .text at the cold
    # offsets, and the machine jumped into the weeds on the first click on a
    # drive zone - with the gfx lock held, so it froze rather than faulting.
    # The comment sitting above those very lines had predicted it: "a zero
    # [desk_pdisk] draws the interrupt vector table as an icon".
    #
    # .boot2 is again exempt, and for the same reason: the overlay's data rides
    # WITH it, so fdd_mbit, drvp_sbbase and ovl_font_bits all belong there.
    DATA = re.compile(r'^\s*(?:[A-Za-z_]\w*:?\s+)?(?:d[bwdq]|times|res[bwdqt])\b',
                      re.I)
    d_bad = []
    for f in kfiles:                     # kernel/ only - see the note above
        for sect, n, line in sections(f):
            if sect == '.cold' and DATA.match(line):
                # ...and a MODULE's data is its header and nothing else
                # (SPEC.md 2.8): that block is read through ES by the loader,
                # never through DS by the module, so it is the one legitimate
                # `dw` on the far side of a boundary. mod_hdr_ok below is what
                # proves it stops there.
                d_bad.append((f, n, line.strip()[:60]))
    for f, n, src in d_bad:
        print("%s:%d: data in .cold: %s" % (f, n, src), file=sys.stderr)
    if d_bad:
        sys.exit("os88ovlchk: %d data directive(s) in .cold - SPEC.md 2.6 "
                 "rule 1 (data stays in .text)" % len(d_bad))
    print("os88ovlchk: no data in .cold")

    # --- ...and `.mega`'s data is READ-ONLY and read through CS --------------
    # The CS rule above lets `.mega` carry its own tables and strings; this is
    # the other half. DS is the kernel's data selector in `.mega` exactly as in
    # `.cold`, so a label defined there and named WITHOUT a CS override is read
    # at the right offset in the wrong segment. Every reference to a `.mega`
    # data label must be in `.mega` and either inside `[cs:...]` or an offset
    # loaded into a register for a CS-reading routine (`mov si, msg`).
    # ...and the REAL-MODE region's (`; ovlchk: real mode`, above) is neither:
    # its data is the COPY's, written and read with DS = CS below 1MB, and the
    # protected-mode code that fills that copy names those labels as OFFSETS
    # into a claim's selector, never as `.mega`'s own bytes
    rmlines = {}
    for f in kfiles:
        rm, s = False, set()
        for sect, n, line, raw in sections_raw(f):
            if 'ovlchk: end real mode' in raw:
                rm = False
            elif 'ovlchk: real mode' in raw:
                rm = True
            if rm:
                s.add(n)
        rmlines[f] = s
    mdata = {}
    for f in kfiles:
        pend = None
        for sect, n, line in sections(f):
            if sect != '.mega' or n in rmlines[f]:
                pend = None
                continue
            m = re.match(r'^([A-Za-z_]\w*)(:?)\s*(.*)$', line)
            if m and m.group(1).lower() not in ('times',) and \
                    not re.match(r'^(?:d[bwdq]|res[bwdq]|equ)\b', m.group(1), re.I):
                rest = m.group(3).strip()
                if re.match(r'^(?:d[bwdq]|times)\b', rest, re.I):
                    mdata[m.group(1)] = (f, n)
                    pend = None
                elif not rest and m.group(2):
                    pend = (m.group(1), f, n)
                else:
                    pend = None
                continue
            if pend and line.strip():
                if DATA.match(line):
                    mdata[pend[0]] = (pend[1], pend[2])
                pend = None
    # ...AND THE RUNG'S OWN DATA (`; ovlchk: rung data` to `; ovlchk: end rung
    # data`): read in REAL mode, before the switch, through a segment register
    # loaded with `.mega`'s RUNG paragraph (MEGA_RAM) - mega_enterf's refusal
    # toast (kern_mega size pass 2), whose lines toast_show COPIES before
    # mega_rung gives the rung to the heap. Neither DS nor CS names them, so
    # the only reference allowed is an OFFSET load (`mov reg, label`), and the
    # code that loads one also loads the rung's segment beside it
    rungdata = {}
    for f in kfiles:
        rd = False
        for sect, n, line, raw in sections_raw(f):
            if 'ovlchk: end rung data' in raw:
                rd = False
                continue
            if 'ovlchk: rung data' in raw:
                rd = True
                continue
            if rd:
                if sect != '.mega':
                    sys.exit("%s:%d: `ovlchk: rung data` outside .mega" % (f, n))
                m = re.match(r'^([A-Za-z_]\w*):?\s+d[bw]\b', line, re.I)
                if m:
                    rungdata[m.group(1)] = (f, n)
                    mdata.pop(m.group(1), None)
    rd_bad = []
    if rungdata:
        rnames = re.compile(r'\b(' + '|'.join(map(re.escape, rungdata)) + r')\b')
        for f in kfiles:
            for sect, n, line in sections(f):
                for mm in rnames.finditer(line):
                    lab = mm.group(1)
                    if re.match(r'^\s*' + re.escape(lab) + r'\b', line) or \
                            re.match(r'^\s*%', line):
                        continue
                    if not re.match(r'^\s*mov\s+\w+\s*,\s*' + re.escape(lab) + r'\s*$', line, re.I):
                        rd_bad.append((f, n, lab, line.strip()[:60]))
    for f, n, lab, src in rd_bad:
        print("%s:%d: `.mega` rung data `%s` named other than as an offset: %s"
              % (f, n, lab, src), file=sys.stderr)
    if rd_bad:
        sys.exit("os88ovlchk: %d reference(s) to the rung's data are not "
                 "offset loads" % len(rd_bad))
    md_bad = []
    if mdata:
        names = re.compile(r'\b(' + '|'.join(map(re.escape, mdata)) + r')\b')
        for f in kfiles:
            for sect, n, line in sections(f):
                for mm in names.finditer(line):
                    if re.match(r'^\s*' + re.escape(mm.group(1)) + r'\b', line):
                        continue                # the definition
                    if re.match(r'^\s*%', line):
                        continue                # assembly-time arithmetic
                    ok = sect == '.mega' and (
                        re.search(r'\[\s*cs\s*:[^\]]*\b' + re.escape(mm.group(1)) + r'\b', line, re.I)
                        or re.match(r'^\s*mov\s+\w+\s*,\s*' + re.escape(mm.group(1)) + r'\b', line, re.I))
                    if not ok:
                        md_bad.append((f, n, mm.group(1), line.strip()[:60]))
    # ...and the mirror: a `[cs:x]` in `.mega` reads `.mega`'s bytes at x's
    # offset, so x must BE `.mega`'s. `mov ds, [cs:k_dsel]` is the idiom this
    # catches - right in `.text`, where CS is the kernel's, and a read of
    # whatever `.mega` holds at that offset once the routine moves.
    for f in kfiles:
        for sect, n, line in sections(f):
            if sect != '.mega' or n in rmlines[f]:
                continue
            for mm in re.finditer(r'\[\s*cs\s*:\s*([A-Za-z_]\w*)', line, re.I):
                lab = mm.group(1)
                if where.get(lab) != '.mega' and lab not in mdata:
                    md_bad.append((f, n, lab, line.strip()[:60]))
    for f, n, lab, src in md_bad:
        print("%s:%d: .mega reads `%s` through CS, but it is not .mega's: %s"
              % (f, n, lab, src) if lab not in mdata else
              "%s:%d: .mega data `%s` read without CS: %s" % (f, n, lab, src),
              file=sys.stderr)
    if md_bad:
        sys.exit("os88ovlchk: %d reference(s) to .mega data not through CS"
                 % len(md_bad))
    print("os88ovlchk: .mega data is read through CS (%d labels)" % len(mdata))
    print("os88ovlchk: .mega rung data is named only as offsets (%d labels)"
          % len(rungdata))

    # --- and a module's data is its HEADER, at its head, and nothing else ---
    # A module (SPEC.md 2.8) runs with CS = a heap claim and DS = KERNEL_SEG,
    # so rule 1 binds it exactly as it binds .cold - with ONE exception, which
    # is the 14-byte header plus its entry table: those bytes are read through
    # ES by mod_need, never through DS by the module, and they have to be at
    # offset 0 because that is where the loader looks.
    #
    # So the check is positional rather than absolute: data before the first
    # instruction is the header, and data after it is the bug rule 1 describes.
    # Without this the module sections would be the one place in the kernel
    # where a stray `dw` is not refused by anything.
    # **THIS CHECK IS GONE, and SPEC.md 2.8.6 is why.** A module may now carry
    # its own strings, so `db` past the header is the new normal rather than
    # the bug it was - and the paragraph above describes what that costs. What
    # replaces it is narrower and still catches the thing that actually goes
    # wrong: **`lodsb` in a module image**.
    #
    # The failure a module's data can produce is one-sided. Nothing can read
    # module data too EARLY (the image is loaded before anything far-calls
    # into it) and nothing can read it from the wrong OFFSET (one assembly
    # fixes both ends). What is left is reading it through the wrong SEGMENT -
    # DS, which is KERNEL_SEG - and the one instruction that does that without
    # naming a segment is `lods`. It is also exactly the instruction somebody
    # reaches for when writing a string copier, which is what a module's data
    # is for. `mov al, [cs:si]` is the spelling that works.
    #
    # `movs`, `stos`, `cmps` and `scas` are NOT refused: all four take an
    # explicit pointer setup that a module already has to get right for other
    # reasons, and every use of them in the tree's modules is over a heap
    # claim or LOW_SEG rather than over the image (clo_keepboot, clo_fin,
    # clo_issrc, clo_zerohdr). Refusing them would refuse correct code.
    #
    # **ONE WAIVER, on the line itself: `; ovlchk: lods DS = <what>`.** It is
    # for a body that is COPIED OUT of its image before it runs, with the
    # kernel gone and DS set to something that is not KERNEL_SEG at all -
    # kds_expand, in the kern_dos handoff stub, where DS:SI IS the packed
    # stream. Spelling those reads `mov al, [si]` / `inc si` cost the stub
    # two bytes a site and four a word. The marker names the segment, which
    # is the whole of what `cs lodsb` buys the lines this check lets through.
    LODS = re.compile(r'^\s*(?:[A-Za-z_]\w*:\s*)?(?:rep\w*\s+)?lods[bwd]?\b',
                      re.I)
    LODS_OK = re.compile(r';.*\bovlchk:\s*lods\s+DS\s*=\s*\S', re.I)
    m_bad = []
    for f in kfiles:
        for sect, n, line, raw in sections_raw(f):
            if sect in MODS and LODS.match(line) and not LODS_OK.search(raw):
                m_bad.append((f, n, sect, line.strip()[:50]))
    for f, n, sect, src in m_bad:
        print("%s:%d: lods in %s reads DS:SI, which is the KERNEL: %s"
              % (f, n, sect, src), file=sys.stderr)
    if m_bad:
        sys.exit("os88ovlchk: %d lods in a module image - SPEC.md 2.8.6 (a "
                 "module's own data is CS-relative: mov al, [cs:si])"
                 % len(m_bad))
    print("os88ovlchk: no module image reads its data through DS")

    # --- ...and the OTHER way to read module data through DS -----------------
    # The `lods` check above is the whole of what this file used to say about
    # SPEC.md 2.8.6, and it is blind to the two failures that actually happen
    # when a body of strings moves into an image:
    #
    #   * a MISSING `cs:` on a table read - `mov si, [si + cp_vidnam]` reads
    #     the KERNEL image at that offset and letters whatever is there;
    #   * a MISSING staging call - `mov si, cp_s_vcap` hands `font_run` a
    #     pointer that is correct in the IMAGE and nonsense in KERNEL_SEG.
    #
    # Neither moves a byte, both assemble, and both draw rubbish on a page a
    # user opens. Proven rather than asserted: deleting one `call cp_stage`
    # and one `cs:` from ctrl.inc left `kernsize` byte-for-byte identical and
    # every check in this file passing. That is the safety net this batch
    # exists to put under a 26-site hand review, and both halves are here.
    #
    # **Half 1 is universal.** A memory operand naming module data must carry
    # a `cs:`. There is no correct way to write that operand without one, in
    # any image, so this needs no registration and has no false positives.
    #
    # **Half 2 is per image, and needs the image to be written for it.** A
    # pointer LOAD (`mov si, <label>`) is indistinguishable from correct code
    # until you know what happens to SI, which is dataflow this cannot do. So
    # the rule is turned round: an image registers the macro that DEFINES a
    # string and the macros that READ one, and then a string label may appear
    # only at its own definition, inside another data directive or `equ` in
    # the same image, or as an argument of one of those macros. A bare
    # `mov si, cp_s_*` fails the build. It is a construction rule rather than
    # an analysis, which is why it is exact.
    #
    # **`.modl` (DISKOPS.DRV) and `.modf` (FORMAT.DRV) are NOT registered**, and
    # so get half 1 only. They predate this and read their strings with a bare
    # `mov si, clo_s_x` / `call clo_cat` in 26 and 10 places, in shapes a
    # next-line rule cannot express (`jmp .tail` reaches the composer four
    # lines later; a conditional pair stages at the join). Registering them
    # means converting those sites to a macro of their own - worth doing, and
    # not on the back of a change to a different image.
    # The colon is OPTIONAL, as it is to nasm: `kbm_tab     db ...` is a label
    # too. Requiring one left 35 image data labels out of the map - `.boot3m`'s
    # kbm_tab, `.modu`'s 25 sd_*, `.modc`'s 8 sc_* and `.modh`'s hbm_knk - so
    # `.boot3m` joining MODS alone still let `mov al, [kbm_tab]` through
    # (BOOT3-PLAN wave 5, verifier round 1; demonstrated both ways). All 35
    # were already read through CS, so widening it found nothing in the tree.
    MODDEF  = re.compile(r'^\s*([A-Za-z_]\w*)(?::\s*|\s+)(?:times\s+\S+\s+)?'
                         r'(?:d[bwdq]|res[bwdqt])\b', re.I)
    ISDATA  = re.compile(r'^\s*(?:[A-Za-z_]\w*:)?\s*(?:times\s+\S+\s+)?'
                         r'(?:d[bwdq]|res[bwdqt])\b', re.I)
    ISEQU   = re.compile(r'^\s*[A-Za-z_]\w*\s+equ\b', re.I)
    WORD    = re.compile(r'\b([A-Za-z_]\w*)\b')
    # per image: the macro that DEFINES one of its strings, and the macros
    # that READ one.  An image absent from here gets half 1 only.
    MODSTAGE = {'.modc': {'def': ('CPS',),
                          'use': ('CPSTAGE', 'CPSTAGEX', 'CPSTAGEN',
                                  'CPOFF')}}

    mdata = {}                       # module string/table label -> its section
    for f in files:
        for sect, n, line in sections(f):
            if sect not in MODS:
                continue
            m = MODDEF.match(line)
            if m:
                mdata[m.group(1)] = sect
                continue
            reg = MODSTAGE.get(sect)
            if reg:
                for d in reg['def']:
                    m = re.match(r'^\s*%s\s+([A-Za-z_]\w*)\s*,' % d, line)
                    if m:
                        mdata[m.group(1)] = sect
    for lab, (sect, is_data, _k) in pasted.items():
        if sect in MODS and is_data:
            mdata[lab] = sect        # cpc_sig, cpc_buf, ... pasted into .modc
    # the image HEADER is the one exception SPEC.md 2.8 carves out: mod_need
    # reads it through ES, at offset 0, before the image is ever entered.
    for k in [k for k in mdata if k.endswith('_hdr')]:
        del mdata[k]

    # --- half 3: a MODULE BSS accessor must carry cs: in the image arm -----
    # docs/plans/MODULE-SELFCONTAIN-PLAN.md 3. A module's own bss lives in the
    # tail of its heap claim, so it is reached through CS - but it is reached
    # through a REGISTER (`[cs:bx+FCP_FSRC]`) and not by label, and half 1
    # above only sees operands that NAME module data. So half 1 structurally
    # cannot cover it, and neither can the row: with the prefix dropped the
    # module reads and writes the same WRONG address consistently, so a copy
    # still "works" while scribbling on KERNEL_SEG. That was DEMONSTRATED and
    # not feared - `fcpsmall` passes with `cs:` removed from both accessors.
    #
    # The construction rule instead: a file that emits into a `.mod?b` section
    # declares its accessors as `%define NAME(x) [...]`, and one inside the
    # IMAGE arm must name CS. It is exact because there is no correct way to
    # write that operand otherwise.
    a_bad, b_mis = [], []
    for f in files:
        secs = [sect for sect, _n, _l in sections(f)]
        if not any(s.endswith('b') and s[:-1] in MODS for s in secs):
            continue
        arm = None                      # None outside, True inside the image arm
        for _sect, n, line in sections(f):
            t = line.lstrip()
            m = re.match(r'%(ifdef|ifndef)\s+(\w+)', t)
            if m:
                arm = (m.group(1) == 'ifdef') if m.group(2).endswith('_MOD') else None
                continue
            if t.startswith('%else'):
                arm = (not arm) if arm is not None else None
                continue
            if t.startswith('%endif'):
                arm = None
                continue
            m = re.match(r'%define\s+\w+\([^)]*\)\s*(\[.*)', t)
            if m and arm and 'cs:' not in m.group(1):
                a_bad.append((f, n, t[:60]))
    for f, n, src in a_bad:
        print("%s:%d: a module-bss accessor in the image arm must name CS: %s"
              % (f, n, src), file=sys.stderr)
    # ...and the accessor has to be pointed at a label that really IS in the
    # image's bss. A label left in `.bss` and read through one is the SAME
    # silent corruption the other way round - the image reads KERNEL_SEG at an
    # offset that belongs to something else - and it happened while this wave
    # was being built, to twelve labels at once, caught by a hand check and by
    # nothing else. This is that hand check, kept.
    for f in files:
        where = {}
        for sect, n, line in sections(f):
            m = re.match(r'^(\w+):', line)
            if m:
                where[m.group(1)] = sect
        src = open(f, encoding='utf-8', errors='replace').read()
        for acc in set(re.findall(r'%define\s+(\w+)\([^)]*\)\s*\[cs:', src)):
            for lab in set(re.findall(r'\b%s\(\s*(\w+)' % acc, src)):
                if lab in where and not (where[lab].endswith('b')
                                         and where[lab][:-1] in MODS):
                    b_mis.append((f, lab, acc, where[lab]))

    for f, lab, acc, sect in b_mis:
        print("%s: %s is read with %s() but defined in %s, not a module bss"
              % (f, lab, acc, sect), file=sys.stderr)
    if b_mis:
        sys.exit("os88ovlchk: %d label(s) are read through a module-bss "
                 "accessor but live in the KERNEL - the image would read "
                 "KERNEL_SEG at an offset that belongs to something else, "
                 "consistently, which looks like working code "
                 "(docs/plans/MODULE-SELFCONTAIN-PLAN.md 3)" % len(b_mis))
    if a_bad:
        sys.exit("os88ovlchk: %d module-bss accessor(s) do not name CS in the "
                 "image arm - docs/plans/MODULE-SELFCONTAIN-PLAN.md 3 (a "
                 "module's bss is the tail of its heap claim, so it is "
                 "CS-relative; without the prefix the image reads and writes "
                 "the same wrong address in KERNEL_SEG consistently, which "
                 "looks like working code)" % len(a_bad))
    print("os88ovlchk: every module-bss accessor names CS in the image arm")
    d_bad = []
    for f in files:
        for sect, n, line in sections(f):
            names = [w for w in WORD.findall(line) if w in mdata]
            if not names:
                continue
            if MODDEF.match(line) and MODDEF.match(line).group(1) in mdata:
                continue                       # the definition itself
            if sect in MODS and (ISDATA.match(line) or ISEQU.match(line)):
                continue                       # a table or an equ in the image
            reg = MODSTAGE.get(sect)
            if reg:
                mm = re.match(r'^\s*(%s)\s+([A-Za-z_]\w*)'
                              % '|'.join(reg['def'] + reg['use']), line)
                if mm and mm.group(2) in mdata:
                    continue                   # a sanctioned macro
            # half 1: a memory operand over module data must name CS
            if CSMEM.search(line):
                continue
            for w in names:
                if reg is None and not re.search(r'\[[^]]*\b%s\b' % w, line):
                    continue          # unregistered image: half 1 only, and
                                      # this is a pointer LOAD rather than a
                                      # memory operand over the image
                if w in TOASTLABELS and not re.search(r'\[[^]]*\b%s\b' % w, line):
                    continue          # a TOAST's argument, loaded as a
                                      # pointer: toast_show reads it through
                                      # ES:SI and copies it (SPEC.md 59.3),
                                      # so DS staging is not its question.
                                      # Read THROUGH (a memory operand), it
                                      # still has to name CS, as above
                d_bad.append((f, n, sect, w, line.strip()[:56]))
    for f, n, sect, w, src in d_bad:
        print("%s:%d: %s is %s data read through DS: %s" % (f, n, w, sect, src),
              file=sys.stderr)
    if d_bad:
        sys.exit("os88ovlchk: %d module-data reference(s) do not name CS or a "
                 "registered stager - SPEC.md 2.8.6 (an image's own data is "
                 "CS-relative, and a pointer to it must be staged before "
                 "anything reads it through DS)" % len(d_bad))
    print("os88ovlchk: every module-data reference names CS or a registered "
          "stager (%d symbols)" % len(mdata))

    # --- and no TAIL CALL to a cw_ shim -------------------------------------
    # A cw_ shim is `call <target>` / `retf`: it exists to turn a far CALL
    # from cold code into a near call plus a far return.  Reaching it with a
    # `jmp` instead leaves no far frame, so the shim's `retf` pops the
    # JUMPING routine's near return address as CS:IP - a wild jump into
    # whatever segment that word happens to name.
    #
    # It is easy to write by accident, because a near tail call
    # (`jmp gfx_xor_fill`) is an ordinary idiom in this kernel and the
    # conversion to a shim looks mechanical.  desk_zone_hilite ended that way
    # and froze the machine on the first click on a drive zone, with the gfx
    # lock held; and drv_task's `.die` did the same and got away with it only
    # because task_exit never comes back.  Neither is visible to the near-call
    # check above: both ARE far transfers, which is exactly what it wants.
    JSHIM = re.compile(r'\bjmp\s+(?:far\s+)?\w+\s*:\s*cw_(\w+)')
    j_bad = []
    for f in files:
        for sect, n, line in sections(f):
            m = JSHIM.search(line)
            if m:
                j_bad.append((f, n, m.group(1)))
    for f, n, tgt in j_bad:
        print("%s:%d: jmp to cw_%s - a shim ends in retf, so this pops a near "
              "frame as CS:IP" % (f, n, tgt), file=sys.stderr)
    if j_bad:
        sys.exit("os88ovlchk: %d tail call(s) to a cw_ shim - use call + ret"
                 % len(j_bad))
    print("os88ovlchk: no tail call reaches a cw_ shim")

    # --- and .lowbss / .vgabuf are reached through SS or ES, never DS -------
    # SPEC.md 2.1: those two sections are in LOW_SEG and VGABUF_SEG and DS is
    # KERNEL_SEG for all kernel code, so a BARE reference to a symbol declared
    # in either reads the kernel's own image at that offset.  It assembles
    # cleanly and runs wrong, which is the whole family this file exists for.
    #
    # `.vgabuf` is here for SPEC.md 39.22's reason and is not a special case:
    # it is a rung of its own above `.lowbss` and is just as unreachable
    # through DS, so the same rule binds it.
    #
    # THE EXEMPTION IS A BANK, AND IT NAMES ITS SEGMENT - which is the whole
    # of why it names one.  A routine may point DS at one of these segments
    # for a hot loop (vga_blit_prow does, so its table costs no override byte
    # a pixel), and inside such a bank the bare reference is the correct one
    # FOR THAT SEGMENT ONLY.  `; ovlchk: DS = VGABUF_SEG` opens one and
    # `; ovlchk: DS restored` closes it.
    #
    # A bank that exempted EVERYTHING would be blind in precisely the place
    # the hazard is: SPEC.md 39.22 moved two buffers out of `.lowbss` into
    # `.vgabuf` and left three `.lowbss` words being read inside the decoder's
    # bank, each of which needed an `ss:` it had never needed before.  So the
    # symbol carries the segment its section lives in and the bank is checked
    # against it - inside a VGABUF_SEG bank a bare `.vgabuf` word is right and
    # a bare `.lowbss` word is the bug.
    SECT_SEG = {'.lowbss': 'LOW_SEG', '.vgabuf': 'VGABUF_SEG'}
    lb = {}
    for f in kfiles:
        for sect, n, line in sections(f):
            if sect not in SECT_SEG:
                continue
            m = RESERVE.match(line)
            if m:
                lb[m.group(1)] = SECT_SEG[sect]
    # `\b` on both sides so `vid_rowtab` does not match `vid_rowtab2` and
    # `font_zero` does not match inside `xfont_zero`.
    MEMREF = re.compile(r'\[\s*(?:(\w\w)\s*:)?([^\]]*)\]')
    OPEN = re.compile(r';\s*ovlchk:\s*DS\s*=\s*(\w+_SEG)\b', re.I)
    SHUT = re.compile(r';\s*ovlchk:\s*DS\s+restored\b', re.I)
    l_bad = []
    for f in files:
        low, opened_at = False, 0
        for n, raw in enumerate(open(f), 1):
            if OPEN.search(raw):
                if low:
                    l_bad.append((f, n, '(nested)', 'a DS bank inside a DS bank'))
                low, opened_at = True, n
            elif SHUT.search(raw):
                if not low:
                    l_bad.append((f, n, '(unopened)', 'DS restored, never banked'))
                low = False
        if low:
            l_bad.append((f, opened_at, '(unclosed)',
                          'a DS bank with no "DS restored"'))
    for f in files:
        bank = None                  # the segment DS is banked to, if any
        for sect, n, line, raw in sections_raw(f):
            m = OPEN.search(raw)
            if m:
                bank = m.group(1).upper()
            elif SHUT.search(raw):
                bank = None
            if sect in SECT_SEG:
                continue             # the declarations themselves
            for m in MEMREF.finditer(line):
                seg = (m.group(1) or '').lower()
                if seg in ('ss', 'es', 'cs'):
                    continue
                for w in WORD.findall(m.group(2)):
                    if w not in lb or lb[w] == bank:
                        continue
                    l_bad.append((f, n, w, 'reached without ss: or es:'
                                  if bank is None else
                                  'is %s, but DS is banked to %s here'
                                  % (lb[w], bank)))
    for f, n, sym, why in l_bad:
        print("%s:%d: %s - %s (SPEC.md 2.1/39.22)" % (f, n, sym, why),
              file=sys.stderr)
    if l_bad:
        sys.exit("os88ovlchk: %d .lowbss/.vgabuf finding(s) - SPEC.md 2.1 "
                 "(LOW_SEG and VGABUF_SEG are reached through SS or ES)"
                 % len(l_bad))
    print("os88ovlchk: every .lowbss/.vgabuf reference names SS or ES "
          "(%d symbols)" % len(lb))

    # --- and a routine's RETURN KIND matches how it is called ---------------
    # `ret` pops two bytes and `retf` pops four.  Get it the wrong way round
    # and the machine does not fault: it resumes at whatever the next word on
    # the stack happens to name, which on a task stack is live data.  Nothing
    # else here can see it - the near-call check above is about the CALL's
    # displacement and says nothing about the RETURN.
    #
    # It became checkable, and necessary, when SPEC.md 2.6.1 deleted 84 of the
    # `Xf_: call Y_x / retf` thunks by giving the body a `retf` of its own.
    # That is a 340-byte saving and one keystroke away from a wild jump: a
    # future near `call Y_x` from inside the same segment assembles perfectly
    # and returns into nowhere.  This is the rule that refuses it, and it
    # caught two real ones the first time it ran (two bodies had a SECOND
    # thunk nobody had noticed).
    #
    # A proc is classified by the return instructions inside its extent - from
    # its label to the next top-level one.  Anything mixed, or holding an
    # `iret`, is not classified and not judged: an interrupt handler and a
    # dual-entry routine are both legitimate and neither is this rule's
    # business.  An INDIRECT call (`call bx`, a `dw` table) is invisible here
    # exactly as it is to the near-call check, and stays a review rule.
    #
    # A ROUTINE THAT ENDS ON THE SHARED EPILOGUE LADDER STILL RETURNS.  The
    # ladder (kernel.asm, `kret_*` in .text, `kretc_*`/`kretfc_*` in .cold) is
    # reached by a tail `jmp`, so its rungs' `ret`/`retf` sit outside the
    # routine's extent and RETI saw nothing at all: 140 routines in kernel/
    # reach a rung and 135 of them were UNCLASSIFIED, which is neither arm of
    # the rule firing rather than the rule passing.  LADJ reads the rung's own
    # name - `kretfc_*` is the far ladder and returns `retf`, `kret_*` and
    # `kretc_*` are the near ones - so a converted routine keeps exactly the
    # coverage its `ret` had.  Nothing else about the ladder is this rule's
    # business: the DEPTH is `tools/stkbalance.py` and the pop ORDER is
    # `t_asmrules.crossed_pops`, and neither of those can see a return KIND.
    LADJ = re.compile(r'^\s*jmp\s+(kretf?c?_[a-z]{2})\s*(?:;.*)?$', re.I)
    RETI = re.compile(r'^\s*(?:[A-Za-z_.]\w*:\s*)?(ret|retf|retn|iret)\b', re.I)
    TOPL = re.compile(r'^([A-Za-z_]\w*):')
    FARC = re.compile(r'\bcall\s+(?:far\s+)?\w+\s*:\s*([A-Za-z_]\w*)')
    NRC  = re.compile(r'\bcall\s+(?:near\s+)?([A-Za-z_]\w*)\s*$')
    # BLOBCALL is `push cs` + a near call: a FAR frame, so its target owns a
    # retf - and COLDCALL is the same two instructions inside `.cold`
    # (kernel.asm, docs/plans/ROM-PLAN.md 3.2), judged the same way
    # (TEXTCALL, the same in `.text`)
    BLOBF = re.compile(r'\b(?:BLOBCALL|COLDCALL|TEXTCALL|B3CALL|B2CALL)'
                       r'\s+([A-Za-z_]\w*)')
    #
    # A LABEL IS COLLECTED AS A LIST OF EXTENTS, NOT AS ONE.  `%ifdef
    # KERN_BIG` / `%else` is the ordinary shape for a routine whose small-
    # kernel answer is a refusing stub, so `X_x` is TWO extents in one file -
    # and this used to keep one entry per label, `rets[cur] = seen`, so
    # whichever arm came last in the file classified the label and the other
    # arm was never looked at.  osapi_drv_dlg_x is exactly that: `ret` in the
    # KERN_BIG body, `retf` in the stub, far-called from the resident
    # trampoline - and the stub's retf waved the shipped kernel's near return
    # through.  Merging the arms into one set is the WRONG repair and was
    # tried: kindof() already declines to judge a mixed extent, so merging
    # turns a reported defect into an unreported one.  Each definition is
    # classified on its own and a call is refused if ANY of them disagrees.
    #
    # ONE SHAPE IS DECLARED RATHER THAN JUDGED: a routine whose label line
    # carries `ovlchk: builds its own far frame` is near-called ON PURPOSE and
    # leaves by a RETF that consumes a frame it assembled itself - extmod.inc's
    # exk_go, whose call pushes the address of an inline `dw target` that
    # becomes the far return. Its extent is recorded unjudged, like a mixed
    # one, and the marker is the review rule: grep for it.
    FRAMEB = 'ovlchk: builds its own far frame'
    rets = {}
    for f in files:
        cur, seen = None, set()
        for sect, n, line, raw in sections_raw(f):
            m = TOPL.match(line)
            if m:
                if cur:
                    rets.setdefault(cur, []).append(seen)
                cur, seen = m.group(1), set()
                if FRAMEB in raw:
                    cur = None       # declared: not classified, not judged
            r = RETI.match(line)
            if r and cur:
                seen.add(r.group(1).lower())
            l = LADJ.match(line)
            if l and cur:
                seen.add('retf' if l.group(1).lower().startswith('kretfc_')
                         else 'ret')
        if cur:
            rets.setdefault(cur, []).append(seen)
    for lab, (_s, _d, kinds) in pasted.items():
        if kinds:
            rets.setdefault(lab, []).append(set(kinds))

    def kind1(r):
        if not r or 'iret' in r:
            return None
        if r == {'retf'}:
            return 'far'
        if r <= {'ret', 'retn'}:
            return 'near'
        return None                  # mixed: not this rule's business

    def kinds(lab):
        # every definition's classification, the unjudgeable ones dropped
        return set(k for k in map(kind1, rets.get(lab, ())) if k)

    r_bad = []
    for f in files:
        for sect, n, line in sections(f):
            for lab in FARC.findall(line) + BLOBF.findall(line.split(';', 1)[0]):
                if 'near' in kinds(lab):
                    r_bad.append((f, n, lab, 'far-called, ends in a NEAR ret'))
            m = NRC.search(line)
            if m and 'far' in kinds(m.group(1)):
                r_bad.append((f, n, m.group(1), 'near-called, ends in RETF'))
    for f, n, lab, why in r_bad:
        print("%s:%d: %s is %s" % (f, n, lab, why), file=sys.stderr)
    if r_bad:
        sys.exit("os88ovlchk: %d return-kind mismatch(es) - SPEC.md 2.6.1 (a "
                 "far entry ends in retf and is never near-called)" % len(r_bad))
    print("os88ovlchk: every return kind matches how the routine is called")

    # --- and no far TAIL JUMP into a far entry either -----------------------
    # The cw_ rule above covers ONE direction of two.  A cw_ shim is
    # `call X / retf` in `.text`, reached from `.cold`; the `.text` -> `.cold`
    # far entries (cpf_, fmf_, dwf_, dkf_, ldf_, drvf_, uif_, ...) are the
    # SAME two instructions pointing the other way, and reaching one with
    # `jmp SEG:entry` has the identical failure: the jump pushes nothing, so
    # the entry's `retf` pops the JUMPING routine's near return address as IP
    # and whatever sits above it on the stack as CS.  A wild jump, and the
    # JSHIM regex above never named these labels because it matches `cw_` only.
    #
    # A far tail jump IS correct from a routine that was itself far-entered:
    # then the far frame the `retf` consumes is the one its own caller pushed.
    # That is the whole exemption, and it is decided by the same `kinds()` map
    # the return-kind rule already builds - so a body must PROVE it is far
    # (`retf` and nothing else) to be allowed one.
    JFAR = re.compile(r'\bjmp\s+(?:far\s+)?\w+\s*:\s*([A-Za-z_]\w*)')
    t_bad = []
    for f in files:
        cur = None
        for sect, n, line in sections(f):
            m = TOPL.match(line)
            if m:
                cur = m.group(1)
            m = JFAR.search(line)
            if m and 'far' in kinds(m.group(1)) and kinds(cur) != {'far'}:
                t_bad.append((f, n, m.group(1), cur or '(file head)'))
    for f, n, tgt, cur in t_bad:
        print("%s:%d: jmp to %s - it ends in retf, and %s does not, so the "
              "retf pops a near frame as CS:IP" % (f, n, tgt, cur),
              file=sys.stderr)
    if t_bad:
        sys.exit("os88ovlchk: %d far tail call(s) into a retf entry from a "
                 "near-returning body - use call + ret" % len(t_bad))
    print("os88ovlchk: no far tail jump enters a retf body without a far frame")

    # --- and a BLOB entry ends in retf, whichever macro names it ------------
    # The rule above judges a call it can SEE. The blob's entries are reached
    # by an indirect far call - `mov word [spl_fp], X` / `call far [spl_fp]`,
    # inside SPLCALL / SPLCALL / SPLCALLC / SPLGATE1 / SPLGATE1 / SPLSTUB - and
    # the only textual trace of X at the site is an operand of a `mov`. So
    # FARC never matched one, and an entry that kept its near `ret` popped IP,
    # left CS on the stack, and returned into whatever the word above it named.
    #
    # Every entry in the tree happened to be a `call body / retf` trampoline,
    # so the hole was invisible until SPEC.md 2.5.3 started moving BODIES into
    # `.boot2` and naming them directly - which is the right shape (SPEC.md
    # 2.6.1: the body owns the far return and the thunk in the middle is
    # deleted) and is one keystroke from a wild return. It was written wrong
    # here first, twice, and neither nasm nor any other check in this file said
    # anything.
    #
    # The macro name is the whole signal and that is deliberate: a site says
    # `SPLGATE1 sched_init` and nothing else in the line is a call, so this is
    # the one place the target can be read at all.
    # OVLCALL is in here for the same reason as the rest: it is a FAR call, so
    # its target owes a `retf` exactly as a blob entry does. Leaving it out was
    # not hypothetical - the sweep that created `.ovl` moved 78 bodies and
    # this check stopped looking at every one of them.
    BLOBCALL = re.compile(r'^\s*(?:SPL(?:CALL|CALLC|GATE|GATE1|STUB)'
                          r'|OVLCALL)\s+([A-Za-z_]\w*)\s*$')
    b_bad = []
    for f in files:
        for sect, n, line in sections(f):
            m = BLOBCALL.match(line)
            if not m:
                continue
            if 'near' in kinds(m.group(1)):
                b_bad.append((f, n, m.group(1)))
    for f, n, lab in b_bad:
        print("%s:%d: %s is reached through `call far [spl_fp]` and ends in a "
              "NEAR ret" % (f, n, lab), file=sys.stderr)
    if b_bad:
        sys.exit("os88ovlchk: %d blob entry(ies) end in a near ret - every "
                 "SPLCALL/SPLCALL/SPLGATE target is entered with a FAR call, "
                 "so it ends in retf (SPEC.md 2.5.3, 2.6.1)" % len(b_bad))
    print("os88ovlchk: every blob entry ends in retf")



# =============================================================================
# THE APPLICATION PACKAGES, which the walk above does not reach (SPEC.md 68.10)
#
# A package that carries an overlay has the same hazard the kernel does and had
# no guard at all: `section .modc` code gets a CS of its own, so a near call
# from it to a resident label assembles cleanly - NASM emits a relative
# displacement, which is legal - and lands at that offset in the WRONG segment
# at run time. There is no crash to read and no message; the app simply stops.
#
# It is checked differently from the kernel half, and better: instead of a map
# saying which section each %included file lands in, this FOLLOWS the includes
# and carries the current section across them. That is what NASM actually does,
# so a file moved from `.text` into `.modc` by editing one %include line is
# reclassified with no second edit here - which matters, because the whole
# point of the overlay is that moving a subsystem out is a matter of moving its
# text.
#
# Each package is its own address space, so each gets its own label map: two
# packages may legitimately define the same wd_* label and neither can call the
# other's.
# A package listed here that is not in the tree is SKIPPED, not an error: a
# fork may carry one this branch does not, and the walk should still check the
# ones that are here. The count reported at the end is what was actually
# walked, so a skipped package cannot be mistaken for a checked one.
PKGS = ['apps/word/word.asm', 'apps/scribe/scribe.asm']


def expand(path, seen, defines=None):
    """The package's source with %include inlined, as NASM assembles it.

    %ifdef/%ifndef ARE FOLLOWED, but only as far as the stream itself proves
    them, and only in the direction that DROPS rows.  A guard symbol is in
    `defines` when a %define in the expansion put it there and no %undef took
    it out again; an %ifndef on such a symbol skips its body, and every other
    conditional - an %ifdef, an unknown symbol, an %if, an %elif - keeps its
    body exactly as this walk always has.  So a build-flag guard like
    `%ifdef SBDRAGOFF` is judged the way it was before this existed, and the
    one thing that changes is a file %included TWICE behind its own guard.

    apps/scribe/scribe.asm is why.  It pulls apps/os88img.inc in at the top for
    the IMG_* constants alone, behind `%define OS88IMG_CONSTS_ONLY`, and again
    inside `section .modc` for the code.  Without this the first copy's body -
    which the assembler never sees - is walked in `.text`, its labels take the
    `.modc` copy's classification, and the walk reports 21 `.text -> .modc`
    near calls that do not exist in the binary.  The alternative the comment
    below contemplates, deduping to the `.modc` copy, would guess where this
    reads.
    """
    if path in seen:
        return
    seen = seen | {path}
    if defines is None:
        defines = set()
    here = os.path.dirname(path)
    skip = []                           # one entry a conditional, True = drop
    for n, raw in enumerate(open(path, errors='replace'), 1):
        bare = raw.split(';')[0]
        m = re.match(r'\s*%(ifn?def|if\w*|else|endif|define|undef)\b\s*(\S*)',
                     bare)
        if m:
            word, sym = m.group(1), m.group(2)
            if word == 'endif':
                if skip:
                    skip.pop()
                continue
            if word == 'else':
                if skip:
                    skip[-1] = False    # never drop the second arm: only the
                continue                # proven-false %ifndef arm above does
            if word == 'ifndef':
                skip.append(sym in defines)
                continue
            if word.startswith('if'):   # %ifdef, %if, %ifmacro, ...
                skip.append(False)
                continue
            if any(skip):
                continue
            if word == 'define':
                defines.add(sym)
            elif word == 'undef':
                defines.discard(sym)
            continue
        if any(skip):
            continue
        m = re.match(r'\s*%include\s+"([^"]+)"', raw)
        if m:
            for cand in (os.path.join(here, m.group(1)),
                         os.path.join('apps', m.group(1))):
                if os.path.exists(cand):
                    for row in expand(cand, seen, defines):
                        yield row
                    break
            continue
        yield path, n, raw


def check_pkgs():
    bad = []
    walked = 0
    for pkg in PKGS:
        if not os.path.exists(pkg):
            continue
        walked += 1
        stream = list(expand(pkg, frozenset()))
        # one linear pass for the section each line lands in: a `section`
        # directive inside an include stays in force after it, exactly as it
        # does for NASM
        rows, cur = [], '.text'
        for f, n, raw in stream:
            line = raw.split(';')[0]
            m = re.match(r'\s*section\s+(\.\w+)(.*)', line)
            if m:
                cur = m.group(1)
                # A `.modc` ASSEMBLED PAST THE IMAGE IS NOT ANOTHER SEGMENT.
                # Word's part 1 (SPEC.md 68.10) is `section .modc
                # vstart=WD_P1ORG`: the loader lays it down at that offset of
                # the program's OWN segment, so a near call across is exactly
                # right and a far one would be the bug. vstart=0 - or none,
                # which NASM reads as the section's file position and every
                # module here spells 0 - is the overlay this walk guards.
                v = re.search(r'\bvstart\s*=\s*(\S+)', m.group(2))
                if cur == '.modc' and v and v.group(1) != '0':
                    cur = '.top'
                continue
            rows.append((cur, f, n, line))

        # ONLY `.modc` IS ANOTHER ADDRESS SPACE. A package is one flat binary
        # (SPEC.md 20.2) and tools/os88ovl.py cuts exactly one section off the
        # end of it, so `.text`, `.cold` and `.bss` are all the same CS and a
        # near call between them is correct. apps/os88ui.inc carries `.cold`
        # directives for the KERNEL's benefit (it is %included into a cold
        # block there) and those must not be read as a boundary here - without
        # this fold, 70 correct calls were reported.
        fold = lambda x: x if x == '.modc' else '.text'

        # A FILE %included TWICE was deduped here by keeping the LAST copy, on
        # the reasoning that the code-bearing include comes last. It does not
        # survive being tested: a file included into `.modc` FIRST and `.text`
        # second had its `.modc` rows dropped, and a real `.modc -> .text` near
        # call inside such a file was reported clean - a false negative, which
        # is the exact failure this whole walk exists to prevent. Nothing in
        # the tree needed it either: no file in a package's expansion is
        # included twice at all. So there is no dedup, and both copies of a
        # doubly-included file are judged in the section they actually land in.
        # If one is ever wanted again it must keep the `.modc` copy, not the
        # last one.

        where = {}
        for sect, f, n, line in rows:
            m = re.match(r'^([A-Za-z_]\w*):', line)
            if m:
                where[m.group(1)] = fold(sect)
        for sect, f, n, line in rows:
            for m in CALL.finditer(line):
                seg, tgt = m.group(1), m.group(2)
                if seg is not None:
                    continue            # `call far [vec]` is the way across
                t = where.get(tgt)
                if t is not None and t != fold(sect):
                    bad.append((f, n, '%s -> %s, near' % (fold(sect), t),
                                tgt, pkg))

        # ...AND PART 1'S HAZARD IS THE OTHER WAY ROUND. A near call into it is
        # right, but its CODE must never be handed to anybody as an address:
        # the kernel bounds every entry point a package gives it - a paint or
        # key proc, a worker, a relocation proc - by I_SIZE, and I_SIZE is the
        # region, which ends where part 1 begins (SPEC.md 68.10). So a `.top`
        # CODE label may appear only as a branch target. Its DATA labels are
        # fine anywhere: DS reaches them like any other byte of the segment.
        topcode = set()
        for sect, f, n, line in rows:
            m = re.match(r'^([A-Za-z_]\w*):?\s*(\S*)', line)
            if sect == '.top' and m and line[:1] not in ' \t' \
                    and m.group(2).lower() not in ('db', 'dw', 'dd', 'times',
                                                   'equ', 'resb', 'resw'):
                topcode.add(m.group(1))
        for sect, f, n, line in rows:
            body = re.sub(r'^[A-Za-z_]\w*:', '', line)
            if re.match(r'\s*times\b', body):
                continue        # a count: assembly-time arithmetic, not an
                                # address anybody is handed
            body = CALL.sub('', body)
            for w in re.findall(r'\b([A-Za-z_]\w*)\b', body):
                if w in topcode:
                    bad.append((f, n, 'part 1 code taken as an ADDRESS', w,
                                pkg))
    for f, n, why, tgt, pkg in bad:
        print("%s:%d: %s: %s  (%s)" % (f, n, why, tgt, pkg), file=sys.stderr)
    if bad:
        sys.exit("os88ovlchk: %d package reference(s) cross a section "
                 "boundary the wrong way - SPEC.md 68.10" % len(bad))
    if PKGS and not walked:
        sys.exit("os88ovlchk: none of the %d package(s) in PKGS is in the tree "
                 "- the package half of this gate checked nothing" % len(PKGS))
    print("os88ovlchk: %d package(s) keep every overlay call far" % walked)


# =============================================================================
# THE THIRD BOOT-ONLY HOME: rules B1-B9 (SPEC.md 2.9.15.4, BOOT3-PLAN 4.2)
# =============================================================================
# `.boot3` is KERNEL.SYS's last section: it is expanded by kz_all at the very
# end of stage 2 and given back at mem_unblob_x, so a body there is correct
# exactly while it is called AFTER the tail is expanded and BEFORE the drop -
# and nothing at run time checks either (0 resident bytes is the owner's rule:
# "guard them at build time"). These are those guards. They read SOURCE, as
# everything above does, with ONE model: a B3SECT block is `.boot3` (the arm
# every kernel is moving to; on a kernel without the section yet the fallback
# home's own rules above apply as well, the safe direction).
#
# Each rule has a break-it-on-purpose fixture in B3_FIXTURES below, run on
# every invocation (`b3_selftest`): a rule whose fixture stops failing fails
# the build, so a rule cannot go quiet by being edited.
#
# Registered exceptions are MARKERS on the raw line, so the reason sits beside
# the code it excuses: `; ovlchk: B3 hand-down - <why>` (rule B3) and
# `; ovlchk: B5 blob offset - <why>` (rule B5). Rule B1's exceptions are lines
# in tests/ovlrefs.txt, rule 2c's registry, which asks the same question.

B3_ROOTS = ('boot2_entry', 'read_run', 'kz_all', 'kz_hd', 'kz_expand',
            'spl_tick', 'spl_chrome', 'vid_detect', 'bvs_apply', 'spl_isr',
            'spl_anim')
B3_ROOTS_NEEDED = ('boot2_entry', 'kz_all', 'spl_tick')
B3_KDOS = 'kerndos/kdos.asm'
B3_KDLAYOUT = 'kerndos/kdlayout.inc'
B3CALL_RE = re.compile(r'^\s*B3CALL\s+([A-Za-z_]\w*)\s*$')
B2CALL_RE = re.compile(r'^\s*B2CALL\s+([A-Za-z_]\w*)\s*$')
# (not OVBCALL: its arms are OVLCALL and B3CALL, both far, and rule 2d holds
# it to its target's home - `.boot3` on kern_small, the model's build)
OTHERCALL = re.compile(r'^\s*(BLOBCALL|SPLCALLC?|SPLGATE1?|OVLCALL'
                       r'|OVSCALL|COLDCALL|TEXTCALL)\s+([A-Za-z_]\w*)\b')
B3STORE = re.compile(r'\bmov\s+(?:(?:byte|word|dword)\s+)?\[[^\]]*\]\s*,'
                     r'\s*(?:cs|B3_SEG|B3_RAM)\b'
                     r'|\bd[wd]\b[^;]*\b(?:B3_SEG|B3_RAM)\b', re.I)
B3WORD = re.compile(r'[A-Za-z_]\w*')
# the entry macros, whose arms nasm picks (by B3_ON and __?SECT?__) and which
# the rules judge by NAME at the expansion line rather than by their arms
B3ENTRY = ('B3CALL', 'B2CALL', 'BLOBCALL', 'OVLCALL', 'OVBCALL', 'OVSCALL',
           'SPLCALL', 'SPLCALLC', 'SPLGATE', 'SPLGATE1', 'COLDCALL',
           'TEXTCALL')
B3OVLCS = re.compile(r'\bmov\s+(?:(?:byte|word|dword)\s+)?\[[^\]]*\]'
                     r'\s*,\s*cs\b', re.I)
QUOTED = re.compile(r"'[^']*'|\"[^\"]*\"|`[^`]*`")
IFIDN = re.compile(r'^\s*%(el)?if(n?)idni?\s+([^,]*),\s*(.*?)\s*$')
B3LOADERSYM = re.compile(r'^(?:KZ_\w+|b2_\w+)$')
EXPLINE = re.compile(r'^\s*(?:[A-Za-z_]\w*:\s*)?(\w+)\b(.*)$')


def _b3_expander(files):
    """{macro: body lines} and an expander, for rules that must see what a
    macro EXPANDS TO in the section its expansion is in (main()'s mexpand,
    kept separate so the fixtures can drive these rules on a tree of their
    own)."""
    mlines = {}
    for f in files:
        macro = None
        for _s, _n, line, _r in _walk(f):
            m = MACRO_D.match(line)
            if m:
                macro = m.group(1)
                mlines[macro] = []
                continue
            if ENDMACRO_B.match(line):
                macro = None
                continue
            if macro:
                mlines[macro].append(line)
    paste = re.compile(r'%(\d+)\s*%\+\s*(\w+)')
    param = re.compile(r'%(\d+)')

    def expand(name, args, depth=0):
        out = []
        if depth > 8:
            return out

        def arg(i):
            i = int(i)
            return args[i - 1] if 0 < i <= len(args) else ''
        # `%ifidn %1, bvs` IS decidable here - the arguments are known - and
        # an arm it rejects is not part of this expansion (VSW_SWITCH's
        # `.boot3` call is bvs's alone, and CTRL.DRV expands it as vid). Any
        # other condition is the preprocessor's, and every arm is kept, which
        # is the safe direction for a rule that refuses what it sees
        stack = []                      # per %if: [this arm live, any taken]
        idn = re.compile(r'^\s*%(el)?if(n?)idni?\s+([^,]*),\s*(.*?)\s*$')
        for body in mlines.get(name, ()):
            body = paste.sub(lambda mm: arg(mm.group(1)) + mm.group(2), body)
            body = re.sub(r'%%\w+', ' ', body)
            body = param.sub(lambda mm: arg(mm.group(1)), body)
            st = body.strip()
            mi = idn.match(body)
            if mi:
                hit = (mi.group(3).strip() == mi.group(4).strip()) \
                    != (mi.group(2) == 'n')
                if mi.group(1):
                    if stack and stack[-1] is not None:
                        stack[-1] = [hit and not stack[-1][1],
                                     stack[-1][1] or hit]
                else:
                    stack.append([hit, hit])
                continue
            if re.match(r'%(?:el)?if', st):
                if st.startswith('%if'):
                    stack.append(None)  # undecidable: every arm kept
                continue
            if st.startswith('%else'):
                if stack and stack[-1] is not None:
                    stack[-1] = [not stack[-1][1], True]
                continue
            if st.startswith('%endif'):
                if stack:
                    stack.pop()
                continue
            if any(x is not None and not x[0] for x in stack):
                continue
            if body.lstrip().startswith('%') or SECT.match(body):
                continue
            mm = re.match(r'^\s*(\w+)\b(.*)$', body)
            if mm and mm.group(1) in mlines and mm.group(1) not in B3ENTRY:
                sub = [x.strip() for x in mm.group(2).split(',') if x.strip()]
                out += expand(mm.group(1), sub, depth + 1)
                continue
            out.append(body)            # (an entry macro stays a NAME, which
        return out                      # is how the rules judge one)
    return mlines, expand


def _b3_stream(files):
    """[(file, line, section, text, raw, macro)] for every line outside a
    %macro body, each macro expansion followed by the lines it expands to
    (`macro` names the expansion a line came from, '' for a written one)."""
    mlines, expand = _b3_expander(files)
    out = []
    cache = {}                          # (macro, args) -> its lines: MARK 7
    for f in files:
        inm = False
        for sect, n, line, raw in _walk(f):
            if '%' in line:
                if MACRO_B.match(line):
                    inm = True
                    continue
                if ENDMACRO_B.match(line):
                    inm = False
                    continue
            if inm:
                continue
            out.append((f, n, sect, line, raw, ''))
            mm = EXPLINE.match(line)
            if mm and mm.group(1) in mlines and not line.lstrip().startswith('%'):
                key = (mm.group(1), mm.group(2))
                got = cache.get(key)
                if got is None:
                    args = [x.strip() for x in mm.group(2).split(',')
                            if x.strip()]
                    got = cache[key] = expand(mm.group(1), args)
                mac = mm.group(1)
                out += [(f, n, sect, body, raw, mac) for body in got]
    return out


def boot3_rules(kfiles, root='.'):
    """Rules B1-B9 over `kfiles` (paths relative to `root`'s tree, as the
    walk keys them). Returns [(rule, file, line, message)].

    ONE PASS over the expanded stream for the line rules, with a cheap
    substring test in front of every regex: the stream is ~200k lines and
    almost none of them can be about `.boot3`, so the question that costs a
    byte scan is asked before the one that costs a match (the walk's own
    trick, above)."""
    bad = []
    rows = _b3_stream(kfiles)
    where = {}                          # label -> section, every definition
    alldefs = {}                        # label -> {every section defining it}
    altw = {}                           # label -> its non-kern_small section
    for f, n, sect, line, raw, _e in rows:
        c0 = line[:1]
        if c0.isalpha() or c0 == '_':
            m = LABEL.match(line)
            if m:
                where[m.group(1)] = sect
                alldefs.setdefault(m.group(1), set()).add(sect)
                if not _e:
                    a = _walk_alt(f).get(n)
                    if a:
                        altw[m.group(1)] = a
        if 'OSAPI_' in line:
            m = CELLDEF.match(line)
            if m:
                where[m.group(1)] = sect
    b3labs = {l for l, s in where.items() if s == '.boot3'}
    b3mlabs = {l for l, s in where.items() if s == '.boot3m'}
    blobish = ('.blob', '.boot2')
    named = b3labs | b3mlabs
    b3pat = re.compile(r'\b(?:' + '|'.join(sorted(map(re.escape, named)))
                       + r')\b') if named else None

    reg = set()
    regf = os.path.join(root, 'tests', 'ovlrefs.txt')
    if os.path.exists(regf):
        for ln in open(regf):
            ln = ln.split('#', 1)[0].strip()
            if ln:
                reg.add(ln.split()[0])
    post = set()                        # boot2.asm's labels past boot2_entry
    if os.path.exists(os.path.join(root, 'boot', 'boot2.asm')):
        after = False
        for _s, _n, line, _r in _walk('boot/boot2.asm'):
            m = LABEL.match(line)
            if m and m.group(1) == 'boot2_entry':
                after = True
            if after and m:
                post.add(m.group(1))

    body = {}                           # blob body -> [(file, line, text)]
    owner = None                        # ...the blob body this line is in
    b3own = None                        # ...the `.boot3` body
    winb3 = set()                       # `.boot3` bodies that reach `.ovl`
    for f, n, sect, line, raw, ex in rows:
        inb3 = sect == '.boot3'
        isblob = sect in blobish
        pre = line.lstrip().startswith('%')
        # the bodies, for B2's cone and B6's window question
        if isblob:
            text = line
            m = LABEL.match(line) if line[:1] not in ' \t.' else None
            if m:
                owner = m.group(1)
                body.setdefault(owner, [])
                text = line[m.end():]
            if owner:
                body[owner].append((f, n, text))
        else:
            owner = None
        hit = inb3 or (b3pat is not None and b3pat.search(line))
        if 'B3' in line or 'B2CALL' in line:
            hit = True
        if not hit and not ('B3_' in line):
            continue
        # --- B1: a reference into `.boot3` from anywhere but the blob or it
        if not inb3 and not isblob and not pre and b3pat is not None:
            code = line
            m = LABEL.match(code)
            if m:
                code = code[m.end():]
            code = QUOTED.sub("''", code)   # a string names nothing
            for w in b3pat.findall(code):
                if w in b3labs and w not in reg:
                    bad.append(('B1', f, n, "%s names `.boot3`'s %s - that "
                                "RAM is packed bytes before kz_all and the "
                                "heap's after mem_unblob; register what runs "
                                "it in between in tests/ovlrefs.txt"
                                % (sect, w)))
        # --- B2's second half: the loader and the splash name none of it
        if f in LOADER and (re.search(r'\bB(?:3CALL|3SECT|2CALL)\b', line) or
                            (b3pat is not None and b3pat.search(line))):
            bad.append(('B2', f, n, "%s names `.boot3`: the loader and the "
                        "splash run before it exists" % f))
        # --- B3: nothing stores `.boot3`'s segment where it outlives the call
        if 'ovlchk: B3 hand-down' not in raw:
            if inb3 and 'cs' in line and B3OVLCS.search(line):
                bad.append(('B3', f, n, "`.boot3` stores CS - the segment is "
                            "the heap's after mem_unblob (mark a transient "
                            "hand-down `; ovlchk: B3 hand-down - why`)"))
            elif ('B3_SEG' in line or 'B3_RAM' in line) and \
                    B3STORE.search(line):
                bad.append(('B3', f, n, "%s stores `.boot3`'s segment in "
                            "memory: it is the heap's after mem_unblob" % sect))
        # --- B4: no near transfer or blob-macro call across .boot2 / .boot3
        if ex not in B3ENTRY:
            m = OTHERCALL.match(line)
            if m and inb3 != (where.get(m.group(2)) == '.boot3'):
                if m.group(1) in ('BLOBCALL', 'COLDCALL', 'TEXTCALL') \
                        and inb3:
                    bad.append(('B4', f, n, "%s from `.boot3` is `push cs` + "
                                "a NEAR call into another segment - use "
                                "B2CALL" % m.group(1)))
                elif where.get(m.group(2)) == '.boot3':
                    bad.append(('B4', f, n, "%s %s, but %s is in `.boot3` - "
                                "its entry is B3CALL" % (m.group(1),
                                                         m.group(2),
                                                         m.group(2))))
        for c in CALL.finditer(line):
            if c.group(1) is not None:
                continue
            t = where.get(c.group(2))
            if t is not None and inb3 != (t == '.boot3'):
                bad.append(('B4', f, n, "a NEAR transfer %s -> %s (%s): two "
                            "segments sharing offsets" % (sect, t,
                                                          c.group(2))))
            if c.group(2) in b3mlabs and sect != '.boot3m':
                bad.append(('B9', f, n, "a transfer into `.boot3m` (%s): the "
                            "image is copied into a claim, never run where "
                            "it lies" % c.group(2)))
        if inb3:
            # --- B5: CS-relative data is its own; no blob offset crosses ---
            if CSMEM.search(line) and '[' in line:
                for w in B3WORD.findall(line.split('[', 1)[1]):
                    t = where.get(w)
                    if t is not None and t not in ('.boot3', '.boot3b'):
                        bad.append(('B5', f, n, "`.boot3` reads %s through "
                                    "CS, but it is in %s - CS is B3_SEG here"
                                    % (w, t)))
            if not (B2CALL_RE.match(line) or
                    ex in ('SPLCALL', 'SPLCALLC') or  # through [spl_fp]:
                    re.match(r'^\s*SPLCALLC?\s', line) or  # [spl_fseg]
                    re.search(r'\bcall\s+BLOB_SEG_AT\s*:', line) or
                    'ovlchk: B5 blob offset' in raw or pre):
                code = line             # (a line's OWN label is a definition,
                m = LABEL.match(code)   # not an immediate - drv_boot_x is
                if m:                   # one name in two arms, kern_small's
                    code = code[m.end():]   # in the blob: BOOT3-PLAN wave 2)
                for w in B3WORD.findall(CALL.sub('', code)):
                    if where.get(w) in blobish:
                        bad.append(('B5', f, n, "`.boot3` carries the blob "
                                    "offset %s as an immediate - read through "
                                    "the blob's CS it is a different byte "
                                    "(mark it `; ovlchk: B5 blob offset - "
                                    "why`)" % w))
            # --- B6: no loader pass-2 number; note a body that reaches .ovl
            m = LABEL.match(line)
            if m:
                b3own = m.group(1)
            if b3own and re.search(r'\b(?:OVLCALL|OVBCALL)\s+\w+'
                                   r'|\bcall\s+FAT_SEG:', line):
                winb3.add(b3own)
            if not pre:
                for w in B3WORD.findall(line):
                    if B3LOADERSYM.match(w) or w in post:
                        bad.append(('B6', f, n, "`.boot3` names %s - a loader "
                                    "number or label that moves between the "
                                    "two passes (SPEC.md 2.9.13.4)" % w))
        else:
            b3own = None
        # --- B8: the macros' arms agree, and only the kernel uses them ----
        # A site written inside a %macro body is never a written line: the
        # stream gives it only as an expansion, `ex` naming the macro, and
        # VSW_SWITCH's and CFG_BOOT's B3CALLs are two of those. So B8 reads
        # expansions too - all but the three macros' OWN bodies, whose arms
        # (`call B3_SEG:%1`, `OVLCALL %1`) are not call sites
        if ex not in ('B3CALL', 'B2CALL', 'B3SECT') and \
                ('B3CALL' in line or 'B2CALL' in line or 'B3SECT' in line):
            inmac = (" (written inside %%macro %s, expanded here)" % ex
                     if ex else '')
            m = B3CALL_RE.match(line)
            if m and ex == 'OVSCALL':
                # OVSCALL's B3CALL is the arm of every kernel BUT the model's
                # (kern_small's is OVLCALL, which rule 2d holds to `.ovl`), so
                # its target is judged by the section its body's OTHER arm
                # places it in: `%ifndef KERN_SMALL` / B3SECT / `%else` /
                # `section .ovl` (BOOT3-PLAN wave 3). A body plain in `.ovl`
                # would be `call B3_SEG:` with a window offset on kern_big
                t = m.group(1)
                if altw.get(t) != '.boot3':
                    bad.append(('B8', f, n, "OVSCALL %s is B3CALL on every "
                                "kernel but kern_small, and %s is not placed "
                                "by a B3SECT in a `%%ifndef KERN_SMALL` arm "
                                "(it is %s there)" % (t, t, altw.get(
                                    t, where.get(t, 'no section')))))
            elif m:
                t = m.group(1)
                if '.boot3' not in alldefs.get(t, ()) and t not in b3mlabs:
                    # (ANY arm's: a name defined in two - drv_boot_x is
                    # `.boot3` on kern_big and kern_small's blob rung - is
                    # this kernel's in whichever arm the caller's is)
                    bad.append(('B8', f, n, "B3CALL %s, but %s is in %s, "
                                "not `.boot3`%s" % (t, t, where.get(
                                    t, 'no section'), inmac)))
            m = B2CALL_RE.match(line)
            if m:
                if sect != '.boot3':
                    bad.append(('B8', f, n, "B2CALL outside `.boot3`%s"
                                % inmac))
                elif where.get(m.group(1)) not in blobish and not (
                        n in _walk_big(f) and
                        altw.get(m.group(1)) in blobish):
                    # (the one exception: a B2CALL written in a non-kern_small
                    # arm, to a body whose non-kern_small arm places it in the
                    # blob - font_init's shape, BOOT3-PLAN 16.17. The model,
                    # kern_small, assembles neither half of that pair)
                    bad.append(('B8', f, n, "B2CALL %s, but it is not in the "
                                "blob%s" % (m.group(1), inmac)))
            if not f.startswith('kernel/') and \
                    re.match(r'^\s*(?:B3SECT|B3CALL|B2CALL)\b', line):
                bad.append(('B8', f, n, "the `.boot3` macros are the kernel "
                            "assembly's; %s is outside it%s" % (f, inmac)))
        # --- B9: `.boot3m` is copied, never run in place ------------------
        if b3mlabs and ex not in B3ENTRY and sect != '.boot3m':
            m = OTHERCALL.match(line)
            t = m.group(2) if m else None
            m = B3CALL_RE.match(line)
            t = m.group(1) if m else t
            if t in b3mlabs:
                bad.append(('B9', f, n, "a call into `.boot3m` (%s)" % t))

    # --- B2: the load-time cone may not name `.boot3` ------------------------
    if body:
        for r in B3_ROOTS_NEEDED:
            if r not in body:
                bad.append(('B2', kfiles[0], 0, "the load-time cone's root %s "
                            "is not in this tree - rule B2 cannot say what "
                            "runs before kz_all, so it refuses" % r))
        seen, todo = set(), [r for r in B3_ROOTS if r in body]
        while todo:
            b = todo.pop()
            if b in seen:
                continue
            seen.add(b)
            for f, n, text in body.get(b, ()):
                for w in B3WORD.findall(text):
                    if w in b3labs or w == 'B3CALL':
                        bad.append(('B2', f, n, "%s is in the load-time cone "
                                    "and names `.boot3` (%s) - which is still "
                                    "PACKED then" % (b, w)))
                    elif w in body and w not in seen:
                        todo.append(w)

    # --- B6: no `.boot3` body reaching `.ovl` is called after the mount -----
    for f in kfiles:
        if not f.endswith('kernel.asm') or not winb3:
            continue
        lines = open(os.path.join(root, f), errors='replace').read().split('\n')
        for head in ('kmain:', 'kmain_o:'):
            k0 = next((i for i, l in enumerate(lines) if l.startswith(head)),
                      None)
            if k0 is None:
                continue
            mount = None
            for i in range(k0 + 1, len(lines)):
                if LABEL.match(lines[i]):
                    break
                if DRVBOOT.search(lines[i]):
                    mount = i
                    break
            if mount is None:
                continue
            for i in range(mount + 1, len(lines)):
                if LABEL_DOT.match(lines[i]):
                    break
                m = B3CALL_RE.match(lines[i].split(';', 1)[0])
                if m and m.group(1) in winb3:
                    bad.append(('B6', f, i + 1, "B3CALL %s after drv_boot_x: "
                                "a `.boot3` body that reaches `.ovl`, whose "
                                "bytes the first mount has taken" % m.group(1)))

    # --- B7: no `.boot3` in a file the DOS core includes, undeclared ---------
    kd = os.path.join(root, B3_KDOS)
    if os.path.exists(kd):
        lay = os.path.join(root, B3_KDLAYOUT)
        declared = os.path.exists(lay) and '.boot3' in open(lay).read()
        for ln in open(kd, errors='replace'):
            m = re.match(r'\s*%include\s+"([^"]+)"', ln.split(';')[0])
            if not m:
                continue
            kf = 'kernel/' + os.path.basename(m.group(1))
            if kf not in kfiles or declared:
                continue
            for sect, n, line, raw in _walk(kf):
                if sect == '.boot3':
                    bad.append(('B7', kf, n, "`.boot3` in a file %s includes, "
                                "and %s does not declare it - under -f bin it "
                                "lands silently in the DOS core"
                                % (B3_KDOS, B3_KDLAYOUT)))
                    break
    # one report a site: a line inside a macro expanded on every pass is
    # walked once per expansion, and the repeats were noise
    seen = set()
    return [b for b in bad if b not in seen and not seen.add(b)]


# THE FIXTURES: each a tiny tree that must fail ONE rule, and the positive
# control that must fail none. {path: text}; LOADER/EXTRA paths are honoured.
B3_OVSMAC = ("%macro OVSCALL 1\n%ifdef KERN_SMALL\n    OVLCALL %1\n%else\n"
             "    B3CALL %1\n%endif\n%endmacro\n")
B3_OKTREE = {
    'boot/boot2.asm': "boot2_entry:\n    call kz_all\n    ret\n"
                      "kz_all:\n    ret\nb2_spt: dw 0\n",
    'kernel/splash.inc': "spl_tick:\n    ret\n",
    'kernel/kernel.asm':
        "section .boot2\nkmain_o:\n    B3CALL b3_x\n    B3CALL b3_y\n"
        "    SPLCALL drv_boot_x\n    B3CALL b3_x\n    retf\n"
        "drv_boot_x:\n    retf\nblob_e:\n    retf\n"
        "section .text\nkmain:\n    nop\n"
        "B3SECT\nb3_x:\n    push cs\n    call b3_z\n    B2CALL blob_e\n"
        "    SPLCALL blob_e\n"
        "    retf\nb3_z:\n    mov ax, [cs:b3_d]\n    ret\nb3_d: dw 0\n"
        "B3SECT\nb3_y:\n    retf\nsection .text\n",
    # OVSCALL's shape (BOOT3-PLAN wave 3): `.ovl` on kern_small, the model,
    # and `.boot3` on every other kernel - the kern_small arm written LAST
    'kernel/o.inc': B3_OVSMAC + "section .boot2\nb_o:\n    OVSCALL ovl_o\n"
                    "    retf\n%ifndef KERN_SMALL\nB3SECT\n%else\n"
                    "section .ovl\n%endif\novl_o:\n    retf\n"
                    "section .text\n",
    # ...and font_init's (BOOT3-PLAN 16.17): the blob on every kernel but
    # kern_small, `.boot3` there - the kern_small arm LAST in both the body
    # and the call, so B2CALL is legal only in the non-small arm
    'kernel/f.inc': "B3SECT\nb3_f:\n%ifndef KERN_SMALL\n    B2CALL f_i\n"
                    "%else\n    B3CALL f_i\n%endif\n    retf\n"
                    "%ifndef KERN_SMALL\nsection .boot2\n%else\nB3SECT\n"
                    "%endif\nf_i:\n    retf\nsection .text\n",
    # ...and `.boot3m`'s shape (BOOT3-PLAN wave 5): an image whose own
    # entries jump and call INSIDE it, and a `.boot3` adopter that names an
    # entry as an IMMEDIATE (the slot it arms) - neither a transfer into it
    'kernel/m.inc': "section .boot3m\nm_e:\n    call m_n\n    jnz m_f\n"
                    "    retf\nm_f:\n    retf\nm_n:\n    ret\n"
                    "B3SECT\nm_ad:\n    mov word [bx], m_e\n    ret\n"
                    "section .text\n",
}
B3_FIXTURES = [
    ('B1', {'kernel/r.inc': "section .text\nres:\n    call B3_SEG:b3_x\n"}),
    ('B2', {'kernel/splash.inc': "spl_tick:\n    call spl_a\n    ret\n"
                                 "spl_a:\n    B3CALL b3_x\n    ret\n"}),
    ('B2', {'boot/boot2.asm': "boot2_entry:\n    call kz_all\n    ret\n"
                              "kz_all:\n    mov ax, b3_x\n    ret\n"}),
    ('B3', {'kernel/s.inc': "B3SECT\nb3_s:\n    mov [es:4], cs\n    retf\n"
                            "section .text\n"}),
    ('B3', {'kernel/s.inc': "section .text\nkeep: dw b3_x, B3_SEG\n"}),
    ('B4', {'kernel/n.inc': "B3SECT\nb3_n:\n    call blob_e\n    retf\n"
                            "section .text\n"}),
    ('B4', {'kernel/n.inc': "B3SECT\nb3_n:\n    BLOBCALL blob_e\n    retf\n"
                            "section .text\n"}),
    ('B4', {'kernel/n.inc': "section .boot2\nb_n:\n    BLOBCALL b3_x\n"
                            "    retf\nsection .text\n"}),
    ('B5', {'kernel/c.inc': "B3SECT\nb3_c:\n    mov ax, [cs:blob_e]\n"
                            "    retf\nsection .text\n"}),
    ('B5', {'kernel/c.inc': "B3SECT\nb3_c:\n    add si, blob_e\n    retf\n"
                            "section .text\n"}),
    ('B6', {'kernel/w.inc': "B3SECT\nb3_w:\n    mov ax, b2_spt\n    retf\n"
                            "section .text\n"}),
    ('B6', {'kernel/w.inc': "B3SECT\nb3_x:\n    OVLCALL ovl_q\n    retf\n"
                            "section .ovl\novl_q:\n    retf\nsection .text\n"}),
    ('B7', {'kerndos/kdos.asm': '%include "dk.inc"\n',
            'kernel/dk.inc': "B3SECT\nb3_k:\n    retf\nsection .text\n"}),
    ('B8', {'kernel/m.inc': "section .boot2\nb_m:\n    B3CALL kmain\n"
                            "    retf\nsection .text\n"}),
    ('B8', {'kernel/m.inc': "section .boot2\nb_m:\n    B3CALL blob_e\n"
                            "    retf\nsection .text\n"}),
    ('B8', {'kernel/m.inc': "section .text\nt_m:\n    B2CALL blob_e\n"}),
    # a site written inside a %macro body, expanded in `.boot2`: the stream
    # gives it only as an expansion (VSW_SWITCH's and CFG_BOOT's shape)
    ('B8', {'kernel/m.inc': "%macro M_B8 0\n    B3CALL blob_e\n"
                            "%endmacro\nsection .boot2\nb_m:\n    M_B8\n"
                            "    retf\nsection .text\n"}),
    # font_init's shape with the arms CROSSED: B2CALL where kern_small
    # assembles it, to the body that is `.boot3` there
    ('B8', {'kernel/f.inc': "B3SECT\nb3_f:\n%ifdef KERN_SMALL\n"
                            "    B2CALL f_i\n%endif\n    retf\n"
                            "%ifndef KERN_SMALL\nsection .boot2\n%else\n"
                            "B3SECT\n%endif\nf_i:\n    retf\n"
                            "section .text\n"}),
    # ...and a B2CALL in the big arm to a body that is `.boot3` on EVERY kernel
    ('B8', {'kernel/f.inc': "B3SECT\nb3_f:\n%ifndef KERN_SMALL\n"
                            "    B2CALL f_i\n%endif\n    retf\n"
                            "B3SECT\nf_i:\n    retf\nsection .text\n"}),
    # OVSCALL at a body that is `.ovl` on EVERY kernel: right on kern_small,
    # and `call B3_SEG:` carrying a window offset on all the others
    ('B8', {'kernel/o.inc': B3_OVSMAC + "section .boot2\nb_o:\n"
                            "    OVSCALL ovl_o\n    retf\nsection .ovl\n"
                            "ovl_o:\n    retf\nsection .text\n"}),
    ('B9', {'kernel/i.inc': "section .boot3m\nb3m_e:\n    retf\n"
                            "section .boot2\nb_i:\n    jmp b3m_e\n"
                            "    B3CALL b3m_e\n    retf\nsection .text\n"}),
]


def _b3_run_tree(files):
    import tempfile
    global _WALK
    saved, here = _WALK, os.getcwd()
    _WALK = {}
    try:
        with tempfile.TemporaryDirectory(prefix='os88ovlchk-b3-') as tmp:
            for p, text in files.items():
                os.makedirs(os.path.join(tmp, os.path.dirname(p)),
                            exist_ok=True)
                with open(os.path.join(tmp, p), 'w') as fh:
                    fh.write(text)
            os.chdir(tmp)
            kf = sorted(p for p in files
                        if p.startswith('kernel/') or p in EXTRA)
            return boot3_rules(kf, '.')
    finally:
        os.chdir(here)
        _WALK = saved


def b3_selftest():
    """Every rule fails its fixture and nothing fails the control - or this
    gate itself is broken, and says so."""
    probs = []
    got = _b3_run_tree(B3_OKTREE)
    if got:
        probs.append('the positive control fails: %s' % (got[:3],))
    for rule, extra in B3_FIXTURES:
        tree = dict(B3_OKTREE)
        tree.update(extra)
        got = {r for r, _f, _n, _m in _b3_run_tree(tree)}
        if rule not in got:
            probs.append('rule %s passes the fixture written to break it (%s)'
                         % (rule, ', '.join(sorted(extra))))
    return probs


def check_boot3():
    kfiles = sorted(p.replace('\\', '/')
                    for p in glob.glob('kernel/*.inc')) + ['kernel/kernel.asm']
    files = kfiles + [f for f in sorted(EXTRA) if f not in kfiles]
    probs = b3_selftest()
    for p in probs:
        print("os88ovlchk: B-rule fixture: %s" % p, file=sys.stderr)
    if probs:
        sys.exit("os88ovlchk: %d `.boot3` rule fixture(s) wrong - the gate "
                 "would pass what it exists to refuse" % len(probs))
    bad = boot3_rules(files, '.')
    for rule, f, n, msg in bad:
        print("%s:%d: %s: %s" % (f, n, rule, msg), file=sys.stderr)
    if bad:
        sys.exit("os88ovlchk: %d `.boot3` reference(s) break rules B1-B9 "
                 "(SPEC.md 2.9.15.4)" % len(bad))
    nb3 = len({l for f in files for s, _n, line, _r in _walk(f)
               if s == '.boot3' for l in [LABEL.match(line)] if l})
    print("os88ovlchk: `.boot3` keeps rules B1-B9 (%d labels; %d fixtures "
          "each fail their rule)" % (nb3, len(B3_FIXTURES)))


if __name__ == '__main__':
    main()
    check_boot3()
    check_pkgs()
