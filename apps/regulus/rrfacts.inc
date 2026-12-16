; =============================================================================
; os8088 - apps/regulus/rrfacts.inc - THE FACTS OF A SYSTEM SEEN (REGULUS-SPEC
; 21.14, RR_ABI 110): what the galaxy scan shows in place of its forecast for
; HERE and every node visited - the stations, the jump fuel, the services,
; the hazards - read off RRST_SYS while NAV is there and kept in the RUN
; block's RRRN_FACTS (saved). %included by NAV (rrnav.asm) after rrfuel.inc,
; whose fu_stock and fu_sold it uses. It EQUALS tools/rrship.py's node_facts
; and facts_put (t_regulus_galmod at NEW RUN, t_regulus_lanemod at every
; arrival; a LAUNCH from a dock calls the same routine). DS = STATE; ES =
; this module (fa_acc), the tables through it (never CS: 3 rule 3).
; =============================================================================

FA_M0       equ 22              ; (28.6) the models hub 22, spindle 23,
FA_KINDS    equ 0DAh            ; refinery 24, bastion 25: their KINDS 2 2 1 3
                                ; (2 bits each; rrship.MODEL_KIND)

; fa_stamp - AL = a node: its facts from RRST_SYS and the run's sold table
; into RRRN_FACTS. Clobbers AX BX CX DX SI DI
fa_stamp:
    mov dh, al
    mov word [es:fa_key], RRMK_VALID    ; (21.15.4) the market key
    xor ax, ax
    mov [es:fa_mkind], al       ; (28.6) the stations' kinds
    mov [es:fa_mnear], al       ; (28.17.5) ...and which orbit a settlement
    mov [es:fa_mplan], al       ; (28.18.4) ...its settled planets' goods
    mov [es:fa_acc], ax         ; supply (stations, services), hazards
    mov [es:fa_acc + 2], al     ; jump fuel: 1 stocked, 2 still has some
    mov dl, 1                   ; DL: bit 0 the first station, bit 1 the
    cmp dh, [RRST_RUN + RRRN_GAL + 1]   ; home node (fu_stock)
    jne .h
    mov dl, 3
.h:
    xor bx, bx
