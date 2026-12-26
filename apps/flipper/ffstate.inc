; =============================================================================
; os8088 - apps/flipper/ffstate.inc - WHAT EVERY TABLE'S MODEL HAS, which the
; engine's own physics, camera and frame read and write (FLIPPER-SPEC 84). In the
; engine; a table's own words are in its image. ffp_reset zeroes both.
; =============================================================================
ffs_z0:
ffs_x:      dd 0                ; the ball: 16.8, square units
ffs_y:      dd 0
ffs_vx:     dw 0
ffs_vy:     dw 0
ffs_level:  dw 0                ; the map it is on (0 the floor)
ffs_state:  dw 0                ; FFST_*, or the table's own from there on
ffs_fp:     dw 0, 0, 0, 0       ; the flippers: place, speed, direction, side
ffs_fw:     dw 0, 0, 0, 0       ; struck, a capped stroke's rate
ffs_fd:     dw 0, 0, 0, 0
ffs_fside:  dw 0, 0, 0, 0
ffs_fcap:   dw 0, 0, 0, 0
ffs_score:  dd 0
ffs_t:      dd 0                ; steps
ffs_reg:    dw 0                ; the region the ball is over
ffs_tilted: dw 0
ffs_hitdrop: dw 0               ; the drop target the last move met
ffs_nev:    dw 0                ; the step's events
ffs_ev:     times 2 * FFP_MAXEV db 0
ffs_z1:
