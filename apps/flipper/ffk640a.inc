; =============================================================================
; os8088 - apps/flipper/ffk640a.inc - 640K's half of ffabi.inc
; (docs/FLIPPER-SPEC.md 72). Included there when FF_TABLE is 2: the PLACES of
; the constants and the props its engine reads, its states and its events.
;
; NOTHING HERE IS A TUNED VALUE. tools/ffk640.py reads these lines as
; tools/fftable.py reads ffabi.inc's, and fills each place from the model -
; docs/plans/floppy-flipper/k640/ksim.py build_constants(rate, table) and
; k640.table.json - at every build. The numbers that ARE here (region ids,
; states, events, clips) are formats, and the tool refuses a table when the
; model's differ.
; =============================================================================

; --- FFC_KONST ------------------------------------------------------------------
%macro FFQA 2                   ; an array: a name and its words
FFQ_%1 equ FFQ_N
 %assign FFQ_N FFQ_N + 2 * (%2)
%endmacro
    FFQ STEPS, STEPS_TURBO      ; steps a frame, and with Turbo on
    FFQ PARTS0                  ; (KSim.reset's own: parts a game starts with)
    ; the ones the shared physics reads, ffsim's own
    FFQ G, DRAG_SH, VMAX, SUB_V
    FFQ E_WALL, E_RUBBER, E_KICK, E_FLIP, SKIN, FLIP_REST, FRIC_N
    FFQ KICK_MIN, BUMP_V, SLING_MIN, SLING_V, REST_V, CREEP_V
    FFQ PUSH_SH, PUSH_MAX, SWING0, SWING1, SWING2, SWING3
    FFQ W_UP, ACC_UP, W_DN, ACC_DN, W_SOFT, ACC_UP2, K_W, FBOX
    FFQ CAP0, CAP_U1, CAP_K1, CAP_K2, WCAP_K, WCAP_MIN
    FFQ NUDGE, NUDGE_COOL, TILT_ADD, TILT_MAX, SERVE_T, BONUS_T, BONUS_MIN
    FFQ DROP_RESET, SAVE_T, MODE_T, KB_VY, KB_VX
    FFQ FBOX_FIT, FBOX_PAD, CAP_SCALE
    ; 640K's
    FFQ G_LANE, WIND, WIND_T, SPK_V, BUG_V, E_PC, PC_BALL, PC_S
    FFQ BUS_V, BUS_TURNS, DROP_V, BOOT_T, BUG_T, BUG_BACK, BUG_PART
    FFQ HOLD_VIDEO, HOLD_DISK, HOLD_HALT, HOLD_MEMFULL, HOLD_BOOT, HOLD_PARITY
    FFQ HEAT_MAX, HEAT_DN
    FFQA HEAT_UP, 4
    FFQA PC_LIFT, 13
    FFQA PC_STEP, 4
    FFQA LAUNCH_LEGS, 8 * 3     ; [steps, dx, dy] a leg...
    FFQA LOAD_LEGS, 3 * 3
FFQ_SIZE    equ FFQ_N
FFK_LEGSZ   equ 6

; --- FFC_PROPS -------------------------------------------------------------------
    FFO FLIP, 4 * FFF_SIZE      ; left, right, upper, middle
    FFO GATE, FFH_SIZE          ; the drive's door
    FFO CHIP, FFH_SIZE          ; ONE chip's patch (its place 0: see CHIPX)
    FFO BANK, 8                 ; the bank's cells: x0, y0, x1, y1
    FFO CHIPX, 8 * 2            ; a column's first cell, a row's
    FFO CHIPY, 3 * 2
    FFO BCOL, 79                ; for a cell of the bank: the last column and
    FFO BROW, 26                ; row of chips that begin at or before it
    FFO BPAD, 1
    FFO WAIT, 8                 ; a place is a pair of dwords, 16.8
    FFO LAUNCH, 9 * 8           ; the paths' points (a leg ends on the next)
    FFO LOAD, 4 * 8
    FFO BUS_Y, 4
    FFO BUS_X0, 4
    FFO BUS_X1, 4
    FFO DROP_Y, 4
    FFO SLOTS, 5 * 2            ; words: under 65,536 (the tool checks)
    FFO KICK, 8
    FFO DRIVE, 8
    FFO SPEAKER, 8
    FFO SPEAKER_R, 2
    FFO BUG, 13 * 8
    FFO BUG_R, 2
    FFO PC, 8
    FFO PC_R, 2
    FFO PC_TOP, 2
    FFO COLS, 2
    FFO ROWS, 2
    ; the region ids the SHARED physics names (ffp_move)
    FFOR SLING_L, SLING_R, BUMPER1, STANDUP1, STANDUP4
    FFO PAD, FFO_N & 1
FFO_SIZE    equ FFO_N           ; ...then the two patches' bytes

; --- the region ids 640K's own step names, in the order it tests them
; (MODEL.md section 1): held to the table's by the tool ---------------------------
FFKR_INLANE equ 6
FFKR_OUTLANE equ 7
FFKR_SLIDE  equ 8
FFKR_ROOF   equ 9
FFKR_LAST_EDGE equ 9            ; to here: only on the step the ball comes on
FFKR_SWITCH equ 10              ; ...to BUS: they take the ball, every step
FFKR_DRIVE  equ 11
FFKR_DRAIN  equ 12
FFKR_BUS    equ 13
FFKR_PC     equ 14              ; ...to BUG: a round body to test
FFKR_SPEAKER equ 15
FFKR_BUG    equ 16
FFKR_FORCE  equ 20              ; from here the forces: a slot's gate...
FFKR_GATE1  equ 20
FFKR_GATE5  equ 24
FFKR_SLOT   equ 25              ; ...the rest of a slot; past it, the wind

; --- its states (ksim.py; PLAY, DRAINED and OVER are ffsim's) --------------------
FFST_WAIT   equ 1
FFST_CARRY  equ 2
FFST_BUS    equ 5
FFST_DRIVE  equ 6
FFST_FREEZE equ 7

; the clip a hold is for (ksim.py CL_*)
FFKC_NONE   equ 0
FFKC_POST   equ 1
FFKC_SIGNAL equ 2
FFKC_VIDEO  equ 3
FFKC_DISK   equ 4
FFKC_HALT   equ 5
FFKC_MEMFULL equ 6
FFKC_PARITY equ 7
FFKC_BOOT   equ 8
FFKC_GAMEOVER equ 9

; the cards, the programs, the parts
FFKD_VIDEO  equ 0
FFKD_SOUND  equ 1
FFKD_MEMORY equ 2
FFKD_DISK   equ 3
FFKD_TURBO  equ 4
FFKP_DEBUG  equ 1
FFKP_MEMTEST equ 2
FFKP_BENCHMARK equ 3
FFKP_RECALC equ 4
FFKP_SAVER  equ 5
FFKP_BOOTED equ 6
FFK_PARTSMAX equ 9
FFK_NOLIT   equ 7
FFK_ALLHI   equ 00FFh           ; every chip up: 24 bits

; --- its events: ffsim's numbers for what the shared code raises (CAP is
; BUMPER, PANEL STANDUP, CHIP DROP, SWITCH KICKBACK, GAMEOVER OVER, BALLEND
; BALL_END), and these ---------------------------------------------------------------
%assign FFEK_N 40
%macro FFEK 1-*
 %rep %0
FFEV_%1 equ FFEK_N
  %assign FFEK_N FFEK_N + 1
  %rotate 1
 %endrep
%endmacro
    FFEK ONBUS, OFFBUS, SLOT, CARD, CARDFULL, BANK, MEMFULL, PCHIT, PC, HALT
    FFEK SPEAKER, DISK, PROGRAM, PROGEND, BOOT, BUG, SWITCHLIT, SLIDE, TURBOON
    FFEK TURBOOFF, HOT, EXTRA, FAN, DRIVESHUT, ROOF, TILTWARN, RECALC, PART
    FFEK NEEDPARTS
FFEV_LAST   equ FFEV_NEEDPARTS
