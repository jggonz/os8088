; =============================================================================
; os8088 - apps/flipper/ffesca.inc - ESCAPEMENT's half of ffabi.inc
; (docs/FLIPPER-SPEC.md 112). Its FF_TABINC (ffesc.asm): the PLACES of the constants
; and the props its code reads. tools/ffesc.py reads these lines and fills each place;
; NOTHING HERE IS A TUNED VALUE.
; =============================================================================
; --- FFC_KONST ------------------------------------------------------------------
FFQ_SIZE    equ FFQ_N

; --- FFC_PROPS -------------------------------------------------------------------
    FFO WAIT, 8                 ; a place is a pair of dwords, 16.8: the shaft's
    FFO WAY, 2                  ; the scripted way: offset in the chunk of a pair of
    FFO WAYN, 2                 ; dwords a leg, a tenth of a second each; how many
    FFO COLS, 2
    FFO ROWS, 2
    FFO PAD, FFO_N & 1
FFO_SIZE    equ FFO_N

FFEV_LAST   equ FFEV_JACKPOT    ; (no events of its own yet)
