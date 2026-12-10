; =============================================================================
; os8088 - apps/regulus/rrcgad.inc - REGULUS RUN, VIDC's CGA DERIVATION
;
; %included by rrvid.asm in the CGA build alone (VIDB_CGA). REGULUS-SPEC
; 21.8.2 (RR_ABI 137): the disk ships no CGA pilot store. A CGA machine's
; kit carries mode 0Dh's (rrfst2, one copy - VGA's and EGA's too), the door
; reads it into TABLES at RRF_OFF as every adapter's store is read, and
; VIDC's INIT - the first INIT after the door, VID's slot being the first
; every mode row loads - makes CGA's out of it IN PLACE: every RFA in the
; CGA's own form (rrface.py art_asset, adapter 1), byte for byte the store
; rrface.py would have shipped, so every consumer of a portrait (VID, SCR,
; STN) reads what it read before.
;
; THE RULE (rrface.py cga_derive is it on the host, step for step, and the
; build is refused unless it gives the shipped form): the mode 0Dh pixel IS
; its role; CGA's ink is the pilot's role map (rrcgd.inc: three maps for
; eighteen pilots), EXCEPT its GROUND - the pixels of its faction's ground
; role 4-connected to the portrait's top row or a side column (never the
; bottom: a body reuses the role) - which take the faction's pattern in its
; ink, black between. An overlay's pixel is ground where the BASE's is and
; it is of the role.
;
; THE ORDER IS THE PROOF that in place is safe (t_regulus_cgad runs this
; code): every CGA RFA is smaller than its mode 0Dh one and starts no later,
; so a pilot's head, base and each overlay are copied out of TABLES into
; this module's scratch before the CGA bytes over them are written, and an
; overlay's CGA bytes trail its mode 0Dh bytes by more than its own length.
;
; SCRATCH: vid_scan (the scanner's background, which nothing holds before a
; mode set draws the scanner - INIT runs before any) and the row tables
; vid_rows and vid_crow (SETUP makes them). 1.17 s on the 5150 (MARTYPC,
; REGULUS-SPEC 21.8.2), once a door that read the kit.
; =============================================================================
%include "rrcgd.inc"                ; CGD_DATA: rrface.py cga_side's bytes

