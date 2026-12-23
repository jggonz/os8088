; =============================================================================
; os8088 - apps/flipper/ffescd.inc - ESCAPEMENT's words: the model's, zeroed by a
; new game, and its frame's.
; =============================================================================
    align 2, db 0
ffx_z0:
ffz_at:     dd 0, 0             ; where the leg after this one begins
ffz_n:      dw 0                ; legs begun
ffz_left:   dw 0                ; steps this one has left
ffx_z1:
ffz_dr:     dd 0, 0             ; where the ball is drawn, when that is not where it is
ffz_pl:     times FFPL_Q db 0   ; what the VGA's module is told (FFPL_*, no lamps)
    align 2, db 0
