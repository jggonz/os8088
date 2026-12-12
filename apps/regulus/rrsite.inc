; =============================================================================
; os8088 - apps/regulus/rrsite.inc - THE SITES (REGULUS-SPEC 22, RR_ABI 114):
; encounter locations and high-value points of interest - a node's own
; GENERATED sites (from the node alone), the run's SITE TABLE (RRRN_SITES:
; their states, and the run-time records), the ENTRY that puts the known ones
; into the system record, the ANCHORS of the hidden ones, the DISCOVERY at an
; anchor and the ARRIVAL at a site. %included by NAV (rrnav.asm, slot M2)
; after rrgalg.inc, whose g_mix and g_rec it uses, and rrgen.inc's stream
; (RG_SEED, rg_rng) and polar.
;
; It EQUALS tools/rrsite.py's node_sites, list_sites, anchor_of, place,
; site_name, site_poi, append and enter, byte for byte (the arrival's record
; is t_regulus_lanemod's, NEW RUN's t_regulus_galmod's; tests/unit/
; t_regulus_site.py runs si_enter itself over every node of a galaxy).
; DS = STATE throughout, ES = this module (its tables).
;
; THE SCRATCH: NAV's derived area NP + 80 .. NP + 159 (rrgen's RG_NAMES and
; RG_STAND, unused outside a generation) and rrgen's RG_SEED, RG_X, RG_Y,
; RG_R; NP_V for nv_sq3. A mid-system change (si_tick) invalidates the
; derived tables after, as the lane's arrival does.
; =============================================================================

SI_W        equ NP + 80         ; 11 db: the kinds' weights
SI_GL       equ NP + 92         ; 3 x (db kind, db faction, dw seed): the node's
SI_GN       equ NP + 104        ; db generated sites
SI_NODE     equ NP + 105        ; db the node
SI_TOT      equ NP + 106        ; db the weights' sum
SI_KIND     equ NP + 107        ; db  } the site being put in:
SI_FAC      equ NP + 108        ; db  }
SI_ID       equ NP + 109        ; db  }
SI_SEED     equ NP + 110        ; dw  }
SI_ANC      equ NP + 112        ; db its anchor
SI_TRY      equ NP + 113        ; db tries left
SI_A        equ NP + 114        ; dw the angle
SI_PX       equ NP + 116        ; dw the place: x, y, z
SI_PY       equ NP + 118
SI_PZ       equ NP + 120        ; db
SI_J        equ NP + 121        ; db a loop's count
SI_NEED     equ NP + 122        ; dw
SI_NM       equ NP + 124        ; 8: the name
SI_PB       equ NP + 132        ; 16: the POI
SI_ST       equ NP + 148        ; db a state
SI_I        equ NP + 149        ; db a loop's index
SI_BELT     equ NP + 150        ; db the first belt (0FFh none)
SI_NC       equ NP + 151        ; db candidates
SI_CAND     equ NP + 152        ; 16 db: the anchor's candidates (to NP + 167)
SI_PRI      equ NP + 168        ; db the node's primary byte (si_gen)
%if SI_PRI + 1 > RG_SEED
 %error "rrsite: the scratch reaches rrgen's stream"
%endif
SI_TANC     equ GW + 416        ; db si_tick's HERE (run_work's free bytes:
SI_TST      equ GW + 417        ; db ...and 1 when it changed something - not
                                ; NP's, whose sky they would overwrite)
SI_SITES    equ RN + RRRN_SITES
SANCH       equ RN_LANE + RRLN_SANCH

; si_gen - DL = a node: its GENERATED sites (rrsite.node_sites) -> SI_GN,
; SI_GL. Clobbers all but DS ES BP
si_gen:
    mov [SI_NODE], dl
    mov byte [SI_GN], 0
    call g_rec                  ; SI -> the node's cache record
    mov al, [si + 2]
    and al, 7                   ; the tier (bits 3, 7 the fuel flags: GALVER 4)
    cmp al, 7
    jbe .t
    mov al, 7
.t:
    mov dl, al                  ; DL = tier
    mov bl, al
    xor bh, bh
    mov bl, [es:si_bandt + bx]
    push bx                     ; the band
    mov al, SI_NKIND            ; THE WEIGHTS: the band's row ...
    mul bl
    mov di, ax
    xor bx, bx
.w:
    mov al, [es:si_w + di + bx]
    mov [SI_W + bx], al
    inc bx
    cmp bl, SI_NKIND
    jb .w
    mov dh, [si + 3]            ; ... + the primary's tilt ...
    mov bl, dh
    and bl, 7
    jz .f0
    cmp bl, 6
    ja .ft
    dec bx
    mov al, SI_NKIND
    mul bl
    mov di, ax
    xor bx, bx
.tl:
    mov al, [es:si_tilt + di + bx]
    add [SI_W + bx], al
    inc bx
    cmp bl, SI_NKIND
    jb .tl
.ft:                            ; ... + FUEL_TILT by the fuel class
    mov al, dh                  ; (tier >> 1) + rg_ffac[primary] + roll - 1
    rol al, 1
    rol al, 1
    and al, 3
    dec al
    mov bl, dh
    and bl, 7
    xor bh, bh
    add al, [es:rg_ffac + bx]
    mov ah, dl
    shr ah, 1
    add al, ah
    jge .c0
    xor al, al
