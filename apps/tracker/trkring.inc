; =============================================================================
; os8088 - apps/tracker/trkring.inc
;
; THE RING STREAM'S NUMBERS (SPEC.md 45.2, 45.16, 45.18) and TRK_CLC_OR_STC -
; no bytes. Moved out of tracker.asm VERBATIM so a second package can play a
; module through Tracker's own stream (Music Wire, SPEC.md 147.11): tracker.asm
; includes it where these lines stood, and build/tracker.bin is byte-identical
; (every build: shipped, PKG_MEGA, TRK_VSH 0/1, TRKLOG, TRKDBG).
;
; The three files of the stream, in the order tracker.asm includes them:
;   trkring.inc    these numbers
;   trkstream.inc  the ring's choice and grant, a half mixed and staged, the
;                  close and its drain (trk_ring_set .. trk_stream_close)
;   trkfeed.inc    the worker's feed pass (trk_deep, trk_feed, trk_wake)
; An includer supplies trk_rate_pick, trk_win and the TRKB/TRKW bss they read
; (trk_ring, trk_rmask, trk_preroll, trk_grant, trk_ghave, trk_hand, trk_sopen,
; trk_mixing, trk_total, trk_consumed, trk_mixed, trk_ended, trk_halves,
; trk_whole, trk_wtick) and defines TRK_STREAM_ONLY.
; =============================================================================

; --- TRK_CLC_OR_STC .label: the CF-return tail in two bytes ---------------------
; The kernel's CLC_OR_STC (kernel/kernel.asm), for a package: `db 0A8h` and
; then `.label: stc`. Falling in executes `test al, 0F9h` (the stc is its
; immediate), which CLEARS CF and touches no register; a jump to .label runs
; the stc. `test` also writes ZF/SF/PF/OF, so it goes only where the caller
; reads CF alone (each site checked).
%macro TRK_CLC_OR_STC 1
    db 0A8h
%1: stc
%endmacro

; --- the ring is CHOSEN, not fixed (SPEC.md 45.18) ---------------------------
; It was a flat 16,384 and that is still what a machine with room gets. What
; it cost on a small one was the worst shape available: the module loaded,
; its title went up, and Play then said "Out of memory" because the grant
; would not fit what the module had left. So the size is picked from the free
; RAM that will remain AFTER the module is claimed, and the two numbers below
; are the whole policy.
TRK_RING    equ 16384               ; the FULL ring: 8 halves, and the only
                                    ; one that can hold TRK_PRE_FULL. Still a
                                    ; power of two in 4096..32768, which the
                                    ; ring-mode contract requires
TRK_RING_SM equ 8192                ; the SMALL ring: 4 halves. Not a
                                    ; compromise about steady state - the lead
                                    ; never drains below its top-up target on
                                    ; either (PERFORMANCE.md Set 21) - it is a
                                    ; compromise about the PRE-ROLL, which is
                                    ; what the ring has to be big enough to
                                    ; hold
; Both sizes are whole KB, so the driver's pool - sized to the first grant
; since SPEC.md 34.6.3 - is exactly the ring and not a byte more, and both are
; whole multiples of the driver's widest block, so the card can play the ring
; where it lies (SPEC.md 34.5.2) at every rate this app opens.
%if (TRK_RING % 4096) || (TRK_RING_SM % 4096)
  %error "a ring size must be whole 4KB blocks (SPEC.md 34.5.2)"
%endif
TRK_RING_HZ equ 8000                ; ...and at or below this RATE the small
                                    ; ring is taken on EVERY machine (SPEC.md
                                    ; 45.18.2). XT mode's 5.5 kHz mixes in
                                    ; pieces to the tick edge and never fills
                                    ; either ring - measured, the lead sits at
                                    ; 2-4KB on both - so the full one was 8KB
                                    ; of heap held for nothing. From 11 kHz up
                                    ; the ring IS filled and the full one is
                                    ; the cushion: at 11 kHz on an XT the small
                                    ; ring holds, but with one half to spare
TRK_ROOMYKB equ 64                  ; ...and the line between them. Above this
                                    ; much free RAM left over we take the full
                                    ; ring and the full cushion; at or below
                                    ; it we take the small one and ACCEPT the
                                    ; pre-roll hitch, because on a machine
                                    ; that tight the alternative is not a
                                    ; better cushion, it is no playback at all
TRK_HALF    equ 2048                ; the stream's fill unit, pinned (SPEC.md
                                    ; 34.5): fills are whole halves only
TRK_RATE    equ 11000               ; open rate request, Hz (kernel quantizes
                                    ; via the TC; mp_gen mixes to the same)
TRK_RATE_XT equ 5500                ; XT mode's rate (SPEC.md 45.9): halves
                                    ; the mixer's per-second sample budget
