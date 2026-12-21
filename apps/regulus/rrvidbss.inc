; =============================================================================
; os8088 - apps/regulus/rrvidbss.inc - REGULUS RUN, VID's SHARED bss
;
; %included into the bss of rrvid.asm (VIDH, VIDC) and rrvp.asm (VP): every
; var the three builds share, in ONE order, and the macros that lay them out
; (REGULUS-SPEC 7.5.1, 13). One list, so the three builds cannot drift apart
; - and THE SAME OFFSETS: VVAR lays a shared var from VID_B0, the BASE
; build's (rrvid's) own image end, which the Makefile hands VIDC and VP as
; VID_BSS0 (rrdelta.py --bss0), so a shared var has one address in all
; three and the deltas carry no address step for it. A build's OWN vars
; follow the include as VVARF, in groups VFMT opens (a group stays
; contiguous): each into the gap between this build's image end and VID_B0
; while it fits there (first fit, in order), else after the shared vars.
; The module closes with VFCLOSE and RR_MODULE_END VID_BSSN. A build longer
; than the base lays its shared vars at its own end (VID_B0 = VID_E):
; correct, only a larger delta.
; =============================================================================
%ifndef VID_BSS0
 %assign VID_BSS0 0
%endif
VID_E       equ rr_image_end - rr_hdr
VID_B0      equ VID_E + (VID_BSS0 - VID_E) * (VID_BSS0 > VID_E)
VID_GAP     equ VID_B0 - VID_E
%assign VB 0                        ; the shared vars' bytes so far
%assign VID_FG 0                    ; own groups so far
%assign VID_FN 0                    ; ...and the open one's bytes
VID_FL1     equ 0                   ; (group g: VID_FL bytes in the gap and
VID_FH1     equ 0                   ; VID_FH after the shared vars before it)
%macro VVAR 2
%1 equ rr_hdr + VID_B0 + VB
 %assign VB VB + (%2)