.c0:
    cmp al, 7
    jle .c1
    mov al, 7
.c1:
    mov bl, al
    jmp short .fa
.f0:
    xor bx, bx                  ; (no primary: class 0)
.fa:
    mov al, [es:si_ftilt + bx]
    add [SI_W + SI_FUEL - 1], al
    xor bx, bx                  ; the sum
    xor al, al
.s:
    add al, [SI_W + bx]
    inc bx
    cmp bl, SI_NKIND
    jb .s
    mov [SI_TOT], al
    mov [SI_PRI], dh            ; (primary | sec1 << 3 | roll << 6)
    mov ax, [RN + RRRN_GSEED]   ; THE STREAM: mix(gseed, node) ^ SALT
    mov bl, [SI_NODE]
    xor bh, bh
    call g_mix
    xor ax, SI_SALT
    mov [RG_SEED], ax
    pop bx                      ; BL = the band
    RG_RNG 16                   ; THE COUNT: the first k past range(16)
    shl bl, 1
    shl bl, 1
    xor bh, bh
    mov ah, 0FFh
.n:
    inc ah
    cmp al, [es:si_ncum + bx]
    jb .n1
    inc bx
    jmp short .n
.n1:
    mov [SI_J], ah
    or ah, ah
    jz .x
.site:
    mov byte [SI_TRY], SI_TRIES
    mov byte [SI_KIND], 0
.kt:
    mov cl, [SI_TOT]            ; a kind: range(tot) down the weights
    call rg_rng
    xor bx, bx
.kw:
    cmp al, [SI_W + bx]
    jb .kf
    sub al, [SI_W + bx]
    inc bx
    jmp short .kw
.kf:
    inc bx                      ; BL = the kind; taken already?
    call .taken
    jnc .kok
    dec byte [SI_TRY]
    jnz .kt
    jmp short .sd
.kok:
    mov [SI_KIND], bl
.sd:
    call rg_draw                ; seed = draw << 8 | draw
    mov ch, al
    call rg_draw
    mov cl, al
    mov bl, [SI_KIND]
    or bl, bl
    jz .nx
    mov dh, [SI_PRI]
    mov al, SI_FSCW             ; THE HOLDER: a STASH the SCALLYWAGS', else
    cmp bl, SI_STASH            ; sec1 when it is and seed & 1, else the
    je .hf                      ; primary
    mov al, dh
    and al, 7
    test cl, 1
    jz .hf
    mov ah, dh
    shr ah, 1
    shr ah, 1
    shr ah, 1
    and ah, 7
    jz .hf
    mov al, ah
.hf:
    push ax
    mov al, [SI_GN]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    mov di, ax                  ; DI = 4 x the count
    pop ax                      ; AL = the holder
    mov [SI_GL + di], bl
    mov [SI_GL + di + 1], al
    mov [SI_GL + di + 2], cx
    inc byte [SI_GN]
.nx:
    dec byte [SI_J]
    jnz .site
.x:
    mov dl, [SI_NODE]           ; (GALVER 4, REGULUS-SPEC 27.6) NF_JCACHE: a
    call g_rec                  ; FUEL CACHE is the FIRST site - a drawn one
    test byte [si + 2], RG_NFJCACHE ; moved to the front, else one made with
    jz .xr                      ; two more draws, the last dropped past three
    mov bl, SI_FUEL
    call .taken                 ; (DI = its offset)
    jc .mv
    call rg_draw
    mov ch, al
    call rg_draw
    mov cl, al
    mov dh, [SI_PRI]            ; THE HOLDER: sec1 when it is and seed & 1,
    mov al, dh                  ; else the primary
    and al, 7
    test cl, 1
    jz .h0
    mov ah, dh
    shr ah, 1
    shr ah, 1
    shr ah, 1
    and ah, 7
    jz .h0
    mov al, ah
.h0:
    mov si, SI_GL + 7           ; the two first moved up one
.cp:
    mov ah, [si]
    mov [si + 4], ah
    dec si
    cmp si, SI_GL
    jae .cp
    mov byte [SI_GL], SI_FUEL
    mov [SI_GL + 1], al
    mov [SI_GL + 2], cx
    inc byte [SI_GN]
    cmp byte [SI_GN], SI_GENMAX
    jbe .xr
    mov byte [SI_GN], SI_GENMAX
.xr:
    ret
.mv:
    mov ax, [SI_GL + di]        ; the cache's entry, the ones before it moved
    mov dx, [SI_GL + di + 2]    ; up one
.mv1:
    or di, di
    jz .mv2
    mov cx, [SI_GL + di - 4]
    mov [SI_GL + di], cx
    mov cx, [SI_GL + di - 2]
    mov [SI_GL + di + 2], cx
    sub di, 4
    jmp short .mv1
.mv2:
    mov [SI_GL], ax
    mov [SI_GL + 2], dx
    ret
.taken:                         ; BL = a kind -> CF=1 a site of the node's has it
    mov cl, [SI_GN]
    xor ch, ch
    jcxz .tn
    xor di, di
.tk:
    cmp [SI_GL + di], bl
    je .ty
    add di, 4
    loop .tk
.tn:
    clc
    ret
.ty:
    stc
    ret

