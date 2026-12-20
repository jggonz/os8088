#!/usr/bin/env python3
"""rrtalk.py - Regulus Run's CONVERSATIONS (REGULUS-SPEC 20): hails,
discussions, choices and outcomes, written as plain text under
apps/regulus/art/talks/*.txt and compiled into NODE entries of the STORY
topic (rrtext.py packs them; the topic store holds them in RAM, 19.11.2).
STN's engine (apps/regulus/rrtalk.inc) plays them; play() here is the
NORMATIVE reference the guest is held exact to. Standard library only.

    python3 tools/rrtalk.py --check          every graph walked: no dead end,
                                             every op the guest's, every text
                                             fits both pages; the byte costs
    python3 tools/rrtalk.py --show NAME      a conversation's pages, both forms
    python3 tools/rrtalk.py --play NAME K..  play it: K a choice (1-4) or esc
    python3 tools/rrtalk.py --selfcheck      the format's own laws, red arms

THE SOURCE (one or more conversations a file; '#' starts a comment line):

    topic STORY|HAILS|PARLEY  the TOPIC the talks below go into (19.11; the
                              default STORY): a topic's nodes are numbered
                              from 0 by themselves, and a talk is opened by
                              (topic, node) - REGULUS-SPEC 21.3
    talk NAME                 a conversation; its first node is its START
    start NODE                another ENTRY: a node an opener may open (the
                              station talks' HAIL2 and HAIL3, REGULUS-SPEC
                              21.3) - --check walks from every entry
    esc end|last              Esc ends the talk at once (end: the backstory's
                              SKIP), or takes the node's LAST choice (last,
                              the default: the decline a hail ends with)
    node NAME                 a node: one page
    who station|pilot|player|none   the speaker: its portrait box (a station
                              a framed placeholder at the right, a pilot the
                              target portrait at the right, the player the own
                              portrait at the left, none no box) and its name
    title TEXT                the name row; default {NAME}, the speaker's
                              own (the station record's, the pilot's)
    text WORDS ...            the paragraph (lines join with a space)
    para                      a new paragraph
    services                  a paragraph the guest makes: the station's
                              offered services, one a line
    choice LABEL [: OP ARGS; OP ARGS ...] -> NODE|END
                              up to four; LABEL <= 23 cells. The OPs run in
                              order when it is taken: CONDITIONS first (any
                              that fails GREYS the choice and Enter on it
                              says why), then ACTIONS. A node with one
                              unconditional choice is a "continue".

    A REQUIREMENT (REGULUS-SPEC 20.13): `need RES N` among a choice's ops is
    `has RES N` with its conditions and `take RES N` first of its actions -
    the choice greyed, its row reading "LABEL (NEED N RES)", until the run
    holds N of RES, and taking it spends them. RES a RESOURCE's name (RES
    below: a trade good by its item name - FOOD, ORE ... - or CR, the run's
    credits; since RR_ABI 105 a THING too - a part, a weapon or a utility,
    `_` for a space: PLANT_MK2), counted UNFITTED in the hold (an instance
    as its bare item); N a whole number, a thing's 1..8 (CR: $0 / $1 too).
    `give RES N` is the opposite, an outcome that grants (credits to
    CR_MAX; an item where a BOUGHT one lands - a rack weapon an instance
    with its first rack - and what does not fit LEFT BEHIND and SAID on the
    next node's foot, 20.13.1). `room RES N` is the condition that the hold
    takes N more now (HOLD FULL); a choice that ends the talk may give one
    item, and only behind its room. A choice that gives MCARGO (a
    mission's crate) carries `room MCARGO N` among its conditions,
    wherever it goes (REGULUS-SPEC 24.11.1: with no free cell it greys,
    and its `mstep` never runs), and a step's node with one offers a way
    that keeps the step: `mstep open` (the step left OPEN, its pickup
    firing again on the way back) - as its LAST choice behind `ifnoroom
    MCARGO N` (room MCARGO N's inverse, the crate choice's N), which HIDES
    it while the hold has room (2026-12-14). A label and its "(NEED N RES)"
    together are at most 23 cells.

    THE ROLL (REGULUS-SPEC 20.14): a choice that ends `-> ROLL` (or `-> ROLL
    PLACE`) is followed by 2..4 OUTCOMES, one picked by the dice when it is
    taken - the choice's own ops first (its conditions grey it, its actions
    run whatever the outcome), then the outcome's actions and its node:

        choice SEARCH THE HOLD : takefuel 1 -> ROLL
        roll 160 -> NOTHING
        roll 96 [+64 fitted MASTHEAD] [-32 iftier 4] : givecr 200 -> FOUND

    `roll W [MOD]... [: ACTIONS] -> NODE|END`: W the base WEIGHT 0..255; a
    MOD `[+D COND ARGS]` / `[-D ...]` (D 1..127, at most two) adds D to W
    while its one CONDITION holds; the weight is clamped 0..255. The dice:
    rrtalk.roll - HERE and outcome 1's node, mixed with the lanes crossed
    unless PLACE (a fact of the place: every visit alike). Odds are not
    shown. Outcome 1 is the one an all-zero roll takes. A `fitted` mod that
    raised the outcome picked is SAID in its node's foot: HUSH HELPED.

    `default` before a `choice` makes it THE DEFAULT (REGULUS-SPEC 20.8.2,
    the owner, 2026-12-16): the cursor starts on it, so a bare Enter takes
    it (else the node's first). At most one a node, never the first (it is
    already), never in a node whose first choice an `ifnews` hides. THE
    RULE (--check): a choice that SPENDS CREDITS (`takecr`) in a node where
    another choice is a FIGHT (`fight`, a roll, or a node a fight is one
    choice from) is never the default - a stray Enter fights, never pays.

    `head TEXT` before a `choice` gives it a HEAD (REGULUS-SPEC 24.9.2, the
    owner, 2026-12-13): TEXT a line of its own at the text column, then the
    choice's row under it (its label a cell in, at cell 3, `->` its mark
    when chosen: the label 22 cells at most), then a blank row - THE BOARD's `1: {D1}` over
    the offer it names. Drawn with the choices, never typed; at most a text
    width (25 cells) and never past the node's rows (--check).

    Tokens in a text or a label: {NAME} the speaker's name (8 cells), {0}
    and {1} the opener's two values (V0, V1: an amount, decimal, 5 cells).
    Key names ({THRUST} ...) are rrtext.keys()'.

THE BYTES (a NODE entry of the STORY topic, kind RRK_STORY_NODE, id the
node's number; the head is every topic entry's, 19.11.1):

    db pic, db picid          3 a portrait (picid its side: 0 own, 1 the
                              target's); 0 the station's placeholder; 0FFh none
    the TITLE, NUL-ended      T_NAME (01h) alone: the speaker's name
    the SUB, NUL-ended        (empty)
    db paragraphs, each: the text NUL-ended, the narrow and the wide line
       lists (rrtext's). A paragraph that is T_SVC (04h) alone is made by
       the guest (one line a service offered)
    db n | d << 3 | E_END (80h: esc end) n = 1..4 choices, d the DEFAULT
       (0..3: the choice the cursor starts on, 20.8.2), each:
       the LABEL, NUL-ended (with a `head` line: the label, T_HEAD 0Ch,
       the head's text - 24.9.2's interleaved board)
       OPs: db op, its operand bytes (OPS[op]) ...; db 0
       db next: a node, or END (0FFh)
    A ROLL (20.14) is the choice's last op, 3Ch, kind `L`: db len (the body
    after it, <= 255), db n | 80h PLACE, then per outcome db w, db nmods,
    per mod (db delta, signed; its condition op and operands), its actions,
    db 0, db next - the tail a choice has, so the guest runs an outcome as
    it runs a choice. The choice's own next is outcome 1's.

    Tokens in a stored text: T_NAME 01h, T_V0 02h, T_V1 03h (the wrap counts
    each at its widest: 8, 5, 5 cells, so a line never overflows).

A node costs 4 (its index row) + 2 + the title + 2 + 1 + per paragraph
(the text + 3 + 2 a line) + 1 + per choice (the label + 3 + its ops); see
--check's table. The op table below is THE vocabulary: a new discussion is
data only.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

TALKDIR = os.path.join(ROOT, "apps", "regulus", "art", "talks")
END = 0xFF
E_END = 0x80            # the choice count byte: Esc ends the talk
D_SHIFT = 3             # ...bits 3-4: THE DEFAULT, the choice the cursor starts on (20.8.2)
MAXCH = 4
T_NAME, T_V0, T_V1, T_SVC, T_PLACE = 1, 2, 3, 4, 5
T_B1 = 6                # (REGULUS-SPEC 24.9, M4) {B1}..{B3}: the board's offers
B_CELLS = 22            # a board row: the NAME (16 cells), a space, the PAY
T_D1 = 9                # (REGULUS-SPEC 24.9.2, 2026-12-12) {D1}..{D3}: where
D_CELLS = 17            # the board's offers go - `IN THIS SYSTEM`, or the
#                         step 1 system's name (8), `, `, its jumps `n JUMPS`
T_HEAD = 0x0C           # (REGULUS-SPEC 24.9.2, 2026-12-13) a choice's HEAD: the
#                         label, T_HEAD, the head's text - a line of its own
#                         over the choice's row, and a blank row after it
TOKW = {T_NAME: 8, T_V0: 5, T_V1: 5, T_PLACE: 8,
        T_B1: B_CELLS, T_B1 + 1: B_CELLS, T_B1 + 2: B_CELLS,
        T_D1: D_CELLS, T_D1 + 1: D_CELLS, T_D1 + 2: D_CELLS}    # each token's widest
TOKSRC = {"{NAME}": T_NAME, "{0}": T_V0, "{1}": T_V1, "{PLACE}": T_PLACE,
          "{B1}": T_B1, "{B2}": T_B1 + 1, "{B3}": T_B1 + 2,
          "{D1}": T_D1, "{D2}": T_D1 + 1, "{D3}": T_D1 + 2}
# ({PLACE}, REGULUS-SPEC 21.15.3: the node the last `learn` named)
V_V0, V_V1 = 0xFFFF, 0xFFFE                     # an amount operand naming V0/V1
PIC_NONE, PIC_STN, PIC_FACE = 0xFF, 0, 3
WHO = {"station": (PIC_STN, 0), "pilot": (PIC_FACE, 1), "player": (PIC_FACE, 0),
       "none": (PIC_NONE, 0)}
NFLAGS = 16             # the run's talk flags (RRRN_TFLAGS, a word)
TF_TAKEN = 15           # (RR_ABI 116, REGULUS-SPEC 22.16.2) RESERVED: a site's
                        # content taken - set by a take talk's taking choice,
                        # read and cleared by SCR's nv_sitet (the site SPENT)
TAKE_TALKS = ("SITEFUE", "SITESTA", "SITEDEP")    # the talks that may set it
TF_NEWS = 14            # (REGULUS-SPEC 21.15.7, the owner 2026-12-13) RESERVED:
                        # the hailing station HAS NEWS - SCR's nv_news sets or
                        # clears it as it opens a station's FIRST hail (its roll,
                        # station_news); `ifnews` reads it, nothing else may
NEWS_RATE = 85          # (21.15.7) a station has news when its roll's byte is
                        # below this: 85/256, about one station in three (a
                        # BALANCE KNOB: REGULUS-ECONOMY-PLAN's balance notes)
NEWS_SALT = 0x4E        # ...the roll: hi(rrgal.mix(the system's seed, SALT << 8
                        # | the station's POI)) - a key no other hash uses
CR_MAX = 9999999
RATE = 1                # the typing: characters a simulation tick (36.4 Hz:
                        # the frame loop's tick counter runs in every mode)

# THE OPS: name -> (code, operand kinds, guest?). Operand kinds: 'v' an
# amount (dw; $0/$1 the opener's V0/V1), 'b' a byte, 'f' a flag (0..15),
# 's' a service mask (RRSS_* bits), 'u' a SHIP UPGRADE (SHIP_UPS' id,
# by name: 20.13.2), 'k' an INTEL KINDS byte and 'w' a WHERE byte
# (21.15.3: `stats+prices near 2`, rrgal.intel_kinds / intel_where), 'S' a
# SITE KIND byte (22.14: rrsite.TALKNAMES' id, 80h `known` - `site
# FUEL_CACHE near 2 known`).
# CONDITIONS are 01h..1Fh, ACTIONS 20h..
# 'guest' False: RESERVED - the reference plays it, the guest has no code
# yet, and --check refuses it in a shipped talk.
OPS = {
    # conditions
    "ifcr":     (0x01, "v", True),      # the run's credits >= v
    "ifcargo":  (0x02, "", True),       # trade goods in the hold (items 1-8)
    "ifflag":   (0x03, "f", True),      # a talk flag set
    "ifnot":    (0x04, "f", True),      # ...clear
    "ifsvc":    (0x05, "s", True),      # the speaking station offers every bit
    "has":      (0x06, "rv", True),     # (20.13) the run holds v of resource r
                                        # (the code reserved as `ifitem`)
    "room":     (0x07, "rv", True),     # (20.13.1) the hold takes v more of item r
                                        # now (the code reserved as `ifroom`)
    "canup":    (0x0B, "u", True),      # (20.13.2) a grade more of ship upgrade u
                                        # exists (AT ITS MAX)
    "canlearn": (0x0C, "kw", True),     # (21.15.3) WHERE names a node lacking a
                                        # kind of KINDS (NOTHING NEW)
    "cansite":  (0x0D, "Sw", True),     # (22.14) WHERE names a node with ROOM for
                                        # a site of KIND (NO ROOM THERE)
    "canmsn":   (0x0E, "b", True),      # (24.11) mission N takes a log slot (LOG
                                        # FULL; codes 0Fh ALREADY TAKEN, 10h NO
                                        # PLACE FOR IT are its other greys)
    "ifboard":  (0x11, "b", True),      # (24.9, M4) the board has offer N
                                        # (NOTHING POSTED)
    "iffuel":   (0x08, "b", True),      # (REGULUS-SPEC 23.8, 23.16.3) SUBSPACE fuel
                                        # >= n units (NOT ENOUGH FUEL)
    "ifplace":  (0x09, "", False),      # this place's flag (reserved: the station
                                        # record's RRFS_SPARE)
    "fitted":   (0x12, "U", True),      # (20.14) the ship flies UTILITY u (by name;
                                        # the class's stock fits too) (NOT FITTED)
    "ifclass":  (0x13, "C", True),      # (20.14) the ship is CLASS c (by name)
                                        # (WRONG SHIP)
    "iftier":   (0x14, "b", True),      # (20.14) HERE's danger tier >= n (NOT HERE)
    "ifkills":  (0x15, "v", True),      # (20.14) the run's kills >= v (NOT NOW)
    # (28.11.7, C1) CONTRABAND, LAW AND THE BACK ROOM
    "ifcontra": (0x16, "", True),       # the FIND for the speaker's faction finds
                                        # something (NOTHING TO FIND)
    "iflaw":    (0x17, "b", True),      # this system's LAW >= n (NOT HERE)
    "ifback":   (0x18, "", True),       # the speaking station has a BACK ROOM, not
                                        # lying low (NO ONE HERE)
    "iflot":    (0x19, "b", True),      # one cell holds >= n units of a good the
                                        # speaker's faction bans, and the back room
                                        # takes n more (NOTHING THEY BUY / NOT
                                        # ENOUGH ON YOU / NOT BUYING)
    "ifnews":   (0x1A, "", True),       # (21.15.7) the hailing station has news
                                        # (TF_NEWS) - failing, it HIDES its choice
                                        # (a node's first choice, its first op)
    "ifnoroom": (0x1B, "rv", True),     # (24.11.1, 2026-12-14) `room`'s inverse: the
                                        # hold does NOT take v more of MCARGO now -
                                        # failing (room there), it HIDES its choice
                                        # (a node's LAST choice, its only condition:
                                        # NO ROOM, LEAVE IT)
    # actions
    "takecr":   (0x20, "v", True),      # credits - v (floor 0)
    "givecr":   (0x21, "v", True),      # credits + v (to CR_MAX)
    "takecargo": (0x22, "", True),      # the trade goods handed over
    "set":      (0x23, "f", True),      # a talk flag set
    "clear":    (0x24, "f", True),      # ...cleared
    "greet":    (0x25, "", True),       # the station has greeted you (its
                                        # record's RRFS_GREET): no hail again
    "dock":     (0x26, "", True),       # GREET, then the station screen; ends
    "fight":    (0x27, "", True),       # the speaker engages (EVT_TALK 1); ends
    "leave":    (0x28, "", True),       # the speaker jumps away (EVT_TALK 2); ends
    "take":     (0x29, "rv", True),     # (20.13) v of resource r spent (a `has`
                                        # of it first: --check); was `takeitem`
    "give":     (0x2A, "rv", True),     # (20.13) v of resource r granted (items
                                        # as a purchase lands; no room: LEFT
                                        # BEHIND, said, 20.13.1); `giveitem`
    "takefuel": (0x2B, "b", True),      # (23.8, 23.16.3) SUBSPACE fuel - n units
                                        # (floor 0)
    "givefuel": (0x2C, "b", True),      # ...+ n units (to the tank's capacity)
    "setplace": (0x2D, "", False),      # reserved: this place's flag
    "note":     (0x2E, "b", False),     # reserved: a note line by id
    "repair":   (0x2F, "b", False),     # reserved: hull, percent
    "rep":      (0x30, "Fd", True),     # (24.10, M4R) standing: FACTION, signed delta
    "mission":  (0x31, "b", True),      # (24.11) mission N begun (0: the pending offer)
    "mstep":    (0x32, "m", True),      # (24.11) the talk's mission: step S placed,
                                        # (24.11.1) `open` (0FEh) the step left OPEN,
                                        # done (0) or fail (0FFh)
    "spawn":    (0x33, "b", False),     # reserved: a thing (a pod) by id
    "unlock":   (0x35, "P", True),      # (REGULUS-SPEC 23.18, RR_ABI 154) a
                                        # player pilot MET, by name: the card's
                                        # bit in RRRN_PMEET, META's bg_unlocked
                                        # at the run's end (NEW PILOT MET); a
                                        # MEETING set's alone, its own pilot
    "upgrade":  (0x36, "u", True),      # (20.13.2) a grade of ship upgrade u
                                        # granted (at its max: said, a no-op)
    "site":     (0x37, "Sw", True),     # (22.7, 22.14) a SITE of KIND made at the
                                        # node WHERE names (a run-time record;
                                        # `known`: KNOWN at once, said in the foot)
    "learn":    (0x38, "kw", True),     # (21.15.3) the KINDS of the node WHERE
                                        # names granted, said in the foot
    "fillsub":  (0x39, "", True),
                                        # (17.8.2, RR_SIMVER 53) the SUB tank
                                        # filled (EVT_TALK 3: the GAS CLOUD's
                                        # answer); ends
    "board":    (0x3A, "b", True),      # (24.9, M4) offer N the pending offer,
                                        # the talk on to its OFFER talk
    "unbar":    (0x3B, "", True),       # (24.10, M4R) the speaking station's
                                        # faction's standing REP_BAR + 1 (the fine)
    "roll":     (0x3C, "L", True),      # (20.14) THE ROLL: a choice's LAST op, its
                                        # outcomes a body of `L` bytes (`-> ROLL`)
    # (20.15, RR_ABI 148) THE NEGATIVE OUTCOMES
    "hurt":     (0x3D, "b", True),      # the hull - N% of its max, never its last
                                        # point (docked the record; in flight
                                        # RRSL_HURT, FLT's EVT_HURT); HULL -N%
    "drain":    (0x3E, "b", True),      # the shields - N% (in flight RRSL_HURT;
                                        # docked nothing): only with a `fight`
    "lose":     (0x3F, "rv", True),     # v of resource r LOST, as much as there
                                        # is: JFUEL to 1 lane, SFUEL to 2 units,
                                        # mission goods never; said NAME -n
    # (20.16, RR_ABI 149) THE LASTING COSTS (RRRN_TALKX) and the rare ones
    "track":    (0x40, "", True),       # A TRACKER on the hull: NAV's odds x5/4
                                        # until the system is left (20.16.1)
    "jam":      (0x41, "U", True),      # the first slot flying utility U (ANY:
                                        # any JAMMABLE) offline until a dock
    "debt":     (0x42, "v", True),      # a DEBT of v to the speaker's faction,
                                        # collected at its next dock (20.16.3)
    "pinch":    (0x43, "", True),       # the hold's most valuable THING taken
                                        # (2 talks in the corpus at most)
    "unrack":   (0x44, "b", True),      # n rounds of the first reserve, half of
                                        # it at most (the rack never)
    # (28.11.7, C1) THE SCAN and THE BACK ROOM'S SALE: 'n' a node (an edge)
    "scan":     (0x45, "n", True),      # the FIND for the speaker's faction: the
                                        # found cells emptied, V0 the fine, V1 the
                                        # units, the standing floored; found: on
                                        # to NODE; clean: the choice's own next
    "backroom": (0x46, "bnn", True),    # a LOT of N units (0: the cell, a stack,
                                        # what the room takes) drawn: DEAL the
                                        # choice's next, STING and FLUSH the nodes
}
OPS["ifrep"] = (0x0A, "Fd", True)       # (24.10, M4R) standing F >= N (NOT TRUSTED)
MSN_GREYS = {0x0F: "ALREADY TAKEN", 0x10: "NO PLACE FOR IT"}  # canmsn's other greys
LOT_GREYS = ("NOT ENOUGH ON YOU", "NOT BUYING")     # (28.11.7) iflot's other greys
BACK_TALKS = ("BACKFED", "BACKMER", "BACKGOR", "BACKORG", "BACKKLA")    # (28.11.12) the
                                        # back rooms' talks: ifback, iflot, backroom theirs
BYCODE = {c: (n, k, g) for n, (c, k, g) in OPS.items()}
assert len(BYCODE) == len(OPS), "two ops share a code"

# THE RESOURCES (REGULUS-SPEC 20.13): what `has`, `take` and `give` name - ONE
# BYTE, the id space: 1 .. 239 an ITEMS id (rrship's: stable, later phases
# append; 240 .. 247 are the armoury's instances, never a resource), 248 ..
# 255 the run's own quantities. name -> (id, guest?). One the guest has no
# code for is RESERVED: --check refuses it in a shipped talk. Of the items,
# the TRADE GOODS and (RR_ABI 105, 20.13.1) the THINGS - every part, weapon
# and utility, written with '_' for a space; EFFECTS and CRATE (the
# background's and a mission's) are never a resource.
import rrship as _RS    # noqa: E402
R_CR, R_JFUEL, R_MCARGO, R_SFUEL = 0xFF, 0xFE, 0xFD, 0xFC
R_RUN = R_SFUEL         # the lowest of the run's own quantities (24.11; 20.15)
JF_LANE = 1             # jump fuel's unit in the tank (REGULUS-SPEC 27.5: the tank is
#                         in UNITS - a lane costs 1-3; 10 a lane until then)
JF_GRANT_MAX = 3        # (27.8) `give JFUEL n`: n at most (--check)
THINGS = _RS.ITF_PART | _RS.ITF_WEAPON | _RS.ITF_UTIL
RES = {it["name"].replace(" ", "_"): (i, True) for i, it in enumerate(_RS.ITEMS)
       if it and (_RS.is_goods(i) or it["flags"] & THINGS)
       and not it["flags"] & (_RS.ITF_MISSION | _RS.ITF_KEEP)}
RES["CR"] = (R_CR, True)                # the run's credits (RRRN_CREDITS)
RES["JFUEL"] = (R_JFUEL, True)          # jump fuel in UNITS (27.5; LANES until then - 22.10, RR_ABI
                                        # 114; has/take 24.11, RR_ABI 138)
RES["MCARGO"] = (R_MCARGO, True)        # (24.11) the talk's mission's crate I_MSN<slot>
RES["SFUEL"] = (R_SFUEL, True)          # (20.15) SUBSPACE fuel in units: `lose`'s alone
                                        # (iffuel, takefuel and givefuel the rest)
RESNAME = {i: (n if i >= R_RUN else _RS.ITEMS[i]["name"]) for n, (i, _) in RES.items()}
RES_MAXN = 999                          # a trade good's amount (a hold holds 320 at most)
THING_MAXN = 8                          # a thing's: stack 1, an armoury of 8 (20.13.1)
# (20.15, RR_ABI 148) THE NEGATIVE OUTCOMES: the caps --check holds a
# shipped talk to (placeholders under the balance pass), the floors the
# engine keeps, the words the foot says
HURT_CAP, DRAIN_CAP = 30, 100           # `hurt N`, `drain N`: N% at most
HURT_MAX = 100                          # the engine's clamp (rrsim.HURT_MAX)
LOSE_THING = 1                          # `lose THING n`: n at most
JF_FLOOR, SF_FLOOR = 1, 2               # `lose`: JFUEL leaves a unit, SFUEL 2 units
F_SPK = 0xFF                            # `rep SPK D`: the SPEAKER's faction
SPK_MIN = -2                            # ...D at least
NOLOSS = "NOTHING TO LOSE"
# (20.16, RR_ABI 149) THE LASTING COSTS: RRRN_TALKX's flags (rrship's
# TX_TRACK, TX_JAMSH), the foot's words, the rules --check holds
TX_TRACK, TX_JAM0, TX_JAM, TX_CRED, TX_CREDSH = 1, 4, 0x0C, 0x70, 4
DEBT_MAX = 0xFFFF                       # the debt word saturates
TRACKED = "TRACKER ON THE HULL"
OFFLINE, STOLEN = " OFFLINE", " STOLEN"
SAID_DEBT, SAID_RNDS = "DEBT", "ROUNDS"
DEBT_PAID = "DEBT PAID %d CR"           # (20.16.3) the dock's note, collected
DEBT_LEFT = "UNPAID: STANDING -1"       # ...short: the rest forgiven at -1
PINCH_MAX = 2                           # (20.16.4) talks with a `pinch`, corpus-wide
J_ANY = 0                               # `jam ANY`
SAID_HULL, SAID_JF, SAID_SF, SAID_REP = "HULL", "JUMP FUEL", "SUB FUEL", "STANDING"
LEFT = "SHIP FULL: SOME LEFT"           # (20.13.1) a give that did not fit, said
V_FIT = 0x8000                          # (20.13.1) an amount's INSTALL mode: `give
                                        # THING n fit`, `room THING n fit`
V_SWEEP = 0x4000                        # (20.13.1, 24.7) a room's SWEEP mark: the
                                        # choice ends the talk's mission (`mstep
                                        # done` / `fail`), so its crates are free
                                        # cells - the packer's, never written
FIT_THINGS = _RS.ITF_WEAPON | _RS.ITF_UTIL  # what installs: a weapon, a utility
UPGRADES = dict(_RS.SHIP_UPS)           # (20.13.2) the ship's upgrades by name
UPNAME = {u: n for n, u in UPGRADES.items()}
MAXED = "UPGRADE AT ITS MAX"            # (20.13.2) an upgrade at its max, said
# THE ROLL (REGULUS-SPEC 20.14): `choice LABEL [: OPS] -> ROLL [PLACE]`, then
# 2..4 `roll W [MOD]... [: ACTIONS] -> NODE|END` lines. Its vals, parsed and
# read back alike: [place (0/1), [[w, [[delta, cond, vals] ...], [[act,
# vals] ...], next] ...]] - next a node's NAME as parsed, its number as read
UTILS = {_RS.UTILITIES[u]["name"]: u for u in range(1, len(_RS.UTILITIES))}  # `fitted`'s
UTILNAME = {u: n for n, u in UTILS.items()}
# (20.16.2) THE JAMMABLE utilities: what a slot's derivation or FLT's tick
# reads - the stat terms, the tick kinds, MASTHEAD's sensor - but not
# REPRIEVE (spent through its putil nibble: rd_reprieve), nor what is read
# off the record past the derivation (GLEANER, PANNIER, PRIESTHOLE) or
# only at a reinit (WARHORN, HUSH). The guest's test is the shape: 1 ..
# JAM_LO - 1 and JAM_HI .. U_N - 1, not JAM_REP
JAM_LO, JAM_HI, JAM_REP = _RS.U_GLEANER, _RS.U_HAUBERK, _RS.U_REPRIEVE
JAMMABLE = frozenset(u for u in UTILNAME if not JAM_LO <= u < JAM_HI and u != JAM_REP)
assert JAMMABLE == {_RS.U_MANTLE, _RS.U_PORTCULLIS, _RS.U_HAUBERK, _RS.U_GOVERNOR, _RS.U_COURSER,
                    _RS.U_FETCH, _RS.U_QUIVER, _RS.U_THISTLE, _RS.U_TUSK, _RS.U_SQUIRE,
                    _RS.U_MASTHEAD}, JAMMABLE
CLASSES = {n: k for k, n in enumerate(_RS.CLASS_NAMES)}                   # `ifclass`'s
U_ITEM = _RS.util_item(1) - 1           # a utility's ITEM is its id + U_ITEM (its name)
assert all(_RS.util_item(u) == u + U_ITEM for u in UTILNAME)
ROLL_PLACE = 0x80                       # the body's count byte: PLACE (no JUMPS)
ROLL_MIN, ROLL_MAX, ROLL_MODS = 2, 4, 2
HELPED = " HELPED"                      # a `fitted` mod that raised the pick, said


def is_thing(r):
    return r < _RS.I_ARMOURY and bool(_RS.ITEMS[r]["flags"] & THINGS)


NEED = "NEED"                           # a requirement's grey: "(NEED n RES)"
ENDS = ("dock", "fight", "leave", "fillsub")       # an action that ends the talk
REASON = {"ifcr": "NOT ENOUGH CREDITS", "ifcargo": "NO CARGO ABOARD",
          "ifflag": "NOT NOW", "ifnot": "NOT NOW", "ifsvc": "NOT OFFERED HERE",
          "room": "SHIP FULL", "canup": "AT ITS MAX",
          "iffuel": "NOT ENOUGH FUEL", "ifplace": "NOT HERE", "ifrep": "NOT TRUSTED",
          "canlearn": "NOTHING NEW", "cansite": "NO ROOM THERE",
          "canmsn": "LOG FULL", "ifboard": "NOTHING POSTED",             # (24.11; MSN_GREYS its other two)
          "fitted": "NOT FITTED", "ifclass": "WRONG SHIP", "iftier": "NOT HERE",
          "ifkills": "NOT NOW",                                         # (20.14)
          "ifcontra": "NOTHING TO FIND", "iflaw": "NOT HERE",           # (28.11.7)
          "ifback": "NO ONE HERE", "iflot": "NOTHING THEY BUY",
          "ifnews": "NOT NOW",                  # (21.15.7: never shown - it hides)
          "ifnoroom": "NOT NOW"}                # (24.11.1: never shown - it hides)
MCARGO_WHY = "CARGO NOT ABOARD"         # (24.11) `has MCARGO`'s grey: never NEED n
INTEL_SAID = ((1, "CHART: "), (2, "PRICES: "), (4, "SITES: "), (0x10, "BACK ROOMS: "))  # (21.15.3) the foot, by kind
NOTHING = "NOTHING NEW"                 # (21.15.3) a learn that named no node, said
REASONS = sorted(set(REASON.values()) | set(MSN_GREYS.values()) | {MCARGO_WHY} | set(LOT_GREYS))
# the services' names, by RRSS_* bit (the SVC paragraph's lines)
SVC_NAMES = ((1, "REPAIRS"), (2, "MUNITIONS"), (4, "SUBSPACE FUEL"),
             (8, "JUMP FUEL"), (16, "OUTFITTING"), (32, "MARKET"),
             (64, "SCRAP RECYCLING"))   # (RR_ABI 95, 19.18.12: STN's st_tsvn has
SVC_ALL = 127                           # 64 set unless the station is a YARD)
import rrfac            # noqa: E402  THE PILOTS (REGULUS-SPEC 21): names by id 1..
PILOTS = tuple(p["name"] for p in rrfac.PILOTS[1:])
DRAFTDIR = os.path.join(TALKDIR, "drafts")  # talks the build does NOT ship:
                                            # they may name reserved ops
TOPIC_IDS = {"STORY": 2, "HAILS": 5, "PARLEY": 6,      # rrtext.TOPICS' ids (asserted there)
             "SIDE": 7}                 # (28.11.12, 28.12.6) the back rooms, CUSTOMS, the settlements

# THE PAGE (NORMATIVE for rrtalk.inc's st_tdraw): the view's text rows and
# cells (rrship's PAGE_ROWS, VIEW_TEXT), the indent, the speaker's box
FORMS = {"lo": dict(rows=16, cells=32, ind=1, bw=4, bh=4),
         "herc": dict(rows=26, cells=56, ind=2, bw=8, bh=6)}
TOP = 2                 # the first text row (row 0 the name, row 1 blank)
NAME_Y = {"lo": 1, "herc": 2}   # (19.14.5) row 0, the NAME, at these view pixel rows:
                                # a blank row (two) over it under the top frame


def text_width(form):
    f = FORMS[form]
    return f["cells"] - 3 * f["ind"] - f["bw"]


WIDTHS = (text_width("lo"), text_width("herc"))     # (25, 42): the topic's
MAXLAB = WIDTHS[0] - 2                              # "> " and the label


def column(form, side):
    """the text column's first cell: past the box on the left (side 0),
    the indent with the box on the right"""
    f = FORMS[form]
    return f["ind"] + f["bw"] + f["ind"] if side == 0 else f["ind"]


def box_cells(form, side):
    f = FORMS[form]
    x = f["ind"] if side == 0 else f["cells"] - f["ind"] - f["bw"]
    return x, x + f["bw"]


# --- the source --------------------------------------------------------------

_KEYS = {}


def _keys():
    """rrtext.keys(), read off the spine once per (spine, its mtime): every
    node's text asked it again, which was nearly all of a full play's time"""
    import rrtext as T
    k = (T.SPINE, os.path.getmtime(T.SPINE))
    if k not in _KEYS:
        _KEYS.clear()
        _KEYS[k] = T.keys()
    return _KEYS[k]


def tokens(s, where):
    """source text -> stored bytes (the tokens as their bytes)"""
    for k, v in _keys().items():
        s = s.replace("{%s}" % k, v)
    out = bytearray()
    i = 0
    while i < len(s):
        for src, b in TOKSRC.items():
            if s.startswith(src, i):
                out.append(b)
                i += len(src)
                break
        else:
            c = s[i]
            if not 32 <= ord(c) < 96 or c in "{}":
                raise SystemExit("%s: a character with no glyph, or an unknown token: %r" % (where, s))
            out.append(ord(c))
            i += 1
    return bytes(out)


def shown(b):
    """stored bytes -> the cells the wrap counts (each token at its widest)"""
    return "".join("#" * TOKW[c] if c in TOKW else chr(c) for c in b)


def wrap(b, width):
    """THE WRAP of a stored text: rrtext.wrap over the shown form, mapped back
    to stored bytes (a token is one byte and TOKW cells)"""
    import rrtext as T
    lens_shown = T.wrap(shown(b), width)
    out, pos = [], 0
    for k in lens_shown:                # walk the shown cells back to bytes
        n, cells = 0, 0
        while cells < k:
            c = b[pos + n]
            cells += TOKW.get(c, 1)
            n += 1
        assert cells == k, "a token split by the wrap"
        out.append(n)
        pos += n
        if pos < len(b) and b[pos] == 32:
            pos += 1
    return out


MSN_STEPS = 6           # (24.2) a mission's steps, at most
# (REGULUS-SPEC 23.18) THE MEETINGS: `unlock`'s pilots by name -> their card
# (rrship.PILOTS' index, META bg_unlocked's bit); VANCE (card 0) is known from
# the first run and is no meeting's
MEET_CARDS = {p["name"]: i for i, p in enumerate(_RS.PILOTS) if i}
MEET_SAID = "NEW PILOT MET"     # (23.18) the foot's word for an unlock (23.18.8:
#                                 HELD, in AT_SEL, until the node after it is left)
FACWORDS = {(f["word"][4:] if f["word"].startswith("THE ") else f["word"].split()[0]): i
            for i, f in enumerate(rrfac.FACTIONS) if i}     # MERIDIAN .. KLANG -> 1 .. 6


def parse_ops(s, where):
    """a choice's ops -> [(name, [vals])]; `need RES N` is `has RES N` with
    the conditions and `take RES N` first of the actions (20.13)"""
    conds, acts, written = [], [], False
    for part in [p.strip() for p in s.split(";") if p.strip()]:
        w = part.split()
        if w[0].lower() == "need" or (w[0].lower() in OPS and OPS[w[0].lower()][0] < 0x20):
            if written:
                raise SystemExit("%s: the conditions (and needs) come first" % where)
            if w[0].lower() == "need":
                conds.append(["has"] + w[1:])
                acts.append(["take"] + w[1:])
            else:
                conds.append(w)
        else:
            written = True
            acts.append(w)
    ops = []
    for w in conds + acts:
        name = w[0].lower()
        if name == "roll":
            raise SystemExit("%s: a roll is written `-> ROLL` and `roll` lines (20.14)" % where)
        if name not in OPS:
            raise SystemExit("%s: no op %r (%s)" % (where, name, ", ".join(sorted(OPS) + ["need"])))
        code, kinds, _ = OPS[name]
        args = w[1:]
        if kinds == "kw":                   # (21.15.3) KINDS, then WHERE's words
            import rrgal
            if len(args) < 2:
                raise SystemExit("%s: %s takes KINDS and a place" % (where, name))
            try:
                ops.append((name, [rrgal.intel_kinds(args[0].lower()),
                                   rrgal.intel_where(" ".join([args[1].lower()] + args[2:]))]))
            except ValueError as e:
                raise SystemExit("%s: %s: %s" % (where, name, e))
            continue
        if kinds == "Sw":                   # (22.14) a SITE KIND, WHERE, [known]
            import rrgal
            import rrsite
            known = bool(args) and args[-1].lower() == "known"
            if known:
                args = args[:-1]
            if len(args) < 2:
                raise SystemExit("%s: %s takes a site KIND and a place" % (where, name))
            if args[0].upper() not in rrsite.TALKNAMES:
                raise SystemExit("%s: no site kind %r (%s)" % (where, args[0], ", ".join(rrsite.TALKNAMES)))
            try:
                w = rrgal.intel_where(" ".join([args[1].lower()] + args[2:]))
            except ValueError as e:
                raise SystemExit("%s: %s: %s" % (where, name, e))
            ops.append((name, [rrsite.TALKNAMES[args[0].upper()] | (0x80 if known else 0), w]))
            continue
        fit = len(args) == len(kinds) + 1 and args[-1].lower() == "fit"
        if fit:                         # (20.13.1) INSTALL mode
            if name not in ("give", "room"):
                raise SystemExit("%s: fit is give's and room's, not %s's" % (where, name))
            args = args[:-1]
        if len(args) != len(kinds):
            raise SystemExit("%s: %s takes %d operand(s)" % (where, name, len(kinds)))
        vals = []
        for k, a in zip(kinds, args):
            if k == "F" and a.upper() == "SPK":     # (20.15) the speaker's
                if name != "rep":
                    raise SystemExit("%s: SPK is rep's alone" % where)
                vals.append(F_SPK)
                continue
            if k == "F":                    # (24.10) a faction by its word
                if a.upper() not in FACWORDS:
                    raise SystemExit("%s: no faction %r (%s)" % (where, a, ", ".join(FACWORDS)))
                vals.append(FACWORDS[a.upper()])
                continue
            if k == "n":                    # (28.11.7) a NODE of the talk: an edge
                vals.append(a.upper())
                continue
            if k == "d":                    # a signed byte
                v = int(a, 0)
                if not -128 <= v <= 127:
                    raise SystemExit("%s: %s's operand is -128..127" % (where, name))
                vals.append(v & 255)
                continue
            if k == "m":                    # (24.11) a step, done or fail; (24.11.1,
                v = {"done": 0, "fail": 255, "open": MSTEP_OPEN}.get(a.lower())   # 2026-12-13) open
                if v is None:
                    if not a.isdigit() or not 1 <= int(a) <= MSN_STEPS:
                        raise SystemExit("%s: mstep 1..%d, done, fail or open" % (where, MSN_STEPS))
                    v = int(a)
                vals.append(v)
                continue
            if k == "U" and name == "jam":  # (20.16.2) ANY, or a JAMMABLE one
                if a.upper() == "ANY":
                    vals.append(J_ANY)
                    continue
                if UTILS.get(a.upper()) not in JAMMABLE:
                    raise SystemExit("%s: jam ANY or a jammable utility (%s)" % (
                        where, ", ".join(UTILNAME[u] for u in sorted(JAMMABLE))))
            if k == "U":                    # (20.14) a UTILITY, by name
                if a.upper() not in UTILS:
                    raise SystemExit("%s: no utility %r (%s)" % (where, a, ", ".join(UTILS)))
                vals.append(UTILS[a.upper()])
                continue
            if k == "P":                    # (23.18) a PLAYER PILOT, by name:
                if a.upper() not in MEET_CARDS:     # its card (rrship.PILOTS)
                    raise SystemExit("%s: unlock names a player pilot met in a run (%s)" % (
                        where, ", ".join(MEET_CARDS)))
                vals.append(MEET_CARDS[a.upper()])
                continue
            if k == "C":                    # (20.14) a ship CLASS, by name
                if a.upper() not in CLASSES:
                    raise SystemExit("%s: no class %r (%s)" % (where, a, ", ".join(CLASSES)))
                vals.append(CLASSES[a.upper()])
                continue
            if k == "u":
                if a not in UPGRADES:
                    raise SystemExit("%s: no ship upgrade %r (%s)" % (where, a, ", ".join(sorted(UPGRADES))))
                vals.append(UPGRADES[a])
                continue
            if k == "r":
                if a not in RES:
                    raise SystemExit("%s: no resource %r (%s)" % (where, a, ", ".join(sorted(RES))))
                if RES[a][0] == R_SFUEL and name != "lose":
                    raise SystemExit("%s: SFUEL is lose's alone (iffuel, takefuel, givefuel)" % where)
                vals.append(RES[a][0])
                continue
            if k == "v" and name == "ifnoroom" and (vals[0] != R_MCARGO or not a.isdigit()):
                raise SystemExit("%s: ifnoroom is MCARGO's, a literal amount (24.11.1)" % where)
            if k == "v" and name == "room" and vals[0] >= R_JFUEL:
                raise SystemExit("%s: room names an item, not %s" % (where, RESNAME[vals[0]]))
            if k == "v" and vals and vals[0] != R_CR and not (
                    a in ("$0", "$1") and not (vals[0] < R_RUN and is_thing(vals[0]))):
                # (REGULUS-SPEC 23.16.1) a trade good's or jump fuel's amount
                # may be $0 / $1 - the record's value, SCALED by the place's
                # tier; a thing's never (its 8000h is the INSTALL mode)
                top = THING_MAXN if vals[0] < R_RUN and is_thing(vals[0]) else RES_MAXN
                if name == "give" and vals[0] == R_JFUEL:
                    top = JF_GRANT_MAX          # (27.8) a grant of jump fuel, units
                    if not a.isdigit():
                        raise SystemExit("%s: a grant of JFUEL is 1..%d units, not %s" % (where, top, a))
                if not a.isdigit() or not 1 <= int(a) <= top:
                    raise SystemExit("%s: an amount of %s is 1..%d" % (where, RESNAME[vals[0]], top))
            if k == "v":
                v = {"$0": V_V0, "$1": V_V1}.get(a)
                if v is None:
                    v = int(a)
                    if not 0 <= v < V_V1:
                        raise SystemExit("%s: an amount is 0..65533 or $0, $1" % where)
            else:
                v = int(a, 0)
                lim = {"f": NFLAGS, "s": SVC_ALL + 1, "b": 256}[k]
                if not 0 <= v < lim:
                    raise SystemExit("%s: %s's operand past %d" % (where, name, lim - 1))
            vals.append(v)
        if fit:
            if vals[0] >= R_RUN or not _RS.ITEMS[vals[0]]["flags"] & FIT_THINGS:
                raise SystemExit("%s: fit installs a weapon or a utility, not %s" % (where, RESNAME[vals[0]]))
            vals[1] |= V_FIT
        ops.append((name, vals))
    conds = [i for i, (n, _) in enumerate(ops) if OPS[n][0] < 0x20]
    if conds and max(conds) >= len(conds):
        raise SystemExit("%s: the conditions come first" % where)
    return ops


ROLL_RE = re.compile(r"(\d+)\s*((?:\[[^\]]*\]\s*)*)(?::\s*(.*?))?\s*->\s*(\S+)\s*$")
MOD_RE = re.compile(r"\[\s*([+-]\d+)\s+(.*?)\s*\]")


def parse_roll(val, where):
    """(20.14) a `roll W [MOD]... [: ACTIONS] -> NODE|END` line's value ->
    [w, [[delta, cond, vals] ...], [[act, vals] ...], NODE]: a MOD is `[+D
    COND ARGS]` or `[-D COND ARGS]`, D 1..127, its COND one condition op;
    the ACTIONS are a choice's actions (a condition there is refused)"""
    m = ROLL_RE.match(val)
    if not m:
        raise SystemExit("%s: roll W [+-D COND ARGS]... [: ACTIONS] -> NODE|END" % where)
    w = int(m.group(1))
    if w > 255:
        raise SystemExit("%s: a roll's weight is 0..255" % where)
    mods = []
    for d, cnd in MOD_RE.findall(m.group(2)):
        d = int(d)
        if not 1 <= abs(d) <= 127:
            raise SystemExit("%s: a mod's delta is +-1..127" % where)
        ops = parse_ops(cnd, where)
        if len(ops) != 1 or OPS[ops[0][0]][0] >= 0x20:
            raise SystemExit("%s: a mod is ONE condition, not %r" % (where, cnd))
        mods.append([d, ops[0][0], list(ops[0][1])])
    if len(MOD_RE.findall(m.group(2))) != m.group(2).count("["):
        raise SystemExit("%s: a mod is [+D COND ARGS]" % where)
    acts = [[n, list(v)] for n, v in parse_ops(m.group(3) or "", where)]
    if any(OPS[n][0] < 0x20 for n, _ in acts):
        raise SystemExit("%s: an outcome's ops are ACTIONS (a condition goes on the "
                         "choice, or in a mod)" % where)
    return [w, mods, acts, m.group(4)]


