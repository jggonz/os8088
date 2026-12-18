# Regulus Run: base text - a prototype and a decision (2026-12-09)

This is a dated MEASUREMENT of one tree and a recommendation for the owner. It
goes stale by design. docs/REGULUS-SPEC.md 23 is the authority on encounters,
and 23.14.6 is the earlier BASE finding that this report revisits. Every name,
syntax and number invented here is **PROPOSED**. Reproduce the figures with:

    python3 tools/rrproto_basetext.py              # every figure below
    python3 tools/rrproto_basetext.py --show XSCWTIP [--natural]
    python3 tools/rrproto_basetext.py --source XGORSAFE

**What was asked.** The owner, verbatim: *"Base text: The disk is what it is
trying to save, yes, to allow for more variety in outcomes; as long as its not
growing ram use much. And of course, it depends on how much we use it; we
can't overspam it. But if we don't build it upfront, then its usefulness gets
less and less as the text won't use it. So we need to decide; prototype some
'reusable' text please."* On the mix: *"My 2.5 [pages per encounter] was an
estimate, not a target; many encounters can be 1 page, or even only part of a
page. But then, missions need at least 2 'encounters' - the giver and the
thing you do - and most of them will need 3-4 encounters, some of which might
be 2-3 pages each."*

**What was not done.** There is no guest code and no emulator run. Times are
DERIVED from 19.11.5's measured LZB rate (127-152 cycles a byte, 140 used
here) and an ESTIMATED 25 cycles for each word an 8088 `rep movsw` moves.
Guest code sizes are ESTIMATED from a sketch, which is given below.

## The bottom line

- **Build ONE mechanism up front: a PRESET DICTIONARY (mechanism A).** A
  4,096-byte BASE stands in front of every chunk as it is unpacked, and the
  chunk's LZB stream copies out of it.
  - It saves **21-26%** of every encounter's packed bytes. Measured held out,
    on six encounters written after the base was fixed, it saves 25-29%.
  - Authors change nothing.
  - It costs **no resident RAM**. The base sits in THE RUN'S RAM, the
    composer's home, which is lent for the run and is not a launch-claim byte.
  - MODELS does not move, and TLK gets no new code.
  - The spine grows by about **50 bytes**, and NAV by about **30**, inside
    M2's 334 idle bytes.
  - Each talk opens about **16 ms** later.
- **The LIBRARY rides on it as an authoring aid**: stock lines, stock choices,
  and shared sub-talks with parameters. The build EXPANDS these, so each use
  is a copy in its chunk (mechanism c1, no guest code). The library's own
  expanded bytes are the base's nearest 3.2 KB, so a copy costs a few bytes
  of LZB match. Without the base, the same library costs bytes (+2.5%).
- **Phrase tokens (B) and run-time shared nodes (C2) are not worth building.**
  - B saves 1.9% and needs a resident table and a token path in TLK's typing.
  - C2 saves 8.9% alone. On top of A it saves 0.4%, and it needs TLK code and
    a resident base topic.
- **At the owner's mix an encounter is small**: **271 bytes packed on the
  disk** (229 for a lone encounter, 353 for a mission encounter), or **200
  with the base and the library**. The disk holds about 260 encounters
  without the base, or about 340 with it, on today's 69 free clusters.
  After the expected 35-43 KB frees it holds 393-423 without the base, or
  523-564 with it.
- **The disk is the only constraint that binds.** THE RUN'S RAM (49,888
  bytes) holds about 170 of these encounters without the base, and about 210
  with it. So 150 encounters would all be in memory at once, and a run would
  never repeat for want of room.

## The corpus

The corpus lives in `docs/plans/completed/regulus-base-text/`. It is in rrtalk's source
format and the drafts rules, so it may use `mission` and `mstep`. It is held
to `rrtalk.check`: every page fits 16 rows narrow and 26 on Hercules, and no
label is over 23 cells.

