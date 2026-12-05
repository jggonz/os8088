; =============================================================================
; os8088 - apps/regulus/rr3d.asm - REGULUS RUN, module R3D (slot W2)
;
; The space renderer: SCENE in, COMPOSE and its dirty list out
; (docs/REGULUS-SPEC.md 11, docs/plans/REGULUS-COMBAT-PLAN.md 4). THE
; SPECIFICATION IS tools/rrrender.py: for the same scene this module writes the
; same COMPOSE pixels, byte for byte, and the same dirty list. Every rounding
; rule below names the line of rrrender.py it reproduces; change one, change
; both.
;
;   transform   4.2-4.5: one projected centre and one range->scale lookup an
;               object; six IMULs scale the basis; multiples tables by
;               repeated addition; a vertex is three table reads a component.
;               Cull and shade are sums from multiples tables of the basis's z
;               components and of the light in model space; hull order is the
;               model's own table, chosen by up to three plane tests.
;   raster      4.7: convex polygons, top vertex, left chain i+1, right chain
;               i-1, 24-bit edges (a word of pixels and a byte of 1/256)
;               stepped by slopes from the reciprocal table. The span is
;               written inline: masked first byte, REP STOSW, masked last
;               byte, the ink's pattern for row & 3. One core per COMPOSE
;               format, its view width and stride assembled in as immediates.
;   erase       4.10: last frame's boxes to black, this frame's drawn, the
;               union of both in the dirty list (rrrender's _merge).
;
; THE TABLES AND THE MODELS ARE IN THIS MODULE'S OWN IMAGE (generated at build
; time by tools/rrtables.py --emit and tools/rrmodel.py build --emit), not in
; the shared TABLES and MODELS segments: every hot read is then DS-relative
; with no override, and R3D is their only reader so far (FLT carries its own
; sine). The model blobs are CONVERTED in place at INIT into ready indices
; (r3_conv), so the image must not be INITed twice without a reload - which
; the spine never does (REGULUS-SPEC 7.1).
;
; THE DEMO: while SCENE's RRSF_EXT is clear (no producer has written it), the
; draw verb writes the packet itself from the tick counter - one model turning
; on two axes, its range sweeping 150 m - 2.5 km - 150 m, the model changing
; every 512 ticks - and then draws it like any other packet. With RRSF_EXT
; set, a packet whose RRSC_SEQ equals RRSC_DRAWN is not redrawn at all (an
; empty dirty list): that is how a host pins a pose (tools/rrrender.py's
; pack_scene) and reads COMPOSE back while it stands still.
;
; COMPOSE formats: RRF_1BPP (Hercules) and RRF_2BPP (CGA) are rrrender's own.
; RRF_PLANAR16 is VID's Wave 0 stub - COMPOSE read as a 1bpp mask on all four
; planes - so this module draws the 1bpp core into it at 256x128, stride 32,
; with the planar16 focal lengths: a dithered white picture on a VGA until the
; planar core and K3a's page flip exist.
;
; The two masked edge bytes of a span are read through ES (`mov al, [es:di]`):
; COMPOSE is ES and the tables are DS, and an 8086 reads ES:DI no other way.
; =============================================================================
    cpu 8086
%include "rrabi.inc"

    RR_MODULE RRM_R3D, RRS_W2
        RR_VERB r3_init             ; 0 INIT
        RR_VERB r3_ok               ; 1 EXIT
        RR_VERB r3_info             ; 2 INFO
        RR_VERB r3_ok               ; 3 SELFTEST
        RR_VERB r3_draw             ; 4 RRV_W2_DRAW
    RR_VERBS_END

%define G(x) (rr_ctx + RRC_GEOM + (x))
R3_VER      equ 0x0100
R3_ZMIN     equ 16                  ; rrrender Z_MIN
R3_MARGIN   equ 3                   ; rrrender BOX_MARGIN
R3_MAXV     equ 20                  ; vertices a level may have (rrmodel BUDGET)
R3_MAXN     equ 6                   ; vertices a face may have

R3_NCM      equ 4                   ; rrrender NOCLAMP_MARGIN

