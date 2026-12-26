; =============================================================================
; os8088 - apps/flipper/ffeha.inc - EVENT HORIZON'S half of ffabi.inc (FLIPPER-
; SPEC 84): its constants and its props after the ones every table has, its
; events' end. Included there by its own code (ffeh.asm); tools/fftable.py reads
; the same lines.
; =============================================================================
    FFQ G_RAMP, G_LANE, RAMP_AX
    FFQ MOON_V
    FFQ CAP_R, CAP_V, WELL_G, WELL_G_IN, DISK_R, HOLE_HOLD, HOLE_COOL
    FFQ EJECT_VX, EJECT_VY, WORM_R, WORM_HOLD, WORM_COOL, WORM_V
    FFQ RAMP_VMIN, FOOT_V, SPIN_UNIT, SPIN_DECAY
    FFQ PL_MAX, PL_SUB, PL_STEP, PL_REST, KB_VY, KB_VX
    FFQ PL_V0, PL_V1, PL_V2, PL_V3, PL_V4, PL_V5, PL_V6, PL_V7
    FFQ PL_V8, PL_V9, PL_V10, PL_V11, PL_V12, PL_V13, PL_V14, PL_V15
    FFQ SERVE_T, BONUS_T, BONUS_MIN
    FFQ DROP_RESET, SAVE_T, MODE_T, SKILL_T, ORBIT_WIN
    FFQ FIN_T, FIN_TOT, FREE_VY, FREE_VX ; (the Singularity: FLIPPER-SPEC 94)
FFQ_SIZE    equ FFQ_N
    FFO HOLE_X, 4
    FFO HOLE_Y, 4
    FFO WORM, 2 * 12            ; two wormholes: x, y (dwords), ox, oy (1.14)
    FFO MOON_R, 2
    FFO MOON_POS, 8 * 8         ; eight places: x, y (dwords)
    FFO PL_X, 4
    FFO PL_RESTY, 4
    FFO RAMP_DX, 2
    FFO RAMP_DY, 2
    FFO RAMP_ENDY, 4
    FFO RAMP_CROSSY, 4
    FFO SLOW, 16                ; the slow zone: x0, y0, x1, y1 (dwords)
    FFO COLS, 2
    FFO ROWS, 2
    FFO DROPS, 7 * FFH_SIZE
    FFOR ORBIT_L, ORBIT_R, WELL, FOOT_L, FOOT_R, RAMP_IN, WORM_A, WORM_B
    FFOR DRAIN, KICKBACK, PLUNGER, TOPLANE1, TOPLANE3, SPIN_L, SPIN_R
    FFOR ARCH_TOP, INLANE_L, INLANE_R, OUTLANE_L, OUTLANE_R, FEED
    FFO PAD, FFO_N & 1
FFO_SIZE    equ FFO_N           ; ...then the patches' bytes
    FFEV FINALE                 ; its own: 0 the total, 1 to 3 a probe let go, 4 to
                                ; 7 a jackpot, 8 the hole (FLIPPER-SPEC 94.1)
FFEV_LAST   equ FFEV_FINALE     ; the tables an event indexes run 0 to this
