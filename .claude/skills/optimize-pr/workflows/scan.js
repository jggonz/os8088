// =============================================================================
// optimize-pr / workflows/scan.js  --  FIND AND VET CANDIDATE ROWS
//
// Invoked by the optimize-pr skill (SKILL.md, step 4) through the Workflow tool:
//
//   Workflow({ scriptPath: "<repo>/.claude/skills/optimize-pr/workflows/scan.js",
//              args: { wt:      "<abs path of the worktree holding the PR head>",
//                      base:    "<merge-base sha>",
//                      pr:      <PR number, or 0 for a branch / working tree>,
//                      bill:    "<abs path of the measured bill (SKILL.md step 2)>",
//                      reports: "<abs scratch dir for per-lens report files>",
//                      aggressiveness: "default" | "structural",
//                      lenses:  [ { key:   "kernel-bytes",
//                                   paths: "kernel/foo.inc kernel/bar.inc",
//                                   focus: "<routines os88rdiff lists as new/grown, and what to look at>" },
//                                 ... ] } })
//
// One read-only scanner per lens, then one fresh adversary per lens that tries
// to REFUTE each row. Nothing here edits the tree: apply.js does that, after
// the owner has picked the rows.
//
// Returns { lenses, summaries[], confirmed[], owner[], uncertain[], refuted }.
// =============================================================================
export const meta = {
  name: 'optimize-pr-scan',
  description: 'Find size/memory/speed rows in a PR lens by lens, then adversarially vet every row',
  phases: [
    { title: 'Scan', detail: 'one read-only scanner per lens, priced candidate rows' },
    { title: 'Vet', detail: 'one adversary per lens, trying to refute each row' },
  ],
}

// Workflow args can arrive as a JSON string on some hosts.
const A = (typeof args === 'string') ? JSON.parse(args) : (args || {})
const WT = A.wt
const BASE = A.base || 'origin/main'
const PR = A.pr || 0
const BILL = A.bill || ''
const REPORTS = A.reports || ''
const MODE = A.aggressiveness === 'structural' ? 'structural' : 'default'
const LENSES = (A.lenses || []).slice(0, 8)
if (!WT) throw new Error('scan.js: args.wt is required')
if (!LENSES.length) throw new Error('scan.js: args.lenses is empty - the caller maps the diff to lenses (SKILL.md step 3)')
if ((A.lenses || []).length > 8) log(`scan: only the first 8 of ${A.lenses.length} lenses run - split the rest into a second run`)

const SKILL = `${WT}/.claude/skills/optimize-pr`