; a projected vertex
V_X16       equ 0                   ; dw vx' = vx16 + 8w + 8 (1/16 px; see .v)
V_ROW       equ 2                   ; dw the view row
V_XI        equ 4                   ; dw x + 1/2, whole pixels: vx' SAR 4
V_XF        equ 6                   ; db ...and its 1/256: (vx' & 15) << 4
V_SIZE      equ 8

; an edge (left or right chain)
E_J         equ 0                   ; dw the vertex it runs to (-> its index byte)
E_END       equ 2                   ; dw that vertex's row
E_X         equ 4                   ; dw x + 1/2, whole pixels (between segments)
E_DI        equ 6                   ; dw slope, whole pixels a row
E_DF        equ 8                   ; db slope, 1/256 a row
E_XF        equ 9                   ; db x's 1/256 (between segments)
E_SIZE      equ 10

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
O_VB        equ 30                  ; R3_MAXV x V_SIZE: the projected vertices
O_SIZE      equ O_VB + R3_MAXV * V_SIZE

r3_info:
    mov ax, R3_VER
r3_ok:
    clc
    retf

; =============================================================================
; INIT - convert the model blobs (once per load) into ready indices:
;   vertex coordinate c  -> (c + 15) * 4    a dword of r3_m0..2 (x word, y word)
;   plane / cull / shade normal component c -> (c + 15) * 2   a word of r3_zt0..
;   face vertex index i  -> i * V_SIZE      a projected vertex
; and note where every hull's first face lies (r3_hfp).
; =============================================================================
r3_init:
    cmp byte [r3_conv], 0
    jne r3_ok
    mov byte [r3_conv], 1
    mov byte [r3_gen], 0
    mov di, r3_hfp
    xor bx, bx
.m:
    mov [r3_mi], bx
    shl bx, 1
    mov bx, [r3_mdl + bx]
    mov [r3_blob], bx
    xor si, si
.l:
    mov [r3_li], si
    mov bx, [r3_blob]
    shl si, 1
    add bx, [bx + 4 + si]           ; BX = the level record
    call r3_convlevel               ; (DI += 8)
    mov si, [r3_li]
    inc si
    cmp si, 3
    jb .l
    mov bx, [r3_mi]
    inc bx
    cmp bx, RRMDL_COUNT
    jb .m
    jmp short r3_ok

; r3_convlevel - BX = a level record (rrmodel.py's layout), DI -> its four
; hull-first-face words, which this fills; DI += 8.
r3_convlevel:
    lea si, [bx + 8]
    mov al, [bx]                    ; nverts x 3 coordinates
    mov ah, 3
    mul ah
    mov cx, ax
.v:
    mov al, [si]
    add al, 15
    shl al, 1
    shl al, 1
    mov [si], al
    inc si
    loop .v
    mov al, [bx + 3]                ; nplanes x 3 components
    mov ah, 3
    mul ah
    mov cx, ax
    jcxz .nop
.pl:
    mov al, [si]
    add al, 15
    shl al, 1
    mov [si], al
    inc si
    loop .pl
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
    mov cx, 6                       ; cn and sn
.n:
    mov al, [si + 2]
    add al, 15
    shl al, 1
    mov [si + 2], al
    inc si
    loop .n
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
    jmp short .f
.x:
    add di, 8
    ret

; =============================================================================
; r3_setgeom - the geometry record changed (or this is the first frame): pick
; the core for its format, check its view against the table row the
; reference renders with, clear COMPOSE. r3_fmt = 0 = nothing we can draw.
; =============================================================================
r3_setgeom:
    mov al, [G(RRG_GEN)]
    mov [r3_gen], al
    mov byte [r3_fmt], 0
    mov byte [r3_nprev], 0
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
    mov ax, [r3_w]
    mov cl, 3
    shl ax, cl
    mov [r3_w8], ax
    mov ax, [r3_h]
    shl ax, cl
    mov [r3_h8], ax
    push ds
    pop es
    push si
    lea si, [bx + 10]
    mov di, r3_fx16
    mov cx, 4                       ; fx16 fy16 F7x F7y
    rep movsw
    pop si
    mov ax, [si + FR_INKS]
    mov [r3_inks], ax
    mov al, [si + FR_SH]
    mov [r3_sh], al
    mov cl, al                      ; bits a pixel = 8 >> sh, the in-byte
    mov al, 8                       ; pixel mask (1 << sh) - 1
    shr al, cl
    mov [r3_bpp], al
    mov al, 1
    shl al, cl
    dec al
    mov [r3_pm], al
    cmp word [r3_w], R3_WMAX        ; (the tables' room)
    ja .no
    cmp word [r3_h], R3_HMAX
    ja .no
    mov al, [si]
    mov [r3_fmt], al
    ; the row offsets: r3_rowtab[y] = RR_COMP_PIX + y * stride, y = 0..h
    mov di, r3_rowtab
    mov ax, RR_COMP_PIX
    mov cx, [r3_h]
    inc cx
.rt:
    stosw
    add ax, [r3_stride]
    loop .rt
    ; by x (words): r3_lb[x] = x >> sh, r3_lm[x] = ~(FF >> (bpp * (x & pm)));
    ; r3_rt[x + 1] = x >> sh | ~((FF << (bpp * (pm - (x & pm)))) & FF) << 8
    ; (rrrender span: b0, ~m0 by x0; b1, ~m1 by x1 - 1: the bits KEPT)
    xor bx, bx
.lx:
    mov dx, bx
    mov cl, [r3_sh]
    shr dx, cl                      ; DX = x >> sh
    mov si, bx
    shl si, 1
    mov [r3_lb + si], dx
    mov al, bl
    and al, [r3_pm]
    mov ch, al
    mul byte [r3_bpp]
    mov cl, al
    mov al, 0FFh
    shr al, cl
    not al                          ; (kept: the bits OUTSIDE the span)
    mov [r3_lm + si], al
    mov al, [r3_pm]
    sub al, ch
    mul byte [r3_bpp]
    mov cl, al
    mov ah, 0FFh
    shl ah, cl
    not ah
    mov al, dl
    mov [r3_rt + 2 + si], ax
    inc bx
    cmp bx, [r3_w]
    jb .lx
    ; the view width and the stride into the cores; no ink patched yet
    mov ax, [r3_w]
    mov [r3c_clip.w0 - 2], ax
    mov [r3c_clip.w1 - 2], ax
    mov [r3c_clip.w2 - 2], ax
    mov [r3c_clip.w3 - 2], ax
    mov al, [r3_stride]
 %assign ph 0
 %rep 4
    mov [r3c_clip.sb %+ ph + 2], al
    mov [r3c_free.sb %+ ph + 2], al
  %assign ph ph + 1
 %endrep
    mov word [r3_pink], 0FFFFh
    mov word [r3_pink + 2], 0FFFFh
    mov es, [rr_ctx + RRC_COMPOSE]  ; a black view and an empty list
    mov ax, [r3_h]
    mul word [r3_stride]
    add ax, RR_COMP_PIX
    shr ax, 1
    mov cx, ax
    xor di, di
    xor ax, ax
    rep stosw
.no:
    ret

; =============================================================================
; RRV_W2_DRAW - DX = the tick counter. SCENE -> COMPOSE and its dirty list.
; The labels r3_t_* split it for the cycle counter (D1, D2): transform,
; erase, raster, list.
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
    test byte [es:RRSC_FLAGS], RRSF_EXT
    jnz .ext
    call r3_demo
    jmp short .go
.ext:
    mov ax, [es:RRSC_SEQ]
    cmp ax, [es:RRSC_DRAWN]
    jne .go
    mov es, [rr_ctx + RRC_COMPOSE]  ; drawn already: nothing changed
    mov word [es:RRD_NRECT], 0
    jmp r3_ok
.go:
    mov ax, [rr_ctx + RRC_SCENE]    ; the packet's head and objects, ours
    push ds
    pop es
    mov di, r3_sc
    push ds
    mov ds, ax
    xor si, si
    mov cx, RRSC_BD / 2
    rep movsw
    pop ds
    mov es, ax
    mov ax, [r3_sc + RRSC_SEQ]
    mov [es:RRSC_DRAWN], ax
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
    call r3_xform
    pop cx
    pop ax
    inc al
    jmp short .t
.td:
    cmp byte [r3_nd], 2             ; farther first; equal ranges keep their
    jne r3_t_erase                  ; order (rrrender: a stable sort)
    mov bx, [r3_ord]
    mov ax, [bx + O_RANGE]
    mov bx, [r3_ord + 2]
    cmp [bx + O_RANGE], ax
    jbe r3_t_erase
    mov ax, [r3_ord]
    mov [r3_ord + 2], ax
    mov [r3_ord], bx
r3_t_erase:                         ; --- erase last frame's boxes -----------
    mov es, [rr_ctx + RRC_COMPOSE]
    call r3_erase
r3_t_raster:                        ; --- draw, far to near ------------------
    xor bx, bx
.d:
    cmp bl, [r3_nd]
    jae r3_t_list
    push bx
    shl bx, 1
    mov bx, [r3_ord + bx]
    call r3_drawobj
    pop bx
    inc bx
    jmp short .d
r3_t_list:                          ; --- the dirty list ----------------------
    call r3_dirty
r3_t_end:
    jmp r3_ok

; =============================================================================
; r3_xform - AL = an object's index in the packet. Transforms it into its
; state record (r3_obj + AL * O_SIZE); a drawn one joins r3_ord.
; rrrender.mesh_transform, rule for rule.
; =============================================================================
r3_xform:
    mov bl, al
    mov ah, O_SIZE
    mul ah
    add ax, r3_obj
    mov di, ax
    mov [r3_pob], di
    mov byte [di + O_OK], 0
    mov byte [di + O_HB], 0
    mov al, bl
    mov ah, RRSO_SIZE
    mul ah
    add ax, r3_sc + RRSC_OBJ
    mov si, ax
    mov [r3_po], si
    mov bl, [si + RRSO_MODEL]
    cmp bl, RRMDL_COUNT
    jae .cull
    mov al, [si + RRSO_LEVEL]
    cmp al, 3
    jae .cull
    xor bh, bh                      ; the level record and its hull words
    mov ah, 0
    mov cx, bx
    shl cx, 1
    add cx, bx                      ; model * 3
    add cx, ax                      ; + level
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add cx, r3_hfp
    mov [di + O_HFP], cx
    shl bx, 1
    mov bx, [r3_mdl + bx]
    shl ax, 1
    xchg ax, si
    add bx, [bx + 4 + si]
    xchg ax, si
    mov [di + O_LV], bx
    mov [r3_lv], bx
    mov ax, [si + RRSO_RANGE]
    mov [di + O_RANGE], ax
    ; --- project_centre: skip if z < Z_MIN or |x|>>2 >= z or |y|>>2 >= z
    mov ax, [si + RRSO_CENTRE + 4]
    cmp ax, R3_ZMIN
    jl .cull
    mov [r3_z], ax
    mov ax, [si + RRSO_CENTRE]
    call r3_abs4
    cmp ax, [r3_z]
    jae .cull
    mov ax, [si + RRSO_CENTRE + 2]
    call r3_abs4
    cmp ax, [r3_z]
    jae .cull
    ; tx = IDIV(x * 4096, z); cx16 = (tx * fx16) >> 12 (32-bit, floor)
    mov ax, [si + RRSO_CENTRE]
    mov dx, 4096
    imul dx
    idiv word [r3_z]
    imul word [r3_fx16]
    call r3_sar12
    mov [r3_cx16], ax
    mov ax, [si + RRSO_CENTRE + 2]
    mov dx, 4096
    imul dx
    idiv word [r3_z]
    imul word [r3_fy16]
    call r3_sar12
    mov [r3_cy16], ax
    ; --- S = RANGE[range_index(r)]
    mov ax, [si + RRSO_RANGE]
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
    mov ax, [rr_range + bx]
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
    ; --- scale the basis: sx[i] = hi16(B[i].x, Px), sy[i] = hi16(B[i].y, Py)
    ; and the multiples tables; zt[i] = B[i].z >> 4 (SAR)
    mov word [r3_ax], 0
.ax:
    mov si, [r3_po]
    mov bx, [r3_ax]
    add si, bx
    shl bx, 1
    add si, bx                      ; SI -> B[i] (6 bytes an axis)
    mov ax, [si + RRSO_BASIS + 4]
    mov cl, 4
    sar ax, cl
    mov di, [r3_pob]
    add di, [r3_ax]
    mov [di + O_ZT], ax
    mov ax, [si + RRSO_BASIS]
    imul word [r3_Px]
    mov [r3_sx], dx
    mov ax, [si + RRSO_BASIS + 2]
    imul word [r3_Py]
    mov [r3_sy], dx
    mov bx, [r3_ax]                 ; the table: r3_m0 + i * R3_MT, centred
    mov ax, R3_MT / 2
    mul bx
    mov di, ax
    add di, r3_m0 + 15 * 4
    mov bx, [r3_lv]
    mov si, [r3_ax]
    shr si, 1
    mov cl, [bx + 4 + si]           ; ext[i]
    xor ch, ch
    push cx
    push di
    mov ax, [r3_sx]
    call r3_mult
    pop di
    pop cx
    inc di
    inc di
    mov ax, [r3_sy]
    call r3_mult
    add word [r3_ax], 2
    cmp word [r3_ax], 6
    jb .ax
    ; --- lo[i] = (L . B[i]) >> 21
    mov word [r3_ax], 0
.lo:
    mov si, [r3_po]
    mov bx, [r3_ax]
    add si, bx
    shl bx, 1
    add si, bx
    mov ax, [r3_sc + RRSC_LIGHT]
    imul word [si + RRSO_BASIS]
    mov bx, ax
    mov cx, dx
    mov ax, [r3_sc + RRSC_LIGHT + 2]
    imul word [si + RRSO_BASIS + 2]
    add bx, ax
    adc cx, dx
    mov ax, [r3_sc + RRSC_LIGHT + 4]
    imul word [si + RRSO_BASIS + 4]
    add ax, bx
    adc dx, cx
    mov cl, 5
    sar dx, cl
    mov di, [r3_pob]
    add di, [r3_ax]
    mov [di + O_LO], dx
    add word [r3_ax], 2
    cmp word [r3_ax], 6
    jb .lo
    ; --- the vertices: three table reads a component. The view-centre
    ; offsets and rrrender's rounding constants are folded into the centre
    ; once an object (exact, both sides are multiples of 16):
    ;   vx' = vx16 + 8w + 8  ->  px = vx' SAR 4, 1/256 = (vx' & 15) << 4
    ;                            (rrrender (x256 + 128) >> 8 and its remainder)
    ;   row = (vy16 + 8 + 16 * (h >> 1)) SAR 4   (rrrender ((vy16+8)>>4) + yo)
    ; A vertex record is (vx', row, px, the 1/256).
    mov ax, [r3_h2]
    mov cl, 4
    shl ax, cl
    add ax, 8
    add [r3_cy16], ax
    mov bp, [r3_w8]
    add bp, 8
    add bp, [r3_cx16]               ; BP = cx'
    mov bx, [r3_lv]
    mov ch, [bx]                    ; CH = vertices, CL = 4
    lea si, [bx + 8]
    mov di, [r3_pob]
    add di, O_VB
    mov word [r3_pxmin], 7FFFh
    mov word [r3_pxmax], 8000h
    mov word [r3_rmin], 7FFFh
    mov word [r3_rmax], 8000h
    xor bh, bh
.v:
    mov bl, [si]
    mov ax, [r3_m0 + bx]
    mov dx, [r3_m0 + 2 + bx]
    mov bl, [si + 1]
    add ax, [r3_m1 + bx]
    add dx, [r3_m1 + 2 + bx]
    mov bl, [si + 2]
    add ax, [r3_m2 + bx]
    add dx, [r3_m2 + 2 + bx]
    add si, 3
    add ax, bp
    add dx, [r3_cy16]
    sar dx, cl
    mov [di + V_X16], ax
    mov [di + V_ROW], dx
    mov bl, al
    and bl, 15
    shl bl, cl
    mov [di + V_XF], bl
    sar ax, cl
    mov [di + V_XI], ax
    add di, V_SIZE
    cmp ax, [r3_pxmin]
    jge .v1
    mov [r3_pxmin], ax
.v1:
    cmp ax, [r3_pxmax]
    jle .v2
    mov [r3_pxmax], ax
.v2:
    cmp dx, [r3_rmin]
    jge .v3
    mov [r3_rmin], dx
.v3:
    cmp dx, [r3_rmax]
    jle .v4
    mov [r3_rmax], dx
.v4:
    dec ch
    jnz .v
    ; --- where the planes and hulls are (rrmodel.py's level layout)
    mov bx, [r3_lv]
    mov si, [r3_pob]
    mov al, [bx]                    ; planes = verts + 3 * nv
    mov ah, 3
    mul ah
    add ax, bx
    add ax, 8
    mov [si + O_PL], ax
    mov dx, ax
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
    mov ax, [r3_pxmin]
    sub ax, R3_MARGIN
    jge .b1
    xor ax, ax
.b1:
    mov dx, [r3_pxmax]
    add dx, R3_MARGIN
    cmp dx, [r3_w]
    jle .b2
    mov dx, [r3_w]
.b2:
    cmp ax, dx
    jge .ok
    mov cl, [r3_sh]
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
    jge .b3
    xor ax, ax
.b3:
    mov dx, [r3_rmax]
    cmp dx, [r3_h]
    jle .b4
    mov dx, [r3_h]
.b4:
    cmp ax, dx
    jge .ok
    mov [si + O_BOX + 1], al
    mov [si + O_BOX + 3], dl
    mov byte [si + O_HB], 1
.ok:
    mov byte [si + O_OK], 1
    ; every vertex R3_NCM pixels inside the view's sides: no span can leave
    ; it (rrrender selfcheck 4b), so the core without the x clamps draws it
    mov byte [si + O_NC], 0
    cmp word [r3_pxmin], R3_NCM
    jl .nc
    mov ax, [r3_w]
    sub ax, R3_NCM
    cmp [r3_pxmax], ax
    jg .nc
    mov byte [si + O_NC], 1
.nc:
    mov bl, [r3_nd]
    xor bh, bh
    shl bx, 1
    mov [r3_ord + bx], si
    inc byte [r3_nd]
.cull:
    ret

; r3_mult - the multiples of one lattice step (rrrender multiples): AX = s,
; CX = the extent, DI -> T[0] of a table of 4-byte entries. T[k] =
; (k*s + 8) >> 4 and T[-k] = -T[k], from the top down: acc = ext*s + 8 (one
; IMUL; rrtables proves 15 |s| + 8 fits a word), then T[k] = acc SAR 4 and
; acc -= s, unrolled - entered at the block for k = ext.
R3_MB       equ 14                  ; bytes a block
r3_mult:
    mov word [di], 0
    jcxz .x
    mov bx, ax                      ; BX = s
    imul cx
    add ax, 8                       ; AX = acc
    mov si, 15
    sub si, cx                      ; blocks to skip
    mov dx, si
    shl si, 1
    shl si, 1
    shl si, 1
    sub si, dx
    shl si, 1                       ; x R3_MB
    add si, .b
    mov cl, 4
    jmp si
.x:
    ret
.b:
 %assign k 15
 %rep 15
    mov dx, ax
    sar dx, cl
    mov [di + 4 * k], dx
    neg dx
    mov [di - 4 * k], dx
    sub ax, bx
  %assign k k - 1
 %endrep
.e:
    times (15 * R3_MB) - (.e - .b) db 0     ; (a block is R3_MB bytes,
    times (.e - .b) - (15 * R3_MB) db 0     ;  or this fails to assemble)
    ret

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
    mov cl, 12
    shr ax, cl
    mov cl, 4
    shl dx, cl
    or ax, dx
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
; r3_drawobj - BX -> an object's state: its faces, hull by hull, back to
; front (rrrender.draw_mesh). ES = COMPOSE.
; =============================================================================
r3_drawobj:
    mov [r3_pob], bx
    lea ax, [bx + O_VB]
    mov [r3_vb], ax
    mov al, [bx + O_NC]             ; the core: 0 clamps x, 1 does not
    mov [r3_core], al
    mov ah, 8
    mul ah
    add ax, r3_cvt
    mov [r3_cvtp], ax
    ; the multiples of zt[i] and lo[i]: k * v for k = -15..15, words,
    ; unrolled: BX counts up, CX down, each stored once
    lea si, [bx + O_ZT]
    mov di, r3_zt0 + 15 * 2
    mov dx, 6
.mt:
    lodsw
    xor bx, bx
    xor cx, cx
    mov [di], bx
 %assign k 1
 %rep 15
    add bx, ax
    sub cx, ax
    mov [di + 2 * k], bx
    mov [di - 2 * k], cx
  %assign k k + 1
 %endrep
    add di, 62
    dec dx
    jnz .mt
    ; the hull order: plane k gives bit k = (pn . zt < 0)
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
    mov cl, [si + bx + 1]           ; its face count
    add bx, [di + O_HFP]
    mov si, [bx]                    ; its first face
    xor ch, ch
    jcxz .hull
    mov [r3_fc], cx
.face:
    ; visible = cn . zt < 0
    xor bh, bh
    mov bl, [si + 2]
    mov ax, [r3_zt0 + bx]
    mov bl, [si + 3]
    add ax, [r3_zt1 + bx]
    mov bl, [si + 4]
    add ax, [r3_zt2 + bx]
    jge .next
    mov [r3_fp], si
    ; shade = SHADE[clamp((sn . lo + 2048) >> 6, 0, 63)]
    mov bl, [si + 5]
    mov ax, [r3_lo0 + bx]
    mov bl, [si + 6]
    add ax, [r3_lo1 + bx]
    mov bl, [si + 7]
    add ax, [r3_lo2 + bx]
    add ax, 2048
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
    mov al, [rr_shade + bx]
    mov ah, [si]                    ; ink = mat * 8 + shade
    mov cl, 3
    shl ah, cl
    add al, ah
    mov ah, [r3_core]               ; the core's patterns already this ink?
    shl ah, 1
    mov bl, ah
    cmp al, [r3_pink + bx]
    je .pt
    mov [r3_pink + bx], al
    xor ah, ah                      ; its pattern: 4 bytes at r3_inks + ink * 4
    shl ax, 1
    shl ax, 1
    add ax, [r3_inks]
    xchg ax, si
    call [r3_patchv + bx]
    mov si, [r3_fp]
.pt:
    mov cl, [si + 1]
    xor ch, ch
    add si, 8
    call r3_poly
.pd:
    mov si, [r3_fp]
.next:
    mov al, [si + 1]
    xor ah, ah
    add si, ax
    add si, 8
    dec word [r3_fc]
    jnz .face
    jmp .hull
.x:
    ret

; =============================================================================
; r3_poly - one convex polygon (rrrender.polygon). CX = its vertices, SI ->
; their indices (already x V_SIZE into r3_vb), the core's patterns patched
; for its ink, ES = COMPOSE. Rows run in SEGMENTS - between two edge events,
; the view's top and its bottom - so a visible row tests nothing but its own
; span. An edge's vertex is named by a pointer to its index byte; the left
; chain steps +1 through the face's list, the right -1, both wrapping.
; =============================================================================
r3_poly:
    mov [r3_n], cx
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
    mov [r3_top], si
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
    mov ax, [r3_top]
    dec ax
    mov [r3_top], ax
    mov word [r3_ed], r3_le
    call r3_lstart
    jc .ret
    mov ax, [r3_top]
    mov word [r3_ed], r3_re
    call r3_rstart
    jc .ret
    mov ax, [r3_y]
r3p_seg:                            ; AX = y
    cmp ax, [r3_le + E_END]
    jl .lok
    mov ax, [r3_le + E_J]
    mov word [r3_ed], r3_le
    call r3_lstart
    jc r3_poly.ret
    mov ax, [r3_y]
.lok:
    cmp ax, [r3_re + E_END]
    jl .rok
    mov ax, [r3_re + E_J]
    mov word [r3_ed], r3_re
    call r3_rstart
    jc r3_poly.ret
    mov ax, [r3_y]
.rok:
    mov cx, [r3_le + E_END]         ; rows to the next event
    cmp cx, [r3_re + E_END]
    jle .m1
    mov cx, [r3_re + E_END]
.m1:
    cmp cx, [r3_ylim]
    jle .m2
    mov cx, [r3_ylim]
.m2:
    sub cx, ax                      ; CX = rows (> 0)
    mov si, [r3_le + E_X]           ; the edges into registers
    mov bp, [r3_re + E_X]
    mov dh, [r3_le + E_XF]
    mov dl, [r3_re + E_XF]
    or ax, ax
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
    adc bp, [r3_re + E_DI]
    dec ax
    jnz .st
    jcxz r3p_segend
    mov ax, [r3_y]
.vis:
    add cx, ax                      ; the segment ends at row y + rows
    mov [r3_y], cx
    mov di, cx
    shl di, 1
    mov di, [r3_rowtab + di]
    mov [r3_bend], di
    mov bx, ax
    shl bx, 1
    and ax, 3                       ; the core, at the row's phase
    shl ax, 1
    mov di, [r3_cvtp]
    add di, ax
    mov bx, [r3_rowtab + bx]        ; BX = row y's offset in COMPOSE
    jmp [di]
r3p_segend:
    mov [r3_le + E_X], si
    mov [r3_re + E_X], bp
    mov [r3_le + E_XF], dh
    mov [r3_re + E_XF], dl
    mov ax, [r3_y]
    cmp ax, [r3_ylim]
    jl r3p_seg
r3_poly.ret:
    ret

;  r3_lstart / r3_rstart - rrrender polygon's start() for the left chain (i+1)
; and the right (i-1): [r3_ed] -> the edge, AX = the vertex it starts at (a
; pointer to its index byte). Walks past horizontal edges; CF=1 when the
; chain turns upward (no edge). CF=0: the edge is set up (r3_eset).
; Clobbers everything.
%macro R3START 2
%1:
    mov cx, [r3_n]
    mov bp, [r3_vb]
    xor bx, bx
.l:
    mov dx, ax
 %if %2 > 0
    inc dx
    cmp dx, [r3_fend]
    jb .q
    mov dx, [r3_fi]
 %else
    dec dx
    cmp dx, [r3_fi]
    jae .q
    mov dx, [r3_fend]
    dec dx
 %endif
.q:
    mov si, ax
    mov bl, [si]
    mov si, bp
    add si, bx                      ; SI = vertex i
    mov di, dx
    mov bl, [di]
    mov di, bp
    add di, bx                      ; DI = vertex j
    mov ax, [di + V_ROW]
    cmp ax, [si + V_ROW]
    jg r3_eset
    jl .no
    mov ax, dx                      ; horizontal: i = j
    loop .l
.no:
    stc
    ret
%endmacro
    R3START r3_lstart, 1
    R3START r3_rstart, -1

; r3_eset - the edge [r3_ed] from vertex SI to vertex DI (named by DX, row
; AX). Its start: the vertex's x + 1/2 and 1/256. Its slope, rrrender
; edge_slope: m = (8 dx16 * RECIP[dy]) >> 14, IMUL then two SHL/RCL (floor),
; 1/256 pixel a row in 16 bits signed - the whole pixels its high byte
; (CBW makes the word), the 1/256 its low. RECIP[0] = RECIP[1] = 0 is the
; one-row edge that never steps; rrrender's selfcheck proves dy <= RECIP_MAX
; and |dx16| < 4096 (so 8 dx16 is a word) for every model on every adapter.
r3_eset:
    mov bx, [r3_ed]
    mov [bx + E_J], dx
    mov [bx + E_END], ax
    sub ax, [si + V_ROW]
    shl ax, 1
    xchg ax, bp                     ; BP = 2 dy
    mov ax, [si + V_XI]
    mov [bx + E_X], ax
    mov al, [si + V_XF]
    mov [bx + E_XF], al
    mov ax, [di + V_X16]
    sub ax, [si + V_X16]            ; dx16
    shl ax, 1
    shl ax, 1
    shl ax, 1
    imul word [ds:rr_recip + bp]
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1                       ; DX = m
    mov al, dh
    cbw
    mov [bx + E_DI], ax
    mov [bx + E_DF], dl
    clc
    ret

; =============================================================================
; THE RASTER CORES. Entered by `jmp [r3_cvt + (core * 4 + (y & 3)) * 2]` with
;   SI = the left edge's x, BP = the right edge's (whole pixels, x + 1/2:
;        rrrender's (x + 128) >> 8), DH / DL their 1/256
;   BX = the row's offset in COMPOSE, [r3_bend] = the offset after the last
;   ES = COMPOSE
; and back to r3p_segend when the segment's rows are done. A row:
;   x0 = max(xl, 0), x1 = min(xr, W) (r3c_clip only); nothing if x0 >= x1
;   r3_lb / r3_lm by x0: the first byte and the bits of it the span keeps;
;   r3_rt by x1: the last byte and its kept bits. The end bytes are masked,
;   new = ((old ^ pat) & keep) ^ pat; the middle is REP STOSB
;   both edges step: frac += dfrac; x += dint + carry
; One code for every format: the tables are built and the view width and
; stride patched in at the mode set (r3_setgeom), the ink's four pattern
; bytes patched in when a face's ink differs from the core's last (the five
; .x? sites of each phase, r3c_*_patch).
; =============================================================================
%macro R3ROW 3                      ; %1 = phase (row & 3), %2 = the next, %3 = clamp
.p%1:
    mov ax, si
    mov cx, bp
 %if %3
    or ax, ax
    js .fl%1
.al%1:
    cmp cx, strict word 0           ; W
.w%1:
    jg .fr%1
.ar%1:
 %endif
    cmp ax, cx
    jge .s%1
    shl cx, 1
    mov di, cx
    mov cx, [r3_rt + di]            ; CL = last byte, CH = its bits kept
    shl ax, 1
    xchg ax, di
    mov ah, [r3_lm + di]            ; AH = the first byte's bits kept
    mov di, [r3_lb + di]            ; DI = the first byte
    sub cx, di                      ; CL = bytes after the first
    add di, bx
    mov al, [es:di]
    or cl, cl
    jz .o%1
.xa%1:
    xor al, 0
    and al, ah
.xb%1:
    xor al, 0
    stosb
    mov ah, ch
    xor ch, ch
    dec cx
.xc%1:
    mov al, 0
    rep stosb
    mov al, [es:di]
.t%1:
.xd%1:
    xor al, 0
    and al, ah
.xe%1:
    xor al, 0
    stosb
.s%1:
    add dh, [r3_le + E_DF]
    adc si, [r3_le + E_DI]
    add dl, [r3_re + E_DF]
    adc bp, [r3_re + E_DI]
.sb%1:
    add bx, byte 0                  ; STRIDE
    cmp bx, [r3_bend]
 %if %1 < 3
    jne .p%2
 %else
    je .e
    jmp .p0
.e:
 %endif
    jmp r3p_segend
.o%1:
    or ah, ch                       ; one byte: keep what either end keeps
    jmp short .t%1
 %if %3
.fl%1:
    xor ax, ax
    jmp short .al%1
.fr%1:
    mov cx, [r3_w]
    jmp short .ar%1
 %endif
%endmacro

%macro R3CORE 2
%1:
    R3ROW 0, 1, %2
    R3ROW 1, 2, %2
    R3ROW 2, 3, %2
    R3ROW 3, 0, %2
; %1_patch - SI -> an ink's four pattern bytes, into the core's sites
%1_patch:
 %assign ph 0
 %rep 4
    lodsb
    mov [%1.xa %+ ph + 1], al
    mov [%1.xb %+ ph + 1], al
    mov [%1.xc %+ ph + 1], al
    mov [%1.xd %+ ph + 1], al
    mov [%1.xe %+ ph + 1], al
  %assign ph ph + 1
 %endrep
    ret
%endmacro

    R3CORE r3c_clip, 1
    R3CORE r3c_free, 0

; =============================================================================
; r3_erase - last frame's boxes to black. ES = COMPOSE.
; =============================================================================
r3_erase:
    mov cl, [r3_nprev]
    xor ch, ch
    jcxz .x
    mov si, r3_prev
.r:
    push cx
    mov al, [si + 1]
    xor ah, ah
    mul word [r3_stride]
    add ax, RR_COMP_PIX
    mov bl, [si]
    xor bh, bh
    add ax, bx
    mov di, ax
    mov al, [si + 2]
    sub al, bl
    xor ah, ah
    mov bx, ax                      ; BX = bytes a row
    mov dx, [r3_stride]
    sub dx, ax                      ; DX = the step to the next row
    mov al, [si + 3]
    sub al, [si + 1]
    xor ah, ah
    mov bp, ax                      ; BP = rows
    xor ax, ax
.row:
    mov cx, bx
    shr cx, 1
    rep stosw
    adc cx, cx
    rep stosb
    add di, dx
    dec bp
    jnz .row
    add si, 4
    pop cx
    loop .r
.x:
    ret

; =============================================================================
; r3_dirty - this frame's boxes (draw order), then last frame's, merged as
; rrrender._merge does (the first touching pair, in order, until none
; touch), into COMPOSE's list; this frame's become last frame's. ES = COMPOSE.
; =============================================================================
r3_dirty:
    push ds
    pop es
    mov di, r3_rl
    xor bx, bx
    xor dx, dx                      ; DL = rectangles, DH = this frame's
.c:
    cmp bl, [r3_nd]
    jae .cp
    push bx
    shl bx, 1
    mov si, [r3_ord + bx]
    pop bx
    inc bx
    cmp byte [si + O_HB], 0
    je .c
    add si, O_BOX
    movsw
    movsw
    inc dl
    jmp short .c
.cp:
    mov dh, dl
    mov cl, [r3_nprev]
    xor ch, ch
    add dl, cl
    shl cx, 1
    mov si, r3_prev
    rep movsw
    mov cl, dh                      ; this frame's -> last frame's
    xor ch, ch
    mov [r3_nprev], cl
    shl cx, 1
    mov si, r3_rl
    mov di, r3_prev
    rep movsw
    mov [r3_rn], dl
.again:                             ; the first pair (i, j) that touches
    xor bx, bx                      ; BX = i * 4
.i:
    mov al, [r3_rn]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    mov [r3_rend], ax
    lea di, [bx + 4]                ; DI = j * 4
.j:
    cmp di, [r3_rend]
    jae .in
    mov al, [r3_rl + bx]            ; a[0] <= b[2]
    cmp al, [r3_rl + di + 2]
    ja .jn
    mov al, [r3_rl + di]            ; b[0] <= a[2]
    cmp al, [r3_rl + bx + 2]
    ja .jn
    mov al, [r3_rl + bx + 1]        ; a[1] <= b[3]
    cmp al, [r3_rl + di + 3]
    ja .jn
    mov al, [r3_rl + di + 1]        ; b[1] <= a[3]
    cmp al, [r3_rl + bx + 3]
    ja .jn
    mov al, [r3_rl + di]            ; the union into i
    cmp al, [r3_rl + bx]
    jae .u0
    mov [r3_rl + bx], al
.u0:
    mov al, [r3_rl + di + 1]
    cmp al, [r3_rl + bx + 1]
    jae .u1
    mov [r3_rl + bx + 1], al
.u1:
    mov al, [r3_rl + di + 2]
    cmp al, [r3_rl + bx + 2]
    jbe .u2
    mov [r3_rl + bx + 2], al
.u2:
    mov al, [r3_rl + di + 3]
    cmp al, [r3_rl + bx + 3]
    jbe .u3
    mov [r3_rl + bx + 3], al
.u3:
    lea si, [r3_rl + di + 4]        ; j deleted: the rest move down
    add di, r3_rl
    mov cx, [r3_rend]
    add cx, r3_rl
    sub cx, si
    shr cx, 1
    rep movsw
    dec byte [r3_rn]
    jmp .again
.jn:
    add di, 4
    jmp .j
.in:
    add bx, 4
    cmp bx, [r3_rend]
    jb .i
    ; COMPOSE's list: (xb, y, wb, h)
    mov es, [rr_ctx + RRC_COMPOSE]
    mov di, RRD_NRECT
    mov al, [r3_rn]
    mov ah, 0                       ; (no dust yet)
    stosw
    mov cl, [r3_rn]
    xor ch, ch
    jcxz .x
    mov si, r3_rl
.w:
    lodsw                           ; AL = x0, AH = y0
    mov bx, ax
    lodsw                           ; AL = x1, AH = y1
    sub al, bl
    sub ah, bh
    xchg ax, bx
    stosw
    xchg ax, bx
    stosw
    loop .w
.x:
    ret

; =============================================================================
; r3_demo - with no producer (SCENE's RRSF_EXT clear): write the packet from
; the tick counter. ES = SCENE. A model turns on two axes (yaw t, pitch t/2,
; 256ths of a turn) at a range sweeping 300..5000 half-metres and back over
; 2,350 ticks; the model changes every 512 ticks.
; =============================================================================
r3_demo:
    xor di, di
    mov cx, RRSC_SIZE / 2
    xor ax, ax
    rep stosw
    mov byte [es:RRSC_NOBJ], 1
    mov word [es:RRSC_LIGHT], -7318     ; rrrender DEFAULT_LIGHT
    mov word [es:RRSC_LIGHT + 2], -12197
    mov word [es:RRSC_LIGHT + 4], -8131
    mov ax, [r3_tick]
    mov [es:RRSC_SEQ], ax
    mov cl, 9
    shr ax, cl
    and al, 3
    mov [es:RRSC_OBJ + RRSO_MODEL], al
    mov ax, [r3_tick]                   ; the range: a triangle wave
    xor dx, dx
    mov bx, 2350
    div bx
    mov ax, dx
    cmp ax, 1175
    jbe .tr
    sub ax, bx
    neg ax
.tr:
    shl ax, 1
    shl ax, 1
    add ax, RR_R_BUMP
    mov [es:RRSC_OBJ + RRSO_RANGE], ax
    mov [es:RRSC_OBJ + RRSO_CENTRE + 4], ax
    ; basis = yaw(a) * pitch(b): X = (ca, 0, -sa), Y = (sa sb, cb, ca sb),
    ; Z = (sa cb, -sb, ca cb)
    mov bl, [r3_tick]
    mov al, bl
    call r3_sin
    mov [r3_sa], ax
    lea ax, [bx + 64]
    call r3_sin
    mov [r3_ca], ax
    mov bx, [r3_tick]
    shr bx, 1
    mov al, bl
    call r3_sin
    mov [r3_sb], ax
    lea ax, [bx + 64]
    call r3_sin
    mov [r3_cb], ax
%define B(i) (RRSC_OBJ + RRSO_BASIS + (i) * 2)
    mov ax, [r3_ca]
    mov [es:B(0)], ax
    mov ax, [r3_sa]
    neg ax
    mov [es:B(2)], ax
    mov ax, [r3_sa]
    mov bx, [r3_sb]
    call r3_m14
    mov [es:B(3)], ax
    mov ax, [r3_cb]
    mov [es:B(4)], ax
    mov ax, [r3_ca]
    mov bx, [r3_sb]
    call r3_m14
    mov [es:B(5)], ax
    mov ax, [r3_sa]
    mov bx, [r3_cb]
    call r3_m14
    mov [es:B(6)], ax
    mov ax, [r3_sb]
    neg ax
    mov [es:B(7)], ax
    mov ax, [r3_ca]
    mov bx, [r3_cb]
    call r3_m14
    mov [es:B(8)], ax
    ret

; r3_sin - AL = an angle in 256ths -> AX = sin, s2.14
r3_sin:
    push bx
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov ax, [rr_sin + bx]
    pop bx
    ret

; r3_m14 - AX = AX * BX >> 14 (s2.14 product, floor)
r3_m14:
    imul bx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov ax, dx
    ret

; =============================================================================
; data
; =============================================================================
; the formats: db RRF_*, db pixels-a-byte shift, dw the geometry row, dw the
; ink patterns, dw the core's four phases
FR_SH       equ 1
FR_GEOM     equ 2
FR_INKS     equ 4
FR_SIZE     equ 6
r3_fmts:
    db RRF_1BPP, 3
    dw rr_geom_herc, rr_ink_herc
    db RRF_2BPP, 2
    dw rr_geom_cga, rr_ink_cga
    db RRF_PLANAR16, 3              ; VID's stub: a 1bpp mask (see the head)
    dw rr_geom_planar16, rr_ink_herc
    db 0

; the cores' phases (core * 4 + row & 3) and pattern patchers (core)
r3_cvt:     dw r3c_clip.p0, r3c_clip.p1, r3c_clip.p2, r3c_clip.p3
            dw r3c_free.p0, r3c_free.p1, r3c_free.p2, r3c_free.p3
r3_patchv:  dw r3c_clip_patch, r3c_free_patch

r3_mdl:     dw rrmdl_fighter, rrmdl_gunship, rrmdl_raider, rrmdl_station

r3_conv:    db 0                    ; the models are converted (once a load)
r3_gen:     db 0

%include "rrtables.inc"             ; GENERATED (build/rrgen/): tools/rrtables.py
%include "rrinks.inc"
%include "rrgeom.inc"
%include "rrmodels.inc"             ; GENERATED: tools/rrmodel.py build --emit

; --- bss ---------------------------------------------------------------------
%assign R3_BSSN 0
%macro R3VAR 2
%1 equ rr_image_end + R3_BSSN
 %assign R3_BSSN R3_BSSN + (%2)
%endmacro
R3_MT       equ 31 * 4                  ; a vertex multiples table
R3_WMAX     equ 448                     ; the widest view the tables hold
R3_HMAX     equ 256                     ; ...and the tallest
R3VAR r3_pat, 4                     ; this polygon's four pattern bytes
R3VAR r3_fmt, 1
R3VAR r3_sh, 1
R3VAR r3_nd, 1                      ; objects to draw this frame
R3VAR r3_nprev, 1                   ; boxes drawn last frame
R3VAR r3_rn, 1
R3VAR r3_oi, 1
R3VAR r3_bpp, 1
R3VAR r3_pm, 1
R3VAR r3_core, 1
R3VAR r3_tick, 2
R3VAR r3_w, 2
R3VAR r3_h, 2
R3VAR r3_w2, 2
R3VAR r3_h2, 2
R3VAR r3_w8, 2
R3VAR r3_h8, 2
R3VAR r3_stride, 2
R3VAR r3_fx16, 2                    ; (these four in this order: one movsw run)
R3VAR r3_fy16, 2
R3VAR r3_F7x, 2
R3VAR r3_F7y, 2
R3VAR r3_inks, 2
R3VAR r3_mi, 2
R3VAR r3_li, 2
R3VAR r3_blob, 2
R3VAR r3_hp, 2
R3VAR r3_pob, 2
R3VAR r3_po, 2
R3VAR r3_lv, 2
R3VAR r3_z, 2
R3VAR r3_cx16, 2
R3VAR r3_cy16, 2
R3VAR r3_S, 2
R3VAR r3_Px, 2
R3VAR r3_Py, 2
R3VAR r3_sx, 2
R3VAR r3_sy, 2
R3VAR r3_ax, 2
R3VAR r3_pxmin, 2
R3VAR r3_pxmax, 2
R3VAR r3_rmin, 2
R3VAR r3_rmax, 2
R3VAR r3_vb, 2
R3VAR r3_op, 2
R3VAR r3_fp, 2
R3VAR r3_n, 2
R3VAR r3_fi, 2
R3VAR r3_fend, 2
R3VAR r3_ylim, 2
R3VAR r3_ed, 2
R3VAR r3_cvtp, 2
R3VAR r3_fc, 2
R3VAR r3_bend, 2
R3VAR r3_ytop, 2
R3VAR r3_ybot, 2
R3VAR r3_top, 2
R3VAR r3_y, 2
R3VAR r3_rend, 2
R3VAR r3_sa, 2
R3VAR r3_ca, 2
R3VAR r3_sb, 2
R3VAR r3_cb, 2
R3VAR r3_le, E_SIZE
R3VAR r3_re, E_SIZE
R3VAR r3_ord, 2 * RRSC_MAXOBJ
R3VAR r3_prev, 4 * RRSC_MAXOBJ
R3VAR r3_rl, 4 * 2 * RRSC_MAXOBJ
R3VAR r3_hfp, 8 * 3 * RRMDL_COUNT
R3VAR r3_m0, R3_MT
R3VAR r3_m1, R3_MT
R3VAR r3_m2, R3_MT
R3VAR r3_zt0, 62                    ; six word tables, k * v for k = -15..15:
R3VAR r3_zt1, 62                    ; the zt's, then the lo's (r3_drawobj
R3VAR r3_zt2, 62                    ; builds them in this order)
R3VAR r3_lo0, 62
R3VAR r3_lo1, 62
R3VAR r3_lo2, 62
R3VAR r3_sc, RRSC_BD                ; the packet's head and objects
R3VAR r3_obj, O_SIZE * RRSC_MAXOBJ
R3VAR r3_pink, 4                    ; the ink each core's sites hold (x2)
R3VAR r3_rowtab, 2 * (R3_HMAX + 1)  ; COMPOSE offset of each view row
R3VAR r3_lb, 2 * R3_WMAX            ; by x0: the first byte
R3VAR r3_lm, 2 * R3_WMAX            ; by x0: its bits (even bytes)
R3VAR r3_rt, 2 * (R3_WMAX + 1)      ; by x1: the last byte, its bits
    RR_MODULE_END R3_BSSN