; si_dig - (22.14) THE DIGEST (RRRN_SDIG, rrsite.digest): every node's
; generated sites' kinds, site k's in bits 4k..4k+3 - so STN's talk and SCR's
; map list a node's sites without the generator (rrintel.inc's in_sent). At
; NEW RUN and CONTINUE (rg_cent). Clobbers all but DS ES BP
si_dig:
    xor dl, dl
.n:
    xor ax, ax                  ; (past the galaxy: 0, a block reused)
    cmp dl, [RN + RRRN_GAL]
    jae .p
    push dx
    call si_gen
    pop dx
    xor ax, ax
    mov cl, [SI_GN]             ; the last first: AX = AX << 4 | kind
    xor ch, ch
    mov si, cx
    shl si, 1
    shl si, 1
    jcxz .p
.k:
    sub si, 4
    push cx
    mov cl, 4
    shl ax, cl
    pop cx
    or al, [SI_GL + si]
    loop .k
.p:
    mov bl, dl
    xor bh, bh
    shl bx, 1
    mov [RN + RRRN_SDIG + bx], ax
    inc dx
    cmp dl, 32
    jb .n
.x:
    ret

; si_sget - DL = a node, AL = a site's id -> AL = its state. Clobbers BX CX
si_sget:
    test al, SI_RT
    jnz .r
    mov cl, al
    shl cl, 1
    mov bl, dl
    xor bh, bh
    mov al, [SI_SITES + bx]
    shr al, cl
    and al, 3
    ret
.r:
    call si_rta
    mov al, [bx + 1]
    mov cl, 6
    shr al, cl
    ret
; si_rta - AL = a run-time id -> BX -> its record. Clobbers AL
si_rta:
    and al, 7
    mov bl, SI_RTB
    mul bl
    add ax, SI_SITES + SI_GENB
    mov bx, ax
    ret

; si_sput - DL = a node, AL = an id, AH = a state: raised to it (states only
; rise). Clobbers AX BX CX
si_sput:
    push ax
    call si_sget
    pop cx                      ; CL = the id, CH = the state
    cmp al, ch
    jae .x
    mov al, cl
    test al, SI_RT
    jnz .r
    shl cl, 1                   ; the node's byte: the id's two bits
    mov al, 3
    shl al, cl
    not al
    mov bl, dl
    xor bh, bh
    and [SI_SITES + bx], al
    mov al, ch
    shl al, cl
    or [SI_SITES + bx], al
.x:
    ret
.r:
    call si_rta
    mov al, ch
    mov cl, 6
    shl al, cl
    and byte [bx + 1], 3Fh
    or [bx + 1], al
    ret

; si_enter - DL = the node RRST_SYS is: THE ENTRY (22.9, rrsite.enter) -
; its LOUD sites HIDDEN -> KNOWN, every KNOWN or VISITED site appended in id
; order (generated, then run-time), the hidden generated ones' ANCHORS in
; RRLN_SANCH. Clobbers all but DS ES BP
si_enter:
    mov ax, 0FFFFh              ; the anchors: none
    mov [SANCH], ax
    mov [SANCH + 2], ax
    mov [SANCH + 4], ax
    call si_gen
    xor bx, bx
.g:
    cmp bl, [SI_GN]
    jae .rt
    mov [SI_I], bl
    shl bx, 1
    shl bx, 1
    mov al, [SI_GL + bx]
    mov [SI_KIND], al
    mov al, [SI_GL + bx + 1]
    mov [SI_FAC], al
    mov ax, [SI_GL + bx + 2]
    mov [SI_SEED], ax
    mov al, [SI_I]
    mov [SI_ID], al
    call .one
    jnc .gn
    mov al, [SI_KIND]           ; HIDDEN, generated: its anchor kept
    call si_anchor
    mov bl, [SI_I]
    xor bh, bh
    shl bx, 1
    mov ah, al
    mov al, [SI_I]
    mov [SANCH + bx], ax
.gn:
    mov bl, [SI_I]
    xor bh, bh
    inc bx
    jmp short .g
.rt:
    mov byte [SI_I], 0
.r:
    mov al, [SI_I]
    call si_rta
    mov al, [bx + 1]
    cmp al, SI_MSN | SI_SPENT << 6  ; (24.4.5) a MISSION SITE released while
    jne .r1                     ; HERE held it (ms_sfree): FREED now
    xor al, al
    mov [bx + 1], al
.r1:
    and al, 15
    jz .rn
    mov ah, [bx]
    cmp ah, [SI_NODE]
    jne .rn
    mov [SI_KIND], al
    mov al, [bx + 2]
    mov [SI_FAC], al
    mov ax, [bx + 4]
    mov [SI_SEED], ax
    mov al, [SI_I]
    or al, SI_RT
    mov [SI_ID], al
    call .one
.rn:
    inc byte [SI_I]
    cmp byte [SI_I], SI_RTN
    jb .r
    ret
.one:                           ; the site SI_*: LOUD and HIDDEN -> KNOWN;
    mov dl, [SI_NODE]           ; KNOWN or VISITED appended -> CF=1 HIDDEN
    mov al, [SI_ID]
    call si_sget
    or al, al
    jnz .k
    mov bl, [SI_KIND]
    xor bh, bh
    cmp byte [es:si_kloud + bx - 1], 0
    stc
    je .ox
    mov al, [SI_ID]
    mov ah, SI_KNOWN
    mov dl, [SI_NODE]
    call si_sput
    mov al, SI_KNOWN
