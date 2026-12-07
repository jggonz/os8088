; =============================================================================
; rr3dpp.inc - R3D's TRUE PERSPECTIVE (RRSOL_PERSP, RR_ABI 35; REGULUS-SPEC
; 11.3.3): a model the eye flies INTO - the lanegate's ring - placed and
; projected vertex by vertex, clipped by a near plane and the view's sides,
; so its frame passes round the view and behind. tools/rrrender.py is the
; specification (persp_transform, persp_poly, draw_mesh) and every rule
; here is one of its, word for word; rrexact proves the frames equal.
;
; One PERSP object a frame (rrrender _render): its places, masks and planes
; are this file's state, not the object record's. Units are 1/64 lattice:
; a ring 2 km off and one about the eye both fit a word.
; =============================================================================

; r3_pxf - r3_xform's RRSOL_PERSP path, from its project_centre: SI -> the
; packet's object, DI -> its record (level, hulls and range set).
;   kk = max(R3_PK, (S r) >> 13); culled when |c| >= 4 kk (a component);
;   cl = IDIV(c << 12, kk); V = cl + (sum_i v_i (B[i] SAR 6)) SAR 2, by
;   r3_mult's tables (x: r3_mx*, y: r3_my*, z: r3_zt*, which r3_drawobj
;   rebuilds after); each V's OUT mask; culled when one plane fails them
;   all; zt = (B[i] . cl) >> 18 (1/4 lattice), lo as any object's; the
;   unclipped vertices projected into O_VB; the box the vertices' (r3_xform
;   .vbb) when none is out, else the whole view (.pl).
r3_pxf:
    cmp byte [r3_nd], 0             ; one PERSP object a frame: a second
    je .one                         ; after one drawn is not
    mov bx, [r3_ord]
    cmp byte [bx + O_PP], 0
    je .one
.cull:
    jmp r3_xform.cull
.one:
    mov byte [di + O_PP], 1
    mov ax, [si + RRSO_RANGE]
    push ax
    call r3_rix
    pop ax
    mul word [rr_range + bx]        ; DX:AX = S r
    mov cl, 13
    shr ax, cl
    mov cl, 3
    shl dx, cl
    or ax, dx                       ; (S r) >> 13 (under 16384: selfcheck)
    cmp ax, R3_PK
    jae .k
    mov ax, R3_PK
.k:
    mov [r3_kk], ax
    xor bx, bx                      ; the centre, a component at a time
.c:
    mov ax, [si + RRSO_CENTRE + bx]
    push ax
    call r3_abs4
    cmp ax, [r3_kk]                 ; |c| >= 4 kk: culled
    pop ax
    jae .cull
    mov dx, 4096
    imul dx
    idiv word [r3_kk]
    mov [r3_pcl + bx], ax
    inc bx
    inc bx
    cmp bx, 6
    jb .c
    ; the side planes' tangents: ((w8 + 16) << 12) DIV fx16, and y's
    mov ax, [r3_w8]
    mov bx, [r3_fx16]
    call r3_ptn
    mov [r3_TX], ax
    mov ax, [r3_h8]
    mov bx, [r3_fy16]
    call r3_ptn
    mov [r3_TY], ax
    ; the basis's multiples: B[i][k] SAR 6, k * that for |k| <= ext[i]
    mov word [r3_mbase], 0
    mov word [r3_ax], 0             ; 2 i
.ax:
    mov word [r3_pkc], 0            ; 2 k