.p:
    cmp bl, [SY + 3]
    jae .w
    call fa_plan                ; (28.18.4: a settled planet's good; keeps all)
    call nv_poik             ; SI -> POI BX
    cmp al, NVK_NEBULA          ; (22.3) a SITE is no fact of the system's:
    jbe .b                      ; a local POI with a site kind in byte 9
    test byte [si + 9], 15
    jnz .n
.b:
    cmp al, NVK_STATION
    jne .k
    inc byte [es:fa_acc]        ; A STATION: counted, keyed (21.15.4)
    call fa_kput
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
    cmp dl, 3
    je .so
    push dx                     ; rrship.station_rec's first four draws -
    mov ax, bx
    call fa_mix3
    xor di, di
    mov cx, 10h
.d:
    call fa_lcg
    cmp ah, [es:fa_odds + di]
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
    and dl, 2                   ; (the first station only: home's)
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
    mov bl, dh                  ; (21.15.4) THE MARKET KEY
    xor bh, bh
    shl bx, 1
    mov ax, [es:fa_key]
    mov [RRST_RUN + RRRN_MKEY + bx], ax
    shr bx, 1                   ; (28.6) THE STATIONS' KINDS
    mov al, [es:fa_mkind]
    mov [RRST_RUN + RRRN_MKIND + bx], al
    mov al, [es:fa_mnear]       ; (28.17.5) ...BESIDE A SETTLEMENT
    mov [RRST_RUN + RRRN_MNEAR + bx], al
    mov al, [es:fa_mplan]       ; (28.18.4) ...THE SETTLED PLANETS' GOODS
    mov [RRST_RUN + RRRN_MPLAN + bx], al
    ret

; fa_back - (28.18.5, rrship.back_pend) AL = a node: its BACKWARD neighbours
; (a lower galaxy column) not yet stamped (no valid market key) owed a
; generation - IN_PEND in their intel bytes, and in_due - so the engine's
; NEEDED test reads what they make (rrtrade.inc tr_back). The ARRIVAL calls
; it for HERE, in_resolve for a node it resolves that the run has been told
; of. DS = STATE, ES = ours. Clobbers AX BX CX SI
fa_back:
    xor ah, ah
    mov si, ax
    mov cl, 3
    shl si, cl
    mov ch, [RRST_RUN + RRRN_NODES + si]
    and ch, SF_GCMASK
    xor bx, bx
.l:
    mov al, [RRST_RUN + RRRN_NODES + 4 + si + bx]
    cmp al, 0FFh
    je .n
    push si
    xor ah, ah
    mov si, ax
    shl si, 1
    test word [RRST_RUN + RRRN_MKEY + si], RRMK_VALID
    jnz .p
    shl si, 1
    shl si, 1
    mov cl, [RRST_RUN + RRRN_NODES + si]
    and cl, SF_GCMASK
    cmp cl, ch
    jae .p
    mov si, ax
    or byte [RRST_RUN + RRRN_INTEL + si], RRIN_PEND
    mov byte [es:in_due], 1
.p:
    pop si
.n:
    inc bx
    cmp bx, 4
    jb .l
    ret

; fa_chart - (REGULUS-SPEC 25.2.1, rrship.chart_ahead) AL = a node: ISKRA'S
; MAP. A run flown as card FA_CHART (ISKRA) knows the systems ONE LANE ON:
; each neighbour of the node not VISITED gains IN_STATS | IN_PRICES, and
; IN_PEND with in_due when its market key is not valid yet (a node already
; stamped needs no generation) - in_resolve stamps them at the next safe
; tick, as it does any grant. The ARRIVAL calls it for HERE, and the LAUNCH
; (the run's first: NEW RUN's home). DS = STATE, ES = ours. Clobbers AX BX
; CX SI
FA_CHART    equ 5               ; (rrship.CHART_BG) ISKRA's card
fa_chart:
    cmp byte [RRST_RUN + RRRN_BG], FA_CHART
    jne .x
    xor ah, ah
    mov si, ax
    mov cl, 3
    shl si, cl
    add si, RRST_RUN + RRRN_NODES + 4
    mov ch, 4
.l:
    lodsb                       ; a neighbour (0FFh: none)
    cmp al, 32
    jae .n
    mov bl, al
    xor bh, bh
    mov cl, al                  ; VISITED: its facts are its own
    and cl, 7
    mov ah, 1
    shl ah, cl
    mov cl, 3
    shr bl, cl
    test [RRST_RUN + RRRN_VISITED + bx], ah
    jnz .n
    mov bl, al
    or byte [RRST_RUN + RRRN_INTEL + bx], RRIN_STATS | RRIN_PRICES
    shl bx, 1
    test byte [RRST_RUN + RRRN_MKEY + 1 + bx], RRMK_VALID >> 8
    jnz .n
    shr bx, 1
    or byte [RRST_RUN + RRRN_INTEL + bx], RRIN_PEND
    mov byte [es:in_due], 1
.n:
    dec ch
    jnz .l
.x:
    ret

; fa_kput - BX = a station's POI, fa_acc's low nibble its count (1..): the
; first three into fa_key (rrship.market_key) - the POI at 4 x (count - 1),
; a YARD's bit 12 + count - 1. Keeps all
fa_kput:
    push ax
    push cx
    push si
    push di
    mov cl, [es:fa_acc]
    and cl, 0Fh
    cmp cl, 3
    ja .x
    dec cl
    mov ch, cl                  ; CH = k
    shl cl, 1
    shl cl, 1
    mov ax, bx
    shl ax, cl
    or [es:fa_key], ax
    mov al, [si + 8]            ; (28.6, rrship.market_kinds) ITS KIND by its
    sub al, FA_M0               ; model - hub, spindle a PORT (2), refinery a
    cmp al, 4                   ; WORKS (1), bastion a FORT (3), the rest 0 -
    jae .k0                     ; at bits 2k
    push cx
    mov cl, al
    shl cl, 1
    mov al, FA_KINDS
    shr al, cl
    and al, 3
    mov cl, ch
    shl cl, 1
    shl al, cl
    or [es:fa_mkind], al
    pop cx
.k0:
    call fa_near                ; (28.17.5; keeps all)
    call fa_yard                ; (keeps BX CX DX)
    jne .x
    mov ax, 1000h
    mov cl, ch
    shl ax, cl
    or [es:fa_key], ax
.x:
    pop di
    pop si
    pop cx
    pop ax
    ret

; in_resolve - (REGULUS-SPEC 21.15.5) THE INTEL a grant left owed: at a
; TICK of a run's SYSTEM flight, no lane under way (RRLN_GEN 0), no area
; build running (NP_BTAG), the link's RRSL_INTEL set - each node with
; IN_PEND made (rg_node into RRST_SYS) and stamped (fa_stamp: its facts and
; its market key), IN_PEND cleared; then HERE made again (RRST_SYS is a pure
; function of the node: made again IS restored) and the derived tables
; invalidated as an ARRIVAL invalidates them (the generator's work area is
; theirs, 18.14). DS = STATE, ES = ours; keeps ES DS BP
in_resolve:
    test byte [RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    cmp byte [RRST_RUN + RRRN_LANE + RRLN_GEN], 0
    jne .x
    cmp word [NP_BTAG], 'AB'
    je .x
    xor al, al
    xchg al, [es:in_due]
    push es
    call nv_scn1
    xchg al, [es:RRSL + RRSL_INTEL]
    or al, [es:RRSL + RRSL_INTEL]
    mov byte [es:RRSL + RRSL_INTEL], 0
    pop es
    or al, al
    jz .x
    call nv_cn0
.s:
    cmp bx, cx
    jae .s1
    cmp bl, 16
    jae .s1
    call nv_poi
    mov al, [si + 15]
    mov [es:in_b15 + bx], al
    inc bx
    jmp short .s
.s1:
    call si_keep                ; (22.9) HERE's sites, to be put back
    xor dx, dx                  ; DL = the node, DH = 1: one was made
.n:
    cmp dl, [RRST_RUN + RRRN_GAL]
    jae .h
    mov bl, dl
    xor bh, bh
    test byte [RRST_RUN + RRRN_INTEL + bx], RRIN_PEND
    jz .nn
    and byte [RRST_RUN + RRRN_INTEL + bx], ~RRIN_PEND & 0FFh
    push dx
    call rg_node
    pop ax
    push ax
    call fa_stamp
    pop dx
    mov bl, dl                  ; (28.18.5) a node the run was TOLD of: its
    xor bh, bh                  ; backward neighbours owed too (fa_back) -
    test byte [RRST_RUN + RRRN_INTEL + bx], RRIN_STATS | RRIN_PRICES
    jz .nb                      ; and the scan again from the first, as fa_back
    mov al, dl                  ; may owe one before it
    call fa_back
.nb:
    mov dx, 100h
    jmp short .n
.nn:
    inc dl
    jmp short .n
.h:
    or dh, dh
    jz .x
    mov dl, [RRST_RUN + RRRN_NODE]  ; HERE again, its byte 15s back
    call rg_node
    call si_back                ; ...and its sites (22.9), as they were
    call nv_cn0
.r:
    cmp bx, cx
    jae .r1
    cmp bl, 16
    jae .r1
    call nv_poi
    mov al, [es:in_b15 + bx]
    mov [si + 15], al
    inc bx
    jmp short .r
.r1:
    call nv_dclr
.x:
    ret

; fa_lcg - AX = an LCG state: its next (25173 x + 13849). Keeps all else
; fa_near - (28.17.5, rrship.market_near) SI = a keyed station's POI
; record, CH = its k: bit k of fa_mnear when the planet it ORBITS (its
; parent, byte 13) passes 28.12.2's planet test - a PLANET, IA_LAND, its
; class's SETTLE_ODDS over hi(mix(sysseed, parent ^ 'ST')); the market term
; is the station's own (the engine tests it with the role). Keeps all
fa_near:
    push ax
    push bx
    push cx
    mov bl, [si + 13]
    xor bh, bh
    call fa_ptest
    jnc .x
    mov al, 1                   ; (28.18.4) bit 3 + k: a WORLD
    or cl, cl
    jz .w
    mov al, 9
.w:
    mov cl, ch
    shl al, cl
    or [es:fa_mnear], al
.x:
    pop cx
    pop bx
    pop ax
    ret

; fa_ptest - (rrship.near_planet) BX = a POI -> CF=1 a PLANET with IA_LAND
; under its class's SETTLE_ODDS over hi(mix(sysseed, POI ^ 'ST')) - 28.12.2
; without the market term - CL its class (0 a ROCK, 1 a WORLD). Keeps all
; but CX and the flags
fa_ptest:
    push ax
    push dx
    push si
    cmp bl, [SY + 3]
    jae .no
    call nv_poik
    cmp al, SF_KPLANET
    jne .no
    cmp byte [si + 12], SF_IALAND
    jne .no
    xor cl, cl
    mov ax, [si + 6]            ; its radius: its class's odds
    mov dl, SF_ODDR
    cmp ax, SF_RWORLD
    jb .od
    inc cx
    mov dl, SF_ODDW
    cmp ax, SF_RGIANT
    jae .no
.od:
    mov ax, bx
    xor ax, SF_SALT
    push dx
    call fa_mix3
    pop dx
    cmp ah, dl                  ; (CF=1: under the odds)
    jmp short .x
.no:
    clc
.x:
    pop si
    pop dx
    pop ax
    ret

; fa_plan - (28.18.4, rrship.market_plan) BX = a POI: a settled planet
; (fa_ptest) sets its good's bit in fa_mplan - its class's goods (a ROCK's
; bits 0 .. SF_NROCK - 1, a WORLD's the SF_NWORLD after: rrship.
; PLANET_GOODS), the ((hi(mix(mix(sysseed, POI), 'MK')) x n) >> 8)-th
; (rrship.planet_make). Keeps all
fa_plan:
    push ax
    push cx
    push dx
    call fa_ptest
    jnc .x
    mov ax, bx                  ; its seed: mix(sysseed, POI)
    call fa_mix3
    xor ax, (SF_MKSALT * 40503) & 0FFFFh    ; hi(mix(seed, 'MK'))
    call fa_lcg3
    mov al, SF_NROCK
    xor dl, dl
    or cl, cl
    jz .r
    mov al, SF_NWORLD
    mov dl, SF_NROCK
.r:
    mul ah
    add dl, ah
    mov cl, dl
    mov al, 1
    shl al, cl
    or [es:fa_mplan], al
.x:
    pop dx
    pop cx
    pop ax
    ret

    ; fa_mix3 - AX x 40503, xor the system's seed, three steps; fa_lcg3 - three steps
fa_mix3:
    mov dx, 40503
    mul dx
    xor ax, [SY + 10]
fa_lcg3:
    call fa_lcg
    call fa_lcg
fa_lcg:
    push dx
    call sf_lcg
    pop dx
    ret

; fa_yard - BX = a station's POI: ZF=1 when its name is the word YARDS
; (rrship.is_yard). Keeps BX CX DX
fa_yard:
    push cx
    mov al, bl                  ; DI -> its name (nv_snad)
    call nv_snad
    mov di, si
    xor si, si
    mov cx, 5
.c:
    mov al, [di]
    cmp al, [es:fa_s_yards + si]
    jne .x
    inc di
    inc si
    loop .c
    cmp si, 5                   ; (all five: ZF=1 - the last INC's flags are
.x:                             ; not the match's; a mismatch's CMP's are)
    pop cx
    ret
