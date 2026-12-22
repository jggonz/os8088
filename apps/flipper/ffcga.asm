; =============================================================================
; os8088 - apps/flipper/ffcga.asm - Floppy Flipper's CGA video module (part 2)
;
; 320x200 in four colours (FSXM_CGA320, mode 5's cyan, red and white): two
; banks of 8,192 bytes, 80 bytes a row, a row 2 lines, 100 rows shown - so the
; ring's slack is 2 rows.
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
FV_ROWS     equ 100             ; rows shown
FV_TLINES   equ 600             ; the table's lines on this card
FV_CRTC     equ 3D4h
FV_B0       equ 38              ; scan lines from the sync's start to the view's first
FV_SCAN     equ 262             ; scan lines a refresh
FV_R5       equ 6               ; R5 as the mode leaves it
FV_SLACK    equ 2               ; rows the slack takes (192 bytes)
FV_RH       equ 13              ; a roll frame's lines, and a blur frame's
FV_BH       equ 16
FV_TOPG     equ 32              ; a box this near the view's top goes first
FV_VRPORT   equ 3DAh            ; bit 3 high: in the vertical sync
FV_VRBITS   equ 0008h
FV_REFP     equ 19908           ; a refresh: 79,630 clk (measured)

%include "ff6845.inc"
