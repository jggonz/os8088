; =============================================================================
; os8088 - apps/regulus/rrgalg.inc - THE GALAXY GENERATOR and NEW RUN
; (REGULUS-SPEC 18.17, Wave G4). %included by NAV (rrnav.asm, slot M2) after
; rrgen.inc, whose stream, names and system generator it uses.
;
; It EQUALS tools/rrgal.py's galaxy / _galaxy_attempt / _galaxy_check /
; node_context and new_run, byte for byte (tests/unit/t_regulus_genmod.py
; runs this code under unicorn against `rrgal.new_run` and `node_context`):
; one LCG draw a decision in rrgal's order, the reference's integer
; arithmetic in exact narrower forms (18.17).
;
; Pure computation, as rrgen is (18.14): DS = STATE throughout (the RUN
; block and its scratch, RRST_SYS, rrgen's work area), ES = this module (its
; tables). The galaxy's own stream is rrgen's RG_SEED while an attempt runs;
; each node's name has a stream of its own, made after the attempt is kept.
; =============================================================================

RN          equ RRST_RUN
GN          equ RN + RRRN_NODES ; the node records, 8 bytes each
GNM         equ RN + RRRN_NAMES ; the names, 8 bytes each
GW          equ RN + RRRN_WORK  ; the work area (512 bytes)
G_BEST      equ GW              ; 32 dd: Prim's nearest squared length
G_VIA       equ GW + 128        ; 32 db: ...and from which node (0FFh none)
G_IN        equ GW + 160        ; 32 db: 1 in the tree
G_DEG       equ GW + 192        ; 32 db: lanes a node has
G_KEEP      equ GW + 224        ; 32 db: a cell kept; then a node's hops
G_Q         equ GW + 256        ; 32 db: the hop count's queue
G_LN        equ GW + 288        ; 64 x 2 db: the lanes, in rrgal's order
                                ; (GW + 416: 16 bytes free since GALVER 2)
G_N         equ GW + 432        ; db nodes        } run_gal's four bytes,
G_HOME      equ GW + 433        ; db home         } in this order
G_REG       equ GW + 434        ; db REGULUS      }
G_TRY       equ GW + 435        ; db attempts     }
G_HR        equ GW + 436        ; db home's row
G_RR        equ GW + 437        ; db REGULUS's row
G_NL        equ GW + 438        ; db lanes
G_NC        equ GW + 439        ; db candidates in the band
G_LO        equ GW + 440        ; dw the band's least squared length
G_HI        equ GW + 442        ; dw ...and its greatest
G_I         equ GW + 444        ; db loop indices
G_J         equ GW + 445
G_K         equ GW + 446
G_M         equ GW + 447
G_T0        equ GW + 448        ; dd scratch
G_LL        equ GW + 452        ; dw a segment's squared length
G_LIM       equ GW + 454        ; dw 6 ll
G_S         equ GW + 456        ; dd a sum of squares
G_P         equ GW + 460        ; 4 x (dw x, dw y): the points of a test
G_EX        equ GW + 476        ; dw |Ex|
G_AX        equ GW + 478        ; dw b - a, x and y
G_AY        equ GW + 480
G_OTH       equ GW + 482        ; 6 db: the node roll's other factions (GALVER 3)
%if G_AY + 2 > GW + 512
 %error "rrgalg: the work area passes run_work"
%endif
G_CAND      equ RN + RRRN_STAGE ; G_NCMAX x (dw d^2, dw i << 8 | j)
G_NCMAX     equ 128