.ak:
    mov si, [r3_po]
    mov bx, [r3_ax]
    add si, bx
    shl bx, 1
    add si, bx                      ; + 6 i
    add si, [r3_pkc]
    mov ax, [si + RRSO_BASIS]
    mov cl, 6
    sar ax, cl
    push ax
    mov di, [r3_ax]
    mov cx, di
    shl di, 1
    shl di, 1
    shl di, 1
    shl di, 1
    shl di, 1
    sub di, cx                      ; 62 i
    mov bx, [r3_pkc]
    add di, [r3_ptb + bx]
    mov bx, [r3_lv]
    mov si, [r3_ax]
    shr si, 1
    mov cl, [bx + 4 + si]           ; ext[i]
    xor ch, ch
    pop ax
    call r3_mult
    add word [r3_pkc], 2
    cmp word [r3_pkc], 6
    jb .ak
    add word [r3_ax], 2
    cmp word [r3_ax], 6
    jb .ax
    ; the vertices' places (r3_pV) and OUT masks (r3_pmk)
    mov bx, [r3_lv]
    mov cl, [bx]
    xor ch, ch
    lea si, [bx + R3_LVHDR]
    mov di, r3_pV
    xor bh, bh
.v:
    mov bl, [si]
    mov ax, [r3_mx0 + bx]
    mov dx, [r3_my0 + bx]
    mov bp, [r3_zt0 + bx]
    mov bl, [si + 1]
    add ax, [r3_mx1 + bx]
    add dx, [r3_my1 + bx]
    add bp, [r3_zt1 + bx]
    mov bl, [si + 2]
    add ax, [r3_mx2 + bx]
    add dx, [r3_my2 + bx]
    add bp, [r3_zt2 + bx]
    sar ax, 1
    sar ax, 1
    add ax, [r3_pcl]
    mov [di], ax
    sar dx, 1
    sar dx, 1
    add dx, [r3_pcl + 2]
    mov [di + 2], dx
    sar bp, 1
    sar bp, 1
    add bp, [r3_pcl + 4]
    mov [di + 4], bp
    add si, 3
    add di, 6
    loop .v
    mov [r3_pln], si                ; (the planes follow the vertices)
    mov word [r3_pand], 0FFh        ; (and r3_por = 0)
    mov bx, [r3_lv]
    mov cl, [bx]
    xor ch, ch
    mov si, r3_pV
    mov di, r3_pmk
.m:
    push cx
    xor bl, bl                      ; BL = its mask: the near plane,
    cmp word [si + 4], R3_PZN
    jge .m0
    inc bx
.m0:
    mov ax, [si + 4]                ; x's two,
    imul word [r3_TX]
    mov [r3_q], ax
    mov [r3_q + 2], dx
    mov ax, [si]
    call r3_pside
    mov ax, [si + 4]                ; y's two
    imul word [r3_TY]
    mov [r3_q], ax
    mov [r3_q + 2], dx
    mov ax, [si + 2]
    call r3_pside
    mov [di], bl
    and [r3_pand], bl
    or [r3_por], bl
    add si, 6
    inc di
    pop cx
    loop .m
    cmp byte [r3_pand], 0           ; one plane fails every vertex: culled
    jne .cull
    ; zt[i] = (B[i] . cl) >> 18
    mov di, [r3_pob]
    mov si, [r3_po]
    xor bx, bx
.z:
    mov ax, [si + RRSO_BASIS]
    imul word [r3_pcl]
    mov cx, ax
    mov bp, dx
    mov ax, [si + RRSO_BASIS + 2]
    imul word [r3_pcl + 2]
    add cx, ax
    adc bp, dx
    mov ax, [si + RRSO_BASIS + 4]
    imul word [r3_pcl + 4]
    add ax, cx
    adc dx, bp
    sar dx, 1
    sar dx, 1
    mov [di + O_ZT + bx], dx
    add si, 6
    inc bx
    inc bx
    cmp bx, 6
    jb .z
    call r3_xlo
    ; the vertices inside every plane, projected into O_VB
    mov bx, [r3_lv]
    mov cl, [bx]
    xor ch, ch
    mov si, r3_pV
    mov di, [r3_pob]
    add di, O_VB
    mov bx, r3_pmk
.p:
    cmp byte [bx], 0
    jne .pn
    push bx
    push cx
    call r3_pproj
    pop cx
    pop bx