%endmacro
%macro VFCLOSE 0                    ; (the open group's size, fit and place)
 %if VID_FG
  %assign VID_FGN VID_FG + 1
VID_FS%[VID_FG] equ VID_FN
VID_FF%[VID_FG] equ ((VID_FL%[VID_FG] + VID_FS%[VID_FG]) <= VID_GAP)
VID_FA%[VID_FG] equ VID_FF%[VID_FG] * (VID_E + VID_FL%[VID_FG]) + (1 - VID_FF%[VID_FG]) * (VID_B0 + VID_SHN + VID_FH%[VID_FG])
VID_FL%[VID_FGN] equ VID_FL%[VID_FG] + VID_FF%[VID_FG] * VID_FS%[VID_FG]
VID_FH%[VID_FGN] equ VID_FH%[VID_FG] + (1 - VID_FF%[VID_FG]) * VID_FS%[VID_FG]
 %endif
%endmacro
%macro VFMT 0                       ; an own group opens
 VFCLOSE
 %assign VID_FG VID_FG + 1
 %assign VID_FN 0
%endmacro
%macro VVARF 2
%1 equ rr_hdr + VID_FA%[VID_FG] + VID_FN
 %assign VID_FN VID_FN + (%2)
%endmacro
%macro VID_BSSEND 0                 ; the module's last line: the bss's size
 VFCLOSE
VID_SHN     equ VB
 %assign VID_FGN VID_FG + 1
    RR_MODULE_END VID_B0 - VID_E + VID_SHN + VID_FH%[VID_FGN]
%endmacro

VVAR vid_fsi, FSI_SIZE          ; the kernel's FSI_* block
VVAR vid_ph, 2                  ; the panel's header (rrpanel.inc), 0 = none
VVAR vid_pps, 1                 ; pixels a byte as a shift
VVAR vid_bpp, 1                 ; bits a pixel (1: the masks' arithmetic)
VVAR vid_glf, 1                 ; the glyphs came
VVAR vid_sbw, 2                 ; the scanner's save box, bytes a row
VVAR vid_y, 2
VVAR vid_x, 2
VVAR vid_cnt, 2
VVAR vid_lx, 2
VVAR vid_ly, 2
VVAR vid_tn, 2                  ; a field's cells
VVAR vid_tch, 1                 ; a field: a cell changed
VVAR vid_r, 2
VVAR vid_rr, 1                  ; the round robin: the next to look at first
VVAR vid_fon, 1
VVAR vid_clean, 1               ; instruments checked since the copy moved
VVAR vid_ni, 1
VVAR vid_left, 1
VVAR vid_ii, 1                  ; the one being looked at (a probe reads it)
VVAR vid_ib, 2                  ; the first record
VVAR vid_isp, 2                 ; the round robin's record...
VVAR vid_icp, 2                 ; ...and its cache
VVAR vid_msg, 1                 ; the message's number (vid_derive)
VVAR vid_malm, 1                ; (15.5.1) the slot drawn in the ALARM combo
VVAR vid_tgt, 1                 ; there is a target
VVAR vid_fps, 2                 ; frames a second x 10, the last window
VVAR vid_fpsd, 2                ; ...as the last pass saw it
VVAR vid_fpsf, 1                ; RRDF_FPS as the last pass saw it (F7)
VVAR vid_ft0, 2
VVAR vid_ff0, 2
VVAR vid_a, 2
VVAR vid_b, 2
VVAR vid_p0, 2
VVAR vid_nb, 2
VVAR vid_h2, 2
VVAR vid_pp, 2
VVAR vid_row0, 2
VVAR vid_lm, 1
VVAR vid_rm, 1
VVAR vid_spr, 2                 ; the scanner: the new dot's sprite...
VVAR vid_sty, 2
VVAR vid_ddx, 2
VVAR vid_ddy, 2
VVAR vid_tmp, 2
VVAR vid_od, 2                  ; ...the old dot...
VVAR vid_od2, 2
VVAR vid_nd, ND_SIZE            ; ...and the new ones, ready to lay: the
VVAR vid_nd2, ND_SIZE           ; contact's, a pod's in a fight (17.12.4)
VVAR vid_qk, 2                  ; ...the pod's display key, new
VVAR vid_qk2, 2
VVAR vid_qo, 2                  ; ...and old
VVAR vid_qo2, 2
VVAR vid_bcol, 2                ; vid_dbox's first card column (vid_dlay)
VVAR vid_dmv, 1                 ; the dots that moved: bit 0, bit 1
VVAR vid_dg, 4
VVAR vid_iv, VIV_SIZE           ; SCENE's INSTRUMENT block, NOTE and RRSX,
                                ; and the words derived from them
VVAR vid_tb, RP_TEXTMAX         ; a field's new characters
VVAR vid_tz, RP_TEXTMAX         ; a label's (zero) cache
VVAR vid_ic, RP_MAXINST * RP_CACHE  ; the instruments' caches: a page's
                                ; (the other's, vid_ic2, a build's own)
VVAR vid_hid, 1                 ; the hidden page: 0, 1 (rrvidhud's two pages)
VVAR vid_hown, 1                ; the page the live HUD state is
VVAR vid_one, 1                 ; one page: no flip (vid_single)
VVAR vid_pg1, 1                 ; page 1's index...
VVAR vid_pnow, 1                ; ...and RRP_NOW (one word with it)
%ifdef RR_FLIPTEST
VVAR vid_flips, 1
%endif
VVAR vid_seg0, 2                ; the two pages' segments
VVAR vid_seg1, 2
VVAR vid_hseg, 2                ; the hidden one's
VVAR vid_dseg, 2                ; the one the HUD writes
VVAR vid_fdue, 1                ; a page owes the leader's replay (vid_follow)
VVAR vid_fdo, 1                 ; ...of this instrument (0FFh none)
VVAR vid_fgd, 1                 ; ...and the shared gauge (vid_kgauge): one word
VVAR vid_kicb, 2
VVAR vid_icb, 2                 ; the live page's caches
VVAR vid_glyph, 8               ; ONE glyph, out of TABLES (rr_glyph8, 13.4)
; ...and the Wave 7 list, which was this file's whole before the shared
; list joined it: the urgent instruments, the portraits and the comms
; (REGULUS-SPEC 13.3, 13.5)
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
VVAR vid_okey, 4                ; THE OWN WELL: RRSI_SHIELD, RRSI_HULL as its last look saw them (13.3)
VVAR vid_fown, 1                ; ...1: the follower owes the look (vid_follow)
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
