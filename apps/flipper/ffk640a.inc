; =============================================================================
; os8088 - apps/flipper/ffk640a.inc - 640K's half of ffabi.inc
; (docs/FLIPPER-SPEC.md 72). Its FF_TABINC (ffk640.asm): the PLACES of
; the constants and the props its code reads, its states and its events.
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
    FFQ STEPS_TURBO
    FFQ PARTS0
    FFQ SERVE_T, BONUS_T, BONUS_MIN
    FFQ DROP_RESET, SAVE_T, MODE_T, KB_VY, KB_VX
    FFQ G_LANE, WIND, WIND_T, SPK_V, BUG_V, E_PC, PC_BALL, PC_S
    FFQ BUS_V, BUS_TURNS, DROP_V, BOOT_T, BUG_T, BUG_BACK, BUG_PART
    FFQ HOLD_VIDEO, HOLD_DISK, HOLD_HALT, HOLD_MEMFULL, HOLD_BOOT, HOLD_PARITY
    FFQ HEAT_MAX, HEAT_DN
    FFQA HEAT_UP, 4
    FFQA HOT_DN, 4
    FFQA PC_LIFT, 13
    FFQA PC_STEP, 4
    FFQA LAUNCH_LEGS, 8 * 3     ; [steps, dx, dy] a leg...
    FFQA LOAD_LEGS, 3 * 3
FFQ_SIZE    equ FFQ_N
FFK_LEGSZ   equ 6

; --- FFC_PROPS -------------------------------------------------------------------
    FFO CHIP, FFH_SIZE          ; ONE chip's patch (its place 0: see CHIPX)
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
    FFO PAD, FFO_N & 1
FFO_SIZE    equ FFO_N           ; ...then the two patches' bytes

; --- its sprites, in this order on every card (FLIPPER-SPEC 81) ------------------
FFKS_CHIP   equ 4               ; after the flippers: 24 chips
FFKS_BOX    equ 28              ; the boxes every card has:
FFKB_CAP    equ 0               ; three caps
FFKB_SLING  equ 3
FFKB_SPEAKER equ 4
FFKB_SWITCH equ 5
FFKB_DOOR   equ 6
FFKB_DISK   equ 7
FFKB_HEAD   equ 8
FFKB_ANYKEY equ 9
FFKB_KEYH   equ 10
FFKB_KEYA   equ 11
FFKB_TURBO  equ 12
FFKB_N      equ 13
FFKS_LOOSE  equ 41              ; two a slot:
FFKO_BUG    equ 0
FFKO_CARD   equ 1
FFKO_PART   equ 2
FFKO_CHIP   equ 3
FFKO_PC     equ 4               ; the captive ball
FFKO_N      equ 5
FFKS_LAMP   equ 51              ; the CGA's and the Hercules's lamps:
FFKL_LEVEL  equ 0               ; 15 (slot x 3 + level - 1)
FFKL_WANT   equ 15              ; 5
FFKL_PARTS  equ 20              ; 9
FFKL_OP     equ 29              ; 5
FFKL_PROG   equ 34              ; 5
FFKL_DRIVE  equ 39
FFKL_BOOT   equ 40
FFKL_HEAT   equ 41              ; 7
FFKL_EXTRA  equ 48
FFKL_SIGN   equ 49
FFKL_SAVE   equ 50
FFKL_DRIVEIN equ 51             ; (DRIVE's other arrow, in the drive's open top)
FFKL_FAN    equ 52              ; (three poses)
FFKL_N      equ 53