// What each lens reads in TECHNIQUES.md and what it must not miss.
const LENS_TEXT = {
  'kernel-bytes': `TECHNIQUES.md sections 0, C, B, E, D and Z. For every routine the PR added or grew
(os88rdiff kernel ${BASE} . on each kernel names them), walk the checklist in this order:
single caller -> write it in (then check relaxation); pushes no caller reads (read EVERY caller to
the next write of the register); a canonical frame -> the KENT ladder / kret_* exit unless per
glyph/run/span/pixel/repaint/ISR/scheduler/cell; exits identical to a neighbour's (equ, retarget,
hub); jmp short over 1-2 bytes -> a SKIP macro naming what it writes; clc/jmp/stc tails ->
CLC_OR_STC where only CF answers; known carries; the compare IS the answer; jcc +2/jmp -> inverted
jcc; long jumps now in reach -> short; relaxed jcc (7x 03 E9 in the listing); encodings (cbw with a
range proof, xchg, accumulator forms, lea, byte mul/div, and [x],0 with dead flags, push ds/pop es
where DS is proved kernel, TEXTCALL/COLDCALL); .bss a register or a disjoint-lifetime cell could
hold. Price every candidate on all four kernels (big/small/emu/mega).`,
  'kernel-structure': `TECHNIQUES.md sections 0, K and A. Ask, for every new routine and table, WHICH
POPULATION OF CALLERS can reach it: boot only (blob, .ovl, .boot3 - prove the closure by edge kind:
CALL, CELL, MAC, GATE/STUB, DATA, ADDR; no partial credit), only one module or only while a module
is mounted, only on one kernel arm (assemble it out, slot as a label on a refusal stub), only apps
that monopolise the machine (a package library). Apply the on-demand test (CLAUDE.md Memory rule)
to any feature that could be a module; a move that makes a feature need the system disk is an
OWNER row. Remember .text -> .cold is NOT a saving (only the 64KB window), and say which guard each
move relieves. For API cells: interfaces new in this PR may change freely; ones main ships are
frozen (record WANTS AN ABI BREAK rows). Price blob growth in int 13h calls per geometry.`,
  'mega-heap': `TECHNIQUES.md sections 0, M and H. kern_mega: price EVERY section (.text .bss
.lowbss .vgabuf .cold .mega/MEGA_SIZE, module images unpacked and packed); MEGA_RESIDENT is the
budget line, not the saving; a section move is zero RAM. PM-only code in .mega, PM-only data behind
its own selector, boot-once PM code under the DOS park scratch, diagnostics gated, far doors
deleted, CSDO runs not near doors in modules, 286 forms only on a NAMED protected-mode-only path
(kern_mega boots on an 8088). Heap: exact claims through OSAPI_MEM_P (512-byte granule), runtime
claims sized from content and held only while used, movable with a relocation proc or registered
(tests/movable.txt, pins.txt, megahigh.txt, moddrop.txt only shrink), no pinned block mid-heap,
worker stacks from measured water.`,
  'packages': `TECHNIQUES.md sections 0, P, H, C3, C6 and Z. Three currencies, reported apart:
image+bss (RAM), runtime claims (RAM no header shows), the PACKED file in clusters x copies (disk).
Structure first (sidecars -> parts, lazy parts for one-adapter content, DRV_H_KEEP for attach/probe
code, a tool driver for cold UI, ovl_* split by frequency in C), then data (generate computable
tables at entry and quote the ms at 4.77 MHz, ship seeds/halves, re-encode art, zero state last in
drivers), then shared code (opt-in include gates found with tools/incsize.py; never edit a shared
include without naming every includer), then code shape last and cold paths only (callbacks save,
helpers do not; pop ladders only at 6+ pops and priced on both numbers). LZ4 packs repeats for ~3
bytes, so de-duplication often GROWS the file: say so in the estimate.`,
  'speed-draw': `TECHNIQUES.md sections S1-S17 and Z, and PERFORMANCE.md Parts 1, 2, 5 and 6. Price by
primitive CALLS and glyph cells, not pixels (756 us fixed per small gfx call, ~0.9 ms a cell). Look
for: a path that calls wm_paint_all or repaints a whole window/band where a strip/row/tile/field
would do; blank-then-redraw or fill-then-letter (font_run, a composed band and one gfx_blit1);
per-element keys and the cheap "has anything changed?" test BEFORE the lock; scroll-and-expose; XOR
instead of repaint; sub-rect restore; per-call/per-row invariants inside loops (row base, ink, clip
test, MUL, a call in a row loop, memory operands); content not byte-aligned. Name the operation,
its Part 5 row if one exists, and the call/cell count before and after. Paint changes must leave
the final framebuffer identical on CGA, Hercules and VGA.`,
  'speed-io': `TECHNIQUES.md sections S18-S24, and PERFORMANCE.md Part 2's disk rows. Price disk work
in int 13h CALLS (200-400 ms each on a 5150), not sectors. Look for: reads split anywhere but a
hardware boundary (track/cylinder, 64KB DMA page, BX wrap); retries not per run; trusting AL over
CF; a re-read a fingerprint would avoid (never one that trades swap safety); a speculative read
retried; a prefetch the next read makes obvious; a worker that naps a tick when the next segment is
microseconds away; a busy-wait that should yield; byte I/O where CPU_286 allows words; the whole
path unprofiled (FTP: 57% was outside the driver). No row may add a transfer call to any operation.`,
}

