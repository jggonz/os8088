# REGULUS RUN - the END fights: a diagnosis, and the pass it proposes

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** Steps 1-3 are BUILT (SPEC 26.18). Step 4, turrets for the heavies, and the END tier's balance with the END skirmish (`RRDBG_ENDSKIRM`, kept on its flag) are carried to the next round. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

**Status (2026-12-14): STEPS 1-3 BUILT - REGULUS-SPEC 26.18** (`RR_SIMVER`
77, `RR_ABI` 191). The owner approved section 5's recommended order for
"the end fights / fights in general", steps 1-3, and they are built: (b)
the NIMBLE END ROSTERS (26.18.3), (0) THE TAIL RULE (26.18.1 - four rules,
not the two estimated here: the two named alone did not move a heavy's
fire, because a heavy turning at a player on its tail never brings its
nose round; it must open the range first), and (a) the END TIER "S"
(26.18.2 - carried in the SHIP byte's bit 6 rather than the profile
byte, which costs NAV nothing: `ne_fire` copies the record's ship byte as
it is). Measured results there; FLT +105 bytes, NAV 0, SCR -3. **Step 4,
(c) turrets for the heavies, is OPEN** - the next pass: 26.18.1 says why
only a turret shoots what stays behind a heavy. The rest of this file is
the diagnosis as written before the pass (`RR_SIMVER` 74, `RR_ABI` 189);
its numbers are that tree's. [../REGULUS-SPEC.md](../../REGULUS-SPEC.md) is the contract; 25.6 and
25.8 the end missions, 26.3 TURN AND FIGHT, 26.15 and 26.16 the two combat
balance passes this one follows.