; --- the loose pictures' numbers ---------------------------------------------------
FFKX_BUG    equ 0               ; by twos: e ne se s w sw
FFKX_SQUASH equ 12              ; ...squash, puff, fixed, hole
FFKX_CARD   equ 16              ; five
FFKX_PART   equ 21              ; part, spark
FFKX_CHIP   equ 23              ; up, tilt, tilted left, bits; and for an odd
FFKX_ODD    equ 4               ; ...column the same again (its x is not a
FFKX_N      equ 31              ; whole byte's)

; --- the engine's part of FFC_FLIP (FFBK_PLAY): THE PLAY LISTS -----------------------
FFKQ_CAP    equ 0               ; a list by VIDEO's level (0, 1, 2 up): pairs of
FFKQ_SLING  equ 1               ; bytes - a pose, the model's steps it stays -
FFKQ_SPEAKER equ 2              ; to 0FFh, its end, or 0FEh: over again
FFKQ_SWITCH equ 3
FFKQ_SWLIT  equ 4
FFKQ_DOOR   equ 5
FFKQ_DISK   equ 6
FFKQ_DISKOUT equ 7
FFKQ_HEAD   equ 8
FFKQ_PRESS  equ 9               ; the bar goes down
FFKQ_ANYKEY equ 10
FFKQ_KEY    equ 11
FFKQ_FAN    equ 12
FFKQ_BUGHIT equ 13
FFKQ_CARD   equ 14              ; (its poses: which of FFKY_CARDY)
FFKQ_PART   equ 15              ; (...of FFKY_PARTY; 2 the spark)
FFKQ_CHIP   equ 16
FFKQ_N      equ 17
FFKY_SEQ    equ 0               ; FFKQ_N x 3 words, offsets from FFBK_PLAY's
%assign FFKY_AT 6 * FFKQ_N
%macro FFKY 2
FFKY_%1 equ FFKY_AT
 %assign FFKY_AT FFKY_AT + %2
%endmacro
    FFKY BUG, 13 * 3 * 5        ; a place, and a third and two thirds of the way
                                ; on: byte picture, words x, card line
    FFKY CARDX, 5 * 2
    FFKY CARDY, 8 * 2           ; line 58, 72, then by level: past its lamp, at it
    FFKY PARTX, 9 * 2
    FFKY PARTY, 3 * 2
    FFKY CHIPX, 8 * 2
    FFKY CHIPY, 3 * 2
    FFKY SEAT, 2                ; byte: the disk's picture in the drive
    FFKY PCX, 2                 ; the captive ball's x, and its frames as it
    FFKY PCFR, 16               ; rolls up: sixteen, a turn
    FFKY WAKES, 13 * 2          ; a run of the palette: the card that wakes it,
                                ; its level (0: always awake)
FFKY_SIZE   equ FFKY_AT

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
FFK_STEPS   equ 4               ; the model's steps a frame (STEPS), and in Turbo
FFK_TURBO   equ 5               ; (STEPS_TURBO)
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

; --- its songs by number (k640/music/kmusic.py's SONGS), and the effects no event has:
; FFC_SFX's pairs behind the events', after the engine's flipper keys -----------------
FFKM_MAIN   equ 0
FFKM_PROG   equ 1               ; a program's: + n - 1
FFKM_BOOT   equ 6
FFKM_CARD   equ 7               ; (a sting)
FFKM_ATTRACT equ 16
FFKE_POST   equ 3
FFKE_BUSSTEP equ 4
FFKE_BUGSTEP equ 5
FFKE_HEADSTEP equ 6
FFKE_DISKSPIN equ 7
FFKE_BONUS  equ 8
%if FFKM_PROG != FFKP_DEBUG
 %error "a program's number is its song's"
%endif
FFK_HANG    equ 91              ; sub-ticks: HLT's clip, 1.67 s

; --- the displays' pages (k640/clips/kscenes.json's, by its names; FLIPPER-SPEC
; 86), in the order the file has them; a card's three, a program's five run on ------
%assign FFWP_K 0
%macro FFWP 1-*
 %rep %0
FFWP_%1 equ FFWP_K
  %assign FFWP_K FFWP_K + 1
  %rotate 1
 %endrep
%endmacro
    FFWP ANYKEY, ONBUS, LASTSTOP
    FFWP VIDEO1, VIDEO2, VIDEO3, SOUND1, SOUND2, SOUND3, MEMORY1, MEMORY2, MEMORY3
    FFWP DISK1, DISK2, DISK3, TURBO1, TURBO2, TURBO3, CARDFULL, NEEDPARTS
    FFWP LOAD1, LOAD2, LOAD3, LOAD4, LOAD5, RUN1, RUN2, RUN3, RUN4, RUN5
    FFWP TOTAL, PROGEND, SYSDISK, BOOTRUN, MEMORY, TURBO, HOT, PC, BUG, SWITCH, SHUT
    FFWP NEXT, DRIVELIT, FINDPARTS, STATUS, HLTLIT, EXTRA, SAVED, WARN, PARITYP
    FFWP BONUS, OVER, HIGH, NEWHIGH, ATITLE, ATKEY, ATPLAY, ATHELP
; ...and the values they show: numbers of four bytes, of two, words
FFWV_SCORE  equ 080h
FFWV_HIGH   equ 081h
FFWV_TOTAL  equ 082h
FFWV_POINTS equ 083h
FFWV_BALL   equ 084h
FFWV_KB     equ 085h
FFWV_SECS   equ 086h
FFWV_HEAT   equ 087h
FFWV_LEFT   equ 088h
FFWV_NEXT   equ 089h
FFWV_CHIPS  equ 08Ah
FFWV_SLOTS  equ 08Bh
FFWV_PAST   equ 08Ch
FFWV_MULT   equ 08Dh
FFWV_N      equ 08Eh
FFWV_BALLX  equ 08Fh
FFWV_STEP   equ 090h
FFWV_BALLS  equ 091h            ; (a game's: the options)
FFWV_CARD   equ 092h            ; (words from here)
FFWV_PROGRAM equ 093h
FFWV_OP     equ 094h
FFWV_S      equ 095h
FFWV_VWORD  equ 096h            ; what a VIDEO card has brought, by the machine's
FFWV_LITWORD equ 097h           ; SWITCH LIT, if it came with the bug
FFWV_ENOUGH equ 098h            ; 640K IS ENOUGH, while the best is the table's own