TRK_RATE_XT2 equ 11000              ; ...and XT mode's HIGH rate (SPEC.md
                                    ; 45.9.3), which is WINDOWED-ONLY and is
                                    ; not the default. PERFORMANCE.md Set 65
                                    ; measured both: windowed it delivers
                                    ; 100.2% of the music over 4.7 minutes,
                                    ; and on the 45.13 text screen it delivers
                                    ; 88.4% - a sixth of the song silently
                                    ; missing, which is not one of 45.8's
                                    ; honest degradations. So the surface is
                                    ; part of the CHOICE and trk_fs_enter
                                    ; refuses rather than quietly reverting
TRK_RATE22  equ 22050               ; Rate menu (SPEC.md 45.10): still the
                                    ; classic TC regime, any DSP
TRK_RATE33  equ 33075               ; ...and the one between (SPEC.md 45.10.1):
                                    ; 3/4 of 44.1, the rate a 286 can MIX -
                                    ; 91% of a 2 MIPS machine where 44.1 kHz
                                    ; cannot keep up at all. SB16: exact via
                                    ; 41h; SB Pro: TC 226 = 33,333 Hz
TRK_RATE44  equ 44100               ; the 34.5 wide-rate regime - DSP >= 4
                                    ; only; an older card refuses err 2
; The small ring's pre-roll is DERIVED by trk_ring_set - every half it has bar
; the one the feed ceiling keeps free - and comes out at THREE, which is 1.12 s
; at the XT rate against the 744 ms that produced the field hitch TRK_PREROLL
; was raised to fix. So a tight machine keeps 1.5x a figure already known to be
; too short, and that is the whole of what it gives up. The full ring's answer
; is 6 rather than 7 because the derivation is capped at TRK_PREROLL.
%if TRK_RING_SM / TRK_HALF - 1 < 3
  %error "the small ring cannot stage a usable pre-roll (SPEC.md 45.18)"
%endif
TRK_PREROLL equ 6                   ; ring halves staged before the stream is
                                    ; opened - the cushion the worker's first
                                    ; refill has to arrive within. It was TWO
                                    ; (four above 22 kHz, so that a wide 4KB
                                    ; kernel half was covered), which at the
                                    ; XT rate is 744ms and at 22 kHz is 186ms,
                                    ; and the field reports a hitch landing
                                    ; almost exactly there on the first play
                                    ; after a load - the moment the pre-roll
                                    ; runs out and the worker carries the
                                    ; stream alone for the first time
                                    ; (docs/FIELD-NOTES.md). Six is still
                                    ; under the feed's own ceiling of
                                    ; TRK_RING - TRK_HALF (seven halves), so
                                    ; the first wake can top up rather than
                                    ; finding the ring already full, and it
                                    ; stays EVEN, which is what the old
                                    ; wide-rate special case was for: above
                                    ; 22 kHz the kernel plays 4KB halves and
                                    ; an odd pre-roll covers one of them.
                                    ; The cost is six halves mixed on the UI
                                    ; task inside the Play handler, and this
                                    ; comment used to say "a tenth of a second
                                    ; on an XT". MEASURED on a cycle-accurate
                                    ; 5150 it is 0.8 SECONDS - 12,288 bytes is
                                    ; 2.23 s of audio at the XT rate and the
                                    ; mixer runs at about a third of real time
                                    ; (PERFORMANCE.md Set 20), so the estimate
                                    ; was out by 8x. It is the longest thing
                                    ; this app does with the gfx lock held, it
                                    ; is why playback LOOKS jerky before it
                                    ; looks smooth, and it is announced rather
                                    ; than shortened: the ring never starves
                                    ; (lead measured at 14,336+ of 16,384
                                    ; throughout), so a smaller pre-roll would
                                    ; move the cost onto the worker and back
                                    ; towards the hitch it was raised to fix
                                    ; (SPEC.md 45.17.2)
TRK_MAXFEED equ 6                   ; halves mixed per worker wake, at most -
                                    ; bounds the lock-free burst so a wake
                                    ; never mixes more than ~1.1s of audio

TRK_DEEP    equ 4 * TRK_HALF        ; half the ring: draw first above this
TRK_PIECE   equ 256                 ; a feed piece while the ring is deep
                                    ; (SPEC.md 45.16.7): ~25 ms of 8088
TRK_LOW     equ 2 * TRK_HALF        ; ...and under THIS lead, whole halves at
                                    ; once: 745 ms of cushion at the XT rate
                                    ; against ~200 ms to mix a half. At
                                    ; TRK_DEEP the ring dipped there every few
                                    ; seconds in steady state, and each dip was
                                    ; a 150-185 ms frame gap for nothing