.pn:
    add si, 6
    add di, V_SIZE
    inc bx
    loop .p
    cmp byte [r3_por], 0
    jne .all
    jmp r3_xform.vbb                ; the vertices' box
.all:
    xor ax, ax                      ; one out: the whole view, clamped
    mov [r3_pxmin], ax
    mov [r3_rmin], ax
    mov ax, [r3_w]
    mov [r3_pxmax], ax
    mov ax, [r3_h]
    mov [r3_rmax], ax
    jmp r3_xform.pl

r3_ptb:     dw r3_mx0 + 15 * 2, r3_my0 + 15 * 2, r3_zt0 + 15 * 2

; r3_ptn - AX = a half-extent in 1/16 px, BX = its focal -> AX = ((AX + 16)
; << 12) DIV BX, a side plane's tangent (4.12). Clobbers CL, DX.
r3_ptn:
    add ax, 16
    mov dx, ax
    mov cl, 12
    shl ax, cl
    mov cl, 4
    shr dx, cl
    div bx
    ret

; r3_pside - AX = a coordinate c, [r3_q] = T z: BL = BL << 2 | the two side
; planes' bits, T z - (c << 12) < 0 then T z + (c << 12) < 0. Clobbers AX,
; CX, DX, BP.
r3_pside:
    R3SHL12                         ; DX:AX = c << 12
    mov cx, ax
    mov bp, dx                      ; BP:CX = c << 12
    mov ax, [r3_q]
    mov dx, [r3_q + 2]
    sub ax, cx
    sbb dx, bp
    shl dx, 1
    rcl bl, 1
    mov ax, [r3_q]
    mov dx, [r3_q + 2]
    add ax, cx
    adc dx, bp
    shl dx, 1
    rcl bl, 1
    ret

; r3_pclamp - AX = IDIV(DX:AX, z) clamped to +-BX (rrrender persp_proj:
; no quotient leaves a word, selfcheck). Clobbers DX.
r3_pclamp:
    idiv word [si + 4]
    cmp ax, bx
    jle .l
    mov ax, bx
.l:
    neg bx
    cmp ax, bx
    jge .h
    mov ax, bx
.h:
    ret

; r3_pproj - SI -> a place (x, y, z), DI -> a vertex: V_X16 = vx16 + w8 +
; 8 and V_ROW = ((vy16 + 8) SAR 4) + h/2, vx16 = IDIV(x fx16, z) clamped
; to +-(w8 + 16), vy16 likewise (rrrender persp_proj). Clobbers AX, BX,
; CL, DX.
r3_pproj:
    mov ax, [si]
    imul word [r3_fx16]
    mov bx, [r3_w8]
    add bx, 16
    call r3_pclamp
    add ax, [r3_w8]
    add ax, 8
    mov [di + V_X16], ax
    mov ax, [si + 2]
    imul word [r3_fy16]
    mov bx, [r3_h8]
    add bx, 16
    call r3_pclamp
    add ax, 8
    mov cl, 4
    sar ax, cl
    add ax, [r3_h2]
    mov [di + V_ROW], ax
    ret

; r3_pfv - SI -> a place, BL = a plane (0..4) -> DX:AX = its value, inside
; when >= 0 (rrrender persp_f): z - R3_PZN; T z -+ (c << 12), x's with TX
; for 1 and 2, y's with TY for 3 and 4. Clobbers CX.
r3_pfv:
    or bl, bl
    jnz .s
    mov ax, [si + 4]
    sub ax, R3_PZN
    cwd
    ret
.s:
    mov cx, [si]
    mov ax, [r3_TX]
    cmp bl, 3
    jb .t
    mov cx, [si + 2]
    mov ax, [r3_TY]
.t:
    imul word [si + 4]
    push dx
    push ax                         ; T z
    mov ax, cx
    R3SHL12                         ; c << 12
    test bl, 1
    jz .p
    neg dx                          ; (1 and 3: minus it)
    neg ax
    sbb dx, 0
