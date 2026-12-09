// =============================================================================
// optimize-pr / workflows/apply.js  --  APPLY APPROVED ROWS, MEASURED
//
// Invoked by the optimize-pr skill (SKILL.md, step 6), AFTER the owner picked
// the rows:
//
//   Workflow({ scriptPath: "<repo>/.claude/skills/optimize-pr/workflows/apply.js",
//              args: { wt:      "<abs path of the worktree holding the PR head>",
//                      base:    "<merge-base sha>",
//                      pr:      <PR number, or 0>,
//                      bill:    "<abs path of the measured bill>",
//                      reports: "<abs scratch dir>",
//                      attribution: "<complete session-configured Co-Authored-By trailer>", // optional
//                      batches: [ { key: "b1", title: "diskw frames",
//                                   rows: [ <rows from scan.js, as approved> ],
//                                   extra: "<batch-specific gates, rows, harnesses>" }, ... ] } })
//
// Batches run SEQUENTIALLY in the one worktree: two agents editing one tree do
// not merge, and every batch's measurement is against the tip the last batch
// left. Each applier edits, rebuilds, MEASURES, reverts what did not pay,
// proves equivalence, gates and commits only its own paths. Nobody pushes.
// A batch whose build is not clean stops the run.
//
// Returns { reports[], taken[], declined[], defects[], failed[], stopped }.
// =============================================================================
export const meta = {
  name: 'optimize-pr-apply',
  description: 'Apply approved size/speed rows batch by batch, measuring each and reverting what does not pay',
  phases: [{ title: 'Apply', detail: 'one agent per batch, in order, each measuring, gating and committing its own' }],
}

const A = (typeof args === 'string') ? JSON.parse(args) : (args || {})
const WT = A.wt
const BASE = A.base || 'origin/main'
const PR = A.pr || 0
const BILL = A.bill || ''
const REPORTS = A.reports || ''
const ATTRIBUTION = A.attribution || ''
const BATCHES = A.batches || []
if (!WT) throw new Error('apply.js: args.wt is required')
if (!BATCHES.length) throw new Error('apply.js: args.batches is empty')

const SKILL = `${WT}/.claude/skills/optimize-pr`

const RULES = `You are applying APPROVED size, memory and speed rows to ${PR ? `pull request #${PR}` : 'a branch'} of
os8088 - a floppy-booted GUI OS for the Intel 8086/8088 in real-mode NASM assembly (target: a 4.77 MHz
IBM PC/XT). The repository owner picked these rows from a vetted plan.

WORK IN THIS WORKTREE, and nowhere else: ${WT}
Every edit, build and commit happens there. Do NOT push. Do NOT rebase, amend, squash, stash
(git stash is one stack for every worktree) or touch a commit that is not your own. One build at a
time in this tree; use make -j2.