**The report** (the owner, 2026-12-14, after flying the six pilots' END
fights through the debug build's END FIGHT, `make regulusendskirm`): *"I
don't see how these fights can be lost, other than dying in the first
pass; they are against the easiest ships in the game, and the 'now I need
to turn and shoot them' doesn't seem to be working... They do have a ton
of HP - but right now that just means more time spent shooting them. Even
a tier 0 WREN would always win if they never turn and shoot back. So I'm
not sure how the bot was losing."* Combat pass 2 (26.16) had the competent
playbot's WREN failing the END fight in three tries in 13 of the 20 runs
that reached it.

**The short answer.** He is right about the heavies, and the bot was not
losing them either - it was TIMING OUT. (1) The recordings diverged
because the debug arm moves the simulation where a `.RRC` cannot see it,
not because of a lockstep fault. (2) A heavy at any tier from 4 spends
60-93% of a fight in BREAK flying straight away from a player who sits on
its tail, because every one of its states turns a tailing player inside
800 hu into a straight extension, TURN AND FIGHT cannot fire in an
extension (26.16's hold), and it is too slow ever to leave the range that
re-arms the rule. It fires 1-4 shots a minute. (3) The playbot's END
failures are ALL TIMEOUTS (15 of 15 in the rerun, 0 deaths, 0 hull lost):
a WARDEN whose hull the WREN's gun cannot wear down inside its 3.7-minute
cap - and the one END ship that does kill a stock WREN is a nimble one, the
TALON, which the playbot never meets (it flies VANCE's end every run). Measured below; every number is the host model's
(rrsim), which the guest equals tick for tick.

---

## 1. Why the owner's recordings diverged

The three recordings (`ec898efd-FLIGHT00`, `ff7f293e-FLIGHT01`,
`ccee7e93-FLIGHT02`; `RR_SIMVER` 74, the same flight saved after each fight:
5,116 / 9,901 / 14,026 ticks, one start CRC) are **VANCE, ALL** - the
WARDEN, the FRIGATE and the GUNSHIP at REGULUS, tier 7 - flown by a **WREN
at PLAYER TIER 3** (speed 3,510, turn 224, shield 230, hull 150).
`rrnav.play_system` refused all three: *DIVERGED in ticks 0..255:
checkpoint CFD6, replay 859F*.

**Cause: a modelling gap in the host, specific to the debug arm. Not a
guest bug, and nothing a real END mission meets.** The debug arm moves the
simulation twice where the recording cannot see it:

1. **The spawn.** SHL leaves the request in the REGULUS skirmish's
   `RRSN_SYSSEED` (the scenario packet - the `.RRC` does not carry it) and
   NAV's `nv_dend` spawns the END step's ship on the first flying tick
   (`si_fight`: the faction's pilot, profile 0, `ENEMY_HU` dead ahead, the
   node's tier 7, the record's hull). The host replay knew of no enemy, so
   the first checkpoint (tick 255) differed.
2. **The chain.** An ALL sequence's WON fight is followed by SHL's
   `sh_dchain`, which clears the frozen result and fills the SHIELD and
   ENERGY **between ticks** (no EVENT record) and asks NAV for the next
   fight. When it runs is SHL's FRAME, not a tick: in these recordings 0
   frozen ticks after the first win and **1** after the second.

**Evidence.** A host twin of both (`rrnav.EndSkirm`), tried against every
pilot and fight: only VANCE's matches the first checkpoint (the other 17
fights give other CRCs at tick 255), and with the chain at delays 0 and 1
all three recordings replay WHOLE - *14026 ticks, 54 checkpoints, final CRC
8E25: OK* (FLIGHT00 19 checkpoints, DCD8; FLIGHT01 38, 12A0). With the
second chain at 0 or 2-11 ticks the replay diverges in ticks 9,728..9,983,
which is how the delay was found. (The refill itself is mostly invisible:
the shield recharges to full before the next checkpoint in both arms.) So
no field of the guest's sim disagrees with the host's - no bisection of
the state was needed, and no emulator was booted.

**The fix (host only, committed with this plan).** `rrnav.EndSkirm`,
`endskirm_play` (searches each chain's frozen ticks against the
checkpoints, up to `ENDSK_DELAY_MAX` 8), `endskirm_find` (which pilot and
fight), `rrnav.py endskirm FILE`; `rrnav --selfcheck` group 20 records a
host debug END FIGHT (ODA ALL, a grade-3 KITE, the chain a tick late) and
replays it, with two RED ARMS: `play_system` diverges in ticks 0..255; no
delay search diverges after the win. Kept with the knob, on its flag for
balancing rounds (the owner, 2026-12-18; 18.26.5.1).

## 2. The owner's three fights (the recordings, replayed)

Tier 7, profile 0 (the fighter's: 25.6's END spawn), the player a WREN at
PLAYER TIER 3. "In its cone": the player inside the enemy's fire cone
(`in_cone` on `st.T`, `min(fire_tol, aim_sh)`); "+range": and inside its
longest mount's range. AI by thirds of the fight, %
APPROACH/ATTACK/BREAK/CIRCLE/EVADE.

| fight | enemy shield / hull | ticks to kill | AI % (whole fight) | AI by third | enemy shots (a min) | hits on the player | damage taken (shield + hull) | in its cone / +range | player behind it |
|---|---|---|---|---|---|---|---|---|---|
| WARDEN | 1,118 / 1,006 | 5,048 (139 s) | AP 19, AT 2, BR 78, CI 0 | 52/6/40/0/0, 2/0/97/0/0, 2/0/96/0/0 | 21 (9.1) | 9 (43%) | 253 | 20% / 5% | 80% |
| FRIGATE | 950 / 950 | 4,752 (131 s) | AP 24, AT 2, BR 73 | 68/6/24/0/0, 2/0/96/0/0, 1/0/97/0/0 | 20 (9.2) | 6 (30%) | 168 | 26% / 7% | 72% |
| GUNSHIP | 727 / 727 | 4,167 (114 s) | AP 26, AT 3, BR 68, CI 3 | 73/7/18/0/0, 2/0/93/3/0, 1/0/92/6/0 | 6 (3.1) | 0 | 13 | 28% / 6% | 71% |

The player fired 380-516 shots and hit with 94-95% of them. The player's
hull ended full (150): the 434 points taken over 6.4 minutes were all
shield.

**The shape of every fight is the same**: ONE approach from `ENEMY_HU`
(the first 869-1,076 ticks APPROACH), ONE attack run (exactly 108 ticks:
`attack_t` 36 decisions), then **BREAK 96 ticks, APPROACH 3 ticks, BREAK 96
ticks...** to the end - the warden's whole run of states after its first
attack is `BR126 (AP3 BR96) x n`, with a CIRCLE of 3 ticks now and then.
Median range 348-398 hu with the player behind it 71-80% of the time. The
bot's WREN at grade 3 (section 3's bench, 6 seeds) flies the same fights in
135 / 123 / 98 s median, which matches - the host's pilot is a fair stand-in
for the owner here.

## 3. Why the heavies do not turn and shoot

**The bench**: rrsim's `fight_stats` shape (`ttk_pilot`, ENGAGE, `TTK_CAP`
450 s), spawned as the END spawns (profile 0, `ENEMY_HU` dead ahead), 6
seeds a cell, against a **stock WREN** (2,700 speed, turn 140) and a
**grade-3 KITE** (`skirm_fit`, 5,460, turn 255, JINK). Columns: won / lost /
timed out; the median fight; the enemy's AI share (AP/AT/BR/CI/EV %); its
shots a minute and the share that hit; the player inside its cone and
range; APPROACH -> BREAK switches a minute; TURN AND FIGHT turn-backs (BREAK
or EVADE -> ATTACK) over the six fights.

