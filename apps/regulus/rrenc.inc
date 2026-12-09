; =============================================================================
; os8088 - apps/regulus/rrenc.inc - NAV's ENCOUNTERS (REGULUS-SPEC 23; waves
; E1 and E2 of docs/plans/REGULUS-ENCOUNTERS-PLAN.md): the EVENT on a first
; ARRIVAL at a place, and the SHORT INTERCEPT that pulls a jump out short of
; one. tools/rrenc.py is the reference - `poi_entry` the roll and the pick,
; CORE the built-in records - and tests/unit/t_regulus_encmod.py holds this
; code to it. Included by rrnav.asm after rrsite.inc (si_civil, si_fight,
; SI_FAC: the ship an encounter places is a site's ship by another door,
; 22.15.5).
;
; THE LIVE STATE (23.9) is NE, 16 bytes past the NAV block's NVB_SIZE: inside
; RRNV_MAX, OUTSIDE the checkpoint CRC (rrsim.checksum covers NVB_SIZE bytes)
; and not saved - a CONTINUE forfeits an event in progress (23.5.6). What IS
; kept is the place's WHERE YOU HAVE BEEN bit (RRRN_VMAP, 17.12.1.4): the fire
; sets it, and a set bit rolls nothing again. The roll is rrgal.Stream(mix(mix(
; gseed, node), poi ^ ROLL_SALT)) - never the simulation's draw (23.5.2) - so
; leaving and coming back, a CONTINUE and the host all roll the same.
;
; E1-E2 KEEP NO TABLE: an entry is computed when it is asked (ne_entry; the
; arrival, the departure), which with no PLACED record is the table's entry
; byte for byte (rrenc.poi_entry, its selfcheck). E3's pool is the run's and
; its placed records want the table; it builds it in THE RUN'S RAM.
; =============================================================================

; (NE_*, NES_*: rrnavq.inc - SCR reads them too; rrnav.asm asserts NE lies
; past NVB_SIZE)