def load(path=None, drafts=False, lines=None):
    """-> [talk dict(name, topic, esc, starts, nodes [dict(name, who, title,
    paras, choices)])] in file order (the files sorted); drafts: the
    drafts/ directory's instead (never shipped); `lines`: `path`'s source
    already read (rrenc's library expansion, REGULUS-SPEC 23.15.4)"""
    d = DRAFTDIR if drafts else TALKDIR
    files = [path] if path else sorted(os.path.join(d, f) for f in os.listdir(d)
                                       if f.endswith(".txt"))
    talks = []
    for fn in files:
        cur = node = rolling = None
        topic = "STORY"
        for n, raw in enumerate(open(fn) if lines is None else lines, 1):
            line = raw.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, _, val = line.partition(" ")
            val = val.strip()
            where = "%s:%d" % (os.path.relpath(fn, ROOT), n)
            if key == "roll":               # (20.14) an outcome of the ROLL above
                if rolling is None:
                    raise SystemExit("%s: a roll line follows a `-> ROLL` choice" % where)
                outs = rolling["ops"][-1][1][1]
                outs.append(parse_roll(val, where))
                if len(outs) > ROLL_MAX:
                    raise SystemExit("%s: a roll has %d..%d outcomes" % (where, ROLL_MIN, ROLL_MAX))
                rolling["to"] = outs[0][3]  # (the choice's own next: outcome 1's)
                continue
            if rolling is not None and len(rolling["ops"][-1][1][1]) < ROLL_MIN:
                raise SystemExit("%s: a roll has %d..%d outcomes" % (where, ROLL_MIN, ROLL_MAX))
            rolling = None
            if key == "topic":
                if val not in TOPIC_IDS:
                    raise SystemExit("%s: topic %s" % (where, "|".join(TOPIC_IDS)))
                topic = val
                cur = node = None
                continue
            if key == "talk":
                cur = dict(name=val, esc="last", nodes=[], where=where, topic=topic, starts=[])
                if any(t["name"] == val for t in talks):
                    raise SystemExit("%s: talk %s twice" % (where, val))
                talks.append(cur)
                node = None
                continue
            if cur is None:
                raise SystemExit("%s: a key before any talk" % where)
            if key == "esc":
                if val not in ("end", "last"):
                    raise SystemExit("%s: esc end|last" % where)
                cur["esc"] = val
            elif key == "failend":          # (24.2) a step talk that may END
                cur["failend"] = True       # without an mstep: FAILED, on purpose
            elif key == "start":
                cur["starts"].append(val)
            elif key == "node":
                node = dict(name=val, who="station", title=None, paras=[b""], choices=[],
                            where=where, dflt=0)
                if any(x["name"] == val for x in cur["nodes"]) or val in ("END", "ROLL"):
                    raise SystemExit("%s: node %s twice (or END, ROLL)" % (where, val))
                cur["nodes"].append(node)
            elif node is None:
                raise SystemExit("%s: %s outside a node" % (where, key))
            elif key == "who":
                if val not in WHO:
                    raise SystemExit("%s: who %s" % (where, "|".join(WHO)))
                node["who"] = val
            elif key == "title":
                node["title"] = tokens(val, where)
                if len(shown(node["title"])) > WIDTHS[0] + 5:
                    raise SystemExit("%s: a title past %d cells" % (where, WIDTHS[0] + 5))
            elif key == "text":
                t = tokens(val, where)
                p = node["paras"][-1]
                if p == bytes([T_SVC]):
                    raise SystemExit("%s: text after services: para first" % where)
                node["paras"][-1] = (p + b" " + t).strip() if p else t
            elif key == "para":
                node["paras"].append(b"")
            elif key == "services":
                if node["paras"][-1]:
                    node["paras"].append(b"")
                node["paras"][-1] = bytes([T_SVC])
            elif key == "default":      # (20.8.2) the next choice: the cursor's start
                if val or node["dflt"] or "dmark" in node:
                    raise SystemExit("%s: `default` (no value), once a node" % where)
                node["dmark"] = True
            elif key == "head":         # (24.9.2) the next choice's head line
                node["head"] = tokens(val, where)
                if not node["head"] or len(shown(node["head"])) > WIDTHS[0]:
                    raise SystemExit("%s: a head is 1..%d cells" % (where, WIDTHS[0]))
            elif key == "choice":
                m = re.match(r"(.*?)\s*(?::\s*(.*?))?\s*->\s*(\S+(?:\s+PLACE)?)\s*$", val)
                if not m:
                    raise SystemExit("%s: choice LABEL [: OPS] -> NODE|END|ROLL [PLACE]" % where)
                lab = tokens(m.group(1), where)
                if not lab or len(shown(lab)) > MAXLAB:
                    raise SystemExit("%s: a label is 1..%d cells" % (where, MAXLAB))
                to = m.group(3).split()
                ch = dict(label=lab, ops=mark_sweep(parse_ops(m.group(2) or "", where), where),
                          to=to[0], head=node.pop("head", None))
                if ch["head"] and len(shown(lab)) > MAXLAB - 1:
                    raise SystemExit("%s: a label under a head is 1..%d cells" % (where, MAXLAB - 1))
                if to[0] == "ROLL":         # (20.14) the outcomes follow
                    ch["ops"].append(("roll", [int(len(to) > 1), []]))
                    rolling = ch
                elif len(to) > 1:
                    raise SystemExit("%s: PLACE is a roll's (-> ROLL PLACE)" % where)
                node["choices"].append(ch)
                if node.pop("dmark", False):
                    if len(node["choices"]) == 1:
                        raise SystemExit("%s: `default` on the first choice (it is already)" % where)
                    node["dflt"] = len(node["choices"]) - 1
                if len(node["choices"]) > MAXCH:
                    raise SystemExit("%s: more than %d choices" % (where, MAXCH))
            else:
                raise SystemExit("%s: no key %r" % (where, key))
            if key != "head" and node is not None and "head" in node:
                raise SystemExit("%s: a head is followed by its choice" % where)
            if key not in ("default", "head") and node is not None and "dmark" in node:
                raise SystemExit("%s: a `default` is followed by its choice" % where)
        if rolling is not None and len(rolling["ops"][-1][1][1]) < ROLL_MIN:
            raise SystemExit("%s: a roll has %d..%d outcomes" % (fn, ROLL_MIN, ROLL_MAX))
    return talks