.k:
    cmp al, SI_SPENT
    je .oc
    call si_append
.oc:
    clc
.ox:
    ret

; si_anchor - AL = a kind, SI_SEED its seed -> AL = the ANCHOR
; (22.6, rrsite.anchor_of): the seed's pick among the record's PLANETS and
; BELTS (not a site's), a MINE or a RICH ROCK the first belt when there is
; one; none, the sun (0). Clobbers AX BX CX DX SI
si_anchor:
    mov dx, [SI_SEED]
    mov [SI_KIND], al
    xor bx, bx
    mov byte [SI_NC], 0
    mov byte [SI_BELT], 0FFh
.l:
    cmp bl, [SY + 3]
    jae .e
    call nv_poi
    mov al, [si + 5]
    cmp al, NVK_NEBULA
    jbe .b
    test byte [si + 9], 15
    jnz .n
.b:
    cmp al, NVK_PLANET
    je .c
    cmp al, NVK_BELT
    jne .n
    cmp byte [SI_BELT], 0FFh
    jne .c
    mov [SI_BELT], bl
.c:
    mov al, [SI_NC]
    xor ah, ah
    mov si, ax
    mov [SI_CAND + si], bl
    inc byte [SI_NC]
.n:
    inc bx
    jmp short .l
.e:
    mov al, [SI_BELT]
    cmp al, 0FFh
    je .p
    cmp byte [SI_KIND], SI_MINE
    je .x
    cmp byte [SI_KIND], SI_RICH
    je .x
.p:
    xor al, al
    mov cl, [SI_NC]
    or cl, cl
    jz .x
    mov ax, dx                  ; ((seed >> 4) & 0FFh) mod the count
    mov cl, 4
    shr ax, cl
    xor ah, ah
    div byte [SI_NC]
    mov bl, ah
    xor bh, bh
    mov al, [SI_CAND + bx]
.x:
    ret

; si_append - the site SI_KIND, SI_ID, SI_FAC, SI_SEED into RRST_SYS (22.3,
; rrsite.append): no room (16 POIs) or no place (22.6), nothing. Clobbers
; all but DS ES BP
si_append:
    cmp byte [SY + 3], 16
    jb .r
    ret
.r:
    mov al, [SI_KIND]
    call si_anchor
    mov [SI_ANC], al
    call si_place
    jnc .ok
    ret
.ok:
    mov bl, [SI_KIND]           ; THE NAME: the kind's, '2' when taken -
    xor bh, bh                  ; (24.4.5) a MISSION SITE's by its model
    cmp bl, SI_MSN              ; (the seed's low byte: si_mmdl's j, the
    jne .nk                     ; row SI_MSN + j; none, SI_MSN + SI_MMN
    mov al, [SI_SEED]           ; DERELICT - rrsite.msn_name)
    xor bx, bx
.mm:
    cmp al, [es:si_mmdl + bx]
    je .mf
    inc bx
    cmp bl, SI_MMN
    jb .mm
.mf:
    add bl, SI_MSN
.nk:
    dec bx
    shl bx, 1
    shl bx, 1
    shl bx, 1
    xor si, si
.nm:
    mov al, [es:si_knames + bx + si]
    mov [SI_NM + si], al
    inc si
    cmp si, 8
    jb .nm
    xor bx, bx
.tk:
    cmp bl, [SY + 3]
    jae .nd
    push bx
    mov al, bl
    call nv_snad                ; SI -> its name
    pop bx
    xor di, di
.tc:
    lodsb
    cmp al, [SI_NM + di]
    jne .tn
    inc di
    cmp di, 8
    jb .tc
    xor di, di                  ; TAKEN: '2' after it, or for its 8th
.tl:
    cmp byte [SI_NM + di], 0
    je .t2
    inc di
    cmp di, 7
    jb .tl
.t2:
    mov byte [SI_NM + di], '2'
    jmp short .nd
.tn:
    inc bx
    jmp short .tk
.nd:
    mov bl, [SI_KIND]           ; THE POI (rrsite.site_poi)
    xor bh, bh
    mov ax, [SI_PX]
    mov [SI_PB], ax
    mov ax, [SI_PY]
    mov [SI_PB + 2], ax
    mov al, [SI_PZ]
    mov [SI_PB + 4], al
    mov al, [es:si_kpoi + bx - 1]
    mov [SI_PB + 5], al
    mov al, [es:si_kmdl + bx - 1]
    cmp bl, SI_MSN              ; (24.4.5) a MISSION SITE: the seed's low
    jne .md                     ; byte, the step's MS_MODEL
    mov al, [SI_SEED]
.md:
    mov [SI_PB + 8], al
    mov [SI_PB + 9], bl
    mov al, [SI_FAC]
    mov [SI_PB + 10], al
    mov al, [SI_ID]
    mov [SI_PB + 11], al
    mov al, [es:si_kia + bx - 1]
    mov [SI_PB + 12], al
    mov byte [SI_PB + 13], 0FFh
    mov al, [SY + 3]
    mov [SI_PB + 14], al
    xor ax, ax
    mov [SI_PB + 6], ax
    mov [SI_PB + 15], al
    cmp bl, SI_DERELICT
    jne .rk
    mov al, [SI_SEED + 1]       ; v = (0, 1, 2, 0)[(seed >> 12) & 3]
    mov cl, 4
    shr al, cl
    and al, 3
    cmp al, 3
    jne .dv
    xor al, al
.dv:
    add [SI_PB + 8], al
    mov cl, NV_FORM_VSH
    shl al, cl
    or al, SI_FDER
    mov [SI_PB + 15], al
    mov word [SI_PB + 6], SI_DERR
    jmp short .mv
.rk:
    cmp bl, SI_RICH
    jne .mv
    mov byte [SI_PB + 15], SI_FROCK
    mov word [SI_PB + 6], SI_ROCKR
.mv:                            ; THE MOVE: the zones, tables and names up 16
    mov al, [SY + 3]
    mov ah, 24
    mul ah
    mov dx, ax
    mov al, [SY + 4]
    mov ah, 8
    mul ah
    add dx, ax
    mov al, [SY + 5]
    mov ah, 16
    mul ah
    add dx, ax
    add dx, SY + 16             ; DX -> the record's end
    mov al, [SY + 3]
    mov ah, 16
    mul ah
    add ax, SYP                 ; AX -> where the POI goes
    mov cx, dx
    sub cx, ax                  ; CX bytes from it to the end
    push ax
    push dx
    push es
    push ds
    pop es
    mov si, dx
    dec si
    lea di, [si + 16]
    std
    rep movsb
    cld
    pop es
    pop dx
    pop di
    mov si, SI_PB               ; the POI ...
    mov cx, 16
    call .cp
    mov di, dx                  ; ... and its name, at the new end
    add di, 16
    mov si, SI_NM
    mov cx, 8
    call .cp
    inc byte [SY + 3]
    ret
.cp:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .cp
    ret

; si_place - the PLACE (22.6, rrsite.place): SI_ANC's POI + polar(SITE_OFF +
; (seed >> 8 & 511), seed & 1023), z the anchor's, clear of every local POI by
; SEP_LOCAL and of every body's stand by SEP_LB (a nebula ignored), else
; turned SITE_TURN, SITE_TRIES times -> CF=0 SI_PX, SI_PY, SI_PZ; CF=1 none.
; Clobbers all but DS ES BP
si_place:
    mov byte [SI_TRY], SI_PTRIES
    mov ax, [SI_SEED]
    and ax, 1023
    mov [SI_A], ax
