; =============================================================================
; os8088 - apps/flipper/ffk640d.inc - 640K's MODEL STATE: KSim's fields, ffs_
; in front (FLIPPER-SPEC 73.2). Part of ffeng.asm's data when FF_TABLE is 2.
; Its snapshot first and in one run, FFE_TSNAP bytes from ffs_x - with the
; step's events, which tests/flipper/ffk2.py compares too. ffp_reset zeroes
; ffs_z0..ffs_z1. Words, but for the places, the score and the bank
; =============================================================================
FFE_TSNAP   equ ffs_ev + 2 * 8 - ffs_x  ; (the first eight events of a step)
ffs_z0:
ffs_x:      dd 0
ffs_y:      dd 0
ffs_vx:     dw 0
ffs_vy:     dw 0
ffs_state:  dw 0
ffs_timer:  dw 0
ffs_fp:     dw 0, 0, 0, 0
ffs_pch:    dw 0                ; the captive ball: height over its rest,
ffs_pcv:    dw 0                ; speed up (8.8)
ffs_bug_i:  dw 0
ffs_bug_on: dw 0
ffs_score:  dd 0
ffs_drops:  dd 0                ; 24 bits: chip i is up
ffs_gate:   dw 0                ; 0: the drive's door is shut
ffs_ball:   dw 0
ffs_mode:   dw 0
ffs_mode_t: dw 0
ffs_cards:  dw 0, 0, 0, 0, 0
ffs_lit:    dw 0
ffs_turbo:  dw 0
ffs_heat:   dw 0                ; (unsigned)
ffs_clip:   dw 0
ffs_progs:  dw 0
ffs_kb:     dw 0
ffs_found:  dw 0
ffs_dlit:   dw 0
ffs_kickback: dw 0
ffs_parts:  dw 0
ffs_bugn:   dw 0
ffs_t:      dd 0                ; (not the model's snapshot from here: the
ffs_nev:    dw 0                ; steps, and the step's events)
ffs_ev:     times 2 * FFP_MAXEV db 0
ffs_level:  dw 0                ; (always 0: the shared code asks)
ffs_leg:    dw 0
ffs_legn:   dw 0
ffs_path:   dw 0
ffs_bus_d:  dw 0
ffs_turns:  dw 0
ffs_bus_lock: dw 0
ffs_from_play: dw 0
ffs_drop_t: dw 0
ffs_fw:     dw 0, 0, 0, 0
ffs_fd:     dw 0, 0, 0, 0
ffs_fcap:   dw 0, 0, 0, 0
ffs_fside:  dw 0, 0, 0, 0
ffs_keys:   dw 0
ffs_lastkeys: dw 0
ffs_reg:    dw 0
ffs_nudge_cool: dw 0
ffs_hitdrop: dw 0
ffs_reverts: dw 0
ffs_pcup:   dw 0
ffs_bug_t:  dw 0
ffs_hot:    dw 0
ffs_chipn:  dw 0
ffs_fulls:  dw 0
ffs_xlit:   dw 0
ffs_extra:  dw 0
ffs_next_mode: dw 0
ffs_debug_n: dw 0
ffs_recalc: dw 0
ffs_pc_best: dw 0
ffs_save_t: dw 0
ffs_saved:  dw 0
ffs_fresh:  dw 0
ffs_tilt_m: dw 0
ffs_tilted: dw 0
ffs_last_bonus: dd 0
ffs_bonus_hold: dw 0
ffs_z1:
; ours, not the model's
ffk_at:     dd 0, 0             ; the captive ball's place now
ffk_vn:     dw 0
ffk_j:      dw 0
ffk_mul:    dw 0
ffk_bx1:    dw 0                ; the bank's last column + 1, 0 with no chip up
ffk_gx1:    dw 0                ; the door's, 0 when it is open
ffk_bl:     dw 0                ; the lower flippers' band: its first line
ffk_band:   db 0                ; the band the ball was in (KSim.band)
ffk_r:      db 0
ffk_k:      db 0
ffk_touch:  db 0
ffk_saver:  db 0
            db 0