| file | what |
|---|---|
| `corpus/lone.txt` | 22 LONE encounters, written first with no reuse in mind. Three or four in each faction's voice (MERIDIAN, GORSE CO, SCALLYWAGS, FEEDERATION, THE ORG, THE KLANG), plus three with nobody speaking: a probe, a flare and a lifepod. Most are one page plus a short after-page. One is a single part-page |
| `corpus/missions.txt` | 3 MISSIONS with 11 encounters between them. **M1** (MERIDIAN, THE LATE PARCEL) has a giver of 5 pages, a pickup event, a SCALLYWAGS intercept and a turn-in. **M2** (FEEDERATION, FORM 77) has a giver, a beacon event and a turn-in. **M3** (KLANG, THE LOST SONG) has a giver of 5 pages, a find, an ORG intercept and the feast |
| `corpus/heldout.txt` | 6 more LONE encounters, written AFTER the library and the base were fixed. No base was chosen from these words |
| `reuse/*.txt` | the same encounters, rewritten to the library by an author following the rule |
| `library.txt` | the library, first contents |

The corpus has **33 encounters and 82 nodes (2.5 pages an encounter)**, which
is 13,169 bytes of node entries. In packing terms that is 7 sets: the lone
encounters six to a set in file order, and each mission a set of its own,
because a mission's encounters load together. Each set fits in one chunk of
1.4-2.6 KB.

## The three mechanisms

### A. A PRESET DICTIONARY

**How it works.** LZB's matches may copy from any byte already in the output,
up to 65,535 back. When a BASE of B bytes sits in the output buffer in front
of the chunk, the encoder (`os88lz.lzb_compress(prefix=)`, already in the
tree) finds matches in it. **The 8086 decoder needs no change.** `rr_unlzb`
copies a match from `ES:DI - offset` and checks nothing against the start, so
the base only has to be there. Every prefixed chunk in the prototype
round-trips through `lzb_decompress(prefix=)`.

