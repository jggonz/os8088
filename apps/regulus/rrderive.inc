; =============================================================================
; os8088 - apps/regulus/rrderive.inc - THE DERIVED SHIP (REGULUS-SPEC 12.7.13;
; RR_ABI 72): the stat block FLT flies, made from the RUN block's SHIP RECORD
; and its hold - rrship.derive_ship, NORMATIVE (t_regulus_save holds it
; through FLT's call, t_regulus_stn through STN's). STN's: assembled into STN
; (the dock's LEAVE and every change to the hold, st_pstat) and FAR-CALLED by
; FLT through RRC_LSTN at a CONTINUE's setup (fl_shipin) and a re-derive
; (fl_derive) - REGULUS-SPEC 12.7.13.1, RR_ABI 147 (assembled into FLT too
; until then). rd_derive is IMAGE-ONLY (rule 2: STN is not loaded at a
; CONTINUE): it reads this module's tables and writes ES:DI and the stack.
; SHL assembles rd_reprieve alone (RD_REPONLY).
;
; The includer supplies: RD_STOCK (class 0's stock STAT block, FSS_SIZE a
; class: rrship.derive(class)), RD_WREC (the engine record of every weapon
; id, FSW_SIZE each: rrarms.inc's rrw_rec), rrdtab.inc (its rd_* tables) and
; rrsimeq.inc / rrabi.inc's names. Every byte of the record is taken as the
; file is hostile (rrship.ship_clean): an id past a table is EMPTY or stock,
; an upgrade the weapon does not take is none.
; =============================================================================
RDSH        equ RRST_RUN + RRRN_SHIP

; rd_reprieve - ES = STATE, DS = the module (rd_cutil): REPRIEVE SPENT
; (rrship.reprieve_spent; UF_ONCE) - a ship record's utility slot whose
; utility (0: the class's stock) is REPRIEVE while FLT's `putil` has that
; slot's kind cleared becomes U_EMPTY, so a save or the dock never gives it
; back. SHL's sh_ship and STN's st_dock call it. Keeps every register
%ifndef RD_NOREP                ; (FLT has no use for it)
rd_reprieve:
    push ax
    push bx
    push si
    mov bl, [es:RDSH + RRSH_CLASS]
    cmp bl, RD_NCLASS
    jae .x
    xor bh, bh
    shl bx, 1
    mov si, bx
    xor bx, bx
    mov ah, [es:FS_putil]
.l:
    mov al, [es:RDSH + RRSH_UTIL + bx]
    or al, al
    jnz .r
    mov al, [rd_cutil + si + bx]
.r:
    cmp al, RD_UREPRIEVE
    jne .n
    test ah, 0Fh
    jnz .n
    mov byte [es:RDSH + RRSH_UTIL + bx], 0FFh
.n:
    shr ah, 1
    shr ah, 1
    shr ah, 1
    shr ah, 1
    inc bx
    cmp bx, 2
    jb .l
.x:
    pop si
    pop bx
    pop ax
    ret
%endif
%ifndef RD_REPONLY

; rd_derive - ES = STATE, DI -> FSS_SIZE bytes in STATE, DS = the module:
; the derived block there, and AL = the record's `putil` (rrship.ship_putil).
; Clobbers AX BX CX DX SI BP
rd_derive:
    cld
    mov al, [es:RDSH + RRSH_CLASS]
    cmp al, RD_NCLASS
    jb .c
    xor al, al
.c:
    xor ah, ah
    push ax                     ; [bp + 2]: the class
    push di                     ; [bp]: the block
    mov bp, sp                  ; (BP addresses SS: the stack, as meant)
    mov cl, FSS_SIZE            ; 1 THE STOCK BLOCK (derive(class): its
    mul cl                      ; stock mounts with the class's bonus)
    add ax, RD_STOCK
    xchg si, ax
    mov cx, FSS_SIZE / 2
    rep movsw
    xor bx, bx                  ; 2 THE MOUNTS: a weapon id's record
.mt:
    mov al, [es:RDSH + RRSH_PARTS + bx]
    or al, al
    jz .mn                      ; (stock: the block's)
    push bx
    mov di, [bp]
    add di, FSS_w
    or bx, bx
    jz .m0
    add di, FSW_SIZE
.m0:
    cmp al, RD_NW               ; EMPTY, or an id no row is, or the AUTO:
    jae .me                     ; nothing on the mount
    cmp al, RD_WAUTO
    je .me
    mov dl, al                  ; DL = the weapon
    mov ah, FSW_SIZE
    mul ah
    add ax, RD_WREC
    xchg si, ax
    mov cx, FSW_SIZE
    rep movsb
    sub di, FSW_SIZE
    shl bx, 1                   ; its two upgrades, in order
    mov ax, [es:RDSH + RRSH_UPG + bx]
    push ax
    call rd_wup
    pop ax
    mov al, ah
    call rd_wup
    mov bx, [bp + 2]            ; the class's damage bonus: dmg + (dmg x
    shl bx, 1                   ; bonus >> 8), at most 255
    mov al, [es:di + FSW_dmg]
    mul byte [rd_cls + bx + 1]
    mov al, ah
    xor ah, ah
    add al, [es:di + FSW_dmg]
    adc ah, 0
    jz .mb
    mov al, 255
.mb:
    mov [es:di + FSW_dmg], al
    jmp short .mp
.me:
    xor ax, ax
    mov cx, FSW_SIZE / 2
    rep stosw
.mp:
    pop bx
.mn:
    inc bx
    cmp bx, 2
    jb .mt
    mov di, [bp]                ; 3 THE PARTS (PLANT, DRIVE, ARMOUR, SHIELD):
    mov bx, 2                   ; one of PARTS in its own slot, else stock
.pt:
    mov al, [es:RDSH + RRSH_PARTS + bx]
    or al, al
    jz .pn
    cmp al, RD_NPART
    jae .pn
    mov ah, 5
    mul ah
    xchg si, ax
    add si, rd_part
    cmp [si], bl
    jne .pn
    mov al, [si + 1]
    add [es:di + FSS_plant], al
    mov al, [si + 2]
    add [es:di + FSS_armour], al
    mov al, [si + 3]
    xor ah, ah
    add [es:di + FSS_shield_max], ax
    mov al, [si + 4]
    or al, al
    jz .pn
    cmp al, [es:di + FSS_drive] ; (12.7.5.5, the owner 2026-12-18: the
    jae .pn                     ; QUICKER of the part's and the class's)
    mov [es:di + FSS_drive], al
.pn:
    inc bx
    cmp bx, 6
    jb .pt
    mov bx, RRSH_UPG + 4        ; 4 THE SHIELD's and THE PLANT's upgrades
.up:                            ; (a stat 1..2, a grade 1 to its cap - the
    mov al, [es:RDSH + bx]      ; SHIELD's CAPACITY RD_CAPS, the rest 3,
    mov cl, al                  ; 12.7.5.3 - else none)
    and cl, 0Fh
    jz .un
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    jz .un
    cmp al, 2
    ja .un
    cmp cl, RD_CAP3
    jbe .ug
    cmp bx, RRSH_UPG + 6        ; (past 3: the SHIELD's CAPACITY alone)
    jae .un
    cmp al, 1
    jne .un
    cmp cl, RD_CAPS
    ja .un
.ug:
    cmp bx, RRSH_UPG + 6
    jae .pl
    cmp al, 1
    jne .rg
    mov al, RD_CAPSTEP          ; CAPACITY: shield_max + RD_CAPSTEP g, to 0FFFFh
    mul cl
    add [es:di + FSS_shield_max], ax
    jnc .un
    mov word [es:di + FSS_shield_max], 0FFFFh
    jmp short .un
.rg:
    mov ch, 8                   ; REGULATOR: shield_delay x (8 - g) / 8, at
    sub ch, cl                  ; most shield_delay - g, at least 0
    mov al, [es:di + FSS_shield_delay]
    mov ah, 0
    call rd_mdn
    mov [es:di + FSS_shield_delay], al
    jmp short .un
.pl:
    cmp al, 1
    jne .st
    add [es:di + FSS_plant], cl ; OUTPUT: + g (the minimum step: it was +1
    jmp short .un               ; at grades 2 and 3, 2026-12-12)
.st:
    mov ax, [es:di + FSS_energy_max]
    xor ch, ch                  ; STORE: energy_max x (8 + 2g) / 8, at least
    mov si, ax                  ; energy_max + g, to 0FFFFh
    add si, cx
    jnc .s0
    mov si, 0FFFFh
.s0:
    shl cl, 1
    add cl, 8
    mul cx
    mov cx, 3
.s3:
    shr dx, 1
    rcr ax, 1
    loop .s3
    or dx, dx
    jz .s4
    mov ax, 0FFFFh
.s4:
    cmp ax, si
    jae .s5
    xchg ax, si
.s5:
    mov [es:di + FSS_energy_max], ax
.un:
    inc bx
    cmp bx, RRSH_UPG + 8
    jb .up
    mov al, [es:RDSH + RRSH_DRVUP]  ; 4a THE DRIVE's upgrades (REGULUS-SPEC
    push ax                     ; 12.7.5.2): TURN (the low nibble) turn_rate
    and al, 0Fh                 ; x (DTURN + 3g) / DTURN, to 255; SPEED (high)
    mov bx, RD_DTURN            ; x (DSPEED + 3g) / DSPEED - each at least
    call rd_dnib                ; + g; a nibble past RD_GMAX none (12.7.5.3)
    jc .d0
    mov al, [es:di + FSS_turn_rate]
    xor ah, ah
    call rd_mden
    or ah, ah
    jz .d1
    mov al, 255
.d1:
    mov [es:di + FSS_turn_rate], al
.d0:
    pop ax
    mov cl, 4
    shr al, cl
    mov bx, RD_DSPEED
    call rd_dnib
    jc .d2
    mov ax, [es:di + FSS_speed_max]
    call rd_mden
    mov [es:di + FSS_speed_max], ax
.d2:
    xor bx, bx                  ; 4b THE UTILITIES (A3u): the record's two,
    xor cx, cx                  ; resolved (rd_uid) - their stat terms, and
.ut:                            ; CL their tick kinds, the block's `putil`
    call rd_uid
    mov si, ax
    and si, 0FFh
    mov ch, [rd_utick + si]
    or bx, bx
    jz .u0
    shl ch, 1
    shl ch, 1
    shl ch, 1
    shl ch, 1
.u0:
    or cl, ch
    cmp al, RD_UHAUBERK         ; HAUBERK: hull_max + 40, to 0FFFFh
    jne .u1
    add word [es:di + FSS_hull_max], RD_THULL
    jnc .u4
    mov word [es:di + FSS_hull_max], 0FFFFh
    jmp short .u4
.u1:
    cmp al, RD_UQUIVER          ; QUIVER: flares + 4, to 255
    jne .u2
    add byte [es:di + FSS_flares], RD_TFLARES
    jnc .u4
    mov byte [es:di + FSS_flares], 255
    jmp short .u4
.u2:
    cmp al, RD_USQUIRE          ; SQUIRE: a BEAM mount's area + 12, to 255
    jne .u4
    push di
    add di, FSS_w
    mov si, 2
.u3:
    mov al, [es:di + FSW_kind]
    and al, 3
    cmp al, 1
    jne .u5
    add byte [es:di + FSW_area], RD_TAREA
    jnc .u5
    mov byte [es:di + FSW_area], 255
.u5:
    add di, FSW_SIZE
    dec si
    jnz .u3
    pop di
.u4:
    inc bx
    cmp bx, 2
    jb .ut
    push cx                     ; [bp - 2]: putil
    cmp byte [es:di + FSS_armour], RD_ARMMAX    ; 5 armour at most ARMOUR_MAX
    jbe .ar
    mov byte [es:di + FSS_armour], RD_ARMMAX
.ar:
    xor dx, dx                  ; 6 THE LOAD: the hold's cargo, count x mass
    xor si, si                  ; (an instance its bare thing's mass; an
.h:                             ; empty cell id 0, whose mass is 0)
    mov ax, [es:RRST_RUN + RRRN_HOLD + si]
    mov cl, ah                  ; CL = the count
    mov bx, rd_imass            ; BX = the mass table XLAT reads
    cmp al, RD_NITEM
    jb .hi
    sub al, RD_IARM
    cmp al, RD_ARMN
    jb .ha
    add al, RD_IARM - RD_IMSN0  ; (2026-12-13, REGULUS-SPEC 19.3) a MISSION
    cmp al, RD_MSNN             ; CRATE, I_MSN0 + slot, weighs CRATE's mass
    jae .hm                     ; (STN's st_item: the panel's hold_mass)
    mov al, RD_ICRATE
    jmp short .hi
.ha:
    mov ah, RRARM_SIZE
    mul ah
    xchg bx, ax
    mov al, [es:RRST_RUN + RRRN_ARMOURY + bx]
    test al, RD_ARMPART
    jz .hw
    and al, 7Fh
    cmp al, RD_NPART
    jae .hm
    mov bx, rd_pmass
    jmp short .hi
.hw:
    cmp al, RD_NW
    jae .hm
    mov bx, rd_wmass
.hi:
    xlat
    mul cl
    add dx, ax
.hm:
    inc si
    inc si
    cmp si, 2 * 32
    jb .h
    mov cl, RD_LOADSH           ; f = (mass << 8) / (mass + (cargo >> 2)),
    shr dx, cl                  ; at least F_MIN (the class's own mass: only
    mov bx, [bp + 2]            ; cargo weighs)
    shl bx, 1
    mov bl, [rd_cls + bx]
    xor bh, bh
    mov ah, bl
    xor al, al
    add bx, dx
    xor dx, dx
    div bx
    cmp ax, RD_FMIN
    jae .f
    mov ax, RD_FMIN
.f:
    xchg cx, ax                 ; CX = f
    mov ax, [es:di + FSS_speed_max]
    call rd_ld
    mov [es:di + FSS_speed_max], ax
    mov ax, [es:di + FSS_rev_max]
    call rd_ld
    mov [es:di + FSS_rev_max], ax
    mov al, [es:di + FSS_turn_rate]
    xor ah, ah
    call rd_ld
    cmp ax, RD_TURNMIN
    jae .t
    mov ax, RD_TURNMIN
.t:
    mov [es:di + FSS_turn_rate], al
    test byte [es:RRST_RUN + RRRN_PERKS + RRPB_JINK], RRPM_JINK
    jz .j                       ; (RR_SIMVER 72, 15.10.3) JINK: the block's
    or byte [es:di + FSS_profile], RD_PSPJINK   ; profile bit
.j:
    pop cx
    pop di
    pop ax
    mov al, cl                  ; AL = the record's `putil`
    ret

; rd_uid - BX = a utility slot (0, 1), [bp + 2] the class: AL = the utility
; it flies (0 the class's stock resolved, U_EMPTY or an id past the table
; none: rrship.util_ids) - and (RR_ABI 149, REGULUS-SPEC 20.16.2) none
; for a slot a talk JAMMED (the RUN block's RRTX_JAM0 << slot:
; rrship.ship_clean). Keeps BX
rd_uid:
    mov al, RRTX_JAM0
    or bx, bx
    jz .j
    shl al, 1
.j:
    test [es:RDSH - RRRN_SHIP + RRRN_TALKX], al
    jnz .z
    mov al, [es:RDSH + RRSH_UTIL + bx]
    or al, al
    jnz .r
    push si
    mov si, [bp + 2]
    shl si, 1
    mov al, [rd_cutil + si + bx]
    pop si
    ret
.r:
    cmp al, RD_NU
    jb .x
.z:
    xor al, al
.x:
    ret

; rd_dnib - AL = a DRIVE grade nibble: CF=1 none (0, or past RD_GMAX), else
; CL = the grade
rd_dnib:
    mov cl, al
    dec al
    cmp al, RD_GMAX
    cmc
    ret

; rd_mden - AX = v, CL = g, BX = den: AX = min(0FFFFh, max(v x (den +
; RD_DSTEP g) / den, v + g)) - a DRIVE grade (rrship.up_den, 12.7.5.3).
; Clobbers CX DX SI
rd_mden:
    xor ch, ch
    mov si, ax
    add si, cx
    jnc .a
    mov si, 0FFFFh
.a:
%if RD_DSTEP != 3
 %error "rd_mden: den + 3g (rrship.DRV_STEP)"
%endif
    mov dx, cx
    shl cx, 1
    add cx, dx
    add cx, bx
    mul cx
    cmp dx, bx                  ; (a quotient past a word: the top)
    jae .t
    div bx
    cmp ax, si
    jae .x
    xchg ax, si
.x:
    ret
.t:
    mov ax, 0FFFFh
    ret

; rd_ld - AX x CX >> 8 (a loaded value). Clobbers DX
rd_ld:
    mul cx
    mov al, ah
    mov ah, dl
    ret

; rd_m8 - AL x CH >> 3 -> AX (an (8 +- g) / 8 step)
rd_m8:
    mul ch
    shr ax, 1
    shr ax, 1
    shr ax, 1
    ret

; rd_m40 - AL x CH / RD_DEN5 -> AX (a five-grade stat's (40 +- 3g) / 40,
; 12.7.5.3). Clobbers BX (writes nothing: rd_derive is image-only, 12.7.13.1)
rd_m40:
    push dx
    mul ch
    xor dx, dx
    mov bx, RD_DEN5
    div bx
    pop dx
    ret

; THE MINIMUM STEP (the owner, 2026-12-12; REGULUS-SPEC 12.7.5.1;
; rrship.up_more, up_less): a grade moves its stat at least a unit a grade.
; rd_mup - AL = v, CH = the multiplier (/8), CL = g: AX = max(v x CH >> 3,
; v + g) - the caller caps it. Clobbers SI
rd_mup:
    xor ah, ah
    mov si, ax
    add al, cl
    adc ah, 0
    xchg si, ax                 ; SI = v + g
    call rd_m8
    cmp ax, si
    jae .x
    xchg ax, si
.x:
    ret

; rd_mdn - AL = v, AH = the floor, CH = the multiplier (/8), CL = g: AL =
; max(floor, min(v x CH >> 3, v - g)). Clobbers SI, AH
rd_mdn:
    push bx
    mov bl, ah
    xor bh, bh                  ; BX = the floor
    xor ah, ah
    mov si, ax
    sub al, cl
    sbb ah, 0
    xchg si, ax                 ; SI = v - g (signed)
    call rd_m8
    cmp ax, si
    jle .a
    xchg ax, si
.a:
    cmp ax, bx
    jge .b
    xchg ax, bx
.b:
    pop bx
    ret

; rd_wup - AL = an upgrade byte, DL = the weapon, ES:DI its record: the
; upgrade applied (rrship.weapon_rec) when the weapon takes it at that grade
; (up_fits, FOCUS to grade 2), else nothing. Clobbers AX BX CX SI
rd_wup:
    mov cl, al
    and cl, 0Fh                 ; CL = the grade
    jz .x
    cmp cl, RD_GMAX
    ja .x
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1                   ; AL = the stat
    jz .x
    cmp al, 12
    ja .x
    mov bl, dl
    xor bh, bh
    shl bx, 1
    mov si, [RD_UPFIT + bx]
    mov ch, cl
    mov cl, al
    shr si, cl
    mov cl, ch
    test si, 1
    jz .x
    cmp al, RD_FOCUS
    jne .g3
    cmp cl, RD_FOCUSCAP
    ja .x
.g3:
    cmp cl, RD_CAP3             ; (12.7.5.3) past grade 3: RATE and POWER
    jbe .go                     ; alone (stats 1, 2)
    cmp al, 2
    ja .x
.go:
    mov bl, al
    xor bh, bh
    shl bx, 1
    jmp [.tab - 2 + bx]
.x:
    ret
.tab:       dw .rate, .power, .sb, .hb, .eff, .x, .pierce, .range, .vel, .seek, .focus, .cool
.rate:                          ; cool x (40 - 3g) / 40 (12.7.5.3), at most
    mov al, FSW_cool            ; cool - g (the minimum step), at least 1
    call .rt
    mov al, [es:di + FSW_kind]  ; (B5, RR_SIMVER 81) a DRAW's full draw
    and al, FWK_MASK | FWK_FXMASK   ; (`lead`) by the same rule
    cmp al, FWK_BEAM | (FWK_FX_DRAW << FWK_FXSH)
    jne .x
    mov al, FSW_lead
.rt:                            ; AL = the field
    push ax
    call .g5
    neg ch
    add ch, RD_DEN5
    pop bx
    xor bh, bh
    push bx
    call .m5
    sub si, bx                  ; SI = v - g (signed)
    pop bx
    cmp ax, si
    jle .r1
    xchg ax, si
.r1:
    cmp ax, 1
    jge .r2
    mov ax, 1
.r2:
    mov [es:di + bx], al
    ret
.power:                         ; dmg x (40 + 3g) / 40 (12.7.5.3), at least
    call .g5                    ; dmg + g x the weapon's POWER STEP (the
    add ch, RD_DEN5             ; minimum step; rd_pstep, RR_SIMVER 81), to
    mov bx, FSW_dmg             ; 255
    call .m5
    push ax
    mov al, bl
    mov bl, dl
    mul byte [rd_pstep + bx]
    add si, ax                  ; SI = dmg + g x step
    pop ax
    cmp ax, si
    jae .p1
    xchg ax, si
.p1:
    mov bx, FSW_dmg
    jmp short .cap
.m5:                            ; BX a field: AX = it x CH / 40, SI = it,
    mov al, [es:di + bx]        ; BX = g
    xor ah, ah
    mov si, ax
    call rd_m40
    mov bl, cl
    xor bh, bh
    ret
.g5:                            ; CH = RD_STEP5 g
%if RD_STEP5 != 3
 %error "rd_wup: 3g (rrship.UP_STEP5)"
%endif
    mov ch, cl
    shl ch, 1
    add ch, cl
    ret
.up8:
    mov ch, 8
    add ch, cl
    mov al, [es:di + bx]
    call rd_mup
.cap:
    or ah, ah
    jz .c1
    mov al, 255
.c1:
    mov [es:di + bx], al
    ret
.range:
    mov bx, FSW_range
    call .up8
    mov al, [es:di + FSW_kind]  ; (12.7.5.5, RR_SIMVER 84) a BOLT reads no
    and al, FWK_MASK            ; range: RANGE lengthens its flight, its
    cmp al, FWK_BOLT            ; life by the same rule
    jne .x
    mov bx, FSW_life
    jmp short .up8
.sb:                            ; SPLIT's high nibble + 2g, -8..7
    mov al, [es:di + FSW_split]
    mov ch, al
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    call .nib
    shl al, 1
    shl al, 1
    shl al, 1
    shl al, 1
    and ch, 0Fh
    or al, ch
    mov [es:di + FSW_split], al
    ret
.hb:                            ; ...the low nibble
    mov al, [es:di + FSW_split]
    mov ch, al
    and al, 0Fh
    call .nib
    and ch, 0F0h
    or al, ch
    mov [es:di + FSW_split], al
    ret
.nib:                           ; AL = a signed nibble: + 2 CL, at most
    cmp al, 8                   ; 4 + CL (the minimum step: 7 at grade 3,
    jb .n1                      ; never before)
    sub al, 16
.n1:
    add al, cl
    add al, cl
    mov ah, cl
    add ah, 4
    cmp al, ah
    jle .n2
    mov al, ah
.n2:
    and al, 0Fh
    ret
.eff:                           ; energy x (8 - 2g) / 8, at most energy
    mov ch, 8                   ; - g (the minimum step), at least 0
    sub ch, cl
    sub ch, cl
    mov al, [es:di + FSW_energy]
    mov ah, 0
    call rd_mdn
    mov [es:di + FSW_energy], al
    ret
.pierce:                        ; + 32 g, to 255
    mov al, 32
    mul cl
    add al, [es:di + FSW_pierce]
    adc ah, 0
    mov bx, FSW_pierce
    jmp .cap
.vel:                           ; speed x (8 + g) / 8, at least speed + g
    mov ch, 8                   ; (the minimum step), to 64 (a bolt) or 127
    add ch, cl
    mov al, [es:di + FSW_speed]
    call rd_mup
    mov bl, 127
    mov bh, [es:di + FSW_kind]
    and bh, 3
    cmp bh, 2
    jne .v1
    mov bl, 64
.v1:
    xor bh, bh
    cmp ax, bx
    jbe .v2
    xchg ax, bx
.v2:
    mov [es:di + FSW_speed], al
    ret
.seek:                          ; the lock x (4 - g) / 4 (= (8 - 2g) / 8),
    mov ch, 8                   ; at most the lock - g (the minimum step),
    sub ch, cl                  ; at least 3; at grade 3 the cone one step
    sub ch, cl                  ; wider
    mov al, [es:di + FSW_area]
    mov ah, 3
    call rd_mdn
    mov [es:di + FSW_area], al
    cmp cl, 3
    jne .k2
    mov al, [es:di + FSW_lead]
    and al, 0Fh
    cmp al, 1
    jbe .k2
    dec byte [es:di + FSW_lead]
.k2:
    ret
.focus:                         ; area + 4g (a bolt's fuse 8g), to 255
    mov al, 4
    mov ah, [es:di + FSW_kind]
    and ah, 3
    cmp ah, 2
    jne .f1
    mov al, 8
.f1:
    mul cl
    add al, [es:di + FSW_area]
    adc ah, 0
    mov bx, FSW_area
    jmp .cap
.cool:                          ; heat a shot - g, at least 1
    mov al, [es:di + FSW_lead]
    sub al, cl
    jbe .o1
    cmp al, 1
    jae .o2
.o1:
    mov al, 1
.o2:
    mov [es:di + FSW_lead], al
    ret
%endif