| ship | tier | stock WREN: w/l/t, median s | AI % | shots/min, hit % | cone+range % | AP->BR /min | turn-backs | KITE G3: w/l/t, median s | AI % | shots/min |
|---|---|---|---|---|---|---|---|---|---|---|
| WARDEN | 3 | 6/0/0, 175 | 27/9/51/8/3 | 3.5, 41 | 5.0 | 21 | 2 | 6/0/0, 100 | 17/2/78/0/0 | 3.9 |
| | 4 | 6/0/0, 341 | 25/5/60/5/2 | 1.6, 35 | 2.3 | 13 | 0 | 6/0/0, 166 | 10/1/86/0/0 | 2.4 |
| | 5 | 6/0/0, 424 | 24/6/61/5/2 | 1.1, 27 | 2.2 | 13 | 0 | 6/0/0, 187 | 9/1/88/0/0 | 2.0 |
| | 7 | **0/0/6**, 450 | 23/8/60/5/2 | 2.6, 78 | 2.1 | 13 | 0 | 6/0/0, 333 | 6/0/92/0/0 | 3.6 |
| FRIGATE | 3 | 6/0/0, 257 | 21/9/55/9/3 | 2.4, 45 | 3.5 | 23 | 1 | 6/0/0, 108 | 16/2/79/0/0 | 4.0 |
| | 5 | 6/0/0, 390 | 21/7/63/5/2 | 1.3, 29 | 2.5 | 13 | 0 | 6/0/0, 160 | 10/1/86/0/0 | 2.5 |
| | 7 | **0/0/6**, 450 | 19/8/64/6/1 | 2.8, 79 | 2.1 | 13 | 0 | 6/0/0, 285 | 6/1/91/0/0 | 4.2 |
| GUNSHIP | 3 | 6/0/0, 127 | 34/8/48/6/2 | 4.6, 47 | 7.1 | 19 | 2 | 6/0/0, 56 | 26/4/66/0/0 | 7.0 |
| | 5 | 6/0/0, 303 | 25/6/60/5/2 | 1.2, 11 | 2.9 | 13 | 0 | 6/0/0, 119 | 12/2/84/0/0 | 2.5 |
| | 7 | **0/0/6**, 450 | 18/9/64/5/1 | 0.8, 11 | 1.9 | 12 | 0 | 6/0/0, 228 | 7/1/90/0/0 | 1.3 |
| BIGBOX | 3 | 6/0/0, 184 | 19/6/65/6/1 | 3.6, 48 | 5.6 | 23 | 3 | 6/0/0, 108 | 16/2/79/0/0 | 3.8 |
| | 5 | 4/0/2, 450 | 9/4/78/5/1 | 1.1, 33 | 2.3 | 15 | 0 | 6/0/0, 214 | 8/1/88/0/0 | 2.0 |
| | 7 | **0/0/6**, 450 | 9/5/78/5/0 | 1.1, 33 | 2.3 | 15 | 0 | 5/0/1, 445 | 5/0/93/0/0 | 0.9 |
| ATLAS | 3 | 6/0/0, 143 | 30/9/50/7/2 | 4.3, 45 | 6.3 | 20 | 1 | 6/0/0, 76 | 21/4/72/0/0 | 5.5 |
| | 5 | 6/0/0, 359 | 21/6/63/5/2 | 3.5, 81 | 2.2 | 14 | 0 | 6/0/0, 194 | 9/1/88/0/0 | 6.3 |
| | 7 | **0/0/6**, 450 | 18/8/64/5/1 | 2.8, 82 | 1.8 | 13 | 0 | 6/0/0, 321 | 6/0/92/0/0 | 3.6 |
| TALON | 3 | 6/0/0, 157 | 27/23/42/4/1 | 11.8, 85 | 13.7 | 6 | 5 | 6/0/0, 52 | 30/6/55/5/1 | 5.1 |
| | 4 | **1/5/0**, 126 | 29/24/42/3/0 | 13.6, 86 | 15.1 | 0 | 0 | 6/0/0, 77 | 23/7/63/4/0 | 3.4 |
| | 5 | **0/6/0**, 84 | 38/23/36/1/0 | 16.5, 81 | 20.8 | 0 | 0 | 6/0/0, 85 | 22/5/66/5/0 | 3.7 |
| | 7 | **0/6/0**, 50 | 49/20/28/2/0 | 18.3, 78 | 21.7 | 0 | 0 | 6/0/0, 157 | 15/6/72/5/0 | 3.6 |
| JALOPY | 3 | 6/0/0, 148 | 26/26/41/5/0 | 11.3, 84 | 15.9 | 5 | 4 | 6/0/0, 42 | 34/7/50/5/1 | 5.9 |
| | 5 | 6/0/0, 222 | 23/27/45/3/0 | 56.9, 58 | 21.5 | 0 | 0 | 6/0/0, 92 | 22/7/63/6/0 | 9.2 |
| | 7 | 5/1/0, 354 | 18/27/49/4/0 | 67.5, 68 | 23.6 | 0 | 0 | 6/0/0, 169 | 15/7/69/6/0 | 9.1 |

