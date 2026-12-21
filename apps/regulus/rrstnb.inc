; =============================================================================
; os8088 - apps/regulus/rrstnb.inc - THE STATION'S BSS (REGULUS-SPEC 19.13.4):
; one equ chain off STN's image end (rr_image_end), zeroed by the spine's
; load. (RR_ABI 117-145 it was assembled by STN, TLK and the station core
; alike in TWO PARTS: part A, every field the core or TLK named, laid in
; THE FRONT at one offset in all three, zeros in STN's and TLK's images;
; part B STN's alone, after its image - 19.13.2, 19.13.3.)
; =============================================================================
ST_PLSZ     equ 8               ; a purchase: dw need, dw unit, dw its field
ST_PLN      equ 5               ;   (STATE), db its width; five at most
ST_FRMAX    equ 48              ; a form's rows at most: two heads, twelve
                                ; stats, a cell each, NOTHING TO FIT
ST_TLN      equ 24              ; a talk node's text lines at most (Hercules')
ST_CPANW    equ 28             ; a panel line's cache: 14 + 14
ST_CACHE    equ 25 * ST_CPANW + 2 * 56 + 2 * 42 + 2 * 20 + 24 * 2 * 41
ST_B0       equ rr_image_end
st_rep      equ ST_B0           ; THE REPORT: dw frames, keys, puts
st_lmode    equ st_rep + 6
st_gen      equ st_lmode + 1
st_scr      equ st_gen + 1
st_arm      equ st_scr + 1
st_kany     equ st_arm + 1
st_gone     equ st_kany + 1
st_nsd      equ st_gone + 1     ; db the link's RRSL_NHOLD last frame (st_nsaid)
st_tab      equ st_nsd + 1
st_cur      equ st_tab + 1
st_ask      equ st_cur + 1
st_sel      equ st_ask + 1
st_foc      equ st_sel + 1
st_fmt      equ st_foc + 1
st_bsh      equ st_fmt + 1
st_ink      equ st_bsh + 1
st_pap      equ st_ink + 1
st_ik       equ st_pap + 1      ; (st_ik, st_pp: one word)
st_pp       equ st_ik + 1
st_lm       equ st_pp + 1
st_rm       equ st_lm + 1
st_role     equ st_rm + 1
st_inv      equ st_role + 1
st_latt      equ st_inv + 1
st_vat      equ st_latt + 1
st_lalg     equ st_vat + 1
st_fdrv     equ st_lalg + 1
st_sfr      equ st_fdrv + 1
st_ccell    equ st_sfr + 1
st_rbrk     equ st_ccell + 1
st_fgun     equ st_rbrk + 1     ; db x 2: the mounts' kinds
st_cols     equ st_fgun + 2
st_cpb      equ st_cols + 2
st_hp       equ st_cpb + 2
st_bmask    equ st_hp + 2
st_stride   equ st_bmask + 2
st_pwrap    equ st_stride + 2
st_pg0      equ st_pwrap + 2
st_pg1      equ st_pg0 + 2
st_vxc      equ st_pg1 + 2
st_vy       equ st_vxc + 2
st_ly       equ st_vy + 2
st_cls      equ st_ly + 2
st_mask     equ st_cls + 2      ; dd
st_gx       equ st_mask + 4
st_gy       equ st_gx + 2
st_pw       equ st_gy + 2
st_ph       equ st_pw + 2
st_poly     equ st_ph + 2
st_bx       equ st_poly + 2
st_by       equ st_bx + 2
st_bw       equ st_by + 2
st_bh       equ st_bw + 2
st_bsrc     equ st_bh + 2
st_bss      equ st_bsrc + 2
st_nc       equ st_bss + 2
st_sy       equ st_nc + 2
st_rowf     equ st_sy + 2
st_t0       equ st_rowf + 2
st_t1       equ st_t0 + 2
st_t2       equ st_t1 + 2
st_t3       equ st_t2 + 2
st_t4       equ st_t3 + 2
st_lx       equ st_t4 + 2
st_ly0      equ st_lx + 2
st_ln       equ st_ly0 + 2
st_lc       equ st_ln + 2
st_lab      equ st_lc + 2
st_val      equ st_lab + 2
st_fmass    equ st_val + 2
st_fplant   equ st_fmass + 2
st_farm     equ st_fplant + 2
st_fshd     equ st_farm + 2
st_cargo    equ st_fshd + 2
st_ff       equ st_cargo + 2
st_fspd     equ st_ff + 2
st_ftrn     equ st_fspd + 2
st_rcr      equ st_ftrn + 2     ; dd
st_rhull    equ st_rcr + 4
st_rdmg     equ st_rhull + 2    ; dd
st_cvx      equ st_rdmg + 4
st_rx1      equ st_cvx + 2
st_gy0      equ st_rx1 + 2
st_ry       equ st_gy0 + 2
st_hax      equ st_ry + 2       ; dw the area's x, width (st_hint's clip)
st_haw      equ st_hax + 2
st_hn       equ st_haw + 2
st_hy       equ st_hn + 2       ; dw THE ROWS' (st_hset): the area's first
st_hx0      equ st_hy + 2       ;   screen row, the first column's view x,
st_pp0      equ st_hx0 + 2
st_hend     equ st_pp0 + 2      ;   a row's card bytes, its routine, mode
st_hrf      equ st_hend + 2     ;   0Dh's set/reset enable, the row's value,
st_hgc      equ st_hrf + 2      ;   the first column's kept pixels, the
st_hval     equ st_hgc + 2      ;   value by parity (2 words)
st_hk       equ st_hval + 2
st_hv       equ st_hk + 2
st_tvc      equ st_hv + 4       ; dw mode 0Dh's text run: its ink, its paper
st_bsv      equ st_tvc + 2      ; dw x 3 st_bsol's (CGA): the other row's
st_bml      equ st_bsv + 2      ;   value, the end columns' masks
st_bmr      equ st_bml + 2
st_nb       equ st_bmr + 2           ; 12: a number's digits
st_vb       equ st_nb + 12      ; 16: a value made
st_db       equ st_vb + 16      ; 64: the detail line made
st_tb       equ st_db + 64      ; 64: a line's characters
st_ta       equ st_tb + 64      ; 64: ...its attributes
st_pful     equ st_ta + 64      ; 128: a solid span's two rows, FFh
st_phul     equ st_pful + 128   ; 128: the hull's two rows (st_hpat's)
st_rdi      equ st_phul + 128   ; dw the row's first card byte (st_hrow)
st_hcur     equ st_rdi + 2      ; dw x 2: st_hfr's line, its first x and end
st_hx1      equ st_hcur + 2
st_th       equ st_hx1 + 2      ; dw a text row's pixel rows: 8, 7 over a rule
st_pcur     equ st_th + 2       ; db PARTS' cursor: a slot
st_svc      equ st_pcur + 1     ; db the station's services NOT offered (RRSS_*)
st_half     equ st_svc + 1      ; db the outline's points at half size (SHIP)
st_bv       equ st_half + 1     ; dw x 2: a bar's value and its full
st_bm       equ st_bv + 2
st_ony      equ st_bm + 2       ; dw SHIP's picture: its pixel rows, the
st_oh       equ st_ony + 2      ;   outline's rows, its first, bytes a row,
st_otop     equ st_oh + 2       ;   the outline's x in the row's bits, rows a
st_obw      equ st_otop + 2     ;   put (the canvas's)
st_ooff     equ st_obw + 2
st_ochk     equ st_ooff + 2
st_opa      equ st_ochk + 2     ; dw x 3: the rows above, at, below (bits)
st_opb      equ st_opa + 2
st_opc      equ st_opb + 2
st_oda      equ st_opc + 2      ; dw x 2: above's, below's from the row's
st_odc      equ st_oda + 2
st_t5       equ st_odc + 2      ; dw x 2: SHIP's picture's rows, PARTS' pane
st_t6       equ st_t5 + 2
st_enx      equ st_t6 + 2       ; dw THE ACTIVE EDGES: the next to join, the
st_ene      equ st_enx + 2      ;   list's end, the active's bytes, their
st_aen      equ st_ene + 2      ;   offsets (ST_NEDGE), a record moved
st_hbk      equ st_aen + 2      ; dw the row's banks left in its line
ST_OBSZ     equ 44              ; (st_obuf: THE UNION, below)
st_tla      equ st_hbk + 2      ; db the attribute st_tatt made, its grey
st_tgr      equ st_tla + 1      ;   (the checker)
st_cln      equ st_tgr + 1      ; dw st_cell's canvas rows of text (0FFh all)
st_ob       equ st_cln + 2      ; dw x 6 st_oedge's: the spans' places in
st_oa       equ st_ob + 2       ;   the row's, above's and below's lists, the
st_oc       equ st_oa + 2       ;   edge so far, the span's end, its inside
st_ocur     equ st_oc + 2
st_oend     equ st_ocur + 2
st_od0      equ st_oend + 2
st_od1      equ st_od0 + 2
st_oaf      equ st_od1 + 2      ; dw x 2: the span above's
st_oat      equ st_oaf + 2
st_ohd      equ st_oat + 2      ; dd the breaches before a REPAIR
st_ci       equ st_ohd + 4      ; db the class's index
st_spct     equ st_ci + 1       ; db (19.18.16.2) the % of EQUIPMENT's value paid
st_nmb      equ st_ci + 2       ; 8: its name, NUL-ended
st_lvl      equ st_nmb + 8      ; dw THE STATION (19.18, st_srec): the price
st_tier     equ st_lvl + 2      ;   level, the tier, its POI, model, faction,
st_spoi     equ st_tier + 1     ;   home, the link's and the record's services
st_smod     equ st_spoi + 1     ;   not offered, the LCG, the record's seed,
st_sfac     equ st_smod + 1     ;   draws, the pool (0 weapons, 1 utilities)
st_shome    equ st_sfac + 1
st_lsvc     equ st_shome + 1
st_rsvc     equ st_lsvc + 1
st_sd       equ st_rsvc + 1
st_sseed    equ st_sd + 2
st_d0       equ st_sseed + 2
st_d1       equ st_d0 + 1
st_d2       equ st_d1 + 1
st_pool       equ st_d2 + 1
st_stkn     equ st_pool + 1       ; db the market's stock: rows, then items
st_stk      equ st_stkn + 1
st_sname    equ st_stk + STN_NSTOCKN ; 10: ' ' and the name, NUL-ended
st_uhull    equ st_sname + 10   ; dw x 5 the services' units at the level
st_ucell    equ st_uhull + 2
st_uflare   equ st_ucell + 2
st_ujf      equ st_uflare + 2
st_usf      equ st_ujf + 2
st_eok      equ st_usf + 2      ; db x 3, dw, dd x 2: st_ent's answer
st_enf      equ st_eok + 1
st_enw      equ st_enf + 1
st_ewhy     equ st_enw + 1
st_enum     equ st_ewhy + 2
st_enew     equ st_enum + 4
st_pln      equ st_enew + 4     ; db the purchases (st_pl), then them
st_pl       equ st_pln + 2
st_mups     equ st_pl + ST_PLN * ST_PLSZ ; dw a mount's two upgrades (st_mfit)
st_pg       equ st_mups + 2     ; db THE PAGE on the right (PG_*), the slots
st_nsl      equ st_pg + 1       ;   (their count, codes), OUTFIT's form: its
st_slt      equ st_nsl + 1      ;   cursor, rows selectable, rows, window,
st_fcur     equ st_slt + 8      ;   the cursor's row, the slot, a row index,
st_fsn      equ st_fcur + 1     ;   then the rows (kind, data)
st_frn      equ st_fsn + 1
st_fofs     equ st_frn + 1
st_fpos     equ st_fofs + 1
st_fcode    equ st_fpos + 1
st_fri      equ st_fcode + 1
st_fitem    equ st_fri + 1      ; db a fit's item, weapon; dw its upgrades,
st_fwid     equ st_fitem + 1    ;   its fee, the row at work
st_fups     equ st_fwid + 1
st_ffee     equ st_fups + 2
st_frw      equ st_ffee + 2
st_mwid     equ st_frw + 2      ; db a mount's weapon (st_slups)
st_usn      equ st_mwid + 1     ; db + 12: the stats a slot can buy
st_ust      equ st_usn + 1
st_ibase    equ st_ust + 12     ; db, dw, 20: an instance's bare item, its
st_iups     equ st_ibase + 1    ;   upgrades, its record (st_item)
st_irec     equ st_iups + 2
st_fwb      equ st_irec + STN_ITEMSZ ; 32: a form row's line (st_fentry)
st_fr       equ st_fwb + 32     ; ST_FRMAX x 2: the form's rows
st_fen      equ st_fr + ST_FRMAX * 2 ; dw the fitted ship's energy (st_fit)
st_mcur     equ st_fen + 2      ; db BUY's cursor (a row of the stock)
st_orow0    equ st_mcur + 1     ; dw st_orows' first row (st_frow0)
st_cv       equ st_orow0 + 2    ; THE CANVAS: a run's glyphs, a cell
ST_CVSZ     equ 11 * 56         ; (a Hercules cell: 81 px wide, 56 rows)
%if 8 * ST_TSTR > ST_CVSZ
 %error "rrstn: a text run's canvas (st_run1) is st_cv's"
%endif
ST_PAGES    equ 2               ; st_scr: 0 HOLD, 1 STATION, 2 THE PAGES
ST_PROWS    equ 26              ; the view's text rows at most (Hercules)
st_preq     equ st_cv + ST_CVSZ ; db THE PAGES (rrstnpg.inc): RRSL_HOLD's ask,
st_pgk      equ st_preq + 1     ;   the kind, back to, the page, the pages,
st_pfrom    equ st_pgk + 1       ;   opened by the arrival, the foot strip
st_pn       equ st_pfrom + 1    ;   saved, the band's side on the card and
st_pnn      equ st_pn + 1       ;   the page's, the form (1 narrow, 2 wide),
st_pin      equ st_pnn + 1      ;   st_pline's walk: paragraphs left, lines
st_fsvd     equ st_pin + 1      ;   left, a blank due
st_pside    equ st_fsvd + 1
st_pnew     equ st_pside + 1
st_pwide    equ st_pnew + 1
st_ipar     equ st_pwide + 1
st_iln      equ st_ipar + 1
st_ipb      equ st_iln + 1
                                ; (st_pcells .. st_plen: THE PAGES' OWN
                                ; FIELDS, over st_cpg - below)
st_gkeep    equ st_ipb + 1      ; db st_geo's page chosen (until a new open)
st_live     equ st_gkeep + 1    ; db 1: st_dock brought the record up to the
                                ;   flight - st_hud's cells are the record's
st_pgrq     equ st_live + 1     ; db THE PAGES ASKED (19.13.4): the screens'
                                ;   stage's request (RRPG_*), the pages' stage
st_pgb      equ st_pgrq + 1     ;   takes it the same frame; the pages' HAND-
st_tpg      equ st_pgb + 1      ;   BACK (RRPGB_*), the screens' stage's next
st_nsk      equ st_tpg + 1      ;   frame; 1 the pages' stage holds them; the
                                ;   save note's edge the screens kept (st_nsd)
st_jamt     equ st_nsk + 1      ; db THE STATION'S JUMP FUEL STOCK, lanes (19.18.10)
st_jrem     equ st_jamt + 1     ; db ...left: the run's lanes bought here taken off
st_fcu      equ st_jrem + 1     ; db REFUEL's page: the cursor's tank (0 JUMP, 1 SUB)
st_fja      equ st_fcu + 1      ; db ...the jump fuel chosen, units
st_fsa      equ st_fja + 1      ; db ...the subspace fuel chosen, units
st_irnd     equ st_fsa + 1      ; dw an instance's ROUNDS (st_item; RR_ABI 88)
st_frnd     equ st_irnd + 2     ; dw a fit's: the rounds it brings (0 bare)
st_thit     equ st_frnd + 2     ; db A SLOT'S THING (st_thing): its bare item,
st_thup     equ st_thit + 1     ; dw   its upgrades,
st_thrnd    equ st_thup + 2     ; dw   its rounds (a mount's rack and reserve)
st_tnode    equ st_thrnd + 2    ; db THE TALK (rrtalk.inc): the node, the
st_tspk     equ st_tnode + 1    ;   speaker and its id (one word), the
st_tsid     equ st_tspk + 1     ;   services NOT offered, the lines, the
st_tsvn     equ st_tsid + 1     ;   choices' first row and count, greyed,
st_tnl      equ st_tsvn + 1     ;   the typing's line, its cells shown, the
st_tcrow    equ st_tnl + 1      ;   chosen, out, Enter's skip, a reason in
st_tnch     equ st_tcrow + 1    ;   the foot, the attribute, an op
st_tgrey    equ st_tnch + 1
st_tcl      equ st_tgrey + 1
st_tcc      equ st_tcl + 1
st_tsel     equ st_tcc + 1
st_tdone    equ st_tsel + 1
st_tskip    equ st_tdone + 1
st_twhy     equ st_tskip + 1
st_tattr    equ st_twhy + 1
st_top      equ st_tattr + 1
st_tleft    equ st_top + 1      ; db a give's unit LEFT BEHIND (20.13.1)
st_tv0      equ st_tleft + 1    ; dw V0, V1, the column, the title, the first
st_tv1      equ st_tv0 + 2      ;   choice, cells shown, the tick now, at the
st_tnow     equ st_tv1 + 2      ;   node, the cells due (st_tx0, st_tttl,
                                ;   st_tch0, st_tsh, st_tt0, st_ttg and
                                ;   st_tname: the pages' own, over st_cpg)
st_yard     equ st_tnow + 2     ; db 1: a RECYCLING YARD (19.18.12)
st_tnk      equ st_yard + 1     ; db (F2, 17.8.2) nonzero: the record is THE TANKER
                                ; (st_tlin: the pages' own, over st_cpg)
st_sh1      equ st_tnk + 1      ; db 1: a run's glyphs a pixel right (st_gsh)
st_gsb      equ st_sh1 + 1      ; 8: that glyph
st_cache    equ st_gsb + 8      ; THE ROWS' CACHES: the foot, the panel's
st_cfoot    equ st_cache        ; lines, the title, the detail line
st_tend     equ st_cfoot + 2 * 20
ST_TBSS     equ st_tend - ST_B0 ; (the pages' and the core's fields end here:
                                ; part A's end until RR_ABI 146, 19.13.3)
st_cpan     equ st_tend
st_ctit     equ st_cpan + 25 * ST_CPANW
st_cdet     equ st_ctit + 2 * 56
st_cpg      equ st_cdet + 2 * 42 ; a PAGE's rows (24 x 41 cells, Hercules)
; THE PAGES' OWN FIELDS (size pass 3, 2026-12-13) lie OVER st_cpg, the
; screens' tab page's rows: the pages' stage (st_scr ST_PAGES) reads no cache
; of the screens' but the foot's (st_cfoot, outside), and the screens' stage
; reads none of these - every screen opens through st_odraw, which clears
; every cache, and every page through st_pgo / st_pgo0 and a talk's node
; through st_tdraw, which make these afresh before they are read
st_pcells   equ st_cpg          ; dw the view's cells, rows, the indent, the
st_prows    equ st_pcells + 2   ;   entry (MODELS), the option's label, the
st_pind     equ st_prows + 2    ;   next paragraph, the text, the line list
st_pent     equ st_pind + 2
st_iopt     equ st_pent + 2
st_inext    equ st_iopt + 2
st_itxt     equ st_inext + 2
st_ilp      equ st_itxt + 2
st_fa       equ st_ilp + 2      ; dw THE BOX: the face's asset, its x, y; the
st_fx       equ st_fa + 2       ;   box x, y, w, h; st_pring's inside
st_fy       equ st_fx + 2
st_bx0      equ st_fy + 2
st_by0      equ st_bx0 + 2
st_bw0      equ st_by0 + 2
st_bh0      equ st_bw0 + 2
st_fx0      equ st_bh0 + 2
st_fy0      equ st_fx0 + 2
st_fx1      equ st_fy0 + 2
st_fy1      equ st_fx1 + 2
st_plen     equ st_fy1 + 2      ; ST_PROWS: each text row's length on the card
st_tx0      equ st_plen + ST_PROWS ; dw THE TALK's column, the title, the first
st_tttl     equ st_tx0 + 2      ;   choice, cells shown, at the node, the
st_tch0     equ st_tttl + 2     ;   cells due
st_tsh      equ st_tch0 + 2
st_tt0      equ st_tsh + 2
st_ttg      equ st_tt0 + 2
st_tname    equ st_ttg + 2      ; 10: the speaker's name, NUL-ended
st_tlin     equ st_tname + 10   ; ST_TLN x (db row, db length, dw the text)
ST_POVEND   equ st_tlin + 4 * ST_TLN
%if ST_POVEND - st_cpg > 24 * 2 * 41
 %error "rrstnb: the pages' own fields pass st_cpg"
%endif
st_jrow     equ st_cpan + ST_CACHE - 2 * 20 ; STNC_SIZE: the class row with the run's jump
                                ;   tank (RR_JROW; bss, never the image: 7.4)
st_pit      equ st_jrow + 48    ; db THE DETAIL PANEL (rrstnpan.inc, 19.18.13):
st_pctx     equ st_pit + 1      ;   its item (bare), PX_*, the upgrades, the
st_pups     equ st_pctx + 1     ;   rounds, the slot; a FIT row's slot's thing
st_prnd     equ st_pups + 2     ;   and its upgrades; the icon wanted and the
st_psl      equ st_prnd + 2     ;   one on the card (0FFh none); a weapon's id
st_pnow     equ st_psl + 1      ;   and rack; a line's left half's cells; the
st_pnup     equ st_pnow + 1     ;   market's window; the engine record with
st_pic      equ st_pnup + 2     ;   its upgrades; a right half kept
st_picon    equ st_pic + 1
st_pwid     equ st_picon + 1
st_prack    equ st_pwid + 1
st_pll      equ st_prack + 1
st_mofs     equ st_pll + 2
st_wrec     equ st_mofs + 1
st_pdb      equ st_wrec + RRW_RECSZ
st_picb     equ st_pdb + 24     ; 16 x STN_ICC: the icon, out of TABLES
st_popu      equ st_picb + 16 * STN_ICC ; db THE POPUP (19.18.14): 1 up; its
st_xy       equ st_popu + 1      ;   rectangle (st_rxfer's: row, column, columns,
st_xc       equ st_xy + 2       ;   rows, buffer); its lines' cache; what it
st_xw       equ st_xc + 2       ;   covers on CGA (one page: 57 rows of the
st_xh       equ st_xw + 2       ;   right part's 24 columns, 2 bytes each)
st_xb       equ st_xh + 2
st_fsv      equ st_xb + 2       ; 640: the foot strip's pixels (st_fxfer)
st_cpop     equ st_fsv + 640    ; STN_PANR x 41 x 2: the popup's rows' cache
st_sofs     equ st_cpop + STN_PANR * 41 * 2 ; db OUTFIT's slots' window (19.14.5)
st_qty      equ st_sofs + 1     ; dw THE QUANTITY (19.18.15): SELL's, BUY's,
st_qcap     equ st_qty + 2      ;   REARM's (0FFFFh: REARM ALL); st_buy's cap
st_qlft     equ st_qcap + 2     ;   and what is left of it; REARM's MAX
st_qmax     equ st_qlft + 2
st_trok     equ st_qmax + 2     ; db (28.14) 1: st_tr holds the docked
                                ;   station's market (SCR's engine, tr_xmkt)
st_trfp     equ st_trok + 1     ; dd the engine's row (st_trcall)
st_tr       equ st_trfp + 4     ; STN_NTRG x 8: each trade good's role, stock
                                ;   left, units it takes, net, ask, bid
st_dnote    equ st_tr + STN_NTRG * 8 ; db (20.16.3) 1: the foot shows the
                                ;   dock's NOTE (st_s_tlrn) until a key
st_mfr      equ st_dnote + 1    ; db (24.6, 2026-12-13) MLS_FIRED: a FRESH dock
                                ;   (st_tdock, one word with st_dnote) - a DOCK
                                ;   step FIRED at a visit before opens again;
                                ;   0 once a desk talk opened (st_mdock)
; (28.11, 28.12, C1) CONTRABAND (rrstnk.inc) and THE SURFACE RECORD
st_tcon     equ st_mfr + 1      ; 16: SCR's find (tr_xcon, st_tfind)
st_surf     equ st_tcon + 16    ; db 1: the record is a SETTLED PLANET's
st_kN0      equ st_surf + 1     ; db a backroom's / iflot's N
st_kn       equ st_kN0 + 1      ; db the lot's least units
st_kfm      equ st_kn + 1       ; db the faction's bit
st_klc      equ st_kfm + 1      ; db the lot's cell
st_kit      equ st_klc + 1      ; dw its item, units (a scan's last cell)
st_kneed    equ st_kit + 2      ; db the record's need
st_ku       equ st_kneed + 1    ; db the lot's units
st_kt       equ st_ku + 1       ; db the draw
st_kfp      equ st_kt + 1       ; db a flush's points
st_kgo      equ st_kfp + 1      ; db the node found / STING
st_kfl      equ st_kgo + 1      ; db FLUSH
st_kcr      equ st_kfl + 1      ; dw the sale's credits
st_tskh     equ st_kcr + 2      ; db (28.11.9) the cell a take skips + 1 (0 none)
st_skind    equ st_tskh + 1     ; db (28.12.6) a settlement's kind: 0 CAMP, 1 COLONY
st_kmk      equ st_skind + 1    ; db (28.11.10) a cell's count's first column
st_nvfp     equ st_kmk + 1      ; dd (size pass) NAV's peer row (st_nvx)
st_kbhv     equ st_nvfp + 4     ; db (28.11.3) the back room's state (st_kbh)
st_okeep    equ st_kbhv + 1     ; db (19.18.3.1) THE SELECTIONS KEPT: bit 0 a
                                ;   screen drawn since this mode's entry
                                ;   (st_odraw), bit 1 the pages handing back
                                ;   (st_pgback): both, st_odraw keeps them
; THE UNION IS THE CHAIN'S LAST FIELD (size pass 2, 2026-12-13), and its
; tail - st_psv's alone, about 1.7KB named by nothing - is what lies at
; 0E800h-0E8FFh: the module's stream is packed behind an E8 filter
; (tools/os88lz.py bcj_encode) that takes ANY 0E8h byte for a CALL and
; rewrites the two bytes after it by their position, so a field whose address
; has an 0E8h byte breaks every match its references sat in. With the hot
; scalars there (st_qty, st_tr, st_surf, the contraband's) the stream was
; 200 bytes longer. Keep a buffer, not scalars, on that page
; THE UNION (the size pass, 2026-12): the outline's scratch - its points,
; edges, active edges, span rows and hull spans, live only inside one
; st_grid or st_outl - and st_psv, the popup's save (CGA), live only while
; the popup is up: no outline is drawn under a popup (any key closes it
; first, st_key; a new geometry or an ask opens the screen afresh, st_frame)
st_pts      equ st_okeep + 1    ; THE OUTLINE'S POINTS: dw polygons; each dw
ST_PTSZ     equ 2 + 16 * 2 + 64 * 4 ; points, then dw x, y a point
st_np       equ st_pts + ST_PTSZ ; dw the polygons
st_ne       equ st_np + 2       ; dw THE EDGES (st_edges): how many, then
st_edg      equ st_ne + 2       ;   ST_ESZ bytes each
st_ael      equ st_edg + ST_NEDGE * ST_ESZ ; dw x ST_NEDGE: the active edges
st_etmp     equ st_ael + 2 * ST_NEDGE ; a record moved
st_obuf     equ st_etmp + ST_ESZ ; 3 x ST_OBSZ: their spans (st_orow)
st_hl       equ st_obuf + 3 * ST_OBSZ ; 16 x 4: the hull's spans (st_hint)
ST_OUTSZ    equ st_hl + 64 - st_pts
ST_PSVSZ    equ 58 * 24 * 2     ; (19.14.5: 58 rows, the detail's rule kept)
st_psv      equ st_pts          ; (THE UNION's other tenant)
%if ST_PSVSZ > ST_OUTSZ
 ST_UNSZ    equ ST_PSVSZ
%else
 ST_UNSZ    equ ST_OUTSZ
%endif
ST_BSS      equ st_pts + ST_UNSZ - rr_image_end ; (STN's bss)