; rg_newrun - AX = a galaxy seed: NEW RUN (18.17) - the RUN block to
; RRRN_LANE as rrgal.new_run writes it, and the home node's system in
; RRST_SYS. Clobbers everything but DS, ES, BP
rg_newrun:
    push ax
    xor ax, ax
    mov di, RN
    mov cx, RRRN_LANE / 2
    call g_fill
    pop ax
    mov [RN + RRRN_GSEED], ax
    call rg_galaxy
    mov word [RN + RRRN_MAGIC], 'RN'
    mov word [RN + RRRN_VER], RG_GALVER | (RG_GENVER << 8)
    mov ax, [G_N]               ; run_gal: nodes, home, REGULUS, attempts
    mov [RN + RRRN_GAL], ax
    mov ax, [G_REG]
    mov [RN + RRRN_GAL + 2], ax
    mov ax, [RN + RRRN_GSEED]   ; (23.18.7) THE GUARANTEED MEETING's D:
    mov bx, RG_PGSALT           ; 1 + (hi(mix(gseed, PG_SALT)) x (the home's
    call g_mix                  ; lanes from REGULUS - PG_IN)) >> 8 (rrgal.
    mov al, ah                  ; pg_roll; G_KEEP g_lcost's hops to REGULUS,
    mov bl, [G_HOME]            ; and G_MINHOPS > PG_IN: the span >= 1)
    xor bh, bh
    mov ah, [G_KEEP + bx]
    sub ah, RG_PGIN
    mul ah
    inc ah
    mov [RN + RRRN_PGUAR], ah
    mov cl, [G_HOME]
    mov [RN + RRRN_NODE], cl
    mov byte [RN + RRRN_FROM], 0FFh
    mov byte [RN + RRRN_FLAGS], RRRNF_ALIVE | RRRNF_SAVE | RRRNF_FRESH
    mov al, [RRST_NMET]         ; (23.18) the pilots KNOWN: SHL's sh_ngo's
    mov [RN + RRRN_PKNOWN], al  ; (rrgal.new_run's `known`)
    mov ax, 1                   ; home visited: 1 << home, 32 bits
    xor dx, dx
    xor ch, ch
    jcxz .v
.vs:
    shl ax, 1
    rcl dx, 1
    loop .vs
.v:
    mov [RN + RRRN_VISITED], ax
    mov [RN + RRRN_VISITED + 2], dx
    mov dl, [G_HOME]
    call rg_node                ; the home system, then its FACTS (21.14)
    mov al, [RN + RRRN_GAL + 1]
    call fa_stamp
    jmp rg_cent

; rg_cent - the node RRRN_NODE's SITES into RRST_SYS (22.9: si_enter) at
; NEW RUN and CONTINUE, the sites' DIGEST first (22.14: si_dig)
rg_cent:
    call si_dig
    mov dl, [RN + RRRN_NODE]
    jmp si_enter

; rg_node - DL = a node of the galaxy in the block: its system (rrgal.
; node_context) into RRST_SYS. Clobbers everything but DS, ES, BP
rg_node:
    mov [G_I], dl
    call g_rec                  ; SI -> its record
    mov byte [RG_NGC], 0
    xor bx, bx
.l:                             ; a gate a lane, at the lane's map bearing
    mov dl, [si + 4 + bx]
    cmp dl, 0FFh
    je .srt
    push bx
    push si
    mov [RG_GJ + bx], dl
    mov al, dl
    mov ah, [G_I]
    call g_pts                  ; G_P = the far node, G_P + 4 = this one
    mov ax, [G_P]               ; dx = far x - x, dy = y - far y
    sub ax, [G_P + 4]
    mov dx, [G_P + 6]
    sub dx, [G_P + 2]
    call rg_atan
    pop si
    pop bx
    push bx
    shl bx, 1
    mov [RG_GB + bx], ax
    pop bx
    inc bx
    inc byte [RG_NGC]
    cmp bl, 4
    jb .l
.srt:                           ; sorted by (bearing, name): an insertion sort
    mov bx, 1
.s1:
    cmp bl, [RG_NGC]
    jae .fan
    mov di, bx
.s2:
    or di, di
    jz .s9
    mov si, di
    shl si, 1
    mov ax, [RG_GB + si - 2]    ; the one before: greater?
    cmp ax, [RG_GB + si]
    jl .s9
    jg .sw
    push di                     ; the same bearing: by the names
    push si
    mov al, [RG_GJ + di - 1]
    call g_nmp
    mov si, ax
    mov al, [RG_GJ + di]
    call g_nmp
    mov di, ax
    mov cx, 8
    push es
    push ds
    pop es
    repe cmpsb
    pop es
    pop si
    pop di
    jbe .s9
.sw:
    mov ax, [RG_GB + si - 2]
    xchg ax, [RG_GB + si]
    mov [RG_GB + si - 2], ax
    mov ax, [RG_GJ + di - 1]    ; (two bytes: the pair swapped)
    xchg al, ah
    mov [RG_GJ + di - 1], ax
    dec di
    jmp short .s2
.s9:
    inc bx
    jmp short .s1
.fan:                           ; GATE_SEP apart, then the first against the
    mov cl, [RG_NGC]            ; last across 0
    xor ch, ch
    mov bx, 2
.f1:
    mov si, bx
    shr si, 1
    cmp si, cx
    jae .f2
    mov ax, [RG_GB + bx - 2]
    add ax, RG_GATE_SEP
    cmp [RG_GB + bx], ax
    jge .f1n
    mov [RG_GB + bx], ax
.f1n:
    inc bx
    inc bx
    jmp short .f1
.f2:
    cmp cl, 1
    jbe .nm
    mov bx, cx
    shl bx, 1
    mov ax, [RG_GB + bx - 2]    ; the last's + 1024 - SEP: the first under it?
    mov dx, ax
    sub ax, 1024 - RG_GATE_SEP
    cmp [RG_GB], ax
    jge .nm
    add dx, RG_GATE_SEP
    and dx, 1023
    mov [RG_GB], dx
.nm:                            ; the names: '>' and the far node's 7
    xor bx, bx
.n1:
    cmp bl, [RG_NGC]
    jae .go
    mov al, [RG_GJ + bx]
    call g_nmp
    mov si, ax
    mov di, bx
    mov cl, 3
    shl di, cl
    add di, RG_GNAMES
    mov byte [di], '>'
    mov cx, 7
    push es
    push ds
    pop es
    inc di
    rep movsb
    pop es
    inc bx
    jmp short .n1
.go:
    mov al, [G_I]
    call g_nmp
    mov [RG_STARP], ax          ; the star: the node's name
    mov bl, [G_I]
    xor bh, bh
    mov ax, [RN + RRRN_GSEED]
    call g_mix                  ; the seed: mix(gseed, node)
    push ax
    mov dl, [G_I]
    call g_rec
    mov dx, [si + 2]            ; DL = tier | the fuel flags (bits 3, 7) |
    mov al, dl                  ; the second << 4, DH = the primary | the
    mov cl, 4                   ; first << 3 | the fuel roll << 6 (GALVER 4)
    shr al, cl
    and al, 7
    mov [RG_S2], al             ; the context's secondaries
    mov al, dh
    shr al, 1
    shr al, 1
    shr al, 1
    and al, 7
    mov [RG_S1], al
    xor al, al                  ; (GALVER 4, 27.5) the record's byte 15: a
    test dl, RG_NFJFUEL         ; FUEL NODE's RG_JSTOCK2 (its first station
    jz .fz                      ; always stocks, its others under it), 0
    mov al, RG_JSTOCK2          ; elsewhere
.fz:
    mov [RG_FODD], al
    and dl, 7                   ; the tier
    and dh, 7
    pop ax
    mov cl, RGX_GAL             ; THE REGULUS NODE (GENVER 9, 18.26.2): its
    mov ch, [G_I]               ; body round the lanes' gates
    cmp ch, [RN + RRRN_GAL + 2]
    jne .ctx
    mov cl, RGX_GAL | RGX_REG
.ctx:
    mov [RG_CTX], cl
    jmp rg_genc

; rg_runok - AX = a galaxy seed -> CF=0 when the block is that seed's run
; just begun and RRST_SYS its home system (18.17's step 4: the TICK after
; INIT makes nothing twice); CF=1 when NEW RUN must make them. Keeps AX
rg_runok:
    cmp word [RN + RRRN_MAGIC], 'RN'
    jne .no
    cmp [RN + RRRN_GSEED], ax
    jne .no
    cmp word [RN + RRRN_VER], RG_GALVER | (RG_GENVER << 8)
    jne .no
    cmp word [RN + RRRN_FLAGS], RRRNF_ALIVE | RRRNF_SAVE | RRRNF_FRESH
    jne .no
    mov dl, [RN + RRRN_GAL + 1]
    cmp [RN + RRRN_NODE], dl
    jne .no
    mov cx, [RN + RRRN_JUMPS]
    or cx, [RN + RRRN_CLOCK]
    or cx, [RN + RRRN_CLOCK + 2]
    jnz .no
    cmp word [SY], 'RS'
    jne .no
    cmp byte [SY + 9], RG_GENVER
    jne .no
    push ax
    mov bl, dl
    xor bh, bh
    call g_mix
    cmp [SY + 10], ax
    pop ax
    jne .no
    push ax
    mov dl, [RN + RRRN_GAL + 1]
    call g_rec
    mov ax, [si + 2]
    and ax, 0707h                       ; tier | sec2<<4, primary | sec1<<3 | roll<<6
    cmp [SY + 13], ax
    pop ax
    jne .no
    clc
    ret
.no:
    stc
    ret

; rg_cont - CONTINUE (18.22, rrgal.continue_run): the block's saved part
; stands (the spine's RRSV_RUN CONT, run_gal 0: the cache unmade). Unmade:
; the cache zeroed past the saved part, the galaxy of run_gseed into it,
; run_gal written, a node past the galaxy's count held to home (the fence's
; other half); then the node's system into RRST_SYS - unless the TICK after
; INIT finds it there. Unmade, too (RR_ABI 104): NEW RUN's two flags cleared
; (never resumed) and the system's pods all OUT (rrship.pods_out - none
; stands yet). Clobbers everything but DS, ES, BP
rg_cont:
    cmp byte [RN + RRRN_GAL], 0
    jne .made
    and byte [RN + RRRN_FLAGS], ~(RRRNF_SAVE | RRRNF_FRESH) & 0FFh
    mov di, RN + RRRN_PODS + 1
    mov cx, RRPOD_N
