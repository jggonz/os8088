; =============================================================================
; os8088 - apps/regulus/rrnavm.inc - the ARITHMETIC NAV and its SCREENS share:
; rrnav.py's integer helpers, a POI's record and class, the jump's stop point
; and its ease, the zones, a number in decimal. %included by NAV (rrnav.asm,
; slot M2), whole; its screens (rrscr.asm, slot M3: the map's range, jump
; time and risk, a scan's range and danger) far-call NAV's copy through
; rrnavx.inc's thunks (REGULUS-SPEC 3 rule 2, 17.21.1, RR_ABI 145) and
; assemble here only what a crossing would cost more than (NVM_SCR: nv_poi,
; nv_lmdl, nv_sar14, nv_sdec, nv_jmin - pure, a few bytes each, and
; called with DS and ES as each site has them; nv_isqrt and nv_sq3 were of
; them until the release size pass - nv_rng3's state row now). DS = STATE and ES = the
; module whose tables are read (nv_kclass, nv_cosq, nv_ease: NAV's, inside
; NAV or through an export's row) unless a routine says else
; =============================================================================

; nv_poi - BX = a POI index -> SI -> its record (STATE). Keeps all but SI.
; nv_poib: BL's (BH zeroed); nv_poik: and AL = its kind; nv_poibk: both -
; NAV's, for its 26 callers' xor bh, bh and mov al, [si + 5] (size pass)
%ifndef NVM_SCR
nv_poibk:
    xor bh, bh
nv_poik:
    call nv_poi
    mov al, [si + 5]
    ret
nv_poib:
    xor bh, bh
%endif
nv_poi:
    push cx
    mov si, bx
    mov cl, 4
    shl si, cl
    add si, SYP
    pop cx
    ret

; nv_jmin - AX = the jump's FIRST DECISION TICK (RR_SIMVER 83, REGULUS-SPEC
; 17.8.5; rrnav.jump_min): max(SEG_TICKS, (jn x DROP_MIN8) >> 3). No drop-out
; before it - the interception's decision points are it and every SEG_TICKS
; after (nv_t_jump, the map's RISK), a SHORT's stand-off reached earlier fires
; at it (ne_stand). Both modules' (the map's RISK: 21 bytes, no crossing).
; DS = STATE. Clobbers CX DX
nv_jmin:
    mov ax, [NV + NVB_JN]
    mov cx, NV_DROP_MIN8
    mul cx
    mov cl, 3
    shr ax, cl
    cmp ax, NV_SEG_TICKS
    jae .r
    mov ax, NV_SEG_TICKS
.r:
    ret

%ifndef NVM_SCR                ; (NAV's alone, or its export: 17.21.1)
; nv_fsalvq - THE SALVAGE KEY's FIELD (REGULUS-SPEC 12.10.9, 12.10.10.1;
; rrship.salv_pick): in a run, the first debris FIELD with salvage left
; (TF_SALV) decides - in contact AL = ENEMY NEAR; the ship inside its REACH
; (trange < trad << 4 + tage >> 2: the radius it is drawn with) with a load's
; animation running AL = 0, at or over the docking speed AL = TOO FAST, else
; CF=0: SI -> it, DL = it + 1; outside the reach AL = TOO FAR, unless a later
; field decides; none: AL = NOTHING TO TAKE. CF=1 with every refusal. NAV's
; line offers the take, SCR's R takes it or says why. DS = STATE. Clobbers
; AX CX
nv_fsalvq:
    mov al, NVRF_NOSALV
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .no
    mov si, FS_thing
    mov dl, 1
.f:
    cmp byte [si + FST_tkind], FTK_FIELD
    jne .n
    test byte [si + FST_tflags], FTF_SALV
    jz .n
    mov al, NVRF_SENEMY
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jnz .no
    mov al, [si + FST_tage]     ; the reach, a byte (rrsim's emit asserts
    mov cl, FFD_DRIFT           ; it): tage >> FD_DRIFT + trad << 4
    shr al, cl
    mov ch, [si + FST_trad]
    mov cl, 4
    shl ch, cl
    add al, ch
    xor ah, ah
    cmp [si + FST_trange], ax
    mov al, NVRF_SFAR
    jae .n
    xor al, al                  ; (a load's animation: nothing)
    test byte [si + FST_tflags], FTF_ANIM
    jnz .no
    mov al, NVRF_SFAST
    mov cx, [FS_pspeed]
    or cx, cx                   ; |speed|
    jns .sp
    neg cx
.sp:
    cmp cx, NV_DOCK_SPEED
    jae .no
    clc
    ret
.n:
    add si, FST_SIZE
    inc dl
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .f
.no:
    stc
    ret

; nv_pworked - AL = a POI: CF=1 when its action is the SALVAGE KEY's
; (IA_SALVAGE: a wreck, a belt) and, in a run, its run record says WORKED
; (rrship.work_take; rrstnrec.inc's sr_find). DS = STATE. Keeps AX;
; clobbers BX SI DI
nv_pworked:
    mov bl, al
    call nv_poib
    cmp byte [si + 12], NV_IA_SALVAGE
    jne .no
    test byte [si + 9], 15      ; (RR_ABI 116, 22.16.2) A SITE: worked when
    jz .pl                      ; it is SPENT, never by a run record
    test byte [si + 9], SIF_SPENT
    jz .no
    stc
    ret
.pl:
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .no
    push es
    push ax
    push ds
    pop es
    mov ah, al
    mov al, [RRST_RUN + RRRN_NODE]
    call sr_find
    cmc                         ; (no record: CF=0, not worked)
    jnc .n2
    test byte [es:di], RRFS_WORKED  ; (CF=0)
    jz .n2
    stc
.n2:
    pop ax
    pop es
    ret
.no:
    clc
    ret

; nv_pskim - AL = a POI: CF=1 when it is a GAS GIANT (REGULUS-SPEC 27.12;
; rrship.is_giant: a planet of radius NV_GIANTR or more) and a run is flown -
; AH = the PASSES LEFT there this run (SKIM_PASSES + the place key's bits
; 10-11, less its run record's low nibble), 0 when it is skimmed DRY
; (RRFS_WORKED); DL = a pass's units (SKIM_U + the key's bits 8-9) - the key
; rrgal.mix(the system's seed, the POI), rrship.work_key's; CF=0 else. NAV's
; offer (R:SKIM <name>), SCR's pass (nv_kskim) and the scan's line
; (nv_lskim) - an export (rrnavx.inc). DS = STATE. Keeps AL; clobbers BX CX
; DX SI DI
nv_pskim:
    cmp al, 0FFh
    je .no
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .no
    mov bl, al
    call nv_poib
    cmp byte [si + 5], NVK_PLANET
    jne .no
    cmp word [si + 6], NV_GIANTR
    jb .no
    push es
    push ax
    mov ax, [SY + 10]
    call g_mix                  ; AX = the key
    mov dl, ah                  ; DL = the units
    and dl, 3
    add dl, NV_SKIMU
    mov dh, ah                  ; DH = the limit
    shr dh, 1
    shr dh, 1
    and dh, 3
    add dh, NV_SKIMP
    pop ax
    push ds
    pop es
    mov ah, al
    mov al, [RRST_RUN + RRRN_NODE]
    call sr_find                ; (keeps AX DX)
    mov al, ah
    mov ah, dh                  ; (no record: none skimmed)
    jc .y
    mov ch, [es:di + 1]
    and ch, 15
    sub ah, ch
    test byte [es:di], RRFS_WORKED
    jz .y
    mov ah, 0
.y:
    pop es
    stc
    ret
.no:
    clc
    ret

%endif
; nv_lmdl - AL = a POI's model -> AL = the model drawn (rrnav.local_model): a
; prop of 16..NV_MDLMAX or NV_MDLLATE..NV_MDLLAST (17.1.2), else the
; station (a hull is no local object). Keeps all but the flags
nv_lmdl:
    cmp al, NV_MDLMAX
    jbe .x
    cmp al, NV_MDLLATE
    jb .s
    cmp al, NV_MDLLAST
    jbe .x
.s:
    mov al, RRMDL_STATION
.x:
    ret

%ifndef NVM_SCR                ; (NAV's alone, or its export: 17.21.1)
; nv_class - AL = a kind -> ZF=1 when it is a BODY (CL_BODY). ES = ours.
; Keeps all but the flags
nv_class:
    push bx
    mov bl, al
    xor bh, bh
    cmp byte [es:nv_kclass + bx], NV_CL_BODY
    pop bx
    ret

; nv_rng3 - SI -> 3 dw (the caller's DS) -> AX = floor(sqrt(the sum of their
; squares)): nv_sq3, then nv_isqrt. Clobbers BX CX DX SI DI. NAV's, and SCR's
; through a STATE ROW (rrnavx.inc, the release size pass: the two routines
; were SCR's source too, 104 bytes held twice): it reads the caller's three
; words and nothing of NAV's. nv_rng3e is SCR's name for its thunk through
; ES (DS = STATE there); the same routine wherever this file is whole
nv_rng3e:
nv_rng3:
    call nv_sq3
;   (falls into nv_isqrt)
; nv_isqrt - DX:AX = n (u32) -> AX = floor(sqrt(n)). Clobbers BX CX DX SI DI.
; NEWTON FROM ABOVE (N8, REGULUS-SPEC 17.9.4): x0 = 2^ceil(bits/2) >= sqrt(n),
; then x = (x + n/x) / 2 while it falls - floor(sqrt(n)) exactly, in at most
; six DIVs (~1.2k cycles on the 8088 against the 16-round bit loop's ~4.6k;
; checked against every square's neighbours and 300,000 random n). A DIV
; cannot overflow: x >= floor(sqrt(n)) keeps n's high word under x, but for
; n's high word 0FFFEh and up, answered directly
nv_isqrt:
    cmp dx, 0FFFEh
    jb .go
    mov bx, 0FFFFh
    ja .r
    or ax, ax
    jnz .r
    dec bx                      ; 0FFFE0000h: 65534
.r:
    mov ax, bx
    ret
.go:
    mov si, ax
    mov di, dx
    xor cx, cx                  ; CX = n's bits
    mov bx, dx
    or bx, bx
    jz .lo
    mov cl, 16
    jmp short .cnt
.lo:
    mov bx, ax
    or bx, bx
    jz .r                       ; 0: 0
.cnt:
    inc cx
    shr bx, 1
    jnz .cnt
    inc cx
    shr cx, 1                   ; ceil(bits / 2)
    mov bx, 1
    shl bx, cl
    jnz .n
    dec bx                      ; (2^16: 0FFFFh)
.n:
    mov ax, si
    mov dx, di
    div bx
    add ax, bx
    rcr ax, 1                   ; (x + n/x) / 2, the 17th bit kept
    cmp ax, bx
    jae .x
    mov bx, ax
    jmp short .n
.x:
    mov ax, bx
    ret

; nv_sq3 - SI -> 3 dw -> DX:AX = the sum of their squares (u32). Clobbers
; BX CX
nv_sq3:
    mov ax, [si]
    imul ax
    mov bx, ax
    mov cx, dx
    mov ax, [si + 2]
    imul ax
    add bx, ax
    adc cx, dx
    mov ax, [si + 4]
    imul ax
    add ax, bx
    adc dx, cx
    ret

; nv_dot - SI, DI -> 3 dw each -> AX = (a . b) >> 14 (dot14). Clobbers BX
; CX DX
nv_dot:
    mov ax, [si]
    imul word [di]
    mov bx, ax
    mov cx, dx
    mov ax, [si + 2]
    imul word [di + 2]
    add bx, ax
    adc cx, dx
    mov ax, [si + 4]
    imul word [di + 4]
    add ax, bx
    adc dx, cx
%endif
nv_sar14:                       ; DX:AX >> 14 (floor) -> AX
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov ax, dx
    ret

%ifndef NVM_SCR                ; (NAV's alone, or its export: 17.21.1)
; nv_pdv / nv_pdu / nv_pdr - SI -> a POI, BX -> a P (3 dw): NP_V / NP_U / NP_R = the POI's
; place less it (z << NV_ZSH). Clobbers AX CL. Once, for its four callers
; (size pass)
nv_pdr:
    push di
    mov di, NP_R
    jmp short nv_pdv.go
nv_pdu:
    push di
    mov di, NP_U
    jmp short nv_pdv.go
nv_pdv:
    push di
    mov di, NP_V
.go:
    mov ax, [si]
    sub ax, [bx]
    mov [di], ax
    mov ax, [si + 2]
    sub ax, [bx + 2]
    mov [di + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    sub ax, [bx + 4]
    mov [di + 4], ax
    pop di
    ret

; nv_easef - AX = an index (above 256 taken as 256) -> AX = EASE[AX]. ES =
; ours. Clobbers BX. nv_ease holds the first half (0..128); the rest is
; min(65535, 65536 - EASE[256 - i]), the table being odd about its middle.
; nv_easet: AX = t -> EASE[min((t << 8) / jn, 256)] (clobbers DX too)
nv_easet:
    mov dl, ah
    xor dh, dh
    mov ah, al
    xor al, al
    div word [NV + NVB_JN]
nv_easef:
    cmp ax, 256
    jbe .c
    mov ax, 256
.c:
    cmp ax, 128
    jbe .l
    neg ax
    add ax, 256
    call .l
    neg ax                      ; 65536 - e, and 65535 where e is 0
    jnz .r
    dec ax
.r:
    ret
.l:
    mov bx, ax
    shl bx, 1
    mov ax, [es:nv_ease + bx]
    ret

; nv_cos - AX = an angle 0..512 in 1/1024 turn -> AX = cos10, s2.14. ES =
; ours. Clobbers BX
nv_cos:
    cmp ax, 256
    jbe .q
    neg ax
    add ax, 512
    call .q
    neg ax
    ret
; .q - AX = 0..256: nv_cosq's run AX >> 3 (5 bytes: its first value, its
; first step down, the steps' changes 2 bits each biased by one), walked
; AX & 7 steps (rrnav.cos_runs) - at most seven, ~50 cycles a step
.q:
    push cx
    push dx
    push si
    mov si, ax
    mov cl, 3
    shr si, cl
    mov bx, si
    shl si, 1
    shl si, 1
    add si, bx                  ; 5k
    and ax, 7
    xchg cx, ax                 ; CX = the steps
    mov dx, [es:nv_cosq + si]   ; v
    mov al, [es:nv_cosq + si + 2]
    cbw                         ; d (under 128)
    mov si, [es:nv_cosq + si + 3]
    jcxz .x
.l:
    sub dx, ax                  ; v -= d; d += change
    mov bx, si
    and bx, 3
    dec bx
    add ax, bx
    shr si, 1
    shr si, 1
    loop .l
.x:
    xchg ax, dx
    pop si
    pop dx
    pop cx
    ret

; nv_stop - BX = the destination: the block's Ps and jn from P0 (stop_point)
nv_stop:
    call nv_poi
    push si
    mov bx, NV + NVB_P0         ; v = B - P0
    call nv_pdv
    mov si, NP_V
    call nv_sq3
    call nv_isqrt
    mov [NP_W1], ax             ; L
    mov [NP_W2], ax             ; run
    pop si
    mov al, [si + 5]
    call nv_class
    jnz .loc
    mov cx, NV_T_SUN_NEAR       ; short of a body, where its disc is at the
    cmp al, NVK_SUN             ; close-up ceiling
    je .c
    mov cx, NV_T_PLANET_NEAR
    cmp al, NVK_PLANET
    je .c
    mov cx, 4096
.c:
    mov ax, [si + 6]
    mov bx, 4096
    mul bx
    div cx
    inc ax                      ; stand
    mov bx, [NP_W1]
    sub bx, ax
    jae .r
    xor bx, bx
.r:
    mov [NP_W2], bx
.loc:
    mov bx, [NP_W1]             ; max(L, 1)
    or bx, bx
    jnz .l1
    inc bx
.l1:
    xor si, si
.p:
    mov ax, [NP_V + si]         ; Ps = P0 + trunc(v run / L)
    mov cx, ax
    or ax, ax
    jns .p1
    neg ax
.p1:
    mul word [NP_W2]
    div bx
    or cx, cx
    jns .p2
    neg ax
.p2:
    add ax, [NV + NVB_P0 + si]
    mov [NV + NVB_PS + si], ax
    inc si
    inc si
    cmp si, 6
    jb .p
    mov ax, [NP_W2]             ; n = clamp(JT_MIN + (run >> JT_SH))
    mov cl, NV_JT_SH
    shr ax, cl
    add ax, NV_JT_MIN
    cmp ax, NV_JT_MAX
    jbe .n
    mov ax, NV_JT_MAX
.n:
    mov [NV + NVB_JN], ax
    ret

; nv_jpos - the block's P at jt of jn along the ease (jump_pos)
nv_jpos:
    mov ax, [NV + NVB_JT]       ; f = EASE[min((t << 8) / n, 256)]
    call nv_easet
    shr ax, 1
    mov [NP_W1], ax             ; f >> 1
    xor si, si
.c:
    mov ax, [NV + NVB_PS + si]  ; P = P0 + (((Ps - P0) (f >> 1)) >> 15)
    sub ax, [NV + NVB_P0 + si]
    imul word [NP_W1]
    shl ax, 1
    rcl dx, 1
    add dx, [NV + NVB_P0 + si]
    mov [NV + NVB_P + si], dx
    inc si
    inc si
    cmp si, 6
    jb .c
    ret

; nv_zone - the zone at the point NP_R (x, y: zone_of on x and y only, the
; first that holds it) -> AL = its danger, AH = its table, DL = its index; the
; system's own when none (DL = 0FFh: a POI's zone byte, 17.2, rrgen 18.4)
nv_zone:
    mov al, [SY + 3]
    mov ah, 16
    mul ah
    add ax, SYP
    mov si, ax                  ; SI -> the first zone
    mov cl, [SY + 4]
    xor ch, ch
    jcxz .none
.z:
    push cx
    push si
    mov al, [si]
    and al, 15
    cmp al, 1
    jb .disc
    je .ring
    call nv_zlane
    jmp short .t
.disc:
    call nv_zdisc
    jmp short .t
.ring:
    call nv_zring
.t:
    pop si
    pop cx
    jnc .hit
    add si, 8
    loop .z
.none:
    mov dl, 0FFh
    mov al, [SY + 7]
    mov ah, [SY + 8]
    ret
.hit:
    mov dl, [SY + 4]            ; (CX counted the zones down from this one)
    sub dl, cl
    mov ah, [si]
    mov cl, 4
    shr ah, cl
    ret

; nv_zodds - nv_zone, the danger under the fit's ODDS (RR_SIMVER 50,
; REGULUS-SPEC 12.7.12; rrnav.odds_danger): AL x ([NVB_ODDS] & 3Fh) / 16,
; at most 255, a 0 there leaving it (no WARHORN, no HUSH); then (RR_SIMVER
; 56, 20.16.1) the byte's bit 7, A TRACKER on the hull: x5/4, at most 255.
; (Bit 6, RR_SIMVER 57, is the PILGRIM's slip, 17.8.3: no factor.)
; AH, DL as nv_zone's. DS = STATE. Clobbers CX
nv_zodds:
    call nv_zone
    mov ch, ah
    mov cl, [NV + NVB_ODDS]
    and cl, 3Fh
    jz .t
    mul cl                      ; AX = the danger x m
    mov cl, 4
    shr ax, cl
    call .cap
.t:
    test byte [NV + NVB_ODDS], 80h
    jz .k
    mov cl, 5                   ; (20.16.1) THE TRACKER: x5/4
    mul cl
    shr ax, 1
    shr ax, 1
    call .cap
.k:
    mov ah, ch
    ret
.cap:
    or ah, ah
    jz .x
    mov al, 255
.x:
    ret
; each: SI -> the zone -> CF=0 and AL = its danger when it holds P
nv_zdisc:
    mov ax, [NP_R]        ; dx = P.x - cx: |dx| <= r, |dy| <= r
    sub ax, [si + 1]
    jns .a
    neg ax
.a:
    cmp ax, [si + 5]
    ja .no
    mov bx, ax
    mov ax, [NP_R + 2]
    sub ax, [si + 3]
    jns .b
    neg ax
.b:
    cmp ax, [si + 5]
    ja .no
    mul ax                      ; dx^2 + dy^2 <= r^2
    mov cx, ax
    mov di, dx
    mov ax, bx
    mul ax
    add cx, ax
    adc di, dx
    mov ax, [si + 5]
    mul ax
    cmp di, dx
    ja .no
    jb .y
    cmp cx, ax
    ja .no
.y:
    mov al, [si + 7]
    clc
    ret
.no:
    stc
    ret
nv_zring:
    mov bl, [si + 1]            ; r0 <= isqrt(dx^2 + dy^2) <= r1, round a POI
    xor bh, bh
    push si
    call nv_poi
    mov ax, [NP_R]
    sub ax, [si]
    mov [NP_V], ax
    mov ax, [NP_R + 2]
    sub ax, [si + 2]
    mov [NP_V + 2], ax
    mov word [NP_V + 4], 0
    mov si, NP_V
    call nv_sq3                 ; n = DX:AX: r0^2 <= n < (r1 + 1)^2, the same
    pop si                      ; test without the root (r1 < 65535)
    mov bx, ax
    mov cx, dx
    mov ax, [si + 2]
    mul ax
    cmp dx, cx
    ja nv_zdisc.no
    jb .a
    cmp ax, bx
    ja nv_zdisc.no
.a:
    mov ax, [si + 4]
    inc ax
    mul ax
    cmp cx, dx
    ja nv_zdisc.no
    jb .y
    cmp bx, ax
    jae nv_zdisc.no
.y:
    mov al, [si + 6]
    clc
    ret
nv_zlane:
    push si                     ; between POIs a and b: 0 <= along <= ll and
    mov bl, [si + 1]            ; across <= half width, as products (no
    call nv_poib             ; divide: floor(S / ll) <= ll is S < ll (ll ; + 1))
    mov ax, [NP_R]
    sub ax, [si]
    mov [NP_V], ax              ; px
    mov ax, [NP_R + 2]
    sub ax, [si + 2]
    mov [NP_V + 2], ax          ; py
    mov ax, [si]
    mov dx, [si + 2]
    pop si
    push si
    mov bl, [si + 2]
    push ax
    push dx
    call nv_poi
    pop dx
    pop ax
    neg ax
    add ax, [si]
    mov [NP_U], ax              ; ax = b.x - a.x
    neg dx
    add dx, [si + 2]
    mov [NP_U + 2], dx          ; ay
    mov word [NP_U + 4], 0
    mov si, NP_U
    call nv_sq3
    call nv_isqrt
    or ax, ax
    jnz .l
    inc ax
.l:
    mov [NP_W4], ax             ; ll
    mov si, NP_V                ; S = px ax + py ay
    mov di, NP_U
    mov ax, [si]
    imul word [di]
    mov bx, ax
    mov cx, dx
    mov ax, [si + 2]
    imul word [di + 2]
    add ax, bx
    adc dx, cx
    or dx, dx
    js .no                      ; S < 0
    mov bx, ax
    mov cx, dx
    mov ax, [NP_W4]
    mov dx, ax
    inc dx
    mul dx                      ; ll (ll + 1)
    cmp cx, dx
    ja .no
    jb .c
    cmp bx, ax
    jae .no
.c:
    mov ax, [si]                ; X = px ay - py ax
    imul word [di + 2]
    mov bx, ax
    mov cx, dx
    mov ax, [si + 2]
    imul word [di]
    sub bx, ax
    sbb cx, dx
    jns .p
    neg cx
    neg bx
    sbb cx, 0
.p:
    pop si
    push si
    mov ax, [si + 4]
    inc ax
    mul word [NP_W4]            ; ll (hw + 1)
    cmp cx, dx
    ja .no
    jb .y
    cmp bx, ax
    jae .no
.y:
    pop si
    mov al, [si + 6]
    clc
    ret
.no:
    pop si
    stc
    ret

%endif
; nv_sdec - AX (< 10000) in decimal at DS:DI, no leading zeros
nv_sdec:
    xor cx, cx
    mov bx, 10
.d:
    ; STKBALANCE-LOOP: one digit pushed a turn and the second loop pops them; the count is in CX
    xor dx, dx
    div bx
    push dx
    inc cx
    or ax, ax
    jnz .d
.o:
    pop ax
    add al, '0'
    mov [di], al
    inc di
    loop .o
    ret
