; =============================================================================
; os8088 - apps/regulus/rrgen.inc - THE SYSTEM GENERATOR (REGULUS-SPEC 18,
; Wave G1): a system record (17.2) from a 16-bit seed and a tier, written
; into RRST_SYS. %included by NAV (rrnav.asm, slot M2) only.
;
; It EQUALS tools/rrgal.py's generate / attempt / check / make_name /
; pick_word, byte for byte (tests/unit/t_regulus_genmod.py runs this code
; under unicorn against `rrgal.py emit` over thousands of seeds): one LCG
; draw a decision, in rrgal's order, the same integer arithmetic. The rule
; tables and the name syllables are DATA, `rrgal.py --emit` ->
; build/rrgen/rrgent.inc, never copied by hand.
;
; Pure computation: no kernel call, no file, no segment named or added to
; (18.14). DS = STATE throughout (the record, the work area in NAV's derived
; scratch RRST_NPRIV, which the block build that follows rebuilds anyway),
; ES = this module (its tables) except inside a string compare, which puts
; ES back.
; =============================================================================

; --- the work area: NP + 80 .. NP + 383 (NP_TRUE .. NP_TD: rebuilt after) ----
RG_NAMES    equ NP + 80         ; 16 x 8: each record index's name, as made
RG_STAND    equ NP + 208        ; 16 dw: a POI's stand (check)
RG_NM       equ NP + 240        ; 16: the name being made, zero-padded
RG_SEED     equ NP + 256        ; dw the stream
RG_TIERP    equ NP + 258        ; dw -> the tier's row (ours)
RG_TRY      equ NP + 260        ; db attempts begun
RG_MIN      equ NP + 261        ; db 1: the fallback attempt
RG_NPL      equ NP + 262        ; db planets
RG_NST      equ NP + 263        ; db stations
RG_BELT     equ NP + 264        ; db 1: a belt (in this order: the cap's)
RG_NEB      equ NP + 265        ; db 1: a nebula
RG_BCN      equ NP + 266        ; db 1: a beacon
RG_WRK      equ NP + 267        ; db 1: a wreck
RG_NG       equ NP + 268        ; db gates
RG_BB       equ NP + 269        ; db the belt's band
RG_NFREE    equ NP + 270        ; db bands free
RG_FREE     equ NP + 271        ; 5 db
RG_BANDS    equ NP + 276        ; 5 db: each planet's band, ascending
RG_ORD      equ NP + 281        ; 5 db: planets by |band - 1|, stable
RG_RIX      equ NP + 286        ; 5 db: a planet's record index
RG_SIX      equ NP + 291        ; 5 db: its station's, 0 none
RG_A        equ NP + 296        ; dw the planets' angle walk
RG_N        equ NP + 298        ; db the next record index
RG_NZ       equ NP + 299        ; db zones
RG_G0       equ NP + 300        ; db the first gate's index
RG_ML       equ NP + 301        ; db a name's longest
RG_X        equ NP + 302        ; dw polar's out
RG_Y        equ NP + 304        ; dw
RG_R        equ NP + 306        ; dw polar's radius
RG_I        equ NP + 308        ; dw a loop's index (the high byte stays 0)
RG_TIER     equ NP + 310        ; db the context's tier (the head's)
RG_FAC      equ NP + 311        ; db the context's faction (0: drawn)
RG_CSEED    equ NP + 312        ; dw the context's seed (the head's)
RG_W        equ NP + 314        ; dw scratch
RG_LEN      equ NP + 316        ; db the name's length
RG_BAR      equ NP + 317        ; db a gate's bearing scratch
RG_FAR      equ NP + 318        ; dw the far gate's bearing
RG_K        equ NP + 320        ; db a name's tries left; pick_word's count
RG_PI       equ NP + 321        ; db pick_word's i
RG_MIDF     equ NP + 322        ; db make_name's middle
RG_PW       equ NP + 323        ; db pick_word's word, as copied (GENVER 2)
RG_POI      equ NP + 324        ; dw -> the planet being made
RG_CLS      equ NP + 326        ; dw -> its class (ours)
RG_GB       equ NP + 328        ; 4 dw: the gates' bearings, in record order
RG_GNAMES   equ NP + 336        ; 4 x 8: the gates' names (DS)
RG_GJ       equ NP + 368        ; 4 db: a galaxy gate's far node (sorting)
RG_CTX      equ NP + 372        ; db 1: a GALAXY context (18.17), 0 standalone
RG_NGC      equ NP + 373        ; db the context's gates
RG_TKB      equ NP + 374        ; dw -> the names taken (rg_taken, rg_keep)
RG_TKN      equ NP + 376        ; db how many there are room for
RG_STARP    equ NP + 378        ; dw -> the context's star name (DS)
RG_S1       equ NP + 380        ; db the context's first SECONDARY (0 none; GENVER 6)
RG_S2       equ NP + 381        ; db ...its second
RG_FODD     equ NP + 382        ; db its JUMP FUEL ODDS (0: the tier's; the head's byte 15)
RG_NK       equ NP + 383        ; db the non-home stations met (21.5)
%if RG_NK + 1 > NP_V
 %error "rrgen: the work area reaches NAV's scratch vectors"
%endif

RGK_SUN     equ 1               ; kinds (rrnav K_*)
RGK_PLANET  equ 2
RGK_NEBULA  equ 3
RGK_STATION equ 4
RGK_GATE    equ 5
RGK_BELT    equ 6
RGK_BEACON  equ 7
RGK_WRECK   equ 8
RGK_COMET   equ 9

%macro RG_RNG 1                 ; AL (= AX) = range(%1)
    mov cl, %1
    call rg_rng
%endmacro

; rg_gen - AX = the seed, DL = the tier, DH = the faction (0: the stations
; draw theirs) -> RRST_SYS is the system rrgal.generate makes of that
; context (standalone gates, rule set 0). rg_genc - the same with the
; context RG_CTX says: 1, a galaxy node's (18.17: RG_NGC gates at RG_GB,
; named RG_GNAMES, the star named at RG_STARP; rg_node sets them). Clobbers
; everything but DS, ES, BP
; RG_SNDPOLL - RR_SNDPOLL from the generators' loops (here and rrgalg.inc), whose DS is STATE: the
; module's own DS (ES here) for the macro's while. Keeps every register
%macro RG_SNDPOLL 0
    push ds
    push es
    pop ds
    RR_SNDPOLL
    pop ds
%endmacro
rg_gen:
    mov byte [RG_CTX], 0
    mov word [RG_S1], 0         ; (standalone: no secondaries, the tier's
    mov byte [RG_FODD], 0       ; fuel odds)
rg_genc:
    cld
    mov word [RG_TKB], RG_NAMES
    mov byte [RG_TKN], 16
    mov [RG_SEED], ax
    mov [RG_CSEED], ax
    mov [RG_TIER], dx           ; (and RG_FAC)
    mov al, dl
    cmp al, RG_NTIER - 1
    jbe .t
    mov al, RG_NTIER - 1