.p:
    pop cx
    add ax, cx
    pop cx
    adc dx, cx
    ret

; r3_pcut - SI -> P, BX -> Q, [r3_pf + ...] at BP -> a = f(P) and b = f(Q)
; (opposite sides), DI -> the cut (rrrender persp_cut): |a| and |a| + |b|
; shifted right together until the sum is under 32768, t = (|a| << 14) DIV
; the sum, each component P + ((Q - P) t) >> 14. Clobbers AX, CX, DX.
r3_pcut:
    push bx
    mov ax, [ds:bp]
    mov dx, [ds:bp + 2]
    or dx, dx
    jns .a
    neg dx
    neg ax
    sbb dx, 0
.a:
    push dx
    push ax                         ; |a|
    mov ax, [ds:bp + 4]
    mov dx, [ds:bp + 6]
    or dx, dx
    jns .b
    neg dx
    neg ax
    sbb dx, 0
.b:
    pop cx
    pop bx                          ; BX:CX = |a|
    add ax, cx
    adc dx, bx                      ; DX:AX = the sum
.sh:
    cmp dx, 80h                     ; the sum at least 2^23: eight of the
    jb .sb                          ; steps below at once, a byte's move
    mov al, ah
    mov ah, dl
    mov dl, dh
    xor dh, dh
    mov cl, ch
    mov ch, bl
    mov bl, bh
    xor bh, bh
    jmp short .sh
.sb:
    or dx, dx
    jnz .s1
    test ah, 80h
    jz .s2
.s1:
    shr dx, 1
    rcr ax, 1
    shr bx, 1
    rcr cx, 1
    jmp short .sb
.s2:
    xchg ax, cx                     ; CX = the sum, AX = |a| (under it)
    mov dx, 16384
    mul dx
    div cx                          ; AX = t
    mov cx, ax
    pop bx
    push bx
    mov dx, 3
.c:
    push dx
    mov ax, [bx]
    sub ax, [si]
    imul cx
    shl ax, 1                       ; DX:AX >> 14, its low word: two steps
    rcl dx, 1                       ; left and the high word (a shift by CL
    shl ax, 1                       ; 14 is 64 cycles)
    rcl dx, 1
    xchg ax, dx
    add ax, [si]
    mov [di], ax
    inc si
    inc si
    inc bx
    inc bx
    inc di
    inc di
    pop dx
    dec dx
    jnz .c
    sub si, 6
    sub di, 6
    pop bx
    ret