def number(talks):
    """the node numbers: each TOPIC's talks' nodes in order, from 0 (a
    topic's own) -> {(talk, node): id}"""
    ids, k = {}, {}
    for t in talks:
        for nd in t["nodes"]:
            n = k.get(t.get("topic", "STORY"), 0)
            ids[(t["name"], nd["name"])] = n
            k[t.get("topic", "STORY")] = n + 1
    for tp, n in k.items():
        if n > END:
            raise SystemExit("rrtalk: topic %s has %d nodes, over %d" % (tp, n, END))
    return ids


def node_bytes(t, nd, ids, widths=WIDTHS):
    """THE ENTRY: the topic head (pic, picid, title, sub, paragraphs) and the
    choices"""
    pic, picid = WHO[nd["who"]]
    title = nd["title"] if nd["title"] is not None else (
        bytes([T_NAME]) if nd["who"] in ("station", "pilot") else b"")
    b = bytearray([pic, picid]) + title + b"\0" + b"\0"
    paras = [p for p in nd["paras"] if p] or [b""]
    b.append(len(paras))
    for p in paras:
        b += p + b"\0"
        for w in widths:
            ls = [1] if p == bytes([T_SVC]) else wrap(p, w)
            b.append(len(ls))
            b += bytes(ls)
    b.append(len(nd["choices"]) | nd.get("dflt", 0) << D_SHIFT
             | (E_END if t["esc"] == "end" else 0))
    node = lambda v: END if v == "END" else ids[(t["name"], v)]     # noqa: E731
    for c in nd["choices"]:
        b += c["label"] + (bytes([T_HEAD]) + c["head"] if c.get("head") else b"") + b"\0"
        for name, vals in c["ops"]:
            b += op_bytes(name, vals, node)
        b.append(0)
        b.append(node(c["to"]))
    return bytes(b)


def op_bytes(name, vals, node=lambda v: v):
    """an op's bytes: its code and its operands (`v` a word, the rest a
    byte; a roll's `L` its body, `node` resolving each outcome's next)"""
    code, kinds, _ = OPS[name]
    b = bytearray([code])
    if kinds == "L":                        # (20.14) THE ROLL'S BODY: db len, db
        body = bytearray([len(vals[1]) | (ROLL_PLACE if vals[0] else 0)])  # n | PLACE
        for w, mods, acts, nxt in vals[1]:  # an outcome: db w, db nmods, its mods
            body += bytes([w, len(mods)])   # (db delta, a condition op), its
            for d, cn, cv in mods:          # actions, db 0, db next
                body += bytes([d & 255]) + op_bytes(cn, cv)
            for an, av in acts:
                body += op_bytes(an, av, node)
            body += bytes([0, node(nxt)])
        if len(body) > 255:
            raise SystemExit("rrtalk: a roll's body is %d bytes, past 255" % len(body))
        return bytes(b + bytes([len(body)]) + body)
    for k, v in zip(kinds, vals):
        b += bytes([v & 255, v >> 8]) if k == "v" else bytes([node(v)]) if k == "n" else bytes([v])
    return bytes(b)


def op_read(b, at):
    """an op at b[at] -> ((name, vals), at past it) - op_bytes read back"""
    name, kinds, _ = BYCODE[b[at]]
    at += 1
    if kinds == "L":                        # (20.14) the roll's body
        end = at + 1 + b[at]
        n, at = b[at + 1], at + 2
        outs = []
        for _ in range(n & 7):
            w, nm, at = b[at], b[at + 1], at + 2
            mods, acts = [], []
            for _ in range(nm):
                d = b[at] - 256 if b[at] > 127 else b[at]
                (cn, cv), at = op_read(b, at + 1)
                mods.append([d, cn, cv])
            while b[at]:
                (an, av), at = op_read(b, at)
                acts.append([an, av])
            outs.append([w, mods, acts, b[at + 1]])
            at += 2
        assert at == end, "a roll's body is not its length"
        return (name, [int(bool(n & ROLL_PLACE)), outs]), at
    vals = []
    for k in kinds:
        if k == "v":
            vals.append(b[at] | b[at + 1] << 8)
            at += 2
        else:
            vals.append(b[at])
            at += 1
    return (name, vals), at


def entries(talks=None, topic="STORY"):
    """a topic's NODE entries, for rrtext.pack_topic: dict(kind, id, raw) -
    raw the entry's whole bytes"""
    talks = talks if talks is not None else load()
    ids = number(talks)
    return [dict(kind=1, kname="NODE", id=ids[(t["name"], nd["name"])],
                 raw=node_bytes(t, nd, ids), title="", sub="", paras=[], opts=[])
            for t in talks if t.get("topic", "STORY") == topic for nd in t["nodes"]]


# --- the reader: the guest's walk -------------------------------------------

def read_node(b, off):
    """an entry's bytes at off -> dict(pic, picid, title, paras [(text,
    narrow, wide)], esc_end, choices [(label, [(op, [vals])], next)], heads
    [each choice's head line, or None: 24.9.2])"""
    def z(at):
        e = b.index(0, at)
        return bytes(b[at:e]), e + 1
    pic, picid = b[off], b[off + 1]
    title, at = z(off + 2)
    _, at = z(at)
    paras = []
    npara = b[at]
    at += 1
    for _ in range(npara):
        text, at = z(at)
        forms = []
        for _w in (0, 1):
            cnt = b[at]
            forms.append(list(b[at + 1:at + 1 + cnt]))
            at += 1 + cnt
        paras.append((text, forms[0], forms[1]))
    nb = b[at]
    at += 1
    chs, heads = [], []
    for _ in range(nb & 7):
        lab, at = z(at)
        lab, _, hd = lab.partition(bytes([T_HEAD]))
        heads.append(hd or None)
        ops = []
        while b[at]:
            op, at = op_read(b, at)
            ops.append(op)
        at += 1
        chs.append((lab, ops, b[at]))
        at += 1
    return dict(pic=pic, picid=picid, title=title, paras=paras, esc_end=bool(nb & E_END),
                dflt=nb >> D_SHIFT & 3, choices=chs, heads=heads, size=at - off)


def topic_nodes(topic="STORY"):
    """the PACKED topic's nodes, as the guest finds them: {id: node}"""
    import struct
    import rrtext as T
    b = T.topic_bytes(topic)
    n = b[6]
    out = {}
    for k in range(n):
        kind, i, off = struct.unpack_from("<BBH", b, T.TOPIC_HEAD + 4 * k)
        if kind == 1:
            out[i] = read_node(b, off)
    return out


# --- THE PLAYER (NORMATIVE) ---------------------------------------------------

def ctx_new(**kw):
    c = dict(credits=0, hold=[], flags=0, svc_not=0, greeted=False, v=[0, 0],
             name="KESTREL", outcome=None, mask=(1 << 32) - 1, hdmg=0, arm=None, left=0,
             maxed=0, cls=0, ship=None, docked=True,
             # (21.15) INTEL: the galaxy (rrgal.galaxy), its seed, the node the
             # run is in, the visited set, the intel bytes, the sites' hidden
             # count (None: no sites), the last learned node's name, the said;
             # (22.14) the RUN block (a bytearray: the sites' table and the
             # node records rrsite reads), when sites are played
             gal=None, gseed=0, here=0, visited=None, intel=None, hidden=None,
             place="", said=None, pend=False, run=None, linked=False,
             # (20.14) THE ROLL: the run's lanes crossed (RRRN_JUMPS, the
             # dice's mix), kills (RRRN_KILLS) and HERE's danger tier, for
             # ifkills / iftier; `force` outcomes (1..4) the next rolls take
             # instead of the dice (--play's roll=N, a test's every outcome)
             jumps=0, kills=0, tier=0, force=None,
             # (20.15) the NEGATIVES: the link's RRSL_HURT (in flight: hull %,
             # shields %); docked the record's hull, its derived maximum (None:
             # rrship's) and REFIT; the speaker (st_tspk, st_tsid) and the
             # speaking station's faction, for `rep SPK`
             hurt=None, hull_max=None, refit=False, spk=0, sid=0, sfac=0,
             # (20.16) THE LASTING COSTS: RRRN_TALKX's flags and debt; in
             # flight NAV's odds byte and FLT's putil, LOST (the segment's
             # recording) and PSTAT (st_pstat run: the derived ship anew);
             # the dock's note (dock_settle)
             tx=0, debt=0, odds=0, putil=0, lost=False, pstat=False, note=None)
    c.update(kw)
    if c["ship"] is None:
        c["ship"] = _RS.ship_fresh(c["cls"])
    if c["hurt"] is None:
        c["hurt"] = [0, 0]
    return c


def spk_faction(c):
    """(20.15) `rep SPK`'s faction: a STATION speaking (its mission talk too)
    the station's; a PILOT the pilot's (rrfac.PILOT_FAC by id, past the
    table the first's); anyone else none (0: nothing)"""
    k = c["spk"] & 0x7F
    if k in (1, 3, 4):                      # RRTS_STN; (28.11.12, 28.12.6) a
        return c["sfac"]                    # station's BACK ROOM, A SETTLEMENT
    if k & 2:                               # RRTS_PILOT
        pf = rrfac.PILOT_FAC
        return pf[c["sid"] if c["sid"] < len(pf) else 0]
    return 0


