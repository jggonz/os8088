; =============================================================================
; os8088 - apps/doom/doomicon.inc
;
; DOOM's 16x16 desktop icon (SPEC.md 20.2): space marine helmet visor.
; 16 mask words followed by 16 data words, bit 15 leftmost.
; =============================================================================
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF
    dw 1111111111111111b
    dw 1000000000000001b
    dw 1000011111100001b
    dw 1000111111110001b
    dw 1001110000111001b
    dw 1001100000011001b
    dw 1011101111011101b
    dw 1011101111011101b
    dw 1011100000011101b
    dw 1001111111111001b
    dw 1001101001011001b
    dw 1000110110110001b
    dw 1000011111100001b
    dw 1000001111000001b
    dw 1000000000000001b
    dw 1111111111111111b