**What fills the base.** Four ways of choosing its bytes were measured, each
at 1, 2, 4 and 4.5 KB:
- **voices**: the shipped words - all six factions' hails and parleys, the
  sites, the story, and the shipped encounter sets (17,292 bytes). The bytes
  are chosen by COVER (zstd's method, simplified): the 6-byte strings that the
  most talks share, taken in 32-byte pieces, with the best placed nearest the
  chunk.
- **corpus-loo**: the same COVER over the shipped words plus the OTHER sets
  of the corpus, LEAVING OUT the set being packed. This is a set meeting a
  base that was made before it was written.
- **library**: the library's own expanded bytes (3,218) nearest the chunk,
  with COVER over the shipped words filling the rest.
- **library+loo**: the library first, then corpus-loo's fill.

**Measured** (disk bytes are the set's bytes in `REGULUS.ENC` plus its
directory row; 23.6.1's head, records and chunk table are included):

| | disk | per encounter | vs today |
|---|---|---|---|
| N0: today, natural words, no base | 8,929 | 271 | - |
| A voices 1 KB / 2 KB / 4 KB | 7,776 / 7,482 / 7,163 | 236 / 227 / 217 | -12.9 / -16.2 / -19.8% |
| A corpus-loo 1 / 2 / 4 / 4.5 KB | 7,748 / 7,341 / 7,063 / 7,025 | 235 / 222 / 214 / 213 | -13.2 / -17.8 / -20.9 / -21.3% |
| A library+loo 2 / 4 / 4.5 KB, reuse-written words | 7,137 / 6,592 / 6,555 | 216 / 200 / 199 | -20.1 / -26.2 / -26.6% |
| **held out**: 6 new encounters, natural, against the PROPOSED base | 1,115 vs 1,481 | 186 vs 247 | **-24.7%** |
| **held out**: the same 6 rewritten to the library | 1,046 vs 1,481 | 174 vs 247 | **-29.4%** |

The return falls off sharply past 4 KB: 4.5 KB buys 0.4 points more than 4 KB.
**4,096 bytes is the size to build.**

**What it needs at run time.** The chunk is unpacked into MODELS' topic
window (`RRK_WIN`, 8,704 bytes), and TLK reads the topic at `RRK_WIN`. MODELS
has no idle byte (41,984 of 41,984), so the base cannot live in front of the
window permanently. The PROPOSED arrangement costs MODELS nothing:

1. **The base lives in THE RUN'S RAM.**
   - The pack carries it as a set of its own: no records, one LZB chunk of
     1,888 bytes packed, flagged `SF_CORE` so the roll loads it first.
     `SF_BASE` (02h) is PROPOSED.
   - After the read, NAV unpacks it once (`RRSV_UNLZB` 29) into 4,096 bytes
     at the end of the loaded sets, charged to the roll's budget. That is a
     one-time 120 ms at the run's first tick.
2. **At a chunk's open**, `rr_sv_enctop`:
   - copies the base to `RRK_WIN` (10.7 ms);
   - unpacks the chunk at `RRK_WIN + 4096`;
   - moves the chunk down to `RRK_WIN` (5.4 ms for a 2 KB chunk).
   
   The chunk then stands where TLK expects it, and **TLK is unchanged**. This
   needs the base plus the chunk to fit `RRK_MAX`: 4,096 + 4,096
   (`CHUNK_CAP`) = 8,192 of 8,704.

   Today a talk longer than `CHUNK_CAP` gets a chunk of its own, up to
   8,704. With the base, the builder must REFUSE a talk past 4,608 bytes
   instead. That is about ten pages, and no talk in the tree or the corpus
   comes near it: the largest, XM1GIVE, is 894.
3. A second open of the same chunk unpacks nothing, as today (`rr_enck`).

The alternatives are worse:
- **Keeping the base packed** in THE RUN'S RAM (1,888 bytes instead of 4,096)
  and unpacking it at each open adds 120 ms to every talk.
- **Reading it from the disk on demand** is a disk call per talk, about
  400 ms, and is not possible inside a flight bracket (6.3).
- **The staging room** is in use only during the read, so the base cannot
  stay there.

**Guest code** (ESTIMATED from this sketch):

| where | bytes | what |
|---|---|---|
| the spine `rr_sv_enctop` | ~+45 | save SI/CX; copy the base; DI = `RRK_WIN + 4096`; `rr_unlzb`; read the unpacked length (`RRNV_ECHK + 4`); move the chunk down |
| NAV `ne_pool` | ~+30 | find the base set (the first row) and `RRSV_UNLZB` it into its room. M2 has 334 bytes idle, so the slot does not grow |
| TLK | 0 | M5's 82 idle bytes untouched |
| MODELS | 0 | |
| `rrenc.py` | host | `pack_build` packs every chunk with `lzb(prefix=base)`; the base is a generated, deterministic build product |

The spine stays inside its 17 KB rounding (16,692 today). The launch claim
does not move, and kern_mega's arm is the same code, because THE RUN'S RAM is
a selector there and both copies are within one segment.

**A fixed cost, and a rule for changing the base.** The base is fixed by the
build. Changing it re-packs every chunk, which is free at build time, and no
save points into a chunk (23.5.6), so a pack built against a different base is
simply a different pack (23.6.7's KEY).

### B. PHRASE TOKENS

**How it works.** A stock line (`{@KEY}`) is stored as one byte, 80h plus its
index. A paragraph that is one stock line is stored as `06h, k, NUL`, with no
line lists, because the table carries them. The guest expands the token from a
resident table as it types.

**Source**, as an author writes it:

    text {@GOR.HI} SAFETY. YOU HAVE ENTERED A HARD HAT ZONE WITHOUT A HARD HAT.
    choice @PAY0 -> PAID

**Measured** on the reuse corpus (30 distinct stock lines, 57 uses): packed
disk **8,762, -1.9%**. The table is 609 bytes for the lines used, and 762 for
the whole library's lines, and it is resident.

**Why so little.** LZB already turns a repeat INSIDE a chunk into a 3-4 byte
match, and a token only beats that when the line repeats ACROSS chunks. Even
then a token saves about 2 bytes over the match, and the table holds the line
once more. At 150 encounters the table costs about as much as the tokens save.

**Guest cost.**
- TLK +100-150 bytes, ESTIMATED: a token's expansion in the typing runs and
  the labels. TLK has 82 idle bytes, so M5's slot grows 1 KB.
- An inline phrase longer than a line (25 cells narrow) cannot be atomic in
  the host wrap, as `{NAME}` is. So the typing would have to split a token
  across lines, which is a real change to `st_ttype`'s run logic.
- The table needs a home. TLK's image grows M5 again. THE RUN'S RAM is a far
  segment to TLK, which reads the window through ES.

**Verdict: no.**

### C. SHARED NODES and SUB-TALKS

**How it works.** A page that many talks have (a faction's farewell, a
paid-off page, a refusal, the mission frames TAKEN, DECLINED and PAID, an
event's after-page) is written once in the library as an `snode` with
parameters. A talk uses it:

    use PAID GOR.PAID
    use TAKEN EV.STOWED TITLE=A_GORSE_CO_SIGN
    use BYE MER.MDECL

`{%X}` is a text parameter and `-> %X` a target parameter, while {NAME}, {0}
and {1} work as anywhere. There are two ways to make it real:

- **c1, BUILD-TIME LINKING.** The build expands each use into a copy in the
  chunk. There is no guest code and no parameter limit: any text, any goods,
  any target. Measured as **R0**, it costs **+2.5%**, and +12.6% on the
  held-out six. The shared pages are written to fit everywhere and are
  slightly longer than the one-liners they replace. **Combined with A it is
  the best measured: -26.2%**, because the library's bytes are the base's
  nearest 3.2 KB.
- **c2, RUN-TIME SHARING.** A use with no TEXT parameter is stored once in a
  resident BASE TOPIC, with node ids from C0h, and the chunk's choice names
  it by id. Measured: 18 base nodes serve 24 uses, and 3 copies remain
  because their titles are parameters. The chunks shrink **-8.9%**. The base
  topic is 1,954 bytes resident (1,027 packed).
  - Guest cost: TLK +60-100 bytes, ESTIMATED, so M5 grows 1 KB. That covers
    looking up an id of C0h or more in a second topic, and a window that
    keeps that topic in front of the chunk, which then stands at a variable
    offset (TLK reads `RRK_WIN` as a constant today).
  - Its parameters are only {NAME}, {0} and {1}. A page that names goods or a
    place, or that has a title, must still be copied.
  - **With A, it adds 0.4%** (A+C2 -27.0% against A+c1 -26.2%), because the
    base already makes a copy nearly free.

**Verdict: c1, as an authoring aid, rides on A. c2: no.**

### The combinations

| | disk | per encounter | vs today |
|---|---|---|---|
| A + c1 (library, 4 KB) | 6,552 | 199 | -26.6% |
| A + C2 (4 KB) | 6,522 | 198 | -27.0% |
| A + B (4 KB) | 6,590 | 200 | -26.2% |

Once A is built, everything else is within a point of it.

## The table the owner asked for

These are the corpus's mix and averages, projected. **Assumptions:**
- Encounters come two lone to one mission encounter, as in the corpus.
- Sets are six lone encounters each, or one per mission.
- The per-encounter averages hold as the count grows.
- The base or table is counted once.
- "Fit" is how many fit the disk: today's 69 free clusters (the brief's 285
  of 354; this tree measures 274 of 354, which is 11 more), then those plus
  the expected 13 KB and 22-30 KB. Any guest-code growth in REGULUS.O88 comes
  off these.
- "In RAM" is THE RUN'S RAM (49,888 bytes) less its head and the staging
  room, less a resident base.

| mechanism | disk at 100 enc | disk at 150 enc | fit: today / after frees | in RAM | resident RAM | guest code | author burden |
|---|---|---|---|---|---|---|---|
| today (N0) | 27.1 KB | 40.6 KB | 261 / 393-423 | 172 | - | - | - |
| **A, authors change nothing** | 23.3 KB | 34.0 KB | 321 / 488-527 | 198 | 0 (4 KB of THE RUN'S RAM, a loan) | spine ~45, NAV ~30 | none |
| **A + library (c1)** | **21.9 KB** | **31.9 KB** | **344 / 523-564** | **212** | 0 (as A) | as A | the rule below; optional per line |
| B phrase tokens | 27.3 KB | 40.6 KB | 263 / 398-429 | 173 | 0.6-0.8 KB table | TLK +100-150 (M5 +1 KB) | `{@KEY}` |
| C2 shared nodes | 25.7 KB | 38.0 KB | 282 / 427-461 | 181 | 2 KB base topic | TLK +60-100 (M5 +1 KB), spine | `use`, no text params |
| A + C2 | 21.7 KB | 31.5 KB | 347 / 529-570 | 214 | as C2 | both | as C2 |

**Average packed bytes per encounter**, for counting what fits:

| | all | lone | in a mission |
|---|---|---|---|
| without reuse (today) | **271** | 229 | 353 |
| with the base, authors unchanged | **214** | 180 | 281 |
| with the base and the library | **200** | 176 | 247 |

At about 110 bytes a page today (8,929 / 82), and 80 with the base, a
three-page mission encounter is about 330 today and 240 with the base.

**Compared with 23.12.** 23.12 priced an encounter at about 965 bytes: 2.5
shipped dialogs of about 710 bytes each, synthetic. The owner's real mix is
a page or a part-page for most encounters, and it measures at 271. That moves
the disk question from "200 encounters do not fit" to "about 260 fit today,
and about 340 with the base".

## Over-spam: three encounters as rendered with reuse

The base itself cannot make text samey. It changes how the bytes are stored,
never the words. What can make text samey is the LIBRARY's whole-page sharing,
which is why the rule below caps it. Here are three encounters rendered with
`--show` (the 320-wide card's page; the speaker's box blank at the right, as
`rrtalk.page` leaves it):

    == XGORSAFE.HAIL                          == XGORSAFE.PAID (shared: GOR.PAID)
     VOSS                                      VOSS
                                              
     VOSS, GORSE CO              <- {@GOR.HI}  PAID. DAYS WITHOUT AN
     SAFETY. YOU HAVE ENTERED                  INCIDENT: STILL 0, BUT
     A HARD HAT ZONE WITHOUT A                 NOT YOUR FAULT.
     HARD HAT. YOUR SHIP                      
     COUNTS AS YOUR HEAD.                      > CLOSE CHANNEL
    
     THE FINE IS 120
     CREDITS. OR YOU LEAVE THE
     ZONE. OR YOU BECOME THE     <- {@GOR.INCIDENT}
     INCIDENT.
    
     > PAY 120 CR                <- @PAY0
       LEAVE THE ZONE
       I'M NOT AFRAID

    == XSCWTIP.HAIL                           == XSCWTIP.SOLD (shared: SCW.PAID)
     OI. VOSS, SCALLYWAGS        <- {@SCW.HI}  PLEASURE DOING BUSINESS.
     LOCAL 9. DON'T SHOOT, I'M                 UNION RATES, UNION
     OFF DUTY. I GOT A TIP: A                  SMILES. FLY SAFE, NOW.
     STASH NOBODY'S CLAIMED,                  
     TWO LANES OUT. YOURS FOR                  > CLOSE CHANNEL
     120 CREDITS. UNION RATES.
                                              == XSCWTIP.BYE (shared: SCW.BYE)
     > BUY THE TIP, 120 CR                     SUIT YOURSELF. YOU NEVER
       NO THANKS                 <- @NOTHANKS  SAW US. WE SAW YOU,
                                               THOUGH.

    == XM1SCW.HAIL (mission 1's intercept)    == XM1SCW.PAID (shared: SCW.PAID)
     OI. VOSS, SCALLYWAGS        <- {@SCW.HI}  PLEASURE DOING BUSINESS.
     LOCAL 9. WORD IS YOU'RE                   UNION RATES, UNION
     CARRYING A GUILD POD.                     SMILES. FLY SAFE, NOW.
     WORD IS ALWAYS RIGHT.
     HAND IT OVER AND NOBODY                   > CLOSE CHANNEL
     GETS UNIONISED.

     > HAND IT OVER
       PAY THEM OFF, 120 CR
       NO DEAL                   <- @FIGHT

**The over-spam risk is real.** It shows in the last pair. XSCWTIP's and
XM1SCW's paid-off pages are now the same page. The natural XM1SCW.PAID said
*"FAIR. CREDITS SPEND BETTER THAN PODS. KEEP IT, AND FLY SAFE, NOW."*, and
the shared one has lost "KEEP IT", which is the mission's point. In 33
encounters, a faction's PAID or BYE page is used twice. At 150 encounters it
would be used about 9 times, and since THE RUN'S RAM holds them all, a run
can meet the same farewell several times.

Stock LINES are safer than stock PAGES. A faction opener (`{@SCW.HI}` 4
uses, `{@MER.HI}` 3) reads as the faction's voice, as the station hails
already do. `ONWARD`, `CLOSE CHANNEL` and `NO DEAL` are interface words.
Render any encounter both ways with
`python3 tools/rrproto_basetext.py --show NAME [--natural]` to judge.

## The recommendation

**Build mechanism A in the next encounter wave (PROPOSED: E5, before the
authoring past the first 20). Build the library with it as a build-time
expansion (c1).** Do not build B or C2.

It is worth building UP FRONT because the base only helps text that shares
its bytes:
- Written before the base exists, text still gains (the held-out natural six
  gained 24.7%).
- Written knowing the library, text gains about 5 points more, and gets a
  consistent voice for free.
- The guest cost is the same whenever it is built.
- It is the owner's "not growing RAM use much" exactly: no resident byte, no
  MODELS byte, no TLK byte.

**The rule authors follow** (PROPOSED):

1. **Write the encounter's own words naturally.** The base helps whether or
   not you use the library. Never shorten a line to make it a stock line.
2. **Use a stock LINE (`{@KEY}`) where the meaning is exactly the stock
   line's**: a faction opener, a catchphrase, an interface label (`CLOSE
   CHANNEL`, `NO DEAL`, `ONWARD`). A stock CHOICE (`choice @PAY0 -> PAID`)
   brings its ops with it.
3. **Use a SHARED PAGE (`use NODE KEY`) only for pages that carry no story**:
   a farewell, a refusal before a fight, a mission's TAKEN, DECLINED or PAID
   frame, an event's after-page. Use **at most one shared page per
   encounter** and **never the same shared page twice in one set** (the six
   encounters loaded together). A page that says something about THIS
   encounter ("KEEP IT") is the encounter's own. PROPOSED: the pack builder
   warns past these limits.
4. **A new library entry needs three uses.** Until then it is the
   encounter's own text. The library's bytes are the base's nearest 3.2 KB,
   and a little-used entry spends base that the COVER fill would use better.
5. **The base is regenerated by the build** from the library and the shipped
   words. It is not hand-edited.

**The base library's first contents** are `docs/plans/completed/regulus-base-text/library.txt`,
all PROPOSED:
- **Stock labels**: CLOSE, SAFE, NOTHANKS, NODEAL, LEAVEIT, ONWARD, MORE,
  NOTINT, GLORY, DOCK, THANKS.
- **Faction lines**, MER: ID, FLOW, SEES, KNOWS, FORESAW.
- GOR: ID, ZERO, INCIDENT.
- SCW: ID, RATES, FLYSAFE.
- FED: ID, TRIP, DAY, ENFORCE.
- ORG: ID, DENIAL, WARRANTY.
- KLA: ID, SNACKS, PANTRY.
- **Openers**: MER.HI, GOR.HI, SCW.HI, FED.HI, ORG.HI, KLA.HI.
- **Stock choices**: PAY0, PAY1, FIGHT, CLOSELEAVE, SAFELEAVE, NOTHANKSLEAVE,
  GLORYLEAVE, DOCKNOW.
- **Shared pages**: `<FAC>.BYE` and `<FAC>.PAID` for all six factions;
  FED.REFUSED and ORG.REFUSED; EV.STOWED with its title as a parameter; and
  the mission frames `<FAC>.MTAKEN` and `<FAC>.MDECL` for MER, FED and KLA,
  and `<FAC>.MPAID` for MER and FED.

**What landing it needs** (none of it done here): a SPEC 23 amendment (the
base set, `SF_BASE`, the window staging), `rrenc.pack_build` with the base,
the library expansion in `rrtalk.load` (the `{@` / `@` / `use` syntax), NAV's
and the spine's code, and `t_regulus_encmod` and `regulus-event` /
`regulus-intercept-hail` re-run, kern_mega's `regulusmega` beside them.
`RR_ABI` moves once (a set flag and the head's base place).

## Limits of this measurement

- The corpus and the library are one author's, written on one day. The
  library was written after the corpus, so its shared pages borrow the
  corpus's lines. The held-out six are the check on that, and they agree
  (-24.7% / -29.4%).
- The COVER selection is simplified and is not zstd's trainer, so a better
  trainer can only raise A's share.
- Sets are packed as one chunk each, because every corpus set fits
  `CHUNK_CAP`. A larger set would be cut into chunks, and each chunk meets
  the same base.
- The times are DERIVED or ESTIMATED, never measured. A chunk's open today is
  about 1.9 KB x 140 cycles, about 56 ms. With the base it is about 72 ms.
