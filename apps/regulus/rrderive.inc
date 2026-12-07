; =============================================================================
; os8088 - apps/regulus/rrderive.inc - THE DERIVED SHIP (REGULUS-SPEC 12.7.11;
; RR_ABI 66): the stat block FLT flies, made from the RUN block's SHIP RECORD
; and its hold - rrship.derive_ship, NORMATIVE (t_regulus_save holds FLT's
; copy to it, t_regulus_stn STN's). One source, assembled into both modules
; that need it: FLT at a CONTINUE's setup (fl_shipin), STN at the dock's
; LEAVE and after every change to the hold (st_pstat).
;
; The includer supplies: RD_STOCK (class 0's stock STAT block, FSS_SIZE a
; class: rrship.derive(class)), RD_WREC (the engine record of every weapon
; id, FSW_SIZE each: rrarms.inc's rrw_rec), rrdtab.inc (its rd_* tables) and
; rrsimeq.inc / rrabi.inc's names. Every byte of the record is taken as the
; file is hostile (rrship.ship_clean): an id past a table is EMPTY or stock,
; an upgrade the weapon does not take is none.
; =============================================================================
RDSH        equ RRST_RUN + RRRN_SHIP

; rd_derive - ES = STATE, DI -> FSS_SIZE bytes in STATE, DS = the module:
; the derived block there. Clobbers AX BX CX DX SI BP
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
    mov [es:di + FSS_drive], al
.pn:
    inc bx
    cmp bx, 6
    jb .pt
    mov bx, RRSH_UPG + 4        ; 4 THE SHIELD's and THE PLANT's upgrades
.up:                            ; (a stat 1..2, a grade 1..3, else none)
    mov al, [es:RDSH + bx]
    mov cl, al
    and cl, 0Fh
    jz .un
    cmp cl, 3
    ja .un
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    jz .un
    cmp al, 2
    ja .un
    cmp bx, RRSH_UPG + 6
    jae .pl
    cmp al, 1
    jne .rg
    mov al, 25                  ; CAPACITY: shield_max + 25 g, to 0FFFFh
    mul cl
    add [es:di + FSS_shield_max], ax
    jnc .un
    mov word [es:di + FSS_shield_max], 0FFFFh
    jmp short .un
.rg:
    mov ch, 8                   ; REGULATOR: shield_delay x (8 - g) / 8
    sub ch, cl
    mov al, [es:di + FSS_shield_delay]
    call rd_m8
    mov [es:di + FSS_shield_delay], al
    jmp short .un
.pl:
    cmp al, 1
    jne .st
    cmp cl, 2                   ; OUTPUT: +1 at grades 2 and 3
    jb .un
    inc byte [es:di + FSS_plant]
    jmp short .un
.st:
    shl cl, 1                   ; STORE: energy_max x (8 + 2g) / 8, to 0FFFFh
    add cl, 8
    xor ch, ch
    mov ax, [es:di + FSS_energy_max]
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
    mov [es:di + FSS_energy_max], ax
.un:
    inc bx
    cmp bx, RRSH_UPG + 8
    jb .up
    cmp byte [es:di + FSS_armour], RD_ARMMAX    ; 5 armour at most ARMOUR_MAX
    jbe .ar
    mov byte [es:di + FSS_armour], RD_ARMMAX
.ar:
    xor dx, dx                  ; 6 THE LOAD: the hold's cargo, count x mass
    xor bx, bx                  ; (an instance its bare thing's mass)
.h:
    mov ax, [es:RRST_RUN + RRRN_HOLD + bx]
    or al, al
    jz .hn
    mov cl, ah                  ; CL = the count
    xor si, si
    cmp al, RD_NITEM
    jb .hi
    sub al, RD_IARM
    cmp al, RD_ARMN
    jae .hm
    mov ah, 3
    mul ah
    xchg si, ax
    mov al, [es:RRST_RUN + RRRN_ARMOURY + si]
    xor si, si
    test al, RD_ARMPART
    jz .hw
    and al, 7Fh
    cmp al, RD_NPART
    jae .hm
    mov si, rd_pmass - rd_imass
    jmp short .hi
.hw:
    cmp al, RD_NW
    jae .hm
    mov si, rd_wmass - rd_imass
.hi:
    xor ah, ah
    add si, ax
    mov al, [rd_imass + si]
    mul cl
    add dx, ax
.hm:
.hn:
    add bx, 2
    cmp bx, 2 * 32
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
    pop di
    pop ax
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

; rd_wup - AL = an upgrade byte, DL = the weapon, ES:DI its record: the
; upgrade applied (rrship.weapon_rec) when the weapon takes it at that grade
; (up_fits, FOCUS to grade 2), else nothing. Clobbers AX BX CX SI
rd_wup:
    mov cl, al
    and cl, 0Fh                 ; CL = the grade
    jz .x
    cmp cl, 3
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
    jne .go
    cmp cl, RD_FOCUSCAP
    ja .x
.go:
    mov bl, al
    xor bh, bh
    shl bx, 1
    jmp [.tab - 2 + bx]
.x:
    ret
.tab:       dw .rate, .power, .sb, .hb, .eff, .x, .pierce, .range, .vel, .seek, .focus, .cool
.rate:                          ; cool x (8 - g) / 8, at least 1
    mov ch, 8
    sub ch, cl
    mov al, [es:di + FSW_cool]
    call rd_m8
    or al, al
    jnz .r1
    inc ax
.r1:
    mov [es:di + FSW_cool], al
    ret
.power:                         ; dmg x (8 + g) / 8, to 255
    mov bx, FSW_dmg
.up8:
    mov ch, 8
    add ch, cl
    mov al, [es:di + bx]
    call rd_m8
.cap:
    or ah, ah
    jz .c1
    mov al, 255
.c1:
    mov [es:di + bx], al
    ret
.range:
    mov bx, FSW_range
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
.nib:                           ; AL = a signed nibble: + 2 CL, clamped
    cmp al, 8
    jb .n1
    sub al, 16
.n1:
    add al, cl
    add al, cl
    cmp al, 7
    jle .n2
    mov al, 7
.n2:
    and al, 0Fh
    ret
.eff:                           ; energy x (8 - 2g) / 8
    mov ch, 8
    sub ch, cl
    sub ch, cl
    mov al, [es:di + FSW_energy]
    call rd_m8
    mov [es:di + FSW_energy], al
    ret
.pierce:                        ; + 32 g, to 255
    mov al, 32
    mul cl
    add al, [es:di + FSW_pierce]
    adc ah, 0
    mov bx, FSW_pierce
    jmp short .cap
.vel:                           ; speed x (8 + g) / 8, to 64 (a bolt) or 127
    mov ch, 8
    add ch, cl
    mov al, [es:di + FSW_speed]
    call rd_m8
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
.seek:                          ; the lock x (4 - g) / 4, at least 3; at
    mov ch, 4                   ; grade 3 the cone one step wider
    sub ch, cl
    mov al, [es:di + FSW_area]
    mul ch
    shr ax, 1
    shr ax, 1
    cmp ax, 3
    jae .k1
    mov al, 3
.k1:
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
