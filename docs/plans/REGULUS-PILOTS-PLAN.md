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
- [ ] `rrfac.PILOTS` player rows in card order (13 + card); BRAKA's face is
      BRAKA's in the cockpit, the hail box and the station's pilot box.
- [ ] `PILOT_CARD1` and NAV's `.pk` patch retired; `ENC_PILOTK` 13.

### P3 - six backgrounds (25.2)
- [ ] `rrship.BACKGROUNDS` six rows; `PILOTS[c]['bg'] == c`; every met
      card can be started.
- [ ] the KIT fitted at NEW RUN (`rrshp_pkit`, `rrshp_pjt`); host
      `run_start_terms` equal to SHL's.
- [ ] STORY1..STORY5 in each pilot's voice.

### P4 - faces on NEW RUN (25.3)
- [ ] a met pilot shows its own face on CGA, Hercules and VGA; unmet the
      silhouette; the title names all six.

### P5 - the end missions (25.4-25.6)
- [ ] six pilot sets, ids 27..32, loaded only for their card (host roll
      and NAV's pool pass agree: `regulus-enc-exact`).
- [ ] the cache key carries the card.
- [ ] SHL gives slot 6 on the first run frame; old saves get it on
      CONTINUE.
- [ ] `MF_FIXED` placed by STN's `ms_put`, the body's visited bit cleared.
- [ ] the win needs the end mission done.
- [ ] the log page shows slot 6 and refuses its Delete.
- [ ] `rrmsn.check_end`'s rules, each with a red arm.
- [ ] six routes, different bodies, three or more hard fights each.

### P6 - the guide
- [ ] REGULUS-WRITERS-GUIDE: how to write an end mission.

### P7 - the pilot-unlock rows (the coordinator, 2026-12-10)
- [ ] `regulus-run-new`: the host model of NEW RUN's block knows
      `RRRN_PKNOWN` (byte 280).
- [ ] `regulus-save-exact`: `sh_award`/`sh_pay` against `rrship.run_end`.

## Verification

Host checks only during the waves; the emulator rows are named for the
final pass (CLAUDE.md, Testing).