; r3_ppoly - a face of the PERSP object (rrrender persp_poly), as r3_poly
; takes one: CX corners, SI -> their vertex offsets (x V_SIZE). Its corners'
; projections when none is out; nothing when all fail one plane; else its
; places clipped in turn by the planes a corner fails (Sutherland-Hodgman)
; and projected; then every edge cut in n =
; (|dx16| >> R3_PSPLIT) + 1 pieces (edge_slope's operands) into r3_pvb, and
; r3_poly draws that. ES (the target) is kept: no string op here.
r3_ppoly:
    mov [r3_pn], cx
    push si
    push cx
    mov dx, 001Fh                   ; DH = the corners' masks ORed, DL ANDed
.o:
    lodsb
    shr al, 1
    shr al, 1
    mov bl, al
    xor bh, bh
    mov al, [r3_pmk + bx]
    or dh, al
    and dl, al
    loop .o
    pop cx
    pop si
    or dh, dh
    jz .in
    or dl, dl                       ; every corner past one plane: nothing
    jz .clip
    ret
.in:
    mov di, r3_pcC                  ; none out: the projections
    mov bx, [r3_vb]
.u:
    lodsb
    xor ah, ah
    push si
    mov si, ax
    mov dx, [bx + si + V_X16]
    mov [di], dx
    mov dx, [bx + si + V_ROW]
    mov [di + 2], dx
    pop si
    add di, 4
    loop .u
    jmp .split
.clip:
    mov [r3_pfo], dh                ; (the planes to cut by: bit 4 the next)
    mov di, r3_pcA                  ; the places
.a:
    lodsb
    shr al, 1
    shr al, 1
    mov ah, 6
    mul ah
    mov bx, ax
    mov ax, [r3_pV + bx]
    mov [di], ax
    mov ax, [r3_pV + bx + 2]
    mov [di + 2], ax
    mov ax, [r3_pV + bx + 4]
    mov [di + 4], ax
    add di, 6
    loop .a
    mov si, r3_pcA                  ; SI = in, DI = out
    mov di, r3_pcB
    xor bl, bl                      ; BL = the plane
.k:
    test byte [r3_pfo], 10h         ; only a plane some corner fails can
    jnz .kc                         ; cut it (rrrender persp_poly)
    jmp .kn
.kc:
    mov ax, [r3_pn]                 ; corner 0 again after the last, so
    mov cx, 6                       ; every corner's next is the one after
    mul cx                          ; it (in and its value)
    mov bp, si
    add bp, ax
    mov ax, [si]
    mov [ds:bp], ax
    mov ax, [si + 2]
    mov [ds:bp + 2], ax
    mov ax, [si + 4]
    mov [ds:bp + 4], ax
    push si                         ; the plane's value at each
    mov cx, [r3_pn]
    inc cx
    mov bp, r3_pf
.f:
    push cx
    call r3_pfv
    pop cx
    mov [ds:bp], ax
    mov [ds:bp + 2], dx
    add si, 6
    add bp, 4
    loop .f
    pop si
    push si
    push di
    mov bp, r3_pf
    mov cx, [r3_pn]
    xor dx, dx                      ; DX = the corners out
.e:
    test byte [ds:bp + 3], 80h      ; the corner, inside
    jnz .e1
    mov ax, [si]
    mov [di], ax
    mov ax, [si + 2]
    mov [di + 2], ax
    mov ax, [si + 4]
    mov [di + 4], ax
    add di, 6
    inc dx
.e1:
    mov al, [ds:bp + 3]             ; the cut, the edge crossing
    xor al, [ds:bp + 7]
    jns .e2
    push bx
    push cx
    push dx
    mov bx, si
    add bx, 6
    call r3_pcut
    pop dx
    pop cx
    pop bx
    add di, 6
    inc dx
.e2:
    add si, 6
    add bp, 4
    loop .e
    pop si                          ; out becomes in, in out
    pop di
    mov [r3_pn], dx
    cmp dx, 3
    jb .x
.kn:
    shl byte [r3_pfo], 1
    inc bl
    cmp bl, 5
    jb .k
    mov cx, [r3_pn]                 ; the clipped corners projected
    mov di, r3_pcC
.pj:
    push cx
    call r3_pproj
    pop cx
    add si, 6
    add di, 4
    loop .pj
.split:
    mov si, r3_pcC                  ; every edge in its pieces, into r3_pvb
    mov di, r3_pvb
    mov cx, [r3_pn]
.sp:
    mov bx, si                      ; BX -> Q, the next corner
    add bx, 4
    cmp cx, 1
    jne .sq
    mov bx, r3_pcC
.sq:
    mov ax, [si]                    ; P itself
    mov [di], ax
    mov ax, [si + 2]
    mov [di + 2], ax
    add di, 4
    push cx
    mov ax, [bx]
    sub ax, [si]                    ; dx16
    mov [r3_q], ax
    mov dx, [bx + 2]
    sub dx, [si + 2]
    mov [r3_q + 2], dx              ; d rows
    cwd
    xor ax, dx
    sub ax, dx
    mov cl, R3_PSPLIT
    shr ax, cl
    inc ax
    mov bp, ax                      ; BP = n
    mov cx, 1                       ; CX = j
.sj:
    cmp cx, bp
    jae .sn
    mov ax, [r3_q]
    imul cx
    idiv bp
    add ax, [si]
    mov [di], ax
    mov ax, [r3_q + 2]
    imul cx
    idiv bp
    add ax, [si + 2]
    mov [di + 2], ax
    add di, 4
    inc cx
    jmp short .sj
.sn:
    pop cx
    add si, 4
    loop .sp
    call r3_pface
    mov ax, di
    sub ax, r3_pvb
    shr ax, 1
    shr ax, 1
    mov cx, ax                      ; the points
    push word [r3_vb]
    mov word [r3_vb], r3_pvb
    mov si, r3_ppx
    call r3_poly
    pop word [r3_vb]
.x:
    ret
r3_ppx:                             ; r3_pvb's offsets, as r3_poly takes them
%assign i 0
%rep R3_PMAXP
    db i * V_SIZE
 %assign i i + 1
%endrep

; r3_pvis - r3_drawobj's face test for the PERSP object (from ..@r3_fvis,
; SI -> the face, DI -> its ink, BH = 0): visible when cn . zt + 4 (cn . v0)
; < 0 (32 bits), v0 its first corner - the eye's line to the face
r3_pvis:
    push cx
    push di
    mov di, [r3_pob]
    xor bx, bx
    xor cx, cx                      ; CX:BX = cn . zt
    mov al, [si + 2]
    call r3_pcn
    imul word [di + O_ZT]
    add bx, ax
    adc cx, dx
    mov al, [si + 3]
    call r3_pcn
    imul word [di + O_ZT + 2]
    add bx, ax
    adc cx, dx
    mov al, [si + 4]
    call r3_pcn
    imul word [di + O_ZT + 4]
    add bx, ax
    adc cx, dx
    mov di, [r3_pcvp]               ; 4 (cn . v0): the model's, made once
    mov ax, [di]                    ; (r3_pcvfill)
    inc di
    inc di
    mov [r3_pcvp], di
    cwd
    add ax, bx
    adc dx, cx
    pop di
    pop cx
    xor bh, bh
    or dx, dx
    js .v
    mov al, 0FFh
    jmp r3_drawob0.fi
