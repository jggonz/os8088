; =============================================================================
; os8088 - apps/regulus/rrscr.asm - REGULUS RUN's SCREENS module (slot M3)
;
; NAV's SCREENS (REGULUS-SPEC 17.12, 17.21): the PANEL in both its
; forms (the console form over the lower console, the viewfinder in mode
; PANEL), the HAILS, the system MAP and the DOCK screen - Wave N6's code,
; which was rrnav.asm's until RR_ABI 17 gave it a slot of its own so that
; NAV proper keeps room to grow (the system generator, nav plan 18.4).
;
;   INIT    the glyphs, the panel and the link cleared (the link kept at a
;           RETURN DOOR, RRDF_RESUME: REGULUS-SPEC 7.4)
;   FRAME   every row that has NAV has the screens, and their FRAME runs
;           BEFORE NAV's: the keys that are not simulation (the queue's
;           second reader, RRSV_KEY), then by the mode - SYSTEM and JUMP:
;           the hails and the console form; MAP, DOCK, PANEL: the screen.
;           Last, the hail it holds into the link for NAV's message line
;
; NAV and its screens share what they know of STATE as SOURCE (rrnavq.inc's
; equates, rrnav.inc's strings, rrnavm.inc's six small routines) and as a
; CALL: the rest of the arithmetic is NAV's, far-called through rrnavx.inc's
; thunks (REGULUS-SPEC 17.21.1, RR_ABI 145; NAV is resident whenever SCR
; runs). Otherwise they speak through the LINK in SCENE (rrabi.inc RRSL_*):
; the hail for NAV's message line, the map's J and its choice for NAV's next
; tick, a viewfinder just closed for NAV's next SYSTEM frame, a viewfinder's
; planet for NAV's PANEL frame.
;
; DS = this module throughout (its bss, its tables, the glyphs), ES the card
; or a shared segment as each routine says; the arithmetic runs with DS =
; STATE and ES = ours, as rrnavm.inc's head says. The five rules (REGULUS-
; SPEC 3): no kernel call, no call but to a resident module's image-only
; routines (NAV's exports), nothing through CS, no banked segment.
; =============================================================================
    cpu 8086
%include "rrabi.inc"
%include "rrkeys.inc"             ; the typed keys' scancodes (REGULUS-SPEC 19.12.2)
%include "rrsimeq.inc"
%include "rrnavq.inc"

SC_VER      equ 0x0100          ; INFO's answer: RR_ABI 17's split

    RR_MODULE RRM_SCR, RRS_M3
        RR_VERB sc_init         ; 0 INIT
        RR_VERB sc_exit         ; 1 EXIT
        RR_VERB sc_info         ; 2 INFO
        RR_VERB sc_door         ; 3 SELFTEST: the expander's host door
        RR_VERB sc_test         ; 4 RRV_M_TICK (no row ticks the screens)
        RR_VERB sc_frame        ; 5 RRV_M_FRAME
        RR_VERB trx_jt          ; 6 RRV_SCR_XJT (no row calls it: THE PRICE
                                ;   ENGINE's jump table, RRC_LSCR - 28.14;
                                ;   rr_ctx at NVX_CTX, as NAV's, 17.21.1)
    RR_VERBS_END

sc_info:
    mov ax, SC_VER
    clc
    retf
sc_test:
    clc
    retf

; nv_mreq - AL = a mode: RRSV_MODEREQ. nv_svc - AH = a service: RR_SVC's
; call (the spine's answer in the registers and the flags). nv_poll -
; RR_SNDPOLL (keeps every register; the flags are lost). DS = ours. Each
; once, not inline at its 15 and 7 sites (size pass: SCR -222)
nv_mreq:
    ; STKBALANCE-OK: RRSV's entry returns with RETF 2, which drops the DS pushed for it (RR_SVC's shape)
    mov ah, RRSV_MODEREQ
nv_svc:
    push word [rr_ctx + RRC_SDS]
    call far [rr_ctx + RRC_SVC]
    ret
nv_poll:
    push es
    mov es, [rr_ctx + RRC_SDS]
    cmp word [es:RR_SDUE_OFF], 0
    pop es
    je .no
    push ax
    mov ah, RRSV_SNDPOLL
    call nv_svc
    pop ax
.no:
    ret
; (the release size pass, 2026-12-18) sequences the screens repeated, once
; each. DS = ours; the flags are the last instruction's, as inline
nv_esfuel:                      ; ES = STATE; ZF=0 a run's place sells fuel
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:NV + NVB_FLAGS], NVF_FUEL
    ret
nv_esenemy:                     ; ES = STATE; ZF=0 an enemy present
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:FS_flags], FSF_ENEMY
    ret
nv_esrun:                       ; ES = STATE; ZF=0 the scenario is a RUN's
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    ret
nv_espod:                       ; ES = STATE; SI = AX = [nv_podi] x FST_SIZE
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_podi]
    mov ah, FST_SIZE
    mul ah
    mov si, ax
    ret