; --- THE RECORD (23.3, rrenc.record_bytes) ----------------------------------
ER_TRIG     equ 0
ER_STAND    equ 1
ER_PLACES   equ 2
ER_FACS     equ 4
ER_TIERS    equ 5
ER_WEIGHT   equ 6
ER_SPAWN    equ 7
ER_SHIP     equ 8
ER_SFAC     equ 9
ER_CHUNK    equ 10
ER_NODE     equ 11
ER_V0       equ 12
ER_V1       equ 14
ER_SIZE     equ 16
TRIG_SHORT  equ 1
TRIG_ARRIVE equ 2
EF_PLACED   equ 08h
EF_ATONCE   equ 10h
EF_CORE     equ 20h
SP_NONE     equ 0
SP_FIGHT    equ 1
SP_HOLD     equ 2
SP_CIVIL    equ 3
SP_CIVFIGHT equ 4
PC_SITE     equ 9
PCM_NOTHING equ (1 << (NVK_SUN - 1)) | (1 << (NVK_PLANET - 1)) | (1 << (NVK_NEBULA - 1)) | (1 << (NVK_COMET - 1))
PCM_SHORT   equ ((1 << 10) - 1) & ~(1 << (NVK_STATION - 1))
ODDS_NOTHING equ 205                ; (23.5.1: the owner's numbers, 256ths)
ODDS_SOME   equ 26
ODDS_GATE   equ 26
ROLL_SALT   equ 3A5Dh
CHUNK_STORE equ 0FFh                ; (E1-E2) the talk is the topic store's
STAND_SHORT equ 24                  ; x 64 su (STAND_UNIT)

; ENCREC talk, trig | flags, stand, places, facs, weight, spawn, sfac, v0, v1
; (tiers 0..7, ship 0: the faction's own hull as a site's, chunk the store)
%macro ENCREC 10
    db %2, %3
    dw %4
    db %5, 70h, %6, %7, 0, %8, CHUNK_STORE, RRTK_%1
    dw %9, %10
%endmacro

; THE BUILT-IN RECORDS (rrenc.CORE; their talks apps/regulus/art/talks/
; encounters.txt). ne_core is the pool until E3
ne_core:
    ENCREC ENCSUN,  TRIG_ARRIVE | EF_CORE | EF_ATONCE, 0, 1 << (NVK_SUN - 1), 0, 8, SP_NONE, 0, 0, 0
    ENCREC ENCNEB,  TRIG_ARRIVE | EF_CORE | EF_ATONCE, 0, 1 << (NVK_NEBULA - 1), 0, 8, SP_NONE, 0, 0, 0
    ENCREC ENCCOM,  TRIG_ARRIVE | EF_CORE | EF_ATONCE, 0, 1 << (NVK_COMET - 1), 0, 8, SP_NONE, 0, 0, 0
    ENCREC ENCSURV, TRIG_ARRIVE | EF_CORE, 0, 1 << (NVK_PLANET - 1), 0, 8, SP_CIVFIGHT, 1, 90, 0
    ENCREC ENCTRAD, TRIG_SHORT | EF_CORE, STAND_SHORT, PCM_SHORT, 0, 6, SP_CIVIL, 1, 150, 110
    ENCREC ENCPATR, TRIG_SHORT | EF_CORE, STAND_SHORT, PCM_SHORT, 1 << 3, 12, SP_HOLD, 4, 40, 0
    ENCREC ENCPROS, TRIG_SHORT | EF_CORE, STAND_SHORT, (1 << (NVK_BELT - 1)) | (1 << (NVK_COMET - 1)) | (1 << (NVK_WRECK - 1)), 0, 8, SP_CIVFIGHT, 2, 60, 0
ne_core_end:
NE_NCORE    equ (ne_core_end - ne_core) / ER_SIZE

; ne_reset - (nv_reinit: NEW RUN, CONTINUE, a fresh flight) no encounter
; live, and HERE is not an ARRIVAL (23.5.4's entry place: the player did not
; arrive there). Clobbers AX CX DI
ne_reset:
    push es
    push ds
    pop es
    mov di, NE
    mov cx, NE_SIZE / 2
    xor ax, ax
    cld
    rep stosw
    pop es
    mov al, [NV + NVB_HERE]
    mov [NE_LAST], al
    ret

; ne_vbit - BL = a POI -> ZF=0: its WHERE YOU HAVE BEEN bit is set (the run's
; node's word, RRRN_VMAP). AX = the bit, SI = the word's offset. Keeps BX
ne_vbit:
    push cx
    mov cl, bl
    mov ax, 1
    shl ax, cl                      ; (a POI past 15: shifted out, no bit -
    mov si, RN + RRRN_VMAP          ; as si_tick's)
    mov cl, [RN + RRRN_NODE]
    xor ch, ch
    add si, cx
    add si, cx
    pop cx
    test [si], ax
    ret

; ne_draw - AL = the roll stream's next draw (rrgal.Stream: the LCG's high
; byte). Clobbers DX
ne_draw:
    mov ax, 25173
    mul word [NE_SEED]
    add ax, 13849
    mov [NE_SEED], ax
    mov al, ah
    ret

; ne_entry - BL = a POI of RRST_SYS, AL = 1 when it is arrived THROUGH (a
; lane's gate) -> CF=0 AL = the record waiting there (ne_core's index); CF=1
; none (rrenc.poi_entry: the bit, the roll, the pick - 23.5.2, 23.5.3).
; DS = STATE, ES = ours. Clobbers AX BX CX DX SI DI
ne_entry:
    mov [NE_THRU], al
    mov [NE_I], bl
    call ne_vbit
    jnz .no
    xor bh, bh
    call nv_poi
    mov al, [si + 5]                ; THE CLASS: the kind - 1, or a SITE
    dec ax
    cmp byte [si + 5], NVK_NEBULA
    jbe .c
    test byte [si + 9], 15
    jz .c
    mov al, PC_SITE
.c:
    mov [NE_CLS], al
    mov ah, ODDS_GATE               ; THE ODDS: a gate, or arrived through
    cmp byte [NE_THRU], 0
    jne .o
    cmp al, NVK_GATE - 1
    je .o
    mov ah, ODDS_SOME
    mov cl, al
    mov dx, 1
    shl dx, cl
    test dx, PCM_NOTHING
    jz .o
    mov ah, ODDS_NOTHING
.o:
    mov [NE_ODDS], ah
    mov ax, [RN + RRRN_GSEED]       ; THE STREAM: mix(mix(gseed, node), poi ^
    mov bl, [RN + RRRN_NODE]        ; ROLL_SALT)
    xor bh, bh
    call g_mix
    mov bl, [NE_I]
    xor bh, bh
    xor bx, ROLL_SALT
    call g_mix
    mov [NE_SEED], ax
    call ne_draw                    ; THE ROLL
    cmp al, [NE_ODDS]
    jae .no
    xor di, di                      ; THE PICK: the eligible weights' sum...
    call .walk
    or di, di
    jz .no
    call ne_draw                    ; ...x = ((d << 8) | d) x sum >> 16...
    mov ch, al
    call ne_draw
    mov ah, ch
    mul di
    mov di, dx
    inc di                          ; ...and the walk to it (x < w: x + 1 <= w)
    call .walk
    mov al, cl
    clc
    ret
.no:
    stc
    ret
; .walk - DI = 0: the sum of the eligible weights -> DI; DI = x + 1 > 0: the
; record where the running weight first reaches DI -> CL its index (the
; last eligible when none: rrenc.pick's). Clobbers AX BX CX DX SI
.walk:
    mov si, ne_core
    xor cx, cx
    mov dx, di                      ; DX: the walk's target (0: summing)
.wl:
    mov al, [es:si + ER_TRIG]
    test al, EF_PLACED
    jnz .wn
    and al, 7
    cmp al, TRIG_SHORT
    je .wp
    cmp al, TRIG_ARRIVE
    jne .wn
.wp:
    mov ax, [es:si + ER_PLACES]     ; its classes hold the place's
    mov bl, cl
    mov cl, [NE_CLS]
    shr ax, cl
    mov cl, bl
    test al, 1
    jz .wn
    mov al, [es:si + ER_FACS]       ; its factions the holder's (0: any)
    or al, al
    jz .wt
    mov bl, [SY + 14]
    or bl, bl
    jz .wn
    push cx
    mov cl, bl
    dec cl
    shr al, cl
    pop cx
    test al, 1
    jz .wn
.wt:
    mov al, [es:si + ER_TIERS]      ; its tiers the node's
    mov ah, al
    and al, 15
    cmp [SY + 13], al
    jb .wn
    shr ah, 1
    shr ah, 1
    shr ah, 1
    shr ah, 1
    cmp [SY + 13], ah
    ja .wn
    mov al, [es:si + ER_WEIGHT]
    xor ah, ah
    or dx, dx
    jnz .wg
    add di, ax                      ; summing
    jmp short .wn
.wg:
    mov ch, cl                      ; (the last eligible: CH)
    cmp dx, ax
    jbe .wf
    sub dx, ax
.wn:
    add si, ER_SIZE
    inc cl
    cmp cl, NE_NCORE
    jb .wl
    mov cl, ch
    ret
.wf:
    ret

; ne_check - EVERY RUN TICK, before si_tick sets HERE's bit: a ship's
; encounter over when its ship is gone; HERE changed - an ARRIVAL - and its
; bit clear: its entry, and a record there fires (23.5.5). DS = STATE, ES =
; ours. Clobbers all but DS ES BP
ne_check:
    cmp word [RN + RRRN_MAGIC], 'RN'
    jne .x
    test byte [RN + RRRN_FLAGS], RRRNF_ALIVE
    jz .x
    cmp byte [NE_STATE], NES_SHIP   ; THE SHIP GONE (killed, fled, left): the
    jne .a                          ; encounter over
    test byte [FS_flags], FSF_ENEMY
    jnz .a
    cmp byte [NV + NVB_SPAWN], 0
    jne .a
    mov byte [NE_STATE], NES_NONE
.a:
    mov bl, [NV + NVB_HERE]
    cmp bl, [NE_LAST]
    je .x
    mov [NE_LAST], bl
    cmp bl, 0FFh
    je .x
    xor al, al
    call ne_entry
    jc .x
    mov bl, [NE_I]
    jmp short ne_fire
.x:
    ret

; ne_lane - a lane's ARRIVAL (rrlane.inc, the node already the run's): the
; gate arrived THROUGH rolls with the gate's odds and fires at once if hit
; (23.5.4 3). Clobbers all but DS ES BP
ne_lane:
    mov byte [NE_STATE], NES_NONE
    mov bl, [NV + NVB_HERE]
    mov [NE_LAST], bl
    mov al, 1
    call ne_entry
    jc ne_check.x
    mov bl, [NE_I]
;   (falls into ne_fire)

; ne_fire - AL = a record, BL = its place: THE FIRE (23.5.5) - the place's
; bit set (resolved: nothing brings it back), the segment's recording LOST
; (22.11), the talk's node and values for SCR, and the ship placed as a
; site's is (si_civil, si_fight: the record's faction, 0 the holder's; HOLD
; the parley's profile, so it holds and hails). Clobbers all but DS ES BP
ne_fire:
    mov [NE_REC], al
    mov [NE_POI], bl
    push ax
    call ne_vbit
    or [si], ax
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST
    pop ax
    mov ah, ER_SIZE
    mul ah
    add ax, ne_core
    mov si, ax
    mov al, [es:si + ER_TRIG]
    mov [NE_TRIG], al
    mov al, [es:si + ER_NODE]
    mov [NE_NODE], al
    mov ax, [es:si + ER_V0]
    mov [NE_V0], ax
    mov ax, [es:si + ER_V1]
    mov [NE_V1], ax
    mov byte [NE_STATE], NES_TALK
    mov al, [es:si + ER_SPAWN]
    and al, 7
    jz .x
    mov byte [NE_STATE], NES_SHIP
    mov ah, [es:si + ER_SFAC]
    mov [SI_FAC], ah
    mov ah, [es:si + ER_SHIP]
    push ax
    cmp al, SP_CIVIL
    jae .c
    call si_fight                   ; FIGHT, HOLD: a fighter of the faction's
    pop ax                          ; ladder, ENEMY_HU ahead, INTERCEPTED
    cmp al, SP_HOLD
    jne .h
    mov byte [NV + NVB_SPAWN + 2], FSPAWN_PARLEY
    jmp short .h
.c:
    call si_civil                   ; CIVIL: the faction's civil hull abeam
    pop ax
    mov dl, FSPAWN_CIVIL | 2        ; (its own FIGHTS BACK bit the record's)
    cmp al, SP_CIVFIGHT
    jne .cp
    mov dl, FSPAWN_CIVIL | FSPAWN_FIGHTS
.cp:
    mov [NV + NVB_SPAWN + 2], dl
.h:
    or ah, ah                       ; (a record's own hull)
    jz .x
    mov [NV + NVB_SPAWN + 1], ah
.x:
    ret

; ne_arm - a jump DEPARTS (SPOOL -> JUMP): any live encounter is left behind;
; the destination's entry a SHORT record: armed, to fire at its stand-off.
; Clobbers all but DS ES BP
ne_arm:
    mov byte [NE_STATE], NES_NONE
    mov byte [NE_LAST], 0FFh
    cmp word [RN + RRRN_MAGIC], 'RN'
    jne .x
    test byte [RN + RRRN_FLAGS], RRRNF_ALIVE
    jz .x
    mov bl, [NV + NVB_DEST]
    cmp bl, 0FFh
    je .x
    xor al, al
    call ne_entry
    jc .x
    mov [NE_REC], al
    mov ah, ER_SIZE
    mul ah
    mov si, ax
    mov al, [es:ne_core + si + ER_TRIG]
    and al, 7
    cmp al, TRIG_SHORT
    jne .x                          ; (an ARRIVE waits for the arrival)
    mov al, [NE_I]
    mov [NE_POI], al
    mov byte [NE_STATE], NES_ARMED
.x:
    ret

; ne_stand - a JUMP tick (after its fuel): a SHORT armed for the jump's
; destination and the ship inside its stand-off of the stop point -> CF=1
; FIRED (the caller drops out where it is, the destination pinned: 23.4.3).
; Clobbers AX BX CX DX SI
ne_stand:
    cmp byte [NE_STATE], NES_ARMED
    jne .no
    xor si, si
.v:
    mov ax, [NV + NVB_PS + si]
    sub ax, [NV + NVB_P + si]
    mov [NP_V + si], ax
    inc si
    inc si
    cmp si, 6
    jb .v
    mov si, NP_V
    call nv_sq3                     ; DX:AX = |Ps - P|^2
    push dx
    push ax
    mov al, [NE_REC]
    mov ah, ER_SIZE
    mul ah
    mov si, ax
    mov al, [es:ne_core + si + ER_STAND]
    mov ah, 64                      ; (STAND_UNIT)
    mul ah
    mul ax                          ; DX:AX = stand^2
    pop bx
    pop cx
    cmp cx, dx
    ja .no
    jb .f
    cmp bx, ax
    ja .no
.f:
    mov al, [NE_REC]
    mov bl, [NE_POI]
    call ne_fire
    stc
    ret
.no:
    clc
    ret
