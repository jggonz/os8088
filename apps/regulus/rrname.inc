; =============================================================================
; os8088 - apps/regulus/rrname.inc - THE NAME MAKER (REGULUS-SPEC 18.6,
; 18.26.5): rrgal.make_name, byte for byte. SHARED SOURCE, %included by
; NAV's generator (rrgen.inc) and by SHL (rrshl.asm), whose SETUP names the
; generated system as the galaxy names a node - so the row shows the name
; the flight will have, without generating the system.
;
; The includer provides: rg_draw (AX = the next draw 0..255 of the stream
; at RG_SEED; clobbers DX), rg_chance (CL = odds -> CF=1 under them),
; rg_taken (CF=1 when RG_NM's 8 bytes are a name already made; keeps BX),
; rg_keep (BL = an index: RG_NM is its name; keeps BX), and the cells
; RG_NM (16 bytes), RG_SEED (dw), RG_ML, RG_LEN, RG_K, RG_MIDF (db) in DS.
; RG_SETUP defined (SHL's SETUP row): the one name made - nothing taken,
; nothing kept (no rg_taken, no rg_keep), and no 'X' fallback and no RG_K,
; its names proved never to need one (t_regulus_gal, every seed).
; The tables (build/rrgen/rrnamet.inc, rrgal.py --emit) are read through
; ES. Every routine keeps BX unless it says otherwise.
; =============================================================================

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
%ifndef RG_SETUP
    mov byte [RG_K], RG_NAME_TRIES
%endif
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
%ifndef RG_SETUP
    call rg_taken               ; taken
    jc .no
%endif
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
%ifdef RG_SETUP
    ret
%else
    jmp rg_keep
%endif
.no:
%ifdef RG_SETUP                 ; (SHL: SETUP's names never fall back -
    jmp .try                    ; t_regulus_gal makes all 65,536 seeds'
%else                           ; within RG_NAME_TRIES; no RG_K)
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
%endif