READ FIRST: ${WT}/CLAUDE.md (binding hard rules), then ${SKILL}/SKILL.md (the rules at its top),
the TECHNIQUES.md section each row names, and ${SKILL}/LESSONS.md sections 2-4. The bill (the
change's measured base and tip) is ${BILL || '(not given)'}; your batch measures against the CURRENT
tip, which earlier batches may have moved.

THE RULES, which outrank any row:
- No row grows anything net: resident bytes on every kernel it reaches, AND the packages' image and
  packed file. A row whose ASSEMBLED figure did not shrink, or that grew another kernel, another
  section, an image or a packed file, is REVERTED and reported declined with the measured numbers.
- Behaviour byte-identical, refusal paths and flags-in-contracts included. Pictures identical.
- Hot routines (TECHNIQUES.md Z) cycle-neutral or faster - give the count. Keep each hot routine's
  entry parity (tests/unit/t_hotpar.py, os88rdiff --hot): pair an odd change inside its inter-hot
  interval or add a never-executed parity nop ('.cold' refuses db). No row adds an int 13h call.
- 8086 only (no pusha/popa, push imm, shl reg,imm>1, 32-bit registers) except in kern_mega code
  with a NAMED protected-mode-only proof. Preserve registers except documented outputs; ISRs and
  interrupt state per CLAUDE.md. SPEC.md moves in the same commit as any kernel-internal contract.
- NEVER relieve a guard, budget, ratchet or allowance to make something fit, and never bless
  kernsize or edit tests/megaseg.txt here: the skill does that once, at the end.
- If the real code shows a row is wrong, unsafe, or already refused in a record, do NOT apply it:
  decline it and say why. You are not a typist.

FOR EACH ROW, in order:
1. Re-read the code at the row's place; confirm it is as the row says.
2. Apply the change (the "corrected_change" if the adversary gave one).
3. Rebuild what the row reaches: make -j2 (runs the fast tier), and make small / make emu / make mega
   for kernel code; the package's or driver's rule for package code.
4. MEASURE, assembled: python3 tools/kernsize.py --json (and --build build/smallk --ico build/smallk
   -DKERN_SMALL, build/emuk -DKERN_BIG -DKERN_EMU, build/megak -DKERN_BIG -DKERN_MEGA) as
   absolutes before and after the row; python3 tools/os88rdiff.py kernel HEAD . (and -D variants)
   for size, relaxation and parity; the os88pkg:/os88drv:/os88mod: line and the packed file for
   packages (leave-one-out if LZ4 context makes the delta unclear). Revert the row if it did not pay.
5. PROVE equivalence the way the row's "proof" says, at least: the listing diff read; every caller
   read to the next write for a register/flag claim; a harness against the BASE bytes with a planted
   break for anything arithmetic or control-flow-heavy that no row reaches; an exhaustive check over a
   small domain; a framebuffer compare for any paint path. Record what you did.
After the batch: python3 tools/stkbalance.py over the touched files (base vs tip: no NEW unbalanced
path); python3 tools/os88ovlchk.py if code moved between sections; git add your files, then
python3 tools/checkdocs.py and, if you added a doc, python3 tools/os88index.py and its --check.
Never pipe a gate's output into something that hides its exit status.

COMMIT only the paths you changed, by name (git add <paths> - never -A or -u: the worktree may hold
files that are not yours). One commit per coherent row or small group, message:
  <area>: <what> - kern_big -N, small -M, emu -E, mega -G (optimize-pr)
  (or "<PKG> image -N, file -M (optimize-pr)" for packages; cycles if hot)
${ATTRIBUTION ? `End every commit message with this trailer, verbatim:\n${ATTRIBUTION}` : 'Use the session-configured attribution for commit messages if one is set; never invent one.'}

A DEFECT row is fixed in its own commit, with its bytes stated, and a regression check (a row, a
harness or an assertion) that you broke once on purpose to see it fail.

NAME, do not run, the tests/suite.py rows your batch reaches (grep suite.py for the files, symbols
and packages). Run no soak rows and no test-full - the skill runs the union once at the end.${REPORTS ? `

WRITE your report as JSON to ${REPORTS}/apply-<batch key>.json before you return.` : ''}`

const APPLY_SCHEMA = {
  type: 'object',
  required: ['batch', 'build_ok', 'taken', 'declined', 'commits', 'gates', 'rows_named', 'summary'],
  properties: {
    batch: { type: 'string' },
    build_ok: { type: 'boolean', description: 'make, make small, make emu, make mega (as reached) and the fast tier all clean at your last commit' },
    taken: {
      type: 'array',
      items: {
        type: 'object',
        required: ['id', 'measured', 'proof'],
        properties: {
          id: { type: 'string' },
          measured: { type: 'string', description: 'ASSEMBLED deltas: per kernel and section, or image/file/claim; cycles if hot' },
          proof: { type: 'string', description: 'how equivalence was shown, and the planted break if a harness' },
          parity: { type: 'string', description: 'hot-routine parity held, or how it was restored' },
          note: { type: 'string', description: 'anything done differently from the row, and why' },
        },
      },
    },
    declined: {
      type: 'array',
      items: {
        type: 'object',
        required: ['id', 'reason'],
        properties: {
          id: { type: 'string' },
          reason: { type: 'string', description: 'with the measured figure if it was built and reverted' },
        },
      },
    },
    defects: { type: 'array', items: { type: 'string' }, description: 'real defects found and fixed (or found and left, with why)' },
    commits: { type: 'array', items: { type: 'string' }, description: 'sha and subject of each commit you made' },
    gates: { type: 'array', items: { type: 'string' }, description: 'each gate command and its exit status / result line' },
    rows_named: { type: 'array', items: { type: 'string' }, description: 'tests/suite.py rows this batch reaches' },
    summary: { type: 'string', description: 'batch total per kernel and per image, and anything the next batch must know' },
  },
}

phase('Apply')
const reports = []
let stopped = ''
for (let i = 0; i < BATCHES.length; i++) {
  const b = BATCHES[i]
  log(`batch ${i + 1}/${BATCHES.length}: ${b.key} (${(b.rows || []).length} rows)`)
  const r = await agent(
`${RULES}

YOUR BATCH: ${b.key} - ${b.title || ''}
${b.extra ? `BATCH-SPECIFIC: ${b.extra}\n` : ''}
THE ROWS:
${JSON.stringify(b.rows || [], null, 1)}`,
    { label: `apply:${b.key}`, phase: 'Apply', schema: APPLY_SCHEMA })
  if (!r) {
    log(`batch ${b.key}: the applier returned nothing - NOT applied; stopping (later batches measure against this tip)`)
    reports.push({ batch: b.key, failed: true })
    stopped = b.key
    break
  }
  reports.push(r)
  if (!r.build_ok) {
    log(`batch ${b.key}: BUILD NOT OK - stopping; read its report before anything else`)
    stopped = b.key
    break
  }
}

const ok = reports.filter(r => r && !r.failed)
const taken = ok.flatMap(r => (r.taken || []).map(t => Object.assign({ batch: r.batch }, t)))
const declined = ok.flatMap(r => (r.declined || []).map(d => Object.assign({ batch: r.batch }, d)))
const defects = ok.flatMap(r => (r.defects || []).map(d => ({ batch: r.batch, defect: d })))
const failed = reports.filter(r => !r || r.failed || !r.build_ok).map(r => (r && r.batch) || '?')

log(`apply: ${taken.length} rows taken, ${declined.length} declined, ${defects.length} defects, ${failed.length} batches needing attention${stopped ? ` (stopped at ${stopped})` : ''}`)

return { reports, taken, declined, defects, failed, stopped }
