# REGULUS: the pilots finished - backgrounds, faces and end missions

The owner, 2026-12-10: *"Pilots: These need finished up, any background
that is missing, fix up any portraits, and their end missions. For end
missions; these should end at regulus, and they don't all need to take the
same path through the regulus system ... They should involve several steps,
and several hard/endgame level combats should be invoked."*

The contract is docs/REGULUS-SPEC.md 25. This file is the story list and
what was verified; it moves to `completed/` when every box is ticked.

## Stories

### P1 - the contract
- [x] SPEC 25 written; 18.26.4, 21.2, 23.18.4, 24.4.1.1 and 24.5 amended.

### P2 - one id per card (25.1)
- [x] `rrfac.PILOTS` player rows in card order (13 + card); BRAKA's face is
      BRAKA's in the cockpit, the hail box and the station's pilot box.
- [x] `PILOT_CARD1` and NAV's `.pk` patch retired; `ENC_PILOTK` 13.

### P3 - six backgrounds (25.2)
- [x] `rrship.BACKGROUNDS` six rows; `PILOTS[c]['bg'] == c`; every met
      card can be started.
- [x] the KIT fitted at NEW RUN (`rrshp_pkit`, `rrshp_pjt`); host
      `run_start_terms` equal to SHL's.
- [x] STORY1..STORY5 in each pilot's voice.

### P4 - faces on NEW RUN (25.3)
- [x] a met pilot shows its own face on CGA, Hercules and VGA; unmet the
      silhouette; the title names all six.

### P5 - the end missions (25.4-25.6)
- [x] six pilot sets, ids 27..32, loaded only for their card (host roll
      and NAV's pool pass agree: `regulus-enc-exact`).
- [x] the cache key carries the card.
- [x] SHL gives slot 6 on the first run frame; old saves get it on
      CONTINUE.
- [x] `MF_FIXED` placed by STN's `ms_put`, the body's visited bit cleared.
- [x] the win needs the end mission done.
- [x] the log page shows slot 6 and refuses its Delete.
- [x] `rrmsn.check_end`'s rules, each with a red arm.
- [x] six routes, different bodies, three or more hard fights each.

### P6 - the guide
- [x] REGULUS-WRITERS-GUIDE: how to write an end mission.

### P7 - the pilot-unlock rows (the coordinator, 2026-12-10)
- [x] `regulus-run-new`: the host model of NEW RUN's block knows
      `RRRN_PKNOWN` (byte 280).
- [x] `regulus-save-exact`: `sh_award`/`sh_pay` against `rrship.run_end`.

## Verification

Host checks only during the waves; the emulator rows are named for the
final pass (CLAUDE.md, Testing).

Done on the host (2026-12-10): `make` (the fast tier, 56 passed); every
`tests/unit/t_regulus_*.py` (36, all green, `regulus-save-exact` and
`regulus-msn-exact` among them - the latter compares STN's `ms_put` with
`MF_FIXED` against `rrmsn.Run`); `rrmsn`, `rrenc`, `rrship`, `rrtext`
selfchecks and `rrtalk --check`. Red arms: `rrmsn.check_end` (13), FIXED in
an ordinary mission, `rrenc`'s "card 3 unrotated loads MOREL's",
`rrship`'s background BG_N; `regulussys`'s end pokes KEYSTONE with slot 6
open and expects NO end. On MartyPC, by the coordinator's leave:
`regulus-run-new` passed (P7).

Still for the final pass (not run here): `regulussys`, `regulusgen`'s
other rows, `regulus-enc-exact`'s guest half, `regulus-newrun`,
`regulustitle`, `regulus-mission-site`, `regulus-mission-flown`,
`regulusdockface`, `regulusgatehail`.

Budget raises AWAITING the owner (t_regulus_budget): slot M1 45 -> 48 KB
(+4,259 bytes, the five faces' tiles), the topic store 15 -> 16 KB (+1,392
packed, STORY1-5), STN 58,318 -> 58,359 (+41, inside M4's 57 KB).