.t:
    mov ah, RGT_SIZE
    mul ah
    add ax, rg_tiers
    mov [RG_TIERP], ax
    mov byte [RG_TRY], 0
.att:
    RG_SNDPOLL                  ; (an attempt: the sound keeps time, 14.2)
    inc byte [RG_TRY]
    xor al, al
    cmp byte [RG_TRY], RG_MAX_TRIES
    jbe .m
    inc ax                      ; the FALLBACK: passes by construction
.m:
    mov [RG_MIN], al
    call rg_attempt
    cmp byte [RG_MIN], 0
    jne .ok
    call rg_check
    jc .att
.ok:                            ; each POI's zone byte (zone_of)
    xor bx, bx
.z:
    call rg_yield               ; (a lane's slice may end here: 18.20)
    cmp bl, [SY + 3]
    jae .x
    call nv_poi
    mov ax, [si]
    mov [NP_R], ax
    mov ax, [si + 2]
    mov [NP_R + 2], ax
    push bx
    push si
    call nv_zone
    pop si
    pop bx
    mov [si + 11], dl
    cmp byte [si + 5], RGK_STATION
    je .zs                      ; (GENVER 6, 21.5) ANY OTHER POI's faction:
    call rg_zfac                ; its zone's table's
    mov [si + 10], al
.zs:
    inc bx
    jmp short .z
.x:
    ret

; --- the stream --------------------------------------------------------------
; rg_draw - AX = the draw (0..255), the stream advanced. Clobbers DX
rg_draw:
    call rg_yield               ; (a lane's slice may end here: 18.20)
    mov ax, 25173
    mul word [RG_SEED]
    add ax, 13849
    mov [RG_SEED], ax
    mov al, ah
    xor ah, ah
    ret
; rg_rng - CL = n -> AX = (draw n) >> 8. Keeps CX. Clobbers DX
rg_rng:
    call rg_draw
    mul cl
    mov al, ah
    xor ah, ah
    ret
; rg_chance - CL = odds -> CF=1 when the draw is under them. Clobbers AX DX
rg_chance:
    call rg_draw
    cmp al, cl
    ret
; rg_tspan - BX = a tier column (lo, then hi) -> AX = span(lo, hi)
rg_tspan:
    mov di, [RG_TIERP]
    mov al, [es:di + bx]
    mov cl, [es:di + bx + 1]
    sub cl, al
    inc cl
    push ax
    call rg_rng
    pop dx
    add al, dl
    ret
; rg_ord - AX = an ordinal: AX = draw << 2 (an angle). Clobbers DX
rg_ang:
    call rg_draw
    shl ax, 1
    shl ax, 1
    ret

; rg_polar - AX = a radius, BX = an angle (1/1024 turn, any) -> RG_X, RG_Y =
; ((r C) >> 14, (r S) >> 14), floor. Clobbers AX BX CX DX
rg_polar:
    mov [RG_R], ax
    and bx, 1023
    push bx
    mov ax, bx
    cmp ax, 512
    jbe .p
    neg ax
    add ax, 1024
.p:
    push ax
    call nv_cos
    imul word [RG_R]
    call nv_sar14
    mov [RG_X], ax
    pop ax
    call nv_sin
    pop bx
    cmp bx, 512
    jbe .q
    neg ax
.q:
    imul word [RG_R]
    call nv_sar14
    mov [RG_Y], ax
    ret

; rg_slot - BL = a record index, AL = its kind -> SI -> its POI, the kind,
; x and y (RG_X, RG_Y clamped to +-16000: rrgal.poi), no parent, its name
; index set. Keeps BX
rg_slot:
    call nv_poi
    mov [si + 5], al
    mov byte [si + 13], 0FFh
    mov [si + 14], bl
    mov ax, [RG_X]
    call .c
    mov [si], ax
    mov ax, [RG_Y]
    call .c
    mov [si + 2], ax
    ret
.c:
    cmp ax, 16000
    jle .c1
    mov ax, 16000
.c1:
    cmp ax, -16000
    jge .c2
    mov ax, -16000
.c2:
    ret

; --- names (18.6) ------------------------------------------------------------
; rg_taken - CF=1 when RG_NM's 8 bytes are a name already made. Keeps BX
; (clobbers AX CX DX SI DI)
rg_taken:
    push bx
    push es
    push ds
    pop es
    mov bx, [RG_TKB]
    mov dl, [RG_TKN]
    xor dh, dh
    mov ax, [RG_NM]
.l:
    cmp ax, [bx]                ; the first two letters first
    jne .n
    mov si, RG_NM
    mov di, bx
    mov cx, 4
    repe cmpsw
    je .y
.n:
    add bx, 8
    dec dx
    jnz .l
    clc
    jmp short .x
.y:
    stc
.x:
    pop es
    pop bx
    ret
; rg_keep - BL = a record index: RG_NM is its name. Keeps BX
rg_keep:
    mov si, RG_NM
    mov di, bx
    mov cl, 3
    shl di, cl
    add di, [RG_TKB]
    mov ax, [si]
    mov [di], ax
    mov ax, [si + 2]
    mov [di + 2], ax
    mov ax, [si + 4]
    mov [di + 4], ax
    mov ax, [si + 6]
    mov [di + 6], ax
    ret
; rg_nclr - RG_NM zeroed, DI -> it
rg_nclr:
    xor ax, ax
    mov di, RG_NM
    mov [di], ax
    mov [di + 2], ax
    mov [di + 4], ax
    mov [di + 6], ax
    mov [di + 8], ax
    mov [di + 10], ax
    mov [di + 12], ax
    mov [di + 14], ax
    ret
; rg_syl - SI -> a syllable (ours), CX its width: appended at DI
rg_syl:
    mov al, [es:si]
    or al, al
    jz .x
    mov [di], al
    inc si
    inc di
    loop rg_syl
.x:
    ret
; rg_dsyl - CL = the shift, CH = the width, BX -> the table: a syllable,
; [table + width (draw >> shift)], appended at DI. Clobbers AX CX DX SI
rg_dsyl:
    push cx
    call rg_draw
    pop cx
    shr al, cl
    mov cl, ch
    mul cl
    add ax, bx
    mov si, ax
    xor ch, ch
    jmp rg_syl

; rg_name - BL = a record index, RG_ML = the longest: make_name -> RG_NM and
; the index's name. Keeps BX
rg_name:
    push bx
    mov byte [RG_K], RG_NAME_TRIES
.try:
    call rg_nclr
    mov cl, RG_NAME_MID
    call rg_chance
    sbb al, al
    mov [RG_MIDF], al           ; 0FFh: a middle
    mov bx, rg_shead
    mov cx, 0303h
    call rg_dsyl
    cmp byte [RG_MIDF], 0
    je .t
    mov bx, rg_smid
    mov cx, 0204h
    call rg_dsyl
.t:
    mov bx, rg_stail
    mov cx, 0303h
    call rg_dsyl
    sub di, RG_NM
    mov ax, di
    mov [RG_LEN], al
    cmp al, [RG_ML]             ; too long
    ja .no
    call rg_taken               ; taken
    jc .no
    xor bx, bx                  ; a BLOCK word anywhere
.b:
    mov al, [RG_NM + bx]
    sub al, 'A'
    xor ah, ah
    mov si, ax
    mov al, [es:rg_blkix + si]
    mov si, ax
    add si, rg_block
.bw:
    cmp byte [es:si], 0FFh      ; this letter's words
    je .bn
    lea di, [RG_NM + bx + 1]
.bc:
    mov al, [es:si]
    inc si
    or al, al
    jz .no                      ; the whole word matched
    cmp al, [di]
    jne .bs
    inc di
    jmp short .bc
.bs:
    cmp byte [es:si], 0         ; the rest of this word
    je .bs1
    inc si
    jmp short .bs
.bs1:
    inc si
    jmp short .bw
.bn:
    inc bx
    cmp bl, [RG_LEN]
    jb .b
    mov cl, [RG_LEN]            ; a doubled letter, a doubled pair
    xor ch, ch
    dec cx
    mov si, RG_NM
.d:
    mov al, [si]
    cmp al, [si + 1]
    je .no
    cmp cx, 3                   ; (a pair: k < len - 3)
    jb .d1
    mov ax, [si]
    cmp ax, [si + 2]
    je .no
.d1:
    inc si
    loop .d
    pop bx
    jmp rg_keep
.no:
    dec byte [RG_K]
    jz .xx
    jmp .try
.xx:
    call rg_nclr                ; 'X' and the stream in four hex digits
    mov byte [di], 'X'
    mov dx, [RG_SEED]
    mov cx, 4
.h:
    inc di
    push cx
    mov cl, 4
    rol dx, cl
    pop cx
    mov al, dl
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe .h1
    add al, 7
.h1:
    mov [di], al
    loop .h
    pop bx
    jmp rg_keep

; rg_pick - SI -> a word list (ours, 8 bytes a word), CL = its count, BL = a
; record index: pick_word -> its name. Keeps BX
rg_pick:
    push bx
    push si
    call rg_rng
    mov [RG_PI], al             ; i
    mov [RG_K], cl
    xor ch, ch
.l:
    push cx
    call rg_nclr
    pop cx
    pop si
    push si
    mov al, [RG_PI]             ; words[(i + k) mod n], k = n - CX
    add al, [RG_K]
    sub al, cl                  ; (i + k, below 2n)
    cmp al, [RG_K]
    jb .w
    sub al, [RG_K]
.w:
    call .cp8
    push cx
    call rg_taken
    pop cx
    jnc .ok
    loop .l
    call rg_nclr                ; every word taken: words[i][:6] and the
    pop si                      ; draw mod 100 in two digits
    push si
    mov al, [RG_PI]
    call .cp8
    mov byte [RG_NM + 6], 0
    mov byte [RG_NM + 7], 0
    mov di, RG_NM
.e:
    cmp byte [di], 0
    je .e1
    inc di
    jmp short .e
.e1:
    call rg_draw
    mov cl, 100
    div cl
    mov al, ah
    xor ah, ah
    mov cl, 10
    div cl
    add ax, '00'
    mov [di], ax
.ok:
    pop si
    pop bx
    jmp rg_keep
.cp8:                           ; AL = a word's index: its 8 bytes to RG_NM
    mov [RG_PW], al             ; (the last copied is the word's: rrgal pick_ix)
    xor ah, ah
    push cx
    mov cl, 3
    shl ax, cl
    pop cx
    add si, ax
    mov ax, [es:si]
    mov [RG_NM], ax
    mov ax, [es:si + 2]
    mov [RG_NM + 2], ax
    mov ax, [es:si + 4]
    mov [RG_NM + 4], ax
    mov ax, [es:si + 6]
    mov [RG_NM + 6], ax
    ret

; --- ONE ATTEMPT (18.4.1, rrgal.attempt) -------------------------------------
rg_attempt:
    push es                     ; the record and the names zeroed
    push ds
    pop es
    xor ax, ax
    mov di, SY
    mov cx, RRSY_MAX / 2
    rep stosw
    mov di, RG_NAMES
    mov cx, 64
    rep stosw
    pop es
    ; 0. gates: the context's lanes, or 1 + chance(64)
    mov al, [RG_NGC]
    cmp byte [RG_CTX], 0
    jne .g0
    mov cl, 64
    call rg_chance
    mov al, 1
    adc al, 0
.g0:
    mov [RG_NG], al
    ; 1. the star: its name the context's (no draw) or made, its radius,
    ; its shade
    mov byte [RG_ML], 7
    xor bx, bx
    cmp byte [RG_CTX], 0
    je .sn
    call rg_nclr
    mov si, [RG_STARP]
    mov cx, 4
    push es
    push ds
    pop es
    rep movsw
    pop es
    call rg_keep
    jmp short .sr
.sn:
    call rg_name
.sr:
    RG_RNG RG_SUN_RN
    add ax, RG_SUN_RLO
    mov [SYP + 6], ax
    RG_RNG RG_SUN_SN
    add al, RG_SUN_SLO + RG_SUN_INK
    mov [SYP + 8], al
    mov byte [SYP + 5], RGK_SUN
    mov byte [SYP + 13], 0FFh
    ; 2. the counts
    mov bx, RGT_PL0
    call rg_tspan
    mov [RG_NPL], al
    mov bx, RGT_BELT            ; the four chances, in this order (drawn in
.ch:                            ; the fallback too, and taken as false)
    mov di, [RG_TIERP]
    mov cl, [es:di + bx]
    call rg_chance
    sbb al, al
    and al, 1
    cmp byte [RG_MIN], 0
    je .c1
    xor al, al
.c1:
    mov [RG_BELT - RGT_BELT + bx], al
    inc bx
    cmp bx, RGT_WRECK
    jbe .ch
    mov bx, RGT_ST0
    call rg_tspan
    cmp al, [RG_NPL]
    jbe .c2
    mov al, [RG_NPL]
.c2:
    mov [RG_NST], al
    cmp byte [RG_MIN], 0
    je .cap
    mov word [RG_NPL], 0102h    ; (planets 2, stations 1)
.cap:                           ; the record's cap: RG_MAXPOI - 1 - gates
    mov al, [RG_NPL]
    add al, [RG_NST]
    add al, [RG_BELT]
    add al, [RG_NEB]
    add al, [RG_BCN]
    add al, [RG_WRK]
    mov ah, RG_MAXPOI - 1       ; (GENVER 8: two POIs kept for SITES, 22.3)
    sub ah, [RG_NG]
    cmp al, ah
    jbe .bands
    mov bx, RG_WRK
    cmp byte [bx], 0
    jne .cz
    dec bx                      ; RG_BCN
    cmp byte [bx], 0
    jne .cz
    dec bx                      ; RG_NEB
    cmp byte [bx], 0
    jne .cz
    cmp byte [RG_NST], 1
    jbe .cp
    dec byte [RG_NST]
    jmp short .cap
.cp:
    dec byte [RG_NPL]
    jmp short .cap
.cz:
    mov byte [bx], 0
    jmp short .cap
    ; 3. the bands
.bands:
    mov word [RG_FREE], 0100h
    mov word [RG_FREE + 2], 0302h
    mov byte [RG_FREE + 4], 4
    mov byte [RG_NFREE], RG_NBAND
    cmp byte [RG_BELT], 0
    je .pb
    RG_RNG RG_NBAND - 1
    inc ax
    mov [RG_BB], al
    call rg_unfree              ; (band = index while none is taken)
    mov al, [RG_NFREE]
    cmp [RG_NPL], al
    jbe .b1
    mov [RG_NPL], al
.b1:
    mov al, [RG_NPL]
    cmp [RG_NST], al
    jbe .pb
    mov [RG_NST], al
.pb:
    xor bx, bx                  ; each planet's band, from what is free
.pb1:
    cmp bl, [RG_NPL]
    jae .srt
    mov cl, [RG_NFREE]
    call rg_rng                 ; AX = j
    mov si, ax
    mov dl, [RG_FREE + si]
    mov [RG_BANDS + bx], dl
    call rg_unfree
    inc bx
    jmp short .pb1
.srt:                           ; ascending (an insertion sort: 5 at most)
    mov cl, [RG_NPL]
    mov si, RG_BANDS
    mov byte [RG_W], 0
    call rg_isort
    ; the planets' first angle
    call rg_ang
    mov [RG_A], ax
    ; the order by |band - 1| (stable) -> hosts, home; record indices
    xor bx, bx
.o1:
    mov [RG_ORD + bx], bl
    mov byte [RG_SIX + bx], 0
    inc bx
    cmp bx, 5
    jb .o1
    mov cl, [RG_NPL]            ; a stable insertion sort of the indices by
    mov si, RG_ORD              ; the key (rg_isort with rg_key)
    mov byte [RG_W], 1
    call rg_isort
    mov cl, [RG_NST]            ; the first stations of them host one
    xor ch, ch
    xor bx, bx
    xor si, si
.o2:
    jcxz .o3
    mov bl, [RG_ORD + si]
    mov byte [RG_SIX + bx], 1
    inc si
    loop .o2
.o3:
    mov al, 1                   ; the record: the sun; the home planet and
    mov bl, [RG_ORD]            ; its station; every other planet in band
    call rg_rix                 ; order, each followed by its station
    xor bx, bx
.o4:
    cmp bl, [RG_NPL]
    jae .o5
    cmp bl, [RG_ORD]
    je .o6
    call rg_rix
.o6:
    inc bx
    jmp short .o4
.o5:
    mov [RG_N], al
    ; 4. the planets, in band order
    xor bx, bx
.pl:
    cmp bl, [RG_NPL]
    jb .pl0
    jmp .st
.pl0:
    mov [RG_I], bx
    RG_RNG 128                  ; a = (a + 391 + span(0, 127) - 64) & 1023
    add ax, [RG_A]
    add ax, 391 - 64
    and ax, 1023
    mov [RG_A], ax
    mov bx, [RG_I]
    mov bl, [RG_BANDS + bx]     ; the orbit: span(lo >> 4, hi >> 4) << 4
    mov [RG_BAR], bl
    shl bx, 1
    shl bx, 1
    mov ax, [es:rg_bands + bx]
    mov dx, [es:rg_bands + bx + 2]
    mov cl, 4
    shr ax, cl
    shr dx, cl
    sub dx, ax
    inc dx
    mov cl, dl
    push ax
    call rg_rng
    pop dx
    add ax, dx
    mov cl, 4
    shl ax, cl
    mov bx, [RG_A]
    call rg_polar
    mov bx, [RG_I]
    mov bl, [RG_RIX + bx]
    mov al, RGK_PLANET
    call rg_slot
    mov [RG_POI], si
    mov cl, [RG_BAR]            ; the class: the rows whose mask holds the
    mov al, 1                   ; band, one by range(count)
    shl al, cl
    xor cx, cx
    mov si, rg_classes
    mov dx, RG_NCLASS
.k1:
    test [es:si + 7], al
    jz .k2
    inc cx
.k2:
    add si, RGC_SIZE
    dec dx
    jnz .k1
    mov bl, al
    call rg_rng
    mov si, rg_classes - RGC_SIZE
.k3:
    add si, RGC_SIZE
    test [es:si + 7], bl
    jz .k3
    dec ax
    jns .k3
    mov [RG_CLS], si
    mov cl, [es:si + 1]         ; the radius
    call rg_rng
    mov si, [RG_CLS]
    add al, [es:si]
    mov di, [RG_POI]
    mov [di + 6], ax
    RG_RNG 3                    ; the material
    mov si, [RG_CLS]
    add si, ax
    mov al, [es:si + 2]
    mov di, [RG_POI]
    mov [di + 8], al
    RG_RNG 41                   ; z: span(0, 40) - 20
    sub al, 20
    mov di, [RG_POI]
    mov [di + 4], al
    mov byte [RG_ML], 8         ; the name
    mov bx, [RG_I]
    mov bl, [RG_RIX + bx]
    call rg_name
    mov si, [RG_CLS]            ; the shade
    mov cl, [es:si + 6]
    call rg_rng
    mov si, [RG_CLS]
    add al, [es:si + 5]
    mov di, [RG_POI]
    add [di + 8], al
    mov byte [di + 12], 4       ; IA_SCAN: a giant, with no draw
    cmp word [di + 6], 80
    jae .pn
    mov cl, 128
    call rg_chance
    jc .pn
    mov di, [RG_POI]
    mov byte [di + 12], 2       ; IA_LAND
.pn:
    mov bx, [RG_I]
    inc bx
    jmp .pl
    ; 5. the stations, beside their hosts in ascending planet index
.st:
    mov byte [RG_NK], 0
    xor bx, bx
.s0:
    cmp bl, [RG_NPL]
    jb .s1
    jmp .belt
.s1:
    cmp byte [RG_SIX + bx], 0
    jne .s2
    jmp .s9
.s2:
    mov [RG_I], bx
    mov bl, [RG_RIX + bx]
    call nv_poi                 ; the planet
    mov ax, [si + 6]            ; off = (r 5 >> 1) + span(40, 120)
    mov dx, 5
    mul dx
    shr ax, 1
    push ax
    RG_RNG 81
    pop dx
    add ax, dx
    add ax, 40
    push ax
    call rg_ang
    mov bx, ax
    pop ax
    call rg_polar
    mov bx, [RG_I]
    mov bl, [RG_RIX + bx]
    call nv_poi
    mov ax, [si]
    add [RG_X], ax
    mov ax, [si + 2]
    add [RG_Y], ax
    mov bx, [RG_I]
    mov bl, [RG_SIX + bx]
    mov si, rg_wst              ; the name
    mov cl, RG_NWST
    call rg_pick
    mov al, [RG_FAC]            ; the owner: the context's, or drawn
    or al, al
    jnz .s3g
    RG_RNG RG_NOWN
    mov si, ax
    mov al, [es:rg_own + si]
    jmp short .s3
.s3s:                           ; (GENVER 6, 21.5) a non-home station k is
    mov bl, [RG_NK]             ; its secondary k's, 3 in 4 (mix(seed,
    cmp bl, 2                   ; 5300h + k) & RG_SECSTN)
    jae .s3
    inc byte [RG_NK]
    xor bh, bh
    mov ah, [RG_S1 + bx]
    or ah, ah
    jz .s3
    push ax
    add bx, 5300h
    mov ax, [RG_CSEED]
    call g_mix
    test al, RG_SECSTN
    pop ax
    jz .s3
    mov al, ah
    jmp short .s3
.s3g:
    mov bx, [RG_I]              ; the context's: the primary's, unless
    cmp bl, [RG_ORD]            ; not the home station's
    jne .s3s
.s3:
    push ax
    RG_RNG 5                    ; z: the planet's + span(0, 4) - 2
    mov bx, [RG_I]
    mov bl, [RG_RIX + bx]
    call nv_poi
    add al, [si + 4]
    sub al, 2
    push ax
    mov al, RGK_STATION
    mov dl, bl                  ; (the parent)
    mov bx, [RG_I]
    mov bl, [RG_SIX + bx]
    call rg_slot
    mov [si + 13], dl
    pop ax
    mov [si + 4], al
    pop ax
    mov [si + 10], al
    mov byte [si + 12], 1       ; IA_DOCK
    mov bl, al                  ; the model (GENVER 2, rrgal.station_model):
    xor bh, bh                  ; the faction's, else the word's
    mov al, [es:rg_facst + bx]
    or al, al
    jnz .s4
    mov bl, [RG_PW]
    mov al, [es:rg_stmdl + bx]
.s4:
    mov [si + 8], al
    mov bx, [RG_I]
.s9:
    inc bx
    jmp .s0
    ; 6. the belt
.belt:
    cmp byte [RG_BELT], 0
    je .bcn
    mov bl, [RG_BB]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [es:rg_bands + bx]
    add ax, [es:rg_bands + bx + 2]
    shr ax, 1
    push ax
    call rg_ang
    mov bx, ax
    pop ax
    call rg_polar
    call rg_next                ; BL = its index
    mov si, rg_wbelt
    mov cl, RG_NWBELT
    call rg_pick
    mov al, RGK_BELT
    call rg_slot
    mov byte [si + 12], 5       ; IA_SALVAGE
    mov al, [es:rg_kmodel + (RGK_BELT - 4) * 4]
    mov [si + 8], al
    ; 7. a beacon, then a wreck
.bcn:
    mov al, RGK_BEACON
    cmp byte [RG_BCN], 0
    je .wrk
    call rg_lone
.wrk:
    mov al, RGK_WRECK
    cmp byte [RG_WRK], 0
    je .neb
    call rg_lone
    ; 8. the nebula
.neb:
    cmp byte [RG_NEB], 0
    je .gates
    RG_RNG RG_NEB_N
    add ax, RG_NEB_LO
    mov cl, 6
    shl ax, cl
    push ax
    call rg_ang
    mov bx, ax
    pop ax
    call rg_polar
    call rg_next
    mov si, rg_wneb
    mov cl, RG_NWNEB
    call rg_pick
    RG_RNG 61                   ; z: span(20, 80)
    add al, 20
    push ax
    RG_RNG 4                    ; its template
    push ax
    mov al, RGK_NEBULA
    call rg_slot
    pop ax
    mov [si + 9], al
    pop ax
    mov [si + 4], al
    mov word [si + 6], 6000
    mov byte [si + 8], RG_NEB_INK
    ; 9. the gates. Standalone: a LANEGATE at b0, the far one's bearing
    ; drawn even when there is none (rrgal's list); a galaxy's: RG_GB's
    ; bearings and RG_GNAMES' names, as rg_node sorted and fanned them
.gates:
    cmp byte [RG_CTX], 0
    jne .gc
    call rg_ang
    mov [RG_GB], ax
    call rg_draw
    shl ax, 1
    add ax, [RG_GB]
    add ax, 256
    and ax, 1023
    mov [RG_GB + 2], ax
    push es                     ; the two names, ours -> RG_GNAMES
    push ds
    push es
    push ds
    pop es
    pop ds
    mov si, rg_sgate
    mov di, RG_GNAMES
    mov cx, 8
    rep movsw                   ; (rg_sfar follows rg_sgate)
    pop ds
    pop es
.gc:
    mov al, [RG_N]
    mov [RG_G0], al
    xor bx, bx
.g1:
    cmp bl, [RG_NG]
    jae .forms
    push bx
    mov si, bx
    mov cl, 3
    shl si, cl
    add si, RG_GNAMES
    shl bx, 1
    mov bx, [RG_GB + bx]
    call rg_gate
    pop bx
    inc bx
    jmp short .g1
    ; 10b. THE FORMS (GENVER 5, 17.1.1, 18.4.1; rrgal.attempt 7b): in record order,
    ; the star and every planet - chance(xstar / xplanet), then which of
    ; three (the forms' kinds RRBD_ in a row: a planet's third apart); a
    ; belt chance(xbelt), a ROCK FIELD; a wreck chance(xwreck), a DERELICT
    ; of range(3)'s hulk (17.1.2). Byte 15 of every POI written: its form or 0
.forms:
    xor bx, bx
.fm:
    cmp bl, [RG_N]
    jae .cmt
    call nv_poi
    mov byte [si + 15], 0
    mov di, [RG_TIERP]
    cmp byte [si + 5], RGK_BELT
    je .fb
    cmp byte [si + 5], RGK_WRECK
    je .fk
    mov cl, [es:di + RGT_XSTAR]
    mov ah, RG_FORMS_SUN
    cmp byte [si + 5], RGK_SUN
    je .fd
    mov cl, [es:di + RGT_XPLANET]
    mov ah, RG_FORMS_PL
    cmp byte [si + 5], RGK_PLANET
    jne .fn
.fd:
    push ax
    call rg_chance
    pop ax
    jnc .fn
    push ax
    mov cl, 3
    call rg_rng                 ; AL = which: 0..2
    pop dx
    add al, dh
    cmp dh, RG_FORMS_PL         ; (a planet's third: RG_FORM_PL2)
    jne .fw
    cmp al, RG_FORMS_PL + 2
    jne .fw
    mov al, RG_FORM_PL2
.fw:
    call nv_poi
    mov [si + 15], al
.fn:
    inc bx
    jmp short .fm
.fb:
    mov cl, [es:di + RGT_XBELT]
    call rg_chance
    jnc .fn
    call nv_poi
    mov byte [si + 15], RG_FORM_ROCKS
    mov word [si + 6], RG_ROCKS_R
    jmp short .fn
.fk:
    mov cl, [es:di + RGT_XWRECK]
    call rg_chance
    jnc .fn
    RG_RNG 3                    ; AL = its variant
    push bx
    mov bx, ax
    mov dl, [es:rg_dermdl + bx]
    pop bx
    call nv_poi
    mov [si + 8], dl
    mov cl, 4
    shl al, cl
    or al, RG_FORM_DER
    mov [si + 15], al
    mov word [si + 6], RG_DER_R
    jmp short .fn
    ; 10c. A COMET (17.1.2; rrgal.attempt 7c) between two bands while the
    ; record has room, then THE DECORATION (17.1.3) in the sun's aux.
    ; Neither in the fallback
.cmt:
    cmp byte [RG_MIN], 0
    jne .zones
    cmp byte [RG_N], RG_MAXPOI
    jae .gal
    mov di, [RG_TIERP]
    mov cl, [es:di + RGT_COMET]
    call rg_chance
    jnc .gal
    mov al, RGK_COMET
    call rg_lone
.gal:
    mov di, [RG_TIERP]
    mov cl, [es:di + RGT_GAL]
    call rg_chance
    jnc .zones
    call rg_draw
    and al, 3Fh
    or al, 80h
    mov [SYP + 9], al
    ; 10. the zones, first match - each OWNED (GENVER 6, 21.5): its table
.zones:
    mov al, [RG_N]
    mov [SY + 3], al
    mov ah, 16
    mul ah
    add ax, SYP
    mov di, ax                  ; DI -> the zones
    mov bx, [RG_TIERP]
    mov al, [es:bx + RGT_D_PATROL]
    mov byte [RG_NZ], 0
    mov bx, 1                   ; the home planet's patrol (the primary's:
    mov dx, 1500                ; table 0)
    call rg_disc
    cmp byte [RG_BELT], 0       ; the belt's ring round the sun: the first
    je .z1                      ; secondary's
    mov al, 11h
    cmp byte [RG_S1], 0
    jne .zb
    mov al, 01h
.zb:
    mov [di], al
    mov byte [di + 1], 0
    mov bl, [RG_BB]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [es:rg_bands + bx]
    sub ax, 300
    mov [di + 2], ax
    mov ax, [es:rg_bands + bx + 2]
    add ax, 300
    mov [di + 4], ax
    mov bx, [RG_TIERP]
    mov al, [es:bx + RGT_D_RING]
    xor bx, bx                  ; a ROCK FIELD (21.10): cover, half the danger
.zr:
    cmp byte [SYP + bx + 5], RGK_BELT
    je .zr1
    add bx, 16
    jmp short .zr
.zr1:
    cmp byte [SYP + bx + 15], RG_FORM_ROCKS
    jne .zr2
    shr al, 1
.zr2:
    mov [di + 6], al
    add di, 8
    inc byte [RG_NZ]
.z1:
    mov al, RG_FEDS             ; the gate lane: THE FEDS' where they are
    call rg_tab
    mov cl, 4
    shl al, cl
    or al, 2
    mov [di], al
    mov byte [di + 1], 2        ; home station -> first gate
    mov al, [RG_G0]
    mov [di + 2], al
    mov word [di + 4], 900
    mov bx, [RG_TIERP]
    mov al, [es:bx + RGT_D_LANE]
    mov [di + 6], al
    add di, 8
    inc byte [RG_NZ]
    mov bx, 3                   ; every other station's planet, to 5 zones:
.z2:                            ; its station's faction's
    cmp bl, [SY + 3]
    jae .z3
    cmp byte [RG_NZ], 5
    jae .z3
    call nv_poi
    cmp byte [si + 5], RGK_STATION
    jne .z4
    push bx
    mov al, [si + 10]
    call rg_tab
    push ax
    mov bl, [si + 13]
    mov si, [RG_TIERP]
    mov al, [es:si + RGT_D_PATROL]
    add al, 12
    mov dx, 1800
    call rg_disc
    pop ax
    mov cl, 4
    shl al, cl
    or [di - 8], al
    pop bx
.z4:
    inc bx
    jmp short .z2
.z3:
    mov bx, [RG_TIERP]          ; the inner disc
    mov al, [es:bx + RGT_D_INNER]
    xor bx, bx
    mov dx, 3000
    call rg_disc
    mov al, [RG_NZ]
    mov [SY + 4], al
    mov dl, 10h                 ; A SECONDARY WITH NO AREA: the gate lane,
.za:                            ; else the inner disc, while the primary's
    mov bx, RG_S1 - 1
    mov al, dl
    mov cl, 4
    shr al, cl
    xor ah, ah
    add bx, ax
    cmp byte [bx], 0
    je .zt
    mov si, di
    mov cl, [RG_NZ]
.zh:
    sub si, 8
    mov al, [si]
    and al, 0F0h
    cmp al, dl
    je .zn                      ; (it has one)
    dec cl
    jnz .zh
    mov si, di
    mov cl, [RG_NZ]
.zl:
    sub si, 8
    cmp byte [si], 2            ; the lane, the primary's
    je .zg
    dec cl
    jnz .zl
    cmp byte [di - 8], 0        ; the inner disc, the primary's
    jne .zn
    lea si, [di - 8]
.zg:
    or [si], dl
.zn:
    add dl, 10h
    cmp dl, 30h
    jb .za
.zt:
    cmp byte [RG_NEB], 0        ; A NEBULA (21.10): every danger x 1.5
    je .zt9
    mov si, di
    mov cl, [RG_NZ]
.zt1:
    sub si, 8
    mov al, [si + 7]            ; (a disc's danger: byte 7; a ring's and
    mov bl, [si]                ; a lane's: byte 6)
    and bl, 15
    jz .zt2
    mov al, [si + 6]
.zt2:
    mov ah, al
    shr ah, 1
    add al, ah
    or bl, bl
    jz .zt3
    mov [si + 6], al
    jmp short .zt4
.zt3:
    mov [si + 7], al
.zt4:
    dec cl
    jnz .zt1
.zt9:
    ; 11. the tables, one a faction (21.5): the primary's (ENC_PRIMARY, a
    ; row of 0), each secondary's (ENC_SECOND, the primary's fighters at
    ; RG_ENCOVL); min(8 shift, w0 - 32) moved from row 0 to 1
    mov al, [RG_FAC]
    or al, al
    jnz .tp
    mov al, RG_SCWFAC
.tp:
    mov [RG_W], al              ; (the primary, P)
    mov bx, [RG_TIERP]
    mov dl, [es:bx + RGT_SHIFT]
    mov cl, 3
    shl dl, cl
    mov byte [SY + 5], 0
    mov si, rg_encp
    mov ah, [RG_W]
.t1:
    push si
    mov cx, 3
.t2:
    mov al, [es:si]             ; weight, faction, slot, profile
    mov [di], al
    mov [di + 1], ah
    mov al, [es:si + 1]
    mov [di + 2], al
    mov al, [es:si + 2]
    mov [di + 3], al
    add si, 3
    add di, 4
    loop .t2
    xor ax, ax
    mov [di], ax
    mov [di + 2], ax
    cmp byte [SY + 5], 0
    je .t2b
    mov byte [di], RG_ENCOVL
    mov al, [RG_W]
    mov [di + 1], al
.t2b:
    add di, 4
    mov al, [di - 16]
    sub al, 32
    cmp al, dl
    jbe .t3
    mov al, dl
.t3:
    sub [di - 16], al
    add [di - 12], al
    pop si
    inc byte [SY + 5]
    cmp byte [RG_FAC], 0        ; (standalone: one table)
    je .th
    mov bl, [SY + 5]
    xor bh, bh
    mov ah, [RG_S1 + bx - 1]
    or ah, ah
    jz .th
    mov si, rg_encs
    cmp bl, 3
    jb .t1
    ; the head
.th:
    mov word [SY], 'RS'
    mov byte [SY + 2], 1
    mov bx, [RG_TIERP]
    mov al, [es:bx + RGT_D_OPEN]
    cmp byte [RG_NEB], 0
    je .hd
    mov ah, al
    shr ah, 1
    add al, ah
.hd:
    mov [SY + 7], al
    mov byte [SY + 9], RG_GENVER
    mov ax, [RG_CSEED]
    mov [SY + 10], ax
    mov ax, [RG_TIER]           ; (the tier, the faction)
    mov [SY + 13], ax
    mov al, [RG_FODD]           ; (GENVER 6) the jump fuel odds
    mov [SY + 15], al
    ; the names, after the tables
    mov si, RG_NAMES
    mov cl, [SY + 3]
    xor ch, ch
    shl cx, 1
    shl cx, 1
    push es
    push ds
    pop es
    rep movsw
    pop es
    ret

; rg_zfac - DL = a zone of the record (0FFh: open space): AL = the faction
; of its table (the table's first row's; open space the record's own
; table's). Keeps BX SI
rg_zfac:
    push bx
    push si
    push cx
    mov al, [SY + 3]
    mov ah, 16
    mul ah
    mov si, ax                  ; SI = the zones, less SYP
    mov al, [SY + 8]            ; (open space: the record's own table)
    cmp dl, 0FFh
    je .o
    mov bl, dl
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov al, [SYP + si + bx]
    mov cl, 4
    shr al, cl
.o:
    mov ah, 16
    mul ah
    mov bx, ax                  ; BX = 16 x the table
    mov al, [SY + 4]
    mov ah, 8
    mul ah
    add si, ax                  ; SI = the tables, less SYP
    mov al, [SYP + si + bx + 1]
    pop cx
    pop si
    pop bx
    ret

; rg_tab - AL = a faction -> AL = its table (21.5): 1, 2 the context's
; secondaries; 0 the primary's, and any faction that holds none. Keeps all
; else
rg_tab:
    cmp byte [RG_FAC], 0
    je .z
    cmp al, [RG_S1]
    je .one
    cmp al, [RG_S2]
    je .two
.z:
    xor al, al
    ret
.one:
    mov al, 1
    ret
.two:
    mov al, 2
    ret

; rg_disc - DI -> a zone: a disc round POI BX's x, y (0: the origin), radius
; DX, danger AL, table 0; DI past it
rg_disc:
    mov byte [di], 0
    mov [di + 7], al
    mov [di + 5], dx
    xor ax, ax
    xor dx, dx
    or bx, bx
    jz .o
    call nv_poi
    mov ax, [si]
    mov dx, [si + 2]
.o:
    mov [di + 1], ax
    mov [di + 3], dx
    add di, 8
    inc byte [RG_NZ]
    ret

; rg_next - BL = the next record index (RG_N, then one more), BH = 0
rg_next:
    mov bl, [RG_N]
    xor bh, bh
    inc byte [RG_N]
    ret

; rg_rix - BL = a planet: its record index AL (then AL + 1), and its
; station's if it hosts one. AL advanced
rg_rix:
    mov [RG_RIX + bx], al
    inc ax
    cmp byte [RG_SIX + bx], 0
    je .x
    mov [RG_SIX + bx], al
    inc ax
.x:
    ret

; rg_unfree - AL = an index into RG_FREE: removed. Keeps BX
rg_unfree:
    push bx
    xor ah, ah
    mov bx, ax
.l:
    mov al, [RG_FREE + bx + 1]
    mov [RG_FREE + bx], al
    inc bx
    cmp bx, 4
    jb .l
    dec byte [RG_NFREE]
    pop bx
    ret

; rg_isort - SI -> CL bytes, sorted ascending in place, stable; with RG_W
; set the bytes are planet indices sorted by |band - 1| (RG_W cleared)
rg_isort:
    xor ch, ch
    mov bx, 1
.o:
    cmp bx, cx
    jae .x
    push bx
.i:
    or bx, bx
    jz .n0
    mov al, [si + bx - 1]
    mov ah, [si + bx]
    push ax
    call rg_key
    xchg al, ah
    call rg_key
    cmp al, ah                  ; key(a[j]) < key(a[j - 1]): swap
    pop ax
    jae .n
    xchg al, ah
    mov [si + bx - 1], ax
    dec bx
    jmp short .i
.n:
.n0:
    pop bx
    inc bx
    jmp short .o
.x:
    mov byte [RG_W], 0
    ret
rg_key:                         ; AL -> AL = its key (itself, or |band - 1|)
    cmp byte [RG_W], 0
    je .x
    push bx
    mov bl, al
    xor bh, bh
    mov al, [RG_BANDS + bx]
    pop bx
    sub al, 1
    jns .x
    neg al
.x:
    ret

; rg_lone - AL = BEACON, WRECK or COMET: between two bands, anywhere round
rg_lone:
    push ax
    RG_RNG RG_NBAND - 1         ; the gap
    mov bx, ax
    shl bx, 1
    shl bx, 1
    mov ax, [es:rg_bands + bx + 2]
    add ax, [es:rg_bands + bx + 4]
    shr ax, 1
    push ax
    call rg_ang
    mov bx, ax
    pop ax
    call rg_polar
    call rg_next
    pop ax
    push ax
    cmp al, RGK_BEACON
    jne .w
    call rg_nclr                ; 'BEACON ' + span(1, 9)
    mov si, rg_sbcn
    mov cx, 7
.c:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    loop .c
    RG_RNG 9
    add al, '1'
    mov [RG_NM + 7], al
    call rg_keep
    jmp short .z
.w:
    mov si, rg_wwrk
    mov cl, RG_NWWRK
    cmp al, RGK_COMET
    jne .w1
    mov si, rg_wcmt
    mov cl, RG_NWCMT
.w1:
    call rg_pick
.z:
    RG_RNG 21                   ; z: span(0, 20) - 10
    sub al, 10
    pop cx
    push cx
    cmp cl, RGK_COMET
    je .cm
    push ax
    RG_RNG 4                    ; the model's variant
    pop dx
    pop cx                      ; CL = the kind
    push ax
    push dx
    mov al, cl
    call rg_slot
    pop ax
    mov [si + 4], al
    pop bx
    mov al, [si + 5]
    sub al, 4
    shl al, 1
    shl al, 1
    add bl, al
    mov al, [es:rg_kmodel + bx]
    mov [si + 8], al
    mov byte [si + 12], 4       ; IA_SCAN (a beacon)
    cmp byte [si + 5], RGK_BEACON
    je .x
    mov byte [si + 12], 5       ; IA_SALVAGE (a wreck)
.x:
    ret
.cm:                            ; a comet: no variant drawn
    pop cx
    push ax
    mov al, cl
    call rg_slot
    pop ax
    mov [si + 4], al
    mov word [si + 6], RG_COMET_R
    mov byte [si + 8], RG_CMT_MDL
    mov byte [si + 12], 4       ; IA_SCAN
    mov byte [si + 15], RG_FORM_COMET
    ret

; rg_gate - BX = its bearing, SI -> its name (8 bytes, DS): a gate
rg_gate:
    push si
    push bx
    RG_RNG RG_GATE_N            ; the orbit: span(912, 962) << 4
    add ax, RG_GATE_LO
    mov cl, 4
    shl ax, cl
    push ax
    RG_RNG 9                    ; the bearing + span(0, 8) - 4
    pop dx
    pop bx
    add bx, ax
    sub bx, 4
    mov ax, dx
    call rg_polar
    RG_RNG 61                   ; z: span(0, 60) - 30
    sub al, 30
    push ax
    call rg_next
    call rg_nclr
    pop ax
    pop si
    push ax
    mov cx, 8                   ; its name
.n:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .n
    call rg_keep
    mov al, RGK_GATE
    call rg_slot
    pop ax
    mov [si + 4], al
    mov byte [si + 12], 3       ; IA_GATE
    mov al, [es:rg_kmodel + (RGK_GATE - 4) * 4]
    mov [si + 8], al
    ret

; --- CHECK (18.4.2, rrgal.check): CF=1 the attempt is refused -------------------
rg_check:
    mov cl, [SY + 3]            ; the names unique
    xor ch, ch
    mov dx, cx
    push es
    push ds
    pop es
    mov bx, RG_NAMES
.n1:
    dec dx
    jz .n3
    mov ax, bx
    mov cx, dx
.n2:
    add ax, 8
    push cx
    mov si, bx
    mov di, ax
    mov cx, 4
    repe cmpsw
    pop cx
    je .no1
    loop .n2
    add bx, 8
    jmp short .n1
.no1:
    pop es
    stc
    ret
.n3:
    pop es
    mov al, [SY + 3]            ; the size: 16 + 24 n + 8 zones + 48
    mov ah, 24
    mul ah
    mov dl, [SY + 4]
    xor dh, dh
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add ax, dx
    add ax, 16 + 48
    cmp ax, RRSY_MAX
    jbe .st
    stc
    ret
.st:                            ; the stands: a sun's (r << 12) / T_SUN_NEAR
    xor bx, bx                  ; + 1, a planet's / T_PLANET_NEAR + 1
.s1:
    cmp bl, [SY + 3]
    jae .pr
    call nv_poi
    xor ax, ax
    mov cx, NV_T_SUN_NEAR
    cmp byte [si + 5], RGK_SUN
    je .s2
    mov cx, NV_T_PLANET_NEAR
    cmp byte [si + 5], RGK_PLANET
    jne .s3
.s2:
    mov ax, [si + 6]
    mov dx, 4096
    mul dx
    div cx
    inc ax
.s3:
    mov si, bx
    shl si, 1
    mov [RG_STAND + si], ax
    inc bx
    jmp short .s1
.pr:                            ; every pair: far enough apart
    xor bx, bx
.p1:
    cmp bl, [SY + 3]
    jb .p2
    clc
    ret
.p2:
    call rg_yield               ; (a lane's slice may end here: 18.20)
    mov [RG_I], bx
    call nv_poi
    mov di, si                  ; DI -> p
    cmp byte [di + 5], RGK_NEBULA
    je .p9
    mov dl, bl
    xor dh, dh
.q1:
    inc dx
    cmp dl, [SY + 3]
    jae .p9
    mov bx, dx
    call nv_poi                 ; SI -> q
    cmp byte [si + 5], RGK_NEBULA
    je .q1
    cmp [di + 13], dl           ; p's parent is q, or q's is p
    je .q1
    mov al, [RG_I]
    cmp [si + 13], al
    je .q1
    mov bl, al                  ; need = stand p + stand q + 500 (two
    shl bx, 1                   ; bodies) or + 400 (one), or 1,500
    mov ax, [RG_STAND + bx]
    mov bx, dx
    shl bx, 1
    add ax, [RG_STAND + bx]
    mov cx, RG_SEP_BODY
    mov bl, [di + 5]            ; (the stands are 0 off a body)
    cmp bl, RGK_PLANET
    jbe .q2
    mov cx, RG_SEP_LB
.q2:
    mov bl, [si + 5]
    cmp bl, RGK_PLANET
    jbe .q3
    mov cx, RG_SEP_LB
    cmp byte [di + 5], RGK_PLANET
    jbe .q3
    mov cx, RG_SEP_LOCAL
.q3:
    add ax, cx
    mov [RG_W], ax              ; need
    push dx
    mov ax, [di]                ; the box: |dx| and |dy| under need
    sub ax, [si]
    jns .b1
    neg ax
.b1:
    cmp ax, [RG_W]
    jae .q8
    mov [NP_V], ax
    mov ax, [di + 2]
    sub ax, [si + 2]
    jns .b2
    neg ax
.b2:
    cmp ax, [RG_W]
    jae .q8
    mov [NP_V + 2], ax
    mov al, [di + 4]            ; dz = (z1 - z2) << ZSH
    cbw
    mov cx, ax
    mov al, [si + 4]
    cbw
    sub cx, ax
    mov ax, cx
    mov cl, NV_ZSH
    shl ax, cl
    mov [NP_V + 4], ax
    push si
    push di
    mov si, NP_V
    call nv_sq3                 ; dx^2 + dy^2 + dz^2 < need^2: too near
    mov bx, ax
    mov cx, dx
    mov ax, [RG_W]
    mul ax
    pop di
    pop si
    cmp cx, dx
    jb .no2
    ja .q8
    cmp bx, ax
    jb .no2
.q8:
    pop dx
    jmp .q1
.no2:
    pop dx
    stc
    ret
.p9:
    mov bx, [RG_I]
    inc bx
    jmp .p1