.po:
    and byte [di], ~RRPODF_IN & 0FFh
    add di, RRPOD_ENT
    loop .po
    xor ax, ax
    mov di, RN + RRRN_NODES
    mov cx, (RRRN_LANE - RRRN_NODES) / 2
    call g_fill
    call rg_galaxy
    mov ax, [G_N]               ; run_gal: nodes, home, REGULUS, attempts
    mov [RN + RRRN_GAL], ax
    mov ax, [G_REG]
    mov [RN + RRRN_GAL + 2], ax
    mov dl, [RN + RRRN_NODE]
    cmp dl, [G_N]
    jb .n
    mov dl, [G_HOME]
    mov [RN + RRRN_NODE], dl
.n:
    call rg_node
    jmp rg_cent
.made:
    mov dl, [RN + RRRN_NODE]
    cmp word [SY], 'RS'
    jne .gen
    cmp byte [SY + 9], RG_GENVER
    jne .gen
    push dx
    mov ax, [RN + RRRN_GSEED]
    mov bl, dl
    xor bh, bh
    call g_mix
    pop dx
    cmp [SY + 10], ax
    jne .gen
    call g_rec
    mov ax, [si + 2]
    and ax, 0707h
    cmp [SY + 13], ax
    jne .gen
    ret
.gen:
    call rg_node
    jmp rg_cent

; --- the helpers --------------------------------------------------------------
; g_fill - DI -> CX words of DS: AX. Clobbers CX DI
g_fill:
    push es
    push ds
    pop es
    rep stosw
    pop es
    ret
; g_rec - DL = a node -> SI -> its record. Clobbers CX
g_rec:
    mov si, dx
    and si, 0FFh
    mov cl, 3
    shl si, cl
    add si, GN
    ret
; g_nmp - AL = a node -> AX -> its name. Clobbers CX
g_nmp:
    xor ah, ah
    mov cl, 3
    shl ax, cl
    add ax, GNM
    ret
; g_mix - AX = a, BX = b -> AX = rrgal.mix(a, b): three LCG steps of a ^ (b
; 40503). Clobbers CX DX
g_mix:
    xchg ax, bx
    mov dx, 40503
    mul dx
    xor ax, bx
    mov cx, 3
.l:
    call sf_lcg
    loop .l
    ret
; g_pts - AL = a node, AH = another: G_P = the first's (x, y), G_P + 4 the
; second's, as words. Clobbers AX CX DX SI
g_pts:
    push ax
    mov dl, al
    call g_rec
    mov ax, [si]
    mov dl, ah
    xor ah, ah
    xor dh, dh
    mov [G_P], ax
    mov [G_P + 2], dx
    pop dx
    mov dl, dh
    call g_rec
    mov ax, [si]
    mov dl, ah
    xor ah, ah
    xor dh, dh
    mov [G_P + 4], ax
    mov [G_P + 6], dx
    ret
; g_d2 - AL = a node, AH = another -> DX:AX = their squared distance on the
; map. Clobbers BX CX SI DI
g_d2:
    mov cl, 3
    mov bl, al
    xor bh, bh
    shl bx, cl
    mov si, bx
    mov bl, ah
    xor bh, bh
    shl bx, cl
    mov cx, [GN + si]           ; CL, CH = the first's x, y
    mov dx, [GN + bx]           ; DL, DH = the other's
    xor ax, ax
    xor bx, bx
    mov al, cl
    mov bl, dl
    sub ax, bx
    mov di, ax                  ; DI = dx
    mov al, ch
    xor ah, ah
    mov bl, dh
    sub ax, bx
    imul ax                     ; dy^2
    xchg ax, di
    mov cx, dx
    imul ax                     ; dx^2
    add ax, di
    adc dx, cx
    ret

