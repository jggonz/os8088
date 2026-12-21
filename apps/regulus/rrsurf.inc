; =============================================================================
; os8088 - apps/regulus/rrsurf.inc - WHICH PLANETS ARE SETTLED (REGULUS-SPEC
; 28.12.2, wave C1; rrship.settled): a PLANET with IA_LAND, in a node with a
; market, under SETTLE_ODDS by its class - derived, no save byte. SHARED
; SOURCE: NAV (the LAND offer, the place class) and STN (the surface record)
; each include it once; SCR (the landing) far-calls NAV's through its state
; rows (rrnavx.inc, REGULUS-SPEC 17.21.2). Its numbers are rrsurft.inc's.
; =============================================================================
%ifndef RRSURF_IN
%define RRSURF_IN

; sf_settled - BL = a POI of HERE (RRST_SYS), ES = STATE -> CF=1 a SETTLED
; planet. Keeps all but the flags
sf_settled:
    push ax
    push bx
    push cx
    push dx
    push si
    xor bh, bh
    mov si, bx
    mov cl, 4
    shl si, cl
    cmp byte [es:RRST_SYS + 16 + si + 5], SF_KPLANET
    jne .no
    cmp byte [es:RRST_SYS + 16 + si + 12], SF_IALAND
    jne .no
    mov ax, [es:RRST_SYS + 16 + si + 6]     ; its radius: its class's odds
    mov ch, SF_ODDR
    cmp ax, SF_RWORLD
    jb .od
    mov ch, SF_ODDW
    cmp ax, SF_RGIANT
    jae .no
.od:
    push bx                     ; THE NODE HAS A MARKET: one of the record's
    xor bx, bx                  ; first three stations - the home's first, a
    xor cl, cl                  ; YARD (the market key's bit), or its record's
.st:                            ; fourth draw under SF_ODMKT
    cmp bl, [es:RRST_SYS + 3]
    jae .nm
    cmp cl, 3
    jae .nm
    mov si, bx
    shl si, 1
    shl si, 1
    shl si, 1
    shl si, 1
    cmp byte [es:RRST_SYS + 16 + si + 5], SF_KSTATION
    jne .sn
    mov al, [es:RRST_RUN + RRRN_NODE]
    or cl, cl
    jnz .yd
    cmp al, [es:RRST_RUN + RRRN_GAL + 1]
    je .mk
.yd:
    xor ah, ah
    mov si, ax
    shl si, 1
    mov ax, 1000h
    shl ax, cl
    test [es:RRST_RUN + RRRN_MKEY + si], ax
    jnz .mk
    mov ax, bx
    call sf_mix
    call sf_lcg
    call sf_lcg
    call sf_lcg
    call sf_lcg
    cmp ah, SF_ODMKT
    jb .mk
    inc cl
.sn:
    inc bx
    jmp short .st
.nm:
    pop bx
    jmp short .no
.mk:
    pop bx
    mov ax, bx                  ; hi(mix(sysseed, poi ^ 'ST')) < the odds
    xor ax, SF_SALT
    call sf_mix
    cmp ah, ch
    jae .no
    stc
    jmp short .x
.no:
    clc
.x:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; sf_mix - AX = b -> AX = rrgal.mix(the system's seed, b). Clobbers DX
sf_mix:
    mov dx, 40503
    mul dx
    xor ax, [es:RRST_SYS + 10]
    call sf_lcg
    call sf_lcg
;   (falls into sf_lcg)
; sf_lcg - AX = a seed -> AX the next. Clobbers DX
sf_lcg:
    mov dx, 25173
    mul dx
    add ax, 13849
    ret

%endif
