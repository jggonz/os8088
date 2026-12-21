# Regulus Run: the keymap - as built, and the audit it came from (2026-12-08)

The owner, 2026-12-08: *"Lets start updating controls; they were added 'as
we went along' instead of being thought out all at once, but enough systems
are in to start the keymap. WASD - W increase throttle, S decrease throttle.
A 0 throttle. D max throttle for a start. Then look over all the
keymappings, and list them. Suggest what should stay the same, and what
could change to make more sense. Cover the F-keys too."* And: *"X is likely
for scan."*

**Status.** WASD and X-for-scan are BUILT (REGULUS-SPEC 19.12.1). **The
owner answered Q160-Q169 the same day and the whole map is BUILT**
(REGULUS-SPEC 19.12.2, `RR_ABI` 111): section 1 is the map as built,
section 4's migration (`apps/regulus/rrkeys.inc`) is done, and section 8
lists what the answers moved. **Sections 1, 7 and 8 are the map AS
BUILT** (checked against `apps/regulus/rrkeys.inc` and the spine's
held-key table `rr_keys` on 2026-12-08, `RR_ABI` 111). **Sections 3 to 6
are HISTORICAL**: section 3 is the proposal's verdicts as written before
the answers (where it says CHANGE-TO, section 8 says what was built -
the routing went to Z, not 3), section 4's byte figures are the
proposal's estimates, and sections 5 and 6 are the AUDIT of the tip
BEFORE WASD, kept as the record of where the map came from - their
"today" is that tip, not this one. The answers are Q160-Q169 in
`docs/plans/completed/REGULUS-OPEN-QUESTIONS.md`; the questions building it left
are Q170 and Q171-Q174, all answered "as built" (2026-12-08).

Pictures: `docs/plans/` carries no images; the keyboard pictures (the map
before, the proposal, and the map as built on an IBM 83-key layout) were
rendered beside the sessions' copies of this file and handed over with
them.

---

## 1. The map, on one screen (BUILT: REGULUS-SPEC 19.12.1, 19.12.2)

Left hand on W A S D (pinky on Ctrl, thumb on Space); right hand on the
numeric keypad's arrows. On the 83-key keyboard Ctrl is LEFT of A (where Caps
Lock sits on later keyboards) and the ten F keys are a two-column block at
the far LEFT, so the left hand reaches them too.