.v:
    jmp r3_drawob0.fv

; r3_pcn - AL = a table offset ((k + 15) * 2) -> AX = k
r3_pcn:
    shr al, 1
    sub al, 15
    cbw
    ret

; r3_pord - the hull order for the PERSP object (from ..@r3_ford): bit k =
; (pn . zt < 0) in 32 bits (its split planes pass through its origin:
; rrrender selfcheck 4c), then r3_drawobj's .po
r3_pord:
    mov bx, [r3_pob]
    mov si, [bx + O_PL]
    mov di, [bx + O_LV]
    mov cl, [di + 3]
    xor ch, ch
    xor dx, dx                      ; DL = bits, DH = 1 << k
    inc dh
    jcxz .o
.k:
    push dx
    push cx
    xor di, di
    xor cx, cx                      ; CX:DI = pn . zt
    mov al, [si]
    call r3_pcn
    imul word [bx + O_ZT]
    add di, ax
    adc cx, dx
    mov al, [si + 1]
    call r3_pcn
    imul word [bx + O_ZT + 2]
    add di, ax
    adc cx, dx
    mov al, [si + 2]
    call r3_pcn
    imul word [bx + O_ZT + 4]
    add di, ax
    adc cx, dx
    mov ax, cx
    pop cx
    pop dx
    or ax, ax
    jns .n
    or dl, dh
.n:
    shl dh, 1
    add si, 3
    loop .k
.o:
    jmp r3_drawob0.po

