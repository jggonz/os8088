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
; its tables through it (none since GENVER 10) - NAV's own ES, and
; the export row's for SCR (rrnavx.inc): never CS (REGULUS-SPEC 3 rule 3).
; =============================================================================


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

; fu_stock - BX = a station's POI, SI -> its record, DL bit 0 the system's
; FIRST station, bit 1 the run's HOME node: AL = its JUMP FUEL STOCK in
; UNITS, 0 none (rrship.station_jamt, REGULUS-SPEC 27.5) - the home's first
; station, where NEW RUN docks, NONE and the home's others NV_JHOME (27.6.1,
; the owner's amendment of 2026-12-12); off a FUEL NODE (the record's byte 15 0, GENVER 10)
; none; on one the first station always and the others when the fifth draw
; (rrgal.mix(seed, poi): seed ^ poi x 40503, three LCG steps, four of
; station_rec's draws skipped) is under byte 15; the amount NV_JLO + the
; fifth state's bit 6 (FUEL's jref 0: a refinery no more). Keeps BX CX DX SI
fu_stock:
    push bx
    push cx
    push dx
    xor al, al
    cmp dl, 3                   ; (27.6.1) the home's first station: none
    je .x
    mov al, NV_JHOME
    cmp dl, 2                   ; ...its others: NV_JHOME
    je .x
    xor al, al
    cmp [SY + 15], al
    je .x
    mov ax, 40503
    mul bx
    xor ax, [SY + 10]
    mov cx, 8
.l:
    call sf_lcg
    loop .l
    mov ch, al                  ; (the state's low byte: bit 6)
    and ch, 40h
    rol ch, 1
    rol ch, 1
    add ch, NV_JLO              ; (a refinery no more: rrship.FUEL's jref 0)
    mov bx, sp                  ; (the caller's DL: the first station
    test byte [ss:bx], 1        ; always)
    jnz .y
    cmp ah, [SY + 15]
    jae .no
.y:
    mov al, ch
    jmp short .x
.no:
    xor al, al
.x:
    pop dx
    pop cx
    pop bx
    ret