def hurt(c, kind, n):
    """(20.15) HURT (kind 0) and DRAIN (1): N clamped to HURT_MAX. In flight
    the link's byte, saturating at HURT_MAX (FLT applies it: rrsim.apply_hurt).
    Docked a DRAIN is nothing, a HURT the record's hull less N% of its
    derived maximum, never its last point, and REFIT. HURT said HULL -N%"""
    n = min(n, HURT_MAX)
    if not c["docked"]:
        c["hurt"][kind] = min(HURT_MAX, c["hurt"][kind] + n)
    elif kind == 0:
        mx = c["hull_max"]
        if mx is None:
            p, u, t = _RS.ship_clean(c["ship"])
            mx = _RS.derive_fields(c["ship"]["cls"], p, 0, u, t)["hull_max"]
        h = c["ship"]["hull"]
        c["ship"]["hull"] = h - min(n * mx // 100, max(0, h - 1))
        c["refit"] = True
    if kind == 0:
        c["said"] = "%s -%d%%" % (SAID_HULL, n)


def lose(c, r, n):
    """(20.15) LOSE: as much of r as there is, up to n - JFUEL to JF_FLOOR
    lanes, SFUEL to SF_FLOOR units, a MISSION good (I_MSN0 .., CRATE,
    EFFECTS, ITF_MISSION | ITF_KEEP) and the run's other quantities never.
    Said by the LEDGER (20.17); nothing lost, NOTHING TO LOSE in the foot"""
    k, word = 0, None
    if r == R_JFUEL:
        k = min(n, max(0, c.get("jfuel", 0) // JF_LANE - JF_FLOOR))
        c["jfuel"] = c.get("jfuel", 0) - k * JF_LANE
        word = SAID_JF
    elif r == R_SFUEL:
        k = min(n, max(0, c.get("sfuel", 0) - SF_FLOOR))
        c["sfuel"] = c.get("sfuel", 0) - k
        word = SAID_SF
    elif r < _RS.I_MSN0 and not _RS.ITEMS[r]["flags"] & (_RS.ITF_MISSION | _RS.ITF_KEEP):
        import rrship
        k = min(n, have(c, r) - _hidden_units(c, r))
        if k:
            c["hold"], c["arm"] = rrship.hold_take(_cells(c), r, k, c["arm"], hcell(c))
        word = _RS.ITEMS[r]["name"][:10]
    c["said"] = None if k else NOLOSS       # (20.17: what is lost, the LEDGER says;
    return word                             # the word kept for it)


def _hidden_units(c, r):
    """(28.11.9) units of r in the PRIESTHOLE's hidden cell (hcell: the
    guest's since C1) - a `lose` cannot reach them"""
    hc = hcell(c)
    if hc is None:
        return 0
    import rrship
    i, k = _cells(c)[hc]
    return k if i and rrship._hbase(i, c["arm"]) == r else 0


def hcell(c):
    """(28.11.9, C1) the PRIESTHOLE's hidden cell while one flies (the
    ship record's utilities, the class's stock in a 0 slot), else None"""
    if "ship" not in c:                     # (rrship.tradecheck's bare contexts:
        return c.get("hidden")              # the cell named)
    return _RS.hidden_of(c["ship"]["cls"], c["ship"]["util"])


# (28.11.7, C1) CONTRABAND: the context's law, the speaking station's back
# room (`back`) and its run record's RRFS_LOW (`low`), the run's trade
# records (`trade`: run_trade's bytes), HERE (`here`), the station's POI
# (`sid`), the jumps, the galaxy seed and the system's LEVEL (`level`)

def find(c):
    """contra_find for the speaker's faction: (cells, units, fine); no
    speaker's faction nothing"""
    f = spk_faction(c)
    if not 1 <= f <= 6:
        return [], 0, 0
    return _RS.contra_find(_cells(c), c["ship"]["cls"], c["ship"]["util"], f, c.get("law", 0))


def _stand_floor(c, f):
    """the scanner's standing + SCAN_REP[law], floored at REP_BAR + 2 (the
    mission model's standing; none: nothing)"""
    m = c.get("msn")
    if m is None or not 1 <= f <= 6:
        return
    import rrmsn
    s0 = rrmsn.stand(m.m, f)
    d = _RS.scan_rep(s0, c.get("law", 0)) - s0
    if d:
        m.act(c, "rep", [f, d & 255])


def scan(c, node):
    """28.11.7's `scan`: rrship.scan_apply - every found cell emptied, V0 the
    fine, V1 the units, the standing floored; said; found: on to NODE"""
    cells, units, fine = find(c)
    h = list(_cells(c))
    if not cells:
        c["v"] = [0, 0]
        c["said"] = "HOLD CLEAN"
        return
    c["said"] = ("SEIZED %d %s" % (h[cells[0]][1], _RS.ITEMS[h[cells[0]][0]]["label"])
                 if len(cells) == 1 else "SEIZED %d UNITS" % units)
    for k in cells:
        h[k] = (0, 0)
    c["hold"] = h
    c["v"] = [fine, units]
    _stand_floor(c, spk_faction(c))
    c["goto"] = node


def br_capleft(c, it):
    """(28.11.3, the owner's ruling of 2026-12-12) the units the back room
    takes of good `it` before it is NOT BUYING: BR_CAP less the NEED spent
    (the trade record's effective net, renewing as a station's)"""
    return _RS.br_capleft(c.get("trade", bytes(64)), c["here"], c["sid"], it, c["jumps"])


def lot(c, n):
    """iflot N's cell (rrship.lot_cell, the hidden cell LAST), or None"""
    return _RS.lot_cell(_cells(c), spk_faction(c), max(1, n), hcell(c))


def lot_why(c, n):
    """iflot N: None (passes) or its grey"""
    f = spk_faction(c)
    k = lot(c, n) if 1 <= f <= 6 else None
    if k is None:
        return REASON["iflot"] if n <= 1 else LOT_GREYS[0]
    if br_capleft(c, _cells(c)[k][0]) < n:
        return LOT_GREYS[1]
    return None


def backroom(c, vals):
    """28.11.7's `backroom N STING FLUSH`: the LOT out of iflot's first cell
    (N 0: the cell, a stack and what the room takes at most), the draw of
    28.11.3 (rrship.backroom_sale). DEAL and FLUSH: the units sold, the
    credits, the record's net + u, V0 the credits, V1 the units; STING: the
    lot seized, V0 the fine, V1 the units, the standing floored, RRFS_LOW"""
    n, sting, flush = vals
    f = spk_faction(c)
    k = lot(c, n)
    if k is None:
        return
    h = list(_cells(c))
    it, have_ = h[k]
    cap = br_capleft(c, it)
    u = n or min(have_, _RS.ITEMS[it]["stack"], cap)
    u = min(u, have_, cap)
    if u <= 0:
        return
    tbl = c.get("trade", bytes(64))
    net = max(0, _RS.trade_get(tbl, c["here"], c["sid"], it, c["jumps"]))
    r = _RS.backroom_sale(c["gseed"], c["here"], c["sid"], c["jumps"], net, u, it, c.get("law", 0),
                          c.get("level", 100), f in _RS.CONTRA[it]["wants"],
                          smug=c.get("smug", False))      # (15.10.3) SMUGGLER
    h[k] = (it, have_ - u) if have_ > u else (0, 0)
    c["hold"] = h
    lab = _RS.ITEMS[it]["label"]
    if r["out"] == "sting":
        c["v"] = [r["fine"], u]
        c["said"] = "SEIZED %d %s" % (u, lab)
        _stand_floor(c, f)
        c["low"] = True
        c["goto"] = sting
        return
    c["credits"] = min(CR_MAX, c["credits"] + r["cr"])
    c["trade"], _ = _RS.trade_put(tbl, c["here"], c["sid"], it, net + u, c["jumps"])
    c["v"] = [r["cr"], u]
    c["said"] = "SOLD %d %s +%d CR" % (u, lab, r["cr"])
    if r["out"] == "flush":
        c["goto"] = flush


def track(c):
    """(20.16.1) A TRACKER: RRTX_TRACK; in flight NAV's odds byte's bit 7
    too (the next interception roll's, rrnav.odds_danger) and the segment
    LOST. Cleared at a lane's arrival (rrnav.lane_arrive). Said"""
    c["tx"] |= TX_TRACK
    if not c["docked"]:
        c["odds"] |= 0x80
        c["lost"] = True
    c["said"] = TRACKED


def jam_slot(c, u):
    """(20.16.2) the slot `jam u` takes: the first (0, then 1) not jammed
    whose utility - the record's, 0 the class's stock - is JAMMABLE and u
    (J_ANY: any) -> (slot, utility) or None"""
    ids = _RS.util_ids(c["ship"]["cls"], c["ship"]["util"])
    for k in (0, 1):
        if not c["tx"] & TX_JAM0 << k and ids[k] in JAMMABLE and u in (J_ANY, ids[k]):
            return k, ids[k]
    return None


def jam(c, u):
    """(20.16.2) JAM: the slot offline until a dock - RRTX_JAM0 << slot,
    which the derivation reads as no utility (rrship.ship_clean, rd_uid);
    the derived ship anew (st_pstat); docked RRSL_REFIT, in flight FLT's
    putil nibble for the slot 0 and the segment LOST. Said NAME OFFLINE;
    none to take, NOTHING TO LOSE"""
    j = jam_slot(c, u)
    if j is None:
        c["said"] = NOLOSS
        return
    k, uid = j
    c["tx"] |= TX_JAM0 << k
    c["pstat"] = True
    if c["docked"]:
        c["refit"] = True
    else:
        c["putil"] &= ~(15 << 4 * k) & 255
        c["lost"] = True
    c["said"] = _RS.ITEMS[uid + U_ITEM]["name"][:10] + OFFLINE


def debt(c, v):
    """(20.16.3) DEBT v to the speaker's faction (spk_faction; nobody's:
    nothing): the debt word + v, saturating; the creditor the latest's.
    Said DEBT v CR"""
    f = spk_faction(c)
    if not 1 <= f <= 6:
        return
    c["debt"] = min(DEBT_MAX, c["debt"] + v)
    c["tx"] = c["tx"] & ~TX_CRED | f << TX_CREDSH
    c["said"] = "%s %d CR" % (SAID_DEBT, v)


def pinch(c):
    """(20.16.4) STOLEN: the hold's most valuable THING (a part, weapon or
    utility; an instance its bare value and half its upgrades', rrship.item)
    - never a mission good, CRATE or EFFECTS - the first cell of the most;
    one unit (an instance's armoury entry freed with it). Said NAME STOLEN;
    none, NOTHING TO LOSE"""
    best = None
    h, arm = _cells(c), c["arm"] or [_RS.ARM_EMPTY] * _RS.ARMOURY_N
    for n, (i, k) in enumerate(h):
        if n == hcell(c):                   # (28.11.9) the hidden cell: never pinched
            continue
        if i and k and (i < _RS.I_MSN0 or i >= _RS.I_ARMOURY):
            it = _RS.item(i, arm)
            if it["flags"] & THINGS and not it["flags"] & (_RS.ITF_MISSION | _RS.ITF_KEEP) \
                    and (best is None or it["value"] > best[0]):
                best = (it["value"], n)
    if best is None:
        c["said"] = NOLOSS
        return
    n = best[1]
    i, k = h[n]
    c["said"] = _RS.item(i, arm)["name"][:10] + STOLEN
    c["pstat"] = True                   # (the load: st_pstat)
    h = list(h)
    h[n] = (i, k - 1) if k > 1 else (0, 0)
    if k == 1 and i >= _RS.I_ARMOURY:
        arm = list(arm)
        arm[i - _RS.I_ARMOURY] = _RS.ARM_EMPTY
    c["hold"], c["arm"] = h, arm


def unrack(c, n):
    """(20.16.5) AMMUNITION: n rounds out of the FIRST mount's reserve that
    has one (the ship record's rsv - not the simulation's, so no event and
    no LOST), half of it at most - the rack never, so never to zero. Said
    ROUNDS -k; nothing, NOTHING TO LOSE"""
    rsv = c["ship"]["rsv"]
    for m in (0, 1):
        if rsv[m]:
            k = min(n, rsv[m] >> 1)
            rsv[m] -= k
            c["said"] = "%s -%d" % (SAID_RNDS, k) if k else NOLOSS
            return
    c["said"] = NOLOSS


def dock_settle(c):
    """(20.16.2, 20.16.3) A FRESH DOCK (the run's DOCK byte 0 before it: the
    guest's st_dock): the jammed slots back (RRSL_REFIT, the derived ship
    anew); a debt whose creditor is the station's faction (c["sfac"])
    COLLECTED once - min(credits, debt) - and if short the rest forgiven at
    standing -1 (the mission model's rep). The note the foot shows
    (c["note"]): DEBT PAID n CR, or UNPAID: STANDING -1"""
    c["note"] = None
    if c["tx"] & TX_JAM:
        c["tx"] &= ~TX_JAM
        c["refit"] = c["pstat"] = True
    f = c["tx"] >> TX_CREDSH & 7
    if f and f == c["sfac"]:
        t = min(c["credits"], c["debt"])
        c["credits"] -= t
        if c["debt"] > t:
            if c.get("msn") is not None and f <= 6:     # (ms_rep's fence: a
                c["msn"].act(c, "rep", [f, 0xFF])       # hostile save's 7)
            c["note"] = DEBT_LEFT
        else:
            c["note"] = DEBT_PAID % t
        c["tx"] &= ~TX_CRED
        c["debt"] = 0


def pinch_talks(talks):
    """(20.16.4) the talks whose choices (or a roll's outcomes) `pinch`"""
    return [t["name"] for t in talks if any(n == "pinch" for nd in t["nodes"] for c0 in nd["choices"]
                                            for v in variants(c0) for n, _ in v["ops"])]


def pinch_bad(names, cap=PINCH_MAX):
    """(20.16.4) STOLEN is RARE: more than `cap` talks of the corpus (the
    topic store and every REGULUS.ENC set) with a `pinch` -> the refusal"""
    return None if len(names) <= cap else "pinch in %d talks (%s), %d at most (20.16.4)" % (
        len(names), ", ".join(names), cap)


def in_hash(gseed, k):
    """the guest's in_hash (rrhops.inc): one LCG step of rrgal.mix(gseed, k)
    - the word rrsite.site_seed makes of (k >> 8, k & 255)"""
    import rrsite
    return rrsite.site_seed(gseed, k >> 8 & 255, k & 255)


# THE ROLL (REGULUS-SPEC 20.14, NORMATIVE: st_troll is held to these byte for
# byte). Each a function of its own so that a test can doctor one (a red arm)

def roll_weights(c, outs):
    """-> (the weights, each outcome's base plus the delta of every mod whose
    condition holds, clamped to 0..255; for each the UTILITY a `fitted` mod
    with a positive delta and its condition held names - the first - or 0)"""
    ws, helped = [], []
    for w, mods, _acts, _nxt in outs:
        h = 0
        for d, cn, cv in mods:
            if cond(c, cn, cv):
                w += d
                if d > 0 and cn == "fitted" and not h:
                    h = cv[0]
        ws.append(min(255, max(0, w)))
        helped.append(h)
    return ws, helped


def roll_key(c, place, node1):
    """the dice's key: HERE << 8 | outcome 1's NODE (the choice's own next),
    XOR the lanes crossed << 3 unless PLACE (the board's mix)"""
    k = (c["here"] & 255) << 8 | node1
    if not place:
        k ^= (c["jumps"] << 3) & 0xFFFF
    return k


def roll_index(t, ws):
    """the first outcome i with t < w[0] + .. + w[i]; none (T = 0) outcome 1"""
    acc = 0
    for i, w in enumerate(ws):
        acc += w
        if t < acc:
            return i
    return 0


def roll(c, vals):
    """THE DRAW -> (the outcome picked, 0..n-1; the utility HELPED, or 0):
    t = (hi(in_hash(key)) x T) >> 8, T the weights' sum (0..1020)"""
    place, outs = vals
    ws, helped = roll_weights(c, outs)
    if c.get("force"):
        i = c["force"].pop(0) - 1
    else:
        x = in_hash(c["gseed"], roll_key(c, place, outs[0][3]))
        i = roll_index((x >> 8) * sum(ws) >> 8, ws)
    return i, helped[i]


def fitmode(vals):
    """(20.13.1) a give's or room's (units, INSTALL?): the mode in the amount's
    8000h (a thing's amount is 1..8, never $0/$1), a room's SWEEP mark
    (4000h, a literal's alone) dropped"""
    v = vals[1]
    if v >= V_V1:
        return v, False
    if vals[0] >= R_RUN:                    # (MCARGO's room: the mark alone)
        return v & ~V_SWEEP, False
    return v & ~(V_FIT | V_SWEEP), bool(v & V_FIT and is_thing(vals[0]))


def swept(vals):
    """(20.13.1, 24.7) a room's SWEEP mark: on the word as written - a
    literal's 4000h ($0 / $1, 0FFFFh / 0FFFEh, carry none)"""
    return vals[1] < V_V1 and bool(vals[1] & V_SWEEP)


def mark_sweep(ops, where):
    """(20.13.1, 24.7) THE SWEEP MARK, the packer's: a choice that ends the
    talk's mission (`mstep done` / `mstep fail`) sweeps its I_MSN<slot>
    crates out of the hold before a give after it lands, so each `room` of
    the choice is marked (V_SWEEP) and counts those cells free. The mark
    rides a literal amount (a room's $0 / $1 cannot carry it), and the give
    it promises room for comes after the mstep -> ops (marked in place)"""
    ends = [i for i, (n, v) in enumerate(ops) if n == "mstep" and v[0] in (0, 255)]
    if not ends:
        return ops
    for i, (n, v) in enumerate(ops):
        if n != "room":
            continue
        if v[1] >= V_V1:
            raise SystemExit("%s: a room in a choice that ends the mission takes a literal "
                             "amount (its crates swept first: 20.13.1)" % where)
        v[1] |= V_SWEEP
        for j, (m, w) in enumerate(ops):
            if m == "give" and w[0] == v[0] and j < ends[0]:
                raise SystemExit("%s: give %s before the mstep that frees its room (the "
                                 "crates are swept at the mstep: 20.13.1)" % (where, RESNAME[w[0]]))
    return ops


def _view(c):
    """the context as rrship's run view (cls, ship, hold, arm)"""
    return dict(cls=c["cls"], ship=c["ship"], hold=_cells(c), arm=c["arm"])


def amount(c, v):
    return c["v"][0] if v == V_V0 else c["v"][1] if v == V_V1 else v


def cond(c, name, vals):
    """a CONDITION -> True (passes)"""
    if name == "ifcr":
        return c["credits"] >= amount(c, vals[0])
    if name == "ifcargo":                   # TRADE GOODS (items 1 .. 8)
        import rrship                       # (28.11.9: never the hidden cell's)
        return rrship.hold_goods(_cells(c), hcell(c))
    if name == "ifflag":
        return bool(c["flags"] >> vals[0] & 1)
    if name == "ifnews":                    # (21.15.7) the hail's roll, SCR's
        return bool(c["flags"] >> TF_NEWS & 1)
    if name == "ifnot":
        return not c["flags"] >> vals[0] & 1
    if name == "ifsvc":
        return not c["svc_not"] & vals[0]
    if name == "has":                       # (20.13) a REQUIREMENT
        return have(c, vals[0]) >= amount(c, vals[1])
    if name == "ifnoroom":                  # (24.11.1) room's inverse (it hides)
        return not cond(c, "room", vals)
    if name == "room":                      # (20.13.1) the ship takes them now
        n, fit = fitmode(vals)
        n = amount(c, n)                    # (23.16.1: $0 / $1, a good's)
        cells = _cells(c)
        m = c.get("msn")
        if swept(vals) and m is not None and m.talk_slot is not None:
            k = _RS.I_MSN0 + m.talk_slot    # (24.7) the mission's crates: swept
            cells = [(0, 0) if i == k else (i, u) for i, u in cells]    # first
        if fit:
            return _RS.give_room(dict(_view(c), hold=cells), vals[0], c["mask"], c["hdmg"],
                                 c["docked"]) >= n
        r = vals[0]
        if r == R_MCARGO:                   # (24.11) a crate: CRATE's row (I_MSN0 ..)
            r = _RS.I_MSN0
        return _RS.hold_room(cells, c["arm"], c["mask"], c["hdmg"], r) >= n
    if name == "canup":                     # (20.13.2)
        return _RS.up_can(_view(c), vals[0] >> 4, vals[0] & 15)
    if name == "canlearn":                  # (21.15.3)
        return intel_node(c, vals) is not None
    if name == "cansite":                   # (22.14)
        return site_node(c, vals) is not None
    if name == "iffuel":                    # (23.8, 23.16.3) SUBSPACE fuel
        return c.get("sfuel", 0) >= vals[0]
    if name == "ifplace":
        return c.get("place", False)
    if name == "fitted":                    # (20.14) the record's, a 0 the class's stock;
        ids = _RS.util_ids(c["ship"]["cls"], c["ship"]["util"])     # (20.16.2) a
        return any(u == vals[0] and not c["tx"] & TX_JAM0 << k     # jammed slot's
                   for k, u in enumerate(ids))                      # flies nothing
    if name == "ifclass":
        return c["ship"]["cls"] == vals[0]
    if name == "iftier":                    # HERE's danger tier
        return c["tier"] >= vals[0]
    if name == "ifkills":
        return c["kills"] >= amount(c, vals[0])
    if name == "ifcontra":                  # (28.11.7) the find for the speaker
        return bool(find(c)[0])
    if name == "iflaw":
        return c.get("law", 0) >= vals[0]
    if name == "ifback":
        return bool(c.get("back")) and not c.get("low")
    if name == "iflot":
        return lot_why(c, vals[0]) is None
    if name in ("canmsn", "ifrep", "ifboard"):  # (24.11) the mission model's
        m = c.get("msn")
        return True if m is None else m.cond(c, name, vals)
    raise AssertionError(name)


def act(c, name, vals):
    if name == "takecr":
        c["credits"] = max(0, c["credits"] - amount(c, vals[0]))
    elif name == "givecr":
        c["credits"] = min(CR_MAX, c["credits"] + amount(c, vals[0]))
    elif name == "take":                    # (20.13) spent: a `has` passed first
        n = amount(c, vals[1])
        if vals[0] == R_CR:
            c["credits"] = max(0, c["credits"] - n)
        elif vals[0] == R_JFUEL:
            c["jfuel"] = max(0, c.get("jfuel", 0) - n * JF_LANE)
        elif vals[0] == R_MCARGO:
            if c.get("msn") is not None:
                c["msn"].take_cargo(c, n)
        else:
            import rrship
            c["hold"], c["arm"] = rrship.hold_take(_cells(c), vals[0], n, c["arm"])
    elif name == "give":                    # (20.13) granted
        n = amount(c, vals[1])
        if vals[0] == R_CR:
            c["credits"] = min(CR_MAX, c["credits"] + n)
        elif vals[0] == R_JFUEL:                # (22.10, 27.5) units, to the tank's capacity
            c["jfuel"] = min(c.get("jcap", 255), c.get("jfuel", 0) + n * JF_LANE)
        elif vals[0] == R_MCARGO:               # (24.11) the mission's crates
            if c.get("msn") is not None:
                c["left"] += c["msn"].give_cargo(c, n)
        else:
            n, fit = fitmode(vals)
            n = amount(c, n)                    # (23.16.1: $0 / $1, a good's)
            if fit:                             # (20.13.1) INSTALL: a free slot first
                v, left = _RS.give_fit(_view(c), vals[0], n, c["mask"], c["hdmg"], c["docked"])
                c["hold"], c["arm"], c["ship"] = v["hold"], v["arm"], v["ship"]
            else:
                c["hold"], c["arm"], left = _RS.hold_give(_cells(c), c["arm"], c["mask"],
                                                          c["hdmg"], vals[0], n)
            c["left"] += left                   # (20.13.1: said on the next node)
    elif name == "givefuel":                # (23.8, 23.16.3) SUBSPACE fuel, to the cap
        c["sfuel"] = min(c.get("scap", 255), c.get("sfuel", 0) + vals[0])
    elif name == "takefuel":
        c["sfuel"] = max(0, c.get("sfuel", 0) - vals[0])
    elif name in ("hurt", "drain"):         # (20.15) the hull, the shields
        hurt(c, name == "drain", vals[0])
    elif name == "lose":                    # (20.15) lost, with the floors
        lose(c, vals[0], amount(c, vals[1]))
    elif name == "track":                   # (20.16) THE LASTING COSTS
        track(c)
    elif name == "jam":
        jam(c, vals[0])
    elif name == "debt":
        debt(c, amount(c, vals[0]))
    elif name == "pinch":
        pinch(c)
    elif name == "unrack":
        unrack(c, vals[0])
    elif name == "rep" and vals[0] == F_SPK:    # (20.15) the speaker's standing
        f = spk_faction(c)
        if 1 <= f <= 6:
            if c.get("msn") is not None:
                c["msn"].act(c, "rep", [f, vals[1]])
            # (a loss: the LEDGER says it, 20.17 - no foot word)
    elif name == "upgrade":                 # (20.13.2) a grade, free
        v, ok = _RS.ship_upgrade(_view(c), vals[0])
        c["ship"] = v["ship"]
        c["maxed"] += not ok                # (at its max: said on the next node)
    elif name == "learn":                   # (21.15.3) granted, said
        import rrgal
        n = intel_node(c, vals)
        if n is None:
            c["said"] = NOTHING
        else:
            c["pend"] |= rrgal.intel_grant(n, vals[0], c["here"], _visited(c), c["intel"])
            c["place"] = c["gal"]["nodes"][n]["name"]
            c["said"] = next(w for b, w in INTEL_SAID if vals[0] & b) + c["place"]
            if vals[0] & rrgal.IN_SITES and c["run"] is not None:     # (22.14) the sites
                import rrsite
                got = rrsite.learn_kinds(c["run"], n, vals[0] & rrgal.IN_ALLS)
                c["linked"] |= bool(got) and n == c["here"]
                if not vals[0] & 3:
                    c["said"] = rrsite.said(c["place"][:8], got)
    elif name == "site":                    # (22.14) a site made, said when known
        import rrsite
        n = site_node(c, vals)
        if n is not None:
            k, known = vals[0] & 15, vals[0] & 0x80
            rrsite.add(c["run"], n, k, rrsite.site_faction(c["run"], n, k), 0,
                       rrsite.site_seed(c["gseed"], n, k),
                       rrsite.ST_KNOWN if known else rrsite.ST_HIDDEN)
            c["place"] = c["gal"]["nodes"][n]["name"]
            if known:
                c["said"] = rrsite.said(c["place"][:8], [(0, k)])
                c["linked"] |= n == c["here"]
    elif name == "takecargo":                # the TRADE GOODS only (rrship):
        import rrship                       # weapons, utilities, parts stay
        hc = hcell(c)                       # (28.11.9: the hidden cell kept,
        h = rrship.hold_surrender(_cells(c), hc)    # in its place)
        c["hold"] = h if hc is not None else [x for x in h if x[0] or x[1]]
    elif name == "set":
        c["flags"] |= 1 << vals[0]
    elif name == "clear":
        c["flags"] &= ~(1 << vals[0])
    elif name == "greet":
        c["greeted"] = True
    elif name in ENDS:
        if name == "dock":
            c["greeted"] = True
        c["outcome"] = name
    elif name == "roll":                    # (20.14) THE ROLL: an outcome picked,
        i, h = roll(c, vals)                # the help said, its actions run (an
        c.setdefault("rolled", []).append(i + 1)    # ending one ends them), its
        if h:                               # node next unless one of them (a
            c["said"] = UTILNAME[h] + HELPED    # board) named another
        _w, _m, acts, nxt = vals[1][i]
        for an, av in acts:
            act(c, an, av)
            if c["outcome"]:
                break
        if c.get("goto") is None:
            c["goto"] = nxt
    elif name == "scan":                    # (28.11.7) the find, the seizure
        scan(c, vals[0])
    elif name == "backroom":                # (28.11.7) the back room's sale
        backroom(c, vals)
    elif name == "unlock":                  # (23.18) the card MET this run: its
        c["pmeet"] = c.get("pmeet", 0) | 1 << vals[0]   # bit; META's at the run's
        c["said"] = MEET_SAID               # end (rrship.run_end), said in the foot,
        c["held"] = True                    # HELD while the next node is up (23.18.8)
    elif name in ("mission", "mstep", "rep", "board", "unbar") and c.get("msn") is not None:
        c["msn"].act(c, name, vals)         # (24.11) the mission model's (rrmsn)
    else:                               # the reserved: the reference's own
        c.setdefault("reserved", []).append((name, vals))


# ---------------------------------------------------------------- THE LEDGER
# (REGULUS-SPEC 20.17, STN's apps/regulus/rrtlog.inc) - what a choice GAVE
# and TOOK, said on a page
# after its actions: a DIFF of what the page can say, taken before the first
# action and after the last, never a hook in each op - so two givecr are one
# line and a roll's, a lose's or a board's moves are caught alike. An entry is
# (kind, id, amount) - the guest's db kind (bit 7 a loss), db id, dw |amount|
# saturating at 65,535 - in THE ORDER: credits; the things by their first cell
# (the hold before, then the hold after); jump fuel; sub fuel; the standings,
# faction 1..6; (REGULUS-SPEC 23.18.8) the PILOTS MET - a +1 entry a card
# whose RRRN_PMEET bit the choice set, card order. LEDGER_N at most.
TLK_CR, TLK_ITEM, TLK_JF, TLK_SF, TLK_REP, TLK_LOSS = 1, 2, 3, 4, 5, 0x80
TLK_PIL = 6
LEDGER_N = 8
LEDGER_TITLE, LEDGER_GO = "LEDGER", "CONTINUE"


def ledger_state(c):
    """what the ledger can say of ctx c: (credits, the hold's 32 cells,
    the six standings, jump fuel, sub fuel, the pilots met - 23.18.8) -
    the guest's st_tlcp"""
    hold = [tuple(x) for x in c["hold"]][:32]
    hold += [(0, 0)] * (32 - len(hold))
    if getattr(c.get("msn"), "m", None) is not None:   # (rrmsn's Run)
        import rrmsn
        st = [rrmsn.stand(c["msn"].m, f) for f in range(1, 7)]
    else:
        st = list(c.get("stand") or [0] * 6)
    return (c["credits"], hold, st, c.get("jfuel", 0), c.get("sfuel", 0), c.get("pmeet", 0))


def ledger(before, after):
    """the entries, (kind, id, signed amount), in THE ORDER (st_tlbld)"""
    out = [(TLK_CR, 0, after[0] - before[0])]
    cells = before[1] + after[1]
    seen = set()
    for it, _n in cells:
        if not it or it in seen:
            continue
        seen.add(it)
        out.append((TLK_ITEM, it, sum(n for i, n in after[1] if i == it)
                    - sum(n for i, n in before[1] if i == it)))
    out.append((TLK_JF, 0, after[3] - before[3]))
    out.append((TLK_SF, 0, after[4] - before[4]))
    out += [(TLK_REP, f + 1, after[2][f] - before[2][f]) for f in range(6)]
    pm = lambda s: s[5] if len(s) > 5 else 0            # noqa: E731 (a 5-tuple: none)
    new = pm(after) & ~pm(before)                        # (23.18.8) the pilots met
    out += [(TLK_PIL, k, 1) for k in range(8) if new >> k & 1]
    return [e for e in out if e[2]][:LEDGER_N]


def ledger_bytes(entries):
    """the guest's st_tlog: 4 bytes an entry"""
    return b"".join(bytes([k | (TLK_LOSS if v < 0 else 0), i]) + min(abs(v), 0xFFFF).to_bytes(2, "little")
                    for k, i, v in entries)


def ledger_words(e, arm=None):
    """an entry's row on the page: `+555 CREDITS`, `-1 THE FEDS STANDING`"""
    import rrfac
    k, i, v = e
    w = "%s%d" % ("-" if v < 0 else "+", min(abs(v), 0xFFFF))
    if k == TLK_CR:
        return w + " CREDITS"
    if k == TLK_ITEM:
        it = _RS.ITEMS[_RS.I_CRATE] if _RS.I_MSN0 <= i < _RS.I_MSN0 + _RS.MSN_SLOTS \
            else _RS.item(i, arm)
        return w + " " + it["name"][:10]
    if k == TLK_REP:
        return w + " " + rrfac.WORDS[i] + " STANDING"
    if k == TLK_PIL:                    # (23.18.8) +1 PILOT: ODA
        return w + " PILOT: " + rrfac.PILOTS[rrfac.P_PLAYER0 + i]["name"]
    return w + " " + ("JUMP FUEL" if k == TLK_JF else "SUB FUEL")


def ledger_rows(entries, arm=None):
    """THE LEDGER's page rows from row 0 (the text column's, the title's
    from cell 0): ' LEDGER', '', the entries, '', '> CONTINUE'"""
    return [" " + LEDGER_TITLE, ""] + [ledger_words(e, arm) for e in entries] + ["", "> " + LEDGER_GO]


def ledger_selfcheck():
    """the diff's laws, and a red arm: a ledger that did not merge fails"""
    c = ctx_new(credits=100, hold=[(5, 2), (7, 1)], stand=[0, 0, 0, 1, 0, 0], jfuel=3)
    b = ledger_state(c)
    for n, v in (("givecr", [300]), ("givecr", [255]), ("takecr", [10])):
        act(c, n, v)
    c["hold"] = [(5, 1), (9, 1), (7, 1)]
    c["stand"] = [0, 0, -1, 2, 0, 0]
    c["jfuel"] = 5
    e = ledger(b, ledger_state(c))
    assert e == [(TLK_CR, 0, 545), (TLK_ITEM, 5, -1), (TLK_ITEM, 9, 1), (TLK_JF, 0, 2),
                 (TLK_REP, 3, -1), (TLK_REP, 4, 1)], e
    assert ledger_bytes(e)[:8] == bytes([1, 0, 545 & 255, 545 >> 8, 2 | 0x80, 5, 1, 0])
    assert ledger_words(e[4]) == "-1 SCALLYWAGS STANDING" and ledger_words(e[0]) == "+545 CREDITS"

    def unmerged(before, after):                # the red arm: an entry an op
        return [(TLK_CR, 0, 300), (TLK_CR, 0, 255), (TLK_CR, 0, -10)] + ledger(before, after)[1:]
    assert unmerged(b, ledger_state(c)) != e
    assert ledger(b, b) == []
    big = ledger((0, b[1], b[2], 0, 0), (70000, b[1], b[2], 0, 0))
    assert ledger_bytes(big) == bytes([1, 0, 255, 255])     # (65,535 at most)
    assert len(ledger(b, (0, [(i, 1) for i in range(1, 33)], [1] * 6, 9, 9))) == LEDGER_N
    c = ctx_new()                               # (23.18.8) the pilot met: once
    b = ledger_state(c)
    act(c, "unlock", [2])
    e = ledger(b, ledger_state(c))
    assert e == [(TLK_PIL, 2, 1)] and ledger_words(e[0]) == "+1 PILOT: ODA", e
    assert ledger(ledger_state(c), ledger_state(c)) == []


def _visited(c):
    return c["visited"] if c["visited"] is not None else {c["here"]}


def intel_node(c, vals):
    """(21.15.3) the node a canlearn / learn's KINDS and WHERE name, or None
    (no galaxy in the context: None)"""
    import rrgal
    if c["gal"] is None:
        return None
    if c["intel"] is None:
        c["intel"] = [0] * 32
    hid = c["hidden"]
    if c["run"] is not None:                # (22.14) the sites' own table
        import rrsite
        hid = lambda n: rrsite.hidden(c["run"], n)
    return rrgal.intel_pick(c["gal"], c["gseed"], c["here"], vals[1], vals[0], _visited(c),
                            c["intel"], hid)


def site_node(c, vals):
    """(22.14) the node a cansite / site's KIND and WHERE name - one with
    ROOM for it (rrsite.room) - or None"""
    import rrgal
    import rrsite
    if c["gal"] is None or c["run"] is None:
        return None
    if c["intel"] is None:
        c["intel"] = [0] * 32
    k = vals[0] & 15
    return rrgal.intel_pick(c["gal"], c["gseed"], c["here"], vals[1], rrgal.IN_ROOM, _visited(c),
                            c["intel"], lambda n: rrsite.room(c["run"], n, k))


def _cells(c):
    """the context's hold as CELLS cells (a short list is the cells in order,
    the rest empty: the guest's RRRN_HOLD)"""
    import rrship
    return (list(c["hold"]) + [(0, 0)] * rrship.CELLS)[:rrship.CELLS]


def have(c, r):
    """(20.13) how much of resource r the run holds"""
    if r == R_CR:
        return c["credits"]
    if r == R_JFUEL:                        # (24.11, 27.5) in UNITS, as give and take
        return c.get("jfuel", 0) // JF_LANE
    if r == R_MCARGO:                       # (24.11) the talk's mission's crate
        m = c.get("msn")
        return 0 if m is None else m.have_cargo(c)
    import rrship
    return rrship.hold_units(c["hold"], r, c["arm"])


def need_text(c, vals):
    """(20.13) a requirement's reason: NEED n RES (n expanded)"""
    return "%s %d %s" % (NEED, amount(c, vals[1]), RESNAME[vals[0]])


def station_news(sysseed, poi):
    """(REGULUS-SPEC 21.15.7) does the station at POI of the system whose
    seed is SYSSEED have NEWS this run? (SCR's nv_news, the hail's TF_NEWS)
    - hi(mix(sysseed, NEWS_SALT << 8 | poi)) < NEWS_RATE. The system's seed
    is the run's (rrgal.mix(gseed, node)), so per station, per run, and the
    same at every hail and every reload"""
    import rrgal
    return rrgal.mix(sysseed, NEWS_SALT << 8 | poi) >> 8 < NEWS_RATE


def hides(c, nd):
    """(21.15.7) the node's FIRST choice is HIDDEN: its first op an `ifnews`
    that fails (st_tdraw: st_tch0 past it, one choice fewer)"""
    chs = nd["choices"]
    return bool(chs) and bool(chs[0][1]) and chs[0][1][0][0] == "ifnews" \
        and not cond(c, "ifnews", [])


def hides_last(c, nd):
    """(24.11.1, 2026-12-14) the node's LAST choice is HIDDEN: its first op
    an `ifnoroom` that fails - the hold has room for the crate, so NO ROOM,
    LEAVE IT is not offered (st_tdraw: st_tnch one fewer)"""
    chs = nd["choices"]
    return len(chs) > 1 and bool(chs[-1][1]) and chs[-1][1][0][0] == "ifnoroom" \
        and not cond(c, "ifnoroom", chs[-1][1][0][1])


def kept(c, nd, seq):
    """SEQ (the node's choices, or anything a choice) as the guest keeps
    them: a hidden first (ifnews) and a hidden last (ifnoroom) gone"""
    return seq[int(hides(c, nd)):len(seq) - int(hides_last(c, nd))]


def start_sel(c, nd):
    """(20.8.2, 20.8.4; NORMATIVE, st_tdraw's .foot) the choice the cursor
    STARTS on, of the shown ones: the node's default (HIDDEN - past the
    shown ones: the first), unless it is greyed - then the next not greyed,
    round the choices; all greyed, that start"""
    chs = shown_choices(c, nd)
    d = nd.get("dflt", 0)
    if d >= len(chs):                       # (a HIDDEN default - NO ROOM, LEAVE IT
        d = 0                               # with room, 24.11.1: from the first)
    for k in range(len(chs)):
        j = (d + k) % len(chs)
        if not greyed(c, chs[j]):
            return j
    return d


def shown_choices(c, nd):
    """the choices the guest draws, keys and Esc count: a hidden one gone"""
    return kept(c, nd, nd["choices"])


def greyed(c, ch):
    """a choice's first failing condition's reason, or None"""
    for name, vals in ch[1]:
        if OPS[name][0] < 0x20 and not cond(c, name, vals):
            if name == "has" and vals[0] == R_MCARGO:
                return MCARGO_WHY
            if name == "canmsn" and c.get("msn_why"):
                return c["msn_why"]
            if name == "iflot":             # (28.11.7) its three greys
                return lot_why(c, vals[0])
            return need_text(c, vals) if name == "has" else REASON[name]
    return None


def label_cells(lab, ops):
    """(20.13) the cells a choice's row label takes at its widest: the label,
    and " (NEED n RES)" for its FIRST requirement (a `has` the first
    condition that can fail on it - the grey's reason, every token and
    $0/$1 at its widest)"""
    n = len(shown(lab))
    for name, vals in ops:
        if OPS[name][0] >= 0x20:
            break
        if name == "has" and vals[0] == R_MCARGO:
            continue                        # (24.11) its grey is the foot's, no tag
        if name == "has":
            amt = "#" * 5 if vals[1] in (V_V0, V_V1) else str(vals[1])
            n = max(n, len(shown(lab)) + len(" (%s %s %s)" % (NEED, amt, RESNAME[vals[0]])))
    return n


_TN = {}


def play(start, keys, ctx=None, nodes=None, topic="STORY"):
    """THE REFERENCE: from node `start`, keys - each 1..4 (a choice), 'esc'
    or 'enter' (a bare Enter: THE DEFAULT, the choice the cursor starts on -
    20.8.2).
    A greyed choice taken is refused (its reason in the trace, the node
    stays). -> (ctx, trace [('node', id) | ('grey', k, reason) | ('take', k)
    | ('left', LEFT): a give did not fit, said on the node | ('end', outcome)])"""
    if isinstance(start, str):              # a talk's name: its topic, its start
        topic, start = TOPIC(start), START(start)
    if nodes is None:                       # (one pack a topic a process)
        nodes = _TN.get(topic) or _TN.setdefault(topic, topic_nodes(topic))
    c = ctx if ctx is not None else ctx_new()
    trace = [("node", start)]
    cur = start
    for key in keys:
        nd = nodes[cur]
        chs = shown_choices(c, nd)          # (21.15.7: a hidden one gone)
        if key == "esc":
            if nd["esc_end"]:
                trace.append(("end", None))
                return c, trace
            key = len(chs)
        elif key == "enter":                # (20.8.2, 20.8.4) the cursor where it starts
            key = start_sel(c, nd) + 1
        ch = chs[key - 1]
        why = greyed(c, ch)
        if why:
            trace.append(("grey", key, why))
            continue
        trace.append(("take", key))
        c["said"] = None                    # (21.15.3: a learn's word, this choice's)
        c["goto"] = None                    # (20.14: a roll's outcome's node)
        c["left"] = c["maxed"] = 0          # (20.13.1: a give's units left
        before = ledger_state(c)            # (THE LEDGER: the choice's diff)
        for name, vals in ch[1]:            # behind, this choice's; 20.13.2)
            if OPS[name][0] >= 0x20:
                act(c, name, vals)
        c["ledger"] = ledger(before, ledger_state(c))
        cur = ch[2] if c["goto"] is None else c["goto"]     # (a roll's wins)
        if c["outcome"] or cur == END:
            trace.append(("end", c["outcome"]))
            return c, trace
        trace.append(("node", cur))
        if c["left"]:                       # SAID: the foot, the next node
            trace.append(("left", LEFT))
        elif c["maxed"]:                    # (20.13.2: LEFT the first said)
            trace.append(("left", MAXED))
        elif c["said"]:                     # (21.15.3: theirs win, then the learn's)
            trace.append(("left", c["said"]))
    return c, trace


def expand(b, c):
    """a stored line -> the cells the guest puts"""
    out = ""
    for x in b:
        if x == T_NAME:
            out += c["name"][:8]
        elif x in (T_V0, T_V1):
            out += str(c["v"][x - T_V0])
        elif x == T_PLACE:
            out += c["place"][:8]
        elif T_B1 <= x < T_B1 + 3:          # (24.9) a board row, else `-`
            rows = c.get("board_rows", ())
            out += rows[x - T_B1][:B_CELLS] if x - T_B1 < len(rows) else "-"
        elif T_D1 <= x < T_D1 + 3:          # (24.9.2) where a board row goes, else `-`
            ds = c.get("board_dest", ())
            out += ds[x - T_D1][:D_CELLS] if x - T_D1 < len(ds) else "-"
        else:
            out += chr(x)
    return out


def page(nd, form, c, sel=None):
    """THE PAGE (NORMATIVE, rrtalk.inc's st_tdraw): -> (rows, side, lines)
    rows: the view's text rows as the card shows them (trailing blanks
    dropped; the box's cells left blank); side: the box's (0 left, 1 right,
    None no box); lines: [(row, column, text)] the body lines in typing order
    (the choices after them are not typed, nor their heads: 24.9.2)"""
    f = FORMS[form]
    sel = start_sel(c, nd) if sel is None else sel      # (20.8.2, 20.8.4) the cursor's start
    side = None if nd["pic"] == PIC_NONE else (0 if nd["pic"] == PIC_FACE and nd["picid"] == 0 else 1)
    x0 = column(form, side if side is not None else 1)
    rows = [""] * f["rows"]
    rows[0] = (" " + expand(nd["title"], c))[:f["cells"]]
    lines, lines_h = [], []         # (the body, typed; the choices' heads, not)
    r = TOP
    for k, (text, nl, wl) in enumerate(nd["paras"]):
        if k:
            r += 1
        if text == bytes([T_SVC]):
            for bit, nm in SVC_NAMES:
                if not c["svc_not"] & bit:
                    lines.append((r, x0, nm))
                    r += 1
            continue
        pos = 0
        for n in (wl if form == "herc" else nl):
            lines.append((r, x0, expand(text[pos:pos + n], c)))
            pos += n
            if pos < len(text) and text[pos] == 32:
                pos += 1
            r += 1
    r += 1
    chs = []
    heads = nd.get("heads") or [None] * len(nd["choices"])
    heads = kept(c, nd, heads)              # (21.15.7, 24.11.1) the hidden ones
    for k, ch in enumerate(shown_choices(c, nd)):
        if heads[k]:                        # (24.9.2) its head, its row, a blank
            lines_h.append((r, x0, expand(heads[k], c)))
            r += 1
        mark = "> " if k == sel else "  "
        if heads[k]:                        # (24.9.2) under a head: `->`, cell 3
            mark = "-> " if k == sel else "   "
        why = greyed(c, ch)
        lab = mark + expand(ch[0], c)
        if why and why.startswith(NEED + " "):      # (20.13) the requirement, in the row
            lab += " (%s)" % why
        chs.append((r, x0, lab, why))
        r += 2 if heads[k] else 1
    for row, x, t in lines + lines_h + [(a, b, t) for a, b, t, _ in chs]:
        if row < f["rows"]:
            rows[row] = (rows[row].ljust(x) + t).rstrip()
    return rows, side, lines, chs


def rows_needed(nd, form):
    """the rows a node takes at its widest: (last row + 1)"""
    n = TOP
    for k, (text, nl, wl) in enumerate(nd["paras"]):
        n += (1 if k else 0) + (len(SVC_NAMES) if text == bytes([T_SVC]) else
                               len(wl if form == "herc" else nl))
    hs = [h for h in nd.get("heads") or () if h]
    return n + 1 + len(nd["choices"]) + 2 * len(hs) - (1 if (nd.get("heads") or [None])[-1] else 0)


# --- the checks --------------------------------------------------------------

# (27.13) JUMP FUEL IS COUNTED IN UNITS, not lanes (a lane costs 1 to 3): the
# words beside a `give`, `take`, `has` or `lose JFUEL n` - the choice's label,
# its node's text and the node it leads to - may not call the fuel a LANE
# ("YOUR LANE REFUNDED", "TWO LANES FROM OUR TANKS", "A LANE IN YOUR TANK"),
# and a count of units written in words there ("A UNIT", "TWO UNITS") is n.
# A lane as a PLACE ("ONE LANE ON", "LANE PATROL", "FAIR LANES") is not fuel.
JF_LANE_RE = re.compile(rb"\bLANES? (REFUNDED|OF (JUMP )?FUEL|FROM (OUR|MY|THEIR|HIS|HER) TANKS?"
                        rb"|IN (YOUR|THE|MY) TANK)\b|\b(A|ONE|TWO|THREE|FOUR) LANES?(:|\.|,| FROM| IN| OF| FOR)"
                        rb"|\bREFUNDED IN (JUMP )?FUEL\b|\bFUEL REFUNDED\b")
JF_UNIT_RE = re.compile(rb"\b(A|ONE|TWO|THREE|FOUR) UNIT(S|'S)?\b")
JF_WORDS = {b"A": 1, b"ONE": 1, b"TWO": 2, b"THREE": 3, b"FOUR": 4}


def jfuel_words_bad(c, nd, names):
    """(27.13) -> the faults of a choice (a variant) that moves JUMP FUEL by a
    literal n: a LANE of fuel in its label, its node's text or its target's,
    and a count of units in words in the label or the target that is not n"""
    ns = {v[1] for n, v in c["ops"] if n in ("give", "take", "has", "lose") and v[0] == R_JFUEL}
    if not ns:
        return []
    tgt = names.get(c["to"])
    near = [c["label"]] + list(nd["paras"]) + (list(tgt["paras"]) if tgt else [])
    bad = ["%s: JFUEL beside %r - jump fuel is UNITS, not lanes (27.13)" % (
        shown(c["label"]), m.group(0).decode("latin-1")) for b in near for m in JF_LANE_RE.finditer(b)]
    lit = {n for n in ns if n < V_V1}
    if len(lit) == 1 and len(ns) == 1:
        n = lit.pop()
        for b in [c["label"]] + (list(tgt["paras"]) if tgt else []):
            for m in JF_UNIT_RE.finditer(b):
                if JF_WORDS[m.group(1)] != n:
                    bad.append("%s: JFUEL %d, but the words say %r (27.13)" % (
                        shown(c["label"]), n, m.group(0).decode("latin-1")))
    return bad


def pays(ch):
    """(20.8.2) a choice that SPENDS CREDITS: a `takecr` among its own ops"""
    return any(n == "takecr" for n, _ in ch["ops"])


def fights(ch, names):
    """(20.8.2) a choice that is a FIGHT, or may be: `fight` among its ops
    (a roll's outcomes' too), or its next node (any outcome's) one whose
    choices include a `fight` - the refusal a demand is answered with"""
    for v in variants(ch):
        if any(n == "fight" for n, _ in v["ops"]):
            return True
        nx = names.get(v["to"])
        if nx and any(n == "fight" for c in nx["choices"] for n, _ in c["ops"]):
            return True
    return False


def default_bad(t, nd):
    """(20.8.2, the owner 2026-12-16: "make Refuse the default (selected)
    option") -> the node's faults: its DEFAULT a choice that pays CREDITS
    while another fights (a stray Enter must fight, never pay); a default
    past the choices; a default in a node whose first choice an ifnews hides
    (the guest's index would slide)"""
    names = {x["name"]: x for x in t["nodes"]}
    chs, d = nd["choices"], nd.get("dflt", 0)
    out = []
    if d >= len(chs):
        return ["the default (%d) past its %d choices" % (d, len(chs))]
    if d and any(n == "ifnews" for n, _ in chs[0]["ops"]):
        out.append("a default in a node an ifnews hides a choice of")
    if pays(chs[d]) and any(fights(c, names) for k, c in enumerate(chs) if k != d):
        out.append("%s pays credits and is the default beside a fight: mark the "
                   "refusal `default` (20.8.2)" % shown(chs[d]["label"]))
    elif any(pays(c) for c in chs) and any(fights(c, names) for c in chs):
        # (20.8.4) a greyed default moves the cursor on, round the choices,
        # to the first not greyed: from the default to the first choice with
        # no condition, a PAY on the way must grey whenever every choice
        # before it does (its conditions include theirs), or the cursor can
        # start on it
        conds = lambda ch: {(n, repr(v)) for n, v in ch["ops"] if OPS[n][0] < 0x20}  # noqa: E731
        seen = set()
        d0 = 0 if any(n == "ifnoroom" for n, _ in chs[d]["ops"]) else d   # (HIDDEN with
        for k in range(len(chs)):                       # room, never greyed: from the first)
            ch = chs[(d0 + k) % len(chs)]
            if ch is chs[d] and d0 != d:
                break
            if not conds(ch):
                break
            if pays(ch) and not all(c0 <= conds(ch) for c0 in seen):
                out.append("%s could take the cursor when the default greys (20.8.4): "
                           "make the default unconditional" % shown(ch["label"]))
                break
            seen.add(frozenset(conds(ch)))
    return out


def check(talks=None, quiet=False, drafts=False, meet=0):
    """every graph walked: every node reachable from its talk's start, every
    target a node, a way to END from every node, at least one unconditional
    choice a node (no dead end), every op the guest's, every page inside
    both forms' rows, every line inside its width -> the bytes table.
    `meet`: (23.18) the MEETING set's card the talks are - an `unlock` of
    any other card (and any unlock at all with 0, the store's) refused"""
    talks = talks if talks is not None else load()
    ids = number(talks)
    bad = []
    rep = []
    for t in talks:
        names = {nd["name"]: nd for nd in t["nodes"]}
        docks = set()                           # (20.15) the nodes a `dock` is
        for _ in range(len(names) + 1):         # reachable from
            for nd in t["nodes"]:
                if any(v2["to"] in docks or any(n == "dock" for n, _ in v2["ops"])
                       for c0 in nd["choices"] for v2 in variants(c0)):
                    docks.add(nd["name"])
        if not t["nodes"]:
            bad.append("%s: no nodes" % t["name"])
            continue
        for nd in t["nodes"]:
            if not nd["choices"]:
                bad.append("%s.%s: no choice (a dead end)" % (t["name"], nd["name"]))
            if not any(all(OPS[n][0] >= 0x20 for n, _ in c["ops"]) for c in nd["choices"]) \
                    and not noroom_pair(nd):        # (24.11.1: room n, or not)
                bad.append("%s.%s: every choice has a condition (a dead end when all fail)"
                           % (t["name"], nd["name"]))
            if not drafts:                      # (the silent exit: shipped talks)
                bad += ["%s.%s: %s" % (t["name"], nd["name"], x) for x in silent_bad(t, nd)]
            bad += ["%s.%s: %s" % (t["name"], nd["name"], x) for x in mcargo_node_bad(nd)]
            bad += ["%s.%s: %s" % (t["name"], nd["name"], x) for x in default_bad(t, nd)]
            bad += ["%s.%s: %s" % (t["name"], nd["name"], x) for x in speaker_bad(t, nd)]
            for k, c0 in enumerate(nd["choices"]):     # (21.15.7) ifnews HIDES: the
                for j, (n, _) in enumerate(c0["ops"]):  # node's first choice's first op
                    if n == "ifnews" and (k or j or len(nd["choices"]) < 2):
                        bad.append("%s.%s: ifnews is a node's FIRST choice's FIRST op, "
                                   "with a choice after it (it hides)" % (t["name"], nd["name"]))
                if any(n == "roll" and "'ifnews'" in repr(v) for n, v in c0["ops"]):
                    bad.append("%s.%s: ifnews in a roll (it hides a choice)" % (t["name"], nd["name"]))
                if any(n == "roll" and "'ifnoroom'" in repr(v) for n, v in c0["ops"]):
                    bad.append("%s.%s: ifnoroom in a roll (it hides a choice)" % (t["name"], nd["name"]))
                if any(n == "ifnoroom" for n, _ in c0["ops"]) and not (
                        k == len(nd["choices"]) - 1 and noroom_pair(nd)):
                    bad.append("%s.%s: %s" % (t["name"], nd["name"], NOROOM_BAD))
            for c0 in nd["choices"]:
                bad += ["%s.%s: %s" % (t["name"], nd["name"], x) for x in roll_bad(c0, drafts)]
                # (20.15) the CHOICE's own ops: a takecr it offers asks ifcr;
                # a ROLL's outcome's (inside its `roll`) is a FORCED loss
                if any(n == "takecr" for n, _ in c0["ops"]) and not any(
                        n == "ifcr" for n, _ in c0["ops"]):
                    bad.append("%s.%s: %s: takecr without ifcr" % (
                        t["name"], nd["name"], c0["label"]))
            for c in [v for c0 in nd["choices"] for v in variants(c0)]:
                # (20.14) a ROLL's choice is checked once an outcome: the
                # choice's conditions and actions, then the outcome's, to its node
                if c["to"] != "END" and c["to"] not in names:
                    bad.append("%s.%s: -> %s, no such node" % (t["name"], nd["name"], c["to"]))
                for n, v in c["ops"]:
                    if not OPS[n][2] and not drafts:
                        bad.append("%s.%s: op %s is RESERVED (no guest code)" % (t["name"], nd["name"], n))
                    if n == "unlock" and (c["to"] == "END" or any(m in ENDS for m, _ in c["ops"])):
                        bad.append("%s.%s: unlock ends the talk: no node to say it on (23.18)" % (
                            t["name"], nd["name"]))
                    if n == "unlock" and v[0] != meet and not drafts:     # (23.18)
                        bad.append("%s.%s: unlock %s is not this set's meeting (a MEETING "
                                   "set's own pilot alone, REGULUS-SPEC 23.18)" % (
                                       t["name"], nd["name"], _RS.PILOTS[v[0]]["name"]))
                if any(n == "mission" for n, _ in c["ops"]) and not any(
                        n == "canmsn" for n, _ in c["ops"]):
                    bad.append("%s.%s: mission without its canmsn" % (t["name"], nd["name"]))
                if any(n in ENDS for n, _ in c["ops"]) and c["to"] != "END":
                    bad.append("%s.%s: %s ends the talk: -> END" % (t["name"], nd["name"], c["label"]))
                bad += ["%s.%s: %s" % (t["name"], nd["name"], x)
                        for x in negative_bad(c, nd, docks, drafts)]
                bad += ["%s.%s: %s" % (t["name"], nd["name"], x)
                        for x in contra_bad(t, c, nd, names)]
                if not drafts:
                    bad += ["%s.%s: %s" % (t["name"], nd["name"], x)
                            for x in jfuel_words_bad(c, nd, names)]
                for n, v in c["ops"]:               # (22.16.2) TF_TAKEN is the site's
                    f = (v[0] if v else None) if isinstance(v, (tuple, list)) else v
                    if n in ("set", "clear", "ifflag", "ifnot") and f == TF_TAKEN and (
                            t["name"] not in TAKE_TALKS or n != "set"):
                        bad.append("%s.%s: flag %d is TF_TAKEN (a take talk's set only)" % (
                            t["name"], nd["name"], TF_TAKEN))
                    if n in ("set", "clear", "ifflag", "ifnot") and f == TF_NEWS:
                        bad.append("%s.%s: flag %d is TF_NEWS (SCR's alone: write ifnews)" % (
                            t["name"], nd["name"], TF_NEWS))
                for n, v in c["ops"]:               # (20.13) a spend is a requirement
                    if n == "take" and not any(m == "has" and w == v for m, w in c["ops"]):
                        bad.append("%s.%s: take %s without its has (write need)" % (
                            t["name"], nd["name"], RESNAME[v[0]]))
                    if n in ("has", "take", "give", "room") and v[0] >= R_RUN \
                            and not RES[RESNAME[v[0]]][1] and not drafts \
                            and not (n == "give" and v[0] == R_JFUEL):   # (REGULUS-SPEC 22.10)
                        bad.append("%s.%s: resource %s is RESERVED (no guest code)" % (
                            t["name"], nd["name"], RESNAME[v[0]]))
                # (20.13) `need` already TAKES: a choice that needs RES and then
                # takes or loses it again (here or in a roll's outcome) spends twice
                for r in sorted({v[0] for n, v in c["ops"] if n == "has"}):
                    spends = sum(1 for n, v in c["ops"]
                                 if (n in ("take", "lose") and v[0] == r)
                                 or (n == "takecr" and r == R_CR))
                    if spends > sum(1 for n, v in c["ops"] if n == "has" and v[0] == r):
                        bad.append("%s.%s: %s spends %s twice (need already takes it)" % (
                            t["name"], nd["name"], shown(c["label"]), RESNAME[r]))
                bad += ["%s.%s: %s" % (t["name"], nd["name"], x) for x in mcargo_bad(c)]
                gives = [v for n, v in c["ops"] if n == "give" and v[0] < R_RUN]
                if gives and (c["to"] == "END" or any(n in ENDS for n, _ in c["ops"])):
                    # (20.13.1) no next node to say LEFT BEHIND on: the room first
                    if len(gives) > 1:
                        bad.append("%s.%s: %s ends the talk giving more than one item" % (
                            t["name"], nd["name"], shown(c["label"])))
                    elif not any(n == "room" and w[0] == gives[0][0]
                                 and fitmode(w)[1] == fitmode(gives[0])[1]
                                 and fitmode(w)[0] >= fitmode(gives[0])[0]
                                 and (fitmode(w)[0] == fitmode(gives[0])[0]   # ($0 / $1:
                                      or max(fitmode(w)[0], fitmode(gives[0])[0]) < V_V1)  # the same)
                                 for n, w in c["ops"]):
                        bad.append("%s.%s: give %s ends the talk without its room" % (
                            t["name"], nd["name"], RESNAME[gives[0][0]]))
                ups = [v[0] for n, v in c["ops"] if n == "upgrade"]
                if ups and (c["to"] == "END" or any(n in ENDS for n, _ in c["ops"])) and not all(
                        ("canup", [u]) in [(n, list(w)) for n, w in c["ops"]] for u in ups):
                    # (20.13.2) no next node to say AT ITS MAX on: the canup first
                    bad.append("%s.%s: upgrade ends the talk without its canup" % (t["name"], nd["name"]))
                for n, v in c["ops"]:               # (21.15.3) INTEL; (22.14) SITES
                    if n not in ("learn", "canlearn", "site", "cansite"):
                        continue
                    if n in ("learn", "site") and (c["to"] == "END" or any(m in ENDS for m, _ in c["ops"])):
                        bad.append("%s.%s: %s ends the talk: no node to say it on" % (t["name"], nd["name"], n))
                    if n == "site" and not any(m == "cansite" and (w[0] & 15, w[1]) == (v[0] & 15, v[1])
                                               for m, w in c["ops"]):
                        bad.append("%s.%s: site without its cansite (the same KIND and place)"
                                   % (t["name"], nd["name"]))
                    if v[1] >> 5 > 4 and not drafts:
                        bad.append("%s.%s: %s's place is RESERVED (fuel: 21.13's DEPOT)" % (
                            t["name"], nd["name"], n))
                if label_cells(c["label"], c["ops"]) > MAXLAB - (1 if c.get("head") else 0):
                    bad.append("%s.%s: %s and its (NEED ...) past %d cells" % (
                        t["name"], nd["name"], shown(c["label"]), MAXLAB))
        for st in t.get("starts", []):
            if st not in names:
                bad.append("%s: start %s, no such node" % (t["name"], st))
        seen, todo = set(), [t["nodes"][0]["name"]] + list(t.get("starts", []))
        while todo:
            x = todo.pop()
            if x in seen or x == "END" or x not in names:
                continue
            seen.add(x)
            todo += [v["to"] for c in names[x]["choices"] for v in variants(c)]
        for nd in t["nodes"]:
            if nd["name"] not in seen:
                bad.append("%s.%s: unreachable" % (t["name"], nd["name"]))
        ends = {"END"}                          # a way out from every node (a
        for _ in range(len(names) + 1):         # roll's: every outcome's)
            for nd in t["nodes"]:
                if any(all(v["to"] in ends for v in variants(c)) for c in nd["choices"]):
                    ends.add(nd["name"])
        for nd in t["nodes"]:
            if nd["name"] not in ends:
                bad.append("%s.%s: no way to END" % (t["name"], nd["name"]))
        for nd in t["nodes"]:
            if bad:
                break
            b = node_bytes(t, nd, ids)
            r = read_node(b, 0)
            for form in FORMS:
                if rows_needed(r, form) > FORMS[form]["rows"]:
                    bad.append("%s.%s: %d rows on %s, %d there" % (
                        t["name"], nd["name"], rows_needed(r, form), form, FORMS[form]["rows"]))
            for text, nl, wl in r["paras"]:
                for w, ls in zip(WIDTHS, (nl, wl)):
                    pos = 0
                    for n in ([] if text == bytes([T_SVC]) else ls):
                        if len(shown(text[pos:pos + n])) > w:
                            bad.append("%s.%s: a line past %d" % (t["name"], nd["name"], w))
                        pos += n + (1 if pos + n < len(text) and text[pos + n] == 32 else 0)
            rep.append((t["name"], nd["name"], ids[(t["name"], nd["name"])], len(b) + 4,
                        sum(len(p[0]) for p in r["paras"]) + len(r["title"]) +
                        sum(len(lab) for lab, _, _ in r["choices"]), len(r["choices"]),
                        sum(len(o) for _, o, _ in r["choices"])))
    if bad:
        for x in bad:
            print("rrtalk: FAIL " + x)
        raise SystemExit(1)
    if not quiet:
        tot = sum(x[3] for x in rep)
        words = sum(x[4] for x in rep)
        print("rrtalk: %d talks, %d nodes, %d bytes (%d of them words: the texts, titles and labels): every graph walked, "
              "every op the guest's, every page inside both forms" % (len(talks), len(rep), tot, words))
        for t in talks:
            mine = [x for x in rep if x[0] == t["name"]]
            print("  %-10s %2d nodes %5d bytes, %4d words, %3d of structure (%d choices, %d ops)" % (
                t["name"], len(mine), sum(x[3] for x in mine), sum(x[4] for x in mine),
                sum(x[3] - x[4] for x in mine), sum(x[5] for x in mine), sum(x[6] for x in mine)))
        for x in roll_table(talks):             # (20.14) each roll's base odds
            print(x)
    return rep


# THE SILENT EXIT (the owner, 2026-12-11: "Told them 'goodbye' and they just
# ran? If it took credits, it didn't tell me. If they are going to just
# leave, add some text as to why."). On a node where the speaker ASKS for
# something - a sibling choice spends or takes credits, fuel, cargo or an
# item, or takes on a mission - the player's refusal may not be a bare
# `leave -> END`: the speaker answers it on a node of its own (why they go,
# and anything the refusal cost, said), and THAT node's choice leaves.
DEAL_OPS = frozenset(("ifcr", "ifcargo", "iffuel", "has", "takecr", "take", "takecargo",
                      "takefuel", "canmsn", "mission", "board", "debt"))
# A draft (never shipped, and the prototype corpora of host rows) is not held
# to it; it is when it ships.
# (TALK, NODE): the deliberate silent exits, each with its reason. Empty: none
# has yet been one (a new entry is an argument to win, not a queue to join)
SILENT_OK = {}
SILENT_WHY = "leaves with no reply to an offer or a demand (answer it on a node)"


def silent_bad(t, nd):
    """(the silent exit, above) a node that asks something of the player,
    and a choice of it that is `leave -> END` alone -> the refusals"""
    asks = any(n in DEAL_OPS for c0 in nd["choices"] for v in variants(c0) for n, _ in v["ops"])
    if not asks or (t["name"], nd["name"]) in SILENT_OK:
        return []
    return ["%s %s" % (shown(c0["label"]), SILENT_WHY) for c0 in nd["choices"]
            if c0["to"] == "END" and [n for n, _ in c0["ops"]] == ["leave"]]


def silent_selfcheck():
    """THE SILENT EXIT's arms, on the talk the owner met: MERAUDIT as it
    shipped (GOODBYE `leave -> END` beside a PAY) refused; a free gift's
    NO THANKS (no sibling asks) and an allow-listed node passed"""
    import copy
    import io
    import contextlib
    import rrenc
    path = os.path.join(rrenc.ENCDIR, "guild.txt")
    talks = [t for t in load(path, lines=rrenc.expand(path)[0]) if t["name"] == "MERAUDIT"]
    check(talks, quiet=True)                                    # green: as shipped
    nd = next(n for n in talks[0]["nodes"] if n["name"] == "ARGUE")
    assert silent_bad(talks[0], nd) == []

    def old(ts):                                                # the shipped bug
        n = next(n for n in ts[0]["nodes"] if n["name"] == "ARGUE")
        c = next(c for c in n["choices"] if shown(c["label"]) == "GOODBYE")
        c.update(ops=[("leave", [])], to="END")
        return n
    red = copy.deepcopy(talks)
    old(red)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            check(red, quiet=True)
    except SystemExit:
        assert "MERAUDIT.ARGUE: GOODBYE " + SILENT_WHY in out.getvalue(), out.getvalue()
    else:
        raise AssertionError("a red arm passed: MERAUDIT's silent GOODBYE")
    gift = copy.deepcopy(red)                   # no sibling ASKS: a gift's decline
    n = old(gift)
    for c in n["choices"]:
        c["ops"] = [o for o in c["ops"] if o[0] not in DEAL_OPS]
    assert silent_bad(gift[0], n) == []
    SILENT_OK[("MERAUDIT", "ARGUE")] = "selfcheck"                # the allow-list
    try:
        assert silent_bad(red[0], old(red)) == []
    finally:
        del SILENT_OK[("MERAUDIT", "ARGUE")]


# (24.11.1, the owner 2026-12-13: PRICE OF SALT's beacon with a FULL hold -
# the crate not given, `mstep 2` run all the same, the desk then asking for
# a crate that was never aboard) A MISSION'S CRATE IS ROOM-GATED: a choice
# (any variant: a ROLL's outcome's give is the choice's) that gives MCARGO
# carries `room MCARGO n` among its CONDITIONS, n at least what it gives -
# so with no free cell the choice greys (SHIP FULL) and neither the give nor
# its `mstep` runs. THE WAY OUT KEEPS THE STEP (the owner: "You can't make
# room before you choose"): a node whose crate choice also moves the
# mission (`mstep`) offers an unconditional `mstep open` - the talk ends,
# the step stays OPEN (its FIRED cleared, no talk-end failure), and the
# pickup fires again when the player comes back with room.
MSTEP_OPEN = 0xFE                       # (24.11.1) `mstep open`: the step stays open
MCARGO_UNGATED = "gives MCARGO without its room (room MCARGO n first: 24.11.1)"
MCARGO_NOWAY = "a step's crate choice with no way that keeps the step beside it (24.11.1)"
MCARGO_SHOWN = "an unconditional `mstep open` beside a step's crate (hide it: ifnoroom MCARGO n, 24.11.1)"
NOROOM_BAD = ("ifnoroom is a node's LAST choice's only condition, room MCARGO n's inverse: "
              "another choice's only condition `room MCARGO n`, the same n (24.11.1)")


def noroom_pair(nd):
    """(24.11.1, 2026-12-14) the node's LAST choice is `ifnoroom MCARGO n`
    and nothing else conditions it, and another choice's ONLY condition is
    `room MCARGO n` - the same word, unswept: for every hold one of the two
    is offered (room n: the crate; none: the way out, shown) -> bool"""
    chs = nd["choices"]
    if len(chs) < 2:
        return False

    def conds(c0):
        out = []
        for n, v in c0["ops"]:
            if OPS[n][0] >= 0x20:
                break
            out.append((n, list(v)))
        return out
    last = conds(chs[-1])
    if len(last) != 1 or last[0][0] != "ifnoroom":
        return False
    return any(conds(c0) == [("room", last[0][1])] for c0 in chs[:-1])


def mcargo_node_bad(nd):
    """(24.11.1) a node whose choice gives MCARGO and moves the mission
    (`mstep`) and that offers no unconditional choice that keeps it - an
    `mstep open`, or a step on without the crate (WAVE THEM ON's `mstep 2`),
    or a desk's NOT YET (`dock` alone: a DOCK step's talk ending with no
    mstep leaves it open, 24.6) - so a full hold leaves the player only a
    failure -> [problem]"""
    steps = any(any(n == "give" and v[0] == R_MCARGO for n, v in c["ops"])
                and any(n == "mstep" for n, _ in c["ops"])
                for c0 in nd["choices"] for c in variants(c0))
    if not steps:
        return []
    if any([(n, list(v)) for n, v in c0["ops"]] == [("mstep", [MSTEP_OPEN])]
           for c0 in nd["choices"]):        # (2026-12-14: the owner's "can those only
        return [MCARGO_SHOWN]               # appear when you have no room?")
    if any(all(OPS[n][0] >= 0x20 for n, _ in c["ops"])
           and (any(n == "mstep" and v[0] != 0xFF for n, v in c["ops"])
                or [n for n, _ in c["ops"]] == ["dock"])
           for c0 in nd["choices"] for c in variants(c0)):
        return []
    if noroom_pair(nd) and [(n, list(v)) for n, v in nd["choices"][-1]["ops"]][1:] == [
            ("mstep", [MSTEP_OPEN])]:       # (2026-12-14) the way out, hidden with room
        return []
    return [MCARGO_NOWAY]


def mcargo_bad(c):
    """(24.11.1) a choice (one variant) that gives MCARGO without `room
    MCARGO n` - n a literal, at least the units given - before its first
    action -> [problem]"""
    conds = []
    for n, v in c["ops"]:
        if n == "roll" or OPS[n][0] >= 0x20:
            break
        conds.append((n, v))
    gave = sum(v[1] for n, v in c["ops"] if n == "give" and v[0] == R_MCARGO)
    if not gave:
        return []
    room = [fitmode(v)[0] for n, v in conds if n == "room" and v[0] == R_MCARGO]
    if room and max(room) < V_V1 and max(room) >= gave:
        return []
    return ["%s %s" % (shown(c["label"]), MCARGO_UNGATED)]


def mcargo_selfcheck():
    """(24.11.1) THE ROOM-GATED CRATE's arms, on the talk the owner met:
    MG17BCN as shipped passes check and, played with a FULL hold, greys
    both copying choices SHIP FULL - no crate, no mstep, no learn - while
    NO ROOM, LEAVE IT leaves the step OPEN (`mstep open`); with a free cell
    COPY THE TABLES gives the crate and steps on. RED: the room dropped
    from the choice (the shipped bug) is refused by check, and played full
    it steps the mission on with no crate aboard; the exit written as a
    bare END (the step FAILED at the talk's end) is refused"""
    import copy
    import io
    import contextlib
    import rrenc
    path = os.path.join(rrenc.ENCDIR, "ledger.txt")
    talks = [t for t in load(path, lines=rrenc.expand(path)[0]) if t["name"] == "MG17BCN"]
    check(talks, quiet=True)                                    # green: as shipped
    ids = number(talks)

    class _M:                           # the mission model's half play() asks
        talk_slot = 0

        def __init__(self):
            self.ops = []

        def give_cargo(self, c, n):
            left = max(0, n - _RS.hold_room(_cells(c), c["arm"], c["mask"], c["hdmg"], _RS.I_MSN0))
            c["hold"], c["arm"], _ = _RS.hold_give(_cells(c), c["arm"], c["mask"], c["hdmg"],
                                                   _RS.I_MSN0, n)
            self.ops.append(("give", n))
            return left

        def act(self, c, name, vals):
            self.ops.append((name, vals[0]))

        def cond(self, c, name, vals):
            return True

    def run(ts, keys, free):
        ids_ = number(ts)
        nodes = {ids_[(t["name"], nd["name"])]: read_node(node_bytes(t, nd, ids_), 0)
                 for t in ts for nd in t["nodes"]}
        hold = [(_RS.I_ORE, 1)] * (_RS.CELLS - free)
        m = _M()
        c, tr = play(ids_[(ts[0]["name"], "BEACON")], keys, ctx_new(hold=hold, msn=m), nodes=nodes)
        return c, tr, m
    labels = [shown(c["label"]) for c in talks[0]["nodes"][0]["choices"]]
    assert labels == ["COPY EVERYTHING", "COPY THE TABLES", "NO ROOM, LEAVE IT"], labels

    def offered(ts, free):              # (2026-12-14) the labels the guest shows
        ids_ = number(ts)
        nd = read_node(node_bytes(ts[0], ts[0]["nodes"][0], ids_), 0)
        hold = [(_RS.I_ORE, 1)] * (_RS.CELLS - free)
        c = ctx_new(hold=hold, msn=_M())
        return [expand(ch[0], c) for ch in shown_choices(c, nd)]
    assert offered(talks, 0) == labels, "full: NO ROOM, LEAVE IT offered, last"
    assert offered(talks, 1) == labels[:2], "room: NO ROOM, LEAVE IT HIDDEN"
    for k in (1, 2):                                            # full: both grey
        c, tr, m = run(talks, [k], 0)                           # (1 NOTHING NEW first
        assert tr[1][:2] == ("grey", k) and not m.ops, (k, tr, m.ops)   # with no galaxy)
    assert tr[1][2] == REASON["room"], tr
    for keys in ([3], ["esc"]):                                 # ...the way out, Esc's
        c, tr, m = run(talks, keys, 0)
        assert m.ops == [("mstep", MSTEP_OPEN)] and tr[-1] == ("end", None), (tr, m.ops)
    c, tr, m = run(talks, [2, 1], 1)                            # a free cell: on
    assert m.ops == [("give", 1), ("mstep", 2)] and (_RS.I_MSN0, 1) in c["hold"], (tr, m.ops)
    c, tr, m = run(talks, ["esc"], 1)                           # ...Esc COPY THE TABLES
    assert tr[1] == ("take", 2) and m.ops == [("give", 1), ("mstep", 2)], (tr, m.ops)

    def refused(red, why, what):
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                check(red, quiet=True)
        except SystemExit:
            assert why in out.getvalue(), out.getvalue()
        else:
            raise AssertionError("a red arm passed: MG17BCN's " + what)
    red = copy.deepcopy(talks)                                  # the shipped bug
    for ch in red[0]["nodes"][0]["choices"]:
        ch["ops"] = [o for o in ch["ops"] if o[0] != "room"]
    refused(red, "COPY THE TABLES " + MCARGO_UNGATED, "crate without its room")
    c, tr, m = run(red, [2, 1], 0)
    assert ("mstep", 2) in m.ops and (_RS.I_MSN0, 1) not in c["hold"], (tr, m.ops)
    red = copy.deepcopy(talks)                                  # the exit a failure
    red[0]["nodes"][0]["choices"][-1]["ops"] = []
    red[0]["failend"] = True
    refused(red, "MG17BCN.BEACON: " + MCARGO_NOWAY, "exit failing the step")
    red = copy.deepcopy(talks)                                  # the condition INVERTED
    red[0]["nodes"][0]["choices"][-1]["ops"][0] = ("room", [R_MCARGO, 1])
    refused(red, "MG17BCN.BEACON: " + MCARGO_NOWAY, "exit gated on room")
    assert offered(red, 1) == labels and offered(red, 0) == labels      # shown both ways
    c, tr, m = run(red, [3], 0)                                 # ...and full, trapped
    assert tr[1][:2] == ("grey", 3) and not m.ops, (tr, m.ops)
    red = copy.deepcopy(talks)                                  # 2026-12-13's: always shown
    red[0]["nodes"][0]["choices"][-1]["ops"] = [("mstep", [MSTEP_OPEN])]
    refused(red, "MG17BCN.BEACON: " + MCARGO_SHOWN, "exit shown with room")
    red = copy.deepcopy(talks)                                  # not room 1's inverse
    red[0]["nodes"][0]["choices"][-1]["ops"][0] = ("ifnoroom", [R_MCARGO, 2])
    refused(red, "MG17BCN.BEACON: " + NOROOM_BAD, "exit for 2 crates")
    red = copy.deepcopy(talks)                                  # not the last choice
    chs = red[0]["nodes"][0]["choices"]
    chs.insert(1, chs.pop())
    refused(red, "MG17BCN.BEACON: " + NOROOM_BAD, "exit before the last choice")
    assert ids


def negative_bad(c, nd, docks, drafts=False):
    """(20.15) a choice (one variant) as the NEGATIVES' rules refuse it: a
    `hurt` past HURT_CAP or before a reachable `dock` (in flight its link
    value would be dropped at the mode change), a `drain` past DRAIN_CAP or
    with no `fight` after it, a `lose` of MCARGO, CR, a mission good or a
    thing past LOSE_THING, a `rep SPK` past SPK_MIN or where nobody speaks"""
    out = []
    names = [n for n, _ in c["ops"]]
    lab = shown(c["label"])
    for i, (n, v) in enumerate(c["ops"]):
        if n == "hurt":
            if not 1 <= v[0] <= HURT_CAP and not drafts:
                out.append("%s: hurt %d, 1..%d" % (lab, v[0], HURT_CAP))
            if "dock" in names[i:] or c["to"] in docks:
                out.append("%s: hurt before a dock it can reach" % lab)
        elif n == "drain":
            if not 1 <= v[0] <= DRAIN_CAP:
                out.append("%s: drain %d, 1..%d" % (lab, v[0], DRAIN_CAP))
            if "fight" not in names[i:]:
                out.append("%s: drain with no fight after it" % lab)
        elif n == "lose":
            if v[0] in (R_MCARGO, R_CR) or (v[0] < R_RUN and _RS.ITEMS[v[0]]["flags"]
                                             & (_RS.ITF_MISSION | _RS.ITF_KEEP)):
                out.append("%s: lose %s (mission goods are never lost; credits are takecr's)"
                           % (lab, RESNAME.get(v[0]) or _RS.ITEMS[v[0]]["name"]))
            elif v[0] < R_RUN and is_thing(v[0]) and v[1] > LOSE_THING:
                out.append("%s: lose %s %d, a thing %d at most" % (lab, RESNAME[v[0]], v[1], LOSE_THING))
        elif n == "debt":                   # (20.16.3) a creditor, an amount
            if nd.get("who") == "none":
                out.append("%s: debt where nobody speaks (who none)" % lab)
            if v[0] == 0:
                out.append("%s: debt 0" % lab)
        elif n == "unrack" and not v[0]:
            out.append("%s: unrack 0" % lab)
        elif n == "rep" and v[0] == F_SPK:
            if (v[1] - 256 if v[1] & 0x80 else v[1]) < SPK_MIN:
                out.append("%s: rep SPK %d, %d at least" % (lab, v[1] - 256, SPK_MIN))
            if nd.get("who") == "none":
                out.append("%s: rep SPK where nobody speaks (who none)" % lab)
    return out


def says_v0(nd):
    """the node's words say {0} (T_V0)"""
    return any(T_V0 in p for p in nd["paras"]) or any(T_V0 in c["label"] for c in nd["choices"])


def contra_bad(t, c, nd, names):
    """(28.11.7) a choice (one variant) as the contraband ops' rules refuse
    it: `scan` where nobody speaks or whose NODE does not say {0}; `iflaw`
    past 3; `ifback`, `iflot`, `backroom` outside the back rooms' talks;
    `iflot` outside 1..5; `backroom` N past 5, its STING node not saying
    {0}, or without an `iflot` of at least N (1 for N 0) on its choice"""
    out = []
    lab = shown(c["label"])
    lots = [v[0] for n, v in c["ops"] if n == "iflot"]
    for n, v in c["ops"]:
        if n == "scan":
            if nd.get("who") == "none":
                out.append("%s: scan where nobody speaks (who none)" % lab)
            if v[0] in names and not says_v0(names[v[0]]):
                out.append("%s: scan's node %s does not say {0} (the fine)" % (lab, v[0]))
        if n == "iflaw" and v[0] > 3:
            out.append("%s: iflaw %d, 0..3" % (lab, v[0]))
        if n in ("ifback", "iflot", "backroom") and t["name"] not in BACK_TALKS:
            out.append("%s: %s is the back rooms' talks' alone (%s)" % (lab, n, ", ".join(BACK_TALKS)))
        if n == "iflot" and not 1 <= v[0] <= 5:
            out.append("%s: iflot %d, 1..5" % (lab, v[0]))
        if n == "backroom":
            if v[0] > 5:
                out.append("%s: backroom %d, 0..5" % (lab, v[0]))
            if not any(x >= max(1, v[0]) for x in lots):
                out.append("%s: backroom %d without its iflot %d" % (lab, v[0], max(1, v[0])))
            for k in (1, 2):
                if v[k] not in names:
                    out.append("%s: backroom's node %s is not in its talk" % (lab, v[k]))
            if v[1] in names and not says_v0(names[v[1]]):
                out.append("%s: backroom's STING node %s does not say {0} (the fine)" % (lab, v[1]))
    return out


def variants(c):
    """(20.14) a choice as --check walks it: itself; a ROLL's, one choice an
    outcome - the choice's ops before the roll, then the outcome's actions,
    to the outcome's node"""
    rl = [v for n, v in c["ops"] if n == "roll"]
    if not rl or not rl[-1][1]:
        out = [c]
    else:
        pre = [(n, v) for n, v in c["ops"] if n != "roll"]
        out = [dict(label=c["label"], ops=pre + [tuple(a) for a in acts], to=nxt)
               for _w, _m, acts, nxt in rl[-1][1]]
    # (28.11.7) a `scan NODE` and a `backroom N STING FLUSH` are edges too:
    # found, the scan's NODE; the sale's STING and FLUSH beside its DEAL
    more = []
    for v in out:
        for n, w in v["ops"]:
            if n == "scan":
                more.append(dict(v, to=w[0]))
            elif n == "backroom":
                more += [dict(v, to=w[1]), dict(v, to=w[2])]
    return out + more


def roll_bad(c, drafts=False):
    """(20.14) a choice's ROLL refused: not the LAST op, past one, 2..4
    outcomes, the choice's next not outcome 1's, a mod not ONE condition or
    past two, an outcome op a condition, outcome 1 never pickable (base 0,
    no positive mod), an outcome `take` (it cannot be greyed), an action
    that ENDS the talk before the roll, a body past 255 bytes"""
    out = []
    names = [n for n, _ in c["ops"]]
    if "roll" not in names:
        return out
    if names.count("roll") > 1 or names[-1] != "roll":
        out.append("%s: a roll is the choice's LAST op, and its only one" % shown(c["label"]))
    place, outs = [v for n, v in c["ops"] if n == "roll"][0]
    if not ROLL_MIN <= len(outs) <= ROLL_MAX:
        out.append("%s: a roll has %d..%d outcomes, not %d" % (shown(c["label"]), ROLL_MIN,
                                                                ROLL_MAX, len(outs)))
        return out
    if c["to"] != outs[0][3]:
        out.append("%s: the choice's next is outcome 1's" % shown(c["label"]))
    if any(n in ENDS for n in names):
        out.append("%s: an action ends the talk before the roll" % shown(c["label"]))
    for k, (w, mods, acts, _nxt) in enumerate(outs, 1):
        if len(mods) > ROLL_MODS:
            out.append("%s: outcome %d has %d mods, %d at most" % (shown(c["label"]), k, len(mods),
                                                                   ROLL_MODS))
        for d, cn, _cv in mods:
            if cn not in OPS or OPS[cn][0] >= 0x20:
                out.append("%s: outcome %d's mod %s is not a condition" % (shown(c["label"]), k, cn))
            elif not OPS[cn][2] and not drafts:
                out.append("%s: outcome %d's mod %s is RESERVED (no guest code)" % (
                    shown(c["label"]), k, cn))
            if not 1 <= abs(d) <= 127:
                out.append("%s: outcome %d's delta %d" % (shown(c["label"]), k, d))
        for an, _av in acts:
            if OPS[an][0] < 0x20 or an == "roll":
                out.append("%s: outcome %d's op %s is a condition (or a roll)" % (
                    shown(c["label"]), k, an))
            if an == "take":
                out.append("%s: outcome %d takes (an outcome cannot be greyed: need on the "
                           "choice)" % (shown(c["label"]), k))
        if k == 1 and w == 0 and not any(d > 0 for d, _, _ in mods):
            out.append("%s: outcome 1 can never be picked (base 0, no positive mod)"
                       % shown(c["label"]))
    try:
        if len(op_bytes("roll", [place, outs], lambda v: 0)) > 257:
            raise SystemExit
    except SystemExit:
        out.append("%s: a roll's body past 255 bytes" % shown(c["label"]))
    return out


def roll_table(talks):
    """(20.14) --check's print: each roll's outcomes and their BASE odds (the
    mods unapplied) - the share of the 256 dice values each one takes"""
    out = []
    for t in talks:
        for nd in t["nodes"]:
            for c in nd["choices"]:
                for n, v in c["ops"]:
                    if n != "roll":
                        continue
                    ws = [o[0] for o in v[1]]
                    tt = sum(ws) or 1
                    out.append("  roll %s.%s %-18s %s%s" % (
                        t["name"], nd["name"], shown(c["label"]),
                        ", ".join("%s %d%%%s" % (o[3], round(100 * o[0] / tt),
                                                 "*" * len(o[1])) for o in v[1]),
                        "  (PLACE)" if v[0] else ""))
    return out


def emit_inc(talks=None):
    """the equates for rrtopic.inc (rrtext --emit): the talks' starts, the
    ops, the tokens, the reasons, the services' names"""
    talks = talks if talks is not None else load()
    ids = number(talks)
    L = ["RRTK_END equ %d" % END, "RRTK_EEND equ %d" % E_END, "RRTK_DSHIFT equ %d" % D_SHIFT, "RRTK_NAME equ %d" % T_NAME,
         "RRTK_V0 equ %d" % T_V0, "RRTK_V1 equ %d" % T_V1, "RRTK_SVC equ %d" % T_SVC,
         "RRTK_PLACE equ %d" % T_PLACE, "RRTK_B1 equ %d" % T_B1, "RRTK_D1 equ %d" % T_D1,
         "RRTK_HEAD equ %d" % T_HEAD,
         "RRTK_BCELLS equ %d" % B_CELLS,
         "RRTK_NOYARD equ %d" % SVC_NAMES[-1][0],
         "RRTK_VV0 equ %d" % V_V0, "RRTK_VV1 equ %d" % V_V1, "RRTK_PNONE equ %d" % PIC_NONE,
         "RRTK_W0 equ %d" % WIDTHS[0], "RRTK_W1 equ %d" % WIDTHS[1],
         "RRTK_RCR equ %d" % R_CR, "RRTK_RJFUEL equ %d" % R_JFUEL,    # (20.13) resources
         "RRTK_RMCARGO equ %d" % R_MCARGO,      # (24.11) the talk's mission's crate
         "RRTK_MOPEN equ %d" % MSTEP_OPEN,      # (24.11.1) `mstep open`
         "RRTK_RSFUEL equ %d" % R_SFUEL,        # (20.15) the negatives: `lose SFUEL`,
         "RRTK_FSPK equ %d" % F_SPK,            # `rep SPK`, the engine's clamp
         "RRTK_HURTMAX equ %d" % HURT_MAX,      # and the floors
         "RRTK_JFFLOOR equ %d" % JF_FLOOR, "RRTK_SFFLOOR equ %d" % SF_FLOOR,
         "RRTK_JAMLO equ %d" % JAM_LO, "RRTK_JAMHI equ %d" % JAM_HI,    # (20.16.2) the
         "RRTK_JAMREP equ %d" % JAM_REP,        # jammable shape (JAMMABLE)
         "RRTK_THINGS equ %d" % THINGS,         # (20.16.4) what `pinch` takes
         "RRTK_WLOG equ %d" % REASONS.index(REASON["canmsn"]),     # (24.11) canmsn's
         "RRTK_WTAKEN equ %d" % REASONS.index(MSN_GREYS[0x0F]),    # greys, and has
         "RRTK_WNOPL equ %d" % REASONS.index(MSN_GREYS[0x10]),     # MCARGO's
         "RRTK_WCARGO equ %d" % REASONS.index(MCARGO_WHY),
         "RRTK_WLOT1 equ %d" % REASONS.index(REASON["iflot"]),   # (28.11.7) iflot's
         "RRTK_WLOTN equ %d" % REASONS.index(LOT_GREYS[0]),      # three greys
         "RRTK_WNOBUY equ %d" % REASONS.index(LOT_GREYS[1]),
         "RRTK_VFIT equ %d" % V_FIT,            # (20.13.1) an amount's INSTALL mode
         "RRTK_VSWP equ %d" % V_SWEEP,          # (20.13.1, 24.7) a room's SWEEP mark
         "RRTK_UITEM equ %d" % U_ITEM,          # (20.14) a utility's item: its id + this
         "RRTK_RPLACE equ %d" % ROLL_PLACE,     # (20.14) a roll's count byte: PLACE
         "RRTK_TFNEWS equ %d" % TF_NEWS,        # (21.15.7) the hail's news: its
         "RRTK_NEWSRATE equ %d" % NEWS_RATE,    # flag, its rate, its salt
         "RRTK_NEWSALT equ %d" % NEWS_SALT,
         "RRTK_WMADE equ 255"]                  # rrtk_why: a requirement's reason, made
    for t in talks:
        L.append("RRTK_%s equ %d" % (t["name"], ids[(t["name"], t["nodes"][0]["name"])]))
        L.append("RRTP_%s equ %d" % (t["name"], TOPIC_IDS[t.get("topic", "STORY")]))
    # (REGULUS-SPEC 21.3) THE FACTIONS' TALKS: SCR's openers instantiate it
    ft = faction_talks(talks)
    L.append("RRTK_FHAILS equ %d" % rrfac.HAILS)
    L.append("RRTK_NFAC equ %d" % rrfac.F_N)
    L.append("RRTK_NPID equ %d" % (rrfac.P_N + 1))
    L.append("%macro RRTK_FTABLES 0")
    L.append("rrtk_fstn:  db " + ", ".join(str(a) for a, _ in ft) + "  ; a faction's station HAIL1")
    L.append("rrtk_fpar:  db " + ", ".join(str(b) for _, b in ft) + "  ; ...and its parley")
    L.append("RRTK_PFTABLE")
    L.append("%endmacro")
    # (28.11.12, 28.12.6) THE SIDE TOPIC's tables: a faction's back room's ASK
    # node (0FFh none: SCALLYWAGS), its GREETk at ASK + 1 + k; the
    # settlements' GREET1 by kind (0 CAMP, 1 COLONY), GREETk at + k - 1
    fb = side_tables(talks)
    L.append("RRTK_BGREET equ %d" % BACK_GREET)
    L.append("%macro RRTK_SIDETAB 0")
    L.append("rrtk_fbak:  db " + ", ".join(str(x) for x in fb[0]) + "  ; a faction's back room's ASK")
    L.append("rrtk_fset:  db " + ", ".join(str(x) for x in fb[1]) + "  ; a CAMP's, a COLONY's GREET1")
    L.append("%endmacro")
    L.append("%macro RRTK_PFTABLE 0")         # (20.15: STN's `rep SPK` alone)
    L.append("rrtk_pfac:  db " + ", ".join(str(f) for f in rrfac.PILOT_FAC) + "  ; a pilot's faction, by id")
    L.append("%endmacro")
    for n, (c, k, g) in sorted(OPS.items(), key=lambda x: x[1][0]):
        L.append("RRTO_%s equ 0%02Xh" % (n.upper(), c))
    L.append("RRTK_NOPS equ 0%02Xh" % max(BYCODE))
    L.append("RRTK_RATE equ %d" % RATE)
    return L


def emit_data(talks=None):
    """rrtalkd.inc's DATA (STN alone includes it): the backgrounds' talks,
    the ops' operand lengths, the reasons, the services' names"""
    import rrship
    L = ["; rrtalkd.inc - GENERATED by tools/rrtalk.py (rrtext.py --emit). REGULUS-SPEC 20."]
    L.append("rrtk_bgtalk:                ; a background's backstory: talk STORY<n>'s start")
    L.append("    db " + ", ".join(str(START("STORY%d" % bg)) for bg in range(rrship.BG_N)))
    L.append("RRTK_NBG equ %d" % rrship.BG_N)
    L.append("rrtk_olen:                  ; an op's operand bytes, by code 1..%02Xh;" % max(BYCODE))
    L.append("                            ; 0FFh a LENGTH byte and that many follow (20.14)")
    L.append("    db " + ", ".join(str(255 if c in BYCODE and BYCODE[c][1] == "L" else
                                         sum(2 if x == "v" else 1 for x in BYCODE[c][1]) if c in BYCODE else 0)
                                     for c in range(1, max(BYCODE) + 1)))
    conds = sorted(c for c in BYCODE if c < 0x20)
    L.append("rrtk_why:                   ; a condition's reason (rrtk_whys' n), by code 1..%02Xh;"
             % max(conds))
    L.append("                            ; 0FFh MADE (has: NEED n RES, 20.13)")
    L.append("    db " + ", ".join(("255" if BYCODE[c][0] == "has" else
                                      str(REASONS.index(REASON[BYCODE[c][0]]))) if c in BYCODE else "0"
                                     for c in range(1, max(conds) + 1)))
    L.append("rrtk_whys:")
    L += ["    db '%s', 0" % r for r in REASONS]
    L.append("rrtk_svcs:                  ; the services' names, by RRSS_* bit")
    L += ["    db '%s', 0" % nm for _, nm in SVC_NAMES]
    L.append("rrtk_pnames:                ; the pilots' names, by id - 1 (13.5.2)")
    L += ["    db '%s', 0" % nm for nm in PILOTS]
    L.append("RRTK_NPIL equ %d" % len(PILOTS))
    L.append("rrtk_dmf:                   ; THE DOCKMASTER (21.8.1, rrfac.dock_table): a faction's")
    L.append("                            ; row, %d bytes - n, the pilot ids" % rrfac.DOCK_W)
    t = rrfac.dock_table()
    for f in range(rrfac.F_N):
        L.append("    db " + ", ".join(str(x) for x in t[f * rrfac.DOCK_W:(f + 1) * rrfac.DOCK_W])
                 + "  ; " + rrfac.FACTIONS[f]["word"])
    L.append("RRTK_DMW equ %d" % rrfac.DOCK_W)
    return L


def selfcheck():
    """the format's laws, and red arms: a broken talk must fail check()"""
    talks = load()
    check(talks, quiet=True)
    nodes = {tp: topic_nodes(tp) for tp in TOPIC_IDS}
    ids = number(talks)
    for t in talks:                     # the packed bytes read back as written
        for nd in t["nodes"]:
            r = nodes[t["topic"]][ids[(t["name"], nd["name"])]]
            assert [c[0] for c in r["choices"]] == [c["label"] for c in nd["choices"]]
            node = lambda v: END if v == "END" else ids[(t["name"], v)]     # noqa: E731
            nv = lambda n, v: [node(x) if k == "n" else x for k, x in zip(OPS[n][1], v)]  # noqa: E731
            assert [c[1] for c in r["choices"]] == [
                [(n, [v[0], [[w, m, [[an, nv(an, av)] for an, av in a], node(x)]
                             for w, m, a, x in v[1]]] if n == "roll" else nv(n, v))
                 for n, v in c["ops"]] for c in nd["choices"]], (t["name"], nd["name"])
    ledger_selfcheck()
    for b in (b"ABC DEF", bytes([T_V0]) + b" CREDITS NOW OR WE OPEN FIRE", b"X" * 60):
        for w in WIDTHS:
            ls = wrap(b, w)
            pos, cells = 0, []
            for n in ls:
                cells.append(len(shown(b[pos:pos + n])))
                pos += n + (1 if pos + n < len(b) and b[pos + n] == 32 else 0)
            assert pos == len(b) and max(cells) <= w, (b, w, ls)
    import copy

    def rolled(t):                      # (20.14) the first ROLL choice's ops
        return next(c["ops"] for x in t for nd in x["nodes"] for c in nd["choices"]
                    if any(n == "roll" for n, _ in c["ops"]))

    def outs(t):
        return [v for n, v in rolled(t) if n == "roll"][0][1]

    def untaken(t):                     # (20.15) a takecr with no ifcr on a node's
        nd = next(nd for x in t for nd in x["nodes"] if len(nd["choices"]) > 1)
        c = nd["choices"][0]            # FIRST choice - never its last, which is
        c["ops"][:] = [o for o in c["ops"] if o[0] != "ifcr"] + [("takecr", [5])]
    def jf_lane(t):                     # (27.13) jump fuel called a LANE beside
        nd = t[0]["nodes"][0]           # its grant
        nd["choices"][0]["ops"].append(("give", [R_JFUEL, 1]))
        nd["paras"][0] = nd["paras"][0] + b" YOUR LANE REFUNDED."

    def jf_units(t):                    # ...and words that are not its amount
        c = t[0]["nodes"][0]["choices"][0]
        c["ops"].append(("give", [R_JFUEL, 1]))
        c["label"] = b"TAKE TWO UNITS"
    green = copy.deepcopy(talks)        # ...and a ROLL outcome's takecr: a FORCED
    outs(green)[1][2].append(("takecr", [5]))   # loss, no ifcr asked
    check(green, quiet=True)
    for arm, why in ((lambda t: t[0]["nodes"][0]["choices"][0].update(to="NOWHERE"), "no such node"),
                     (lambda t: rolled(t).append(("greet", [])), "LAST op"),
                     (lambda t: outs(t)[1][1].__setitem__(0, [8, "leave", []]),
                      "is not a condition"),
                     (lambda t: outs(t)[1][2].append(("ifcr", [0])), "is a condition"),
                     (lambda t: outs(t)[1][2].append(("take", [1, 1])), "cannot be greyed"),
                     (lambda t: outs(t)[0].__setitem__(slice(0, 2), [0, []]), "never be picked"),
                     (lambda t: outs(t).__delitem__(slice(1, None)), "outcomes, not 1"),
                     (lambda t: t[0]["nodes"][0]["choices"].clear(), "dead end"),
                     (untaken, "takecr without ifcr"),
                     (lambda t: t[0]["nodes"][0]["choices"][0]["ops"].append(("spawn", [1])),
                      "RESERVED"),
                     (lambda t: t[0]["nodes"][0]["paras"].__setitem__(0, b"WORD " * 99), "rows on"),
                     (jf_lane, "not lanes"), (jf_units, "but the words say")):
        bt = copy.deepcopy(talks)
        arm(bt)
        try:
            import io
            import contextlib
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                check(bt, quiet=True)
        except SystemExit:
            assert why in out.getvalue(), (why, out.getvalue())
        else:
            raise AssertionError("a red arm passed: " + why)
    silent_selfcheck()
    mcargo_selfcheck()
    # the player's laws: a greyed choice is refused and the node stays
    c, tr = play("PARSCW", [1], ctx_new(credits=0, v=[300, 0]))
    assert tr[1][0] == "grey" and tr[1][2] == "NOT ENOUGH CREDITS", tr
    c, tr = play("PARSCW", [1, 1], ctx_new(credits=500, v=[300, 0]))
    assert c["credits"] == 200 and c["outcome"] == "leave", tr
    # THE KLANG (REGULUS-SPEC 21.3): no credits taken, a feast or a duel
    c, tr = play("PARKLA", [3, 1], ctx_new(credits=5000, v=[300, 0]))
    assert c["credits"] == 5000 and c["outcome"] == "fight", tr
    # ...the feast a REQUIREMENT (20.13): 3 FOOD, met / unmet / consumed
    F = _RS.I_FOOD
    c, tr = play("PARKLA", [2], ctx_new(credits=5000, v=[300, 0], hold=[(F, 2), (_RS.I_ORE, 9)]))
    assert tr[1] == ("grey", 2, "NEED 3 FOOD") and c["hold"] == [(F, 2), (_RS.I_ORE, 9)], tr
    c, tr = play("PARKLA", [2, 1], ctx_new(credits=5000, v=[300, 0], hold=[(F, 10), (_RS.I_ORE, 1), (F, 2)]))
    assert c["credits"] == 5000 and c["outcome"] == "leave", tr
    assert [x for x in c["hold"] if x[1]] == [(F, 9), (_RS.I_ORE, 1)], c["hold"]   # the last first
    rows, _s, _l, chs = page(topic_nodes("PARLEY")[START("PARKLA")], "lo", ctx_new())
    assert chs[1][2] == "  FEED THEM (NEED 3 FOOD)", chs
    c = ctx_new(credits=CR_MAX - 5, hold=[(F, 9)], mask=3)      # give: to CR_MAX, the room
    act(c, "give", [R_CR, 100])
    act(c, "give", [F, 15])
    assert c["credits"] == CR_MAX and [x for x in c["hold"] if x[1]] == [(F, 10), (F, 10)], c
    # (20.13.1, 24.7) THE SWEEP MARK: a choice that ends the talk's mission
    # sweeps its crates before the give, so its room counts them free - a
    # hold full of the mission's crates takes the plate (MG67LAUNCH). The RED
    # ARM: the same room unmarked (the old rule) greys SHIP FULL
    PT = RES["PLATING"][0]
    ops = mark_sweep(parse_ops("room PLATING 1; mstep done; givecr $0; give PLATING 1", "t"), "t")
    assert ops[0] == ("room", [PT, 1 | V_SWEEP]) and ops[3] == ("give", [PT, 1]), ops
    assert mark_sweep(parse_ops("room PLATING 1; mstep 2; give PLATING 1", "t"), "t")[0] == \
        ("room", [PT, 1]), "a step placed sweeps nothing: no mark"
    assert mark_sweep(parse_ops("room FOOD 2 ; mstep fail; give FOOD 2", "t"), "t")[0][1][1] & V_SWEEP
    for src, why in (("room ICE $0; mstep done; give ICE $0", "literal"),
                     ("room PLATING 1; give PLATING 1; mstep done", "before the mstep")):
        try:
            mark_sweep(parse_ops(src, "red"), "red")
            raise AssertionError(src)
        except SystemExit as e:
            assert why in str(e), (src, e)

    class _M:                               # the talk's mission: slot 2
        talk_slot = 2
    full = [(_RS.I_MSN0 + 2, 1)] * 3 + [(_RS.I_MSN0 + 1, 1)]
    c = ctx_new(hold=list(full), mask=15, msn=_M())
    assert not cond(c, "room", [PT, 1]), "THE RED ARM: unmarked, the crates fill the hold"
    assert cond(c, "room", [PT, 1 | V_SWEEP]) and cond(c, "room", [PT, 3 | V_SWEEP])
    assert not cond(c, "room", [PT, 4 | V_SWEEP]), "another slot's crate stays"
    c = ctx_new(hold=list(full), mask=15)   # no mission: nothing swept
    assert not cond(c, "room", [PT, 1 | V_SWEEP])
    # (20.13.1) THINGS: a grant lands as a purchase does - a rack weapon an
    # INSTANCE with its first rack, a part bare - and what does not fit is
    # LEFT (said on the next node); counted and taken unfitted, the instance
    # freed with its cell
    LU, PL, AR = RES["LURCHER"][0], RES["PLANT_MK2"][0], _RS.I_ARMOURY
    assert RESNAME[PL] == "PLANT MK2" and is_thing(LU) and not is_thing(F)
    c = ctx_new(hold=[(F, 9)], mask=7)
    act(c, "give", [LU, 2])
    assert c["hold"][:3] == [(F, 9), (AR, 1), (AR + 1, 1)] and c["left"] == 0, c
    assert c["arm"][:2] == [(_RS.ITEMS[LU]["part"], 0, 0, _RS.first_rack(LU))] * 2, c["arm"]
    assert have(c, LU) == 2 and cond(c, "has", [LU, 2]) and not cond(c, "room", [PL, 1])
    act(c, "give", [PL, 1])
    assert c["left"] == 1 and have(c, PL) == 0, c
    act(c, "take", [LU, 1])
    assert c["hold"][2] == (0, 0) and c["arm"][1] == _RS.ARM_EMPTY and c["arm"][0][0], c
    assert cond(c, "room", [PL, 1]) and not cond(c, "room", [PL, 2])
    c = ctx_new(arm=[(1, 0, 0, 0)] * _RS.ARMOURY_N)         # the armoury full
    assert not cond(c, "room", [LU, 1]) and cond(c, "room", [PL, 8])
    act(c, "give", [LU, 1])
    assert c["left"] == 1 and not [x for x in c["hold"] if x[1]], c
    nd = {0: dict(esc_end=False, choices=[("TAKE IT", [("give", [LU, 1])], 1)]),
          1: dict(esc_end=False, choices=[("BYE", [], END)])}
    c, tr = play(0, [1], ctx_new(arm=[(1, 0, 0, 0)] * _RS.ARMOURY_N), nodes=nd)
    assert tr[-1] == ("left", LEFT) and len(LEFT) <= 20, tr
    c, tr = play(0, [1], ctx_new(), nodes=nd)
    assert tr[-1] == ("node", 1) and have(c, LU) == 1, tr
    # (20.13.1, the owner: "take the bare first") a take spends a BARE unit
    # before any instance, then the least upgraded instance
    c = ctx_new(hold=[(AR, 1), (LU, 1), (AR + 1, 1), (AR + 2, 1)],
                arm=[(_RS.ITEMS[LU]["part"], 0x13, 0, 3), (_RS.ITEMS[LU]["part"], 0x11, 0, 3),
                     (_RS.ITEMS[LU]["part"], 0x12, 0x21, 3)] + [_RS.ARM_EMPTY] * 5)
    act(c, "take", [LU, 2])
    assert [x[0] for x in c["hold"] if x[1]] == [AR, AR + 2] and c["arm"][1] == _RS.ARM_EMPTY, c
    act(c, "take", [LU, 1])                         # (RT3 1800 against RT2 VL1 1000)
    assert [x[0] for x in c["hold"] if x[1]] == [AR], c
    # (20.13.1) INSTALL: `give THING n fit` - a FREE slot first, fitted as
    # OUTFIT fits it (its first rack), never a displacement; then the hold;
    # in flight the hold alone. `room ... fit` counts what that lands
    sh = _RS.ship_fresh(0)
    sh["parts"][_RS.SL_ALT] = _RS.W_EMPTY
    c = ctx_new(ship=sh)
    assert parse_ops("room LURCHER 2 fit; give LURCHER 2 fit", "t") == [
        ("room", [LU, 2 | V_FIT]), ("give", [LU, 2 | V_FIT])]
    assert cond(c, "room", [LU, 2 | V_FIT])
    act(c, "give", [LU, 2 | V_FIT])
    assert c["ship"]["parts"][_RS.SL_ALT] == _RS.ITEMS[LU]["part"] and c["ship"]["ammo"][_RS.SL_ALT] == 3, c
    assert have(c, LU) == 1 and c["left"] == 0 and sh["parts"][_RS.SL_ALT] == _RS.W_EMPTY, c
    full = dict(c["ship"])
    act(c, "give", [LU, 1 | V_FIT])                 # the ALT taken: the hold
    assert c["ship"] == full and have(c, LU) == 2, c
    c = ctx_new(ship=_RS.ship_fresh(0), docked=False)
    c["ship"]["parts"][_RS.SL_ALT] = _RS.W_EMPTY
    act(c, "give", [LU, 1 | V_FIT])                 # in flight: the hold
    assert c["ship"]["parts"][_RS.SL_ALT] == _RS.W_EMPTY and have(c, LU) == 1, c
    import random
    rnd = random.Random(20131)
    things = [i for i in RESNAME if i < R_RUN and is_thing(i) and _RS.ITEMS[i]["flags"] & FIT_THINGS]
    for _ in range(600):                            # room fit == what the give lands
        k = rnd.randrange(len(_RS.CLASSES))
        sh = _RS.ship_fresh(k)
        sh["parts"][:2] = [rnd.choice((0, _RS.W_EMPTY, _RS.W_EMPTY, 14, 16)) for _ in (0, 1)]
        sh["util"] = [rnd.choice((0, _RS.U_EMPTY, _RS.U_EMPTY)) for _ in (0, 1)]
        hold = [(rnd.choice((0, F, LU)), rnd.randrange(1, 3)) for _ in range(rnd.randrange(31, 33))]
        hold = [(i, (n if i == F else 1) if i else 0) for i, n in hold]   # (a thing's stack 1)
        c = ctx_new(cls=k, ship=sh, hold=hold, mask=_RS.CLASSES[k]["mask"], docked=rnd.random() < 0.8)
        it, n = rnd.choice(things), rnd.randrange(1, 9)
        before = (list(sh["parts"][:2]), list(sh["util"]))
        held = [_RS.slot_thing(_view(c), q) is not None for q in range(4)]
        room = sum(cond(c, "room", [it, j | V_FIT]) for j in range(1, 9))
        act(c, "give", [it, n | V_FIT])
        assert n - c["left"] == min(n, room), (k, it, n, room, c["left"])
        for q in (0, 1):                            # never a displacement
            assert not held[q] or before[0][q] == c["ship"]["parts"][q], (before, c["ship"])
            assert not held[2 + q] or before[1][q] == c["ship"]["util"][q], (before, c["ship"])
    # (20.13.2) A SHIP UPGRADE granted: a grade as OUTFIT buys it, free; at
    # its max a no-op, said on the next node; `canup` greys it
    SC = UPGRADES["SHIELD_CAPACITY"]
    c = ctx_new()
    top = _RS.UPS_CAP[_RS.UPS_CAPACITY]             # (12.7.5.3: CAPACITY to grade 5)
    for g in range(1, top + 1):
        assert cond(c, "canup", [SC])
        act(c, "upgrade", [SC])
        assert _RS.slot_ups(_view(c), _RS.SL_SHIELD)[0] == 0x10 | g and not c["maxed"], c["ship"]
    assert not cond(c, "canup", [SC]) and cond(c, "canup", [UPGRADES["PLANT_STORE"]])
    act(c, "upgrade", [SC])
    assert c["maxed"] == 1 and _RS.slot_ups(_view(c), _RS.SL_SHIELD)[0] == 0x10 | top, c
    nd = {0: dict(esc_end=False, choices=[("TUNE IT", [("upgrade", [SC])], 1)]),
          1: dict(esc_end=False, choices=[("BYE", [], END)])}
    c, tr = play(0, [1, 1], ctx_new(), nodes=nd)
    assert tr[2] == ("node", 1) and c["ship"]["upg"][4] == 0x11, tr
    c["ship"]["upg"][4] = 0x10 | top
    c, tr = play(0, [1], c, nodes=nd)
    assert tr[-1] == ("left", MAXED) and len(MAXED) <= 20, tr
    for src, why in (("need SOUP 2", "no resource"), ("need FOOD 0", "an amount"),
                     ("give FOOD 2 fit", "fit installs"), ("give PLATING 1 fit", "fit installs"),
                     ("take LURCHER 1 fit", "fit is give"), ("upgrade SHIELD_POWER", "no ship upgrade"),
                     ("leave; need FOOD 2", "come first"), ("need CRATE 1", "no resource"),
                     ("give LURCHER 9", "1..8"), ("room CR 5", "names an item"),
                     ("give PLANT MK2 1", "operand")):
        try:
            parse_ops(src, "red")
        except SystemExit as e:
            assert why in str(e), (src, e)
        else:
            raise AssertionError("a red arm passed: " + src)
    for arm, why in ((lambda t: t[0]["nodes"][0]["choices"][0]["ops"].append(("take", [F, 2])),
                      "without its has"),
                     (lambda t: t[0]["nodes"][0]["choices"][0].update(
                         label=b"FEED", ops=parse_ops("need FOOD 2; take FOOD 2", "red")),
                      "spends FOOD twice"),
                     (lambda t: t[0]["nodes"][0]["choices"][0].update(
                         label=b"FEED", ops=parse_ops("need FOOD 2; lose FOOD 1", "red")),
                      "spends FOOD twice"),
                     (lambda t: t[0]["nodes"][0]["choices"][0].update(
                         label=b"A LABEL OF TWENTY CELLS"[:20], ops=[("has", [F, 2]), ("take", [F, 2])]),
                      "(NEED"),
                     (lambda t: t[0]["nodes"][0]["choices"][0]["ops"].insert(0, ("note", [1])),
                      "RESERVED"),
                     (lambda t: t[0]["nodes"][0]["choices"][0].update(
                         to="END", ops=[("give", [RES["PLATING"][0], 1])]), "without its room"),
                     (lambda t: t[0]["nodes"][0]["choices"][0].update(
                         to="END", ops=[("room", [F, 2]), ("give", [F, 2]), ("give", [F, 1])]),
                      "more than one item"),
                     (lambda t: t[0]["nodes"][0]["choices"][0].update(
                         to="END", ops=[("room", [LU, 1]), ("give", [LU, 1 | V_FIT])]),
                      "without its room"),
                     (lambda t: t[0]["nodes"][0]["choices"][0].update(
                         to="END", ops=[("upgrade", [SC])]), "without its canup")):
        bt = copy.deepcopy(talks)
        arm(bt)
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                check(bt, quiet=True)
        except SystemExit:
            assert why in out.getvalue(), (why, out.getvalue())
        else:
            raise AssertionError("a red arm passed: " + why)
    # (21.15.3, 21.15.7) INTEL: ANY NEWS? at the first hail's CLEARED - HIDDEN
    # unless the station has news (TF_NEWS, SCR's roll), granting and greeting
    # (so a station tells once a run) - and BUY CHART at a RE-HAIL: the node
    # named is rrgal.intel_pick's, said in the foot, {PLACE} its name; asked
    # till nothing is left the choice greys NOTHING NEW
    import rrgal
    gx = rrgal.galaxy(0x2A17)
    h = gx["home"]
    rh = START("STNORG", "REHAIL")
    cl = START("STNORG", "CLEARED")
    tn = topic_nodes("HAILS")
    NEWS = 1 << TF_NEWS
    labs = [expand(ch[0], ctx_new()) for ch in tn[rh]["choices"]]
    assert "ANY NEWS?" not in labs, "a RE-HAIL asks no news (21.15.7: once a station)"
    kc = labs.index("BUY CHART, 60 CR") + 1      # (2026-12-18: the price in the label)
    assert [expand(ch[0], ctx_new()) for ch in shown_choices(ctx_new(), tn[cl])] == ["DOCK"], \
        "no news: ANY NEWS? hidden"
    assert page(tn[cl], "lo", ctx_new())[3][0][2] == "> DOCK", "no news: the page's first row DOCK"
    kn = 1
    c = ctx_new(gal=gx, gseed=0x2A17, here=h, credits=100, flags=NEWS)
    assert expand(shown_choices(c, tn[cl])[0][0], c) == "ANY NEWS?", "news: ANY NEWS? first"
    want = rrgal.intel_pick(gx, 0x2A17, h, rrgal.intel_where("near 1"), 1, {h}, [0] * 32)
    c, tr = play(cl, [kn], c, nodes=tn)
    nm = gx["nodes"][want]["name"]
    assert tr[-1] == ("left", "CHART: " + nm) and c["intel"][want] == 0x81 and c["pend"], tr
    assert c["greeted"], "the news greets: the station hails no more, so it tells once"
    assert nm[:8] in " ".join(r for r in page(tn[tr[-2][1]], "lo", c)[0]), "{PLACE}"
    n1 = sum(1 for v in gx["nodes"][h]["nb"])
    for _ in range(n1 - 1):
        c, tr = play(cl, [kn], c, nodes=tn)
        assert tr[-1][1].startswith("CHART: "), tr
    c, tr = play(cl, [kn], c, nodes=tn)
    assert tr[1] == ("grey", kn, NOTHING), tr
    c, tr = play(rh, [kc], c, nodes=tn)             # the chart: 60 CR, prices too
    assert c["credits"] == 40 and tr[-1][1].startswith("CHART: ") \
        and sum(1 for b in c["intel"] if b & 2) == 1, tr
    c, tr = play(rh, [kc], c, nodes=tn)
    assert tr[1] == ("grey", kc, REASON["ifcr"]), tr
    # (21.15.7) THE ROLL: about one station in three, per station and run
    ss = [rrgal.mix(0x1234 + k, k * 7) for k in range(400)]
    got = sum(station_news(x, p) for x in ss for p in range(16))
    assert 0.27 < got / 6400.0 < 0.39, got
    c = ctx_new(gal=gx, gseed=0x2A17, here=h)
    act(c, "learn", [1, rrgal.intel_where("here")])     # here: nothing to learn
    assert c["said"] == NOTHING and not any(c["intel"]), c["said"]
    act(c, "learn", [2, rrgal.intel_where("goal")])     # PRICES alone: said PRICES
    assert c["said"] == "PRICES: " + gx["nodes"][gx["regulus"]]["name"], c["said"]
    for src, why in (("learn stats near 8", "1..7"), ("learn charts near 1", "kind it does"),
                     ("canlearn stats nearby 1", "place it does"), ("learn stats", "KINDS and a place"),
                     ("learn stats faction BORG", "faction takes")):
        try:
            parse_ops(src, "red")
        except SystemExit as e:
            assert why in str(e), (src, e)
        else:
            raise AssertionError("a red arm passed: " + src)
    for arm, why in ((lambda t: t[0]["nodes"][0]["choices"][-1]["ops"].insert(0, ("ifnews", [])),
                      "ifnews is a node's FIRST choice"),
                     (lambda t: t[0]["nodes"][0]["choices"][0]["ops"].append(("set", [TF_NEWS])),
                      "is TF_NEWS"),
                     (lambda t: t[0]["nodes"][0]["choices"][0].update(
                          to="END", ops=[("learn", [1, 0x21])]), "learn ends the talk"),
                     (lambda t: t[0]["nodes"][0]["choices"][0]["ops"].append(("site", [8, 0x22])),
                      "site without its cansite"),
                     (lambda t: t[0]["nodes"][0]["choices"][0].update(
                         to="END", ops=[("cansite", [8, 0x22]), ("site", [0x88, 0x22])]),
                      "site ends the talk"),
                     (lambda t: t[0]["nodes"][0]["choices"][0]["ops"].append(("learn", [1, 5 << 5])),
                      "place is RESERVED")):
        bt = copy.deepcopy(talks)
        arm(bt)
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                check(bt, quiet=True)
        except SystemExit:
            assert why in out.getvalue(), (why, out.getvalue())
        else:
            raise AssertionError("a red arm passed: " + why)
    # (22.14) SITES: the chart's site, a DISCUSSION site's FUEL DUMP made
    # known and said, no room greys NO ROOM THERE, `site` parsed
    import rrsite
    gs = 0x2A17
    gx, blk, _ = rrgal.new_run(gs)
    run = bytearray(rrgal.run_at(rrgal.RUN_KEPT))
    run[:len(blk)] = blk
    h = gx["home"]
    c = ctx_new(gal=gx, gseed=gs, here=h, run=run, credits=1000)
    for _ in range(12):
        act(c, "learn", [rrgal.intel_kinds("sites"), rrgal.intel_where("near 2")])
        if c["said"] == NOTHING:
            break
        assert ": " in c["said"] and not c["said"].startswith("CHART"), c["said"]
    assert c["said"] == NOTHING and not any(
        rrsite.hidden(run, n) for n in range(len(gx["nodes"]))
        if 1 <= rrgal.hops(gx, h).get(n, 99) <= 2), "sites near 2: every one learned"
    con = START("SITECON")
    tn = topic_nodes("STORY")
    c = ctx_new(gal=gx, gseed=gs, here=h, run=run)
    c, tr = play(con, [1], c, nodes=tn)
    rt = rrsite.rt_records(run)
    assert rt and rt[-1]["kind"] == rrsite.K_FUEL and rt[-1]["state"] == rrsite.ST_KNOWN, rt
    nm = gx["nodes"][rt[-1]["node"]]["name"]
    assert tr[-1] == ("left", nm[:8] + ": FUEL DUMP"), tr
    while len(rrsite.rt_records(run)) < rrsite.RT_N:
        c, tr = play(con, [1], c, nodes=tn)
        if tr[1][0] == "grey":
            break
    c, tr = play(con, [1], c, nodes=tn)
    assert tr[1] == ("grey", 1, "NO ROOM THERE"), tr
    assert parse_ops("cansite RICH_ROCK faction GORSE; site RICH_ROCK faction GORSE known", "x") == \
        [("cansite", [11, 0x42]), ("site", [0x8B, 0x42])]
    for src, why in (("site FUELDUMP near 1", "no site kind"), ("site FUEL_CACHE", "KIND and a place")):
        try:
            parse_ops(src, "red")
        except SystemExit as e:
            assert why in str(e), (src, e)
        else:
            raise AssertionError("a red arm passed: " + src)
    negatives_selfcheck(talks)
    lasting_selfcheck(talks)
    faction_talks(talks)
    side_tables(talks)
    contra_selfcheck(talks)
    default_selfcheck(talks)
    check(load(drafts=True), quiet=True, drafts=True)   # the drafts: graphs and pages
    print("rrtalk selfcheck: %d talks, %d nodes; the wrap, the reader, thirty red arms and the roll's six, the "
          "player's refusal, the requirement, the things granted, taken bare first and installed, "
          "the ship's upgrades, the intel (21.15.3), the sites (22.14) and the factions' tables" % (len(talks), sum(len(v) for v in nodes.values())))


def default_selfcheck(talks):
    """(20.8.2, 20.8.3) THE DEFAULT and THE SPEAKER, red arms: PARSCW's
    DEMAND as shipped (the cursor on NO DEAL) passes and a bare Enter pays
    nothing; its `default` dropped - PAY first, the cursor on it - --check
    refuses it and Enter pays; the count byte's default bits dropped read
    back as the first; BUSY's {NAME} written as KRAG refused, and a
    parley's opening without its {NAME} refused; pirate_talk opens the
    demand holding, BUSY not, a pilot past the table the pirates'"""
    import copy
    t = next(x for x in talks if x["name"] == "PARSCW")
    nd = t["nodes"][0]
    assert nd["name"] == "DEMAND" and shown(nd["choices"][nd["dflt"]]["label"]) == "NO DEAL", nd["dflt"]
    assert default_bad(t, nd) == [] and speaker_bad(t, t["nodes"][1]) == []
    ids = number(talks)
    rn = read_node(node_bytes(t, nd, ids), 0)
    assert rn["dflt"] == 2 and len(rn["choices"]) == 3, rn["dflt"]
    c, tr = play(START("PARSCW"), ["enter", "enter"], ctx_new(credits=5000, v=[300, 0], force=[1]),
                 topic="PARLEY")
    assert c["credits"] == 5000 and c["outcome"] == "fight", (c["credits"], tr)
    red = copy.deepcopy(t)
    red["nodes"][0]["dflt"] = 0                 # the `default` line dropped
    assert default_bad(red, red["nodes"][0]), "red arm: PAY as the default passed"
    b = bytearray(node_bytes(red, red["nodes"][0], ids))
    nodes = {START("PARSCW"): read_node(bytes(b), 0)}
    c, tr = play(START("PARSCW"), ["enter"], ctx_new(credits=5000, v=[300, 0]), nodes=nodes,
                 topic="PARLEY")
    assert c["credits"] == 4700, "red arm: Enter on a PAY default did not pay (%r)" % (tr,)
    b = bytearray(node_bytes(t, nd, ids))       # the count byte's bits lost
    k = b.index(bytes([3 | 2 << D_SHIFT]))
    b[k] = 3
    assert read_node(bytes(b), 0)["dflt"] == 0, "red arm: the default bits are not read"
    red = copy.deepcopy(t)
    bz = red["nodes"][1]
    assert bz["name"] == "BUSY"
    bz["paras"] = [p.replace(bytes([T_NAME]), b"KRAG") for p in bz["paras"]]
    assert speaker_bad(red, bz), "red arm: a pilot's words naming KRAG passed"
    red["nodes"][0]["paras"] = [p.replace(bytes([T_NAME]), b"YOU") for p in red["nodes"][0]["paras"]]
    assert any("does not name" in x for x in speaker_bad(red, red["nodes"][0])), \
        "red arm: a parley's opening without {NAME} passed"
    spork = rrfac.pilot_id("SPORK")
    fed = next(x for x in talks if x["name"] == "PARFED")
    assert pirate_talk(spork, True, talks) == (ids[("PARFED", fed["nodes"][0]["name"])], spork)
    assert pirate_talk(spork, False, talks) == (ids[("PARFED", "BUSY")], spork)
    assert pirate_talk(250, True, talks)[0] == ids[("PARSCW", "DEMAND")]
    assert pirate_talk(250, False, talks)[0] != ids[("PARSCW", "DEMAND")], "red arm: BUSY is the demand"


def contra_selfcheck(talks):
    """(28.11.7) the contraband ops played against rrship: `scan` equals
    scan_apply (the hidden cell spared, the standing floored), `backroom`
    equals backroom_sale (the lot, the cap of the owner's ruling, the
    record, RRFS_LOW), iflot's greys; and --check's arms"""
    RS = _RS
    G, B, ORE = RS.I_GIGGLEGAS, RS.I_BOOTLEG, RS.TRADE_GOODS[0]
    for cls in range(RS.CLASS_N):
        hc = RS.hidden_cell(cls)
        for pr in (0, RS.U_PRIESTHOLE):
            ship = RS.ship_fresh(cls)
            ship["util"] = [pr, 0]
            h = [(0, 0)] * RS.CELLS
            h[0], h[1], h[hc] = (G, 4), (ORE, 3), (B, 2)
            for law in range(4):
                c = ctx_new(cls=cls, ship=ship, hold=list(h), spk=1, sfac=RS.F_FED, law=law)
                want = RS.scan_apply(list(h), cls, ship["util"], RS.F_FED, law, 0)
                scan(c, 7)
                assert (_cells(c), c["v"]) == (want[0], [want[1], want[2]]), (cls, pr, law)
                assert (c["goto"] == 7) == bool(want[2]) and c["said"] == want[4]
    # the back room: every outcome met, the cap held, the record moved
    seen, ship = set(), RS.ship_fresh(0)
    for jumps in range(200):
        c = ctx_new(ship=ship, hold=[(G, 5)], spk=3, sfac=RS.F_FED, law=2, here=9, sid=2,
                    jumps=jumps, gseed=0x1234, level=110, trade=RS.trade_new())
        assert lot_why(c, 1) is None and lot_why(c, 5) is None and lot_why(c, 6) == LOT_GREYS[0]
        r = RS.backroom_sale(0x1234, 9, 2, jumps, 0, 3, G, 2, 110, False)
        backroom(c, [3, 50, 51])
        seen.add(r["out"])
        assert _cells(c)[0] == (G, 2) and c["v"][1] == 3
        if r["out"] == "sting":
            assert c["low"] and c["goto"] == 50 and c["v"][0] == r["fine"] and c["credits"] == 0
        else:
            assert c["credits"] == r["cr"] == c["v"][0] and c.get("goto") == (51 if r["out"] == "flush" else None)
            assert RS.trade_get(c["trade"], 9, 2, G, jumps) == 3
    assert seen == {"sting", "flush", "deal"}, seen
    c = ctx_new(ship=ship, hold=[(G, 5), (G, 5)], spk=3, sfac=RS.F_FED, law=0, here=9, sid=2,
                jumps=0, gseed=1, trade=RS.trade_put(RS.trade_new(), 9, 2, G, RS.BACKROOM["br_cap"] - 2, 0)[0])
    assert lot_why(c, 2) is None and lot_why(c, 3) == LOT_GREYS[1], "the cap of the owner's ruling"
    backroom(c, [0, 50, 51])                 # (the lot: what the room still takes)
    assert c["v"][1] == 2, c["v"]
    for src, why in (("iflaw 4", "0..3"), ("iflot 6", "1..5"), ("backroom 1 STING FLUSH", "without its iflot")):
        t = load(lines=["topic SIDE", "talk BACKFED", "node A", "text {0}",
                        "choice X : %s -> END" % src, "choice Y -> END",
                        "node STING", "text {0}", "choice Z -> END", "node FLUSH", "text F",
                        "choice Z -> END"], path="red")
        t[0]["nodes"] = [t[0]["nodes"][0]] + t[0]["nodes"][1:]
        bad = contra_bad(t[0], t[0]["nodes"][0]["choices"][0], t[0]["nodes"][0],
                         {nd["name"]: nd for nd in t[0]["nodes"]})
        assert any(why in x for x in bad), (src, bad)


def negatives_selfcheck(talks):
    """(20.15) the NEGATIVES' laws, and their red arms"""
    global JF_FLOOR
    import copy
    import io
    import contextlib
    F, CR8 = _RS.I_FOOD, _RS.I_CRATE
    c = ctx_new(hold=[(F, 5), (CR8, 1), (_RS.I_MSN0 + 2, 1)])
    lose(c, F, 3)
    assert c["said"] is None and have(c, F) == 2, c
    lose(c, F, 9)                                   # as much as there is
    assert c["said"] is None and have(c, F) == 0, c
    lose(c, F, 1)
    assert c["said"] == NOLOSS, c
    for r in (CR8, _RS.I_MSN0 + 2, _RS.I_EFFECTS):  # MISSION GOODS NEVER
        lose(c, r, 1)
        assert c["said"] == NOLOSS and [x for x in c["hold"] if x[1]] == [
            (CR8, 1), (_RS.I_MSN0 + 2, 1)], (r, c)
    c = ctx_new(jfuel=3, sfuel=9)
    lose(c, R_JFUEL, 9)                             # 3 units: 2 go, one stays
    assert c["jfuel"] == 1 and c["said"] is None, c
    lose(c, R_JFUEL, 1)
    assert c["jfuel"] == 1 and c["said"] == NOLOSS, c
    lose(c, R_SFUEL, 50)
    assert c["sfuel"] == SF_FLOOR and c["said"] is None, c
    c = ctx_new(docked=False, hurt=[90, 0])         # in flight: the link, saturating
    act(c, "hurt", [30])
    act(c, "drain", [100])
    assert c["hurt"] == [HURT_MAX, 100] and c["said"] == "HULL -30%" and c["ship"]["hull"] == 150, c
    c = ctx_new(hull_max=200)                       # docked: the record, the floor
    c["ship"]["hull"] = 5
    act(c, "hurt", [30])
    assert c["ship"]["hull"] == 1 and c["refit"] and c["hurt"] == [0, 0], c
    act(c, "drain", [50])
    assert c["ship"]["hull"] == 1 and c["hurt"] == [0, 0], c
    assert spk_faction(ctx_new(spk=1, sfac=4)) == 4 and spk_faction(ctx_new(spk=0x81, sfac=4)) == 4
    assert spk_faction(ctx_new(spk=2, sid=11)) == rrfac.PILOT_FAC[11] and spk_faction(ctx_new(spk=0)) == 0
    assert spk_faction(ctx_new(spk=2, sid=99)) == rrfac.PILOT_FAC[0]
    assert all(len(w) + 5 <= 20 for w in (SAID_HULL, SAID_JF, SAID_SF, SAID_REP)) and len(NOLOSS) <= 20
    assert max(len(it["name"]) for it in _RS.ITEMS if it) <= 10   # NAME -999: 15 cells
    # RED ARM: the jump tank's floor gone strands the run (no unit left)
    JF_FLOOR, keep = 0, JF_FLOOR
    try:
        c = ctx_new(jfuel=2)
        lose(c, R_JFUEL, 5)
        assert c["jfuel"] < JF_LANE, "a red arm passed: lose JFUEL with no floor"
    finally:
        JF_FLOOR = keep
    for src, why in (("take SFUEL 2", "lose's alone"), ("ifrep SPK 1", "rep's alone"),
                     ("lose SOUP 1", "no resource")):
        try:
            parse_ops(src, "red")
        except SystemExit as e:
            assert why in str(e), (src, e)
        else:
            raise AssertionError("a red arm passed: " + src)
    one = lambda t, ops, to="END": t[0]["nodes"][0]["choices"][0].update(ops=ops, to=to)  # noqa: E731
    nd0 = talks[0]["nodes"][0]["name"]
    for arm, why in ((lambda t: one(t, [("hurt", [10]), ("dock", [])]), "before a dock"),
                     (lambda t: one(t, [("hurt", [40])], nd0), "1..30"),
                     (lambda t: one(t, [("drain", [100]), ("leave", [])]), "no fight after"),
                     (lambda t: one(t, [("fight", []), ("drain", [100])]), "no fight after"),
                     (lambda t: one(t, [("lose", [R_MCARGO, 1])]), "never lost"),
                     (lambda t: one(t, [("lose", [_RS.I_CRATE, 1])]), "never lost"),
                     (lambda t: one(t, [("lose", [RES["LURCHER"][0], 2])]), "a thing 1"),
                     (lambda t: one(t, [("rep", [F_SPK, 0xFD])]), "-2 at least"),
                     (lambda t: (one(t, [("rep", [F_SPK, 0xFF])]),
                                 t[0]["nodes"][0].update(who="none")), "nobody speaks")):
        bt = copy.deepcopy(talks)
        arm(bt)
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                check(bt, quiet=True)
        except SystemExit:
            assert why in out.getvalue(), (why, out.getvalue())
        else:
            raise AssertionError("a red arm passed: " + why)


def lasting_selfcheck(talks):
    """(20.16) THE LASTING COSTS' laws, and their red arms"""
    global PINCH_MAX
    import copy
    import io
    import contextlib
    # TRACK: docked the flag alone; in flight the odds' bit 7 and LOST
    c = ctx_new()
    track(c)
    assert c["tx"] == TX_TRACK and c["odds"] == 0 and not c["lost"] and c["said"] == TRACKED, c
    c = ctx_new(docked=False, odds=20)
    track(c)
    assert c["odds"] == 0x94 and c["lost"], c
    # JAM: the class's stock slot (the CUTTER flies GLEANER: not jammable)
    sh = _RS.ship_fresh(_RS.CLASS_NAMES.index("CORSAIR"))
    sh["util"] = [_RS.U_MASTHEAD, _RS.U_GLEANER]
    c = ctx_new(ship=sh, cls=sh["cls"], docked=False, putil=0x53)
    jam(c, J_ANY)
    assert c["tx"] == TX_JAM0 and c["putil"] == 0x50 and c["lost"] and c["pstat"] \
        and c["said"] == "MASTHEAD" + OFFLINE, c
    assert not cond(c, "fitted", [_RS.U_MASTHEAD]), "a jammed slot is not fitted"
    assert _RS.ship_clean(dict(sh, jam=1))[2] == [_RS.U_EMPTY, _RS.U_GLEANER]
    jam(c, J_ANY)                                   # GLEANER: never
    assert c["tx"] == TX_JAM0 and c["said"] == NOLOSS, c
    c = ctx_new(ship=dict(sh, util=[_RS.U_GLEANER, _RS.U_TUSK]), docked=True)
    jam(c, _RS.U_MANTLE)                            # not flown: nothing
    assert c["said"] == NOLOSS and not c["tx"], c
    jam(c, _RS.U_TUSK)
    assert c["tx"] == TX_JAM0 << 1 and c["refit"] and c["said"] == "TUSK" + OFFLINE, c
    dock_settle(c)                                  # A FRESH DOCK: back
    assert not c["tx"] & TX_JAM and c["note"] is None, c
    # DEBT: the speaker's faction, collected once at its dock, short forgiven at -1
    stand = []

    class M(object):
        def act(self, c, name, vals):
            stand.append((name, vals))
    c = ctx_new(spk=1, sfac=3, credits=50, msn=M())
    debt(c, 40)
    debt(c, 30)
    assert c["debt"] == 70 and c["tx"] == 3 << TX_CREDSH and c["said"] == "DEBT 30 CR", c
    c["sfac"] = 2
    dock_settle(c)                                  # another faction's: kept
    assert c["debt"] == 70 and c["credits"] == 50 and c["note"] is None, c
    c["sfac"] = 3
    dock_settle(c)
    assert c["credits"] == 0 and c["debt"] == 0 and not c["tx"] and c["note"] == DEBT_LEFT \
        and stand == [("rep", [3, 0xFF])], (c, stand)
    dock_settle(c)                                  # ONCE
    assert c["note"] is None and len(stand) == 1, c
    c = ctx_new(spk=0x82, sid=5, credits=500)
    debt(c, 120)
    f = spk_faction(c)
    c["sfac"] = f
    dock_settle(c)
    assert c["credits"] == 380 and c["note"] == DEBT_PAID % 120, c
    c = ctx_new(spk=0)                              # nobody: nothing
    debt(c, 10)
    assert c["debt"] == 0 and c["said"] is None, c
    c = ctx_new(spk=1, sfac=1, debt=DEBT_MAX - 5)
    debt(c, 99)
    assert c["debt"] == DEBT_MAX, c
    # PINCH: the most valuable thing, never a crate; an instance's entry freed
    c = ctx_new(hold=[(_RS.I_FOOD, 9), (_RS.I_CRATE, 1), (RES["LURCHER"][0], 1),
                      (_RS.I_MSN0, 1)] + [(0, 0)] * 4)
    pinch(c)
    assert c["said"] == "LURCHER" + STOLEN and have(c, RES["LURCHER"][0]) == 0, c
    pinch(c)
    assert c["said"] == NOLOSS and have(c, _RS.I_CRATE) == 1, c
    # UNRACK: half the first reserve at most; the rack never
    c = ctx_new()
    c["ship"]["rsv"] = [0, 9]
    c["ship"]["ammo"] = [3, 4]
    unrack(c, 12)
    assert c["ship"]["rsv"] == [0, 5] and c["said"] == "ROUNDS -4" and c["ship"]["ammo"] == [3, 4], c
    c["ship"]["rsv"] = [1, 9]
    unrack(c, 12)
    assert c["ship"]["rsv"] == [1, 9] and c["said"] == NOLOSS, c
    for src, why in (("jam GLEANER", "jammable"), ("jam SOUP", "jammable")):
        try:
            parse_ops(src, "red")
        except SystemExit as e:
            assert why in str(e), (src, e)
        else:
            raise AssertionError("a red arm passed: " + src)
    assert parse_ops("jam ANY", "ok") == [("jam", [J_ANY])]
    one = lambda t, ops, to="END": t[0]["nodes"][0]["choices"][0].update(ops=ops, to=to)  # noqa: E731
    for arm, why in ((lambda t: (one(t, [("debt", [5])]), t[0]["nodes"][0].update(who="none")),
                      "nobody speaks"),
                     (lambda t: one(t, [("debt", [0])]), "debt 0"),
                     (lambda t: one(t, [("unrack", [0])]), "unrack 0")):
        bt = copy.deepcopy(talks)
        arm(bt)
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                check(bt, quiet=True)
        except SystemExit:
            assert why in out.getvalue(), (why, out.getvalue())
        else:
            raise AssertionError("a red arm passed: " + why)
    # PINCH IS RARE (20.16.4): a third talk refused - and the RED ARM, the cap
    # raised, lets it by (so it is the cap that refuses)
    bt = copy.deepcopy(talks[:3])
    for t in bt:
        one([t], [("pinch", [])])
    assert len(pinch_talks(bt)) == 3 and pinch_bad(pinch_talks(bt[:2])) is None
    assert "3 talks" in pinch_bad(pinch_talks(bt)), "a third pinch talk passed"
    keep = PINCH_MAX
    try:
        PINCH_MAX = 3
        assert pinch_bad(pinch_talks(bt), PINCH_MAX) is None, "the red arm refused"
    finally:
        PINCH_MAX = keep


def START(name, node=None):
    """a talk's first node's number (in its topic), or a named node's"""
    talks = load()
    ids = number(talks)
    t = [x for x in talks if x["name"] == name][0]
    return ids[(name, node or t["nodes"][0]["name"])]


def TOPIC(name):
    """a talk's topic's name"""
    return [x for x in load() if x["name"] == name][0].get("topic", "STORY")


def faction_talks(talks=None):
    """(REGULUS-SPEC 21.3) by faction id (rrfac): the station talk's FIRST
    HAIL node (topic HAILS) and its parley talk's first node (topic
    PARLEY: two topics, as one outgrew the window's 8704 bytes); the
    station talk's HAIL variants are its first rrfac.HAILS nodes, in order,
    and its RE-HAIL the next (HAIL1 + rrfac.HAILS)"""
    talks = talks if talks is not None else load()
    ids = number(talks)
    by = {t["name"]: t for t in talks}
    stn, par = rrfac.talk_tables()
    out = []
    for f in range(rrfac.F_N):
        st, pt = by[stn[f]], by[par[f]]
        assert (st["topic"], pt["topic"]) == ("HAILS", "PARLEY"), (stn[f], par[f])
        hails = [nd["name"] for nd in st["nodes"][:rrfac.HAILS + 1]]
        assert hails == ["HAIL%d" % (k + 1) for k in range(rrfac.HAILS)] + ["REHAIL"], (stn[f], hails)
        assert sorted(st["starts"]) == sorted(hails[1:]), (stn[f], st["starts"])
        out.append((ids[(st["name"], "HAIL1")], ids[(pt["name"], pt["nodes"][0]["name"])]))
        # (20.8.3) the parley's BUSY: its SECOND node, an entry - SCR's
        # nv_tkpir opens the first + 1 when the interceptor is not holding
        assert len(pt["nodes"]) > 1 and pt["nodes"][1]["name"] == "BUSY" \
            and "BUSY" in pt["starts"], (par[f], "BUSY is not the second node, a start")
    return out


def pirate_talk(epilot, hold, talks=None):
    """(20.8, 20.8.3; NORMATIVE, SCR's nv_tkpir) C on an interceptor's hail
    in a run: its pilot `epilot` (FS_epilot; past the table: 0) -> (the
    PARLEY node opened, the speaker id): its pilot's faction's parley
    (rrfac.PILOT_FAC; NOBODY's the pirates'), its first node while it HOLDS
    (`hold`, AI_HOLD: the demand), else the next - BUSY, the fight already
    on - its pilot speaking either way"""
    ft = faction_talks(talks)
    f = rrfac.PILOT_FAC[epilot] if epilot < rrfac.P_N + 1 else 0
    return ft[f][1] + (0 if hold else 1), epilot


def speaker_bad(t, nd):
    """(20.8.3, the owner 2026-12-16: "hailed by Spork ... the bribe text is
    Krag of the scallywags") a node its PILOT speaks: no enemy pilot named
    in its words (a pilot's name is {NAME}, the one speaking); a PARLEY
    talk's entries (its first node, its `start`s) name the speaker"""
    if nd["who"] != "pilot":
        return []
    out = []
    words = b" ".join(p for p in nd["paras"] if p) + b" " + (nd["title"] or b"")
    for i in rrfac.ENEMY:
        nm = rrfac.PILOTS[i]["name"].encode()
        if re.search(rb"(?<![A-Z0-9-])" + re.escape(nm) + rb"(?![A-Z0-9-])", words):
            out.append("a pilot's words name %s: write {NAME} (the one speaking)" % nm.decode())
    entry = nd is t["nodes"][0] or nd["name"] in t.get("starts", ())
    if t["name"] in rrfac.talk_tables()[1] and entry and bytes([T_NAME]) not in words:
        out.append("a parley's entry does not name its speaker ({NAME})")
    return out


BACK_NODES = ("ASK", "TOLD", "GREET1", "GREET2", "GREET3", "OFFER", "DEAL", "FLUSH", "STING", "NOBUY")
BACK_GREET = 2          # GREET1's place past ASK (GREETk: ASK + BACK_GREET + k - 1)
BACK_FAC = {1: "BACKMER", 2: "BACKGOR", 4: "BACKFED", 5: "BACKORG", 6: "BACKKLA"}  # rrfac ids


def side_tables(talks=None):
    """(28.11.12, 28.12.6) -> ([a faction's back room's ASK node, 0FFh
    none] by rrfac id, [CAMP's GREET1, COLONY's GREET1]) - the node order
    the guest counts on asserted"""
    talks = talks if talks is not None else load()
    ids = number(talks)
    by = {t["name"]: t for t in talks}
    fb = []
    for f in range(rrfac.F_N):
        nm = BACK_FAC.get(f)
        if nm is None:
            fb.append(END)
            continue
        assert tuple(nd["name"] for nd in by[nm]["nodes"]) == BACK_NODES, nm
        assert by[nm]["topic"] == "SIDE"
        fb.append(ids[(nm, "ASK")])
    st = []
    for nm in ("CAMP", "COLONY"):
        assert [nd["name"] for nd in by[nm]["nodes"]] == ["GREET1", "GREET2", "GREET3"], nm
        st.append(ids[(nm, "GREET1")])
    return fb, st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--show", metavar="NAME")
    ap.add_argument("--play", nargs="+", metavar="ARG")
    a = ap.parse_args()
    if a.check:
        check()
        check(load(drafts=True), drafts=True)
        import rrenc                    # (20.16.4) `pinch` across the corpus
        rrenc.corpus_pinch()
    if a.selfcheck:
        selfcheck()
    if a.show:
        talks = load()
        ids = number(talks)
        t = [x for x in talks if x["name"] == a.show][0]
        nodes = topic_nodes(t["topic"])
        for nd in t["nodes"]:
            r = nodes[ids[(t["name"], nd["name"])]]
            for form in FORMS:
                rows, side, _, chs = page(r, form, ctx_new(v=[300, 0], svc_not=8))
                print("== %s.%s (%d) %s, box %s" % (t["name"], nd["name"], ids[(t["name"], nd["name"])],
                                                    form, side))
                for row in rows:
                    print("   |%s|" % row.ljust(FORMS[form]["cells"]))
    if a.play:
        keys = [k if k == "esc" else int(k) for k in a.play[1:] if not k.startswith("roll=")]
        force = [int(k[5:]) for k in a.play[1:] if k.startswith("roll=")]   # (20.14)
        c, tr = play(a.play[0], keys, ctx_new(credits=1000, v=[300, 0], hold=[(1, 2)],
                                              force=force or None))
        for x in tr:
            print(x)
        print({k: c[k] for k in ("credits", "hold", "flags", "greeted", "outcome")})


if __name__ == "__main__":
    main()
