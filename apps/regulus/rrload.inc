; =============================================================================
; os8088 - apps/regulus/rrload.inc - Regulus Run's CARGO LOAD, shared as SOURCE
;
; The cargo's part of the derivation (REGULUS-SPEC 19.3, rrship.derive and
; rrship.rederive): the hold's mass, the ship's mass (the class's and its
; fitted parts'), the load factor f = max(F_MIN, (mass << 8) / (mass +
; (cargo >> LOAD_SH))) and f applied to speed_max, rev_max and turn_rate
; (turn_rate at least TURN_MIN). ONE source for STN (st_fit, st_pstat) and
; for the flight's re-derive after a pick-up or a breach (FLT's fl_derive,
; RRSL_PSTAT 2; Wave H6, RR_ABI 73). The tables are rrship.py's
; (rrloadt.inc, emitted with the fence). When the guest's whole derivation
; lands (rrderive.inc, the docking wave) fl_derive calls it instead and this
; include is what STN alone keeps, or goes.
;
; Every routine runs with DS = STATE (the RUN block at RRST_RUN) and ES =
; the calling module (the tables). None calls the kernel or another module.
; =============================================================================
%include "rrloadt.inc"

; rl_cargo - the hold's cargo, tonnes: the sum of count x mass over the 32
; cells -> DX. Clobbers AX BX CX SI
rl_cargo:
    xor dx, dx
    xor bx, bx
.h:
    mov ax, [RRST_RUN + RRRN_HOLD + bx]
    or al, al
    jz .n
    call rl_imassof
    mul ah
    add dx, ax
.n:
    inc bx
    inc bx
    cmp bx, 64
    jb .h
    ret

; rl_imassof - AL = an item -> AL its mass a unit (an UPGRADED INSTANCE,
; 240 + n: its ARMOURY entry's bare weapon or part; an id nothing knows: 0).
; AH kept. Clobbers CX SI
rl_imassof:
    xor ch, ch
    cmp al, RL_NITEM
    jae .i
    mov cl, al
    mov si, cx
    mov al, [es:rl_imass + si]
    ret
.i:
    sub al, RL_IARM
    jb .z
    cmp al, RL_ARMN
    jae .z
    mov cl, al
    mov si, cx
    shl si, 1
    add si, cx                  ; the entry: 3 n
    mov al, [RRST_RUN + RRRN_ARMOURY + si]
    mov cl, al
    and cl, 7Fh
    mov si, cx
    test al, RL_ARMPART
    jz .w
    cmp cl, RL_NPART
    jae .z
    mov al, [es:rl_pmass + si]
    ret
.w:
    cmp cl, RL_NW
    jae .z
    mov al, [es:rl_wmass + si]
    ret
.z:
    xor al, al
    ret

; rl_mass - the ship's mass: its class's and the four fitted PARTS' (the
; ship record's RRSH_PARTS 2..5; 0 the stock, none) -> BX, at most 255.
; Clobbers CX SI
rl_mass:
    mov bl, [RRST_RUN + RRRN_SHIP + RRSH_CLASS]
    xor bh, bh
    cmp bl, RL_NCLASS
    jb .c
    xor bl, bl
.c:
    mov bl, [es:rl_cmass + bx]
    mov si, 2
    xor ch, ch
.p:
    mov cl, [RRST_RUN + RRRN_SHIP + RRSH_PARTS + si]
    cmp cl, RL_NPART
    jae .pn
    push si
    mov si, cx
    mov cl, [es:rl_pmass + si]
    pop si
    add bx, cx
.pn:
    inc si
    cmp si, 6
    jb .p
    cmp bx, 255
    jbe .x
    mov bx, 255
.x:
    ret

; rl_load - DX = the cargo (rl_cargo) -> AX = the load factor f, 8.8.
; Clobbers BX CX DX SI
rl_load:
    mov cl, RL_LOADSH
    shr dx, cl
    call rl_mass
    mov ax, bx
    add bx, dx
    xor dx, dx
    mov dl, ah
    mov ah, al
    xor al, al
    div bx
    cmp ax, RL_FMIN
    jae .f
    mov ax, RL_FMIN
.f:
    ret

; rl_apply - AX = f, DI -> a STAT block in DS: speed_max and rev_max x f
; >> 8, turn_rate max(TURN_MIN, turn_rate x f >> 8). Clobbers AX CX DX
rl_apply:
    mov cx, ax
    mov ax, [di + FSS_speed_max]
    mul cx
    mov al, ah
    mov ah, dl
    mov [di + FSS_speed_max], ax
    mov ax, [di + FSS_rev_max]
    mul cx
    mov al, ah
    mov ah, dl
    mov [di + FSS_rev_max], ax
    mov al, [di + FSS_turn_rate]
    xor ah, ah
    mul cx
    mov al, ah
    mov ah, dl
    cmp ax, RL_TURNMIN
    jae .t
    mov ax, RL_TURNMIN
.t:
    mov [di + FSS_turn_rate], al
    ret
