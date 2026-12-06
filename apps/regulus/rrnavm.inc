; =============================================================================
; os8088 - apps/regulus/rrnavm.inc - the ARITHMETIC NAV and its SCREENS share:
; rrnav.py's integer helpers, a POI's record and class, the jump's stop point
; and its ease, the zones, a number in decimal. %included by NAV (rrnav.asm,
; slot M2) and by its screens (rrscr.asm, slot M3, for the map's range, jump
; time and risk and a scan's range and danger): SHARED SOURCE, never a call
; between the two (REGULUS-SPEC 3, 17.21). DS = STATE and ES = the including
; module (its tables: nv_kclass, nv_cosq, nv_ease) unless a routine says else
; =============================================================================

; nv_poi - BX = a POI index -> SI -> its record (STATE). Keeps all but SI
nv_poi:
    push cx
    mov si, bx
    mov cl, 4
    shl si, cl
    add si, SYP
    pop cx
    ret

; nv_class - AL = a kind -> ZF=1 when it is a BODY (CL_BODY). ES = ours.
; Keeps all but the flags
nv_class:
    push bx
    mov bl, al
    xor bh, bh
    cmp byte [es:nv_kclass + bx], NV_CL_BODY
    pop bx
    ret

; nv_isqrt - DX:AX = n (u32) -> AX = floor(sqrt(n)). Clobbers BX CX DX SI DI
nv_isqrt:
    xor bx, bx                  ; the root
    xor si, si                  ; the remainder, SI:DI
    xor di, di
    mov cx, 16
.l:
    shl ax, 1                   ; two bits of n into the remainder
    rcl dx, 1
    rcl di, 1
    rcl si, 1
    shl ax, 1
    rcl dx, 1
    rcl di, 1
    rcl si, 1
    push cx
    push ax
    mov ax, bx                  ; t = 4 root + 1: CX:AX
    mov cx, bx
    shl ax, 1
    shl ax, 1
    or al, 1
    rol cx, 1
    rol cx, 1
    and cx, 3
    shl bx, 1
    cmp si, cx
    jb .no
    ja .yes
    cmp di, ax
    jb .no
.yes:
    sub di, ax
    sbb si, cx
    or bl, 1
.no:
    pop ax
    pop cx
    loop .l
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
nv_sar14:                       ; DX:AX >> 14 (floor) -> AX
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov ax, dx
    ret

; nv_cos - AX = an angle 0..512 in 1/1024 turn -> AX = cos10, s2.14. ES =
; ours. Clobbers BX
nv_cos:
    cmp ax, 256
    ja .h
    mov bx, ax
    shl bx, 1
    mov ax, [es:nv_cosq + bx]
    ret
.h:
    mov bx, 512
    sub bx, ax
    shl bx, 1
    mov ax, [es:nv_cosq + bx]
    neg ax
    ret

; nv_stop - BX = the destination: the block's Ps and jn from P0 (stop_point)
nv_stop:
    call nv_poi
    push si
    mov ax, [si]                ; v = B - P0
    sub ax, [NV + NVB_P0]
    mov [NP_V], ax
    mov ax, [si + 2]
    sub ax, [NV + NVB_P0 + 2]
    mov [NP_V + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    sub ax, [NV + NVB_P0 + 4]
    mov [NP_V + 4], ax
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
    mov dl, ah
    xor dh, dh
    mov ah, al
    xor al, al
    div word [NV + NVB_JN]
    cmp ax, 256
    jbe .q
    mov ax, 256
.q:
    mov bx, ax
    shl bx, 1
    mov ax, [es:nv_ease + bx]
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
    xor bh, bh                  ; divide: floor(S / ll) <= ll is S < ll (ll
    call nv_poi                 ; + 1))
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