nv_esgi:                        ; ES = STATE; AL = [nv_gi]
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_gi]
    ret
nv_si16:                        ; SI = BX x 16. CL 4
    mov si, bx
    mov cl, 4
    shl si, cl
    ret
; sc_door - SELFTEST, the EXPANDER's door for a host (18.9; the spine never
; calls it): BL = RRT_TK_POI or RRT_TK_HAIL, BH = a POI of the record in
; STATE -> nv_tfind's answer, AX = the entry's offset in MODELS
sc_door:
    call nvx_bind               ; (NAV's exports: a host's door too)
    call nv_tfind
    mov ax, si
    retf
sc_exit:                        ; (no panel stands past the bracket)
    mov es, [rr_ctx + RRC_SCENE]
    xor al, al
    mov [es:RRSI + RRSI_CONS], al
    mov [es:RRSP + RRSP_SERIAL], al
    clc
    retf

; =============================================================================
; INIT
; =============================================================================
sc_init:
    mov bx, 'SC'
    RR_SVC RRSV_TRACE
    mov es, [rr_ctx + RRC_SDS]
    mov al, [es:RR_DBG_OFF + RRDB_FLAGS]
    and al, RRDF_RESUME
    mov [nv_rep + NVR_RESUME], al
    mov byte [nv_rep + NVR_INIT], 1
    mov dh, al
    mov es, [rr_ctx + RRC_SCENE] ; (the 8x8 glyphs: TABLES', 13.4)
    xor ax, ax
    mov [es:RRSI + RRSI_CONS], al
    mov [es:RRSP + RRSP_SERIAL], al
    mov [es:RRSP + RRSP_STING], al
    or dh, dh                   ; A RETURN DOOR (RRDF_RESUME, 7.4; RR_ABI 78):
    jnz .kl                     ; THE LINK STANDS - what the flight asked
                                ; before the door is still asked: a dock's
                                ; RRSL_STN and RRSL_HOLD (STN, not resident,
                                ; is the door's), LEAVE's launch and save
    mov dl, [es:RRSL + RRSL_SSCAN]  ; (a Skirmish's S that asked for us)
    mov di, RRSL                ; THE LINK: nothing held, nothing asked
    mov cx, RRSL_SIZE / 2
    cld
    rep stosw
    mov [es:RRSL + RRSL_SSCAN], dl
    mov byte [es:RRSL + RRSL_VPOI], 0FFh
.kl:
    mov byte [nv_lhere], 0FEh   ; (where the flight starts: a hail too)
    mov byte [nv_pdis], 0FFh
    mov byte [nv_pdws], 0FFh
    mov byte [nv_lmode], 0FFh
    mov byte [nv_gal], 0        ; (the system map; no ring passage asked)
    mov byte [nv_gringl], 0
    mov word [nv_pfull], 0      ; (no full scan asked, no compact one held)
    clc
    retf

; =============================================================================
; FRAME - the keys that are not simulation (17.5), then the mode's screen:
; SYSTEM and JUMP the hails and the console form, MAP the map, DOCK the
; dock screen, PANEL the viewfinder. COSMETIC: nothing here is in a block
; =============================================================================
sc_frame:
    call nvx_bind               ; NAV's EXPORTS bound (17.21.1, rule 4)
    mov es, [rr_ctx + RRC_SDS]
    mov bl, [es:RR_DBG_OFF + RRDB_MODE]
    cmp bl, RRMO_FLIGHT         ; A SKIRMISH (RR_ABI 19): nothing to do
    jne .nf                     ; until SHL's S and while no form is up -
    mov es, [rr_ctx + RRC_SCENE]    ; the frame's whole cost when S is
    mov al, [es:RRSL + RRSL_SSCAN]  ; never pressed
    or al, [nv_pform]
    jnz .nf
    clc
    retf
.nf:
    inc word [nv_rep + NVR_FRAMES]
    mov [nv_now], dx            ; the tick counter (the notes' clock)
    mov [nv_rep + NVR_MODE], bl
    call nv_pgeo
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSP + RRSP_HOLD], 0
    mov bl, [nv_rep + NVR_MODE] ; a mode entered: its screen afresh
    cmp bl, [nv_lmode]
    je .k0
    mov [nv_lmode], bl
    xor al, al
    mov [nv_mst], al
    mov [nv_dst], al
    mov [nv_darm], al
    cmp bl, RRMO_MAP            ; (a screen answers a save made ON it - the
    jb .k0                      ; maps, the dock screen, the viewfinder: a
    cmp bl, RRMO_PANEL          ; note held from the flight is not one -
    ja .k0                      ; 19.12.2, Q170)
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_NHOLD], al
    mov [nv_msd], al
.k0:
    mov byte [nv_kany], 0
    mov es, [rr_ctx + RRC_SDS]  ; PAUSED (REGULUS-SPEC 19.12.2): no key is
    test byte [es:RR_DBG_OFF + RRDB_FLAGS], RRDF_PAUSE ; ours - the one
    jnz .kx                     ; that resumes is SHL's, and does nothing
.k:
    mov ah, RRSV_KEY            ; the keys that are not simulation (17.5)
    call nv_svc
    or ax, ax
    jz .kx
    mov byte [nv_kany], 1
    inc word [nv_rep + NVR_KEYS]
    mov [nv_rep + NVR_LAST], ax
    mov bl, [nv_rep + NVR_MODE]
    cmp ah, RRKY_HELP           ; F1 on a map, the dock screen or the
    jne .k0b                    ; viewfinder (19.12.2): back to SYSTEM,
    cmp bl, RRMO_MAP            ; the help OWED (nv_khp) to its first
    jb .k0b                     ; frame - which opens the pages as H does.
    cmp bl, RRMO_PANEL          ; (F10 is SHL's now, in place: the screens'
    ja .k0b                     ; F keys, sh_skeys)
    mov byte [nv_khp], 1
    jne .sv
    call nv_vclose
    jmp short .k
.sv:
    mov al, RRMO_SYSTEM
    call nv_mreq
    jmp short .k
.k0b:
    cmp bl, RRMO_SYSTEM
    jne .k1
    call nv_ksys
    jmp short .k
.k1:
    cmp bl, RRMO_MAP
    jne .k2
    call nv_kmap
    jmp short .k
.k2:
    cmp bl, RRMO_DOCK
    jne .k3
    call nv_kdock
    jmp short .k
.k3:
    cmp bl, RRMO_PANEL
    jne .k
    call nv_kpanel
    jmp short .k
.kx:
    cmp byte [nv_kany], 0       ; (a frame with no key arms a screen's keys)
    jne .ka
    mov byte [nv_darm], 1
.ka:
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je .x
    mov bl, [nv_rep + NVR_MODE]
    cmp bl, RRMO_MAP
    jne .f1
    call nv_fmap
    jmp short .sa
.f1:
    cmp bl, RRMO_DOCK
    jne .f2
    call nv_fdock
    jmp short .sa
.f2:
    cmp bl, RRMO_PANEL
    jne .f3
    call nv_fpanel
.sa:
    call nv_msaid               ; (a save made on the screen: its answer)
    jmp short .x
.f3:
    cmp bl, RRMO_FLIGHT
    jne .f4
    call nv_skir                ; a Skirmish's scan
    jmp short .x
.f4:
    cmp bl, RRMO_SYSTEM
    je .go
    cmp bl, RRMO_JUMP
    jne .x
.go:
    cmp bl, RRMO_SYSTEM         ; a run's gate's RING: its lane (18.25)
    jne .g1
    xor al, al                  ; (F1 on a screen: the help owed, 19.12.2)
    xchg al, [nv_khp]
    or al, al
    jz .g0
    call nv_khelp
.g0:
    call nv_gring
    call nv_gas                 ; (RR_SIMVER 53) THE GAS CLOUD's talk
    call nv_pods                ; THE PODS (H6): HERE, the pick-up
.g1:
    call nv_hupd                ; the hails, the console form (N6)
    call nv_cupd
.x:
    mov es, [rr_ctx + RRC_SCENE]    ; THE LINK: the hail held, for NAV's
    mov ax, [nv_hk]             ; message line this same frame (<NAME>
    mov [es:RRSL + RRSL_HK], ax ; C:ANSWER once it is raised)
    mov al, [nv_hsaid]
    mov [es:RRSL + RRSL_HSAID], al
    clc
    retf

; --- the arithmetic NAV and the screens share (17.21.1): NAV's exports
; far-called through thunks (rrnavx.inc), and rrnavm.inc's few small routines
; a crossing would cost more than (NVM_SCR: nv_poi, nv_lmdl, nv_sar14,
; nv_sdec, nv_jmin) as source ----------------------------------------------
%include "rrnavx.inc"
%define NVM_SCR
%include "rrnavm.inc"

; --- data: rrnav.py's tables and the pack, the TEXT part's labels, R3D's
; geometry; then the screens themselves -------------------------------------
%define NV_GSCAN 1                 ; (21.11) the galaxy scan's tables: SCR's alone
%define NV_NOMATH                  ; (17.21.1) the arithmetic's tables: NAV's
%include "rrnav.inc"
%include "rrgeom.inc"
%include "rrtext.inc"
%include "rrtopic.inc"             ; (RRTK_*: the talks' first nodes, REGULUS-SPEC 20)
%include "rrnavp.inc"
%include "rrnavp2.inc"
%include "rrnavp3.inc"
%include "rrgmap.inc"
%define SI_SCR
%define SI_WORDS
%include "rrsitet.inc"              ; the sites' words (rrsite.py --emit, 22)
%define IN_MARKET
%define IN_NOLEARN
%define IN_BEACON
%include "rrintel.inc"            ; INTEL's markets (REGULUS-SPEC 21.15.4), the
                                  ; sites (22.14), the beacon (21.15.9)
%include "rrscri.inc"
%include "rrscrt.inc"              ; IN A RUN a hail is a talk (REGULUS-SPEC 20)
%include "rrpod.inc"
                                   ; (jump fuel's stock, rrfuel.inc: NAV's
                                   ; export, 17.21.1)
; (rrstnrec.inc's sr_find, sr_make: NAV's, through its state rows - rrnavx.inc)
SI_TALKS                            ; ...and their talks (rrtopic.inc's nodes)
%include "rrscrs.inc"               ; the sites' map, scan and talks (22)
%define MS_RAM                      ; (the log page's names: THE RUN'S RAM)
%define MS_NOEND                     ; (SCR only abandons: NAV's ms_end, nvx_mend -
                                    ; 17.21.1, 24.7)
%define MS_NAME                     ; (the log page's names: ms_name)
%include "rrmsnc.inc"               ; the missions' shared code (24)
%include "rrscrm.inc"               ; the LOG page and the marks (24.13)
%include "rrsurft.inc"              ; (28.12.2) settled()'s numbers...
; (rrsurf.inc's sf_settled: NAV's, through its state rows - rrnavx.inc)
%include "rrtrtab.inc"              ; (28.14) the price engine's tables...
%include "rrtrade.inc"              ; ...and the engine, STN's through RRC_LSCR

; THE REPORT BLOCK (rrnavq.inc's NVR_*): at the image's end, zeroed by the
; loader, for a host - the screens' FRAMEs, their keys, the mode; then the bss
nv_rep      equ rr_image_end
nv_now      equ nv_rep + NVR_SIZE   ; dw the frame's tick counter
nv_lmode    equ nv_now + 2          ; db the mode at the last FRAME
nv_kany     equ nv_lmode + 1        ; db a key this frame
nv_khp      equ nv_kany + 1         ; db F1 on a screen: the help owed (19.12.2)
nv_msd      equ nv_khp + 1          ; db the link's RRSL_NHOLD last frame (nv_msaid)
; THE SCREENS' bss (N6: rrnavp*.inc)
nv_fmt      equ nv_msd + 1
nv_cpb      equ nv_fmt + 1
nv_bsh      equ nv_cpb + 1
nv_pink     equ nv_bsh + 1
nv_ppap     equ nv_pink + 1
nv_ik       equ nv_ppap + 1
nv_pp       equ nv_ik + 1
nv_lfont    equ nv_pp + 1
nv_link1    equ nv_lfont + 1
nv_link2    equ nv_link1 + 1
nv_lpap     equ nv_link2 + 1
nv_lskip    equ nv_lpap + 1
nv_fstg     equ nv_lskip + 1
nv_fpara    equ nv_fstg + 1
nv_fany     equ nv_fpara + 1
nv_fdraw    equ nv_fany + 1
nv_fstop    equ nv_fdraw + 1
nv_fopt     equ nv_fstop + 1
nv_tdm      equ nv_fopt + 1
nv_pnpg     equ nv_tdm + 1
nv_ppage    equ nv_pnpg + 1
nv_pchoice  equ nv_ppage + 1
nv_pnopt    equ nv_pchoice + 1
nv_pform    equ nv_pnopt + 1
nv_psit     equ nv_pform + 1
nv_ppoi     equ nv_psit + 1
nv_pkind    equ nv_ppoi + 1
nv_pkid     equ nv_pkind + 1
nv_pser     equ nv_pkid + 1
nv_vst      equ nv_pser + 1
nv_fbase    equ nv_vst + 1
nv_cdir     equ nv_fbase + 1
nv_pgen     equ nv_cdir + 1
nv_pdis     equ nv_pgen + 1
nv_lhere    equ nv_pdis + 1
nv_lcon     equ nv_lhere + 1
nv_hsaid    equ nv_lcon + 1
nv_tfr      equ nv_hsaid + 1
nv_ffr      equ nv_tfr + 1
nv_dsc      equ nv_ffr + 1
nv_dnb      equ nv_dsc + 1
nv_dnr      equ nv_dnb + 1
nv_dnp      equ nv_dnr + 1
nv_dpb      equ nv_dnp + 1
nv_drr      equ nv_dpb + 1
nv_dst      equ nv_drr + 1
nv_darm     equ nv_dst + 1
nv_mst      equ nv_darm + 1
nv_mcho     equ nv_mst + 1
nv_mold     equ nv_mcho + 1
nv_mrw      equ nv_mold + 1
nv_mpt      equ nv_mrw + 1
nv_mil      equ nv_mpt + 1
nv_pc       equ nv_mil + 1
nv_pxor     equ nv_pc + 1
nv_lovr     equ nv_pxor + 1      ; the overlay bit at nv_cupd's last frame (17.12.6)
nv_bmask    equ nv_lovr + 1
nv_stride   equ nv_bmask + 2
nv_pg0      equ nv_stride + 2
nv_pg1      equ nv_pg0 + 2
nv_ly       equ nv_pg1 + 2
nv_cols     equ nv_ly + 2
nv_px       equ nv_cols + 2
nv_py       equ nv_px + 2
nv_pw       equ nv_py + 2
nv_ph       equ nv_pw + 2
nv_psrc     equ nv_ph + 2
nv_psst     equ nv_psrc + 2
nv_r        equ nv_psst + 2
nv_s        equ nv_r + 2
nv_rows     equ nv_s + 2
nv_lw       equ nv_rows + 2
nv_lr0      equ nv_lw + 2
nv_lpt      equ nv_lr0 + 2
nv_lsplit   equ nv_lpt + 2
nv_fsi      equ nv_lsplit + 2
nv_fval     equ nv_fsi + 2
nv_fcw      equ nv_fval + 2
nv_flab     equ nv_fcw + 2
nv_ttl      equ nv_flab + 2
nv_tlo      equ nv_ttl + 2
nv_fskip    equ nv_tlo + 2
nv_bx       equ nv_fskip + 2
nv_by       equ nv_bx + 2
nv_bw       equ nv_by + 2
nv_bn       equ nv_bw + 2
nv_ppic     equ nv_bn + 2
nv_lvn      equ nv_ppic + 2
nv_sv       equ nv_lvn + 2
nv_cseg     equ nv_sv + 2
nv_cbk      equ nv_cseg + 2
nv_cofs     equ nv_cbk + 2
nv_crem     equ nv_cofs + 2
nv_pt0      equ nv_crem + 2
nv_hk       equ nv_pt0 + 2
nv_hdue     equ nv_hk + 2
nv_qsi      equ nv_hdue + 2
nv_mt       equ nv_qsi + 2
nv_mc       equ nv_mt + 2
nv_ms       equ nv_mc + 2
nv_fa       equ nv_ms + 2
nv_fcx      equ nv_fa + 2
nv_fcy      equ nv_fcx + 2
nv_dcx      equ nv_fcy + 2
nv_dy       equ nv_dcx + 2
nv_dsrc     equ nv_dy + 2
nv_dyy      equ nv_dsrc + 2
nv_dlen     equ nv_dyy + 2
nv_ml0      equ nv_dlen + 2
nv_mcy      equ nv_ml0 + 2
nv_mz       equ nv_mcy + 2
nv_mrisk    equ nv_mz + 2
nv_mjt      equ nv_mrisk + 2
nv_mrng     equ nv_mjt + 2
nv_mq       equ nv_mrng + 2
nv_qx       equ nv_mq + 2
nv_qy       equ nv_qx + 2
nv_qx2      equ nv_qy + 2
nv_cx0      equ nv_qx2 + 2
nv_cy0      equ nv_cx0 + 2
nv_cr       equ nv_cy0 + 2
nv_lx0      equ nv_cr + 2
nv_ly0      equ nv_lx0 + 2
nv_ldx      equ nv_ly0 + 2
nv_ldy      equ nv_ldx + 2
nv_cgat     equ nv_ldy + 2
nv_tb       equ nv_cgat + 16
nv_nbuf     equ nv_tb + 34
nv_dbuf     equ nv_nbuf + 10
nv_lvb      equ nv_dbuf + 32
nv_zero     equ nv_lvb + RRT_LIVEMAX ; (nv_lvb: a pod's four value lines, 17.12.3;
                                    ; a ship's six, 19.11.4: 128)
nv_lmask    equ nv_zero + 90
nv_ppid     equ nv_ppic + 1
nv_cgak     equ nv_lmask + 768       ; dw nv_cgat's colours (nv_ik, nv_pp)
                                    ; (the glyphs were here: TABLES', 13.4)
nv_mrect    equ nv_cgak + 2         ; 4 dw: the message slot's box
nv_pdws     equ nv_mrect + 8        ; db the POI the crosshair dwells on
nv_pdw0     equ nv_pdws + 1         ; dw ...since this tick
nv_xk       equ nv_pdw0 + 2         ; THE EXPANDER (18.9): db the kind asked
nv_xi       equ nv_xk + 1           ; db the POI
nv_xp       equ nv_xi + 1           ; 16 bytes: its record
nv_xname    equ nv_xp + 16          ; 9: its name, NUL-ended
nv_xstar    equ nv_xname + 9        ; 9: POI 0's
nv_xpar     equ nv_xstar + 9        ; 9: its parent's (the star's: none)
nv_xd       equ nv_xpar + 9         ; 6: a number in decimal
nv_xh       equ nv_xd + 6           ; dw mix(seed, i + 1)
nv_xh0      equ nv_xh + 2           ; dw mix(seed, 1)
nv_xnpl     equ nv_xh0 + 2          ; db planets
nv_xngt     equ nv_xnpl + 1         ; db gates
nv_xbnd     equ nv_xngt + 1         ; db the band
nv_xw       equ nv_xbnd + 1         ; dw the word lists' row (MODELS)
nv_xv       equ nv_xw + 2           ; 3 dw: x, y, 0
nv_prow     equ nv_xv + 6           ; NV_PUT'S ROW (N8): dw the row routine
nv_pcx      equ nv_prow + 2         ; dw its card bytes
nv_pdi0     equ nv_pcx + 2          ; dw the first row's card offset
nv_pdi      equ nv_pdi0 + 2         ; dw this row's
nv_pwrap    equ nv_pdi + 2          ; dw a row past the last bank (nv_rnext)
nv_p1x      equ nv_pwrap + 2        ; db 1: page 1 is nv_vcopy's (nv_vdraw)
; THE GALAXY MAP (G5, rrgmap.inc; REGULUS-SPEC 18.19)
nv_gal      equ nv_p1x + 1          ; db 1: mode MAP shows the galaxy
nv_gsel     equ nv_gal + 1          ; db the selection, a node
nv_gat      equ nv_gsel + 1         ; db here (run_node)
nv_greg     equ nv_gat + 1          ; db REGULUS
nv_ghome    equ nv_greg + 1         ; db home
nv_gn       equ nv_ghome + 1        ; db the nodes
nv_gk       equ nv_gn + 1           ; db the map's scale: a shift (Hercules 1)
nv_gringl   equ nv_gk + 1           ; db the ring's latch: this passage asked
nv_gmask    equ nv_gringl + 1      ; db a lane's dots (nv_gseg)
nv_gi       equ nv_gmask + 1        ; db, db, db: loops' nodes
nv_gj       equ nv_gi + 1
nv_gb       equ nv_gj + 1
nv_gpt      equ nv_gb + 1           ; db the info lines' pitch
nv_greach   equ nv_gpt + 1          ; db the scanner's reach, lanes (21.11)
nv_gqh      equ nv_greach + 1       ; db, db: the queue's head and tail
nv_gox      equ nv_gqh + 2          ; dw, dw: the map's corner
nv_goy      equ nv_gox + 2
nv_gw       equ nv_goy + 2          ; dw a line's bytes
nv_glo      equ nv_gw + 2           ; dw a name's rows above its node
nv_gy       equ nv_glo + 2          ; dw the info lines' first row
nv_gtoreg   equ nv_gy + 2           ; dw the selection's hops to REGULUS
nv_gaway    equ nv_gtoreg + 2       ; dw ...from here
nv_gcn      equ nv_gaway + 2        ; dw candidates
nv_gx0      equ nv_gcn + 2          ; dw x 4: a lane's ends
nv_gy0      equ nv_gx0 + 2
nv_gx1      equ nv_gy0 + 2
nv_gy1      equ nv_gx1 + 2
nv_gdx      equ nv_gy1 + 2          ; dw x 5: Bresenham's (nv_gstep: the score)
nv_gdy      equ nv_gdx + 2
nv_gsx      equ nv_gdy + 2
nv_gsy      equ nv_gsx + 2
nv_gerr     equ nv_gsy + 2
nv_gdat     equ nv_gerr + 2         ; 32: the hops from here
nv_gdist    equ nv_gdat + 32        ; 32: ...from the selection
nv_gq       equ nv_gdist + 32       ; 32: the queue; the candidates
nv_gtb      equ nv_gq + 32          ; 64: a line being made
nv_gsv      equ nv_gtb + 64         ; 12: THE SCAN's values (21.11, rrgal.scan_values;
nv_xdst     equ nv_gsv + 12         ;   the 12th the LAW's word, 28.11.11)         ; db THE EXPANDER's gate: its node, 0FFh
nv_xsec     equ nv_xdst + 1         ; dw ...its lane's transit
nv_xdn      equ nv_xsec + 2         ; 9: ...its name
nv_xlc      equ nv_xdn + 9          ; db (27.4) a run's gate's lane: its jump fuel
nv_gcst     equ nv_xlc + 1          ; 128: (27.4) each node's lane slots' jump fuel
nv_gkey     equ nv_gcst + 128       ; 32 dw: ...the fuel-cheapest keys from here
nv_gdn      equ nv_gkey + 64        ; db (27.4) the lanes' digits placed (nv_gdigs)
nv_gdc      equ nv_gdn + 1          ; 64 x (dw x, dw y): ...their cells
nv_mblk     equ nv_gdc              ; 128: the NAV block aside (nv_msave): only
                                    ; inside nv_mcost and nv_mcalc (the system
                                    ; map), and nv_gdc only inside nv_gopen (the
                                    ; galaxy map's opening) - never live together
%if NVB_SIZE > 256
 %error "rrscr: the NAV block past nv_gdc's room"
%endif
; THE COMPACT SCAN (17.12, the cockpit's part 2)
nv_pfull    equ nv_gdc + 256        ; db 1: the next nv_popen is the FULL scan
nv_chold    equ nv_pfull + 1        ; db 1: a compact scan stands under it
nv_hold     equ nv_chold + 1        ; 4: nv_psit .. nv_pkid as they stood
nv_fsel     equ nv_hold + 4         ; dw the flow's fields: a key's bit (0 all)
nv_fseen    equ nv_fsel + 2         ; dw ...and the keys shown (none twice)
; THE PODS (H6, rrpod.inc)
nv_podl     equ nv_fseen + 2        ; db the pod (thing + 1) that had its answer
nv_podi     equ nv_podl + 1         ; db the pod a scan shows (a thing)
nv_ptook    equ nv_podi + 1         ; db, db: stacks taken, stacks left
nv_pleft    equ nv_ptook + 1
nv_hstk     equ nv_pleft + 1        ; db the item's stack (nv_hput)
nv_hpass    equ nv_hstk + 1         ; db its pass
nv_hit      equ nv_hpass + 1        ; db, db: the item, the count left
nv_pmsk     equ nv_hit + 2          ; dd the usable cells
nv_brlost   equ nv_pmsk + 4         ; db the sections lost this frame (nv_breach)
nv_wkey     equ nv_brlost + 1       ; dw (12.10.10) the place's KEY, nv_kwork's
nv_wpoi     equ nv_wkey + 2         ; db ...its POI
nv_wkind    equ nv_wpoi + 1         ; db ...its kind
nv_podk     equ nv_wkind + 1        ; db the thing kind a scan shows (17.12.5)
nv_rsu      equ nv_podk + 1         ; dw nv_rngz's range in su
nv_fbm      equ nv_rsu + 2          ; dw 256 + the salvage bonus (nv_flive)
nv_fsc      equ nv_fbm + 2          ; dw the SCRAP to expect (nv_flive)
nv_fseg     equ nv_fsc + 2          ; dw the flow's segment (nv_fat: SCENE, or
                                    ; MODELS for the map's short scan)
nv_msy      equ nv_fseg + 2         ; dw the map's short scan: its next line's row
nv_brloss   equ nv_msy + 2          ; dw the section a breach lost: item, count
nv_gtl      equ nv_brloss + 2       ; dw nv_gtb's length (nv_gtext's runs)
; THE GALAXY MAP's lines (21.11.2): nv_gtext's
nv_gink     equ nv_gtl + 2          ; db the line's ink (AL)
nv_gry      equ nv_gink + 1         ; dw its row
nv_gbar     equ nv_gry + 2          ; dw the head's bar: its end (cells, then
                                    ; bytes); 7FFFh none
nv_gcp      equ nv_gbar + 2         ; dw the line's cache (0: none, the whole)
nv_gb0      equ nv_gcp + 2          ; dw, dw: the bytes drawn [b0, b1)
nv_gb1      equ nv_gb0 + 2
nv_gnme     equ nv_gb1 + 2          ; dw the head's NAME ends (cells; 0 none)
nv_gcache   equ nv_gnme + 2         ; 5 x NV_GCL: the info lines as drawn -
NV_GCC      equ 63                  ; 63 cells (nv_gtb's, the head's pad in
NV_GCL      equ NV_GCC + 1          ; them) and the ink (' ': a cleared page)
nv_gpage    equ nv_gcache + 5 * NV_GCL  ; db 1: the map's INTEL page (21.15.6)
nv_msk      equ nv_gpage + 1        ; db (22.3) the short scan's site byte
nv_lsite    equ nv_msk + 1          ; db HERE as nv_sitet last saw it
nv_stake    equ nv_lsite + 1        ; db (22.16.2) a take talk's POI + 1 (0 none)
nv_lsel     equ nv_stake + 1        ; db (24.13) THE LOG PAGE: the selection,
nv_lback    equ nv_lsel + 1         ; db where Esc goes (nv_gal; 0FFh flight),
nv_lask     equ nv_lback + 1        ; db ABANDON? asked, db the entries, db the
nv_ln       equ nv_lask + 1         ; row being put, db its inverse, db the
nv_lr       equ nv_ln + 1           ; header's type, dw its entry, ML_PLAYER db
nv_linv     equ nv_lr + 1           ; the slots shown
nv_ltyp     equ nv_linv + 1
nv_le       equ nv_ltyp + 1
nv_lslot    equ nv_le + 2           ; (ML_N: the END MISSION's slot 6 last,
nv_lpn      equ nv_lslot + ML_N     ; REGULUS-SPEC 25.4) db the player's own
nv_gwant    equ nv_lpn + 1          ; db the galaxy map's START + 1 (0: here)
nv_mwant    equ nv_gwant + 1        ; db the system map's first CHOICE + 1 (0: its
                                    ; own - 24.13, the log's Enter, 2026-12-11)
nv_lstp     equ nv_mwant + 1        ; db (24.13.1) the entry's header's steps
nv_lk       equ nv_lstp + 1         ; db the state row's items left; the
                                    ; standing strip's faction
nv_mpg      equ nv_lk + 1           ; db (17.12.1.5) the map's short scan: its
                                    ; page (0 the scan, 1 the PRICES), kept
nv_mpsf     equ nv_mpg + 1          ; db ...the PRICES page's market a surface's
nvx_fp      equ nv_mpsf + 1         ; NVX_NT dd: NAV's exports (rrnavx.inc)
; THE PRICE ENGINE's (rrtrade.inc, 28.14)
tr_cds      equ nvx_fp + 4 * NVX_NT ; dw the calling module's DS (a row's)
tr_lvl      equ tr_cds + 2          ; dw the station's price level
tr_seed     equ tr_lvl + 2          ; dw its seed
tr_sum      equ tr_seed + 2         ; dw a sale's sum
tr_legal    equ tr_sum + 2          ; dw x 4: the goods HERE may sell openly,
tr_prod     equ tr_legal + 2        ; PRODUCES (every producer's, 28.18), its
tr_pmd      equ tr_prod + 2         ; settled planets' goods, DEMANDS (bits of
tr_dem      equ tr_pmd + 2          ; the thirteen)
tr_sseed    equ tr_dem + 2          ; 3 dw: the stations' seeds
tr_smkt     equ tr_sseed + 6        ; db the stations with a market (bit k),
tr_sbk      equ tr_smkt + 1         ; db ...with a back room (written as a word)
tr_node     equ tr_sbk + 1          ; db HERE
tr_prim     equ tr_node + 1         ; db its primary
tr_lw       equ tr_prim + 1         ; db its LAW
tr_nst      equ tr_lw + 1           ; db its stations (0..3)
tr_spoi     equ tr_nst + 1          ; 3 db their POIs,
tr_sfac     equ tr_spoi + 3         ; 3 db factions,
tr_skind    equ tr_sfac + 3         ; 3 db kinds
tr_dd       equ tr_skind + 3        ; 3 db the DEMANDS draws (the count's, d0, d1)
tr_smk      equ tr_dd + 3           ; 3 db (28.18) the stations' goods (0FFh none),
tr_snrg     equ tr_smk + 3          ; 3 db ...the goods of the settled planets they
tr_bn       equ tr_snrg + 3         ; orbit (0FFh none); db tr_back's node, db
tr_bx       equ tr_bn + 1           ; its neighbour's slot
tr_lgl      equ tr_bx + 1           ; 3 db the legal stations (k)
tr_nlg      equ tr_lgl + 3          ; db ...their count
tr_ks       equ tr_nlg + 1          ; db the docked station's k
tr_gi       equ tr_ks + 1           ; db the good
tr_role     equ tr_gi + 1           ; db its role here
tr_nrole    equ tr_role + 1         ; db the node's role for it
tr_stk      equ tr_nrole + 1        ; db its stock, db its cap
tr_need     equ tr_stk + 2          ; db the need spent
tr_q        equ tr_need + 1         ; db a sale's units
tr_out      equ tr_q + 1            ; TR_NG x TR_REC: the market (tr_mkt)
; (28.11, 28.12, C1) the find, the surface market
tr_cfc      equ tr_out + TR_NG * TR_REC ; dd the cells found (tr_cfind), then
tr_cfu      equ tr_cfc + 4          ; dw the units, dw the fine, dd the VALUE
tr_cff      equ tr_cfu + 2          ; summed - contiguous (cleared as one)
tr_csum     equ tr_cff + 2
tr_cbm      equ tr_csum + 4         ; dw the scanner's bans (goods' bits)
tr_ndd      equ tr_cbm + 2          ; dw (28.17.4) NEEDED: the DEMANDS no
                                    ; backward neighbour makes (bits)
tr_hc       equ tr_ndd + 2          ; db the hidden cell (0FFh none)
tr_spl      equ tr_hc + 1           ; db the settled planet's POI
tr_want     equ tr_spl + 1          ; db the good it wants (0FFh none)
tr_rsr      equ tr_want + 1         ; db tr_eff's restock
tr_ceff     equ tr_rsr + 1          ; db tr_xcon's record's effective net
nv_sfac     equ tr_ceff + 1         ; db (28.11.6) the docking scan's faction
tr_sys      equ nv_sfac + 1         ; dw (C2) the economy's system seed
tr_kkey     equ tr_sys + 2          ; dw ...a keyed node's market key (tr_key)
tr_norec    equ tr_kkey + 2         ; db 1: no trade record applied (tr_kprices)
tr_snear    equ tr_norec + 1        ; db (28.17.5) the stations beside a settlement
tr_praw     equ tr_snear + 1        ; dw (28.18) the settled planets' goods (raw),
tr_brm      equ tr_praw + 2         ; dw ...the goods a back room buys, dw the
tr_hav      equ tr_brm + 2          ; goods made so far (tr_smake), dw the
tr_bkm      equ tr_hav + 2          ; BACKWARD neighbours' goods (tr_back)
SC_BSS      equ tr_bkm + 2 - rr_image_end
    RR_MODULE_END SC_BSS
