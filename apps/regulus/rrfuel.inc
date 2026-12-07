; =============================================================================
; os8088 - apps/regulus/rrfuel.inc - JUMP FUEL'S STOCK (the fuel wave F1,
; REGULUS-SPEC 18.20.1; the weapons plan 12.2): does a station of the system
; record stock jump fuel? SHARED SOURCE, %included by NAV (rrnav.asm: the
; STRANDED test at a lane's arrival) and by its SCREENS (rrscr.asm: the POI
; panel's FUEL line) - never a call between them. It EQUALS
; tools/rrship.py's station_jstock and sys_stocks; STN's st_srec makes the
; same draw as the fifth of its station record. DS = STATE (SY: RRST_SYS);
; the tables through CS (each module's own nv_jstock, rrnav.inc).
; =============================================================================

; fu_sys - DL = 1 when the record is the run's HOME node's (its first station
; always stocks): CF = 1 when any station of RRST_SYS stocks jump fuel.
; Clobbers AX BX CX DX SI
fu_sys:
    mov cl, [SY + 3]
    xor ch, ch
    xor bx, bx
    jcxz .no
.p:
    call nv_poi                 ; SI -> POI BX
    cmp byte [si + 5], NVK_STATION
    jne .n
    or dl, dl                   ; (the home's first station: everything)
    jnz .yes
    call fu_stock
    jc .yes
.n:
    inc bx
    loop .p
.no:
    clc
    ret
.yes:
    stc
    ret

; fu_stock - BX = a station's POI, SI -> its record: CF = 1 when it stocks
; jump fuel - rrgal.mix(seed, poi) (seed ^ poi x 40503, three LCG steps),
; four of station_rec's draws skipped and the fifth under the danger tier's
; odds, or a REFINERY; never a pirate's. Keeps BX CX DX SI; clobbers AX
fu_stock:
    push bx
    push cx
    push dx
    mov ax, 40503
    mul bx
    xor ax, [SY + 10]
    mov cx, 8
.l:
    mov dx, 25173
    mul dx
    add ax, 13849
    loop .l
    mov bl, [SY + 13]           ; the danger tier, to 7
    cmp bl, 7
    jbe .t
    mov bl, 7
.t:
    xor bh, bh
    cmp byte [si + 10], NV_FPIRATE
    je .no
    cmp byte [si + 8], NV_MREFINERY
    je .yes
    cmp ah, [cs:nv_jstock + bx]
    jb .yes
.no:
    clc
    jmp short .x
.yes:
    stc
.x:
    pop dx
    pop cx
    pop bx
    ret
