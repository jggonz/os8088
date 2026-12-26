; =============================================================================
; os8088 - apps/flipper/ffehd.inc - EVENT HORIZON'S own words: its model's state
; (Sim's fields; what every table has is the engine's, ffstate.inc), then its
; half of the frame's. In its code's image.
; =============================================================================
    align 2, db 0
ffx_z0:                         ; zeroed by a new game (FFTH_Z0)
; --- the model's state (ffsim.Sim's fields). Its snapshot first, in the
; model's order: x, y, vx, vy, level, state, fp[3], score, drops, gate, ball,
; mode, locks, mult. ffp_reset zeroes ffs_z0..ffs_z1
ffs_drops:  dw 0
ffs_gate:   dw 0
ffs_ball:   dw 0
ffs_mode:   dw 0
ffs_locks:  dw 0
ffs_mult:   dw 0
ffs_timer:  dw 0
ffs_drop_t: dw 0
ffs_keys:   dw 0
ffs_lastkeys: dw 0
ffs_charge: dw 0
ffs_cool_hole: dw 0
ffs_cool_worm: dw 0
ffs_worm_to: dw 0
ffs_hole_serve: dw 0
ffs_ejects: dw 0
ffs_spin_v: dw 0, 0
ffs_spin_a: dw 0, 0
ffs_moon:   dw 0
ffs_nudge_cool: dw 0
ffs_reverts: dw 0
ffs_lanes:  dw 0
ffs_lock_lit: dw 0
ffs_hole_lit: dw 0
ffs_mode_t: dw 0
ffs_next_mode: dw 0
ffs_kickback: dw 0
ffs_save_t: dw 0
ffs_tilt_m: dw 0
ffs_orb_side: dw 0
ffs_orb_t:  dd 0
ffs_last_orbit: dw 0
ffs_bonus:  dw 0
ffs_last_bonus: dd 0
ffs_bonus_hold: dw 0
ffs_skill_t: dw 0
ffs_skill_lane: dw 0
ffs_hawk:   dw 0
ffs_saved:  dw 0               ; 1: this ball was served by a ball save
ffs_fin:    dw 0                ; THE SINGULARITY (FLIPPER-SPEC 94): 0 none, 1 to 3
                                ; the probe in play or next, 4 its total
ffs_fin_v:  dd 0                ; what the open hole pays now; at 4, the total
ffs_fin_s0: dd 0                ; the score as the third lock found it
    align 2, db 0
ffx_z1:
ffe_wantm:  db 0, 4, 0, 6, 10, 15
ffe_wantl:  db 19, 17, 18, 0FFh, 43, 0FFh, 3, 4, 5, 0FFh, 13, 14, 15, 16, 0FFh
            db 19, 17, 18, 43, 0FFh
; the lamps a mode wants (sim/ffui.js objective): Time Dilation and Lights
; Out the ramp and the orbits, Gravity Shift the hole, Hawking Radiation the
; bumpers, Spaghettification the stand-ups; the Singularity the ramp, the orbits
; and the hole
; THE DISK'S OTHER COLOURS, the finale's (FFVP_CYC): sixteen, as the DAC takes them
ffe_cold:   db 58, 63, 63, 44, 60, 63, 24, 48, 63, 10, 28, 58, 14, 10, 44, 16, 4, 30
            db 11, 2, 20, 8, 1, 14, 7, 1, 12, 8, 1, 14, 11, 2, 20, 16, 4, 30
            db 14, 10, 44, 10, 28, 58, 24, 48, 63, 44, 60, 63
    align 2, db 0
ffe_finpl:  dd 150 * 256, 240 * 256 ; where the camera is sent between two probes: line
                                ; 200, which a view coming from below has 50 lines down
                                ; it - its top above the upper display's (FLIPPER-SPEC
                                ; 94.2). x, y: square units, 16.8
ffp_was:    dw 0
ffp_kk:     dw 0
ffp_arg:    dw 0
ffp_mul:    dw 0
ffp_mband:  dw 0, 0             ; the lines the moon's eight places cover
ffe_plrel:  dw 0                ; the charge the plunger was let go at
                                ; (ffphys.inc), until its way back is shown
ffe_plt:    dw 0                ; ...and that step
    align 2, db 0
ffx_f0:                         ; zeroed by a launch (ffx_init)
ffe_wl:     times 8 db 0        ; the wanted shot's lamps, as the last walk had
ffe_wln:    db 0, 0             ; them
ffe_wput:   db 0                ; images running a full walk has been put
                                ; off (ffe_props: FFE_LMAX at most)
ffe_lonly:  db 0                ; ffe_props: a long image, the blink alone
ffe_oq:     db 0                ; the props' loop: only those that count
ffe_spi:    db 0FFh, 0FFh       ; the spinners' sprites, the hole's
ffe_holes:  db 0FFh
ffe_pli:    db 0FFh             ; the plunger's sprite
ffe_scn:    db 0                ; frames a scoop is shown sprung (FFJD_C)
ffe_sci:    db 0FFh, 0FFh       ; the scoops' sprites
ffe_flmin:  dw 0                ; the step the first flash ends
ffe_ol:     times FFE_NS db 0   ; the props that are not lamps
ffe_oln:    db 0
ffe_wlate:  dw 0                ; walks put off
ffe_evc:    times FFEV_LAST + 1 db 0 ; what an event's code reaches (ffe_sfxev)
ffe_lspr:   times FFJ_NLAMP db 0FFh ; each lamp's sprite
ffe_litp:   times FFJ_NLAMP db 0FFh ; ...and its answer at the last walk
ffe_bk:     db 0                ; the blink's phase
ffe_sig:    dw 0                ; the hash of what the poses read
ffe_bkt:    dw 0                ; the step the blink last turned at
ffe_lit:    times FFJ_NLAMP db 0 ; the lamps (ffe_lamps)
ffe_fl:     times FFJ_NLAMP dw 0 ; ...until this step
ffe_pact:   db 0                ; a struck prop is counting its frames down
    align 2, db 0
ffe_cy:     times FFCY_SIZE db 0 ; what the disk's cycle was last told (ffe_disk)
ffe_sptr:   dw 0, 0, 0, 0       ; ffe_skillpic: the three cells, the arrow
ffe_spic:   times 128 db 0      ; ...and the eight rows it sends
ffx_f1:
