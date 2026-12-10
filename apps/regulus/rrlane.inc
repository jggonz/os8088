; =============================================================================
; os8088 - apps/regulus/rrlane.inc - THE LANE (REGULUS-SPEC 18.20, Wave G6):
; a gate's choice taken, NM_LANE's tick, the arrival at the far gate, the destination's
; generation spread over the lane (a coroutine), and the tunnel's packet.
; %included by NAV (rrnav.asm, slot M2) only. It EQUALS tools/rrnav.py's
; nav_tick (the lane's branches, lane_arrive) and tools/rrgal.py's
; lane_packet; DS = STATE, ES = this module, as the rest of NAV's tick.
; =============================================================================

RN_LANE     equ RN + RRRN_LANE      ; the lane's bookkeeping (RRLN_*)
RN_STAGE    equ RN + RRRN_STAGE     ; the system LEFT, at the lane's entry
; THE COROUTINE's bytes: run_work, free in a lane (the galaxy generator's at
; NEW RUN and CONTINUE; rg_node uses GW + 432 and up)
RW_SP       equ GW + 0              ; dw the slice's base SP (its return address)
RW_BUD      equ GW + 2              ; dw yields left in this slice
RW_N        equ GW + 4              ; dw bytes of stack saved
RW_STK      equ GW + 6              ; the saved frames
RW_MAX      equ 256                 ; ...at most (deeper: no yield there)
NV_GSLICE   equ 2                   ; rg_yield calls a slice in the lane's first
                                    ; half (18.21: made by about its 60th tick)
NV_GSLICE2  equ 8                   ; ...and in its second (a sure finish)
NV_LANE_T0  equ 218                 ; a lane's transit, ticks: 6 s at 16 map
NV_LANE_T1  equ 328                 ; units, 9 s at 64 (rrgal.lane_ticks, 18.25)

; nv_lpre - at a run's tick start (before step 1): the black box's segment
; (RRLN_HDR), then A GATE'S CHOICE (RRSL_LANE, SCR's nv_gring writes it as
; the ship enters a run's gate's ring - that gate's node, 18.25): taken -
; the link zeroed - whatever is done with it, flown in a run's AREA to a
; neighbour of run_node (nv_lreq: the block's lane and llen,
; EVT_LANE; this tick starts the lane). DS = STATE, ES = ours. Clobbers all but BP
nv_lpre:
    push es
    mov es, [es:rr_ctx + RRC_SCENE]
    mov bl, [es:RRSL + RRSL_LANE]   ; the choice, taken whatever is done with it
    mov byte [es:RRSL + RRSL_LANE], 0
    pop es
    cmp word [RN + RRRN_MAGIC], 'RN'
    jne .x
    test byte [RN + RRRN_FLAGS], 1  ; (RUNF_ALIVE)
    jz .x
    mov ax, [RRST_SETUPS]           ; a FRESH segment since the last tick:
    mov dx, [RRST_REC + RRSR_T0]    ; begun out of a lane, its head record is
    cmp ax, [RN_LANE + RRLN_SETUPS] ; RRST_SYS's (a setup's - RR_ABI 43: a
    jne .sg                         ; spawn is no fresh segment)
    cmp dx, [RN_LANE + RRLN_T0]
    je .d
.sg:
    mov [RN_LANE + RRLN_SETUPS], ax
    mov [RN_LANE + RRLN_T0], dx
    cmp byte [NV + NVB_MODE], NM_LANE
    je .d
    mov byte [RN_LANE + RRLN_HDR], 0
.d:
    cmp byte [NV + NVB_MODE], NM_AREA
    jne .x
    or bl, bl                       ; (0: no choice)
    jz .x
    dec bl
    mov al, bl                      ; (18.23.3) a NEIGHBOUR of run_node only:
    mov dl, [RN + RRRN_NODE]        ; one of its cache record's bytes 4..7 -
    call g_rec                      ; never run_node itself, never a node off
    mov cx, 4                       ; the galaxy (0FFh, none, is no choice)