const COMMON = `You are part of a size, memory and speed pass over ${PR ? `pull request #${PR}` : 'a branch'} of
os8088 - a floppy-booted GUI OS for the Intel 8086/8088 in real-mode NASM assembly (plus a restricted C
toolchain), whose performance target is a 4.77 MHz IBM PC/XT. The pass applies the techniques of the
project's earlier size and speed passes to the code THIS change adds or touches.

The worktree holding the change is ${WT}. Its merge base with main is ${BASE}.
  The change:              git -C ${WT} diff ${BASE} HEAD -- <paths>
  main's version of a file: git -C ${WT} show ${BASE}:<path>
DO NOT MODIFY ANY FILE IN THE WORKTREE, and do not build in it (make in a tree is single-tenant).
If you must assemble to price a row, copy the files you need into your own scratch directory
under ${REPORTS || '<scratch>'}/<your lens>/ and assemble there with nasm -o/-l pointing at scratch
files (never /dev/null).

READ FIRST, in this order:
1. ${WT}/CLAUDE.md - the hard rules (8086 only, register and interrupt discipline, sections, the
   memory and heap rules, the package ABI, the performance model). Binding.
2. ${SKILL}/SKILL.md, the rules at its top: no row grows anything net; behaviour byte-identical,
   refusal paths included; the speed rule; main's ABI frozen; assembled bytes for taken rows.
3. ${SKILL}/TECHNIQUES.md - the catalogue. Your lens names the sections that are yours.
4. ${SKILL}/LESSONS.md - section 1 (already refused: do not re-derive) and section 3 (checks that
   pass for the wrong reason).
5. The measured bill of this change: ${BILL || '(none given - measure nothing, estimate and label)'}.
A bare "S" sign or "SPEC.md N" means SPEC.md, which is binding and too large to read whole: grep it
for the sections the code cites.

THE MODE IS "${MODE}". ${MODE === 'structural'
  ? 'Structural moves (into modules, parts, the blob, a package library) are in scope, each still passing the on-demand test and the no-system-disk rule.'
  : 'Prefer rows that keep code where it is; propose a structural move only when it is clearly large, and mark it.'}

BEFORE YOU PROPOSE A ROW, grep the refusal registers for its symbol or shape:
  docs/plans/LAST-DROP-BYTES.md section 7, docs/plans/LAST-DROP-PERF.md, docs/plans/KERNEL-BYTE-QUEUE.md,
  docs/plans/ABI-BREAK-LIST.md, and the newest docs/plans/completed/{ksp,msp,dsp}*/ notes and
  HANDOFF-KERNEL-SIZE-P*.md for the files involved. A row a record refused is dropped unless its
  reason no longer holds - and then the row says what changed. Put what you grepped in refusal_check.

A ROW IS CONCRETE: the exact file and line, the instruction(s) or structure before and after, the
currency it pays in, and a price. Price per kernel (big/small/emu/mega) for kernel bytes, as
image/file/claim for packages and drivers, in calls/cells/cycles for speed. Label every estimate
"est." - nobody has assembled it yet. State whether the code is hot (TECHNIQUES.md Z) and its cycle
effect; a hot row that is not cycle-neutral or faster is an OWNER row with both figures. Name the
proof the row will need (every caller read to the next write; listing diff; a harness against the
base bytes with a planted break; exhaustive domain; pixel compare) and the tests/suite.py rows it
reaches.