; rg_atan - AX = dx, DX = dy -> AX = rrgal.atan2_10: the bearing, 1/1024
; turn (NAV's quarter atan table, nv_atn). Clobbers BX CX DX
rg_atan:
    mov [G_T0], ax
    mov [G_T0 + 2], dx
    or ax, ax
    jns .a1
    neg ax
.a1:
    or dx, dx
    jns .a2
    neg dx
.a2:
    mov bx, ax                  ; BX = |dx|, CX = |dy|
    mov cx, dx
    or ax, dx
    jz .x                       ; (0, 0): 0
    cmp cx, bx
    ja .st
    mov ax, cx                  ; |dy| <= |dx|: atan10((|dy| << 12) / |dx|)
    mov dx, 4096
    mul dx
    div bx
    call nv_atn
    jmp short .sg
.st:
    mov ax, bx                  ; else 256 - atan10((|dx| << 12) / |dy|)
    mov dx, 4096
    mul dx
    div cx
    call nv_atn
    neg ax
    add ax, 256
.sg:
    cmp word [G_T0], 0
    jge .s1
    neg ax
    add ax, 512
.s1:
    cmp word [G_T0 + 2], 0
    jge .s2
    neg ax
.s2:
    and ax, 1023
.x:
    ret

; =============================================================================
; rg_galaxy - RRRN_GSEED's galaxy (rrgal.galaxy) into the block's cache,
; G_N, G_HOME, G_REG and G_TRY. Clobbers everything but DS, ES, BP
; =============================================================================
rg_galaxy:
    mov ax, [RN + RRRN_GSEED]
    xor ax, 5247h               ; 'RG': not a system's stream
    mov [RG_SEED], ax
    mov byte [G_TRY], 0
.att:
    RG_SNDPOLL                  ; (an attempt: the sound keeps time, 14.2)
    inc byte [G_TRY]
    call g_att
    call g_chk
    jc .att
    call g_fin
    call g_lcost                ; (GALVER 5, 27.3.1) every lane's cost
;   (falls into g_frep)

; g_frep - THE REPAIR (GALVER 4, REGULUS-SPEC 27.6; rrgal.fuel_repair): G-F1,
; the home a FUEL NODE; then the FUEL-CHEAPEST path home -> REGULUS (keys
; cost x 32 + lanes, relaxed to a fixed point; each node's predecessor the
; lowest-indexed neighbour on a cheapest way) walked by a WREN's tank from
; empty with only GUARANTEED units (g_give): short by k before a lane, k = 1
; flags the node NF_JFUEL if it is not one, else NF_JFUEL and NF_JCACHE.
; G_BEST's first 64 bytes the keys, G_Q the path. Clobbers all but DS ES BP
g_frep:
    mov dl, [G_HOME]
    call g_rec
    or byte [si + 2], RG_NFJFUEL
    mov di, G_BEST              ; the keys: FFFFh, the home's 0
    mov ax, 0FFFFh
    mov cx, 32
    call g_fill
    mov bl, [G_HOME]
    xor bh, bh
    shl bx, 1
    mov word [G_BEST + bx], 0
.rl:
    mov byte [G_M], 0           ; a pass: no key moved yet
    mov byte [G_I], 0
.ri:
    mov al, [G_I]
    cmp al, [G_N]
    jae .rp
    mov bl, al
    xor bh, bh
    shl bx, 1
    cmp word [G_BEST + bx], 0FFFFh
    je .rn
    mov byte [G_J], 0
.rj:
    call .nb                    ; AL = I, AH = its J-th neighbour
    cmp ah, 0FFh
    je .rjn
    call g_cost                 ; AX = key(I) + cost x 32 + 1, BX -> key(J)
    cmp ax, [G_BEST + bx]
    jae .rjn
    mov [G_BEST + bx], ax
    mov byte [G_M], 1
.rjn:
    inc byte [G_J]
    cmp byte [G_J], 4
    jb .rj
.rn:
    inc byte [G_I]
    jmp short .ri
.rp:
    cmp byte [G_M], 0
    jne .rl
    mov al, [G_REG]             ; THE PATH, back from REGULUS: G_Q[k], k
    xor di, di                  ; nodes (DI)
.pb:
    mov [G_Q + di], al
    inc di
    cmp al, [G_HOME]
    je .walk
    mov [G_I], al               ; the lowest-indexed u among its neighbours
    mov byte [G_K], 0FFh        ; with key(u) + cost x 32 + 1 = key(v)
    mov byte [G_J], 0
.pu:
    push di
    call .nb                    ; AL = v, AH = its J-th neighbour u
    cmp ah, 0FFh
    je .pn
    xchg al, ah                 ; AL = u, AH = v
    call g_cost                 ; AX = key(u) + c x 32 + 1, BX -> key(v)
    cmp ax, [G_BEST + bx]
    jne .pn
    call .nb
    cmp ah, [G_K]
    jae .pn
    mov [G_K], ah
.pn:
    pop di
    inc byte [G_J]
    cmp byte [G_J], 4
    jb .pu
    mov al, [G_K]
    jmp short .pb
.walk:                          ; THE WALK, home first: t in G_T0
    mov byte [G_T0], 0
.w:
    dec di
    jz .x
    mov al, [G_Q + di]          ; u
    mov ah, [G_Q + di - 1]      ; v
    push di
    push ax
    call g_cost                 ; CL = c x 32 + 1: c
    mov al, cl
    mov cl, 5
    shr al, cl
    mov [G_T0 + 1], al
    pop ax
    push ax
    call .give                  ; AL = min(tank, t + g_give(u)) - c, SF
    jns .w1
    pop ax                      ; short: k = 1 and no fuel node - the
    push ax                     ; flag; else both
    mov dl, al
    call g_rec
    cmp byte [G_T0 + 2], -1
    jne .wb
    test byte [si + 2], RG_NFJFUEL
    jnz .wb
    or byte [si + 2], RG_NFJFUEL
    jmp short .wg
.wb:
    or byte [si + 2], RG_NFJFUEL | RG_NFJCACHE
.wg:
    pop ax
    push ax
    call .give
.w1:
    mov [G_T0], al
    pop ax
    pop di
    jmp short .w
.x:
    ret
; .give - AL = u: AL = min(RG_RPTANK, t + g_give(u)) - c (G_T0 + 1), its
; sign in SF, kept in G_T0 + 2. Clobbers CX DX SI
.give:
    mov dl, al
    call g_give
    add al, [G_T0]
    cmp al, RG_RPTANK
    jbe .g1
    mov al, RG_RPTANK
.g1:
    sub al, [G_T0 + 1]
    mov [G_T0 + 2], al
    or al, al
    ret
; .nb - G_I's G_J-th neighbour: AL = G_I, AH = it (0FFh none). Clobbers BX
; CX DX SI
.nb:
    mov dl, [G_I]
    call g_rec
    mov bl, [G_J]
    xor bh, bh
    mov ah, [si + 4 + bx]
    mov al, dl
    ret

; g_give - DL = a node: AL = its GUARANTEED jump fuel (rrgal.node_give): a
; fuel node's first station RG_JLO (the home's RG_JHOME), a cache RG_JCACHE.
; Clobbers CX SI
g_give:
    call g_rec
    xor al, al
    test byte [si + 2], RG_NFJFUEL
    jz .c
    mov al, RG_JLO
    cmp dl, [G_HOME]
    jne .c
    mov al, RG_JHOME
.c:
    test byte [si + 2], RG_NFJCACHE
    jz .x
    add al, RG_JCACHE
.x:
    ret

; g_cost - AL = a node, AH = a neighbour: CX = the lane's cost (g_lc,
; RRRN_LCOST: 1, 2 or 3) x 32 + 1, AX = the first's key (G_BEST) + CX, BX =
; the neighbour's key's offset, SI = the first's. Clobbers DX DI
g_cost:
    push ax
    call g_lc
    mov cl, 5
    shl al, cl
    inc ax
    xor ah, ah
    xchg ax, cx
    pop ax
    mov bl, ah
    xor bh, bh
    shl bx, 1
    mov si, ax
    and si, 0FFh
    shl si, 1
    mov ax, cx
    add ax, [G_BEST + si]
    ret

; g_lc - AL = a node, AH = a neighbour -> AL = the lane's JUMP FUEL (27.3.1:
; RRRN_LCOST's slot of AH in AL's record; 0 no lane). Keeps AH DX. Clobbers
; BX CX SI
g_lc:
    push dx
    mov dl, al
    call g_rec
    xor bx, bx
.s:
    cmp [si + 4 + bx], ah
    je .f
    inc bx
    cmp bl, 4
    jb .s
    xor al, al
    pop dx
    ret
.f:
    mov cl, bl
    shl cl, 1
    mov bl, dl
    mov al, [RN + RRRN_LCOST + bx]
    shr al, cl
    and al, 3
    pop dx
    ret

; g_lcost - (GALVER 5, REGULUS-SPEC 27.3.1; rrgal.lane_costs, lcost_bytes)
; EVERY LANE'S COST into RRRN_LCOST: the hops to REGULUS (g_hops, G_KEEP),
; each node's lane of THE HOP TREE (its lowest-indexed neighbour one hop
; nearer: G_VIA, 0FFh REGULUS's), then each node's slot k - the lane's draw
; (g_mix(gseed, RG_LCSALT ^ lo << 5 | hi)'s high byte x 100 >> 8) against
; rg_lcodds' row (detour x 3 + band, the band by the NEARER end's hops) and
; its length class (by the squared length): 1 + (r >= c1) + (r >= c2), in
; bits 2k..2k+1. Clobbers all but DS ES BP
g_lcost:
    xor ax, ax
    mov di, RN + RRRN_LCOST
    mov cx, 16
    call g_fill
    mov bl, [G_REG]
    call g_hops
    xor bx, bx                  ; THE HOP TREE
.p:
    mov byte [G_VIA + bx], 0FFh
    mov dl, bl
    call g_rec
    mov ah, [G_KEEP + bx]
    dec ah                      ; the hops one nearer
    mov cx, 4