CG_T0       equ vid_scan            ; 4 x 256: a pixel pair's planes -> its
CG_T1       equ CG_T0 + 256         ;   CGA bits (cg_tabs; T2 and T3 in VID's
CG_T2       equ vid_rows            ;   row tables, which its SETUP makes)
CG_T3       equ vid_crow
CG_SA       equ vid_rows + 256      ; 4 x 16: (cg_sa)
CG_SB       equ vid_crow + 256      ; 4 x 16: (cg_sa)
CG_EQ       equ CG_T1 + 256         ; 28 x 4: the base's ground-role rows
CG_MK       equ CG_EQ + 112 + 4     ; 28 x 4: THE GROUND, a zero row either side
CG_HB       equ CG_MK + 112 + 4     ; a pilot's RFA head, kept
CG_IN       equ CG_HB + 22 + 6 * 11 ; the base's planes (448), then an overlay's
CG_M        equ CG_IN + 448         ; the map, a byte a role
CG_V        equ CG_M + 16           ; the variables:
cg_out      equ CG_V                ; dw the next CGA byte's offset in TABLES
cg_dp       equ CG_V + 2            ; dw the directory's next word
cg_rec      equ CG_V + 4            ; dw the pilot's side record
cg_pat      equ CG_V + 6            ; dw its pattern's rows
cg_gw       equ CG_V + 8            ; 4 x dw: 0FFFFh where its role's bit is set
cg_map      equ CG_V + 16           ; db the map the tables hold (0FFh none)
cg_ch       equ CG_V + 17           ; db the flood moved
cg_b0p      equ CG_V + 18           ; db a rectangle: its first mode 0Dh byte,
cg_obn      equ CG_V + 19           ;   its bytes a row,
cg_h        equ CG_V + 20           ;   rows,
cg_y        equ CG_V + 21           ;   its row in the portrait,
cg_c0       equ CG_V + 22           ;   its first CGA byte,
cg_nc       equ CG_V + 23           ;   CGA bytes a row
cg_r        equ CG_V + 27           ; db rows left
cg_ov       equ CG_V + 28           ; db 0 the base, 1 an overlay
cg_ink      equ CG_V + 29           ; db the ground's ink x 55h
cg_rs       equ CG_V + 32           ; dw this row's input
cg_t        equ CG_V + 38           ; dw the overlays' next CGA byte
cg_hd       equ CG_V + 40           ; dw the RFA head's bytes
cg_nov      equ CG_V + 42           ; db overlays
cg_j        equ CG_V + 43           ; db the next overlay
cg_ft       equ CG_V + 44           ; 2 x dw: a ground row before a step
cg_o        equ CG_V + 48           ; dw the rectangle's next CGA byte
cg_pir      equ CG_V + 52           ; dw its row's pattern
cg_ld       equ CG_V + 26           ; db the lead: a row's first CGA byte a pair's second
cg_nb2      equ CG_V + 56           ; db 2 x a row's mode 0Dh bytes
cg_sv       equ CG_V + 57           ; db the byte before a row
cg_re       equ CG_V + 58           ; dw a row's end
cg_pi       equ CG_V + 66           ; 4 x 8: the pattern in its ink (cg_pinit)
cg_pr0      equ CG_V + 98           ; dw the pattern's column, row 0
cg_py       equ CG_V + 100          ; db the row's, mod 4
CG_END      equ CG_V + 101
CGO_END     equ 256 + 256 + 112 + 4 + 112 + 4 + 22 + 6 * 11 + 448 + 16 + 101
%if CGO_END > 1408                  ; (CG_END - vid_scan)
 %error "the CGA derivation's scratch passes vid_scan"
%endif
%if VID_VH_MAX * 2 < 256 + 64        ; (CG_T2 and CG_SA in vid_rows)
 %error "the CGA derivation's tables pass vid_rows"
%endif

; vid_cgad - THE DERIVATION, at INIT: TABLES' store mode 0Dh's (RRF_ADP 2)
; made the CGA's (1); any other store left alone. Clobbers all but DS BP.
vid_cgad:
    mov es, [rr_ctx + RRC_TABLES]
    cmp word [es:RRF_OFF], 'RR'
    jne .x
    cmp word [es:RRF_OFF + 2], 'F' | (1 << 8)
    jne .x
    cmp byte [es:RRF_OFF + RRF_ADP], 2
    je .go
.x:
    ret
.go:
    push bp
    mov byte [cg_map], 0FFh
    call cg_sa
    push ds
    pop es
    xor ax, ax                      ; the flood's zero rows
    mov [CG_MK - 4], ax
    mov [CG_MK - 2], ax
    mov [CG_MK + 112], ax
    mov [CG_MK + 114], ax
    mov es, [rr_ctx + RRC_TABLES]
    mov ax, [es:RRA_BLANKP + 2]     ; nobody: the ART's CGA BLANK PORTRAIT
    mov [es:RRF_OFF + RRF_DIR], ax
    mov word [cg_out], RRF_OFF + RRF_DIR + 2 * (RRPL_N + 1)
    mov word [cg_dp], RRF_OFF + RRF_DIR + 2
    mov word [cg_rec], vid_cgdat