Return at most 25 rows, largest first. Three rows you have traced beat twelve you have guessed. If
you find a real DEFECT while reading, return it as a row with technique "DEFECT" - defects are the
dividend of every pass.${REPORTS ? `

ALSO WRITE your full result as JSON to ${REPORTS}/scan-<lens key>.json (create the directory) before
you return - the structured return can be truncated.` : ''}`

const ROW = {
  type: 'object',
  required: ['id', 'technique', 'file', 'where', 'change', 'currency', 'price', 'hot', 'speed', 'proof', 'owner', 'refusal_check', 'confidence'],
  properties: {
    id: { type: 'string', description: 'short unique id, e.g. KB-03' },
    technique: { type: 'string', description: 'TECHNIQUES.md id (C2, B8, K3, P8, S9 ...) or DEFECT' },
    file: { type: 'string' },
    line: { type: 'integer' },
    where: { type: 'string', description: 'routine/label/table, and the kernel arms or package arms it assembles on' },
    change: { type: 'string', description: 'the concrete before -> after' },
    currency: { type: 'string', enum: ['resident', 'window', 'boot', 'pkg-ram', 'runtime-claim', 'disk', 'time', 'defect'] },
    price: { type: 'string', description: 'e.g. "big -6 small -6 emu -6 mega -7 (est.)" or "image -120 file -40 (est.)" or "fm_repaint 16 -> 5 frames (est.)"' },
    hot: { type: 'string', enum: ['H1', 'H2', 'H3', 'H4', 'cold', 'n/a'], description: 'hot tier per TECHNIQUES.md Z / ksp18 speed rule' },
    speed: { type: 'string', description: 'cycle or call effect, e.g. "-12 clocks a call", "none (cold)", "+95 cycles per operation (once)"' },
    proof: { type: 'string', description: 'how equivalence will be shown, and the suite rows it reaches' },
    owner: { type: 'string', enum: ['none', 'functionality', 'abi-break', 'speed-trade', 'budget', 'standing-decline'] },
    refusal_check: { type: 'string', description: 'which registers you grepped and what they say about this symbol/shape' },
    confidence: { type: 'string', enum: ['high', 'medium', 'low'] },
  },
}

const SCAN_SCHEMA = {
  type: 'object',
  required: ['summary', 'rows'],
  properties: {
    summary: { type: 'string', description: '2-4 sentences: what this lens found the change spends, and where the bytes/time are' },
    rows: { type: 'array', maxItems: 25, items: ROW },
  },
}

const VERDICT_SCHEMA = {
  type: 'object',
  required: ['verdicts'],
  properties: {
    verdicts: {
      type: 'array',
      items: {
        type: 'object',
        required: ['id', 'verdict', 'reasoning', 'corrected_change', 'corrected_price'],
        properties: {
          id: { type: 'string' },
          verdict: { type: 'string', enum: ['CONFIRMED', 'OWNER', 'REFUTED', 'UNCERTAIN'] },
          reasoning: { type: 'string', description: 'what you read and found - name the lines and callers' },
          corrected_change: { type: 'string', description: 'the change, corrected if the scanner got it wrong; empty if REFUTED' },
          corrected_price: { type: 'string', description: 'your price, labelled est. or assembled' },
        },
      },
    },
  },
}

phase('Scan')
const results = await pipeline(
  LENSES,
  L => agent(
`${COMMON}

YOUR LENS: ${L.key}
${LENS_TEXT[L.key] || '(a custom lens - read TECHNIQUES.md whole and stay inside the paths below)'}

PATHS: ${L.paths || '(all of the change)'}
${L.focus ? `FOCUS: ${L.focus}` : ''}

Start with:  git -C ${WT} diff ${BASE} HEAD --stat  and then  git -C ${WT} diff ${BASE} HEAD -- ${L.paths || ''}
Other scanners cover the other lenses. Stay inside yours; a row that belongs to another lens goes in
your summary as a one-line pointer, not in your rows.`,
    { label: `scan:${L.key}`, phase: 'Scan', schema: SCAN_SCHEMA }),

  (scan, L) => {
    if (!scan || !scan.rows || !scan.rows.length) return { lens: L.key, scan, verdicts: [] }
    return agent(
`${COMMON}

