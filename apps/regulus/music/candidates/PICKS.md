# Candidate music - the owner's picks so far

None of these is wired into the game. The shipped songs are the `.rrs` files
one folder up, named one by one in the Makefile's `RRMUSIC`; nothing here is
built. Render any candidate with `tools/rrsong.py wav` (`--engine pyopl` for
the AdLib render through DOSBox's OPL2 core).

What goes in depends on RAM: every song is resident in SND's slot, so each
pick costs its bytes (below) out of Regulus's headroom, plus a few bytes of
code to choose it.

| candidate | file | bytes | the owner (2026-12-18) |
|---|---|---|---|
| System 2 "Cold Reach" | `sys_cold.rrs` | 298 | **liked** on AdLib; the PC-speaker intro holds its notes too long - break the intro's second speaker line into quarters or a moving line when it goes in |
| System 4 "Far Shore" | `sys_dorian.rrs` | 463 | **liked** on AdLib; same speaker-intro fix as System 2 |
| System 1 "Lydian Drift" | `sys_lydian.rrs` | 377 | not picked |
| System 3 "Wayfarer" | `sys_mixo.rrs` | 420 | not picked |
| Station, one per faction | `stn_org/fed/gor/scw/kla.rrs` | 738 / 458 / 556 / 494 / 491 | **good** - in, room permitting (ORG is 596 without its key change) |
| Station, MERIDIAN | `stn_mer.rrs` | 248 | maybe |
| Standoff 2 "Countdown" | `standoff_count.rrs` | 314 | **ok** - the interception's parley hold (needs SND to read FLT's `AI_HOLD`) |
| Standoff 1, 3 | `standoff_held.rrs`, `standoff_cold.rrs` | 248, 219 | not picked |
| Combat 3 "Redline" | `combat_c.rrs` | 554 | **a possibility** |
| Combat 2 "Gallop" | `combat_b.rrs` | 577 | out |
| Combat 4 "Iron Sky" | `combat_d.rrs` | 558 | not picked |
| Contact 2 "Hailing Frequencies" | `contact_hello.rrs` | 317 | **a possibility** - friendly ships and mission contacts; its PC-speaker intro does not work as well, rework it when it goes in |
| Contact 1 "Query", 3 "Unknown Signal" | `contact_query.rrs`, `contact_unknown.rrs` | 235, 227 | not picked |

Shared new voices (organ, reed, anvil, in `cpatches.rrs`) cost 10 bytes each,
once, however many songs use them.
