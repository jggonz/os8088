; =============================================================================
; os8088 - apps/regulus/rrfuel.inc - JUMP FUEL'S STOCK (the fuel wave F1,
; REGULUS-SPEC 18.20.1, 19.18.10; the weapons plan 12.2): how much jump fuel
; a station of the system record stocks, what the run has bought of it, and
; whether any station still has some. %included by NAV (rrnav.asm: the
; arrival's stamp and the STRANDED test); its SCREENS (rrscr.asm: the POI
; panel's FUEL line) far-call NAV's fu_stock and fu_sold (REGULUS-SPEC
; 17.21.1, rrnavx.inc) and assemble none of it. It
; EQUALS tools/rrship.py's station_jamt, fsold_get, record_sold and
; sys_stocks (rrstnrec.inc's sr_find: the including module's too); STN's st_srec makes the same draw as the fifth of its station
; record. DS = STATE (SY: RRST_SYS; the RUN block at RRST_RUN); ES = NAV,
; the tables (nv_jstock, nv_jamt, rrnav.inc) through it - NAV's own ES, and
; the export row's for SCR (rrnavx.inc): never CS (REGULUS-SPEC 3 rule 3).
; =============================================================================

; fu_sys - DL = 1 when the record is the run's HOME node's (its first
; station's stock is NV_JHOME): CF = 1 when a station of RRST_SYS still HAS
; jump fuel - its stock past the lanes sold there, its POI's byte 15 (the
; arrival's stamp, fu_stamp). Clobbers AX BX CX DX SI
fu_sys:
    mov cl, [SY + 3]
    xor ch, ch
    xor bx, bx
    jcxz .no
.p:
    call nv_poi                 ; SI -> POI BX
    cmp byte [si + 5], NVK_STATION
    jne .n
    call fu_stock
    xor dl, dl                  ; (the first station only: home's)
    cmp al, [si + 15]
    ja .yes
.n:
    inc bx
    loop .p
.no:
    clc
    ret
.yes:
    stc
    ret

; fu_stamp - THE ARRIVAL's stamp (rrship.record_sold; NAV, in the arrival's
; tick): AL = the node arrived at - each station POI's byte 15 the lanes the
; run has bought there (the sold table), so the STRANDED test and F9's
; EVT_SYSREC carry it and a replay reads what the guest did. Clobbers AX BX
; CX DX SI
fu_stamp:
    mov dl, al
    mov cl, [SY + 3]
    xor ch, ch
    xor bx, bx
    jcxz .x
.p:
    call nv_poi
    cmp byte [si + 5], NVK_STATION
    jne .n
    mov al, dl
    mov ah, bl
    call fu_sold
    mov [si + 15], al
.n:
    inc bx
    loop .p
.x:
    ret

; fu_sold - AL = a node, AH = a POI: AL = the jump-fuel lanes the run has
; bought at that station (rrship.fsold_get: its run record, rrstnrec.inc's
; sr_find; 0 with none). Keeps BX CX DX SI
fu_sold:
    push es
    push di
    push ds
    pop es
    call sr_find
    mov al, 0
    jc .x
    mov al, [es:di + 1]
    and al, 0Fh
.x:
    pop di
    pop es
    ret

; fu_stock - BX = a station's POI, SI -> its record, DL = 1 the run's home
; node's first station: AL = its JUMP FUEL STOCK in lanes, 0 none
; (rrship.station_jamt) - rrgal.mix(seed, poi) (seed ^ poi x 40503, three
; LCG steps), four of station_rec's draws skipped, the fifth under the
; SYSTEM's odds (the record's byte 15, GENVER 6), else the danger tier's;
; the amount nv_jamt[tier] +
; the fifth state's bits 6-7, a refinery NV_JREF more, at most NV_JMAX; the
; home's first station NV_JHOME. Keeps BX CX DX SI
fu_stock:
    push bx
    push cx
    push dx
    mov al, NV_JHOME
    or dl, dl
    jnz .x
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
    mov ch, al                  ; (the state's low byte: bits 6-7)
    mov cl, 6
    shr ch, cl
    add ch, [es:nv_jamt + bx]
    cmp byte [si + 8], NV_MREFINERY
    jne .o
    add ch, NV_JREF
.o:
    mov cl, [SY + 15]           ; THE SYSTEM'S ODDS (GENVER 6, 21.10), 0:
    or cl, cl                   ; the tier's
    jnz .od
    mov cl, [es:nv_jstock + bx]
.od:
    cmp ah, cl
    jae .no
    mov al, ch
    cmp al, NV_JMAX
    jbe .x
    mov al, NV_JMAX
    jmp short .x
.no:
    xor al, al
.x:
    pop dx
    pop cx
    pop bx
    ret
