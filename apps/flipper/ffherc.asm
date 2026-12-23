; =============================================================================
; os8088 - apps/flipper/ffherc.asm - Floppy Flipper's Hercules video module (part 3)
;
; 720x348 mono (FSXM_HERC) showing a centred 640x312 field: four banks of
; 8,192 bytes, 90 bytes a row (5 blank, 80 of picture, 5 blank), a row 4
; lines, 78 rows shown - so the ring's slack is 13 rows.
; Everything else is ff6845.inc, shared as SOURCE with the other 6845 card
; (FLIPPER-SPEC 5.9). MartyPC times this card cycle by cycle.
; =============================================================================

    cpu 8086
    bits 16
    org 0

%include "ffabi.inc"

FV_KIND     equ FFK_HERC
FV_RB       equ 90              ; ring bytes a row
FV_LEFT     equ 5               ; blank bytes before the picture
FV_RL       equ 4               ; lines a row
FV_LSH      equ 2
FV_ROWS     equ 78              ; rows shown (of the mode's 87)
FV_R7       equ 83              ; ...and the sync's row, moved up to centre them
FV_TLINES   equ 936             ; the table's lines on this card
FV_CRTC     equ 3B4h
FV_B0       equ 38              ; scan lines from the sync's start to the view's first
FV_SCAN     equ 370             ; scan lines a refresh
FV_R5       equ 2               ; R5 as the mode leaves it
FV_SLACK    equ 9               ; rows written before the wait (of 13)
FV_RH       equ 21              ; a roll frame's lines, and a blur frame's
FV_BH       equ 26
FV_HMAX     equ 13              ; steps of 4 to 24 lines are halved; the chase's
                                ; 28 is not (its 7 rows leave no room for a
                                ; second box: FLIPPER-SPEC 67.5)
FV_TOPG     equ 48              ; a box this near the view's top goes first
FV_ROWC     equ 2400            ; PIT counts a row is given (ffv_ahead)
FV_ROWL     equ 1200            ; ...and a loose thing over it
FV_ROWMIN   equ 1400            ; ...and the least it takes
FV_AHN      equ 2               ; rows a call of it
FV_VRPORT   equ 3BAh            ; bit 7 low: in the vertical sync
FV_VRBITS   equ 8080h
FV_REFP     equ 23465           ; a refresh: 93,860 clk (measured)

%include "ff6845.inc"
