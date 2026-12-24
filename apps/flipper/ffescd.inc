; =============================================================================
; os8088 - apps/flipper/ffescd.inc - ESCAPEMENT's MODEL STATE: ESim's fields, ffs_ in
; front (FLIPPER-SPEC 113); what every table has is the engine's (ffstate.inc). In
; its code's image. Words, but for the ring and what is ours.
; =============================================================================
    align 2, db 0
ffx_z0:                         ; zeroed by a new game (FFTH_Z0)
ffs_timer:  dw 0
ffs_clip:   dw 0
ffs_charge: dw 0                ; steps the shaft has been wound
ffs_leg:    dw 0
ffs_legn:   dw 0
ffs_seg:    dw 0                ; the rail: the segment, the place on it (8.8), the
ffs_s:      dw 0                ; speed up it (5.11 a step), the blade (0 left)
ffs_v:      dw 0
ffs_points: dw 0
ffs_fz_st:  dw 0                ; what a freeze stopped
ffs_fz_t:   dw 0
ffs_fz_clip: dw 0
ffs_path:   dw 0                ; the carried path: 0 the launch, 1 under the machine
ffs_well:   dw 0                ; the catch: 1 it will spring, 2 time will turn back
ffs_phase:  dw 0                ; the pendulum, 65,536 there and back
ffs_gate:   dw 0                ; 0: the latch is across the left drop
ffs_drops:  dw 0                ; bit i: mouse i is up
ffs_nudge_cool: dw 0
ffs_rh:     dw 0                ; the ring: where the next place goes, how many there
ffs_rn:     dw 0                ; are, how many are still to be gone back through
ffs_rl:     dw 0
ffs_ball:   dw 0
ffs_night:  dw 0
ffs_back:   dw 0                ; turns back held
ffs_dest:   dw 0                ; the lever last struck
ffs_song:   dw 0                ; 1 + the song that plays
ffs_pick:   dw 0
ffs_saved:  dw 0
ffs_cool:                       ; six clocks that only cool down (ffz_clocks), tenths
ffs_save_t: dw 0
ffs_hunt_t: dw 0
ffs_stroke_t: dw 0
ffs_hoot_t: dw 0
ffs_board_t: dw 0
ffs_bird_t: dw 0
ffs_song_t: dw 0
ffs_latch_t: dw 0
ffs_mice_t: dw 0
ffs_slip_t: dw 0
ffs_mid_t:  dw 0
ffs_tenth:  dw 0                ; steps to the next tenth of a second
ffs_hunt:   dw 0
ffs_still:  dw 0                ; tenths a loose ball has lain where nothing holds it
ffs_tilt_m: dw 0
ffs_did:    dw 0, 0, 0, 0, 0    ; each job's count
ffs_levs:   dw 0
ffs_done:   dw 0
ffs_hour:   dw 0
ffs_ask:    dw 0
ffs_strokes: dw 0
ffs_mid:    dw 0
ffz_tl1:                        ; (to here the step's snapshot, for the host)
ffs_keys:   dw 0
ffs_lastkeys: dw 0
ffs_reverts: dw 0
ffz_px:     dd 0                ; time turned back: where a leg set out from, and
ffz_py:     dd 0                ; a step of it
ffz_dx:     dd 0
ffz_dy:     dd 0
ffs_ring:   times 2 * FFZ_RING dw 0 ; a place every fourth step
ffx_z1:
; ours, not the model's
ffz_night:  dw 0                ; the night's numbers (ESim.row), FFZN_*
ffz_at:     dd 0, 0             ; a place being worked out
ffz_i:      dw 0
ffz_hit:    dw 0
ffz_bl:     dw 0                ; the lower flippers' band: its first line
ffz_bh:     dw 0                ; ...and its last
ffz_band:   db 0                ; the band the ball was in (ESim.band)
ffz_r:      db 0
; the frame's
ffz_dr:     dd 0, 0             ; where the ball is drawn, when that is not where it is
ffz_vo:     dw 0                ; ffz_view's: a display's distance, and its line
ffz_vq:     dw 0
ffz_vl:     dw 0                ; ...and the steps until the ball is let go
ffz_look:   db 0, 0             ; the CGA's colours as last told
ffz_pl:     times FFPL_Q db 0   ; what the VGA's module is told (FFPL_*), and in it what
ffz_fr:     times FFZ_NST db 0  ; every card shows by the state: the frames,
ffz_lm:     times FFZ_NLG db 0  ; the lamps, a bit each,
ffz_lw:     dw 0                ; and those that are white
    times FFPL_ZSIZE - FFPL_WHITE - 2 db 0
ffz_mf:     times FFZ_NCYC db 0 ; the runs in step with the music (FFPL_MF)
    times FFZ_NCYC % 2 db 0
%if ffz_fr - ffz_pl != FFPL_FR || ffz_lm - ffz_pl != FFPL_ON || ffz_lw - ffz_pl != FFPL_WHITE
 %error "ffz_pl is not FFPL_*"
%endif
    align 2, db 0
