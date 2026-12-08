; =============================================================================
; os8088 - apps/regulus/rrfacts.inc - THE FACTS OF A SYSTEM SEEN (REGULUS-SPEC
; 21.14, RR_ABI 110): what the galaxy scan shows in place of its forecast for
; HERE and every node visited - the stations, the jump fuel, the services,
; the hazards - read off RRST_SYS while NAV is there and kept in the RUN
; block's RRRN_FACTS (saved). %included by NAV (rrnav.asm) after rrfuel.inc,
; whose fu_stock and fu_sold it uses. It EQUALS tools/rrship.py's node_facts
; and facts_put (t_regulus_galmod at NEW RUN, t_regulus_lanemod at every
; arrival; a LAUNCH from a dock calls the same routine). DS = STATE; ES =
; this module (fa_acc); the tables through CS.
; =============================================================================

; fa_stamp - AL = a node: its facts from RRST_SYS and the run's sold table
; into RRRN_FACTS. Clobbers AX BX CX DX SI DI
fa_stamp:
    mov dh, al
    xor ax, ax
    mov [es:fa_acc], ax         ; supply (stations, services), hazards
    mov [es:fa_acc + 2], al     ; jump fuel: 1 stocked, 2 still has some
    xor dl, dl                  ; DL = 1: the home's first station (fu_stock)
    cmp dh, [RRST_RUN + RRRN_GAL + 1]
    jne .h
    inc dx
.h:
    xor bx, bx
.p:
    cmp bl, [SY + 3]
    jae .w
    call nv_poi                 ; SI -> POI BX
    mov al, [si + 5]
    cmp al, NVK_NEBULA          ; (22.3) a SITE is no fact of the system's:
    jbe .b                      ; a local POI with a site kind in byte 9
    test byte [si + 9], 15
    jnz .n
.b:
    cmp al, NVK_STATION
    jne .k
    inc byte [es:fa_acc]        ; A STATION: counted
    call fu_stock               ; its jump fuel (keeps BX CX DX SI)
    or al, al
    jz .sv
    or byte [es:fa_acc + 2], 1
    mov cl, al
    mov al, dh
    mov ah, bl
    call fu_sold
    cmp cl, al
    jbe .sv
    or byte [es:fa_acc + 2], 2
.sv:
    mov al, 0F0h                ; its services: the home's first everything
    or dl, dl
    jnz .so
    push dx                     ; rrship.station_rec's first four draws -
    mov ax, 40503               ; rrgal.mix(seed, poi), then each offered
    mul bx                      ; under its odds
    xor ax, [SY + 10]
    mov cx, 3
.m:
    call fa_lcg
    loop .m
    xor di, di
    mov cl, 10h
.d:
    call fa_lcg
    cmp ah, [cs:fa_odds + di]
    jae .dn
    or ch, cl
.dn:
    shl cl, 1
    inc di
    cmp di, 4
    jb .d
    call fa_yard                ; a YARD always keeps a MARKET (19.18.12)
    jne .ny
    or ch, 80h
.ny:
    mov al, ch
    pop dx
.so:
    or [es:fa_acc], al
    xor dl, dl                  ; (the first station only: home's)
    jmp short .n
.k:
    mov ah, 1                   ; A HAZARD: NEBULA 1, PULSAR 2 (POI 0's
    cmp al, NVK_NEBULA          ; form), ROCK FIELD 4 (a belt's), SALVAGE 8
    je .hz                      ; (a belt or a wreck)
    mov cl, [si + 15]
    and cl, 0Fh
    mov ah, 8
    cmp al, NVK_WRECK
    je .hz
    cmp al, NVK_BELT
    jne .s
    cmp cl, RRBD_ROCKS
    jne .hz
    mov ah, 12
    jmp short .hz
.s:
    or bx, bx
    jnz .n
    cmp al, NVK_SUN
    jne .n
    cmp cl, RRBD_PULSAR
    jne .n
    mov ah, 2
.hz:
    or [es:fa_acc + 1], ah
.n:
    inc bx
    jmp .p
.w:
    mov al, [es:fa_acc]         ; THE SUPPLY: stations (at most 3) | fuel
    mov ah, al                  ; << 2 | services
    and al, 0Fh
    cmp al, 3
    jbe .c3
    mov al, 3
.c3:
    and ah, 0F0h
    or al, ah
    mov ah, 1 << 2              ; fuel: 1 none, 2 some left, 3 sold out
    test byte [es:fa_acc + 2], 2
    jz .f1
    mov ah, 2 << 2
    jmp short .f3
.f1:
    test byte [es:fa_acc + 2], 1
    jz .f3
    mov ah, 3 << 2
.f3:
    or al, ah
    mov bl, dh
    xor bh, bh
    mov [RRST_RUN + RRRN_FACTS + bx], al
    mov al, [es:fa_acc + 1]     ; THE HAZARDS' nibble: node 2k low, 2k + 1 high
    mov ah, 0F0h
    shr bl, 1
    jnc .lo
    mov cl, 4
    shl al, cl
    mov ah, 0Fh
.lo:
    and [RRST_RUN + RRRN_FACTS + RRFA_HAZ + bx], ah
    or [RRST_RUN + RRRN_FACTS + RRFA_HAZ + bx], al
    ret

; fa_lcg - AX = an LCG state: its next (25173 x + 13849). Keeps all else
fa_lcg:
    push dx
    mov dx, 25173
    mul dx
    add ax, 13849
    pop dx
    ret

; fa_yard - BX = a station's POI: ZF=1 when its name is the word YARDS
; (rrship.is_yard). Keeps BX CX DX
fa_yard:
    push cx
    mov al, [SY + 3]            ; the names: past the POIs, zones, tables
    mov ah, 16
    mul ah
    mov di, ax
    mov al, [SY + 4]
    mov ah, 8
    mul ah
    add di, ax
    mov al, [SY + 5]
    mov ah, 16
    mul ah
    add di, ax
    mov ax, bx
    mov cl, 3
    shl ax, cl
    add di, ax
    add di, SY + 16
    xor si, si
    mov cx, 5
.c:
    mov al, [di]
    cmp al, [cs:fa_s_yards + si]
    jne .x
    inc di
    inc si
    loop .c
.x:
    pop cx
    ret
