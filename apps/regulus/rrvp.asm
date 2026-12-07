; =============================================================================
; os8088 - apps/regulus/rrvp.asm - REGULUS RUN, module VP (slot V, VGA and EGA)
;
; Mode 0Dh in sixteen colours, two display pages (docs/REGULUS-SPEC.md 8.3).
; The door loads VP into slot V in VID's place on a VGA or an EGA that offers
; FSXM_VGA0D; VID keeps Hercules and CGA. The verbs are slot V's:
;
;   PICK     mode 0Dh, the one candidate
;   SETUP    the geometry record (RRGF_FLIP, RRG_VSEG1), the palette - a VGA's
;            DAC holds Regulus-16, an EGA's palette registers each role's
;            nearest of its sixteen - and the cockpit on BOTH pages: the art
;            (four plane streams) and the labels on page 0, then page 0
;            copied to page 1 with write mode 1
;   PRESENT  no copy: when R3D drew into the hidden page (COMPOSE's RRD_DREW)
;            the spine's RRSV_PAGE shows it, and the other page is hidden
;   HUD      rrvidhud.inc's instruments, on the HIDDEN page with that page's
;            caches: each page keeps its own (the parked set trades places
;            with the live one when the hidden page changes, vp_hswap)
;
; The card-writing routines rrvidhud.inc leaves out under VID_P16 are here:
; the art, the scanner's save and its dot, the bars (a colour a row through
; set/reset and the bit mask), the text (a plane at a time through the map
; mask). Every one works in write mode 0 - an EGA has nothing else - and puts
; the graphics controller back at REST (REGULUS-SPEC 8.3) before it returns.
;
; A module calls no OSAPI_*: os88api.inc is here for the FSI_*, FSXM_* and
; VID_* constants, and tools/rrbudget.py fails the build on a kernel call.
; =============================================================================
    cpu 8086
%define VID_P16
%include "os88api.inc"
%include "rrabi.inc"
%include "rrsimeq.inc"              ; rrsim's EV_* (the faces' events, 13.5)
VID_ADP     equ 2                   ; REGULUS.ART's adapter (13.5)
VID_ARTF    equ 2                   ; the art buffer's format (13.2.1)
%define VID_HUDPLAIN vp_hud         ; the HUD verb, and with the portraits
%define VID_HUDANIM vp_ahud
%macro VFETCH 0                     ; AL = the art buffer's next byte (MODELS)
    push ds
    mov ds, [vid_mseg]
    lodsb
    pop ds
%endmacro

    RR_MODULE RRM_VP, RRS_V
        RR_VERB vid_init            ; 0 INIT
        RR_VERB vid_fexit           ; 1 EXIT (rrvidhud.inc: page 0 back)
        RR_VERB vid_info            ; 2 INFO
        RR_VERB vid_ok              ; 3 SELFTEST
        RR_VERB vid_fpresent        ; 4 RRV_V_PRESENT (rrvidhud.inc)
        RR_VERB vp_hud              ; 5 RRV_V_HUD
        RR_VERB vp_pick             ; 6 RRV_V_PICK
        RR_VERB vp_setup            ; 7 RRV_V_SETUP
        RR_VERB vid_opts            ; 8 RRV_V_OPTS (rrvidhud.inc, 5.4)
        RR_VERB vid_none            ; 9 RRV_V_PANEL (reserved)
        RR_VERB vid_held            ; 10 RRV_V_HELD (rrvidhud.inc)
    RR_VERBS_END

%define G(x) (rr_ctx + RRC_GEOM + (x))
VP_VER      equ 0x0100
SEQ_PORT    equ 3C4h
GC_PORT     equ 3CEh
VP_STRIDE   equ 40                  ; mode 0Dh: bytes a row of a plane
VP_ROWS     equ 200
VP_PAGEB    equ VP_STRIDE * VP_ROWS ; a page: 8,000 bytes a plane
VP_PSTEP    equ VP_PAGEB / 16       ; ...as paragraphs

vid_init:
    mov byte [G(RRG_MODE)], RRG_NOMODE
    mov word [vid_ph], 0
    mov byte [vid_glf], 1           ; (the glyphs: TABLES', the door's - 13.4)
    mov byte [vid_aok], 0           ; no portraits until a mode set draws them
    call vid_artld                  ; is the ART in TABLES (13.5)
    call vid_optap                  ; (the plain HUD verb)
vid_ok:
    xor ax, ax                      ; (CF = 0)
    retf

vid_info:
    mov ax, VP_VER
    clc
    retf

; RRV_V_PICK - AX = the caps mask, DX = the VID_* kind, CX = the attempt:
; mode 0Dh, once
vp_pick:
    or cx, cx
    jnz .none
    test ax, 1 << FSXM_VGA0D
    jz .none
    mov [vp_kind], dl
    mov al, FSXM_VGA0D
    xor ah, ah                      ; (CF = 0)
    retf
.none:
    stc
    retf