.t:
    mov al, [SI_SEED + 1]       ; (seed >> 8) & 511: a word's high byte
    xor ah, ah
    add ax, SI_OFF
    mov bx, [SI_A]
    call rg_polar
    mov bl, [SI_ANC]
    xor bh, bh
    call nv_poi
    mov al, [si + 4]
    mov [SI_PZ], al
    mov ax, [si]
    add ax, [RG_X]
    call .clamp
    mov [SI_PX], ax
    mov ax, [si + 2]
    add ax, [RG_Y]
    call .clamp
    mov [SI_PY], ax
    xor bx, bx
.p:
    cmp bl, [SY + 3]
    jb .p1
    clc
    ret
.p1:
    call nv_poi
    mov al, [si + 5]
    cmp al, NVK_NEBULA
    je .pn
    mov cx, RG_SEP_LOCAL
    cmp al, NVK_PLANET
    ja .nd
    xor ax, ax                  ; a body: its stand + SEP_LB
    mov cx, NV_T_SUN_NEAR
    cmp byte [si + 5], NVK_SUN
    je .st
    mov cx, NV_T_PLANET_NEAR
.st:
    mov ax, [si + 6]
    mov dx, 4096
    mul dx
    div cx
    inc ax
    add ax, RG_SEP_LB
    mov cx, ax
.nd:
    mov [SI_NEED], cx
    mov ax, [SI_PX]             ; |ex|, |ey| under need: the sphere
    sub ax, [si]
    mov [NP_V], ax
    jns .a1
    neg ax
.a1:
    cmp ax, cx
    jae .pn
    mov ax, [SI_PY]
    sub ax, [si + 2]
    mov [NP_V + 2], ax
    jns .a2
    neg ax
.a2:
    cmp ax, cx
    jae .pn
    mov al, [SI_PZ]
    cbw
    mov dx, ax
    mov al, [si + 4]
    cbw
    sub dx, ax
    mov cl, NV_ZSH
    shl dx, cl
    mov [NP_V + 4], dx
    push bx
    mov si, NP_V
    call nv_sq3                 ; DX:AX = the square
    mov bx, ax
    mov cx, dx
    mov ax, [SI_NEED]
    mul ax
    cmp cx, dx
    jb .no
    ja .ok
    cmp bx, ax
    jb .no
.ok:
    pop bx
.pn:
    inc bx
    jmp .p
.no:
    pop bx
    add word [SI_A], SI_TURN    ; turned, and again
    and word [SI_A], 1023
    dec byte [SI_TRY]
    jnz .t
    stc
    ret
.clamp:
    cmp ax, 16000
    jle .c1
    mov ax, 16000
.c1:
    cmp ax, -16000
    jge .c2
    mov ax, -16000
.c2:
    ret