.pilot:
    mov es, [rr_ctx + RRC_TABLES]
    mov bx, [cg_dp]
    mov si, [es:bx]                 ; its mode 0Dh RFA...
    mov ax, [cg_out]
    mov [es:bx], ax                 ; ...and its CGA one
    mov al, [es:si + RRFA_NOV]
    mov [cg_nov], al
    xor ah, ah
    mov cx, ax
    shl ax, 1
    add ax, cx
    shl ax, 1
    add ax, RRFA_OV
    mov [cg_hd], ax                 ; 22 + 6 x overlays
    mov cx, ax
    mov di, CG_HB
    call cg_copy                    ; the head, kept
    mov si, [CG_HB + RRFA_BASE]
    mov cx, 4 * 28 * 4
    mov di, CG_IN
    call cg_copy                    ; the base's planes
    mov si, [cg_rec]                ; --- the pilot's side record ---
    mov al, [si + 1]
    mov [cg_ink], al
    mov al, [si]
    mov bx, cg_gw
    mov cx, 4
.gw:
    xor dx, dx
    shr al, 1
    sbb dx, 0
    mov [bx], dx
    inc bx
    inc bx
    loop .gw
    xor ah, ah                      ; AL = the pattern's code (0: no ground)
    push ax
    mov cx, ax
    shl ax, 1
    add ax, cx
    shl ax, 1
    shl ax, 1                       ; x 12
    add ax, vid_cgdat + CGD_PATS - 12
    mov [cg_pat], ax
    mov al, [si + 2]                ; --- its map's tables ---
    cmp al, [cg_map]
    je .tk
    mov [cg_map], al
    call cg_tabs
.tk:
    pop ax                          ; --- THE GROUND ---
    or al, al
    jnz .fl
    push ds
    pop es
    mov di, CG_MK
    mov cx, 56
    rep stosw                       ; (none: its map alone)
    jmp short .base
.fl:
    call cg_eq
    call cg_flood
    call cg_pinit