| group | key | action | status |
|---|---|---|---|
| **flight** (held) | W / S | throttle up / down | BUILT |
| | A / D | throttle to 0 / to the top | BUILT |
| | Q / E | roll | keep |
| | arrows (keypad 8 2 4 6) | pitch / yaw | keep |
| | B | COURSER burn (if fitted) | keep |
| **weapons, utilities** | Space | main gun (held) | keep |
| | Ctrl | alt mount (held) | keep (X dropped: X is the scan) |
| | F | flare (held) | keep |
| | 1 / 2 | utility slot 1 / 2 | BUILT, from U / V (Q162) |
| | Z | power routing BAL/SHD/WPN | BUILT, from P (Q162: the owner's Z, not 3) |
| **targeting, scan** | Tab | next target; in nav mode the next point | keep |
| | X | scan; again: in full; closes a scan | BUILT (was S) |
| | C | hail / answer; closes a hail | keep |
| | R | salvage / mine | keep |
| **navigation** | N | nav mode (the points) | keep |
| | J | jump to the selection; in a jump, abort | keep |
| | Enter | take the offer (dock, lane) | keep |
| | M | system map (M again: back) | keep |
| | G | galaxy map (G again: back) | keep |
| **ship screens** | I | the hold and status (I again: back) | keep |
| | T | the pilot's talk (station menu) | keep |
| **system** (F keys) | F1 | HELP: the tutorial pages (H stays as a second key) | BUILT (Q160) |
| | F2-F5 | the four graphics options (interlace, dust, portraits, fast backdrops) | BUILT, from F1-F4 (Q160) |
| | F6 | sound on/off (`RRO_SOUND`; music follows its own option) | BUILT (Q161) |
| | F7 | frames-a-second readout | keep |
| | F8, P | PAUSE; any key resumes | BUILT (Q161: P too, the owner's) |
| | F9 | save the flight's recording, in every mode of a run | BUILT (Q168) |
| | F10 | save the run now, IN PLACE in every mode of a run (docked at a station) | BUILT (Q168) |
| | Shift+F10 | the debugger (debug builds) | keep |
| | Esc | back one level; a run's flight: `LEAVE? Y/N`, a second Esc yes | BUILT (Q163) |
| **every screen** | arrows | move the cursor; Left/Right change a value | BUILT: read by SCANCODE (Q166) |
| | Enter | act / confirm / next | keep |
| | Esc | back one level | keep |
| | Tab | next tab / page / panel | keep |
| | Y / N | answer a question (Enter = Y, Esc = N too; Esc = Y at LEAVE?) | BUILT: one rule (Q165) |
| | Enter | INFO (the popup) on HOLD, PARTS, SELL - on SELL the popup's Enter sells | BUILT: D gone (Q164) |
| **a screen's own letters** | 1-9 (top row), D, O | the title: a save slot, DELETE (then Y), OPTIONS | keep |
| | E (then Y), F, T, H | the hold: eject; REFUEL: fill both; the station: the talk, the tutorial | keep |
| | L, 0-9 A-F, R | SETUP's livery and seed; NEW RUN's seed in debug mode | keep (test pages) |

Free after this map, for what comes next: U, V, K, O and L (screens only),
3-0 in flight. NEW RUN's hub lost S = START (Q167). Every typed command key
is compared by SCANCODE (`rrkeys.inc`), so Ctrl held - the alt mount - no
longer loses a scan, a hail or a salvage (Q169).

### The rules the map keeps everywhere

1. **Esc backs out ONE level** - a panel, a map, a page, a screen - and at
   the top level leaves (the title: quit). Today a run's flight leaves for
   the title on Esc and saves; that stays, behind one confirmation (Q163).
2. **Enter acts**: takes the choice, confirms, turns the page. In flight
   Enter is the held ACT (dock, lane), which is the same idea.
3. **Tab steps**: the next target, the next point, the next tab, the next
   NEW RUN page.
4. **A screen's own key closes it**: M the map, G the galaxy, I the hold,
   H/F1 the pages, X a scan, C a hail. Every one of these is true today and
   stays true.
5. **Arrows move, Left/Right change**: true on every page today except the
   system map (Up/Down only; Left/Right do nothing - harmless).
6. **F keys are the SYSTEM's**: help, options, sound, readouts, pause,
   saves, the debugger - never a flight action, so a stray F key never
   fires anything. BUILT: they answer in every mode of a run (SHL's
   `sh_skeys`, the screens' rows' `M1.TICK`), F1 by the screen's owner.
7. **A held key is flight; a typed key is a screen.** The 16 bits of the
   input word are all held flight keys (and full); everything else is typed.

---

## 2. Constraints

**The keyboard: the IBM PC/XT 83-key (model F).**

- F1-F10 in two columns at the far LEFT (F1 F2 / F3 F4 / F5 F6 / F7 F8 /
  F9 F10). No F11, no F12 (the FPS readout moved from F12 to F7 for this
  reason, SPEC 13.2.1).
- No separate arrow cluster: the arrows ARE the numeric keypad's 8 4 6 2
  (Home 7, PgUp 9, End 1, PgDn 3, Ins 0, Del .). The keypad is the far
  RIGHT, so the right hand lives there in flight.
- One Ctrl (left of A), one Alt (left of Space), two Shifts; Caps Lock at
  the bottom right; Num Lock and Scroll Lock above the keypad. No right
  Ctrl or Alt, no grey keys (an AT 84-key or a 101-key keyboard sends the
  same set-1 codes for everything here; the grey arrows' E0 prefix is
  skipped by the kernel's map, SPEC.md 9.7.3).
- Esc is top-left beside 1; Enter is the tall key left of the keypad.

**How the game reads keys (from the code).** There are TWO paths, and the
difference decides what a key can do:

| | HELD keys | TYPED keys |
|---|---|---|
| source | `OSAPI_KEY_MAP` (SPEC.md 9.7.3): the kernel's int 09h keeps a 128-bit map of set-1 MAKE codes; `rr_input` copies it once a frame | the BIOS ring through int 16h (`rr_input`'s `.ring`), drained into the spine's key queue (`rr_kq`, 8 a frame) for the mode's owner slot (REGULUS-SPEC 6.2) |
| key up | YES: a bit is clear while the key is up | no: a press is a code; a held key gives TYPEMATIC repeats |
| several at once | YES: any number (W + Ctrl + Space + arrows is one map) | one code at a time, in order |
| modifiers | a modifier is just a key (Ctrl is FIRE2's bit) | folded in by the BIOS: Ctrl+X arrives as 18h, Shift+F10 as 5D00h, keypad digits with Num Lock ON as '8' (AL 38h, AH 48h) |
| in a recording | YES (the input word, simulation) | no (they change no simulation state; a typed key that matters to the sim - P, U, V, a map's J - goes through the LINK and is recorded as an EVENT) |
| who | `rr_keys` (spine) -> the input word (RRIN_*) -> FLT and NAV's ticks; F7 and the throttle settings (A, D) off the same map | SHL (M1), SCR (M3), STN (M4) by mode (`RRMF_KEYM3`, `RRMF_KEYM4`) |

So **"hold W to throttle up" works (it always did, as A)**, a hold's end is
seen, and **chords of held keys are possible** (Ctrl + arrows + Space is
read correctly today). **Chords on the TYPED path are limited to what the
BIOS folds in** (Shift+F10 is the one in use); a Ctrl+letter chord arrives
as a control code, which the screens' letter tests do not match. A key that
must be both held and typed (Enter: ACT and the menus' key; the arrows:
flight and cursor) works because the modes that type them tick nothing
(17.5's rule).

**Keys the OS reserves in the FSX bracket: none.** No events are dispatched
inside an exclusive bracket (SPEC.md 53.7); §11.2.1's convention gives the
user Esc as the escape hatch, and Regulus honours it (`rr_input`: Esc in a
mode that does not take the keys sets `rr_quit`). Ctrl+Alt+Del is the
BIOS's.

**Hands.** Right hand on the keypad arrows for the whole flight; left hand
on W A S D, its pinky on Ctrl and Tab, its thumb on Space, its fingers
reaching Q E R F C X Z B G and 1-5. N, J, M, I, H, Enter are right-hand
keys a hand LEAVES the keypad for - fine for screens and jumps, which are
not twitch actions. P is the one twitch action (routing in a fight) under
the right hand, hence Q162.

**Bytes.** FLT has ~15 bytes idle in its slot, SCR ~290, NAV ~280 (the
brief); the spine and SHL have room. Typed keys are compares spread over
four modules; the held keys are one table (`rr_keys`) - section 4.

---

## 3. Reasoning, by group (KEEP / CHANGE-TO, one line each) - HISTORICAL: the proposal as written

*"Today" in these tables is the tip before WASD; where a verdict and section 8 differ, section 8 is what was built.*

### Flight (held, FLT and NAV's ticks)

| key today | action | verdict |
|---|---|---|
| Up / Down arrows | pitch (Down = nose up) | KEEP - the stick convention; an "invert" option is a later question |
| Left / Right arrows | yaw | KEEP |
| Q / E | roll | KEEP - beside W, the WASD norm |
| A / Z | throttle up / down | MOVED (built): W / S |
| (new) A / D | throttle to 0 / to the top | BUILT: the owner's |
| B | COURSER burn, held | KEEP - left index finger, rare |
| N | nav mode | KEEP - right hand; not a twitch key |
| J | jump; in a jump, abort | KEEP |
| Enter | take the offer (dock, lane) | KEEP - Enter acts (rule 2) |
| Tab | next target / next point | KEEP - left pinky, the sim convention |

### Weapons and utilities

| key today | action | verdict |
|---|---|---|
| Space | main gun | KEEP |
| Ctrl or X | alt mount | CHANGED (built): Ctrl alone; X is the scan. The pinky is on Ctrl already |
| F | flare | KEEP - beside the WASD hand |
| U / V | utility slot 1 / 2 (typed, SHL) | CHANGE-TO 1 / 2 - slots are numbered on the screen; U is a right-hand key, V is next to the COURSER's B (Q162) |
| P | power routing BAL -> SHD -> WPN (typed) | CHANGE-TO 3 - a fight's key under the hand that is on the keypad (Q162) |

### Targeting and scan

| key today | action | verdict |
|---|---|---|
| S | scan / full scan / close | MOVED (built): X - the owner's |
| C | hail, answer, close a hail | KEEP - next to X: scan and comms side by side |
| R | salvage, mine | KEEP - beside F and E; "Recover" |

### Navigation, maps, ship screens

| key today | action | verdict |
|---|---|---|
| M | system map; M back | KEEP |
| G | galaxy map; G back | KEEP - left hand |
| map: Up/Down, J or Enter, M or Esc | choose, engage, back | KEEP; Left/Right could step too (0-6 bytes, cosmetic) |
| galaxy: arrows, Tab, G or Esc, M | look, step, back, to the system map | KEEP |
| I | the hold; I or Esc back | KEEP |
| H | the tutorial pages | KEEP as a second key to F1 (Q160) |
| dock screen: Enter or Esc | back to the flight | KEEP |

### Screens: title, SETUP, OPTIONS, NEW RUN, RESULT, station, hold, pages, talks

| key today | where | verdict |
|---|---|---|
| 1-9 | title: a save slot | KEEP - but only the TOP-ROW digits (Q166: keypad digits with Num Lock on are Up/Down/... and select slots today) |
| D (then Y) | title: delete a slot | KEEP - the screen is a different mode; the D held there never flies (the setting is cleared outside flying modes) |
| O | title: options | KEEP |
| Esc | title: quit | KEEP |
| Up/Down, Left/Right, Enter | title, SETUP, OPTIONS, NEW RUN | KEEP |
| L | SETUP's enemy row: the livery | KEEP (test page) |
| 0-9 A-F, R | SETUP's SYS row, NEW RUN in debug: the seed | KEEP (debug and test pages) |
| S | NEW RUN hub: START | CHANGE-TO Enter on START only (the hub already starts on Enter at START); S is the throttle in flight (Q167) |
| Tab | NEW RUN pages: on; HOLD/STATION: next tab | KEEP (rule 3) |
| Enter / Esc | RESULT | KEEP |
| F9 | flight, RESULT: save the recording | KEEP |
| D | station: the popup (INFO) | Q164 |
| E (then Y) | the hold: eject | KEEP |
| Y | a question: yes; any other key: no | CHANGE: Y or Enter yes, N or Esc no, everywhere (Q165) |
| F | REFUEL: fill both | KEEP (the screen pauses the flight; no flare to collide with) |
| H / T | station menu: the tutorial / the pilot's talk | KEEP |
| Esc | station menu: LAUNCH | KEEP - a station's top level; rule 1 |
| Enter, Left/Right, Esc, H | the pages | KEEP |
| Up/Down, Enter, Esc | a talk | KEEP |

### The F keys

| key | today | proposed |
|---|---|---|
| F1 | BACKDROP INTERLACE (flight, OPTIONS) | **HELP** - the convention every PC program since 1981 keeps; the left hand finds it blind |
| F2 | STAR DUST 16/12 | BACKDROP INTERLACE |
| F3 | PORTRAITS, COMMS | STAR DUST |
| F4 | FAST BACKDROPS | PORTRAITS, COMMS |
| F5 | free | FAST BACKDROPS |
| F6 | free | SOUND (on/off; it has no key today, only the OPTIONS page) |
| F7 | FRAMES A SECOND (spine, every mode) | keep |
| F8 | free | PAUSE (new: the flight stops; any key or F8 resumes) |
| F9 | save the flight's recording (`FLIGHTnn.RRC`) | keep |
| F10 | save the run now (a run's SYSTEM, JUMP; the map, the dock, the hold, a station on the way out) | keep |
| Shift+F10 | the debugger, every mode (debug builds) | keep |

Why the options move rather than help going elsewhere: the options are
already TABLE-driven (SHL's `sh_otab` names each option's F key), so
shifting them is four bytes of data; and the OPTIONS page shows each key
beside its option, so nothing has to be relearned blind. Pairs: on the
two-column block F1/F2 are help/first option, F5/F6 the last option and
sound, F7/F8 readout and pause, F9/F10 the two saves - the saves sit
together at the bottom as today.

---

## 4. Migration: what a rebinding touches (BUILT: `rrkeys.inc`)

**As built (2026-12-08):** `apps/regulus/rrkeys.inc` holds every typed
command key as `RRKY_<NAME> equ <set-1 scancode>` (`RRKY_<NAME>_2` a second
key for the same command); SHL, SCR and STN include it and compare AH (the
scancode) against it; `tools/rrtext.py` builds the tutorial's typed `{NAME}`
from it (its hand-kept `TYPED` table is gone, `FIXED` keeps Esc and
Shift+F10); `tools/rrprobe.py` reads it into `K` and `keyname()` turns a
scancode into the emulator's key name for the rows. The cost came out
smaller than the estimate below: a scancode compare is one byte longer
than a letter's, but drops the `and al, 0DFh` before a run of them and the
`push`/`pop` round each STN letter test. The text below is the proposal as
written.

**Held keys are table-driven already.** `rr_keys` (regulus.asm) is the one
table, scancode -> input bit; `tools/rrtext.py` reads it out of the source
(`spine_keys`), so the tutorial's control lists follow it by themselves.
The throttle settings are two equates beside it (`RRK_STOP`, `RRK_FULL`),
read the same way (`spine_settings`). A held key moves in ONE line.

**Typed keys are NOT.** Each is an immediate compare in its module:

| module | routine(s) | keys |
|---|---|---|
| SCR (M3) | `nv_ksys`, `nv_kscan`, `nv_kcomm`, `nv_kpanel`, `nv_kmap`, `nv_kgal`, `nv_kdock`, `nv_ksalv`, `nv_kinv`, `nv_khelp` (rrnavp2.inc, rrnavp3.inc, rrgmap.inc, rrpod.inc, rrscri.inc) | X C I H R M G, Esc, Enter, arrows, PgUp/PgDn, Tab, F10 |
| SHL (M1) | `sh_flight`, `sh_krank`, `sh_fkey` + `sh_otab`, `sh_tkey`, `sh_tconf`, `sh_setup`, `sh_hexkey`, `sh_result`, `sh_config`, `sh_demo`, `nr_key`, `nr_khub` (rrshl.asm, rrshlnr.inc) | Esc, Enter, arrows, F1-F4, F9, F10, P, U, V, X, 1-9, D, O, Y, L, R, hex, S, Tab |
| STN (M4) | `st_key`, `st_arrow`, `st_kinv`, `st_kask`, `st_kstn`, `st_kout`, `st_kfuel`, `st_kmkt`, `st_kpg`, `st_ktalk` (rrstn.asm, rrstnpg.inc, rrtalk.inc) | D, Esc, Enter, arrows, H, I, Tab, E, Y, T, F |
| spine | `rr_input` | Shift+F10, F10 (queued), F7 (held), Esc (`rr_quit`), A D (held) |
| the window | `rr_onkey` (regulus.asm) | Enter = Fly; any key dismisses the About card |

The key NAMES the player reads live in four more places, all by hand:
the tutorial (`{NAME}` via rrtext's `TYPED` table - the one table of
typed names), the foot and hint strings (`nv_s_hint`, `nv_s_cfoot`,
`nv_s_cfsk`, `nv_s_mfoot`, `nv_s_gflk`, `nv_s_answ`, `nv_s_rdeb` in SCR/NAV;
`sh_s_esc`, `sh_s_shint`, `sh_s_rhint`, `sh_s_ohint`, `sh_s_fhub*` in SHL;
`st_s_f*` in STN), their Python mirrors (`rrnav.OFFER_FIELD`,
`rrship.SALV_KEY`, `rrship.POP_KEY`, `rrscanproto.MSGLINE_B`), and the
suite's key presses (`"KeyX"` and friends in `tests/regulus*.py`, no shared
helper).

**The small refactor that makes a typed key one line**: an include,
`apps/regulus/rrkeys.inc`, of equates - `RRK_SCAN equ 'X'`, `RRK_HAIL
equ 'C'`, `RRK_HELP_F equ 3Bh`, ... - included by SCR, SHL and STN in place
of their literals, read by `rrtext.py` for `TYPED` (as `spine_keys` reads
`rr_keys`), and by `rrprobe.K` so the rows press `K["RRK_SCAN"]` through one
helper (`rrprobe.keyname(K["RRK_SCAN"])` -> `"KeyX"`). **Cost: 0 bytes in
every module** (an equate assembles to the same immediate) plus ~40 lines of
Python; the strings that NAME a key (`X:CLOSE`) can be built with `%strcat`
from the same equate, also 0 bytes. A dispatch TABLE per screen (key, near
handler) would be 3 bytes an entry plus a ~12-byte loop: about break-even
against today's `cmp`/`je` pairs (4-5 bytes each), and not worth doing for
its own sake.

**What each proposal costs, in bytes (estimates, not builds):**

| change | where | bytes |
|---|---|---|
| F1 HELP (H kept) | SCR `nv_ksys` +1 compare; STN's menu/hold +1 compare; SHL must not take F1 as an option | SCR +6, STN +6 (x2 sites), SHL 0 (`sh_otab` data) |
| F2-F5 options | `sh_otab`'s key column | 0 |
| F6 SOUND | an `sh_otab` key byte for `RRO_SOUND` (it has 0 = none today) | 0 |
| F8 PAUSE | SHL: a byte and a mode-less hold of the tick (the spine's `RRDF_HOST`-like skip, or a PAUSE row) | spine ~20, SHL ~30; design first |
| 1 / 2 / 3 for U / V / P | `sh_flight`'s three compares | 0 (letters change) |
| Y/Enter, N/Esc everywhere | `sh_tconf`, `st_kask`, `nr_key`'s ask | ~6 each |
| arrows by scancode (Num Lock) | SCR's `nv_kpanel`/`nv_kmap`/`nv_kgal` drop their `or al, al` test; STN's `st_arrow` likewise; SHL's digit test checks AH < 0Bh | SCR -6, STN -4, SHL +5 |
| `rrkeys.inc` | every module | 0 |

**The tutorial and the hints after a rebinding**: the control lists
regenerate from the tables (`rrtext.py --emit`); the hand-written hint
strings and their Python mirrors are edited together (a grep for `X:`,
`|ESC|`, `D:INFO`); the FLYING page holds 12 rows on the 320-wide view, so
the throttle shares one line (`W/S A/D  THROTTLE; 0/FULL`) - a page that
gains a line must lose one (rrtext's selfcheck refuses an overflow).

---

## 5. The audit: every key the code read (HISTORICAL: the tip before WASD)

Columns: **key**, **action**, **handled** (file: routine), **shown** (where
the player is told: a hint string, the tutorial's controls list, or no).
"Today" means the tip before this change; section 6 marks what WASD moved.

### 5.1 The spine (`regulus.asm`), every mode

| key | action | handled | shown |
|---|---|---|---|
| F7 (held, edge) | FRAMES A SECOND on/off (`RRDF_FPS`) | `rr_input` (key map 41h) | no |
| Shift+F10 | the debugger in or out (debug builds; nothing in a release) | `rr_input` -> `rr_dbgtog` | tutorial (DEBUG is in `TYPED`; not on a page) |
| F10 | queued to the mode modules (SAVE NOW) | `rr_input` | see SHL |
| Esc | in a mode that does not take the keys: leave the bracket | `rr_input` `.esc` | no |
| any typed key | into the key queue for the owner slot (8 a frame) | `rr_input` `.ring` | - |

### 5.2 FLT and NAV: held keys (`rr_keys`, the input word)

| key | bit | action | handled | shown |
|---|---|---|---|---|
| Down / Up | 0, 1 | pitch (Down = nose up) | FLT step 2 | tutorial p.1 |
| Left / Right | 2, 3 | yaw | FLT | tutorial p.1 |
| Q / E | 4, 5 | roll | FLT | tutorial p.1 |
| A / Z | 6, 7 | throttle up / down (stops at 0; a new press goes on) | FLT step 4 (`thrust_rule`) | tutorial p.1 |
| Space | 8 | main gun | FLT | tutorial p.4 |
| Ctrl, X | 9 | alt mount | FLT | tutorial p.4 ("CTRL/X") |
| Tab | 10 | next target; nav mode: next point | FLT, NAV (`nv_tabskip`) | tutorial p.2 |
| F | 11 | flare | FLT | tutorial p.4 |
| N | 12 | nav mode (edge) | NAV `nv_tick` | tutorial p.2 |
| J | 13 | jump / abort (edge) | NAV | tutorial p.2 |
| Enter | 14 | the offer (dock, lane) (edge) | NAV | tutorial p.2; the message line `ENTER:...` |
| B | 15 | COURSER burns, held | FLT `fl_courser` | tutorial p.4 |

### 5.3 SHL in the flying modes (FLIGHT, SYSTEM, JUMP, LANE, DEMO): `sh_flight`

| key | action | handled | shown |
|---|---|---|---|
| Esc | a run: save and leave to the title; a Skirmish/SYS: SETUP (not when a panel took it: `RRSP_HOLD`) | `sh_flight` `.on2` | tutorial p.7 (QUIT "SAVE AND LEAVE") |
| F10 | a run: SAVE NOW (not in a LANE: refused) | `sh_flight` `.k1` | tutorial p.7 (SAVE) |
| F9 | save the flight's recording | `sh_flight` `.k1b` -> `sh_save` | RESULT's hint only |
| P | power routing BAL -> SHD -> WPN (EVT_ROUTE) | `sh_flight` `.kf` | tutorial p.4; the NOTE |
| U / V | utility slot 1 / 2 (EVT_UTIL) | `sh_flight` `.kf1` | no |
| S | a Skirmish (mode FLIGHT): the enemy's scan (`RRSL_SSCAN`) | `sh_flight` `.kf2` | no |
| F1 F2 F3 F4 | a graphics option, said in the NOTE | `sh_fkey` / `sh_otab` | OPTIONS page |
| DEMO: any key | back to the title | `sh_demo` | the NOTE |
| (rank) | a frame keeps Esc over F9/F10 over an F key or P over the rest | `sh_krank` | - |

### 5.4 SCR in SYSTEM: `nv_ksys`

| key | action | handled | shown |
|---|---|---|---|
| Esc | a console form: put it away (else SHL's) | `nv_ksys` | the form's foot `ESC:CLOSE` |
| S | SCAN (the S rule: compact, full, the pod's, a field's, the selection's; jammed by a pulsar) | `nv_kscan` (rrnavp2.inc) | tutorial p.3; foot `S:FULL SCAN` |
| C | answer a hail / hail here's station; close a hail's form | `nv_kcomm` | tutorial p.3; message line `C:ANSWER` |
| I | the hold (a run, out of contact) | `nv_kinv` (rrscri.inc) | tutorial p.5 |
| H | the tutorial pages (a run; in contact only in debug mode) | `nv_khelp` | tutorial p.5 |
| R | salvage / mine | `nv_ksalv` (rrpod.inc) | tutorial p.3; message line `R:SALVAGE ...` |
| M | the system map (out of contact) | `nv_ksys` `.m` | tutorial p.2 |
| G | the galaxy map (a run, out of contact) | `nv_ksys` `.m` | tutorial p.6 |

### 5.5 SCR's screens

| screen | key | action | handled | shown |
|---|---|---|---|---|
| viewfinder (PANEL) | S, C, Esc | close it | `nv_kpanel` | foot `S:CLOSE PGDN:MORE` |
| | PgDn / Right, PgUp / Left | page the text | `nv_kpanel` | foot |
| | Up / Down | move the choice (with options) | `nv_kpanel` | foot `UP/DN ENTER:CHOOSE` |
| | Enter | all the text now; take the choice; close (no options) | `nv_kpanel` `.ent` | foot |
| system MAP | Esc, M | back | `nv_kmap` | foot `M:BACK` |
| | G | the galaxy map | `nv_kmap` | no |
| | J, Enter | engage the choice | `nv_kmap` | foot `J,ENTER:ENGAGE` |
| | Up / Down | the choice | `nv_kmap` | foot `ARROWS:SELECT/PAGE` |
| | Left / Right | the short scan's page, the next or the one before, round: a station's scan, SERVICES (FUEL, OFFERS) and PRICES, a settled planet's scan and PRICES, anything else the scan alone (REGULUS-SPEC 17.12.1.5, 17.12.1.6, 2026-12-13) | `nv_kmap` | foot `ARROWS:SELECT/PAGE`, the mark `<i/n>` (none with one page) |
| | F10 | a run: back to SYSTEM, which saves | `sc_frame` | no |
| galaxy map | Esc, G | back to SYSTEM | `nv_kgal` (rrgmap.inc) | foot `G BACK` |
| | M | the system map | `nv_kgal` | foot `M SYSTEM` |
| | arrows, Tab | look / step | `nv_kgal` | foot `ARROWS LOOK` |
| DOCK screen | Esc, Enter (after a quiet frame) | back to SYSTEM | `nv_kdock` (rrnavp3.inc) | `ENTER OR ESC: LEAVE` |
| | F10 | a run: back, saves | `sc_frame` | no |

### 5.6 STN: the hold, the station, the pages, a talk (`rrstn.asm`, `rrstnpg.inc`, `rrtalk.inc`)

| screen | key | action | handled | shown |
|---|---|---|---|---|
| any | D | the POPUP (INFO); any key closes it | `st_key` | `D:INFO` |
| any | F10 | save on the way out (`RRSL_SAVE`) | STN / SHL link | no |
| HOLD | arrows | the cursor | `st_kinv` -> `st_move` | no |
| | E, then Y | eject the stack | `st_kinv`, `st_kask` | `E:EJECT`, `Y/N` |
| | Tab | next tab (CARGO, STATUS, PARTS) | `st_kinv` | `TAB` |
| | Up / Down (PARTS) | a slot | `st_kinv` | no |
| | I, Esc | back | `st_kinv` | `I:OUT` |
| | H | the tutorial | `st_kinv` | no |
| STATION menu | Up / Down, Enter | choose | `st_kstn` | `ENTER:CHOOSE` |
| | Esc | LAUNCH | `st_kstn` | `ESC:OUT` |
| | H, T | the tutorial, the pilot's talk | `st_kstn` | tutorial p.8 (TALK; the page writes UP/DOWN, ENTER, TAB, ESC by hand) |
| SELL | arrows, Enter, Esc | the cells, sell, the menu | `st_kstn` | `ENTER:SELL` |
| OUTFIT | Up / Down, Enter, Esc | slots and form | `st_kout` | `ENTER:FIT ESC:BACK` |
| REFUEL | Up / Down; Left / Right; F; Enter; Esc | the tank; the amount; fill both; buy; the menu | `st_kfuel` | `ENTER:BUY F:FILL` |
| BUY (market) | Up / Down, Enter, Esc | the row, buy a unit, the menu | `st_kmkt` | `ENTER:BUY ESC:MENU` |
| PAGES (tutorial, arrival) | Enter; Right / Left; Esc; H | on (done past the last); on / back; done; done | `st_kpg` | `ENTER:NEXT ESC:BACK`, `ENTER:ON ESC:SKIP` |
| a TALK | Enter; Up / Down; Esc | the rest of the text / take; the choice; leave (the last choice) | `st_ktalk` | `ARROWS ENTER ESC` |

### 5.7 SHL's pages: title, SETUP, OPTIONS, NEW RUN, RESULT

| screen | key | action | handled | shown |
|---|---|---|---|---|
| TITLE | 1-9 | select a slot | `sh_tkey` | `|1-9| SLOT` |
| | D, then Y | delete the slot (any other key keeps) | `sh_tkey`, `sh_tconf` | `|D| DELETE`; `Y DELETES ANY KEY KEEPS` |
| | O | the options page | `sh_tkey` | `|O| OPTIONS` |
| | Esc | quit | `sh_tkey` | `|ESC| QUIT` |
| | Up / Down | the two choices | `sh_tkey` | no |
| | Left / Right | CONTINUE / ABANDON RUN (then `Y/N`) | `sh_tkey` | `?  Y/N` |
| | Enter | the choice (a run, QUICK SKIRMISH) | `sh_tkey` | no |
| | (idle) | the demo | `sh_title` | - |
| SETUP | Up / Down; Left / Right | the row; its choice | `sh_setup` | `|ARROWS| CHOOSE` |
| | L | the enemy's livery | `sh_setup` | no |
| | 0-9 A-F, R | SYS's seed: a digit, a roll | `sh_hexkey` | no |
| | Enter / Esc | fly / the title | `sh_setup` | `|ENTER| FLY |ESC| BACK` |
| OPTIONS | Up / Down; Left / Right / Enter; F1-F4; Esc | the row; toggle; that option; back | `sh_config` | `|ARROWS| CHANGE |ESC| BACK`; each row's key |
| NEW RUN hub | arrows; Enter; S; Esc; (debug) 0-F | the five targets; open / start; start; the title; the seed | `nr_khub` | `|ARROWS| |ENTER| OPEN |S| START |ESC| BACK` |
| NEW RUN pages | Tab; Up / Down (Left / Right on PILOT); Enter; Esc | on; the cursor; take / buy; back | `nr_key` | `|TAB| ON`, `|^V| SHIP |ENTER|`, `|< >| PILOT` |
| | (buy question) Enter / Esc | buy / not | `nr_key` | `|ENTER| BUY |ESC| NO` |
| RESULT | Enter, Esc; F9 | SETUP or the title; save the recording | `sh_result` | `|ENTER| ... |F9| SAVE FLIGHT` |

### 5.8 Outside the bracket, and the debug build

| where | key | action | handled | shown |
|---|---|---|---|---|
| the window (desktop) | Enter | Fly (the Game menu's item) | `rr_onkey` | the menu |
| | any key | dismisses the About card | `rr_onkey` | no |
| DBG (debug build) | Shift+F10 | in / out; DBG has no keys of its own (the host drives it through the mailbox) | spine | no |

### 5.9 `tools/rrtext.py`'s names (what the tutorial prints)

`HELD` names bits, read out of `rr_keys` (PITCH, YAW, ROLL, THRUST, FIRE1,
FIRE2, NEXT, FLARE, NAV, JUMP, ACT, BURN); `TYPED` names the rest by hand:
MAP M, SCAN S, HAIL C, ROUTE P, HOLD I, HELP H, TALK T, SAVE F10, QUIT ESC,
DEBUG SHIFT+F10, SALVAGE R, GALAXY G. Missing from both: U/V, F9, F7,
F1-F4, Esc's other meanings.

---

## 6. The cross-table: each key against every mode (HISTORICAL: the tip before WASD)

Modes: **FLT** = FLIGHT (Skirmish), **SYS** = SYSTEM (and JUMP/LANE where
the same), **PNL** = the viewfinder, **MAP** = system map, **GAL** = galaxy
map, **DCK** = the dock screen, **HLD** = the hold, **STN** = a station,
**PG** = pages, **TLK** = a talk, **TTL** = title, **SET** = SETUP, **OPT**
= options, **NR** = NEW RUN, **RES** = result. "." = nothing (silently).
**Bold** = a clash or an inconsistency (notes below).

| key | FLT | SYS | PNL | MAP | GAL | DCK | HLD | STN | PG | TLK | TTL | SET | OPT | NR | RES |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| W | . | . | . | . | . | . | . | . | . | . | . | . | . | . | . |
| A | thr up | thr up | . | . | . | . | . | . | . | . | . | . | . | (hex) | . |
| S | **scan** | **scan** | **close** | . | . | . | . | . | . | . | . | . | . | **start** | . |
| D | . | . | . | . | . | . | **info** | **info** | . | . | **delete** | (hex) | . | (hex) | . |
| Z | thr dn | thr dn | . | . | . | . | . | . | . | . | . | . | . | . | . |
| X | alt fire | alt fire | . | . | . | . | . | . | . | . | . | . | . | . | . |
| Q / E | roll | roll | . | . | . | . | **E eject** | . | . | . | . | (E hex) | . | (E hex) | . |
| C | . | hail | close | . | . | . | . | . | . | . | . | (C hex) | . | (C hex) | . |
| R | . | salvage | . | . | . | . | . | . | . | . | . | **roll seed** | . | (debug) | . |
| F | flare | flare | . | . | . | . | . | **fill (REFUEL)** | . | . | . | (F hex) | . | (F hex) | . |
| P | route | route | . | . | . | . | . | . | . | . | . | . | . | . | . |
| U / V | utility | utility | . | . | . | . | . | . | . | . | . | . | . | . | . |
| B | burn | burn | . | . | . | . | . | . | . | . | . | (B hex) | . | (B hex) | . |
| N | . | nav mode | . | . | . | . | . | . | . | . | . | . | . | . | . |
| J | . | jump | . | engage | . | . | . | . | . | . | . | . | . | . | . |
| M | . | map | . | back | sys map | . | . | . | . | . | . | . | . | . | . |
| G | . | galaxy | . | galaxy | back | . | . | . | . | . | . | . | . | . | . |
| I | . | hold | . | . | . | . | back | . | . | . | . | . | . | . | . |
| H | . | help | . | . | . | . | help | help | done | . | . | . | . | . | . |
| T | . | . | . | . | . | . | . | talk | . | . | . | . | . | . | . |
| E | (roll) | (roll) | . | . | . | . | eject | . | . | . | . | . | . | . | . |
| L | . | . | . | . | . | . | . | . | . | . | . | livery | . | . | . |
| O | . | . | . | . | . | . | . | . | . | . | options | . | . | . | . |
| Y | . | . | . | . | . | . | confirm | . | . | . | confirm | . | . | . | . |
| 1-9 | . | . | . | . | . | . | . | . | . | . | slot | (hex) | . | (hex) | . |
| Tab | next tgt | next tgt/pt | . | . | step | . | next tab | . | . | . | . | . | . | on | . |
| Space | fire | fire | . | . | . | . | . | . | . | . | . | . | . | . | . |
| Ctrl | alt fire | alt fire | . | . | . | . | . | . | . | . | . | . | . | . | . |
| Enter | **(held: no offer)** | offer | take/more | engage | . | leave | . | choose | next | take | choose | fly | toggle | open | back |
| Esc | **SETUP** | **save + title** (run) | close | back | back | leave | back | **LAUNCH** | done | leave | **quit** | title | back | back | back |
| arrows | pitch/yaw | pitch/yaw | page/choice | choice (Up/Dn) | look | . | cursor | menu | page | choice | choices | rows | rows | cursor | . |
| PgUp/PgDn | . | . | page | . | . | . | . | . | . | . | . | . | . | . | . |
| F1-F4 | option | option | **.** | **.** | **.** | **.** | **.** | **.** | **.** | **.** | . | . | option | . | . |
| F7 | fps | fps | fps | fps | fps | fps | fps | fps | fps | fps | fps | fps | fps | fps | fps |
| F9 | rec | rec | **.** | **.** | **.** | . | . | . | . | . | . | . | . | . | rec |
| F10 | **(Skirmish: NO RUN)** | save | **.** | save+back | **.** | save+back | save out | save out | . | . | . | . | . | . | . |
| Shift+F10 | dbg | dbg | dbg | dbg | dbg | dbg | dbg | dbg | dbg | dbg | dbg | dbg | dbg | dbg | dbg |

**What the cross-table shows:**

1. **S meant three things**: scan in flight (and the panel's close), START
   on the NEW RUN hub. With WASD, S is the throttle; the hub's S stays
   harmless (different screen) but reads oddly - Q167.
2. **D meant delete (title) and INFO (hold, station)**, and now full
   throttle (flight). The modes never overlap (D outside a flying mode
   clears the setting), so nothing misfires - Q164 asks whether the one-key
   one-meaning rule should still move INFO.
3. **Esc is five different things**: SETUP (a Skirmish), save-and-title (a
   run), LAUNCH (a station's menu), quit (the title), and "back" everywhere
   else. All are "up one level" in a hierarchy, but a run's Esc and the
   title's Esc have large consequences on one press - Q163.
4. **F1-F4 and F9 do nothing in the screens** (the keys go to SCR or STN,
   which do not read them), and **F10 does nothing in a viewfinder or the
   galaxy map** while it saves from the system map and the dock. Silent
   nothing, not harm; Q168 proposes F keys answering everywhere.
5. **Enter is held AND typed**: a Skirmish's flight has no offer, so a held
   Enter is nothing there; the menus' Enter is the same physical key. This
   is 17.5's rule working, not a clash.
6. **Hex digits on SETUP and NEW RUN** (debug) take A-F - so A, B, C, D, E,
   F mean digits there. Debug pages only; KEEP.
7. **Y is the only confirmation**, except the NEW RUN buy question (Enter
   yes, Esc no) and ABANDON RUN (`Y/N`, where N is just "any other key").
   One rule would do - Q165.
8. **Typed arrows with Num Lock ON** (found reading the code, not tried on
   the glass): SCR's screens (`nv_kpanel`, `nv_kmap`, `nv_kgal`) and STN's
   `st_arrow` take an arrow only when AL is 0 (or E0h), so with Num Lock on
   the keypad's '8' is not Up there; and the TITLE reads digits before
   arrows, so keypad Up selects slot 8. SHL's other pages compare AH only
   and work. The held arrows (flight) are scancodes and are unaffected -
   Q166.
9. **Ctrl held with a typed key**: Ctrl is the alt mount, and a typed key
   pressed while it is held arrives as a control code (Ctrl+C is 03h, not
   'C'), so hail/scan/salvage are lost while the alt mount fires. Rare in
   practice; Q169.
10. **U, V, F9, F7 and F1-F4 appear in no tutorial list.**

---

## 7. What WASD moved (built, REGULUS-SPEC 19.12.1)

| key | before | after |
|---|---|---|
| W | nothing | throttle UP, held (bit 6) |
| S | SCAN (typed: SYSTEM, the viewfinder's close, a Skirmish) | throttle DOWN, held (bit 7) |
| A | throttle up, held | throttle to 0: a setting the spine flies (no input bit) |
| D | nothing in flight | throttle to the top: a setting the spine flies |
| X | alt mount, held (with Ctrl) | SCAN (typed), everywhere S scanned |
| Z | throttle down, held | nothing (free) |
| Ctrl | alt mount | alt mount (alone now) |

Recordings are by input WORD (the sim's action bits), not by key, so none
regenerates and `RR_SIMVER`/`RR_ABI` do not move. A and D are settings:
the spine presses W's or S's bit for the player at the class's own rate
until the speed is reached, W or S is held, or a non-flying mode comes up.

---

## 8. What the answers moved (built, REGULUS-SPEC 19.12.2, `RR_ABI` 111)

| key | before | after | whose |
|---|---|---|---|
| F1 | BACKDROP INTERLACE | HELP in every mode of a run (H too) | SCR `nv_ksys`, SCR's screens (help owed, `nv_khp`), STN `st_key` (as H) |
| F2-F5 | DUST, PORTRAITS, FAST BACKDROPS, (free) | INTERLACE, DUST, PORTRAITS, FAST BACKDROPS | SHL `sh_otab` |
| F6 | free | SOUND on/off | SHL `sh_otab` (`RRO_SOUND`) |
| F8, P | free; P the routing | PAUSE: no tick, no sound service, `PAUSED`; any key resumes | SHL `sh_flight`, the spine (`RRSV_PAUSE`, `RRDF_PAUSE`) |
| Z | free | the power routing | SHL `sh_flight`, `sh_krank` |
| 1, 2 | the title's slots only | utility slots 1, 2 in flight (the title's slots too) | SHL `sh_flight` |
| U, V | the utilities | free | - |
| Esc (a run's flight) | saved and left | `LEAVE? Y/N`, paused; Y, Enter or Esc again leaves | SHL `sh_flight` |
| Y, Enter / N, Esc | Y only (Enter/Esc on NEW RUN's buy) | yes / no at every question | SHL `sh_yes`, STN `st_kask` |
| F2-F6, F9, F10 in a screen | nothing (F10: the map and the dock went back to SYSTEM to save) | the option, the recording, THE RUN SAVED IN PLACE | SHL `sh_skeys` (the screens' rows' `M1.TICK`) |
| arrows (Num Lock on) | ignored on SCR's screens and STN's; keypad Up = slot 8 on the title | arrows everywhere; the title's slots the top row's | SCR, STN `st_arrow`, SHL `sh_tkey`, `sh_hexkey` |
| D (HOLD, PARTS, SELL) | the popup | nothing: Enter opens it; on SELL the popup's Enter sells | STN `st_key`, `st_kstn` |
| S (NEW RUN's hub) | START | nothing (Enter on START RUN) | SHL `nr_khub` |
| X C R I H M G in SYSTEM, Z 1 2 P | the character (lost with Ctrl held) | the SCANCODE (Ctrl held too) | SCR, SHL, `rrkeys.inc` |


**What it cost (the build):** the spine +38 bytes, SHL +139 (M1 idle 362 ->
222), SCR -7, STN +11, FLT and NAV 0 - REGULUS-SPEC 19.12.2 itemises it. The
proposal's estimates above were per key; most of SHL's bytes are the two
things the proposal left to design, PAUSE and the screens' F keys.
