; =============================================================================
; os8088 - apps/regulus/rrvidhud.inc - REGULUS RUN, VID's cockpit
;
; %included by rrvid.asm. docs/REGULUS-SPEC.md 13 is the contract; the art,
; the layout and every number here that is not code come from
; tools/rrpanel.py (build/rrgen/rrpanel.inc, generated, never committed).
;
;   AT THE MODE SET (vid_panel): the format's art stream expanded straight
;   onto the card (vid_art), the static labels drawn from the glyphs the spine
;   copied at INIT, the scanner's background saved, every cache reset to what
;   the art shows - empty bars on their tracks, blank fields, no dot.
;
;   EVERY FRAME (vid_hud, RRV_V_HUD): SCENE's INSTRUMENT block compared with
;   the copy of it the last pass took. Unchanged, and every instrument checked
;   since it last changed: return (the IDLE pass). Otherwise the ROUND ROBIN
;   moves on by at most VID_CHECKS instruments: each compares its RAW key (the
;   values it reads); a changed raw key computes the DISPLAY key (pixels,
;   characters, a dot's place), and only a changed display key redraws - and
;   THE FIRST REDRAW ENDS THE PASS. So at most one instrument a frame, at most
;   three looked at, and each of N looked at within N / 3 frames. On an 8088
;   a look is ~1,000 cycles, which is why it is not all N every frame.
;
;   A redraw writes each pixel once: a bar only the pixels between its old
;   and new length (masked at the ends), a field only the cells whose
;   character changed, the scanner the background-plus-new-dot over the old
;   dot's box and then the new one's (bytes both boxes share get the same
;   value twice, which nothing can see).
;
; Assembled into VID (Hercules, CGA) and into VP (mode 0Dh, rrvp.asm, with
; VID_P16 defined): the instruments' LOGIC is this file's for both - the
; keys, the round robin, the formats - and the few routines that put bytes
; on the card are VID's below and VP's in rrvp.asm (%ifndef VID_P16). VP's
; HUD keeps a cache set a display page (REGULUS-SPEC 8.3): vid_icb is the
; live set's base, and a change of the block makes the parked set stale too.
; =============================================================================
%include "rrpanel.inc"

VID_FPSWIN  equ 73                  ; ticks a frame-rate window lasts: 2.005 s,
                                    ; so frames x 5 is frames a second x 10
VID_TFLEE   equ 5                   ; rrsim AI_FLEE
VID_CHECKS  equ 3                   ; instruments a frame looks at, at most
RP_CACHE    equ 32                  ; bytes of cache an instrument (vid_ic)
RPC_KA      equ 0                   ;   dw raw key (a bar: its value)
RPC_KB      equ 2                   ;   dw raw key (a bar: its maximum)
RPC_D       equ 4                   ;   dw display key: a bar's length; a dot's x
RPC_D2      equ 6                   ;   dw a dot's y, bit 15 = from behind
RPC_ROW     equ 8                   ;   dw the card offset of its row y, column 0
RPC_KC      equ 10                  ;   dw (the scanner: z)
RPC_TEXT    equ 10                  ;   the characters on the card (a field)
%if RPC_TEXT + RP_TEXTMAX > RP_CACHE
 %error "rrvidhud: a field's characters outgrow its cache"
%endif

%macro VMPUT 0                      ; [es:di] = ([es:di] & ~AH) | (AL & AH),
    mov cl, al                      ; DI + 1. Keeps AL
    and cl, ah
    not ah
    and ah, [es:di]
    or ah, cl
    mov [es:di], ah
    inc di
%endmacro

%macro VNEXT 0                      ; DI = a card offset -> the same column
    add di, 2000h                   ; one line down: the next bank, and from
    cmp di, [vid_wrap]              ; the last bank the first bank's next row
    jb %%k
    sub di, [vid_back]
%%k:
%endmacro

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; -----------------------------------------------------------------------------
; vid_panel - the mode is set and the geometry filled: this format's cockpit.
; CF=1 = no panel here (the caller draws the plain frame).
; -----------------------------------------------------------------------------
vid_panel:
    mov word [vid_ph], 0
%ifdef VIDB_HERC                     ; (a build carries its one format's art:
    mov si, rp_herc                 ; VIDH Hercules', VIDC the CGA's)
    cmp byte [G(RRG_FMT)], RRF_1BPP
%else
    mov si, rp_cga
    cmp byte [G(RRG_FMT)], RRF_2BPP
%endif
    jne .no
    mov al, [vid_fast]              ; an interleave we step in registers
    or al, al
    jz .no
    mov ax, [si + RPH_VX]           ; the art was drawn round THIS view
    cmp ax, [G(RRG_VX)]
    jne .no
    mov ax, [si + RPH_VY]
    cmp ax, [G(RRG_VY)]
    jne .no
    mov al, [si + RPH_STRIDE]
    xor ah, ah
    cmp ax, [vid_fsi + FSI_STRIDE]
    jne .no
    mov al, [vid_fast]              ; banks
    cbw
    mul word [vid_fsi + FSI_BSTEP]
    mov [vid_wrap], ax              ; banks x the bank step
    sub ax, [vid_fsi + FSI_STRIDE]
    mov [vid_back], ax
    mov [vid_ph], si
    mov al, [si + RPH_PPS]
    mov [vid_pps], al
    mov al, [si + RPH_BPP]
    mov [vid_bpp], al
    mov ax, [si + RPH_SBW]
    mov [vid_sbw], ax
    call vid_art
    call vid_labels
    call vid_scansave
    call vid_hreset
    clc
    ret
.no:
    stc
    ret

; vid_art - the art stream onto the card (tools/rrpanel.py: LIT, FILL, SKIP,
; UP; no op crosses a row's end)
vid_art:
    mov si, [vid_ph]
    mov si, [si + RPH_ART]
    mov es, [G(RRG_VSEG)]
    xor di, di                      ; DI = the row's first byte
    mov [vid_y], di
.row:
    mov word [vid_x], 0
.op:
    lodsb
    mov cl, al
    and cx, 63
    inc cx
    mov [vid_cnt], cx
    push di
    add di, [vid_x]
    test al, 80h
    jnz .su
    test al, 40h
    jnz .fill
    rep movsb                       ; LIT
    jmp short .nx
.fill:
    lodsb                           ; FILL
    rep stosb
    jmp short .nx
.su:
    test al, 40h
    jz .nx                          ; SKIP
    cmp al, 0FFh
    jne .up
    mov cx, [vid_fsi + FSI_STRIDE]  ; ROW: the whole row (x is 0)
    mov [vid_cnt], cx
.up:
    lodsb                           ; UP: AL = rows up
    push si
    push di
    xor ah, ah
    mov dx, [vid_y]
    sub dx, ax
    xchg ax, dx
    call vid_lineoff
    pop di
    add ax, [vid_x]
    mov si, ax
    mov cx, [vid_cnt]
    push ds
    push es
    pop ds
    rep movsb
    pop ds
    pop si
.nx:
    pop di
    mov ax, [vid_cnt]
    add ax, [vid_x]
    mov [vid_x], ax
    cmp ax, [vid_fsi + FSI_STRIDE]
    jb .op
    VNEXT
    RR_SNDPOLL                      ; (a row: the sound keeps time, 14.2)
    inc word [vid_y]
    mov ax, [vid_y]
    cmp ax, [G(RRG_SH)]
    jb .row
    ret

%endif

; vid_labels - the static text: (dw x, dw y, db combo, db len, chars)...
vid_labels:
    mov si, [vid_ph]
    mov si, [si + RPH_LAB]
.l:
    lodsw
    cmp ax, 0FFFFh
    je .x
    mov [vid_lx], ax
    lodsw
    mov [vid_ly], ax
    lodsb
    call vid_combo
    lodsb
    xor ah, ah
    mov [vid_tn], ax
    push si
    push ds
    pop es
    mov di, vid_tz                  ; a cache of zeros: every cell is drawn
    mov cx, ax
    xor al, al
    rep stosb
    mov ax, [vid_ly]
    mov dx, [vid_lx]
    call vid_cardxy
    pop si
    push si
    mov bx, vid_tz
%ifdef VID_P16                      ; mode 0Dh: a label at any pixel (a cell
    mov al, [vid_lx]                ; is a byte there, the LO layout's labels
    and al, 7                       ; are on CGA's 4)
    mov [vp_tsh], al
    call vid_text
    mov byte [vp_tsh], 0
%else
    call vid_text
%endif
    pop si
    add si, [vid_tn]
    jmp short .l
.x:
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; vid_scansave - the scanner's box, card -> vid_scan, before any dot
vid_scansave:
    mov si, [vid_ph]
    mov ax, [si + RPH_SBY]
    mov dx, [si + RPH_SBX]
    mov cl, [vid_pps]
    shl dx, cl
    push si
    call vid_cardxy
    pop si
    mov bp, [si + RPH_SBH]
    mov bx, [si + RPH_SBW]
    mov dx, [vid_wrap]
    mov ax, [vid_back]
    mov cx, [G(RRG_VSEG)]
    push ds
    pop es
    mov si, di
    mov di, vid_scan
    push ds
    mov ds, cx
.row:
    push si
    mov cx, bx
    rep movsb                       ; card (DS) -> ours (ES)
    pop si
    add si, 2000h
    cmp si, dx
    jb .k
    sub si, ax
.k:
    dec bp
    jnz .row
    pop ds
    ret

%endif

; vid_hreset - every cache to what the art shows
vid_hreset:
    push ds
    pop es
    mov si, [vid_ph]
    mov cl, [si + RPH_NINST]
    xor ch, ch
    mov si, [si + RPH_INST]
    mov di, vid_ic
.l:
    push cx
    mov ax, 0FFFFh
    stosw                           ; KA
    stosw                           ; KB
    cmp byte [si + RPI_TYPE], IT_SCAN
    je .d
    xor ax, ax                      ; a bar's length 0: the track
.d:
    stosw                           ; D
    mov ax, 0FFFFh
    stosw                           ; D2
    mov ax, 2020h                   ; a field's blanks (the scanner's KC: a
    mov cx, (RP_CACHE - 8) / 2      ; key no position has... near enough:
    rep stosw                       ; KA..KB force the first pass anyway)
    add si, RPI_SIZE
    pop cx
    loop .l
    mov si, [vid_ph]                ; each instrument's row on the card
    mov cl, [si + RPH_NINST]
    xor ch, ch
    mov si, [si + RPH_INST]
    mov di, vid_ic
.r:
    push cx
    push di
    mov ax, [si + RPI_Y]
    call vid_lineoff
    pop di
    mov [di + RPC_ROW], ax
    add si, RPI_SIZE
    add di, RP_CACHE
    pop cx
    loop .r
    xor ax, ax
    mov [vid_rr], al
    mov [vid_fon], al
    mov [vid_clean], al             ; nothing is known to be up to date
    mov [vid_fps], ax
    mov si, [vid_ph]
    mov al, [si + RPH_NINST]
    mov [vid_ni], al
    mov ax, [si + RPH_INST]
    mov [vid_ib], ax
    mov [vid_isp], ax               ; the round robin starts at the first
    mov word [vid_icp], vid_ic
    mov word [vid_icb], vid_ic
    ret

; -----------------------------------------------------------------------------
; RRV_V_HUD - DX = ticks, CX = frames (REGULUS-SPEC 4.2). At most one
; instrument redrawn - and none while slot X1 is home: the debugger's overlay
; owns the console then, and its unload sets the mode afresh (REGULUS-SPEC
; 13.3, 16)
; -----------------------------------------------------------------------------
vid_hud:
    cmp word [vid_ph], 0
    je .out
    mov es, [rr_ctx + RRC_SDS]
    test byte [es:RR_DBG_OFF + RRDB_FLAGS], RRDF_DBG
    jnz .out
    cmp byte [vid_fon], 0           ; the frame rate: frames in a window of
    jne .f1                         ; VID_FPSWIN ticks
    mov byte [vid_fon], 1
    jmp short .fset
.f1:
    mov ax, dx
    sub ax, [vid_ft0]
    cmp ax, VID_FPSWIN
    jb .nf
    mov ax, cx
    sub ax, [vid_ff0]
    mov bx, 5
    push dx
    mul bx
    pop dx
    mov [vid_fps], ax
.fset:
    mov [vid_ft0], dx
    mov [vid_ff0], cx
.nf:
    push ds                         ; SCENE's block against our copy
    pop es
    mov si, RRSI
    mov di, vid_iv
    mov cx, (RRSI_SIZE + RRSI_NOTESZ) / 2   ; the block and the NOTE
    push ds
    mov ds, [rr_ctx + RRC_SCENE]
    repe cmpsw
    pop ds
    jne .copy
    mov ax, [vid_fps]
    cmp ax, [vid_fpsd]
    jne .new
    mov al, [vid_clean]
    cmp al, [vid_ni]
    jb .pass
.out:                               ; THE IDLE PASS: nothing new, and every
    clc                             ; instrument checked since it last moved
    retf
.copy:
    mov si, RRSI
    mov di, vid_iv
    mov cx, (RRSI_SIZE + RRSI_NOTESZ) / 2   ; the block and the NOTE
    push ds
    mov ds, [rr_ctx + RRC_SCENE]
    rep movsw
    pop ds
.new:
    mov byte [vid_clean], 0
    mov byte [vid_kclean], 0        ; (a flipping mode's other page's caches
                                    ; are behind too)
    mov ax, [vid_fps]
    mov [vid_fpsd], ax
    call vid_derive
.pass:
    mov byte [vid_left], VID_CHECKS
.l:
    mov si, [vid_isp]
    mov bx, [vid_icp]
    mov al, [vid_rr]
    mov [vid_ii], al
    call vid_k1
    pushf
    mov si, [vid_isp]               ; the round robin moves on either way
    add si, RPI_SIZE
    mov bx, [vid_icp]
    add bx, RP_CACHE
    mov al, [vid_rr]
    inc ax
    cmp al, [vid_ni]
    jb .w
    xor al, al
    mov si, [vid_ib]
    mov bx, [vid_icb]               ; (this page's caches)
.w:
    mov [vid_rr], al
    mov [vid_isp], si
    mov [vid_icp], bx
    cmp byte [vid_clean], 250       ; one more instrument agrees with the copy
    jae .c
    inc byte [vid_clean]
.c:
    popf
    jc .drew
    dec byte [vid_left]
    jnz .l
    clc
    retf
.drew:                              ; (a separate exit: a probe can tell them
    clc                             ; apart, and vid_ii says which it was)
    retf

; vid_derive - from the copy: is there a target, and the message's number
vid_derive:
    xor ax, ax                      ; AL = the message, AH = a target
    test byte [vid_iv + RRSI_FLAGS], RRSIF_LIVE
    jz .x
    mov al, [vid_iv + RRSI_RESULT]
    cmp al, 1                       ; won, or the enemy escaped: no target
    je .x
    cmp al, 3
    je .x
    mov ah, 1
    or al, al
    jnz .x                          ; lost / escaped: 2, 4
    mov bx, [vid_iv + RRSI_HULL + 2]
    shr bx, 1
    shr bx, 1
    mov al, 5
    cmp [vid_iv + RRSI_HULL], bx
    jb .x                           ; HULL CRITICAL below a quarter
    inc ax
    cmp word [vid_iv + RRSI_SHIELD], 0
    je .x                           ; SHIELDS DOWN
    inc ax
    mov bx, [vid_iv + RRSI_ENERGY + 2]
    mov cl, 3
    shr bx, cl
    cmp [vid_iv + RRSI_ENERGY], bx
    jb .x                           ; ENERGY LOW below an eighth
    inc ax
    cmp word [vid_iv + RRSI_ESHIELD], 0
    je .x                           ; TARGET SHIELDS DOWN
    inc ax
    cmp byte [vid_iv + RRSI_AI], VID_TFLEE
    je .x                           ; TARGET RUNNING
    inc ax
    cmp word [vid_iv + RRSI_FAR], 0
    jne .x                          ; CONTACT FADING
    xor al, al
.x:
    cmp byte [vid_iv + RRSI_NOTE], 0    ; the mode module's NOTE, over all
    je .xm                          ; of them (REGULUS-SPEC 15.5)
    mov al, 0FFh
.xm:
    mov [vid_msg], al
    mov [vid_tgt], ah
    ret

; vid_k1 - SI -> an instrument's record, BX -> its cache: check it, and
; redraw it if its display moved. CF=1 = it was redrawn.
vid_k1:
    mov al, [si + RPI_TYPE]
    cmp al, IT_TEXT
    jne .s
    jmp vid_ktext
.s:
    cmp al, IT_SCAN
    jne vid_kbar
    jmp vid_kscan

; --- a bar ------------------------------------------------------------------
vid_kbar:
    mov al, [si + RPI_SRC]
    xor ah, ah
    mov di, ax
    mov ax, [vid_iv + di]           ; the value...
    mov dx, [vid_iv + di + 2]       ; ...and its maximum
    cmp di, RRSI_ESHIELD
    jb .p
    cmp byte [vid_tgt], 0
    jne .p
    xor ax, ax                      ; no target: its bars read empty
.p:
    cmp ax, [bx + RPC_KA]
    jne .ch
    cmp dx, [bx + RPC_KB]
    je .no
.ch:
    mov [bx + RPC_KA], ax
    mov [bx + RPC_KB], dx
    or dx, dx                       ; L = min(max(v, 0), m) x len / m
    jle .zero
    or ax, ax
    jle .zero
    cmp ax, dx
    jbe .m
    mov ax, dx
.m:
    mov cx, dx
    mul word [si + RPI_LEN]
    div cx
    jmp short .have
.zero:
    xor ax, ax
.have:
    mov dx, [bx + RPC_D]
    cmp ax, dx
    je .no                          ; the same pixels: nothing to draw
    mov [bx + RPC_D], ax
    mov cx, [bx + RPC_ROW]
    mov [vid_row0], cx
    mov di, [vid_ph]
    mov di, [di + RPH_PAT]
    cmp ax, dx
    ja .grow
    mov [vid_a], ax                 ; shrink: the track over [L, old)
    mov [vid_b], dx
    mov al, [si + RPI_TRACK]
    jmp short .go
.grow:
    mov [vid_a], dx                 ; grow: the fill over [old, L)
    mov [vid_b], ax
    mov al, [si + RPI_FILL]
.go:
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add di, ax
    mov bx, di                      ; BX -> the pattern
    cmp byte [si + RPI_TYPE], IT_VBAR
    je .v
    call vid_hbar
    stc
    ret
.v:
    mov ax, [si + RPI_LEN]          ; a gauge fills from the bottom: rows
    mov dx, ax                      ; [len - b, len - a) from its top
    sub ax, [vid_b]
    sub dx, [vid_a]
    mov [vid_a], ax
    mov [vid_b], dx
    call vid_vbar
    stc
    ret
.no:
    clc
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; vid_hbar - SI -> the record, pixels [vid_a, vid_b) from the bar's start,
; BX -> the pattern (4 bytes by row & 3). Every row of the bar; the end bytes
; are masked, so the pixels either side are kept.
vid_hbar:
    mov [vid_pp], bx
    mov ax, [si + RPI_X]
    mov dx, ax
    add ax, [vid_a]
    add dx, [vid_b]
    dec dx                          ; AX = the first pixel, DX = the last
    mov [vid_p0], ax
    mov ch, 1
    mov cl, [vid_pps]
    shl ch, cl
    dec ch                          ; CH = pixels a byte - 1
    and al, ch
    cmp byte [vid_bpp], 1
    je .l1
    shl al, 1
.l1:
    mov cl, al
    mov al, 0FFh
    shr al, cl
    mov [vid_lm], al                ; the first byte's pixels
    mov al, dl
    and al, ch
    sub ch, al
    cmp byte [vid_bpp], 1
    je .r1
    shl ch, 1
.r1:
    mov cl, ch
    mov al, 0FFh
    shl al, cl
    mov [vid_rm], al                ; the last byte's
    mov cl, [vid_pps]
    mov ax, [vid_p0]
    shr ax, cl
    shr dx, cl
    sub dx, ax
    mov [vid_nb], dx                ; bytes after the first
    jnz .two
    mov al, [vid_lm]
    and [vid_rm], al                ; one byte: both ends in it
.two:
    mov ax, [si + RPI_Y]
    mov [vid_r], ax
    mov di, [vid_p0]
    mov cl, [vid_pps]
    shr di, cl
    add di, [vid_row0]
    mov es, [vid_dseg]
    mov al, [si + RPI_AUX]
    xor ah, ah
    mov [vid_h2], ax
.row:
    mov bx, [vid_r]
    and bx, 3
    add bx, [vid_pp]
    mov al, [bx]                    ; the pattern's byte for this row
    push di
    mov dx, [vid_nb]
    or dx, dx
    jz .last
    mov ah, [vid_lm]
    VMPUT
    mov cx, dx
    dec cx
    rep stosb
.last:
    mov ah, [vid_rm]
    VMPUT
    pop di
    VNEXT
    inc word [vid_r]
    dec word [vid_h2]
    jnz .row
    ret

; vid_vbar - SI -> the record, rows [vid_a, vid_b) from the gauge's top,
; BX -> the pattern. Whole bytes: a gauge is byte aligned.
vid_vbar:
    mov [vid_pp], bx
    mov ax, [si + RPI_Y]
    add ax, [vid_a]
    mov [vid_r], ax
    mov dx, [si + RPI_X]
    call vid_cardxy
    mov es, [vid_dseg]
    mov cx, [vid_b]
    sub cx, [vid_a]
    mov [vid_h2], cx
    mov dl, [si + RPI_AUX]
    xor dh, dh
.row:
    mov bx, [vid_r]
    and bx, 3
    add bx, [vid_pp]
    mov al, [bx]
    mov cx, dx
    push di
    rep stosb
    pop di
    VNEXT
    inc word [vid_r]
    dec word [vid_h2]
    jnz .row
    ret

%endif

; --- a field of text ---------------------------------------------------------
; Its key is the value in the units it shows, so a range that moves a metre
; costs a compare, and a redraw draws only the cells whose character changed.
vid_ktext:
    mov al, [si + RPI_SRC]
    cmp al, TS_RANGE
    jne .n1
    mov ax, 0FFFFh
    cmp byte [vid_tgt], 0
    jne .rg
    mov [bx + RPC_KB], ax           ; (no target: forget the raw range)
    jmp short .key
.rg:
    mov ax, [vid_iv + RRSI_RANGE]   ; the raw range: no divide while it stands
    cmp ax, [bx + RPC_KB]
    je .no
    mov [bx + RPC_KB], ax
    xor dx, dx
    cmp ax, 20000
    jb .km2
    div word [vid_c200]
    or ah, 80h                      ; tenths of a km, from 10 km
    jmp short .key
.km2:
    div word [vid_c20]              ; hundredths below 10 km
    jmp short .key
.n1:
    cmp al, TS_NAME
    jne .n2
    mov al, [vid_iv + RRSI_MODEL]
    xor ah, ah
    cmp byte [vid_tgt], 0
    jne .key
    mov al, 0FFh
    jmp short .key
.n2:
    cmp al, TS_MSG
    jne .n3
    mov al, [vid_msg]
    xor ah, ah
    cmp al, 0FFh                    ; the NOTE: its serial is the key's high
    jne .key                        ; byte, so a new note redraws
    mov ah, [vid_iv + RRSI_NOTE]
    jmp short .key
.n3:
    mov ax, [vid_fps]
.key:
    cmp ax, [bx + RPC_KA]
    je .no
    mov [bx + RPC_KA], ax
    push bx
    push si
    call vid_format
    pop si
    mov al, [si + RPI_AUX]
    call vid_combo
    mov ax, [si + RPI_LEN]
    mov [vid_tn], ax
    pop bx
    mov di, [si + RPI_X]
    mov cl, [vid_pps]
    shr di, cl
    add di, [bx + RPC_ROW]
    add bx, RPC_TEXT
    mov si, vid_tb
    jmp vid_text                    ; (its CF: drew)
.no:
    clc
    ret

; vid_format - AX = a field's key, SI -> its record: the characters, vid_tb
vid_format:
    push ds
    pop es
    mov di, vid_tb
    mov cx, RP_TEXTMAX
    push ax
    mov al, ' '
    rep stosb
    pop ax
    mov di, vid_tb
    mov cl, [si + RPI_SRC]
    cmp cl, TS_RANGE
    jne .f1
    mov si, vid_s_none
    cmp ax, 0FFFFh
    je .c7
    mov word [di + 4], 'KM'
    test ah, 80h
    jnz .r2
    call vid_3dig                   ; "n.nnKM"
    mov al, [vid_dg]
    mov [di], al
    mov byte [di + 1], '.'
    mov ax, [vid_dg + 1]
    mov [di + 2], ax
    ret
.r2:
    and ah, 7Fh                     ; "nn.nKM"
.dd:
    call vid_3dig
    mov ax, [vid_dg]
    mov [di], ax
    mov byte [di + 2], '.'
    mov al, [vid_dg + 2]
    mov [di + 3], al
    cmp byte [di], '0'
    jne .x
    mov byte [di], ' '
.x:
    ret
.f1:
    cmp cl, TS_NAME
    jne .f2
    mov si, vid_s_none
    cmp al, RRMDL_COUNT
    jae .c7
    mov ah, 7
    mul ah
    add ax, vid_names
    mov si, ax
.c7:
    mov cx, 7
    rep movsb
    ret
.f2:
    cmp cl, TS_MSG
    jne .f3
    mov si, vid_iv + RRSI_NOTET     ; a message, centred in its 20 cells:
    cmp al, 0FFh                    ; the NOTE's text...
    je .nt
    xor ah, ah                      ; ...or the table's
    shl ax, 1
    mov bx, ax
    mov si, [vid_msgs + bx]
.nt:
    xor cx, cx
    push si
.ln:
    lodsb
    or al, al
    jz .lnd
    inc cx
    jmp short .ln
.lnd:
    pop si
    mov ax, 20
    sub ax, cx
    shr ax, 1
    add di, ax
    rep movsb
    ret
.f3:
    cmp ax, 999                     ; the frame rate: "nn.n"
    jbe .dd
    mov ax, 999
    jmp short .dd

; vid_3dig - AX (0..999) -> three ASCII digits at vid_dg. Clobbers BX.
vid_3dig:
    mov bl, 100
    div bl                          ; AL = hundreds, AH = the rest
    add al, '0'
    mov [vid_dg], al
    mov al, ah
    aam                             ; AH = tens, AL = units
    add ax, '00'
    xchg al, ah
    mov [vid_dg + 1], ax
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; vid_combo - AL = a colour combination of this panel: Hercules' XOR byte
; (vid_hx), or the CGA nibble -> byte table (vid_ct). Keeps SI.
vid_combo:
    push si
    mov si, [vid_ph]
    mov si, [si + RPH_CMB]
    xor ah, ah
    cmp byte [vid_bpp], 1
    jne .c
    add si, ax
    mov al, [si]
    mov [vid_hx], al
    pop si
    ret
.c:
    mov cl, 4
    shl ax, cl
    add si, ax
    mov [vid_ct], si
    pop si
    ret

%endif

; vid_cardxy - AX = a row, DX = a pixel x -> DI = the card offset of the byte
; holding it. Clobbers AX, BX, CX, DX.
vid_cardxy:
    push dx
    call vid_lineoff
    pop dx
    mov cl, [vid_pps]
    shr dx, cl
    add ax, dx
    mov di, ax
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; vid_text - SI -> the new characters, BX -> the ones on the card (updated),
; DI = the card offset of the first cell's top row, [vid_tn] cells, the
; combination set (vid_combo). Draws ONLY the cells that changed, a cell at a
; time down its eight rows: the 8x8 glyphs copied at INIT, opaque (ground and
; ink in one write). CF=1 = something changed.
vid_text:
    mov cx, [vid_tn]
    mov byte [vid_tch], 0
    mov es, [vid_dseg]
.c:
    lodsb
    cmp al, [bx]
    je .same
    mov [bx], al
    mov byte [vid_tch], 1
    cmp byte [vid_glf], 0
    je .same                        ; no glyphs: the cache moves, no ink
    push cx
    push si
    push bx
    push di
    cmp al, 'a'
    jb .u
    cmp al, 'z'
    ja .u
    sub al, 32
.u:
    sub al, RR_GLYPH_FIRST
    cmp al, RR_GLYPH_LAST - RR_GLYPH_FIRST
    jbe .g
    mov al, '?' - RR_GLYPH_FIRST
.g:
    xor ah, ah
    mov cl, 3
    shl ax, cl
    add ax, vid_glyph
    mov si, ax                      ; SI -> the glyph
    mov cx, 8
    cmp byte [vid_bpp], 1
    jne .cga
    mov ah, [vid_hx]
.h:                                 ; Hercules: a byte a row
    lodsb
    xor al, ah
    mov [es:di], al
    VNEXT
    loop .h
    jmp short .done
.cga:
    mov bx, [vid_ct]                ; CGA: two, through the nibble table
.cg:
    lodsb
    mov ah, al
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    xlat
    mov [es:di], al
    mov al, ah
    and al, 0Fh
    xlat
    mov [es:di + 1], al
    VNEXT
    loop .cg
.done:
    pop di
    pop bx
    pop si
    pop cx
.same:
    inc bx
    inc di
    cmp byte [vid_bpp], 1
    je .n
    inc di
.n:
    dec cx
    jz .end
    jmp .c
.end:
    cmp byte [vid_tch], 1           ; CF = something changed
    cmc
    ret

%endif

; --- the scanner -------------------------------------------------------------
; The enemy's direction from the nose, Elite's way: the dot sits at (x, y) of
; the unit vector toward it, scaled to the disc, and its SHAPE says whether
; it is ahead (solid) or behind (a ring). The raw key is the position; the
; display key is the dot's place and shape.
vid_kscan:
    cmp byte [vid_tgt], 0
    jne .t
    mov ax, 0FFFFh                  ; no target: no dot (and forget the key)
    mov [bx + RPC_KA], ax
    mov dx, ax
    jmp .have
.t:
    mov ax, [vid_iv + RRSI_POS]
    cmp ax, [bx + RPC_KA]
    jne .ch
    mov ax, [vid_iv + RRSI_POS + 2]
    cmp ax, [bx + RPC_KB]
    jne .ch
    mov ax, [vid_iv + RRSI_POS + 4]
    cmp ax, [bx + RPC_KC]
    jne .ch
    clc
    ret
.ch:
    mov ax, [vid_iv + RRSI_POS]
    mov [bx + RPC_KA], ax
    mov ax, [vid_iv + RRSI_POS + 2]
    mov [bx + RPC_KB], ax
    mov ax, [vid_iv + RRSI_POS + 4]
    mov [bx + RPC_KC], ax
    mov di, [vid_ph]
    mov di, [di + RPH_DOT]
    xor dx, dx
    or ax, ax                       ; z < 0: behind
    jns .f
    add di, 8
    mov dh, 80h
.f:
    mov [vid_spr], di
    mov [vid_sty], dx
    xor ax, ax
    mov [vid_ddx], ax
    mov [vid_ddy], ax
    mov cx, [vid_iv + RRSI_RANGE]
    cmp cx, 16
    jb .ctr                         ; (no range: the centre)
    and ch, 7Fh
    mov ax, [vid_iv + RRSI_POS]
    imul word [si + RPI_LEN]
    idiv cx
    mov dx, [si + RPI_LEN]
    call vid_clamp
    mov [vid_ddx], ax
    mov al, [si + RPI_AUX]
    xor ah, ah
    mov [vid_tmp], ax
    mov ax, [vid_iv + RRSI_POS + 2]
    neg ax                          ; (y is UP; the screen's is down)
    imul word [vid_tmp]
    idiv cx
    mov dx, [vid_tmp]
    call vid_clamp
    mov [vid_ddy], ax
.ctr:
    mov di, [vid_spr]
    mov al, [di + 1]                ; width
    xor ah, ah
    shr ax, 1
    mov dx, [si + RPI_X]
    add dx, [vid_ddx]
    sub dx, ax
    xchg ax, dx                     ; AX = the dot's left pixel
    mov dl, [di]                    ; height
    xor dh, dh
    shr dx, 1
    mov cx, [si + RPI_Y]
    add cx, [vid_ddy]
    sub cx, dx
    mov dx, cx
    or dx, [vid_sty]                ; DX = its top row | behind
.have:
    cmp ax, [bx + RPC_D]
    jne .draw
    cmp dx, [bx + RPC_D2]
    jne .draw
    clc
    ret
.draw:
    xchg ax, [bx + RPC_D]
    xchg dx, [bx + RPC_D2]
    mov [vid_od], ax                ; the old dot
    mov [vid_od2], dx
    mov word [vid_ndh], 0
    mov word [vid_ndh2], 0
    mov ax, [bx + RPC_D]
    cmp ax, 0FFFFh
    je .nn
    mov [vid_npx], ax
    mov ax, [bx + RPC_D2]
    and ah, 7Fh
    mov [vid_ndy], ax
    call vid_dmask
.nn:
    mov ax, [vid_od]                ; the old dot's box: background + new dot
    cmp ax, 0FFFFh
    je .nb
    mov cl, [vid_pps]
    shr ax, cl
    mov dx, ax
    mov ax, [vid_od2]
    mov si, [vid_ph]
    mov si, [si + RPH_DOT]
    test ah, 80h
    jz .of
    add si, 8
.of:
    and ah, 7Fh
    mov cl, [si]
    call vid_dbox
.nb:
    cmp word [vid_ndh], 0           ; the new dot's box
    je .x
    mov ax, [vid_ndy]
    mov dx, [vid_ndc]
    mov cl, [vid_ndh]
    call vid_dbox
.x:
    stc
    ret

; vid_clamp - AX into -DX..DX
vid_clamp:
    cmp ax, dx
    jle .a
    mov ax, dx
.a:
    neg dx
    cmp ax, dx
    jge .b
    mov ax, dx
.b:
    ret

; vid_dmask - the new dot (vid_npx, vid_spr): its first card column, its
; height and colour, and each row's mask over two columns (vid_ndm: low byte
; the first column)
vid_dmask:
    mov si, [vid_spr]
    mov al, [si]
    xor ah, ah
    mov [vid_ndh], ax
    shl ax, 1
    mov [vid_ndh2], ax
    mov al, [si + 2]
    mov [vid_ndk], al
    mov ax, [vid_npx]
    mov cl, [vid_pps]
    mov dx, ax
    shr dx, cl
    mov [vid_ndc], dx
    mov ch, 1
    shl ch, cl
    dec ch
    and al, ch                      ; the pixel in its byte...
    cmp byte [vid_bpp], 1
    je .s
    shl al, 1
.s:
    mov cl, al                      ; ...as a shift
    mov di, vid_ndm
    mov dx, [vid_ndh]
    add si, 3
.l:
    mov ah, [si]
    xor al, al
    shr ax, cl
    xchg al, ah
    mov [di], ax
    inc si
    inc di
    inc di
    dec dx
    jnz .l
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; vid_dbox - AX = a box's top row, CL = its rows, DX = its first card column:
; two columns of the saved background with the NEW dot laid over them, one
; word write a row
vid_dbox:
    push cx
    mov bx, ax
    sub bx, [vid_ndy]
    shl bx, 1                       ; BX = 2 x the row in the new dot (or not)
    mov cl, 0                       ; how our columns meet the dot's: 0 the
    mov si, dx                      ; same, 1 ours start at its second, 2 our
    sub si, [vid_ndc]               ; second is its first, 3 apart
    jz .m
    inc cx
    cmp si, 1
    je .m
    inc cx
    cmp si, -1
    je .m
    inc cx
.m:
    mov [vid_bmode], cl
    mov si, [vid_ph]
    push dx
    push ax
    sub ax, [si + RPH_SBY]
    mul word [vid_sbw]
    pop cx                          ; CX = the top row
    pop dx
    add ax, dx
    sub ax, [si + RPH_SBX]
    add ax, vid_scan
    push ax
    mov ax, cx
    mov cl, [vid_pps]
    shl dx, cl
    push bx
    call vid_cardxy
    pop bx
    pop si                          ; SI -> the saved background
    pop bp
    and bp, 0FFh                    ; BP = rows
    mov es, [vid_dseg]
.row:
    mov ax, [si]                    ; the background's two bytes
    cmp bx, [vid_ndh2]
    jae .put                        ; not a row of the new dot
    mov dx, [vid_ndm + bx]          ; DL = the dot's first column, DH = second
    mov cl, [vid_bmode]
    or cl, cl
    jz .both
    dec cl
    jz .s1
    dec cl
    jnz .put
    mov dh, dl                      ; our second column is its first
    xor dl, dl
    jmp short .both
.s1:
    mov dl, dh                      ; our first column is its second
    xor dh, dh
.both:
    mov cl, [vid_ndk]
    mov ch, cl
    and cx, dx
    not dx
    and ax, dx
    or ax, cx
.put:
    mov [es:di], ax
    add si, [vid_sbw]
    VNEXT
    inc bx
    inc bx
    dec bp
    jnz .row
    ret

%endif

; -----------------------------------------------------------------------------
; THE TWO PAGES (VP's mode 0Dh, REGULUS-SPEC 8.3; VID's lone Hercules, 8.4):
; R3D draws the HIDDEN page ([vid_hseg], COMPOSE's RRD_HSEG) and PRESENT flips
; to it; the HUD draws there too, BEFORE the present (the mode table), with
; that page's own caches. [vid_pg1] is page 1's index (1, or 4 on a VGA - a
; page whose start address's low byte is page 0's, so a flip that does not
; wait cannot latch half of it, SPEC.md 53.10.1) and [vid_pnow] RRP_NOW or 0.
; -----------------------------------------------------------------------------

%ifndef VIDB_CGA                     ; (VP's and VIDH's: the CGA has one page)
; vid_pgcache - after vid_hreset: the other page's caches the same, the live
; set page 1's (the hidden one first)
vid_pgcache:
    push ds
    pop es
    mov si, vid_ic                  ; the other page's caches: the same
    mov di, vid_ic2
    mov cx, RP_MAXINST * RP_CACHE / 2
    rep movsw
    mov word [vid_icb], vid_ic
    mov word [vid_kicb], vid_ic2
    mov word [vid_kicp], vid_ic2
    mov ax, [vid_ib]
    mov [vid_kisp], ax
    xor al, al
    mov [vid_krr], al
    mov [vid_kclean], al
    mov byte [vid_hown], 1          ; the live set is page 1's (hidden first)
    ret

; vid_pgstart - SETUP's last step on a flipping mode: page 0 on the glass,
; page 1 hidden, nothing drawn; a test flip to page 0 (which is on the glass:
; a kernel that refuses it does not flip this mode) - refused, ONE page
vid_pgstart:
    mov es, [rr_ctx + RRC_COMPOSE]
    mov ax, [vid_seg1]
    mov [es:RRD_HSEG], ax
    mov [vid_hseg], ax
    mov byte [es:RRD_DREW], 0
    mov byte [vid_hid], 1
    mov byte [vid_one], 0
    cmp byte [G(RRG_PAGES)], 2
    jb vid_single
%ifdef RR_FLIPTEST
    mov byte [vid_flips], RR_FLIPTEST
    ret
%else
    mov al, [vid_pnow]
    RR_SVC RRSV_PAGE
    jc vid_single
    ret
%endif

; vid_fpresent - RRV_V_PRESENT on a flipping mode: the hidden page R3D drew,
; onto the glass (RRSV_PAGE; with RRP_NOW a CRTC's latch is RRSV_LATCH's),
; and the other page hidden. A frame R3D did not draw is not flipped to, so
; the glass never goes back a frame
vid_fpresent:
    mov es, [rr_ctx + RRC_COMPOSE]
    cmp byte [es:RRD_DREW], 0
    je .x                           ; nothing new: the glass stays as it is
    cmp byte [vid_one], 0
    jne .x1                         ; one page: R3D drew on the glass
    mov al, [vid_hid]
    or al, al
    jz .i
    mov al, [vid_pg1]
.i:
    or al, [vid_pnow]
%ifdef RR_FLIPTEST                  ; (a test's build: the flip refused after
    sub byte [vid_flips], 1         ; RR_FLIPTEST of them)
    jc .no
%endif
    RR_SVC RRSV_PAGE
    jnc .ok
.no:
    call vid_single                 ; REFUSED: never draw a page nobody sees.
.x1:                                ; The frame just drawn is lost; the next
    mov byte [es:RRD_DREW], 0       ; is on the glass
    jmp short .x
.ok:
    mov byte [es:RRD_DREW], 0
    xor byte [vid_hid], 1
    mov ax, [vid_seg0]
    cmp byte [vid_hid], 0
    je .p
    mov ax, [vid_seg1]
.p:
    mov [es:RRD_HSEG], ax
    mov [vid_hseg], ax
.x:
    clc
    retf

; vid_fexit - RRV EXIT on a flipping mode: PAGE 0 back on the glass before
; the bracket ends (SPEC.md 53.10: the kernel restores the desktop's mode,
; not the page a package left selected - a lone Hercules that left on page 1
; came back to the desktop showing the game's last frame, one exit in two).
; Refused (no bracket, no mode, one page): nothing to put back
vid_fexit:
    mov al, [vid_pnow]              ; (page 0; no wait where a flip takes none)
    RR_SVC RRSV_PAGE
    xor ax, ax                      ; (CF = 0)
    retf

; vid_single - ONE PAGE from here on (REGULUS-SPEC 8.3): the page on the glass
; is the one R3D and the HUD draw, every frame. Each keeps a page's history
; and swaps sets only when the page it is handed changes, so a page that
; never changes is one set, true of the last frame. Clobbers AX, ES.
vid_single:
    mov byte [vid_one], 1
    mov al, [vid_hid]               ; the page on the glass is the other one
    xor al, 1
    mov [vid_hid], al
    mov ax, [vid_seg0]
    jz .p                           ; (ZF: the XOR's)
    mov ax, [vid_seg1]
.p:
    mov [vid_hseg], ax
    mov es, [rr_ctx + RRC_COMPOSE]
    mov [es:RRD_HSEG], ax
    ret

; vid_fhud - RRV_V_HUD on a flipping mode: rrvidhud's pass on the hidden page
; with its own caches
vid_fhud:
    mov ax, [vid_hseg]
    mov [vid_dseg], ax
    mov al, [vid_hid]
    cmp al, [vid_hown]
    je .go
    mov [vid_hown], al
    call vid_hswap
.go:
    jmp vid_hud

; vid_hswap - the live page's HUD state and the parked page's trade places
vid_hswap:
    mov al, [vid_rr]
    xchg al, [vid_krr]
    mov [vid_rr], al
    mov al, [vid_clean]
    xchg al, [vid_kclean]
    mov [vid_clean], al
    mov ax, [vid_isp]
    xchg ax, [vid_kisp]
    mov [vid_isp], ax
    mov ax, [vid_icp]
    xchg ax, [vid_kicp]
    mov [vid_icp], ax
    mov ax, [vid_icb]
    xchg ax, [vid_kicb]
    mov [vid_icb], ax
    ret
%endif

; --- the words the fields are made of ---------------------------------------
vid_c10:    dw 10
vid_c20:    dw 20
vid_c200:   dw 200
vid_s_none: db '-------'
vid_names:  db 'FIGHTER', 'GUNSHIP', 'RAIDER ', 'STATION'
%if ($ - vid_names) != RRMDL_COUNT * 7
 %error "vid_names: one 7-cell name per RRMDL_*"
%endif
vid_msgs:   dw vid_m0, vid_m1, vid_m2, vid_m3, vid_m4, vid_m5, vid_m6, vid_m7
            dw vid_m8, vid_m9, vid_m10
vid_m0:     db 0
vid_m1:     db 'TARGET DESTROYED', 0
vid_m2:     db 'SHIP DESTROYED', 0
vid_m3:     db 'TARGET JUMPED OUT', 0
vid_m4:     db 'CONTACT BROKEN', 0
vid_m5:     db 'HULL CRITICAL', 0
vid_m6:     db 'SHIELDS DOWN', 0
vid_m7:     db 'ENERGY LOW', 0
vid_m8:     db 'TARGET SHIELDS DOWN', 0
vid_m9:     db 'TARGET RUNNING', 0
vid_m10:    db 'CONTACT FADING', 0
