; =============================================================================
; os8088 - apps/flipper/ffesca.inc - ESCAPEMENT's half of ffabi.inc
; (docs/FLIPPER-SPEC.md 112). Its FF_TABINC (ffesc.asm): the PLACES of the constants
; and the props its code reads, its states, its events.
;
; NOTHING HERE IS A TUNED VALUE. tools/ffesc.py reads these lines as
; tools/fftable.py reads ffabi.inc's and fills each place from the model -
; docs/plans/floppy-flipper/esc/esim.py build_constants(rate, table) and
; escapement.table.json - at every build. The numbers that ARE here (region ids,
; states, events, clips) are formats, and the tool refuses a table when the
; model's differ.
; =============================================================================

; --- FFC_KONST ------------------------------------------------------------------
%macro FFQA 2                   ; an array: a name and its words
FFQ_%1 equ FFQ_N
 %assign FFQ_N FFQ_N + 2 * (%2)
%endmacro
    FFQ SERVE_T, TENTH
    FFQ BIRD_E, BIRD_V, E_WHEEL, WHEEL_MIN, WHEEL_KICK, WHEEL_GRIP, E_BOB, BOB_MIN
    FFQ RAMP_MIN, SIDING_MIN, VANE_MIN, ROUND_MIN, TRAP_VY
    FFQ PULL_MAX, PULL_K, LAUNCH_V, LAUNCH_VY, DRAWER_V, POPUP_V, SPRING_V
    FFQ CATCH_SAVE, CATCH_BACK, HOLD_BOX, HOLD_WAKE, HOLD_MIDNIGHT, HOLD_RUNS, HOLD_MISSED, HOLD_TILT
    FFQ REWIND, JUMP
    FFQ STILL_T, STILL_V, SHAKE_VX, SHAKE_VY
    FFQ SONG_T, BIRD_T, SAVE_MORE, MICE_T, HUNT_T, STROKE_T, HOOT_T, BOARD_T
    FFQA WHEEL_V, 2
FFQ_SIZE    equ FFQ_N
; ...and behind what the engine copies, read where the chunk is (FFL_KONST)
    FFQA LAUNCH_LEGS, 8 * 3     ; [steps, dx, dy] a leg
    FFQA UNDER_LEGS, 5 * 3
    FFQA SEG_G, 30              ; gravity's share on each segment of the rail
    FFQA NIGHTS, 6 * 12         ; FFZN_*, a night
FFZ_LEGSZ   equ 6
FFZN_NEED   equ 0               ; what each of the five jobs needs
FFZN_SAVE   equ 10              ; then tenths of a second: the ball save,
FFZN_LATCH  equ 12              ; the latch,
FFZN_SLIP   equ 14              ; a signal's time to slip back (0: it does not)
FFZN_BACKS  equ 16              ; every hour a turn back, or every other
FFZN_HOLD   equ 18              ; ...and how many may be held
FFZN_MID    equ 20              ; tenths: midnight
FFZN_SWING  equ 22              ; the pendulum a step, 65,536 to a swing
FFZN_SIZE   equ 24
FFZ_NIGHTS  equ 6

; --- FFC_PROPS -------------------------------------------------------------------
; THE ENGINE'S TWO PLACES FOR A FAST MOVE'S ROWS (FP_MFAST) are the other way about:
; FFO_GATE is the MICE's board, between two columns, and FFO_BANK the latch, which
; has nothing left of it but the wall. So the half of the table left of the mice is
; crossed the short way (ffz_rows)
    FFO LATCH, FFH_SIZE         ; the latch's patch, and ONE mouse's (its first
    FFO MOUSE, FFH_SIZE         ; row is FFO_MOUSEY's)
    FFO MOUSEY, 3 * 2           ; each mouse's first row
    FFO MICE, 3 * 2             ; ...and its line, for the nearest
    FFO WAIT, 8                 ; a place is a pair of dwords, 16.8
    FFO DRAWER, 8
    FFO CATCH, 8
    FFO UPOUT, 8
    FFO BIRD, 8
    FFO BIRD_R, 2
    FFO WHEEL0, 8
    FFO WHEEL1, 8
    FFO WHEEL_R, 2 * 2
    FFO BOB, 8
    FFO BOB_R, 2
    FFO PSIDING, 1              ; the rail's pieces: a first segment...
    FFO PUP, 1
    FFO PLEFT, 1
    FFO PRIGHT, 1
    FFO PUPLAST, 1              ; ...and `up`'s last
    FFO PPAD, 1
    FFO COLS, 2
    FFO ROWS, 2
    FFO PAD, FFO_N & 1
FFO_SIZE    equ FFO_N
; ...and behind it, read where the chunk is (FFL_PROPS)
    FFO LAUNCHP, 9 * 8          ; the paths' points (a leg ends on the next)
    FFO UNDERP, 6 * 8
    FFO SEGS, 30 * 16           ; FFZS_*, a segment
    FFO BOBP, 128 * 8           ; half a swing: x, y, and its speed x, y, words
FFO_ALL     equ FFO_N           ; ...then the two patches' bytes
FFZS_X      equ 0               ; dwords
FFZS_Y      equ 4
FFZS_UX     equ 8               ; words, 1.14: the way up it
FFZS_UY     equ 10
FFZS_LEN    equ 12
FFZS_FWD    equ 14              ; bytes: what is at its far end, at its near one
FFZS_BCK    equ 15
FFZG_NEXT   equ 0
FFZG_POINTS equ 1
FFZG_HOME   equ 2
FFZG_UP     equ 3
FFZG_FOOT   equ 4
FFZG_JOIN   equ 5
FFZG_TRAP   equ 8               ; ...+ 0 the box's trapdoor, + 1 the owl's

; --- the regions' ids (etable.py's) ------------------------------------------------
FFZR_LAST_WALL equ 16
FFZR_SPIN   equ 17
FFZR_VANE   equ 18
FFZR_OUTLANE equ 19
FFZR_RAMP   equ 20
FFZR_SIDING equ 21
FFZR_ROUND  equ 22
FFZR_RUN    equ 23
FFZR_WELL   equ 24
FFZR_DRAIN  equ 25
FFZR_WHEEL0 equ 26              ; from here up a round thing is there: asked every
FFZR_BIRD   equ 28              ; step
FFZR_SWEEP  equ 29