; r3_pdraw - r3_drawobj for the PERSP object (BX -> its record): the face
; test, the hull order and the polygon's call patched to the PERSP rules,
; the object drawn, the three put back
r3_pdraw:
    mov ax, [..@r3_fvis]
    mov [r3_psv], ax
    mov al, [..@r3_fvis + 2]
    mov [r3_psv + 2], al
    mov ax, [..@r3_ford]
    mov [r3_psv + 3], ax
    mov al, [..@r3_ford + 2]
    mov [r3_psv + 5], al
    mov byte [..@r3_fvis], 0E9h
    mov word [..@r3_fvis + 1], r3_pvis - (..@r3_fvis + 3)
    mov byte [..@r3_ford], 0E9h
    mov word [..@r3_ford + 1], r3_pord - (..@r3_ford + 3)
    mov word [..@r3_pcl - 2], r3_ppoly - ..@r3_pcl
    call r3_pcvfill
    mov word [r3_pbox], 7FFFh       ; (no face yet: r3_pface)
    mov word [r3_pbox + 2], 7FFFh
    mov word [r3_pbox + 4], 8000h
    mov word [r3_pbox + 6], 8000h
    push bx
    call r3_drawob0
    pop bx
    call r3_pboxset
    mov ax, [r3_psv]
    mov [..@r3_fvis], ax
    mov al, [r3_psv + 2]
    mov [..@r3_fvis + 2], al
    mov ax, [r3_psv + 3]
    mov [..@r3_ford], ax
    mov al, [r3_psv + 5]
    mov [..@r3_ford + 2], al
    mov word [..@r3_pcl - 2], r3_poly - ..@r3_pcl
    ret

; r3_pcvfill - BX -> the PERSP object's record: r3_pcv = 4 (cn . v0) by face,
; v0 each face's first corner (r3_pvis's constant half, the MODEL's alone),
; made again only when the level or the guest slot's prop differs from the
; last made (r3_pcvk); r3_pcvp at face 0. Keeps BX
r3_pcvfill:
    mov word [r3_pcvp], r3_pcv
    mov ax, [bx + O_LV]
    mov dl, [r3_gid]
    cmp ax, [r3_pcvk]
    jne .f
    cmp dl, [r3_pcvk + 2]
    je .x
.f:
    mov [r3_pcvk], ax
    mov [r3_pcvk + 2], dl
    push bx
    mov di, ax
    mov cl, [di + 1]                ; the faces (r3_drawobj's .f walk)
    xor ch, ch
    mov si, [bx + O_HFP]
    mov si, [si]
    mov di, r3_pcv
.l:
    push cx
    mov al, [si + 8]                ; its first corner's model place
    shr al, 1
    shr al, 1
    mov ah, 3
    mul ah
    mov bx, [r3_pcvk]
    add bx, ax
    xor cx, cx                      ; CX = cn . v0
%assign k 0
%rep 3
    mov al, [bx + R3_LVHDR + k]
    call r3_pcn
    mov dl, al
    mov al, [si + 2 + k]
    call r3_pcn
    imul dl
    add cx, ax
 %assign k k + 1
%endrep
    shl cx, 1
    shl cx, 1
    mov [di], cx
    inc di
    inc di
    mov al, [si + 1]                ; the next face
    xor ah, ah
    add si, ax
    add si, 8
    pop cx
    loop .l
    pop bx
.x:
    ret

; r3_pface - a face of the PERSP object, its corners (r3_pcC) made: its
; px and rows join the object's box (r3_pbox, the faces' - REGULUS-SPEC
; 11.3.3.1); and in 1bpp and 2bpp its CORE - an object with a corner out is
; drawn by the clamping core, but a face whose every corner is R3_NCM
; pixels inside the view's sides cannot leave them (rrrender persp_noclamp,
; mesh_noclamp's rule a face at a time; the selfcheck asserts it), so the
; free core draws it, the same spans some 40 cycles a row fewer, its
; patterns made the face's ink if they are not (r3_drawobj's .face). Keeps
; DI; clobbers AX, BX, CX, DX, SI
r3_pface:
    push di
    push bp
    mov bx, r3_pcC
    mov cx, [r3_pn]
    mov ax, 7FFFh                   ; AX, DX = the least and most V_X16,
    mov dx, 8000h                   ; BP, DI the least and most row
    mov bp, ax
    mov di, dx
.c:
    mov si, [bx]
    cmp si, ax
    jge .c1
    mov ax, si