YOU ARE THE ADVERSARY for the "${L.key}" lens. Another agent proposed the rows below. Your job is to
TRY TO REFUTE each one. For every row:

1. Open the file at the line in ${WT} and read the real code - and for a register, flag or lifetime
   claim, EVERY caller and callee it depends on (git grep the symbol across kernel/ drivers/ apps/
   tests/ boot/ tools/ - rows and tools read kernel internals and key on symbols).
2. Check it against the refusal registers yourself (the list above). A shape a record already
   refused is REFUTED unless the row says, correctly, what changed.
3. Check the traps in LESSONS.md: a flag a caller reads after a CLC_OR_STC or SKIP; a register that
   is an OUTPUT of a KENT routine; a short jump that will not reach on kern_mega or kern_small; an
   inline that relaxes neighbouring jumps; an odd byte in front of a hot routine (t_hotpar); an
   %ifdef arm on which a label or equ target does not exist; a .bss union whose lifetimes overlap
   across a yield, callback, worker or lock release; a move that makes something need the system
   disk; LZ4 growing the packed file; a hot path made slower.
4. Judge the price. If the estimate is wrong, give yours.

Verdicts:
- CONFIRMED: sound, within the rules, no owner decision needed. You traced it.
- OWNER: sound, but it is a functionality change, an ABI break of something main ships, a
  speed-for-bytes trade, a budget/rung matter or covered by a standing decline. Say which.
- REFUTED: wrong, unsafe, already refused, or not a saving. Say why.
- UNCERTAIN: only a build or a run can settle it - say exactly what would.
Default towards REFUTED when you cannot ground a row: a wrong row becomes an edit to working code.
DEFECT rows: CONFIRMED only if you traced the failure yourself.

THE ROWS:
${JSON.stringify(scan.rows, null, 1)}${REPORTS ? `

ALSO WRITE your verdicts as JSON to ${REPORTS}/vet-${L.key}.json before you return.` : ''}`,
      { label: `vet:${L.key}`, phase: 'Vet', schema: VERDICT_SCHEMA })
      .then(v => ({ lens: L.key, scan, verdicts: (v && v.verdicts) || [] }))
  }
)

const ok = results.filter(Boolean)
const missing = LENSES.filter(L => !ok.find(r => r.lens === L.key)).map(L => L.key)
if (missing.length) log(`scan: no result from lens(es) ${missing.join(', ')} - incomplete work, rerun them; this is NOT an empty finding`)

const merged = ok.flatMap(r => {
  const byId = {}
  ;(r.scan && r.scan.rows || []).forEach(x => { byId[x.id] = x })
  const judged = new Set(r.verdicts.map(v => v.id))
  const unjudged = (r.scan && r.scan.rows || []).filter(x => !judged.has(x.id))
    .map(x => Object.assign({}, x, { lens: r.lens, verdict: 'UNCERTAIN', reasoning: 'the adversary returned no verdict for this row' }))
  return r.verdicts.map(v => Object.assign({}, byId[v.id] || {}, v, { lens: r.lens })).concat(unjudged)
})

const confirmed = merged.filter(x => x.verdict === 'CONFIRMED')
const owner = merged.filter(x => x.verdict === 'OWNER')
const uncertain = merged.filter(x => x.verdict === 'UNCERTAIN')
const refuted = merged.filter(x => x.verdict === 'REFUTED').length

log(`scan: ${LENSES.length} lenses, ${merged.length} rows judged - ${confirmed.length} confirmed, ${owner.length} for the owner, ${uncertain.length} uncertain, ${refuted} refuted`)

return {
  lenses: LENSES.map(L => L.key),
  missing,
  summaries: ok.map(r => ({ lens: r.lens, summary: r.scan && r.scan.summary })),
  confirmed, owner, uncertain, refuted,
}
