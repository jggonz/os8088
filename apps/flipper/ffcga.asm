; =============================================================================
; os8088 - apps/flipper/ffcga.asm - Floppy Flipper's CGA video module (part 2)
;
; 320x200 in four colours (FSXM_CGA320, mode 5's cyan, red and white): two
; banks of 8,192 bytes, 80 bytes a row, a row 2 lines. THE VIEW IS 96 ROWS -
; 192 lines, centred in the mode's 200 as the Hercules's field is in its 348
; (R6 and R7; FLIPPER-SPEC 49) - so the ring's slack is 6 rows and the view
; can gain 8 an image going up, where 100 rows shown left 2 and 4 and the
; ball outran the view.
; Everything else is ff6845.inc, shared as SOURCE with the other 6845 card
; (FLIPPER-SPEC 5.9). MartyPC times this card cycle by cycle.
; =============================================================================

    cpu 8086
    bits 16
    org 0

%include "ffabi.inc"

FV_KIND     equ FFK_CGA
FV_RB       equ 80              ; ring bytes a row
FV_LEFT     equ 0               ; blank bytes before the picture
FV_RL       equ 2               ; lines a row
FV_LSH      equ 1
FV_ROWS     equ 96              ; rows shown (of the mode's 100)
FV_R7       equ 110             ; ...and the sync's row, moved up to centre them
FV_TLINES   equ 600             ; the table's lines on this card
FV_CRTC     equ 3D4h
FV_B0       equ 42              ; scan lines from the sync's start to the view's first
FV_SCAN     equ 262             ; scan lines a refresh
FV_R5       equ 6               ; R5 as the mode leaves it
FV_SLACK    equ 6               ; rows the slack takes (512 bytes)
FV_RH       equ 13              ; a roll frame's lines, and a blur frame's
FV_BH       equ 16
FV_HMAX     equ 12              ; every step of the camera is halved, to 24
FV_TOPG     equ 32              ; a box this near the view's top goes first
FV_ROWC     equ 1150            ; PIT counts a row is given (ffv_ahead)
FV_ROWL     equ 1200            ; ...and a loose thing over it
FV_ROWMIN   equ 700             ; ...and the least it takes
FV_AHN      equ 4               ; rows a call of it
FV_VRPORT   equ 3DAh            ; bit 3 high: in the vertical sync
FV_VRBITS   equ 0008h
FV_REFP     equ 19908           ; a refresh: 79,630 clk (measured)

%include "ff6845.inc"