.base:
    mov es, [rr_ctx + RRC_TABLES]   ; --- the CGA RFA's head ---
    mov di, [cg_out]
    mov ax, 28 * 256 + 6
    stosw                           ; db 6 bytes a row, db 28 rows
    mov al, 1
    mov ah, [cg_nov]
    stosw                           ; db 1 plane, db overlays
    mov ax, [cg_out]
    add ax, [cg_hd]
    stosw                           ; dw the base
    mov si, CG_HB + RRFA_FR
    mov cx, 8
    rep movsw                       ; the frames, as they were
    mov word [cg_b0p], 4 * 256 + 0  ; the BASE: bytes 0-3, 28 rows...
    mov word [cg_h], 0 * 256 + 28
    mov word [cg_c0], 6 * 256 + 0   ; ...into CGA bytes 0-5
    mov si, CG_IN
    mov di, ax
    mov byte [cg_ov], 0
    call cg_rect
    mov byte [cg_ov], 1
    mov word [cg_t], di             ; (the overlays' data from here)
    mov byte [cg_j], 0
    mov bx, CG_HB + RRFA_OV
.ov:                                ; --- an OVERLAY ---
    mov al, [cg_j]
    cmp al, [cg_nov]
    jae .nx
    mov al, [bx]
    mov [cg_b0p], al                ; its first mode 0Dh byte, its row,
    mov al, [bx + 1]
    mov [cg_y], al
    mov ax, [bx + 2]
    mov [cg_obn], ax                ; its bytes a row and rows
    mov si, [cg_rec]
    mov al, [si + 3]                ; the eyes' CGA bytes - or the mouth's,
    mov cl, [cg_j]                  ; from the neutral frame's mouth on
    cmp cl, [CG_HB + RRFA_FR + 1]
    jb .ey
    mov al, [si + 4]
.ey:
    mov ah, al
    and ah, 0Fh
    mov cl, 4
    shr al, cl
    mov [cg_c0], ax
    push bx
    mov si, [bx + 4]
    xor cx, cx                      ; its planes (bytes x rows each), 112
    mov cl, [cg_h]                  ; apart as the base's are
    xor ax, ax
.oc:
    add al, [cg_obn]
    loop .oc
    mov di, CG_IN
.op:
    mov cx, ax
    call cg_copy
    sub di, ax
    add di, 28 * 4
    cmp di, CG_IN + 4 * 28 * 4
    jb .op
    mov es, [rr_ctx + RRC_TABLES]
    pop bx
    push bx                         ; its record, the CGA's
    mov di, [cg_out]
    add di, bx
    sub di, CG_HB
    mov al, [cg_c0]
    mov ah, [cg_y]
    stosw
    mov al, [cg_nc]
    mov ah, [cg_h]
    stosw
    mov ax, [cg_t]
    stosw
    mov si, CG_IN
    mov di, ax
    call cg_rect
    mov [cg_t], di
    pop bx
    add bx, RRFO_SIZE
    inc byte [cg_j]
    jmp .ov
.nx:
    mov ax, [cg_t]
    mov [cg_out], ax
    add word [cg_rec], CGD_PILOT
    add word [cg_dp], 2
    cmp word [cg_dp], RRF_OFF + RRF_DIR + 2 * (RRPL_N + 1)
    jae .end
    jmp .pilot
.end:
    mov es, [rr_ctx + RRC_TABLES]   ; the store's head: 'RRF', 1, its bytes,
    sub ax, RRF_OFF                 ; the CGA's
    mov [es:RRF_OFF + RRF_SIZE], ax
    mov byte [es:RRF_OFF + RRF_ADP], 1
    pop bp
    ret

; cg_copy - CX bytes of TABLES at SI into DS:DI
cg_copy:
    push ds
    push es
    mov es, [rr_ctx + RRC_TABLES]
    push es
    push ds
    pop es
    pop ds
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    pop es
    pop ds
    ret

; cg_tabs - the map AL's tables: CG_M a byte a role, then for a pixel pair
; whose four planes' bits are a byte (2 bits a plane, the first pixel's the
; higher), in the four plane orders cg_rect makes (CG_TLAY), its CGA bits:
; CG_T0 and CG_T2 bits 7-4 (the byte's first pair), CG_T1 and CG_T3 3-0
cg_tabs:
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add ax, vid_cgdat + CGD_MAPS
    mov si, ax
    mov di, CG_M
    mov dh, 4
.u:
    lodsb
    mov dl, 4
.u2:
    rol al, 1
    rol al, 1
    mov ah, al
    and ah, 3
    mov [di], ah
    inc di
    dec dl
    jnz .u2
    dec dh
    jnz .u
    mov cl, 4
    xor bx, bx
    xor si, si                      ; the first pixel's role...
.a:
    mov dl, [si + CG_M]
    shl dl, 1
    shl dl, 1
    xor di, di                      ; ...the second's
.b:
    mov dh, [di + CG_M]
    or dh, dl                       ; DH their CGA bits
    mov al, dh
    shl al, cl
    mov bl, [si + CG_SA]
    or bl, [di + CG_SB]
    mov [bx + CG_T0], al
    mov bl, [si + CG_SA + 16]
    or bl, [di + CG_SB + 16]
    mov [bx + CG_T1], dh
    mov bl, [si + CG_SA + 32]
    or bl, [di + CG_SB + 32]
    mov [bx + CG_T2], al
    mov bl, [si + CG_SA + 48]
    or bl, [di + CG_SB + 48]
    mov [bx + CG_T3], dh
    inc di
    cmp di, 16
    jb .b
    inc si
    cmp si, 16
    jb .a
    ret

; cg_sa - CG_SA: in each order of CG_TLAY, a role's bits where a pair's
; first pixel has them (2 apart, from bit 7); CG_SB the second's (a bit on)
cg_sa:
    mov di, CG_SA
    mov si, CG_TLAY
.sl:
    xor bx, bx
.sa:
    xor ax, ax
    push si
    mov dx, 4
.s1:
    mov cl, [si]
    inc si
    mov ch, bl
    shr ch, cl
    and ch, 1
    shl al, 1
    shl al, 1
    or al, ch
    dec dx
    jnz .s1
    pop si
    mov [bx + di + (CG_SB - CG_SA)], al
    shl al, 1
    mov [bx + di], al
    inc bx
    cmp bx, 16
    jb .sa
    add di, 16
    add si, 4
    cmp si, CG_TLAY + 16
    jb .sl
    ret

CG_TLAY:                            ; the planes of a pair's byte, from bit 7:
    db 0, 1, 2, 3                   ; pair 0 (CG_T0)
    db 3, 0, 1, 2                   ; pair 1 (CG_T1)
    db 2, 3, 1, 0                   ; pair 2 (CG_T2)
    db 0, 2, 3, 1                   ; pair 3 (CG_T3)

; cg_eq - CG_EQ: each base row's pixels of the ground's role, 32 bits a row
; (word 0 the mode 0Dh bytes 0-1, word 1 bytes 2-3, the first bit x -4),
; the portrait's 24 alone. Its first row and its side columns seed CG_MK
cg_eq:
    mov si, CG_IN
    mov di, CG_EQ
.l:
    mov bx, [si]
    xchg bl, bh
    xor bx, [cg_gw]
    mov dx, [si + 2]
    xchg dl, dh
    xor dx, [cg_gw]
%assign CGK 1
%rep 3
    mov ax, [si + CGK * 28 * 4]
    xchg al, ah
    xor ax, [cg_gw + 2 * CGK]
    or bx, ax
    mov ax, [si + CGK * 28 * 4 + 2]
    xchg al, ah
    xor ax, [cg_gw + 2 * CGK]
    or dx, ax
 %assign CGK CGK + 1
%endrep
    not bx
    not dx
    and bx, 0FFFh
    and dx, 0FFF0h
    mov [di], bx
    mov [di + 2], dx
    and bx, 0800h                   ; the seed: x 0 and x 23...
    and dx, 0010h
    cmp di, CG_EQ
    jne .s
    mov bx, [di]                    ; ...and the whole first row
    mov dx, [di + 2]
.s:
    mov [di + (CG_MK - CG_EQ)], bx
    mov [di + (CG_MK - CG_EQ) + 2], dx
    add si, 4
    add di, 4
    cmp di, CG_EQ + 112
    jb .l
    ret

; cg_flood - the seeds grown through the role, row to row and along a row:
; down once with every row closed along itself, then up and down until a
; pass grows nothing (a fixed point: the pass before it is still met)
cg_flood:
    mov di, CG_MK
.t0:
    lea si, [di - 4]
    xor bp, bp
    call cg_frow
    add di, 4
    cmp di, CG_MK + 112
    jb .t0
.r:
    mov byte [cg_ch], 0
    mov di, CG_MK + 108
.bu:
    lea si, [di + 4]
    call cg_frq
    sub di, 4
    cmp di, CG_MK
    jae .bu
    cmp byte [cg_ch], 0
    je .sw0
    mov byte [cg_ch], 0
    mov di, CG_MK
.td:
    lea si, [di - 4]
    call cg_frq
    add di, 4
    cmp di, CG_MK + 112
    jb .td
    cmp byte [cg_ch], 0
    jne .r
.sw0:
    mov si, CG_MK                   ; the rows' words to the planes' byte
.sw:                                ; order: mode 0Dh byte B at row + B
    lodsw
    xchg al, ah
    mov [si - 2], ax
    cmp si, CG_MK + 112
    jb .sw
    ret

; cg_frow - DI a ground row, SI its neighbour: the row grown from it and
; along itself (cg_ch set when it moved). cg_frq: nothing done when the
; neighbour adds nothing (the row closed along itself already). Clobbers
; AX BX CX DX SI BP
cg_frq:
    mov bp, 1
cg_frow:
    mov bx, [di + (CG_EQ - CG_MK)]
    mov cx, [di + (CG_EQ - CG_MK) + 2]
    mov dx, [si]
    mov ax, [si + 2]
    and dx, bx
    and ax, cx
    or dx, [di]
    or ax, [di + 2]
    or bp, bp
    jz .hs
    cmp dx, [di]
    jne .hs
    cmp ax, [di + 2]
    je .x
.hs:
    mov [cg_ft], dx
    mov [cg_ft + 2], ax
    mov si, dx
    mov bp, ax
    shl bp, 1
    rcl si, 1
    or si, dx
    or bp, ax
    shr dx, 1
    rcr ax, 1
    or dx, si
    or ax, bp
    and dx, bx
    and ax, cx
    cmp dx, [cg_ft]
    jne .hs
    cmp ax, [cg_ft + 2]
    jne .hs
    cmp dx, [di]
    jne .ch
    cmp ax, [di + 2]
    je .x
.ch:
    mov [di], dx
    mov [di + 2], ax
    mov byte [cg_ch], 1
.x:
    ret

; cg_rect - DS:SI a rectangle's mode 0Dh planes (CG_IN: 112 bytes apart;
; cg_b0p .. cg_nc), ES:DI its CGA bytes (cg_nc a row): DI past them. A mode
; 0Dh byte a step - its eight pixels, two CGA bytes, a word stored. A row
; whose first CGA byte is a pair's second (the lead) stores a byte early,
; the one before the row, kept and put back; one whose last is a pair's
; first stores a byte late, the next row's first, which that row stores
; (the last row's: a byte past the rectangle, which what follows stores -
; or TABLES past the store). Clobbers all but DS ES BP
cg_rect:
    push bp
    mov [cg_o], di
    mov al, [cg_h]
    mov [cg_r], al
    mov al, [cg_c0]
    mov ah, al
    inc al
    shr al, 1                       ; Bs = (c0 + 1) / 2 ..
    add ah, [cg_nc]
    shr ah, 1                       ; .. Be = (c0 + n) / 2
    sub ah, al
    inc ah
    shl ah, 1
    mov [cg_nb2], ah                ; 2 x the mode 0Dh bytes a row
    mov ah, al
    shl ah, 1
    sub ah, [cg_c0]
    neg ah
    inc ah
    mov [cg_ld], ah                 ; c0 - (2 Bs - 1): the lead, 1 or 0
    xor ah, ah
    sub al, [cg_b0p]
    add si, ax                      ; SI: the row's first byte, plane 0
    mov [cg_rs], si
    add al, [cg_b0p]
    mov bl, [cg_y]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    add bx, ax
    add bx, CG_MK
    sub bx, si
    mov bp, bx                      ; BP its ground byte's, less SI
    shl ax, 1
    add ax, cg_pi
    mov [cg_pr0], ax                ; the pattern's col 2 Bs - 1, row 0
    mov al, [cg_y]
    mov [cg_py], al
