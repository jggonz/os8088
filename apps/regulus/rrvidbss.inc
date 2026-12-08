; =============================================================================
; os8088 - apps/regulus/rrvidbss.inc - REGULUS RUN, the cockpit's Wave 7 bss
;
; %included into the bss lists of rrvid.asm (VIDH, VIDC) and rrvp.asm (VP),
; whose VVAR it uses: rrvidhud.inc's urgent instruments, the portraits and
; the comms (REGULUS-SPEC 13.3, 13.5). One list, so the three builds
; cannot drift apart.
; =============================================================================
VVAR vid_nurg, 1                ; the urgent instruments, first (RPH_NURG)
VVAR vid_hld, 1                 ; 1: RRV_V_HELD's pass - the message line is
                                ; the held screen's (REGULUS-SPEC 19.13)
VVAR vid_unk, 2                 ; the UTILITY NOTE last seen (RR_ABI 79, 13.3.4),
                                ; and the MISSILE WARNING's bit (13.3.5)
VVAR vid_ckey, 1                ; THE CONTACT TARGET and RANGE name: vid_tgt
                                ; | RRSI_FLAGS' NOTGT, LOCAL, FIELD (13.3)
VVAR vid_ukey, 6                ; ...what they show, as the last pass saw it
VVAR vid_upend, 1               ; ...and passes left to look at them
VVAR vid_gkey, 2                ; RRSX_GAUGE / GVAL as the last look saw them (13.3.1)
VVAR vid_gturn, 1               ; ...1: it redrew last pass, the next is the round robin's
VVAR vid_fill, 1                ; pages owed their FIRST PASS (bit 0, bit 1: vid_dfill)
VVAR vid_hitu, 2                ; the HIT lamp is held lit until this tick (13.3)
VVAR vid_artok, 1               ; REGULUS.ART is in TABLES (vid_artld)
VVAR vid_pfs, 1                 ; the wells show the portraits (0) or are blank (1)
VVAR vid_aok, 1                 ; ...and the panel's portraits are drawn
VVAR vid_aseg, 2                ; the page vid_anim draws (vid_atgt)...
VVAR vid_apg, 1                 ; ...its index (0, 1)
VVAR vid_a2, 1                  ; ...and the other page is live too
VVAR vid_adue, 2                ; the faces' clock: the next tick anything moves
VVAR vid_atk, 2                 ; the tick vid_anim last ran
VVAR vid_ast, 4                 ; each side's portrait in TABLES (own, target)
VVAR vid_vdir, 6                ; ...and each speaker's VOICE (own, target, the
                                ; COMPUTER's): the ART's, by pilot (21.8)
VVAR vid_apx, 4                 ; ...its card byte x
VVAR vid_apy, 4                 ; ...its screen row
VVAR vid_psh, 8                 ; [page][side][eyes, mouth]: the overlay shown
VVAR vid_pw, 4                  ; [side][eyes, mouth]: the overlay wanted
VVAR vid_agr, 4                 ; [side] a grimace until
VVAR vid_atn, 4                 ; [side] the pleased face until
VVAR vid_ablk, 4                ; [side] an idle move (a blink, a glance) until
VVAR vid_anx, 4                 ; [side] the next idle move
VVAR vid_aeye, 2                ; [side] the idle move's frame
VVAR vid_arng, 2                ; the cosmetic generator (vid_rng)
VVAR vid_tfe, 1                 ; vid_aface: the eyes' frame, the mouth's
VVAR vid_tfm, 1
VVAR vid_ccn, 1                 ; the COMM serial last seen
VVAR vid_cfn, 2                 ; RRST_FIGHTS last seen (a new fight: START)
VVAR vid_cspk, 1                ; the line up: 0 none, 1 own, 2 target, 3 computer
VVAR vid_tspk, 1
VVAR vid_cend, 2                ; ...until
VVAR vid_clast, 2               ; the last line's start
VVAR vid_ccd, RRA_NCOMM * 2     ; [code] its last line's start
VVAR vid_ccode, 1
VVAR vid_ch, 2                  ; the line's hash
VVAR vid_clp, 2                 ; the last pool spoken from, and its line
VVAR vid_cli, 1
VVAR vid_cser, 1                ; bumped a line: the message's key
VVAR vid_ctxt, RRSI_NOTEN + 2   ; the line, NUL-terminated
VVAR vid_dpsv, 4                ; vid_derive's two doors as assembled
VVAR vid_cown, 1                ; RRSI_CONS as the round robin last saw it (N6)
VVAR vid_ptg, 1                 ; RRSIF_NOTGT as the wells show it (N6)
VVAR vid_rrep, 2                ; vid_art's ROWS: rows still to copy, and r
VVAR vid_mseg, 2                ; MODELS: the art buffer's segment (13.2.1)
VVAR vid_dfm, 1                 ; vid_dfill: the console form is up
VVAR vid_d32, 10                ; vid_dec32: the digits, right to left
VVAR vid_fpsw, 1                ; vid_fpsio: 1 save, 0 restore
VVAR vid_fpss, 64               ; the metal under the FPS cells (13.2)