.c1:
    cmp si, dx
    jle .c2
    mov dx, si
.c2:
    mov si, [bx + 2]
    cmp si, bp
    jge .c3
    mov bp, si
.c3:
    cmp si, di
    jle .c4
    mov di, si
.c4:
    add bx, 4
    loop .c
    mov cl, 4                       ; px = V_X16 SAR 4
    sar ax, cl
    sar dx, cl
    cmp byte [r3_por], 0            ; (an unclipped object's box is its
    je .b4                          ; vertices': r3_xform)
    cmp ax, [r3_pbox]
    jge .b1
    mov [r3_pbox], ax
.b1:
    cmp dx, [r3_pbox + 4]
    jle .b2
    mov [r3_pbox + 4], dx
.b2:
    cmp bp, [r3_pbox + 2]
    jge .b3
    mov [r3_pbox + 2], bp
.b3:
    cmp di, [r3_pbox + 6]
    jle .b4
    mov [r3_pbox + 6], di
.b4:
    pop bp
    pop di
%if R3_P16 == 0
    mov bx, [r3_pob]
    cmp byte [bx + O_NC], 0         ; (the object's core is free already)
    jne .x
    cmp ax, R3_NCM
    jl .cl
    mov bx, [r3_w]
    sub bx, R3_NCM
    cmp dx, bx
    jg .cl
    mov al, 1                       ; free...
    jmp short .cs
.cl:
    xor al, al                      ; ...unless a corner is near a side
.cs:
    cmp al, [r3_core]
    je .x
    mov [r3_core], al
    mov bl, al
    xor bh, bh
    shl bx, 1
    shl bx, 1
    add bx, R3_CVT
    mov [r3_cvtp], bx
    shl al, 1
    mov bl, al                      ; BX = 2 core
    xor bh, bh
    mov si, [r3_fkp]
    mov al, [si - 1]                ; the face's ink (r3_drawobj's .face
    cmp al, [r3_pink + bx]          ; read it there)
    je .x
    mov [r3_pink + bx], al
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add ax, [r3_inks]
    xchg ax, si
    push di
    call [R3_PATV + bx]
    pop di
.x:
%endif
    ret

; r3_pboxset - after the PERSP object's faces (BX -> its record): a CLIPPED
; one's box is its drawn faces' (r3_pbox; rrrender draw_mesh), R3_MARGIN
; pixels wider and clamped as r3_xform's, into O_BOX and its slot - none
; when no face was drawn. An unclipped one keeps its vertices' box
r3_pboxset:
    cmp byte [r3_por], 0
    je .x
    push bx
    mov si, bx
    mov di, r3_cur + 4              ; its slot: 1 + its index in the packet
    cmp si, r3_obj
    je .s
    add di, 4
.s:
    xor ax, ax
    mov [si + O_HB], al
    mov [di], ax                    ; (none, unless...)
    mov [di + 2], ax
    mov ax, [r3_pbox]
    cmp ax, 7FFFh
    je .n
    sub ax, R3_MARGIN
    jge .k1
    xor ax, ax
.k1:
    mov dx, [r3_pbox + 4]
    add dx, R3_MARGIN
    cmp dx, [r3_w]
    jle .k2
    mov dx, [r3_w]
.k2:
    cmp ax, dx
    jge .n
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
    mov ax, [r3_pbox + 2]
    or ax, ax
    jge .k3
    xor ax, ax
.k3:
    mov dx, [r3_pbox + 6]
    cmp dx, [r3_h]
    jle .k4
    mov dx, [r3_h]
.k4:
    cmp ax, dx
    jge .n
    mov [si + O_BOX + 1], al
    mov [si + O_BOX + 3], dl
    mov byte [si + O_HB], 1
    mov ax, [si + O_BOX]
    mov [di], ax
    mov ax, [si + O_BOX + 2]
    mov [di + 2], ax
.n:
    pop bx
.x:
    ret