.row:
    mov di, [cg_o]
    mov al, [es:di - 1]             ; (the byte a lead stores over, kept)
    mov [cg_sv], al
    mov al, [cg_ld]
    cbw
    sub di, ax                      ; DI the row's first pair
    mov al, [cg_py]                 ; its pattern's row, the portrait's
    and ax, 3                       ; mod 4...
    mov cl, 3
    shl ax, cl
    add ax, [cg_pr0]
    sub ax, di
    mov [cg_pir], ax                ; ...[cg_pir + DI] DI's pair's
    mov al, [cg_nb2]
    cbw
    add ax, di
    mov [cg_re], ax
    mov cl, 4                       ; (CL 4 the row through)
.byte:
    mov al, [si]                    ; the four planes' bytes: 8 pixels
    mov ah, [si + 28 * 4]
    mov dl, [si + 2 * 28 * 4]
    mov dh, [si + 3 * 28 * 4]
    mov ch, [ds:bp + si]            ; THE GROUND among them: the base's
    or ch, ch                       ; ground there...
    jz .ng
    cmp byte [cg_ov], 0             ; (the base's ground IS of the role)
    je .ng
    mov bl, al                      ; ...and of its role (an overlay's)
    xor bl, [cg_gw]
    mov bh, ah
    xor bh, [cg_gw + 2]
    or bl, bh
    mov bh, dl
    xor bh, [cg_gw + 4]
    or bl, bh
    mov bh, dh
    xor bh, [cg_gw + 6]
    or bl, bh
    not bl
    and ch, bl
.ng:
    inc si
    ; THE MAP: the planes' 2-bit fields TRANSPOSED - a pixel pair's four
    ; planes a byte, in an order a table each knows (cg_tabs, CG_TLAY)
    ror dx, cl                      ; p0 p1 p2 p3 in AL AH DL DH
    mov bx, ax
    xor bx, dx
    and bx, 0F0Fh
    xor ax, bx                      ; pairs 0-1: AL p0 p2, AH p1 p3
    xor dx, bx                      ; pairs 2-3: DL p3 p0, DH p2 p1
    ror ah, 1
    ror ah, 1
    ror dl, 1
    ror dl, 1
    mov bl, al
    xor bl, ah
    and bl, 33h
    xor al, bl                      ; AL pair 0, AH pair 1
    xor ah, bl
    mov bl, dh
    xor bl, dl
    and bl, 33h
    xor dh, bl                      ; DH pair 2, DL pair 3
    xor dl, bl
    xor bh, bh
    mov bl, ah
    mov ah, [bx + CG_T1]
    mov bl, al
    mov al, [bx + CG_T0]
    or al, ah
    mov bl, dl
    mov dl, [bx + CG_T3]
    mov bl, dh
    mov ah, [bx + CG_T2]
    or ah, dl                       ; AX the two CGA bytes
    or ch, ch                       ; THE GROUND: its pixels (CH, a bit
    jz .st                          ; each) the pattern's, in its ink,
    mov bx, [cg_pir]                ; black between
    mov dx, [bx + di]               ; the pattern in its ink, the pair's
    push ax
    mov al, ch
    shr al, cl
    mov ah, ch
    and ah, 0Fh
    mov bx, vid_cgsp
    xlat
    xchg al, ah
    xlat
    xchg al, ah                     ; AX = the two bytes' ground masks
    and dx, ax
    not ax
    pop bx
    and ax, bx
    or ax, dx
.st:
    stosw
    cmp di, [cg_re]
    jb .byte
    mov bx, [cg_o]                  ; the byte before the row put back
    mov al, [cg_sv]
    mov [es:bx - 1], al
    mov al, [cg_nc]
    xor ah, ah
    add bx, ax
    mov [cg_o], bx
    mov al, [cg_obn]
    cbw
    add [cg_rs], ax
    mov si, [cg_rs]
    neg ax
    add ax, 4
    add bp, ax                      ; (the next ground row: 4 on, less a row)
    inc byte [cg_py]
    dec byte [cg_r]
    jnz .row
    mov di, bx
    pop bp
    ret

; cg_pinit - cg_pi: the pilot's pattern in its ink, a CGA byte a column -1
; .. 6 (8 a row, -1 and 6 black: no ground there), for each row mod 4
cg_pinit:
    mov si, [cg_pat]
    mov di, cg_pi
    mov dh, 4
.r:
    mov byte [di], 0
    inc di
    mov dl, 3
.b:
    lodsb                           ; two columns
    mov ah, al
    mov cl, 4
    shr al, cl
    mov bx, vid_cgsp
    xlat
    and al, [cg_ink]
    mov [di], al
    mov al, ah
    and al, 0Fh
    xlat
    and al, [cg_ink]
    mov [di + 1], al
    inc di
    inc di
    dec dl
    jnz .b
    mov byte [di], 0
    inc di
    dec dh
    jnz .r
    ret

vid_cgsp:                           ; a nibble's pixels as two-bit masks
%assign k 0
%rep 16
    db ((k >> 3) & 1) * 0C0h | ((k >> 2) & 1) * 30h | ((k >> 1) & 1) * 0Ch | (k & 1) * 3
 %assign k k + 1
%endrep
vid_cgdat:  CGD_DATA                ; the pilots, the maps, the patterns
