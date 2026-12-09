; =============================================================================
; os8088 - apps/regulus/rrdbg.asm - REGULUS RUN, module DBG (slot X1)
;
; THE DEBUGGER (docs/REGULUS-SPEC.md 16). Never resident in play: Shift+F10
; (any mode; plain F10 is SAVE NOW's, 18.17) or the host's RRMB_LOAD brings it
; in, Shift+F10 again takes it out. While it is home the spine's taps are
; live and TIMED (REGULUS-SPEC 9): every tap
; hands it the PIT counts since its previous tap returned, less the sound
; service's, and the sound service's - so the stages it shows exclude its own
; cost, which the spine keeps apart in the INFO record (RRI_TDBG).
;
;   the OVERLAY  40 x 7 cells of the kernel's 8x8 glyphs, white on black, at
;                the bottom of the screen and centred across it (CGA: the
;                console under the view; Hercules: a 320-pixel band in the
;                console's lower half), drawn straight onto the card at
;                RRT_FRAME_END - never inside the view - once a window (36
;                ticks or 64 frames), only the cells whose character changed
;   the MAILBOX  RRMB_DBG_INFO, RRMB_DBG_FUZZ (REGULUS-SPEC 16.3)
;
; One code path for Hercules (1bpp, four banks), CGA (2bpp, two) and VP's
; mode 0Dh (taken as 1bpp, one bank: the graphics controller at rest writes
; the byte to every plane, so white on black; the two pages each get every
; cell, at RRG_VSEG and RRG_VSEG1, so the band is shown whichever page is on the glass).
;
; A module calls no OSAPI_*: os88api.inc is here for the FSXM_* constants.
; =============================================================================
    cpu 8086
%include "os88api.inc"
%include "rrabi.inc"

    RR_MODULE RRM_DBG, RRS_X1
        RR_VERB dg_init             ; 0 INIT
        RR_VERB dg_ok               ; 1 EXIT (the spine sets the mode afresh)
        RR_VERB dg_info             ; 2 INFO
        RR_VERB dg_ok               ; 3 SELFTEST
        RR_VERB dg_tap              ; 4 RRV_X1_TAP
    RR_VERBS_END


%define G(x) (rr_ctx + RRC_GEOM + (x))
%define D(x) (RR_DBG_OFF + (x))
DG_VER      equ 0x0001
DG_COLS     equ 40
DG_ROWS     equ 7
DG_CELLS    equ DG_COLS * DG_ROWS
DG_LINES    equ DG_ROWS * 8
DG_BANDW    equ DG_COLS * 8         ; the band's width in pixels
DG_WINT     equ 36                  ; a window: this many ticks...
DG_WINF     equ 64                  ; ...or this many frames
DG_NST      equ 5                   ; frame stages timed one by one (the rest
                                    ; are added to the last)
C_SIM       equ 0                   ; the accumulators, PIT counts (dd each):
C_ST0       equ 1                   ;   the simulation ticks, the stages,
C_SND       equ C_ST0 + DG_NST      ;   the sound service, the spine and its
C_SPN       equ C_SND + 1           ;   wait
DG_NCAT     equ C_SPN + 1
DG_T_DBG    equ DG_NCAT * 4         ; THE TOTALS (dd each), at the image's end:
DG_T_NF     equ DG_T_DBG + 4        ;   the accumulators, then DBG's own counts,
DG_T_NT     equ DG_T_NF + 4         ;   frames and ticks, of every whole window
DG_T_SIZE   equ DG_T_NT + 4         ;   since the load
DG_STW      equ 40                  ; STATE: what the overlay reads, from
DG_ST0      equ RRST_CKTICK         ;   the checkpoint to the ring's head
%if RRST_REC + RRSR_DATA - DG_ST0 > DG_STW
 %error "DBG: STATE's checkpoint and ring head are not one span"
%endif

dg_info:
    mov ax, DG_VER
dg_ok:
    clc
    retf

; =============================================================================
; INIT - the glyphs (legal inside the bracket: SPEC.md 53.7), the INFO
; record's offset, the CGA's doubling table
; =============================================================================
dg_init:
    mov byte [dg_glf], 1            ; (the glyphs: TABLES', the door's - 13.4)
    RR_SVC RRSV_INFO
    mov [dg_inf], ax
    mov byte [dg_gen], 0FFh         ; no geometry seen: the first refresh
    mov byte [dg_live], 0           ; draws everything
    xor bx, bx                      ; dg_x2: a glyph row byte -> the CGA's
.x2:                                ; two bytes, every lit pixel colour 3
    mov ax, bx                      ; (bit 7 of the byte = bits 15-14 of the
    xor dx, dx                      ; word, stored high byte first)
    mov cx, 8
.b:
    shl dx, 1
    shl dx, 1
    shl al, 1
    jnc .z
    or dl, 3
.z:
    loop .b
    xchg dl, dh                     ; the left four pixels at the lower address
    mov di, bx
    shl di, 1
    mov [dg_x2 + di], dx
    inc bx
    cmp bx, 256
    jb .x2
    clc
    retf

; =============================================================================
; TAP - AL = RRT_*, AH = the stage (slot << 4 | verb) or 0, DX = ticks, SI =
; low and DI = high word of the counts since the last tap less the sound
; service's, CX = the sound service's (REGULUS-SPEC 9)
; =============================================================================
dg_tap:
    mov [dg_tapv], ax
    mov [dg_tk], dx
    or di, di                       ; a clock that ran backwards (a hook call
    jns .p                          ; the kernel put off): count nothing
    xor si, si
    xor di, di
.p:
    add [dg_acc + C_SND * 4], cx
    adc word [dg_acc + C_SND * 4 + 2], 0
    mov bx, C_SPN
    cmp al, RRT_TICK_OUT
    jne .n1
    mov bl, C_SIM
    inc word [dg_nt]
    jmp short .add
.n1:
    cmp al, RRT_STAGE
    jb .add
    cmp al, RRT_FRAME_END
    jae .add
    sub al, RRT_STAGE
    cmp al, DG_NST - 1
    jbe .s
    mov al, DG_NST - 1
.s:
    mov bl, al
    mov [dg_sid + bx], ah
    inc bx                          ; C_ST0 + i
    cmp bl, [dg_nst]
    jbe .add
    mov [dg_nst], bl
.add:
    shl bx, 1
    shl bx, 1
    add [dg_acc + bx], si
    adc [dg_acc + bx + 2], di
    mov al, [dg_tapv]
    cmp al, RRT_TICK_IN
    je dg_fuzz
    cmp al, RRT_FRAME_END
    je dg_fend
    clc
    retf

; the host's fuzz (RRMB_DBG_FUZZ): this tick's input out of the LCG
dg_fuzz:
    cmp word [dg_fz], 0
    je .x
    dec word [dg_fz]
    mov ax, 25173
    mul word [dg_lcg]
    add ax, 13849
    mov [dg_lcg], ax
    mov bl, ah
    and bx, 0Fh                     ; the four steering bits
    RR_SVC RRSV_SETINP
.x:
    clc
    retf

; the frame's end: the mailbox, then the window
dg_fend:
    inc word [dg_nf]
    mov es, [rr_ctx + RRC_SDS]
    call dg_mbox
    cmp byte [dg_live], 0
    jne .live
    mov byte [dg_live], 1           ; the first frame's intervals began before
    jmp short dg_reset              ; we were home: thrown away
.live:
    mov ax, [dg_tk]
    sub ax, [dg_t0]
    cmp ax, DG_WINT
    jae .go
    cmp word [dg_nf], DG_WINF
    jb dg_x
.go:
    call dg_refresh
dg_reset:
    push ds
    pop es
    mov di, dg_acc
    mov cx, (DG_NCAT * 4 + 2 + 2 + 1 + DG_NST) / 2 + 1
    xor ax, ax
    cld
    rep stosw                       ; the accumulators, nf, nt, nst, sid
    mov ax, [dg_tk]
    mov [dg_t0], ax
    mov es, [rr_ctx + RRC_SDS]
    mov bx, [dg_inf]
    xor ax, ax
    mov [es:bx + RRI_TDBG], ax
    mov [es:bx + RRI_TDBG + 2], ax
dg_x:
    clc
    retf

; dg_mbox - ES = the spine's: a DBG command (RRMB_DBG0..) answered now
dg_mbox:
    mov al, [es:D(RRMB_CMD)]
    cmp al, RRMB_DBG0
    jb .x
    mov bx, RRMB_NONE
    cmp al, RRMB_DBG_INFO
    jne .f
    mov bx, DG_VER
    jmp short .done
.f:
    cmp al, RRMB_DBG_FUZZ
    jne .done
    mov ax, [es:D(RRMB_ARG0)]
    mov [dg_lcg], ax
    mov ax, [es:D(RRMB_ARG1)]
    mov [dg_fz], ax
    xor bx, bx
.done:
    mov [es:D(RRMB_RES0)], bx
    mov ax, [dg_fz]
    mov [es:D(RRMB_RES1)], ax
    mov byte [es:D(RRMB_CMD)], 0
    inc byte [es:D(RRMB_SEQ)]
.x:
    ret

; =============================================================================
; dg_refresh - a window is over: take what it read, build the text, draw it
; =============================================================================
dg_refresh:
    cld
    push ds                         ; the snapshot: the debug block, the INFO
    pop es                          ; record (and its TDBG cleared by
    mov di, dg_blk                  ; dg_reset), STATE's checkpoint and ring
    mov si, RR_DBG_OFF
    mov cx, RRDB_SIZE / 2
    push ds
    mov ds, [rr_ctx + RRC_SDS]
    rep movsw
    pop ds
    mov si, [dg_inf]
    mov di, dg_ifo
    mov cx, RRI_SIZE / 2
    push ds
    mov ds, [rr_ctx + RRC_SDS]
    rep movsw
    pop ds
    mov si, DG_ST0
    mov di, dg_st
    mov cx, DG_STW / 2
    push ds
    mov ds, [rr_ctx + RRC_STATE]
    rep movsw
    pop ds
    ; the window's wall time: every interval, and DBG's own
    mov ax, [dg_ifo + RRI_TDBG]
    mov dx, [dg_ifo + RRI_TDBG + 2]
    xor bx, bx
.w:
    add ax, [dg_acc + bx]
    adc dx, [dg_acc + bx + 2]
    add bx, 4
    cmp bx, DG_NCAT * 4
    jb .w
    mov [dg_wall], ax
    mov [dg_wall + 2], dx
    xor bx, bx                      ; THE TOTALS, for a host (REGULUS-SPEC
.t:                                 ; 16.3): every window's sums, kept
    mov ax, [dg_acc + bx]
    mov dx, [dg_acc + bx + 2]
    add [dg_tot + bx], ax
    adc [dg_tot + bx + 2], dx
    add bx, 4
    cmp bx, DG_NCAT * 4
    jb .t
    mov ax, [dg_ifo + RRI_TDBG]
    mov dx, [dg_ifo + RRI_TDBG + 2]
    add [dg_tot + DG_T_DBG], ax
    adc [dg_tot + DG_T_DBG + 2], dx
    mov ax, [dg_nf]
    add [dg_tot + DG_T_NF], ax
    adc word [dg_tot + DG_T_NF + 2], 0
    mov ax, [dg_nt]
    add [dg_tot + DG_T_NT], ax
    adc word [dg_tot + DG_T_NT + 2], 0
    ; the text
    mov di, dg_txt
    mov cx, DG_CELLS
    mov al, ' '
    rep stosb
    call dg_row0
    call dg_row1
    call dg_rows23
    call dg_row4
    call dg_row5
    call dg_row6
    jmp dg_draw

; --- row 0: the adapter, the sound, the heap, the error -----------------------
dg_row0:
    mov di, dg_txt
    mov al, [G(RRG_MODE)]
    mov si, dg_s_herc
    cmp al, FSXM_HERC
    je .a
    mov si, dg_s_cga
    cmp al, FSXM_CGA320
    je .a
    mov si, dg_s_vga
    cmp al, FSXM_VGA0D              ; (mode 0Dh: a VGA's, or an EGA's)
    jne .m
    test byte [G(RRG_FLAGS)], RRGF_VGA
    jnz .a
    mov si, dg_s_ega
    jmp short .a
.m:
    mov si, dg_s_mode
.a:
    call dg_str
    inc di
    mov ax, [G(RRG_SW)]
    call dg_u16
    mov al, 'X'
    stosb
    mov ax, [G(RRG_SH)]
    call dg_u16
    mov di, dg_txt + 14
    mov si, dg_s_spk
    test byte [dg_ifo + RRI_SND], RRSNI_FMUP
    jz .s
    mov si, dg_s_fm
.s:
    call dg_str
    mov di, dg_txt + 19
    mov si, dg_s_free
    call dg_str
    mov ax, [dg_ifo + RRI_FREE]
    mov cl, 6
    shr ax, cl                      ; paragraphs -> KB
    xor dx, dx
    mov cx, ('0' << 8) | 4
    call dg_dec
    mov al, 'K'
    stosb
    mov di, dg_txt + 31
    mov si, dg_s_err
    call dg_str
    mov al, [dg_blk + RRDB_ERR]
    jmp dg_hex2

; --- row 1: the mode, the tick counter, frames a second, ticks a frame ------
dg_row1:
    mov di, dg_txt + DG_COLS
    mov bl, [dg_blk + RRDB_MODE]
    cmp bl, RR_NMODE
    jb .m
    mov bl, RR_NMODE
.m:
    xor bh, bh
    shl bx, 1
    mov si, [dg_modes + bx]
    call dg_str
    mov di, dg_txt + DG_COLS + 7
    mov al, 'T'
    stosb
    inc di
    mov ax, [dg_blk + RRDB_TICKS]
    mov dx, [dg_blk + RRDB_TICKS + 2]
    mov cx, ('0' << 8) | 7
    call dg_dec
    mov di, dg_txt + DG_COLS + 17
    mov si, dg_s_fps
    call dg_str
    ; frames a second x 10 = frames x 11,931,820 / counts: the counts a frame
    ; / 16 first, so the quotient is 16 bits
    mov ax, [dg_wall]
    mov dx, [dg_wall + 2]
    mov bx, [dg_nf]
    call dg_div
    mov cx, 4
.sh:
    shr dx, 1
    rcr ax, 1
    loop .sh
    or dx, dx
    jnz .f0
    or ax, ax
    jz .f0
    xchg ax, bx                     ; BX = counts a frame / 16
    mov ax, 745739 & 0FFFFh
    mov dx, 745739 >> 16
    call dg_div
    or dx, dx
    jz .f1
.f0:
    xor ax, ax
.f1:
    mov cl, 2
    call dg_t10
    mov di, dg_txt + DG_COLS + 27
    mov si, dg_s_tpf
    call dg_str
    mov ax, [dg_nt]
    mov bx, 10
    mul bx
    mov bx, [dg_nf]
    call dg_div
    mov cl, 1
    jmp dg_t10

; --- rows 2 and 3: the stages, thousands of cycles a frame -------------------
; eight cells of ten characters: SIM, each stage, SND, SPN
dg_rows23:
    mov word [dg_cell], 0
    mov bx, C_SIM
    mov si, dg_s_sim
    call dg_tcell
    mov byte [dg_i], 0
.st:
    mov bl, [dg_i]
    cmp bl, [dg_nst]
    jae .se
    inc byte [dg_i]
    xor bh, bh
    mov al, [dg_sid + bx]           ; the stage's name: slot, then verb
    push bx
    mov dl, al
    mov cl, 4
    shr dl, cl
    cmp dl, RR_NSLOT
    jb .sl
    mov dl, RR_NSLOT
.sl:
    xor dh, dh
    mov si, dx
    shl si, 1
    mov cx, [dg_slotn + si]
    mov [dg_nm], cx
    and al, 0Fh
    sub al, RRV_FIRST
    cmp al, 3
    jbe .v
    mov al, 4
.v:
    shl si, 1                       ; (slot x 4)
    xor ah, ah
    add si, ax
    cmp al, 4
    mov al, '?'
    je .vq
    mov al, [dg_vch + si]
.vq:
    mov [dg_nm + 2], al
    pop bx
    inc bx                          ; C_ST0 + i
    mov si, dg_nm
    call dg_tcell
    jmp short .st
.se:
    mov bx, C_SND
    mov si, dg_s_snd
    call dg_tcell
    mov bx, C_SPN
    mov si, dg_s_spn
; dg_tcell - BX = an accumulator, SI = its three-letter name: the next cell,
; the counts a frame / 25 = tenths of a thousand cycles (a count is 4 cycles)
dg_tcell:
    mov ax, [dg_cell]
    cmp ax, 8
    jae .x
    inc word [dg_cell]
    mov di, dg_txt + 2 * DG_COLS
    cmp ax, 4
    jb .r
    sub ax, 4
    mov di, dg_txt + 3 * DG_COLS
.r:
    mov cx, 10
    mul cx
    add di, ax
    mov cx, 3
    rep movsb
    inc di
    shl bx, 1
    shl bx, 1
    mov ax, [dg_acc + bx]
    mov dx, [dg_acc + bx + 2]
    mov bx, [dg_nf]
    call dg_div
    mov bx, 25
    call dg_div
    or dx, dx
    jnz .big
    cmp ax, 9999
    jbe .ok
.big:
    mov ax, 9999
.ok:
    mov cl, 3
    jmp dg_t10
.x:
    ret

; --- row 4: the checkpoint, the crossings, DBG's own share ------------------
dg_row4:
    mov di, dg_txt + 4 * DG_COLS
    mov si, dg_s_crc
    call dg_str
    mov ax, [dg_st + RRST_CKCRC - DG_ST0]
    call dg_hex4
    inc di
    mov si, dg_s_at
    call dg_str
    mov ax, [dg_st + RRST_CKTICK - DG_ST0]
    xor dx, dx
    mov cx, ('0' << 8) | 5
    call dg_dec
    inc di
    mov al, 'N'
    stosb
    mov ax, [dg_st + RRST_CKN - DG_ST0]
    xor dx, dx
    mov cx, ('0' << 8) | 3
    call dg_dec
    mov di, dg_txt + 4 * DG_COLS + 24
    mov si, dg_s_xing
    call dg_str
    mov al, [dg_blk + RRDB_CROSS]
    xor ah, ah
    xor dx, dx
    mov cx, (' ' << 8) | 2
    call dg_dec
    mov di, dg_txt + 4 * DG_COLS + 32
    mov si, dg_s_dbg
    call dg_str
    mov ax, [dg_wall]               ; DBG's counts x 100 / the wall's
    mov dx, [dg_wall + 2]
    mov bx, 100
    call dg_div
    xchg ax, bx
    or dx, dx
    jnz .z
    or bx, bx
    jz .z
    mov ax, [dg_ifo + RRI_TDBG]
    mov dx, [dg_ifo + RRI_TDBG + 2]
    call dg_div
    cmp ax, 99
    jbe .p
.z:
    mov ax, 99
.p:
    xor dx, dx
    mov cx, (' ' << 8) | 2
    call dg_dec
    mov al, '%'
    stosb
    ret

; --- row 5: the black box ----------------------------------------------------
%define RG(x) (dg_st + RRST_REC - DG_ST0 + (x))
dg_row5:
    mov di, dg_txt + 5 * DG_COLS
    mov si, dg_s_rec
    call dg_str
    mov ax, [RG(RRSR_N)]
    xor dx, dx
    mov cx, ('0' << 8) | 4
    call dg_dec
    mov si, dg_s_max
    call dg_str
    mov ax, [RG(RRSR_TICKS)]
    xor dx, dx
    mov cx, ('0' << 8) | 5
    call dg_dec
    inc di
    mov si, dg_s_t0
    call dg_str
    mov ax, [RG(RRSR_T0)]
    xor dx, dx
    mov cx, ('0' << 8) | 5
    call dg_dec
    inc di
    mov si, dg_s_ck
    call dg_str
    mov ax, [RG(RRSR_NCK)]
    xor dx, dx
    mov cx, ('0' << 8) | 2
    call dg_dec
    inc di
    mov ax, '--'
    test byte [RG(RRSR_FLAGS)], RRSRF_FULL
    jz .f
    mov al, 'F'
.f:
    test byte [RG(RRSR_FLAGS)], RRSRF_MID
    jz .m
    mov ah, 'M'
.m:
    stosw
    ret

; --- row 6: the slots, each occupant's image + bss in KB ---------------------
dg_row6:
    mov di, dg_txt + 6 * DG_COLS
    xor bx, bx
.l:
    push bx
    cmp bl, RRS_X1                  ; (X1 is DBG itself, and ten slots do
    je .sk                          ; not fit the row's 40 cells: M4, STN's,
    cmp bl, RRS_M4                  ; M5, TLK's, and M6, the station core's,
    je .sk                          ; are left out too, 19.13)
    cmp bl, RRS_M5
    je .sk
    cmp bl, RRS_M6
    je .sk
    shl bx, 1
    mov ax, [dg_slotn + bx]
    stosb
    cmp ah, '.'
    je .n1
    mov al, ah
    stosb
.n1:
    mov al, ':'
    stosb
    mov ax, [dg_blk + RRDB_SLOTSEG + bx]
    or ax, ax
    jnz .occ
    mov al, '-'
    stosb
    jmp short .nx
.occ:
    push es
    mov es, ax
    mov ax, [es:RRH_IMAGE]
    add ax, [es:RRH_BSS]
    pop es
    add ax, 512
    mov al, ah
    shr al, 1
    shr al, 1
    xor ah, ah
    xor dx, dx
    xor cx, cx                      ; (no width: the digits)
    call dg_dec
.nx:
    inc di
.sk:
    pop bx
    inc bx
    cmp bx, RR_NSLOT
    jb .l
    ret

; =============================================================================
; dg_draw - the band onto the card: the cells whose character changed, or all
; of them (a new geometry, a new mode, or a mode with no HUD, where SHL draws
; round the view)
; =============================================================================
dg_draw:
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je .x
    cmp byte [dg_glf], 0
    je .x
    mov al, [G(RRG_GEN)]
    cmp al, [dg_gen]
    je .g
    mov [dg_gen], al
    call dg_mklines
    mov byte [dg_full], 1
.g:
    mov al, [dg_blk + RRDB_MODE]
    cmp al, [dg_mode]
    mov [dg_mode], al
    jne .full
    cmp al, RRMO_FLIGHT
    je .go
    cmp al, RRMO_SYSTEM             ; (a system's flying modes have the HUD
    je .go                          ; too, which draws nothing while we are
    cmp al, RRMO_JUMP               ; home)
    je .go
    cmp al, RRMO_LANE
    je .go
    cmp al, RRMO_DEMO
    je .go
.full:
    mov byte [dg_full], 1
.go:
    mov es, [G(RRG_VSEG)]
    xor bx, bx                      ; BX = the cell
    mov byte [dg_r], 0
.row:
    mov byte [dg_c], 0
.col:
    mov al, [dg_txt + bx]
    cmp byte [dg_full], 0
    jne .d
    cmp al, [dg_shown + bx]
    je .n
.d:
    mov [dg_shown + bx], al
    push bx
    call dg_cell1
    pop bx
    mov ax, [G(RRG_VSEG1)]          ; a mode that flips (VP's 0Dh): the other
    or ax, ax                       ; page too, so the band is on the glass
    jz .n                           ; whichever page is shown (a SEGMENT VP
    push es                         ; asked the spine for, never VSEG + a
    mov es, ax                      ; step: REGULUS-SPEC 3 rule 4)
    mov al, [dg_txt + bx]
    push bx
    call dg_cell1
    pop bx
    pop es
.n:
    inc bx
    inc byte [dg_c]
    cmp byte [dg_c], DG_COLS
    jb .col
    inc byte [dg_r]
    cmp byte [dg_r], DG_ROWS
    jb .row
    mov byte [dg_full], 0
.x:
    ret

    RR_GLYPH8 dg_gly                ; (rr_glyph8: one glyph out of TABLES)
; dg_cell1 - AL = a character at (dg_r, dg_c), opaque, ES = the card
dg_cell1:
    sub al, RR_GLYPH_FIRST
    cmp al, RR_GLYPH_LAST - RR_GLYPH_FIRST
    jbe .k
    mov al, '?' - RR_GLYPH_FIRST
.k:
    xor ah, ah
    mov cl, 3
    shl ax, cl
    call rr_glyph8                  ; SI = the glyph's eight rows (13.4)
    mov bl, [dg_r]
    xor bh, bh
    mov cl, 4
    shl bx, cl                      ; row x 8 lines x 2 bytes
    add bx, dg_lines
    mov dl, [dg_c]
    xor dh, dh
    mov cx, 8
    cmp byte [G(RRG_FMT)], RRF_2BPP
    je .c2
.c1:
    mov di, [bx]
    add di, dx
    lodsb
    stosb
    inc bx
    inc bx
    loop .c1
    ret
.c2:
    shl dx, 1
.r2:
    lodsb
    xor ah, ah
    shl ax, 1
    mov bp, ax
    mov ax, [ds:bp + dg_x2]
    mov di, [bx]
    add di, dx
    stosw
    inc bx
    inc bx
    loop .r2
    ret

; dg_mklines - the card offset of each of the band's lines, its left edge
; included: the bottom DG_LINES of the screen, centred across it
dg_mklines:
    mov ax, [G(RRG_SW)]
    sub ax, DG_BANDW
    jnc .w
    xor ax, ax
.w:
    mov cl, 4                       ; pixels left of the band (/ 2), in
    shr ax, cl                      ; 1bpp bytes (/ 8)
    cmp byte [G(RRG_FMT)], RRF_2BPP
    jne .b
    shl ax, 1
.b:
    mov [dg_xb], ax
    mov al, [G(RRG_BANKS)]
    shr al, 1                       ; 1, 2, 4 banks -> a shift of 0, 1, 2
    mov [dg_bsh], al
    mov si, [G(RRG_SH)]
    sub si, DG_LINES                ; SI = the band's first screen line
    mov di, dg_lines
    mov byte [dg_i], DG_LINES
.l:
    mov ax, si
    mov cl, [dg_bsh]
    shr ax, cl
    mul word [G(RRG_SSTRIDE)]       ; the line inside its bank...
    mov bx, si
    mov cl, [G(RRG_BANKS)]
    dec cl
    xor ch, ch
    and bx, cx                      ; ...and the bank
    jz .n
.bk:
    add ax, 2000h
    dec bx
    jnz .bk
.n:
    add ax, [dg_xb]
    mov [di], ax
    inc di
    inc di
    inc si
    dec byte [dg_i]
    jnz .l
    ret

; =============================================================================
; the text's helpers: ES:DI the text, DS = ours
; =============================================================================
; dg_div - DX:AX / BX -> DX:AX, BX = the remainder (BX not 0)
dg_div:
    push cx
    mov cx, ax
    mov ax, dx
    xor dx, dx
    div bx
    xchg ax, cx
    div bx
    mov bx, dx
    mov dx, cx
    pop cx
    ret

; dg_dec - DX:AX unsigned, CL = the width (0: the digits), CH = the pad;
; '*' all the width when it does not fit
dg_dec:
    push si
    mov si, dg_num + 10
.d:
    mov bx, 10
    call dg_div
    add bl, '0'
    dec si
    mov [si], bl
    mov bx, dx
    or bx, ax
    jnz .d
    mov ax, dg_num + 10
    sub ax, si                      ; AL = the digits
    or cl, cl
    jnz .wd
    mov cl, al
.wd:
    cmp al, cl
    ja .wide
    mov ah, cl
    sub ah, al                      ; AH = the pads
    mov cl, al
    mov al, ch
.p:
    or ah, ah
    jz .c
    stosb
    dec ah
    jmp short .p
.c:
    xor ch, ch
    rep movsb
    pop si
    ret
.wide:
    mov al, '*'
    xor ch, ch
    rep stosb
    pop si
    ret

; dg_u16 - AX, as many digits as it takes
dg_u16:
    xor dx, dx
    xor cx, cx
    jmp short dg_dec

; dg_t10 - AX tenths: the whole part CL wide (spaces), a point, the tenth
dg_t10:
    xor dx, dx
    mov bx, 10
    div bx
    push dx
    xor dx, dx
    mov ch, ' '
    call dg_dec
    mov al, '.'
    stosb
    pop ax
    add al, '0'
    stosb
    ret

; dg_hex4 - AX; dg_hex2 - AL
dg_hex4:
    mov dx, ax
    mov ch, 4
    jmp short dg_hexn
dg_hex2:
    mov dh, al
    mov ch, 2
dg_hexn:
    mov cl, 4
    rol dx, cl
    mov al, dl
    and al, 0Fh
    add al, '0'
    cmp al, '9'
    jbe .s
    add al, 7
.s:
    stosb
    dec ch
    jnz dg_hexn
    ret

; dg_str - the NUL-ended string at DS:SI
dg_str:
    lodsb
    or al, al
    jz .x
    stosb
    jmp short dg_str
.x:
    ret

; --- the words ---------------------------------------------------------------
dg_s_herc:  db 'HERC', 0
dg_s_cga:   db 'CGA', 0
dg_s_vga:   db 'VGA', 0
dg_s_ega:   db 'EGA', 0
dg_s_mode:  db 'MODE', 0
dg_s_spk:   db 'SPK', 0
dg_s_fm:    db 'FM', 0
dg_s_free:  db 'FREE ', 0
dg_s_err:   db 'ERR ', 0
dg_s_fps:   db 'FPS ', 0
dg_s_tpf:   db 'TPF ', 0
dg_s_sim:   db 'SIM'
dg_s_snd:   db 'SND'
dg_s_spn:   db 'SPN'
dg_s_crc:   db 'CRC ', 0
dg_s_at:    db 'AT ', 0
dg_s_xing:  db 'XING ', 0
dg_s_dbg:   db 'DBG ', 0
dg_s_rec:   db 'REC ', 0
dg_s_max:   db '/1024 TK ', 0
dg_s_t0:    db 'T0 ', 0
dg_s_ck:    db 'CK ', 0
dg_modes:   dw dg_m0, dg_m1, dg_m2, dg_m3, dg_m4, dg_m6, dg_m7, dg_m8, dg_m9, dg_m10, dg_m11
            dw dg_m12, dg_m13, dg_m5
%if ($ - dg_modes) != (RR_NMODE + 1) * 2
 %error "DBG: a name for every RRMO_* and one for anything else"
%endif
dg_m0:      db 'TITLE', 0
dg_m1:      db 'SETUP', 0
dg_m2:      db 'FLIGHT', 0
dg_m3:      db 'RESULT', 0
dg_m4:      db 'DEMO', 0
dg_m5:      db 'MODE?', 0
dg_m6:      db 'SYSTEM', 0
dg_m7:      db 'JUMP', 0
dg_m8:      db 'MAP', 0
dg_m9:      db 'DOCK', 0
dg_m10:     db 'PANEL', 0
dg_m11:     db 'LANE', 0
dg_m12:     db 'HOLD', 0
dg_m13:     db 'STATION', 0
dg_slotn:   db 'V.W1W2M1S.X1M2M3M4M5M6??' ; by RRS_*: two characters ('.' = one)
dg_vch:     db 'PHKU', 'TF??', 'D???', 'TF??', 'S???', 'T???', 'TF??', 'TF??', 'TF??', 'TF??', '????', '????'
                                    ; by slot, verbs 4..7: V's PRESENT, HUD,
                                    ; PICK, SETUP; W1's and M1's TICK and
                                    ; FRAME; W2's DRAW; S's SERVICE; the taps
                                    ; (M6, the station core: its verb 4 is
                                    ; the far entry, not a tap - 19.13.3)
%if (dg_vch - dg_slotn) != 2 * (RR_NSLOT + 1) || ($ - dg_vch) != 4 * (RR_NSLOT + 1)
 %error "dg_slotn, dg_vch: a name and four verbs a slot, and the '?' row"
%endif

; --- bss ---------------------------------------------------------------------
%assign DGB 0
%macro DGV 2
%1 equ rr_image_end + DGB
 %assign DGB DGB + (%2)
%endmacro
DGV dg_tot, DG_T_SIZE               ; FIRST, at the image's end: the host's
DGV dg_acc, DG_NCAT * 4             ; (dg_reset clears these five together)
DGV dg_nf, 2                        ; frames in the window
DGV dg_nt, 2                        ; ticks in the window
DGV dg_nst, 1                       ; stages seen (C_ST0 + the last)
DGV dg_sid, DG_NST                  ; each stage's slot << 4 | verb
DGV dg_pad, 2
DGV dg_tapv, 2
DGV dg_tk, 2
DGV dg_t0, 2                        ; the window's first tick
DGV dg_live, 1
DGV dg_full, 1
DGV dg_gen, 1
DGV dg_mode, 1
DGV dg_glf, 1
DGV dg_r, 1
DGV dg_c, 1
DGV dg_i, 1
DGV dg_bsh, 1
DGV dg_inf, 2
DGV dg_fz, 2                        ; fuzzed ticks to come
DGV dg_lcg, 2
DGV dg_xb, 2
DGV dg_cell, 2
DGV dg_nm, 4
DGV dg_wall, 4
DGV dg_num, 10
DGV dg_blk, RRDB_SIZE               ; the snapshot
DGV dg_ifo, RRI_SIZE
DGV dg_st, DG_STW
DGV dg_lines, DG_LINES * 2
DGV dg_txt, DG_CELLS
DGV dg_shown, DG_CELLS
DGV dg_x2, 512
DGV dg_gly, 8                   ; ONE glyph, out of TABLES (rr_glyph8)
    RR_MODULE_END DGB
