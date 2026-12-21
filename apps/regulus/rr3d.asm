; =============================================================================
; os8088 - apps/regulus/rr3d.asm - REGULUS RUN, module R3D (slot W2)
;
; The space renderer: SCENE in, COMPOSE and its dirty list out
; (docs/REGULUS-SPEC.md 11, docs/plans/completed/REGULUS-COMBAT-PLAN.md 4). THE
; SPECIFICATION IS tools/rrrender.py: for the same scene this module writes the
; same COMPOSE pixels, byte for byte, and the same dirty list, and advances the
; packet's dust exactly as rrrender.advance does. Every rounding rule below
; names the line of rrrender.py it reproduces; change one, change both.
;
;   transform   4.2-4.5: one projected centre and one range->scale lookup an
;               object; six IMULs scale the basis; exact multiples k*s by two
;               add chains; a vertex is three table reads a component.
;               Cull and shade are sums from multiples tables of the basis's z
;               components (to the level's cull extent) and of the light in
;               model space (to 7); hull order is the model's own table.
;   raster      4.7: convex polygons, top vertex, left chain i+1, right chain
;               i-1, 24-bit edges stepped by slopes from the reciprocal table.
;               An EDGE IS SET UP ONCE an object: the model names every edge
;               (rrmodel's edge ids) and the faces either side of it walk the
;               same cached start and slope. The span is written inline:
;               masked first byte, REP STOSB, masked last byte.
;   backdrop    4.11: sun (and its flare), planet (lit and night halves),
;               nebula (up to six discs); a disc is an N-gon through the
;               raster cores (r3_dverts, r3_dpoly).
;   dust        4.12: the packet's particles advanced by the producer's
;               motion, plotted outside the live boxes, erased pixel by pixel.
;   lines       4.13: horizontal and vertical fast paths, Bresenham else.
;   erase/list  4.10: last frame's boxes and dust to black; the list is
;               rrrender.dirty_list, slot by slot, then the dust bytes.
;
; THE CORES ARE PATCHED THROUGH DS. A face's four ink pattern bytes and the
; stride are written into the raster cores' immediates (r3c_*_patch,
; r3_setgeom): a table operand instead costs a memory read and two code
; bytes at five sites a row, about 15% of the row loop. That is correct
; wherever DS addresses the bytes CS executes - every real-mode bracket, which
; is what REGULUS-SPEC 6.3 asks for - and is the one thing R3D needs of a
; protected-mode bracket beyond the rest of the spine (REGULUS-SPEC 11.3).
;
; THE TABLES AND THE MODELS ARE IN THIS MODULE'S OWN IMAGE (generated at build
; time by tools/rrtables.py --emit and tools/rrmodel.py build --emit), not in
; the shared TABLES and MODELS segments: every hot read is then DS-relative
; with no override, and R3D is their only reader so far (FLT carries its own
; sine). The model blobs are CONVERTED in place at INIT into ready indices
; (r3_conv), so the image must not be INITed twice without a reload - which
; the spine never does (REGULUS-SPEC 7.1).
;
; NO PRODUCER: while SCENE's RRSF_EXT is clear (no producer has written it),
; the draw verb draws nothing - an empty dirty list, as for a packet already
; drawn (the developer demo that turned a model there is gone, the size pass:
; it flashed for the one frame a mode set drew). With RRSF_EXT
; set, a packet whose RRSC_SEQ equals RRSC_DRAWN is not redrawn at all (an
; empty dirty list): that is how a host pins a pose (tools/rrrender.py's
; pack_scene) and reads COMPOSE back while it stands still.
;
; FORMATS: RRF_1BPP (Hercules) and RRF_2BPP (CGA) draw into COMPOSE, as
; rrrender's own buffers. RRF_PLANAR16 (VP's mode 0Dh, REGULUS-SPEC 8.3) draws
; straight into the HIDDEN VRAM page (COMPOSE's RRD_HSEG) in 16 colours, with
; no list - rr3dp.inc is that path: the planar cores, spans, lines and dust,
; and the second set of history a page needs (each page shows the frame
; before last, so it erases what IT showed).
;
; THREE BUILDS OF THIS ONE SOURCE (REGULUS-SPEC 11.5). A machine only ever
; draws one format, so R3_FMT (the Makefile's -D, an RRF_*) picks the one
; this build carries: its cores, walks, spans, inks, list and table sizes,
; and nothing of the other two. RRF_1BPP is R3D (build/rr3dh.bin),
; RRF_2BPP is R3DC (rr3dc.bin), RRF_PLANAR16 is R3DP (rr3dp.bin); the door
; loads the one its adapter needs into slot W2 (regulus.asm, rr_mapid), as it
; loads VP for VID. A build handed another format's geometry draws nothing.
; =============================================================================
    cpu 8086
%include "rrabi.inc"

%ifndef R3_FMT
 %error "R3_FMT: rr3d.asm is built once a format (-DR3_FMT=1, 2 or 4: an RRF_*) - see the Makefile's rr3d rule"
%endif
%if R3_FMT == RRF_1BPP
 %define R3_ID RRM_R3D
%elif R3_FMT == RRF_2BPP
 %define R3_ID RRM_R3DC
%elif R3_FMT == RRF_PLANAR16
 %define R3_ID RRM_R3DP
%else
 %error "R3_FMT is not an RRF_* this renderer draws"
%endif
%assign R3_P16 (R3_FMT == RRF_PLANAR16)
%if R3_P16                          ; the RIGHT edge's register: BP on the
 %define R3RX bp                    ; planar cores; BX on 1bpp and 2bpp, whose
%else                               ; cores index their byte tables with it
 %define R3RX bx                    ; (BP is then the row's offset)
%endif
%ifdef R3_CARD                      ; R3DH: the 1bpp format drawn STRAIGHT INTO
 %if R3_FMT != RRF_1BPP             ; THE HIDDEN HERCULES PAGE (REGULUS-SPEC
  %error "R3_CARD is the Hercules card's: R3_FMT=1"  ; 8.4): COMPOSE's cores,
 %endif                             ; the card's row step (R3HSTEP)
 %undef R3_ID
 %define R3_ID RRM_R3DH
 %assign R3_HC 1
%else
 %assign R3_HC 0
%endif
%assign R3_PG (R3_P16 | R3_HC)      ; a PAGE, not COMPOSE: history by page, no
                                    ; list, an erase exact to the byte
%if R3_FMT == RRF_2BPP               ; a card byte's pixels: x >> R3_SH, x & R3_PM
 %assign R3_SH 2
%else
 %assign R3_SH 3
%endif
%assign R3_PM (1 << R3_SH) - 1
%if R3_P16                          ; the format's cores, pattern patchers,
 %define R3_CVT r3_cvtt             ; span (a line's row) and line: the
 %define R3_PATV r3_patv            ; planar ones are a VGA's or an EGA's,
 %define R3_LSPAN r3_spanpl         ; copied at the mode set (r3_pgeom);
 %define R3_LINE r3_linep           ; COMPOSE's are fixed
%else
 %define R3_CVT r3_cvt
 %define R3_PATV r3_patchv
 %define R3_LSPAN r3_span
 %define R3_LINE r3_line
%endif

    RR_MODULE R3_ID, RRS_W2
        RR_VERB r3_init             ; 0 INIT
        RR_VERB r3_exit             ; 1 EXIT
        RR_VERB r3_info             ; 2 INFO
        RR_VERB r3_ok               ; 3 SELFTEST
        RR_VERB r3_draw             ; 4 RRV_W2_DRAW
    RR_VERBS_END

%define G(x) (rr_ctx + RRC_GEOM + (x))
R3_VER      equ 0x0200
R3_ZMIN     equ 16                  ; rrrender Z_MIN
R3_MARGIN   equ 3                   ; rrrender BOX_MARGIN
R3_MAXV     equ 20                  ; vertices a level may have (rrmodel BUDGET)
R3_MAXE     equ 32                  ; edges a level may have (rrmodel MAX_EDGES)
R3_NCM      equ 4                   ; rrrender NOCLAMP_MARGIN
R3_XM       equ 4                   ; rrrender PERSP_XM: the by-x tables' margins
%if R3_FMT == RRF_PLANAR16          ; BY X: the first byte and the pixel's
 %define R3_XLB r3_lb               ; bits - planar, words by x * 2 (r3_lb,
%else                               ; r3_lm's odd bytes, r3_pix); the others
 %define R3_XLB r3_lbB              ; the cores' BYTE table by x, and the
%endif                              ; pixel by x & R3_PM (r3_tpix: 11.4.2)
R3_PK       equ 1129                ; rrrender PERSP_K (RRSOL_PERSP, 11.3.3)
R3_PZN      equ 16                  ; rrrender PERSP_ZN: the near plane
R3_PSPLIT   equ 11                  ; rrrender PERSP_SPLIT
%if R3_PSPLIT != 11
 %error "r3_ppoly .sq shifts by 11 as a byte move and three"
%endif
R3_PMAXC    equ 4 + 5               ; rrrender PERSP_MAXC, clipped by five planes
R3_PMAXP    equ 48                  ; rrrender PERSP_MAXP
R3_PCC      equ 24                  ; cuts kept a frame (r3_pcutc)
R3_NSLOT    equ 3                   ; rrrender NSLOT: the backdrop, 2 objects
R3_IL       equ 4 * R3_NSLOT        ; r3_cur/r3_prv + R3_IL: db the BACKDROP's
R3_HSZ      equ R3_IL + 2           ; box is interlaced (11.3.1), then a pad
R3_LVHDR    equ 10                  ; a mesh record's header (rrmodel)
R3_MHDR     equ 4                   ; a model blob's: 'RM', R3_MVER, radius -
R3_MVER     equ 2                   ; then its ONE mesh (RR_ABI 188: no levels)

; a projected vertex
V_X16       equ 0                   ; dw vx' = vx16 + 8w + 8 (1/16 px): the pixel
                                    ;    is vx' SAR 4, its 1/256 (vx' & 15) << 4
V_ROW       equ 2                   ; dw the view row
V_SIZE      equ 4

; an edge being walked (left or right chain): its slope, which the raster
; cores add each row (its x is in registers)
E_DF        equ 0                   ; db slope, 1/256 a row
E_DI        equ 1                   ; dw slope, whole pixels a row (after its
E_SIZE      equ 4                   ; 1/256: the word at E_DF is the slope as a
                                    ; kept ship's segment holds it, r3_skseg)

; an object's frame state
O_OK        equ 0                   ; db transformed and in view
O_HB        equ 1                   ; db it has a box
O_LV        equ 2                   ; dw its level record
O_HFP       equ 4                   ; dw -> four words: each hull's first face
O_RANGE     equ 6                   ; dw
O_ZT        equ 8                   ; 3 dw basis z >> 4 (rrrender zt)
O_LO        equ 14                  ; 3 dw light in model space (rrrender lo)
O_BOX       equ 20                  ; 4 db x0 byte, row0, x1 byte, row1 (excl.)
O_PL        equ 24                  ; dw its planes
O_HL        equ 26                  ; dw its hull table
O_NC        equ 28                  ; db 1: no span can leave the view's sides
O_PP        equ 29                  ; db 1: RRSOL_PERSP, drawn in true perspective
O_VB        equ 30                  ; R3_MAXV x V_SIZE: the projected vertices
O_SIZE      equ O_VB + R3_MAXV * V_SIZE

R3_DMARGIN  equ 2                   ; rrrender DISC_MARGIN
R3_DRMAX    equ 127                 ; rrrender DISC_RMAX
R3_TKN      equ 8                   ; KEPT discs (r3_ddisc): a power of two
R3_TRY      equ 47                  ; ...the tallest ry kept, and a table's
R3_TKSZ     equ 4 + (2 * R3_TRY + 2) * 2    ; bytes: two words, then 2 a row (signed bytes)
; A KEPT SHIP (REGULUS-SPEC 11.3.6, rrrender.ship_keep): a slot's record
R3_TPMAX    equ 56                  ; a template's op list turns this many points at
                                    ; most (52: tests/unit/t_regulus_bdtpl.py)
R3_KTHR     equ 384                 ; rrrender SHIP_THR: 1/256 px an axis's tip moves
R3_KFIRST   equ 2                   ; rrrender SHIP_FIRST: times R3_KTHR for a record's
                                    ; FIRST replay (1: the same; 2: twice)
R3_KBUF     equ 512                 ; rrrender SHIP_KBUF: the faces' and segments' bytes
R3_KFSZ     equ 2                   ; a face (SHIP_FACE): db its ink, db 80h - no
                                    ; segment's first row is 80xxh; ink 0FFh: the end
R3_KSSZ     equ 14                  ; a segment (SHIP_SEG): dw the first row, the row
                                    ; after its last, x0, x1 (whole pixels), their
                                    ; 1/256 (DX), db the left slope's 1/256, its
                                    ; whole pixels, the right's
R3_KFLASH   equ 7                   ; rrrender FLASH_INK (hull, shade 7)
K_ST        equ 0                   ; db 0 none, 1 KEPT, 2 KEPT and replayed this
                                    ;    frame, 4 to be recorded
K_MW        equ 2                   ; dw the packet's RRSO_MODEL and RRSO_LEVEL
K_SX        equ 4                   ; 3 dw sx[i]: an axis's step, 1/256 px
K_SY        equ 10                  ; 3 dw sy[i]
K_CX        equ 16                  ; dw cx16, cy16
K_CY        equ 18
K_EXT       equ 20                  ; 4 dw the vertices' px min, row min, px max, row max
K_DX        equ 28                  ; dw this frame's move, whole pixels
K_DY        equ 30
K_BUF       equ 32
R3_KSZ      equ K_BUF + R3_KBUF
%macro R3SHL12 0                    ; DX:AX = AX << 12, signed: IMUL's
    mov dx, ax                      ; product by 4096 in under half its
    mov cl, 4                       ; cycles. Clobbers CL
    sar dx, cl
    mov ah, al
    shl ah, cl
    xor al, al
%endmacro
%macro R3SHR4 0                     ; AX = DX:AX >> 4, unsigned
 %rep 4
    shr dx, 1
    rcr ax, 1
 %endrep
%endmacro

; THE ORDER OF THIS FILE IS THE SAME-OFFSET ORDER (REGULUS-SPEC 7.5.1), not
; the order of the subjects: every macro first (the next block), then every
; routine whose bytes are the SAME LENGTH in all four builds (h, c, p, k), so
; each sits at one offset in every build and rrdelta.py's delta under it is
; zero; then the routines whose length differs, those that still agree in
; h, c and k first (only p differs) and those that differ more after them;
; then r3_ppat, the sites and the bss. A routine falling through into the
; next, or reaching it by a short jump, keeps its neighbour. A NEW routine,
; or one whose length becomes build-dependent, goes in the matching part:
; in the front part a build-dependent length moves every routine after it
; in the builds that differ, which costs disk and nothing else.

; r3_iltab - the patches: dw the word, what it is with no interlace, and aware
%macro R3ILP 3
    dw %1, %2, %3
%endmacro
%macro R3ILC 3                      ; a CALL's operand: %2, or %3 while aware
    dw %1, %2 - (%1 + 2), %3 - (%1 + 2)
%endmacro
; =============================================================================
; THE RASTER CORES. Entered by `jmp [r3_cvt + (core * 2 + (y & 1)) * 2]` with
;   SI = the left edge's x, BX = the right edge's (whole pixels, x + 1/2:
;        rrrender's (x + 128) >> 8), DH / DL their 1/256 (planar: the right
;        edge in BP and the row in BX - rr3dp.inc)
;   BP = the row's offset in COMPOSE; the offset after the last is patched
;        into .be0 and .be1 (planar: [r3_bend])
;   CH = 0 (every path through a row leaves it so: REP STOSB counts CL)
;   ES = COMPOSE
; and back to r3p_segend when the segment's rows are done. A row:
;   x0 = max(xl, 0), x1 = min(xr, W) (r3c_clip only); nothing if x0 >= x1
;   r3_lbB / r3_lmB by x0: the first byte and the bits of it the span keeps;
;   r3_rbB / r3_rmB by x1: the last byte less one and its kept bits - BYTE
;   tables indexed by the edge registers themselves (no doubling, no word
;   read: r3c_clip puts the clamped x0 and x1 in SI and BX for the row).
;   The end bytes are masked,
;   new = ((old ^ pat) & keep) ^ pat; the middle is REP STOSB
;   both edges step: frac += dfrac; x += dint + carry
; One code for 1bpp and 2bpp: the tables are built and the view width and
; stride patched in at the mode set (r3_setgeom), the ink's pattern bytes
; patched in when a face's ink differs from the core's last (the seven .x?
; sites of each phase, r3c_*_patch).
; =============================================================================
;
; TWO PHASES, NOT FOUR: every 1bpp and 2bpp ink's pattern repeats every two
; rows (tools/rrtables.py refuses one that does not), so a core is two rows,
; row & 1, and an ink is ten bytes patched. Phase 0 falls into phase 1 (its
; end test is a JE not taken); phase 1 jumps back. Each phase's out-of-line
; paths sit outside the loop: phase 0's before it, phase 1's after it.
;   the row's END is an immediate (.be?), patched by r3p_seg a segment
;   a row of two bytes (CL = 1, 20% of a gunship's) is one WORD read and
;   written: CX is then both bytes' kept bits, the pattern a word (.xw, .xv)
; =============================================================================
%assign R3_TABC 0                   ; 1 while r3c_tab is laid: the KEPT spans' core
%macro R3ROWOUT 3                   ; a phase's out-of-line paths
.w2%1:
 %if %3
    mov cl, ah                      ; two bytes: CL = the first's bits drawn,
  %if %2 == 0                       ; CH = the second's - one word (the
    mov ch, [r3_rmN + bx]           ; clamping core's CH holds it already)
  %endif
    or [es:di], cx
 %else
    mov cl, ah                      ; two bytes: CL = the first's bits kept,
  %if %2 == 0                       ; CH = the second's - one word
    mov ch, [r3_rmB + bx]
  %endif
    mov ax, [es:di]
.xw%1:
    xor ax, strict word 0
    and ax, cx
.xv%1:
    xor ax, strict word 0
    stosw
 %endif
    xor ch, ch                      ; (CH = 0 again: the cores' invariant)
    jmp short .q%1
.o%1:
 %if %3
  %if %2
    and ah, ch                      ; one byte: draw what both ends draw
  %else
    and ah, [r3_rmN + bx]
  %endif
 %else
  %if %2
    or ah, ch                       ; one byte: keep what either end keeps
  %else
    or ah, [r3_rmB + bx]
  %endif
 %endif
    jmp short .t%1
 %if %2
.fl%1:
    xor ax, ax
    jmp .al%1
.fr%1:
    mov cx, [r3_w]
    jmp .ar%1
 %endif
%endmacro
; A ROW'S FIRST THREE BYTES ARE PINNED (R3LE_*: each kind's, as a word and a
; byte): r3_lace writes a JMP over a phase-1 entry's and puts these back.
R3LE_TABW   equ 98ACh               ; lodsb / cbw / add ax, dx's first
R3LE_TABB   equ 01h
R3LE_CLW    equ 0F089h              ; mov ax, si / mov cx, bx's first
R3LE_CLB    equ 89h
R3LE_FRW    equ 0DE39h              ; cmp si, bx / jge's opcode
R3LE_FRB    equ 7Dh
%macro R3ROW 3                      ; %1 = phase (row & 1), %2 = clamp, %3 = WHITE
.p%1:
 %if %2
  %if R3_TABC                       ; a KEPT span (r3_tdisc): x1 then x0, each
    lodsb                           ; less the centre's pixel, which is DX
    cbw                             ; (signed bytes: rx <= 126, r3_ddisc)
    db 01h, 0D0h                    ; add ax, dx (R3LE_TAB*)
    xchg ax, cx
    lodsb
    cbw
    add ax, dx
  %else
    db 89h, 0F0h                    ; mov ax, si (R3LE_CL*)
    db 89h, 0D9h                    ; mov cx, bx
    or ax, ax
  %endif
    js .fl%1
.al%1:
    cmp cx, strict word 0           ; W
.w%1:
    jg .fr%1
.ar%1:
    cmp ax, cx
    jge .s%1
    mov di, cx                      ; the clamped x0 and x1 index the tables
    mov cl, [r3_rbB + di]           ; through DI, the edges left as they are:
  %if %3                            ; CL = the last byte less one, CH its
    mov ch, [r3_rmN + di]           ; bits drawn (WHITE) or kept, to the
  %else                             ; row's end; AH the first's, AL the
    mov ch, [r3_rmB + di]           ; first byte and DI it as a word
  %endif
    xchg ax, di
  %if %3
    mov ah, [r3_lmN + di]
  %else
    mov ah, [r3_lmB + di]
  %endif
    mov al, [r3_lbB + di]
    mov di, ax                      ; (DI = AL zero-extended: no word table
    and di, 0FFh                    ; of first bytes by x0, 8.2.1's pass)
    sub cl, al                      ; CL = the middle's bytes: ZF two bytes,
 %else                              ; SF one
    db 39h, 0DEh                    ; cmp si, bx (no clamp: the edges index
    jge .s%1                        ; the tables; R3LE_FR*)
    mov al, [r3_lbB + si]           ; AL = the first byte
    mov cl, [r3_rbB + bx]           ; CL = the last byte less one (CH = 0)
    sub cl, al                      ; CL = the middle's bytes: ZF two bytes,
    cbw                             ; SF one (CBW, XCHG, LEA and MOV keep
    xchg ax, di                     ; the flags)
 %endif
 %if R3_HC
    lea di, [bp + di]               ; DI = the first byte (BP = the row's)
 %else
    lea di, [word bp + di + 0]      ; DI = the first byte: BP is the row's
.lb%1:                              ; offset less the segment's end, the end
 %endif                             ; PATCHED here (r3p_seg)
 %if %3                             ; WHITE (every pattern byte FFh): an end
  %if %2 == 0                       ; byte ORs its DRAWN bits, one RMW
    mov ah, [r3_lmN + si]
  %endif
    jz .w2%1
    js .o%1
    or [es:di], ah
    inc di
  %if %2
    mov ah, ch                      ; AH = the last byte's bits drawn, CH = 0
    mov ch, 0
  %endif
    mov al, 0FFh
    rep stosb                       ; (leaves CX = 0)
  %if %2 == 0
    mov ah, [r3_rmN + bx]           ; AH = the last byte's bits drawn
  %endif
.t%1:
    or [es:di], ah
 %else
  %if %2 == 0
    mov ah, [r3_lmB + si]           ; AH = the first byte's bits kept
  %endif
    jz .w2%1                        ; (two bytes: a word)
    js .o%1                         ; (one byte)
    mov al, [es:di]
.xa%1:
    xor al, 0
    and al, ah
.xb%1:
    xor al, 0
    stosb
  %if %2
    mov ah, ch                      ; AH = the last byte's bits kept, CH = 0
    mov ch, 0                       ; for the middle
  %endif
.xc%1:
    mov al, 0
    rep stosb                       ; (leaves CX = 0)
  %if %2 == 0
    mov ah, [r3_rmB + bx]           ; AH = the last byte's bits kept
  %endif
.t%1:
    mov al, [es:di]
.xd%1:
    xor al, 0
    and al, ah
.xe%1:
    xor al, 0
    stosb
 %endif
.q%1:
.s%1:
 %if R3_TABC == 0                   ; (a kept span's row steps nothing: LODSW has)
    add dh, strict byte 0           ; the left edge's slope, PATCHED (r3_lnext):
.lf%1:                              ; its whole pixels a SIGNED BYTE (the slope's
    adc si, strict byte 0           ; high byte, CBW'd), so a 3-byte ADC
.li%1:
    add dl, strict byte 0           ; ...and the right's (r3_rnext)
.rf%1:
    adc bx, strict byte 0
.ri%1:
 %endif
 %if R3_HC                          ; the CARD: an even view row is bank 0 or
    add bp, R3_HBANK                ; 2 (VY = 0 mod 4), one bank on; an odd
  %if %1                            ; one 1 or 3, and from 3 the next group
    jns %%k                         ; of four (R3HSTEP)
    sub bp, R3_HWRAP
%%k:
  %endif
    cmp bp, strict word 0           ; the segment's end (r3p_seg)
.be%1:
 %else
.sb%1:
    add bp, byte 0                  ; STRIDE: zero at the segment's end
 %endif
    je .e
 %if %1
    jmp .p0
.e:
  %if R3_TABC
    ret                             ; (r3_tdisc's caller)
  %else
    jmp r3p_segend
  %endif
 %endif
%endmacro
%macro R3CORE 3                     ; %1 = its name, %2 = clamp, %3 = WHITE
%1:
    R3ROWOUT 0, %2, %3
    R3ROW 0, %2, %3
    R3ROW 1, %2, %3
    R3ROWOUT 1, %2, %3
 %if R3_TABC                        ; INTERLACED (r3_lace): a phase-1 row is
.k1:                                ; stepped past, not drawn - its entry's
    add si, 2                       ; first three bytes a JMP to THE ROW'S OWN
    jmp .s1                         ; STEP (.s1: the edges by their patched
 %endif                             ; slopes, the row, the end test) while the
                                    ; backdrop is drawn; a kept span's row
                                    ; passes its two bytes first (.k1)
 %if %3 == 0
; %1_patch - SI -> an ink's pattern bytes (rows 0 and 1), into the sites
%1_patch:
 %assign ph 0
 %rep 2
    lodsb
    mov [%1.xa %+ ph + 1], al
    mov [%1.xb %+ ph + 1], al
    mov [%1.xc %+ ph + 1], al
    mov [%1.xd %+ ph + 1], al
    mov [%1.xe %+ ph + 1], al
    mov ah, al
    mov [%1.xw %+ ph + 1], ax
    mov [%1.xv %+ ph + 1], ax
  %assign ph ph + 1
 %endrep
    ret
 %endif
%endmacro
%macro R3SEGEND 1                   ; DI = the segment's end, into core %1
 %if R3_HC
    mov [%1.be0 - 2], di
    mov [%1.be1 - 2], di
 %else
    mov [%1.lb0 - 2], di
    mov [%1.lb1 - 2], di
 %endif
%endmacro
; r3_lnext / r3_rnext - rrrender polygon's start() for the left chain (i+1)
; and the right (i-1), from the corner [r3_cl] / [r3_cr]: past level edges
; to the next edge that runs DOWN from the chain's corner, set up into SI, DH
; and r3_le's slope (BP, DL, r3_re) and [r3_ly1] ([r3_ry1]); the chain's
; corner becomes that edge's bottom. CF = 1: the chain turns upward (no
; edge). They keep the other edge's registers and clobber AX, BX, CX, DI.
; An edge: its start is the top vertex's x + 1/2 and 1/256 (vx' SAR 4,
; (vx' & 15) << 4); its slope rrrender edge_slope: m = (8 dx16 * RECIP[dy])
; >> 14, IMUL then two SHL/RCL (floor), 1/256 pixel a row in 16 bits signed
; - the whole pixels its high byte (CBW makes the word), the 1/256 its low.
; RECIP[0] = RECIP[1] = 0 is the one-row edge that never steps; rrrender's
; selfcheck proves dy <= RECIP_MAX and |dx16| < 4096 (so 8 dx16 is a word)
; for every model on every adapter.
;
; In 1bpp and 2bpp each edge's slope is also PATCHED into the raster core's
; step (R3SLOPE: DL = its 1/256, AL = its whole pixels, a signed byte - the
; ADC's sign-extended immediate, 3 bytes, not 4): an immediate is 4
; bytes a row cheaper to fetch than a memory operand, and with two phases a
; core and only the object's core patched that is four stores an edge
; against some 46 cycles a row. r3_le and r3_re keep the slope too, for the
; rows above the view (r3p_seg's .st) and the planar cores.
%macro R3PSLOPE 1                   ; the planar cores' (one row): the card's
    mov bx, [r3_sksl]               ; and the object's core alone (11.3.3.2) -
 %ifidn %1, l                       ; its four slope bytes, 3 apart, where
    mov [bx], dl                    ; r3_pcore said (no dispatch an edge)
    mov [bx + 3], al
 %else
    mov [bx + 6], dl
    mov [bx + 9], al
 %endif
%endmacro
%macro R3SLOPE1 2                   ; %1 = the core, %2 = l or r
    mov [%1.%2f0 - 1], dl
    mov [%1.%2f1 - 1], dl
    mov [%1.%2i0 - 1], al
    mov [%1.%2i1 - 1], al
%endmacro
%macro R3SLOPE 1                    ; %1 = l or r: into r3_core's core -
    mov [r3c_clip.%1f0 - 1], dl     ; four plain stores, their ADDRESSES
r3_s%1f0:                           ; patched for the core by r3_kink when
    mov [r3c_clip.%1f1 - 1], dl     ; the core changes (r3_kadr), so an
r3_s%1f1:                           ; edge pays no dispatch
    mov [r3c_clip.%1i0 - 1], al
r3_s%1i0:
    mov [r3c_clip.%1i1 - 1], al
r3_s%1i1:
%endmacro
; the walks: (x major, y major) x (right, left) x (1, 2 bits a pixel), in
; chunks of [r3_lk] steps with a boundary point recorded at each chunk's
; start and the walk's end (rrrender.line_pieces).
; In: SI = x, BP = y, DI = the byte, AH = the pixel, BL = the colour.
%macro R3XSTEP 2-3 1                ; one pixel in x: %1 bits a pixel, %2 +-1
 %if %2 > 0                         ; (%3 = 0: SI is not x - R3FIN's loops)
  %if %3
    inc si
  %endif
  %rep %1
    ror ah, 1
  %endrep
    adc di, 0
 %else
  %if %3
    dec si
  %endif
  %rep %1
    rol ah, 1
  %endrep
    sbb di, 0
 %endif
%endmacro
; R3YT - a TESTED walk's row step, BP the new row: [r3_lst] in COMPOSE; on
; the Hercules card the step by the new row's bank (r3_hstdn / r3_hstup,
; [r3_lstt]) - modular, so it holds for a row anywhere, in the view or not.
; R3YF - an UNTESTED walk's (the chunk is in the view, DI on the screen): after
; `add di, bp` (BP = a bank, either way) the wrap, when the sign says the bank
; step left the page (R3HSTEP). Nothing in COMPOSE. Both keep every register.
%macro R3YT 0
 %if R3_HC
    push bx
    mov bx, bp
    and bx, 3
    shl bx, 1
    add bx, [r3_lstt]
    add di, [bx]
    pop bx
 %else
    add di, [r3_lst]
 %endif
%endmacro
%macro R3YF 0
 %if R3_HC
    jns %%k
    sub di, [r3_lfix]
%%k:
 %endif
%endmacro
; R3FIN / R3FOUT - round a walk's untested chunk (.f): x and y are not kept
; pixel by pixel there, so SI and BP carry the minor axis's step (x major:
; SI = dy, BP = the row step) and BH counts the minor steps; R3FOUT puts x
; and y back: the major axis by the chunk's steps, the minor by BH's.
%macro R3FIN 0
    push si
    push bp
    push cx
    mov si, [r3_ldy]
    mov bp, [r3_lst]
    mov bh, 0
%endmacro
%macro R3FOUT 2                     ; %1 = 1 y major, %2 = x's direction
    pop cx
    pop bp
    pop si
 %if %1
    xchg cx, bx                     ; (CX = y's steps: BX = the chunk's)
    mov cl, ch                      ; CX = x's steps
    xor ch, ch
  %if %2 > 0
    add si, cx
  %else
    sub si, cx
  %endif
    mov cx, bx                      ; CX = y's
    xor bh, bh
    mov bl, [r3_lsol]               ; (BL the colour again)
    cmp word [r3_lsy], 0
    jl %%m
    add bp, cx
    jmp short %%d
%%m:
    sub bp, cx
%%d:
 %else
  %if %2 > 0
    add si, cx
  %else
    sub si, cx
  %endif
    mov cl, bh                      ; CX = y's steps
    xor ch, ch
    cmp word [r3_lsy], 0
    jl %%m
    add bp, cx
    jmp short %%d
%%m:
    sub bp, cx
%%d:
 %endif
%endmacro
%macro R3PLOT 0-1 0                 ; (the view's w and h PATCHED, r3_ppat)
    cmp si, strict word 0           ; %1: 0 COMPOSE, 1 a VGA's page (write
..@r3_pw %+ R3NPLOT:                ; mode 3: the byte is the mask), 2 an
    jae %%n                         ; EGA's (the bit mask register)
    cmp bp, strict word 0
..@r3_ph %+ R3NPLOT:
    jae %%n
 %assign R3NPLOT R3NPLOT + 1
    R3DOT %1
%%n:
%endmacro
%macro R3DOT 1                      ; R3PLOT's write, the pixel known in view
 %if %1 == 0
    mov al, [es:di]
    xor al, bl
    and al, ah
    xor [es:di], al
 %elif %1 == 3                      ; (COMPOSE, the colour every bit lit)
    or [es:di], ah
 %elif %1 == 1
    and [es:di], ah                 ; (read mode 1: the latches, the mask)
 %else
    push dx
    mov dx, 3CEh
    mov al, 8
    out dx, al
    inc dx
    mov al, ah
    out dx, al
    pop dx
    or [es:di], al                  ; (the latches; set/reset's data)
 %endif
%endmacro
; R3INVIEW %1 - after R3CHUNK (CX = the chunk's steps, > 0): to .f, the walk's
; loop with no view test, when every pixel the chunk plots is in the view -
; x from SI by at most CX - 1 in its direction %1 (+-1), y from BP by at most
; CX - 1 in [r3_lsy]'s. A line's pixels are tested a CHUNK at a time rather
; than one at a time (a test is 12 of a pixel's 33 bytes); a chunk that
; crosses the view's edge takes the tested loop. Keeps every register.
%macro R3INVIEW 1
    push ax
    push dx
    mov ax, cx
    dec ax
    cmp si, [r3_w]
    jae %%s
    mov dx, si
 %if %1 > 0
    add dx, ax
 %else
    sub dx, ax
 %endif
    cmp dx, [r3_w]
    jae %%s
    cmp bp, [r3_h]
    jae %%s
    mov dx, bp
    cmp word [r3_lsy], 0
    jl %%u
    add dx, ax
    jmp short %%c
%%u:
    sub dx, ax
%%c:
    cmp dx, [r3_h]
    jae %%s
    pop dx
    pop ax
    jmp .f
%%s:
    pop dx
    pop ax
%endmacro
%macro R3BND 0                      ; a boundary point: (SI, BP)
    push di
    mov di, [r3_lbq]
    mov [di], si
    mov [di + 2], bp
    add di, 4
    mov [r3_lbq], di
    pop di
%endmacro
%macro R3CHUNK 1                    ; %1 = the walk's steps: CX = this chunk's
    R3BND
    mov cx, [r3_lk]
    cmp cx, [r3_lrem]
    jbe %%c
    mov cx, [r3_lrem]
%%c:
    sub [r3_lrem], cx
%endmacro
%macro R3WALKX 3-4 0                ; x major (%4: R3PLOT's kind)
%1:
    mov cx, [r3_ldx]
    mov [r3_lrem], cx
    mov dx, cx
    shr dx, 1
.ch:
    R3CHUNK 0
    jcxz .e
    R3INVIEW %3
.l:
    R3PLOT %4
    sub dx, [r3_ldy]
    jge .k
    add bp, [r3_lsy]
    R3YT
    add dx, [r3_ldx]
.k:
    R3XSTEP %2, %3
    loop .l
.n:
    cmp word [r3_lrem], 0
    jne .ch
.e:
    R3PLOT %4                       ; the last point
    R3BND
    ret
.f:                                 ; (the chunk is in the view: R3INVIEW)
    R3FIN
 %if %4 == 0
    cmp bl, 0FFh                    ; every bit lit: the plot is one OR
    je .fo
 %endif
    R3FLX fl, %2, %3, %4
.fe:
    R3FOUT 0, %3
    jmp .n
 %if %4 == 0
    R3FLX fo, %2, %3, 3
    jmp short .fe
 %endif
%endmacro
%macro R3FLX 4                      ; x major's untested loop .%1 (R3DOT %4)
.%1:
    R3DOT %4
    sub dx, si                      ; err -= dy
    jge .%1k
    add di, bp                      ; a row
    R3YF
    add dx, [r3_ldx]
    inc bh                          ; (rows stepped)
.%1k:
    R3XSTEP %2, %3, 0
    loop .%1
%endmacro
%macro R3WALKY 3-4 0                ; y major
%1:
    mov cx, [r3_ldy]
    mov [r3_lrem], cx
    mov dx, cx
    shr dx, 1
.ch:
    R3CHUNK 0
    jcxz .e
    R3INVIEW %3
.l:
    R3PLOT %4
    sub dx, [r3_ldx]
    jge .k
    R3XSTEP %2, %3
    add dx, [r3_ldy]
.k:
    add bp, [r3_lsy]
    R3YT
    loop .l
.n:
    cmp word [r3_lrem], 0
    jne .ch
.e:
    R3PLOT %4
    R3BND
    ret
.f:                                 ; (the chunk is in the view: R3INVIEW)
    R3FIN
    mov si, [r3_ldx]                ; (y major: SI = dx)
 %if %4 == 0
    cmp bl, 0FFh                    ; every bit lit: the plot is one OR
    je .fo
 %endif
    R3FLY fl, %2, %3, %4
.fe:
    R3FOUT 1, %3
    jmp .n
 %if %4 == 0
    R3FLY fo, %2, %3, 3
    jmp short .fe
 %endif
%endmacro
%macro R3FLY 4                      ; y major's untested loop .%1 (R3DOT %4)
.%1:
    R3DOT %4
    sub dx, si                      ; err -= dx
    jge .%1k
    R3XSTEP %2, %3, 0
    add dx, [r3_ldy]
    inc bh                          ; (columns stepped)
.%1k:
    add di, bp                      ; a row
    R3YF
    loop .%1
%endmacro
; THE UNROLLED WALKS - a line WHOLLY IN THE VIEW (r3_line's .gen picks them:
; both ends in the view - the walk is monotone between them - and the plot
; an OR, a lit dot in COMPOSE, or a VGA's latch write). rrrender.line's
; pixels exactly, with no test a pixel and no state kept a step but the
; err: each pixel of a byte is its own step with its own mask an IMMEDIATE,
; so a step is the plot, the err's SUB and a jump over the minor step - no
; mask register to rotate and no count a step (x major: one a byte). DS is
; the target and ES ours for the walk; SI and BX are the err's two deltas,
; BP the row step. The pieces are reckoned, not recorded (r3_lapc), so the
; walk keeps no boundary points.
;   x major: FORWARD from x0 a whole byte at a time to x1's byte, then
;     BACKWARD from x1 to its byte's first pixel (in the walk's direction):
;     both halves end at a byte's edge, so neither counts its steps.
;     Bresenham backward from the end is exact with err'' = e0 - dmaj: add
;     the minor's delta a step, a minor step back when it reaches 0 (the
;     forward err after the last step is e0 again). x0 and x1 in ONE byte:
;     the tested walk (a short line).
;   y major: a column of the byte a block, LOOP over the steps, the x step
;     falling into the next column's block.
; %4 bits a pixel (1, 2), %3 the plot (3 an OR, 1 a VGA's: a read for the
; latches, the mask written), %2 x's direction, %5 the tested walk.
%macro R3UDOT 2
 %if %1 == 3
    or byte [di], %2
 %else
    mov al, [di]
    mov byte [di], %2
 %endif
%endmacro
%macro R3SWAP 0                     ; DS <-> ES
    push es
    push ds
    pop es
    pop ds
%endmacro
%macro R3UX 5                       ; x major
 %assign %%ppb 8 / %4
%1:
    mov cl, R3_SH                 ; (AH, the pixel, kept for the tested
    mov dx, [r3_lnx1]               ; walk: it was lost here, and a line of
    shr dx, cl                      ; one byte drew nothing - Wave N3's
    push si                         ; streaks found it)
    shr si, cl
    sub dx, si                      ; whole bytes before x1's
    pop si
    jnz .go
    jmp %5                          ; (one byte: the tested walk)
.go:
    mov ax, dx
 %if %2 < 0
    neg ax
 %endif
    call r3_lapc                    ; the pieces
 %if R3_HC
    push ax                         ; x1's byte: its row's on the card and
    mov ax, [r3_lny1]               ; its byte in the row (the step from x0's
    call r3_hrow                    ; is not a multiple of a stride there)
    mov dx, [r3_lnx1]
    mov cl, R3_SH
    shr dx, cl
    add ax, dx
    pop cx                          ; CX = the bytes
 %else
    push ax
    mov ax, [r3_ldy]                ; x1's byte: DI + sy dy stride + sx bytes
    imul word [r3_lst]
    add ax, di
    pop cx                          ; CX = the bytes
  %if %2 > 0
    add ax, cx
  %else
    sub ax, cx
  %endif
 %endif
    push ax
    mov bl, R3_PM                 ; the backward half's first step, by
    and bl, [r3_lnx1]               ; x1's pixel
    xor bh, bh
    shl bx, 1
    push word [bx + .bt]
    mov bl, R3_PM                 ; the forward half's, by x0's
    and bx, si
    shl bx, 1
    mov ax, [bx + .ft]
 %if R3_HC
    mov [r3_ljmp], ax               ; (AX is the walk's wrap, R3HSTEP)
    mov ax, [r3_lfix]
 %endif
    mov si, [r3_ldy]                ; SI = dy, BX = dx, DX = err
    mov bx, [r3_ldx]
    mov dx, bx
    shr dx, 1
    mov bp, [r3_lst]
    R3SWAP
 %if R3_HC
    jmp [es:r3_ljmp]
 %else
    jmp ax
 %endif
 %assign %%p 0
 %rep %%ppb
  %if %2 > 0
   %assign %%k %%p
  %else
   %assign %%k %%ppb - 1 - %%p
  %endif
.f%[%%p]:
    R3UDOT %3, R3UM(%4, %%k)
    sub dx, si
  %assign %%p %%p + 1
    jge .f%[%%p]
    add dx, bx
    add di, bp
  %if R3_HC
    jns .f%[%%p]
    sub di, ax
  %endif
 %endrep
.f%[%%ppb]:
 %if %2 > 0
    inc di
 %else
    dec di
 %endif
    loop .f0
 %if R3_HC
    pop word [es:r3_ljmp]           ; the backward half: err'' = e0 - dx, the
    pop di                          ; row step back - and the wrap
    mov dx, bx
    shr dx, 1
    sub dx, bx
    neg bp
    neg ax
    jmp [es:r3_ljmp]
 %else
    pop ax                          ; the backward half: err'' = e0 - dx, the
    pop di                          ; row step back
    mov dx, bx
    shr dx, 1
    sub dx, bx
    neg bp
    jmp ax
 %endif
 %assign %%p 0
 %rep %%ppb
  %if %2 > 0
   %assign %%k %%ppb - 1 - %%p
  %else
   %assign %%k %%p
  %endif
.b%[%%p]:
    R3UDOT %3, R3UM(%4, %%k)
  %assign %%p %%p + 1
  %if %%p < %%ppb
    add dx, si
    jl .b%[%%p]
    sub dx, bx
    add di, bp
   %if R3_HC
    jns .b%[%%p]
    sub di, ax
   %endif
  %endif
 %endrep
    R3SWAP
    ret
.ft:                                ; by the pixel: its step
 %assign %%k 0
 %rep %%ppb
  %if %2 > 0
   %assign %%q %%k
  %else
   %assign %%q %%ppb - 1 - %%k
  %endif
    dw .f%[%%q]
  %assign %%k %%k + 1
 %endrep
.bt:
 %assign %%k 0
 %rep %%ppb
  %if %2 > 0
   %assign %%q %%ppb - 1 - %%k
  %else
   %assign %%q %%k
  %endif
    dw .b%[%%q]
  %assign %%k %%k + 1
 %endrep
%endmacro
%macro R3UY 4                       ; y major
 %assign %%ppb 8 / %4
%1:
    call r3_lapc                    ; the pieces
    mov bl, R3_PM                 ; the first column, by x0's pixel
    and bx, si
    shl bx, 1
    mov ax, [bx + .ct]
 %if R3_HC
    mov [r3_ljmp], ax               ; (AX is the walk's wrap, R3HSTEP)
    mov ax, [r3_lfix]
 %endif
    mov cx, [r3_ldy]                ; CX = the steps, SI = dx, BX = dy
    mov si, [r3_ldx]
    mov bx, cx
    mov dx, cx
    shr dx, 1                       ; DX = err
    mov bp, [r3_lst]
    R3SWAP
 %if R3_HC
    jmp [es:r3_ljmp]
 %else
    jmp ax
 %endif
 %assign %%p 0
 %rep %%ppb
  %if %2 > 0
   %assign %%k %%p
   %assign %%kn %%p + 1
  %else
   %assign %%k %%ppb - 1 - %%p
   %assign %%kn %%ppb - 2 - %%p
  %endif
  %if %%p == %%ppb - 1
   %if %2 > 0
    %assign %%kn 0
   %else
    %assign %%kn %%ppb - 1
   %endif
  %endif
.c%[%%p]:
    R3UDOT %3, R3UM(%4, %%k)
    add di, bp
  %if R3_HC
    jns .cy%[%%p]
    sub di, ax
.cy%[%%p]:
  %endif
    sub dx, si
    jl .x%[%%p]
    loop .c%[%%p]
    R3UDOT %3, R3UM(%4, %%k)        ; the last point
    jmp .e
.x%[%%p]:
    add dx, bx
  %if %%p == %%ppb - 1
   %if %2 > 0
    inc di
   %else
    dec di
   %endif
    dec cx
    jz .z
    jmp .c0
.z:
  %else
   %assign %%q %%p + 1
    loop .c%[%%q]
  %endif
    R3UDOT %3, R3UM(%4, %%kn)
    jmp .e
  %assign %%p %%p + 1
 %endrep
.e:
    R3SWAP
    ret
.ct:
 %assign %%k 0
 %rep %%ppb
  %if %2 > 0
   %assign %%q %%k
  %else
   %assign %%q %%ppb - 1 - %%k
  %endif
    dw .c%[%%q]
  %assign %%k %%k + 1
 %endrep
%endmacro
%macro R3VAR 2
%1 equ rr_hdr + R3_B0 + R3_BSSN
 %assign R3_BSSN R3_BSSN + (%2)
%endmacro
%macro R3FCLOSE 0                   ; (the open group's size, fit and place)
 %if R3_FG
  %assign R3_FGN R3_FG + 1
R3_FS%[R3_FG] equ R3_FN
R3_FF%[R3_FG] equ ((R3_FL%[R3_FG] + R3_FS%[R3_FG]) <= R3_GAP)
R3_FA%[R3_FG] equ R3_FF%[R3_FG] * (R3_E + R3_FL%[R3_FG]) + (1 - R3_FF%[R3_FG]) * (R3_B0 + R3_SHN + R3_FH%[R3_FG])
R3_FL%[R3_FGN] equ R3_FL%[R3_FG] + R3_FF%[R3_FG] * R3_FS%[R3_FG]
R3_FH%[R3_FGN] equ R3_FH%[R3_FG] + (1 - R3_FF%[R3_FG]) * R3_FS%[R3_FG]
 %endif
%endmacro
%macro R3FMT 0                      ; a format group opens
 R3FCLOSE
 %assign R3_FG R3_FG + 1
 %assign R3_FN 0
%endmacro
%macro R3VARF 2
%1 equ rr_hdr + R3_FA%[R3_FG] + R3_FN
 %assign R3_FN R3_FN + (%2)
%endmacro

; r3_exit - EXIT: every site R3D patches in its own image back as assembled
; (r3_sites, tools/rrsites.py) - the cores' inks, slopes, ends and view, the
; dust's, the field's and the lines' immediates, the doors a frame patches,
; the interlace's patches, the words that cache what the code holds and
; r3_gen. R3D is RESIDENT (REGULUS-SPEC 7.4): its next INIT takes this image
r3_exit:
    mov si, r3_sites                ; (runs: db the length | 80h a run of
    push ds                         ; zeros, db the step from the last run's
    pop es                          ; end - 0FFh: a dw address follows - and
    xor di, di                      ; the bytes; 0 the end - 11.4.3)
    cld
.l:
    lodsw                           ; AL = the length, AH = the step
    or al, al
    jz r3_ok
    xchg ax, cx                     ; CL = the length, CH = the step
    mov al, ch
    xor ah, ah
    cmp al, 0FFh
    jne .d
    lodsw                           ; (0FFh: the address itself)
    xor di, di
.d:
    add di, ax
    mov al, cl
    and cx, 7Fh                     ; CX = the run's bytes
    or al, al
    js .z                           ; (80h: a run of zeros)
    rep movsb
    jmp short .l
.z:
    xor al, al
    rep stosb
    jmp short .l

r3_info:
    mov ax, R3_VER
r3_ok:
    clc
    retf

; =============================================================================
; INIT - convert the model blobs (once per load) into ready indices:
;   vertex coordinate c  -> (c + 15) * 2    a word of r3_mx0..2 and r3_my0..2
;   plane / cull normal c -> (c + 15) * 2   a word of r3_zt0..2
;   shade normal c        -> (c + 7) * 2    a word of r3_lo0..2
;   face vertex index i  -> i * V_SIZE      a projected vertex
; and note where every hull's first face lies (r3_hfp).
; =============================================================================
r3_init:
    mov word [r3_pcvk], 0           ; (no level: r3_pcv made afresh)
    mov al, 1                       ; the models converted ONCE AN IMAGE: R3D
    xchg al, [r3_conv]              ; is resident (REGULUS-SPEC 7.4), so a
    xor al, 1                       ; later load walks them for r3_hfp alone
    mov [r3_cvon], al
    jz .tb                          ; ...and its smooth tables made, once an
                                    ; image too (11.4.1; the XOR's flags)
    call r3_tabs
.tb:
    mov ax, [..@r3_fka]             ; the ink sites as assembled: r3_drawfx
    mov [r3_fsv], ax                ; puts them back after a flashing object
    mov ax, [..@r3_fka + 2]
    mov [r3_fsv + 2], ax
    mov ax, [..@r3_fkb]
    mov [r3_fsv + 4], ax
    mov byte [r3_gen], 0
    mov di, r3_hfp
    mov si, r3_mdl
.m:
    mov bx, [si]
    inc si
    inc si
    push si
    add bx, R3_MHDR                 ; BX = the model's one mesh (RR_ABI 188:
    call r3_convlevel               ; no levels of detail; DI += 8)
    pop si
    cmp si, r3_mdl + 2 * RRMDL_OWN
    jb .m
    jmp short r3_ok

; r3_tabs - the first INIT on an image: SIN, RECIP, RANGE and r3_fcos MADE
; out of the recipes the image holds (REGULUS-SPEC 11.4.1). r3_tgen lies in
; rr_range's head and ends in r3_d2 over itself (the range table), so this
; and r3_d2 are all that stays. AX, BX, CX, DX, SI, DI clobbered
r3_tabs:
    push es
    push ds
    pop es
    cld
    call r3_tgen
    pop es
    ret

; r3_d2 - DS:SI = dw v0, dw v1 - v0, then a signed byte a step (the second
; differences, two zeros after them); ES:DI = CX words out. In place when
; the stream is the output's tail (rrtables.d2_at): every byte is read
; before a store reaches it. AX, BX, DX clobbered; SI, DI past
r3_d2:
    lodsw
    xchg ax, bx
    lodsw
    xchg ax, dx
.l:
    mov ax, bx
    stosw
    add bx, dx
    lodsb
    cbw
    add dx, ax
    loop .l
    ret

; r3_gprop - (REGULUS-SPEC 11.6.3.1) CF=1 when the packet's OTHER object
; (r3_po is this one) is a PROP: the guest slot is the prop's this frame, so
; a liveried ship of R3D's own draws as authored. One slot cannot hold two
; models: the second load overwrote the first's faces under a record made
; from the first's layout - a mash on the glass, and a face of no corners
; that r3_lnext walked for ever (the owner's END fight at SPALL, 286).
; Keeps every register
%if RRSC_MAXOBJ != 2
 %error "r3_gprop: the packet's other object is the one beside this"
%endif
r3_gprop:
    push ax
    push si
    mov si, r3_sc + RRSC_OBJ
    cmp si, [r3_po]
    jne .o
    cmp byte [r3_sc + RRSC_NOBJ], 2
    jb .n                           ; (no second object)
    add si, RRSO_SIZE
.o:
    mov al, [si + RRSO_MODEL]
    cmp al, RRMDL_OWN               ; a prop: past R3D's own - and not FLT's
    jb .n                           ; EMPTY object (0FFh)
    cmp al, 0FFh                    ; (CF=1 for RRMDL_OWN..0FEh)
    jmp short .x
.n:
    clc
.x:
    pop si
    pop ax
    ret

; r3_gpeer - (REGULUS-SPEC 11.6.3.1) for a PROP (BL its id, AL its livery
; bits): CF=1 when it is object 1 and object 0 - transformed first, IN VIEW
; (O_OK) - is a prop of another id or livery. Object 0 keeps the slot (the
; ship fought, its kill's flash, the pod); this one is culled for the frame,
; since a prop has no other way to be drawn. (The owner's lantern at
; TAILINGS, both props: the same mash as r3_gprop's.) Keeps every register
r3_gpeer:
    cmp byte [r3_oix], 1
    jne .n
    cmp byte [r3_obj + O_OK], 0
    je .n
    push ax
    mov ah, [r3_sc + RRSC_OBJ + RRSO_LEVEL]
    and ah, RRSOL_LIV
    cmp ah, al
    mov al, [r3_sc + RRSC_OBJ + RRSO_MODEL]
    jne .d                          ; (another livery: a reload)
    cmp al, bl
    je .k                           ; the same prop, the same livery: held
.d:
    cmp al, RRMDL_OWN               ; object 0 a prop (not FLT's EMPTY 0FFh):
    jb .k                           ; CF=1 for RRMDL_OWN..0FEh
    cmp al, 0FFh
    pop ax
    ret
.k:
    pop ax
.n:
    clc
    ret

; r3_gload - BL = a model id past R3D's own: a PROP (REGULUS-SPEC 11.6) -
; or R3D's own ship 0..2 drawn in a LIVERY (11.6.3); AL = the object's
; livery bits (RRSOL_LIV: livery << RRSOL_LSH, 0 as authored).
; In the GUEST SLOT already (r3_gid and r3_gliv): BL = RRMDL_OWN, the guest's
; index. Else its blob is UNPACKED out of MODELS - the PROPS part the spine
; read there at the door (RRP_OFF: its 'RRP', 1 mark, its directory by id;
; each blob an LZB stream since the size pass, 11.6.5: RRSV_UNLZB) - or
; COPIED out of R3D's own image (a built-in, already converted) into r3_guest,
; and CONVERTED there exactly as INIT converts R3D's own (one r3_convlevel,
; its hull words the guest's row of r3_hfp; a built-in's copy is
; walked, not converted again), the livery's material pairs (the part's
; trailer) applied to every face as it goes: once an id and livery, on the
; first frame that names them (an area's first, a scan's first).
; Then the object draws by the paths every model takes. CF=1: no such prop
; (no part, an id past its directory, a blob over the slot or not a model)
; and nothing is drawn. The copy is DS and ES from the context block and
; this module's own DS - legal in either kind of bracket (6.3). SI, DI kept;
; AX, BX, CX, DX clobbered
r3_gload:
    ; STKBALANCE-OK: the props' RRSV_UNLZB call (.pr) is RR_SVC's shape - the entry's RETF 2 drops the RRC_SDS word pushed last before it
    cmp bl, RRMDL_OWN               ; (a built-in's slot id: 80h | its id -
    jae .p                          ; never a prop's, never 0 none)
    or bl, 80h
.p:
    cmp bl, [r3_gid]
    jne .ld
    cmp al, [r3_gliv]
    je .held
.ld:
    push si
    push di
    push es
    mov [r3_gnew], bl
    mov [r3_glnew], al
    mov es, [rr_ctx + RRC_MODELS]
    cmp word [es:RRP_OFF], 'RR'
    jne .no
    cmp word [es:RRP_OFF + 2], 'P' | 1 << 8
    jne .no
    mov byte [r3_lmon], 0           ; THE LIVERY (11.6.3): AL's pairs into
    shr al, 1                       ; r3_lmap, r3_convlevel's map - the
    shr al, 1                       ; trailer's livery AL (1..), its record
    jz .nl                          ; AL - 1; past the trailer: as authored
    mov si, [es:RRP_OFF + RRP_SIZE]
    dec si                          ; SI -> the count (the part's last byte)
    mov ah, [es:RRP_OFF + si]
    sub ah, al
    jb .nl
    inc ah                          ; records from ours to the count's
    push ax
    mov al, RRL_SIZE
    mul ah
    sub si, ax                      ; SI -> our record
    pop ax
    xor bx, bx
.li:
    mov [r3_lmap + bx], bl          ; the identity...
    inc bx
    cmp bl, 16
    jb .li
    mov cx, RRL_PAIRS
.lp:
    mov bl, [es:RRP_OFF + si]       ; ...and the pairs (0FFh: unused)
    mov al, [es:RRP_OFF + si + 1]
    cmp bl, 16
    jae .ln
    mov [r3_lmap + bx], al
.ln:
    inc si
    inc si
    loop .lp
    inc byte [r3_lmon]
.nl:
    mov bl, [r3_gnew]
    cmp bl, 80h
    jb .pr
    cmp bl, 80h | RRMDL_STATION     ; (no built-in: FLT's EMPTY object, model
    jae .no                         ; 0FFh - refused, the slot left alone)
    and bx, 7Fh                     ; A BUILT-IN (11.6.3): its converted blob,
    shl bx, 1                       ; the gap to the next its length
    mov si, [r3_mdl + bx]
    mov cx, [r3_mdl + bx + 2]
    sub cx, si
    push ds
    pop es                          ; (ES = DS = ours: the copy below swaps)
    mov byte [r3_cvon], 0           ; (walked, its materials mapped)
    jmp short .cp
.pr:
    mov al, bl
    sub al, [es:RRP_OFF + RRP_ID0]
    jb .no
    cmp al, [es:RRP_OFF + RRP_COUNT]
    jae .no
    mov bl, RRPD_SIZE
    mul bl
    xchg ax, bx                     ; BX = its directory row
    mov cx, [es:bx + RRP_OFF + RRP_DIR + RRPD_LEN]
    mov si, [es:bx + RRP_OFF + RRP_DIR + RRPD_OFF]
    add si, RRP_OFF
    jc .no
    mov byte [r3_cvon], 1           ; (a fresh copy: converted)
    ; THE PROPS ARE KEPT PACKED (REGULUS-SPEC 11.6.5, the size pass): the
    ; blob is an LZB stream of CX bytes, UNPACKED into r3_guest by the
    ; spine's rr_unlzb (RRSV_UNLZB: DS:SI the stream, ES:DI the output) -
    ; rrmodel.py holds every blob, unpacked, to the slot
    cmp cx, RRP_GUEST
    ja .no
    mov byte [r3_gid], 0            ; (overwritten: see .cp)
    push bp
    push ds                         ; (ours, back after the call)
    push word [rr_ctx + RRC_SVC + 2]
    push word [rr_ctx + RRC_SVC]
    mov bp, sp
    push word [rr_ctx + RRC_SDS]    ; RR_SVC's word, the LAST before the
    push es                         ; call: the entry's RETF 2 drops it
    push ds
    pop es                          ; ES = ours
    pop ds                          ; DS = MODELS
    mov di, r3_guest
    mov ah, RRSV_UNLZB
    call far [bp]                   ; (SS: the entry just pushed)
    add sp, 4                       ; (the entry)
    pop ds
    pop bp
    mov dx, di
    sub dx, r3_guest                ; DX = the blob's bytes, unpacked
    pop es
    jmp short .ck
.cp:
    cmp cx, RRP_GUEST
    ja .no
    mov byte [r3_gid], 0            ; (the slot is overwritten: a load that
    push ds                         ; fails past here holds nothing - an id
                                    ; the directory refuses, as the empty
                                    ; object's 0FFh, leaves the slot alone)
    push ds
    push es
    pop ds                          ; DS = MODELS (or ours)
    pop es                          ; ES = ours
    mov di, r3_guest
    mov dx, cx
    cld
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    pop ds
    pop es
.ck:
    cmp word [r3_guest], 'R' | 'M' << 8 ; a model (rrmodel.model_bytes):
    jne .no1                        ; 'RM', 2, its radius, then its one
    cmp byte [r3_guest + 2], R3_MVER    ; mesh (RR_ABI 188: no levels)
    jne .no1
    cmp dx, R3_MHDR + R3_LVHDR
    jb .no1
    mov di, r3_hfp + 8 * RRMDL_OWN
    mov bx, r3_guest + R3_MHDR      ; BX = the mesh
    call r3_convlevel               ; (DI += 8)
    mov al, [r3_gnew]
    mov [r3_gid], al
    mov al, [r3_glnew]
    mov [r3_gliv], al
    inc word [r3_gloads]            ; (counted: a host reads how often)
    mov byte [r3_lmon], 0
    pop di
    pop si
.held:
    mov bl, RRMDL_OWN
    clc
    ret
.no:
    pop es
.no1:
    mov byte [r3_lmon], 0
    pop di
    pop si
    stc
    ret

; r3_convlevel - BX = a model's mesh record (rrmodel.py's layout, a 'level'
; until RR_ABI 188 took the levels of detail out), DI -> its four
; hull-first-face words, which this fills; DI += 8.
r3_convlevel:
    lea si, [bx + R3_LVHDR]
    mov al, [bx]                    ; nverts x 3 coordinates, and then
    xor ah, ah                      ; nplanes x 3 components: one run of
    add al, [bx + 3]                ; bytes, (nverts + nplanes) x 3 (a level
    adc ah, 0                       ; has a vertex: never none)
    mov cx, ax
    shl ax, 1
    add cx, ax
    cmp byte [r3_cvon], 0           ; (converted already: walked, r3_hfp's
    jne .v                          ; words its only output)
    add si, cx
    jmp short .nop
.v:
    mov al, [si]
    add al, 15
    shl al, 1
    mov [si], al
    inc si
    loop .v
.nop:
    mov cl, [bx + 3]                ; the order table, (1 << np) x 4
    mov ax, 4
    shl ax, cl
    add si, ax
    mov [r3_hp], si                 ; the hull table, nh x (first, count)
    mov al, [bx + 2]
    xor ah, ah
    shl ax, 1
    add si, ax
    xor ax, ax
    mov [di], ax
    mov [di + 2], ax
    mov [di + 4], ax
    mov [di + 6], ax
    mov dl, [bx + 1]                ; DL = faces, DH = this face's index
    xor dh, dh
.f:
    cmp dh, dl
    jae .x
    mov cl, [bx + 2]                ; is this face some hull's first?
    xor ch, ch
    push bx
    mov bx, [r3_hp]
    xor ax, ax
.h:
    cmp [bx], dh
    jne .hn
    push di
    add di, ax
    mov [di], si
    pop di
.hn:
    inc bx
    inc bx
    inc ax
    inc ax
    loop .h
    pop bx
    cmp byte [r3_lmon], 0           ; a LIVERY (r3_gload, 11.6.3): the
    je .nl                          ; face's material through r3_lmap
    push bx
    mov bl, [si]
    and bx, 0Fh
    mov al, [r3_lmap + bx]
    mov [si], al
    pop bx
.nl:
    cmp byte [r3_cvon], 0
    jne .cv
    mov cl, [si + 1]                ; (converted: past it)
    xor ch, ch
    add si, cx
    add si, 8
    inc dh
    jmp short .f
.cv:
    mov cx, 3                       ; cn
.n:
    mov al, [si + 2]
    add al, 15
    shl al, 1
    mov [si + 2], al
    inc si
    loop .n
    mov cl, 3                       ; sn
.sn:
    mov al, [si + 2]
    add al, 7
    shl al, 1
    mov [si + 2], al
    inc si
    loop .sn
    sub si, 6
    mov cl, [si + 1]                ; the vertex indices
    add si, 8
.i:
    mov al, [si]
    mov ah, V_SIZE
    mul ah
    mov [si], al
    inc si
    loop .i
    inc dh
    jmp .f
.x:
    add di, 8
    ret

; r3_kturn - AX = a focal length (1/16 px) -> AX = (AX * 25736 + 8192) >> 14
r3_kturn:
    mov dx, 25736
    mul dx
    add ax, 8192
    adc dx, 0
    mov cl, 14
    shr ax, cl
    mov cl, 2
    shl dx, cl
    or ax, dx
    ret

; =============================================================================
; r3_xform - AL = an object's index in the packet. Transforms it into its
; state record (r3_obj + AL * O_SIZE); a drawn one joins r3_ord and its box
; is slot 1 + AL. rrrender.mesh_transform, rule for rule.
; =============================================================================
r3_xform:
    mov bl, al
    mov [r3_oix], al
    mov ah, O_SIZE
    mul ah
    add ax, r3_obj
    mov di, ax
    mov [r3_pob], di
    mov byte [di + O_OK], 0
    mov byte [di + O_HB], 0
    mov byte [di + O_PP], 0
    mov al, bl
    mov ah, RRSO_SIZE
    mul ah
    add ax, r3_sc + RRSC_OBJ
    mov si, ax
    mov [r3_po], si
    mov bl, [si + RRSO_MODEL]
    mov al, [si + RRSO_LEVEL]
    and al, RRSOL_LIV               ; its LIVERY (RR_ABI 99, 11.6.3)
    cmp bl, RRMDL_OWN
    jb .own
    call r3_gpeer                   ; (11.6.3.1) object 0 a DIFFERENT prop, in
    jc .cull                        ; view: the slot is its - this one culled
    call r3_gload                   ; a PROP: the guest slot (11.6)
    jc .cull
    jmp short .mok
.own:
    or al, al                       ; one of R3D's own ships in a livery:
    jz .mok                         ; through the guest slot - or, with no
    cmp bl, RRMDL_STATION           ; part to map it by, as authored
    jae .mok
    call r3_gprop                   ; (11.6.3.1) the packet's other object a
    jc .mok                         ; PROP: the slot is its - as authored
    push bx
    call r3_gload
    pop ax
    jnc .mok
    xchg ax, bx
.mok:
    mov al, [si + RRSO_LEVEL]       ; RRSOL_PERSP (RR_ABI 35): 1 in r3_ppf -
    and al, RRSOL_PERSP             ; and no level bits (RR_ABI 188: ONE
    rol al, 1                       ; mesh a model, whatever the range)
    rol al, 1
    mov [r3_ppf], al
    xor bh, bh                      ; the mesh and its hull words
    mov cx, bx
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add cx, r3_hfp
    mov [di + O_HFP], cx
    shl bx, 1
    mov bx, [r3_mdl + bx]
    add bx, R3_MHDR
    mov [di + O_LV], bx
    mov [r3_lv], bx
    mov ax, [si + RRSO_RANGE]
    mov [di + O_RANGE], ax
    cmp byte [r3_ppf], 0            ; TRUE PERSPECTIVE (11.3.3): r3_pxf
    je .wk
    jmp r3_pxf
.wk:
    ; --- project_centre
    add si, RRSO_CENTRE
    call r3_proj
    jc .cull
    mov si, [r3_po]
    ; --- S = RANGE[range_index(r)]
    mov ax, [si + RRSO_RANGE]
    call r3_rix
..@r3_xs:                           ; (CALL r3_sbig for a LARGE object, 17.9)
    mov ax, [rr_range + bx]
..@r3_xse:
    mov [r3_S], ax
    mul word [r3_F7x]               ; Px = hi16(S, F7x): MUL, high word
    mov [r3_Px], dx
    mov ax, [r3_S]
    mul word [r3_F7y]
    mov [r3_Py], dx
    ; --- the bounding circle: rx16 = (radius * Px) >> 6
    mov bx, [r3_lv]
    mov al, [bx + 7]
    xor ah, ah
    push ax
    mul word [r3_Px]
    call r3_shr6
    mov cx, ax                      ; CX = rx16
    mov [r3_rx16], ax               ; (r3_turn's half-pixel test)
    pop ax
    mul word [r3_Py]
    call r3_shr6
    mov dx, ax                      ; DX = ry16
    ; cull if cx16 + rx16 < -w8 or cx16 - rx16 >= w8 (and y): rewritten so
    ; no sum leaves 16 bits
    mov ax, [r3_w8]
    neg ax
    sub ax, cx
    cmp [r3_cx16], ax
    jl .cull
    mov ax, [r3_w8]
    add ax, cx
    cmp [r3_cx16], ax
    jge .cull
    mov ax, [r3_h8]
    neg ax
    sub ax, dx
    cmp [r3_cy16], ax
    jl .cull
    mov ax, [r3_h8]
    add ax, dx
    cmp [r3_cy16], ax
    jge .cull
    ; --- the rows' rounding (below): cyf rides in the first y table, cyi
    ; is the vertex loop's immediate
    mov ax, [r3_cy16]
    mov dx, ax
    and ax, 15
    mov cl, 4
    shl ax, cl
    add ax, 128
    mov [r3_cyf], ax
    sar dx, cl
    add dx, [r3_h2]
    mov [.py1 - 2], dx              ; cyi, the vertex loops' immediate
    mov [.py2 - 2], dx
    call r3_turn                    ; THE EYE LINE (11.3.4): r3_tb = B turned
..@r3_sktc:                          ; (r3_sktest under RRSF_SHIP: a KEPT ship
                                    ; leaves here for .kbx, 11.3.6)
    ; --- scale the basis: sx[i] = hi16(B[i].x, Px), sy[i] = hi16(B[i].y, Py)
    ; (1/256 px a lattice step) and their multiples; zt[i] = B[i].z >> 4
    ; (the three axes unrolled, every address an immediate; r3_multb keeps
    ; BP = Px - a LARGE object's [r3_Pxh], 1/128 px, patched at ..@r3_xsx)
    mov di, [r3_pob]
    mov cl, 4
%assign r3_k 0
%rep 3
    mov ax, [r3_tb + 6 * r3_k + 4]
    sar ax, cl
    mov [di + O_ZT + 2 * r3_k], ax
 %assign r3_k r3_k + 1
%endrep
    mov bp, [r3_Px]
..@r3_xsx:
%assign r3_k 0
%rep 3
..@r3_skx %+ r3_k:                  ; (under RRSF_SHIP r3_sktest has made the
    mov ax, [r3_tb + 6 * r3_k]      ; six products: these seven and nine bytes
    imul bp                         ; are then MOV AX, [r3_skn + ...] and a JMP
    mov ax, dx                      ; over the rest - r3_skset)
    mov bx, [r3_lv]
    mov cl, [bx + 4 + r3_k]         ; ext[i]
    xor ch, ch
    mov di, r3_mx0 + 62 * r3_k + 15 * 2
    xor dx, dx
    call r3_multb
..@r3_sky %+ r3_k:
    mov ax, [r3_tb + 6 * r3_k + 2]
    imul word [r3_Py]
    mov ax, dx
    mov bx, [r3_lv]
    mov cl, [bx + 4 + r3_k]
    xor ch, ch
    mov di, r3_my0 + 62 * r3_k + 15 * 2
 %if r3_k == 0
    mov dx, [r3_cyf]                ; (my0 starts at cyf: k * sy + cyf)
 %else
    xor dx, dx
 %endif
    call r3_multb
 %assign r3_k r3_k + 1
%endrep
    call r3_xlo                     ; lo[i] = (L . B[i]) >> 20
    ; --- the vertices: three table reads a component, in 1/256 px.
    ;   vx' = cx16 + 8w + 8 + (X SAR 4)      (rrrender vx16 + the view's
    ;                                         centre and the pixel rounding)
    ;   row = (cy16 SAR 4) + h/2 + high byte of (((cy16 & 15) << 4) + 128 + Y)
    ; The MIRROR PAIRS first (tools/rrmodel.py mirror_pairs: header byte 8
    ; of them, a vertex and then its x -> -x): their y and z multiples are
    ; one sum, BP (x) and DX (y), and each adds its own x multiple - the
    ; same 16-bit sums in another order. cx' and cyi are immediates there.
    mov ax, [r3_w8]
    add ax, 8
    add ax, [r3_cx16]
    mov [.pc1 - 2], ax              ; cx'
    mov [.pc2 - 2], ax
    mov bx, [r3_lv]
    mov ch, [bx + 8]                ; CH = pairs, CL = 4
..@r3_xcl:                          ; (3 for a LARGE object: its x in 1/128)
    mov cl, 4
    lea si, [bx + R3_LVHDR]
    mov di, [r3_pob]
    add di, O_VB
    push ds
    pop es
    xor bh, bh
    or ch, ch
    jz .vs
.pv:
    mov bl, [si + 1]
    mov bp, [r3_mx1 + bx]
    mov dx, [r3_my1 + bx]
    mov bl, [si + 2]
    add bp, [r3_mx2 + bx]
    add dx, [r3_my2 + bx]
    mov bl, [si]
    mov ax, [r3_mx0 + bx]
    add ax, bp
    sar ax, cl
    add ax, strict word 0           ; cx', PATCHED
.pc1:
    stosw                           ; V_X16
    mov ax, [r3_my0 + bx]
    add ax, dx
    mov al, ah                      ; (cyf is in my0)
    cbw
    add ax, strict word 0           ; cyi, PATCHED
.py1:
    stosw                           ; V_ROW
    mov bl, [si + 3]                ; ...the mirror image
    mov ax, [r3_mx0 + bx]
    add ax, bp
    sar ax, cl
    add ax, strict word 0
.pc2:
    stosw
    mov ax, [r3_my0 + bx]
    add ax, dx
    mov al, ah
    cbw
    add ax, strict word 0
.py2:
    stosw
    add si, 6
    dec ch
    jnz .pv
.vs:
    mov bx, [r3_lv]                 ; the rest, one at a time
    mov ch, [bx]
    sub ch, [bx + 8]
    sub ch, [bx + 8]
    jz .vd
    xor bh, bh
    mov bp, [.pc1 - 2]              ; BP = cx'
.v:
    mov bl, [si]
    mov ax, [r3_mx0 + bx]
    mov dx, [r3_my0 + bx]
    mov bl, [si + 1]
    add ax, [r3_mx1 + bx]
    add dx, [r3_my1 + bx]
    mov bl, [si + 2]
    add ax, [r3_mx2 + bx]
    add dx, [r3_my2 + bx]
    add si, 3
    sar ax, cl
    add ax, bp
    stosw                           ; V_X16
    mov al, dh                      ; (cyf is in my0)
    cbw
    add ax, [.py1 - 2]              ; cyi
    stosw                           ; V_ROW
    dec ch
    jnz .v
.vd:
    ; --- the vertices' box: vx' and rows, min and max
    mov [r3_pln], si                ; (the planes follow the vertices)
.vbb:                               ; (r3_pxf's, [r3_pln] set)
    mov si, [r3_pob]
    add si, O_VB
    mov bx, [r3_lv]
    mov cl, [bx]
    xor ch, ch
    mov bx, 7FFFh
    mov dx, 8000h
    mov bp, bx
    mov di, dx
    jmp short .bb
.n1:                                ; (a new least or most is the rare case
    mov bx, ax                      ; among twenty vertices: out of line, so
    jmp short .b1                   ; a vertex that is neither takes no jump -
.n2:                                ; a taken one is 12 cycles more than one
    mov dx, ax                      ; that is not. Tried in r3_poly's scan
    jmp short .b2                   ; too, where a face has four corners and
.n3:                                ; half of them are a new end: no gain)
    mov bp, ax
    jmp short .b3
.n4:
    mov di, ax
    jmp short .b4
.bb:
    lodsw
    cmp ax, bx
    jl .n1
.b1:
    cmp ax, dx
    jg .n2
.b2:
    lodsw
    cmp ax, bp
    jl .n3
.b3:
    cmp ax, di
    jg .n4
.b4:
    loop .bb
    mov cl, 4
    sar bx, cl
    sar dx, cl
    mov [r3_pxmin], bx
    mov [r3_pxmax], dx
    mov [r3_rmin], bp
    mov [r3_rmax], di
.pl:                                ; (r3_pxf's, a clipped one: the view)
    ; --- where the planes and hulls are (rrmodel.py's level layout)
    mov bx, [r3_lv]
    mov si, [r3_pob]
    mov dx, [r3_pln]
    mov [si + O_PL], dx
    mov al, [bx + 3]                ; hulls = planes + 3 * np + (4 << np)
    mov ah, 3
    mul ah
    add dx, ax
    mov cl, [bx + 3]
    mov ax, 4
    shl ax, cl
    add dx, ax
    mov [si + O_HL], dx
    ; --- the box: the vertices' box, R3_MARGIN pixels wider (mesh_box)
.kbx:                               ; (a KEPT ship's: its record's, moved)
    mov ax, [r3_pxmin]
    sub ax, R3_MARGIN
    jge .k1
    xor ax, ax
.k1:
    mov dx, [r3_pxmax]
    add dx, R3_MARGIN
    cmp dx, [r3_w]
    jle .k2
    mov dx, [r3_w]
.k2:
    cmp ax, dx
    jge .ok
    mov cl, R3_SH
    shr ax, cl
    mov [si + O_BOX], al
    mov al, 1
    shl al, cl
    dec al
    xor ah, ah
    add dx, ax
    shr dx, cl
    mov [si + O_BOX + 2], dl
    mov ax, [r3_rmin]
    or ax, ax
    jge .k3
    xor ax, ax
.k3:
    mov dx, [r3_rmax]
    cmp dx, [r3_h]
    jle .k4
    mov dx, [r3_h]
.k4:
    cmp ax, dx
    jge .ok
    mov [si + O_BOX + 1], al
    mov [si + O_BOX + 3], dl
    mov byte [si + O_HB], 1
    mov bl, [r3_oix]                ; ...and it is slot 1 + the object
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [si + O_BOX]
    mov [r3_cur + 4 + bx], ax
    mov ax, [si + O_BOX + 2]
    mov [r3_cur + 6 + bx], ax
.ok:
    mov byte [si + O_OK], 1
    ; every vertex R3_NCM pixels inside the view's sides: no span can leave
    ; it (rrrender selfcheck 4b), so the core without the x clamps draws it;
    ; and a PERSP object always (11.3.3.2): its every span lies within
    ; R3_XM pixels of the view's sides (rrrender PERSP_XM, selfcheck 4c),
    ; and the by-x tables carry R3_XM clamped entries past each side
    mov byte [si + O_NC], 0
    cmp byte [si + O_PP], 0
    jne .nc1
    cmp word [r3_pxmin], R3_NCM
    jl .nc
    mov ax, [r3_w]
    sub ax, R3_NCM
    cmp [r3_pxmax], ax
    jg .nc
.nc1:
    mov byte [si + O_NC], 1
.nc:
    mov bl, [r3_nd]
..@r3_skxe:                          ; (a JMP r3_skxend under RRSF_SHIP, r3_skset:
    db 30h, 0FFh                    ; XOR BH, BH and SHL BX, 1, their bytes
    db 0D1h, 0E3h                   ; pinned)
    mov [r3_ord + bx], si
    inc byte [r3_nd]
.cull:
    ret

; r3_proj - rrrender.project_centre: SI -> a view-space point (x, y, z
; words). CF = 1: not drawn (z < Z_MIN, or |x| >> 2 >= z, or |y| >> 2 >= z);
; else [r3_cx16], [r3_cy16] = (IDIV(x * 4096, z) * fx16) >> 12, and y's.
r3_proj:
    mov ax, [si + 4]
    cmp ax, R3_ZMIN
    jl .no
    mov [r3_z], ax
    mov ax, [si]
    call r3_abs4
    cmp ax, [r3_z]
    jae .no
    mov ax, [si + 2]
    call r3_abs4
    cmp ax, [r3_z]
    jae .no
    mov ax, [si]
    R3SHL12                         ; (x * 4096: shifts, under half an IMUL)
    idiv word [r3_z]
    mov [r3_tx], ax                 ; (r3_turn's p)
    imul word [r3_fx16]
    call r3_sar12
    mov [r3_cx16], ax
    mov ax, [si + 2]
    R3SHL12
    idiv word [r3_z]
    mov [r3_ty], ax
    imul word [r3_fy16]
    call r3_sar12
    mov [r3_cy16], ax
    clc
    ret
.no:
    stc
    ret

; r3_rix - AX = a range -> BX = 2 range_index(r) (rrtables: R_BUMP the
; least, the fight band's steps, then the stretch's). Clobbers AX, CL.
r3_rix:
    cmp ax, RR_R_BUMP
    jae .r1
    mov ax, RR_R_BUMP
.r1:
    cmp ax, RR_R_FIGHT
    jae .r2
    sub ax, RR_R_BUMP
    mov cl, RR_FIGHT_SHIFT
    shr ax, cl
    jmp short .r3
.r2:
    sub ax, RR_R_FIGHT
    mov cl, RR_STRETCH_SHIFT
    shr ax, cl
    cmp ax, RR_N_STRETCH
    jbe .r4
    mov ax, RR_N_STRETCH
.r4:
    add ax, RR_N_FIGHT
.r3:
    shl ax, 1
    mov bx, ax
    ret

; r3_xlo - lo[i] = (L . B[i]) >> 20 into the object's O_LO (rrrender
; mesh_transform's; a PERSP one's too). Clobbers AX, BX, CX, DX, SI, DI.
r3_xlo:
    mov si, [r3_po]
    mov di, [r3_pob]
%assign r3_k 0
%rep 3                              ; (the three axes unrolled)
    mov ax, [r3_sc + RRSC_LIGHT]
    imul word [si + RRSO_BASIS + r3_k]
    mov bx, ax
    mov cx, dx
    mov ax, [r3_sc + RRSC_LIGHT + 2]
    imul word [si + RRSO_BASIS + r3_k + 2]
    add bx, ax
    adc cx, dx
    mov ax, [r3_sc + RRSC_LIGHT + 4]
    imul word [si + RRSO_BASIS + r3_k + 4]
    add ax, bx
    adc dx, cx
    mov cl, 4
    sar dx, cl
    mov [di + O_LO + r3_k / 3], dx
 %assign r3_k r3_k + 6
%endrep
    ret

; r3_turn - THE EYE LINE (REGULUS-SPEC 11.3.4; rrrender.mesh_turn, rule for
; rule): the object's basis turned the shortest way that brings it to the
; view's centre, into r3_tb (three axes, x y z words) - two reflections,
; u = (p f, (1 + w) f) by r3_tnf / r3_tng, B' = B - 2 u (u . B), z negated,
; in bytes: d = (u . (B's high bytes)) clamped and >> 6. The basis as it is
; when max(|tx|, |ty|) rx16 < 32768 (no vertex moves half a pixel).
; Clobbers AX, BX, CX, DX, SI, DI; keeps ES.
r3_turn:
    push es
    push ds
    pop es
    mov si, [r3_po]
    add si, RRSO_BASIS
    mov di, r3_tb
    mov ax, [r3_tx]                 ; m = max(|tx|, |ty|), n = min
    cwd
    xor ax, dx
    sub ax, dx
    mov bx, ax
    mov ax, [r3_ty]
    cwd
    xor ax, dx
    sub ax, dx
    cmp ax, bx
    jbe .mn
    xchg ax, bx
.mn:                                ; BX = m, AX = n
    mov cx, ax
    mov ax, bx
    mul word [r3_rx16]
    or dx, dx
    jnz .t
    mov cx, 9                       ; under a pixel: as it is
    rep movsw
    pop es
    ret
.t:
    shr cx, 1                       ; q = m + (n >> 2) + (n >> 3)
    shr cx, 1
    add bx, cx
    shr cx, 1
    add bx, cx
    shl bx, 1                       ; >> 7 (q < 32768)
    mov bl, bh
    xor bh, bh
    cmp bx, R3_TURNN - 1
    jbe .i
    mov bx, R3_TURNN - 1
.i:
    mov ch, [r3_tng + bx]           ; CH = u.z
    mov bl, [r3_tnf + bx]
    xor bh, bh
    mov bp, bx                      ; BP = f (s.8)
    mov ax, [r3_ty]
    call .u
    mov bh, al                      ; BH = u.y
    mov ax, [r3_tx]
    call .u
    mov bl, al                      ; BL = u.x
%assign r3_k 0
%rep 3                              ; each axis, unrolled: d = u . (B >> 8)
    mov al, bl
    imul byte [si + r3_k + 1]
    mov dx, ax
    mov al, bh
    imul byte [si + r3_k + 3]
    add dx, ax
    mov al, ch
    imul byte [si + r3_k + 5]
    add ax, dx
    shl ax, 1                       ; AH = d >> 6, s.7 - clamped to -128..127
    jo .c%[r3_k]                    ; (an overflow: CF is d's sign)
    shl ax, 1
    jo .c%[r3_k]
    mov cl, ah
.d%[r3_k]:
    mov al, bl                      ; x' = x - 2 u.x d
    imul cl
    shl ax, 1
    neg ax
    add ax, [si + r3_k]
    stosw
    mov al, bh                      ; y' = y - 2 u.y d
    imul cl
    shl ax, 1
    neg ax
    add ax, [si + r3_k + 2]
    stosw
    mov al, ch                      ; z' = 2 u.z d - z
    imul cl
    shl ax, 1
    sub ax, [si + r3_k + 4]
    stosw
 %assign r3_k r3_k + 6
%endrep
    pop es
    ret
%assign r3_k 0
%rep 3
.c%[r3_k]:
    mov cl, 127
    adc cl, 0
    jmp .d%[r3_k]
 %assign r3_k r3_k + 6
%endrep
.u:                                 ; AX = t -> AL = (t f) >> 13, to +-127/-128
    imul bp
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    cmp dx, 127
    jle .u1
    mov dx, 127
.u1:
    cmp dx, -128
    jge .u2
    mov dx, -128
.u2:
    mov al, dl
    ret
R3_TURNN    equ 64                   ; rrrender TURN_N: |p| bins of 1/32
r3_tnf:                             ; rrrender TURN_F: f, s.8
    db 080h, 080h, 080h, 07Fh, 07Fh, 07Fh, 07Eh, 07Dh, 07Dh, 07Ch, 07Bh, 07Ah, 079h, 078h, 077h, 076h
    db 075h, 074h, 073h, 072h, 070h, 06Fh, 06Eh, 06Dh, 06Bh, 06Ah, 069h, 068h, 066h, 065h, 064h, 063h
    db 061h, 060h, 05Fh, 05Eh, 05Dh, 05Ch, 05Ah, 059h, 058h, 057h, 056h, 055h, 054h, 053h, 052h, 051h
    db 050h, 04Fh, 04Eh, 04Dh, 04Ch, 04Ch, 04Bh, 04Ah, 049h, 048h, 047h, 047h, 046h, 045h, 044h, 044h

r3_tng:                             ; rrrender TURN_G: (1 + w) f, s.7
    db 07Fh, 07Fh, 07Fh, 07Fh, 07Fh, 07Fh, 07Fh, 07Fh, 07Fh, 07Fh, 07Eh, 07Eh, 07Eh, 07Dh, 07Dh, 07Dh
    db 07Ch, 07Ch, 07Ch, 07Bh, 07Bh, 07Ah, 07Ah, 07Ah, 079h, 079h, 078h, 078h, 078h, 077h, 077h, 076h
    db 076h, 076h, 075h, 075h, 075h, 074h, 074h, 074h, 073h, 073h, 073h, 072h, 072h, 072h, 071h, 071h
    db 071h, 070h, 070h, 070h, 070h, 06Fh, 06Fh, 06Fh, 06Fh, 06Eh, 06Eh, 06Eh, 06Eh, 06Dh, 06Dh, 06Dh

%include "rr3dpp.inc"               ; RRSOL_PERSP: r3_pxf, r3_ppoly (11.3.3)

; r3_mult - the multiples of one step: AX = s, CX = the extent (0..15),
; DI -> T[0] of a word table. T[k] = base + k*s and T[-k] = base - k*s
; exactly, base = [r3_mbase] (0 but for the first y table; rrrender: nothing
; is rounded): an add chain STOSW'd upward from T[1], a subtract
; chain downward from T[-1], each unrolled and entered at the block that
; leaves ext of them. Clobbers AX, BX, CX, DX, SI, DI; sets ES = DS.
r3_mult:
    push ds
    pop es
    mov dx, [r3_mbase]
; r3_multb - the same with the base in DX and ES = DS already; keeps BP.
r3_multb:
    mov bx, ax                      ; BX = s
    mov ax, dx
    stosw                           ; T[0] = the base; DI -> T[1]
    jcxz .x
    mov si, cx
    shl si, 1
    add si, cx
    neg si                          ; - 3 ext: the block that leaves ext
    mov cx, di
    sub cx, 4                       ; -> T[-1]
    add si, .upe
    jmp si
.up:
 %rep 15
    add ax, bx
    stosw
 %endrep
.upe:
    mov di, cx
    mov ax, dx
    std
    add si, .dne - .upe
    jmp si
.dn:
 %rep 15
    sub ax, bx
    stosw
 %endrep
.dne:
    cld
.x:
    ret
%if (r3_multb.upe - r3_multb.up) != 45 || (r3_multb.dne - r3_multb.dn) != 45
 %error "r3_mult: a block is 3 bytes"
%endif

; r3_abs4 - AX = |AX| >> 2, unsigned (|-32768| is 32768)
r3_abs4:
    cwd
    xor ax, dx
    sub ax, dx
    shr ax, 1
    shr ax, 1
    ret

; r3_sar12 - AX = DX:AX >> 12, arithmetic (the result fits 16 bits)
r3_sar12:
    mov al, ah                      ; (bits 8..23 into AX, then four places:
    mov ah, dl                      ; a 12-place shift is 48 cycles of
    mov cl, 4                       ; counting; DH's low nibble is the top)
    shr ax, cl
    shl dh, cl
    or ah, dh
    ret

; r3_shr6 - AX = DX:AX >> 6 (the result fits 16 bits)
r3_shr6:
    mov cl, 6
    shr ax, cl
    mov cl, 10
    shl dx, cl
    or ax, dx
    ret



; =============================================================================
; r3_erase - last frame's dust pixels and boxes to black (a line's box too:
; drawing a line again in black was measured, and a long diagonal's walk
; costs more than REP STOSW over its box). ES = COMPOSE.
; =============================================================================
r3_erase:
    mov cl, [r3_ndp]
    xor ch, ch
    jcxz .b
    mov si, [r3_dkp]
.d:
    mov di, [si]                    ; (the whole byte: all of COMPOSE is black
    mov byte [es:di], 0             ; once the erase is done, r3_fillbox)
    add si, R3_DKSZ
    loop .d
.b:
    mov si, r3_prv                  ; the backdrop (r3_fillbd while interlace-
    call r3_fillbox                 ; aware: its even rows alone when it was
..@r3_ilp_e    equ $ - 2               ; drawn interlaced), the objects
    add si, 4
    call r3_fillbox
    add si, 4
    call r3_fillbox
    mov cl, [r3_pnln]               ; last frame's lines' pieces
    xor ch, ch
    jcxz .x
    mov bx, [r3_lnp]
    mov si, [r3_lpp]
.l:
    push cx
    push si
    mov cl, [bx]
.p:
    call r3_inprv                   ; (inside a slot's box: blacked with it;
..@r3_ilp_i    equ $ - 2               ; r3_inprvil while interlace-aware)
    jc .pn
    call r3_fillbox
.pn:
    add si, 4
    dec cl
    jnz .p
    pop si
    add si, R3_LMAXP * 4
    inc bx
    pop cx
    loop .l
.x:
    ret

; r3_inprv - CF = 1: the box at SI lies inside one of last frame's slot
; boxes (r3_prv: the backdrop, the objects). Keeps every register but AX.
r3_inprv:
    push di
    mov di, r3_prv
    mov ah, 3
.s:
    cmp byte [di + 3], 0
    je .n
    mov al, [si]
    cmp al, [di]
    jb .n
    mov al, [si + 1]
    cmp al, [di + 1]
    jb .n
    mov al, [si + 2]
    cmp al, [di + 2]
    ja .n
    mov al, [si + 3]
    cmp al, [di + 3]
    ja .n
    pop di
    stc
    ret
.n:
    add di, 4
    dec ah
    jnz .s
    pop di
    clc
    ret

; r3_fillil - r3_fillbox for a box drawn INTERLACED (the backdrop's, 11.3.1):
; its even rows alone. The box becomes (x0, its first even row r0e, x1, r0e
; + n) - n its even rows - and the row step two strides (r3_fst) for the
; call. Keeps SI, BX, CL
r3_fillil:
    push si
    mov ax, [si]                    ; AL = x0, AH = row0
    inc ah
    and ah, 0FEh                    ; AH = r0e
    mov [r3_ubox], ax
    mov al, [si + 2]
    mov dl, [si + 3]
    sub dl, ah                      ; DL = the rows from r0e
    jbe .x
    inc dl
    shr dl, 1                       ; DL = n
    add dl, ah
    mov ah, dl
    mov [r3_ubox + 2], ax
    mov ax, [r3_stride]
    shl ax, 1
    mov [r3_fst], ax
    mov si, r3_ubox
    call r3_fillbox
    mov ax, [r3_stride]
    mov [r3_fst], ax
.x:
    pop si
    ret
; r3_ilset - BX = 4: interlace-aware, r3_iltab's patches in; 2: out (the
; state after r3_setgeom, which has no history). Clobbers AX, SI, DI
r3_ilset:
    mov [r3_ilon], bl
    mov byte [r3_bdrc], 0FFh        ; (no page holds a backdrop to KEEP: a
    mov byte [r3_bdrc + R3_KREC], 0FFh  ; plain frame may have drawn another;
    mov byte [r3_bdcr], 0FFh        ; nor a box made for one: a mode set)
    mov si, r3_iltab
.p:
    mov di, [si]
    or di, di
    jz .r
    mov ax, [si + bx]
    mov [di], ax
    add si, 6
    jmp short .p
.r:
    ret
; r3_fillbd - the erase's r3_fillbox for the backdrop's slot: its even rows
; alone when it was drawn interlaced
r3_fillbd:
    call r3_kdecide                 ; (KEEP: not erased, 11.3.5)
    jc .x
    cmp byte [r3_prv + R3_IL], 0
    je .w
    jmp r3_fillil
.w:
    jmp r3_fillbox
.x:
    ret
; r3_inprvil - r3_inprv when an INTERLACED backdrop box blacked only its even
; rows: a piece inside it is not blacked with it
r3_inprvil:
    cmp byte [r3_prv + R3_IL], 0
    jne .i
    jmp r3_inprv
.i:
    push di
    mov di, r3_prv + 4
    mov ah, 2
    jmp r3_inprv.s
; r3_bddrawil - r3_bddraw, this frame's box flagged first, with the cores'
; odd rows skipped for the discs (r3_lace) when the packet asks
r3_bddrawil:
    mov al, [r3_ilc]                ; (slot 0's flag: r3_draw has cleared it)
    mov [r3_cur + R3_IL], al
    cmp byte [r3_bkp], 0            ; KEPT (11.3.5): the page holds it
    jne .r
    call r3_krec                    ; (the record a later frame may keep)
    test byte [r3_sc + RRSC_FLAGS], RRSF_FACET  ; THE FACET OPTION (5.3): a
    jz .il                          ; kind that opts in (r3_fckind) is drawn
    mov bl, [r3_bdk]                ; with DISC_NRY_FACET's limits in
    xor bh, bh                      ; r3_dverts - patched in round its discs
    cmp byte [r3_fckind + bx], 0    ; and put back, so a sun, a planet and
    je .il                          ; every frame without the flag draw as
    mov byte [..@r3_dry0], RR_DISC_FRY0 ; before; r3_dverts' cached quarter
    mov byte [..@r3_dry1], RR_DISC_FRY1 ; is for the other limits' N either
    mov word [r3_dkrx], 0FFFFh      ; way (no radius is 0FFFFh)
    call .il
    mov byte [..@r3_dry0], RR_DISC_RY0
    mov byte [..@r3_dry1], RR_DISC_RY1
    mov word [r3_dkrx], 0FFFFh
    ret
.il:
    test byte [r3_sc + RRSC_FLAGS], RRSF_ILACE
    jnz .l
    jmp r3_bddraw
.l:
    cmp byte [r3_bdk], 0
    je .r
    mov bx, 2
    call r3_lace
    call r3_bddraw
    mov bx, 4
    jmp r3_lace
.r:
    ret

; r3_fckind - by RRBD_* kind (r3_bdk): 1 if it OPTS IN to the FACET option's
; fewer sides (rrrender.FACET_KINDS): a nebula's blobs, not a sun's disc nor a
; planet (the owner, 2026-12-07). A kind added later opts in here
r3_fckind:  db 0, 0, 0, 1           ; none, sun, planet, nebula
            times RRBD_TPLMAX - RRBD_NEBULA db 1    ; FAST BACKDROPS: every
                                    ; template kind (11.7), its discs too
%if RRBD_NONE != 0 || RRBD_SUN != 1 || RRBD_PLANET != 2 || RRBD_NEBULA != 3 || RRBD_TPL0 != 4
 %error "r3_fckind: the RRBD_* kinds moved"
%endif

; =============================================================================
; THE KEEP RULE (REGULUS-SPEC 11.3.5, RR_ABI 42; rrrender.keep_rule): with
; RRSF_BDKEEP a sun or a planet its page already holds is neither erased,
; drawn nor listed. Interlace-aware frames alone come here (the flag makes a
; frame aware, r3_ilframe), so a frame without it runs none of this.
; r3_kdecide - in the erase, before slot 0's: [r3_bkp] = 1 and CF = 1 when
; this frame keeps it. The page's record: r3_kpage. Clobbers AX, CX, DI
; =============================================================================
R3_KREC     equ 18                  ; rrrender KEEP_REC: the record's bytes
r3_kdecide:
    mov byte [r3_bkp], 0
    mov al, [r3_sc + RRSC_FLAGS]
    and al, RRSF_BDKEEP | RRSF_ILACE | RRSF_NAVX | RRSF_FIELD
    cmp al, RRSF_BDKEEP
    jne .no
    mov al, [r3_bdk]                ; one disc: a sun or a planet
    dec ax
    cmp al, RRBD_PLANET - 1
    ja .no
    cmp byte [r3_cur + 3], 0        ; its box, the page's last one
    je .no
    mov ax, [r3_cur]
    cmp ax, [r3_prv]
    jne .no
    mov ax, [r3_cur + 2]
    cmp ax, [r3_prv + 2]
    jne .no
    mov al, [r3_nln]                ; no line or mark, now or then
    or al, [r3_pnln]
    jnz .no
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov al, [es:RRSC_NMARK]
    pop es
    or al, al
    jnz .no
    push si
    push bx
    mov si, r3_cur                  ; no object's box touches it, now or then
    mov bx, r3_cur + 4
    call .t
    mov bx, r3_cur + 8
    call .t
    mov bx, r3_prv + 4
    call .t
    mov bx, r3_prv + 8
    call .t
    call r3_kpage                   ; and the record is the page's
    push es
    push ds
    pop es
    mov si, r3_sc + RRSC_BD
    mov cx, R3_KREC / 2
    repe cmpsw
    pop es
    pop bx
    pop si
    jne .no
    mov byte [r3_bkp], 1
    stc
    ret
.tn:
    pop ax                          ; (.t's return: touched)
    pop bx
    pop si
.no:
    clc
    ret
.t:                                 ; BX -> a box: touches SI's? (r3_pair's)
    cmp byte [bx + 3], 0
    je .tx
    mov al, [si]
    cmp al, [bx + 2]
    ja .tx
    mov al, [bx]
    cmp al, [si + 2]
    ja .tx
    mov al, [si + 1]
    cmp al, [bx + 3]
    ja .tx
    mov al, [bx + 1]
    cmp al, [si + 3]
    jbe .tn
.tx:
    ret
; r3_krec - a backdrop DRAWN: with the flag (and eligible: r3_kdecide's
; first tests) its record is the page's to keep, else the page has none.
; Clobbers AX, CX, SI, DI
r3_krec:
    call r3_kpage
    mov al, [r3_sc + RRSC_FLAGS]
    and al, RRSF_BDKEEP | RRSF_ILACE | RRSF_NAVX | RRSF_FIELD
    cmp al, RRSF_BDKEEP
    jne .no
    mov al, [r3_bdk]
    dec ax
    cmp al, RRBD_PLANET - 1
    ja .no
    push es
    push ds
    pop es
    mov si, r3_sc + RRSC_BD
    mov cx, R3_KREC / 2
    rep movsw
    pop es
    ret
.no:
    mov byte [di], 0FFh             ; (no kind is 0FFh)
    ret
; r3_bdprepk - r3_bdprep while aware: a backdrop the keep rule may keep has
; the same disc and box as the last such record made (they are its record's
; and the geometry's alone), so they are copied back rather than projected
; again (r3_bdcr: the record, then r3_bdk and r3_bdn, its disc, its box)
r3_bdprepk:
    mov al, [r3_sc + RRSC_FLAGS]
    and al, RRSF_BDKEEP | RRSF_ILACE | RRSF_NAVX | RRSF_FIELD
    cmp al, RRSF_BDKEEP
    jne .p
    mov al, [r3_sc + RRSC_BD + RRSB_KIND]
    dec ax
    cmp al, RRBD_PLANET - 1
    ja .p
    push ds
    pop es
    mov si, r3_sc + RRSC_BD
    mov di, r3_bdcr
    mov cx, R3_KREC / 2
    repe cmpsw
    je .hit
    call r3_bdprep                  ; (made, and kept for the next frame)
    push ds
    pop es
    mov si, r3_sc + RRSC_BD
    mov di, r3_bdcr
    mov cx, R3_KREC / 2
    rep movsw
    mov si, r3_bdk
    movsw
    mov si, r3_bg
    movsw
    movsw
    movsw
    movsw
    mov si, r3_cur
    movsw
    movsw
    ret
.p:
    jmp r3_bdprep
.hit:
    mov si, r3_bdcr + R3_KREC
    mov di, r3_bdk
    movsw
    mov di, r3_bg
    movsw
    movsw
    movsw
    movsw
    mov di, r3_cur
    movsw
    movsw
    ret

; r3_dxset - ES = SCENE: the EXCLUSION box (RRSC_DUSTX, view pixels) into
; r3_dxb as card bytes (r3_pxbox). Clobbers BX, DI
r3_dxset:
    push ax
    push cx
    push dx
    mov ax, [es:RRSC_DUSTX]
    mov bx, [es:RRSC_DUSTX + 2]
    mov cx, [es:RRSC_DUSTX + 4]
    mov dx, [es:RRSC_DUSTX + 6]
    mov di, r3_dxb
    call r3_pxbox
    pop dx
    pop cx
    pop ax
    ret

; r3_pxbox - rrrender.px_box: AX = x0, BX = row0, CX = x1, DX = row1 (view
; pixels, exclusive ends), clamped to the view, into DI -> a slot as card
; bytes (x0 >> sh, row0, (x1 + pm) >> sh, row1); an empty box leaves the
; slot alone (zero). Clobbers AX, BX, CX, DX.
r3_pxbox:
    or ax, ax
    jge .1
    xor ax, ax
.1:
    or bx, bx
    jge .2
    xor bx, bx
.2:
    cmp cx, [r3_w]
    jle .3
    mov cx, [r3_w]
.3:
    cmp dx, [r3_h]
    jle .4
    mov dx, [r3_h]
.4:
    cmp ax, cx
    jge .x
    cmp bx, dx
    jge .x
    mov [di + 1], bl
    mov [di + 3], dl
    mov bl, R3_PM
    xor bh, bh
    add bx, cx
    mov cl, R3_SH
    shr ax, cl
    mov [di], al
    shr bx, cl
    mov [di + 2], bl
.x:
    ret

; =============================================================================
; r3_dstep - rrrender.advance, and the dust half of rrrender.render, in ONE
; pass over the particles (ES = SCENE): each is stepped in place by the motion
; in r3_sc, and one that lands outside the live boxes (slots 0..2: the
; backdrop, the objects) gets a record at r3_dkc (R3_DKSZ bytes: dw its
; byte's offset, db the bits kept, db the dot colour of (dust, its layer),
; db x byte, db row) for the plot, next frame's erase and the list.
; THE LOOP IS PATCHED A FRAME AT A TIME: the turn, the live boxes' union and
; the last particle are immediates, and the push, the roll and the
; converging test are jumps patched over or through (the push's ADD a SUB
; flying backward) - so a particle is shifts and register work: the forward
; push is x SAR a (+ x SAR a SAR 1) by layer (rrrender.dust_shift, a table
; remade only when the move changes). The view test is one unsigned compare a
; coordinate on the biased x + 32 w (rrrender: px = (x >> 6) + w / 2 is in
; [0, w) exactly when x + 32 w is in [0, 64 w)); byte and pixel are one read
; of r3_lb and one of r3_pix by px, the row's offset one of r3_rowtab.
; =============================================================================
R3_DKSZ     equ 6
R3_DKMAX    equ RRD_MAXDUST / 2     ; records a frame: the dust's, then the
                                    ; debris fields' (12.10.7)
%if R3_DKMAX < RRSC_MAXDUST
 %error "R3D: the byte records hold less than the dust"
%endif
r3_dstep:
    mov byte [r3_ndc], 0
    mov al, [r3_sc + RRSC_NDUST]
    cmp al, RRSC_MAXDUST
    jbe .n
    mov al, RRSC_MAXDUST
.n:
    or al, al
    jnz .go
    ret
.go:
    mov ah, RRSC_DUSTSZ             ; the last particle's end
    mul ah
    add ax, RRSC_DUST
    mov [.i_end - 2], ax
    ; the live boxes' union, in bytes and rows (none: an empty one)
    mov bx, 00FFh                   ; BL = x0, BH = x1
    mov dx, 00FFh                   ; DL = row0, DH = row1
    mov si, r3_cur                  ; (r3_dxb and 4 while interlace-aware:
..@r3_ilp_u0:                       ; the dust's EXCLUSION box first, 11.3.5)
    mov cx, 3
..@r3_ilp_u1:
.u:
    cmp byte [si + 3], 0
    je .un
    mov ax, [si]
    cmp al, bl
    jae .u1
    mov bl, al
.u1:
    cmp ah, dl
    jae .u2
    mov dl, ah
.u2:
    mov ax, [si + 2]
    cmp al, bh
    jbe .u3
    mov bh, al
.u3:
    cmp ah, dh
    jbe .un
    mov dh, ah
.un:
    add si, 4
    loop .u
    mov [.i_ux0 - 1], bl
    mov [.i_ux1 - 1], bh
    mov [.i_ur0 - 1], dl
    mov [.i_ur1 - 1], dh
    mov ax, [r3_sc + RRSC_MOVE]     ; the push's shifts by layer; none at rest
    cmp byte [r3_mvok], 0           ; (the same move as last frame's: the
    je .mv                          ; same table)
    cmp ax, [r3_move]
    je .mvk
.mv:
    mov byte [r3_mvok], 1
    mov [r3_move], ax
    mov bx, R3_DKEEP & 0FFFFh       ; forward or at rest: .keep's own MOV;
    mov dl, R3_DKEEP >> 16          ; backward: a JMP through the test (.conv)
    or ax, ax
    jge .cvp
    mov bx, 0E9h + (((.conv - .keep - 3) & 0FFh) << 8)
    mov dl, ((.conv - .keep - 3) >> 8) & 0FFh
.cvp:
    mov [.keep], bx
    mov [.keep + 2], dl
    mov bx, 0EBh + ((.nm - .mvj - 2) << 8)       ; at rest: no push
    mov dl, 01h                     ; ADD r/m16, r16: forward...
    or ax, ax
    jz .mvp
    jg .mvf
    mov dl, 29h                     ; ...SUB: backward
    neg ax
.mvf:
    cmp ax, 255
    jbe .mvc
    mov ax, 255
.mvc:
    mov bx, 9090h
.mvp:
    mov [.mvj], bx
    mov [.fa1], dl
    mov [.fa2], dl
    ; each layer's shifts (rrrender.dust_shift): F = |move| * LAYK[L], its
    ; bit length n and top three bits m: (17 - n, 0) for m 4, (17 - n, 1)
    ; for m 5 and 6, (16 - n, 0) for m 7
    mov bl, al                      ; BL = |move|
    mov si, rr_dust_layk
    mov di, r3_dsh
    mov dx, 8
.fl:
    or bl, bl
    jz .fz
    mov al, bl
    mul byte [si]                   ; AX = F (LAYK < 256)
    xor cx, cx
.fn:
    inc cx                          ; CL = 17 - n, once AX is normalized
    shl ax, 1
    jnc .fn
    rcr ax, 1
    mov al, ah                      ; AL = m << 5
    and al, 0E0h
    cmp al, 80h
    je .fo
    mov ch, 1
    cmp al, 0E0h
    jne .fo
    xor ch, ch
    dec cl
    jmp short .fo
.fz:
    xor cx, cx
.fo:
    mov [di], cx
    inc si
    inc si
    inc di
    inc di
    dec dx
    jnz .fl
    cmp byte [.fa1], 29h            ; BACKWARD: each layer's RETIRE threshold
    jne .mvk                        ; of 65536 (rrrender.dust_retire): 2^(17 -
    mov si, r3_dsh                  ; a), x 1.5 when b; a <= 1: 0FFFFh (made
    mov di, r3_dret                 ; with the table, so never forward)
    mov dx, 8
.tl:
    lodsw
    mov cx, ax
    mov ax, 0FFFFh
    cmp cl, 1
    jbe .ft
    sub cl, 2
    mov ax, 8000h
    shr ax, cl
    or ch, ch
    jz .ft
    mov cx, ax
    shr cx, 1
    add ax, cx
.ft:
    mov [di], ax
    inc di
    inc di
    dec dx
    jnz .tl
.mvk:
    mov ax, [r3_sc + RRSC_YAW]      ; sx = (clamp(yaw) * KX) >> 12 (0: 0)
    or ax, ax
    jz .y0
    call r3_clampa
    imul word [r3_kx]
    call r3_sar12
.y0:
    mov [r3_dsx], ax
    mov [.i_dsx - 2], ax
    mov ax, [r3_sc + RRSC_PITCH]    ; sy = (clamp(pitch) * KY) >> 12
    or ax, ax
    jz .p0
    call r3_clampa
    imul word [r3_ky]
    call r3_sar12
.p0:
    mov [r3_dsy], ax
    mov [.i_dsy - 2], ax
    or ax, [r3_dsx]                 ; a spawn's side test only when turning
    mov bx, 0EBh + (((.os - .oj - 2) & 0FFh) << 8)
    jz .ojp
    mov bx, 9090h
.ojp:
    mov [.oj], bx
    mov ax, [r3_sc + RRSC_ROLL]     ; th = (clamp(roll) * 25736) >> 13
    or ax, ax
    jz .r0
    call r3_clampa
    mov dx, 25736
    imul dx
    mov cl, 13
    shr ax, cl
    mov cl, 3
    shl dx, cl
    or ax, dx
.r0:
    mov [.i_th - 2], ax
    mov bx, R3_DNM                  ; no roll: .nm's own MOV; else a JMP to
    or ax, ax                       ; the roll, out of line (.roll)
    jz .rjp
    mov bx, 0EBh + (((.roll - .nm - 2) & 0FFh) << 8)
.rjp:
    mov [.nm], bx
    mov es, [rr_ctx + RRC_SCENE]
    mov di, RRSC_DUST
    mov si, [r3_dkc]
    mov word [.jl + 1], .p - (.jl + 3)
    mov ax, [es:RRSC_DSEED]
    mov [r3_seed], ax
    or ax, ax
    jnz .p
    mov word [r3_seed], RR_DUST_SEED0   ; seed 0: scatter the field
    mov word [.jl + 1], .sc - (.jl + 3)
.sc:
    call r3_spawn
    jmp .put
.roll:                              ; (entered through the patched .nm)
    mov cx, dx
    mov bx, strict word 0           ; roll: x += (y th + 4000h) >> 15,
.i_th:                              ;       y -= (x th + 4000h) >> 15 (old x)
    mov ax, cx
    imul bx
    add ax, 4000h
    adc dx, 0
    shl ax, 1
    rcl dx, 1
    push dx
    mov ax, bp
    imul bx
    add ax, 4000h
    adc dx, 0
    shl ax, 1
    rcl dx, 1
    sub cx, dx
    pop dx
    add bp, dx
    jmp short .nr
.p:                                 ; BP = x, CX = y (1/64 px from the centre)
    mov bp, [es:di]
    mov dx, [es:di + 2]             ; (DX for now: CL is the shift)
    mov bl, [es:di + 4]
    xor bh, bh
    mov al, [r3_dsol + RRMAT_DUST * 8 + bx]
    mov [si + 3], al                ; (the colour, read only if it is drawn)
    shl bx, 1                       ; forward: x += (x SAR a) [+ that SAR 1],
    mov cx, [r3_dsh + bx]           ; CL = a, CH = b (rrrender.dust_shift)
.mvj:
    jmp short .nm                   ; PATCHED: over the push at rest, or NOPs
.push:                              ; (entered through the patched NOPs)
    mov ax, bp                      ; AX = x's step, BX = y's
    sar ax, cl
    mov bx, dx
    sar bx, cl
    or ch, ch
    jz .fa1
    mov cx, ax
    sar cx, 1
    add ax, cx
    mov cx, bx
    sar cx, 1
    add bx, cx
.fa1:
    add bp, ax                      ; PATCHED: SUB flying backward
.fa2:
    add dx, bx                      ; PATCHED likewise
.nm:
    dw R3_DNM                       ; mov cx, dx - PATCHED: JMP .roll while
                                    ; rolling (R3_DNM: its bytes)
.nr:
    sub bp, strict word 0           ; the turn: x -= sx, y += sy
.i_dsx:
    add cx, strict word 0
.i_dsy:
    mov ax, bp                      ; AX = x + 32 w, DX = y + 32 h
    add ax, strict word 0
.i_w32:
    mov dx, cx
    add dx, strict word 0
.i_h32:
    cmp ax, strict word 0           ; left the view (unsigned: either side)
.i_w64:
    jae .out
    cmp dx, strict word 0
.i_h64:
    jae .out
    ; (flying backward, .keep's site is a JMP to .conv: out of line)
.keep:
    dw R3_DKEEP & 0FFFFh            ; mov [es:di], bp - PATCHED: JMP .conv
    db R3_DKEEP >> 16               ; flying backward (R3_DKEEP: its bytes)
.keep3:
    mov [es:di + 2], cx
    add di, RRSC_DUSTSZ
.place:                             ; AX = x + 32 w, DX = y + 32 h, colour set
    shl dx, 1
    shl dx, 1                       ; DH = py (DX < 64 h < 16384)
%if R3_P16
    mov cl, 5
    shr ax, cl
    and al, 0FEh                    ; AX = px * 2
%else
    mov cl, 6                       ; AX = px (the byte tables by x, 8.2.1)
    shr ax, cl
%endif
    mov bx, ax
    mov al, [R3_XLB + bx]           ; AL = the x byte, AH = the pixel
%if R3_P16
    mov ah, [r3_pix + bx]
%else
    and bx, R3_PM                   ; (px in the view: its phase's pixel)
    mov ah, [r3_tpix + bx]
%endif
    cmp al, strict byte 0           ; inside the live boxes' union?
.i_ux0:
    jb .draw
    cmp al, strict byte 0
.i_ux1:
    jae .draw
    cmp dh, strict byte 0
.i_ur0:
    jb .draw
    cmp dh, strict byte 0
.i_ur1:
    jae .draw
    call r3_inlive                  ; ...then inside one of them? (r3_inliva
..@r3_ilp_v    equ $ - 2               ; while aware)
    jc .next
.draw:
    mov bl, dh
    xor bh, bh
    shl bx, 1
    mov bx, [r3_rowtab + bx]
    mov dl, al                      ; DX = row, x byte (the list's)
    xor ah, 0FFh                    ; AH = the bits kept
    mov [si + 2], ah
    xor ah, ah
    add bx, ax
    mov [si], bx                    ; the byte's offset
    mov [si + 4], dx
    add si, R3_DKSZ
.next:
    cmp di, strict word 0
.i_end:
    je .done
.jl:
    jmp near .p                     ; PATCHED: .p, or .sc to scatter
.conv:                              ; (JMPed to from .keep's patched site)
    push ax                         ; BACKWARD (rrrender.advance): retired at
    mov ax, [r3_seed]               ; its layer's rate - the generator stepped
    mov bl, ah                      ; for every particle (r3_rng's xorshift,
    shr bl, 1                       ; inline: s ^= s << 7 - bit 8 through CF -
    mov bh, al                      ; s ^= s >> 9, s ^= s << 8) - or in the
    mov bl, 0                       ; centre's box, and back at an EDGE (.rv)
    rcr bx, 1
    xor ax, bx
    mov bl, ah
    shr bl, 1
    xor al, bl
    xor ah, al
    mov [r3_seed], ax
    mov bl, [es:di + 4]
    xor bh, bh
    shl bx, 1
    cmp ax, [r3_dret + bx]
    pop ax
    jb .rv
    cmp bp, -RR_DUST_CEN            ; converging into the centre
    jle .kc
    cmp bp, RR_DUST_CEN
    jge .kc
    cmp cx, -RR_DUST_CEN
    jle .kc
    cmp cx, RR_DUST_CEN
    jl .rv
.kc:
    mov [es:di], bp                 ; (.keep's own MOV)
    jmp .keep3
.done:
    mov ax, si                      ; the records written
    sub ax, [r3_dkc]
    mov bl, R3_DKSZ
    div bl
    mov [r3_ndc], al
    mov ax, [r3_seed]
    mov [es:RRSC_DSEED], ax
    ret
.os:
    call r3_spawn                   ; (no turn: no side to come back on)
    jmp .put
.rv:                                ; BACKWARD, retired: back at an EDGE -
    call r3_spawn                   ; r2 bit 7 top or bottom (y in from the
    mov cx, [r3_r2]                 ; edge by r1 & 63), else left or right (x
    test cl, 80h                    ; by r2 & 63); bit 6 the far side
    jnz .rh
    and cx, 63
    test byte [r3_r2], 40h
    jnz .rr
    mov ax, cx
    sub ax, [r3_w32]
    jmp .put
.rr:
    mov ax, [r3_w32]
    dec ax
    sub ax, cx
    jmp .put
.rh:
    mov cx, [r3_r1]
    and cx, 63
    test byte [r3_r2], 40h
    jnz .rb
    mov dx, cx
    sub dx, [r3_h32]
    jmp .put
.rb:
    mov dx, [r3_h32]
    dec dx
    sub dx, cx
    jmp .put
.out:                               ; AX = px biased, DX = py biased (signed)
.oj:
    jmp short .os                   ; PATCHED: NOPs while turning
.side:                              ; (entered through the patched NOPs)
    mov [r3_px], ax
    mov [r3_py], dx
    call r3_spawn                   ; AX = x, DX = y, BL = the layer
    ; a TURN brought it out: back on the side the turn brings sky from
    cmp word [r3_px], 0
    jge .e2
    cmp word [r3_dsx], 0
    jle .e2
    mov ax, [r3_r2]
    and ax, 63
    neg ax
    add ax, [r3_w32]
    dec ax
    jmp short .put
.e2:
    mov cx, [r3_px]
    cmp cx, [r3_w64]
    jl .e3
    cmp word [r3_dsx], 0
    jge .e3
    mov ax, [r3_r2]
    and ax, 63
    sub ax, [r3_w32]
    jmp short .put
.e3:
    cmp word [r3_py], 0
    jge .e4
    cmp word [r3_dsy], 0
    jge .e4
    mov dx, [r3_r1]
    and dx, 63
    neg dx
    add dx, [r3_h32]
    dec dx
    jmp short .put
.e4:
    mov cx, [r3_py]
    cmp cx, [r3_h64]
    jl .put
    cmp word [r3_dsy], 0
    jle .put
    mov dx, [r3_r1]
    and dx, 63
    sub dx, [r3_h32]
.put:                               ; AX = x, DX = y, BL = the layer (in view)
    mov [es:di], ax
    mov [es:di + 2], dx
    mov [es:di + 4], bl
    add di, RRSC_DUSTSZ
    xor bh, bh
    mov cl, [r3_dsol + RRMAT_DUST * 8 + bx]
    mov [si + 3], cl
    add ax, [r3_w32]
    add dx, [r3_h32]
    jmp .place

R3_DKEEP    equ 2D8926h             ; mov [es:di], bp (26 89 2D): r3_dstep's
R3_DNM      equ 0D189h              ; mov cx, dx (89 D1): two patched sites

; r3_dpatch - the geometry's constants into r3_dstep's loop (r3_setgeom)
r3_dpatch:
    mov si, r3_ppat                 ; the walks' view
    mov cx, R3_NPLOT
.pp:
    lodsw
    mov bx, ax
    mov ax, [r3_w]
    mov [bx], ax
    lodsw
    mov bx, ax
    mov ax, [r3_h]
    mov [bx], ax
    loop .pp
    mov ax, [r3_w32]
    mov [r3_dstep.i_w32 - 2], ax
    mov ax, [r3_h32]
    mov [r3_dstep.i_h32 - 2], ax
    mov ax, [r3_w64]
    mov [r3_dstep.i_w64 - 2], ax
    mov ax, [r3_h64]
    mov [r3_dstep.i_h64 - 2], ax
    ret

; r3_inlive - AL = a byte x, DH = a row inside the live boxes' union: CF = 1
; when inside one of slots 0..2's boxes. Keeps every register.
r3_inlive:
    push si
    push cx
    mov si, r3_cur
    mov cx, 3
.lb:
    cmp byte [si + 3], 0
    je .ln
    cmp al, [si]
    jb .ln
    cmp al, [si + 2]
    jae .ln
    cmp dh, [si + 1]
    jb .ln
    cmp dh, [si + 3]
    jb .in
.ln:
    add si, 4
    loop .lb
    pop cx
    pop si
    clc
    ret
.in:
    pop cx
    pop si
    stc
    ret

; r3_inliva - r3_inlive while interlace-aware (11.3.5): the dust's EXCLUSION
; box (r3_dxb) too, and each box's ROWS first - a title's boxes (the plate,
; the ship, the planet's limb) lie in rows of their own, so a particle's row
; turns most of them away at once. An empty box (row1 0) never holds a row.
; Straight through, the four boxes at their fixed places. Keeps every register.
r3_inliva:
    cmp dh, [r3_dxb + 1]
    jb .n0
    cmp dh, [r3_dxb + 3]
    jae .n0
    cmp al, [r3_dxb]
    jb .n0
    cmp al, [r3_dxb + 2]
    jb .in
.n0:
    cmp dh, [r3_cur + 0 + 1]
    jb .n1
    cmp dh, [r3_cur + 0 + 3]
    jae .n1
    cmp al, [r3_cur + 0]
    jb .n1
    cmp al, [r3_cur + 0 + 2]
    jb .in
.n1:
    cmp dh, [r3_cur + 4 + 1]
    jb .n2
    cmp dh, [r3_cur + 4 + 3]
    jae .n2
    cmp al, [r3_cur + 4]
    jb .n2
    cmp al, [r3_cur + 4 + 2]
    jb .in
.n2:
    cmp dh, [r3_cur + 8 + 1]
    jb .n3
    cmp dh, [r3_cur + 8 + 3]
    jae .n3
    cmp al, [r3_cur + 8]
    jb .n3
    cmp al, [r3_cur + 8 + 2]
    jb .in
.n3:
    clc
    ret
.in:
    stc
    ret

; r3_spawn - two draws of the generator: r1, r2 -> AX = x = hi16(r1, 64 w)
; - 32 w, DX = y = hi16(r2, 64 h) - 32 h, BL = (r1 ^ r2) & 7. Keeps SI, DI.
r3_spawn:
    call r3_rng
    mov [r3_r1], ax
    call r3_rng
    mov [r3_r2], ax
    mov bl, al
    xor bl, [r3_r1]
    and bl, 7
    mul word [r3_h64]
    sub dx, [r3_h32]
    push dx
    mov ax, [r3_r1]
    mul word [r3_w64]
    sub dx, [r3_w32]
    mov ax, dx
    pop dx
    ret

; r3_rng - xorshift16 (7, 9, 8): [r3_seed] -> AX = [r3_seed], the next
r3_rng:
    mov ax, [r3_seed]
    mov dx, ax
    mov cl, 7
    shl dx, cl
    xor ax, dx
    mov dx, ax
    mov cl, 9
    shr dx, cl
    xor ax, dx
    mov dh, al
    xor dl, dl
    xor ax, dx
    mov [r3_seed], ax
    ret

; r3_clampa - AX = clamp(AX, -RR_DUST_TURN, RR_DUST_TURN)
r3_clampa:
    cmp ax, RR_DUST_TURN
    jle .1
    mov ax, RR_DUST_TURN
.1:
    cmp ax, -RR_DUST_TURN
    jge .2
    mov ax, -RR_DUST_TURN
.2:
    ret

; =============================================================================
; The backdrop (COMBAT-PLAN 4.11, rrrender's discs). r3_bdprep finds each
; blob's disc (r3_dgeom) and the backdrop's analytic box, slot 0, before the
; dust is plotted; r3_bddraw draws it.
; =============================================================================
r3_bdprep:
    mov byte [r3_bdn], 0
    mov al, [r3_sc + RRSC_BD + RRSB_KIND]
    cmp al, RRBD_TPLMAX             ; (11.7: 4..14 the template kinds)
    jbe .k
    xor al, al
.k:
    mov [r3_bdk], al
    or al, al
    jz .x
    mov cl, 1
    cmp al, RRBD_NEBULA
    jne .n1
    mov cl, [r3_sc + RRSC_BD + RRSB_NBLOB]
    cmp cl, RRSB_MAXBLOB
    jbe .n1
    mov cl, RRSB_MAXBLOB
.n1:
    mov [r3_bdn], cl
    mov word [r3_bx0], 7FFFh
    mov word [r3_by0], 7FFFh
    mov word [r3_bx1], 8000h
    mov word [r3_by1], 8000h
    xor ch, ch
    jcxz .x0
    jmp short .b0
.x0:
    ret
.b0:
    mov si, r3_sc + RRSC_BD + RRSB_BLOB
    mov di, r3_bg
.b:
    push cx
    call r3_dgeom
    jc .nb
    mov cx, [di + 4]                ; the box: k radii either way, k = 2 for
    mov dx, [di + 6]                ; a sun (its flare), else 1
    cmp byte [r3_bdk], RRBD_SUN
    jne .k1
    shl cx, 1
    shl dx, 1
.k1:
    mov ax, [di]
    sub ax, cx
    sub ax, R3_DMARGIN
    cmp ax, [r3_bx0]
    jge .1
    mov [r3_bx0], ax
.1:
    mov ax, [di]
    add ax, cx
    add ax, R3_DMARGIN
    cmp ax, [r3_bx1]
    jle .2
    mov [r3_bx1], ax
.2:
    mov ax, [di + 2]
    sub ax, dx
    cmp ax, [r3_by0]
    jge .3
    mov [r3_by0], ax
.3:
    mov ax, [di + 2]
    add ax, dx
    cmp ax, [r3_by1]
    jle .nb
    mov [r3_by1], ax
.nb:
    add si, RRSD_SIZE
    add di, 8
    pop cx
    loop .b
    mov ax, [r3_bx0]
    mov bx, [r3_by0]
    mov cx, [r3_bx1]
    mov dx, [r3_by1]
    cmp byte [r3_bdk], RRBD_TPL0    ; A TEMPLATE's box (11.7) is its op
    jb .p                           ; list's own (r3_tbox: a third of its
    cmp word [r3_bg + 6], 0         ; disc's for most kinds, and a byte of it
    je .p                           ; is ~24 cycles to erase and copy on a
    call r3_tbox                    ; CGA); not drawn: the empty box as it is
.p:
    mov di, r3_cur
    jmp r3_pxbox
.x:
    ret

; r3_dgeom - rrrender.disc_geom: SI -> a blob, DI -> its geometry (cxp, cyp,
; rx, ry words); CF = 1 and ry = 0 when it is not drawn. Keeps SI, DI.
r3_dgeom:
    mov word [di + 6], 0
    call r3_proj
    jc .no
    mov ax, [r3_cx16]
    add ax, 8
    mov cl, 4
    sar ax, cl
    add ax, [r3_w2]
    mov [di], ax
    mov ax, [r3_cy16]
    add ax, 8
    sar ax, cl
    add ax, [r3_h2]
    mov [di + 2], ax
    mov ax, [si + RRSD_RADIUS]      ; rx = min((radius * fx16) >> 16, 127)
    mul word [r3_fx16]
    call .cap
    mov [di + 4], dx
    or dx, dx
    jz .no
    mov ax, [si + RRSD_RADIUS]
    mul word [r3_fy16]
    call .cap
    or dx, dx
    jz .no
    mov [di + 6], dx
    mov ax, [di]                    ; wholly off the view?
    add ax, [di + 4]
    js .off
    mov ax, [di]
    sub ax, [di + 4]
    cmp ax, [r3_w]
    jge .off
    mov ax, [di + 2]
    add ax, [di + 6]
    js .off
    mov ax, [di + 2]
    sub ax, [di + 6]
    cmp ax, [r3_h]
    jge .off
    clc
    ret
.off:
    mov word [di + 6], 0
.no:
    stc
    ret
.cap:                               ; rrrender DISC_RMAX
    cmp dx, R3_DRMAX
    jbe .c
    mov dx, R3_DRMAX
.c:
    ret

; r3_bddraw - the backdrop: every disc an N-gon through the mesh rasteriser
; (rrrender.disc_verts, polygon), the sun's flare two lines. ES is set by
; r3_dpoly.
r3_bddraw:
    mov al, [r3_bdk]
    or al, al
    jz .x
    cmp al, RRBD_TPL0
    jb .np
    jmp r3_tpl
.np:
    cmp al, RRBD_PLANET
    je .pl
    mov cl, [r3_bdn]
    xor ch, ch
    jcxz .x0
    jmp short .b0
.x0:
    ret
.b0:
    mov si, r3_sc + RRSC_BD + RRSB_BLOB
    mov di, r3_bg
.b:
    cmp word [di + 6], 0
    je .nb
    push cx
    push si
    push di
    mov al, [si + RRSD_INK]
    call r3_ddisc
    pop di
    pop si
    pop cx
.nb:
    add si, RRSD_SIZE
    add di, 8
    loop .b
    cmp byte [r3_bdk], RRBD_SUN
    jne .x
    cmp word [r3_bg + 6], 0
    je .x
    mov es, [r3_dseg]
    mov bl, [r3_sc + RRSC_BD + RRSB_BLOB + RRSD_INK]
    or bl, 7                        ; the flare: the sun's material, shade 7
    xor bh, bh
    mov al, [r3_dsol + bx]
    mov [r3_lsol], al
    mov cx, [r3_bg + 4]             ; (cxp - 2rx, cyp) .. (cxp + 2rx - 1, cyp)
    shl cx, 1
    mov ax, [r3_bg]
    sub ax, cx
    add cx, [r3_bg]
    dec cx
    mov bx, [r3_bg + 2]
    mov dx, bx
    mov word [r3_lbq], r3_lbpt      ; (r3_line records its points: unused)
    call R3_LINE
    mov word [r3_lbq], r3_lbpt
    mov dx, [r3_bg + 6]             ; (cxp, cyp - 2ry) .. (cxp, cyp + 2ry - 1)
    shl dx, 1
    mov bx, [r3_bg + 2]
    sub bx, dx
    add dx, [r3_bg + 2]
    dec dx
    mov ax, [r3_bg]
    mov cx, ax
    jmp R3_LINE
.pl:
    cmp word [r3_bg + 6], 0
    jne r3_planet
.x:
    ret

; r3_dverts - rrrender.disc_verts: DI -> a disc's geometry (cxp, cyp, rx,
; ry) -> its N-gon at r3_dvb (V_X16 = cxp * 16 - S + 8, V_ROW = cyp + ((8 -
; C) SAR 4)), N in [r3_dn], a quarter in [r3_dq2] (bytes, 2 N/4), the table
; in [r3_dtab], the CENTRE as vertex N (a planet's), and the core in
; [r3_dcore]. A quarter turn of products, mirrored:
;   s[i] = (SIN8[i] * rx) >> 4, c[i] = (SIN8[N/4 - i] * ry) >> 4    (MUL)
r3_dverts:
    mov ax, [di + 6]                ; N by ry (rrtables DISC_N)
    mov si, rr_dsin8
    mov cx, RR_DISC_N0
    cmp ax, byte RR_DISC_RY0        ; (both limits PATCHED round an opted-in
..@r3_dry0     equ $ - 1               ; kind's discs under RRSF_FACET:
    jb .t                           ; r3_bddrawil, DISC_NRY_FACET)
    mov si, rr_dsin12
    mov cx, RR_DISC_N1
    cmp ax, byte RR_DISC_RY1
..@r3_dry1     equ $ - 1
    jb .t
    mov si, rr_dsin16
    mov cx, RR_DISC_N2
.t:
    mov [r3_dn], cl
    mov [r3_dtab], si
    shr cx, 1                       ; 2 (N / 4): a quarter's bytes
    mov [r3_dq2], cx
    mov ax, [di + 4]                ; the same radii as the last disc: its
    cmp ax, [r3_dkrx]               ; quarter is still in r3_ds and r3_dc
    jne .k
    mov ax, [di + 6]
    cmp ax, [r3_dkry]
    je .c0
.k:
    mov ax, [di + 4]
    mov [r3_dkrx], ax
    mov ax, [di + 6]
    mov [r3_dkry], ax
    xor bx, bx
.q:
    mov ax, [si + bx]
    mul word [di + 4]               ; s[i] = (SIN8[i] * rx) >> 4
    R3SHR4
    mov [r3_ds + bx], ax
    push bx
    neg bx
    add bx, cx
    mov ax, [si + bx]
    pop bx
    mul word [di + 6]               ; c[i] = (SIN8[N/4 - i] * ry) >> 4
    R3SHR4
    mov [r3_dc + bx], ax
    inc bx
    inc bx
    cmp bx, cx
    jbe .q
.c0:
    mov ax, [di]                    ; the core: clamp-free when the disc is
    mov dx, ax                      ; R3_NCM inside both sides
    sub ax, [di + 4]
    add dx, [di + 4]
    mov byte [r3_dcore], 0
    cmp ax, R3_NCM
    jl .c
    mov ax, [r3_w]
    sub ax, R3_NCM
    cmp dx, ax
    jg .c
    inc byte [r3_dcore]
.c:
    mov ax, [di]
    mov cl, 4
    shl ax, cl
    add ax, 8
    mov [r3_dcx16], ax              ; cxp * 16 + 8
    mov ax, [di + 2]
    mov [r3_dcyp], ax
    mov di, r3_dvb
    xor bx, bx                      ; k = i, i = 0 .. N/4: S = s[i], C = c[i]
.q0:
    mov ax, [r3_ds + bx]
    mov dx, [r3_dc + bx]
    call r3_dvtx
    inc bx
    inc bx
    cmp bx, [r3_dq2]
    jbe .q0
    mov bx, [r3_dq2]                ; k = N/2 - i, i = N/4 - 1 .. 0:
.q1:                                ; S = s[i], C = -c[i]
    dec bx
    dec bx
    mov ax, [r3_ds + bx]
    mov dx, [r3_dc + bx]
    neg dx
    call r3_dvtx
    or bx, bx
    jnz .q1
.q2:                                ; k = N/2 + i, i = 1 .. N/4:
    inc bx                          ; S = -s[i], C = -c[i]
    inc bx
    mov ax, [r3_ds + bx]
    neg ax
    mov dx, [r3_dc + bx]
    neg dx
    call r3_dvtx
    cmp bx, [r3_dq2]
    jb .q2
.q3:                                ; k = N - i, i = N/4 - 1 .. 1:
    dec bx                          ; S = -s[i], C = c[i]
    dec bx
    jz .cn
    mov ax, [r3_ds + bx]
    neg ax
    mov dx, [r3_dc + bx]
    call r3_dvtx
    jmp short .q3
.cn:
    xor ax, ax                      ; vertex N: the centre (S = C = 0)
    xor dx, dx
r3_dvtx:                            ; AX = S, DX = C: a vertex at DI, DI += 4
    neg ax
    add ax, [r3_dcx16]
    mov [di + V_X16], ax
    mov ax, 8
    sub ax, dx
    mov cl, 4
    sar ax, cl
    add ax, [r3_dcyp]
    mov [di + V_ROW], ax
    add di, V_SIZE
    ret

; r3_pverts - rrrender.planet_turn, planet_quarter, planet_verts: DI -> the
; planet's geometry (cxp, cyp, rx, ry) -> its N-gon TURNED so that vertex
; k_s points at the light, at r3_dvb (the centre as vertex N), k_s in
; [r3_pks], N in [r3_dn], 2 N/4 in [r3_dq2], the core in [r3_dcore]. The
; light's angle a = disc_ang(nx, ny) - an octant, one DIV, rr_datan - made
; again only when the night vector moved; (a N) >> 4 = 16 k_s + d. The
; quarter's products A, B, C, D (planet_quarter: four MULs a vertex of it)
; made again only when rx, ry or d moved.
r3_pverts:
    mov ax, [di + 6]                ; N by ry (rrtables DISC_N)
    mov si, rr_dsinq8
    mov cx, RR_DISC_N0
    cmp ax, RR_DISC_RY0
    jb .t
    mov si, rr_dsinq12
    mov cx, RR_DISC_N1
    cmp ax, RR_DISC_RY1
    jb .t
    mov si, rr_dsinq16
    mov cx, RR_DISC_N2
.t:
    mov [r3_dn], cl
    mov bx, cx
    shr bx, 1
    mov [r3_dq2], bx                ; 2 (N / 4)
    call r3_pangle
    jmp .ak
; r3_pangle - [r3_pang] = the record's night's angle (rrtables disc_ang),
; made again only when RRSB_NIGHTX/Y moved (a planet's and a template's,
; 11.7). AL = it. Clobbers AX, BX, DX
r3_pangle:
    mov ax, [r3_sc + RRSC_BD + RRSB_NIGHTX]     ; THE LIGHT'S ANGLE (nx, ny
    cmp ax, [r3_pkn]                ; together: a word)
    je .ak
    mov [r3_pkn], ax
    push cx
    push si
    push di
    mov al, [r3_sc + RRSC_BD + RRSB_NIGHTX]
    cbw
    mov si, ax                      ; SI = s = nx
    mov al, [r3_sc + RRSC_BD + RRSB_NIGHTY]
    cbw
    mov di, ax                      ; DI = c = ny
    mov ax, si
    cwd
    xor ax, dx
    sub ax, dx
    mov cx, ax                      ; CX = |s|
    mov ax, di
    cwd
    xor ax, dx
    sub ax, dx
    mov bx, ax                      ; BX = |c|
    xor dx, dx                      ; DX: 1 past the octant
    mov ax, cx
    cmp cx, bx                      ; |s| <= |c|: atan(|s| / |c|); else 64 -
    jbe .o1                         ; atan(|c| / |s|)
    xchg ax, bx
    inc dx
.o1:
    push dx
    or bx, bx                       ; (0, 0): 0 (|s| <= 127: << 6 fits a word)
    jz .o2
    mov cl, 6
    shl ax, cl
    mov dx, bx                      ; ROUNDED: + the divisor / 2 (floored,
    shr dx, 1                       ; the turn steps two sub-steps a frame
    add ax, dx                      ; at 2.5 degrees - REGULUS-SPEC 17.9)
    xor dx, dx
    div bx                          ; 0..64
    mov bx, rr_datan
    xlat
.o2:
    pop dx
    or dx, dx
    jz .o4
    neg al
    add al, 64
.o4:
    or di, di                       ; c < 0: 128 - a
    jns .o5
    neg al
    add al, 128
.o5:
    or si, si                       ; s < 0: -a
    jns .o6
    neg al
.o6:
    mov [r3_pang], al
    pop di
    pop si
    pop cx
.ak:
    mov al, [r3_pang]
    ret
r3_pverts.ak:
    mov al, [r3_pang]               ; (a N) >> 4 = 16 k_s + d
    mul cl
    shr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mov bl, al
    and bl, 15
    mov cl, 4
    shr ax, cl
    mov [r3_pks], ax                ; k_s
    xor bh, bh                      ; BX = d
    mov ax, [di + 4]                ; THE QUARTER (planet_quarter): made when
    cmp ax, [r3_pkrx]               ; rx, ry or d moved
    jne .k
    mov ax, [di + 6]
    cmp ax, [r3_pkry]
    jne .k
    cmp bx, [r3_pkd]
    je .c0
.k:
    mov ax, [di + 4]
    mov [r3_pkrx], ax
    mov ax, [di + 6]
    mov [r3_pkry], ax
    mov [r3_pkd], bx
    shl bx, 1                       ; BX -> SINQ[d] (j = 16 i + d, then by 16
    mov ax, [r3_dq2]                ; a vertex), SI -> SINQ[N Q / 4 - d]
    mov cl, 4
    shl ax, cl                      ; (2 N Q / 4 bytes)
    sub ax, bx
    add bx, si
    add si, ax
    push di
    mov ax, [r3_pkrx]               ; CX = 0 when rx = ry: then D = A and
    sub ax, [r3_pkry]               ; C = B, two MULs a vertex, not four
    mov cx, ax
    xor di, di                      ; i (x 2)
.q:
    mov ax, [bx]
    mul word [r3_pkrx]              ; A = (SINQ[j] rx) >> 4
    R3SHR4
    mov [r3_pqa + di], ax
    jcxz .qd
    mov ax, [bx]
    mul word [r3_pkry]              ; D = (SINQ[j] ry) >> 4
    R3SHR4
.qd:
    mov [r3_pqd + di], ax
    mov ax, [si]
    mul word [r3_pkry]              ; B = (SINQ[NQ/4 - j] ry) >> 4
    R3SHR4
    mov [r3_pqb + di], ax
    jcxz .qc
    mov ax, [si]
    mul word [r3_pkrx]              ; C = (SINQ[NQ/4 - j] rx) >> 4
    R3SHR4
.qc:
    mov [r3_pqc + di], ax
    add bx, 2 * RR_DISC_Q
    sub si, 2 * RR_DISC_Q
    inc di
    inc di
    cmp di, [r3_dq2]
    jb .q
    pop di
.c0:
    mov ax, [di]                    ; the core: clamp-free when the disc is
    mov dx, ax                      ; R3_NCM inside both sides
    sub ax, [di + 4]
    add dx, [di + 4]
    mov byte [r3_dcore], 0
    cmp ax, R3_NCM
    jl .c
    mov ax, [r3_w]
    sub ax, R3_NCM
    cmp dx, ax
    jg .c
    inc byte [r3_dcore]
.c:
    mov ax, [di]
    mov cl, 4
    shl ax, cl
    add ax, 8
    mov [r3_dcx16], ax              ; cxp * 16 + 8
    mov ax, [di + 2]
    mov [r3_dcyp], ax
    mov di, r3_dvb                  ; vertex k = 0 .. N - 1 (planet_SC), a
    xor bx, bx                      ; quadrant u at a time, then the centre
.e0:                                ; u 0: (A, B)
    mov ax, [r3_pqa + bx]
    mov dx, [r3_pqb + bx]
    call r3_dvtx
    inc bx
    inc bx
    cmp bx, [r3_dq2]
    jb .e0
    xor bx, bx
.e1:                                ; u 1: (C, -D)
    mov ax, [r3_pqc + bx]
    mov dx, [r3_pqd + bx]
    neg dx
    call r3_dvtx
    inc bx
    inc bx
    cmp bx, [r3_dq2]
    jb .e1
    xor bx, bx
.e2:                                ; u 2: (-A, -B)
    mov ax, [r3_pqa + bx]
    neg ax
    mov dx, [r3_pqb + bx]
    neg dx
    call r3_dvtx
    inc bx
    inc bx
    cmp bx, [r3_dq2]
    jb .e2
    xor bx, bx
.e3:                                ; u 3: (-C, D)
    mov ax, [r3_pqc + bx]
    neg ax
    mov dx, [r3_pqd + bx]
    call r3_dvtx
    inc bx
    inc bx
    cmp bx, [r3_dq2]
    jb .e3
    xor ax, ax
    xor dx, dx
    jmp r3_dvtx

; =============================================================================
; THE TEMPLATE KINDS (REGULUS-SPEC 11.7; rrrender.draw_template): one
; interpreter over a kind's op list (tools/rrbdtpl.py's bytes, rr_bdtv and
; rr_bdtp out of rrtables.inc). Blob 0's disc (r3_bg) places and scales it,
; the record's night turns it: (s, c) of its angle (r3_pangle) out of the
; quarter table rr_dsinq16, and once a frame A = c rx, B = s rx, C = -s ry,
; D = c ry; a point (a, b) is then Sx = (a A + b B + 512) SAR 10, Sy = (a C +
; b D + 512) SAR 10 (r3_tpt: four IMULs, 32-bit sums). The ops: POLY (its
; corners into r3_dvb, r3_dpoly), DISC (r3_ddisc at its own geometry,
; r3_tsub), PLAN (r3_pverts there, the two halves straight to r3_phalf.ink:
; never skipped - a template's planet is not the first thing in the box),
; LINE (R3_LINE in the ink's DOT colour, as the sun's flare: whole under
; the interlace). RRSF_FACET picks the ops masked RR_TPL_FAST.
; =============================================================================
; r3_tset - a template's frame: A..D of the night's angle and the disc's
; radii, the ops' mask; SI -> its op list. Clobbers AX, BX, CX, DX
r3_tset:
    call r3_pangle                  ; AL = the night's angle (256 a turn)
    mov bl, al
    call r3_tsin
    mov cx, ax                      ; CX = s
    mov bl, [r3_pang]
    add bl, 64
    call r3_tsin                    ; AX = c
    push ax
    imul word [r3_bg + 4]
    mov [r3_tA], ax                 ; A = c rx
    pop ax
    imul word [r3_bg + 6]
    mov [r3_tD], ax                 ; D = c ry
    mov ax, cx
    imul word [r3_bg + 4]
    mov [r3_tB], ax                 ; B = s rx
    mov ax, cx
    neg ax
    imul word [r3_bg + 6]
    mov [r3_tC], ax                 ; C = -s ry
    mov al, RR_TPL_FULL             ; FAST BACKDROPS (5.3): the FAST ops
    test byte [r3_sc + RRSC_FLAGS], RRSF_FACET
    jz .m
    mov al, RR_TPL_FAST
.m:
    mov [r3_tmask], al
    mov bl, [r3_bdk]                ; the op list: the kind's first, its
    sub bl, RRBD_TPL0               ; RRSB_VARIANT (past its count: the last)
    xor bh, bh
    shl bx, 1
    mov ax, [rr_bdtv + bx]          ; AL = the first, AH = the count
    dec ah
    cmp ah, [r3_sc + RRSC_BD + RRSB_VARIANT]
    jbe .v
    mov ah, [r3_sc + RRSC_BD + RRSB_VARIANT]
.v:
    add al, ah
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov si, [rr_bdtp + bx]
    ret

; r3_tbox - a template's BOX (rrrender.tpl_box): the least and the most of
; every point its selected ops turn (a POLY's corners, a LINE's ends, a
; DISC's or a PLAN's centre less and plus 16 times its radii), in 1/16 pixel
; from the disc's centre (r3_tr), each to its pixel, R3_DMARGIN more each
; way across and a row more below. Every point is turned HERE (r3_tpt: four
; IMULs) and kept in r3_tpc for r3_tpl, which turns none again - and the
; points and r3_tr stand from frame to frame while the kind, the variant,
; the mask, the night's angle and the radii are the same (r3_tpk): a
; template that slides across the view is turned once. -> AX, BX, CX, DX =
; x0, r0, x1, r1 in view pixels, the far ends exclusive (7FFFh.., 8000h..:
; nothing drawn). Clobbers SI, DI
%macro R3TACC 0                     ; AX, DX = a point: into r3_tr
    cmp ax, [r3_tr]
    jge %%a
    mov [r3_tr], ax
%%a:
    cmp ax, [r3_tr + 4]
    jle %%b
    mov [r3_tr + 4], ax
%%b:
    cmp dx, [r3_tr + 2]
    jge %%c
    mov [r3_tr + 2], dx
%%c:
    cmp dx, [r3_tr + 6]
    jle %%d
    mov [r3_tr + 6], dx
%%d:
%endmacro
r3_tbox:
    mov ax, [r3_bg]                 ; THE POLYS' CORE: clamp-free when the
    mov dx, ax                      ; disc and a pixel are R3_NCM inside
    sub ax, [r3_bg + 4]             ; both sides (as r3_dverts' rule) - by
    add dx, [r3_bg + 4]             ; where the disc is, so every frame
    mov byte [r3_tcore], 0
    cmp ax, R3_NCM + 1
    jl .c
    mov ax, [r3_w]
    sub ax, R3_NCM + 1
    cmp dx, ax
    jg .c
    inc byte [r3_tcore]
.c:
    call r3_pangle                  ; AL = the night's angle
    mov ah, [r3_sc + RRSC_FLAGS]
    and ah, RRSF_FACET
    mov bl, [r3_bdk]
    mov bh, [r3_sc + RRSC_BD + RRSB_VARIANT]
    mov cx, [r3_bg + 4]
    mov dx, [r3_bg + 6]
    cmp ax, [r3_tpk]               ; THE SAME TEMPLATE TURNED THE SAME: its
    jne .new                        ; points and their box stand
    cmp bx, [r3_tpk + 2]
    jne .new
    cmp cx, [r3_tpk + 4]
    jne .new
    cmp dx, [r3_tpk + 6]
    jne .new
    jmp .box
.new:
    mov [r3_tpk], ax
    mov [r3_tpk + 2], bx
    mov [r3_tpk + 4], cx
    mov [r3_tpk + 6], dx
    call r3_tset
    mov [r3_tops], si
    mov ax, 7FFFh
    mov [r3_tr], ax
    mov [r3_tr + 2], ax
    inc ax
    mov [r3_tr + 4], ax
    mov [r3_tr + 6], ax
    mov di, r3_tpc
.op:
    lodsb
    or al, al
    jz .box
    mov ah, al
    and ah, 15
    test al, [r3_tmask]
    jnz .do
    call r3_tskip
    jmp short .op
.do:
    cmp ah, RR_TPL_POLY
    je .poly
    inc si                          ; (an ink)
    mov cx, 2
    cmp ah, RR_TPL_LINE             ; a LINE: its two ends, as a POLY's corners
    je .pv
    cmp ah, RR_TPL_DISC             ; DISC (an ink) or PLAN (two): the centre,
    je .d1                          ; the radii (r rx + 32) >> 6 as r3_tsub's
    inc si
.d1:
    call r3_tpt
    mov [di], ax
    mov [di + 2], dx
    add di, 4
    push ax
    push dx
    lodsb
    mov bl, al
    mov cl, 6
    mul byte [r3_bg + 4]
    add ax, 32
    shr ax, cl
    xchg ax, bx                     ; BX = its rx, AL = r
    mul byte [r3_bg + 6]
    add ax, 32
    shr ax, cl                      ; AX = its ry
    pop dx                          ; DX = Sy
    pop cx                          ; CX = Sx
    or ax, ax                       ; (under a pixel: not drawn)
    jz .op
    or bx, bx
    jz .op
    shl ax, 1                       ; 16 times each
    shl ax, 1
    shl ax, 1
    shl ax, 1
    shl bx, 1
    shl bx, 1
    shl bx, 1
    shl bx, 1
    push ax
    mov ax, cx
    sub ax, bx
    cmp ax, [r3_tr]
    jge .d2
    mov [r3_tr], ax
.d2:
    add cx, bx
    cmp cx, [r3_tr + 4]
    jle .d3
    mov [r3_tr + 4], cx
.d3:
    pop bx
    mov ax, dx
    sub ax, bx
    cmp ax, [r3_tr + 2]
    jge .d4
    mov [r3_tr + 2], ax
.d4:
    add dx, bx
    cmp dx, [r3_tr + 6]
    jle .d5
    mov [r3_tr + 6], dx
.d5:
    jmp .op
.poly:
    lodsw                           ; (the ink, n: AH)
    mov cl, ah
    xor ch, ch
.pv:
    push cx
    call r3_tpt
    pop cx
    mov [di], ax
    mov [di + 2], dx
    add di, 4
    R3TACC
    loop .pv
    jmp .op
.box:
    mov ax, [r3_tr]
    cmp ax, 7FFFh
    je .none
    mov cl, 4
    add ax, 8
    sar ax, cl
    add ax, [r3_bg]
    sub ax, R3_DMARGIN
    mov bx, [r3_tr + 2]
    add bx, 8
    sar bx, cl
    add bx, [r3_bg + 2]
    mov dx, [r3_tr + 6]
    add dx, 8
    sar dx, cl
    add dx, [r3_bg + 2]
    inc dx
    mov di, [r3_tr + 4]
    add di, 8
    sar di, cl
    add di, [r3_bg]
    add di, R3_DMARGIN
    mov cx, di
    ret
.none:
    mov bx, ax
    mov cx, 8000h
    mov dx, cx
    ret
; r3_tskip - an op that is not this mask's: AH = its op, SI past its first
; byte -> SI past it. Clobbers AX
r3_tskip:
    cmp ah, RR_TPL_POLY
    jne .s1
    lodsw                           ; (ink, n: AH)
    mov al, ah
    xor ah, ah
    shl ax, 1
    add si, ax
    ret
.s1:
    add si, 4                       ; DISC: 4, PLAN and LINE: 5
    cmp ah, RR_TPL_DISC
    je .r
    inc si
.r:
    ret

r3_tpl:
    cmp word [r3_bg + 6], 0
    jne .go
    ret
.go:
    mov word [r3_tcp], r3_tpc       ; (every point as r3_tbox turned it, in
    mov si, [r3_tops]               ; the order it met them: this frame's
.op:                                ; r3_bdprep came through it)
    lodsb
    or al, al
    jz .x
    mov ah, al
    and ah, 15
    test al, [r3_tmask]
    jnz .do
    call r3_tskip                   ; NOT THIS VARIANT'S: skipped
    jmp short .op
.x:
    ret
.do:
    cmp ah, RR_TPL_DISC
    je .disc
    cmp ah, RR_TPL_PLAN
    je .plan
    cmp ah, RR_TPL_LINE
    je .line
    lodsw                           ; POLY: AL = the ink, AH = n
    mov [r3_tink], al
    mov [r3_tn], ah
    mov ax, [r3_bg]                 ; (r3_dvtx's centre: a disc's may have
    mov cl, 4                       ; moved it)
    shl ax, cl
    add ax, 8
    mov [r3_dcx16], ax
    mov ax, [r3_bg + 2]
    mov [r3_dcyp], ax
    mov di, r3_dvb
    mov cl, [r3_tn]
.pv:
    push cx
    call r3_tptc
    neg ax
    neg dx
    call r3_dvtx                    ; x16 + 8 = cxp * 16 + 8 + Sx, row =
    pop cx                          ; cyp + ((Sy + 8) SAR 4)
    dec cl
    jnz .pv
    mov [r3_tsi], si
    mov al, [r3_tcore]
    mov [r3_dcore], al
    mov al, [r3_tink]
    mov cl, [r3_tn]
    xor ch, ch
    mov si, r3_dix
    call r3_dpoly
.nx:
    mov si, [r3_tsi]
    jmp .op
.disc:
    lodsb
    mov [r3_tink], al
    call r3_tsub
    mov [r3_tsi], si
    jc .nx
    mov di, r3_tg
    mov al, [r3_tink]
    call r3_ddisc
    jmp .nx
.plan:
    lodsw
    mov [r3_tink], ax               ; the lit ink, the night's
    call r3_tsub
    mov [r3_tsi], si
    jc .nx
    mov di, r3_tg
    call r3_pverts
    mov ax, [r3_pks]                ; the lit half from k_s - N/4
    mov cx, [r3_dq2]
    shr cx, 1
    sub ax, cx
    mov dl, [r3_tink]
    call r3_phalf.ink
    mov ax, [r3_pks]                ; the night half from k_s + N/4
    mov cx, [r3_dq2]
    shr cx, 1
    add ax, cx
    mov dl, [r3_tink + 1]
    call r3_phalf.ink
    jmp .nx
.line:
    lodsb
    mov bl, al
    xor bh, bh
    mov al, [r3_dsol + bx]
    mov [r3_lsol], al
    call r3_tpx
    push ax
    push dx
    call r3_tpx
    mov [r3_tsi], si
    mov cx, ax
    pop bx
    pop ax
    mov es, [r3_dseg]
    mov word [r3_lbq], r3_lbpt      ; (r3_line records its points: unused)
    mov word [r3_lfdst], r3_dvb     ; ...and a page's unrolled walk RECKONS
    mov word [r3_lfcnt], r3_dvb + V_SIZE * (16 + 1 + 8) - 1   ; its pieces
    call R3_LINE                    ; (r3_lapc): into r3_dvb, free between
    jmp .nx                         ; ops - never r3_lndraw's stale slots

; r3_tsin - BL = an angle, 256 a turn: AX = its sine, 256 = 1, out of the
; quarter table rr_dsinq16 (rrrender.tpl_sin). Clobbers BX
r3_tsin:
    mov al, bl
    and bx, 63
    shl bx, 1
    test al, 64
    jz .a
    neg bx
    add bx, 128                     ; (64 - j) words
.a:
    mov bx, [rr_dsinq16 + bx]
    test al, 128
    jz .b
    neg bx
.b:
    mov ax, bx
    ret

; r3_tpt - SI -> a template point (a, b): AX = Sx, DX = Sy (1/16 pixel from
; the centre), SI += 2. Clobbers BX, CX
r3_tpt:
    lodsb
    cbw
    mov cx, ax                      ; CX = a
    lodsb
    cbw
    mov bx, ax                      ; BX = b
    imul word [r3_tD]               ; Sy = (a C + b D + 512) SAR 10
    mov [r3_tq], ax
    mov [r3_tq + 2], dx
    mov ax, cx
    imul word [r3_tC]
    call .sh
    push ax
    mov ax, bx                      ; Sx = (a A + b B + 512) SAR 10
    imul word [r3_tB]
    mov [r3_tq], ax
    mov [r3_tq + 2], dx
    mov ax, cx
    imul word [r3_tA]
    call .sh
    pop dx
    ret
.sh:                                ; DX:AX + the other product + 512, SAR
    add ax, [r3_tq]                 ; 10 (the sum's bits 8-23 a word, SAR 2:
    adc dx, [r3_tq + 2]             ; |sum| < 2^22)
    add ax, 512
    adc dx, 0
    mov al, ah
    mov ah, dl
    sar ax, 1
    sar ax, 1
    ret

; r3_tptc - r3_tpt's answer as r3_tbox kept it: SI -> the point (SI += 2),
; AX = Sx, DX = Sy. Clobbers BX
r3_tptc:
    mov bx, [r3_tcp]
    mov ax, [bx]
    mov dx, [bx + 2]
    add bx, 4
    mov [r3_tcp], bx
    inc si
    inc si
    ret

; r3_tpx - a kept point (r3_tptc) to a pixel: AX = cxp + ((Sx + 8) SAR 4), DX = cyp + ((Sy +
; 8) SAR 4). Clobbers BX, CX
r3_tpx:
    call r3_tptc
.px:
    mov cl, 4
    add ax, 8
    sar ax, cl
    add ax, [r3_bg]
    add dx, 8
    sar dx, cl
    add dx, [r3_bg + 2]
    ret

; r3_tsub - SI -> a DISC or PLAN op's (a, b, r): its geometry into r3_tg
; (rrrender.tpl_sub: the centre to the pixel, the radii (r rx + 32) >> 6);
; CF = 1 when a radius is under a pixel. SI += 3. Clobbers AX, BX, CX, DX
r3_tsub:
    call r3_tpx
    mov [r3_tg], ax
    mov [r3_tg + 2], dx
    lodsb
    mov bl, al
    mov cl, 6
    mul byte [r3_bg + 4]            ; (rx <= R3_DRMAX: a byte)
    add ax, 32
    shr ax, cl
    mov [r3_tg + 4], ax
    mov al, bl
    mul byte [r3_bg + 6]
    add ax, 32
    shr ax, cl
    mov [r3_tg + 6], ax
    cmp ax, 1                       ; (CF: ry < 1)
    jb .r
    cmp word [r3_tg + 4], 1
.r:
    ret
r3_lnprep:
    mov al, [r3_sc + RRSC_NLINE]
    cmp al, RRSC_MAXLINE
    jbe .n
    mov al, RRSC_MAXLINE
.n:
    mov [r3_nln], al
    ret

r3_lndraw:
    mov cl, [r3_nln]
    xor ch, ch
    jcxz .x0
    jmp short .go
.x0:
    ret
.go:
    mov si, r3_sc + RRSC_LINE
    mov di, [r3_lpc]
    mov bx, [r3_lnc]
.l:
    push cx
    push si
    push di
    push bx
    mov [r3_lfdst], di              ; (the unrolled walks reckon their
    mov [r3_lfcnt], bx              ; pieces: r3_lapc)
    mov byte [r3_lfast], 0
    mov word [r3_lbq], r3_lbpt
    mov bl, [si + 8]
    xor bh, bh
    mov al, [r3_dsol + bx]
    mov [r3_lsol], al
    mov ax, [si]
    mov bx, [si + 2]
    mov cx, [si + 4]
    mov dx, [si + 6]
    call R3_LINE
    pop bx                          ; BX -> its count, DI -> its boxes
    pop di
    push di
    cmp byte [r3_lfast], 0
    jne .pd
    ; the boundary points -> the pieces
    mov si, r3_lbpt
    mov byte [bx], 0
.pc:
    xor ax, ax
    mov [di], ax
    mov [di + 2], ax
    mov ax, [si]                    ; x: min .. max + 1
    mov cx, [si + 4]
    cmp ax, cx
    jle .a
    xchg ax, cx
.a:
    inc cx
    push bx
    mov bx, [si + 2]                ; y: min .. max + 1
    mov dx, [si + 6]
    cmp bx, dx
    jle .b
    xchg bx, dx
.b:
    inc dx
    call r3_pxbox
    pop bx
    inc byte [bx]
    add si, 4
    add di, 4
    lea ax, [si + 4]
    cmp ax, [r3_lbq]
    jb .pc
.pd:
    pop di
    pop si
    pop cx
    add si, RRSC_LINESZ
    add di, R3_LMAXP * 4
    inc bx
    dec cx
    jz .x
    jmp .l
.x:
    ret

; =============================================================================
; THE EXTENSION (REGULUS-SPEC 11.1, 11.3): a hit FLASH and the MARKS. Nothing
; here runs in a frame whose packet has neither: r3_draw's one test (the
; door) jumps to r3_xtra, which copies them and patches two CALLs - the mesh
; loop's to r3_drawfx (a flash), the lines' to r3_lndrawx - and r3_lndrawx,
; which every frame reaches after the meshes, puts both back. A mark's
; piece is a line's (after the lines', r3_nln), so last frame's are erased
; and listed with the lines' on every page and in every frame, with no test.
; =============================================================================
r3_xtra:                            ; ES = SCENE
    mov ax, [es:RRSC_FLASH]
    mov [r3_fl], ax
    mov al, [es:RRSC_NMARK]
    cmp al, RRSC_MAXMARK
    jbe .m
    mov al, RRSC_MAXMARK
.m:
    mov [r3_nmk], al
    mov ah, RRSM_SIZE
    mul ah
    mov cx, ax
    mov si, RRSC_MARK
    mov di, r3_mk
    push ds                         ; DS = SCENE, ES = ours for the copy
    push es
    pop ds
    pop es
    rep movsb
    push ds
    push es
    pop ds
    pop es
    mov byte [r3_nfd], 0            ; the DEBRIS FIELDS (12.10.7), read
    test byte [r3_sc + RRSC_FLAGS], RRSF_FIELD  ; under their flag alone
    jz .nd
    mov al, [es:RRSC_NFIELD]
    cmp al, RRSC_MAXFIELD
    jbe .d
    mov al, RRSC_MAXFIELD
.d:
    mov [r3_nfd], al
    cbw                             ; the fields there: n x 7 words
    mov cx, ax
    shl cx, 1
    shl cx, 1
    shl cx, 1
    sub cx, ax
%if RRSFD_SIZE != 14
 %error "r3_xtra copies a field as 7 words"
%endif
    mov si, RRSC_FIELD
    mov di, r3_fd
    push ds
    push es
    pop ds
    pop es
    rep movsw
    push ds
    push es
    pop ds
    pop es
.nd:
    cmp word [r3_fl], 0
    je .nf
    mov word [..@r3_mcall - 2], r3_drawfx - ..@r3_mcall
.nf:
    mov word [..@r3_lcall - 2], r3_lndrawx - ..@r3_lcall
    jmp ..@r3_xret

; r3_drawfx - r3_drawobj for an object that may FLASH: BX = its record; its
; packet index is its place in r3_obj. A flashing one is drawn with the ink
; sites patched (every visible face FLASH_INK, rrrender.draw_mesh) and put back
r3_drawfx:
    mov al, [r3_fl]
    cmp bx, r3_obj
    je .i
    mov al, [r3_fl + 1]
.i:
    cmp byte [r3_skon], 0            ; under RRSF_SHIP the flash is the face
    je .nk                          ; hook's (r3_skface: the record keeps the
    jmp r3_skobjf                    ; TRUE inks), not the ink sites'
.nk:
    or al, al
    jnz .f
    jmp r3_drawobj
.f:
    mov word [..@r3_fka], 07B4h     ; mov ah, 7 (FLASH_INK's shade)
    mov word [..@r3_fka + 2], 9090h
    mov word [..@r3_fkb], 00B0h     ; mov al, 0 (its material, hull)
    call r3_drawobj
    mov ax, [r3_fsv]
    mov [..@r3_fka], ax
    mov ax, [r3_fsv + 2]
    mov [..@r3_fka + 2], ax
    mov ax, [r3_fsv + 4]
    mov [..@r3_fkb], ax
    ret

; r3_lndrawx - the lines, then the marks; both CALLs put back
r3_lndrawx:
    mov word [..@r3_mcall - 2], r3_drawobj - ..@r3_mcall
    mov word [..@r3_lcall - 2], r3_lndraw - ..@r3_lcall
    mov byte [..@r3_xjz], 75h       ; JNZ (a field's packet made it a JMP)
    call r3_lndraw
    cmp byte [r3_nmk], 0
    je .f
    call r3_mkdraw
.f:
    cmp byte [r3_nfd], 0
    jne r3_fddraw
    ret

; r3_mkclamp - AX into -R3_MKTAIL .. R3_MKTAIL
r3_mkclamp:
    cmp ax, R3_MKTAIL
    jle .a
    mov ax, R3_MKTAIL
.a:
    cmp ax, -R3_MKTAIL
    jge .b
    mov ax, -R3_MKTAIL
.b:
    ret

R3_MKTAIL   equ 2                   ; rrrender MARK_TAIL

r3_fdks:    dw 0FFFFh, 0FFFFh, 0FFFFh   ; the seed, inks, n and hot the loop is patched for
r3_fska:    dw 0FFFFh, 0FFFFh       ; the radii, n and run r3_frr was made for
r3_fskb:    dw 0FFFFh               ; the roll and mirror r3_frot was made for
; r3_ftab: a run's bits in a card byte by its first pixel (x & pm): one
; pixel, two, three (cut at the byte's end)
%if R3_FMT == RRF_2BPP
 %assign R3_FB 2
%else
 %assign R3_FB 1
%endif
R3_FTDOT    equ 0
r3_ftab:
%assign R3FT_L 1
%rep 3
 %assign R3FT_P 0
 %rep 8
  %assign R3FT_M 0
  %assign R3FT_Q R3FT_P
  %rep R3FT_L
   %if R3FT_Q * R3_FB < 8
    %assign R3FT_M R3FT_M | (((1 << R3_FB) - 1) << (8 - R3_FB * (R3FT_Q + 1)))
   %endif
   %assign R3FT_Q R3FT_Q + 1
  %endrep
    db R3FT_M
  %assign R3FT_P R3FT_P + 1
 %endrep
 %assign R3FT_L R3FT_L + 1
%endrep
r3_ftb:     db R3_FTDOT + 16, R3_FTDOT + 8, R3_FTDOT, R3_FTDOT + 8  ; TUMBLE 3, 2, 1, 2
; rrrender FIELD_POLAR (its selfcheck reads this): a point is (flags, r,
; a) - plate 80h | shard 40h | phase 20h | ember 10h, r 0..127 of the unit
; disc, a 0..255 a turn from the view's right toward its up
r3_fpts:
    db 080h, 026h, 0F3h, 040h, 006h, 060h, 030h, 01Ch, 0A0h, 060h, 014h, 0F8h, 000h, 026h, 04Dh, 080h
    db 006h, 0A0h, 020h, 014h, 0F8h, 060h, 075h, 044h, 000h, 01Eh, 090h, 010h, 00Dh, 0F3h, 0A0h, 006h
    db 060h, 060h, 011h, 0A0h, 000h, 03Bh, 0ECh, 040h, 024h, 03Bh, 020h, 006h, 0A0h, 060h, 00Dh, 0F3h
    db 080h, 024h, 03Bh, 040h, 00Dh, 08Dh, 030h, 022h, 0D9h, 060h, 03Bh, 02Ch, 000h, 034h, 07Dh, 080h
    db 028h, 0E0h, 020h, 00Dh, 033h, 060h, 06Dh, 07Bh, 000h, 01Eh, 0D0h, 010h, 022h, 027h, 0A0h, 024h
    db 07Bh, 060h, 03Bh, 0D4h, 000h, 017h, 016h, 040h, 03Fh, 073h, 020h, 01Ch, 0C6h, 060h, 011h, 020h

; rrrender FIELD_COS: 127 cos(2 pi k / 256) - MADE at the first INIT from
; the sine (r3_tgen, REGULUS-SPEC 11.4.1)
r3_fcos:
    times 256 db 0

; THE PLATES (rrrender field_plate_masks, its selfcheck reads these): four
; shapes of R3_FPLR rows, a row the card byte's mask by x & pm; r3_fpls the
; four shapes' first masks
%if R3_FMT == RRF_1BPP
R3_FPLR     equ 3
%else
R3_FPLR     equ 2
%endif
r3_fpls:
%assign R3FP_K 0
%rep 4
    dw r3_fplm + R3FP_K * R3_FPLR * (R3_PM + 1)
 %assign R3FP_K R3FP_K + 1
%endrep

; the shapes (rrrender MARK_SHAPES): db spans, db the x extent (from, to),
; db the y extent (from, to: exclusive ends), then (dy, dx0, dx1) a span
r3_mkmsl:   db 2, 0, 2, 0, 2, 0, 0, 2, 1, 0, 2              ; yours: 2x2
r3_mkemsl:  db 2, -1, 2, 0, 2, 0, -1, 2, 1, 0, 1            ; the enemy's
r3_mkfl0:   db 3, -1, 2, -1, 2, -1, 0, 1, 0, -1, 2, 1, 0, 1 ; a flare '+'
r3_mkfl1:   db 1, 0, 1, 0, 1, 0, 0, 1                       ; ...twinkling
r3_mkpip:   db 2, -1, 2, -1, 2, -1, -1, 2, 1, -1, 2   ; THE LEAD PIP (13.7):
                                    ; two 3-pixel bars, the aim point between
                                    ; (two spans: a ring's four cost ~1.5k more)

; r3_lkof - CX = a walk's steps -> [r3_lk] = max(R3_LPIECE, ceil(CX / 8)).
; Keeps every register but AX.
r3_lkof:
    mov ax, cx
    add ax, R3_LMAXP - 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    cmp ax, R3_LPIECE
    jae .k
    mov ax, R3_LPIECE
.k:
    mov [r3_lk], ax
    ret

; r3_lbhv - a horizontal or vertical line's boundary points, reckoned: AX =
; x0, BX = y0, CX = x1, DX = y1 (kept, with every other register) -> r3_lbpt.
r3_lbhv:
    push di
    push bp
    mov di, [r3_lbq]
    mov [di], ax                    ; the start
    mov [di + 2], bx
    cmp bx, dx                      ; BP = the steps
    jne .v
    mov bp, cx
    sub bp, ax
    jmp short .a
.v:
    mov bp, dx
    sub bp, bx
.a:
    jns .p
    neg bp
.p:
    cmp bp, R3_LPIECE               ; one piece: the end, and done
    ja .long
    mov [di + 4], cx
    mov [di + 6], dx
    add di, 8
    mov [r3_lbq], di
    pop bp
    pop di
    ret
.long:
    pop bp
    pop di
r3_lbhvl:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov [r3_lex], cx                ; the end, last
    mov [r3_ley], dx
    mov di, [r3_lbq]
    mov [di], ax                    ; the start
    mov [di + 2], bx
    add di, 4
    xor bp, bp                      ; BP = 0: along x, else along y
    cmp bx, dx
    je .h
    inc bp
    xchg ax, bx                     ; along y: AX = y0, BX = x (fixed),
    mov cx, dx                      ; CX = y1
    jmp short .g
.h:
    mov bx, dx                      ; along x: AX = x0, BX = y, CX = x1
.g:
    mov si, ax                      ; SI = the position
    sub cx, ax                      ; CX = steps, DX = the direction
    mov dx, 1
    jge .d
    neg cx
    neg dx
.d:
    call r3_lkof
.l:
    cmp cx, [r3_lk]                 ; the end inside the next K steps?
    jbe .e
    sub cx, [r3_lk]
    or dx, dx
    js .m
    add si, [r3_lk]
    jmp short .p
.m:
    sub si, [r3_lk]
.p:
    or bp, bp
    jnz .py
    mov [di], si
    mov [di + 2], bx
    jmp short .q
.py:
    mov [di], bx
    mov [di + 2], si
.q:
    add di, 4
    jmp short .l
.e:
    mov ax, [r3_lex]
    mov [di], ax
    mov ax, [r3_ley]
    mov [di + 2], ax
    add di, 4
    mov [r3_lbq], di
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret


; =============================================================================
; data
; =============================================================================
; the formats: db RRF_*, db pixels-a-byte shift, dw the geometry row, dw the
; ink patterns, dw the dot colours
FR_SH       equ 1
FR_GEOM     equ 2
FR_INKS     equ 4
FR_SIZE     equ 6                   ; (the dots: r3_dsol, the build's own)
r3_fmts:                            ; (the build's one format: R3_FMT)
%if R3_FMT == RRF_1BPP
    db RRF_1BPP, 3
    dw rr_geom_herc, rr_ink_herc
%define R3_INKT rr_ink_herc         ; (an ink: its rows 0 and 1, 2 bytes)
r3_dsol     equ rr_dot_herc         ; (each ink's dot colour, a solid byte)
r3_wht      equ rr_wht_herc         ; (r3_kink's cores by ink: clamping,
r3_whf      equ rr_whf_herc         ; clamp-free)
%elif R3_FMT == RRF_2BPP
    db RRF_2BPP, 2
    dw rr_geom_cga, rr_ink_cga
%define R3_INKT rr_ink_cga
r3_dsol     equ rr_dot_cga
r3_wht      equ rr_wht_cga
r3_whf      equ rr_whf_cga
%else
    db RRF_PLANAR16, 3              ; VP's mode 0Dh: the hidden page (rr3dp.inc)
    dw rr_geom_planar16, 0          ; (an ink is a byte: r3p_patch)
r3_dsol     equ rr_ink_p16          ; (the dot: the colour itself)
%endif
    db 0

%if R3_P16
; a VGA's mode 0Dh and an EGA's cores (one phase: a colour has no row
; pattern; r3_lace aims an odd row's entry at the core's skip while an
; interlaced backdrop is drawn, 11.3.1) and pattern patchers, copied to
; r3_cvtt / r3_patv at the mode set
r3_cvtv:    times 2 dw r3p_vclip
            times 2 dw r3p_vfree
            dw r3p_patch, r3p_patch
r3_cvte:    times 2 dw r3p_eclip
            times 2 dw r3p_efree
            dw r3p_patch, r3p_patch
%else
; the cores' phases (core * 2 + row & 1) and pattern patchers (core)
r3_cvt:     dw r3c_clip.p0, r3c_clip.p1
            dw r3c_free.p0, r3c_free.p1
            dw r3c_cw.p0, r3c_cw.p1     ; (r3_core 2, 3: the WHITE cores)
            dw r3c_fw.p0, r3c_fw.p1
r3_patchv:  dw r3c_clip_patch, r3c_free_patch, r3_kret, r3_kret  ; (WHITE: none)
%endif

r3_mdl:     dw rrmdl_fighter, rrmdl_gunship, rrmdl_raider, rrmdl_station
            dw rrmdl_pod            ; RRMDL_POD (RR_ABI 73)
            dw r3_guest             ; RRMDL_OWN: the guest slot (11.6)
r3_tkat:                            ; the kept discs' tables (r3_ddisc)
 %assign k 0
 %rep R3_TKN
            dw r3_tkb + k * R3_TKSZ
  %assign k k + 1
 %endrep
r3_dix:                             ; a disc's corners in order (x V_SIZE)
%assign k 0
%rep 16
            db k * V_SIZE
 %assign k k + 1
%endrep

r3_conv:    db 0                    ; the models are converted (once a load)
r3_zbox:    dw 0, 0                 ; no box (r3_dirty)
r3_gen:     db 0

; r3_tgen - r3_tabs' body, laid in rr_range's head (rrtables.inc places
; RR_RANGE_HEAD there): the bytes the range table's decode writes LAST, so
; it costs the image nothing once it has run (REGULUS-SPEC 11.4.1). ES = DS,
; DF clear. The tables, in rrtables.py's order (guest_tables is this, step
; for step): RECIP = (65536 / dy + 1) >> 1; SIN's quarter in place and its
; mirror; r3_fcos = (SIN[k + 64] * 127 + 8192) >> 14; then RANGE, last
%macro RR_RANGE_HEAD 0
r3_tgen:
    mov di, rr_recip + 4            ; (RECIP[0], RECIP[1]: the image's zeros)
    mov bx, 2
.r:
    mov dx, 1
    xor ax, ax
    div bx
    inc ax
    shr ax, 1
    stosw
    inc bx
    cmp bx, RR_RECIP_MAX + 1
    jb .r
    mov si, rr_sin + RR_SINQ_S      ; SIN[0..64], in place
    mov di, rr_sin
    mov cx, RR_SINQ_N
    call r3_d2
    mov si, rr_sin + 63 * 2         ; SIN[65..127] = SIN[63..1]
    mov cl, 63
.a:
    mov ax, [si]
    stosw
    dec si
    dec si
    loop .a
    mov si, rr_sin                  ; SIN[128..255] = -SIN[0..127]
    mov cl, 128
.b:
    lodsw
    neg ax
    stosw
    loop .b
    mov si, rr_sin + 64 * 2         ; r3_fcos[k] = (SIN[(k + 64) & 255] * 127
    mov di, r3_fcos                 ; + 8192) >> 14, floored
    mov bx, 127
    mov ch, 1                       ; (CX = 256)
.c:
    lodsw
    imul bx
    add ax, 8192
    adc dx, 0
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    xchg ax, dx
    stosb
    cmp si, rr_sin + 512
    jb .n
    mov si, rr_sin
.n:
    loop .c
    mov si, rr_range + RR_RANGE_S   ; RANGE, in place - over this code
    mov di, rr_range
    mov cx, RR_RANGE_N
    jmp r3_d2
%endmacro
%include "rrtables.inc"             ; GENERATED (build/rrgen/): tools/rrtables.py
%if RRBD_TPL0 != RR_TPL_K0 || RRBD_TPLMAX != RR_TPL_KMAX
 %error "r3_tpl: rrabi's template kinds are not tools/rrbdtpl.py's"
%endif
%define RRINK_FMT R3_FMT            ; (the build's format's inks alone)
%include "rrgeom.inc"
%include "rrmodels.inc"             ; GENERATED: tools/rrmodel.py build --emit
%if rrmdl_gunship - rrmdl_fighter > RRP_GUEST || rrmdl_raider - rrmdl_gunship > RRP_GUEST || rrmdl_station - rrmdl_raider > RRP_GUEST || rrmdl_gunship < rrmdl_fighter || rrmdl_raider < rrmdl_gunship || rrmdl_station < rrmdl_raider
 %error "r3_gload: a built-in ship's blob is the gap to the next (rrmodels.inc's order) and fits the guest slot"
%endif

; THE SITES R3D PATCHES IN ITS OWN IMAGE, as assembled (r3_exit): GENERATED
; by tools/rrsites.py out of the first pass's listing and image, R3_SITES
; on the second pass. A fixed capacity, so both passes lay the image out
; alike (the Makefile; REGULUS-SPEC 7.4). Last in the image: nothing after
; it is a site
%if R3_P16
R3_NSITEB   equ 504                 ; the table's bytes (R3DP's 193 sites: 503)
%else
R3_NSITEB   equ 676                 ; (R3DH's and R3DC's 271 sites: 673, R3DK's less)
%endif

; =============================================================================
; r3_drawobj - BX -> an object's state: its faces, hull by hull, back to
; front (rrrender.draw_mesh). ES = COMPOSE.
; =============================================================================
r3_drawobj:
    cmp byte [bx + O_PP], 0         ; a PERSP object: r3_pdraw patches three
    je r3_drawob0                   ; sites and comes back (11.3.3)
    jmp r3_pdraw
%if R3_P16 == 0
%macro R3KINK 0-1                   ; (r3_kink's body; drawob0's, inline)
 %ifempty %1
    mov bl, al
    xor bh, bh
    shl ah, 1                       ; (twice the core, throughout)
    or ah, [r3_wht + bx]            ; (white: a core of its own, rr_wht_*)
 %else
..@r3_skfh:                          ; (a JMP r3_skface while a ship is RECORDED
    db 88h, 0C3h                    ; or flashes under RRSF_SHIP, r3_skobjf: MOV
    db 30h, 0FFh                    ; BL, AL and XOR BH, BH, their bytes pinned)
    mov ah, [r3_wht + bx]           ; the object's table (rr_wht_* clamping,
%1:                                 ; rr_whf_* not: r3_drawob0 patches it)
 %endif
    cmp ah, [r3_kpc]                ; the edges' stores already this core's?
    je %%k
    mov [r3_kpc], ah
    mov bl, ah
    call [r3_kpv + bx]              ; (ten immediate stores, r3_kp0..3)
    shl bx, 1                       ; ...and its rows' entries
    lea si, [bx + R3_CVT]           ; (BH stays 0)
    mov [r3_cvtp], si
%%k:
    mov bl, ah                      ; the core's patterns already this ink?
    cmp al, [r3_pink + bx]          ; (a WHITE core's patcher is a RET)
    je %%x
    mov [r3_pink + bx], al
    mov si, ax                      ; its pattern: rows 0 and 1, 2 bytes
    and si, 0FFh                    ; at the build's ink table + ink * 2
    shl si, 1
    add si, R3_INKT
    call [R3_PATV + bx]
%%x:
%endmacro
%endif
r3_drawob0:
    mov [r3_pob], bx
    lea ax, [bx + O_VB]
    mov [r3_vb], ax
%if R3_P16
    mov al, [bx + O_NC]             ; the core: 0 clamps x, 1 does not
    call r3_pcore
%else                               ; (r3_kink's, a face: its core by ink,
    mov ax, r3_wht                  ; out of the object's table - clamping
    cmp byte [bx + O_NC], 0         ; or not)
    je .wt
    mov ax, r3_whf
.wt:
    mov [..@r3_kwt - 2], ax
%endif
    ; the multiples: k * zt[i] for |k| <= the level's cull extent, k * lo[i]
    ; for |k| <= 7 (rrmodel's shade normals), word tables
    mov si, [bx + O_LV]
    mov al, [si + 9]
    mov [r3_cext], al
    mov bp, bx                      ; (r3_mult keeps BP: the object; the
%assign r3_k 0                      ; three axes unrolled, every table's
%rep 3                              ; place an immediate)
    mov ax, [ds:bp + O_ZT + 2 * r3_k]
    mov di, r3_zt0 + 62 * r3_k + 15 * 2 ; (31 words a zt table)
    mov cl, [r3_cext]
    xor ch, ch
    call r3_mult
    mov ax, [ds:bp + O_LO + 2 * r3_k]
    mov di, r3_lo0 + 30 * r3_k + 7 * 2  ; (15 words a lo table)
    mov cx, 7
    call r3_mult
 %assign r3_k r3_k + 1
%endrep
    ; every face, once: visible = cn . zt < 0; a visible one's ink, its
    ; shade SHADE[clamp((sn . lo + 2048) >> 6, 0, 63)], into r3_fink (0FFh:
    ; not drawn)
    push ds
    pop es
    mov bx, [r3_pob]
    mov si, [bx + O_HFP]
    mov si, [si]                    ; face 0 (hull 0's first)
    mov di, [bx + O_LV]
    mov cl, [di + 1]
    xor ch, ch
    mov di, r3_fink
.f:
    xor bh, bh
..@r3_fvis:                         ; (JMP r3_pvis for a PERSP object)
    mov bl, [si + 2]
    mov ax, [r3_zt0 + bx]
    mov bl, [si + 3]
    add ax, [r3_zt1 + bx]
    mov bl, [si + 4]
    add ax, [r3_zt2 + bx]
    mov al, 0FFh
    jge .fi
.fv:                                ; (r3_pvis's, a visible face)
    mov bl, [si + 5]
    mov ax, [r3_lo0 + bx]
    mov bl, [si + 6]
    add ax, [r3_lo1 + bx]
    mov bl, [si + 7]
    add ax, [r3_lo2 + bx]
    add ax, 2048
    push cx
    mov cl, 6
    sar ax, cl
    or ax, ax
    jge .s0
    xor ax, ax
.s0:
    cmp ax, 63
    jle .s1
    mov al, 63
.s1:
    mov bl, al
..@r3_fka:                          ; (a FLASH, r3_drawfx: mov ah, 7 / NOPs...
    mov ah, [rr_shade + bx]
..@r3_fkb:                          ; ...and mov al, 0: FLASH_INK, hull 7)
    mov al, [si]                    ; ink = mat * 8 + shade
..@r3_fkc:
%if (..@r3_fkb - ..@r3_fka) != 4 || (..@r3_fkc - ..@r3_fkb) != 2
 %error "r3_drawfx patches a 4-byte mov ah, [rr_shade + bx] and a 2-byte mov al, [si]"
%endif
    mov cl, 3
    shl al, cl
    add al, ah
    pop cx
.fi:
    stosb
    mov al, [si + 1]                ; the next face
    xor ah, ah
    add si, ax
    add si, 8
    loop .f
    ; the hull order: plane k gives bit k = (pn . zt < 0)
..@r3_ford:                         ; (JMP r3_pord for a PERSP object)
    mov bx, [r3_pob]
    mov si, [bx + O_PL]
    mov di, [bx + O_LV]
    mov cl, [di + 3]
    xor ch, ch
    xor dx, dx                      ; DL = bits, DH = 1 << k
    inc dh
    jcxz .po
.pk:
    xor bh, bh
    mov bl, [si]
    mov ax, [r3_zt0 + bx]
    mov bl, [si + 1]
    add ax, [r3_zt1 + bx]
    mov bl, [si + 2]
    add ax, [r3_zt2 + bx]
    jge .pn
    or dl, dh
.pn:
    shl dh, 1
    add si, 3
    loop .pk
.po:
    mov es, [r3_dseg]               ; COMPOSE, or the hidden page
    mov al, dl                      ; SI = the order table: row = bits * 4
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add si, ax
    mov [r3_op], si
    mov byte [r3_oi], 0
.hull:
    mov si, [r3_op]
    mov bl, [r3_oi]
    cmp bl, 4
    jae .x
    inc byte [r3_oi]
    xor bh, bh
    mov bl, [si + bx]
    cmp bl, 0FFh
    je .x
    mov di, [r3_pob]
    mov si, [di + O_HL]
    shl bx, 1
    mov cx, [si + bx]               ; CL = its first face, CH = their count
    mov al, cl
    xor ah, ah
    add ax, r3_fink
    mov cl, ch
    xor ch, ch
    add bx, [di + O_HFP]
    mov si, [bx]                    ; its first face
    xchg ax, bx                     ; BX -> the faces' inks (r3_fink)
    jcxz .hull
.face:                              ; (a face not drawn is register work: the
    mov al, [bx]                    ; count, the ink's place and the face are
    inc bx                          ; on the stack round one that is)
    cmp al, 0FFh
    je .next
    push bx
    push cx
    push si
%if R3_P16
    mov bl, [r3_core]               ; the core's patterns already this ink?
..@r3_skfh:                          ; (a JMP r3_skface while a ship is RECORDED
    db 30h, 0FFh                    ; or flashes under RRSF_SHIP, r3_skobjf: XOR
    db 0D0h, 0E3h                   ; BH, BH and SHL BL, 1, their bytes pinned)
    cmp al, [r3_pink + bx]
    je .pt
    mov [r3_pink + bx], al
    xor ah, ah                      ; its pattern: 4 bytes at r3_inks + ink * 4
    shl ax, 1
    shl ax, 1
    add ax, [r3_inks]
    xchg ax, si
    call [R3_PATV + bx]
.pt:
%else
    R3KINK ..@r3_kwt                ; the object's core for this ink: a WHITE
                                    ; one, or its patterns patched (r3_kink)
%endif
    RR_SNDPOLL                      ; (a face: the sound keeps time, 14.2)
    pop si
    push si
    mov cl, [si + 1]
    xor ch, ch
    add si, 8
    call r3_poly                    ; (r3_ppoly for a PERSP object)
..@r3_pcl:
    pop si
    pop cx
    pop bx
.next:
    mov al, [si + 1]
    xor ah, ah
    add si, ax
    add si, 8
    loop .face
    jmp .hull
.x:
    ret

%if R3_P16 == 0
; r3_kink - AL = a face's ink, AH = 1 for the clamp-free core, 0 the
; clamping one: the core its rows run (bit 0 free, bit 1 WHITE). When it is
; not the one r3_kpc names, the edges' stores and r3_cvtp are switched to
; it. A WHITE ink - every pattern byte FFh (rows 0 and 1; rrtables makes 2
; and 3 repeat them; rr_wht_* flags it) - runs r3c_cw / r3c_fw, which OR the
; spans and carry no pattern; any other has its general core's sites patched
; unless they hold it already (r3_pink). Clobbers AX, BX, SI
r3_kink:
    R3KINK
r3_kret:
    ret
r3_kpc:     db 0                    ; twice the core the edges' stores address
                                    ; (as assembled: r3c_clip's; r3_exit puts it back)
r3_cvtp:    dw R3_CVT               ; ...and its entries (r3_kpc's, put back too)
%macro R3KP 1                       ; a core's ten sites into R3SLOPE l, r and
    mov word [r3_slf0 - 2], %1.lf0 - 1  ; R3SEGEND's stores: straight-line,
    mov word [r3_slf1 - 2], %1.lf1 - 1  ; immediates (rrsites reads them)
    mov word [r3_sli0 - 2], %1.li0 - 1
    mov word [r3_sli1 - 2], %1.li1 - 1
    mov word [r3_srf0 - 2], %1.rf0 - 1
    mov word [r3_srf1 - 2], %1.rf1 - 1
    mov word [r3_sri0 - 2], %1.ri0 - 1
    mov word [r3_sri1 - 2], %1.ri1 - 1
 %if R3_HC
    mov word [r3_sbe0 - 2], %1.be0 - 2
    mov word [r3_sbe1 - 2], %1.be1 - 2
 %else
    mov word [r3_sbe0 - 2], %1.lb0 - 2
    mov word [r3_sbe1 - 2], %1.lb1 - 2
 %endif
    ret
%endmacro
r3_kpv:     dw r3_kp0, r3_kp1, r3_kp2, r3_kp3
r3_kp0:                             ; by r3_kpc: clip, free, WHITE clip, free
    R3KP r3c_clip
r3_kp1:
    R3KP r3c_free
r3_kp2:
    R3KP r3c_cw
r3_kp3:
    R3KP r3c_fw
%endif
r3_lnext:
%if R3_P16 == 0
    push bx                         ; (BX is the right edge's)
%endif
    mov bx, [r3_cl]
.l:
    mov al, [bx]                    ; vertex i: this corner's
    xor ah, ah
    mov di, ax
    inc bx                          ; BX = the next corner
    cmp bx, [r3_fend]
    jb .n
    mov bx, [r3_fi]
.n:
    mov si, [r3_vb]
    add di, si                      ; DI = vertex i
    mov al, [bx]
    add si, ax                      ; SI = vertex j, the next corner's
    mov ax, [si + V_ROW]
    sub ax, [di + V_ROW]            ; dy
    jg .dn
    je .l                           ; level: on round (it ends: r3_poly and
.up:                                ; r3_trec pass no polygon of one row)
%if R3_P16 == 0
    pop bx
%endif
    stc
    ret
.dn:
    mov [r3_cl], bx
    push dx                         ; (DL is the right edge's)
    shl ax, 1
    xchg ax, bx                     ; BX = 2 dy
    mov ax, [si + V_ROW]
    mov [r3_ly1], ax
    mov ax, [si + V_X16]
    sub ax, [di + V_X16]            ; dx16
    shl ax, 1
    shl ax, 1
    shl ax, 1
    imul word [rr_recip + bx]
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1                       ; DX = m
    mov [r3_le + E_DF], dl
    mov al, dh
    cbw
    mov [r3_le + E_DI], ax
%if R3_P16 == 0
    R3SLOPE l                       ; ...and into the core's immediates
%else
    R3PSLOPE l
%endif
    pop dx
    mov ax, [di + V_X16]
    mov dh, al
    mov cl, 4
    shl dh, cl
    sar ax, cl
    mov si, ax
%if R3_P16 == 0
    pop bx
%endif
    clc
    ret

r3_rnext:                           ; (DL is free until it is set)
    mov bx, [r3_cr]
.l:
    mov al, [bx]                    ; vertex i: this corner's
    xor ah, ah
    mov di, ax
    cmp bx, [r3_fi]                 ; BX = the previous corner
    ja .n
    mov bx, [r3_fend]
.n:
    dec bx
    mov bp, [r3_vb]
    add di, bp                      ; DI = vertex i
    mov al, [bx]
    add bp, ax                      ; BP = vertex j, the previous corner's
    mov ax, [ds:bp + V_ROW]
    sub ax, [di + V_ROW]
    jg .dn
    je .l
.up:
    stc
    ret
.dn:
    mov [r3_cr], bx
    push dx                         ; (DH is the left edge's)
    shl ax, 1
    xchg ax, bx
    mov ax, [ds:bp + V_ROW]
    mov [r3_ry1], ax
    mov ax, [ds:bp + V_X16]
    sub ax, [di + V_X16]
    shl ax, 1
    shl ax, 1
    shl ax, 1
    imul word [rr_recip + bx]
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov [r3_re + E_DF], dl
    mov al, dh
    cbw
    mov [r3_re + E_DI], ax
%if R3_P16 == 0
    R3SLOPE r
%else
    R3PSLOPE r
%endif
    pop dx
    mov ax, [di + V_X16]
    mov dl, al
    mov cl, 4
    shl dl, cl
    sar ax, cl
    mov R3RX, ax
    clc
    ret




; r3_ddisc - DI -> a disc's geometry (cxp, cyp, rx, ry), AL = its ink:
; rrrender.draw_disc, the disc's N-gon
r3_ddisc:
    ; A KEPT DISC (REGULUS-PERF-PLAN 3.1). A disc's centre is a whole pixel
    ; and its N-gon's corners are that centre plus offsets its radii and N
    ; alone decide (r3_dverts), so its rows' spans LESS THE CENTRE are the
    ; same wherever it stands: they are made once - the polygon's own edges
    ; walked into a table (r3_trec) - and every frame after is that table
    ; put down at the centre (r3_tdisc), with no corner made, no edge set up
    ; and no segment. THE SAME PIXELS: the rows clip as the polygon's do
    ; (the table skipped above the view, cut below it, each span clamped).
    ; R3_TKN discs are kept, by (rx, ry, N), the oldest replaced; one taller
    ; than R3_TRY is the polygon as before (its rows are the cost, not its
    ; edges).
    mov bx, [di + 6]                ; ry
    cmp bx, R3_TRY
    ja .poly
    cmp word [di + 4], 126          ; (a row's x less the centre is a signed
    ja .poly                        ; byte in the table)
    mov dl, al                      ; DL = the ink
    mov ah, bl                      ; the key: rx | ry << 7 | N's index << 14
    xor al, al                      ; (rx, ry <= 127; never 0: rx >= 1)
    shr ax, 1
    or al, [di + 4]
    cmp bl, [..@r3_dry0]            ; (N by ry: the limits r3_dverts reads -
    jb .k                           ; its immediates, the FACET option's
    or ah, 40h                      ; patches in them)
    cmp bl, [..@r3_dry1]
    jb .k
    xor ah, 0C0h
.k:
    mov bx, di                      ; BX -> the geometry
    push ds
    pop es
    mov di, r3_tkey
    mov cx, R3_TKN
    repne scasw
    jne .rec
    sub di, r3_tkey + 2             ; DI = 2 x its place
.have:
    mov si, [r3_tkat + di]          ; SI -> its table
    mov al, dl
    jmp r3_tdisc
.rec:
    mov di, [r3_tkn]                ; the oldest's place (x 2)
    mov [r3_tkey + di], ax
    lea ax, [di + 2]
    and ax, (R3_TKN - 1) * 2
    mov [r3_tkn], ax
    push dx
    push bx
    push di
    mov ax, [r3_tkat + di]
    mov [r3_trp], ax
    xor ax, ax                      ; the disc at the centre (0, 0)
    mov [r3_tgz], ax
    mov [r3_tgz + 2], ax
    mov ax, [bx + 4]
    mov [r3_tgz + 4], ax
    mov ax, [bx + 6]
    mov [r3_tgz + 6], ax
    mov di, r3_tgz
    call r3_dverts
    call r3_trec
    pop di
    pop bx
    pop dx
    jmp short .have
.poly:
    push ax
    call r3_dverts
    pop ax
    mov cl, [r3_dn]
    xor ch, ch
    mov si, r3_dix
    jmp r3_dpoly

%if R3_P16 == 0                     ; (planar: rr3dp.inc's r3_tdisc)
; r3_tdisc - a KEPT disc put down: SI -> its table (dw the first row less
; cyp, dw the rows, then a row's x1 and x0 less cxp, words), BX -> the
; geometry (cxp, cyp), AL = the ink. The rows above the view are skipped in
; the table, those below it not run; the core (r3c_tab) clamps each span
; and returns to this routine's caller. Interlace is the core's (r3_lace).
r3_tdisc:
    cmp al, [r3_tpink]              ; the core's patterns already this ink?
    je .ik
    mov [r3_tpink], al
    push si
    mov si, ax
    and si, 0FFh
    shl si, 1
    add si, R3_INKT
    call r3c_tab_patch
    pop si
.ik:
    mov es, [r3_dseg]
    mov dx, [bx]                    ; DX = cxp
    lodsw
    add ax, [bx + 2]                ; AX = the first row
    mov cx, ax
    add cx, [si]                    ; CX = the row after the last
    inc si
    inc si
    cmp cx, [r3_h]
    jle .b
    mov cx, [r3_h]
.b:
    or ax, ax
    jns .v
    neg ax                          ; the rows above the view: 2 bytes each
    shl ax, 1
    add si, ax
    xor ax, ax
.v:
    cmp ax, cx
    jge .x
    mov di, cx                      ; (as r3p_seg sets a segment up)
    shl di, 1
    mov di, [r3_rowtab + di]
    R3SEGEND r3c_tab
 %if R3_HC == 0
    mov cx, di
 %endif
    mov di, ax
    shl di, 1
    mov bp, [r3_rowtab + di]
 %if R3_HC == 0
    sub bp, cx
 %endif
    xor cx, cx
    test al, 1
    jnz .odd
    jmp r3c_tab.p0
.odd:
    jmp r3c_tab.p1
.x:
    ret
%endif

; r3_trec - a disc's table made: its N-gon is at r3_dvb round the centre
; (0, 0) (r3_dverts), [r3_trp] -> the table. r3_poly's walk - the same
; chains, the same edges (r3_lnext, r3_rnext), a row's step the cores' -
; with every row's x1 and x0 stored instead of drawn, and no view
r3_trec:
    mov word [r3_vb], r3_dvb
    mov cl, [r3_dn]
    xor ch, ch
    mov si, r3_dix
    mov [r3_fi], si
    mov di, r3_dvb
    mov dx, 7FFFh                   ; DX = the top row
    mov bp, 8000h                   ; BP = the bottom row
    xor bh, bh
.p:
    lodsb
    mov bl, al
    mov ax, [bx + di + V_ROW]
    cmp ax, dx
    jge .p1
    mov dx, ax
    mov [r3_cl], si
.p1:
    cmp ax, bp
    jle .p2
    mov bp, ax
.p2:
    loop .p
    mov [r3_fend], si
    mov di, [r3_trp]
    mov [di], dx                    ; the first row (cyp = 0)
    add di, 4
    mov [r3_trq], di
    mov [r3_ylim], bp
    mov [r3_y], dx
    cmp dx, bp
    je .done
    mov ax, [r3_cl]
    dec ax
    mov [r3_cl], ax                 ; both chains start at the top corner
    mov [r3_cr], ax
    call r3_lnext
    jc .done
    call r3_rnext
    jc .done
.seg:
    mov cx, [r3_ly1]                ; rows to the next event
    cmp cx, [r3_ry1]
    jle .m1
    mov cx, [r3_ry1]
.m1:
    cmp cx, [r3_ylim]
    jle .m2
    mov cx, [r3_ylim]
.m2:
    mov ax, cx
    xchg ax, [r3_y]
    sub cx, ax                      ; CX = rows (> 0)
    mov di, [r3_trq]
.row:
    mov ax, R3RX                    ; x1, x0: the edges as a row reads them,
    mov [di], al                    ; signed bytes
    mov ax, si
    mov [di + 1], al
    inc di
    inc di
    add dh, [r3_le + E_DF]
    adc si, [r3_le + E_DI]
    add dl, [r3_re + E_DF]
    adc R3RX, [r3_re + E_DI]
    loop .row
    mov [r3_trq], di
    mov ax, [r3_y]
    cmp ax, [r3_ylim]
    jge .done
    cmp ax, [r3_ly1]
    jl .r
    call r3_lnext
    jc .done
    mov ax, [r3_y]
.r:
    cmp ax, [r3_ry1]
    jl .seg
    call r3_rnext
    jnc .seg
.done:
    mov ax, [r3_trq]                ; the rows stored
    mov di, [r3_trp]
    sub ax, di
    sub ax, 4
    shr ax, 1
    mov [di + 2], ax
    ret

; =============================================================================
; THE SHIP KEPT (REGULUS-SPEC 11.3.6; rrrender.ship_keep, rule for rule). A
; ship slides across the view far more than it changes shape, and a polygon's
; set-up costs as much as its rows. Under the packet's RRSF_SHIP a mesh drawn
; in full is RECORDED - a face's ink, then each SEGMENT r3p_seg runs: its
; rows, the edges' x and 1/256 and their slopes - and the next frame may
; REPLAY the record at the ship's new centre: no vertex, no cull, no edge;
; the segments put straight into the cores, moved by whole pixels.
;   r3_sktest  (r3_xform, after the eye line) decides: the slot's record is
;             of this model and level, not replayed yet, and each axis's step
;             on the screen within R3_KTHR / ext of the record's
;   r3_skxend  (r3_xform's end) a full draw's extent; a PERSP object: no record
;   r3_skobj   (the mesh loop) replays, or draws in full with the hooks in:
;   r3_skface  (r3_drawob0's face) the record's face; a flash's ink
;   r3_skseg   (r3p_seg) the record's segment
; An option that is off costs a frame nothing (5.4): every door here is a
; patch r3_ilframe makes when a packet first carries the flag (r3_skset).
; =============================================================================
r3_skon:     db 0                    ; RRSF_SHIP: r3_skset's patches are in (as
                                    ; assembled: out - r3_exit puts it back)
r3_sktht:    dw 0FFFFh               ; an axis's step may change R3_KTHR / ext
%assign r3_k 1                      ; (rrrender.ship_thr; ext 0: not asked)
%rep 15
            dw R3_KTHR / r3_k
 %assign r3_k r3_k + 1
%endrep
; r3_skset - AL = RRSF_SHIP or 0: the patches in or out. Clobbers nothing
r3_skset:
    mov [r3_skon], al
    or al, al
    jz .off
    mov word [..@r3_sktc - 2], r3_sktest - ..@r3_sktc
    mov byte [..@r3_skxe], 0E9h
    mov word [..@r3_skxe + 1], r3_skxend - (..@r3_skxe + 3)
%assign r3_k 0
%rep 3                              ; (r3_xform's products: r3_sktest's)
    mov word [..@r3_skx %+ r3_k + 1], r3_skn + 2 * r3_k
    mov word [..@r3_skx %+ r3_k + 3], 02EBh
    mov word [..@r3_sky %+ r3_k + 1], r3_skn + 6 + 2 * r3_k
    mov word [..@r3_sky %+ r3_k + 3], 04EBh
 %assign r3_k r3_k + 1
%endrep
    ret
.off:
%assign r3_k 0
%rep 3
    mov word [..@r3_skx %+ r3_k + 1], r3_tb + 6 * r3_k
    mov word [..@r3_skx %+ r3_k + 3], 0EDF7h    ; IMUL BP
    mov word [..@r3_sky %+ r3_k + 1], r3_tb + 6 * r3_k + 2
    mov word [..@r3_sky %+ r3_k + 3], 02EF7h    ; IMUL WORD [...]
 %assign r3_k r3_k + 1
%endrep
    mov word [..@r3_sktc - 2], r3_turn - ..@r3_sktc
    mov word [..@r3_skxe], 0FF30h
    mov byte [..@r3_skxe + 2], 0D1h
    mov word [..@r3_mcall - 2], r3_drawobj - ..@r3_mcall
    ret

; r3_sktest - r3_turn, and then the question: may this object's kept record
; be put down in its place? No: back into r3_xform, the record's head made
; (K_ST 0 until it is recorded). Yes: K_ST 2, the move in K_DX and K_DY, the
; vertices' extent the record's moved, and r3_xform left for its box (.kbx).
%macro R3KAX 1                      ; axis %1: sx and sy within its threshold
    mov al, [bx + 4 + %1]           ; ext[i]
    xor ah, ah
    shl ax, 1
    xchg ax, si
    mov cx, [r3_sktht + si]
 %if R3_KFIRST == 2
    mov ax, cx                      ; (a record's FIRST replay: twice that)
    and ax, bp
    add cx, ax
 %endif
    mov ax, [r3_skn + 2 * %1]
    sub ax, [di + K_SX + 2 * %1]
    jns %%a
    neg ax
%%a:
    cmp ax, cx
    jbe %%b
    jmp .full
%%b:
    mov ax, [r3_skn + 6 + 2 * %1]
    sub ax, [di + K_SY + 2 * %1]
    jns %%c
    neg ax
%%c:
    cmp ax, cx
    jbe %%d
    jmp .full
%%d:
%endmacro
r3_sktest:
    call r3_turn
    mov di, r3_skr
    cmp byte [r3_oix], 0
    je .s
    add di, R3_KSZ
.s:
    mov bp, [r3_Px]                 ; sx[i] = hi16(B[i].x, Px), sy[i] likewise:
%assign r3_k 0                      ; r3_xform's own, made here first
%rep 3
    mov ax, [r3_tb + 6 * r3_k]
    imul bp
    mov [r3_skn + 2 * r3_k], dx
 %assign r3_k r3_k + 1
%endrep
    mov bp, [r3_Py]
%assign r3_k 0
%rep 3
    mov ax, [r3_tb + 6 * r3_k + 2]
    imul bp
    mov [r3_skn + 6 + 2 * r3_k], dx
 %assign r3_k r3_k + 1
%endrep
    mov al, [di + K_ST]             ; a record (1, or 2: replayed last frame
    dec al                          ; too - a record is replayed for as long
    cmp al, 1                       ; as the mesh stays within the threshold
    jbe .k1                         ; OF THE RECORD, so the error does not add)...
    jmp .full
.k1:
%if R3_KFIRST == 2
    dec al                          ; BP = 0FFFFh for a record not replayed
    cbw                             ; yet (K_ST 1): its FIRST replay allows
    mov bp, ax                      ; R3_KFIRST times the move (rrrender.SHIP_FIRST)
%elif R3_KFIRST != 1
 %error "R3_KFIRST is 1 or 2"
%endif
    mov si, [r3_po]
    mov ax, [si + RRSO_MODEL]       ; ...of this model, level and livery
    cmp ax, [di + K_MW]
    je .k2
    jmp .full
.k2:
    mov bx, [r3_lv]
    R3KAX 0
    R3KAX 1
    R3KAX 2
    mov cl, 4                       ; the move: (c - the record's + 8) >> 4
    mov ax, [r3_cx16]
    sub ax, [di + K_CX]
    add ax, 8
    sar ax, cl
    mov [di + K_DX], ax
    xchg ax, dx                     ; DX = dx
    mov ax, [r3_cy16]
    sub ax, [di + K_CY]
    add ax, 8
    sar ax, cl
    mov [di + K_DY], ax             ; AX = dy
    or ax, ax
    jns .mv
    mov bx, [r3_h]                  ; a record cut by the view's bottom is
    cmp [di + K_EXT + 6], bx        ; not moved up
    jg .full
.mv:
    mov byte [di + K_ST], 2
    mov bx, [di + K_EXT]
    add bx, dx
    mov [r3_pxmin], bx
    mov bx, [di + K_EXT + 4]
    add bx, dx
    mov [r3_pxmax], bx
    mov bx, [di + K_EXT + 2]
    add bx, ax
    mov [r3_rmin], bx
    add ax, [di + K_EXT + 6]
    mov [r3_rmax], ax
    pop ax                          ; (not back into the transform)
    mov si, [r3_pob]
    jmp r3_xform.kbx
.full:
    mov byte [di + K_ST], 0
    mov si, [r3_po]
    mov ax, [si + RRSO_MODEL]
    mov [di + K_MW], ax
    push ds
    pop es
    add di, K_SX
    mov si, r3_skn
    mov cx, 6
    rep movsw
    mov ax, [r3_cx16]
    stosw
    mov ax, [r3_cy16]
    stosw
    ret

; r3_skxend - r3_xform's end, SI -> an object that will be drawn (BL kept):
; one r3_sktest left to be drawn in full takes its vertices' extent and is
; to be RECORDED; a PERSP object has no record
r3_skxend:
    mov di, r3_skr
    cmp si, r3_obj
    je .s
    add di, R3_KSZ
.s:
    cmp byte [si + O_PP], 0
    jne .pp
    cmp byte [di + K_ST], 0
    jne .x
    mov ax, [r3_pxmin]
    mov [di + K_EXT], ax
    mov ax, [r3_rmin]
    mov [di + K_EXT + 2], ax
    mov ax, [r3_pxmax]
    mov [di + K_EXT + 4], ax
    mov ax, [r3_rmax]
    mov [di + K_EXT + 6], ax
    mov byte [di + K_ST], 4
.x:
    xor bh, bh
    shl bx, 1
    jmp ..@r3_skxe + 4
.pp:
    mov byte [di + K_ST], 0
    jmp short .x

; r3_skobj - the mesh loop's r3_drawobj under RRSF_SHIP, BX -> the object;
; r3_skobjf: AL = its flash byte (r3_drawfx). A replayed one is r3_skdraw's;
; one to be recorded is drawn with the segment hook in; either, or a flash,
; with the face hook in
r3_skobj:
    xor al, al
r3_skobjf:
    mov [r3_skfi], al
    mov di, r3_skr
    cmp bx, r3_obj
    je .s
    add di, R3_KSZ
.s:
    mov ah, [di + K_ST]
    cmp ah, 2
    jne .full
    jmp r3_skdraw
.full:
    mov word [r3_skrec], 0           ; (r3_skrec and r3_skov)
    cmp ah, 4
    jne .nr
    mov [r3_skrp], di
    lea dx, [di + K_BUF]
    mov [r3_skq], dx
    add dx, R3_KBUF - R3_KSSZ - R3_KFSZ ; (the last place a segment and the end fit)
    mov [r3_skqe], dx
    inc byte [r3_skrec]
    mov byte [..@r3_sksh], 0E9h
    mov word [..@r3_sksh + 1], r3_skseg - (..@r3_sksh + 3)
.nr:
    or al, [r3_skrec]
    jnz .hk
    jmp r3_drawobj                  ; (nothing to record, no flash: as ever)
.hk:
    mov byte [..@r3_skfh], 0E9h
    mov word [..@r3_skfh + 1], r3_skface - (..@r3_skfh + 3)
    call r3_drawobj
%if R3_P16
    mov word [..@r3_skfh], 0FF30h   ; (XOR BH, BH and SHL BL, 1's first)
    mov byte [..@r3_skfh + 2], 0D0h
%else
    mov word [..@r3_skfh], 0C388h
    mov byte [..@r3_skfh + 2], 30h
%endif
    cmp byte [r3_skrec], 0
    je .x
    mov word [..@r3_sksh], 0C129h
    mov byte [..@r3_sksh + 2], 09h
    mov di, [r3_skrp]
    mov byte [di + K_ST], 0
    cmp byte [r3_skov], 0            ; (more than the record holds: none)
    jne .x
    mov bx, [r3_skq]
    mov word [bx], 80FFh
    mov byte [di + K_ST], 1
.x:
    ret

; r3_skface - a face about to be drawn, AL = its ink: its record begun; and
; in a flash frame the ink it is drawn in. Clobbers BX, DI; then R3KINK's
; first two instructions (planar: the face's two after BL = the core), and back
r3_skface:
    cmp byte [r3_skrec], 0
    je .fl
    mov bx, [r3_skq]
    mov di, [r3_skqe]
    add di, R3_KSSZ - R3_KFSZ
    cmp bx, di
    ja .ov
    mov [bx], al
    mov byte [bx + 1], 80h
    inc bx
    inc bx
    mov [r3_skq], bx
    jmp short .fl
.ov:
    mov byte [r3_skov], 1
.fl:
    cmp byte [r3_skfi], 0
    je .x
    mov al, R3_KFLASH
.x:
%if R3_P16
    mov bl, [r3_core]               ; (BL as the face left it, then the two
    xor bh, bh                      ; instructions the JMP replaced)
    shl bl, 1
%else
    mov bl, al
    xor bh, bh
%endif
    jmp ..@r3_skfh + 4

; r3_skseg - r3p_seg, a segment about to run: AX = its first row, CX = the
; row after its last, the edges in their registers and r3_le, r3_re - all
; kept. Clobbers DI and BP (planar: BX); then the two instructions its JMP
; replaced, and back. The record's order is the REPLAY's (r3_skdraw reads it
; front to back): the rows, the slopes, the 1/256, x0 and x1
%if R3_P16                          ; (the register free between segments:
 %define R3KT bx                    ; planar's right edge is BP)
%else
 %define R3KT bp
%endif
r3_skseg:
    mov di, [r3_skq]
    cmp di, [r3_skqe]
    ja .ov
    mov [di], ax
    mov [di + 2], cx
    mov R3KT, [r3_le + E_DF]        ; (the slope's 1/256 and its whole pixels'
    mov [di + 4], R3KT              ; low byte)
    mov R3KT, [r3_re + E_DF]
    mov [di + 6], R3KT
    mov [di + 8], dx
    mov [di + 10], si
    mov [di + 12], R3RX
    add di, R3_KSSZ
    mov [r3_skq], di
.b:
    sub cx, ax
    or ax, ax
    jmp ..@r3_sksr
.ov:
    mov byte [r3_skov], 1
    jmp short .b

; r3_skdraw - a KEPT ship put down: BX -> the object (its box and O_NC are
; the moved record's, r3_sktest), DI -> the record. A face: its core by its
; ink (r3_kink; FLASH_INK in a flash frame; planar: the card's set/reset,
; r3p_patch). A segment: its rows moved by K_DY and its edges by K_DX - the
; loop's IMMEDIATES, patched here an object - its slopes stored where
; r3_lnext and r3_rnext store them (the stores' own operands: R3KP's;
; planar: r3_skslt's, the card's core by O_NC as r3_drawob0 picks it), and
; r3p_seg entered where a segment's end is known (r3p_segk), so the end's
; store, the row's offset and the core's phase are r3p_seg's own. THE CORES'
; EXITS ARE PATCHED for the replay (R3KXP: each core's JMP r3p_segend aimed
; at .kx, and put back at the record's end), so a segment's last row comes
; straight back to the next item - no r3p_segend, no call. One the view's
; top or bottom cuts goes through r3p_seg from its top, which steps the
; rows above and stops at the bottom ([r3_ylim]); it never ends without
; running the core (the row after its last is in the view), so it too comes
; back at .kx. One wholly outside is passed.
%macro R3KXP 1                      ; every core's exit (.e's JMP rel16): to %1
 %if R3_P16
    mov word [r3p_vclip.e + 1], %1 - (r3p_vclip.e + 3)
    mov word [r3p_vfree.e + 1], %1 - (r3p_vfree.e + 3)
    mov word [r3p_eclip.e + 1], %1 - (r3p_eclip.e + 3)
    mov word [r3p_efree.e + 1], %1 - (r3p_efree.e + 3)
 %else
    mov word [r3c_clip.e + 1], %1 - (r3c_clip.e + 3)
    mov word [r3c_free.e + 1], %1 - (r3c_free.e + 3)
    mov word [r3c_cw.e + 1], %1 - (r3c_cw.e + 3)
    mov word [r3c_fw.e + 1], %1 - (r3c_fw.e + 3)
 %endif
%endmacro
%macro R3KLD 1                      ; SI -> a segment's slopes: they are stored,
    lodsw                           ; DX = the edges' 1/256, SI = x0 and the
    mov dx, ax                      ; right edge's register x1, both moved,
    lodsw                           ; AX = the first row (it was BX), the next
 %if R3_P16                         ; item's address pushed. %1 = 1: the move
    mov di, [r3_sksl]               ; is the patched immediates
 %else
    mov di, [r3_slf0 - 2]           ; (phase 0's four bytes: 3 apart, below)
 %endif
    mov [di], dl
    mov [di + 3], dh
    mov [di + 6], al
    mov [di + 9], ah
 %if R3_P16 == 0
    mov di, [r3_slf1 - 2]
    mov [di], dl
    mov [di + 3], dh
    mov [di + 6], al
    mov [di + 9], ah
 %endif
    lodsw
    xchg ax, dx
    lodsw
 %if %1
    add ax, strict word 0
.i_x0:
 %else
    add ax, [r3_skdx]
 %endif
 %if R3_P16
    xchg ax, di                     ; (x0: DI until SI is free; x1: BP)
 %else
    xchg ax, bp                     ; (x0: BP until SI is free; x1: BX)
 %endif
    lodsw
 %if %1
    add ax, strict word 0
.i_x1:
 %else
    add ax, [r3_skdx]
 %endif
 %if R3_P16
    xchg ax, bp
    xchg ax, bx
    push si
    mov si, di
 %else
    xchg ax, bx
    push si
    mov si, bp
 %endif
%endmacro
%if R3_P16
; r3_pcore - THE PLANAR BUILD'S: AL = the core the next polygons run (0 clamps
; x, 1 does not): [r3_core], its rows' entries ([r3_cvtp]), where the card's
; core of that kind keeps its four slope bytes ([r3_sksl]: R3PSLOPE's and
; r3_skdraw's stores) and its segment's end (r3p_seg's store, its operand
; patched: r3_sbe). Once an object or a disc, so an edge and a segment pay
; no dispatch. Clobbers AX, SI
r3_skslt:   dw r3p_eclip.lf - 1, r3p_efree.lf - 1, r3p_vclip.lf - 1, r3p_vfree.lf - 1
r3_pcore:
    mov [r3_core], al
    xor ah, ah
    mov si, ax
    shl si, 1
    shl ax, 1
    shl ax, 1
    add ax, R3_CVT
    mov [r3_cvtp], ax
    cmp byte [r3_vga], 0
    je .eg
    add si, 4
.eg:
    mov ax, [r3_skslt + si]
    mov [r3_sksl], ax
    add ax, R3P_BEO
    mov [r3_sbe - 2], ax
    ret
%endif
r3_skdraw:
    mov al, [bx + O_NC]
%if R3_P16
    call r3_pcore
%else
    mov [r3_sknc], al
%endif
    mov ax, [di + K_DX]
    mov [r3_skdx], ax               ; (.slow's)
    mov [.i_x0 - 2], ax
    mov [.i_x1 - 2], ax
    mov ax, [di + K_DY]
    mov [.i_y0 - 2], ax
    mov [.i_y1 - 2], ax
    mov ax, [r3_h]
    mov [.i_h0 - 2], ax
    mov [.i_h1 - 2], ax
    R3KXP .kx
    lea si, [di + K_BUF]
    mov es, [r3_dseg]
    jmp short .item
.end:
    R3KXP r3p_segend                ; (the exits as assembled)
    ret
.face:
    cmp al, 0FFh
    je .end
    cmp byte [r3_skfi], 0
    je .tk
    mov al, R3_KFLASH
.tk:
    push si
%if R3_P16
    mov bl, [r3_core]               ; the colour already this ink? (as
    xor bh, bh                      ; r3_drawob0's face)
    shl bl, 1
    cmp al, [r3_pink + bx]
    je .ik
    mov [r3_pink + bx], al
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add ax, [r3_inks]
    xchg ax, si
    call [R3_PATV + bx]
.ik:
%else
    mov ah, [r3_sknc]
    call r3_kink
%endif
    RR_SNDPOLL                      ; (a face: the sound keeps time, 14.2)
.kx:                                ; (a core's exit, while they are patched;
    pop si                          ; a face's end)
.item:
    lodsw                           ; a segment's first row - or a face: AH =
    cmp ah, 80h                     ; 80h, AL = its ink (0FFh: the end)
    je .face
    add ax, strict word 0           ; K_DY
.i_y0:
    xchg ax, bx                     ; BX = its first row
    lodsw
    add ax, strict word 0           ; AX = the row after its last
.i_y1:
    cmp bx, strict word 0           ; the view's h, unsigned: above its top,
.i_h0:                              ; or below its bottom
    jae .odd
    cmp ax, strict word 0
.i_h1:
    jg .cut                         ; cut by its bottom
    xchg ax, cx                     ; CX = the row after its last
    R3KLD 1
    jmp r3p_segk                    ; (AX = the first row; back at .kx)
.odd:
    or ax, ax
    jle .skip                       ; above the view
    or bx, bx
    jns .skip                       ; below it
.cut:
    jmp .slow                       ; cut by its top (or its bottom)
.skip:
    add si, R3_KSSZ - 4
    jmp short .item
.slow:                              ; BX = its first row, AX = the row after
    mov [r3_y], bx                  ; its last: r3p_seg's own segment
    mov [r3_ly1], ax
    mov [r3_ry1], ax
    mov di, [r3_h]
    cmp ax, di
    jle .sl
    mov ax, di
.sl:
    mov [r3_ylim], ax
    mov ax, [si]                    ; the slopes where the rows above the view
    mov [r3_le + E_DF], al          ; step by them
    mov al, ah
    cbw
    mov [r3_le + E_DI], ax
    mov ax, [si + 2]
    mov [r3_re + E_DF], al
    mov al, ah
    cbw
    mov [r3_re + E_DI], ax
    R3KLD 0
    jmp r3p_seg                     ; (AX = the first row; back at .kx)

; r3_dpoly - one polygon of the disc's vertices (r3_dvb): CX corners, SI ->
; their indices (x V_SIZE), AL = the ink. The disc's core (r3_dcore: the
; clamp-free one when the disc is R3_NCM inside the view's sides, as
; rrrender.mesh_noclamp has it for a mesh), the ink patched in as a face's
; is (r3_drawobj), then r3_poly. ES = the page or COMPOSE.
r3_dpoly:
    push cx
    push si
    mov word [r3_vb], r3_dvb
    mov ah, [r3_dcore]
%if R3_P16
    push ax
    mov al, ah
    call r3_pcore
    pop ax
    shl ah, 1
    mov bl, ah
    xor bh, bh
    cmp al, [r3_pink + bx]
    je .pt
    mov [r3_pink + bx], al
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add ax, [r3_inks]
    mov si, ax
    call [R3_PATV + bx]
.pt:
%else
    call r3_kink
%endif
    pop si
    pop cx
    mov es, [r3_dseg]
    jmp r3_poly

; r3_planet - rrrender.draw_planet: the N-gon TURNED to its light
; (r3_pverts, rrrender.planet_turn) and cut through vertex k_s's
; quarter-turn neighbours and its centre - the lit half, then the night half
r3_planet:
    mov di, r3_bg
    call r3_pverts
..@r3_pks:                          ; (JMP r3_phx for a PHASE, 17.9)
    mov ax, [r3_pks]                ; the lit half from k_s - N/4
    mov cx, [r3_dq2]
    shr cx, 1                       ; CX = N/4
    sub ax, cx
    mov dl, [r3_sc + RRSC_BD + RRSB_BLOB + RRSD_INK]
    call r3_phalf
    mov ax, [r3_pks]                ; the night half from k_s + N/4
    mov cx, [r3_dq2]
    shr cx, 1
    add ax, cx
    mov dl, [r3_sc + RRSC_BD + RRSB_NIGHTINK]
; r3_phalf - AX = the arc's first vertex (any integer: taken mod N), DL = the
; ink: the arc's N/2 + 1 vertices and the centre, one polygon. A half is the
; FIRST thing drawn in the backdrop's box (r3_planet, r3_phx), so where that
; box was erased whole (no interlace this frame or last) and no STREAK can
; have entered it (the dust plotted as dots: r3_dplot skips the live boxes),
; a half in an ink whose pattern is all black writes black over black - not
; drawn (a NAV night half, the common case). PLANAR: the page's erase is
; set/reset's colour 0 (r3_gcerase) over this page's own history (r3_pbeg's
; r3_hswap), so the box is black where the ink's colour is 0 - and neither
; page's history may hold an interlaced box (r3_kprv: the other page's)
r3_phalf:
    cmp word [..@r3_dpc - 2], r3_dplot - ..@r3_dpc
    jne .ink
    mov bl, [r3_ilc]
    or bl, [r3_prv + R3_IL]
%if R3_P16
    or bl, [r3_kprv + R3_IL]
    jnz .ink
    mov bl, dl
    xor bh, bh
    cmp byte [rr_ink_p16 + bx], 0
    jne .ink
%else
    jnz .ink
    mov bl, dl
    xor bh, bh
    shl bx, 1
    cmp word [R3_INKT + bx], 0      ; (rows 0 and 1: the ink is not black)
    jnz .ink
%endif
    ret
.ink:
    mov cl, [r3_dn]
    xor ch, ch
.m:
    or ax, ax
    jge .p
    add ax, cx
    jmp short .m
.p:
    cmp ax, cx
    jb .i
    sub ax, cx
    jmp short .p
.i:
    mov di, r3_dixp
    mov bx, cx
    shr bx, 1
    inc bx                          ; N/2 + 1 arc vertices
.a:
    mov ah, al
    shl ah, 1
    shl ah, 1
    mov [di], ah
    inc di
    inc al
    cmp al, cl
    jb .w
    xor al, al
.w:
    dec bx
    jnz .a
    mov al, cl                      ; and the centre
    shl al, 1
    shl al, 1
    mov [di], al
    shr cx, 1
    add cx, 2
    mov al, dl
    mov si, r3_dixp
    jmp r3_dpoly

; r3_span - rrrender Frame.span: DX = the row, [AX, CX) the pixels, SI -> the
; ink's four pattern bytes (row & 3 picks one), clamped to the view. The
; first and last bytes masked, REP STOSB between. ES = COMPOSE. Clobbers
; AX, BX, CX, DX, SI, DI. (Planar: r3_spanpl.)
%if R3_P16 == 0
r3_span:
    cmp dx, [r3_h]
    jae .x
    or ax, ax
    jge .1
    xor ax, ax
.1:
    cmp cx, [r3_w]
    jle .2
    mov cx, [r3_w]
.2:
    cmp ax, cx
    jge .x
    mov bx, dx
    and bx, 3
    mov bl, [si + bx]               ; BL = the pattern
    shl dx, 1
    mov si, dx
    mov dx, [r3_rowtab + si]        ; DX = the row's offset
    mov si, cx
    mov cl, [r3_rbB + si]           ; CL = last byte less one
    mov ch, [r3_rmB + si]           ; CH = its bits kept
    xchg ax, si
    mov ah, [r3_lmB + si]           ; AH = the first byte's bits kept
    mov al, [r3_lbB + si]           ; AL = the first byte
    sub cl, al
    inc cl                          ; CL = bytes after the first
    add dl, al
    adc dh, 0
    mov di, dx                      ; DI = the first byte's offset
    mov al, [es:di]
    or cl, cl
    jz .o
    xor al, bl
    and al, ah
    xor al, bl
    stosb
    mov ah, ch
    xor ch, ch
    dec cx
    mov al, bl
    rep stosb
    mov al, [es:di]
.t:
    xor al, bl
    and al, ah
    xor al, bl
    stosb
.x:
    ret
.o:
    or ah, ch                       ; one byte: keep what either end keeps
    jmp short .t
%endif

%if R3_FMT == RRF_1BPP
; r3_pipink - SI -> the LEAD PIP's mark, ES = the drawing's segment: its
; bars' ink on 1bpp (13.7, 2026-12-16: the owner's "invert it on herc") -
; the INVERSE of the ground under its point, which the meshes and lines are
; already drawn over: black where the card byte holding the point has 4 lit
; pixels or more (a lit hull, a dither's every density down to the 50%
; checker, where a solid run of 3 shows), else lit (black space, a thin
; dither); lit when the point is off the view. r3_lpat's four bytes, so
; the bars are r3_span's like any mark's: one byte read and counted a pip,
; nothing a span. Clobbers AX, BX, CX.
r3_pipink:
    mov bx, [si + RRSM_Y0]
    cmp bx, [r3_h]
    jae .l                          ; (off the view, or above it: lit)
    mov cx, [si + RRSM_X0]
    cmp cx, [r3_w]
    jae .l
    shl bx, 1
    mov bx, [r3_rowtab + bx]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    add bx, cx
    mov bl, [es:bx]
    xor ax, ax                      ; AL black...
    mov cx, 8                       ; ...AH its lit pixels
.c:
    shl bl, 1
    adc ah, al
    loop .c
    cmp ah, 4                       ; 4 or more: black
    jae .s
.l:
    mov al, 0FFh
.s:
    mov ah, al
    mov [r3_lpat], ax
    mov [r3_lpat + 2], ax
    ret
%endif

; =============================================================================
; Lines (COMBAT-PLAN 4.13, rrrender.line): r3_lnprep counts them; r3_lndraw
; draws them, last, in the DOT colour, and keeps each one's PIECES
; (rrrender.line_pieces) at [r3_lpc]: R3_LMAXP boxes a line, the count at
; [r3_lnc]. The walk records its boundary points (every K-th step and the
; last) at r3_lbpt as it goes; the horizontal and vertical fast paths reckon
; theirs (r3_lbhv). A piece is two neighbouring points' box, px_box-clamped.
; A line wholly in the view is walked unrolled (R3UX, R3UY), which reckons
; its pieces' boxes itself (r3_lapc) and says so in [r3_lfast].
; =============================================================================
R3_LMAXP    equ 8                   ; rrrender LINE_MAXPIECE
R3_LPIECE   equ 16                  ; rrrender LINE_PIECE

; r3_mkdraw - the marks (rrrender.draw_mark, mark_box): each a few spans of
; its ink's DOT colour (R3_LSPAN, a line's row, clamped to the view) and a
; missile's tail dot; its piece - its pixels' box - the line slot after
; the lines' (r3_nln, counted on), one piece
r3_mkdraw:
    mov es, [r3_dseg]
    mov byte [r3_mkj], 0
    mov si, r3_mk
.m:
    mov [r3_mkp], si
    mov bl, [si + RRSM_INK]         ; the ink's dot colour, as a line's
    xor bh, bh
    mov al, [r3_dsol + bx]
    mov ah, al
    mov [r3_lpat], ax
    mov [r3_lpat + 2], ax
    mov di, r3_mkfl0                ; the shape
    mov al, [si + RRSM_KIND]
    test al, RRMK_FLARE
    jz .ms
    mov ax, [r3_sc + RRSC_SEQ]      ; a flare twinkles: ((seq >> 1) + j) & 1
    shr ax, 1
    add al, [r3_mkj]
    test al, 1
    jz .sh
    mov di, r3_mkfl1
    jmp short .sh
.ms:
    mov di, r3_mkpip                ; (RR_ABI 193) the lead pip: no tail
    test al, RRMK_PIP
%if R3_FMT == RRF_1BPP
    jz .mm
    call r3_pipink                  ; (1bpp: the ground's inverse, 13.7)
    jmp short .sh
.mm:
%else
    jnz .sh
%endif
    mov di, r3_mkmsl
    test al, RRMK_ENEMY
    jz .sh
    mov di, r3_mkemsl
.sh:
    mov al, [di + 1]                ; its box: the shape's extents from the
    cbw                             ; head (the tail grows it below)
    add ax, [si + RRSM_X0]
    mov [r3_mbx0], ax
    mov al, [di + 2]
    cbw
    add ax, [si + RRSM_X0]
    mov [r3_mbx1], ax
    mov al, [di + 3]
    cbw
    add ax, [si + RRSM_Y0]
    mov [r3_mby0], ax
    mov al, [di + 4]
    cbw
    add ax, [si + RRSM_Y0]
    mov [r3_mby1], ax
    mov cl, [di]                    ; its spans: (dy, dx0, dx1)
    add di, 5
.sp:
    push cx
    push di
    mov al, [di]
    cbw
    add ax, [si + RRSM_Y0]
    mov dx, ax
    mov al, [di + 2]
    cbw
    add ax, [si + RRSM_X0]
    mov cx, ax
    mov al, [di + 1]
    cbw
    add ax, [si + RRSM_X0]
    mov si, r3_lpat
    call R3_LSPAN
    pop di
    pop cx
    add di, 3
    mov si, [r3_mkp]
    dec cl
    jnz .sp
    test byte [si + RRSM_KIND], RRMK_FLARE | RRMK_PIP
    jnz .box
    mov ax, [si + RRSM_Y1]          ; a missile's tail: one dot at head + the
    sub ax, [si + RRSM_Y0]          ; delta, clamped to +-R3_MKTAIL each way
    call r3_mkclamp
    add ax, [si + RRSM_Y0]
    mov dx, ax
    cmp ax, [r3_mby0]               ; (the box grows to hold it)
    jge .t0
    mov [r3_mby0], ax
.t0:
    inc ax
    cmp ax, [r3_mby1]
    jle .t1
    mov [r3_mby1], ax
.t1:
    mov ax, [si + RRSM_X1]
    sub ax, [si + RRSM_X0]
    call r3_mkclamp
    add ax, [si + RRSM_X0]
    cmp ax, [r3_mbx0]
    jge .t2
    mov [r3_mbx0], ax
.t2:
    mov cx, ax
    inc cx
    cmp cx, [r3_mbx1]
    jle .t3
    mov [r3_mbx1], cx
.t3:
    mov si, r3_lpat
    call R3_LSPAN
.box:
    mov bl, [r3_nln]                ; its piece: the next line slot's one box
    xor bh, bh
    mov si, [r3_lnc]
    mov byte [si + bx], 1
    mov al, R3_LMAXP * 4
    mul bl
    mov di, [r3_lpc]
    add di, ax
    xor ax, ax
    mov [di], ax
    mov [di + 2], ax
    mov ax, [r3_mbx0]
    mov bx, [r3_mby0]
    mov cx, [r3_mbx1]
    mov dx, [r3_mby1]
    call r3_pxbox
    inc byte [r3_nln]
    mov si, [r3_mkp]
    add si, RRSM_SIZE
    inc byte [r3_mkj]
    mov al, [r3_mkj]
    cmp al, [r3_nmk]
    jae .x
    jmp .m
.x:
%if R3_P16
    cmp byte [r3_vga], 0            ; (an EGA's bit mask: every bit again,
    jne .v                          ; as r3_linep leaves it)
    mov dx, GC_PORT
    mov ax, 0FF08h
    out dx, ax
.v:
%endif
    ret
%include "rrinks.inc"

; =============================================================================
; RRV_W2_DRAW - DX = the tick counter. SCENE -> COMPOSE and its dirty list.
; The labels r3_t_* split it for the cycle counter: transform (and the
; backdrop's and lines' boxes), dust step, erase, dust plot, raster
; (backdrop and meshes), lines, list.
; =============================================================================
r3_draw:
    mov [r3_tick], dx
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je r3_ok
    mov al, [G(RRG_GEN)]
    cmp al, [r3_gen]
    je .g
    call r3_setgeom
.g:
    cmp byte [r3_fmt], 0
    je r3_ok
    mov es, [rr_ctx + RRC_SCENE]
    test byte [es:RRSL + RRSL_HOLD], RRSLH_VIEW ; STN's screens took the view
    jz .vw                          ; (19.14.3): EVERY packet's door, NAVX or
    and byte [es:RRSL + RRSL_HOLD], ~RRSLH_VIEW & 0FFh ; not - the geometry
    call r3_setgeom1                ; afresh (both pages black, no history:
    cmp byte [r3_fmt], 0            ; r3_pclear) and this packet drawn whole
    je r3_ok                        ; even if it was drawn before
    mov es, [rr_ctx + RRC_SCENE]
    mov ax, [es:RRSC_SEQ]
    dec ax
    mov [es:RRSC_DRAWN], ax
.vw:
    cmp byte [es:RRSC_FLAGS], RRSF_EXT  ; a producer's packet with NO OPTION'S
..@r3_ilp_x    equ $ - 1                ; FLAG: the frame there was before the
    je .ext                         ; options (REGULUS-SPEC 5.4). Any other -
    test byte [es:RRSC_FLAGS], RRSF_EXT ; and, while interlace-aware, every
    jz .nop                         ; one (the CMP's operand patched) - comes
    call r3_ilframe                 ; through r3_ilframe; NO producer (EXT
                                    ; clear): nothing to draw (.nop)
    test byte [es:RRSC_FLAGS], RRSF_NAVX    ; THE NAV EXTENSION's door (17.9):
    jz .fd                          ; only a packet that is not the plain
    jmp r3_nvdoor                   ; frame's comes this way (rr3dnav.inc)
.fd:
    test byte [es:RRSC_FLAGS], RRSF_FIELD   ; DEBRIS FIELDS (12.10.7): the
    jz .ext                         ; extension's door made a JMP for a
    mov ax, [es:RRSC_SEQ]           ; packet to draw (r3_xtra copies them,
    cmp ax, [es:RRSC_DRAWN]         ; r3_lndrawx puts the JNZ back)
    je .ext
    mov byte [..@r3_xjz], 0EBh
    jmp .go
.ext:
    mov ax, [es:RRSC_SEQ]
    cmp ax, [es:RRSC_DRAWN]
    jne .go
.nop:
    mov es, [rr_ctx + RRC_COMPOSE]  ; drawn already: nothing changed
    mov word [es:RRD_NRECT], 0
    jmp r3_ok
..@r3_xin:                          ; (the extension's door, out of line;
    jmp r3_xtra                     ; r3_nvxtra in a NAVX frame)
..@r3_xine:
.go:
    ; the packet into r3_sc (its own offsets): the head, the objects, the
    ; backdrop and the counts; the lines it uses; the motion. The dust stays
    ; in SCENE, where r3_dstep advances it.
    mov ax, [rr_ctx + RRC_SCENE]
    push ds
    pop es
    push ds
    mov ds, ax
    xor si, si
    mov di, r3_sc
    mov cx, RRSC_BD / 2             ; the head and the objects
    rep movsw
    mov cx, RRSB_SIZE / 2           ; a backdrop, or just its kind
    cmp byte [RRSC_BD + RRSB_KIND], RRBD_NONE
    jne .bc
    mov cx, 1
.bc:
    rep movsw
    mov ax, [RRSC_NDUST]            ; the counts
    mov [es:r3_sc + RRSC_NDUST], ax
    mov al, [RRSC_NLINE]
    cmp al, RRSC_MAXLINE
    jbe .nl
    mov al, RRSC_MAXLINE
.nl:
    mov ah, RRSC_LINESZ / 2
    mul ah
    mov cx, ax
    mov si, RRSC_LINE
    mov di, r3_sc + RRSC_LINE
    rep movsw
    mov si, RRSC_MOVE
    mov di, r3_sc + RRSC_MOVE
    mov cx, (RRSC_SIZE - RRSC_MOVE) / 2
    rep movsw
    pop ds
    mov es, [rr_ctx + RRC_SCENE]
    mov ax, [r3_sc + RRSC_SEQ]
    mov [es:RRSC_DRAWN], ax
    mov ax, [es:RRSC_FLASH]         ; THE EXTENSION'S DOOR (11.1): a hit flash
    or ax, [es:RRSC_NMARK]          ; or a mark - ONE test a frame (5.4); the
..@r3_xjz:                          ; (a JMP in a NAVX frame: r3_nvdoor)
    jnz ..@r3_xin                   ; rest is patched in by r3_xtra and out by
..@r3_xret:                         ; r3_lndrawx, and a frame with neither
    push ds                         ; runs nothing of it. No slot drawn yet
    pop es
    mov di, r3_cur
    mov cx, R3_NSLOT * 2            ; (R3_HSZ / 2 while interlace-aware:
..@r3_ilp_a    equ $ - 2               ; r3_iltab, patched)
    xor ax, ax
    rep stosw
    ; --- transform --------------------------------------------------------
    mov byte [r3_nd], 0
    mov cl, [r3_sc + RRSC_NOBJ]
    cmp cl, RRSC_MAXOBJ
    jbe .n
    mov cl, RRSC_MAXOBJ
.n:
    xor al, al
.t:
    cmp al, cl
    jae .td
    push ax
    push cx
    call r3_xform                   ; (r3_xformn in a NAVX frame with a LARGE
..@r3_xfc:                          ; object, 17.9)
    pop cx
    pop ax
    inc al
    jmp short .t
.td:
    cmp byte [r3_nd], 2             ; farther first; equal ranges keep their
    jne .bd                         ; order (rrrender: a stable sort)
    mov bx, [r3_ord]
    mov ax, [bx + O_RANGE]
    mov bx, [r3_ord + 2]
    cmp [bx + O_RANGE], ax
    jbe .bd
    mov ax, [r3_ord]
    mov [r3_ord + 2], ax
    mov [r3_ord], bx
.bd:
    call r3_bdprep                  ; the backdrop's box: slot 0 (r3_bdprepk
..@r3_ilp_k    equ $ - 2               ; while aware: a KEPT record's, cached)
    call r3_lnprep                  ; the lines
r3_t_dust:                          ; --- the dust, advanced in SCENE ----------
    call r3_dstep                   ; (r3_nvdust in a NAVX frame)
..@r3_dsc:
%if R3_P16
r3_t_latch:                         ; --- THE FIRST WRITE INTO THE HIDDEN PAGE
    RR_SVC RRSV_LATCH               ; is the erase's: VP flips without waiting
%endif                              ; (RRP_NOW), so the page left may still be
                                    ; on the glass until its retrace - the
                                    ; spine waits for it only if it has not
                                    ; passed (REGULUS-SPEC 8.3)
r3_t_erase:                         ; --- last frame's dust and boxes ----------
    mov ax, [rr_ctx + RRC_COMPOSE]  ; (planar: what this page showed, r3_pbeg)
    mov [r3_dseg], ax
%if R3_PG
    call r3_pbeg
%endif
    mov es, [r3_dseg]
    call r3_erase
r3_t_dplot:                         ; --- this frame's dust ---------------------
    call r3_dplot                   ; (r3_stkdraw in a frame of STREAKS)
..@r3_dpc:
r3_t_raster:                        ; --- the backdrop, the meshes far to near -
    call r3_bddraw                  ; (r3_bddrawil while interlace-aware)
..@r3_ilp_b    equ $ - 2
%if R3_P16                          ; (planar: the spans moved set/reset)
    mov word [r3_pink], 0FFFFh
    mov word [r3_pink + 2], 0FFFFh
%endif
r3_t_mesh:                          ; (the cycle counter's split: the meshes)
    xor bx, bx
.d:
    cmp bl, [r3_nd]
    jae r3_t_lines
    push bx
    shl bx, 1
    mov bx, [r3_ord + bx]
    call r3_drawobj                 ; (r3_drawfx in a flash frame: r3_xtra)
..@r3_mcall:
    pop bx
    inc bx
    jmp short .d
r3_t_lines:                         ; --- the lines -----------------------------
    call r3_lndraw                  ; (r3_lndrawx in a frame with extras: the
..@r3_lcall:                        ; marks, and both calls put back)
r3_t_list:                          ; --- the dirty list ----------------------
%if R3_PG
    call r3_pend                    ; (a page: no list, rr3dp.inc)
%else
    call r3_dirty                   ; (r3_dirtys while a SUB-WINDOW is set)
..@r3_dlc:
%endif
r3_t_end:
    jmp r3_ok

; =============================================================================
; r3_poly - one convex polygon (rrrender.polygon). CX = its corners, SI ->
; their vertex indices (x V_SIZE into r3_vb), the core's patterns
; patched for its ink, ES = COMPOSE. Rows run in SEGMENTS - between two edge
; events, the view's top and its bottom - so a visible row tests nothing but
; its own span. The left edge lives in SI (x + 1/2, whole pixels) and DH (its
; 1/256), the right in BP and DL, from the first segment to the last; the
; chains (r3_lnext, r3_rnext) set each next edge up straight into them.
; (An edge shared by two visible faces is set up by both: a cache of edges
; was measured and lost - 21 of a medium fighter's 26 walked edges have one
; visible face, and keeping the cache cost more than the IMULs it saved.)
; =============================================================================
r3_poly:
    mov [r3_fi], si
    mov di, [r3_vb]
    mov dx, 7FFFh                   ; DX = the top row
    mov bp, 8000h                   ; BP = the bottom row
    xor bh, bh
.p:
    lodsb
    mov bl, al
    mov ax, [bx + di + V_ROW]
    cmp ax, dx                      ; the FIRST with the least row
    jge .p1
    mov dx, ax
    mov [r3_cl], si
.p1:
    cmp ax, bp
    jle .p2
    mov bp, ax
.p2:
    loop .p
    mov [r3_fend], si
    cmp dx, bp
    je .ret
    cmp dx, [r3_h]                  ; wholly below the view: no row is drawn
    jge .ret
    cmp bp, [r3_h]                  ; rows end at the bottom vertex or the view's
    jle .yl
    mov bp, [r3_h]
.yl:
    mov [r3_ylim], bp
    mov [r3_y], dx
    mov ax, [r3_cl]
    dec ax
    mov [r3_cl], ax                 ; both chains start at the top corner
    mov [r3_cr], ax
    call r3_lnext
    jc .ret
    call r3_rnext
    jc .ret
    mov ax, [r3_y]
    jmp short r3p_seg
.ret:
    ret

r3p_seg:                            ; AX = y
    mov cx, [r3_ly1]                ; rows to the next event
    cmp cx, [r3_ry1]
    jle .m1
    mov cx, [r3_ry1]
.m1:
    cmp cx, [r3_ylim]
    jle .m2
    mov cx, [r3_ylim]
.m2:
..@r3_sksh:                          ; (a JMP r3_skseg while a ship is RECORDED,
    db 29h, 0C1h                    ; r3_skobjf) SUB CX, AX: CX = rows (> 0);
    db 09h, 0C0h                    ; OR AX, AX - their bytes pinned
..@r3_sksr:
    jns .vis
    neg ax                          ; rows above the view: step, draw nothing
    cmp ax, cx
    jbe .k
    mov ax, cx
.k:
    sub cx, ax
    add [r3_y], ax
.st:
    add dh, [r3_le + E_DF]
    adc si, [r3_le + E_DI]
    add dl, [r3_re + E_DF]
    adc R3RX, [r3_re + E_DI]
    dec ax
    jnz .st
    jcxz r3p_segend
    mov ax, [r3_y]
.vis:
    add cx, ax                      ; the segment ends at row y + rows
    mov [r3_y], cx
r3p_segk:                           ; (r3_skdraw's: AX = y, CX = the row after
    mov di, cx                      ; the segment's last, the edges set)
    shl di, 1
    mov di, [r3_rowtab + di]
%if R3_P16
    mov [r3p_vclip.be - 2], di      ; (the core's CMP immediate: the operand
r3_sbe:                             ; patched for the card's core, r3_pcore)
%else
 %if R3_HC                          ; (the face's core's two phases: the
    mov [r3c_clip.be0 - 2], di      ; card's CMP immediate, COMPOSE's row
r3_sbe0:                            ; LEA displacement - addresses patched
    mov [r3c_clip.be1 - 2], di      ; by r3_kink, as R3SLOPE's are)
r3_sbe1:
 %else
    mov [r3c_clip.lb0 - 2], di
r3_sbe0:
    mov [r3c_clip.lb1 - 2], di
r3_sbe1:
 %endif
%endif
%if R3_P16
    mov bx, ax
    shl bx, 1
    and ax, 1                       ; the core, at the row's phase
    shl ax, 1
    mov di, [r3_cvtp]
    add di, ax
    mov bx, [r3_rowtab + bx]        ; BX = row y's offset in COMPOSE
%else
 %if R3_HC == 0
    mov cx, di                      ; (the end, which the row's LEA adds back)
 %endif
    mov di, ax
    shl di, 1
    mov bp, [r3_rowtab + di]        ; BP = row y's offset in COMPOSE
 %if R3_HC == 0
    sub bp, cx                      ; ...less the end's: it counts up to 0
 %endif
    and ax, 1                       ; the core, at the row's phase
    shl ax, 1
    mov di, [r3_cvtp]
    add di, ax
    xor cx, cx                      ; (CH = 0 through the core's rows)
%endif
    jmp [di]
r3p_segend:
    mov ax, [r3_y]
    cmp ax, [r3_ylim]
    jge .ret
    cmp ax, [r3_ly1]
    jl .r
    call r3_lnext
    jc .ret
    mov ax, [r3_y]
.r:
    cmp ax, [r3_ry1]
    jge .rn
    jmp r3p_seg
.rn:
    call r3_rnext
    jc .ret
    mov ax, [r3_y]
    jmp r3p_seg
.ret:
    ret


%if R3_P16 == 0                    ; (planar: rr3dp.inc's)
    R3CORE r3c_clip, 1, 0
    R3CORE r3c_free, 0, 0
    R3CORE r3c_cw, 1, 1             ; the WHITE inks' (r3_kink)
    R3CORE r3c_fw, 0, 1
 %assign R3_TABC 1
    R3CORE r3c_tab, 1, 0            ; the KEPT spans' (r3_tdisc): every ink's
 %assign R3_TABC 0
  %if r3c_clip.li0 - r3c_clip.lf0 != 3 || r3c_clip.rf0 - r3c_clip.lf0 != 6 || r3c_clip.ri0 - r3c_clip.lf0 != 9 || r3c_fw.ri1 - r3c_fw.lf1 != 9
   %error "r3_skdraw: a core's four slope bytes are 3 apart" 
%endif

; r3_lace - BX = 2: INTERLACE ON - each core's phase-1 entry becomes a JMP to
; its own row's step (.s1; r3c_tab: .k1); BX = 4: OFF, the entry's three bytes as assembled
; (R3LE_*, which R3ROW pins). Twice a frame with an interlaced backdrop, so
; straight-line immediate stores (a table walked and the bytes saved and
; restored was 2,270 cycles a frame; this is about 550). Clobbers nothing
%macro R3LON 2
    mov byte [%1.p1], 0E9h
    mov word [%1.p1 + 1], %2 - (%1.p1 + 3)
%endmacro
%macro R3LOFF 3
    mov word [%1.p1], %2
    mov byte [%1.p1 + 2], %3
%endmacro
r3_lace:
    cmp bl, 2
    jne .off
    R3LON r3c_clip, r3c_clip.s1
    R3LON r3c_free, r3c_free.s1
    R3LON r3c_cw, r3c_cw.s1
    R3LON r3c_fw, r3c_fw.s1
    R3LON r3c_tab, r3c_tab.k1
    ret
.off:
    R3LOFF r3c_clip, R3LE_CLW, R3LE_CLB
    R3LOFF r3c_free, R3LE_FRW, R3LE_FRB
    R3LOFF r3c_cw, R3LE_CLW, R3LE_CLB
    R3LOFF r3c_fw, R3LE_FRW, R3LE_FRB
    R3LOFF r3c_tab, R3LE_TABW, R3LE_TABB
    ret
%endif

; r3_fillbox - SI -> a box (x0 byte, row0, x1 byte, row1) to black, or none
; (row1 0). Keeps SI, BX, CL. Whole WORDS: a box of an odd width blacks the
; byte after it too, which is harmless - after the erase every byte of
; COMPOSE is black (everything drawn is inside a box, a piece or a dust
; record, rrrender's proofs) - so it only skips the odd byte's REP STOSB.
; Not on the planar format, whose rows are the card's: there the byte after
; the view's last is the cockpit art, so the box is blacked to the byte.
r3_fillbox:
    cmp byte [si + 3], 0
    je .x
    push bx
    push cx
    mov al, [si + 1]
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov di, [r3_rowtab + bx]
    mov bl, [si]
    xor bh, bh
    add di, bx
    mov al, [si + 2]
    sub al, bl
    xor ah, ah
%if R3_PG                          ; the CARD: the byte after a box that ends
    mov bx, ax                      ; at the view's right edge is the cockpit's
    mov dx, [r3_fst]                ; (it was blacked: a notch in the panel
    sub dx, ax                      ; beside a ship leaving the view), so
%else                               ; BX = BYTES a row, the odd one a STOSB
    inc ax
    shr ax, 1
    mov bx, ax                      ; BX = words a row
    mov dx, [r3_fst]
    sub dx, ax
    sub dx, ax                      ; DX = the step to the next row
%endif
    mov cl, [si + 3]
    sub cl, [si + 1]
    xor ch, ch
    mov bp, cx                      ; BP = rows
    xor ax, ax
%if R3_PG                          ; A PAGE: the odd byte decided once a box,
    shr bx, 1                       ; not once a row (BX = words) - the card's
    jnc .row                        ; rows too (R3DK: a row's SHR, ADC and REP
.ro:                                ; STOSB of none were 25 cycles of its 80)
    mov cx, bx
    rep stosw
    stosb
    add di, dx
 %if R3_HC
    jns .ko                         ; (the bank step's wrap, as below)
    sub di, R3_HWRAP
.ko:
 %endif
    dec bp
    jnz .ro
    jmp short .rx
%endif
.row:
    mov cx, bx
    rep stosw
    add di, dx
%if R3_HC
    jns .k                          ; the card: the bank step's wrap (R3HSTEP;
    sub di, R3_HWRAP                ; r3_fst is a bank, or two interlaced)
.k:
%endif
    dec bp
    jnz .row
.rx:
    pop cx
    pop bx
.x:
    ret

; =============================================================================
; INTERLACE-AWARE (REGULUS-SPEC 5.4, 11.3.1). An option that is off costs a
; frame nothing: the code a frame runs with no interlaced backdrop is the code
; there was before the option, test for test, and everything the interlace
; needs hangs off r3_iltab's patches - made when the first packet asks
; (r3_draw's compare of the packet's flags fails: r3_ilframe) and undone when
; no packet asks and no history holds an interlaced box any more. While aware
; that compare fails every frame, so every frame comes through r3_ilframe.
; =============================================================================
; r3_ilframe - ES = SCENE, the packet about to be drawn. r3_ilc = its
; backdrop's box is interlaced (r3_bddrawil gives it to slot 0); aware or not,
; as above. Clobbers AX, BX, SI, DI
r3_ilframe:
    mov al, [es:RRSC_FLAGS]         ; THE SHIPS KEPT (11.3.6): its patches in
    test al, RRSF_NAVX              ; (never under NAV's extension: its objects
    jz .kq                          ; are BIG and its view a sub-window)
    xor al, al
.kq:
    and al, RRSF_SHIP               ; or out as the packet asks (r3_skset), and
    cmp al, [r3_skon]                ; while in, the mesh loop's CALL every
    je .ks                          ; frame - r3_lndrawx puts r3_drawobj back
    call r3_skset
.ks:
    cmp byte [r3_skon], 0
    je .kn
    mov word [..@r3_mcall - 2], r3_skobj - ..@r3_mcall
.kn:
    xor ah, ah                      ; this frame's box interlaced? Not a sun's,
    mov al, [es:RRSC_BD + RRSB_KIND] ; whose flare runs through every row
    or al, al
    jz .nf
    cmp al, RRBD_NEBULA
    ja .nf
    cmp al, RRBD_SUN
    je .nf
    mov ah, [es:RRSC_FLAGS]
    and ah, RRSF_ILACE
.nf:
    mov [r3_ilc], ah
    mov al, [es:RRSC_FLAGS]         ; aware while the packet asks (a sun's disc
    mov byte [r3_dxb + 3], 0        ; THE DUST'S EXCLUSION BOX (11.3.5, RR_ABI
    test al, RRSF_DUSTX             ; 42): none, or the packet's in card bytes
    jz .nx
    call r3_dxset
.nx:
    and al, RRSF_ILACE | RRSF_FACET | RRSF_BDKEEP | RRSF_DUSTX | RRSF_SHIP ; is
                                    ; interlaced too; the FACET option is
                                    ; applied by the aware raster, r3_bddrawil,
                                    ; 5.3) or a history holds an
    or al, [r3_prv + R3_IL]         ; interlaced box (EACH PAGE's, where a
%if R3_PG                           ; page is drawn: the parked set's too)
    or al, [r3_kprv + R3_IL]
%endif
    mov bx, 4
    jnz .on
    mov bl, 2
.on:
    cmp bl, [r3_ilon]
    je .r
    call r3_ilset
.r:
    ret
r3_iltab:
    R3ILP ..@r3_ilp_x, RRSF_EXT | 07400h, 0FFh | 07400h ; r3_draw's compare (and
                                    ; its JE's opcode): no packet equals 0FFh
    R3ILP ..@r3_ilp_a, R3_NSLOT * 2, R3_HSZ / 2 ; the histories' flag carried
    R3ILP ..@r3_ilp_s, R3_NSLOT * 2, R3_HSZ / 2
    R3ILC ..@r3_ilp_e, r3_fillbox, r3_fillbd    ; the erase
    R3ILC ..@r3_ilp_i, r3_inprv, r3_inprvil
    R3ILC ..@r3_ilp_b, r3_bddraw, r3_bddrawil   ; the raster
    R3ILC ..@r3_ilp_k, r3_bdprep, r3_bdprepk    ; the backdrop's box (11.3.5)
    R3ILP ..@r3_ilp_u0 - 2, r3_cur, r3_dxb      ; the dust's live boxes: the
    R3ILP ..@r3_ilp_u1 - 2, 3, 4                ; EXCLUSION box too (11.3.5)
    R3ILC ..@r3_ilp_v, r3_inlive, r3_inliva
%if R3_PG                           ; (a page: r3_hswap's trade, and no list)
    R3ILP ..@r3_ilp_h, R3_NSLOT * 2, R3_HSZ / 2
%else
    R3ILC ..@r3_ilp_p, r3_pair, r3_pairil       ; the list
    R3ILC ..@r3_ilp_q, r3_pair, r3_pairend
    R3ILP ..@r3_ilp_l, 08A26h, 00E8Ah           ; r3_lput's count, five bytes:
    R3ILP ..@r3_ilp_l + 3, RRD_NRECT, 09000h    ; MOV CL, [ES:RRD_NRECT], or
    R3ILP ..@r3_ilp_l + 2, 0000Eh | ((RRD_NRECT & 0FFh) << 8), r3_nfull ; MOV
                                    ; CL, [r3_nfull] and a NOP (in this order:
                                    ; the third word overlaps the second)
%endif
    dw 0
; r3_kpage - DI -> this page's kept record (r3_bdrc; a page mode's page 1:
; the second). Clobbers nothing else
r3_kpage:
    mov di, r3_bdrc
%if R3_PG
    push ax
    mov ax, [r3_dseg]
    cmp ax, [G(RRG_VSEG1)]
    pop ax
    jne .x
    add di, R3_KREC
.x:
%endif
    ret

; =============================================================================
; r3_dplot - this frame's dust, as r3_dstep recorded it: each byte becomes
; old ^ ((old ^ dot) & pixel). ES = COMPOSE.
; =============================================================================
r3_dplot:                           ; (the label WITH its body: the
                                    ; same-offset order moves whole units, 7.5.1)
%if R3_P16
    jmp r3_dplotp
..@r3_dpj:
 %if ..@r3_dpj - r3_dplot < 2 || ..@r3_dpj - r3_dplot > 3
  %error "r3_dplot is not its own body: the label moved without its JMP (7.5.1)"
 %endif
%else
    mov cl, [r3_ndc]
    xor ch, ch
    jcxz r3_dplot0.x
    mov si, [r3_dkc]
    mov di, RRD_DUST                ; (and its entries of the list, which
r3_dplot0:                          ; r3_dirty finishes; r3_fddraw's entry:
.p:                                 ; CX records at SI, their entries at DI)
 %if r3_dplot0 - r3_dplot != 15
  %error "r3_dplot is not its own body: the label moved without its code (7.5.1)"
 %endif
    lodsw                           ; AX = the offset
    mov bx, ax
    lodsw                           ; AL = the bits kept, AH = the colour
    mov dl, [es:bx]
    xor ah, dl
    not al
    and ah, al
    xor dl, ah
    mov [es:bx], dl
 %if R3_HC
    inc si                          ; (no list on a page: ES is the card)
    inc si
 %else
    movsw                           ; x byte, row
 %endif
    loop .p
.x:
    ret
%endif

; =============================================================================
; THE DEBRIS FIELDS (REGULUS-SPEC 12.10.7; rrrender.field_pieces and
; draw_fields are the rule). The packet carries a field as ONE record - its
; centre and radii in pixels, a seed, a count, the tick, two inks and the
; embers' - and R3D makes its pieces from r3_fpts, 32 fixed points of a WRECK
; (clustered, RR_ABI 18): the seed picks the run and its mirror, the radii two
; tables of 16 offsets (sums, no MUL), so a point is two XLATs, its row's
; offset, an XLAT for its pixels and the byte - a dot (two pixels, an ember's
; in the hot ink), a shard (1-3 pixels, tumbling) or, out of the loop, a
; PLATE: R3_FPLR rows of a tumbling shape, one byte a row. Each byte is ONE
; RECORD of the dust's kind: after the dust's (r3_dkc, at most R3_DKMAX
; between them), plotted here as it is made (the planar card's by
; r3_dplotp0 after), so last frame's are erased by r3_erase, listed by
; r3_dirty and kept by page by r3_hswap - the code that always ran for the
; dust. Drawn last of the frame (after the marks and the markers), so a ship
; or a planet never hides debris in front of it. Only a packet with
; RRSF_FIELD reaches here (r3_xtra).
; =============================================================================
r3_fddraw:
    push bp
    mov ax, [r3_w]                  ; the view, into the loop (r3_fdone)
    mov [r3_fdone.w + 1], ax
    mov ax, [r3_h]
    mov [r3_fdone.h + 1], ax
    mov [r3_fdone.ph + 2], al       ; (a plate's rows: the view is under 256)
    mov al, [r3_ndc]
    mov [r3_fdk0], al
    xor ah, ah                      ; x R3_DKSZ (6): shifts, no MUL
    shl ax, 1
    mov di, ax
    shl ax, 1
    add di, ax
    mov bx, [r3_dkc]
    add di, bx                      ; DI -> the next byte record
    add bx, R3_DKSZ * (R3_DKMAX - R3_FPLR)
    mov [r3_fdone.rq + 2], bx       ; a point drawn only while R3_FPLR are left
%if !R3_P16
    mov es, [r3_dseg]
%endif
    mov si, r3_fd
    mov cl, [r3_nfd]
.f:
    push cx
    push si
    call r3_fdone
    pop si
    pop cx
    add si, RRSFD_SIZE
    dec cl
    jnz .f
    mov ax, di                      ; the pieces made
    sub ax, [r3_dkc]
    mov cl, R3_DKSZ
    div cl
    mov cl, al
    sub cl, [r3_fdk0]
    jz .x
    mov [r3_ndc], al
    mov al, [r3_fdk0]               ; SI -> the first of them (x 6, shifts)
    xor ah, ah
    shl ax, 1
    mov si, ax
    shl ax, 1
    add si, ax
    add si, [r3_dkc]
%if R3_P16
    mov dx, GC_PORT
    call r3_dplotp0
    mov word [r3_pink], 0FFFFh      ; (set/reset is nobody's colour now)
    mov word [r3_pink + 2], 0FFFFh
%elif !R3_HC
    mov bl, [r3_fdk0]               ; their entries of the list (r3_dirty
    xor bh, bh                      ; finishes it): x byte, row
    shl bx, 1
    lea di, [bx + RRD_DUST]
    xor ch, ch
    add si, 4
.l:
    movsw
    add si, R3_DKSZ - 2
    loop .l
%endif
.x:
    pop bp
    ret

; r3_line - (AX, BX) to (CX, DX), every pixel of the walk that is in the view
; set to the solid byte [r3_lsol] (rrrender.line), and its boundary points
; recorded. A row is a span, a column a strip; the rest is Bresenham, err
; from major >> 1. ES = COMPOSE.
r3_line:
    cmp bx, dx
    jne .nh
    call r3_lbhv
    cmp ax, cx                      ; horizontal: a span of the solid colour
    jle .h1
    xchg ax, cx
.h1:
    inc cx
    mov dx, bx
    mov si, r3_lpat
    mov bl, [r3_lsol]
    mov [si], bl
    mov [si + 1], bl
    mov [si + 2], bl
    mov [si + 3], bl
    jmp R3_LSPAN
.nh:
    cmp ax, cx
    jne .gen
    call r3_lbhv
    cmp ax, [r3_w]                  ; vertical: one pixel a row
    jae .x
    cmp bx, dx
    jle .v1
    xchg bx, dx
.v1:
    or bx, bx
    jge .v2
    xor bx, bx
.v2:
    mov cx, [r3_h]
    dec cx
    cmp dx, cx
    jle .v3
    mov dx, cx
.v3:
    sub dx, bx
    jl .x
    inc dx
    mov si, ax
%if R3_P16
    shl si, 1
    mov ah, [r3_pix + si]
    not ah
    shl bx, 1
    mov di, [r3_rowtab + bx]
    add di, [r3_lb + si]
%else
    mov al, [r3_lbB + si]           ; (bytes by x: 8.2.1)
    cbw
    shl bx, 1
    mov di, [r3_rowtab + bx]
    add di, ax
    and si, R3_PM
    mov ah, [r3_tpix + si]
    not ah
%endif
    mov cx, dx
    mov bl, [r3_lsol]
    mov dx, [r3_stride]
.vl:
    mov al, [es:di]
    xor al, bl
    and al, ah
    xor al, bl
    mov [es:di], al
    add di, dx
%if R3_HC
    jns .vk                         ; (down the card: R3HSTEP)
    sub di, R3_HWRAP
.vk:
%endif
    loop .vl
.x:
    ret
.gen:
    mov [r3_lnx1], cx               ; (the end: r3_lapc's and R3UX's)
    mov [r3_lny1], dx
    mov si, ax                      ; SI = x, BP = y
    mov bp, bx
    xor bx, bx                      ; BX = the walk's kind (r3_lwalk)
    cmp ax, [r3_w]                  ; both ends in the view (the walk is
    jae .o                          ; monotone between them): the walks with
    cmp cx, [r3_w]                  ; no test (R3UX, R3UY), when the plot is an
    jae .o                          ; OR (a lit dot in COMPOSE) or a VGA's
    cmp bp, [r3_h]                  ; latch write (an EGA's table repeats
    jae .o                          ; its tested walks there)
    cmp dx, [r3_h]
    jae .o
%if R3_P16 == 0
    cmp byte [r3_lsol], 0FFh
    jne .o
%endif
    mov bl, 8
.o:
    sub cx, ax
    jge .g1
    neg cx
    or bl, 2                        ; x steps left
.g1:
    mov [r3_ldx], cx
    mov word [r3_lsy], 1
    mov ax, [r3_stride]
    sub dx, bp
    jge .g2
    neg dx
    mov word [r3_lsy], -1
    neg ax
.g2:
    mov [r3_lst], ax                ; a row's step in COMPOSE
    mov [r3_ldy], dx
%if R3_HC
    call r3_hlset                   ; the card's: by the bank (R3HSTEP)
%endif
    cmp cx, dx
    jae .g3
    or bl, 4                        ; y major
    mov cx, dx
.g3:
    call r3_lkof                    ; (CX = the steps)
%if R3_P16
    mov ax, [word r3_lwalkv + bx]   ; (a VGA's walks or an EGA's: r3_pgeom)
..@r3_cp8:
%else
    mov ax, [r3_lwalk + bx]         ; (the format's)
%endif
    mov [r3_lwp], ax
%if R3_HC
    mov ax, bp                      ; DI = (x0, y0)'s byte on the card, for
    call r3_hrow                    ; any row: the bank arithmetic is modular
    mov di, ax                      ; (R3HSTEP), so a walk from outside the
%else                               ; view reaches it on the right byte
    mov ax, bp                      ; DI = (x0, y0)'s byte, AH its pixel -
    imul word [r3_stride]           ; wherever it is: a pixel outside the
    add ax, strict word RR_COMP_PIX ; view is walked and not written (row 0's
..@r3_cp9:                          ; offset: planar, on the card)
    mov di, ax
%endif
    mov ax, si
    mov cl, R3_SH
    sar ax, cl
    add di, ax
    mov bl, R3_PM
    xor bh, bh
    and bx, si
%if R3_P16
    shl bx, 1
    mov ah, [r3_pix + bx]           ; (x & pm's pixel is x's)
%else
    mov ah, [r3_tpix + bx]          ; (the phase's pixel)
%endif
    mov bl, [r3_lsol]               ; BL = the colour
    jmp [r3_lwp]

%assign R3NPLOT 0
%define R3UM(b, k) ((((1 << (b)) - 1) << (8 - (b) * ((k) + 1))) & 0FFh)



%if R3_PG == 0                     ; (a page: no list)

; =============================================================================
; r3_dirty - rrrender.dirty_list and line_dirty: slot by slot (the
; backdrop, the objects), this frame's box and last frame's - their union
; when both exist and touch, else this frame's then last frame's (r3_pair);
; the lines' pieces; then this frame's dust bytes and last frame's. This
; frame's boxes, pieces and dust become last frame's.
; ES = COMPOSE.
; =============================================================================
r3_dirty:
    mov di, RRD_RECT
    xor dx, dx                      ; DL = rectangles
    mov si, r3_cur
    mov bx, r3_prv
    call r3_pair                    ; (the backdrop's: r3_pairil while
..@r3_ilp_p    equ $ - 2               ; interlace-aware)
    add si, 4
    add bx, 4
    call r3_pair
    add si, 4
    add bx, 4
    call r3_pair                    ; (r3_pairend while interlace-aware: the
..@r3_ilp_q    equ $ - 2               ; interlaced rectangles listed last)
    mov [es:RRD_NRECT], dl
    ; the lines' pieces: line by line, this frame's, then last frame's but
    ; one equal to this frame's piece at its place (rrrender.line_dirty)
    mov di, RRD_LRECT
    xor dx, dx                      ; DL = rectangles, DH = j
    mov al, [r3_nln]                ; lines either frame drew
    cmp al, [r3_pnln]
    jae .m
    mov al, [r3_pnln]
.m:
    or al, al
    jz .ld
    mov [r3_lki], al
    mov si, [r3_lpc]
    mov bx, [r3_lpp]
    xor bp, bp                      ; BP = k
.k:
    xor cx, cx                      ; CL = this frame's pieces, CH = last's
    mov ax, bp
    cmp al, [r3_nln]
    jae .k1
    push bx
    mov bx, [r3_lnc]
    add bx, bp
    mov cl, [bx]
    pop bx
.k1:
    cmp al, [r3_pnln]
    jae .k2
    push bx
    mov bx, [r3_lnp]
    add bx, bp
    mov ch, [bx]
    pop bx
.k2:
    push si
    push cx
    or cl, cl
    jz .c2
.c1:
    cmp byte [si + 3], 0
    je .c1n
    call r3_lput
.c1n:
    add si, 4
    dec cl
    jnz .c1
.c2:
    pop cx
    pop si
    push si
    push bx
    xor dh, dh
    or ch, ch
    jz .c4
.c3:
    cmp byte [bx + 3], 0
    je .c3n
    cmp dh, cl
    jae .c3p
    mov ax, [si]
    cmp ax, [bx]
    jne .c3p
    mov ax, [si + 2]
    cmp ax, [bx + 2]
    je .c3n
.c3p:
    xchg si, bx
    call r3_lput
    xchg si, bx
.c3n:
    add si, 4
    add bx, 4
    inc dh
    dec ch
    jnz .c3
.c4:
    pop bx
    pop si
    add si, R3_LMAXP * 4
    add bx, R3_LMAXP * 4
    inc bp
    dec byte [r3_lki]
    jnz .k
.ld:
    mov [es:RRD_NLRECT], dl
    mov al, [r3_ndc]                ; the dust: this frame's (r3_dplot
    xor ah, ah                      ; wrote them), last frame's
    shl ax, 1
    add ax, RRD_DUST
    mov di, ax
    xor ch, ch
    mov si, [r3_dkp]
    mov cl, [r3_ndp]
    call r3_dlist
    mov al, [r3_ndc]
    add al, [r3_ndp]
    mov [es:RRD_NDUST], al
%endif
r3_dswap:
    push ds                         ; this frame's -> last frame's
    pop es
    mov si, r3_cur
    mov di, r3_prv
    mov cx, R3_NSLOT * 2            ; (R3_HSZ / 2 while interlace-aware)
..@r3_ilp_s    equ $ - 2
    rep movsw
    mov al, [r3_nln]
    mov [r3_pnln], al
    mov al, [r3_ndc]
    mov [r3_ndp], al
    mov ax, [r3_dkc]                ; (the double buffers trade places)
    xchg ax, [r3_dkp]
    mov [r3_dkc], ax
    mov ax, [r3_lpc]
    xchg ax, [r3_lpp]
    mov [r3_lpc], ax
    mov ax, [r3_lnc]
    xchg ax, [r3_lnp]
    mov [r3_lnc], ax
    ret

%if R3_PG == 0                     ; (a page: no list)
; r3_dlist - CX dust records at SI: their (x byte, row) to ES:DI
r3_dlist:
    jcxz .x
.l:
    mov ax, [si + 4]
    stosw
    add si, R3_DKSZ
    loop .l
.x:
    ret

; r3_pair - SI -> this frame's box, BX -> last frame's (row1 0: none): their
; union when both exist and touch, else this frame's then last frame's, to
; ES:DI as (x0, y0, x1 - x0, y1 - y0); DL += each. Keeps SI, BX.
r3_pair:
    cmp byte [si + 3], 0
    je .bonly
    cmp byte [bx + 3], 0
    je r3_put
    mov al, [si]                    ; a[0] <= b[2], b[0] <= a[2],
    cmp al, [bx + 2]                ; a[1] <= b[3], b[1] <= a[3]
    ja .both
    mov al, [bx]
    cmp al, [si + 2]
    ja .both
    mov al, [si + 1]
    cmp al, [bx + 3]
    ja .both
    mov al, [bx + 1]
    cmp al, [si + 3]
    ja .both
    mov ax, [si]                    ; the union
    cmp al, [bx]
    jbe .u0
    mov al, [bx]
.u0:
    cmp ah, [bx + 1]
    jbe .u1
    mov ah, [bx + 1]
.u1:
    stosw
    mov cx, ax
    mov ax, [si + 2]
    cmp al, [bx + 2]
    jae .u2
    mov al, [bx + 2]
.u2:
    cmp ah, [bx + 3]
    jae .u3
    mov ah, [bx + 3]
.u3:
    sub al, cl
    sub ah, ch
    stosw
    inc dl
    ret
.both:
    call r3_put
.bonly:
    cmp byte [bx + 3], 0
    je .x
    xchg si, bx
    call r3_put
    xchg si, bx
.x:
    ret

; r3_lput - r3_put for a line's piece, unless it lies inside one of the
; slots' rectangles already listed (rrrender.render: VID would copy it twice)
r3_lput:
    push cx
    push bx
    mov cl, [es:RRD_NRECT]          ; (while interlace-aware: [r3_nfull], NOP
..@r3_ilp_l    equ $ - 5               ; - not the interlaced rectangles, listed
    or cl, cl                       ; after these: their odd rows are not copied)
    jz .put
    mov bx, RRD_RECT
.r:
    mov ax, [es:bx]                 ; AL = xb, AH = y
    cmp [si], al
    jb .n
    cmp [si + 1], ah
    jb .n
    add ax, [es:bx + 2]             ; AL = xb + wb, AH = y + h
    cmp [si + 2], al
    ja .n
    cmp [si + 3], ah
    jbe .in
.n:
    add bx, 4
    dec cl
    jnz .r
.put:
    pop bx
    pop cx
    jmp short r3_put
.in:
    pop bx
    pop cx
    ret

; r3_put - SI -> a box: (x0, y0, x1 - x0, y1 - y0) at ES:DI; DL += 1
r3_put:
    mov ax, [si]
    stosw
    mov ax, [si + 2]
    sub al, [si]
    sub ah, [si + 1]
    stosw
    inc dl
    ret

; INTERLACE-AWARE (REGULUS-SPEC 5.4, 11.3.1): what r3_iltab's patches call
; while a packet asks for an interlaced backdrop or a history holds one. In
; every other frame none of this is reached.
; r3_pairil - r3_pair for the backdrop's slot: [r3_pfa], [r3_pfb] = this
; frame's box and last frame's were drawn INTERLACED - a union is so only
; when both were - and r3_putx lists it so, to the side (r3_ilr).
r3_pairil:
    mov al, [r3_cur + R3_IL]
    mov ah, [r3_prv + R3_IL]
    mov [r3_pfa], ax
    mov byte [r3_nil], 0
    cmp byte [r3_bkp], 0            ; KEPT (11.3.5): listed by neither frame
    jne r3_pairx.x
; r3_pairx - r3_pair with the flags. Keeps SI, BX.
r3_pairx:
    cmp byte [si + 3], 0
    je .bonly
    cmp byte [bx + 3], 0
    je .aonly
    mov al, [si]                    ; a[0] <= b[2], b[0] <= a[2],
    cmp al, [bx + 2]                ; a[1] <= b[3], b[1] <= a[3]
    ja .both
    mov al, [bx]
    cmp al, [si + 2]
    ja .both
    mov al, [si + 1]
    cmp al, [bx + 3]
    ja .both
    mov al, [bx + 1]
    cmp al, [si + 3]
    ja .both
    mov ax, [si]                    ; the union
    cmp al, [bx]
    jbe .u0
    mov al, [bx]
.u0:
    cmp ah, [bx + 1]
    jbe .u1
    mov ah, [bx + 1]
.u1:
    mov [r3_ubox], ax
    mov cx, ax
    mov ax, [si + 2]
    cmp al, [bx + 2]
    jae .u2
    mov al, [bx + 2]
.u2:
    cmp ah, [bx + 3]
    jae .u3
    mov ah, [bx + 3]
.u3:
    mov [r3_ubox + 2], ax
    xchg ax, cx
    mov ch, [r3_pfa]                ; both interlaced: so is the union
    and ch, [r3_pfb]
    jnz .ul
    stosw
    mov ax, [r3_ubox + 2]
    sub al, [r3_ubox]
    sub ah, [r3_ubox + 1]
    stosw
    inc dl
    ret
.ul:
    mov [r3_putl], ch
    push si
    mov si, r3_ubox
    call r3_putx
    pop si
    ret
.both:
.aonly:
    mov al, [r3_pfa]
    mov [r3_putl], al
    call r3_putx
.bonly:
    cmp byte [bx + 3], 0
    je .x
    mov al, [r3_pfb]
    mov [r3_putl], al
    xchg si, bx
    call r3_putx
    xchg si, bx
.x:
    ret

; r3_pairend - the last slot's r3_pair, then the INTERLACED rectangles, last
; (a piece is never inside one: r3_lput looks at the first r3_nfull), and
; RRDN_ILACE in the count DL: VID's door to its interlaced pass (8.2)
r3_pairend:
    call r3_pair
    mov [r3_nfull], dl
    mov cl, [r3_nil]
    xor ch, ch
    jcxz .ni
    add dl, cl
    or dl, RRDN_ILACE
    shl cx, 1
    push si
    mov si, r3_ilr
    rep movsw
    pop si
.ni:
    ret

; r3_putx - r3_put, or with [r3_putl] INTERLACED (rrrender.lace_box): (x0,
; y0e, (x1 - x0) | RRDR_ILACE, n), y0e its first even row and n its even rows
; (none, nothing), kept in r3_ilr for r3_pairend to list after every other
r3_putx:
    cmp byte [r3_putl], 0
    je r3_put
    push bx                         ; (to the side, r3_ilr: listed after the
    mov bl, [r3_nil]                ; rest)
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ah, [si + 1]
    inc ah
    and ah, 0FEh                    ; AH = y0e
    mov cl, [si + 3]
    sub cl, ah                      ; CL = the rows from it
    jbe .y
    inc cl
    shr cl, 1                       ; CL = n
    mov al, [si]
    mov [r3_ilr + bx], ax
    mov al, [si + 2]
    sub al, [si]
    or al, RRDR_ILACE
    mov ah, cl
    mov [r3_ilr + bx + 2], ax
    inc byte [r3_nil]
.y:
    pop bx
    ret
%endif
%if R3_PG
%include "rr3dp.inc"                ; a page's path: planar (REGULUS-SPEC 8.3)
%endif                              ; and the Hercules card's (8.4)

; (R3_NPLOT, r3_dpatch's count, is defined AT r3_ppat - the table it counts -
; never here: the walks after r3_setgeom (R3UX/R3UY) plot too, and an equ
; taken before them counted 0 of rr3dh/rr3dk/rr3dc's 8 sites, so r3_dpatch's
; `loop` ran 65,536 times patching its whole segment - REGULUS-SPEC 7.5.1)

; =============================================================================
; r3_setgeom - the geometry record changed (or this is the first frame): pick
; the format, check its view against the table row the reference renders
; with, build the by-x and by-row tables, clear COMPOSE. r3_fmt = 0 = nothing
; we can draw.
; =============================================================================
r3_setgeom:
    mov word [r3_sub], 0            ; a mode set ends a SUB-WINDOW (17.9)
    mov word [r3_sub + 2], 0
r3_setgeom1:                        ; (r3_nvdoor's entry: r3_sub as it is)
    mov al, [G(RRG_GEN)]
    mov [r3_gen], al
    mov byte [r3_fmt], 0
    push ds
    pop es
    mov di, r3_prv                  ; no last frame
    mov cx, R3_HSZ / 2
    xor ax, ax
    rep stosw
    mov bx, 2                       ; ...so none interlaced: the options'
    call r3_ilset                   ; patches out (REGULUS-SPEC 5.4)
    mov byte [r3_ndp], 0
    mov byte [r3_pnln], 0
    mov byte [r3_mvok], 0           ; the dust's F table: none yet
    mov word [r3_mbase], 0
    mov word [r3_dkc], r3_dkA       ; the dust's double buffers
    mov word [r3_dkp], r3_dkB
    mov word [r3_lpc], r3_lpA       ; ...and the lines'
    mov word [r3_lpp], r3_lpB
    mov word [r3_lnc], r3_lnA
    mov word [r3_lnp], r3_lnB
    mov al, [G(RRG_FMT)]
    mov si, r3_fmts
.f:
    cmp byte [si], 0
    je .no
    cmp al, [si]
    je .got
    add si, FR_SIZE
    jmp short .f
.got:
%if R3_P16
    xor ax, ax                      ; VP's mode 0Dh on a VGA, or an EGA's?
    test byte [G(RRG_FLAGS)], RRGF_VGA
    jz .pf
    inc ax
.pf:
    mov [r3_vga], al
    push si                         ; (2026-12-19) a core set from the first
    xor ax, ax                      ; frame: r3_sksl is bss, 0 at a load, and
    call r3_pcore                   ; an edge stored through it before an
    pop si                          ; object's r3_pcore wrote the HEADER
%endif                              ; (regulusmega's door 2: RRE_MAGIC)
    mov bx, [si + FR_GEOM]          ; rrgeom.inc: w h stride ox oy fx16 fy16 F7x F7y
    mov ax, [bx]
    cmp ax, [G(RRG_VW)]
    jne .no
    mov [r3_w], ax
    shr ax, 1
    mov [r3_w2], ax
    mov ax, [bx + 2]
    cmp ax, [G(RRG_VH)]
    jne .no
    mov [r3_h], ax
    shr ax, 1
    mov [r3_h2], ax
    mov ax, [bx + 4]
    cmp ax, [G(RRG_VSTRIDE)]
    jne .no
    mov [r3_stride], ax
    mov [r3_fst], ax                ; (r3_fillbox's row step: r3_fillil's x2)
    call r3_subgeom                 ; a SUB-WINDOW: its w, h and offset (17.9)
    mov ax, [r3_w]
    mov cl, 3
    shl ax, cl
    mov [r3_w8], ax
    shl ax, 1
    shl ax, 1
    mov [r3_w32], ax                ; rrrender dust_consts W32 = w * 32
    shl ax, 1
    mov [r3_w64], ax
%if R3_PG == 0                     ; (a page: the card, not COMPOSE)
    mov ax, [r3_h]                  ; the pixels end inside COMPOSE (8.2.1:
    mul word [r3_stride]            ; its RRD_FRAME, a word erase's odd byte)
    add ax, RR_COMP_PIX
 %if R3_FMT == RRF_1BPP
    cmp ax, RR_COMP_PIX + RRD_FRAME1 - 2
 %else
    cmp ax, RR_COMP_PIX + RRD_FRAME2 - 2
 %endif
    ja .no
%endif
    mov ax, [r3_h]
    mov cl, 3
    shl ax, cl
    mov [r3_h8], ax
    shl ax, 1
    shl ax, 1
    mov [r3_h32], ax
    shl ax, 1
    mov [r3_h64], ax
    push si
    lea si, [bx + 10]
    mov di, r3_fx16
    mov cx, 4                       ; fx16 fy16 F7x F7y
    rep movsw
    pop si
    mov ax, [r3_fx16]               ; KX = (fx16 * 25736 + 8192) >> 14
    call r3_kturn
    mov [r3_kx], ax
    mov ax, [r3_fy16]
    call r3_kturn
    mov [r3_ky], ax
    mov ax, [r3_fx16]               ; a marker's half-width a row, 8.8:
    xor dx, dx                      ; (fx16 << 8) / fy16 (rrrender.mark_hwq)
    mov dl, ah
    mov ah, al
    xor al, al
    div word [r3_fy16]
    mov [r3_hwq], ax
    mov ax, [si + FR_INKS]
    mov [r3_inks], ax
    cmp word [r3_w], R3_WMAX        ; (the tables' room)
    ja .no
    cmp word [r3_h], R3_HMAX
    ja .no
    mov al, [si]
    mov [r3_fmt], al
    ; the row offsets: r3_rowtab[y] = RR_COMP_PIX + y * stride, y = 0..h -
    ; on the planar card, the view's row y on a page: (VY + y) * stride + VXB
%if R3_HC
    call r3_hgeom                   ; the card's rows, the card's row step
    jc .no
%else
 %if R3_P16
    mov ax, [G(RRG_VY)]
    mul word [r3_stride]
    add ax, [G(RRG_VXB)]
 %else
    mov ax, RR_COMP_PIX
 %endif
    add ax, [r3_suboff]             ; (a sub-window's first byte, 17.9)
    mov [..@r3_cp9 - 2], ax         ; (the line walk's row 0)
    mov di, r3_rowtab
    mov cx, [r3_h]
    inc cx
.rt:
    stosw
    add ax, [r3_stride]
    loop .rt
%endif
    ; by x (words): r3_lb[x] = x >> sh, r3_lm[x] = ~(FF >> (bpp * (x & pm)));
    ; r3_rt[x + 1] = x >> sh | ~((FF << (bpp * (pm - (x & pm)))) & FF) << 8
    ; (rrrender span: b0, ~m0 by x0; b1, ~m1 by x1 - 1: the bits KEPT);
    ; r3_pix[x] (r3_lm's odd bytes) = the pixel's own bits
%if R3_P16 == 0
    ; (a byte column's pixels share everything but the phase: the phase's
    ; masks are the build's, r3_tlm, r3_tpix, r3_trm - then a copy a pixel)
    mov cx, R3_PM + 1               ; CX = pixels a byte
    xor bx, bx                      ; BX = x
    xor dx, dx                      ; DX = x >> sh
    xor di, di                      ; DI = x & pm
.lx:
    mov al, [r3_tlm + di]           ; (no word tables by x since 11.4.2)
    mov [r3_lmB + bx], al           ; the cores' byte tables: x0 = x's
    not al                          ; first byte, its kept bits (and drawn:
    mov [r3_lmN + bx], al           ; lmN, rmN)...
    mov [r3_lbB + bx], dl
    mov ah, [r3_trm + di]
    mov al, dl
    mov [r3_rmB + 1 + bx], ah       ; ...and x1 = x + 1's last byte less one
    not ah                          ; (its middle's count is then rbB - lbB)
    mov [r3_rmN + 1 + bx], ah
    dec al
    mov [r3_rbB + 1 + bx], al
    inc di
    cmp di, cx
    jb .lxn
    xor di, di
    inc dx
.lxn:
    inc bx
    cmp bx, [r3_w]
    jb .lx
%else
    xor bx, bx
.lx:
    mov dx, bx
    mov cl, R3_SH
    shr dx, cl                      ; DX = x >> sh
    mov si, bx
    shl si, 1
    mov [r3_lb + si], dx
    mov al, bl                      ; (planar: a bit a pixel on a plane,
    and al, R3_PM                   ; bpp 1 - the phase is the shift)
    mov ch, al
    mov cl, al
    mov al, 0FFh
    shr al, cl
    mov ah, al
    not al                          ; (kept: the bits OUTSIDE the span)
    mov [r3_lm + si], al
    mov al, ah                      ; the pixel: FF >> i less FF >> (i + 1)
    mov ah, 0FFh
    inc cx
    shr ah, cl
    xor al, ah
    mov [r3_pix + si], al
    mov al, R3_PM
    sub al, ch
    mov cl, al
    mov ah, 0FFh
    shl ah, cl
    not ah
    mov al, dl
    mov [r3_rt + 2 + si], ax
%if R3_P16 == 0
    mov [r3_rmB + 1 + bx], ah       ; the cores' byte tables: x1 = x + 1's
    not ah                          ; last byte less one (its middle's count
    mov [r3_rmN + 1 + bx], ah       ; is then rbB - lbB) and kept bits (and
    dec ax                          ; drawn: rmN, lmN)
    mov [r3_rbB + 1 + bx], al
    mov [r3_lbB + bx], dl           ; ...and x0 = x's first byte, its kept
    mov al, [r3_lm + si]            ; bits
    mov [r3_lmB + bx], al
    not al
    mov [r3_lmN + bx], al
%endif
    inc bx
    cmp bx, [r3_w]
    jb .lx
%endif
    ; THE MARGINS (11.3.3.2): R3_XM entries past each side, the clamp made
    ; in the tables - an x0 left of the view is 0's (its first byte, every
    ; bit taken), an x1 at or left of 0 keeps every bit of byte 0, an x0 at
    ; or right of w keeps every bit of the last byte, an x1 right of w is
    ; w's. A row that clamps to nothing is then ONE byte of the view's own
    ; row written back as it was (the core's one-byte path: kept = FF)
%if R3_P16 == 0
    mov bx, -R3_XM                  ; (the byte tables made directly, 8.2.1)
.ml:
    mov byte [r3_rbB + bx], 0FFh    ; x1 = -R3_XM..0: byte 0, every bit kept
    mov byte [r3_rmB + bx], 0FFh
    mov byte [r3_rmN + bx], 0
    or bx, bx
    jz .mh0
    mov byte [r3_lbB + bx], 0       ; x0 = -R3_XM..-1: byte 0, every bit taken
    mov byte [r3_lmB + bx], 0
    mov byte [r3_lmN + bx], 0FFh
    inc bx
    jmp short .ml
.mh0:
    mov bx, [r3_w]                  ; x = w..w + R3_XM: x0 the last byte,
    mov al, [r3_lbB + bx - 1]       ; every bit kept; x1 w's
    mov dl, [r3_rbB + bx]
    mov dh, [r3_rmB + bx]
    mov ah, [r3_rmN + bx]
    mov cx, R3_XM + 1
.mh:
    mov [r3_lbB + bx], al
    mov byte [r3_lmB + bx], 0FFh
    mov byte [r3_lmN + bx], 0
    mov [r3_rbB + bx], dl
    mov [r3_rmB + bx], dh
    mov [r3_rmN + bx], ah
    inc bx
    loop .mh
%else
    mov bx, -2
    mov cx, R3_XM
.ml:
    mov word [r3_lb + bx], 0
    mov byte [r3_lm + bx], 0
    mov word [r3_rt + bx], 0FF00h
    dec bx
    dec bx
    loop .ml
    mov word [r3_rt], 0FF00h
    mov bx, [r3_w]
    shl bx, 1
    mov ax, [r3_lb + bx - 2]
    mov dx, [r3_rt + bx]
    mov cx, R3_XM
.mh:
    mov [r3_lb + bx], ax
    mov byte [r3_lm + bx], 0FFh
    mov [r3_rt + bx + 2], dx
    inc bx
    inc bx
    loop .mh
%endif
    call r3_dpatch
    mov word [r3_pink], 0FFFFh      ; no ink patched yet
    mov word [r3_pink + 2], 0FFFFh
    mov byte [r3_skr + K_ST], 0      ; (no ship kept: the view is another)
    mov byte [r3_skr + R3_KSZ + K_ST], 0
    push ds                         ; (no disc kept - INIT's bss may be stale)
    pop es
    cld
    mov di, r3_tkey
    mov cx, R3_TKN
    xor ax, ax
    rep stosw
    mov [r3_tkn], ax
%if R3_P16
    call r3_pgeom                   ; the card's cores (a VGA's or an EGA's)
    jmp r3_pclear                   ; both pages' views black
%else
    ; the view width and the stride into the cores
    mov ax, [r3_w]
    mov [r3c_clip.w0 - 2], ax
    mov [r3c_clip.w1 - 2], ax
    mov [r3c_cw.w0 - 2], ax
    mov [r3c_cw.w1 - 2], ax
    mov [r3c_tab.w0 - 2], ax
    mov [r3c_tab.w1 - 2], ax
    mov byte [r3_tpink], 0FFh       ; (the kept spans' core: no ink patched)
 %if R3_HC
    jmp r3_pclear                   ; (the card's step is the cores' own)
 %else
    mov al, [r3_stride]
  %assign ph 0
  %rep 2
    mov [r3c_clip.sb %+ ph + 2], al
    mov [r3c_free.sb %+ ph + 2], al
    mov [r3c_cw.sb %+ ph + 2], al
    mov [r3c_fw.sb %+ ph + 2], al
    mov [r3c_tab.sb %+ ph + 2], al
   %assign ph ph + 1
  %endrep
    mov es, [rr_ctx + RRC_COMPOSE]  ; a black view and an empty list
    mov ax, [G(RRG_VH)]             ; (the whole view's: a sub-window's too)
    mul word [r3_stride]
    add ax, RR_COMP_PIX
    shr ax, 1
    mov cx, ax
    xor di, di
    xor ax, ax
    rep stosw
 %endif
%endif
.no:
    ret

; r3_fdone - SI -> a field record, DI -> the next byte record: its pieces
; (rrrender.field_pieces), a point drawn only while R3_FPLR records are left.
; -> DI past them. The field's constants are PATCHED into the loop (its
; centre, the last point, the inks, the shards' and plates' masks, its mirror
; as the signs' jumps; r3_fddraw the view and the records' limit): a piece
; reads no variable
r3_fdone:
    mov ax, [si + RRSFD_CX]
    mov [.cx + 1], ax
    mov ax, [si + RRSFD_CY]
    mov [.cy + 1], ax
    mov bl, [si + RRSFD_TICK]       ; the shards' masks: TUMBLE by (tick >> 2)
    shr bl, 1                       ; for a point whose phase is 0, by
    shr bl, 1                       ; (tick >> 2) + 2 for the others
    mov dl, bl
    and bx, 3
    mov al, [r3_ftb + bx]
    mov [.sa + 1], al
    xor bl, 2
    mov al, [r3_ftb + bx]
    mov [.sb + 1], al
    shr dl, 1                       ; the plates' shapes likewise by (tick >> 3)
    and dx, 3
    mov bx, dx
    shl bx, 1
    mov ax, [r3_fpls + bx]
    mov [.pa + 2], ax
    xor bl, 4
    mov ax, [r3_fpls + bx]
    mov [.pb + 2], ax
    mov dx, [si + RRSFD_SEED]
    mov ax, [si + RRSFD_INK]        ; the inks are patched only when the
    mov cl, [si + RRSFD_N]          ; record's seed, n, inks or embers' ink
    mov ch, [si + RRSFD_HOT]        ; moved (a field at rest: once)
    cmp dx, [r3_fdks]
    jne .nk
    cmp ax, [r3_fdks + 2]
    jne .nk
    cmp cx, [r3_fdks + 4]
    je .kk
.nk:
    mov [r3_fdks], dx
    mov [r3_fdks + 2], ax
    mov [r3_fdks + 4], cx
    mov bl, al                      ; THE INKS: ink0 the dots and the plates'
    xor bh, bh                      ; bodies, ink1 the shards and the plates'
    mov al, [r3_dsol + bx]          ; top rows, the hot ink the EMBERS (ink0's
    mov [.c0 + 1], al               ; while RRSFD_COLD)
    mov [.p0 + 1], al
    cmp ch, RRSFD_COLD
    je .i
    mov bl, ch
    mov al, [r3_dsol + bx]
.i:
    mov [.ce + 1], al
    mov bl, ah
    mov al, [r3_dsol + bx]
    mov [.c1 + 1], al
    mov [.p1 + 1], al
.kk:
    mov al, cl                      ; THE POINTS (12.10.7): n, at most
    cmp al, RRSFD_MAXN              ; RRSFD_MAXN, of the run at (seed & 7) * 2
    jbe .n1
    mov al, RRSFD_MAXN
.n1:
    mov ah, dl
    and ah, 7
    mov cx, ax                      ; CL = n, CH = the run
    mov ax, [si + RRSFD_RX]         ; THE SCALES rrx = (r rx) >> 7, rry = (r
    cmp ax, [r3_fska]               ; ry) >> 7, a point's: made when the
    jne .sc                         ; radii, the run or n moved
    cmp cx, [r3_fska + 2]
    je .ro
.sc:
    mov [r3_fska], ax
    mov [r3_fska + 2], cx
    mov word [r3_fskb], 0FFFFh      ; (and the turn made again)
    push si
    push dx
    push di
    mov bx, ax                      ; BL = rx, BH = ry
    mov al, ch                      ; SI -> the run's first point (x 6: a
    xor ah, ah                      ; point 3 bytes, the run 2 points a step)
    shl ax, 1
    mov si, ax
    shl ax, 1
    add si, ax
    add si, r3_fpts + 1             ; (its r)
    mov di, r3_frr
    xor ch, ch
    mov al, cl                      ; the loop's end: r3_frot + 3n
    xor ah, ah
    mov dx, ax
    shl ax, 1
    add ax, dx
    add ax, r3_frot
    mov [.e + 2], ax
    jcxz .sd
.s1:
    mov al, [si]
    mul bl
    shl ax, 1
    mov [di], ah
    mov al, [si]
    mul bh
    shl ax, 1
    mov [di + 1], ah
    add si, 3
    inc di
    inc di
    loop .s1
.sd:
    pop di
    pop dx
    pop si
.ro:
    mov al, [si + RRSFD_ROLL]       ; THE TURN (RR_ABI 20): X = (rrx COS[b])
    mov ah, dh                      ; >> 7, Y = (rry COS[b - 64]) >> 7, b = the
    and ah, 81h                     ; point's angle mirrored (x: 128 - a; y:
    cmp ax, [r3_fskb]               ; -a) and turned by the roll; made when
    je .k                           ; the roll, the mirror or the scales moved
    mov [r3_fskb], ax
    mov cl, 0D8h                    ; one mirror: NEG AL; none or both: MOV AL,
    test ah, 80h                    ; AL (2 bytes, a no-op)
    jz .m1
    add al, 128                     ; (x's: + 128)
.m1:
    mov [.ra + 1], al
    test ah, 81h
    jz .m2
    jpe .m2                         ; (both bits: even parity)
    mov byte [.rn], 0F6h
    mov [.rn + 1], cl
    jmp short .m3
.m2:
    mov word [.rn], 0C08Ah
.m3:
    push si
    push di
    mov cl, [r3_fska + 2]           ; n
    xor ch, ch
    jcxz .rd
    mov al, [r3_fska + 3]           ; the run's first point
    xor ah, ah
    shl ax, 1
    mov si, ax
    shl ax, 1
    add si, ax
    add si, r3_fpts
    mov di, r3_frr
    mov bp, r3_frot
    mov bx, r3_fcos
.r1:
    mov al, [si + 2]                ; a
.rn: neg al
.ra: add al, strict byte 0
    mov dh, al
    xlat                            ; COS[b]
    imul byte [di]
    shl ax, 1
    mov dl, ah                      ; X
    mov al, dh
    sub al, 64
    xlat                            ; COS[b - 64] = SIN[b]
    imul byte [di + 1]
    shl ax, 1
    mov al, [si]                    ; the flags
    mov [ds:bp], al
    mov [ds:bp + 1], dl
    mov [ds:bp + 2], ah             ; Y
    add si, 3
    inc di
    inc di
    add bp, 3
    loop .r1
.rd:
    pop di
    pop si
.k:
    mov si, r3_frot                 ; SI = the turned points, BX = the masks,
    mov bx, r3_ftab                 ; DI = the records, CX = x, BP = the byte
    jmp .e
.p:
    lodsb                           ; DL = the flags: plate 80h, shard 40h,
    mov dl, al                      ; phase 20h, ember 10h
    lodsw                           ; AL = X, AH = Y
    mov dh, ah
    cbw
.cx: add ax, strict word 0
.w: cmp ax, strict word 0           ; (unsigned: either side)
    jae .e
    mov cx, ax                      ; CX = x
    mov al, dh
    cbw
    neg ax                          ; (y = cy - Y)
.cy: add ax, strict word 0
.h: cmp ax, strict word 0
    jae .e
.rq: cmp di, strict word 0          ; (fewer than R3_FPLR records left: done)
    ja .r
    or dl, dl                       ; a PLATE: out of the loop
    js .pl
    mov dh, al                      ; DH = the row
    mov bp, ax
    shl bp, 1
    mov bp, [ds:bp + r3_rowtab]
    mov ax, cx
%rep R3_SH
    shr ax, 1
%endrep
    add bp, ax                      ; BP = the byte's offset
    mov ah, dh
    mov [di + 4], ax                ; the x byte, the row
    mov [di], bp
    mov al, cl                      ; the pixels: the mask table by x & pm
    and al, R3_PM
    test dl, 40h                    ; (the point's flags: a shard, its phase,
    jz .d                           ; an ember)
    test dl, 20h                    ; a SHARD: TUMBLE pixels in ink1, cut at
    jnz .sb                         ; its byte's end
.sa: add al, strict byte 0
    jmp short .c1
.sb: add al, strict byte 0
.c1: mov ah, strict byte 0
    jmp short .m
.d: add al, R3_FTDOT + 8            ; a DOT: two pixels in ink0 - an EMBER's
    test dl, 10h                    ; (ex's bit 4) in the hot ink
    jnz .ce
.c0: mov ah, strict byte 0
    jmp short .m
.ce: mov ah, strict byte 0
.m:
    xlat
    not al
    mov [di + 2], ax                ; the bits kept, the colour
%if !R3_P16
    not al
    mov dl, [es:bp]                 ; plotted (the dust's r3_dplot0)
    xor ah, dl
    and ah, al
    xor dl, ah
    mov [es:bp], dl
%endif
    add di, R3_DKSZ
.e: cmp si, strict word 0           ; (the last point)
    jae .r
    jmp .p
.r:
    ret
.pl:                                ; A PLATE: AL = its row, CX = x, DL = ex:
    push si                         ; R3_FPLR rows of its shape's masks by x &
    push bx                         ; pm (the plate placed in x's byte), the
    mov dh, al                      ; top one in ink1, the rest in ink0; a
    mov bl, cl                      ; row past the view's bottom ends it
    and bx, R3_PM
    test dl, 20h                    ; (its phase's shape)
    jnz .pb
.pa: add bx, strict word 0
    jmp short .pc
.pb: add bx, strict word 0
.pc:
    mov si, cx
%rep R3_SH
    shr si, 1
%endrep                             ; SI = its byte in a row
.p1: mov ah, strict byte 0
    mov dl, R3_FPLR
.pr:
.ph: cmp dh, strict byte 0
    jae .pd
    mov cl, dh
    xor ch, ch
    mov bp, cx
    shl bp, 1
    mov bp, [ds:bp + r3_rowtab]
    add bp, si                      ; BP = the byte's offset
    mov [di], bp
    mov cx, si
    mov ch, dh
    mov [di + 4], cx                ; the x byte, the row
    mov al, [bx]                    ; the row's pixels
    not al
    mov [di + 2], ax                ; the bits kept, the colour
%if !R3_P16
    not al
    mov cl, [es:bp]                 ; plotted
    mov ch, ah
    xor ch, cl
    and ch, al
    xor cl, ch
    mov [es:bp], cl
%endif
    add di, R3_DKSZ
    add bx, R3_PM + 1
    inc dh
.p0: mov ah, strict byte 0
    dec dl
    jnz .pr
.pd:
    pop bx
    pop si
    jmp .e
%if R3_FMT == RRF_2BPP
r3_fplm:
; field_plate_masks 2bpp
    db 0FFh, 0FFh, 0FFh, 0FFh, 0FCh, 03Fh, 03Fh, 03Fh, 0FCh, 03Fh, 03Fh, 03Fh, 03Fh, 03Fh, 03Fh, 03Fh
    db 03Ch, 00Fh, 00Fh, 00Fh, 0FFh, 0FFh, 0FFh, 0FFh, 0F0h, 03Ch, 00Fh, 00Fh, 03Fh, 03Fh, 03Fh, 03Fh

%elif R3_FMT == RRF_1BPP
r3_fplm:
; field_plate_masks 1bpp
    db 0FCh, 07Eh, 03Fh, 03Fh, 03Fh, 03Fh, 03Fh, 03Fh, 07Ch, 03Eh, 01Fh, 01Fh, 01Fh, 01Fh, 01Fh, 01Fh
    db 030h, 018h, 00Ch, 006h, 003h, 003h, 003h, 003h, 0F0h, 078h, 03Ch, 01Eh, 00Fh, 00Fh, 00Fh, 00Fh
    db 0FCh, 07Eh, 03Fh, 03Fh, 03Fh, 03Fh, 03Fh, 03Fh, 018h, 00Ch, 006h, 003h, 003h, 003h, 003h, 003h
    db 030h, 018h, 00Ch, 006h, 003h, 003h, 003h, 003h, 0FCh, 07Eh, 03Fh, 03Fh, 03Fh, 03Fh, 03Fh, 03Fh
    db 0F0h, 078h, 03Ch, 01Eh, 00Fh, 00Fh, 00Fh, 00Fh, 0E0h, 070h, 038h, 01Ch, 00Eh, 007h, 007h, 007h
    db 078h, 03Ch, 01Eh, 00Fh, 00Fh, 00Fh, 00Fh, 00Fh, 01Ch, 00Eh, 007h, 007h, 007h, 007h, 007h, 007h

%else
r3_fplm:
; field_plate_masks planar16
    db 0F0h, 078h, 03Ch, 01Eh, 00Fh, 00Fh, 00Fh, 00Fh, 0E0h, 070h, 038h, 01Ch, 00Eh, 007h, 007h, 007h
    db 0E0h, 070h, 038h, 01Ch, 00Eh, 007h, 007h, 007h, 070h, 038h, 01Ch, 00Eh, 007h, 007h, 007h, 007h
    db 060h, 030h, 018h, 00Ch, 006h, 003h, 003h, 003h, 0F0h, 078h, 03Ch, 01Eh, 00Fh, 00Fh, 00Fh, 00Fh
    db 0C0h, 060h, 030h, 018h, 00Ch, 006h, 003h, 003h, 070h, 038h, 01Ch, 00Eh, 007h, 007h, 007h, 007h
%endif

; r3_lapc - the pieces of a line walked by R3UX / R3UY (rrrender.line_pieces),
; RECKONED: the walk's minor coordinate at step i is the start's plus
; floor((i dmin + dmaj - 1 - e0) / dmaj), e0 = dmaj >> 1 (Bresenham's err
; stays in [0, dmaj)), so from one boundary (i = jK) to the next it gains
; Q or Q + 1, K dmin = Q dmaj + R, by a remainder carried from piece to
; piece - one MUL and one DIV a line. A piece is its two boundary points'
; box (r3_pxbox's rule, nothing to clamp in the view), into r3_lndraw's
; [r3_lfdst], the count at [r3_lfcnt]; [r3_lfast] says they are made. The
; remainder lives in BX, the boundary in (SI, BP); some 250 cycles a piece.
; In: SI = x0, BP = y0, the line's r3_l* set by .gen. Keeps every register.
r3_lapc:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov ax, [r3_ldx]                ; AX = dmaj, CX = dmin
    mov cx, [r3_ldy]
    mov bx, [r3_lk]                 ; BX = K signed as the major runs, DX =
    mov dx, 1                       ; the minor's sign
    cmp [r3_lnx1], si
    jge .px
    neg dx
.px:
    mov byte [r3_lay], 0
    cmp cx, ax
    jbe .xm
    xchg ax, cx                     ; y major: the minor is x (DX), the
    cmp word [r3_lsy], 0            ; major y
    jge .py
    neg bx
.py:
    mov byte [r3_lay], 1
    jmp short .st
.xm:
    or dx, dx                       ; x major: the major is x, the minor y
    jge .pz
    neg bx
.pz:
    mov dx, [r3_lsy]
.st:
    mov [r3_lagk], bx
    mov [r3_lac], dx
    mov [r3_lamj], ax
    mov bx, [r3_lk]                 ; pieces: ceil(n / K)
    push ax
    add ax, bx
    dec ax
    xor dx, dx
    div bx
    mov [r3_lnch], al
    mov bx, [r3_lfcnt]
    mov [bx], al
    mov ax, [r3_lk]                 ; K dmin = Q dmaj + R (Q signed)
    mul cx
    div word [r3_lamj]
    cmp word [r3_lac], 0
    jge .pq
    neg ax
.pq:
    mov [r3_laq], ax
    mov [r3_laR], dx
    pop bx                          ; BX = r = dmaj - 1 - e0
    mov ax, bx
    shr ax, 1
    sub bx, ax
    dec bx
    mov di, [r3_lfdst]
    mov byte [r3_lfast], 1
.p:
    dec byte [r3_lnch]              ; the last piece ends at the end
    jnz .m
    mov cx, [r3_lnx1]
    mov dx, [r3_lny1]
    call .box
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
.m:
    mov ax, [r3_laq]                ; the minor's gain, Q or Q + 1 (signed)
    add bx, [r3_laR]
    cmp bx, [r3_lamj]
    jb .r
    sub bx, [r3_lamj]
    add ax, [r3_lac]
.r:
    mov cx, si                      ; (CX, DX) = the next boundary
    mov dx, bp
    cmp byte [r3_lay], 0
    jne .y
    add cx, [r3_lagk]
    add dx, ax
    jmp short .b
.y:
    add cx, ax
    add dx, [r3_lagk]
.b:
    call .box
    jmp short .p
.box:                               ; (SI, BP) .. (CX, DX) -> [DI], the next
    mov ax, si                      ; start; keeps BX
    mov si, cx
    cmp ax, cx
    jle .c
    xchg ax, cx
.c:
 %rep R3_SH
    shr ax, 1
 %endrep
    mov [di], al
    add cx, R3_PM + 1
 %rep R3_SH
    shr cx, 1
 %endrep
    mov [di + 2], cl
    mov ax, bp
    mov bp, dx
    cmp ax, dx
    jle .d
    xchg ax, dx
.d:
    mov [di + 1], al
    inc dx
    mov [di + 3], dl
    add di, 4
    ret

%if R3_P16 == 0                    ; COMPOSE's, at the format's bits a pixel
    R3WALKX r3_lw0, R3_FMT, 1       ; (the planar walks are rr3dp.inc's)
    R3WALKX r3_lw1, R3_FMT, -1
    R3WALKY r3_lw2, R3_FMT, 1
    R3WALKY r3_lw3, R3_FMT, -1
    R3UX r3_lu0, 1, 3, R3_FMT, r3_lw0
    R3UX r3_lu1, -1, 3, R3_FMT, r3_lw1
    R3UY r3_lu2, 1, 3, R3_FMT
    R3UY r3_lu3, -1, 3, R3_FMT
r3_lwalk:   dw r3_lw0, r3_lw1, r3_lw2, r3_lw3, r3_lu0, r3_lu1, r3_lu2, r3_lu3
%endif

%include "rr3dnav.inc"              ; THE NAV EXTENSION (REGULUS-SPEC 17.9)
R3_NPLOT    equ R3NPLOT             ; (every R3PLOT is above: the end asserts it)
%assign R3NPLOT_PP R3NPLOT
%if R3NPLOT == 0
 %error "R3_NPLOT is 0: r3_dpatch's loop would run 65,536 times"
%endif
%if R3_P16 == 0                     ; by phase i = x & R3_PM (the build's: a
 %assign R3_BPP 8 >> R3_SH          ; byte column's pixels share all but it):
r3_tlm:                             ; the first byte's bits KEPT,
 %assign i 0
 %rep R3_PM + 1
    db (~(0FFh >> (R3_BPP * i))) & 0FFh
  %assign i i + 1
 %endrep
r3_tpix:                            ; the pixel's own bits,
 %assign i 0
 %rep R3_PM + 1
    db ((0FFh >> (R3_BPP * i)) ^ (0FFh >> (R3_BPP * (i + 1)))) & 0FFh
  %assign i i + 1
 %endrep
r3_trm:                             ; the last byte's bits kept
 %assign i 0
 %rep R3_PM + 1
    db (~((0FFh << (R3_BPP * (R3_PM - i))) & 0FFh)) & 0FFh
  %assign i i + 1
 %endrep
%endif
r3_ppat:                            ; every R3PLOT's two immediates (the
%assign k 0                         ; planar walks' too)
%rep R3NPLOT
            dw ..@r3_pw %+ k - 2, ..@r3_ph %+ k - 2
 %assign k k + 1
%endrep
            times -(($ - r3_ppat) != R3_NPLOT * 4) db 0 ; r3_dpatch's count IS the table's rows
r3_sites:
%ifdef R3_SITES
%include R3_SITES
%endif
%if ($ - r3_sites) > R3_NSITEB
 %error "R3_NSITEB: the self-patched sites' runs are more than the table holds"
%endif
            times R3_NSITEB - ($ - r3_sites) db 0

; --- bss ---------------------------------------------------------------------
; THE SAME OFFSETS IN EVERY BUILD (REGULUS-SPEC 7.5.1): the bss is two
; lists. R3VAR's are the SHARED vars - the same names, sizes and order in
; all four builds - laid from R3_B0: the BASE build's (rr3dh's) own image
; end, which the Makefile hands every other build as R3_BSS0 (its image is
; no longer: the format's code is the shorter part), so a shared var sits
; at ONE address in all four and the deltas carry no address step for it.
; R3VARF's are a format's own (its sizes, its conditionals), in GROUPS
; that stay contiguous (R3FMT opens one: a table and its margin, a block
; one routine walks): each group goes into the GAP between this build's
; image end and R3_B0 when it still fits there (first fit, in order), else
; after the shared vars - so the gap costs no RAM it can be filled with.
; A build longer than the base lays the shared vars at its own end (R3_B0
; = R3_E): correct, only a larger delta. The base (no R3_BSS0) has no gap
%ifndef R3_BSS0
 %assign R3_BSS0 0
%endif
R3_E        equ rr_image_end - rr_hdr
R3_B0       equ R3_E + (R3_BSS0 - R3_E) * (R3_BSS0 > R3_E)
R3_GAP      equ R3_B0 - R3_E
%assign R3_BSSN 0                   ; the shared vars' bytes so far
%assign R3_FG 0                     ; format groups so far
%assign R3_FN 0                     ; ...and the open one's bytes
R3_FL1      equ 0                   ; (group g: R3_FL bytes in the gap and
R3_FH1      equ 0                   ; R3_FH after the shared vars before it)
%if R3_FMT == RRF_1BPP
R3_WMAX     equ 448                     ; the widest view the tables hold
R3_HMAX     equ 208                     ; ...and the tallest (the format's
%else                                   ; view: tools/rrtables.py's row,
R3_WMAX     equ 256                     ; which r3_setgeom checks)
R3_HMAX     equ 128
%endif
R3VAR r3_fmt, 1
R3VAR r3_nd, 1                      ; objects to draw this frame
R3VAR r3_ndp, 1                     ; dust drawn last frame
R3VAR r3_ndc, 1                     ; ...and this frame
R3VAR r3_nln, 1                     ; lines this frame
R3VAR r3_pnln, 1                    ; ...and last frame
R3VAR r3_bdk, 1                     ; the backdrop's kind
R3VAR r3_bdn, 1                     ; ...and its blobs
R3VAR r3_oi, 1
R3VAR r3_core, 1
R3VAR r3_cext, 1
R3VAR r3_oix, 1
R3VAR r3_lsol, 1
R3VAR r3_pad0, 1
R3VAR r3_tick, 2
R3VAR r3_w, 2
R3VAR r3_h, 2
R3VAR r3_w2, 2
R3VAR r3_h2, 2
R3VAR r3_w8, 2
R3VAR r3_h8, 2
R3VAR r3_w32, 2
R3VAR r3_w64, 2
R3VAR r3_h32, 2
R3VAR r3_h64, 2
R3VAR r3_stride, 2
R3VAR r3_fx16, 2                    ; (these four in this order: one movsw run)
R3VAR r3_fy16, 2
R3VAR r3_F7x, 2
R3VAR r3_F7y, 2
R3VAR r3_kx, 2
R3VAR r3_ky, 2
R3VAR r3_inks, 2
R3VAR r3_hp, 2
R3VAR r3_pob, 2
R3VAR r3_po, 2
R3VAR r3_lv, 2
R3VAR r3_z, 2
R3VAR r3_cx16, 2
R3VAR r3_cy16, 2
R3VAR r3_cyf, 2
R3VAR r3_mbase, 2                   ; r3_mult's T[0]
R3VAR r3_S, 2
R3VAR r3_Px, 2
R3VAR r3_Py, 2
R3VAR r3_tx, 2                      ; project_centre's quotients (r3_turn's p)
R3VAR r3_ty, 2
R3VAR r3_rx16, 2                    ; the bounding radius, 1/16 px
R3VAR r3_tu, 4                      ; r3_turn's u, s.7 (3 bytes)
R3VAR r3_tb, 18                     ; ...and the turned basis
R3VAR r3_sx, 2
R3VAR r3_sy, 2
R3VAR r3_ax, 2
R3VAR r3_pxmin, 2
R3VAR r3_pxmax, 2
R3VAR r3_rmin, 2
R3VAR r3_rmax, 2
R3VAR r3_pln, 2
R3VAR r3_vb, 2
R3VAR r3_op, 2
R3VAR r3_fi, 2
R3VAR r3_fend, 2
R3VAR r3_ylim, 2
R3VAR r3_cl, 2                      ; the chains' corners
R3VAR r3_cr, 2
R3VAR r3_cn, 2
R3VAR r3_ly1, 2                     ; the edges' bottom rows
R3VAR r3_ry1, 2
%if R3_P16
 R3FMT
R3VARF r3_cvtp, 2
%endif
R3VAR r3_y, 2
R3VAR r3_move, 2                    ; the dust step (r3_dsh's move)
R3VAR r3_mvok, 1                    ; r3_dsh holds r3_move's table
R3VAR r3_dsx, 2
R3VAR r3_dsy, 2
R3VAR r3_dth, 2
R3VAR r3_dcnt, 2
R3VAR r3_seed, 2
R3VAR r3_px, 2
R3VAR r3_py, 2
R3VAR r3_r1, 2
R3VAR r3_r2, 2
R3VAR r3_dsh, 16                    ; each layer's push: db a, db b
R3VAR r3_dret, 16                   ; ...backward, its retire threshold (dw)
R3VAR r3_bx0, 2                     ; the backdrop
R3VAR r3_by0, 2
R3VAR r3_bx1, 2
R3VAR r3_by1, 2
R3VAR r3_dn, 1                      ; a disc's N-gon (r3_dverts): N,
R3VAR r3_dcore, 1                   ; its core,
R3VAR r3_dq2, 2                     ; 2 N/4,
R3VAR r3_dtab, 2                    ; its quarter-turn table,
R3VAR r3_dcx16, 2                   ; cxp * 16 + 8,
R3VAR r3_dcyp, 2                    ; cyp,
R3VAR r3_ds, 10                     ; s[0..N/4], c[0..N/4] (1/16 px),
R3VAR r3_dc, 10
R3VAR r3_dvb, V_SIZE * (16 + 1 + 8) ; the vertices and the centre (and a
                                    ; PHASE's terminator points, r3_phx)
    R3FMT
R3VARF r3_tkey, R3_TKN * 2          ; the kept discs' keys (0: none; r3_ddisc)
R3VARF r3_tkn, 2                    ; the oldest's place (x 2)
R3VARF r3_trp, 2                    ; r3_trec: the table, and the next row's
R3VARF r3_trq, 2                    ; place in it
R3VARF r3_tgz, 8                    ; ...and its disc's geometry at (0, 0)
%if R3_P16 == 0
R3VARF r3_tpink, 1                  ; the ink r3c_tab's sites hold
%endif
    R3FMT
R3VARF r3_tkb, R3_TKN * R3_TKSZ     ; the tables
    R3FMT
R3VARF r3_skn, 12                    ; THE SHIP KEPT (r3_sktest): sx[3], sy[3]
R3VARF r3_skq, 2                     ; the record's next byte (r3_skface, r3_skseg;
R3VARF r3_skqe, 2                    ; r3_skdraw's place), the last a segment fits
R3VARF r3_skrp, 2                    ; the record being made
R3VARF r3_skrec, 1                   ; 1: a mesh is being recorded...
R3VARF r3_skov, 1                    ; ...and it does not fit (after r3_skrec)
R3VARF r3_skfi, 1                    ; the object's flash byte (r3_skobjf)
R3VARF r3_sknc, 1                    ; r3_skdraw: the object's O_NC
R3VARF r3_skdx, 2                    ; ...and the move
%if R3_P16
R3VARF r3_sksl, 2                    ; r3_skdraw: the core's slope bytes (r3_skslt)
%endif
    R3FMT
R3VARF r3_skr, R3_KSZ * RRSC_MAXOBJ  ; the records, a slot's each
R3VAR r3_dkrx, 2                    ; the radii r3_ds and r3_dc are for
R3VAR r3_dkry, 2                    ; (0: none - INIT's bss)
R3VAR r3_dixp, 16 / 2 + 2           ; a planet half's corners
R3VAR r3_pkn, 2                     ; r3_pverts: the night vector its angle
R3VAR r3_pang, 1                    ; is for, the angle,
R3VAR r3_pkrx, 2                    ; the rx, ry, d its quarter is for
R3VAR r3_pkry, 2                    ; (0: none - INIT's bss),
R3VAR r3_pkd, 2
R3VAR r3_pqa, 8                     ; ...and the quarter: A, B, C, D
R3VAR r3_pqb, 8                     ; (planet_quarter), N/4 words each
R3VAR r3_pqc, 8
R3VAR r3_pqd, 8
R3VAR r3_bg, 8 * RRSB_MAXBLOB       ; each blob's disc: cxp, cyp, rx, ry (0: none)
R3VAR r3_tA, 2                      ; a TEMPLATE's frame (r3_tpl, 11.7): A..D,
R3VAR r3_tB, 2
R3VAR r3_tC, 2
R3VAR r3_tD, 2
R3VAR r3_tq, 4                      ; ...r3_tpt's first product,
R3VAR r3_tg, 8                      ; ...a DISC or PLAN op's geometry,
R3VAR r3_tsi, 2                     ; ...the op list's place, an op's
R3VAR r3_tink, 2                    ; inks and corners, the POLYs' core
R3VAR r3_tn, 1                      ; and the ops' mask
R3VAR r3_tcore, 1
R3VAR r3_tmask, 1
R3VAR r3_tops, 2                    ; ...its op list (r3_tset), and every point
R3VAR r3_tcp, 2                     ; r3_tbox turned, in order (Sx, Sy), with
R3VAR r3_tpc, 4 * R3_TPMAX          ; r3_tpl's place among them; their least
R3VAR r3_tr, 8                      ; and most (x, y, x, y) and what they are
R3VAR r3_tpk, 8                     ; of: angle, mask, kind, variant, rx, ry
R3VAR r3_lst, 2                     ; the lines
R3VAR r3_lwp, 2
R3VAR r3_lsy, 2
R3VAR r3_ldx, 2
R3VAR r3_ldy, 2
R3VAR r3_lpat, 4
R3VAR r3_le, E_SIZE
R3VAR r3_re, E_SIZE
R3VAR r3_ord, 2 * RRSC_MAXOBJ
R3VAR r3_dxb, 4                     ; the dust's EXCLUSION box (11.3.5): JUST
                                    ; BEFORE r3_cur, read as a fourth live box
R3VAR r3_cur, R3_HSZ                ; this frame's boxes, by slot (row1 0: none),
R3VAR r3_prv, R3_HSZ                ; and last frame's; each the backdrop's flag
R3VAR r3_fst, 2                     ; r3_fillbox's row step (a stride; two)
R3VAR r3_putl, 1                    ; r3_put: ...likewise
R3VAR r3_bkp, 1                     ; KEEP (11.3.5): this frame keeps slot 0
R3VAR r3_bdrc, 2 * R3_KREC          ; ...the record each page holds (0FFh: none)
R3VAR r3_bdcr, R3_KREC + 2 + 8 + 4  ; ...the last such record made: its kind and
                                    ; blobs, its disc, its box (r3_bdprepk)
R3VAR r3_pfa, 1                     ; r3_pair: this frame's box interlaced...
R3VAR r3_pfb, 1                     ; ...last frame's
R3VAR r3_ubox, 4                    ; r3_pair: the union (r3_fillil: the box)
R3VAR r3_nil, 2                     ; r3_put: interlaced rectangles kept...
R3VAR r3_ilr, 8                     ; ...in these (at most two)
R3VAR r3_nfull, 1                   ; the list's rectangles before them
R3VAR r3_ilon, 1                    ; 4: interlace-aware (r3_iltab's patches in)
R3VAR r3_ilc, 1                     ; this frame's backdrop box is interlaced
R3VAR r3_hfp, 8 * (RRMDL_OWN + 1)   ; ...and the guest's (11.6)
R3VAR r3_gid, 1                     ; the PROP in the guest slot, 0 none
R3VAR r3_gnew, 1                    ; (the one being loaded)
R3VAR r3_gliv, 1                    ; ...its LIVERY bits (11.6.3, RRSOL_LIV)
R3VAR r3_glnew, 1                   ; (the one being loaded)
R3VAR r3_lmon, 1                    ; r3_convlevel maps materials (a livery)
R3VAR r3_lmap, 16                   ; ...by this map, material -> material
R3VAR r3_gloads, 2                  ; guest loads since this load (a count)
R3VAR r3_guest, RRP_GUEST           ; THE GUEST SLOT: a prop's converted blob
R3VAR r3_fink, 24                   ; each face's ink this object (0FFh: hidden)
R3VAR r3_mx0, 62                    ; the vertex multiples: x then y, k * s
R3VAR r3_mx1, 62                    ; for k = -15..15 (words)
R3VAR r3_mx2, 62
R3VAR r3_my0, 62
R3VAR r3_my1, 62
R3VAR r3_my2, 62
%if (r3_mx1 - r3_mx0) != 62 || (r3_my1 - r3_my0) != 62 || (r3_my2 - r3_my0) != 124
 %error "r3_xform: the multiples' tables are 31 words apart"
%endif
R3VAR r3_zt0, 62                    ; three word tables, k * zt for k = -15..15
R3VAR r3_zt1, 62                    ; (r3_drawobj builds them in this order)
R3VAR r3_zt2, 62
R3VAR r3_lo0, 30                    ; three, k * lo for k = -7..7
R3VAR r3_lo1, 30
R3VAR r3_lo2, 30
R3VAR r3_sc, RRSC_SIZE              ; the packet, but its dust
R3VAR r3_obj, O_SIZE * RRSC_MAXOBJ
R3VAR r3_ppf, 1                     ; RRSOL_PERSP (rr3dpp.inc): the object's,
R3VAR r3_kk, 2                      ; ...kk, its centre cl (1/64 lattice),
R3VAR r3_pcl, 6
R3VAR r3_TX, 2                      ; ...the side planes' tangents,
R3VAR r3_TY, 2
R3VAR r3_q, 4                       ; ...a plane's T z,
R3VAR r3_pkc, 2                     ; ...a basis component's,
R3VAR r3_pand, 1                    ; ...the vertices' OUT masks ANDed and
R3VAR r3_por, 1                     ; ORed, their places and masks,
R3VAR r3_pV, R3_MAXV * 8            ; (x, y, z, the OUT mask)
R3VAR r3_pfV, R3_MAXV * 16          ; ...each vertex's four side values,
R3VAR r3_pfk, 2                     ; ...the plane's column of them,
R3VAR r3_pn8, 2                     ; ...a face's corners x 8,
R3VAR r3_pk, 1                      ; ...the plane cut by,
R3VAR r3_pkey, 2                    ; ...an edge's key, the cuts kept a frame
R3VAR r3_pccn, 2                    ; (r3_pcutc): how many, their keys and
R3VAR r3_pck, 2 * R3_PCC            ; places (x, y, z, its projection made,
R3VAR r3_pcd, 16 * R3_PCC           ; V_X16, V_ROW),
R3VAR r3_pfs, 8                     ; ...and a and b swapped
R3VAR r3_pn, 2                      ; ...a face's corners as it is clipped
R3VAR r3_pcA, (R3_PMAXC + 1) * 8    ; (two buffers, swapped; corner 0 again
R3VAR r3_pcB, (R3_PMAXC + 1) * 8    ; after the last) and each one's plane
R3VAR r3_pf, (R3_PMAXC + 1) * 4     ; value, its projections and their
                                    ; edges cut (r3_ppoly)
R3VAR r3_pcC, R3_PMAXC * 4
R3VAR r3_pvb, R3_PMAXP * V_SIZE
R3VAR r3_pfo, 1                     ; ...a face's planes to cut by,
R3VAR r3_psv, 6                     ; ...and the bytes r3_pdraw patched
R3VAR r3_pcv, 8 * 24                ; ...4 (cn . v0) and cn by face (r3_pcvfill),
R3VAR r3_pcvp, 2                    ; the next face's, and the level and
R3VAR r3_pcvk, 3                    ; prop they were made for
R3VAR r3_cvon, 1                    ; r3_convlevel converts (else walks)
R3VAR r3_pbox, 8                    ; ...its drawn faces' px and rows (r3_pface)
    R3FMT
%if R3_P16
R3VARF r3_pink, 4                   ; the ink each core's sites hold (x2)
%else
R3VARF r3_pink, 8                   ; (and the WHITE cores', r3_kink's)
%endif
R3VAR r3_dkA, R3_DKSZ * R3_DKMAX  ; the dust drawn (r3_dstep's records, then
R3VAR r3_dkB, R3_DKSZ * R3_DKMAX  ; the fields' pieces), this frame's and last
R3VAR r3_nfd, 1                     ; THE DEBRIS FIELDS (r3_xtra): their count,
R3VAR r3_fd, RRSC_MAXFIELD * RRSFD_SIZE ; their records,
R3VAR r3_fdk0, 1                    ; r3_fddraw: its first byte record
R3VAR r3_frr, 2 * RRSFD_MAXN        ; r3_fdone: a run's rrx, rry by point
R3VAR r3_frot, 3 * RRSFD_MAXN       ; ...its points turned: flags, X, Y
R3VAR r3_dkc, 2
R3_SKSL     equ (R3_NSTRK + 7) / 8  ; the streaks' line slots (a piece each)
R3_MKSL     equ (RRSNX_MAXMARK * 5 + 7) / 8 ; ...the markers' (five at most each)
R3_NLE      equ RRSC_MAXLINE + RRSC_MAXMARK + R3_SKSL + R3_MKSL
                                    ; line slots: the lines, the marks, the
                                    ; streaks and the markers, eight pieces a
                                    ; slot (17.9)
R3VAR r3_lpA, R3_LMAXP * 4 * R3_NLE ; the lines' pieces, this frame's and
R3VAR r3_lpB, R3_LMAXP * 4 * R3_NLE ; last (swapped): 8 boxes a line
R3VAR r3_lnA, R3_NLE                ; ...and how many each line has
R3VAR r3_lnB, R3_NLE
R3VAR r3_fl, 2                      ; THE EXTENSION (r3_xtra): RRSC_FLASH,
R3VAR r3_nmk, 1                     ; the marks and their count,
R3VAR r3_mk, RRSC_MAXMARK * RRSM_SIZE
R3VAR r3_fsv, 6                     ; the ink sites as assembled (r3_drawfx)
R3VAR r3_mkj, 1                     ; r3_mkdraw: the mark, its record,
R3VAR r3_mkp, 2
R3VAR r3_mbx0, 2                    ; ...its box (view pixels, exclusive),
R3VAR r3_mby0, 2
R3VAR r3_mbx1, 2
R3VAR r3_mby1, 2
R3VAR r3_lpc, 2
R3VAR r3_lpp, 2
R3VAR r3_lnc, 2
R3VAR r3_lnp, 2
R3VAR r3_lbpt, 4 * (R3_LMAXP + 1)  ; a line's boundary points, as it is walked
R3VAR r3_lbq, 2
R3VAR r3_lnx1, 2                    ; the unrolled walks: the line's end,
R3VAR r3_lny1, 2
R3VAR r3_lfdst, 2                   ; ...where its pieces and their count go,
R3VAR r3_lfcnt, 2
R3VAR r3_lfast, 1                   ; ...that they are made
R3VAR r3_lnch, 1                    ; r3_lapc: pieces left, y major,
R3VAR r3_lay, 1
R3VAR r3_lamj, 2                    ; ...the major's delta, the remainder,
R3VAR r3_lar, 2
R3VAR r3_laq, 2                     ; ...K dmin's quotient (signed) and
R3VAR r3_laR, 2                     ; remainder, the major's step a piece
R3VAR r3_lagk, 2                    ; and the minor's sign
R3VAR r3_lac, 2
R3VAR r3_lk, 2                      ; ...its steps a piece
R3VAR r3_lrem, 2                    ; ...and steps left
R3VAR r3_lki, 2
R3VAR r3_lnq, 2
R3VAR r3_lca, 2
R3VAR r3_lex, 2
R3VAR r3_ley, 2
R3VAR r3_dkp, 2
    R3FMT                           ; (each table with its margin: a group)
R3VARF r3_rowtab, 2 * (R3_HMAX + 1)  ; COMPOSE offset of each view row
%if R3_P16                          ; (planar alone, since 8.2.1: the others
    R3FMT                           ; read the cores' byte tables by x)
R3VARF r3_lbm, 2 * R3_XM             ; (each by-x table R3_XM entries wider
R3VARF r3_lb, 2 * (R3_WMAX + R3_XM)  ; each side: the margins, 11.3.3.2)
    R3FMT
R3VARF r3_lmm, 2 * R3_XM             ; by x0: the first byte; by x0: its bits
R3VARF r3_lm, 2 * (R3_WMAX + R3_XM)  ; kept (even bytes), and
r3_pix      equ r3_lm + 1           ; by x: the pixel's own bits (odd bytes)
    R3FMT
R3VARF r3_rtm, 2 * R3_XM
R3VARF r3_rt, 2 * (R3_WMAX + 1 + R3_XM)  ; by x1: the last byte, its bits
%endif
%if R3_P16 == 0                     ; THE CORES' BYTE TABLES, indexed by the
    R3FMT
R3VARF r3_lbBm, R3_XM                ; edge registers themselves (SI, BX): by
R3VARF r3_lbB, R3_WMAX + 1 + R3_XM   ; x0 the first byte and its bits kept; by
    R3FMT
R3VARF r3_lmBm, R3_XM                ; x1 the last byte LESS ONE and its bits
R3VARF r3_lmB, R3_WMAX + 1 + R3_XM   ; kept (r3_setgeom) - each with the by-x
    R3FMT
R3VARF r3_rbBm, R3_XM                ; tables' R3_XM margins (11.3.3.2)
R3VARF r3_rbB, R3_WMAX + 1 + R3_XM
    R3FMT
R3VARF r3_rmBm, R3_XM
R3VARF r3_rmB, R3_WMAX + 1 + R3_XM
    R3FMT
R3VARF r3_lmNm, R3_XM                ; ...and the WHITE cores' complements:
R3VARF r3_lmN, R3_WMAX + 1 + R3_XM   ; the bits DRAWN
    R3FMT
R3VARF r3_rmNm, R3_XM
R3VARF r3_rmN, R3_WMAX + 1 + R3_XM
%endif
R3VAR r3_dseg, 2                    ; this frame's target: COMPOSE or a page
R3VAR r3_nvx, RRSNX_SIZE            ; THE NAV EXTENSION (rr3dnav.inc): its copy,
R3VAR r3_big, RRSC_MAXOBJ           ; each object's RRSOL_BIG | growth bits,
R3VAR r3_grow, 1                    ; ...the one being transformed,
R3VAR r3_Pxh, 2                     ; ...its Px >> 1 (x in 1/128 px),
R3VAR r3_xsv, 4                     ; ...and the bytes its CALL r3_sbig hides
R3VAR r3_phase, 1                   ; a planet's phase (clamped), its sun
R3VAR r3_pks, 2                     ; vertex, N/4, |phase|,
R3VAR r3_pq, 2
R3VAR r3_pt, 2
R3VAR r3_pa0, 2                     ; ...the terminator's arc start, its ink,
R3VAR r3_pik, 1
R3VAR r3_psk, 4                     ; ...vertex k's S, C
R3VAR r3_dixb, 16                   ; ...the lit (or dark) side's corners
R3VAR r3_sold, R3_NSTRK * RRSC_DUSTSZ ; the STREAKS: the dust before its step,
R3VAR r3_sseed, 2                   ; the seed then,
R3VAR r3_nsd, 1                     ; the particles, the streaks drawn and
R3VAR r3_nstk, 1                    ; their lines (r3_sc's line records)
R3VAR r3_stk, R3_NSTRK * RRSC_LINESZ
R3VAR r3_stkm, 2                    ; a streak's major delta (r3_stkln)
%if R3_HC
 R3FMT
R3VARF r3_stkfx, 2                  ; ...and on the card its row step's wrap
%endif
R3VAR r3_hwq, 2                     ; a MARKER's half-width a row (8.8),
R3VAR r3_mkx, 2                     ; ...its centre, half-width and half
R3VAR r3_mky, 2
R3VAR r3_mkw, 2
R3VAR r3_mkh, 2
R3VAR r3_mks, 1                     ; ...its style, SELECT's d, a piece's
R3VAR r3_mkd, 2                     ; t and e (r3_mbx0..: its box)
R3VAR r3_mkt, 2
R3VAR r3_mke, 2
%if R3_MKTICK
R3VAR r3_mktk, 1                    ; ...CORNERS: drawn so, an arm's rows and
R3VAR r3_mka, 2                     ; pixels, the corner's row and its
R3VAR r3_mkaw, 2                    ; columns' rows
R3VAR r3_mkrw, 2
R3VAR r3_mkr0, 2
R3VAR r3_mkr1, 2
%endif
R3VAR r3_sub, 4                     ; the SUB-WINDOW: the packet's x, y, w, h,
R3VAR r3_subon, 1                   ; that one is drawn in,
R3VAR r3_suboff, 2                  ; ...its first byte from the view's
%if R3_HC
 R3FMT
R3VARF r3_hvy, 2                   ; ...on the card: its VY and VXB
R3VARF r3_hvxb, 2
%endif
%if R3_P16
 R3FMT
R3VARF r3_cvtt, 8                  ; the card's cores (r3_cvtv's shape)...
R3VARF r3_patv, 4                  ; ...and pattern patchers
R3VARF r3_vga, 1                   ; a VGA (write mode 3), not an EGA
%endif
%if R3_HC
 R3FMT
R3VARF r3_lstt, 2                  ; a tested walk's row steps (r3_hstdn/up)
R3VARF r3_lfix, 2                  ; ...an untested one's wrap (R3HSTEP)
R3VARF r3_ljmp, 2                  ; the unrolled walks' entry
%endif
%if R3_PG
 R3FMT
R3VARF r3_hown, 2                  ; the page the live history belongs to
R3VARF r3_kprv, R3_HSZ             ; THE OTHER PAGE's history (r3_hswap):
R3VARF r3_kndp, 1                  ; its boxes, dust and lines' pieces, and
R3VARF r3_kpnln, 1                 ; the buffers they are in
R3VARF r3_kdkp, 2
R3VARF r3_klpp, 2
R3VARF r3_klnp, 2
    R3FMT
R3VARF r3_dkC, R3_DKSZ * R3_DKMAX  ; the third buffers a second page needs
    R3FMT
R3VARF r3_lpC, R3_LMAXP * 4 * R3_NLE
    R3FMT
R3VARF r3_lnC, R3_NLE
%endif
    R3FCLOSE
%if R3NPLOT != R3NPLOT_PP
 %error "an R3PLOT after r3_ppat: R3_NPLOT and the table miss its sites"
%endif
R3_SHN      equ R3_BSSN             ; the shared vars' bytes
%assign R3_FGN R3_FG + 1
    RR_MODULE_END R3_B0 - R3_E + R3_SHN + R3_FH%[R3_FGN]
