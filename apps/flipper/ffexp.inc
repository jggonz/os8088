; =============================================================================
; os8088 - apps/flipper/ffexp.inc - THE ENGINE'S NAMES A TABLE'S CODE MAY USE
; (FLIPPER-SPEC 85), each known in a table file BY ITS NUMBER: its place in this
; list, from 0. tools/fftlink.py reads it for both sides; nothing assembles it.
;
; APPEND-ONLY. A new name goes at the end. None is moved, renamed to mean another
; thing, or taken out: a table file made before would be linked to its neighbour.
; One that nothing uses any more stays, and its label with it in the engine.
; =============================================================================
; --- the link block, the card, the verbs
    FFX ffe_k, ffe_l, ffe_nfl2, ffe_set, ffe_vv, ffth
; --- the model every table has (ffstate.inc), and what the chunks hold
    FFX ffo, ffq, ffs_ev, ffs_fside, ffs_hitdrop, ffs_level
    FFX ffs_nev, ffs_reg, ffs_score, ffs_state, ffs_t, ffs_tilted
    FFX ffs_vx, ffs_vy, ffs_x, ffs_y
; --- the physics: its procs and its words
    FFX ffp_add, ffp_at, ffp_bounce, ffp_busy, ffp_cell, ffp_ckey
    FFX ffp_clamp, ffp_clean, ffp_cxrow, ffp_dir64, ffp_dragm, ffp_dx
    FFX ffp_dy, ffp_emit, ffp_fany, ffp_fband, ffp_flipper_hit, ffp_flippers_move
    FFX ffp_fsz, ffp_here, ffp_herel, ffp_key, ffp_m, ffp_mfast0
    FFX ffp_mfast1, ffp_mfastw, ffp_mn, ffp_move, ffp_near, ffp_norm
    FFX ffp_nx, ffp_ny, ffp_patch, ffp_r, ffp_r14, ffp_r160
    FFX ffp_r8, ffp_rc, ffp_rcl, ffp_region, ffp_rkey, ffp_sb1
    FFX ffp_sg0, ffp_sg1, ffp_take, ffp_tdue0, ffp_tleft, ffp_vdirty
    FFX ffp_x0, ffp_y0
; --- the frame's
    FFX ffe_attr, ffe_bcy, ffe_blinkn, ffe_btog, ffe_cam, ffe_cdir
    FFX ffe_clip, ffe_clipk, ffe_clipq, ffe_clipwant, ffe_clk, ffe_csong
    FFX ffe_dage, ffe_dheld, ffe_dleft, ffe_dpend, ffe_dpose, ffe_dres
    FFX ffe_drv, ffe_dscore, ffe_dshift, ffe_dsig, ffe_due, ffe_dwait
    FFX ffe_field, ffe_flact, ffe_flon, ffe_fmt, ffe_hi, ffe_hide
    FFX ffe_inview, ffe_ka, ffe_kind, ffe_kmap, ffe_long, ffe_msg
    FFX ffe_msgf, ffe_msgt, ffe_mus, ffe_mwl, ffe_newgame, ffe_nspr
    FFX ffe_ownfx, ffe_pdirty, ffe_pdrops, ffe_pitl, ffe_pose, ffe_posed
    FFX ffe_ppit, ffe_psubs, ffe_pt, ffe_ptru, ffe_queue, ffe_rate
    FFX ffe_robj, ffe_rot, ffe_rot4, ffe_rot6, ffe_setpose, ffe_sfx
    FFX ffe_shown, ffe_skillpic, ffe_subs, ffe_wcn, ffe_wnow, ffe_yline
    FFX ffe_zone
; --- the test build's (FF_TEST), numbered behind all of the others
    FFXT ffe_tlist, ffe_bmy, ffs_fp