; si_tick - at a run's tick start (after nv_lpre): HERE changed since the
; last - a jump's ARRIVAL - (22.9) every HIDDEN site anchored there found:
; KNOWN, appended; (22.10) a SITE arrived at VISITED, and a FIGHT's
; hostiles spawned (the ladder's, the site's holder; the site SPENT). Any
; of it: the segment's recording LOST (the run block is not in it) and the
; derived tables another record's. Clobbers all but BP
si_tick:
    cmp word [RN + RRRN_MAGIC], 'RN'
    jne .x
    test byte [RN + RRRN_FLAGS], 1  ; (RUNF_ALIVE)
    jz .x
    test byte [FS_flags], FSF_PROV  ; (RR_ABI 116, 22.15.4) THE CIVIL FACT: a
    jz .np                          ; civil ship provoked - its faction's bit
    and byte [FS_flags], ~FSF_PROV & 0FFh ; in RRRN_CIVF (1..8; 0 or past:
    mov cl, [FS_edisp]              ; nothing), the segment's recording LOST
    and cl, 15
    jz .pl
    cmp cl, 8
    ja .pl
    dec cx
    mov al, 1
    shl al, cl
    or [RN + RRRN_CIVF], al
.pl:
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST
.np:
    test word [FS_events], FEV_E_DEAD   ; (22.15.8, the owner, 2026-12-11)
    jz .nk                          ; A CIVIL SHIP KILLED, the tick it died
    mov al, [FS_edisp]              ; (once): its faction (1..6) has its
    test al, FSPAWN_CIVIL           ; CIVF bit (a one-blow kill was never
    jz .nk                          ; provoked), the recording LOST, and
    and ax, 15                      ; its STANDING less SI_CIVKREP, never
    dec ax                          ; under SI_CIVKFLR (REP_MIN: enough
    cmp al, 6                       ; kills BAR its stations; at or under
    jae .nk                         ; it, unchanged) - said on
    xchg bx, ax                     ; NAV's line (RRSL_LOSS). rrsite
    mov cl, bl                      ; civil_kill
    mov al, 1
    shl al, cl
    or [RN + RRRN_CIVF], al
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST
    mov al, [RN + RRRN_STAND + bx]
    cmp al, SI_CIVKFLR
    jle .nk
    sub al, SI_CIVKREP
    cmp al, SI_CIVKFLR
    jge .ks
    mov al, SI_CIVKFLR
.ks:
    mov [RN + RRRN_STAND + bx], al
    push ds
    push es
    push es
    pop ds
    mov es, [rr_ctx + RRC_SCENE]
    mov si, si_s_civk
    mov di, RRSL + RRSL_LOSS
    mov cx, SI_S_CIVKN
    cld
    rep movsb
    pop es
    pop ds
.nk:
    call .show
    mov bl, [RN + RRRN_NODE]        ; (17.12.1.4, RR_ABI 130) WHERE YOU HAVE
    xor bh, bh                      ; BEEN: HERE's bit in the run's node's
    shl bx, 1                       ; word (0FFh, open space: none). Kept a
    mov cl, [NV + NVB_HERE]         ; run, nothing cleared. Not the
    mov ax, 1                       ; simulation: nothing in the tick reads
    shl ax, cl                      ; it (RR_SIMVER stays). (0FFh: a shift of
    or [RN + RRRN_VMAP + bx], ax    ; 255, or 31 on a 286 and up - the bit
                                    ; shifted out on every CPU, nothing set)
    mov al, cl
    cmp al, [RN_LANE + RRLN_SHERE]
    jne .h
.x:
    ret
.h:
    mov [RN_LANE + RRLN_SHERE], al
    cmp al, 0FFh
    je .x
    jmp short .disc