; --- the states, beside FFST_PLAY, _DRAINED and _OVER --------------------------------
FFST_WAIT   equ 1
FFST_CARRY  equ 2
FFST_RAIL   equ 5
FFST_BOX    equ 6
FFST_FREEZE equ 7
FFST_CATCH  equ 8
FFST_BACK   equ 9

; --- the clips (esim.py CL_*) ---------------------------------------------------------
FFZC_NONE   equ 0
FFZC_STOPPED equ 1
FFZC_WOUND  equ 2
FFZC_RUN    equ 3
FFZC_LID    equ 4
FFZC_BACK   equ 5
FFZC_MIDNIGHT equ 6
FFZC_RUNS   equ 7
FFZC_MISSED equ 8
FFZC_TILT   equ 9
FFZC_GAMEOVER equ 10

FFZ_RING    equ 164             ; places kept, four steps apart
FFZ_ONRAIL  equ 0C000h
FFZ_STROKES equ 12

; --- THE SPRITES of a CGA and a Hercules (esc/CARDS.md), behind the four flippers, in this
; order in the file and here; the VGA has the flippers alone, and colours -------------
FFZP_PLUNGER equ 4          ; every card's; its poses and `great`'s are with the flippers', on the Hercules
FFZP_GREAT  equ 5
FFZP_PEND   equ 6
FFZP_CUP    equ 7           ; three
FFZP_FLING  equ 10          ; two
FFZP_POINTS equ 12
FFZP_TRAPBOX equ 13
FFZP_TRAPCLAW equ 14
FFZP_MOUSE  equ 15          ; three
FFZP_LATCH  equ 18
FFZP_BOWL   equ 19
FFZP_WATCH  equ 20
FFZP_VANE   equ 21
FFZP_SPIN   equ 22
FFZP_OWL    equ 23
FFZP_CUCKOO equ 24
FFZP_HOUR   equ 25
FFZP_BARREL equ 26
FFZP_ARM    equ 27              ; three
FFZP_LAMP   equ 30              ; the lamps: FFPL_ON's bytes, a bit each - levers, dest,
FFZ_NBOXL   equ 26              ; wish, songs, back, jobs, keys (its cups are FFZP_CUP)
FFZP_N      equ FFZP_LAMP + FFZ_NBOXL
; the frames of the runs that march (ffescv.inc ffz_mrun; tools/ffesc.py holds them to the picture's)
FFZV_TRAIN  equ 20
FFZV_WORKS  equ 16
FFZV_BARREL equ 5
FFZV_CLOCKRIM equ 8
FFZV_FLOOR  equ 16

; --- its events, from 40 (esim.py EV; those of the base it raises keep their names:
; BUMPER a cup, SLING the owl's head, STANDUP a thing hit, DROP a mouse) ---------------
%assign FFEK_N 40
%macro FFEK 1-*
 %rep %0
FFEV_%1 equ FFEK_N
  %assign FFEK_N FFEK_N + 1
  %rotate 1
 %endrep
%endmacro
    FFEK NOBODYS, RAIL, ROLLBACK, TRAP, HOME, UP, ROUND, POINTS, LEVER, HUNT, KEY, BOB, STRIKE
    FFEK WHEEL, VANE, HOOT, LATCHED, UNLATCHED, MICE, UNDER, POPUP, GRAB, PICK, SONG
    FFEK SONGEND, JOB, CUCKOO, BIRD, MIDNIGHT, STROKE, RUNS, MISSED, SLIP, CAUGHT, SPRING
    FFEK TURNBACK, FORWARD, TILTWARN, LOST
FFEV_LAST   equ FFEV_LOST
