; =============================================================================
; os8088 - apps/flipper/ffeqs.inc - the engine's constants a table's code is
; written with too (FLIPPER-SPEC 84). A value here is part of the interface: change
; one that a table has built in and FF_IFACE moves (fftab.inc).
; =============================================================================
FFE_NFLMAX  equ 4               ; the flippers a table may have
FFE_NS      equ FFJ_MAXSPR2     ; ...and its sprites
FFE_DLINEC  equ 3200            ; PIT counts a line of the displays may take: the score
FFE_DWORDC  equ 4000            ; ...a line of words
FFE_DWIDEC  equ 1600            ; ...and what a score of another length wants over its own
FFE_VRLIM   equ 8192            ; status reads a wait may make (about 0.1 s)
FFE_MAXROW  equ 320             ; the rows of the tallest table's map (FLIPPER-SPEC 110)
FFE_ONE     equ 4000h           ; 1.0 in 1.14
KS_ESC      equ 01h             ; make codes (SPEC.md 9.7)
KS_1        equ 02h
KS_2        equ 03h
KS_T        equ 14h
KS_P        equ 19h
KS_LSHIFT   equ 2Ah
KS_Z        equ 2Ch
KS_M        equ 32h
KS_SLASH    equ 35h
KS_RSHIFT   equ 36h
KS_SPACE    equ 39h
KS_UP       equ 48h
KS_LEFT     equ 4Bh
KS_RIGHT    equ 4Dh
KS_DOWN     equ 50h
KS_ENTER    equ 1Ch
KS_S        equ 1Fh
KS_F        equ 21h
KS_H        equ 23h
KS_ALT      equ 38h
KS_N        equ 31h
KS_L        equ 26h
KS_U        equ 16h
KS_R        equ 13h
FFE_LMAX    equ 3               ; images running that may be called long, or
                                ; a full walk put off (ffe_play, ffe_props)
FFP_MAXEV   equ 24                      ; events a step may raise
FFW_BALL    equ 40              ; lines either side of the ball's the wheel
                                ; leaves to FFV_POSE (its box is composed)
FFRC_FORCE  equ 1               ; the forces know it (orbits, well, feet)
FFRC_FLOOR  equ 2               ; the floor's cases (well ... plunger)
FFRC_EDGE   equ 4               ; entering it is an event
FFRC_UP     equ 80h             ; [ffp_rc] alone: the ball is on the ramp
FFE_DLCHUNK equ 7 * 24          ; units a call: the biggest group, the score's
                                ; seven rows (the keys are sampled between)