.nb:
    cmp al, [si + 4]
    je .go
    inc si
    loop .nb
.x:
    ret
.go:
    jmp nv_lreq

; nv_lreq - AL = a node: THE REQUEST - the block's lane and llen (the
; lane's map length, isqrt of the squared distance, at least 1) and
; EVT_LANE in FLT's ring. Clobbers all but BP
nv_lreq:
    mov [NV + NVB_LANE], al
    mov dl, al
    call g_rec                      ; SI -> its record
    mov al, [si]
    mov ah, [si + 1]
    push ax
    mov dl, [RN + RRRN_NODE]
    call g_rec
    pop ax
    sub al, [si]                    ; dx (bytes 0..255: a signed difference)
    sbb bl, bl
    mov bh, bl
    mov bl, al                      ; BX = dx, sign-extended from 9 bits
    mov al, ah
    sub al, [si + 1]
    sbb cl, cl
    mov ch, cl
    mov cl, al                      ; CX = dy
    mov ax, bx
    imul ax
    push ax
    push dx
    mov ax, cx
    imul ax
    pop cx
    pop bx
    add ax, bx
    adc dx, cx
    call nv_isqrt
    or ax, ax
    jnz .l
    inc ax
.l:
    mov [NV + NVB_LLEN], al
    test byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
    jnz .x
    mov bx, [RRST_REC + RRSR_N]
    cmp bx, RRSR_MAX
    jae .x
    inc word [RRST_REC + RRSR_N]
    mov si, bx
    shl si, 1
    add si, bx
    mov byte [si + RRST_REC + RRSR_DATA], 0
    or al, 80h                      ; EVT_LANE: (80h | llen) | lane << 8
    mov ah, [NV + NVB_LANE]
    mov [si + RRST_REC + RRSR_DATA + 1], ax
.x:
    ret

; nv_ring0 - AX = a word: a hold-0 record (an EVENT, 17.14) in FLT's ring,
; none when it is full. Clobbers BX SI
nv_ring0:
    test byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL
    jnz .x
    mov bx, [RRST_REC + RRSR_N]
    cmp bx, RRSR_MAX
    jae .x
    inc word [RRST_REC + RRSR_N]
    mov si, bx
    shl si, 1
    add si, bx
    mov byte [si + RRST_REC + RRSR_DATA], 0
    mov [si + RRST_REC + RRSR_DATA + 1], ax
.x:
    ret

; --- ENTER THE LANE (nav_tick step 7, AREA with a request) -------------------
nv_t_lane0:
    test byte [NV + NVB_FLAGS], NVF_FUEL    ; (F1, 18.20.1) a run's: the
    jz .go                      ; lane's jump fuel at its entry - short of
    sub byte [NV + NVB_JFUEL], NV_LANE_FUEL ; it the request REFUSED and
    jae .go                     ; nothing else this tick
    add byte [NV + NVB_JFUEL], NV_LANE_FUEL
    mov byte [NV + NVB_LANE], 0FFh
    mov byte [NV + NVB_LLEN], 0
    mov byte [NP_RF], NVRF_NOJFUEL
    jmp nv_t_sel
