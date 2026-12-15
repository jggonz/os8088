; =============================================================================
; os8088 - apps/duke3d/dukeicon.inc
;
; DUKE3D's 16x16 desktop icon (SPEC.md 20.2): radiation trefoil emblem.
; 16 mask words followed by 16 data words, bit 15 leftmost.
; =============================================================================
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF
    dw 1111111111111111b
    dw 1000000000000001b
    dw 1001110000111001b
    dw 1011110000111101b
    dw 1011111001111101b
    dw 1011110000111101b
    dw 1000000110000001b
    dw 1000001111000001b
    dw 1000001111000001b
    dw 1000000110000001b
    dw 1000001111000001b
    dw 1000011111100001b
    dw 1000111111110001b
    dw 1000011111100001b
    dw 1000000000000001b
    dw 1111111111111111b