.p1:
    mov al, [si + 4]
    cmp al, 0FFh
    je .p2
    push bx
    mov bl, al
    cmp [G_KEEP + bx], ah
    pop bx
    jne .p2
    cmp al, [G_VIA + bx]
    jae .p2
    mov [G_VIA + bx], al
.p2:
    inc si
    loop .p1
    inc bx
    cmp bl, [G_N]
    jb .p
    mov byte [G_I], 0           ; THE COSTS: node I, slot J
.n:
    mov byte [G_J], 0
.k:
    mov dl, [G_I]
    call g_rec
    mov bl, [G_J]
    xor bh, bh
    mov ah, [si + 4 + bx]
    cmp ah, 0FFh
    je .kn
    mov al, dl                  ; AL = I, AH = J's neighbour
    mov [G_T0], ax
    call g_d2                   ; the length class: 0, 1, 2
    xor cx, cx
    or dx, dx
    jnz .l2
    cmp ax, RG_LC1
    jb .l
    inc cx
    cmp ax, RG_LC2
    jb .l
.l2:
    mov cl, 2
.l:
    mov ax, [G_T0]
    xor bx, bx                  ; the band, by the nearer end's hops
    mov bl, al
    mov dl, [G_KEEP + bx]
    mov bl, ah
    mov dh, [G_KEEP + bx]
    cmp dh, dl
    jae .b0
    mov dl, dh
.b0:
    mov dh, 2
    cmp dl, RG_LCD1
    jb .b1
    dec dh
    cmp dl, RG_LCD0
    jb .b1
    dec dh
.b1:                            ; a DETOUR: neither end's tree lane
    mov bl, al
    cmp [G_VIA + bx], ah
    je .t
    mov bl, ah
    cmp [G_VIA + bx], al
    je .t
    add dh, 3
.t:
    mov al, 3                   ; the row: (detour x 3 + band) x 3 + class
    mul dh
    add al, cl
    shl al, 1
    mov [G_T0 + 2], al          ; ...x 2: its (c1, c2)
    mov ax, [G_T0]              ; the draw: lo << 5 | hi
    cmp al, ah
    jb .d
    xchg al, ah
.d:
    xor bh, bh
    mov bl, al
    mov cl, 5
    shl bx, cl
    or bl, ah
    xor bx, RG_LCSALT
    mov ax, [RN + RRRN_GSEED]
    call g_mix
    mov al, 100
    mul ah                      ; AH = r, 0..99
    mov bl, [G_T0 + 2]
    xor bh, bh
    mov al, 1
    cmp ah, [es:rg_lcodds + bx]
    jb .c
    inc ax
    cmp ah, [es:rg_lcodds + bx + 1]
    jb .c
    inc ax
.c:
    mov cl, [G_J]               ; into bits 2J..2J+1
    shl cl, 1
    shl al, cl
    mov bl, [G_I]
    or [RN + RRRN_LCOST + bx], al
.kn:
    inc byte [G_J]
    cmp byte [G_J], 4
    jb .k
    inc byte [G_I]
    mov al, [G_I]
    cmp al, [G_N]
    jb .n
    ret

