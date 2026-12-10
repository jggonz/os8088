; =============================================================================
; os8088 - apps/regulus/rrstnce.inc - THE STATION'S EQUATES (REGULUS-SPEC
; 19.13.4): the names the core (rrstnc.inc), the screens and the pages share
; - the pages' kinds and their protocol, the slots' codes, the roles and
; attributes, the two screen forms' layout words, the outline's edges.
; Equates only: no byte. (Included by STN, TLK and STC alike, RR_ABI
; 124-145: 19.13.3.)
; =============================================================================
K_UP    equ 48h                 ; st_arrow's scancodes (st_kpg, st_ktalk; the
K_DN    equ 50h                 ; keypad's with Num Lock on too, 19.12.2)
K_LT    equ 4Bh
K_RT    equ 4Dh
PGK_HELP    equ 1                   ; the pages' kinds (st_pgk): the tutorial...
PGK_TALK    equ 2                   ; ...or a CONVERSATION (rrtalk.inc)
RRPG_STATE  equ 10h             ; THE PAGES ASKED (st_pgrq, 19.13.4): bits 0-1
                                ;   the kind (PGK_*), 2-3 where they go back
RRPG_PIN    equ 20h             ;   to (0 the flight, 1 the hold, 2 the
RRPG_KEEP   equ 80h             ;   station), RRPG_STATE a talk out of STATE's
                                ;   talk block (else the run's backstory),
                                ;   RRPG_PIN opened by the arrival; RRPG_KEEP
                                ;   alone a new geometry under the pages
RRPGB_FLIGHT    equ 1           ; THE PAGES DONE (st_pgb): back to the flight
RRPGB_HOLD      equ 2           ;   (st_close), the hold or the station (st_open)
RRPGB_STATION   equ 3           ;   drawn afresh, or a talk's DOCK: the foot
RRPGB_DOCK      equ 4           ;   strip put back, the mode STATION
SHIP    equ RRST_RUN3 + RRR3_SHIP ; THE RUN BLOCK's ship record (STATE)
SL_GUN      equ 0               ; a slot's code (rrship.SL_*)
SL_ALT      equ 1
SL_UT1      equ 2
SL_UT2      equ 3
SL_SHIELD   equ 4
SL_PLANT    equ 5
SL_DRIVE    equ 6
SL_ARMOUR   equ 7
R_BG    equ 0
R_LAB   equ 1
R_VAL   equ 2
R_HULL  equ 3
R_FRM   equ 4
R_WARN  equ 5
R_MSN   equ 6
R_HOT   equ 7
R_DMG   equ 8
R_GREY  equ 9
A_GREY  equ 80h                 ; an attribute's grey flag (ink | paper << 4)
ST_PAPER0   equ 0               ; R_BG's colour in all three formats: the
LT_PW   equ 0       ; the panel's cells
LT_PN   equ 2       ; ...its text rows
LT_RX   equ 4       ; the right three quarters: x, width
LT_RW   equ 6
LT_RY1  equ 8       ; ...its rows end (from row 8)
LT_AX   equ 10      ; the grid area: x, y, w, h
LT_AY   equ 12
LT_AW   equ 14
LT_AH   equ 16
LT_DY   equ 18      ; the detail line's row and cells
LT_DN   equ 20
LT_TN   equ 22      ; the title's cells
LT_MX   equ 24      ; the cockpit's foot strip (SCR's message slot), view px
LT_MY   equ 26
LT_XM   equ 28      ; an outline's x in half pixels: x 2 (x 4 on Hercules)
LT_OUT  equ 30      ; the class record's outline word
LT_TY   equ 32      ; (19.14.5) BREATHING ROOM: the title's row (a blank row
LT_TR   equ 34      ; over it), the title's rule (0FFFFh none), the text
LT_Y0   equ 36      ; rows' first y (panel and right part), the detail
LT_DR   equ 38      ; line's rule (0FFFFh none), the gutter's top and height,
LT_G0   equ 40      ; the list's GAP rows over the detail panel (the rule's
LT_GH   equ 42      ; row, 19.18.13; PARTS' too), the view's height
LT_LG   equ 44
LT_VH   equ 46
LT_BK   equ 48      ; -> the blank strips (st_rules: x0, x1, y, h; 0FFFFh ends)
ST_TSTR equ 64                  ; the canvas's row: 32 CGA cells, 56 Hercules
AT_LAB  equ R_LAB | (R_BG << 4)
AT_VAL  equ R_VAL | (R_BG << 4)
AT_WARN equ R_WARN | (R_BG << 4)
AT_INV  equ R_BG | (R_VAL << 4)
AT_SEL  equ R_BG | (R_HOT << 4)
AT_TTL  equ R_BG | (R_LAB << 4)
AT_GSEL equ R_BG | (R_VAL << 4)     ; a GREYED line selected: solid black on
SE_P    equ 0                   ; db its polygon's bit (st_pbit)
SE_YLO  equ 2                   ; dw
SE_YHI  equ 4                   ; dw
SE_X    equ 6                   ; dd x, 16.16, half pixels
SE_DX   equ 10                  ; dd its step a row
ST_ESZ  equ 14
ST_NPOLY equ 8
ST_NEDGE equ 48
%macro ST_PNCHK 0               ; (a name of 7 a class in FS_PNAMES, the
    times -((st_pnames_end - st_pnames) != 7 * STN_NCLASS) db 0 ; tables'
%endmacro                       ; classes: a negative TIMES fails the build)