; RRV_V_SETUP - mode 0Dh is set and the card clear; DX:SI -> the FSI_* block
vp_setup:
    push cx                         ; (CX: the spine's RRMF_VSET)
    mov byte [vid_aok], 0           ; (vid_pinit: the panel's portraits)
    call vid_optap
    push ds
    pop es
    mov di, vid_fsi
    mov cx, FSI_SIZE / 2
    push ds
    mov ds, dx
    rep movsw
    pop ds
    cmp byte [vid_fsi + FSI_MODE], FSXM_VGA0D
    jne .bad
    cmp word [vid_fsi + FSI_STRIDE], VP_STRIDE  ; (the art's rows)
    jne .bad
    mov si, vp_geo                  ; the record...
    mov di, rr_ctx + RRC_GEOM
    mov cx, RRG_SIZE / 2
    rep movsw
    mov ax, [vid_fsi + FSI_SEG]     ; ...and what only the kernel knows
    mov [G(RRG_VSEG)], ax
    mov [vid_seg0], ax
    mov word [vid_pg1], 1           ; page 1 on an EGA, flipped with the wait
    mov cx, VP_PSTEP                ; (vid_pnow 0); on a VGA, eight pages,
    cmp byte [vid_fsi + FSI_PAGES], 5 ; page 4 - start address 7D00h, whose low
    jb .p1                          ; byte is page 0's, so a flip that does not
    cmp byte [vp_kind], VID_VGA     ; wait cannot be latched half written -
    jne .p1                         ; flipped with RRP_NOW and RRSV_LATCH
    mov word [vid_pg1], 4 | (RRP_NOW << 8)  ; (SPEC.md 53.10.1, REGULUS-SPEC 8.3)
    mov cx, VP_PSTEP * 4
.p1:
    mov [vp_p1off], cx
    xchg ax, bx                     ; page 1: a SEGMENT the spine works out -
    RR_SVC RRSV_SEGAT               ; never VSEG + a step, which under kern_mega's
    jc .bad                         ; protected mode names another descriptor
    mov [vid_seg1], ax              ; (REGULUS-SPEC 3 rule 4)
    mov [G(RRG_VSEG1)], ax
    mov al, [vid_fsi + FSI_PAGES]
    mov [G(RRG_PAGES)], al
    xor ah, ah                      ; vp_latch's byte: past the last page
    mov dx, VP_PAGEB                ; the card has (8 x 8,000 on a VGA, 2 x
    mul dx                          ; on an EGA: under its 64KB or 16KB a
    mov [vp_scr], ax                ; plane)
%ifdef RR_EGATEST                   ; (a measurement's build: a VGA run as an
    mov byte [vp_kind], VID_EGA     ; EGA - bit mask writes, the palette
%endif                              ; registers - REGULUS-SPEC 8.3, D6)
    cmp byte [vp_kind], VID_VGA
    jne .e
    or byte [G(RRG_FLAGS)], RRGF_VGA
.e:
    call vp_gcrest
    call vp_palette
    pop cx                          ; a mode whose screen is the shell's (CX
    jcxz .np                        ; 0, the door's TITLE): no cockpit (8.1)
    call vp_panel
.np:
    call vid_pgstart                ; page 0 on the glass (the mode set's),
    clc                             ; page 1 hidden: R3D's first frame - or
    retf                            ; ONE PAGE (REGULUS-SPEC 8.3)
.bad:
    pop cx
    stc
    retf

; the geometry record (REGULUS-SPEC 8.1): db mode, fmt, flags, gen / dw vseg
; (the kernel's), sw, sh, sstride, vx, vy, vw, vh, vstride (the card's), fx,
; fy, vxb / db banks, pages (the kernel's) / dw vseg1 (the spine's, at SETUP)
vp_geo:
    db FSXM_VGA0D, RRF_PLANAR16, RRGF_FLIP, 0
    dw 0, 320, VP_ROWS, VP_STRIDE
    dw 32, 8, 256, 128, VP_STRIDE, 256, 213, 4
    db 1, 0
    dw 0
%if ($ - vp_geo) != RRG_SIZE
 %error "vp_geo is one RRG_SIZE record"
%endif

; vp_palette - a VGA: the attribute controller's sixteen to 0..15 and the
; DAC's first sixteen to Regulus-16; an EGA: the sixteen to each role's
; nearest (tools/rrtables.py EGA_PALREG). SPEC.md 53.7: the bracket may.
vp_palette:
    mov dx, 3DAh                    ; the attribute flip-flop to its index
    in al, dx
    mov dx, 3C0h
    xor bx, bx
.a:
    mov al, bl
    out dx, al
    cmp byte [vp_kind], VID_VGA
    je .v
    mov al, [rr_pal_ega + bx]
.v:
    out dx, al
    inc bx
    cmp bx, 16
    jb .a
    mov al, 20h                     ; the screen on again
    out dx, al
    cmp byte [vp_kind], VID_VGA
    jne .x
    mov dx, 3C8h
    xor al, al
    out dx, al
    inc dx
    mov si, rr_pal_dac
    mov cx, 16 * 3
.d:
    lodsb
    out dx, al
    loop .d
.x:
    ret

; vp_gcrest - the graphics controller and the map mask at REST: write mode 0,
; read mode 0 on plane 0, set/reset off, every bit, every plane. Clobbers AX, DX.
vp_gcrest:
    mov dx, GC_PORT
    mov ax, 0005h
    out dx, ax
    mov ax, 0001h
    out dx, ax
    mov ax, 0FF08h
    out dx, ax
    mov ax, 0004h
    out dx, ax
    mov dx, SEQ_PORT
    mov ax, 0F02h
    out dx, ax
    ret

; vp_plane - BL = a plane: the map mask and the read map on it. Clobbers AX,
; CX, DX.
vp_plane:
    mov dx, SEQ_PORT
    mov cl, bl
    mov ah, 1
    shl ah, cl
    mov al, 2
    out dx, ax
    mov dx, GC_PORT
    mov ah, bl
    mov al, 4
    out dx, ax
    ret

; vp_panel - the cockpit on both pages, every cache true of both
vp_panel:
    mov word [vid_ph], rp_p16
    mov byte [vid_pps], 3
    mov byte [vid_bpp], 1           ; (a bit a pixel, for rrvidhud's masks)
    mov ax, [rp_p16 + RPH_SBW]
    mov [vid_sbw], ax
    mul word [rp_p16 + RPH_SBH]
    mov [vp_sbp], ax                ; a plane of the scanner's save
    mov ax, [vid_seg0]
    mov [vid_dseg], ax
    call vp_art                     ; page 0: the art...
    call vid_labels                 ; ...the labels
    call vid_pinit                  ; ...the portraits (13.5)
    call vp_copy                    ; ...and all of it to page 1
    call vid_scansave
    call vid_hreset
    jmp vid_pgcache                 ; ...every cache true of both pages

; vp_art - the four plane streams onto page 0 (tools/rrpanel.py: LIT, FILL,
; SKIP, UP, ROW; no op crosses a row's end), each through its own map mask
; and read map, so UP and ROW read the plane they write
vp_art:
    call vid_abok                   ; THE ART BUFFER (13.2.1): none, no art
    je .go
    ret
.go:
    mov es, [vid_seg0]
    xor bx, bx
.pl:
    push bx
    call vp_plane
    call vp_art1
    pop bx
    inc bx
    cmp bx, 4
    jb .pl
    jmp vp_gcrest

vp_art1:
    xor di, di                      ; DI = the row's first byte
    mov [vid_y], di
    mov [vid_rrep], di              ; (no ROWS under way)
.row:
    mov word [vid_x], 0
    cmp byte [vid_rrep], 0          ; ROWS: this row too is the row r up
    je .op
    dec byte [vid_rrep]
    mov word [vid_cnt], VP_STRIDE
    push di
    mov al, [vid_rrep + 1]
    jmp short .upr
.op:
    VFETCH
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
    push ds                         ; LIT: out of the buffer
    mov ds, [vid_mseg]
    rep movsb
    pop ds
    jmp short .nx
.fill:
    VFETCH                           ; FILL
    rep stosb
    jmp short .nx
.su:
    test al, 40h
    jz .nx                          ; SKIP
    cmp al, 0FFh
    jne .up
    mov word [vid_cnt], VP_STRIDE   ; ROW: the whole row (x is 0)
    VFETCH
    test al, 80h
    jz .upr
    and al, 7Fh                     ; ROWS: r, then the rows it covers
    mov ah, al
    VFETCH
    dec ax
    mov [vid_rrep], ax              ; (the rows after this one; r)
    mov al, ah
    jmp short .upr
.up:
    VFETCH                           ; UP: AL = rows up
.upr:
    push si
    xor ah, ah
    mov dx, VP_STRIDE
    mul dx
    mov si, di
    sub si, ax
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
    cmp ax, VP_STRIDE
    jb .op
    add di, VP_STRIDE
    RR_SNDPOLL                      ; (a row: the sound keeps time, 14.2)
    inc word [vid_y]
    cmp word [vid_y], VP_ROWS
    jb .row
    ret

; vp_copy - page 0 to page 1 (an EGA's 1, a VGA's 4: vp_p1off), all four
; planes a byte at a time: write mode 1 stores the latches the read just loaded
vp_copy:
    mov dx, GC_PORT
    mov ax, 0105h
    out dx, ax
    mov di, [vp_p1off]
    mov cl, 4
    shl di, cl                      ; (paragraphs to bytes: inside one plane)
    push ds
    mov ax, [vid_seg0]
    mov ds, ax
    mov es, ax
    xor si, si
    mov cx, VP_PAGEB
    rep movsb
    pop ds
    jmp vp_gcrest

; vid_lineoff - AX = a screen row -> AX = its first byte. Clobbers DX.
vid_lineoff:
    mov dx, VP_STRIDE
    mul dx
    ret

; vid_scansave - the scanner's box, page 0 -> vid_scan, plane by plane
vid_scansave:
    mov si, [vid_ph]
    mov ax, [si + RPH_SBY]
    mov dx, [si + RPH_SBX]
    mov cl, [vid_pps]
    shl dx, cl
    push si
    call vid_cardxy
    pop si
    mov [vp_sbo], di
    push ds
    pop es
    mov di, vid_scan
    xor bx, bx
.pl:
    push bx
    call vp_plane
    pop bx
    mov si, [vid_ph]
    mov bp, [si + RPH_SBH]
    mov dx, [si + RPH_SBW]
    mov si, [vp_sbo]
    mov ax, [vid_seg0]
    push ds
    mov ds, ax
.row:
    push si
    mov cx, dx
    rep movsb                       ; card (DS) -> ours (ES)
    pop si
    add si, VP_STRIDE
    dec bp
    jnz .row
    pop ds
    inc bx
    cmp bx, 4
    jb .pl
    jmp vp_gcrest

; -----------------------------------------------------------------------------
; RRV_V_HUD - rrvidhud.inc's pass, on the hidden page with its own caches
; -----------------------------------------------------------------------------
vp_hud:
    cmp word [vid_ph], 0
    je .out
    cmp byte [vid_pnow], 0          ; a flip that did not wait: the hidden
    je .w                           ; page may still be on the glass in a
    RR_SVC RRSV_LATCH               ; frame R3D did not draw (it waited in
.w:                                 ; every other: then this returns at once)
    jmp vid_fhud
.out:
    clc
    retf

; vp_ahud - RRV_V_HUD with the PORTRAITS on (13.5; vid_optap puts it in the
; verb table): the latch as vp_hud's, the faces, the HUD pass
vp_ahud:
    cmp byte [vid_pnow], 0
    je .w
    RR_SVC RRSV_LATCH
.w:
    call vid_acheck
    jmp vid_fhud

; vid_atgt - the page vid_anim draws (the hidden one) and its index; AL = 1:
; the other page is live too
vid_atgt:
    mov ax, [vid_hseg]
    mov [vid_aseg], ax
    mov al, [vid_hid]
    mov [vid_apg], al
    mov al, [vid_one]
    xor al, 1
    ret

; vid_pblit - a portrait's rectangle (13.5): SI -> its data in TABLES (plane
; by plane), AX = its first screen row, DX = its first card byte, CL = bytes
; a row (2 at least), CH = rows, onto [vid_aseg] - a plane at a time through
; the map mask. A portrait is 24 pixels at x = 4 and 292, half a byte in, so
; its first and last bytes are shared with the art: there only the portrait's
; pixels are written (the plane's byte read back - the read map is the
; plane's - and merged under the mask), or the well's other half and the
; view's outline beside it went black with the face (the owner's "something
; bleeding into the viewscreen's white outline bar")
vid_pblit:
    mov [vp_pbc], cx
    push dx
    call vid_lineoff
    pop dx
    add ax, dx
    mov [vp_pbd], ax
    mov bx, [vid_ph]            ; THE EDGE MASKS, from the portraits' phase
    mov cl, [bx + RPH_PX0]      ; (both the same: rrpanel asserts it)
    and cl, 7
    mov al, 0FFh
    shr al, cl                  ; the first byte's: its pixels from x on
    mov ah, al
    not ah                      ; the last byte's: up to x again (24 = 3 x 8)
    or cl, cl
    jnz .mk
    mov ah, 0FFh                ; (on a byte: both whole)
.mk:
    push bp
    push ax                     ; [SS:BP] = the masks
    mov bp, sp
    mov es, [vid_aseg]
    xor bx, bx
.pl:
    push bx
    call vp_plane
    mov di, [vp_pbd]            ; (a row's bytes, its step and the rows in
    mov dx, [vp_pbc]            ; registers: DL the bytes, DH the rows)
    mov bl, dl
    xor bh, bh
    neg bx
    add bx, VP_STRIDE
    mov ax, [rr_ctx + RRC_TABLES]
    push ds
    mov ds, ax
.r:
    lodsb                       ; the first byte, merged
    mov ah, [es:di]
    xor al, ah
    and al, [bp]
    xor al, ah
    stosb
    mov cl, dl
    xor ch, ch
    dec cx
    dec cx
    rep movsb                   ; the whole bytes
    lodsb                       ; the last, merged
    mov ah, [es:di]
    xor al, ah
    and al, [bp + 1]
    xor al, ah
    stosb
    add di, bx
    dec dh
    jnz .r
    pop ds
    pop bx
    inc bx
    cmp bx, 4
    jb .pl
    pop ax
    pop bp
    jmp vp_gcrest

; vid_fpsio - the FPS cells' bytes, four planes (rrpanel's RP_FPS*):
; [vid_fpsw] 1 saved to vid_fpss, 0 put back, on the page the HUD writes
vid_fpsio:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov es, [vid_dseg]
    mov si, vid_fpss
    xor bx, bx
.pl:
    push bx
    call vp_plane                   ; (this plane written and read)
    pop bx
    mov di, RP_FPSY * VP_STRIDE + RP_FPSX / 8
    mov dx, RP_FPSR
.r:
    xor cx, cx
.b:
    push bx
    mov bx, cx
    cmp byte [vid_fpsw], 0
    je .p
    mov al, [es:di + bx]
    mov [si], al
    jmp short .n
.p:
    mov al, [si]
    mov [es:di + bx], al
.n:
    pop bx
    inc si
    inc cx
    cmp cx, RP_FPSB
    jb .b
    add di, VP_STRIDE
    dec dx
    jnz .r
    inc bx
    cmp bx, 4
    jb .pl
    call vp_gcrest
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; vid_stext - vid_text in the SMALL FONT (13.4): SI -> the new characters,
; BX -> the ones on the card (updated), DI = the first cell's top row, [vid_tn]
; cells, two a byte here (4 pixels each): a byte whose either cell changed is
; drawn, its six rows a plane at a time (vid_text's way). CF=1 = drew.
vid_stext:
    mov cx, [vid_tn]
    mov byte [vid_tch], 0
    mov byte [vp_lat], 0
    mov es, [vid_dseg]
.c:
    mov al, [si]                    ; a pair (the second a blank past the end)
    mov ah, ' '
    cmp cx, 1
    je .one
    mov ah, [si + 1]
.one:
    cmp al, [bx]
    jne .d
    cmp cx, 1
    je .same
    cmp ah, [bx + 1]
    je .same
.d:
    mov [bx], al
    cmp cx, 1
    je .s1
    mov [bx + 1], ah
.s1:
    mov byte [vid_tch], 1
    push cx
    push si
    push bx
    push di
    mov [vp_sdi], di
    xor dx, dx                      ; DL: the pair's INVERSE mask (13.4)
    test al, 80h
    jz .i1
    mov dl, 0F0h
.i1:
    test ah, 80h
    jz .i2
    or dl, 0Fh
.i2:
    mov [vp_sinv], dl
    push ax
    call vid_sglyph
    mov [vp_sga], si
    pop ax
    mov al, ah
    call vid_sglyph
    mov bx, si                      ; the byte's six rows: left cell high
    mov si, [vp_sga]                ; nibble, right cell low
    mov di, vp_srow
    mov cx, 3
.b:
    mov al, [si]
    mov ah, [bx]
    mov dl, al
    and dl, 0F0h
    mov dh, ah
    shr dh, 1
    shr dh, 1
    shr dh, 1
    shr dh, 1
    or dl, dh
    mov [di], dl
    mov dl, al
    shl dl, 1
    shl dl, 1
    shl dl, 1
    shl dl, 1
    and ah, 0Fh
    or dl, ah
    mov [di + 1], dl
    inc si
    inc bx
    inc di
    inc di
    loop .b
    call vp_latch                   ; (vid_text's way: all four planes at
    mov di, [vp_sdi]                ; once, a write a row)
    mov si, vp_srow
    mov cx, 6
    mov bl, [vp_sinv]
.r:
    lodsb
    xor al, bl
    mov ah, al
    mov al, 8
    out dx, ax
    mov [es:di], al
    add di, VP_STRIDE
    loop .r
    pop di
    pop bx
    pop si
    pop cx
.same:
    add si, 2
    add bx, 2
    inc di
    sub cx, 2
    jg .c
    call vp_unlatch
    cmp byte [vid_tch], 1           ; CF = something changed
    cmc
    ret

; vp_latch - a run of glyph cells in one colour combination, ALL FOUR PLANES
; A WRITE (N8, REGULUS-SPEC 17.9.4): set/reset on every plane with the ink
; (vid_combo's fg), the latches the paper (its bg) - loaded from an
; OFF-SCREEN byte past the last page (vp_scr: FSI_PAGES pages of VP_PAGEB,
; written in the paper with set/reset and read back), so a row is the bit
; mask's OUT and one write: ink where the glyph's bits are, paper elsewhere,
; exactly vid_combo's (glyph AND tx) XOR tb per plane. Once a run (vp_lat);
; vp_unlatch puts the controller at rest. -> DX = GC_PORT. Clobbers AX
vp_latch:
    mov dx, GC_PORT
    cmp byte [vp_lat], 0
    jne .x
    mov byte [vp_lat], 1
    push bx
    push ds
    mov ah, [vp_fgbg + 1]           ; the paper...
    xor al, al
    out dx, ax
    mov ax, 0F01h                   ; (every plane: set/reset)
    out dx, ax
    mov ax, 0FF08h
    out dx, ax
    mov bx, [vp_scr]
    mov ds, [vid_seg0]
    mov [bx], al                    ; ...into the off-screen byte, whole...
    mov al, [bx]                    ; ...and into the latches
    pop ds
    pop bx
    mov ah, [vp_fgbg]               ; the ink
    xor al, al
    out dx, ax
.x:
    ret

; vp_unlatch - after a run: the controller at rest, if vp_latch moved it
vp_unlatch:
    cmp byte [vp_lat], 0
    je .x
    mov byte [vp_lat], 0
    push dx
    call vp_gcrest
    pop dx
.x:
    ret

; -----------------------------------------------------------------------------
; the card-writing routines rrvidhud.inc expects (its VID_P16 holes)
; -----------------------------------------------------------------------------

; vid_hbar - SI -> the record, pixels [vid_a, vid_b) from the bar's start,
; BX -> the pattern (a role by row & 3). Every row of the bar.
vid_hbar:
    mov [vid_pp], bx
    mov ax, [si + RPI_X]
    mov dx, ax
    add ax, [vid_a]
    add dx, [vid_b]
    mov [vp_x0], ax
    mov [vp_x1], dx
    mov ax, [si + RPI_Y]
    mov [vid_r], ax
    mov al, [si + RPI_AUX]
    xor ah, ah
    mov [vid_h2], ax
    jmp short vp_bars

; vid_vbar - SI -> the record, rows [vid_a, vid_b) from the gauge's top,
; BX -> the pattern. A gauge here is RPI_AUX PIXELS wide (rrpanel.py
; vbar_bytes), a span a row like a bar's.
vid_vbar:
    mov [vid_pp], bx
    mov ax, [si + RPI_X]
    mov [vp_x0], ax
    mov dl, [si + RPI_AUX]
    xor dh, dh
    add ax, dx
    mov [vp_x1], ax
    mov ax, [si + RPI_Y]
    add ax, [vid_a]
    mov [vid_r], ax
    mov ax, [vid_b]
    sub ax, [vid_a]
    mov [vid_h2], ax
; vp_bars - rows [vid_r, + vid_h2) of pixels [vp_x0, vp_x1): each row the
; colour its pattern names, through set/reset and the bit mask (write mode 0)
vp_bars:
    mov cx, [vp_x0]                 ; the end bytes' masks, the bytes
    and cl, 7
    mov al, 0FFh
    shr al, cl
    mov [vid_lm], al
    mov cx, [vp_x1]
    dec cx
    and cl, 7
    mov al, 0FFh
    xor cl, 7
    shl al, cl
    mov [vid_rm], al
    mov ax, [vp_x0]
    mov cl, 3
    shr ax, cl
    mov [vp_b0], ax
    mov dx, [vp_x1]
    dec dx
    shr dx, cl
    sub dx, ax
    mov [vid_nb], dx                ; bytes after the first
    jnz .two
    mov al, [vid_lm]
    and al, [vid_rm]                ; one byte: both ends in it
    mov [vid_lm], al
.two:
    mov es, [vid_dseg]
    mov dx, GC_PORT
    mov ax, 0F01h                   ; set/reset on every plane
    out dx, ax
    mov ax, [vid_r]                 ; the first row's byte, then a stride a
    call vid_lineoff                ; row (no MUL a row: N8, REGULUS-SPEC
    add ax, [vp_b0]                 ; 17.9.4), the row and the rows left in
    mov di, ax                      ; registers
    mov dx, GC_PORT
    push bp
    mov bx, [vid_r]
    mov bp, [vid_h2]
.row:
    push bx
    and bx, 3
    add bx, [vid_pp]
    mov ah, [bx]                    ; this row's colour
    pop bx
    xor al, al
    out dx, ax
    mov ah, [vid_lm]
    mov al, 8
    out dx, ax                      ; the bit mask: the first byte
    push di
    mov al, [es:di]                 ; (the latches)
    mov [es:di], al
    mov cx, [vid_nb]
    jcxz .nx
    inc di
    dec cx
    jz .last
    mov ax, 0FF08h                  ; the middle: every bit
    out dx, ax
    rep stosb
.last:
    mov ah, [vid_rm]
    mov al, 8
    out dx, ax
    mov al, [es:di]
    mov [es:di], al
.nx:
    pop di
    add di, VP_STRIDE
    inc bx
    dec bp
    jnz .row
    mov [vid_r], bx                 ; (as the walk left them)
    mov [vid_h2], bp
    pop bp
    jmp vp_gcrest

; vid_combo - AL = a colour combination: its fg and bg roles (vp_fgbg, what
; vp_latch writes with). Keeps SI. Clobbers AX. The planes a SHIFTED label's
; cell needs are vp_tplanes', made there: a readout's call - every readout,
; every frame, changed or not - pays for none
vid_combo:
    push si
    mov si, [vid_ph]
    mov si, [si + RPH_CMB]
    xor ah, ah
    shl ax, 1
    add si, ax
    mov ax, [si]                    ; AL = fg, AH = bg
    mov [vp_fgbg], ax               ; (vp_latch's set/reset colours)
    pop si
    ret

; vp_tplanes - vp_fgbg as, per plane, the bits that differ (vp_tx) and the
; bg's (vp_tb), so a glyph row's plane byte is (glyph AND tx) XOR tb (a
; shifted label's cell, vid_text's .sp). Clobbers AX, BX, DX
vp_tplanes:
    mov dx, [vp_fgbg]
    xor bx, bx
.p:
    mov al, dl
    xor al, dh
    shr al, 1                       ; CF = (fg ^ bg) bit p
    sbb al, al
    mov [vp_tx + bx], al
    mov al, dh
    shr al, 1
    sbb al, al
    mov [vp_tb + bx], al
    shr dl, 1
    shr dh, 1
    inc bx
    cmp bx, 4
    jb .p
    ret

; vid_text - SI -> the new characters, BX -> the ones on the card (updated),
; DI = the first cell's top row, [vid_tn] cells: only the cells that changed,
; each a plane at a time down its eight rows. CF=1 = something changed.
vid_text:
    mov cx, [vid_tn]
    mov byte [vid_tch], 0
    mov byte [vp_lat], 0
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
    and al, 7Fh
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
    call rr_glyph8                  ; SI -> the glyph (TABLES': 13.4)
    cmp byte [vp_tsh], 0
    jne .sp
    call vp_latch                   ; ALL FOUR PLANES AT ONCE (N8): the
%assign vp_k 0                      ; set/reset's ink where the glyph's bits
%rep 8                              ; are, the latches' paper elsewhere - a
    lodsb                           ; write a row, not four, and no plane
    mov ah, al                      ; switched (REGULUS-SPEC 17.9.4); the
    mov al, 8                       ; eight rows unrolled, each its own
    out dx, ax                      ; displacement down the cell
    mov [es:di + vp_k], al
 %assign vp_k vp_k + VP_STRIDE
%endrep
    pop di
    pop bx
    pop si
    pop cx
    jmp short .same
.sp:
    call vp_tplanes
    xor bx, bx
.pl:
    push bx
    call vp_plane
    pop bx
    mov ah, [vp_tx + bx]
    mov dl, [vp_tb + bx]
    push si
    push di
    mov cx, 8
    jmp short .sh
.pn:
    pop di
    pop si
    inc bx
    cmp bx, 4
    jb .pl
    call vp_gcrest
    pop di
    pop bx
    pop si
    pop cx
.same:
    inc bx
    inc di
    dec cx
    jz .end
    jmp .c
.end:
    call vp_unlatch
    cmp byte [vid_tch], 1           ; CF = something changed
    cmc
    ret
; a LABEL's cell, [vp_tsh] pixels right of its byte (vid_labels, at the mode
; set): the plane's eight pixels across two bytes, the rest of each kept -
; vp_plane's read map is the plane written
.sh:
    mov cl, [vp_tsh]
    mov ch, 8
.sr:
    lodsb
    and al, ah
    xor al, dl
    push ax
    push bx
    mov ah, al
    xor al, al
    shr ax, cl                      ; AH = the first byte's pixels, AL the next's
    mov bx, 0FF00h
    shr bx, cl
    not bx                          ; ...and the bits of each that stay
    and bh, [es:di]
    and bl, [es:di + 1]
    or ax, bx
    mov [es:di], ah
    mov [es:di + 1], al
    pop bx
    pop ax
    add di, VP_STRIDE
    dec ch
    jnz .sr
    jmp .pn

; vid_dbox - AX = a box's top row, CL = its rows, DX = its first card column:
; two columns of the saved background with the NEW dot laid over them, a
; plane at a time, one word write a row
vid_dbox:
    push cx
    mov bx, ax
    sub bx, [vid_ndy]
    shl bx, 1                       ; BX = 2 x the row in the new dot (or not)
    mov cl, 0                       ; how our columns meet the dot's (rrvidhud)
    mov si, dx
    sub si, [vid_ndc]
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
    mov [vp_dbs], ax                ; plane 0's saved background
    mov ax, cx
    mov cl, [vid_pps]
    shl dx, cl
    push bx
    call vid_cardxy
    pop bx
    mov [vp_dbd], di
    mov [vp_dbb], bx
    pop ax
    xor ah, ah
    mov [vp_dbr], ax                ; rows
    mov es, [vid_dseg]
    mov byte [vp_pl], 0
.pl:
    mov bl, [vp_pl]
    call vp_plane
    mov cl, [vp_pl]
    mov al, [vid_ndk]               ; the dot's colour on this plane: all or none
    shr al, cl
    shr al, 1
    sbb al, al
    mov [vp_dcb], al
    mov si, [vp_dbs]
    mov di, [vp_dbd]
    mov bx, [vp_dbb]
    mov bp, [vp_dbr]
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
    mov cl, [vp_dcb]
    mov ch, cl
    and cx, dx
    not dx
    and ax, dx
    or ax, cx
.put:
    mov [es:di], ax
    add si, [vid_sbw]
    add di, VP_STRIDE
    inc bx
    inc bx
    dec bp
    jnz .row
    mov ax, [vp_sbp]
    add [vp_dbs], ax
    inc byte [vp_pl]
    cmp byte [vp_pl], 4
    jb .pl
    jmp vp_gcrest

%include "rrvidhud.inc"
%include "rrpal.inc"

; --- bss ---------------------------------------------------------------------
%assign VB 0
%macro VVAR 2
%1 equ rr_image_end + VB
 %assign VB VB + (%2)
%endmacro
VVAR vid_fsi, FSI_SIZE          ; the kernel's FSI_* block
VVAR vp_kind, 1                 ; VID_VGA or VID_EGA (PICK)
VVAR vid_hid, 1                 ; the hidden page: 0, 1 (rrvidhud's two pages)
VVAR vid_hown, 1                ; the page the live HUD state is
VVAR vp_tsh, 1                  ; a label's pixels right of its byte, 0..7
VVAR vid_one, 1                 ; one page: no flip (vid_single)
VVAR vid_pg1, 1                 ; page 1's index: 1, or 4 on a VGA...
VVAR vid_pnow, 1                ; ...where the flip is RRP_NOW (this byte)
VVAR vp_p1off, 2                ; page 1 from page 0, paragraphs
%ifdef RR_FLIPTEST
VVAR vid_flips, 1
%endif
VVAR vp_pl, 1
VVAR vid_seg0, 2                 ; the two pages' segments
VVAR vid_seg1, 2
VVAR vid_hseg, 2                 ; the hidden one's
VVAR vid_dseg, 2                 ; the one a draw writes
VVAR vp_x0, 2
VVAR vp_x1, 2
VVAR vp_b0, 2
VVAR vp_sbo, 2                  ; the scanner's box on the card
VVAR vp_sbp, 2                  ; ...a plane of it, saved
VVAR vp_dbs, 2                  ; vid_dbox's
VVAR vp_dbd, 2
VVAR vp_dbb, 2
VVAR vp_dbr, 2
VVAR vp_dcb, 1
VVAR vp_tx, 4                   ; a combination's planes (vp_tplanes)
VVAR vp_tb, 4
VVAR vid_fdue, 1                ; a page owes the leader's replay (vid_follow)
VVAR vid_fdo, 1                 ; ...of this instrument (0FFh none)
VVAR vid_fgd, 1                 ; ...and the shared gauge (vid_kgauge): one word
VVAR vid_kicb, 2
VVAR vid_icb, 2                 ; the live page's caches
VVAR vid_ph, 2                  ; the panel's header (rrpanel.inc), 0 = none
VVAR vid_pps, 1                 ; pixels a byte as a shift
VVAR vid_bpp, 1                 ; bits a pixel (1: the masks' arithmetic)
VVAR vid_glf, 1                 ; the glyphs came
VVAR vid_sbw, 2                 ; the scanner's save box, bytes a row
VVAR vid_y, 2
VVAR vid_x, 2
VVAR vid_cnt, 2
VVAR vid_lx, 2
VVAR vid_ly, 2
VVAR vid_tn, 2                  ; a field's cells
VVAR vid_tch, 1                 ; a field: a cell changed
VVAR vid_r, 2
VVAR vid_rr, 1                  ; the round robin: the next to look at first
VVAR vid_fon, 1
VVAR vid_clean, 1               ; instruments checked since the copy moved
VVAR vid_ni, 1
VVAR vid_left, 1
VVAR vid_ii, 1                  ; the one being looked at (a probe reads it)
VVAR vid_ib, 2                  ; the first record
VVAR vid_isp, 2                 ; the round robin's record...
VVAR vid_icp, 2                 ; ...and its cache
VVAR vid_msg, 1                 ; the message's number (vid_derive)
VVAR vid_tgt, 1                 ; there is a target
VVAR vid_fps, 2                 ; frames a second x 10, the last window
VVAR vid_fpsd, 2                ; ...as the last pass saw it
VVAR vid_ft0, 2
VVAR vid_ff0, 2
VVAR vid_a, 2
VVAR vid_b, 2
VVAR vid_nb, 2
VVAR vid_row0, 2
VVAR vid_p0, 2
VVAR vid_h2, 2
VVAR vid_pp, 2
VVAR vid_lm, 1
VVAR vid_rm, 1
VVAR vid_spr, 2                 ; the scanner: the new dot's sprite...
VVAR vid_sty, 2
VVAR vid_ddx, 2
VVAR vid_ddy, 2
VVAR vid_tmp, 2
VVAR vid_od, 2                  ; ...the old dot...
VVAR vid_od2, 2
VVAR vid_npx, 2                 ; ...and the new one, ready to lay
VVAR vid_ndy, 2
VVAR vid_ndh, 2
VVAR vid_ndc, 2
VVAR vid_ndk, 1
VVAR vid_bmode, 1
VVAR vid_ndh2, 2
VVAR vid_ndm, 10                ; 5 rows x (column 0, column 1) masks
VVAR vid_dg, 4
VVAR vid_iv, VIV_SIZE           ; SCENE's INSTRUMENT block, NOTE and RRSX,
                                ; and the words derived from them
VVAR vid_tb, RP_TEXTMAX         ; a field's new characters
VVAR vid_tz, RP_TEXTMAX         ; a label's (zero) cache
VVAR vid_ic, RP_MAXINST * RP_CACHE  ; the instruments' caches: a page's...
VVAR vid_ic2, RP_MAXINST * RP_CACHE ; ...and the other's
VVAR vid_glyph, 8               ; ONE glyph, out of TABLES (rr_glyph8, 13.4)
VVAR vp_pbc, 2                  ; vid_pblit's bytes and rows, its first byte
VVAR vp_pbd, 2
VVAR vp_sdi, 2                  ; vid_stext's byte, its left glyph, its rows
VVAR vp_sga, 2
VVAR vp_srow, 6
VVAR vp_sinv, 1                 ; vid_stext: the pair's inverse mask
VVAR vp_fgbg, 2                 ; vid_combo's fg, bg (vp_latch)
VVAR vp_scr, 2                  ; the off-screen byte past the last page
VVAR vp_lat, 1                  ; vp_latch has set the controller this run
%include "rrvidbss.inc"         ; the urgent count, the portraits and comms
VVAR vid_scan, 1600             ; the scanner's background, four planes
                                ; (rrpanel.py SCAN_SAVE_P16)
    RR_MODULE_END VB