; g_att - one attempt (rrgal._galaxy_attempt): the cells, the nodes, Prim's
; tree, the extra lanes
g_att:
    xor ax, ax                  ; the node records zeroed
    mov di, GN
    mov cx, 128
    call g_fill
    mov ax, 0101h               ; every cell kept
    mov di, G_KEEP
    mov cx, 16
    call g_fill
    mov byte [G_NL], 0
    xor ax, ax
    mov di, G_DEG
    mov cx, 16
    call g_fill
    RG_RNG RG_GROWS             ; home's row, REGULUS's
    mov [G_HR], al
    RG_RNG RG_GROWS
    add al, (RG_GCOLS - 1) * RG_GROWS
    mov [G_RR], al              ; (as its cell's index)
    RG_RNG 5                    ; drop span(2, 6) other cells
    add al, 2
    mov [G_K], al
.dr:
    cmp byte [G_K], 0
    je .nd
    RG_RNG RG_GCOLS * RG_GROWS
    mov bx, ax
    cmp bl, [G_HR]
    je .dr
    cmp bl, [G_RR]
    je .dr
    cmp byte [G_KEEP + bx], 0
    je .dr
    mov byte [G_KEEP + bx], 0
    dec byte [G_K]
    jmp short .dr
.nd:                            ; the kept cells' nodes, in cell order
    mov byte [G_N], 0
    mov byte [G_I], 0           ; the cell
.n1:
    mov bl, [G_I]
    xor bh, bh
    cmp byte [G_KEEP + bx], 0
    je .n9
    mov al, [G_N]
    cmp bl, [G_HR]
    jne .n2
    mov [G_HOME], al
.n2:
    cmp bl, [G_RR]
    jne .n3
    mov [G_REG], al
.n3:
    mov dl, al
    call g_rec
    push si
    mov al, bl                  ; x = c 32 + span(5, 26)
    and al, 0FCh
    mov cl, 3
    shl al, cl
    push ax
    RG_RNG RG_GCELL - 10
    pop dx
    add al, dl
    add al, 5
    pop si
    mov [si], al
    push si
    mov al, [G_I]               ; y = r 32 + span(5, 26)
    and al, 3
    mov cl, 5
    shl al, cl
    push ax
    RG_RNG RG_GCELL - 10
    pop dx
    add al, dl
    add al, 5
    pop si
    mov [si + 1], al
    mov al, [G_I]               ; the column (the tier, later | sector)
    shr al, 1
    shr al, 1
    mov [si + 2], al
    inc byte [G_N]
.n9:
    inc byte [G_I]
    cmp byte [G_I], RG_GCOLS * RG_GROWS
    jb .n1
    ; Prim's tree over every pair, from home: the nearest node not in it
    ; (the lower index on a tie), its lane, then every distance to it
    mov ax, 0FFFFh
    mov di, G_VIA
    mov cx, 16
    call g_fill
    xor ax, ax
    mov di, G_IN
    mov cx, 16
    call g_fill
    xor bx, bx
.p0:
    mov word [G_BEST + bx], 0
    mov word [G_BEST + bx + 2], 4000h
    add bx, 4
    cmp bx, 128
    jb .p0
    mov bl, [G_HOME]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov word [G_BEST + bx + 2], 0
    mov al, [G_N]
    mov [G_K], al
.pr:
    RG_SNDPOLL                  ; (a node of the tree: the sound keeps time)
    mov ax, 0FFFFh              ; u = the least best not in the tree
    mov dx, ax
    xor bx, bx
    mov byte [G_J], 0FFh
.p1:
    cmp bl, [G_N]
    jae .p3
    cmp byte [G_IN + bx], 0
    jne .p2
    mov si, bx
    shl si, 1
    shl si, 1
    cmp [G_BEST + si + 2], dx
    ja .p2
    jb .p1b
    cmp [G_BEST + si], ax
    jae .p2
.p1b:
    mov ax, [G_BEST + si]
    mov dx, [G_BEST + si + 2]
    mov [G_J], bl
.p2:
    inc bx
    jmp short .p1
.p3:
    mov bl, [G_J]
    mov byte [G_IN + bx], 1
    mov al, [G_VIA + bx]
    cmp al, 0FFh
    je .p4
    mov ah, bl
    call g_addl
.p4:
    mov byte [G_I], 0           ; every v not in the tree: nearer through u?
.p5:
    mov bl, [G_I]
    xor bh, bh
    cmp bl, [G_N]
    jae .p7
    cmp byte [G_IN + bx], 0
    jne .p6
    mov al, [G_J]
    mov ah, bl
    call g_d2
    mov bl, [G_I]
    xor bh, bh
    mov si, bx
    shl si, 1
    shl si, 1
    cmp dx, [G_BEST + si + 2]
    ja .p6
    jb .p5b
    cmp ax, [G_BEST + si]
    jae .p6
.p5b:
    mov [G_BEST + si], ax
    mov [G_BEST + si + 2], dx
    mov al, [G_J]
    mov [G_VIA + bx], al
.p6:
    inc byte [G_I]
    jmp short .p5
.p7:
    dec byte [G_K]
    jnz .pr
    ; THE EXTRA LANES: candidates by (d^2, i, j), in bands of squared
    ; length as many as G_CAND holds (18.17)
    mov word [G_LO], 0
.band:
    cmp word [G_LO], RG_GLANE2
    jbe .bh
    ret                         ; (GALVER 3: no sectors' centres)
.bh:
    mov word [G_HI], RG_GLANE2
.try:
    mov byte [G_NC], 0
    mov byte [G_I], 0
.c1:
    RG_SNDPOLL                  ; (a row of pairs: the sound keeps time)
    mov al, [G_I]
    inc ax
    mov [G_J], al
.c2:
    mov al, [G_J]
    cmp al, [G_N]
    jae .c8
    mov ah, al
    mov al, [G_I]
    call g_d2
    or dx, dx
    jnz .c7
    cmp ax, [G_LO]
    jb .c7
    cmp ax, [G_HI]
    ja .c7
    push ax
    mov al, [G_I]
    mov ah, [G_J]
    call g_islane
    pop ax
    jnc .c7                     ; (a tree lane: not a candidate)
    mov bl, [G_NC]
    cmp bl, G_NCMAX
    jb .c3
    mov ax, [G_HI]              ; too many: the band halved, and again
    sub ax, [G_LO]
    shr ax, 1
    add ax, [G_LO]
    mov [G_HI], ax
    jmp short .try
.c3:
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov [G_CAND + bx], ax
    mov ah, [G_I]
    mov al, [G_J]
    mov [G_CAND + bx + 2], ax
    inc byte [G_NC]
.c7:
    inc byte [G_J]
    jmp short .c2
.c8:
    inc byte [G_I]
    mov al, [G_I]
    inc ax
    cmp al, [G_N]
    jb .c1
    ; sorted (an insertion sort of 4-byte entries)
    mov bx, 4
.o1:
    mov al, [G_NC]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    cmp bx, ax
    jae .tr
    mov ax, [G_CAND + bx]       ; the key
    mov dx, [G_CAND + bx + 2]
    mov si, bx
.o2:
    or si, si
    jz .o3
    cmp [G_CAND + si - 4], ax
    jb .o3
    ja .o4
    cmp [G_CAND + si - 2], dx
    jbe .o3
.o4:
    mov cx, [G_CAND + si - 4]
    mov [G_CAND + si], cx
    mov cx, [G_CAND + si - 2]
    mov [G_CAND + si + 2], cx
    sub si, 4
    jmp short .o2
.o3:
    mov [G_CAND + si], ax
    mov [G_CAND + si + 2], dx
    add bx, 4
    jmp short .o1
.tr:                            ; each tried: free gates, the odds, no
    mov byte [G_M], 0           ; crossing, no node passed
.t1:
    RG_SNDPOLL                  ; (a candidate: the sound keeps time)
    mov bl, [G_M]
    cmp bl, [G_NC]
    jae .t9
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [G_CAND + bx + 2]
    mov [G_J], al
    mov [G_I], ah
    mov bl, ah
    xor bh, bh
    cmp byte [G_DEG + bx], RG_GDEG
    jae .t8
    mov bl, al
    cmp byte [G_DEG + bx], RG_GDEG
    jae .t8
    mov cl, RG_GEXTRA
    call rg_chance
    jnc .t8
    mov byte [G_K], 0           ; a lane it crosses?
.t2:
    mov bl, [G_K]
    cmp bl, [G_NL]
    jae .t3
    xor bh, bh
    shl bx, 1
    mov ax, [G_LN + bx]
    call g_cross
    jc .t8
    inc byte [G_K]
    jmp short .t2
.t3:
    mov byte [G_K], 0           ; a node it passes within 6?
.t4:
    mov al, [G_K]
    cmp al, [G_N]
    jae .t5
    cmp al, [G_I]
    je .t4n
    cmp al, [G_J]
    je .t4n
    call g_near
    jc .t8
.t4n:
    inc byte [G_K]
    jmp short .t4
.t5:
    mov al, [G_I]
    mov ah, [G_J]
    call g_addl
.t8:
    inc byte [G_M]
    jmp .t1
.t9:
    mov ax, [G_HI]
    inc ax
    mov [G_LO], ax
    jmp .band

; g_addl - AL = a, AH = b: the lane (a, b) appended, their lanes counted.
; Clobbers BX
g_addl:
    mov bl, [G_NL]
    xor bh, bh
    shl bx, 1
    mov [G_LN + bx], ax
    inc byte [G_NL]
    mov bl, al
    xor bh, bh
    inc byte [G_DEG + bx]
    mov bl, ah
    inc byte [G_DEG + bx]
    ret

; g_islane - AL = i, AH = j -> CF=0 when (i, j) is a lane of the TREE
; (the one lane Prim gave each node but home: to G_VIA), CF=1 not. An extra
; lane is never asked about: the bands' squared lengths are disjoint and
; each pair has one. Clobbers BX
g_islane:
    mov bl, al
    xor bh, bh
    cmp [G_VIA + bx], ah
    je .y
    mov bl, ah
    cmp [G_VIA + bx], al
    je .y
    stc
    ret
.y:
    clc
    ret

; g_cross - AL = a, AH = b (a lane), the candidate G_I, G_J -> CF=1 the two
; segments cross properly (rrgal._cross). Clobbers AX BX CX DX SI DI
g_cross:
    cmp al, [G_I]
    je .no
    cmp al, [G_J]
    je .no
    cmp ah, [G_I]
    je .no
    cmp ah, [G_J]
    je .no
    push ax
    mov al, [G_I]
    mov ah, [G_J]
    call g_pts                  ; G_P: A, B (the candidate)
    mov ax, [G_P]
    mov dx, [G_P + 2]
    mov cx, [G_P + 4]
    mov bx, [G_P + 6]
    mov [G_P + 8], ax           ; (to C, D's places while g_pts runs again)
    mov [G_P + 10], dx
    mov [G_P + 12], cx
    mov [G_P + 14], bx
    pop ax
    call g_pts                  ; G_P: C, D (the lane)
    mov si, G_P                 ; now A, B at +8, C, D at +0: as rrgal's
    call .box                   ; (c, d) against (a, b) - the same tests
    jc .no
    mov si, G_P + 2
    call .box
    jc .no
    mov si, G_P + 8             ; o(a, b, c) o(a, b, d) < 0
    mov bx, G_P + 12
    mov di, G_P
    call g_or
    push ax
    mov di, G_P + 4
    call g_or
    pop cx
    call .opp
    jnc .no
    mov si, G_P                 ; o(c, d, a) o(c, d, b) < 0
    mov bx, G_P + 4
    mov di, G_P + 8
    call g_or
    push ax
    mov di, G_P + 12
    call g_or
    pop cx
    jmp .opp
.no:
    clc
    ret
.opp:                           ; CL, AL = two signs: CF=1 their product < 0
    or al, al
    jz .on
    or cl, cl
    jz .on
    cmp al, cl
    je .on
    stc
    ret
.on:
    clc
    ret
.box:                           ; SI -> C's coordinate (D's at +4, A's at +8,
    mov ax, [si]                ; B's at +12) -> CF=1 the boxes miss on it
    mov bx, [si + 4]
    cmp ax, bx                  ; AX = min(c, d), BX = max
    jle .b1
    xchg ax, bx
.b1:
    mov cx, [si + 8]
    mov dx, [si + 12]
    cmp cx, dx                  ; CX = min(a, b), DX = max
    jle .b2
    xchg cx, dx
.b2:
    cmp dx, ax                  ; max(a, b) < min(c, d)
    jl .miss
    cmp bx, cx                  ; max(c, d) < min(a, b)
    jl .miss
    clc
    ret
.miss:
    stc
    ret

; g_or - SI -> p, BX -> q, DI -> r (dw x, dw y each) -> AL = the sign of
; (q - p) x (r - p): -1, 0, 1. Clobbers CX DX
g_or:
    mov ax, [bx]
    sub ax, [si]
    mov cx, [di + 2]
    sub cx, [si + 2]
    imul cx
    mov [G_T0], ax
    mov [G_T0 + 2], dx
    mov ax, [bx + 2]
    sub ax, [si + 2]
    mov cx, [di]
    sub cx, [si]
    imul cx
    sub [G_T0], ax
    sbb [G_T0 + 2], dx
    mov al, 0FFh
    cmp word [G_T0 + 2], 0
    jl .x
    mov al, 1
    jg .x
    cmp word [G_T0], 0
    jne .x
    xor al, al
.x:
    ret

; g_near - AL = a node k, the candidate G_I, G_J -> CF=1 when k is within 6
; of the segment i j, inside its box grown by 6 (rrgal: _seg_dist2 < 36,
; as Ex^2 + Ey^2 < (6 ll)^2: 18.17). Clobbers AX BX CX DX SI DI
g_near:
    mov ah, [G_I]
    call g_pts                  ; G_P = k, G_P + 4 = i
    mov ax, [G_P]
    mov dx, [G_P + 2]
    mov [G_P + 8], ax           ; k to +8
    mov [G_P + 10], dx
    mov al, [G_J]
    mov ah, [G_I]
    call g_pts                  ; G_P = j, G_P + 4 = i
    mov si, G_P                 ; the box, x then y
    call .in
    jnc .far
    mov si, G_P + 2
    call .in
    jnc .far
    mov ax, [G_P]               ; (ax, ay) = j - i; ll = ax^2 + ay^2
    sub ax, [G_P + 4]
    mov [G_AX], ax
    imul ax
    mov cx, ax
    mov ax, [G_P + 2]
    sub ax, [G_P + 6]
    mov [G_AY], ax
    imul ax
    add ax, cx
    mov [G_LL], ax
    mov cx, 6
    mul cx
    mov [G_LIM], ax
    mov ax, [G_P + 8]           ; (px, py) = k - i, kept at G_P + 8
    sub ax, [G_P + 4]
    mov [G_P + 8], ax
    imul word [G_AX]
    mov cx, ax
    mov ax, [G_P + 10]
    sub ax, [G_P + 6]
    mov [G_P + 10], ax
    imul word [G_AY]
    add ax, cx                  ; the dot product
    jns .t1
    xor ax, ax                  ; t = clamp(dot, 0, ll)
.t1:
    cmp ax, [G_LL]
    jle .t2
    mov ax, [G_LL]
.t2:
    mov di, ax                  ; DI = t
    mov word [G_S], 0
    mov word [G_S + 2], 0
    mov si, 0                   ; x, then y: E = p ll - a t
.e:
    mov ax, [G_P + 8 + si]
    imul word [G_LL]
    mov bx, ax
    mov cx, dx
    mov ax, [G_AX + si]
    imul di
    sub bx, ax
    sbb cx, dx
    jns .e1                     ; |E|
    not cx
    neg bx
    sbb cx, -1
.e1:
    jcxz .e2
    jmp short .far
.e2:
    cmp bx, [G_LIM]
    jae .far
    mov ax, bx
    mul ax
    add [G_S], ax
    adc [G_S + 2], dx
    add si, 2
    cmp si, 4
    jb .e
    mov ax, [G_LIM]             ; near: S < (6 ll)^2
    mul ax
    cmp [G_S + 2], dx
    jb .near
    ja .far
    cmp [G_S], ax
    jb .near
.far:
    clc
    ret
.near:
    stc
    ret
.in:                            ; SI -> j's coordinate (i's at +4, k's at +8)
    mov ax, [si]                ; -> CF=1 min - 6 <= k <= max + 6
    mov bx, [si + 4]
    cmp ax, bx
    jle .i1
    xchg ax, bx
.i1:
    sub ax, 6
    add bx, 6
    mov cx, [si + 8]
    cmp cx, ax
    jl .io
    cmp cx, bx
    jg .io
    stc
    ret
.io:
    clc
    ret

; g_chk - CF=1 the attempt is refused (rrgal._galaxy_check): a node with
; more than G_DEG lanes, or REGULUS under G_MINHOPS from home
g_chk:
    xor bx, bx
.d:
    cmp bl, [G_N]
    jae .h
    cmp byte [G_DEG + bx], RG_GDEG
    ja .no
    inc bx
    jmp short .d
.h:
    mov bl, [G_HOME]
    call g_hops
    mov bl, [G_REG]
    xor bh, bh
    cmp byte [G_KEEP + bx], RG_GMINHOPS
    jb .no
    clc
    ret
.no:
    stc
    ret

; g_hops - BL = a node: G_KEEP = every node's hops from it, breadth first
; over G_LN's lanes (rrgal.hops). Clobbers AX BX CX DX SI DI
g_hops:
    push bx
    mov ax, 0FFFFh
    mov di, G_KEEP
    mov cx, 16
    call g_fill
    pop bx
    xor bh, bh
    mov byte [G_KEEP + bx], 0
    mov [G_Q], bl
    mov byte [G_I], 0           ; the queue's head
    mov byte [G_J], 1           ; ...and its tail
.q:
    mov bl, [G_I]
    cmp bl, [G_J]
    jae .r
    inc byte [G_I]
    xor bh, bh
    mov dl, [G_Q + bx]          ; DL = u
    mov si, G_LN
    mov cl, [G_NL]
    xor ch, ch
.q1:
    mov ax, [si]
    inc si
    inc si
    cmp al, dl
    je .q2
    xchg al, ah
    cmp al, dl
    jne .q3
.q2:
    mov bl, ah                  ; v
    xor bh, bh
    cmp byte [G_KEEP + bx], 0FFh
    jne .q3
    push bx
    mov bl, dl
    mov al, [G_KEEP + bx]
    pop bx
    inc ax
    mov [G_KEEP + bx], al
    push bx
    mov bl, [G_J]
    pop ax
    mov [G_Q + bx], al
    inc byte [G_J]
.q3:
    loop .q1
    jmp short .q
.r:
    ret

; g_fin - the attempt kept: each node's lanes (in the lanes' order), its
; sector (the nearest centre, the lower on a tie), tier | sector << 4, its
; faction, and its name (REGULUS's, or made on its own stream)
g_fin:
    xor bx, bx                  ; no lanes yet
.f0:
    cmp bl, [G_N]
    jae .f1
    mov dl, bl
    call g_rec
    mov word [si + 4], 0FFFFh
    mov word [si + 6], 0FFFFh
    inc bx
    jmp short .f0
.f1:
    xor bx, bx
.f2:
    cmp bl, [G_NL]
    jae .f5
    push bx
    shl bx, 1
    mov ax, [G_LN + bx]
    call .put
    xchg al, ah
    call .put
    pop bx
    inc bx
    jmp short .f2
.f5:
    mov byte [G_I], 0
.f6:
    mov dl, [G_I]
    cmp dl, [G_N]
    jb .f7
    ret
.f7:
    call g_rec                  ; THE NODE'S ROLL (GALVER 3, rrgal.node_roll):
    push si                     ; Stream(mix(gseed, node) ^ RG_NSALT), six
    mov bl, dl                  ; draws
    xor bh, bh
    mov ax, [RN + RRRN_GSEED]
    call g_mix
    xor ax, RG_NSALT
    mov [RG_SEED], ax
    RG_RNG 6                    ; the PRIMARY: 1 + range(6)
    inc ax
    mov [G_K], al
    xor bx, bx                  ; the others, in id order
    mov cl, 1
.o1:
    cmp cl, al
    je .o2
    mov [G_OTH + bx], cl
    inc bx
.o2:
    inc cl
    cmp cl, 6
    jbe .o1
    RG_RNG 8                    ; how many secondaries
    mov bx, ax
    mov al, [es:rg_nsec + bx]
    mov [G_M], al
    RG_RNG 5                    ; the first: of the five others
    mov bx, ax
    mov dl, [G_OTH + bx]
.o3:                            ; (it leaves the list)
    mov al, [G_OTH + bx + 1]
    mov [G_OTH + bx], al
    inc bx
    cmp bx, 4
    jb .o3
    mov [G_J], dl
    RG_RNG 4                    ; the second: of the four left
    mov bx, ax
    mov dl, [G_OTH + bx]
    cmp byte [G_M], 2
    je .o4
    xor dl, dl                  ; (one or none: no second)
    cmp byte [G_M], 1
    je .o4
    mov byte [G_J], 0           ; (none: no first)
.o4:
    pop si
    push si
    mov cl, 4
    shl dl, cl
    push dx
    RG_RNG 16                   ; the TIER's roll on the column
    mov bx, ax
    mov al, [es:rg_tdelta + bx]
    mov ah, [si + 2]            ; (the column, g_att's)
    cmp ah, RG_TNOUP
    ja .t1
    or al, al
    jle .t1
    xor al, al                  ; never up near home
.t1:
    cmp ah, RG_TNODN
    jb .t2
    or al, al
    jge .t2
    xor al, al                  ; never down near Regulus
.t2:
    add al, ah
    jge .t3
    xor al, al
.t3:
    cmp al, RG_NTIER - 1
    jle .t4
    mov al, RG_NTIER - 1
.t4:
    pop dx
    or dl, al                   ; tier | the second << 4
    pop si
    mov [si + 2], dl
    push si
    RG_RNG 4                    ; the FUEL roll
    pop si
    mov cl, 6
    shl al, cl
    or al, [G_K]
    mov ah, [G_J]
    shl ah, 1
    shl ah, 1
    shl ah, 1
    or al, ah                   ; primary | the first << 3 | the roll << 6
    mov [si + 3], al
    mov bl, [G_K]               ; (GALVER 4, 27.6 G-F3) THE SEVENTH DRAW:
    xor bh, bh                  ; a FUEL NODE under rg_jodds[the fuel
                                ; class] - (tier >> 1) + rg_ffac[primary]
    mov al, [es:rg_ffac + bx]   ; + the roll - 1, 0..7 (rrgal.fuel_class)
    mov ah, [si + 3]
    rol ah, 1
    rol ah, 1
    and ah, 3
    add al, ah
    dec ax
    mov ah, [si + 2]
    and ah, 7
    shr ah, 1
    add al, ah
    jge .fc0
    xor al, al
.fc0:
    cmp al, 7
    jle .fc1
    mov al, 7
.fc1:
    mov bl, al
    mov cl, [es:rg_jodds + bx]
    push si
    call rg_chance
    pop si
    jnc .fc2
    or byte [si + 2], RG_NFJFUEL
.fc2:
    mov al, [G_I]               ; the name
    cmp al, [G_REG]
    jne .g3
    call g_nmp
    mov di, ax
    mov si, rg_sreg
    mov cx, 4
    push ds
    push es
    push ds
    push es
    pop ds
    pop es
    rep movsw
    pop es
    pop ds
    jmp short .g4
.g3:
    mov bl, al
    xor bh, bh
    mov ax, [RN + RRRN_GSEED]
    call g_mix
    xor ax, 4E4Dh               ; 'NM'
    mov [RG_SEED], ax
    mov word [RG_TKB], GNM
    mov byte [RG_TKN], 32
    mov byte [RG_ML], 7
    mov bl, [G_I]
    xor bh, bh
    call rg_name
.g4:
    inc byte [G_I]
    jmp .f6
.put:                           ; AL = a, AH = b: b in a's first free place
    mov dl, al
    call g_rec
    mov cx, 4
.p:
    cmp byte [si + 4], 0FFh
    je .p1
    inc si
    loop .p
    ret                         ; (more than four: g_chk refused it)
.p1:
    mov [si + 4], ah
    ret