; (22.8, 22.14) SITES SHOWN out of the tick (the link's RRSL_SITE): every
; site of HERE's node KNOWN or VISITED and not in the record yet, appended -
; the ids 0..2 and the run-time 80h..87h tried in turn (si_find refuses one
; there is not)
.show:
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    mov al, [es:RRSL + RRSL_SITE]
    mov word [es:RRSL + RRSL_SITE], 0
    pop es
    cmp al, RRSIQ_SHOW
    jne .sx
    mov byte [SI_TST], 0
    xor ah, ah
.sl:
    push ax
    call .sh1
    pop ax
    inc ah
    cmp ah, SI_GENMAX
    jne .s2
    mov ah, SI_RT
.s2:
    cmp ah, SI_RT + SI_RTN
    jb .sl
    jmp .e
.sh1:                           ; AH = an id
    mov [SI_ID], ah
    xor bx, bx
.sp:                            ; (in the record already: nothing - a
    cmp bl, [SY + 3]            ; SPENT POI is no answer, its record may be
    jae .sa                     ; a released mission site's made again, 24.4.5)
    call nv_poi
    cmp byte [si + 5], NVK_NEBULA
    jbe .sn
    test byte [si + 9], 15
    jz .sn
    test byte [si + 9], SIF_SPENT
    jnz .sn
    cmp [si + 11], ah
    je .sx
.sn:
    inc bx
    jmp short .sp
.sa:
    mov dl, [RN + RRRN_NODE]
    mov al, [SI_ID]
    call si_sget
    dec al                      ; (KNOWN or VISITED: 1, 2)
    cmp al, 1
    ja .sx
    mov al, [SI_ID]
    call si_find
    jc .sx
    call si_append
    mov byte [SI_TST], 1
.sx:
    ret
.disc:
    mov [SI_TANC], al
    mov byte [SI_TST], 0         ; (1: something changed)
    xor bx, bx                  ; THE DISCOVERY: the anchors there
.f:
    mov ax, [SANCH + bx]
    cmp al, 0FFh
    je .fn
    cmp ah, [SI_TANC]
    jne .fn
    mov byte [SANCH + bx], 0FFh
    push bx
    mov [SI_ID], al
    mov dl, [RN + RRRN_NODE]
    call si_sget
    or al, al
    jnz .fp
    mov al, [SI_ID]
    mov ah, SI_KNOWN
    mov dl, [RN + RRRN_NODE]
    call si_sput
    mov al, [SI_ID]
    call si_find
    call si_append
    mov byte [SI_TST], 1
.fp:
    pop bx
.fn:
    inc bx
    inc bx
    cmp bx, 6
    jb .f
    mov bl, [SI_TANC]            ; THE ARRIVAL at a site
    xor bh, bh
    call nv_poi
    mov al, [si + 5]
    cmp al, NVK_NEBULA
    jbe .e
    mov al, [si + 9]
    test al, 15
    jz .e
    test al, SIF_SPENT
    jnz .e
    mov byte [SI_TST], 1
    and al, 15
    mov [SI_KIND], al
    mov al, [si + 10]
    mov [SI_FAC], al
    mov al, [si + 11]
    mov [SI_ID], al
    mov ah, SI_VISITED
    mov dl, [RN + RRRN_NODE]
    call si_sput
    mov al, [SI_KIND]
    cmp al, SI_FIGHT
    je .fi
    cmp al, SI_CIVIL + 1        ; (RR_ABI 116, 22.15.5) TRAFFIC and CONTACT:
    ja .e                       ; a CIVIL ship
    call si_civil
    jmp short .e
.fi:
    call si_fight
    mov al, [SI_ID]
    mov ah, SI_SPENT
    mov dl, [RN + RRRN_NODE]
    call si_sput
    mov bl, [SI_TANC]
    xor bh, bh
    call nv_poi
    or byte [si + 9], SIF_SPENT
.e:
    cmp byte [SI_TST], 0
    je .x
.ch:
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST
    xor ax, ax                  ; the derived tables: none valid (the lane's
    mov [NP_TAG], ax            ; arrival's)
    mov [NP_BTAG], ax
    push es
    push ds
    pop es
    mov di, NP_HAS
    mov cx, 8
    cld
    rep stosw
    pop es
    mov bl, [NV + NVB_DEST]     ; ...and the pin's sky for the drop-out's
    cmp bl, [SY + 3]            ; frames (the scratch was NP_TRUE's)
    jae .x2
    xor bh, bh
    call nv_sky
.x2:
    ret

; si_keep / si_back - (22.9, with 21.15.5's in_resolve) HERE's record made
; again from the node mid-visit: si_keep notes the record's site POIs in
; order (their ids, and SPENT as bit 6 - an id's bits 0-2 and 7 are its
; own), si_back appends them again in that order (the same places: the
; placement is the record's and the seed's) with their SPENT marks. NAV's
; si_kp (ES). Clobbers all but DS ES BP
si_keep:
    mov byte [es:si_kp], 0
    xor bx, bx
.l:
    cmp bl, [SY + 3]
    jae .x
    call nv_poi
    cmp byte [si + 5], NVK_NEBULA
    jbe .n
    mov al, [si + 9]
    test al, 15
    jz .n
    mov ah, [si + 11]
    test al, SIF_SPENT
    jz .s
    or ah, 40h
.s:
    mov al, [es:si_kp]
    cmp al, 15
    jae .x
    push bx
    mov bl, al
    xor bh, bh
    mov [es:si_kp + 1 + bx], ah
    pop bx
    inc byte [es:si_kp]
.n:
    inc bx
    jmp short .l
.x:
    ret

si_back:
    xor bx, bx
.l:
    cmp bl, [es:si_kp]
    jae .x
    push bx
    xor bh, bh
    mov al, [es:si_kp + 1 + bx]
    push ax
    and al, ~40h & 0FFh
    call si_find
    jc .p
    mov al, [SY + 3]
    push ax
    call si_append
    pop ax
    cmp al, [SY + 3]
    je .p
    pop ax
    push ax
    test al, 40h
    jz .p
    mov bl, [SY + 3]
    dec bx
    xor bh, bh
    call nv_poi
    or byte [si + 9], SIF_SPENT
.p:
    pop ax
    pop bx
    inc bx
    jmp short .l
.x:
    ret

; si_fight - (22.10) a FIGHT site's hostiles: THE SPAWN RECORD as an
; interception's (19.9.4) - the site's holder (0: the system's), the node's
; danger tier, the LADDER's hull for slot 1, a fighter's profile, ENEMY_HU
; dead ahead, the holder's pilot. Clobbers AX BX CX DX SI
si_fight:
    mov byte [NV + NVB_SPAWN], 1
    mov al, [SI_FAC]
    or al, al
    jnz .f
    mov al, [SY + 14]
.f:
    and al, 15
    mov [NV + NVB_SPAWN + 3], al
    mov ch, [SY + 13]
    cmp ch, FTIER_MAX
    jbe .t
    mov ch, FTIER_MAX
.t:
    mov bl, al                  ; the ladder: ((faction - 1) x 3 + band) x 6
    dec bl                      ; + slot x 2 + the pick (seed bit 6)
    mov al, 1
    cmp bl, NV_LADNFAC
    jae .lq
    xor bh, bh
    cmp ch, NV_LADB1
    jb .lb
    inc bh
    cmp ch, NV_LADB2
    jb .lb
    inc bh
.lb:
    mov dl, bl
    shl bl, 1
    add bl, dl
    add bl, bh
    shl bl, 1
    mov dl, bl
    shl bl, 1
    add bl, dl
    add bl, 2
    test byte [FS_seed], 40h    ; (the sim's seed, as the interception's)
    jz .l0
    inc bx
.l0:
    xor bh, bh
    mov al, [es:nv_ladder + bx]
.lq:
    mov [NV + NVB_SPAWN + 1], al
    mov byte [NV + NVB_SPAWN + 2], 0
    mov al, ch
    mov cl, FSPAWN_TSH
    shl al, cl
    or [NV + NVB_SPAWN + 3], al
    xor ax, ax
    mov [NV + NVB_SPAWN + 4], ax
    mov [NV + NVB_SPAWN + 6], ax
    mov word [NV + NVB_SPAWN + 8], NV_ENEMY_HU
    mov byte [NP_EVT], 1        ; (the frame says INTERCEPTED)
si_pilot:                       ; (and si_civil's) the record's pilot: its
    mov bl, [NV + NVB_SPAWN + 3] ; faction's, the seed's bit 5
    and bl, (1 << FSPAWN_TSH) - 1
    cmp bl, NV_NFAC
    jb .pf
    xor bl, bl
.pf:
    xor bh, bh
    shl bx, 1
    test byte [FS_seed], 20h
    jz .pk
    inc bx
.pk:
    push es
    mov es, [NP_OWN]            ; (the table: ours, as the interception's)
    mov al, [es:nv_pilots + bx]
    pop es
    mov [NV + NVB_SPAWN + FSPAWN_PILOT], al
    ret

; si_civil - (RR_ABI 116, REGULUS-SPEC 22.15.5) a TRAFFIC or CONTACT site's
; CIVIL ship: rrnav.civil_spawn - the site's holder (0: the system's), the
; node's danger tier, nv_civil's hull by the holder's row and the sim seed's
; bits 6-7 (its FIGHTS BACK bit the profile's SPAWN_FIGHTS, profile 0; else
; profile 2), CIV_X abeam and CIV_Z ahead, the holder's pilot. No
; INTERCEPTED. Clobbers AX BX CX DX SI
si_civil:
    mov byte [NV + NVB_SPAWN], 1
    mov al, [SI_FAC]
    or al, al
    jnz .f
    mov al, [SY + 14]
.f:
    and al, 15
    mov ch, [SY + 13]
    cmp ch, FTIER_MAX
    jbe .t
    mov ch, FTIER_MAX
.t:
    mov cl, FSPAWN_TSH
    shl ch, cl
    or ch, al
    mov [NV + NVB_SPAWN + 3], ch
    dec ax                      ; the row: faction - 1 (0, or past the
    cmp al, NV_CIVNFAC          ; table: the first's)
    jb .r
    xor al, al
.r:
    shl al, 1
    shl al, 1
    mov bl, [FS_seed]
    mov cl, 6
    shr bl, cl
    add bl, al
    xor bh, bh
    mov al, [es:nv_civil + bx]
    mov ah, FSPAWN_CIVIL | 2
    test al, NV_CIVFIGHTS
    jz .p
    and al, ~NV_CIVFIGHTS & 0FFh
    mov ah, FSPAWN_CIVIL | FSPAWN_FIGHTS
.p:
    mov [NV + NVB_SPAWN + 1], ax
    mov word [NV + NVB_SPAWN + 4], NV_CIV_X
    mov word [NV + NVB_SPAWN + 6], 0
    mov word [NV + NVB_SPAWN + 8], NV_CIV_Z
    jmp si_pilot

; si_find - AL = a site's id of HERE's node (RRRN_NODE) -> CF=0 SI_ID,
; SI_KIND, SI_FAC, SI_SEED its; CF=1 no such site. Clobbers all but DS ES BP
si_find:
    mov [SI_ID], al
    test al, SI_RT
    jnz .r
    mov dl, [RN + RRRN_NODE]
    call si_gen
    mov bl, [SI_ID]
    cmp bl, [SI_GN]
    jae .no
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov al, [SI_GL + bx]
    mov [SI_KIND], al
    mov al, [SI_GL + bx + 1]
    mov [SI_FAC], al
    mov ax, [SI_GL + bx + 2]
    mov [SI_SEED], ax
    clc
    ret
.r:
    call si_rta
    mov al, [bx + 1]
    and al, 15
    jz .no
    mov ah, [bx]
    cmp ah, [RN + RRRN_NODE]
    jne .no
    mov [SI_KIND], al
    mov al, [bx + 2]
    mov [SI_FAC], al
    mov ax, [bx + 4]
    mov [SI_SEED], ax
    clc
    ret
.no:
    stc
    ret
