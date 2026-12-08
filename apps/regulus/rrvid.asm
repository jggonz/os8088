; =============================================================================
; os8088 - apps/regulus/rrvid.asm - REGULUS RUN, module VID (slot V)
;
; Pick the mode for the adapter, describe it in the geometry record, PRESENT -
; copy COMPOSE's dirty rectangles and dust bytes to the card through a table
; of card row offsets (docs/REGULUS-SPEC.md 8) - and THE COCKPIT round the
; view: its art put on the card at the mode set and its instruments redrawn,
; one a frame at most, when their values move (rrvidhud.inc, REGULUS-SPEC 13).
;
;   Hercules  FSXM_HERC    720x348 1bpp, 4 banks   view 448x208, 56 bytes a row
;   CGA       FSXM_CGA320  320x200 2bpp, 2 banks   view 256x128, 64 bytes a row
;
; A VGA or an EGA with mode 0Dh gets VP (rrvp.asm) in this slot instead: the
; door loads it in VID's place (REGULUS-SPEC 8.3). Anything else with a
; CGA-compatible mode takes the CGA row here.
;
; A module calls no OSAPI_*: os88api.inc is here for the FSI_*, FSXM_* and
; VID_* constants, and tools/rrbudget.py fails the build on a kernel call.
;
; TWO BUILDS OF THIS ONE SOURCE (REGULUS-SPEC 13, the W2 split's shape, 11.5):
; a machine draws one of the two formats, so each build carries ONE format's
; cockpit art, layout, row loops and present - VIDH (RRM_VID, build/rrvid.bin:
; Hercules, its two pages on a lone card, 8.4) and VIDC (RRM_VIDC,
; build/rrvidc.bin, -DVIDB_CGA: the CGA's 320x200). The door's rr_mapid picks
; slot V's occupant (VP, VIDC where R3DC draws, else VID); what both share is
; this source and rrvidhud.inc, %if'd, never copied.
; =============================================================================
    cpu 8086
%include "os88api.inc"
%include "rrabi.inc"
%include "rrsimeq.inc"              ; rrsim's EV_* (the faces' events, 13.5)
%ifdef VIDB_CGA
 %define VID_ID RRM_VIDC
 VID_ADP equ 1                      ; REGULUS.ART's adapter (13.5)
 VID_ARTF equ 1                     ; the art buffer's format (13.2.1)
 %define VID_HUDPLAIN vid_hud       ; the HUD verb, and with the portraits
%else
 %define VIDB_HERC
 %define VID_ID RRM_VID
 VID_ADP equ 0
 VID_ARTF equ 0
 %define VID_HUDPLAIN vid_vhud
%endif
%define VID_HUDANIM vid_ahud
%macro VFETCH 0                     ; AL = the art buffer's next byte (MODELS)
    push ds
    mov ds, [vid_mseg]
    lodsb
    pop ds
%endmacro

    RR_MODULE VID_ID, RRS_V
        RR_VERB vid_init            ; 0 INIT
        RR_VERB vid_exit            ; 1 EXIT
        RR_VERB vid_info            ; 2 INFO
        RR_VERB vid_ok              ; 3 SELFTEST
%ifdef VIDB_HERC
        RR_VERB vid_vpresent        ; 4 RRV_V_PRESENT
        RR_VERB vid_vhud            ; 5 RRV_V_HUD (rrvidhud.inc)
%else
        RR_VERB vid_present         ; 4 RRV_V_PRESENT
        RR_VERB vid_hud             ; 5 RRV_V_HUD (rrvidhud.inc)
%endif
        RR_VERB vid_pick            ; 6 RRV_V_PICK
        RR_VERB vid_setup           ; 7 RRV_V_SETUP
        RR_VERB vid_opts            ; 8 RRV_V_OPTS (rrvidhud.inc, 5.4)
        RR_VERB vid_none            ; 9 RRV_V_PANEL (reserved)
        RR_VERB vid_held            ; 10 RRV_V_HELD (rrvidhud.inc)
    RR_VERBS_END

%define G(x) (rr_ctx + RRC_GEOM + (x))
VID_VER     equ 0x0002
VID_VH_MAX  equ 208                 ; rows vid_rows holds

vid_init:
    mov byte [G(RRG_MODE)], RRG_NOMODE
    mov word [vid_ph], 0
    mov byte [vid_glf], 1           ; (the glyphs: TABLES', the door's - 13.4)
    mov byte [vid_aok], 0           ; no portraits until a mode set draws them
    call vid_artld                  ; is the ART in TABLES (13.5)
    call vid_optap                  ; (the plain HUD verb)
vid_exit:                           ; a flipping mode: page 0 back first
    call vid_rest                   ; (the image as assembled: 7.4)
%ifdef VIDB_HERC
    cmp byte [vid_flip], 0          ; (rrvidhud.inc; REGULUS-SPEC 8.4)
    je vid_ok
    jmp vid_fexit
%endif
vid_ok:
    xor ax, ax                      ; (CF = 0)
    retf

vid_info:
    mov ax, VID_VER
    clc
    retf

; RRV_V_PICK - AX = the FSX caps mask, DX = the VID_* kind, CX = the attempt:
; the CX'th candidate this adapter offers, best first. CF=1 = no more.
vid_pick:
%ifdef VIDB_HERC
    mov bl, ah                      ; FSXC_PAGE1: a lone Hercules' page 1 is
    and bl, FSXC_PAGE1 >> 8         ; ours to flip to (SPEC.md 53.10.2) - the
    mov [vid_p1], bl                ; bit the door picked R3DH by (8.4)
%endif
    mov bp, ax
    mov di, cx
    mov si, vid_cand
.l:
    lodsb
    cmp al, 0FFh
    je .none
    mov cl, al
    mov bx, 1
    shl bx, cl
    test bp, bx
    jz .l                           ; the kernel does not offer it here
    or di, di
    jz .take
    dec di
    jmp short .l
.take:
    xor ah, ah                      ; (CF = 0)
    retf
.none:
    stc
    retf
%ifdef VIDB_HERC                     ; (the door's rr_r3id reads the same
vid_cand:   db FSXM_HERC, 0FFh      ; order: Hercules where it is offered,
%else                               ; else the CGA's, REGULUS-SPEC 11.5)
vid_cand:   db FSXM_CGA320, 0FFh
%endif

; RRV_V_SETUP - the mode is set and the screen is clear. DX:SI -> the FSI_*
; block. Fills the geometry record in OUR context block (the spine copies it
; to every module), builds the row table and draws the view's frame.
vid_setup:
    push cx                         ; (CX: the spine's RRMF_VSET, vid_panel)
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
    mov al, [vid_fsi + FSI_MODE]
    mov si, vid_geo
.f:
    cmp byte [si], 0FFh
    je .bad
    cmp al, [si]
    je .g
    add si, VG_SIZE
    jmp short .f
.bad:
    pop cx
    stc
    retf
.g:
    mov [G(RRG_MODE)], al
    mov al, [si + VG_FMT]
    mov [G(RRG_FMT)], al
    mov byte [G(RRG_FLAGS)], 0
%ifdef VIDB_HERC                     ; the frame's two edge pixels: the last
    mov ax, 0x8001                  ; of the byte left of the view, the
%else                               ; first of the byte right of it
    mov ax, 0xC003
%endif
    mov [vid_lmask], ax             ; (AL left, AH right)
    add si, VG_WORDS
    mov di, G(RRG_VX)
    mov cx, VG_NWORD
    rep movsw                       ; VX VY VW VH VSTRIDE FX FY VXB
    mov ax, [vid_fsi + FSI_SEG]
    mov [G(RRG_VSEG)], ax
    mov ax, [vid_fsi + FSI_W]
    mov [G(RRG_SW)], ax
    mov ax, [vid_fsi + FSI_H]
    mov [G(RRG_SH)], ax
    mov ax, [vid_fsi + FSI_STRIDE]
    mov [G(RRG_SSTRIDE)], ax
    mov ax, [vid_fsi + FSI_BANKS]   ; AL = banks, AH = pages
    mov [G(RRG_BANKS)], ax
    mov dx, [vid_fsi + FSI_STRIDE]
    xor ah, ah                      ; the two interleaves vid_present walks
    cmp word [vid_fsi + FSI_BSTEP], 2000h ; in registers: Hercules' four
    jne .nf                         ; banks of 90 bytes a line, the CGA's
    cmp al, 4                       ; two of 80 (vid_fast the banks, else 0)
    jne .f2
    cmp dx, 90
    je .f4
.f2:
    cmp al, 2
    jne .nf
    cmp dx, 80
    jne .nf
.f4:
    mov ah, al
.nf:
    mov [vid_fast], ah
    shr al, 1                       ; 1, 2, 4 banks -> a shift of 0, 1, 2
    mov [vid_bsh], al
    mov word [G(RRG_VSEG1)], 0      ; one page...
    mov ax, [G(RRG_VSEG)]
    mov [vid_dseg], ax              ; (the HUD's card writes: page 0)
%ifdef VIDB_HERC
    mov [vid_seg0], ax
    mov [vid_seg1], ax
    mov byte [vid_flip], 0
    cmp byte [vid_p1], 0            ; ...but a LONE HERCULES flips (8.4): R3DH
    je .np                          ; draws the hidden page, PRESENT shows it
    cmp byte [G(RRG_MODE)], FSXM_HERC
    jne .np
    mov byte [vid_flip], 1
    mov word [vid_pg1], 1 | (RRP_NOW << 8)  ; (a Hercules shows it at once:
    or byte [G(RRG_FLAGS)], RRGF_FLIP       ; no wait, SPEC.md 53.10.1)
    xchg ax, bx                     ; page 1: B800h, a SEGMENT the spine works
    mov cx, 800h                    ; out (REGULUS-SPEC 3 rule 4) - so both
    RR_SVC RRSV_SEGAT               ; pages have the same offsets (R3HSTEP)
    jc .p1                          ; (none: one page, vid_pgstart)
    mov [vid_seg1], ax
    mov al, RRP_NOW                 ; page 0, which is on the glass: the flip
    RR_SVC RRSV_PAGE                ; that turns page 1's DECODE on (3BFh, SPEC.md
    jc .p1                          ; 53.10) before anything is copied there
    mov ax, [vid_seg1]
    mov [G(RRG_VSEG1)], ax
    jmp short .np
.p1:
    mov byte [G(RRG_PAGES)], 1      ; ONE PAGE, page 0 (vid_pgstart), and
    mov ax, [vid_seg0]              ; nothing copied anywhere else: B800h may
    mov [vid_seg1], ax              ; be a colour card's after all
.np:
%endif
    cmp word [G(RRG_VH)], VID_VH_MAX
    ja .bad
    ; the row table: card offset of each view row's first byte
    ; ...and vid_crow, the row's first byte in COMPOSE: no MUL a rectangle
    ; or a dust byte in the present
    mov ax, [G(RRG_VSTRIDE)]        ; (COMPOSE's row step: a whole pass's,
    mov [vid_cst], ax               ; which vid_over alone ever changes)
    xor si, si
    mov di, vid_rows
    mov bp, RR_COMP_PIX
.r:
    mov [di + (vid_crow - vid_rows)], bp
    add bp, [G(RRG_VSTRIDE)]
    mov ax, [G(RRG_VY)]
    add ax, si
    call vid_lineoff
    add ax, [G(RRG_VXB)]
    mov [di], ax
    inc di
    inc di
    inc si
    cmp si, [G(RRG_VH)]
    jb .r
    pop cx                          ; (the mode's RRMF_VSET: 0, no cockpit)
    call vid_panel                  ; the cockpit (Hercules, CGA)...
    jnc .done
    ; ...or the plain frame, one pixel outside the view all round
    mov es, [G(RRG_VSEG)]
    mov si, [G(RRG_VY)]
    dec si                          ; SI = the screen line
    mov bp, [G(RRG_VH)]
    inc bp
    inc bp                          ; BP = lines left
.fl:
    mov ax, si
    call vid_lineoff
    add ax, [G(RRG_VXB)]
    mov di, ax
    mov al, [vid_lmask]
    or [es:di - 1], al
    mov cx, [G(RRG_VSTRIDE)]        ; (the view's width in card bytes too)
    cmp bp, 1
    je .h                           ; the bottom line...
    mov ax, [G(RRG_VH)]
    inc ax
    inc ax
    cmp bp, ax
    je .h                           ; ...and the top one are solid
    add di, cx
    jmp short .rm
.h:
    mov al, 0FFh
    rep stosb
.rm:
    mov al, [vid_rmask]
    or [es:di], al
    inc si
    dec bp
    jnz .fl
.done:
%ifdef VIDB_HERC
    cmp byte [vid_flip], 0
    je .x
    call vid_hcopy                  ; the cockpit on page 1 too...
    cmp word [vid_ph], 0
    je .nc
    call vid_pgcache                ; ...every cache true of both...
.nc:
    call vid_pgstart                ; ...page 1 hidden, or ONE page
.x:
%endif
    clc
    retf

; RRV_V_HUD with the PORTRAITS on (13.5; vid_optap puts it in the verb table):
; the faces, then the HUD verb there was
vid_ahud:
    call vid_acheck
    jmp VID_HUDPLAIN

%ifdef VIDB_HERC
; vid_hcopy - page 0 to page 1, the whole 32KB (the mode set cleared page 0
; and nothing page 1, SPEC.md 53.10), a sound poll every 4KB
vid_hcopy:
    xor si, si
.c:
    push ds
    mov di, si
    mov cx, 2048
    mov es, [vid_seg1]
    mov ax, [vid_seg0]
    mov ds, ax
    rep movsw
    pop ds
    RR_SNDPOLL                      ; (the sound keeps time, 14.2)
    cmp si, 8000h
    jb .c
    ret

; RRV_V_PRESENT and RRV_V_HUD - a lone Hercules flips (rrvidhud.inc's two
; pages, REGULUS-SPEC 8.4); else COMPOSE's dirty list, and the HUD on the card
vid_vpresent:
    cmp byte [vid_flip], 0
    je vid_present
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je vid_present
    jmp vid_fpresent
vid_vhud:
    cmp byte [vid_flip], 0
    je vid_hud
    cmp word [vid_ph], 0
    je vid_hud
    jmp vid_fhud
%endif

; vid_lineoff - AX = a screen line -> AX = the card offset of its first byte.
; Clobbers BX, CX, DX.
vid_lineoff:
    mov cl, [vid_bsh]
    mov bx, ax
    shr ax, cl                      ; the row inside its bank
    mul word [vid_fsi + FSI_STRIDE]
    mov dx, 1
    shl dx, cl
    dec dx
    and bx, dx                      ; the bank
    jz .x
.b:
    add ax, [vid_fsi + FSI_BSTEP]
    dec bx
    jnz .b
.x:
    ret

; RRV_V_PRESENT - COMPOSE's dirty list to the card (rrabi.inc RRD_*): the
; slots' rectangles, the lines' pieces (RRD_LRECT), the dust bytes. NOTHING
; THROUGH CS (REGULUS-SPEC 3 rule 3: under kern_mega's protected mode a write
; there is a fault a write): a rectangle is set up with DS ours and the list
; read through ES, and copied with DS = COMPOSE and ES = the card, ours pushed
; round the copy; the dust runs with DS = COMPOSE and ES flipped between our
; tables and the card. Measured against the CS version on a pinned scene
; (MartyPC's 5150 twins): +582 cycles a frame on Hercules, +639 on CGA,
; 2.4% and 3.3% of the present. A rectangle costs its setup
; once and a row loop picked by the card's interleave (vid_rowt), a whole
; number of WORDS a line: the Hercules' four banks of 90 and the CGA's two of 80 step in
; registers, anything else goes through the row table.
vid_present:
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je .out
    mov bl, [vid_fast]              ; the row loop: 0 generic, 2 CGA, 4 Herc
    xor bh, bh
    mov ax, [vid_rowt + bx]
    mov [vid_rowe], ax
    mov es, [rr_ctx + RRC_COMPOSE]  ; (the list, through ES)
    mov bx, RRD_RECT
    mov al, [es:RRD_NRECT]
    cmp al, RRD_MAXRECT             ; over the cap - or RRDN_ILACE: the door
    jbe .r1                         ; to the interlaced pass (a whole list
    call vid_over                   ; never tests for one: REGULUS-SPEC 5.4)
.r1:
    call vid_rects
    mov bx, RRD_LRECT
    mov al, [es:RRD_NLRECT]
    cmp al, RRD_MAXLRECT
    jbe .r2
    mov al, RRD_MAXLRECT
.r2:
    call vid_rects
    mov cl, [es:RRD_NDUST]          ; the dust: single bytes. DS = COMPOSE
    cmp cl, RRD_MAXDUST             ; for LODSW, ES flipped between OUR
    jbe .nd                         ; tables (DX) and the card (BP): two
    mov cl, RRD_MAXDUST             ; register moves a byte
.nd:
    xor ch, ch
    jcxz .out
    mov dx, ds
    mov bp, [G(RRG_VSEG)]
    push es
    pop ds
    mov si, RRD_DUST
.d:
    lodsw                           ; AL = xb, AH = y
    mov bl, ah
    xor bh, bh
    shl bx, 1
    xor ah, ah
    mov es, dx
    mov di, [es:vid_rows + bx]
    add di, ax
    mov bx, [es:vid_crow + bx]
    add bx, ax
    mov al, [bx]
    mov es, bp
    stosb
    loop .d
.out:
    clc
    retf

; vid_over - RRD_NRECT (AL) over RRD_MAXRECT: the cap - or RRDN_ILACE, a list
; whose LAST rectangles are INTERLACED (RRDR_ILACE, 8.2). Those are copied
; here, every other row (their row loop, COMPOSE's step two rows), their flag
; out of the width for the copy and back after it; then the whole pass's row
; loop and step again. Out: AL = the whole rectangles, at ES:BX
vid_over:
    test al, RRDN_ILACE
    jnz .il
    mov al, RRD_MAXRECT
    ret
.il:
    and al, ~RRDN_ILACE & 0FFh
    cmp al, RRD_MAXRECT
    jbe .n
    mov al, RRD_MAXRECT
.n:
    mov cl, al                      ; AH = how many of the last are interlaced
    xor ch, ch
    mov bx, cx
    shl bx, 1
    shl bx, 1
    xor ah, ah
.c:
    jcxz .cd
    test byte [es:bx + RRD_RECT - 2], RRDR_ILACE
    jz .cd
    and byte [es:bx + RRD_RECT - 2], ~RRDR_ILACE & 0FFh
    inc ah
    sub bx, 4
    loop .c
.cd:
    sub al, ah
    add bx, RRD_RECT                ; the first of them
    push ax
    push bx
    mov dx, vid_rowti - vid_rowt
    call vid_pass
    mov al, ah
    call vid_rects
    xor dx, dx
    call vid_pass
    pop bx
    pop ax
    mov cl, ah
    xor ch, ch
    jcxz .rd
.rb:
    or byte [es:bx + 2], RRDR_ILACE
    add bx, 4
    loop .rb
.rd:
    mov bx, RRD_RECT
    ret
; vid_pass - the row loop and COMPOSE's row step for a pass: DX = 0 whole,
; vid_rowti - vid_rowt INTERLACED. Keeps AX, BX
vid_pass:
    push bx
    mov bl, [vid_fast]
    xor bh, bh
    add bx, dx
    mov cx, [vid_rowt + bx]
    mov [vid_rowe], cx
    mov cx, [G(RRG_VSTRIDE)]
    or dx, dx
    jz .w
    shl cx, 1
.w:
    mov [vid_cst], cx
    pop bx
    ret
; vid_rects - AL rectangles at ES:BX (db xb, y, wb, h) from COMPOSE (ES on
; the way in and out) to the card. DS is ours throughout but for each copy,
; which runs with DS = COMPOSE and ES = the card, ours pushed round it
vid_rects:
    or al, al
    jz .x
    mov [vid_n], al
.r:
    mov ax, [es:bx]                 ; AL = xb, AH = y
    mov cx, [es:bx + 2]             ; CL = wb, CH = h
    add bx, 4
    or cl, cl
    jz .nx
    or ch, ch
    jz .nx
    test cl, 1                      ; an odd width: a byte more, on the left
    jz .ev                          ; (or the right, at the view's left edge:
    inc cx                          ; the stride is even) - COMPOSE holds the
    or al, al                       ; whole frame, so any byte of the view
    jz .ev                          ; copies true
    dec ax
.ev:
    push bx
    mov bl, ah
    xor bh, bh
    shl bx, 1
    xor ah, ah
    mov si, [vid_crow + bx]
    add si, ax                      ; SI = the rectangle in COMPOSE
    mov dx, [vid_rows + bx]
    add dx, ax                      ; DX = its first line on the card
    mov [vid_xb], ax
    lea ax, [bx + vid_rows]
    mov [vid_p], ax                 ; (the generic loop's row pointer)
    mov bl, ch
    xor bh, bh                      ; BX = lines
    xor ch, ch
    mov bp, [vid_cst]
    sub bp, cx                      ; BP = COMPOSE's step to the next row
    mov ax, cx
    shr ax, 1                       ; AX = words a line
    mov cx, [vid_rowe]
    push ds                         ; ours, for .back (and VROWG's tables)
    mov di, es
    mov es, [G(RRG_VSEG)]           ; ES = the card...
    mov ds, di                      ; ...DS = COMPOSE
    ; STKBALANCE-OK: the row loop is entered two pushes deep (the list's BX,
    ; our DS) and every one of them leaves by `jmp vid_rects.back`, which
    ; pops both
    jmp cx
.back:
    push ds
    pop es                          ; ES = COMPOSE again
    pop ds                          ; DS = ours
    pop bx
.nx:
    dec byte [vid_n]
    jnz vid_rects.r
.x:
    ret

; the row loops: SI = COMPOSE, DX = the card line, AX = words a line (and a
; byte more, odd), BX = lines, BP = COMPOSE's step
%macro VCPY 1                       ; one line: SI -> DI, AX words (+ a byte)
    mov cx, ax
    rep movsw
 %if %1
    movsb
 %endif
    add si, bp
%endmacro
%macro VROWH 1                      ; Hercules: four banks of 2000h, 90 a line;
%%a:                                ; the lines up to bank 0 one at a time,
    test dh, 60h                    ; then four at a time, no test a line
    jz %%g
    mov di, dx
    VCPY %1
    add dx, 2000h
    jns %%a1
    sub dx, 8000h - 90
%%a1:
    dec bx
    jnz %%a
    jmp vid_rects.back
%%g:
    push bx
    shr bx, 1
    shr bx, 1
    jz %%t
%%l:
    mov di, dx
    VCPY %1
    mov di, dx
    add di, 2000h
    VCPY %1
    mov di, dx
    add di, 4000h
    VCPY %1
    mov di, dx
    add di, 6000h
    VCPY %1
    add dx, 90
    dec bx
    jnz %%l
%%t:
    pop bx
    and bx, 3
    jz %%x
%%u:
    mov di, dx
    VCPY %1
    add dx, 2000h
    dec bx
    jnz %%u
%%x:
    jmp vid_rects.back
%endmacro
%macro VROWC 1                      ; CGA: two banks of 2000h, 80 a line; an
    test dh, 20h                    ; odd line first on its own, then two at a
    jz %%p                          ; time, no test a line
    mov di, dx
    VCPY %1
    add dx, 80 - 2000h
    dec bx
    jz %%x
%%p:
    shr bx, 1                       ; BX = pairs, CF = one more line
    pushf
    jz %%t
%%l:
    mov di, dx
    VCPY %1
    mov di, dx
    add di, 2000h
    VCPY %1
    add dx, 80
    dec bx
    jnz %%l
%%t:
    popf
    jnc %%x
    mov di, dx
    VCPY %1
%%x:
    jmp vid_rects.back
%endmacro
%macro VROWG 1-2 2                  ; anything: the row table (%2: its step)
%%l:                                ; (the stack: ours under the lines)
    push bx
    push ds                         ; COMPOSE
    mov bx, sp
    mov ds, [ss:bx + 4]             ; ours: the row table
    mov di, [vid_p]
    mov di, [di]
    add di, [vid_xb]
    add word [vid_p], %2
    pop ds                          ; COMPOSE
    mov cx, ax
    rep movsw
 %if %1
    movsb
 %endif
    add si, bp
    pop bx
    dec bx
    jnz %%l
    jmp vid_rects.back
%endmacro
vid_rge:    VROWG 0
%ifdef VIDB_HERC
vid_rhe:    VROWH 0
vid_rowt:   dw vid_rge, vid_rge, vid_rhe    ; (by vid_fast: 0, 2, 4)
%else
vid_rce:    VROWC 0
vid_rowt:   dw vid_rge, vid_rce, vid_rge
%endif
; INTERLACED (RRDR_ILACE): the view's even rows are screen rows of one parity
; (the view's VY is even), so the CGA's are all in bank 0, a line apart, and
; Hercules' alternate banks 0 and 2
%ifdef VIDB_CGA
vid_rci:                            ; CGA: bank 0, 80 a line
    mov di, dx
    VCPY 0
    add dx, 80
    dec bx
    jnz vid_rci
    jmp vid_rects.back
%else
vid_rhi:                            ; Hercules: bank 0, bank 2, the next line
    mov di, dx
    VCPY 0
    add dx, 4000h
    jns .n
    sub dx, 8000h - 90
.n:
    dec bx
    jnz vid_rhi
    jmp vid_rects.back
%endif
vid_rgi:    VROWG 0, 4              ; anything: every other row of the table
%ifdef VIDB_HERC
vid_rowti:  dw vid_rgi, vid_rgi, vid_rhi
%else
vid_rowti:  dw vid_rgi, vid_rci, vid_rgi
%endif

; the geometry rows: db mode, db RRF_*, then RRG_VX..RRG_VXB as they lie in
; the record. START VALUES (the combat plan's 3.1; D3 tunes the Hercules row).
; FX = the view's width (a 53 degree field); FY = FX x the pixel's aspect.
VG_FMT      equ 1
VG_WORDS    equ 2
VG_NWORD    equ 8
VG_SIZE     equ VG_WORDS + VG_NWORD * 2
%if RRG_VXB != RRG_VX + (VG_NWORD - 1) * 2
 %error "vid_geo's words are RRG_VX..RRG_VXB in the record's order"
%endif
vid_geo:
%ifdef VIDB_HERC
    db FSXM_HERC, RRF_1BPP
    dw 136, 16, 448, 208, 56, 448, 289, 17
%else
    db FSXM_CGA320, RRF_2BPP
    dw 32, 8, 256, 128, 64, 256, 213, 8
%endif
    db 0FFh

%include "rrvidhud.inc"

; --- bss ---------------------------------------------------------------------
vid_fsi     equ rr_image_end + 0            ; the kernel's FSI_* block
vid_lmask   equ vid_fsi + FSI_SIZE          ; db left, db right (one word)
vid_rmask   equ vid_lmask + 1
vid_bsh     equ vid_lmask + 2
vid_n       equ vid_bsh + 1
vid_p       equ vid_n + 1
vid_xb      equ vid_p + 2
vid_rowe    equ vid_xb + 2                  ; the present's row loop
vid_skip    equ vid_rowe + 2
vid_fast    equ vid_skip + 2                ; db 4 / 2: a fast present (vid_present)
vid_cst     equ vid_fast + 2                ; COMPOSE's row step (two: interlaced)
vid_rows    equ vid_cst + 2                 ; VID_VH_MAX words
vid_dl      equ vid_rows + VID_VH_MAX * 2   ; (the cockpit's cells follow)
%assign VB 0                                ; the cockpit's, after the list
%macro VVAR 2
%1 equ vid_dl + VB
 %assign VB VB + (%2)
%endmacro
VVAR vid_crow, VID_VH_MAX * 2   ; each view row's first byte in COMPOSE
VVAR vid_ph, 2                  ; the panel's header (rrpanel.inc), 0 = none
VVAR vid_pps, 1                 ; pixels a byte as a shift
VVAR vid_bpp, 1                 ; bits a pixel
VVAR vid_glf, 1                 ; the glyphs came
VVAR vid_hx, 1                  ; Hercules: the text's XOR byte
VVAR vid_wrap, 2                ; banks x the bank step (VNEXT)
VVAR vid_back, 2                ; ...less a row
VVAR vid_sbw, 2                 ; the scanner's save box, bytes a row
VVAR vid_y, 2
VVAR vid_x, 2
VVAR vid_cnt, 2
VVAR vid_lx, 2
VVAR vid_ly, 2
VVAR vid_tn, 2                  ; a field's cells
VVAR vid_ct, 2                  ; CGA: the nibble table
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
VVAR vid_fpsf, 1                ; RRDF_FPS as the last pass saw it (F7)
VVAR vid_ft0, 2
VVAR vid_ff0, 2
VVAR vid_a, 2
VVAR vid_b, 2
VVAR vid_p0, 2
VVAR vid_nb, 2
VVAR vid_h2, 2
VVAR vid_pp, 2
VVAR vid_row0, 2
VVAR vid_lm, 1
VVAR vid_rm, 1
VVAR vid_spr, 2                 ; the scanner: the new dot's sprite...
VVAR vid_sty, 2
VVAR vid_ddx, 2
VVAR vid_ddy, 2
VVAR vid_tmp, 2
VVAR vid_od, 2                  ; ...the old dot...
VVAR vid_od2, 2
VVAR vid_nd, ND_SIZE            ; ...and the new ones, ready to lay: the
VVAR vid_nd2, ND_SIZE           ; contact's, a pod's in a fight (17.12.4)
VVAR vid_qk, 2                  ; ...the pod's display key, new
VVAR vid_qk2, 2
VVAR vid_qo, 2                  ; ...and old
VVAR vid_qo2, 2
VVAR vid_bcol, 2                ; vid_dbox's first card column (vid_dlay)
VVAR vid_dmv, 1                 ; the dots that moved: bit 0, bit 1
VVAR vid_dg, 4
VVAR vid_iv, VIV_SIZE           ; SCENE's INSTRUMENT block, NOTE and RRSX,
                                ; and the words derived from them
VVAR vid_tb, RP_TEXTMAX         ; a field's new characters
VVAR vid_tz, RP_TEXTMAX         ; a label's (zero) cache
VVAR vid_ic, RP_MAXINST * RP_CACHE  ; the instruments' caches: a page's...
%ifdef VIDB_HERC
VVAR vid_ic2, RP_MAXINST * RP_CACHE ; ...and the other's (a lone Hercules)
%endif
VVAR vid_p1, 1                  ; PICK: the kernel flips to page 1 here
VVAR vid_flip, 1                ; SETUP: this mode presents by flipping
VVAR vid_hid, 1                 ; the hidden page: 0, 1 (rrvidhud's two pages)
VVAR vid_hown, 1                ; the page the live HUD state is
VVAR vid_one, 1                 ; one page: no flip (vid_single)
VVAR vid_pg1, 1                 ; page 1's index...
VVAR vid_pnow, 1                ; ...and RRP_NOW (one word with it)
%ifdef RR_FLIPTEST
VVAR vid_flips, 1
%endif
VVAR vid_seg0, 2                ; the two pages' segments
VVAR vid_seg1, 2
VVAR vid_hseg, 2                ; the hidden one's
VVAR vid_dseg, 2                ; the one the HUD writes
VVAR vid_fdue, 1                ; a page owes the leader's replay (vid_follow)
VVAR vid_fdo, 1                 ; ...of this instrument (0FFh none)
VVAR vid_fgd, 1                 ; ...and the shared gauge (vid_kgauge): one word
VVAR vid_kicb, 2
VVAR vid_icb, 2                 ; the live page's caches
VVAR vid_glyph, 8               ; ONE glyph, out of TABLES (rr_glyph8, 13.4)
%include "rrvidbss.inc"         ; the urgent count, the portraits and comms
VVAR vid_scan, 1408             ; the scanner's background (rrpanel SCAN_SAVE)
VID_BSS     equ (vid_dl - rr_image_end) + VB
    RR_MODULE_END VID_BSS