.go:
    call nv_depart
    xor ax, ax                  ; (RR_ABI 104, 19.10.5) the system's pods
    mov di, RN + RRRN_PODS      ; are left with it: the list emptied
    mov cx, RRPOD_N * RRPOD_ENT / 2
    call g_fill
    mov al, [NV + NVB_HERE]     ; (RR_ABI 104, 18.22.1) the PLACE a save in
    mov [RN + RRRN_PLACE], al   ; the lane resumes at: the gate it was
    mov byte [NV + NVB_MODE], NM_LANE   ; entered at (SHL's sh_ship skips it)
    xor ax, ax
    mov [NV + NVB_JT], ax
    mov al, [NV + NVB_LLEN]         ; jn = lane_ticks(llen): 218 + ((len -
    sub ax, 16                      ; 16) 110) // 48, in 218..328: 6 to 9 s
    mov cx, NV_LANE_T0              ; (18.25; 3 to 8 s until then)
    jbe .n
    mov dx, NV_LANE_T1 - NV_LANE_T0
    mul dx
    mov bx, 48
    div bx
    add cx, ax
    cmp cx, NV_LANE_T1
    jbe .n
    mov cx, NV_LANE_T1
.n:
    mov [NV + NVB_JN], cx
    mov al, 0FFh
    mov [NV + NVB_HERE], al
    mov [NV + NVB_SEL], al
    mov [NV + NVB_DEST], al
    mov [NV + NVB_TBEST], al
    and byte [NV + NVB_FLAGS], ~(NVF_OVERLAY | NVF_CONTACT | NVF_OFFER | NVF_LONG | NVF_TAB) & 0FFh
    xor ax, ax
    mov [NV + NVB_GRACE], al
    mov [NV + NVB_NITEM], al
    push es
    push ds
    pop es
    mov di, NV + NVB_ITEM           ; no area item
    mov cx, 20
    cld
    rep stosw
    mov si, SY                      ; the system LEFT -> run_stage (F9's
    mov di, RN_STAGE                ; head record while the segment holds
    mov cx, RRSY_MAX / 2            ; the lane: 18.20)
    rep movsw
    pop es
    cmp byte [RN_LANE + RRLN_HDR], 0    ; the segment holds an arrival
    je .h                           ; already: its head record is gone -
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST    ; nothing
.h:                                 ; recorded until a fresh one
    mov byte [RN_LANE + RRLN_HDR], 1
    mov byte [RN_LANE + RRLN_GEN], 0
    mov byte [es:nv_req], RRMO_LANE
    jmp nv_t_sel

; --- THE LANE: no key does anything; a slice of the destination's record;
; at jn the ARRIVAL ----------------------------------------------------------
nv_t_lane:
    inc word [NV + NVB_JT]
    mov ax, [NV + NVB_JT]
    cmp ax, [NV + NVB_JN]
    jae .arr
    call nv_gstep
    jmp nv_t_sel
.arr:
    call nv_gstep                   ; (finished whole if it is not yet: a
    cmp byte [RN_LANE + RRLN_GEN], 2    ; stall, never seen, 18.21)
    jne .arr
    call nv_larrive
    jmp nv_t_sel

; nv_larrive - rrnav.lane_arrive: at the gate named '>' + the system left,
; the gate behind, the nose on the sun, the sun the drop-out's pin, the
; overlay off, the drop-out. Then the run's bookkeeping and EVT_SYSREC
nv_larrive:
    mov al, [NV + NVB_LANE]        ; (the node arrived at: the bookkeeping's)
    mov [NP_W3], al
    mov al, [RN + RRRN_NODE]        ; the system left: its node's name
    call g_nmp
    mov [NP_W1], ax
    mov cl, [SY + 3]
    xor ch, ch
    xor bx, bx
    mov byte [NP_W2], 0FFh          ; (the first gate: a fallback)
.g:
    call nv_poi
    cmp byte [si + 5], NVK_GATE
    jne .gn
    cmp byte [NP_W2], 0FFh
    jne .g1
    mov [NP_W2], bl
.g1:
    push cx
    push bx
    mov al, bl
    call nv_snad
    cmp byte [si], '>'
    jne .gm
    inc si
    mov di, [NP_W1]
    mov cx, 7
.gc:
    mov al, [si]
    cmp al, [di]
    jne .gm
    or al, al
    jz .gy
    inc si
    inc di
    loop .gc
.gy:
    pop bx
    pop cx
    mov [NP_W2], bl
    jmp short .gf
.gm:
    pop bx
    pop cx
.gn:
    inc bx
    loop .g
.gf:
    mov bl, [NP_W2]
    xor bh, bh
    mov [NV + NVB_HERE], bl
    call nv_poi                     ; P = P0 = Ps = the gate's place
    mov ax, [si]
    mov [NV + NVB_P], ax
    mov [NV + NVB_P0], ax
    mov [NV + NVB_PS], ax
    mov ax, [si + 2]
    mov [NV + NVB_P + 2], ax
    mov [NV + NVB_P0 + 2], ax
    mov [NV + NVB_PS + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    mov [NV + NVB_P + 4], ax
    mov [NV + NVB_P0 + 4], ax
    mov [NV + NVB_PS + 4], ax
    call nv_lobj                    ; THE LOCAL OBJECT: the gate (local_object)
    xor ax, ax                      ; ...BEHIND: (0, 0, -ARRIVE_HU)
    mov [FS_L], ax
    mov [FS_L + 2], ax
    mov [FS_L + 4], ax
    mov [FS_L + 6], al
    mov word [FS_L + 7], NV_ARRIVE_HUN
    mov word [FS_lrange], NV_LRANGE0
    mov bl, [SY + 6]                ; the nose on the sun: rebase(W, unit14(
    xor bh, bh                      ; the light's place - P))
    mov [NV + NVB_DEST], bl         ; (the drop-out's pin: the sun)
    call nv_poi
    mov ax, [si]
    sub ax, [NV + NVB_P]
    mov [NP_U], ax
    mov ax, [si + 2]
    sub ax, [NV + NVB_P + 2]
    mov [NP_U + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    sub ax, [NV + NVB_P + 4]
    mov [NP_U + 4], ax
    mov si, NP_U
    call nv_unit
    jc .nr
    call nv_rebase
.nr:
    call nv_strand              ; (F1) STRANDED?
    mov byte [NV + NVB_LANE], 0FFh
    mov byte [NV + NVB_LLEN], 0
    and byte [NV + NVB_FLAGS], ~NVF_OVERLAY & 0FFh
    mov byte [NV + NVB_MODE], NM_DROP
    mov word [NV + NVB_TIMER], NV_JT_DROP
    mov al, [FS_pstat + FSS_drive]  ; the recharge: the DRIVE's (19.2)
    mov [NV + NVB_CHARGE], al
    mov byte [NV + NVB_GRACE], 0
    mov byte [es:nv_req], RRMO_SYSTEM
    mov dl, [NP_W3]             ; (22.9) THE SITES known there into the
    call si_enter               ; record, before the sky (its scratch is NP's)
    mov al, [NV + NVB_HERE]
    mov [RN_LANE + RRLN_SHERE], al
    ; the derived tables are another system's (and the generator's scratch):
    ; none valid, and the SUN's sky for the drop-out's frames (its disc)
    xor ax, ax
    mov [NP_TAG], ax
    mov [NP_BTAG], ax
    push es
    push ds
    pop es
    mov di, NP_HAS
    mov cx, 8
    cld
    rep stosw
    pop es
    mov bl, [SY + 6]
    xor bh, bh
    call nv_sky
    ; THE RUN (18.20): from, node, jumps, the visited bit
    mov al, [RN + RRRN_NODE]
    mov [RN + RRRN_FROM], al
    mov bl, [NP_W3]
    mov [RN + RRRN_NODE], bl
    inc word [RN + RRRN_JUMPS]
    and byte [NV + NVB_ODDS], 7Fh   ; (20.16.1) THE TRACKER clears on leaving
    and byte [RN + RRRN_TALKX], ~RRTX_TRACK & 0FFh  ; the system
    mov cl, bl
    xor ch, ch
    mov ax, 1
    xor dx, dx
    jcxz .vb
.vs:
    shl ax, 1
    rcl dx, 1
    loop .vs
.vb:
    or [RN + RRRN_VISITED], ax
    or [RN + RRRN_VISITED + 2], dx
    mov al, bl                  ; (21.14) the system arrived in: its facts
    call fa_stamp
    mov byte [RN_LANE + RRLN_GEN], 0
    call ne_lane                ; (23.5.4) the gate arrived THROUGH: its roll
    mov ax, FEVT_SYSREC             ; EVT_SYSREC: SHL's F9 writes the record
    jmp nv_ring0

; nv_strand - THE STRANDED TEST at the arrival (rrnav.stranded, 18.20.1):
; the tanks counting, the record STAMPED with the lanes the run has bought
; at each station (fu_stamp, 19.18.10: RR_SIMVER 37), the jump tank short of
; a lane, and no station of the system arrived in still HAS jump fuel
; (fu_sys; the home node's first station's stock NV_JHOME): NVF_STRAND, by
; which SHL's next frame ends the run. Clobbers AX BX CX DX SI
nv_strand:
    test byte [NV + NVB_FLAGS], NVF_FUEL
    jz .x
    mov al, [NV + NVB_LANE]
    call fu_stamp
    cmp byte [NV + NVB_JFUEL], NV_LANE_FUEL
    jae .x
    xor dl, dl
    mov al, [NV + NVB_LANE]
    cmp al, [NV + NVB_HNODE]
    jne .h
    inc dx
.h:
    call fu_sys
    jc .x
    or byte [NV + NVB_FLAGS], NVF_STRAND
.x:
    ret

; =============================================================================
; THE COROUTINE (18.20): the destination's generation (rg_node, 341k-980k
; cycles) spread over the lane's ticks. nv_gstep runs a SLICE - NV_GSLICE
; of the generator's rg_yield calls - and rg_yield, the slice spent, copies
; the generator's stack (SS, from SP to the slice's base) into run_work and
; returns to nv_gstep's caller; the next slice copies it back under that
; tick's SP and returns into the generator where it stood. The generator
; keeps nothing in BP, DS or ES (DS = STATE, ES = ours at every rg_yield),
; holds no pointer INTO the stack and makes no far call, so its frames
; are the same bytes at any SP - and no segment is computed (kern_mega)
; =============================================================================

; nv_gstep - a slice (RRLN_GEN 0: begin, 1: go on, 2: made - nothing).
; DS = STATE, ES = ours. Clobbers all but DS ES BP
nv_gstep:
    mov al, [RN_LANE + RRLN_GEN]
    cmp al, 1
    ja .x
    mov [RW_SP], sp
    mov word [RW_BUD], NV_GSLICE
    mov bx, [NV + NVB_JT]
    shl bx, 1
    cmp bx, [NV + NVB_JN]
    jb .b
    mov word [RW_BUD], NV_GSLICE2
.b:
    mov byte [RN_LANE + RRLN_ON], 1
    cmp al, 1
    je .res
    mov byte [RN_LANE + RRLN_GEN], 1
    mov dl, [NV + NVB_LANE]
    call rg_node
    mov byte [RN_LANE + RRLN_ON], 0 ; MADE (a resumed slice returns here too,
    mov byte [RN_LANE + RRLN_GEN], 2    ; its base the resuming tick's)
.x:
    ret
.res:
    mov cx, [RW_N]
    sub sp, cx
    mov di, sp
    mov si, RW_STK
    shr cx, 1
    cld
.c:
    lodsw
    mov [ss:di], ax
    inc di
    inc di
    loop .c
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    popf
    ret                             ; ...into rg_yield's caller

; rg_yield - the generator's yield point: outside a slice nothing; in one,
; a call off its budget, and at the budget's end the slice ends (above).
; Keeps every register
rg_yield:
    ; STKBALANCE-OK: a coroutine's yield - at a slice's end it saves the
    ; generator's frames and its own pushes to run_work and returns from
    ; nv_gstep's base SP (RW_SP); nv_gstep's .res puts them back (18.20)
    cmp byte [RN_LANE + RRLN_ON], 0
    jne .on
    ret
.on:
    dec word [RW_BUD]
    jz .y
    ret
.y:
    pushf
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov cx, [RW_SP]
    sub cx, sp
    cmp cx, RW_MAX
    ja .no
    mov [RW_N], cx
    mov si, sp
    mov di, RW_STK
    shr cx, 1
.c:
    mov ax, [ss:si]
    mov [di], ax
    inc si
    inc si
    inc di
    inc di
    loop .c
    mov byte [RN_LANE + RRLN_ON], 0
    mov sp, [RW_SP]
    ret                             ; ...out of nv_gstep
.no:                                ; (too deep to keep: the next call yields)
    mov word [RW_BUD], 1
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    popf
    ret

; =============================================================================
; FRAME - LANE: the TUNNEL (rrgal.lane_packet, W1c): no object, no
; backdrop, R3D's dust at RG_LANE_MOVE, and up to RG_LANE_SQ squares nested
; on a bending line with the glare at its end - written straight into the
; packet's marker list (eight: NP_MK holds six). It touches no NP scratch
; the generator keeps between slices (NP + 80 .. 383). ES = ours
; =============================================================================
nv_flane:
    mov bl, [es:G(RRG_FMT)]         ; the bend by adapter: (ax, ay)
    shr bl, 1
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [es:rg_lbend + bx]
    mov [NP_W1], ax
    mov ax, [es:rg_lbend + bx + 2]
    mov [NP_W2], ax
    mov ax, [NV + NVB_JN]           ; env = min(256, ((jn - jt) << 10) // jn)
    sub ax, [NV + NVB_JT]
    jae .e0
    xor ax, ax
.e0:
    mov dx, 1024
    mul dx
    div word [NV + NVB_JN]
    cmp ax, 256
    jbe .e1
    mov ax, 256
.e1:
    mov [NP_W3], ax
    mov ax, [NV + NVB_JT]           ; a = (40 + (jt LANE_TURN >> 1)) & 255
    mov dx, RG_LANE_TURN
    mul dx
    shr ax, 1
    add ax, 40
    xor ah, ah
    shl ax, 1
    shl ax, 1
    push ax
    sub ax, 256                     ; bx = (((sin a) ax >> 14) env) >> 8
    and ax, 1023
    call nv_lcos
    imul word [NP_W1]
    call nv_sar14
    imul word [NP_W3]
    mov al, ah
    cbw
    mov [NP_W4], ax
    pop ax                          ; by = (((cos a) ay >> 14) env) >> 8
    call nv_lcos
    imul word [NP_W2]
    call nv_sar14
    imul word [NP_W3]
    mov al, ah
    cbw
    mov [NP_W2], ax
    mov ax, [NP_VH]                 ; hmax = h / 2 - 2
    shr ax, 1
    sub ax, 2
    mov [NP_W1], ax
    call nv_pkflg               ; THE PACKET (nv_fjump's head)
    mov es, [es:rr_ctx + RRC_SCENE]
    mov [es:RRSC_FLAGS], ah
    inc word [es:RRSC_SEQ]
    mov word [es:RRSC_LIGHT], NV_LIGHT0
    mov word [es:RRSC_LIGHT + 2], NV_LIGHT1
    mov word [es:RRSC_LIGHT + 4], NV_LIGHT2
    xor ax, ax
    mov [es:RRSC_NOBJ], al
    mov [es:RRSC_BD + RRSB_KIND], ax    ; (and NBLOB)
    mov byte [es:RRSC_NDUST], RG_LANE_NDUST
    mov [es:RRSC_NLINE], al
    mov [es:RRSC_YAW], ax
    mov [es:RRSC_PITCH], ax
    mov [es:RRSC_ROLL], ax
    mov [es:RRSC_FLASH], ax
    mov [es:RRSC_NMARK], al
    mov word [es:RRSC_MOVE], RG_LANE_MOVE
    mov [es:RRSNX + RRSNX_FLAGS], al    ; (no streak)
    mov [es:RRSNX + RRSNX_SUBX], ax
    mov [es:RRSNX + RRSNX_SUBW], ax
    mov di, RRSNX + RRSNX_MARK
    xor si, si                      ; s, nearest first
.sq:
    mov ax, [NV + NVB_JT]           ; THE MOUTH (18.25): no square born after
    mov cl, 4                       ; the (jn >> 4)th - s + (jt >> 4) under
    shr ax, cl                      ; jn >> 4, so the last ones pass the ship
    add ax, si                      ; by the lane's end
    cmp ax, RG_LANE_SQ - 1          ; THE ENTRANCE (18.25.5): none before
    jb .nx                          ; the far one of the lane's first tick
    mov dx, [NV + NVB_JN]
    shr dx, cl
    cmp ax, dx
    jae .nx
    mov ax, si                      ; u = ((s + 1) << 8) - ((jt 16) & 255)
    inc ax
    mov ah, al
    xor al, al
    mov bl, [NV + NVB_JT]
    mov cl, 4
    shl bl, cl
    xor bh, bh
    sub ax, bx
    mov bx, ax
    mov ax, RG_LANE_FARH            ; half = FARH // u
    xor dx, dx
    div bx
    mov dx, [NP_W1]
    cmp ax, dx
    ja .nx
    cmp ax, 2
    jb .nx
    mov [es:di + 4], al
    mov byte [es:di + 5], NV_MKSQUARE
    mov byte [es:di + 7], 0
    mov cx, dx                      ; far = ((hmax - half) << 8) // hmax, squared
    sub dx, ax
    mov ah, dl
    xor al, al
    xor dx, dx
    div cx
    mul ax
    mov al, ah
    xor ah, ah
    mov cx, ax
    mov ax, [NP_W4]                 ; x = w / 2 + (bx far >> 8)
    imul cx
    mov al, ah
    cbw
    mov bx, [NP_VW]
    shr bx, 1
    add ax, bx
    mov [es:di], ax
    mov ax, [NP_W2]                 ; y = h / 2 + (by far >> 8)
    imul cx
    mov al, ah
    cbw
    mov bx, [NP_VH]
    shr bx, 1
    add ax, bx
    mov [es:di + 2], ax
    mov ax, [NV + NVB_JT]           ; its ink by (s + (jt >> 4)) & 1
    mov cl, 4
    shr ax, cl
    add ax, si
    mov bl, RG_LANE_INK
    test al, 1
    jz .ik
    mov bl, RG_LANE_INK2
.ik:
    mov [es:di + 6], bl
    add di, RRSNM_SIZE
.nx:
    inc si
    cmp si, RG_LANE_SQ
    jb .sq
    mov ax, [NP_W4]                 ; the glare at the line's end
    mov bx, [NP_VW]
    shr bx, 1
    add ax, bx
    mov [es:di], ax
    mov ax, [NP_W2]
    mov bx, [NP_VH]
    shr bx, 1
    add ax, bx
    mov [es:di + 2], ax
    mov word [es:di + 4], 1 | (NV_MKGLARE << 8)
    mov word [es:di + 6], NV_INKGLARE
    add di, RRSNM_SIZE
    sub di, RRSNX + RRSNX_MARK
    mov cl, 3
    shr di, cl
    mov ax, di
    mov [es:RRSNX + RRSNX_NMARK], al
    ret

; nv_lcos - AX = 0..1023 of a turn -> AX = its cosine s2.14 (rrgal.lane_cos:
; nv_cos's half turn, folded). ES = ours. Clobbers BX
nv_lcos:
    cmp ax, 512
    jbe .c
    neg ax
    add ax, 1024
.c:
    jmp nv_cos

; nv_lnote - the lane's line: LANE TO <the node's name> (key 0040h). DS:DI
; -> NP_TXT, ES = ours
nv_lnote:
    mov si, rg_slane
    call nv_scopy
    mov al, [NV + NVB_LANE]
    call g_nmp
    mov si, ax
    mov cx, 8
.l:
    mov al, [si]
    or al, al
    jz .x
    mov [di], al
    inc si
    inc di
    loop .l
.x:
    mov byte [NP_TXT + RRSI_NOTEN - 1], 0
    ret
