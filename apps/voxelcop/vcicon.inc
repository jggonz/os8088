; =============================================================================
; os8088 - apps/voxelcop/vcicon.inc
;
; VoxelCopter's 16x16 desktop icon (SPEC.md 20.2): side-view helicopter.
; 16 mask words followed by 16 data words, bit 15 leftmost.
; =============================================================================
    dw 0x0000, 0x3FFE, 0x3FFE, 0x3FFE
    dw 0xEFFC, 0xFFFE, 0xFFFF, 0xFFFF
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xE7FF
    dw 0x0FFF, 0x0FFF, 0x0FFE, 0x0000
    dw 0000000000000000b
    dw 0000000000000000b
    dw 0001111111111100b
    dw 0000000011000000b
    dw 0000001111110000b
    dw 0100011110011000b
    dw 0110011100001100b
    dw 0111111100001110b
    dw 0111111111111110b
    dw 0110011111111110b
    dw 0100001111111100b
    dw 0000000100010000b
    dw 0000000100010010b
    dw 0000011111111100b
    dw 0000000000000000b
    dw 0000000000000000b