(Tier 4 for the heavies sits between 3 and 5 on every column and is left
out; the full bench is reproducible as described in section 6.) A grade-3
WREN (the owner's fit) at tier 7: every heavy WON 6/6 in 98-163 s, taking
8-98% of its pool; the TALON 6/6 in 89 s taking 176%.

**The causes, in order of weight:**

1. **Every state hands a tailing player to a straight extension.** In
   `decide`: APPROACH with the player behind it (`lz < 0`) inside `break_r
   x 16` (800 hu) goes to BREAK with the timer at `extend_t` and no turn -
   fly straight out; ATTACK breaks when `r < break_r x 8` (400 hu) with
   `pzi > 0` - meant as *after a head-on pass*, but `pzi > 0` (the enemy
   ahead of the player) is just as true when the player is ON ITS TAIL;
   CIRCLE breaks inside 400 hu too. With the player sitting at 300-400 hu
   behind, all three routes end in BREAK, and the APPROACH -> BREAK switch
   runs 12-16 times a minute for every heavy from tier 4 (6 for the
   nimble ships at tier 3, 0 above: they keep the player in front).
2. **The extension is twice as long and HELD from tier 4 (26.16), and the
   heavies cannot leave it.** 32 decisions = 96 ticks (2.6 s) straight at
   top speed; BREAK ends early only past `break_r x 32` = 1,600 hu - and
   every END heavy (1,500-2,000 speed) is slower than every player ship
   (stock WREN 2,700, grade-3 WREN 3,510, KITE 4,200-5,460), so it never
   gets there. **TURN AND FIGHT is dead**: its draw is barred in the
   extension (`EXT_HELD`), and from tier 4 the heavies made **0**
   turn-backs in any cell. (`EXT_HELD` off, host-only: a few turn-backs, 6-7
   in six fights against the WREN, and nothing else moves - the heavies
   still time out at tier 7.)
3. **They turn a quarter as fast, and their fire cone is front-only.** The
   heavies turn at 64 with `turn_duty` 146 (~36 effective; the gunship 107
   / 182, ~76) against the WREN's 140 and the grade-3 WREN's 224; their
   beams and bolts fire inside `min(fire_tol, aim_sh)` (shift 1 at tiers
   5-7: +-26 degrees) dead ahead. A player behind is never in it: the
   player sat inside a heavy's cone AND range **2-7%** of the fight at
   tiers 4-7. That is where the 1-4 shots a minute come from.
4. **The hull is the clock, not the threat.** 280% at tier 7 (26.16): a
   WARDEN 1,118 shield / 1,006 hull. A stock WREN's gun does not get through
   it in 450 s (0/6 won, 0/6 lost - every one a timeout, its damage taken
   14-55% of its pool); the KITE G3 needs 228-445 s.
5. **The profile is not the cause.** The heavies flown on their OWN
   profile (1, the gunship's: stands off and circles) at tier 7: CIRCLE
   13-33% in place of some APPROACH, the same 56-93% BREAK, the same
   timeouts against the WREN. And a host-only what-if - a tailed enemy
   slower than 9/8 of the player turns to ATTACK instead of extending -
   moved the heavies' ATTACK share 5-9 -> 11-29% against the WREN but **not
   their fire** (0.8-2.8 shots a minute, BREAK still 53-77%) and one result
   in 30 (a GUNSHIP timed out 5 times of 6, not 6): ATTACK's own head-on
   test (cause 1) sends it back to BREAK inside 400 hu. Two rules, not one,
   hold a tailed heavy in BREAK.

**What the nimble END ships do instead**: the TALON and the JALOPY (speed
3,300-3,500, turn 128 / duty 238) keep the player in front - ATTACK 20-27%
at every tier, the player in their cone and range 14-24% - and the TALON
kills a stock WREN at every tier from 4 (0-1 of 6 won, in 50-126 s). They
are the END fights that ARE fights.

## 4. Why the playbot "fails" the END fights

**Rerun** of 26.16's measurement (`rrplay.py campaign -n 12 --runs 3
--cls WREN --policy competent`, 36 runs, the fight TABLE as 26.16 used it;
every fight fought from `END_SLOT` tagged): win 8.3%, killed 38.9%,
stranded 25.0%, adrift 13.9%, **stalled at the END 13.9%** - 8 runs reached
an END fight, **5 stalled**, 3 won through (26.16 counted 13 of 20; the
same verdict on a smaller draw).

**Every END fight not won was a TIMEOUT.** 24 END fights: **9 won, 15
STALEMATE** (the playbot's `FIGHT_CAP`, 8,000 ticks = 220 s: *the player
drives off with what it took*), **0 player deaths, 0 escapes, 0 fled** -
and the player's hull lost in every one of the 24 was **0**. All 15
timeouts are the same fight: **VANCE's WARDEN**, three tries in each of
the five stalled runs.

**Ticks to kill against the cap**: the 9 wins took 5,321-7,822 ticks
(146-215 s; median 7,177 = 90% of the cap); none under 4,000, 3 in
4,000-6,000 (the GUNSHIP, 5,321-5,756), 6 in 6,000-8,000 (the WARDEN
7,343-7,822 and the FRIGATE 7,054-7,275). The fight table says why it is
all or nothing: a key's 16 samples (one fit, the enemy, the tier) are
**16/16 won at 7,253-7,948 ticks or 16/16 stalemate** - a WREN whose gun
(and its RATE / POWER grades) can wear a 2,124-point WARDEN down in 3.4
minutes wins every time with 52-747 ticks to spare; one that cannot,
never. The cap sits ON the warden's kill time.

**Two playbot facts to know**: (1) it flies **VANCE's end in every run**
(`Run`'s `bg` is 0, so `run_known` gives card 0 - the WARDEN, FRIGATE and
GUNSHIP), so its END verdict has never seen BRAKA's, ODA's, MOREL's,
TALIA's or ISKRA's fights - in particular never MOREL's or BRAKA's TALON,
the END ship that kills a stock WREN (section 3); (2) its fights are
sampled at `intercept_spawn`'s place, not `ENEMY_HU` dead ahead - the same
fight from a little further off.

So the owner and the bot agree: the END heavies do not kill; the bot hit
its 3.7-minute cap on a hull its gun could not get through in time, three
times, and called the run stalled.

## 5. The planned fixes, assessed

**The bytes that bind.** FLT (`rrflt.bin`) is 23,782 bytes in slot W1 of
24,304 with **6 idle**; W1 can grow, but the whole module block holds the
EVERYTHING part's image in place with **219 bytes to the worst slack**
(rrbudget), so FLT's growth comes out of that or moves the block - and
REGULUS NEEDS has 11 KB of headroom. NAV is 11 idle in M2. Every rule
below that changes a tick is lockstep work: the rule in `rrsim.py` first,
FLT's twin, an `RR_SIMVER` bump, every `tests/regulus/*.rrc` re-made, and
`t_regulus_sim` / `t_regulus_ait` / `t_regulus_ttk` with a red arm each.
Estimates below are PREDICTED from the shape of the neighbouring FLT code
(`fl_tspawn`, the enemy fire path's `.am`/`.am2` tests, `fl_earc`), not
assembled.

**(0) The cause first - the tail rules (not in the owner's list, but
section 3 says it decides whether (a)-(c) matter for the heavies).** Two
rules hold a tailed heavy in BREAK: APPROACH's *tailed, close: extend* and
ATTACK's head-on break, whose `pzi > 0` is true on the player's tail. A
heavy that cannot outrun the player (`speed_max x 8 <= the player's x 9`,
the jammer's test in `decide`) should TURN rather than extend, and ATTACK's
head-on break should want the two noses OPPOSED (the player ahead of the
enemy too: `lz > 0`, already in hand). Measured host-only: the first alone
moves ATTACK 5-9 -> 11-29% but not the fire; both together are not
measured - that is the pass's first number. Cost: ~15-20 FLT bytes
(two compares and a MUL-free shift test), no state. Without it, an END
"S" tier or a turret mostly decides how long the player flies behind a
heavy that is flying away.

**(a) An END "S" tier** - its own hull, damage, skill and AI row, tuned on
its own, because tier 7 is not only REGULUS (about five tier-7 systems a
galaxy share the row). Mechanics: the tier rides in the spawn record's
faction byte above `SPAWN_TSH` 5 - three bits, 0..7 - so an eighth index
cannot ride there. The free carrier is the PROFILE byte: `SPAWN_PMASK` 0x1F
carries profiles 0-2, so bit 4 (0x10) is free as `SPAWN_END`.
- NAV: `si_fight` / `ne_fire` set it for an END set's fight step: ~8-10
  bytes (M2 has 11 idle).
- FLT: `fl_tspawn` reads the bit and writes `FS_etier` 8: ~10 bytes; one
  more row in each tier table - `fs_tscale` +4, `fs_tstep` +4, `fs_tskill`
  +4, `fs_ait` +8 = +20 bytes. **~30-35 FLT bytes**, no state (`etier` is a
  byte already). Every reader of `etier` checked for 8 (the kill pod's drop
  clamps to 7).
- Host: the tier tables to nine rows (`TS_*`, `AIT`, `TIER_SKILL`,
  `tier_curve_problems` and `tier_skill_problems` with S outside the climb
  rule), `RR_SIMVER`, and `RR_ABI` if `SPAWN_END` is a shared equate (the
  spawn record is NAV's to FLT's).
- **Cheaper variant (a')**: no new row - the END step's record names the
  TIER it spawns at (one of the existing eight) and NAV writes that in
  place of the node's: ~6-10 NAV bytes, 0 FLT, content-tuned. It can only
  pick rows that exist (tier 5's 160% hull, 72/64 damage...).
- **What it buys**: the CLOCK. Section 3: a stock WREN times out on every
  tier-7 heavy and wins most at tier 5 in 300-450 s; the hull row moves
  the time, not the danger.

**(b) END rosters of nimble ships** (raiders, talons, prowlers, lanterns,
pickets, fighters), a heavy here and there. **0 code bytes**: the END
sets' STEP records in `apps/regulus/art/encounters/end*.txt`, the pack
rebuilt (`rrenc --selfcheck`; the debug END FIGHT table follows the pack
by construction). Measured at tier 7, profile 0 (bench, 6 seeds):

| ship | stock WREN: w/l/t, median s, damage taken % pool | WREN G3 | KITE G3 | its ATTACK %, shots/min v WREN |
|---|---|---|---|---|
| PICKET | 0/6/0, 55, 122 | 6/0/0, 105, 151 | 5/0/1, 419, 154 | 23, 59 |
| LANTERN | 0/6/0, 97, 167 | 6/0/0, 60, 42 | 6/0/0, 117, 62 | 26, 49 |
| PROWLER | 0/6/0, 265, 288 | 6/0/0, 94, 54 | 6/0/0, 241, 89 | 28, 77 |
| TALON | 0/6/0, 50, 124 | 6/0/0, 89, 176 | 6/0/0, 157, 91 | 20, 18 |
| CUTTER | 6/0/0, 315, 321 | 6/0/0, 84, 33 | 6/0/0, 173, 40 | 27, 65 |
| FIGHTER | 6/0/0, 287, 262 | 6/0/0, 83, 34 | 6/0/0, 162, 33 | 24, 52 |
| RAIDER | 6/0/0, 363, 206 | 6/0/0, 75, 38 | 6/0/0, 199, 52 | 28, 40 |
| JALOPY | 5/1/0, 354, 376 | 6/0/0, 84, 37 | 6/0/0, 169, 62 | 27, 68 |
| (a heavy: WARDEN) | 0/0/6, 450, 14 | 6/0/0, 135, 14 | 6/0/0, 333, 285 | 8, 2.6 |

These are fights: ATTACK 20-28%, the player in their cone and range
19-26% of a stock WREN's fight, the PICKET (its WARDEN turret from tier 5,
26.15), the LANTERN, the PROWLER and the TALON killing a stock WREN 6 of 6.
Two things to know: `si_fight` spawns EVERY END ship on profile 0 (the
fighter's) whatever its row's own profile - a raider or a lantern there
does not jink or flee as it does elsewhere (to carry the step's profile:
~4 NAV bytes, and a raider's FLEE in an END fight would need its
`flee_shift` answered); and the KITE's numbers against the PICKET and the
PROWLER (241-419 s, 89-154% of its pool) say a fast player can still be
out-turned into a long fight by a nimble one - which is the fight the
owner asked for. Cheapest of the three by far, and the one that makes the
END dangerous for the right reason; the hull row (a) then sets its length.

**(c) Heavies with a TURRET, on cheap rules.** What exists: the enemy's
ARC beam (`WK_FX_ARC`, `fl_earc`, RR_SIMVER 36) - the beam fires inside
`in_arc(T, lead)`: lead 0 the front hemisphere, 255 all round, else a cone
- which the PICKET's WARDEN uses since 26.15 (lead 3, cool 8); and the
enemy's HEAT gauge (`WK_FX_HEAT`, `eheat`, `fl_ecool`, EHEAT_RULE: fires
until HEAT_MAX, LOCKED until cold). The three rules asked for:
- **Burst-then-reload**: IS the HEAT gauge. A turret is an ARC beam that
  also heats: a new fx value (6, ARC+HEAT) taking both the lock test
  (`.am`) and the arc test (`.am2`), and the heat step in the cooling path
  for it: **~16-24 FLT bytes**, no state. The pause while locked is the
  player's shield window; `HEAT_MAX` and the cool rate set the cadence.
- **A blind spot behind and below**: one more `lead` code for `fl_earc` -
  all round EXCEPT a rear cone (`z < 0` and `max(|x|, |y|) < -z >> s`) and
  under the belly (`y` below `-z...`): **~12-18 FLT bytes**, no state.
- **Slow traverse the player can out-circle**: a true slewing turret needs
  its aim in the sim block (2 bytes appended to `RRST_SIM`, 390 of 768
  used, as 26.2's three were) and a slew per phase tick: **~50-70 FLT
  bytes**. The cheap version is STATELESS: fire only while the player's
  bearing rate as the enemy sees it is under the turret's traverse - the
  relative velocity's part across the line of sight against range x a
  rate constant (`(0, 0, pspeed) - E` against `P`; three IMULs on phase
  0): **~35-45 FLT bytes**, no state. It gives *out-circle it and it
  cannot track you*, not the lag after you stop (the player re-entering
  the arc is shot at once).
- **Reuse**: the ARC path (`fl_earc`, the `.am2` branch, the enemy beam's
  hit test), the HEAT gauge and its HUD-free lock, the weapon preset
  table (`rrship.ENEMY_TIERS` rows apply a turret from a tier, as the
  PICKET's WARDEN). No charge-up flicker, no component targeting.
- **Total for (c)**: ~65-85 FLT bytes with the stateless traverse, ~80-110
  with a slewing one - **over W1's 6 idle and a third or more of the
  in-place slack**; with (0) and (a), ~110-150 FLT bytes. If the slack is
  the line, the order that buys most per byte is (b) 0, (0) ~20, (a') 0 FLT,
  then (c)'s burst and blind spot ~30-40, with the traverse last.
- **No strafe exists** (the owner): the player's only defence against a
  turret is turning and speed, so the traverse (or the blind spot) must be
  beatable by the faster classes - the KITE and the CORSAIR out-turn a
  heavy 4-7x today. A GUNSHIP against a gunship-speed player may stay a
  slugfest, and that is acceptable.

**Done (2026-12-14): (b), (0) and (a) - REGULUS-SPEC 26.18. Open: (c).**

**A recommendation, for the owner to overrule.** (b) first - it costs no
code and makes the END fights fights today; then (0), because without it
every heavy left in a roster is a target that flies away; then (a') or (a)
to set the length on its own row; (c) last, if heavies are to stay
central and the bytes are there.

## 6. Reproducing the numbers

- **Section 1**: `python3 tools/rrnav.py endskirm <FILE.RRC>` on each
  recording (VANCE ALL, chain delays `[0, 1]`); `rrnav --selfcheck` group
  20 is the check.
- **Section 2**: `rrnav.EndSkirm` with a wrapped `tick` (the class's
  `tick(st, inp, flt)` is the hook) over `ccee7e93-FLIGHT02.RRC`, the
  segment boundaries at each spawn (`EndSkirm.next` moving) and each
  `RES_WON`.
- **Section 3**: `rrsim.fight_stats`' loop with `spawn_record(st, row, 0,
  (0, 0, rrnav.ENEMY_HU), 0, tier)`, `ttk_pilot`, ENGAGE, `TTK_CAP`; seeds
  1-6; the fits `bal_fit('WREN')`, `rrship.skirm_fit(KITE, 3)` and
  `skirm_fit(WREN, 3)`; counting `st.ai`, its transitions, `EV_E_BOLT |
  EV_E_BEAM | EV2_E_MSL`, `EV_P_SHIELD | EV_P_HULL | EV2_MSL_P`, `in_cone`
  on `st.T`. The what-ifs (`EXT_HELD` False; the heavies on their own
  profile; the tailed-and-slower turn) were host-only monkeypatches, never
  committed.
- **Section 4**: `rrplay.py campaign -n 12 --runs 3 --cls WREN --policy
  competent -j 4 --json` (26.16's), with `Run.fire_step` / `fight_rec`
  wrapped to tag the fights fought from `END_SLOT`.
